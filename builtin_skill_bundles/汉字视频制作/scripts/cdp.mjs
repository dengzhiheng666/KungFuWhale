// Tiny dependency-free Chrome DevTools Protocol helper for Node.js (>=22, built-in WebSocket/fetch).
// Portable Chrome discovery: CHROME_PATH env var, then common installation paths.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { existsSync } from 'node:fs';
import net from 'node:net';
import { randomUUID } from 'node:crypto';

function findChrome() {
  if (process.env.CHROME_PATH && existsSync(process.env.CHROME_PATH)) return process.env.CHROME_PATH;
  const cands = [
    'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
    'C:\\Program Files (x86)\\Google\\Chrome\\Application\\chrome.exe',
    path.join(process.env.LOCALAPPDATA || '', 'Google\\Chrome\\Application\\chrome.exe'),
    'C:\\Program Files\\Microsoft\\Edge\\Application\\msedge.exe',
    'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
    '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome',
    '/Applications/Chromium.app/Contents/MacOS/Chromium',
    '/usr/bin/google-chrome', '/usr/bin/chromium', '/usr/bin/chromium-browser', '/usr/bin/microsoft-edge',
  ];
  for (const p of cands) if (p && existsSync(p)) return p;
  return process.env.CHROME_PATH || cands[0];
}
export const CHROME = findChrome();

export class CDP {
  constructor(wsUrl) { this.wsUrl = wsUrl; this.id = 0; this.pending = new Map(); this.events = []; this.waiters = []; }
  async connect() {
    if (typeof WebSocket === 'undefined') throw new Error('Node.js >=22 is required (global WebSocket missing). Or use Playwright in your environment.');
    this.ws = new WebSocket(this.wsUrl);
    this.ws.addEventListener('message', ev => {
      const msg = JSON.parse(typeof ev.data === 'string' ? ev.data : Buffer.from(ev.data).toString());
      if (msg.id) {
        const p = this.pending.get(msg.id); if (!p) return;
        this.pending.delete(msg.id);
        if (msg.error) p.reject(new Error(msg.error.message + ' ' + JSON.stringify(msg.error.data || ''))); else p.resolve(msg.result);
      } else {
        this.events.push(msg);
        this.waiters = this.waiters.filter(w => { if (w.method === msg.method) { w.resolve(msg.params); return false; } return true; });
      }
    });
    await new Promise((res, rej) => { this.ws.addEventListener('open', res, { once: true }); this.ws.addEventListener('error', rej, { once: true }); });
    return this;
  }
  send(method, params = {}) {
    const id = ++this.id;
    return new Promise((resolve, reject) => { this.pending.set(id, { resolve, reject }); this.ws.send(JSON.stringify({ id, method, params })); });
  }
  waitEvent(method, timeoutMs = 30000) {
    const existing = this.events.find(e => e.method === method);
    if (existing) { this.events = this.events.filter(e => e !== existing); return Promise.resolve(existing.params); }
    return new Promise((resolve, reject) => {
      const wt = { method, resolve: (p) => { clearTimeout(tm); resolve(p); } };
      this.waiters.push(wt);
      const tm = setTimeout(() => { this.waiters = this.waiters.filter(w => w !== wt); reject(new Error('timeout waiting ' + method)); }, timeoutMs);
    });
  }
  async evaluate(expression, awaitPromise = true) {
    const r = await this.send('Runtime.evaluate', { expression, awaitPromise, returnByValue: true });
    if (r.exceptionDetails) throw new Error('JS exception: ' + JSON.stringify(r.exceptionDetails.exception?.description || r.exceptionDetails.text));
    return r.result?.value;
  }
  close() { try { this.ws.close(); } catch {} }
}

export function getFreePort(host = '127.0.0.1') {
  return new Promise((resolve, reject) => {
    const probe = net.createServer();
    probe.unref();
    probe.once('error', reject);
    probe.listen(0, host, () => {
      const { port } = probe.address();
      probe.close((err) => (err ? reject(err) : resolve(port)));
    });
  });
}

export async function launchChrome({ port, userDir, profileDir, extraArgs = [], width = 1920, height = 1080, chromePath } = {}) {
  const exe = chromePath || CHROME;
  if (!exe || !existsSync(exe)) throw new Error('Chrome/Chromium not found. Set CHROME_PATH env var to the executable path.');
  // No fixed debugging port: concurrent KFW sessions must be able to render at the same time.
  const actualPort = Number(port) > 0 ? Number(port) : await getFreePort();
  const base = profileDir
    ? path.resolve(String(profileDir))
    : (userDir ? (path.isAbsolute(String(userDir)) ? String(userDir) : path.join(os.tmpdir(), String(userDir))) : path.join(os.tmpdir(), 'hanzi-skill-chrome-' + process.pid + '-' + randomUUID()));
  fs.mkdirSync(base, { recursive: true });
  const args = [
    '--headless=new', `--remote-debugging-port=${actualPort}`, `--user-data-dir=${base}`,
    `--window-size=${width},${height}`, '--force-device-scale-factor=1', '--hide-scrollbars', '--mute-audio',
    '--no-first-run', '--no-default-browser-check', '--disable-extensions', '--allow-file-access-from-files',
    '--disable-background-timer-throttling', '--disable-renderer-backgrounding', '--disable-backgrounding-occluded-windows',
    '--disable-features=CalculateNativeWinOcclusion,TranslateUI', '--disable-dev-shm-usage', '--font-render-hinting=none',
    '--disable-smooth-scrolling', '--disable-component-update', '--disable-default-apps', ...(process.platform === 'linux' ? ['--no-sandbox'] : []), ...extraArgs, 'about:blank'
  ];
  const proc = spawn(exe, args, { stdio: ['ignore', 'ignore', 'ignore'] });
  let version = null;
  for (let i = 0; i < 150; i++) {
    try { const r = await fetch(`http://127.0.0.1:${actualPort}/json/version`); if (r.ok) { version = await r.json(); break; } } catch {}
    await new Promise(r => setTimeout(r, 120));
  }
  if (!version) { proc.kill(); throw new Error('Chrome did not start on port ' + actualPort); }
  return { proc, base, port: actualPort, version, exe };
}

export async function connectPage(port, { width = 1920, height = 1080, transparent = false } = {}) {
  let list = null;
  for (let i = 0; i < 30; i++) {
    try { const r = await fetch(`http://127.0.0.1:${port}/json/list`); list = await r.json(); if (list.some(t => t.type === 'page')) break; } catch {}
    await new Promise(r => setTimeout(r, 120));
  }
  const page = list && list.find(t => t.type === 'page');
  if (!page) throw new Error('no page target');
  const cdp = await new CDP(page.webSocketDebuggerUrl).connect();
  await cdp.send('Page.enable'); await cdp.send('Runtime.enable');
  await cdp.send('Emulation.setDeviceMetricsOverride', { width, height, deviceScaleFactor: 1, mobile: false });
  await cdp.send('Emulation.setVisibleSize', { width, height }).catch(() => {});
  if (transparent) await cdp.send('Emulation.setDefaultBackgroundColorOverride', { color: { r: 0, g: 0, b: 0, a: 0 } });
  return cdp;
}

export async function capture(cdp, format = 'jpeg', quality = 96) {
  const params = { format, fromSurface: true, captureBeyondViewport: false };
  if (format === 'jpeg') params.quality = quality;
  const r = await cdp.send('Page.captureScreenshot', params);
  return Buffer.from(r.data, 'base64');
}
