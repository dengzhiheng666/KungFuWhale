#!/usr/bin/env node
// Timeline glyph visibility gate (v1.14.0).
// Usage:
//   node check_timeline_glyphs.mjs --html "<project>/enhanced/stage/index.html" \
//     --time 220 --out "<project>/enhanced/logs/timeline_glyphs.json"
// Options: --min-height 140 --ready filmReady --width 1920 --height 1080 --chrome PATH
// It checks every .era card in the active timeline: glyphs are loaded, large enough,
// fully inside their picture/card, and not covered by the corner badge.
import { launchChrome, connectPage } from './cdp.mjs';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';
import os from 'node:os';
import { randomUUID } from 'node:crypto';

function parseArgs(argv) {
  const a = {};
  for (let i = 0; i < argv.length; i++) {
    const k = argv[i];
    if (!k.startsWith('--')) continue;
    const n = argv[i + 1];
    if (n !== undefined && !n.startsWith('--')) { a[k.slice(2)] = n; i++; }
    else a[k.slice(2)] = true;
  }
  return a;
}

const args = parseArgs(process.argv.slice(2));
if (args.help || !args.html) {
  console.log('Usage: node check_timeline_glyphs.mjs --html stage/index.html --time 220 [--out report.json] [--min-height 140] [--ready filmReady] [--width 1920 --height 1080] [--chrome PATH]');
  process.exit(args.help ? 0 : 2);
}
const width = Number(args.width || 1920);
const height = Number(args.height || 1080);
const time = Number(args.time || 220);
const minHeight = Number(args['min-height'] || 140);
const html = path.resolve(String(args.html));
const readyVar = String(args.ready || 'filmReady');
const profileDir = path.join(os.tmpdir(), 'hanzi-timeline-glyphs-' + process.pid + '-' + randomUUID());
let chrome, cdp, report = { ok: false, time, minHeight, errors: [], cards: [] };

try {
  chrome = await launchChrome({ width, height, profileDir, chromePath: args.chrome ? String(args.chrome) : undefined });
  cdp = await connectPage(chrome.port, { width, height });
  cdp.events = [];
  const loaded = cdp.waitEvent('Page.loadEventFired', 60000);
  await cdp.send('Page.navigate', { url: pathToFileURL(html).href });
  await loaded;
  const ready = await cdp.evaluate(`(async()=>{try{if(typeof window.setTime!=='function')return 'missing setTime'; const r=window[${JSON.stringify(readyVar)}]; if(r!==undefined) await r; return 'ok';}catch(e){return 'ERR '+String(e&&e.stack||e)}})()`, true);
  if (ready !== 'ok') throw new Error('stage ready failed: ' + ready);
  await cdp.evaluate(`(window.setTime(${time}), new Promise(res=>requestAnimationFrame(()=>requestAnimationFrame(()=>res(true)))))`, true);
  await new Promise(r => setTimeout(r, 60));
  const result = await cdp.evaluate(`(() => {
    const cards = Array.from(document.querySelectorAll('.era')).filter(card => {
      const r = card.getBoundingClientRect();
      return r.width > 0 && r.height > 0 && getComputedStyle(card).visibility !== 'hidden' && Number(getComputedStyle(card).opacity) > 0.01;
    });
    const out = [];
    for (const card of cards) {
      const cr = card.getBoundingClientRect();
      const pic = card.querySelector('.era-pic, .glyph-pic');
      const pr = pic ? pic.getBoundingClientRect() : null;
      const glyphs = Array.from(card.querySelectorAll('.era-glyph, .era-glyph-text'));
      const badge = card.querySelector('.glyph-badge');
      const br = badge ? badge.getBoundingClientRect() : null;
      const items = glyphs.map(el => {
        const gr = el.getBoundingClientRect();
        const isTwo = el.classList.contains('two');
        const isMain = el.classList.contains('main');
        const img = el.tagName === 'IMG' ? el : null;
        const expected = isTwo ? Math.min(95, ${minHeight} * 0.7) : (isMain ? Math.min(130, ${minHeight} * 0.92) : ${minHeight});
        const overlapBadge = br ? !(br.right < gr.left || br.left > gr.right || br.bottom < gr.top || br.top > gr.bottom) : false;
        return {
          tag: el.tagName,
          alt: el.getAttribute('alt') || el.textContent.trim(),
          rect: { w: +gr.width.toFixed(1), h: +gr.height.toFixed(1), top: +gr.top.toFixed(1), left: +gr.left.toFixed(1), bottom: +gr.bottom.toFixed(1), right: +gr.right.toFixed(1) },
          minExpected: +expected.toFixed(1),
          imgLoaded: img ? (img.complete && img.naturalWidth > 0) : null,
          natural: img ? [img.naturalWidth, img.naturalHeight] : null,
          picClip: pr ? (gr.top < pr.top - 0.5 || gr.bottom > pr.bottom + 0.5 || gr.left < pr.left - 0.5 || gr.right > pr.right + 0.5) : null,
          cardClip: gr.top < cr.top - 0.5 || gr.bottom > cr.bottom + 0.5 || gr.left < cr.left - 0.5 || gr.right > cr.right + 0.5,
          badgeOverlap: overlapBadge
        };
      });
      const ph = card.querySelector('.era-placeholder');
      let placeholder = null;
      if (ph) {
        const pcs = getComputedStyle(ph);
        const r = ph.getBoundingClientRect();
        if (pcs.display !== 'none' && pcs.visibility !== 'hidden' && parseFloat(pcs.opacity || '1') > 0.01 && r.width > 1 && r.height > 1) {
          placeholder = {
            text: (ph.textContent || '').replace(/\s+/g, ' ').trim(),
            hasImg: !!ph.querySelector('img'),
            rect: { w: +r.width.toFixed(1), h: +r.height.toFixed(1), top: +r.top.toFixed(1), left: +r.left.toFixed(1), bottom: +r.bottom.toFixed(1), right: +r.right.toFixed(1) },
            picClip: pr ? (r.top < pr.top - 0.5 || r.bottom > pr.bottom + 0.5 || r.left < pr.left - 0.5 || r.right > pr.right + 0.5) : null,
            cardClip: r.top < cr.top - 0.5 || r.bottom > cr.bottom + 0.5 || r.left < cr.left - 0.5 || r.right > cr.right + 0.5,
            badgeOverlap: br ? !(br.right < r.left || br.left > r.right || br.bottom < r.top || br.top > r.bottom) : false
          };
        }
      }
      const txt = (card.textContent || '');
      out.push({ era: card.getAttribute('data-era') || null, card: { w: +cr.width.toFixed(1), h: +cr.height.toFixed(1) }, glyphs: items, placeholder, forbiddenBorrow: /借字|借形|拼合摹写/.test(txt), hasImg: glyphs.some(el => el.tagName === 'IMG') });
    }
    return out;
  })()`, true);
  report.cards = result;
  const minPlaceholder = Math.round(minHeight * 0.9 * 10) / 10;
  for (const card of result) {
    const label = card.era || 'era';
    if (card.forbiddenBorrow) report.errors.push(`${label}: borrowed-glyph-forbidden（v1.21.0 禁止借字/借形/拼合摹写：未见确证请用 .era-placeholder 写「未见确证」，不得放其它字的字形）`);
    const hasG = card.glyphs.length > 0, hasP = !!card.placeholder;
    if (!hasG && !hasP) report.errors.push(`${label}: no .era-glyph/.era-glyph-text/.era-placeholder found`);
    if (hasG && hasP) report.errors.push(`${label}: placeholder-and-glyph-conflict（同一站不能既有占位卡又有字形）`);
    for (const g of card.glyphs) {
      const glabel = `${label} ${g.alt || g.tag}`;
      if (g.rect.h < g.minExpected) report.errors.push(`${glabel}: height ${g.rect.h}px < ${g.minExpected}px`);
      if (g.imgLoaded === false) report.errors.push(`${glabel}: image not loaded`);
      if (g.picClip) report.errors.push(`${glabel}: clipped by .era-pic`);
      if (g.cardClip) report.errors.push(`${glabel}: clipped by .era`);
      if (g.badgeOverlap) report.errors.push(`${glabel}: glyph overlaps .glyph-badge`);
    }
    if (hasP) {
      const p = card.placeholder;
      if (p.rect.h < minPlaceholder) report.errors.push(`${label}: placeholder height ${p.rect.h}px < ${minPlaceholder}px`);
      if (!/未见确证|无开放摹写|已见/.test(p.text)) report.errors.push(`${label}: placeholder-missing-text（占位卡必须含「未见确证」或「已见·无开放摹写」）`);
      if (p.picClip) report.errors.push(`${label}: placeholder clipped by .era-pic`);
      if (p.cardClip) report.errors.push(`${label}: placeholder clipped by .era`);
      if (p.badgeOverlap) report.errors.push(`${label}: placeholder overlaps .glyph-badge`);
      if (card.hasImg || p.hasImg) report.errors.push(`${label}: placeholder-with-image（占位卡内不得放任何字形图片，禁止借字/借形）`);
    }
  }
  report.ok = report.errors.length === 0;
  if (args.out) {
    const out = path.resolve(String(args.out));
    fs.mkdirSync(path.dirname(out), { recursive: true });
    fs.writeFileSync(out, JSON.stringify(report, null, 2), 'utf-8');
    console.log('report:', out);
  }
  console.log(`timeline glyph gate: ${report.ok ? 'PASS' : 'FAIL'} | cards=${report.cards.length} errors=${report.errors.length}`);
  if (report.errors.length) report.errors.slice(0, 20).forEach(e => console.log('  - ' + e));
  process.exitCode = report.ok ? 0 : 1;
} catch (e) {
  console.error('timeline glyph gate runtime error:', e && e.stack || e);
  process.exitCode = 2;
} finally {
  try { cdp && cdp.close(); } catch {}
  await new Promise(r => setTimeout(r, 150));
  try { chrome && chrome.proc && chrome.proc.kill(); } catch {}
  await new Promise(r => setTimeout(r, 100));
  try { fs.rmSync(profileDir, { recursive: true, force: true, maxRetries: 4, retryDelay: 120 }); } catch {}
}
