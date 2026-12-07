/* Data Studio — chart engine.
   Dependency-free SVG renderer shared by the SQL result visual, Pivot Chart, Dashboard and Analysis
   exhibits. Every chart is drawn with concrete colours (no CSS variables inside the SVG) so the
   markup stays correct when it is exported as SVG / PNG / HTML.

   Public API (window.StudioCharts):
     TYPES, PALETTES, TYPE_IDS          metadata used to build pickers
     draw(host, data, config, options)  render into `host`
     typeIcon(id)                       small inline icon for a chart type
     stateHtml(kind, title, message)    consistent empty / loading / error markup
     serialize(svg, options)            standalone SVG text
     toPng(svg, options)                Promise<Blob>

   data   = { categories: string[], series: [{ name, values: number[] }] }
   config = { type, palette, showLegend, showLabels, stacked, compact, title, subtitle, valueFormat,
              sort, smooth, cfMode, cfThreshold, cfHigh, cfLow, gaugeMax, bins, lightTheme } */
(function (global) {
  "use strict";

  var NS = "http://www.w3.org/2000/svg";
  var uidCounter = 0;

  // ---------------------------------------------------------------------------------------------
  // Metadata
  // ---------------------------------------------------------------------------------------------
  var ICONS = {
    bar: '<path d="M5 20V10M12 20V4M19 20v-7"/>',
    hbar: '<path d="M4 5h10M4 12h16M4 19h7"/>',
    stacked: '<rect x="4" y="12" width="4" height="8"/><rect x="4" y="7" width="4" height="5"/><rect x="10" y="9" width="4" height="11"/><rect x="10" y="4" width="4" height="5"/><rect x="16" y="14" width="4" height="6"/>',
    stacked100: '<rect x="4" y="3" width="5" height="18"/><path d="M4 12h5"/><rect x="14" y="3" width="5" height="18"/><path d="M14 8h5"/>',
    line: '<path d="M3 17l5-6 4 3 8-9"/>',
    area: '<path d="M3 19v-6l5-5 4 3 8-6v14z"/>',
    combo: '<path d="M5 20v-6M11 20v-9M17 20v-4"/><path d="M3 8l6-3 5 3 7-4"/>',
    waterfall: '<rect x="3" y="12" width="4" height="8"/><rect x="10" y="6" width="4" height="6"/><rect x="17" y="6" width="4" height="14"/><path d="M7 12h3M14 6h3"/>',
    pie: '<path d="M12 3v9h9"/><path d="M20.5 15A9 9 0 1 1 9 3.5"/>',
    donut: '<circle cx="12" cy="12" r="8"/><circle cx="12" cy="12" r="3.5"/>',
    scatter: '<circle cx="6" cy="16" r="1.4"/><circle cx="11" cy="9" r="1.4"/><circle cx="16" cy="14" r="1.4"/><circle cx="19" cy="6" r="1.4"/>',
    bubble: '<circle cx="8" cy="15" r="4"/><circle cx="17" cy="8" r="3"/><circle cx="16.5" cy="17" r="1.8"/>',
    histogram: '<path d="M4 20v-7h4v7M8 20V5h5v15M13 20v-9h4v9M17 20v-4h3v4"/>',
    box: '<rect x="7" y="8" width="10" height="8"/><path d="M12 3v5M12 16v5M7 12h10"/>',
    heatmap: '<rect x="4" y="4" width="7" height="7"/><rect x="13" y="4" width="7" height="7"/><rect x="4" y="13" width="7" height="7"/><rect x="13" y="13" width="7" height="7"/>',
    treemap: '<rect x="3" y="4" width="10" height="16"/><rect x="14" y="4" width="7" height="8"/><rect x="14" y="13" width="7" height="7"/>',
    funnel: '<path d="M3 5h18l-6 7v7l-6-2v-5z"/>',
    gauge: '<path d="M4 17a8 8 0 0 1 16 0"/><path d="M12 17l4-5"/>',
    radar: '<path d="M12 3l8 6-3 10H7L4 9z"/><path d="M12 8l4 3-1 5H9l-1-5z"/>',
    sankey: '<path d="M4 5h3M4 15h3M17 8h3M17 17h3"/><path d="M7 6c5 0 5 2 10 2M7 16c5 0 5 1 10 1M7 7c5 3 5 8 10 10"/>',
  };
  var TYPES = [
    { id: "bar", label: "Column", group: "Compare", hint: "Compare values across categories" },
    { id: "hbar", label: "Bar", group: "Compare", hint: "Ranked comparison with long category names" },
    { id: "stacked", label: "Stacked column", group: "Compare", hint: "Parts of a whole per category" },
    { id: "stacked100", label: "100% stacked", group: "Compare", hint: "Share of each series per category" },
    { id: "combo", label: "Combo", group: "Compare", hint: "First series as columns, others as lines on a second axis" },
    { id: "line", label: "Line", group: "Trend", hint: "Trend over an ordered axis" },
    { id: "area", label: "Area", group: "Trend", hint: "Trend with volume emphasis" },
    { id: "waterfall", label: "Waterfall", group: "Trend", hint: "Running total of increases and decreases" },
    { id: "pie", label: "Pie", group: "Composition", hint: "Share of total" },
    { id: "donut", label: "Donut", group: "Composition", hint: "Share of total with a headline figure" },
    { id: "treemap", label: "Treemap", group: "Composition", hint: "Hierarchy-style share of total" },
    { id: "funnel", label: "Funnel", group: "Composition", hint: "Stage-by-stage conversion" },
    { id: "histogram", label: "Histogram", group: "Distribution", hint: "How values are distributed" },
    { id: "box", label: "Box plot", group: "Distribution", hint: "Median, quartiles and outliers per series" },
    { id: "heatmap", label: "Heatmap", group: "Distribution", hint: "Category × series intensity matrix" },
    { id: "scatter", label: "Scatter", group: "Relationship", hint: "Numeric X against a measure" },
    { id: "bubble", label: "Bubble", group: "Relationship", hint: "Scatter with a size measure (second series)" },
    { id: "radar", label: "Radar", group: "Relationship", hint: "Compare series across several dimensions" },
    { id: "gauge", label: "Gauge", group: "Relationship", hint: "A single value against a target or maximum" },
    { id: "sankey", label: "Sankey", group: "Relationship", hint: "Flow from categories (left) to series (right)" },
  ];
  var TYPE_MAP = {};
  TYPES.forEach(function (t) { TYPE_MAP[t.id] = t; });
  var TYPE_IDS = TYPES.map(function (t) { return t.id; });

  var PALETTES = [
    { id: "", label: "Studio", colors: null },
    { id: "powerbi", label: "Corporate", colors: ["#118dff", "#12239e", "#e66c37", "#6b007b", "#e044a7", "#744ec2", "#d9b300", "#d64550"] },
    { id: "tableau", label: "Tableau", colors: ["#4e79a7", "#f28e2b", "#e15759", "#76b7b2", "#59a14f", "#edc948", "#b07aa1", "#ff9da7"] },
    { id: "ocean", label: "Ocean", colors: ["#0e7490", "#0891b2", "#06b6d4", "#38bdf8", "#2563eb", "#1d4ed8", "#0284c7", "#14b8a6"] },
    { id: "sunset", label: "Sunset", colors: ["#f97316", "#fb923c", "#f59e0b", "#ef4444", "#ec4899", "#d946ef", "#a855f7", "#f43f5e"] },
    { id: "forest", label: "Forest", colors: ["#15803d", "#16a34a", "#65a30d", "#84cc16", "#0d9488", "#059669", "#4d7c0f", "#10b981"] },
    { id: "berry", label: "Berry", colors: ["#be123c", "#db2777", "#a21caf", "#7e22ce", "#6366f1", "#8b5cf6", "#c026d3", "#e11d48"] },
    { id: "pastel", label: "Pastel", colors: ["#8fb8ed", "#f4b183", "#a9d18e", "#ffd966", "#c9a7e8", "#8dd3c7", "#f4a6c0", "#b8c4cf"] },
    { id: "mono", label: "Mono", colors: ["#475569", "#64748b", "#94a3b8", "#334155", "#78716c", "#a8a29e", "#52525b", "#71717a"] },
  ];
  var STUDIO_LIGHT = ["#0f9f80", "#2f7cf6", "#e4a11b", "#d94f8a", "#7c6cf6", "#0e8fa8", "#e2683b", "#6b8e23"];

  var LIGHT_THEME = {
    dark: false, text0: "#18222d", text1: "#4b5563", text2: "#7a8694", bg: "#ffffff", surface: "#eef2f6",
    pos: "#12a37f", neg: "#e5484d", warn: "#e4a11b", total: "#3b82f6",
  };
  var ZOOMABLE = { bar: 1, stacked: 1, stacked100: 1, line: 1, area: 1, combo: 1, waterfall: 1 };
  var SERIES_LEGEND = { bar: 1, hbar: 1, stacked: 1, stacked100: 1, line: 1, area: 1, combo: 1, radar: 1, scatter: 1 };

  // ---------------------------------------------------------------------------------------------
  // Small helpers
  // ---------------------------------------------------------------------------------------------
  function isNum(v) { return typeof v === "number" && isFinite(v); }
  function numOrNull(v) {
    if (isNum(v)) return v;
    if (typeof v === "string" && v.trim()) {
      var n = Number(v.replace(/[$,%\s]/g, ""));
      return isFinite(n) ? n : null;
    }
    return null;
  }
  function clamp(n, lo, hi) { return Math.max(lo, Math.min(hi, n)); }
  function esc(value) {
    return String(value == null ? "" : value).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }
  function trunc(text, max) {
    text = String(text == null ? "" : text);
    return text.length > max ? text.slice(0, Math.max(1, max - 1)) + "…" : text;
  }
  function textWidth(text, size) { return String(text).length * (size || 10) * 0.56; }
  function fixed(n) { return Math.round(n * 100) / 100; }
  function el(tag, attrs, text) {
    var node = document.createElementNS(NS, tag);
    if (attrs) Object.keys(attrs).forEach(function (key) { if (attrs[key] != null) node.setAttribute(key, attrs[key]); });
    if (text != null) node.textContent = text;
    return node;
  }
  function add(parent, tag, attrs, text) {
    var node = el(tag, attrs, text);
    parent.appendChild(node);
    return node;
  }
  function parseColor(input) {
    var s = String(input || "").trim();
    var m = /^#([0-9a-f]{3})$/i.exec(s);
    if (m) return [parseInt(m[1][0] + m[1][0], 16), parseInt(m[1][1] + m[1][1], 16), parseInt(m[1][2] + m[1][2], 16)];
    m = /^#([0-9a-f]{6})/i.exec(s);
    if (m) return [parseInt(m[1].slice(0, 2), 16), parseInt(m[1].slice(2, 4), 16), parseInt(m[1].slice(4, 6), 16)];
    m = /^rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)/i.exec(s);
    if (m) return [Number(m[1]), Number(m[2]), Number(m[3])];
    return null;
  }
  function mix(a, b, t) {
    var ca = parseColor(a), cb = parseColor(b);
    if (!ca || !cb) return t < 0.5 ? a : b;
    var out = [0, 1, 2].map(function (i) { return Math.round(ca[i] + (cb[i] - ca[i]) * clamp(t, 0, 1)); });
    return "rgb(" + out.join(",") + ")";
  }
  function luminance(color) {
    var c = parseColor(color);
    if (!c) return 0.5;
    return (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]) / 255;
  }
  function niceTicks(min, max, count) {
    if (!isFinite(min) || !isFinite(max)) return { min: 0, max: 1, step: 1, ticks: [0, 1] };
    if (min === max) { max = min === 0 ? 1 : min + Math.abs(min) * 0.1; }
    var span = max - min;
    var step0 = span / Math.max(1, count);
    var mag = Math.pow(10, Math.floor(Math.log(step0) / Math.LN10));
    var norm = step0 / mag;
    var step = (norm <= 1 ? 1 : norm <= 2 ? 2 : norm <= 2.5 ? 2.5 : norm <= 5 ? 5 : 10) * mag;
    var lo = Math.floor(min / step) * step;
    var hi = Math.ceil(max / step) * step;
    var ticks = [];
    for (var v = lo; v <= hi + step * 0.001; v += step) ticks.push(Number(v.toFixed(10)));
    return { min: lo, max: hi, step: step, ticks: ticks };
  }
  function quantile(sorted, q) {
    if (!sorted.length) return 0;
    var pos = (sorted.length - 1) * q;
    var base = Math.floor(pos);
    var rest = pos - base;
    return sorted[base + 1] !== undefined ? sorted[base] + rest * (sorted[base + 1] - sorted[base]) : sorted[base];
  }

  function formatter(cfg) {
    var mode = cfg.valueFormat || "auto";
    function compactNum(v) {
      var a = Math.abs(v);
      if (a >= 1e9) return fixed(v / 1e9) + "B";
      if (a >= 1e6) return fixed(v / 1e6) + "M";
      if (a >= 1e4) return fixed(v / 1e3) + "K";
      return new Intl.NumberFormat(undefined, { maximumFractionDigits: a < 10 ? 2 : a < 1000 ? 1 : 0 }).format(v);
    }
    function fullNum(v) {
      var a = Math.abs(v);
      return new Intl.NumberFormat(undefined, { maximumFractionDigits: a < 1000 ? 2 : 0 }).format(v);
    }
    function axis(v) {
      if (!isNum(v)) return "";
      if (mode === "percent") return compactNum(v) + "%";
      if (mode === "currency") return (v < 0 ? "-" : "") + "$" + compactNum(Math.abs(v));
      if (mode === "number") return fullNum(v);
      return compactNum(v);
    }
    function full(v) {
      if (!isNum(v)) return "—";
      if (mode === "percent") return fullNum(v) + "%";
      if (mode === "currency") return (v < 0 ? "-" : "") + "$" + fullNum(Math.abs(v));
      if (mode === "compact") return compactNum(v);
      return fullNum(v);
    }
    return { axis: axis, full: full };
  }

  function readTheme(light) {
    if (light) return LIGHT_THEME;
    var cs = getComputedStyle(document.documentElement);
    function v(name, fallback) { return (cs.getPropertyValue(name) || "").trim() || fallback; }
    var dark = document.documentElement.getAttribute("data-theme") === "dark";
    return {
      dark: dark,
      text0: v("--text-0", dark ? "#fafafa" : "#0a0a0a"),
      text1: v("--text-1", dark ? "#d4d4d4" : "#242424"),
      text2: v("--text-2", dark ? "#a3a3a3" : "#5f5f5f"),
      bg: v("--bg-1", dark ? "#141414" : "#ffffff"),
      surface: dark ? "#222a33" : "#eef2f6",
      pos: dark ? "#34d399" : "#12a37f",
      neg: dark ? "#f87171" : "#e5484d",
      warn: dark ? "#f4c95d" : "#e4a11b",
      total: dark ? "#6ea8ff" : "#3b82f6",
    };
  }
  function paletteColors(id, count, light) {
    var list = null;
    for (var i = 0; i < PALETTES.length; i++) if (PALETTES[i].id === (id || "") && PALETTES[i].colors) list = PALETTES[i].colors;
    if (!list) {
      list = [];
      var cs = light ? null : getComputedStyle(document.documentElement);
      for (var k = 1; k <= 8; k++) {
        var value = cs ? (cs.getPropertyValue("--studio-chart-" + k) || "").trim() : "";
        list.push(value || STUDIO_LIGHT[k - 1]);
      }
    }
    var out = [];
    for (var j = 0; j < count; j++) out.push(list[j % list.length]);
    return out;
  }

  function stateHtml(kind, title, message, extraHtml) {
    var glyph = kind === "loading" ? '<span class="chart-state-spinner"></span>'
      : kind === "error" ? '<svg viewBox="0 0 24 24" class="ico" aria-hidden="true"><path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18v.5"/></svg>'
      : '<svg viewBox="0 0 24 24" class="ico" aria-hidden="true">' + ICONS.bar + "</svg>";
    return '<div class="chart-state ' + esc(kind || "empty") + '"><div class="chart-state-glyph">' + glyph + "</div>" +
      (title ? "<strong>" + esc(title) + "</strong>" : "") + (message ? "<span>" + esc(message) + "</span>" : "") + (extraHtml || "") + "</div>";
  }
  function typeIcon(id) {
    return '<svg class="ico chart-type-ico" viewBox="0 0 24 24" aria-hidden="true">' + (ICONS[id] || ICONS.bar) + "</svg>";
  }

  // ---------------------------------------------------------------------------------------------
  // Tooltip
  // ---------------------------------------------------------------------------------------------
  var tipEl = null;
  function tooltip() {
    if (!tipEl || !document.body.contains(tipEl)) {
      tipEl = document.createElement("div");
      tipEl.className = "chart-tooltip";
      document.body.appendChild(tipEl);
    }
    return tipEl;
  }
  function hideTip() { if (tipEl) tipEl.classList.remove("show"); }
  function showTip(e, title, rows) {
    var node = tooltip();
    var html = '<div class="tt-title">' + esc(title) + "</div>";
    (rows || []).forEach(function (row) {
      html += '<div class="tt-row">' + (row.color ? '<i class="tt-dot" style="background:' + esc(row.color) + '"></i>' : "") +
        '<span class="tt-name">' + esc(row.label) + '</span><span class="tt-val">' + esc(row.value) + "</span></div>";
    });
    node.innerHTML = html;
    node.classList.add("show");
    var pad = 12;
    var w = node.offsetWidth || 180, h = node.offsetHeight || 60;
    var left = e.clientX + 16, top = e.clientY + 16;
    if (left + w > window.innerWidth - pad) left = e.clientX - w - 16;
    if (top + h > window.innerHeight - pad) top = e.clientY - h - 12;
    node.style.left = Math.max(8, left) + "px";
    node.style.top = Math.max(8, top) + "px";
  }
  function bindTips(ctx) {
    var svg = ctx.svg;
    svg.addEventListener("pointermove", function (e) {
      var target = e.target && e.target.closest ? e.target.closest(".chart-el") : null;
      if (!target || !target.__tip) { if (!ctx.crossActive) { hideTip(); setDim(svg, null); } return; }
      showTip(e, target.__tip.title, target.__tip.rows);
      setDim(svg, target);
    });
    svg.addEventListener("pointerleave", function () { hideTip(); setDim(svg, null); });
  }
  function setDim(svg, target) {
    var cls = svg.getAttribute("class") || "";
    var dimmed = cls.indexOf(" is-dim") >= 0;
    if (!target) {
      if (dimmed) svg.setAttribute("class", cls.replace(" is-dim", ""));
      var old = svg.querySelector(".is-hl");
      if (old) old.classList.remove("is-hl");
      return;
    }
    if (!dimmed) svg.setAttribute("class", cls + " is-dim");
    var prev = svg.querySelector(".is-hl");
    if (prev && prev !== target) prev.classList.remove("is-hl");
    target.classList.add("is-hl");
  }
  function highlightSeries(svg, idx) {
    var nodes = svg.querySelectorAll("[data-s]");
    for (var i = 0; i < nodes.length; i++) {
      var on = idx == null || nodes[i].getAttribute("data-s") === String(idx);
      nodes[i].classList.toggle("s-faded", !on);
    }
  }
  function tipOn(node, title, rows) {
    node.__tip = { title: title, rows: rows };
    node.setAttribute("class", ((node.getAttribute("class") || "") + " chart-el").trim());
    return node;
  }

  // ---------------------------------------------------------------------------------------------
  // Drawing primitives
  // ---------------------------------------------------------------------------------------------
  function text(parent, x, y, str, o) {
    o = o || {};
    var node = el("text", {
      x: fixed(x), y: fixed(y), "text-anchor": o.anchor || "start", "font-size": o.size || 10,
      fill: o.fill, "font-weight": o.weight, "dominant-baseline": o.baseline, opacity: o.opacity,
      "text-decoration": o.decoration,
      transform: o.rotate ? "rotate(" + o.rotate + " " + fixed(x) + " " + fixed(y) + ")" : null,
    }, str);
    if (o.cls) node.setAttribute("class", o.cls);
    if (o.events === false) node.setAttribute("pointer-events", "none");
    parent.appendChild(node);
    return node;
  }
  function rrPath(x, y, w, h, r) {
    var tl = r[0], tr = r[1], br = r[2], bl = r[3];
    return "M" + fixed(x + tl) + "," + fixed(y) + "H" + fixed(x + w - tr) + "Q" + fixed(x + w) + "," + fixed(y) + " " + fixed(x + w) + "," + fixed(y + tr) +
      "V" + fixed(y + h - br) + "Q" + fixed(x + w) + "," + fixed(y + h) + " " + fixed(x + w - br) + "," + fixed(y + h) +
      "H" + fixed(x + bl) + "Q" + fixed(x) + "," + fixed(y + h) + " " + fixed(x) + "," + fixed(y + h - bl) +
      "V" + fixed(y + tl) + "Q" + fixed(x) + "," + fixed(y) + " " + fixed(x + tl) + "," + fixed(y) + "Z";
  }
  // `side` is the edge that carries the rounded corners (the "end" of the bar).
  function barShape(x, y, w, h, side, radius) {
    var r = clamp(radius, 0, Math.min(w, h) / 2);
    var corners = side === "top" ? [r, r, 0, 0] : side === "bottom" ? [0, 0, r, r] : side === "right" ? [0, r, r, 0] : side === "left" ? [r, 0, 0, r] : [r, r, r, r];
    return rrPath(x, y, Math.max(0.5, w), Math.max(0.5, h), corners);
  }
  function linePath(points, smooth) {
    // points: [{x, y} | null]; null breaks the line.
    var segments = [], current = [];
    points.forEach(function (p) {
      if (!p) { if (current.length) segments.push(current); current = []; } else current.push(p);
    });
    if (current.length) segments.push(current);
    return segments.map(function (seg) {
      if (seg.length === 1) return "M" + fixed(seg[0].x) + "," + fixed(seg[0].y) + "h0.01";
      if (!smooth || seg.length < 3) return seg.map(function (p, i) { return (i ? "L" : "M") + fixed(p.x) + "," + fixed(p.y); }).join("");
      return monotone(seg);
    }).join("");
  }
  function monotone(pts) {
    var n = pts.length, dx = [], dy = [], m = [], t = [];
    for (var i = 0; i < n - 1; i++) {
      dx.push(pts[i + 1].x - pts[i].x);
      dy.push(pts[i + 1].y - pts[i].y);
      m.push(dx[i] ? dy[i] / dx[i] : 0);
    }
    t.push(m[0]);
    for (var j = 1; j < n - 1; j++) t.push(m[j - 1] * m[j] <= 0 ? 0 : (m[j - 1] + m[j]) / 2);
    t.push(m[n - 2]);
    for (var k = 0; k < n - 1; k++) {
      if (m[k] === 0) { t[k] = 0; t[k + 1] = 0; continue; }
      var a = t[k] / m[k], b = t[k + 1] / m[k], s = a * a + b * b;
      if (s > 9) { var tau = 3 / Math.sqrt(s); t[k] = tau * a * m[k]; t[k + 1] = tau * b * m[k]; }
    }
    var d = "M" + fixed(pts[0].x) + "," + fixed(pts[0].y);
    for (var q = 0; q < n - 1; q++) {
      var x1 = pts[q].x + dx[q] / 3, y1 = pts[q].y + t[q] * dx[q] / 3;
      var x2 = pts[q + 1].x - dx[q] / 3, y2 = pts[q + 1].y - t[q + 1] * dx[q] / 3;
      d += "C" + fixed(x1) + "," + fixed(y1) + " " + fixed(x2) + "," + fixed(y2) + " " + fixed(pts[q + 1].x) + "," + fixed(pts[q + 1].y);
    }
    return d;
  }
  function gradient(ctx, color, top, bottom) {
    var id = "kfg" + (++uidCounter);
    var g = add(ctx.defs, "linearGradient", { id: id, x1: 0, y1: 0, x2: 0, y2: 1 });
    add(g, "stop", { offset: "0%", "stop-color": color, "stop-opacity": top });
    add(g, "stop", { offset: "100%", "stop-color": color, "stop-opacity": bottom });
    return "url(#" + id + ")";
  }

  // Conditional formatting for bar-like marks.
  function cfStyle(ctx, value, base, stats) {
    var cfg = ctx.cfg, mode = cfg.cfMode;
    // Colour rules only make sense when colour is not already identifying a series.
    var singleSeries = ctx.vis.length === 1 || ctx.type === "combo" || ctx.type === "histogram";
    if (!mode || mode === "none" || !isNum(value) || !singleSeries) return { fill: base, opacity: 1 };
    if (mode === "threshold") {
      var thr = isNum(numOrNull(cfg.cfThreshold)) ? numOrNull(cfg.cfThreshold) : stats.mean;
      return { fill: value >= thr ? (cfg.cfHigh || ctx.theme.pos) : (cfg.cfLow || ctx.theme.neg), opacity: 1 };
    }
    if (mode === "gradient") {
      var t = stats.max === stats.min ? 1 : (value - stats.min) / (stats.max - stats.min);
      return { fill: base, opacity: fixed(0.3 + 0.7 * t) };
    }
    return { fill: base, opacity: 1 };
  }
  function seriesStats(series) {
    var vals = [];
    series.forEach(function (s) { s.values.forEach(function (v) { if (isNum(v)) vals.push(v); }); });
    var sum = vals.reduce(function (a, b) { return a + b; }, 0);
    return { min: vals.length ? Math.min.apply(null, vals) : 0, max: vals.length ? Math.max.apply(null, vals) : 0, mean: vals.length ? sum / vals.length : 0 };
  }

  // ---------------------------------------------------------------------------------------------
  // Frame (axes, grid) shared by cartesian charts
  // ---------------------------------------------------------------------------------------------
  function makeFrame(ctx, o) {
    o = o || {};
    var compact = ctx.compact, W = ctx.width, H = ctx.height;
    var top = ctx.top + (compact ? 6 : 10);
    var longest = function (list) { return list.reduce(function (m, s) { return Math.max(m, String(s).length); }, 0); };
    var left, right = o.rightLabels ? longest(o.rightLabels) * 5.8 + 14 : (compact ? 10 : 18);
    if (o.catLeft) left = clamp(longest(o.catLeft.map(function (c) { return trunc(c, 22); })) * 5.8 + 18, 44, W * 0.42);
    else left = Math.max(compact ? 32 : 42, longest(o.yLabels || []) * 5.8 + (compact ? 12 : 16));
    var w = Math.max(40, W - left - right);
    var bottom = compact ? 22 : 30, rotate = false, step = 1;
    if (o.xLabels) {
      var n = o.xLabels.length, slot = w / Math.max(1, n);
      var maxChars = compact ? 9 : 16;
      var lens = Math.min(maxChars, longest(o.xLabels));
      var lw = lens * 5.6 + 10;
      if (!compact && lw > slot && n <= 40) {
        rotate = true; step = Math.max(1, Math.ceil(14 / slot)); bottom = 18 + Math.min(lens * 5.6 * 0.58, 64);
      } else {
        step = Math.max(1, Math.ceil(lw / slot));
      }
    }
    if (o.bottom) bottom = o.bottom;
    var h = Math.max(30, H - top - bottom);
    return { x0: left, y0: top, w: w, h: h, x1: left + w, y1: top + h, rotate: rotate, step: step, maxChars: compact ? 9 : 16 };
  }
  function drawGrid(ctx, f, scale, side, vertical) {
    var g = add(ctx.svg, "g", { "pointer-events": "none" });
    var fs = ctx.compact ? 9 : 10;
    scale.ticks.forEach(function (tick) {
      var p = scale.px(tick);
      var zero = tick === 0 && scale.min < 0;
      if (vertical) {
        add(g, "line", { x1: fixed(p), x2: fixed(p), y1: f.y0, y2: f.y1, stroke: zero ? ctx.theme.text2 : ctx.theme.text2, "stroke-opacity": zero ? 0.6 : 0.16, "stroke-dasharray": zero ? null : "3 4" });
        text(g, p, f.y1 + 15, ctx.fmt.axis(tick), { anchor: "middle", size: fs, fill: ctx.theme.text2 });
      } else {
        add(g, "line", { x1: f.x0, x2: f.x1, y1: fixed(p), y2: fixed(p), stroke: ctx.theme.text2, "stroke-opacity": zero ? 0.6 : 0.16, "stroke-dasharray": zero ? null : "3 4" });
        if (side === "right") text(g, f.x1 + 8, p + 3.5, ctx.fmt.axis(tick), { size: fs, fill: ctx.theme.text2 });
        else text(g, f.x0 - 8, p + 3.5, ctx.fmt.axis(tick), { anchor: "end", size: fs, fill: ctx.theme.text2 });
      }
    });
  }
  function drawXAxis(ctx, f, labels, xAt) {
    var g = add(ctx.svg, "g", { "pointer-events": "none" });
    add(g, "line", { x1: f.x0, x2: f.x1, y1: f.y1, y2: f.y1, stroke: ctx.theme.text2, "stroke-opacity": 0.35 });
    var fs = ctx.compact ? 9 : 10;
    labels.forEach(function (label, i) {
      if (i % f.step !== 0) return;
      var x = xAt(i), str = trunc(label, f.maxChars);
      if (f.rotate) text(g, x + 3, f.y1 + 12, str, { anchor: "end", size: fs, fill: ctx.theme.text2, rotate: -35 });
      else text(g, x, f.y1 + 15, str, { anchor: "middle", size: fs, fill: ctx.theme.text2 });
    });
  }
  function valueScale(min, max, count, from, to) {
    var s = niceTicks(min, max, count);
    s.px = function (v) { return from + (v - s.min) / (s.max - s.min || 1) * (to - from); };
    return s;
  }
  function tickCount(ctx, f, vertical) {
    var span = vertical ? f.w : f.h;
    return ctx.compact ? 3 : clamp(Math.round(span / (vertical ? 90 : 46)), 3, 7);
  }

  // Cross-hair, band, hover markers and drag-to-zoom on top of a category axis.
  function attachCross(ctx, f, o) {
    var svg = ctx.svg, horizontal = !!o.horizontal;
    var ui = add(svg, "g", { class: "chart-ui" });
    var band = add(ui, "rect", { fill: ctx.theme.text0, "fill-opacity": 0.07, display: "none", "pointer-events": "none" });
    var markers = (o.markers || []).map(function (m) {
      return add(ui, "circle", { r: 4.5, fill: m.color, stroke: ctx.theme.bg, "stroke-width": 2, display: "none", "pointer-events": "none" });
    });
    var brush = add(ui, "rect", { fill: ctx.theme.text0, "fill-opacity": 0.1, stroke: ctx.theme.text2, "stroke-dasharray": "3 3", display: "none", "pointer-events": "none" });
    var hit = add(ui, "rect", { x: f.x0, y: f.y0, width: f.w, height: f.h, fill: "transparent" });
    var zoomable = !ctx.compact && !horizontal && ZOOMABLE[ctx.type] && o.count > 2 && ctx.options.zoom !== false;
    if (zoomable) hit.style.cursor = "crosshair";
    var drag = null;
    function indexAt(e) {
      var rect = hit.getBoundingClientRect();
      var scale = (horizontal ? f.h : f.w) / ((horizontal ? rect.height : rect.width) || 1);
      var p = horizontal ? (e.clientY - rect.top) * scale : (e.clientX - rect.left) * scale;
      var slot = (horizontal ? f.h : f.w) / o.count;
      return clamp(Math.floor(p / slot), 0, o.count - 1);
    }
    function show(i, e) {
      var slot = (horizontal ? f.h : f.w) / o.count;
      if (horizontal) { band.setAttribute("x", f.x0); band.setAttribute("width", f.w); band.setAttribute("y", fixed(f.y0 + i * slot)); band.setAttribute("height", fixed(slot)); }
      else { band.setAttribute("y", f.y0); band.setAttribute("height", f.h); band.setAttribute("x", fixed(f.x0 + i * slot)); band.setAttribute("width", fixed(slot)); }
      band.setAttribute("display", "");
      (o.markers || []).forEach(function (m, k) {
        var pos = m.at(i);
        if (pos) { markers[k].setAttribute("cx", fixed(pos.x)); markers[k].setAttribute("cy", fixed(pos.y)); markers[k].setAttribute("display", ""); }
        else markers[k].setAttribute("display", "none");
      });
      var info = o.info(i);
      showTip(e, info.title, info.rows);
    }
    function clear() {
      band.setAttribute("display", "none");
      markers.forEach(function (m) { m.setAttribute("display", "none"); });
      ctx.crossActive = false;
      hideTip();
    }
    hit.addEventListener("pointermove", function (e) {
      if (drag) {
        var rect = hit.getBoundingClientRect();
        var k = f.w / (rect.width || 1);
        var x0 = Math.min(drag.x, e.clientX), x1 = Math.max(drag.x, e.clientX);
        if (x1 - x0 > 4) {
          drag.moved = true;
          brush.setAttribute("x", fixed(f.x0 + (x0 - rect.left) * k));
          brush.setAttribute("width", fixed((x1 - x0) * k));
          brush.setAttribute("y", f.y0);
          brush.setAttribute("height", f.h);
          brush.setAttribute("display", "");
          band.setAttribute("display", "none");
          hideTip();
        }
        return;
      }
      ctx.crossActive = true;
      show(indexAt(e), e);
    });
    hit.addEventListener("pointerleave", function () { if (!drag) clear(); });
    if (zoomable) {
      hit.addEventListener("pointerdown", function (e) {
        if (e.button !== 0) return;
        drag = { x: e.clientX, i0: indexAt(e), moved: false };
        try { hit.setPointerCapture(e.pointerId); } catch (err) { /* ignore */ }
      });
      hit.addEventListener("pointerup", function (e) {
        if (!drag) return;
        var d = drag;
        drag = null;
        brush.setAttribute("display", "none");
        try { hit.releasePointerCapture(e.pointerId); } catch (err) { /* ignore */ }
        if (!d.moved) return;
        var a = Math.min(d.i0, indexAt(e)), b = Math.max(d.i0, indexAt(e));
        if (b - a < 1) return;
        var host = ctx.host;
        var base = ctx.offset || 0;
        host.__kfZoom = { key: ctx.zoomKey, from: base + a, to: base + b };
        clear();
        draw(host, host.__kfData, host.__kfConfig, host.__kfOptions);
      });
      hit.addEventListener("dblclick", function () {
        if (ctx.host.__kfZoom) { ctx.host.__kfZoom = null; draw(ctx.host, ctx.host.__kfData, ctx.host.__kfConfig, ctx.host.__kfOptions); }
      });
    }
  }

  // ---------------------------------------------------------------------------------------------
  // Cartesian renderers
  // ---------------------------------------------------------------------------------------------
  function drawColumns(ctx, mode) {
    // mode: "grouped" | "stacked" | "percent"
    var cats = ctx.cats, vis = ctx.vis, n = cats.length;
    var totals = cats.map(function (_, ci) { return vis.reduce(function (a, s) { return a + Math.abs(s.values[ci] || 0); }, 0); });
    var lo = 0, hi = 0;
    if (mode === "percent") { lo = 0; hi = 1; }
    else if (mode === "stacked") {
      cats.forEach(function (_, ci) {
        var pos = 0, neg = 0;
        vis.forEach(function (s) { var v = s.values[ci] || 0; if (v >= 0) pos += v; else neg += v; });
        hi = Math.max(hi, pos); lo = Math.min(lo, neg);
      });
    } else {
      vis.forEach(function (s) { s.values.forEach(function (v) { if (isNum(v)) { hi = Math.max(hi, v); lo = Math.min(lo, v); } }); });
    }
    var scale = valueScale(lo, hi, ctx.compact ? 3 : 5, 0, 1);
    var tmp = { fmt: mode === "percent" ? { axis: function (v) { return fixed(v * 100) + "%"; } } : ctx.fmt };
    var yLabels = scale.ticks.map(tmp.fmt.axis);
    var f = makeFrame(ctx, { yLabels: yLabels, xLabels: cats });
    scale.px = function (v) { return f.y1 - (v - scale.min) / (scale.max - scale.min || 1) * f.h; };
    var gridCtx = Object.assign({}, ctx, { fmt: tmp.fmt });
    drawGrid(gridCtx, f, scale, "left", false);
    drawXAxis(ctx, f, cats, function (i) { return f.x0 + (i + 0.5) * (f.w / n); });
    var slot = f.w / n, groupW = Math.min(slot * (ctx.compact ? 0.78 : 0.7), mode === "grouped" ? 64 * vis.length : 72);
    var barW = mode === "grouped" ? groupW / vis.length : groupW;
    var gap = mode === "grouped" && vis.length > 1 ? Math.min(2, barW * 0.12) : 0;
    var stats = seriesStats(vis);
    var g = add(ctx.svg, "g", { "pointer-events": "none" });
    var radius = Math.min(4, barW / 3);
    var zeroY = scale.px(0);
    cats.forEach(function (cat, ci) {
      var pos = 0, neg = 0;
      vis.forEach(function (s, si) {
        var raw = s.values[ci];
        if (!isNum(raw)) return;
        var v = mode === "percent" ? (totals[ci] ? Math.abs(raw) / totals[ci] : 0) : raw;
        var x, y, h, side;
        if (mode === "grouped") {
          x = f.x0 + ci * slot + (slot - groupW) / 2 + si * barW + gap / 2;
          y = v >= 0 ? scale.px(v) : zeroY; h = Math.abs(scale.px(v) - zeroY); side = v >= 0 ? "top" : "bottom";
        } else {
          x = f.x0 + ci * slot + (slot - groupW) / 2;
          var from = v >= 0 ? pos : neg, to = from + v;
          if (v >= 0) pos = to; else neg = to;
          y = Math.min(scale.px(from), scale.px(to)); h = Math.abs(scale.px(to) - scale.px(from));
          side = "none";
        }
        var style = mode === "grouped" ? cfStyle(ctx, v, s.color, stats) : { fill: s.color, opacity: 1 };
        var w = Math.max(1, barW - gap);
        var shape = mode === "grouped" ? barShape(x, y, w, Math.max(1, h), side, radius) : barShape(x, y, w, Math.max(0.8, h), "none", 0);
        add(g, "path", { d: shape, fill: style.fill, "fill-opacity": style.opacity, "data-s": s.idx, stroke: mode === "grouped" ? null : ctx.theme.bg, "stroke-width": mode === "grouped" ? null : 0.8 });
        if (ctx.cfg.showLabels) {
          var label = mode === "percent" ? fixed(v * 100) + "%" : ctx.fmt.axis(v);
          if (mode === "grouped" && vis.length <= 4 && h > 12 && barW > 18) text(g, x + w / 2, v >= 0 ? y - 4 : y + h + 11, label, { anchor: "middle", size: 9, fill: ctx.theme.text1 });
          else if (mode !== "grouped" && h > 14 && w > 26) text(g, x + w / 2, y + h / 2 + 3.5, label, { anchor: "middle", size: 9, fill: luminance(s.color) > 0.62 ? "#1b2430" : "#ffffff" });
        }
      });
    });
    attachCross(ctx, f, {
      count: n,
      info: function (i) {
        var rows = vis.map(function (s) {
          var raw = s.values[i];
          var value = ctx.fmt.full(raw);
          if (mode === "percent") value += "  (" + fixed((totals[i] ? Math.abs(raw || 0) / totals[i] : 0) * 100) + "%)";
          return { color: s.color, label: s.name, value: value };
        });
        if (mode !== "grouped" && vis.length > 1) rows.push({ label: "Total", value: ctx.fmt.full(vis.reduce(function (a, s) { return a + (s.values[i] || 0); }, 0)) });
        return { title: cats[i], rows: rows };
      },
    });
  }

  function drawHBar(ctx) {
    var cats = ctx.cats.slice(0, 40), vis = ctx.vis, n = cats.length;
    var stacked = !!ctx.cfg.stacked && vis.length > 1;
    var lo = 0, hi = 0;
    cats.forEach(function (_, ci) {
      if (stacked) {
        var pos = 0, neg = 0;
        vis.forEach(function (s) { var v = s.values[ci] || 0; if (v >= 0) pos += v; else neg += v; });
        hi = Math.max(hi, pos); lo = Math.min(lo, neg);
      } else vis.forEach(function (s) { var v = s.values[ci]; if (isNum(v)) { hi = Math.max(hi, v); lo = Math.min(lo, v); } });
    });
    var f = makeFrame(ctx, { catLeft: cats, bottom: ctx.compact ? 22 : 28 });
    var scale = valueScale(lo, hi, tickCount(ctx, f, true), f.x0, f.x1);
    drawGrid(ctx, f, scale, "bottom", true);
    var slot = f.h / n, groupH = Math.min(slot * 0.72, 30 * vis.length);
    var barH = stacked ? groupH : groupH / vis.length;
    var stats = seriesStats(vis);
    var g = add(ctx.svg, "g", { "pointer-events": "none" });
    var zeroX = scale.px(0);
    cats.forEach(function (cat, ci) {
      var y0 = f.y0 + ci * slot + (slot - groupH) / 2;
      text(g, f.x0 - 8, f.y0 + (ci + 0.5) * slot + 3.5, trunc(cat, 22), { anchor: "end", size: ctx.compact ? 9 : 10, fill: ctx.theme.text1 });
      var pos = 0, neg = 0;
      vis.forEach(function (s, si) {
        var v = s.values[ci];
        if (!isNum(v)) return;
        var x, w, y = stacked ? y0 : y0 + si * barH;
        if (stacked) {
          var from = v >= 0 ? pos : neg, to = from + v;
          if (v >= 0) pos = to; else neg = to;
          x = Math.min(scale.px(from), scale.px(to)); w = Math.abs(scale.px(to) - scale.px(from));
        } else { x = v >= 0 ? zeroX : scale.px(v); w = Math.abs(scale.px(v) - zeroX); }
        var style = stacked ? { fill: s.color, opacity: 1 } : cfStyle(ctx, v, s.color, stats);
        add(g, "path", { d: barShape(x, y + 0.5, Math.max(1, w), Math.max(1, barH - 1), stacked ? "none" : (v >= 0 ? "right" : "left"), Math.min(4, barH / 3)), fill: style.fill, "fill-opacity": style.opacity, "data-s": s.idx });
        if (ctx.cfg.showLabels && !stacked && w > 4) text(g, v >= 0 ? x + w + 5 : x - 5, y + barH / 2 + 3.5, ctx.fmt.axis(v), { anchor: v >= 0 ? "start" : "end", size: 9, fill: ctx.theme.text1 });
      });
    });
    attachCross(ctx, f, {
      count: n, horizontal: true,
      info: function (i) {
        return { title: cats[i], rows: vis.map(function (s) { return { color: s.color, label: s.name, value: ctx.fmt.full(s.values[i]) }; }) };
      },
    });
  }

  function drawLines(ctx, isArea) {
    var cats = ctx.cats, vis = ctx.vis, n = cats.length;
    var stacked = isArea && !!ctx.cfg.stacked && vis.length > 1;
    var cum = cats.map(function () { return 0; });
    var tops = vis.map(function (s) {
      return s.values.map(function (v, ci) { if (!stacked) return v; var t = cum[ci] + (v || 0); cum[ci] = t; return isNum(v) ? t : null; });
    });
    var lo = Infinity, hi = -Infinity;
    tops.forEach(function (list) { list.forEach(function (v) { if (isNum(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }); });
    if (!isFinite(lo)) { lo = 0; hi = 1; }
    if (isArea || !(lo > 0 && lo / hi > 0.5)) { lo = Math.min(lo, 0); hi = Math.max(hi, 0); }
    var scale = valueScale(lo, hi, ctx.compact ? 3 : 5, 0, 1);
    var f = makeFrame(ctx, { yLabels: scale.ticks.map(ctx.fmt.axis), xLabels: cats });
    scale.px = function (v) { return f.y1 - (v - scale.min) / (scale.max - scale.min || 1) * f.h; };
    drawGrid(ctx, f, scale, "left", false);
    var slot = f.w / n;
    var xAt = function (i) { return f.x0 + (i + 0.5) * slot; };
    drawXAxis(ctx, f, cats, xAt);
    var g = add(ctx.svg, "g", { "pointer-events": "none" });
    var order = stacked ? vis.map(function (_, i) { return vis.length - 1 - i; }) : vis.map(function (_, i) { return i; });
    var baseY = scale.px(Math.max(scale.min, Math.min(0, scale.max)));
    order.forEach(function (si) {
      var s = vis[si], pts = tops[si].map(function (v, i) { return isNum(v) ? { x: xAt(i), y: scale.px(v) } : null; });
      if (!pts.some(Boolean)) return;
      if (isArea) {
        var fillRef = gradient(ctx, s.color, stacked ? 0.55 : 0.34, stacked ? 0.3 : 0.02);
        var run = [];
        var flush = function () {
          if (!run.length) return;
          var lower = stacked && si > 0 ? run.map(function (p) { return { x: p.x, y: scale.px(tops[si - 1][p.i] || 0) }; }).reverse() : null;
          var d = linePath(run, ctx.cfg.smooth);
          d += lower ? "L" + lower.map(function (p) { return fixed(p.x) + "," + fixed(p.y); }).join("L") + "Z" : "L" + fixed(run[run.length - 1].x) + "," + fixed(baseY) + "L" + fixed(run[0].x) + "," + fixed(baseY) + "Z";
          add(g, "path", { d: d, fill: fillRef, "data-s": s.idx });
          run = [];
        };
        pts.forEach(function (p, i) { if (p) run.push({ x: p.x, y: p.y, i: i }); else flush(); });
        flush();
      }
      add(g, "path", { d: linePath(pts, ctx.cfg.smooth), fill: "none", stroke: s.color, "stroke-width": ctx.compact ? 1.8 : 2.2, "stroke-linejoin": "round", "stroke-linecap": "round", "data-s": s.idx });
      if (n <= 40 || ctx.cfg.showLabels) {
        pts.forEach(function (p, i) {
          if (p && n <= 40) add(g, "circle", { cx: fixed(p.x), cy: fixed(p.y), r: ctx.compact ? 2.4 : 3, fill: ctx.theme.bg, stroke: s.color, "stroke-width": 1.8, "data-s": s.idx });
          if (p && ctx.cfg.showLabels && n <= 14) text(g, p.x, p.y - 8, ctx.fmt.axis(s.values[i]), { anchor: "middle", size: 9, fill: ctx.theme.text1 });
        });
      }
    });
    attachCross(ctx, f, {
      count: n,
      markers: vis.map(function (s, si) { return { color: s.color, at: function (i) { var v = tops[si][i]; return isNum(v) ? { x: xAt(i), y: scale.px(v) } : null; } }; }),
      info: function (i) {
        var rows = vis.map(function (s) { return { color: s.color, label: s.name, value: ctx.fmt.full(s.values[i]) }; });
        if (stacked) rows.push({ label: "Total", value: ctx.fmt.full(vis.reduce(function (a, s) { return a + (s.values[i] || 0); }, 0)) });
        return { title: cats[i], rows: rows };
      },
    });
  }

  function drawCombo(ctx) {
    var cats = ctx.cats, vis = ctx.vis, n = cats.length;
    var bar = vis[0], lines = vis.slice(1);
    var lo = 0, hi = 0;
    bar.values.forEach(function (v) { if (isNum(v)) { hi = Math.max(hi, v); lo = Math.min(lo, v); } });
    var left = valueScale(lo, hi, ctx.compact ? 3 : 5, 0, 1);
    var l2 = Infinity, h2 = -Infinity;
    lines.forEach(function (s) { s.values.forEach(function (v) { if (isNum(v)) { l2 = Math.min(l2, v); h2 = Math.max(h2, v); } }); });
    var right = null;
    if (lines.length) {
      if (!isFinite(l2)) { l2 = 0; h2 = 1; }
      right = valueScale(Math.min(0, l2), Math.max(0, h2), ctx.compact ? 3 : 5, 0, 1);
    }
    var f = makeFrame(ctx, { yLabels: left.ticks.map(ctx.fmt.axis), rightLabels: right ? right.ticks.map(ctx.fmt.axis) : null, xLabels: cats });
    left.px = function (v) { return f.y1 - (v - left.min) / (left.max - left.min || 1) * f.h; };
    drawGrid(ctx, f, left, "left", false);
    if (right) {
      right.px = function (v) { return f.y1 - (v - right.min) / (right.max - right.min || 1) * f.h; };
      var rg = add(ctx.svg, "g", { "pointer-events": "none" });
      right.ticks.forEach(function (t) { text(rg, f.x1 + 8, right.px(t) + 3.5, ctx.fmt.axis(t), { size: ctx.compact ? 9 : 10, fill: lines[0].color }); });
    }
    var slot = f.w / n, xAt = function (i) { return f.x0 + (i + 0.5) * slot; };
    drawXAxis(ctx, f, cats, xAt);
    var g = add(ctx.svg, "g", { "pointer-events": "none" });
    var bw = Math.min(slot * 0.6, 56), zeroY = left.px(0), stats = seriesStats([bar]);
    bar.values.forEach(function (v, i) {
      if (!isNum(v)) return;
      var style = cfStyle(ctx, v, bar.color, stats);
      add(g, "path", { d: barShape(xAt(i) - bw / 2, v >= 0 ? left.px(v) : zeroY, bw, Math.max(1, Math.abs(left.px(v) - zeroY)), v >= 0 ? "top" : "bottom", Math.min(4, bw / 3)), fill: style.fill, "fill-opacity": style.opacity * 0.9, "data-s": bar.idx });
      if (ctx.cfg.showLabels && n <= 14) text(g, xAt(i), left.px(v) - 5, ctx.fmt.axis(v), { anchor: "middle", size: 9, fill: ctx.theme.text1 });
    });
    lines.forEach(function (s) {
      var pts = s.values.map(function (v, i) { return isNum(v) ? { x: xAt(i), y: right.px(v) } : null; });
      add(g, "path", { d: linePath(pts, ctx.cfg.smooth), fill: "none", stroke: s.color, "stroke-width": ctx.compact ? 1.8 : 2.2, "stroke-linejoin": "round", "stroke-linecap": "round", "data-s": s.idx });
      pts.forEach(function (p) { if (p && n <= 40) add(g, "circle", { cx: fixed(p.x), cy: fixed(p.y), r: ctx.compact ? 2.4 : 3, fill: ctx.theme.bg, stroke: s.color, "stroke-width": 1.8, "data-s": s.idx }); });
    });
    attachCross(ctx, f, {
      count: n,
      markers: lines.map(function (s) { return { color: s.color, at: function (i) { var v = s.values[i]; return isNum(v) ? { x: xAt(i), y: right.px(v) } : null; } }; }),
      info: function (i) { return { title: cats[i], rows: vis.map(function (s, k) { return { color: s.color, label: s.name + (k ? " (right axis)" : ""), value: ctx.fmt.full(s.values[i]) }; }) }; },
    });
  }

  function drawWaterfall(ctx) {
    var base = ctx.vis[0], cats = ctx.cats.slice(), vals = base.values.slice();
    var totalLike = /^(sub)?total\b|^net\b|^(ending|end|closing)\b/i;
    var appendTotal = ctx.cfg.waterfallTotal !== false && !totalLike.test(cats[cats.length - 1] || "");
    var steps = [], run = 0;
    cats.forEach(function (cat, i) {
      var v = vals[i];
      if (!isNum(v)) return;
      if (totalLike.test(cat)) { steps.push({ label: cat, start: 0, end: run, kind: "total", delta: run }); }
      else { steps.push({ label: cat, start: run, end: run + v, kind: v >= 0 ? "up" : "down", delta: v }); run += v; }
    });
    if (appendTotal) steps.push({ label: "Total", start: 0, end: run, kind: "total", delta: run });
    if (!steps.length) { emptyNote(ctx, "No numeric values to plot"); return; }
    var lo = 0, hi = 0;
    steps.forEach(function (s) { lo = Math.min(lo, s.start, s.end); hi = Math.max(hi, s.start, s.end); });
    var scale = valueScale(lo, hi, ctx.compact ? 3 : 5, 0, 1);
    var labels = steps.map(function (s) { return s.label; });
    var f = makeFrame(ctx, { yLabels: scale.ticks.map(ctx.fmt.axis), xLabels: labels });
    scale.px = function (v) { return f.y1 - (v - scale.min) / (scale.max - scale.min || 1) * f.h; };
    drawGrid(ctx, f, scale, "left", false);
    var slot = f.w / steps.length, bw = Math.min(slot * 0.62, 60);
    drawXAxis(ctx, f, labels, function (i) { return f.x0 + (i + 0.5) * slot; });
    var colors = { up: ctx.cfg.cfHigh || ctx.theme.pos, down: ctx.cfg.cfLow || ctx.theme.neg, total: ctx.theme.total };
    var g = add(ctx.svg, "g", { "pointer-events": "none" });
    steps.forEach(function (s, i) {
      var x = f.x0 + i * slot + (slot - bw) / 2;
      var yTop = Math.min(scale.px(s.start), scale.px(s.end)), h = Math.max(1.5, Math.abs(scale.px(s.start) - scale.px(s.end)));
      add(g, "path", { d: barShape(x, yTop, bw, h, "none", 0), fill: colors[s.kind], "fill-opacity": s.kind === "total" ? 1 : 0.92 });
      if (i < steps.length - 1) {
        var yc = scale.px(s.end);
        add(g, "line", { x1: fixed(x + bw), x2: fixed(f.x0 + (i + 1) * slot + (slot - bw) / 2), y1: fixed(yc), y2: fixed(yc), stroke: ctx.theme.text2, "stroke-opacity": 0.55, "stroke-dasharray": "2 3" });
      }
      if (ctx.cfg.showLabels !== false && (!ctx.compact || steps.length <= 8)) {
        var label = s.kind === "total" ? ctx.fmt.axis(s.end) : (s.delta >= 0 ? "+" : "−") + ctx.fmt.axis(Math.abs(s.delta));
        var up = s.kind === "down" ? false : true;
        text(g, x + bw / 2, up ? yTop - 5 : yTop + h + 11, label, { anchor: "middle", size: 9, weight: 600, fill: s.kind === "total" ? ctx.theme.text0 : colors[s.kind] });
      }
    });
    var tipHost = add(ctx.svg, "g", { class: "chart-ui" });
    steps.forEach(function (s, i) {
      var x = f.x0 + i * slot;
      var node = add(tipHost, "rect", { x: fixed(x), y: f.y0, width: fixed(slot), height: f.h, fill: "transparent" });
      tipOn(node, s.label, [
        { label: s.kind === "total" ? "Total" : "Change", value: s.kind === "total" ? ctx.fmt.full(s.end) : (s.delta >= 0 ? "+" : "−") + ctx.fmt.full(Math.abs(s.delta)), color: colors[s.kind] },
        { label: "Running total", value: ctx.fmt.full(s.end) },
      ]);
    });
  }

  function drawHistogram(ctx) {
    var values = [];
    ctx.vis.forEach(function (s) { s.values.forEach(function (v) { if (isNum(v)) values.push(v); }); });
    if (values.length < 2) { emptyNote(ctx, "A histogram needs at least 2 numeric values"); return; }
    var min = Math.min.apply(null, values), max = Math.max.apply(null, values);
    var bins = clamp(Math.round(Number(ctx.cfg.bins) || Math.ceil(Math.log(values.length) / Math.LN2 + 1)), 4, 24);
    var nice = niceTicks(min, max, bins), edges = nice.ticks;
    if (edges.length < 2) edges = [min, max + 1];
    var counts = edges.slice(1).map(function () { return 0; });
    values.forEach(function (v) {
      var idx = Math.min(counts.length - 1, Math.max(0, Math.floor((v - edges[0]) / (edges[1] - edges[0]))));
      counts[idx]++;
    });
    var yScale = valueScale(0, Math.max.apply(null, counts), ctx.compact ? 3 : 5, 0, 1);
    var f = makeFrame(ctx, { yLabels: yScale.ticks.map(String) });
    yScale.px = function (v) { return f.y1 - (v - yScale.min) / (yScale.max - yScale.min || 1) * f.h; };
    var plain = Object.assign({}, ctx, { fmt: { axis: function (v) { return String(Math.round(v)); }, full: ctx.fmt.full } });
    drawGrid(plain, f, yScale, "left", false);
    var g = add(ctx.svg, "g", { "pointer-events": "none" });
    add(g, "line", { x1: f.x0, x2: f.x1, y1: f.y1, y2: f.y1, stroke: ctx.theme.text2, "stroke-opacity": 0.35 });
    var bw = f.w / counts.length, color = ctx.vis[0].color, hitG = add(ctx.svg, "g", { class: "chart-ui" });
    var stats = { min: Math.min.apply(null, counts), max: Math.max.apply(null, counts), mean: values.length / counts.length };
    counts.forEach(function (c, i) {
      var h = f.y1 - yScale.px(c), x = f.x0 + i * bw;
      var style = cfStyle(ctx, c, color, stats);
      if (c) add(g, "path", { d: barShape(x + 0.75, yScale.px(c), Math.max(1, bw - 1.5), h, "top", Math.min(3, bw / 4)), fill: style.fill, "fill-opacity": style.opacity * 0.92 });
      if (ctx.cfg.showLabels && c && bw > 18) text(g, x + bw / 2, yScale.px(c) - 4, String(c), { anchor: "middle", size: 9, fill: ctx.theme.text1 });
      var hit = add(hitG, "rect", { x: fixed(x), y: f.y0, width: fixed(bw), height: f.h, fill: "transparent" });
      tipOn(hit, ctx.fmt.axis(edges[i]) + " – " + ctx.fmt.axis(edges[i + 1]), [
        { label: "Count", value: String(c), color: color }, { label: "Share", value: fixed(c / values.length * 100) + "%" },
      ]);
    });
    var fs = ctx.compact ? 9 : 10, every = Math.max(1, Math.ceil(textWidth("0000", fs) * 1.4 / bw));
    edges.forEach(function (e, i) { if (i % every === 0) text(g, f.x0 + i * bw, f.y1 + 15, ctx.fmt.axis(e), { anchor: "middle", size: fs, fill: ctx.theme.text2 }); });
    if (!ctx.compact) text(g, f.x1, f.y0 - 4, values.length + " values · " + counts.length + " bins", { anchor: "end", size: 9, fill: ctx.theme.text2 });
  }

  function drawBox(ctx) {
    var boxes = [];
    ctx.vis.forEach(function (s) {
      var v = s.values.filter(isNum).sort(function (a, b) { return a - b; });
      if (!v.length) return;
      var q1 = quantile(v, 0.25), med = quantile(v, 0.5), q3 = quantile(v, 0.75), iqr = q3 - q1;
      var loFence = q1 - 1.5 * iqr, hiFence = q3 + 1.5 * iqr;
      var inside = v.filter(function (x) { return x >= loFence && x <= hiFence; });
      boxes.push({
        name: s.name, color: s.color, idx: s.idx, n: v.length, q1: q1, med: med, q3: q3,
        lo: inside.length ? inside[0] : v[0], hi: inside.length ? inside[inside.length - 1] : v[v.length - 1],
        out: v.filter(function (x) { return x < loFence || x > hiFence; }), mean: v.reduce(function (a, b) { return a + b; }, 0) / v.length,
      });
    });
    if (!boxes.length) { emptyNote(ctx, "No numeric values to summarise"); return; }
    var lo = Infinity, hi = -Infinity;
    boxes.forEach(function (b) { lo = Math.min(lo, b.lo, b.out.length ? Math.min.apply(null, b.out) : b.lo); hi = Math.max(hi, b.hi, b.out.length ? Math.max.apply(null, b.out) : b.hi); });
    var pad = (hi - lo) * 0.05 || 1;
    var scale = valueScale(lo - pad, hi + pad, ctx.compact ? 3 : 5, 0, 1);
    var f = makeFrame(ctx, { yLabels: scale.ticks.map(ctx.fmt.axis), xLabels: boxes.map(function (b) { return b.name; }) });
    scale.px = function (v) { return f.y1 - (v - scale.min) / (scale.max - scale.min || 1) * f.h; };
    drawGrid(ctx, f, scale, "left", false);
    var slot = f.w / boxes.length, bw = Math.min(slot * 0.5, 64);
    drawXAxis(ctx, f, boxes.map(function (b) { return b.name; }), function (i) { return f.x0 + (i + 0.5) * slot; });
    var g = add(ctx.svg, "g");
    boxes.forEach(function (b, i) {
      var cx = f.x0 + (i + 0.5) * slot;
      var node = add(g, "g", { "data-s": b.idx });
      add(node, "line", { x1: cx, x2: cx, y1: scale.px(b.hi), y2: scale.px(b.q3), stroke: b.color, "stroke-width": 1.6 });
      add(node, "line", { x1: cx, x2: cx, y1: scale.px(b.q1), y2: scale.px(b.lo), stroke: b.color, "stroke-width": 1.6 });
      add(node, "line", { x1: cx - bw / 4, x2: cx + bw / 4, y1: scale.px(b.hi), y2: scale.px(b.hi), stroke: b.color, "stroke-width": 1.6 });
      add(node, "line", { x1: cx - bw / 4, x2: cx + bw / 4, y1: scale.px(b.lo), y2: scale.px(b.lo), stroke: b.color, "stroke-width": 1.6 });
      add(node, "rect", { x: fixed(cx - bw / 2), y: fixed(scale.px(b.q3)), width: fixed(bw), height: Math.max(1, fixed(scale.px(b.q1) - scale.px(b.q3))), rx: 3, fill: b.color, "fill-opacity": 0.24, stroke: b.color, "stroke-width": 1.6 });
      add(node, "line", { x1: cx - bw / 2, x2: cx + bw / 2, y1: scale.px(b.med), y2: scale.px(b.med), stroke: b.color, "stroke-width": 2.8 });
      add(node, "circle", { cx: cx, cy: scale.px(b.mean), r: 3, fill: ctx.theme.bg, stroke: b.color, "stroke-width": 1.5 });
      b.out.forEach(function (o) { add(node, "circle", { cx: cx, cy: scale.px(o), r: 2.6, fill: "none", stroke: b.color, "stroke-width": 1.4 }); });
      var hit = add(node, "rect", { x: fixed(cx - slot / 2), y: f.y0, width: fixed(slot), height: f.h, fill: "transparent" });
      tipOn(hit, b.name, [
        { label: "Max", value: ctx.fmt.full(b.hi) }, { label: "Q3", value: ctx.fmt.full(b.q3) }, { label: "Median", value: ctx.fmt.full(b.med), color: b.color },
        { label: "Q1", value: ctx.fmt.full(b.q1) }, { label: "Min", value: ctx.fmt.full(b.lo) }, { label: "Mean", value: ctx.fmt.full(b.mean) },
        { label: "Values", value: String(b.n) + (b.out.length ? " · " + b.out.length + " outliers" : "") },
      ]);
    });
  }

  function drawXY(ctx, bubble) {
    var cats = ctx.cats, vis = ctx.vis;
    var xs = cats.map(function (c, i) { return numOrNull(c); });
    var numericX = xs.every(function (v) { return v != null; });
    if (!numericX) xs = cats.map(function (_, i) { return i; });
    var yS = bubble ? [vis[0]] : vis, sizeS = bubble ? (vis[1] || null) : null;
    var lo = 0, hi = 0;
    yS.forEach(function (s) { s.values.forEach(function (v) { if (isNum(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }); });
    var xmin = Math.min.apply(null, xs), xmax = Math.max.apply(null, xs);
    var ys = valueScale(lo, hi, ctx.compact ? 3 : 5, 0, 1);
    var f = makeFrame(ctx, { yLabels: ys.ticks.map(ctx.fmt.axis), bottom: ctx.compact ? 22 : 30 });
    ys.px = function (v) { return f.y1 - (v - ys.min) / (ys.max - ys.min || 1) * f.h; };
    var xsc = valueScale(xmin, xmax, ctx.compact ? 3 : 6, f.x0 + 12, f.x1 - 12);
    drawGrid(ctx, f, ys, "left", false);
    var g = add(ctx.svg, "g", { "pointer-events": "none" });
    add(g, "line", { x1: f.x0, x2: f.x1, y1: f.y1, y2: f.y1, stroke: ctx.theme.text2, "stroke-opacity": 0.35 });
    if (numericX) xsc.ticks.forEach(function (t) { text(g, xsc.px(t), f.y1 + 15, ctx.fmt.axis(t), { anchor: "middle", size: ctx.compact ? 9 : 10, fill: ctx.theme.text2 }); });
    else {
      var step = Math.max(1, Math.ceil(cats.length / Math.max(2, Math.floor(f.w / 70))));
      cats.forEach(function (c, i) { if (i % step === 0) text(g, xsc.px(i), f.y1 + 15, trunc(c, ctx.compact ? 8 : 12), { anchor: "middle", size: ctx.compact ? 9 : 10, fill: ctx.theme.text2 }); });
    }
    var sizes = sizeS ? sizeS.values : (bubble ? yS[0].values.map(function (v) { return Math.abs(v || 0); }) : null);
    var smin = Infinity, smax = -Infinity;
    if (sizes) sizes.forEach(function (v) { if (isNum(v)) { smin = Math.min(smin, v); smax = Math.max(smax, v); } });
    var rmin = ctx.compact ? 3 : 5, rmax = ctx.compact ? 12 : 24;
    var hitG = add(ctx.svg, "g");
    yS.forEach(function (s) {
      s.values.forEach(function (v, i) {
        if (!isNum(v)) return;
        var r = 3.8;
        if (bubble) {
          var sv = sizes[i];
          r = !isNum(sv) ? rmin : (smax === smin ? (rmin + rmax) / 2 : rmin + (rmax - rmin) * Math.sqrt((sv - smin) / (smax - smin)));
        }
        var cx = xsc.px(xs[i]), cy = ys.px(v);
        var dot = add(hitG, "circle", { cx: fixed(cx), cy: fixed(cy), r: fixed(r), fill: s.color, "fill-opacity": bubble ? 0.55 : 0.8, stroke: s.color, "stroke-width": 1.2, "data-s": s.idx });
        var rows = [{ label: s.name, value: ctx.fmt.full(v), color: s.color }];
        if (bubble && sizeS) rows.push({ label: sizeS.name, value: ctx.fmt.full(sizes[i]) });
        tipOn(dot, cats[i], rows);
        if (ctx.cfg.showLabels && bubble && cats.length <= 15) text(g, cx, cy + 3, trunc(cats[i], 10), { anchor: "middle", size: 9, fill: luminance(s.color) > 0.62 ? "#1b2430" : ctx.theme.text0 });
      });
    });
    if (bubble && !ctx.compact) text(g, f.x1, f.y0 - 4, sizeS ? "Size: " + sizeS.name : "Size: " + yS[0].name, { anchor: "end", size: 9, fill: ctx.theme.text2 });
  }

  function drawRadar(ctx) {
    var cats = ctx.cats.slice(0, 12), vis = ctx.vis.slice(0, 6);
    if (cats.length < 3) { emptyNote(ctx, "A radar chart needs at least 3 categories"); return; }
    var top = ctx.top + 6, w = ctx.width, h = ctx.height - top - 6;
    var labelPad = ctx.compact ? 26 : 50;
    var R = Math.max(30, Math.min(w / 2 - labelPad - 6, h / 2 - (ctx.compact ? 14 : 20)));
    var cx = w / 2, cy = top + h / 2;
    var hi = 0;
    vis.forEach(function (s) { cats.forEach(function (_, i) { if (isNum(s.values[i])) hi = Math.max(hi, s.values[i]); }); });
    var scale = niceTicks(0, hi, 4);
    var n = cats.length, ang = function (i) { return -Math.PI / 2 + i * 2 * Math.PI / n; };
    var g = add(ctx.svg, "g", { "pointer-events": "none" });
    scale.ticks.forEach(function (t, k) {
      if (k === 0) return;
      var r = R * t / scale.max;
      add(g, "polygon", { points: cats.map(function (_, i) { return fixed(cx + r * Math.cos(ang(i))) + "," + fixed(cy + r * Math.sin(ang(i))); }).join(" "), fill: "none", stroke: ctx.theme.text2, "stroke-opacity": 0.2, "stroke-dasharray": "3 4" });
      if (!ctx.compact) text(g, cx + 3, cy - r - 2, ctx.fmt.axis(t), { size: 9, fill: ctx.theme.text2 });
    });
    cats.forEach(function (c, i) {
      var a = ang(i);
      add(g, "line", { x1: cx, y1: cy, x2: fixed(cx + R * Math.cos(a)), y2: fixed(cy + R * Math.sin(a)), stroke: ctx.theme.text2, "stroke-opacity": 0.2 });
      var lx = cx + (R + 10) * Math.cos(a), ly = cy + (R + 10) * Math.sin(a);
      var anchor = Math.abs(Math.cos(a)) < 0.2 ? "middle" : Math.cos(a) > 0 ? "start" : "end";
      text(g, lx, ly + (Math.sin(a) > 0.3 ? 9 : Math.sin(a) < -0.3 ? -2 : 3.5), trunc(c, ctx.compact ? 8 : 14), { anchor: anchor, size: ctx.compact ? 9 : 10, fill: ctx.theme.text1 });
    });
    var hitG = add(ctx.svg, "g");
    vis.forEach(function (s) {
      var pts = cats.map(function (_, i) { var v = clamp(s.values[i] || 0, 0, scale.max), r = R * v / (scale.max || 1); return { x: cx + r * Math.cos(ang(i)), y: cy + r * Math.sin(ang(i)), v: s.values[i], i: i }; });
      add(g, "polygon", { points: pts.map(function (p) { return fixed(p.x) + "," + fixed(p.y); }).join(" "), fill: s.color, "fill-opacity": 0.16, stroke: s.color, "stroke-width": 2, "stroke-linejoin": "round", "data-s": s.idx });
      pts.forEach(function (p) {
        var dot = add(hitG, "circle", { cx: fixed(p.x), cy: fixed(p.y), r: 3.4, fill: ctx.theme.bg, stroke: s.color, "stroke-width": 1.8, "data-s": s.idx });
        tipOn(dot, cats[p.i], [{ label: s.name, value: ctx.fmt.full(p.v), color: s.color }]);
      });
    });
  }

  function groupedPieData(ctx, limit) {
    var s = ctx.vis[0], items = [];
    ctx.cats.forEach(function (c, i) { var v = s.values[i]; if (isNum(v) && v > 0) items.push({ label: c, value: v }); });
    items.sort(function (a, b) { return b.value - a.value; });
    if (items.length > limit) {
      var rest = items.slice(limit - 1), sum = rest.reduce(function (a, b) { return a + b.value; }, 0);
      items = items.slice(0, limit - 1).concat([{ label: "Other (" + rest.length + ")", value: sum, other: true }]);
    }
    return items;
  }
  function drawPie(ctx, donut) {
    var items = groupedPieData(ctx, 12), total = items.reduce(function (a, b) { return a + b.value; }, 0);
    if (!total) { emptyNote(ctx, "No positive values to plot"); return; }
    var top = ctx.top + 4, W = ctx.width, H = ctx.height - top - 8;
    var legendW = (!ctx.compact || W >= 340) && ctx.cfg.showLegend !== false && W >= 300 ? clamp(W * 0.38, 130, 230) : 0;
    var cx = (W - legendW) / 2, cy = top + H / 2;
    var R = Math.max(24, Math.min((W - legendW) / 2 - 12, H / 2 - 4));
    var inner = donut ? R * 0.62 : 0;
    var colors = paletteColors(ctx.cfg.palette, items.length, ctx.light);
    var g = add(ctx.svg, "g");
    var angle = -Math.PI / 2;
    items.forEach(function (it, i) {
      var sweep = it.value / total * Math.PI * 2, end = angle + sweep;
      var a0 = angle, a1 = items.length === 1 ? angle + Math.PI * 2 - 0.0001 : end;
      var large = a1 - a0 > Math.PI ? 1 : 0;
      var p = function (r, a) { return fixed(cx + r * Math.cos(a)) + "," + fixed(cy + r * Math.sin(a)); };
      var d = inner
        ? "M" + p(R, a0) + "A" + fixed(R) + "," + fixed(R) + " 0 " + large + " 1 " + p(R, a1) + "L" + p(inner, a1) + "A" + fixed(inner) + "," + fixed(inner) + " 0 " + large + " 0 " + p(inner, a0) + "Z"
        : "M" + fixed(cx) + "," + fixed(cy) + "L" + p(R, a0) + "A" + fixed(R) + "," + fixed(R) + " 0 " + large + " 1 " + p(R, a1) + "Z";
      var slice = add(g, "path", { d: d, fill: colors[i], stroke: ctx.theme.bg, "stroke-width": 1.5, "stroke-linejoin": "round" });
      var mid = (a0 + a1) / 2;
      slice.__mid = mid;
      tipOn(slice, it.label, [{ label: ctx.vis[0].name, value: ctx.fmt.full(it.value), color: colors[i] }, { label: "Share", value: fixed(it.value / total * 100) + "%" }]);
      slice.addEventListener("pointerenter", function () { slice.setAttribute("transform", "translate(" + fixed(Math.cos(mid) * 5) + "," + fixed(Math.sin(mid) * 5) + ")"); });
      slice.addEventListener("pointerleave", function () { slice.removeAttribute("transform"); });
      if (sweep / (Math.PI * 2) > 0.06 && !ctx.compact || (ctx.cfg.showLabels && sweep / (Math.PI * 2) > 0.05)) {
        var rl = inner ? (R + inner) / 2 : R * 0.64;
        text(g, cx + rl * Math.cos(mid), cy + rl * Math.sin(mid) + 3.5, fixed(it.value / total * 100) + "%", { anchor: "middle", size: ctx.compact ? 9 : 10, weight: 600, fill: luminance(colors[i]) > 0.62 ? "#1b2430" : "#ffffff", events: false });
      }
      angle = end;
    });
    if (donut && R > 48) {
      text(g, cx, cy - 1, ctx.fmt.axis(total), { anchor: "middle", size: clamp(R * 0.3, 14, 26), weight: 700, fill: ctx.theme.text0, events: false });
      text(g, cx, cy + clamp(R * 0.2, 12, 18), trunc(ctx.vis[0].name, 16), { anchor: "middle", size: 10, fill: ctx.theme.text2, events: false });
    }
    if (legendW) {
      var lx = W - legendW + 4, rowH = clamp((H - 4) / Math.max(items.length, 1), 15, 20), ly = cy - (items.length * rowH) / 2 + 10;
      items.forEach(function (it, i) {
        add(g, "rect", { x: lx, y: fixed(ly - 7), width: 9, height: 9, rx: 2.5, fill: colors[i] });
        text(g, lx + 15, ly + 1, trunc(it.label, Math.floor((legendW - 62) / 5.6)), { size: 10, fill: ctx.theme.text1 });
        text(g, W - 10, ly + 1, fixed(it.value / total * 100) + "%", { anchor: "end", size: 10, fill: ctx.theme.text2 });
        ly += rowH;
      });
    }
  }

  function squarify(items, x, y, w, h) {
    var out = [], rest = items.slice(), rect = { x: x, y: y, w: w, h: h };
    var worst = function (row, side) {
      var s = row.reduce(function (a, b) { return a + b.area; }, 0);
      var mx = Math.max.apply(null, row.map(function (r) { return r.area; })), mn = Math.min.apply(null, row.map(function (r) { return r.area; }));
      return Math.max(side * side * mx / (s * s), s * s / (side * side * mn));
    };
    while (rest.length) {
      var side = Math.min(rect.w, rect.h), row = [rest[0]], i = 1;
      while (i < rest.length && worst(row.concat(rest[i]), side) <= worst(row, side)) { row.push(rest[i]); i++; }
      var s = row.reduce(function (a, b) { return a + b.area; }, 0);
      if (rect.w >= rect.h) {
        var cw = s / rect.h, yy = rect.y;
        row.forEach(function (it) { var hh = it.area / cw; out.push({ it: it, x: rect.x, y: yy, w: cw, h: hh }); yy += hh; });
        rect = { x: rect.x + cw, y: rect.y, w: rect.w - cw, h: rect.h };
      } else {
        var rh = s / rect.w, xx = rect.x;
        row.forEach(function (it) { var ww = it.area / rh; out.push({ it: it, x: xx, y: rect.y, w: ww, h: rh }); xx += ww; });
        rect = { x: rect.x, y: rect.y + rh, w: rect.w, h: rect.h - rh };
      }
      rest = rest.slice(row.length);
    }
    return out;
  }
  function drawTreemap(ctx) {
    var items = groupedPieData(ctx, 40), total = items.reduce(function (a, b) { return a + b.value; }, 0);
    if (!total) { emptyNote(ctx, "No positive values to plot"); return; }
    var x = 4, y = ctx.top + 6, w = ctx.width - 8, h = ctx.height - y - 4;
    items.forEach(function (it) { it.area = it.value / total * w * h; });
    var colors = paletteColors(ctx.cfg.palette, items.length, ctx.light);
    var g = add(ctx.svg, "g");
    squarify(items, x, y, w, h).forEach(function (cell, i) {
      var it = cell.it, idx = items.indexOf(it), color = colors[idx];
      var node = add(g, "rect", { x: fixed(cell.x + 1), y: fixed(cell.y + 1), width: Math.max(0, fixed(cell.w - 2)), height: Math.max(0, fixed(cell.h - 2)), rx: 4, fill: color, "fill-opacity": 0.92 });
      tipOn(node, it.label, [{ label: ctx.vis[0].name, value: ctx.fmt.full(it.value), color: color }, { label: "Share", value: fixed(it.value / total * 100) + "%" }]);
      var ink = luminance(color) > 0.62 ? "#1b2430" : "#ffffff";
      if (cell.w > 46 && cell.h > 24) {
        text(g, cell.x + 8, cell.y + 17, trunc(it.label, Math.floor((cell.w - 14) / 6)), { size: 10.5, weight: 650, fill: ink, events: false });
        if (cell.h > 40) text(g, cell.x + 8, cell.y + 31, ctx.fmt.axis(it.value) + " · " + fixed(it.value / total * 100) + "%", { size: 9.5, fill: ink, opacity: 0.85, events: false });
      }
    });
  }

  function drawFunnel(ctx) {
    var items = [];
    ctx.cats.forEach(function (c, i) { var v = ctx.vis[0].values[i]; if (isNum(v) && v >= 0) items.push({ label: c, value: v }); });
    items = items.slice(0, 12);
    var max = Math.max.apply(null, items.map(function (it) { return it.value; }).concat([0]));
    if (!items.length || !max) { emptyNote(ctx, "No positive values to plot"); return; }
    var top = ctx.top + 6, W = ctx.width, H = ctx.height - top - 6;
    var sideW = ctx.compact ? 0 : clamp(W * 0.22, 80, 150), fw = W - sideW - 16, cx = 8 + fw / 2;
    var gap = 3, rowH = (H - gap * (items.length - 1)) / items.length;
    var base = paletteColors(ctx.cfg.palette, 1, ctx.light)[0];
    var g = add(ctx.svg, "g");
    items.forEach(function (it, i) {
      var y = top + i * (rowH + gap), wTop = fw * (it.value / max), next = items[i + 1], wBot = next ? fw * (next.value / max) : wTop * 0.82;
      var color = mix(base, ctx.theme.bg, Math.min(0.55, i * 0.5 / Math.max(1, items.length - 1)));
      var node = add(g, "path", { d: "M" + fixed(cx - wTop / 2) + "," + fixed(y) + "L" + fixed(cx + wTop / 2) + "," + fixed(y) + "L" + fixed(cx + wBot / 2) + "," + fixed(y + rowH) + "L" + fixed(cx - wBot / 2) + "," + fixed(y + rowH) + "Z", fill: color, "stroke-linejoin": "round" });
      var prev = i ? items[i - 1].value : null;
      tipOn(node, it.label, [{ label: ctx.vis[0].name, value: ctx.fmt.full(it.value), color: color }, { label: "Of first stage", value: fixed(it.value / items[0].value * 100) + "%" }].concat(prev ? [{ label: "Vs previous", value: fixed(it.value / prev * 100) + "%" }] : []));
      var ink = luminance(color) > 0.62 ? "#1b2430" : "#ffffff";
      if (rowH >= 14 && wTop > 70) text(g, cx, y + rowH / 2 + 3.5, trunc(it.label, Math.floor(wTop / 6.4)) + (rowH >= 26 ? "  ·  " + ctx.fmt.axis(it.value) : ""), { anchor: "middle", size: ctx.compact ? 9.5 : 10.5, weight: 600, fill: ink, events: false });
      if (sideW && rowH >= 12) {
        var pct = fixed(it.value / items[0].value * 100) + "%";
        text(g, W - 8, y + rowH / 2 + (prev && rowH > 28 ? -1 : 3.5), pct, { anchor: "end", size: 11, weight: 650, fill: ctx.theme.text0, events: false });
        if (prev && rowH > 28) text(g, W - 8, y + rowH / 2 + 11, "▼ " + fixed((1 - it.value / (prev || 1)) * 100) + "% drop", { anchor: "end", size: 9, fill: ctx.theme.text2, events: false });
      }
    });
  }

  function drawGauge(ctx) {
    var s = ctx.vis[0], value = 0, any = false;
    s.values.forEach(function (v) { if (isNum(v)) { value += v; any = true; } });
    if (!any) { emptyNote(ctx, "No numeric value to display"); return; }
    var target = null;
    if (ctx.vis[1]) { target = 0; ctx.vis[1].values.forEach(function (v) { if (isNum(v)) target += v; }); }
    var cfgMax = numOrNull(ctx.cfg.gaugeMax);
    var max = cfgMax && cfgMax > 0 ? cfgMax : (target ? niceTicks(0, Math.max(target * 1.2, value * 1.05), 4).max : niceTicks(0, Math.max(value * 1.25, 1), 4).max);
    var W = ctx.width, top = ctx.top + 8, H = ctx.height - top - 8;
    var R = Math.max(40, Math.min(W / 2 - 22, H * 0.86)), cx = W / 2, cy = top + R + (ctx.compact ? 2 : 6);
    if (cy + 26 > ctx.height) cy = ctx.height - 26;
    var thick = clamp(R * 0.2, 9, 24);
    var arc = function (r, a0, a1) {
      var p = function (a) { return fixed(cx + r * Math.cos(a)) + "," + fixed(cy + r * Math.sin(a)); };
      return "M" + p(a0) + "A" + fixed(r) + "," + fixed(r) + " 0 " + (a1 - a0 > Math.PI ? 1 : 0) + " 1 " + p(a1);
    };
    var g = add(ctx.svg, "g");
    var ratio = clamp(value / max, 0, 1);
    var color = paletteColors(ctx.cfg.palette, 1, ctx.light)[0];
    if (ctx.cfg.cfMode === "threshold") {
      var thr = numOrNull(ctx.cfg.cfThreshold);
      color = value >= (thr != null ? thr : (target || max * 0.7)) ? (ctx.cfg.cfHigh || ctx.theme.pos) : (ctx.cfg.cfLow || ctx.theme.neg);
    }
    var r = R - thick / 2;
    add(g, "path", { d: arc(r, Math.PI, 2 * Math.PI), fill: "none", stroke: ctx.theme.text2, "stroke-opacity": 0.2, "stroke-width": thick, "stroke-linecap": "round" });
    if (ratio > 0.002) add(g, "path", { d: arc(r, Math.PI, Math.PI + ratio * Math.PI), fill: "none", stroke: color, "stroke-width": thick, "stroke-linecap": "round" });
    if (target) {
      var ta = Math.PI + clamp(target / max, 0, 1) * Math.PI;
      add(g, "line", { x1: fixed(cx + (R - thick - 3) * Math.cos(ta)), y1: fixed(cy + (R - thick - 3) * Math.sin(ta)), x2: fixed(cx + (R + 5) * Math.cos(ta)), y2: fixed(cy + (R + 5) * Math.sin(ta)), stroke: ctx.theme.text0, "stroke-width": 2.4, "stroke-linecap": "round" });
    }
    var fs = clamp(R * 0.34, 15, 34);
    text(g, cx, cy - R * 0.14, ctx.fmt.axis(value), { anchor: "middle", size: fs, weight: 700, fill: ctx.theme.text0, events: false });
    text(g, cx, cy - R * 0.14 + fs * 0.62 + 4, trunc(s.name, 26) + (target ? " · " + fixed(value / target * 100) + "% of target" : " · " + fixed(ratio * 100) + "% of max"), { anchor: "middle", size: ctx.compact ? 9 : 10, fill: ctx.theme.text2, events: false });
    text(g, cx - r, cy + 14, "0", { anchor: "middle", size: 9, fill: ctx.theme.text2, events: false });
    text(g, cx + r, cy + 14, ctx.fmt.axis(max), { anchor: "middle", size: 9, fill: ctx.theme.text2, events: false });
    var hit = add(ctx.svg, "rect", { x: fixed(cx - R), y: fixed(cy - R), width: fixed(R * 2), height: fixed(R + 10), fill: "transparent" });
    tipOn(hit, s.name, [{ label: "Value", value: ctx.fmt.full(value), color: color }].concat(target ? [{ label: "Target", value: ctx.fmt.full(target) }] : []).concat([{ label: "Scale max", value: ctx.fmt.full(max) }]));
  }

  function drawHeatmap(ctx) {
    var cats = ctx.cats.slice(0, 40), cols = ctx.vis.slice(0, 24);
    var lo = Infinity, hi = -Infinity;
    cols.forEach(function (s) { cats.forEach(function (_, i) { var v = s.values[i]; if (isNum(v)) { lo = Math.min(lo, v); hi = Math.max(hi, v); } }); });
    if (!isFinite(lo)) { emptyNote(ctx, "No numeric values to plot"); return; }
    var top = ctx.top + 6, W = ctx.width;
    var labelW = clamp(Math.max.apply(null, cats.map(function (c) { return trunc(c, 20).length; })) * 5.8 + 14, 40, W * 0.34);
    var headH = ctx.compact ? 18 : 30, legendH = ctx.compact ? 0 : 26;
    var x0 = labelW, y0 = top + headH, w = W - x0 - 8, h = ctx.height - y0 - legendH - 6;
    var cw = w / cols.length, ch = h / cats.length;
    var diverging = lo < 0 && hi > 0;
    var accent = paletteColors(ctx.cfg.palette, 1, ctx.light)[0];
    var low = ctx.theme.surface;
    var colorFor = function (v) {
      if (diverging) return v >= 0 ? mix(low, ctx.theme.pos, hi ? v / hi : 0) : mix(low, ctx.theme.neg, lo ? v / lo : 0);
      return mix(low, accent, hi === lo ? 1 : (v - lo) / (hi - lo));
    };
    var g = add(ctx.svg, "g");
    var fs = ctx.compact ? 9 : 10, hstep = Math.max(1, Math.ceil(textWidth("xxxxxxxx", fs) / cw));
    cols.forEach(function (s, j) {
      if (j % hstep === 0) text(g, x0 + (j + 0.5) * cw, y0 - 7, trunc(s.name, Math.max(4, Math.floor(cw * hstep / 5.8))), { anchor: "middle", size: fs, fill: ctx.theme.text2, events: false });
    });
    var rstep = Math.max(1, Math.ceil(12 / ch));
    cats.forEach(function (c, i) { if (i % rstep === 0) text(g, x0 - 8, y0 + (i + 0.5) * ch + 3.5, trunc(c, 20), { anchor: "end", size: fs, fill: ctx.theme.text1, events: false }); });
    cols.forEach(function (s, j) {
      cats.forEach(function (c, i) {
        var v = s.values[i];
        if (!isNum(v)) return;
        var fill = colorFor(v);
        var cell = add(g, "rect", { x: fixed(x0 + j * cw + 0.75), y: fixed(y0 + i * ch + 0.75), width: Math.max(1, fixed(cw - 1.5)), height: Math.max(1, fixed(ch - 1.5)), rx: Math.min(4, cw / 5, ch / 5), fill: fill });
        tipOn(cell, c, [{ label: s.name, value: ctx.fmt.full(v), color: fill }]);
        if (cw >= 38 && ch >= 15) text(g, x0 + (j + 0.5) * cw, y0 + (i + 0.5) * ch + 3.5, ctx.fmt.axis(v), { anchor: "middle", size: 9, fill: luminance(fill) > 0.58 ? "#1b2430" : "#ffffff", events: false });
      });
    });
    if (!ctx.compact) {
      var lw = Math.min(200, w * 0.6), lx = x0 + w - lw, ly = ctx.height - 18;
      var id = "kfg" + (++uidCounter), grad = add(ctx.defs, "linearGradient", { id: id, x1: 0, y1: 0, x2: 1, y2: 0 });
      if (diverging) { add(grad, "stop", { offset: "0%", "stop-color": ctx.theme.neg }); add(grad, "stop", { offset: fixed(-lo / (hi - lo) * 100) + "%", "stop-color": low }); add(grad, "stop", { offset: "100%", "stop-color": ctx.theme.pos }); }
      else { add(grad, "stop", { offset: "0%", "stop-color": low }); add(grad, "stop", { offset: "100%", "stop-color": accent }); }
      add(g, "rect", { x: lx, y: ly, width: lw, height: 7, rx: 3.5, fill: "url(#" + id + ")" });
      text(g, lx - 6, ly + 7, ctx.fmt.axis(lo), { anchor: "end", size: 9, fill: ctx.theme.text2 });
      text(g, lx + lw + 6, ly + 7, ctx.fmt.axis(hi), { size: 9, fill: ctx.theme.text2 });
    }
  }

  function drawSankey(ctx) {
    var rows = ctx.cats, cols = ctx.vis;
    var outTotal = rows.map(function (_, i) { return cols.reduce(function (a, s) { return a + Math.max(0, s.values[i] || 0); }, 0); });
    var rowIdx = rows.map(function (_, i) { return i; }).filter(function (i) { return outTotal[i] > 0; }).sort(function (a, b) { return outTotal[b] - outTotal[a]; }).slice(0, 12);
    var inTotal = cols.map(function (s) { return rowIdx.reduce(function (a, i) { return a + Math.max(0, s.values[i] || 0); }, 0); });
    var colIdx = cols.map(function (_, j) { return j; }).filter(function (j) { return inTotal[j] > 0; }).sort(function (a, b) { return inTotal[b] - inTotal[a]; }).slice(0, 12);
    if (!rowIdx.length || !colIdx.length) { emptyNote(ctx, "Sankey needs positive flows between categories and series"); return; }
    var leftVals = rowIdx.map(function (i) { return colIdx.reduce(function (a, j) { return a + Math.max(0, cols[j].values[i] || 0); }, 0); });
    var rightVals = colIdx.map(function (j) { return rowIdx.reduce(function (a, i) { return a + Math.max(0, cols[j].values[i] || 0); }, 0); });
    var top = ctx.top + 6, W = ctx.width, H = ctx.height - top - 8, nodeW = ctx.compact ? 8 : 12, gapY = ctx.compact ? 4 : 8;
    var lm = ctx.compact ? 56 : 110, rm = ctx.compact ? 56 : 110;
    var kL = (H - gapY * (rowIdx.length - 1)) / leftVals.reduce(function (a, b) { return a + b; }, 0);
    var kR = (H - gapY * (colIdx.length - 1)) / rightVals.reduce(function (a, b) { return a + b; }, 0);
    var k = Math.min(kL, kR);
    if (k <= 0 || !isFinite(k)) { emptyNote(ctx, "Not enough room for a Sankey diagram"); return; }
    var lh = leftVals.reduce(function (a, b) { return a + b * k; }, 0) + gapY * (rowIdx.length - 1);
    var rh = rightVals.reduce(function (a, b) { return a + b * k; }, 0) + gapY * (colIdx.length - 1);
    var lx = lm, rx = W - rm - nodeW, colors = paletteColors(ctx.cfg.palette, rowIdx.length, ctx.light);
    var ly = top + (H - lh) / 2, ry = top + (H - rh) / 2;
    var lpos = rowIdx.map(function (_, a) { var y = ly; for (var q = 0; q < a; q++) y += leftVals[q] * k + gapY; return { y: y, h: leftVals[a] * k, off: 0 }; });
    var rpos = colIdx.map(function (_, b) { var y = ry; for (var q = 0; q < b; q++) y += rightVals[q] * k + gapY; return { y: y, h: rightVals[b] * k, off: 0 }; });
    var g = add(ctx.svg, "g");
    var xm = (lx + nodeW + rx) / 2;
    rowIdx.forEach(function (i, a) {
      colIdx.forEach(function (j, b) {
        var v = Math.max(0, cols[j].values[i] || 0);
        if (!v) return;
        var th = v * k, y0 = lpos[a].y + lpos[a].off, y1 = rpos[b].y + rpos[b].off;
        lpos[a].off += th; rpos[b].off += th;
        var d = "M" + fixed(lx + nodeW) + "," + fixed(y0) + "C" + fixed(xm) + "," + fixed(y0) + " " + fixed(xm) + "," + fixed(y1) + " " + fixed(rx) + "," + fixed(y1) +
          "L" + fixed(rx) + "," + fixed(y1 + th) + "C" + fixed(xm) + "," + fixed(y1 + th) + " " + fixed(xm) + "," + fixed(y0 + th) + " " + fixed(lx + nodeW) + "," + fixed(y0 + th) + "Z";
        var link = add(g, "path", { d: d, fill: colors[a], "fill-opacity": 0.32, "class": "sankey-link" });
        tipOn(link, rows[i] + " → " + cols[j].name, [{ label: "Flow", value: ctx.fmt.full(v), color: colors[a] }, { label: "Of source", value: fixed(v / leftVals[a] * 100) + "%" }]);
      });
    });
    var fs = ctx.compact ? 9 : 10;
    rowIdx.forEach(function (i, a) {
      add(g, "rect", { x: lx, y: fixed(lpos[a].y), width: nodeW, height: Math.max(1, fixed(lpos[a].h)), rx: 2, fill: colors[a] });
      text(g, lx - 6, lpos[a].y + lpos[a].h / 2 + 3.5, trunc(rows[i], ctx.compact ? 9 : 16), { anchor: "end", size: fs, fill: ctx.theme.text1, events: false });
    });
    var rcolors = paletteColors(ctx.cfg.palette, colIdx.length + 3, ctx.light).slice(3);
    colIdx.forEach(function (j, b) {
      add(g, "rect", { x: fixed(rx), y: fixed(rpos[b].y), width: nodeW, height: Math.max(1, fixed(rpos[b].h)), rx: 2, fill: rcolors[b] || ctx.theme.text2 });
      text(g, rx + nodeW + 6, rpos[b].y + rpos[b].h / 2 + 3.5, trunc(cols[j].name, ctx.compact ? 9 : 16), { size: fs, fill: ctx.theme.text1, events: false });
    });
  }

  function emptyNote(ctx, message) {
    text(ctx.svg, ctx.width / 2, ctx.height / 2, message, { anchor: "middle", size: 11, fill: ctx.theme.text2 });
  }

  // ---------------------------------------------------------------------------------------------
  // Legend + header
  // ---------------------------------------------------------------------------------------------
  function drawHeader(ctx) {
    var cfg = ctx.cfg, top = ctx.compact ? 6 : 10;
    if (cfg.title && !ctx.compact) {
      text(ctx.svg, 14, 22, trunc(cfg.title, Math.floor((ctx.width - 28) / 7.4)), { size: 13, weight: 650, fill: ctx.theme.text0, events: false });
      top = 32;
      if (cfg.subtitle) { text(ctx.svg, 14, 37, trunc(cfg.subtitle, Math.floor((ctx.width - 28) / 5.6)), { size: 10, fill: ctx.theme.text2, events: false }); top = 44; }
    }
    ctx.top = top;
  }
  function drawLegend(ctx, items, interactive) {
    if (ctx.cfg.showLegend === false || !items || items.length < 2) return;
    var fs = ctx.compact ? 9 : 10, rowY = ctx.top + (ctx.compact ? 6 : 8), x = ctx.compact ? 10 : 14, maxX = ctx.width - 12;
    var g = add(ctx.svg, "g", { class: "chart-legend" });
    var shown = 0;
    for (var i = 0; i < items.length; i++) {
      var it = items[i], label = trunc(it.label, ctx.compact ? 12 : 22), w = 16 + textWidth(label, fs) + 14;
      if (x + w > maxX && i > 0) { text(g, x, rowY + 3, "+" + (items.length - i), { size: fs, fill: ctx.theme.text2 }); break; }
      var item = add(g, "g", { class: "chart-legend-item" + (interactive ? " is-button" : ""), "data-legend": it.idx != null ? it.idx : null, opacity: it.hidden ? 0.4 : 1 });
      if (it.line) add(item, "rect", { x: x, y: rowY - 1, width: 12, height: 3, rx: 1.5, fill: it.color });
      else add(item, "rect", { x: x, y: rowY - 4, width: 9, height: 9, rx: 2.5, fill: it.color });
      text(item, x + 15, rowY + 3.5, label, { size: fs, fill: ctx.theme.text1, decoration: it.hidden ? "line-through" : null });
      var hit = add(item, "rect", { x: x - 3, y: rowY - 9, width: w - 4, height: 18, fill: "transparent" });
      if (interactive) {
        (function (entry, node) {
          node.addEventListener("pointerenter", function () { highlightSeries(ctx.svg, entry.idx); });
          node.addEventListener("pointerleave", function () { highlightSeries(ctx.svg, null); });
          node.addEventListener("click", function () {
            var hidden = ctx.host.__kfHidden || (ctx.host.__kfHidden = {});
            var visibleCount = ctx.series.filter(function (s) { return !hidden[s.name]; }).length;
            if (!hidden[entry.name] && visibleCount <= 1) return;
            hidden[entry.name] = !hidden[entry.name];
            draw(ctx.host, ctx.host.__kfData, ctx.host.__kfConfig, ctx.host.__kfOptions);
          });
        })(it, hit);
      }
      x += w;
      shown++;
    }
    ctx.top += ctx.compact ? 16 : 20;
    return shown;
  }

  // ---------------------------------------------------------------------------------------------
  // draw()
  // ---------------------------------------------------------------------------------------------
  var RENDERERS = {
    bar: function (c) { drawColumns(c, "grouped"); },
    stacked: function (c) { drawColumns(c, "stacked"); },
    stacked100: function (c) { drawColumns(c, "percent"); },
    hbar: drawHBar,
    line: function (c) { drawLines(c, false); },
    area: function (c) { drawLines(c, true); },
    combo: function (c) { if (c.vis.length < 2) drawColumns(c, "grouped"); else drawCombo(c); },
    waterfall: drawWaterfall,
    histogram: drawHistogram,
    box: drawBox,
    scatter: function (c) { drawXY(c, false); },
    bubble: function (c) { drawXY(c, true); },
    radar: drawRadar,
    pie: function (c) { drawPie(c, false); },
    donut: function (c) { drawPie(c, true); },
    treemap: drawTreemap,
    funnel: drawFunnel,
    gauge: drawGauge,
    heatmap: drawHeatmap,
    sankey: drawSankey,
  };

  function hasData(data) {
    return !!(data && data.categories && data.categories.length && data.series && data.series.length);
  }
  function hostBox(host, options) {
    var cs = getComputedStyle(host);
    var px = function (v) { return parseFloat(v) || 0; };
    var innerW = host.clientWidth - px(cs.paddingLeft) - px(cs.paddingRight);
    var outerH = options.height || host.clientHeight;
    var innerH = outerH - px(cs.paddingTop) - px(cs.paddingBottom);
    return { w: innerW, h: innerH };
  }
  function sortedCopy(cats, series, mode) {
    var totals = cats.map(function (_, i) { return series.reduce(function (a, s) { return a + Math.abs(isNum(s.values[i]) ? s.values[i] : 0); }, 0); });
    var order = cats.map(function (_, i) { return i; });
    order.sort(function (a, b) { return mode === "asc" ? totals[a] - totals[b] : totals[b] - totals[a]; });
    return {
      cats: order.map(function (i) { return cats[i]; }),
      series: series.map(function (s) { return Object.assign({}, s, { values: order.map(function (i) { return s.values[i]; }) }); }),
    };
  }

  function draw(host, data, config, options) {
    if (!host) return null;
    config = config || {};
    options = options || {};
    hideTip();
    host.innerHTML = "";
    host.__kfData = data;
    host.__kfConfig = config;
    host.__kfOptions = options;
    if (!hasData(data)) {
      host.innerHTML = stateHtml("empty", "Nothing to plot", "Choose a category and a measure with data.");
      return null;
    }
    var type = TYPE_MAP[config.type] ? config.type : "bar";
    var compact = !!config.compact, light = !!config.lightTheme;
    var box = hostBox(host, options);
    var width = Math.max(compact ? 150 : 260, Math.round(box.w || 460));
    var height = Math.max(compact ? 100 : 170, Math.round(box.h || 260));
    var theme = readTheme(light);

    var cats = data.categories.map(function (c) { return c == null ? "(blank)" : String(c); });
    var series = data.series.map(function (s, i) {
      return { name: String(s.name == null ? "Series " + (i + 1) : s.name), idx: i, values: cats.map(function (_, ci) { var v = s.values ? s.values[ci] : null; return isNum(v) ? v : numOrNull(v); }) };
    });
    var colors = paletteColors(config.palette, series.length + 2, light);
    series.forEach(function (s) { s.color = colors[s.idx]; });
    if (config.sort === "asc" || config.sort === "desc") {
      if (type !== "line" && type !== "area" && type !== "scatter" && type !== "bubble" && type !== "waterfall" && type !== "radar" && type !== "combo" && type !== "histogram" && type !== "box") {
        var sorted = sortedCopy(cats, series, config.sort);
        cats = sorted.cats;
        series = sorted.series;
      }
    }

    // Drag-to-zoom state belongs to the host so it survives theme and resize redraws.
    var zoomKey = type + "|" + cats.length + "|" + cats[0] + "|" + cats[cats.length - 1];
    var zoom = host.__kfZoom && host.__kfZoom.key === zoomKey && ZOOMABLE[type] ? host.__kfZoom : null;
    if (!zoom) host.__kfZoom = null;
    var offset = 0;
    if (zoom) {
      offset = clamp(zoom.from, 0, cats.length - 1);
      var end = clamp(zoom.to, offset, cats.length - 1);
      cats = cats.slice(offset, end + 1);
      series = series.map(function (s) { return Object.assign({}, s, { values: s.values.slice(offset, end + 1) }); });
    }
    var hidden = host.__kfHidden || (host.__kfHidden = {});
    var vis = series.filter(function (s) { return !hidden[s.name]; });
    if (!vis.length) { vis = series; host.__kfHidden = hidden = {}; }

    var svg = el("svg", { viewBox: "0 0 " + width + " " + height, class: "chart-svg", role: "img", "aria-label": config.title || "Chart", "data-type": type });
    var defs = add(svg, "defs");
    var ctx = {
      host: host, svg: svg, defs: defs, width: width, height: height, type: type, cfg: config, options: options, compact: compact, light: light,
      theme: theme, fmt: formatter(config), cats: cats, series: series, vis: vis, offset: offset, zoomKey: zoomKey, top: 0, crossActive: false,
    };
    host.appendChild(svg);
    // The fixed title/legend band needs to be known before the plot is laid out.
    drawHeader(ctx);
    var legendItems = null, interactive = false;
    if (SERIES_LEGEND[type] && !(type === "combo" && series.length < 2)) {
      legendItems = series.map(function (s) { return { label: s.name, color: s.color, idx: s.idx, name: s.name, hidden: !!hidden[s.name], line: type === "combo" && s.idx > 0 || type === "line" }; });
      interactive = true;
    }
    if (type === "waterfall") legendItems = [{ label: "Increase", color: config.cfHigh || theme.pos }, { label: "Decrease", color: config.cfLow || theme.neg }, { label: "Total", color: theme.total }];
    if (legendItems) drawLegend(ctx, legendItems, interactive);

    try {
      (RENDERERS[type] || RENDERERS.bar)(ctx);
    } catch (err) {
      host.innerHTML = stateHtml("error", "Could not draw this chart", err && err.message ? err.message : String(err));
      return null;
    }
    bindTips(ctx);
    if (zoom) {
      var reset = document.createElement("button");
      reset.type = "button";
      reset.className = "chart-zoom-reset";
      reset.textContent = "Reset zoom";
      reset.addEventListener("click", function () { host.__kfZoom = null; draw(host, data, config, options); });
      host.appendChild(reset);
    }
    if (options.afterDraw) options.afterDraw(svg);
    return svg;
  }

  // ---------------------------------------------------------------------------------------------
  // Export
  // ---------------------------------------------------------------------------------------------
  function serialize(svg, options) {
    options = options || {};
    var clone = svg.cloneNode(true);
    clone.setAttribute("xmlns", NS);
    var vb = (svg.getAttribute("viewBox") || "0 0 600 360").split(/\s+/).map(Number);
    var scale = options.scale || 1;
    clone.setAttribute("width", Math.round(vb[2] * scale));
    clone.setAttribute("height", Math.round(vb[3] * scale));
    var family = "";
    try { family = getComputedStyle(svg).fontFamily; } catch (err) { /* ignore */ }
    clone.setAttribute("font-family", family || "Inter, 'Segoe UI', system-ui, sans-serif");
    Array.prototype.slice.call(clone.querySelectorAll(".chart-ui")).forEach(function (node) { if (node.parentNode) node.parentNode.removeChild(node); });
    var bg = document.createElementNS(NS, "rect");
    bg.setAttribute("width", "100%");
    bg.setAttribute("height", "100%");
    bg.setAttribute("fill", options.background || "#ffffff");
    clone.insertBefore(bg, clone.firstChild);
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + new XMLSerializer().serializeToString(clone);
  }
  function toPng(svg, options) {
    options = options || {};
    var scale = options.scale || 2;
    var markup = serialize(svg, Object.assign({}, options, { scale: scale }));
    return new Promise(function (resolve, reject) {
      var vb = (svg.getAttribute("viewBox") || "0 0 600 360").split(/\s+/).map(Number);
      var img = new Image();
      var url = "data:image/svg+xml;charset=utf-8," + encodeURIComponent(markup);
      img.onload = function () {
        var canvas = document.createElement("canvas");
        canvas.width = Math.round(vb[2] * scale);
        canvas.height = Math.round(vb[3] * scale);
        var c2d = canvas.getContext("2d");
        c2d.drawImage(img, 0, 0, canvas.width, canvas.height);
        canvas.toBlob(function (blob) { blob ? resolve(blob) : reject(new Error("PNG encoding failed")); }, "image/png");
      };
      img.onerror = function () { reject(new Error("Could not rasterise the chart")); };
      img.src = url;
    });
  }

  global.StudioCharts = {
    TYPES: TYPES, TYPE_IDS: TYPE_IDS, PALETTES: PALETTES, draw: draw, typeIcon: typeIcon, stateHtml: stateHtml,
    serialize: serialize, toPng: toPng, niceTicks: niceTicks, hideTip: hideTip,
    _internals: { squarify: squarify, quantile: quantile, linePath: linePath, formatter: formatter, mix: mix },
  };
})(typeof window !== "undefined" ? window : globalThis);
