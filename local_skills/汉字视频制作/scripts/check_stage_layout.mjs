#!/usr/bin/env node
// Automatic pre-render layout gate for deterministic HTML stages (v1.7.0).
// Usage:
//   node check_stage_layout.mjs --html "陈/video/stage/index.html" \
//     --timeline "陈/script/timeline.json" --spec "陈/script/stage_checks.json" \
//     --shots "陈/logs/stage_layout_shots" --json "陈/logs/stage_layout_check.json"
// Options: --times 112.5,162,163.6 | --timeline cues.json | --spec rules.json | --width N --height N
//          --ready filmReady --shots DIR --json FILE --strict-warnings
// Exit codes: 0 = every sampled state passes; 1 = layout rule failed; 2 = invocation/browser error.
// It inspects the real computed layout in headless Chrome: CSS cascade mistakes, ignored inline
// offsets, text-node collisions, clipped text, declarative box/alignment rules. Failures block the
// full render; fix the stage and rerun until the gate is green. Screenshots are recorded evidence,
// not a substitute for the deterministic checks.
import { launchChrome, connectPage } from './cdp.mjs';
import { pathToFileURL } from 'node:url';
import fs from 'node:fs';
import path from 'node:path';
import os from 'node:os';
import { randomUUID } from 'node:crypto';

function parseArgs(argv) {
  const a = {};
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i]; if (!k.startsWith('--')) continue;
    const n = argv[i + 1];
    if (n !== undefined && !n.startsWith('--')) { a[k.slice(2)] = n; i++; } else a[k.slice(2)] = true;
  }
  return a;
}
function usage() {
  console.log('Usage: node check_stage_layout.mjs --html stage/index.html [--times a,b,c] [--timeline timeline.json] [--spec stage_checks.json] [--shots DIR] [--json report.json] [--width 1920 --height 1080] [--ready filmReady]');
}
const args = parseArgs(process.argv.slice(2));
if (args.help || !args.html) { usage(); process.exit(args.help ? 0 : 2); }
const html = path.resolve(String(args.html));
if (!fs.existsSync(html)) { console.error('HTML not found:', html); process.exit(2); }
const width = Number(args.width || 1920), height = Number(args.height || 1080);
const readyVar = String(args.ready || 'filmReady');
let spec = {};
if (args.spec) {
  try { spec = JSON.parse(fs.readFileSync(path.resolve(String(args.spec)), 'utf8')); }
  catch (e) { console.error('Cannot read --spec JSON:', e.message); process.exit(2); }
}
const times = new Set();
if (args.times) String(args.times).split(',').map(Number).filter(Number.isFinite).forEach(t => times.add(Math.round(t * 1000) / 1000));
if (Array.isArray(spec.times)) spec.times.map(Number).filter(Number.isFinite).forEach(t => times.add(Math.round(t * 1000) / 1000));
if (args.timeline) {
  try {
    const tl = JSON.parse(fs.readFileSync(path.resolve(String(args.timeline)), 'utf8'));
    for (const c of (tl.cues || [])) {
      if (Number.isFinite(Number(c.start))) times.add(Math.round(((Number(c.start) + Number(c.end || c.start + 2)) / 2) * 1000) / 1000);
    }
    if (!times.size) for (const s of (tl.scenes || [])) times.add(Math.round((Number(s.t0) + 0.5) * 1000) / 1000);
  } catch (e) { console.error('Cannot read --timeline JSON:', e.message); process.exit(2); }
}
for (const group of ['align', 'box', 'visible']) for (const r of (spec[group] || [])) if (Number.isFinite(Number(r.time))) times.add(Math.round(Number(r.time) * 1000) / 1000);
if (!times.size) { console.error('No check times: pass --times, --timeline or a --spec with times.'); process.exit(2); }
const sortedTimes = [...times].filter(t => t >= 0).sort((a, b) => a - b);
const shotsDir = args.shots ? path.resolve(String(args.shots)) : '';
if (shotsDir) fs.mkdirSync(shotsDir, { recursive: true });
const reportPath = args.json ? path.resolve(String(args.json)) : '';
if (reportPath) fs.mkdirSync(path.dirname(reportPath), { recursive: true });

function auditInPage(time, width, height, specRules) {
  const out = { time, errors: [], warnings: [], ruleChecks: 0, textCount: 0 };
  const round = n => Math.round(n * 10) / 10;
  const rectOf = r => ({ x: round(r.left), y: round(r.top), w: round(r.width), h: round(r.height) });
  const overlap = (a, b) => ({ x: Math.min(a.right, b.right) - Math.max(a.left, b.left), y: Math.min(a.bottom, b.bottom) - Math.max(a.top, b.top) });
  const stage = document.getElementById('stage') || document.body;
  const stageRect = stage.getBoundingClientRect();
  const all = [...document.querySelectorAll('.scene')].flatMap(root => [root, ...root.querySelectorAll('*')]);
  const desc = el => {
    let s = el.tagName.toLowerCase(); if (el.id) s += '#' + el.id;
    const cls = typeof el.className === 'string' ? el.className.trim() : '';
    if (cls) s += '.' + cls.split(/\s+/).slice(0, 3).join('.');
    const txt = (el.textContent || '').replace(/\s+/g, ' ').trim();
    if (txt) s += ' "' + txt.slice(0, 34) + '"';
    return s;
  };
  const addError = (code, detail) => out.errors.push({ time, code, ...detail });
  // 1) Declarative CSS contracts: a .abs element must really compute to absolute/fixed.
  for (const el of all) {
    const cs = getComputedStyle(el);
    if (cs.display === 'none') continue;
    const cls = typeof el.className === 'string' ? el.className.split(/\s+/) : [];
    if (cls.includes('abs') && !['absolute', 'fixed'].includes(cs.position)) {
      addError('abs-position-overridden', { element: desc(el), expected: 'absolute/fixed', actual: cs.position, hint: 'A later rule (for example .quote{position:relative}) overrides .abs. Fix the selector/cascade.' });
    }
    const os = el.style;
    const offset = ['left', 'top', 'right', 'bottom'].some(k => os[k] && os[k] !== 'auto' && os[k] !== '0px' && os[k] !== '0');
    if (offset && cs.position === 'static') {
      addError('inline-offset-ignored', { element: desc(el), inline: os.cssText.slice(0, 180), actual: 'static', hint: 'left/top/right/bottom only apply to positioned elements. Add position:absolute (or the intended positioning class).' });
    }
  }
  // 2) Visible active scenes -> text-node rectangles. This uses Range geometry, so it catches
  // absolutely positioned captions colliding with text inside a displaced card.
  const active = [...document.querySelectorAll('.scene')].filter(el => {
    let cs = getComputedStyle(el); return cs.visibility === 'visible' && cs.display !== 'none';
  });
  const textItems = [];
  function blockOf(el) {
    let n = el;
    while (n && n !== stage) {
      const d = getComputedStyle(n).display;
      if (d && d !== 'inline' && d !== 'contents') return n;
      n = n.parentElement;
    }
    return stage;
  }
  for (const scene of active) {
    const walker = document.createTreeWalker(scene, NodeFilter.SHOW_TEXT);
    let node;
    while ((node = walker.nextNode())) {
      const txt = (node.nodeValue || '').replace(/\s+/g, ' ').trim();
      if (!txt) continue;
      const el = node.parentElement;
      let n = el, visible = true, opacity = 1;
      while (n && n !== stage.parentElement) {
        const cs = getComputedStyle(n);
        if (cs.display === 'none' || cs.visibility === 'hidden' || cs.visibility === 'collapse') { visible = false; break; }
        opacity *= parseFloat(cs.opacity || '1');
        n = n.parentElement;
      }
      if (!visible || opacity < 0.05) continue;
      const range = document.createRange(); range.selectNodeContents(node);
      const rects = [...range.getClientRects()].filter(r => r.width >= 1 && r.height >= 1);
      for (const r of rects) {
        textItems.push({ text: txt.slice(0, 60), el, block: blockOf(el), displayFont: parseFloat(getComputedStyle(el).fontSize || '0'), r: { left: r.left, top: r.top, right: r.right, bottom: r.bottom, width: r.width, height: r.height }, opacity: round(opacity) });
      }
    }
  }
  out.textCount = textItems.length;
  for (let i = 0; i < textItems.length; i++) {
    const a = textItems[i];
    // Outside the 1920x1080 stage text is effectively lost; report as warning (spec box rules can hard-fail).
    if (a.r.left < stageRect.left - 2 || a.r.top < stageRect.top - 2 || a.r.right > stageRect.right + 2 || a.r.bottom > stageRect.bottom + 2) {
      out.warnings.push({ time, code: 'text-outside-stage', text: a.text, rect: rectOf(a.r) });
    }
    for (let j = i + 1; j < textItems.length; j++) {
      const b = textItems[j];
      if (a.block === b.block || a.block.contains(b.block) || b.block.contains(a.block)) continue;
      // Only two active scenes at a cross-fade boundary: skip pure scene hand-off.
      if (a.el.closest('.scene') !== b.el.closest('.scene')) continue;
      // Range boxes use font line boxes, which include ascender/descender slack. Inset the boxes
      // before pairwise comparison so normal large headings + captions do not false-positive.
      const inset = r => ({ left: r.left + r.width * 0.04, right: r.right - r.width * 0.04, top: r.top + r.height * 0.20, bottom: r.bottom - r.height * 0.20 });
      const ov = overlap(inset(a.r), inset(b.r));
      if (ov.x > 4 && ov.y > 4) {
        const detail = { a: a.text, b: b.text, overlap: { w: round(ov.x), h: round(ov.y) }, rectA: rectOf(a.r), rectB: rectOf(b.r), elementA: desc(a.el), elementB: desc(b.el) };
        // Giant display glyphs (>=180px) are often intentional compositional backdrops.
        // Keep them visible in the report as warnings; content-sized overlaps are hard errors.
        if (Math.max(a.displayFont || 0, b.displayFont || 0) >= 180) out.warnings.push({ time, code: 'display-glyph-near-text', ...detail });
        else addError('text-overlap', { ...detail, hint: 'Two independent text blocks occupy the same pixels. Check positioning/cascade before rendering.' });
        if (out.errors.length > 120) return out;
      }
    }
  }
  // 3) Declarative geometry rules (box contract / overlay alignment / required visibility).
  const pick = (sel, idx) => {
    try { const list = [...document.querySelectorAll(sel)]; return list[idx || 0] || null; } catch (e) { return null; }
  };
  const shown = el => {
    if (!el) return false; const cs = getComputedStyle(el); if (cs.display === 'none' || cs.visibility === 'hidden' || parseFloat(cs.opacity || '1') < 0.05) return false;
    const r = el.getBoundingClientRect(); return r.width > 1 && r.height > 1;
  };
  for (const rule of (specRules.box || []).filter(r => Math.abs(Number(r.time) - time) < 0.002)) {
    out.ruleChecks++;
    const el = pick(rule.selector, rule.index || 0), tol = rule.tolerance === undefined ? 2 : Number(rule.tolerance);
    if (!shown(el)) { addError('rule-box-missing', { rule: rule.name || rule.selector, selector: rule.selector }); continue; }
    const r = el.getBoundingClientRect();
    for (const k of ['x', 'y', 'w', 'h']) if (rule[k] !== undefined) {
      const val = k === 'x' ? r.left : k === 'y' ? r.top : k === 'w' ? r.width : r.height;
      if (Math.abs(val - Number(rule[k])) > tol) addError('rule-box-mismatch', { rule: rule.name || rule.selector, field: k, expected: Number(rule[k]), actual: round(val), tolerance: tol, rect: rectOf(r) });
    }
  }
  for (const rule of (specRules.align || []).filter(r => Math.abs(Number(r.time) - time) < 0.002)) {
    out.ruleChecks++;
    const a = pick(rule.a, rule.indexA || 0), b = pick(rule.b, rule.indexB || 0), tol = rule.tolerance === undefined ? 8 : Number(rule.tolerance);
    if (!shown(a) || !shown(b)) { addError('rule-align-missing', { rule: rule.name || (rule.a + ' = ' + rule.b), aVisible: shown(a), bVisible: shown(b) }); continue; }
    const ra = a.getBoundingClientRect(), rb = b.getBoundingClientRect();
    const dx = Math.abs((ra.left + ra.right) / 2 - (rb.left + rb.right) / 2);
    const dy = Math.abs((ra.top + ra.bottom) / 2 - (rb.top + rb.bottom) / 2);
    const dw = Math.abs(ra.width - rb.width), dh = Math.abs(ra.height - rb.height);
    if (dx > tol || dy > tol || dw > tol * 2.5 || dh > tol * 2.5) addError('rule-align-mismatch', { rule: rule.name || (rule.a + ' = ' + rule.b), centerDelta: { x: round(dx), y: round(dy) }, sizeDelta: { w: round(dw), h: round(dh) }, tolerance: tol, rectA: rectOf(ra), rectB: rectOf(rb), hint: 'The highlight/overlay must surround the element active at this time.' });
  }
  for (const rule of (specRules.visible || []).filter(r => Math.abs(Number(r.time) - time) < 0.002)) {
    out.ruleChecks++;
    const el = pick(rule.selector, rule.index || 0);
    if (!shown(el)) addError('rule-required-element-hidden', { rule: rule.name || rule.selector, selector: rule.selector });
  }
  return out;
}

const report = { ok: false, html, width, height, checkedAt: new Date().toISOString(), sampledTimes: sortedTimes, errors: [], warnings: [], ruleChecks: 0, textRectsChecked: 0, screenshots: [] };
const profileDir = path.join(os.tmpdir(), 'hanzi-stage-check-' + process.pid + '-' + randomUUID());
let chrome, cdp;
try {
  chrome = await launchChrome({ width, height, profileDir });
  cdp = await connectPage(chrome.port, { width, height });
  cdp.events = [];
  const loaded = cdp.waitEvent('Page.loadEventFired', 60000);
  await cdp.send('Page.navigate', { url: pathToFileURL(html).href }); await loaded;
  const ready = await cdp.evaluate(`(async()=>{try{if(typeof window.setTime!=='function')return 'missing setTime'; const r=window[${JSON.stringify(readyVar)}]; if(r!==undefined) await r; return 'ok';}catch(e){return 'ERR '+String(e&&e.stack||e)}})()`, true);
  if (ready !== 'ok') throw new Error('stage ready failed: ' + ready);
  const auditSource = `(${auditInPage.toString()})(${JSON.stringify('__TIME__')}, ${width}, ${height}, ${JSON.stringify({ align: spec.align || [], box: spec.box || [], visible: spec.visible || [] })})`;
  for (const t of sortedTimes) {
    await cdp.evaluate(`(window.setTime(${t}), new Promise(res=>requestAnimationFrame(()=>requestAnimationFrame(()=>res(true)))))`, true);
    // Small settle for layout/paint; deterministic stages must not rely on real-time animation.
    await new Promise(r => setTimeout(r, 40));
    const source = auditSource.replace(JSON.stringify('__TIME__'), JSON.stringify(t));
    const audit = await cdp.evaluate(source, true);
    report.errors.push(...(audit.errors || []));
    report.warnings.push(...(audit.warnings || []));
    report.ruleChecks += audit.ruleChecks || 0;
    report.textRectsChecked += audit.textCount || 0;
    if (shotsDir) {
      const shot = await cdp.send('Page.captureScreenshot', { format: 'jpeg', quality: 88, fromSurface: true, captureBeyondViewport: false });
      const buf = Buffer.from(shot.data, 'base64');
      const fn = path.join(shotsDir, 't_' + t.toFixed(2).padStart(7, '0') + '.jpg');
      fs.writeFileSync(fn, buf);
      report.screenshots.push({ time: t, file: fn, bytes: buf.length });
      if (buf.length < 3000) report.errors.push({ time: t, code: 'screenshot-looks-blank', file: fn, bytes: buf.length });
    }
  }
} catch (e) {
  report.errors.push({ time: null, code: 'checker-runtime-error', message: String(e && e.stack || e) });
} finally {
  try { cdp && cdp.close(); } catch {}
  await new Promise(r => setTimeout(r, 150));
  try { chrome && chrome.proc && chrome.proc.kill(); } catch {}
  await new Promise(r => setTimeout(r, 100));
  try { fs.rmSync(profileDir, { recursive: true, force: true, maxRetries: 4, retryDelay: 120 }); } catch {}
}
report.ok = report.errors.length === 0 && (!args['strict-warnings'] || report.warnings.length === 0);
if (reportPath) fs.writeFileSync(reportPath, JSON.stringify(report, null, 2), 'utf8');
const byCode = {};
for (const e of report.errors) byCode[e.code] = (byCode[e.code] || 0) + 1;
console.log(`stage layout gate: ${report.ok ? 'PASS' : 'FAIL'} | states=${sortedTimes.length} textRects=${report.textRectsChecked} rules=${report.ruleChecks} errors=${report.errors.length} warnings=${report.warnings.length}`);
if (Object.keys(byCode).length) console.log('errors by code:', JSON.stringify(byCode));
for (const e of report.errors.slice(0, 12)) console.log('  ✗', JSON.stringify(e));
if (reportPath) console.log('report:', reportPath);
if (report.screenshots.length) console.log('screenshots:', report.screenshots.length, '->', shotsDir);
process.exit(report.ok ? 0 : 1);
