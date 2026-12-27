#!/usr/bin/env node
// Deterministic HTML/Canvas -> frame sequence renderer.
//
// v1.18.0: process-based parallel rendering is the default (4 workers), each
// worker prefers the high-performance NVIDIA GPU (on this machine RTX 5080),
// and failed frames are retried with reduced concurrency / adjusted flags and
// finally on Chrome's default adapter (Intel on this machine).
//
// Usage (normal orchestrated mode):
//   node render_html_frames.mjs --html stage/film.html --out frames --fps 30 --frames 450 --hook setTime
// Options: --start N, --ready VAR, --format jpeg|png, --quality 96,
//          --transparent, --width 1920 --height 1080, --chrome PATH, --prefix f_,
//          --workers 4 (default), --gpu auto|nvidia|intel, --report FILE,
//          --worker-timeout-ms N, --port N / --profile-dir DIR (only with --workers 1)
// Global cap: at most 16 live render workers across all invocations on this
// machine (override only for tests with HANZI_RENDER_GLOBAL_MAX).
// Every attempt is recorded in --report (default: <out>/../.runtime/render-report-*.json).
import { launchChrome, connectPage } from './cdp.mjs';
import { pathToFileURL, fileURLToPath } from 'node:url';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { randomUUID } from 'node:crypto';
import { spawn, spawnSync } from 'node:child_process';

const SCRIPT_PATH = fileURLToPath(import.meta.url);
const EVENT_PREFIX = '@@HANZI_RENDER@@ ';
const DEFAULTS = Object.freeze({
  workers: 4,
  gpu: 'auto',
  globalMax: 16,
  workerTimeoutMs: 30 * 60 * 1000,
});
const EXTRA_FLAGS_NVIDIA = Object.freeze(['--force_high_performance_gpu']);
const EXTRA_FLAGS_NVIDIA_ALT = Object.freeze(['--force_high_performance_gpu', '--use-angle=d3d11', '--ignore-gpu-blocklist']);

const activeChildPids = new Set();
let heldReservation = null;
let interrupted = false;

function parseArgs(argv) {
  const a = {};
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (!k.startsWith('--')) continue;
    const n = argv[i + 1];
    if (n !== undefined && !n.startsWith('--')) {
      a[k.slice(2)] = n;
      i++;
    } else {
      a[k.slice(2)] = true;
    }
  }
  return a;
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function sleepSync(ms) {
  Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, Math.max(1, Math.floor(ms)));
}

function positiveInt(value, name, fallback) {
  const n = value === undefined || value === true || value === '' ? fallback : Number(value);
  if (!Number.isInteger(n) || n <= 0) throw new Error(`${name} must be a positive integer`);
  return n;
}

function nonNegativeInt(value, name, fallback) {
  const n = value === undefined || value === true || value === '' ? fallback : Number(value);
  if (!Number.isInteger(n) || n < 0) throw new Error(`${name} must be a non-negative integer`);
  return n;
}

function normalizeGpu(value) {
  const v = String(value === undefined || value === true ? DEFAULTS.gpu : value).toLowerCase();
  if (v === 'default') return 'intel';
  if (!['auto', 'nvidia', 'intel'].includes(v)) throw new Error('--gpu must be auto, nvidia, or intel');
  return v;
}

function extensionFor(format) {
  return format === 'png' ? '.png' : '.jpg';
}

function frameName(prefix, idx, format) {
  return prefix + String(idx).padStart(4, '0') + extensionFor(format);
}

function ensureDir(dir) {
  fs.mkdirSync(dir, { recursive: true });
  return dir;
}

function replaceFileWith(tmp, dest) {
  try {
    fs.renameSync(tmp, dest);
  } catch (e) {
    if (process.platform === 'win32' && (e.code === 'EEXIST' || e.code === 'EPERM' || e.code === 'EACCES')) {
      try { fs.rmSync(dest, { force: true }); } catch {}
      fs.renameSync(tmp, dest);
    } else {
      throw e;
    }
  }
}

function writeJson(file, value) {
  ensureDir(path.dirname(file));
  const tmp = file + '.' + process.pid + '.' + randomUUID().slice(0, 8) + '.tmp';
  fs.writeFileSync(tmp, JSON.stringify(value, null, 2) + '\n', 'utf8');
  replaceFileWith(tmp, file);
}

function moveFile(src, dest) {
  ensureDir(path.dirname(dest));
  try { fs.rmSync(dest, { force: true }); } catch {}
  try {
    fs.renameSync(src, dest);
  } catch (e) {
    if (e.code === 'EXDEV') {
      fs.copyFileSync(src, dest);
      fs.rmSync(src, { force: true });
    } else {
      throw e;
    }
  }
}

function isValidFrame(file, format) {
  let fd;
  try {
    const st = fs.statSync(file);
    if (!st.isFile() || st.size < 64) return false;
    fd = fs.openSync(file, 'r');
    const buf = Buffer.alloc(8);
    const n = fs.readSync(fd, buf, 0, 8, 0);
    if (format === 'png') {
      return n === 8 && buf[0] === 0x89 && buf.subarray(1, 4).toString('ascii') === 'PNG' && buf[4] === 0x0d && buf[5] === 0x0a && buf[6] === 0x1a && buf[7] === 0x0a;
    }
    return n >= 3 && buf[0] === 0xff && buf[1] === 0xd8 && buf[2] === 0xff;
  } catch {
    return false;
  } finally {
    if (fd !== undefined) { try { fs.closeSync(fd); } catch {} }
  }
}

function splitEven(items, parts) {
  const n = items.length;
  const k = Math.max(1, Math.min(parts, n));
  const base = Math.floor(n / k);
  const rem = n % k;
  const out = [];
  let at = 0;
  for (let i = 0; i < k; i++) {
    const size = base + (i < rem ? 1 : 0);
    out.push(items.slice(at, at + size));
    at += size;
  }
  return out.filter((x) => x.length > 0);
}

function buildStrategies(workers, gpuPolicy) {
  const out = [];
  const seen = new Set();
  const add = (gpu, count, alt, label) => {
    const extraArgs = gpu === 'nvidia' ? (alt ? [...EXTRA_FLAGS_NVIDIA_ALT] : [...EXTRA_FLAGS_NVIDIA]) : [];
    const key = gpu + '|' + count + '|' + extraArgs.join(' ');
    if (seen.has(key)) return;
    seen.add(key);
    out.push({ label, gpu, workers: count, altFlags: !!alt, extraArgs });
  };
  const half = Math.max(1, Math.ceil(workers / 2));
  if (gpuPolicy === 'auto' || gpuPolicy === 'nvidia') {
    add('nvidia', workers, false, `nvidia-${workers}-standard`);
    if (half !== workers) add('nvidia', half, false, `nvidia-${half}-reduced`);
    add('nvidia', 1, true, 'nvidia-1-alt-flags');
  }
  if (gpuPolicy === 'auto' || gpuPolicy === 'intel') {
    add('intel', workers, false, `intel-${workers}-fallback`);
    if (half !== workers) add('intel', half, false, `intel-${half}-reduced`);
    add('intel', 1, false, 'intel-1-single');
  }
  return out;
}

// ---------------------------------------------------------------------------
// Worker mode: one independent Node process + one independent headless Chrome.
// ---------------------------------------------------------------------------

async function runWorkerTask(taskFile) {
  const emit = (ev) => console.log(EVENT_PREFIX + JSON.stringify(ev));
  let task;
  let chrome = null;
  let cdp = null;
  let adapter = null;
  let generatedProfileDir = null;
  let phase = 'load-task';
  let exitCode = 1;
  try {
    task = JSON.parse(fs.readFileSync(taskFile, 'utf8'));
    phase = 'validate-task';
    if (!task || typeof task.html !== 'string' || typeof task.out !== 'string' || !Array.isArray(task.indices)) {
      throw new Error('invalid worker task');
    }
    const fps = Number(task.fps || 30);
    const width = Number(task.width || 1920);
    const height = Number(task.height || 1080);
    const quality = Number(task.quality ?? 96);
    const format = task.format === 'png' ? 'png' : 'jpeg';
    const hook = String(task.hook || 'setTime');
    const prefix = String(task.prefix || 'f_');
    const transparent = !!task.transparent;
    const readyVar = task.readyVar ? String(task.readyVar) : null;
    let profileDir;
    if (task.profileDir) {
      profileDir = path.resolve(String(task.profileDir));
    } else {
      profileDir = path.join(os.tmpdir(), 'hanzi-render-chrome-' + process.pid + '-' + randomUUID());
      generatedProfileDir = profileDir;
    }
    ensureDir(task.out);
    ensureDir(profileDir);

    phase = 'launch';
    chrome = await launchChrome({
      port: task.port ? Number(task.port) : undefined,
      profileDir,
      width,
      height,
      chromePath: task.chromePath ? String(task.chromePath) : undefined,
      extraArgs: Array.isArray(task.extraArgs) ? task.extraArgs.map(String) : [],
    });

    phase = 'probe';
    cdp = await connectPage(chrome.port, { width, height, transparent });
    try {
      adapter = await cdp.evaluate(`(()=>{try{const c=document.createElement('canvas');const gl=c.getContext('webgl')||c.getContext('experimental-webgl');if(!gl)return null;const e=gl.getExtension('WEBGL_debug_renderer_info');return String(e?gl.getParameter(e.UNMASKED_RENDERER_WEBGL):gl.getParameter(gl.RENDERER));}catch(e){return null}})()`, true);
    } catch {
      adapter = null;
    }
    if (task.gpuMode === 'nvidia' && !(typeof adapter === 'string' && /NVIDIA/i.test(adapter))) {
      const err = new Error('NVIDIA GPU was not selected by Chrome; adapter=' + String(adapter));
      err.code = 'gpu-adapter-not-nvidia';
      throw err;
    }

    phase = 'load-page';
    cdp.events = [];
    const loaded = cdp.waitEvent('Page.loadEventFired', 60000);
    await cdp.send('Page.navigate', { url: pathToFileURL(path.resolve(task.html)).href });
    await loaded;

    phase = 'ready';
    if (readyVar) {
      const r = await cdp.evaluate(`(async()=>{try{const v=window[${JSON.stringify(readyVar)}];if(v===undefined)return {ok:false,error:'missing ready var'};const x=await v;return {ok:x!==false,value:String(x)};}catch(e){return {ok:false,error:String(e&&e.stack||e)}}})()`, true);
      console.log('ready', readyVar, JSON.stringify(r));
      if (!r || !r.ok) throw new Error('ready promise failed: ' + JSON.stringify(r));
    } else {
      const r = await cdp.evaluate(`(async()=>{const names=['filmReady','overlayReady','vfxReady','renderReady'];let found=null;for(let i=0;i<300;i++){found=names.find(n=>window[n]!==undefined);if(found)break;await new Promise(r=>setTimeout(r,100));}if(found){try{const v=await window[found];return {ok:v!==false,ready:found,value:String(v)};}catch(e){return {ok:false,ready:found,error:String(e&&e.stack||e)}}}await new Promise(r=>setTimeout(r,500));return {ok:true,ready:'none(fonts.ready)'};})()`, true);
      console.log('ready', JSON.stringify(r));
      if (!r || !r.ok) throw new Error('page ready promise failed');
    }

    const pageErr = await cdp.evaluate('window.vfxError || window.filmError || window.renderError || null', true).catch(() => null);
    if (pageErr) console.log('page reported error:', String(pageErr));

    phase = 'render';
    const total = task.indices.length;
    for (let i = 0; i < total; i++) {
      const idx = Number(task.indices[i]);
      if (!Number.isInteger(idx) || idx < 0) throw new Error('invalid frame index: ' + task.indices[i]);
      const t = idx / fps;
      await cdp.evaluate(`(window[${JSON.stringify(hook)}](${t}), new Promise(res=>requestAnimationFrame(()=>requestAnimationFrame(()=>res(true)))))`, true);
      const params = { format, fromSurface: true, captureBeyondViewport: false };
      if (format === 'jpeg') params.quality = quality;
      const shot = await cdp.send('Page.captureScreenshot', params);
      const finalPath = path.join(task.out, frameName(prefix, idx, format));
      const tmpPath = finalPath + '.part-' + process.pid + '-' + i;
      fs.writeFileSync(tmpPath, Buffer.from(shot.data, 'base64'));
      replaceFileWith(tmpPath, finalPath);
      if (i % 20 === 0 || i === total - 1) {
        emit({ type: 'progress', done: i + 1, total, index: idx, t });
      }
    }

    emit({ type: 'result', ok: true, frames: total, adapter, gpuMode: task.gpuMode || 'intel' });
    try { await cdp.send('Browser.close'); } catch {}
    cdp.close();
    cdp = null;
    exitCode = 0;
  } catch (e) {
    let code = e.code;
    if (!code && task && task.gpuMode === 'nvidia' && ['launch', 'probe'].includes(phase)) code = 'gpu-init-failed';
    emit({ type: 'error', code: code || 'worker-error', phase, message: String(e && e.message || e), adapter, stack: String(e && e.stack || e).slice(0, 4000) });
    exitCode = 1;
  } finally {
    try { if (cdp) cdp.close(); } catch {}
    await sleep(200);
    try { if (chrome && chrome.proc) chrome.proc.kill(); } catch {}
    await sleep(150);
    if (generatedProfileDir) {
      try { fs.rmSync(generatedProfileDir, { recursive: true, force: true, maxRetries: 4, retryDelay: 120 }); } catch {}
    } else if (task && task.profileDir !== undefined && task.removeProfile !== false) {
      try { fs.rmSync(path.resolve(String(task.profileDir)), { recursive: true, force: true, maxRetries: 4, retryDelay: 120 }); } catch {}
    }
  }
  return exitCode;
}

// ---------------------------------------------------------------------------
// Cross-process worker slots: one shared state file, lock-protected, hard cap.
// ---------------------------------------------------------------------------

function slotDirectory() {
  return process.env.HANZI_RENDER_SLOT_DIR || path.join(os.tmpdir(), 'hanzi-render-slots-v1');
}

function isPidAlive(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return false;
  try {
    process.kill(pid, 0);
    return true;
  } catch (e) {
    return e && e.code === 'EPERM';
  }
}

function mutateSlotState(mutator) {
  const dir = slotDirectory();
  ensureDir(dir);
  const lock = path.join(dir, 'lock');
  const started = Date.now();
  while (true) {
    try {
      fs.mkdirSync(lock);
      break;
    } catch (e) {
      if (!e || e.code !== 'EEXIST') throw e;
      try {
        const st = fs.statSync(lock);
        if (Date.now() - st.mtimeMs > 10000) {
          fs.rmSync(lock, { recursive: true, force: true });
          continue;
        }
      } catch {}
      if (Date.now() - started > 30000) throw new Error('timed out waiting for render-slot lock: ' + lock);
      sleepSync(15 + Math.floor(Math.random() * 25));
    }
  }
  try {
    const stateFile = path.join(dir, 'state.json');
    let state;
    try { state = JSON.parse(fs.readFileSync(stateFile, 'utf8')); } catch { state = { version: 1, allocations: [] }; }
    if (!state || !Array.isArray(state.allocations)) state = { version: 1, allocations: [] };
    const now = Date.now();
    state.allocations = state.allocations.filter((a) =>
      a && Number.isInteger(a.pid) && isPidAlive(a.pid) && now - Number(a.updatedAt || 0) < 24 * 60 * 60 * 1000
    );
    const result = mutator(state, now);
    const tmp = stateFile + '.' + process.pid + '.' + randomUUID().slice(0, 8) + '.tmp';
    fs.writeFileSync(tmp, JSON.stringify(state));
    replaceFileWith(tmp, stateFile);
    return result;
  } finally {
    try { fs.rmSync(lock, { recursive: true, force: true }); } catch {}
  }
}

function updateAllocation(token) {
  mutateSlotState((state, now) => {
    const a = state.allocations.find((x) => x.token === token);
    if (a) a.updatedAt = now;
    return null;
  });
}

async function acquireReservation(need, globalMax, label) {
  const token = process.pid + '-' + randomUUID();
  const waitStart = Date.now();
  let announced = false;
  while (true) {
    const r = mutateSlotState((state, now) => {
      const used = state.allocations.reduce((sum, a) => sum + Number(a.count || 0), 0);
      if (used + need <= globalMax) {
        state.allocations.push({ token, pid: process.pid, count: need, createdAt: now, updatedAt: now, label });
        return { ok: true, usedBefore: used, usedAfter: used + need };
      }
      return { ok: false, used, free: Math.max(0, globalMax - used) };
    });
    if (r.ok) {
      const heartbeat = setInterval(() => {
        try { updateAllocation(token); } catch {}
      }, 10000);
      if (heartbeat.unref) heartbeat.unref();
      return { token, need, heartbeat, usedBefore: r.usedBefore, usedAfter: r.usedAfter, queueWaitMs: Date.now() - waitStart };
    }
    if (!announced) {
      console.log(`[render] waiting for global render slots: ${r.used}/${globalMax} in use, need ${need}; this job will start automatically when slots free.`);
      announced = true;
    }
    await sleep(220 + Math.floor(Math.random() * 250));
  }
}

function releaseReservation(reservation) {
  if (!reservation) return;
  if (reservation.heartbeat) clearInterval(reservation.heartbeat);
  if (heldReservation && heldReservation.token === reservation.token) heldReservation = null;
  try {
    mutateSlotState((state) => {
      state.allocations = state.allocations.filter((a) => a.token !== reservation.token);
      return null;
    });
  } catch (e) {
    console.error('[render] warning: could not release render slot:', e.message);
  }
}

function killTree(pid) {
  if (!Number.isInteger(pid) || pid <= 0) return;
  try {
    if (process.platform === 'win32') {
      spawnSync('taskkill', ['/pid', String(pid), '/T', '/F'], { stdio: 'ignore', windowsHide: true, timeout: 15000 });
    } else {
      try { process.kill(-pid, 'SIGKILL'); } catch { try { process.kill(pid, 'SIGKILL'); } catch {} }
    }
  } catch {}
}

function installParentLifecycle() {
  for (const [sig, code] of [['SIGINT', 130], ['SIGTERM', 143], ['SIGBREAK', 149]]) {
    try {
      process.on(sig, () => {
        if (interrupted) return;
        interrupted = true;
        for (const pid of activeChildPids) killTree(pid);
        if (heldReservation) releaseReservation(heldReservation);
        process.exit(code);
      });
    } catch {}
  }
  process.on('exit', () => {
    if (heldReservation) {
      try {
        const r = heldReservation;
        if (r.heartbeat) clearInterval(r.heartbeat);
        mutateSlotState((state) => { state.allocations = state.allocations.filter((a) => a.token !== r.token); return null; });
      } catch {}
    }
  });
}

// ---------------------------------------------------------------------------
// Parent-side worker runner and attempt reporting.
// ---------------------------------------------------------------------------

function runWorkerProcess(task, workerIndex, meta) {
  const taskFile = path.join(meta.attemptDir, `task-w${workerIndex}.json`);
  writeJson(taskFile, task);
  const logFile = path.join(meta.logDir, `attempt-${meta.attemptNo}-w${workerIndex}.log`);
  ensureDir(meta.logDir);
  return new Promise((resolve) => {
    const started = Date.now();
    const child = spawn(process.execPath, [SCRIPT_PATH, '--worker-task', taskFile], {
      stdio: ['ignore', 'pipe', 'pipe'],
      windowsHide: true,
    });
    if (child.pid) activeChildPids.add(child.pid);
    let settled = false;
    let timedOut = false;
    let outBuf = '';
    let errTail = '';
    let stdoutTail = '';
    const events = [];
    const finish = (code, signal, spawnError) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (child.pid) activeChildPids.delete(child.pid);
      if (outBuf.trim()) {
        for (const line of outBuf.split(/\r?\n/)) if (line.trim()) stdoutTail += line + '\n';
      }
      const errorEvent = [...events].reverse().find((e) => e && e.type === 'error') || null;
      const resultEvent = [...events].reverse().find((e) => e && e.type === 'result') || null;
      let errorCode = null;
      let errorMessage = null;
      if (spawnError) { errorCode = 'spawn-error'; errorMessage = String(spawnError.message || spawnError); }
      else if (timedOut) { errorCode = 'timeout'; errorMessage = `worker exceeded ${meta.timeoutMs} ms`; }
      else if (errorEvent) { errorCode = errorEvent.code || 'worker-error'; errorMessage = errorEvent.message || null; }
      else if (code !== 0) { errorCode = 'worker-exit'; errorMessage = `worker exited with code ${code}`; }
      else if (!resultEvent) { errorCode = 'worker-result-missing'; errorMessage = 'worker exited 0 without a result event'; }
      resolve({
        workerIndex,
        pid: child.pid || null,
        exitCode: code === null || code === undefined ? null : code,
        signal: signal || null,
        timedOut,
        errorCode,
        errorMessage,
        adapter: (resultEvent && resultEvent.adapter) || (errorEvent && errorEvent.adapter) || null,
        framesReported: resultEvent ? Number(resultEvent.frames || 0) : null,
        durationMs: Date.now() - started,
        stderrTail: errTail.slice(-4000),
        stdoutTail: stdoutTail.slice(-2000),
      });
    };
    const timer = setTimeout(() => {
      timedOut = true;
      killTree(child.pid);
    }, meta.timeoutMs);
    child.stdout.on('data', (chunk) => {
      const text = chunk.toString();
      try { fs.appendFileSync(logFile, text); } catch {}
      stdoutTail = (stdoutTail + text).slice(-12000);
      outBuf += text;
      let nl;
      while ((nl = outBuf.indexOf('\n')) >= 0) {
        const line = outBuf.slice(0, nl).replace(/\r$/, '');
        outBuf = outBuf.slice(nl + 1);
        if (line.startsWith(EVENT_PREFIX)) {
          try {
            const ev = JSON.parse(line.slice(EVENT_PREFIX.length));
            events.push(ev);
            if (meta.onEvent) { try { meta.onEvent(ev, workerIndex); } catch {} }
          } catch {}
        }
      }
    });
    child.stderr.on('data', (chunk) => {
      const text = chunk.toString();
      try { fs.appendFileSync(logFile, text); } catch {}
      errTail = (errTail + text).slice(-12000);
    });
    child.on('error', (err) => finish(-2, null, err));
    child.on('close', (code, signal) => finish(code, signal, null));
  });
}

function strategySummary(s) {
  return `${s.gpu}${s.altFlags ? '+altflags' : ''} x${s.workers}`;
}

// ---------------------------------------------------------------------------
// Main orchestrated renderer.
// ---------------------------------------------------------------------------

const HELP = `render_html_frames.mjs — deterministic HTML/Canvas frame renderer (v1.18.0)

Usage:
  node render_html_frames.mjs --html file.html --out outdir --fps 30 --frames N [options]

Defaults (v1.18.0):
  --workers 4             independent Node+Chrome worker processes per invocation
  --gpu auto              prefer NVIDIA via --force_high_performance_gpu; retry with
                          reduced workers / alternate flags; finally fall back to the
                          default Chrome adapter (Intel on this machine)
  --worker-timeout-ms     per-worker timeout, default 1800000 (30 min)
  --report FILE           attempt log JSON; default <out>/../.runtime/render-report-*.json

All render invocations share a cross-process global cap of 16 live render workers
(override only for isolated tests: HANZI_RENDER_GLOBAL_MAX / HANZI_RENDER_SLOT_DIR).

Frame options:
  --start N               first frame index (default 0)
  --duration SEC          alternative to --frames (frames = round(SEC * fps))
  --hook NAME             default setTime; may use renderAt
  --ready VAR             ready promise name; otherwise auto-detect filmReady/overlayReady/vfxReady/renderReady
  --format jpeg|png       default jpeg
  --quality N             JPEG quality, default 96
  --transparent           transparent screenshots (use with --format png)
  --width N --height N    default 1920x1080
  --chrome PATH           Chrome/Chromium executable (or CHROME_PATH)
  --prefix P              frame name prefix, default f_
  --gpu auto|nvidia|intel default auto; auto/nvidia prefer NVIDIA, intel = never force dGPU
  --port N                manual CDP port; only allowed with --workers 1
  --profile-dir DIR       manual Chrome profile; only allowed with --workers 1
  --workers N             default 4; must not exceed the global 16-worker limit
  --help                  show this help

Every attempt is also printed and written to the JSON report. Successful frames are staged
and committed atomically at the end; mixed GPU/CPU antialiasing differences are accepted.
`;

async function main(argv) {
  const args = parseArgs(argv);
  if (args.help) {
    console.log(HELP);
    return 0;
  }
  if (!args.html || !args.out) {
    console.error('Missing --html or --out. Use --help for usage.');
    return 2;
  }

  const fps = Number(args.fps === undefined || args.fps === true ? 30 : args.fps);
  if (!Number.isFinite(fps) || fps <= 0) throw new Error('--fps must be > 0');
  const width = positiveInt(args.width, '--width', 1920);
  const height = positiveInt(args.height, '--height', 1080);
  const start = nonNegativeInt(args.start, '--start', 0);
  let frames;
  if (args.frames !== undefined) frames = positiveInt(args.frames, '--frames');
  else if (args.duration !== undefined) {
    const dur = Number(args.duration);
    if (!Number.isFinite(dur) || dur <= 0) throw new Error('--duration must be > 0');
    frames = Math.round(dur * fps);
    if (frames <= 0) throw new Error('--duration too small for --fps');
  } else {
    console.error('Give --frames N or --duration seconds. Use --help for usage.');
    return 2;
  }
  const prefix = String(args.prefix === undefined || args.prefix === true ? 'f_' : args.prefix);
  const hook = String(args.hook === undefined || args.hook === true ? 'setTime' : args.hook);
  const quality = Number(args.quality === undefined || args.quality === true ? 96 : args.quality);
  if (!Number.isFinite(quality) || quality < 0 || quality > 100) throw new Error('--quality must be 0..100');
  const format = args.format === 'png' ? 'png' : 'jpeg';
  if (args.format !== undefined && args.format !== true && !['jpeg', 'png'].includes(String(args.format))) throw new Error('--format must be jpeg or png');
  const transparent = !!args.transparent;
  const workers = positiveInt(args.workers, '--workers', DEFAULTS.workers);
  const gpuPolicy = normalizeGpu(args.gpu);
  const workerTimeoutMs = positiveInt(args['worker-timeout-ms'], '--worker-timeout-ms', DEFAULTS.workerTimeoutMs);
  const globalMax = positiveInt(process.env.HANZI_RENDER_GLOBAL_MAX, 'HANZI_RENDER_GLOBAL_MAX', DEFAULTS.globalMax);
  if (workers > globalMax) throw new Error(`--workers (${workers}) exceeds the global maximum of ${globalMax}`);
  if (workers > 1 && (args.port !== undefined || args['profile-dir'] !== undefined)) {
    throw new Error('--port and --profile-dir are manual single-instance options; use --workers 1 with them');
  }
  const html = path.resolve(String(args.html));
  if (!fs.existsSync(html)) throw new Error('HTML not found: ' + html);
  const outDir = path.resolve(String(args.out));
  ensureDir(outDir);

  const indices = Array.from({ length: frames }, (_, i) => start + i);
  const reserveCount = Math.min(workers, indices.length);
  const runtimeDir = path.join(path.dirname(outDir), '.runtime');
  const runRoot = path.join(runtimeDir, `render-${process.pid}-${Date.now().toString(36)}-${randomUUID().slice(0, 8)}`);
  const committedDir = path.join(runRoot, 'committed');
  const logDir = path.join(runRoot, 'logs');
  ensureDir(committedDir);
  ensureDir(logDir);

  const reportPath = args.report && args.report !== true
    ? path.resolve(String(args.report))
    : path.join(runtimeDir, `render-report-${new Date().toISOString().replace(/[:.]/g, '-')}-${process.pid}.json`);
  const startedMs = Date.now();
  const report = {
    version: 1,
    script: 'render_html_frames.mjs',
    rendererVersion: '1.18.0',
    startedAt: new Date(startedMs).toISOString(),
    finishedAt: null,
    durationMs: null,
    config: {
      html, out: outDir, fps, start, frames, width, height, hook, ready: args.ready && args.ready !== true ? String(args.ready) : null,
      format, quality, transparent, prefix, chrome: args.chrome && args.chrome !== true ? String(args.chrome) : null,
      workers, gpu: gpuPolicy, workerTimeoutMs, globalMax,
    },
    queueWaitMs: null,
    reservation: null,
    attempts: [],
    skippedAttempts: [],
    status: 'running',
    framesRequested: frames,
    framesCompleted: 0,
    framesWrittenToOutput: null,
    missingFrames: [],
    fallbackUsed: false,
    finalGpuMode: null,
    finalAdapters: [],
  };
  writeJson(reportPath, report);

  let reservation = null;
  let finalCode = 1;
  let remaining = indices.slice();
  try {
    installParentLifecycle();
    console.log(`[render] ${frames} frame(s) -> ${outDir} | requested workers=${workers} gpu=${gpuPolicy} | global cap=${globalMax}`);
    reservation = await acquireReservation(reserveCount, globalMax, `render:${path.basename(outDir)}`);
    if (interrupted) return 130;
    heldReservation = reservation;
    report.queueWaitMs = reservation.queueWaitMs;
    report.reservation = { slots: reservation.need, globalMax, waitedMs: reservation.queueWaitMs };

    const strategies = buildStrategies(workers, gpuPolicy);
    let attemptNo = 0;
    let skipNvidia = false;
    while (remaining.length > 0 && attemptNo < strategies.length) {
      const strategy = strategies[attemptNo++];
      if (skipNvidia && strategy.gpu === 'nvidia') {
        report.skippedAttempts.push({ strategy: strategy.label, reason: 'nvidia-unavailable-or-unusable' });
        continue;
      }
      const workersUsed = Math.max(1, Math.min(strategy.workers, remaining.length, globalMax));
      const attemptNoLocal = attemptNo;
      const attemptDir = path.join(runRoot, `attempt-${attemptNoLocal}`);
      ensureDir(attemptDir);
      const attempt = {
        attempt: attemptNoLocal,
        strategy: strategy.label,
        summary: strategySummary(strategy),
        gpuMode: strategy.gpu,
        extraArgs: strategy.extraArgs,
        workersPlanned: strategy.workers,
        workersUsed,
        framesRequested: remaining.length,
        frameIndicesSample: remaining.length <= 12 ? remaining.slice() : [remaining[0], remaining[remaining.length - 1]],
        startedAt: new Date().toISOString(),
        durationMs: null,
        ok: false,
        framesValidated: 0,
        missing: remaining.length,
        workerResults: [],
      };
      report.attempts.push(attempt);
      writeJson(reportPath, report);
      console.log(`[render] attempt ${attemptNoLocal}/${strategies.length}: ${strategySummary(strategy)} | ${remaining.length} frame(s) | ${strategy.extraArgs.join(' ') || 'default Chrome flags'}`);

      const assignments = splitEven(remaining, workersUsed);
      const progressByWorker = assignments.map(() => 0);
      let lastQuarter = 0;
      const totalAttemptFrames = remaining.length;
      const onEvent = (ev, wi) => {
        if (ev && ev.type === 'progress') {
          progressByWorker[wi] = Number(ev.done || 0);
          const done = progressByWorker.reduce((a, b) => a + b, 0);
          const quarter = Math.floor(done / totalAttemptFrames * 4);
          if (quarter > lastQuarter && quarter < 4) {
            lastQuarter = quarter;
            console.log(`[render] attempt ${attemptNoLocal} progress: ${done}/${totalAttemptFrames} frame(s)`);
          }
        }
      };
      const tasks = assignments.map((workerIndices, wi) => ({
        html,
        out: path.join(attemptDir, `w${wi}`),
        indices: workerIndices,
        fps, width, height, hook, readyVar: report.config.ready,
        prefix, format, quality, transparent,
        chromePath: report.config.chrome,
        gpuMode: strategy.gpu,
        extraArgs: strategy.extraArgs,
        profileDir: args['profile-dir'] && args['profile-dir'] !== true ? path.resolve(String(args['profile-dir'])) : path.join(runRoot, 'profiles', `a${attemptNoLocal}-w${wi}-${randomUUID().slice(0, 8)}`),
        removeProfile: !(args['profile-dir'] && args['profile-dir'] !== true),
        port: args.port && args.port !== true ? positiveInt(args.port, '--port') : undefined,
      }));
      for (const t of tasks) ensureDir(t.out);

      const tStart = Date.now();
      const workerResults = await Promise.all(tasks.map((task, wi) => runWorkerProcess(task, wi, {
        attemptNo: attemptNoLocal, attemptDir, logDir, timeoutMs: workerTimeoutMs, onEvent,
      })));
      attempt.durationMs = Date.now() - tStart;
      attempt.workerResults = workerResults;

      let newlyValid = 0;
      const stillMissing = [];
      for (let wi = 0; wi < assignments.length; wi++) {
        for (const idx of assignments[wi]) {
          const name = frameName(prefix, idx, format);
          const src = path.join(tasks[wi].out, name);
          if (isValidFrame(src, format)) {
            moveFile(src, path.join(committedDir, name));
            newlyValid++;
          } else {
            stillMissing.push(idx);
          }
        }
      }
      attempt.framesValidated = newlyValid;
      attempt.missing = stillMissing.length;
      attempt.ok = stillMissing.length === 0;
      report.framesCompleted += newlyValid;
      report.missingFrames = stillMissing.slice(0, 100);
      remaining = stillMissing;

      const adapters = [...new Set(workerResults.map((r) => r.adapter).filter(Boolean))];
      attempt.adapters = adapters;
      const failedWorkers = workerResults.filter((r) => r.exitCode !== 0 || r.timedOut || r.errorCode || r.framesReported === null);
      attempt.failedWorkers = failedWorkers.map((r) => ({ workerIndex: r.workerIndex, errorCode: r.errorCode, errorMessage: r.errorMessage, timedOut: r.timedOut }));
      console.log(`[render] attempt ${attemptNoLocal} ${attempt.ok ? 'OK' : 'INCOMPLETE'}: valid ${newlyValid}/${totalAttemptFrames}; missing ${stillMissing.length}; elapsed ${(attempt.durationMs / 1000).toFixed(1)}s${adapters.length ? '; adapter=' + adapters.join(' | ') : ''}`);
      for (const fw of failedWorkers) {
        console.log(`[render]   worker ${fw.workerIndex} failed: ${fw.errorCode || 'unknown'}${fw.errorMessage ? ' — ' + fw.errorMessage : ''}`);
      }
      // If every worker failed during NVIDIA launch/probe and nothing was rendered, skip the remaining NVIDIA retries and go straight to the default adapter.
      if (newlyValid === 0 && failedWorkers.length > 0 && failedWorkers.every((r) => r.errorCode && r.errorCode.startsWith('gpu-'))) {
        skipNvidia = true;
        console.log('[render] NVIDIA path unavailable/failed during GPU initialization; remaining NVIDIA strategies will be skipped.');
      }
      writeJson(reportPath, report);
    }

    const lastOkAttempt = [...report.attempts].reverse().find((a) => a.ok) || report.attempts[report.attempts.length - 1] || null;
    report.finalGpuMode = lastOkAttempt ? lastOkAttempt.gpuMode : null;
    report.finalAdapters = lastOkAttempt && lastOkAttempt.adapters ? lastOkAttempt.adapters : [];
    report.fallbackUsed = remaining.length === 0 && report.finalGpuMode === 'intel' && report.attempts.some((a) => a.gpuMode === 'nvidia');

    if (remaining.length === 0) {
      // All requested frames are validated in staging; commit them to --out together.
      let committed = 0;
      for (const idx of indices) {
        const name = frameName(prefix, idx, format);
        const src = path.join(committedDir, name);
        if (!isValidFrame(src, format)) throw new Error('staged frame missing/invalid at commit: ' + name);
        moveFile(src, path.join(outDir, name));
        committed++;
      }
      report.framesCompleted = committed;
      report.framesWrittenToOutput = committed;
      report.missingFrames = [];
      report.status = 'ok';
      report.finishedAt = new Date().toISOString();
      report.durationMs = Date.now() - startedMs;
      writeJson(reportPath, report);
      console.log(`[render] DONE ${committed}/${frames} frame(s) in ${(report.durationMs / 1000).toFixed(1)}s; gpu=${report.finalGpuMode || '?'}; adapter=${report.finalAdapters.join(' | ') || 'n/a'}; report=${reportPath}`);
      finalCode = 0;
    } else {
      report.status = 'failed';
      report.framesWrittenToOutput = 0; // output stays untouched until all frames validate
      report.missingFrames = remaining.slice(0, 100);
      report.finishedAt = new Date().toISOString();
      report.durationMs = Date.now() - startedMs;
      writeJson(reportPath, report);
      console.error(`[render] FAILED: ${remaining.length} frame(s) still missing after ${report.attempts.length} attempt(s). First missing: ${remaining.slice(0, 10).join(', ')}. See report: ${reportPath}`);
      finalCode = 1;
    }
  } catch (e) {
    report.status = 'failed';
    report.framesWrittenToOutput = 0;
    report.error = String(e && e.stack || e);
    report.finishedAt = new Date().toISOString();
    report.durationMs = Date.now() - startedMs;
    try { writeJson(reportPath, report); } catch {}
    console.error('[render] FAILED:', e && e.stack || e);
    finalCode = 1;
  } finally {
    if (reservation) releaseReservation(reservation);
    try { fs.rmSync(runRoot, { recursive: true, force: true, maxRetries: 4, retryDelay: 120 }); } catch {}
  }
  return finalCode;
}

const cliArgs = parseArgs(process.argv.slice(2));
if (cliArgs['worker-task']) {
  process.exitCode = await runWorkerTask(path.resolve(String(cliArgs['worker-task'])));
} else {
  let code = 1;
  try {
    code = await main(process.argv.slice(2));
  } catch (e) {
    console.error('[render] FAILED:', e && e.stack || e);
    code = 1;
  }
  process.exitCode = code;
}
