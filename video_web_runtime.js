/* Structured HTML/CSS/GSAP scene runtime. Rendered offline by Playwright frame-by-frame. */
(function () {
  "use strict";
  const spec = window.__VIDEO_SPEC || {};
  const T = window.__VIDEO_TOKENS || {};
  const duration = Math.max(0.05, Number(spec.duration_sec || 1));
  const $ = (sel, root) => (root || document).querySelector(sel);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));
  const esc = s => String(s == null ? "" : s).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const norm = s => String(s == null ? "" : s).replace(/\s+/g, " ").trim();
  function hi(text, keywords, cls) {
    text = String(text == null ? "" : text); keywords = (keywords || []).filter(Boolean).slice().sort((a, b) => b.length - a.length);
    let out = "", i = 0;
    while (i < text.length) {
      const kw = keywords.find(k => text.startsWith(k, i));
      if (kw) { out += `<span class="${cls || "hi"}">${esc(kw)}</span>`; i += kw.length; }
      else { out += esc(text[i]); i += 1; }
    }
    return out;
  }
  function charSpans(text, keywords) {
    text = String(text == null ? "" : text);
    const keys = (keywords || []).filter(Boolean).sort((a, b) => b.length - a.length);
    let out = "", i = 0, hiLeft = 0;
    while (i < text.length) {
      let hit = "";
      if (hiLeft <= 0) hit = keys.find(k => text.startsWith(k, i)) || "";
      const isHi = hiLeft > 0 || !!hit;
      if (hit) hiLeft = hit.length;
      if (hiLeft > 0) hiLeft -= 1;
      const ch = Array.from(text)[i] || text[i];
      const one = text[i];
      out += `<span class="char${isHi ? " hi" : ""}">${one === " " ? "&nbsp;" : esc(one)}</span>`;
      i += 1;
    }
    return out;
  }
  function lines(text, keywords, charMode) {
    const raw = String(text == null ? "" : text);
    const parts = raw.includes("\n") ? raw.split("\n") : [raw];
    return parts.map(p => `<span class="line">${charMode ? charSpans(p, keywords) : hi(p, keywords)}</span>`).join("");
  }
  function kicker(b) { return b.kicker ? `<div class="kicker anim">${hi(b.kicker, b.keywords)}</div>` : ""; }
  function heading(b, cls) { return b.heading || b.text ? `<h1 class="heading ${cls || ""}">${hi(b.heading || b.text, b.keywords)}</h1>` : ""; }
  function beatHtml(b) {
    const kind = b.kind;
    const sub = b.subtitle ? `<p class="sub anim">${hi(b.subtitle, b.keywords)}</p>` : "";
    if (kind === "title") {
      return `<div class="kicker anim">${hi(b.kicker || "Video Studio · HTML motion", b.keywords)}</div><h1 class="heading">${lines(b.text || b.heading || "", b.keywords, true)}</h1><div class="rule anim"></div>${sub}`;
    }
    if (kind === "kinetic") {
      return `${kicker(b)}<h1 class="heading">${lines(b.text || b.heading || "", b.keywords, true)}</h1><div class="rule anim"></div>${sub}`;
    }
    if (kind === "cards") {
      const cs = b.cards || [];
      return `${kicker(b)}${heading(b)}${b.text ? `<p class="sub anim">${hi(b.text, b.keywords)}</p>` : ""}<div class="cards" style="--cols:${Math.min(4, Math.max(2, cs.length))}">${cs.map((c, i) => `<div class="card anim">${c.glyph ? `<div class="glyph">${esc(c.glyph)}</div>` : `<div class="num">${String(i + 1).padStart(2, "0")}</div>`}<h3>${hi(c.title, b.keywords)}</h3>${c.body ? `<p>${hi(c.body, b.keywords)}</p>` : ""}</div>`).join("")}</div>`;
    }
    if (kind === "stats") {
      const it = b.items || [];
      return `${kicker(b)}${heading(b)}<div class="stats" style="--cols:${Math.min(4, Math.max(2, it.length))}">${it.map(x => {
        const raw = norm(x.value); const m = raw.match(/^([+-]?[\d,]+(?:\.(\d+))?)(.*)$/);
        if (m) { const target = Number(m[1].replace(/,/g, "")); const suffix = esc(m[3] || ""); return `<div class="stat anim"><div class="stat-value" data-target="${Number.isFinite(target) ? target : 0}" data-dec="${m[2] ? m[2].length : 0}" data-suffix="${suffix}" data-display="${esc(raw)}">0${suffix}</div><div class="stat-label">${hi(x.label, b.keywords)}</div></div>`; }
        return `<div class="stat anim"><div class="stat-value" data-target="0" data-display="${esc(raw)}">${esc(raw)}</div><div class="stat-label">${hi(x.label, b.keywords)}</div></div>`;
      }).join("")}</div>${b.note ? `<p class="sub anim">${hi(b.note, b.keywords)}</p>` : ""}`;
    }
    if (kind === "steps") {
      return `${kicker(b)}${heading(b)}<div class="steps">${(b.items || []).map((x, i) => `<div class="step anim"><div class="step-num">${i + 1}</div><div class="step-copy"><h3>${hi(x.title, b.keywords)}</h3>${x.body ? `<p>${hi(x.body, b.keywords)}</p>` : ""}</div></div>`).join("")}</div>`;
    }
    if (kind === "compare") {
      const side = (s, tone) => `<div class="side ${tone || ""} anim"><h3>${hi(s.title, b.keywords)}</h3><p>${hi(s.text, b.keywords)}</p></div>`;
      return `${kicker(b)}${heading(b)}<div class="compare">${side(b.left || {}, "accent")}${side(b.right || {}, "warm")}</div>${b.note ? `<p class="sub anim">${hi(b.note, b.keywords)}</p>` : ""}`;
    }
    if (kind === "bars") {
      const it = b.items || []; const max = Math.max(1, ...it.map(x => Number(x.value) || 0));
        return `${kicker(b)}${heading(b)}<div class="bars">${it.map(x => { const v = Number(x.value) || 0; const shown = norm(x.display != null ? x.display : x.value); return `<div class="bar-row anim"><div class="bar-label">${hi(x.label, b.keywords)}</div><div class="bar-track"><div class="bar-fill" style="width:${Math.max(2, v / max * 100).toFixed(2)}%"></div></div><div class="bar-value">${esc(shown)}${x.display != null ? "" : esc(x.unit || b.unit || "")}</div></div>`; }).join("")}</div>${b.note ? `<p class="sub anim">${hi(b.note, b.keywords)}</p>` : ""}`;
    }
    if (kind === "timeline") {
      return `${kicker(b)}${heading(b)}<div class="timeline">${(b.events || []).map(ev => `<div class="ev"><div class="ev-label anim">${esc(ev.time || ev.label || "")}</div><div class="ev-dot"></div><div class="ev-copy anim"><h3>${hi(ev.title, b.keywords)}</h3>${ev.text ? `<p>${hi(ev.text, b.keywords)}</p>` : ""}</div></div>`).join("")}</div>`;
    }
    if (kind === "quote") {
      return `${kicker(b)}<div class="quote-wrap anim"><p class="quote">${hi(b.text || "", b.keywords)}</p>${b.attribution ? `<div class="attribution">${esc(b.attribution)}</div>` : ""}</div>`;
    }
    if (kind === "bullets") {
      return `${kicker(b)}${heading(b)}<div class="bullets">${(b.items || []).map(x => `<div class="anim" style="display:flex;gap:.8rem;align-items:flex-start"><div class="tick">✓</div><div style="min-width:0"><div class="bullet" style="padding:0">${hi(x.text, b.keywords)}</div>${x.note ? `<div class="note">${hi(x.note, b.keywords)}</div>` : ""}</div></div>`).join("")}</div>`;
    }
    return `${kicker(b)}<h1 class="heading">${hi(b.heading || b.text || "", b.keywords)}</h1>${sub}`;
  }
  function boot() {
    const stage = $("#stage");
    if (!stage) return;
    document.body.classList.toggle("portrait", window.innerWidth < window.innerHeight);
    stage.innerHTML = `<div class="orb a"></div><div class="orb b"></div><div class="grid"></div><div class="frame"><div class="header"><div class="brand">${esc(spec.brand || "HTML / MOTION NOTE")}</div><div class="scene-title">${esc(spec.title || "")}</div></div><div class="beat-space">${(spec.beats || []).map(b => `<section class="beat kind-${esc(b.kind)}${b.kind === "title" ? " title-beat" : ""}">${beatHtml(b)}</section>`).join("")}</div><div class="footer"><div class="footer-dot"></div><div class="progress-track"><div class="progress-fill"></div></div></div></div>`;
    const beats = $$(".beat", stage);
    const weights = (spec.beats || []).map(b => Math.max(0.1, Number(b.weight) || 1));
    const sum = weights.reduce((a, b) => a + b, 0) || 1;
    const tl = gsap.timeline({paused: true});
    tl.fromTo(".progress-fill", {scaleX: 0}, {scaleX: 1, duration: duration, ease: "none"}, 0);
    $$(".orb").forEach((o, i) => tl.fromTo(o, {x: i % 2 ? 28 : -28, y: i % 2 ? -18 : 18}, {x: i % 2 ? -26 : 26, y: i % 2 ? 16 : -18, duration: duration, ease: "sine.inOut"}, 0));
    let cursor = 0;
    beats.forEach((el, i) => {
      const b = spec.beats[i]; const bDur = duration * weights[i] / sum;
      tl.set(el, {opacity: 1}, cursor);
      if (i < beats.length - 1) tl.to(el, {opacity: 0, duration: Math.min(0.2, bDur * 0.1), ease: "power1.in"}, cursor + bDur - Math.min(0.2, bDur * 0.1));
      const chars = $$(".char", el);
      if (chars.length) tl.fromTo(chars, {opacity: 0, y: "0.4em", rotateX: -35}, {opacity: 1, y: 0, rotateX: 0, duration: Math.min(0.55, bDur * 0.15), stagger: Math.min(0.035, bDur * 0.012), ease: "power3.out"}, cursor + 0.16);
      const anims = $$(".anim", el).filter(n => !n.closest(".char"));
      if (anims.length) tl.fromTo(anims, {opacity: 0, y: 28}, {opacity: 1, y: 0, duration: Math.min(0.58, bDur * 0.18), stagger: Math.min(0.1, bDur * 0.045), ease: "power3.out"}, cursor + 0.2);
      $$(".rule", el).forEach(r => tl.fromTo(r, {scaleX: 0}, {scaleX: 1, duration: Math.min(0.7, bDur * 0.2), ease: "power2.out"}, cursor + 0.32));
      $$(".bar-fill", el).forEach((bar, bi) => tl.fromTo(bar, {scaleX: 0}, {scaleX: 1, duration: Math.min(1.0, bDur * 0.32), ease: "power3.out"}, cursor + 0.5 + bi * 0.11));
      $$(".stat-value", el).forEach(sv => {
        const target = Number(sv.dataset.target) || 0, dec = Number(sv.dataset.dec) || 0, suffix = sv.dataset.suffix || "", display = sv.dataset.display || "";
        if (!sv.dataset.target || Number(sv.dataset.target) === 0) return;
        const obj = {v: 0};
        tl.to(obj, {v: target, duration: Math.min(1.2, bDur * 0.35), ease: "power2.out", onUpdate: () => {
          const n = dec ? obj.v.toFixed(dec) : Math.round(obj.v);
          sv.textContent = String(n).replace(/\B(?=(\d{3})+(?!\d))/g, ",") + suffix;
        }, onComplete: () => { sv.textContent = display; }}, cursor + 0.35);
      });
      cursor += bDur;
    });
    window.__timeline = tl;
    window.__seek = t => { tl.time(Math.max(0, Math.min(duration, t))); };
    window.__seek(0);
    window.__ready = true;
  }
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", boot); else boot();
})();
