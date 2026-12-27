#!/usr/bin/env node
// check_stroke_glyph.mjs — pre-render gate for stroke-order glyphs (skill v1.17.0).
//
// Catches the two bugs found in 汉字「宸」(2026-12-23):
//   1) upside-down stroke glyph  (Makemeahanzi y-UP data drawn in SVG y-DOWN without a flip)
//   2) hollow outline strokes    (fill:none + thick stroke instead of a solid fill)
//
// What it does (real headless-Chrome render, not source regex):
//   - loads --html, waits for the stage ready promise, calls window.setTime(--time) (the moment AFTER
//     the stroke-order animation has finished)
//   - matches every stroke path from --data (strokes[]) against the rendered <path d> inside --selector
//   - DOM check: each stroke must have a visible path with a solid fill (not fill:none / transparent)
//   - pixel check: screenshots the SVG and compares it against a reference mask built from the same
//     strokes (flipped into SVG space, solid filled): IoU must be >= --min-iou; also computes the IoU
//     against a vertically flipped reference to diagnose upside-down glyphs, and ink coverage to
//     diagnose hollow outlines.
//
// Usage:
//   node check_stroke_glyph.mjs --html 宸/video/stage/index.html \
//        --data 宸/video/stage/assets/chen_strokes.js --time 30 \
//        --out 宸/logs/stroke_glyph_check.json [--selector "#stroke-svg"] [--min-iou 0.80] [--screenshot out.png]
// Options: --ready filmReady | --width 1920 --height 1080 | --baseline 900 | --chrome PATH | --keep-profile
// Exit codes: 0 = PASS, 1 = glyph gate failed, 2 = invocation/browser error.
import { launchChrome, connectPage } from './cdp.mjs';
import { pathToFileURL } from 'node:url';
import fs from 'node:fs';
import path from 'node:path';
import { randomUUID } from 'node:crypto';

function parseArgs(argv) {
  const a = {};
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (!k.startsWith('--')) continue;
    const n = argv[i + 1];
    if (n !== undefined && !n.startsWith('--')) { a[k.slice(2)] = n; i++; } else a[k.slice(2)] = true;
  }
  return a;
}
function usage() {
  console.log('Usage: node check_stroke_glyph.mjs --html stage/index.html --data strokes.json|strokes.js --time <seconds after strokes finished> [--out logs/stroke_glyph_check.json] [--selector "#stroke-svg"] [--min-iou 0.80] [--screenshot shot.png] [--ready filmReady] [--width 1920 --height 1080] [--baseline 900] [--chrome PATH]');
}
const args = parseArgs(process.argv.slice(2));
if (args.help || !args.html || !args.data || args.time === undefined) { usage(); process.exit(args.help ? 0 : 2); }

const htmlAbs = path.resolve(String(args.html));
const dataAbs = path.resolve(String(args.data));
if (!fs.existsSync(htmlAbs)) { console.error('HTML not found:', htmlAbs); process.exit(2); }
if (!fs.existsSync(dataAbs)) { console.error('data not found:', dataAbs); process.exit(2); }
const time = Number(args.time);
if (!Number.isFinite(time)) { console.error('--time must be a number (seconds)'); process.exit(2); }
const selector = String(args.selector || '#stroke-svg');
const minIou = Number(args['min-iou'] || 0.80);
const baseline = Number(args.baseline || 900);
const width = Number(args.width || 1920), height = Number(args.height || 1080);
const readyVar = String(args.ready || 'filmReady');
const outPath = args.out ? path.resolve(String(args.out)) : '';
const shotPath = args.screenshot ? path.resolve(String(args.screenshot)) : (outPath ? outPath.replace(/\.json$/i, '') + '.png' : '');

function loadStrokes(p) {
  let txt = fs.readFileSync(p, 'utf8').trim();
  let jsonText = txt;
  if (!jsonText.startsWith('{')) {
    const a = txt.indexOf('{'), b = txt.lastIndexOf('}');
    if (a < 0 || b <= a) throw new Error('cannot find JSON object in ' + p);
    jsonText = txt.slice(a, b + 1);
  }
  const data = JSON.parse(jsonText);
  if (!Array.isArray(data.strokes) || !data.strokes.length) throw new Error('data.strokes[] missing in ' + p);
  return data;
}
let data;
try { data = loadStrokes(dataAbs); } catch (e) { console.error('bad --data:', e.message); process.exit(2); }
const strokes = data.strokes;

const report = {
  ok: false, html: htmlAbs, data: dataAbs, time, selector, baseline,
  stroke_count: strokes.length, matched_paths: 0,
  missing_strokes: [], hollow_strokes: [], solid_strokes: [],
  metrics: {}, min_iou: minIou, screenshot: shotPath || null, errors: [], warnings: [],
};

// ---- launch headless Chrome (isolated profile inside the workspace, auto-removed) ----
const runtimeRoot = path.join(path.dirname(outPath || path.join(path.dirname(htmlAbs), 'x')), '.stroke-gate-runtime');
const profileDir = path.join(runtimeRoot, 'p-' + process.pid + '-' + randomUUID());
let chrome = null, cdp = null, failed = false;
try {
  chrome = await launchChrome({ profileDir, width, height, chromePath: args.chrome ? String(args.chrome) : undefined });
  cdp = await connectPage(chrome.port, { width, height });
  cdp.events = [];
  const loaded = cdp.waitEvent('Page.loadEventFired', 60000);
  await cdp.send('Page.navigate', { url: pathToFileURL(htmlAbs).href });
  await loaded;
  const readyRes = await cdp.evaluate(`(async()=>{try{const v=window[${JSON.stringify(readyVar)}]; if(v===undefined)return {ok:true,ready:'none'}; const x=await v; return {ok:x!==false,ready:${JSON.stringify(readyVar)}};}catch(e){return {ok:false,error:String(e&&e.stack||e)}}})()`, true);
  if (!readyRes || !readyRes.ok) throw new Error('page ready promise failed: ' + JSON.stringify(readyRes));

  // ---- 1) set time, locate SVG, match stroke paths, DOM solid-fill check ----
  const prepExpr = `(async () => {
    const sel = ${JSON.stringify(selector)};
    const strokes = ${JSON.stringify(strokes)};
    const t = ${JSON.stringify(time)};
    const hasSetTime = typeof window.setTime === 'function';
    if (hasSetTime) window.setTime(t);
    await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r)));
    const svg = document.querySelector(sel);
    if (!svg) return { ok: false, error: 'svg-not-found', selector: sel };
    try { svg.scrollIntoView({ block: 'center', inline: 'center' }); } catch (e) {}
    await new Promise(r => requestAnimationFrame(r));
    const rect = svg.getBoundingClientRect();
    const vb = svg.viewBox && svg.viewBox.baseVal ? svg.viewBox.baseVal : { x: 0, y: 0, width: 1024, height: 1024 };
    const norm = s => String(s || '').replace(/\\s+/g, '');
    const paths = Array.from(svg.querySelectorAll('path')).map(p => {
      const cs = getComputedStyle(p);
      return { d: norm(p.getAttribute('d')), fill: cs.fill, fillOpacity: parseFloat(cs.fillOpacity || '1'), display: cs.display, visibility: cs.visibility, opacity: parseFloat(cs.opacity || '1') };
    });
    const byD = new Map();
    paths.forEach(p => { if (!byD.has(p.d)) byD.set(p.d, []); byD.get(p.d).push(p); });
    let matched = 0; const missing = []; const hollow = []; const solid = [];
    const isSolid = p => p.display !== 'none' && p.visibility !== 'hidden' && p.opacity > 0.5 && p.fill !== 'none' && !/rgba\\([^)]*,\\s*0\\)/.test(p.fill) && p.fillOpacity > 0.3;
    strokes.forEach((d, i) => {
      const list = byD.get(norm(d)) || [];
      if (!list.length) { missing.push(i + 1); return; }
      matched++;
      if (list.some(isSolid)) solid.push(i + 1); else hollow.push(i + 1);
    });
    return { ok: true, hasSetTime, selector: sel,
      rect: { x: rect.x, y: rect.y, w: rect.width, h: rect.height },
      viewBox: { x: vb.x, y: vb.y, w: vb.width, h: vb.height },
      matched, missing, hollow, solid, pathCount: paths.length, strokeCount: strokes.length };
  })()`;
  const prep = await cdp.evaluate(prepExpr, true);
  if (!prep || !prep.ok) {
    report.errors.push({ code: 'svg-not-found', detail: 'selector ' + selector + ' not found at t=' + time });
  } else {
    if (!prep.hasSetTime) report.warnings.push('no-setTime-hook');
    report.matched_paths = prep.matched;
    report.missing_strokes = prep.missing;
    report.hollow_strokes = prep.hollow;
    report.solid_strokes = prep.solid;
    report.viewBox = prep.viewBox;
    if (prep.missing.length) report.errors.push({ code: 'stroke-paths-missing', detail: 'strokes not found as <path d> in ' + selector + ': ' + prep.missing.join(',') });
    if (prep.hollow.length) report.errors.push({ code: 'hollow-fill-none', detail: 'strokes have no visible solid-filled path (fill:none or transparent): ' + prep.hollow.join(',') });
    if (prep.rect.w < 20 || prep.rect.h < 20) report.errors.push({ code: 'svg-not-visible', detail: 'svg rect too small: ' + JSON.stringify(prep.rect) });

    // ---- 2) screenshot the SVG and compare against a reference mask ----
    const shot = await cdp.send('Page.captureScreenshot', { format: 'png', fromSurface: true, captureBeyondViewport: false,
      clip: { x: prep.rect.x, y: prep.rect.y, width: prep.rect.w, height: prep.rect.h, scale: 1 } });
    if (shotPath) { fs.mkdirSync(path.dirname(shotPath), { recursive: true }); fs.writeFileSync(shotPath, Buffer.from(shot.data, 'base64')); }
    const cmpExpr = `(async () => {
      const b64 = ${JSON.stringify(shot.data)};
      const strokes = ${JSON.stringify(strokes)};
      const vb = ${JSON.stringify(prep.viewBox)};
      const baseline = ${JSON.stringify(baseline)};
      const img = new Image();
      img.src = 'data:image/png;base64,' + b64;
      await img.decode();
      const W = img.naturalWidth, H = img.naturalHeight;
      const c = document.createElement('canvas'); c.width = W; c.height = H;
      const ctx = c.getContext('2d', { willReadFrequently: true });
      ctx.drawImage(img, 0, 0);
      const sd = ctx.getImageData(0, 0, W, H).data;
      const corners = [[2, 2], [W - 3, 2], [2, H - 3], [W - 3, H - 3]].map(([x, y]) => { const i = (y * W + x) * 4; return [sd[i], sd[i + 1], sd[i + 2]]; });
      const med = ch => corners.map(p => p[ch]).sort((a, b) => a - b)[1];
      const bg = [med(0), med(1), med(2)];
      const rc = document.createElement('canvas'); rc.width = W; rc.height = H;
      const rctx = rc.getContext('2d', { willReadFrequently: true });
      const sx = W / vb.w, sy = H / vb.h;
      // reference A: correctly flipped (Makemeahanzi y-UP -> SVG y-DOWN)
      rctx.setTransform(sx, 0, 0, sy, -vb.x * sx, -vb.y * sy);
      rctx.translate(0, baseline); rctx.scale(1, -1);
      rctx.fillStyle = '#fff';
      for (const d of strokes) rctx.fill(new Path2D(d));
      const rd = rctx.getImageData(0, 0, W, H).data;
      // reference B: the BUGGY unflipped render (y-UP numbers drawn as y-DOWN) -> what an upside-down glyph looks like
      rctx.setTransform(1, 0, 0, 1, 0, 0);
      rctx.clearRect(0, 0, W, H);
      rctx.setTransform(sx, 0, 0, sy, -vb.x * sx, -vb.y * sy);
      rctx.fillStyle = '#fff';
      for (const d of strokes) rctx.fill(new Path2D(d));
      const fd = rctx.getImageData(0, 0, W, H).data;
      let inter = 0, union = 0, shotInk = 0, refInk = 0, interFlip = 0, unionFlip = 0;
      const TH = 60;
      for (let y = 0; y < H; y++) {
        for (let x = 0; x < W; x++) {
          const i = y * W + x, j = i * 4;
          const dr = sd[j] - bg[0], dg = sd[j + 1] - bg[1], db = sd[j + 2] - bg[2];
          const ink = (dr * dr + dg * dg + db * db) > TH * TH ? 1 : 0;
          const ref = rd[j + 3] > 128 ? 1 : 0;
          const refFlip = fd[j + 3] > 128 ? 1 : 0;
          shotInk += ink; refInk += ref;
          if (ink && ref) inter++;
          if (ink || ref) union++;
          if (ink && refFlip) interFlip++;
          if (ink || refFlip) unionFlip++;
        }
      }
      return { W, H, bg, shotInk, refInk, iou: union ? inter / union : 0, flippedIou: unionFlip ? interFlip / unionFlip : 0, coverage: refInk ? shotInk / refInk : 0 };
    })()`;
    const m = await cdp.evaluate(cmpExpr, true);
    report.metrics = { iou: +m.iou.toFixed(4), flipped_iou: +m.flippedIou.toFixed(4), coverage: +m.coverage.toFixed(4), shot_ink_px: m.shotInk, ref_ink_px: m.refInk, bg: m.bg, canvas: [m.W, m.H] };
    if (m.iou < minIou) {
      report.errors.push({ code: 'glyph-iou-low', detail: 'IoU ' + m.iou.toFixed(3) + ' < ' + minIou + ' (screenshot vs solid, correctly flipped reference)' });
      if (m.flippedIou > m.iou + 0.05) report.errors.push({ code: 'glyph-flipped', detail: 'upside-down: flipped-ref IoU ' + m.flippedIou.toFixed(3) + ' > ref IoU ' + m.iou.toFixed(3) });
      else if (m.coverage < 0.72) report.errors.push({ code: 'glyph-hollow-suspect', detail: 'ink coverage ' + m.coverage.toFixed(3) + ' < 0.72 (outline-only / hollow strokes?)' });
    }
  }
  report.ok = report.errors.length === 0;
} catch (e) {
  failed = true;
  report.errors.push({ code: 'gate-error', detail: String(e && e.stack || e) });
} finally {
  try { cdp && cdp.close(); } catch {}
  await new Promise(r => setTimeout(r, 150));
  try { chrome && chrome.proc && chrome.proc.kill(); } catch {}
  await new Promise(r => setTimeout(r, 150));
  if (!args['keep-profile']) { try { fs.rmSync(profileDir, { recursive: true, force: true, maxRetries: 4, retryDelay: 120 }); } catch {} try { if (fs.existsSync(runtimeRoot) && fs.readdirSync(runtimeRoot).length === 0) fs.rmdirSync(runtimeRoot); } catch {} }
}
if (outPath) { fs.mkdirSync(path.dirname(outPath), { recursive: true }); fs.writeFileSync(outPath, JSON.stringify(report, null, 2) + '\n', 'utf8'); }
console.log((report.ok ? 'STROKE GLYPH GATE: PASS' : 'STROKE GLYPH GATE: FAIL') + ' | strokes=' + report.stroke_count + ' matched=' + report.matched_paths + ' iou=' + (report.metrics.iou ?? 'n/a') + ' flipped_iou=' + (report.metrics.flipped_iou ?? 'n/a') + ' coverage=' + (report.metrics.coverage ?? 'n/a'));
if (report.errors.length) for (const e of report.errors) console.log('  - ' + e.code + ': ' + e.detail);
if (outPath) console.log('report:', outPath);
if (shotPath) console.log('screenshot:', shotPath);
process.exit(failed ? 2 : (report.ok ? 0 : 1));
