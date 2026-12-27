#!/usr/bin/env node
// Generic deterministic HTML/Canvas -> frame sequence renderer using headless Chrome + CDP.
// Usage:
//   node render_html_frames.mjs --html stage/film.html --out frames --fps 30 --frames 450 --hook setTime
//   node render_html_frames.mjs --html vfx/vfx.html --out vfx/frames --fps 30 --duration 6.7 --hook renderAt --prefix v_
// Options: --start N (first frame index, default 0), --ready VAR, --format jpeg|png, --quality 96,
//          --transparent, --width 1920 --height 1080 --chrome PATH, --prefix f_,
//          --profile-dir DIR (auto: unique under <out>/../.runtime), --port N (auto: free port)
// Parallel-safe by default: each invocation gets its own free CDP port and Chrome profile.
import { launchChrome, connectPage } from './cdp.mjs';
import { pathToFileURL } from 'node:url';
import fs from 'node:fs';
import path from 'node:path';
import { randomUUID } from 'node:crypto';

function parseArgs(argv) {
  const a = {}; for (let i = 0; i < argv.length; i++) { const k = argv[i]; if (!k.startsWith('--')) continue; const n = argv[i + 1]; if (n !== undefined && !n.startsWith('--')) { a[k.slice(2)] = n; i++; } else a[k.slice(2)] = true; } return a;
}
const args = parseArgs(process.argv.slice(2));
if (args.help || !args.html || !args.out) { console.log('Usage: node render_html_frames.mjs --html file.html --out outdir [--fps 30 --frames N | --duration sec] [--start N] [--hook setTime] [--ready name] [--format jpeg|png] [--quality 96] [--transparent] [--width 1920 --height 1080] [--prefix f_]'); process.exit(args.help ? 0 : 2); }
const fps = Number(args.fps || 30), width = Number(args.width || 1920), height = Number(args.height || 1080);
const start = Number(args.start || 0);
const frames = args.frames !== undefined ? Number(args.frames) : Math.round(Number(args.duration || 0) * fps);
if (!frames || !isFinite(frames) || frames <= 0) { console.error('Give --frames N or --duration seconds'); process.exit(2); }
const hook = String(args.hook || 'setTime'), prefix = String(args.prefix || 'f_'), quality = Number(args.quality || 96);
const format = args.format === 'png' ? 'png' : 'jpeg', transparent = !!args.transparent, readyVar = args.ready ? String(args.ready) : null;
const html = path.resolve(String(args.html)), outDir = path.resolve(String(args.out));
fs.mkdirSync(outDir, { recursive: true });
const port = args.port ? Number(args.port) : undefined;
const ownsProfile = !args['profile-dir'];
const profileDir = ownsProfile
  ? path.join(path.dirname(outDir), '.runtime', 'chrome-render-' + process.pid + '-' + randomUUID())
  : path.resolve(String(args['profile-dir']));
const chrome = await launchChrome({ port, profileDir, width, height, chromePath: args.chrome ? String(args.chrome) : undefined });
let cdp, failed = false;
try {
  cdp = await connectPage(chrome.port, { width, height, transparent });
  cdp.events = [];
  const loaded = cdp.waitEvent('Page.loadEventFired', 60000);
  await cdp.send('Page.navigate', { url: pathToFileURL(html).href }); await loaded;
  // Wait for the page's ready promise if present; otherwise fall back to document.fonts.ready + a tick.
  if (readyVar) {
    const r = await cdp.evaluate(`(async()=>{try{const v=window[${JSON.stringify(readyVar)}]; if(v===undefined)return {ok:false,error:'missing ready var'}; const x=await v; return {ok:x!==false,value:String(x)};}catch(e){return {ok:false,error:String(e&&e.stack||e)}}})()`, true);
    console.log('ready', readyVar, JSON.stringify(r)); if (!r || !r.ok) throw new Error('ready promise failed');
  } else {
    const r = await cdp.evaluate(`(async()=>{const names=['filmReady','overlayReady','vfxReady','renderReady']; let found=null; for(let i=0;i<300;i++){found=names.find(n=>window[n]!==undefined); if(found)break; await new Promise(r=>setTimeout(r,100));} if(found){try{const v=await window[found]; return {ok:v!==false,ready:found,value:String(v)};}catch(e){return {ok:false,ready:found,error:String(e&&e.stack||e)}}} await new Promise(r=>setTimeout(r,500)); return {ok:true,ready:'none(fonts.ready)'};})()`, true);
    console.log('ready', JSON.stringify(r)); if (!r || !r.ok) throw new Error('page ready promise failed');
  }
  const err = await cdp.evaluate('window.vfxError || window.filmError || window.renderError || null', true).catch(() => null);
  if (err) console.log('page reported error:', String(err));
  const t0 = Date.now();
  for (let i = 0; i < frames; i++) {
    const idx = start + i, t = idx / fps;
    // two rAF to let layout/fonts/paint settle; every state must be computed from the time argument (deterministic)
    await cdp.evaluate(`(window[${JSON.stringify(hook)}](${t}), new Promise(res=>requestAnimationFrame(()=>requestAnimationFrame(()=>res(true)))))`, true);
    const r = await cdp.send('Page.captureScreenshot', { format, ...(format === 'jpeg' ? { quality } : {}), fromSurface: true, captureBeyondViewport: false });
    fs.writeFileSync(path.join(outDir, prefix + String(idx).padStart(4, '0') + (format === 'png' ? '.png' : '.jpg')), Buffer.from(r.data, 'base64'));
    if (i % 20 === 0 || i === frames - 1) console.log(`${path.basename(html)} ${i + 1} / ${frames}  t=${t.toFixed(3)}  elapsed=${((Date.now() - t0) / 1000).toFixed(1)}s`);
  }
  console.log('DONE', frames, 'frames ->', outDir);
  await cdp.send('Browser.close').catch(() => {});
} catch (e) { failed = true; console.error('RENDER FAILED:', e && e.stack || e); process.exitCode = 1; }
finally {
  try { cdp && cdp.close(); } catch {}
  await new Promise(r => setTimeout(r, 200));
  try { chrome.proc.kill(); } catch {}
  if (ownsProfile) await new Promise(r => setTimeout(r, 150));
  if (ownsProfile) { try { fs.rmSync(profileDir, { recursive: true, force: true, maxRetries: 4, retryDelay: 120 }); } catch {} }
}
if (failed) process.exitCode = 1;
