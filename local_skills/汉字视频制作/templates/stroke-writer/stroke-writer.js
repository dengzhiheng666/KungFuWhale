/*!
 * HanziStrokeWriter v1 (2026-12-23, skill 1.17.0)
 * Solid stroke-order writer for Makemeahanzi outlines + medians.
 *
 * Why this exists: Makemeahanzi strokes/medians are in a y-UP coordinate system while SVG is
 * y-DOWN. Drawing them without a flip renders the glyph upside-down; drawing them with
 * `fill:none; stroke-width:54` renders hollow outlines. This component always flips and always
 * fills the real outline solid, and reveals each stroke along its median line via an SVG mask.
 *
 * Usage (deterministic, driven by setTime(t) — no rAF/timers inside):
 *   <svg id="stroke-svg" viewBox="0 0 1024 1024" width="420" height="420"></svg>
 *   <script src="assets/chen_strokes.js"></script>   // window.CHEN_STROKES = {strokes:[...], medians:[...]}
 *   <script src="stroke-writer.js"></script>
 *   var writer = HanziStrokeWriter.mount(document.getElementById('stroke-svg'), window.CHEN_STROKES, {
 *     start: 25.35,   // time of first stroke (s)
 *     step: 0.42      // seconds per stroke
 *   });
 *   // inside window.setTime(t):
 *   var r = writer.setTime(t);   // r.done / r.total  -> update "10 / 10 画" counter
 *
 * API:
 *   mount(svgEl, data, opts) -> writer
 *     opts.start (s, default 0), opts.step (s per stroke, default 0.42),
 *     opts.fill (default '#0c2725'), opts.ghostFill (default 'rgba(12,39,37,.10)'),
 *     opts.maskPad (default 20), opts.idPrefix (default 'hsw')
 *   writer.setTime(t)   -> {done, total}     // stroke j runs in [start + j*step, start + (j+1)*step]
 *   writer.setProgress(p) -> {done, total}   // p in 0..1 across the whole glyph
 *   writer.strokeWidths -> [w0, w1, ...]     // computed median mask widths (for debugging)
 *   writer.total -> stroke count
 *
 * Requires viewBox "0 0 1024 1024" (set automatically when missing). Pair with
 * scripts/check_stroke_glyph.mjs (pixel IoU + solid-fill gate) before rendering.
 */
(function (global) {
  'use strict';
  var SVGNS = 'http://www.w3.org/2000/svg';
  var uid = 0;

  function clamp(x, a, b) { return Math.max(a, Math.min(b, x)); }
  function ease(u) { u = clamp(u, 0, 1); return 1 - Math.pow(1 - u, 3); }

  /* ---- parse an SVG path (M/L/Q/C/Z, absolute + relative) into sampled points ---- */
  function tokenize(d) {
    return String(d).match(/[a-zA-Z]|-?\d*\.?\d+(?:[eE][-+]?\d+)?/g) || [];
  }
  function sampleOutline(d, steps) {
    steps = steps || 8;
    var tk = tokenize(d), i = 0, cmd = null, cur = [0, 0], start = [0, 0], pts = [];
    function num() { return parseFloat(tk[i++]); }
    while (i < tk.length) {
      if (/[a-zA-Z]/.test(tk[i])) { cmd = tk[i++]; if (cmd === 'Z' || cmd === 'z') { cur = start; continue; } }
      var rel = cmd === cmd.toLowerCase();
      var c = cmd.toUpperCase();
      if (c === 'M') {
        var x = num(), y = num();
        cur = rel ? [cur[0] + x, cur[1] + y] : [x, y];
        start = cur; pts.push(cur); cmd = rel ? 'l' : 'L';
      } else if (c === 'L') {
        var lx = num(), ly = num();
        cur = rel ? [cur[0] + lx, cur[1] + ly] : [lx, ly];
        pts.push(cur);
      } else if (c === 'Q') {
        var qx = num(), qy = num(), ex = num(), ey = num();
        var qc = rel ? [cur[0] + qx, cur[1] + qy] : [qx, qy];
        var qe = rel ? [cur[0] + ex, cur[1] + ey] : [ex, ey];
        for (var k = 1; k <= steps; k++) {
          var t = k / steps, mt = 1 - t;
          pts.push([mt * mt * cur[0] + 2 * mt * t * qc[0] + t * t * qe[0], mt * mt * cur[1] + 2 * mt * t * qc[1] + t * t * qe[1]]);
        }
        cur = qe;
      } else if (c === 'C') {
        var ax = num(), ay = num(), bx = num(), by = num(), cx = num(), cy = num();
        var c1 = rel ? [cur[0] + ax, cur[1] + ay] : [ax, ay];
        var c2 = rel ? [cur[0] + bx, cur[1] + by] : [bx, by];
        var ce = rel ? [cur[0] + cx, cur[1] + cy] : [cx, cy];
        for (var k2 = 1; k2 <= steps; k2++) {
          var t2 = k2 / steps, m2 = 1 - t2;
          pts.push([
            m2 * m2 * m2 * cur[0] + 3 * m2 * m2 * t2 * c1[0] + 3 * m2 * t2 * t2 * c2[0] + t2 * t2 * t2 * ce[0],
            m2 * m2 * m2 * cur[1] + 3 * m2 * m2 * t2 * c1[1] + 3 * m2 * t2 * t2 * c2[1] + t2 * t2 * t2 * ce[1]
          ]);
        }
        cur = ce;
      } else { i++; }
    }
    return pts;
  }

  function segDist(p, a, b) {
    var dx = b[0] - a[0], dy = b[1] - a[1];
    var l2 = dx * dx + dy * dy;
    if (!l2) return Math.hypot(p[0] - a[0], p[1] - a[1]);
    var t = clamp(((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2, 0, 1);
    return Math.hypot(p[0] - (a[0] + t * dx), p[1] - (a[1] + t * dy));
  }
  function polyDist(p, poly) {
    var m = Infinity;
    for (var i = 0; i < poly.length - 1; i++) m = Math.min(m, segDist(p, poly[i], poly[i + 1]));
    return m;
  }

  /* median mask stroke width: 2 x (max distance from outline samples to the median polyline) + pad */
  function computeMaskWidth(d, med, pad) {
    if (!med || med.length < 2) return 0;
    var pts = sampleOutline(d, 8), maxd = 0;
    for (var i = 0; i < pts.length; i++) maxd = Math.max(maxd, polyDist(pts[i], med));
    return Math.max(24, Math.ceil(2 * maxd + pad));
  }

  function medianPathD(med) {
    var s = 'M' + med[0][0] + ' ' + med[0][1];
    for (var i = 1; i < med.length; i++) s += ' L' + med[i][0] + ' ' + med[i][1];
    return s;
  }
  function medianLength(med) {
    var len = 0;
    for (var i = 1; i < med.length; i++) len += Math.hypot(med[i][0] - med[i - 1][0], med[i][1] - med[i - 1][1]);
    return len;
  }

  function el(name, attrs) {
    var n = document.createElementNS(SVGNS, name);
    if (attrs) for (var k in attrs) if (Object.prototype.hasOwnProperty.call(attrs, k)) n.setAttribute(k, attrs[k]);
    return n;
  }

  function mount(svg, data, opts) {
    if (!svg) throw new Error('HanziStrokeWriter.mount: svg element required');
    if (!data || !data.strokes || !data.strokes.length) throw new Error('HanziStrokeWriter.mount: data.strokes required');
    opts = opts || {};
    var strokes = data.strokes, medians = data.medians || [];
    var pad = opts.maskPad !== undefined ? opts.maskPad : 20;
    var fillColor = opts.fill || '#0c2725';
    var ghostFill = opts.ghostFill || 'rgba(12,39,37,.10)';
    var prefix = opts.idPrefix || ('hsw' + (++uid));
    var start = opts.start !== undefined ? opts.start : 0;
    var step = opts.step !== undefined ? opts.step : 0.42;

    if (!svg.getAttribute('viewBox')) svg.setAttribute('viewBox', '0 0 1024 1024');
    // clear a previous mount (re-mount safe)
    while (svg.firstChild) svg.removeChild(svg.firstChild);

    // y-UP Makemeahanzi data -> y-DOWN SVG space. This flip is NOT optional.
    var root = el('g', { 'class': 'hsw-root', transform: 'scale(1,-1) translate(0,-900)' });
    svg.appendChild(root);
    var defs = el('defs');
    root.appendChild(defs);

    var items = [], widths = [];
    strokes.forEach(function (d, i) {
      var med = medians[i] || [];
      var w = computeMaskWidth(d, med, pad);
      widths.push(w);

      var ghost = el('path', { 'class': 'hsw-ghost', d: d, fill: ghostFill, stroke: 'none' });
      root.appendChild(ghost);

      var fill = el('path', { 'class': 'hsw-fill', d: d, fill: fillColor, stroke: 'none' });
      var mask = null, line = null, len = 0;
      if (med.length > 1) {
        len = medianLength(med);
        mask = el('mask', {
          id: prefix + '-mask-' + i, maskUnits: 'userSpaceOnUse',
          x: '-120', y: '-260', width: '1264', height: '1500'
        });
        line = el('path', {
          'class': 'hsw-mask-line', d: medianPathD(med), fill: 'none', stroke: '#fff',
          'stroke-width': String(w), 'stroke-linecap': 'round', 'stroke-linejoin': 'round'
        });
        line.style.strokeDasharray = len.toFixed(1) + ' ' + len.toFixed(1);
        line.style.strokeDashoffset = len.toFixed(1);
        mask.appendChild(line);
        defs.appendChild(mask);
        fill.setAttribute('mask', 'url(#' + mask.id + ')');
      }
      root.appendChild(fill);
      items.push({ ghost: ghost, fill: fill, mask: mask, line: line, len: len, hasMask: !!mask });
    });

    var writer = {
      total: strokes.length,
      strokeWidths: widths,
      start: start,
      step: step,
      setTime: function (t) {
        return apply(t, true);
      },
      setProgress: function (p) {
        return apply(clamp(p, 0, 1) * strokes.length * step, false);
      }
    };

    function apply(tt, isTime) {
      var done = 0;
      for (var j = 0; j < items.length; j++) {
        var it = items[j];
        var pr = clamp((tt - j * step) / step, 0, 1);
        if (it.hasMask) it.line.style.strokeDashoffset = (it.len * (1 - ease(pr))).toFixed(1);
        if (pr <= 0) {
          it.ghost.style.opacity = '1';
          it.fill.style.opacity = '0';
        } else if (pr < 1) {
          it.ghost.style.opacity = '1';
          it.fill.style.opacity = '1';
          if (it.hasMask) it.fill.setAttribute('mask', 'url(#' + it.mask.id + ')');
        } else {
          it.ghost.style.opacity = '0';
          it.fill.style.opacity = '1';
          it.fill.removeAttribute('mask'); // full solid outline, no mask residue
          done++;
        }
      }
      return { done: done, total: items.length };
    }

    return writer;
  }

  global.HanziStrokeWriter = { mount: mount, computeMaskWidth: computeMaskWidth, sampleOutline: sampleOutline };
})(typeof window !== 'undefined' ? window : this);
