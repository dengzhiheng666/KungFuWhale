/* ============================================================================
   Data Studio — dashboard layout engine
   Pure geometry for the dashboard canvas: tile normalization, collision
   resolution, upward compaction, auto arrangement and CSS placement.
   No DOM access, so the same code is unit-tested from Node.
   ========================================================================== */
(function (root, factory) {
  "use strict";
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  if (root) root.StudioLayout = api;
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  const CANVAS_DEFAULTS = {
    cols: 12,
    rowHeight: 70,
    gap: 10,
    pad: 14,
    mode: "grid",
    compact: true,
    background: "grid",
    accent: "",
    radius: 10,
    shadow: true,
    showHeaders: true,
    fixedWidth: 0,
  };
  const COLUMN_CHOICES = [12, 16, 24];
  const MAX_ROWS = 60;
  const MIN_ROWS = 6;
  const FREE_STEP = 0.05;
  const MIN_FREE = 0.5;

  const clamp = (n, low, high) => Math.max(low, Math.min(high, n));
  const num = (value, fallback) => {
    const n = Number(value);
    return Number.isFinite(n) ? n : fallback;
  };
  const roundTo = (value, step) => Math.round(value / step) * step;
  const round2 = (value) => Math.round(value * 100) / 100;

  // ---------------------------------------------------------------------------
  // Canvas
  // ---------------------------------------------------------------------------
  function normalizeCanvas(raw) {
    const src = raw && typeof raw === "object" ? raw : {};
    const canvas = Object.assign({}, CANVAS_DEFAULTS, src);
    const cols = Number(canvas.cols);
    canvas.cols = COLUMN_CHOICES.includes(cols) ? cols : CANVAS_DEFAULTS.cols;
    canvas.rowHeight = clamp(Math.round(num(canvas.rowHeight, 70)), 40, 140);
    canvas.gap = clamp(Math.round(num(canvas.gap, 10)), 0, 28);
    canvas.pad = clamp(Math.round(num(canvas.pad, 14)), 0, 40);
    canvas.mode = canvas.mode === "free" ? "free" : "grid";
    canvas.compact = canvas.compact !== false;
    canvas.background = ["grid", "dots", "plain", "glow"].includes(canvas.background) ? canvas.background : "grid";
    canvas.accent = typeof canvas.accent === "string" ? canvas.accent : "";
    canvas.radius = clamp(Math.round(num(canvas.radius, 10)), 0, 20);
    canvas.shadow = canvas.shadow !== false;
    canvas.showHeaders = canvas.showHeaders !== false;
    canvas.fixedWidth = clamp(Math.round(num(canvas.fixedWidth, 0)), 0, 2400);
    return canvas;
  }

  function columnStep(canvas) {
    // Width of one column plus one gap, for a canvas of the given logical width.
    return function (width) {
      const total = num(width, 0);
      if (total <= 0) return 1;
      return Math.max(1, (total - canvas.gap * (canvas.cols - 1)) / canvas.cols + canvas.gap);
    };
  }

  // ---------------------------------------------------------------------------
  // Tiles
  // ---------------------------------------------------------------------------
  function defaultSize(type, cols) {
    const c = Number(cols) || CANVAS_DEFAULTS.cols;
    if (type === "kpi") return { w: Math.max(1, Math.round(c / 4)), h: 2 };
    if (type === "chart") return { w: Math.max(2, Math.round(c / 2)), h: 4 };
    if (type === "pivot") return { w: c, h: 4 };
    if (type === "text") return { w: c, h: 2 };
    return { w: Math.max(2, Math.round(c / 2)), h: 4 };
  }

  function normalizeTile(raw, canvas, type) {
    const cfg = canvas && canvas.cols ? canvas : normalizeCanvas(canvas);
    const src = raw && typeof raw === "object" ? raw : {};
    const size = defaultSize(type || src.type, cfg.cols);
    const free = cfg.mode === "free";
    const minW = free ? MIN_FREE : 1;
    const minH = free ? MIN_FREE : 1;
    const q = free ? FREE_STEP : 1;
    let w = num(src.w, size.w);
    let h = num(src.h, size.h);
    let x = num(src.x, 0);
    let y = num(src.y, 0);
    w = clamp(roundTo(w, q), minW, cfg.cols);
    x = clamp(roundTo(x, q), 0, Math.max(0, cfg.cols - w));
    w = clamp(w, minW, cfg.cols - x);
    h = clamp(roundTo(h, q), minH, MAX_ROWS);
    y = clamp(roundTo(y, q), 0, MAX_ROWS - h);
    const out = Object.assign({}, src);
    out.x = free ? round2(x) : Math.round(x);
    out.y = free ? round2(y) : Math.round(y);
    out.w = free ? round2(w) : Math.round(w);
    out.h = free ? round2(h) : Math.round(h);
    return out;
  }

  function verticalOverlap(a, b) {
    return !(a.y + a.h <= b.y || b.y + b.h <= a.y);
  }
  function horizontalOverlap(a, b) {
    return !(a.x + a.w <= b.x || b.x + b.w <= a.x);
  }
  function overlaps(a, b) {
    return horizontalOverlap(a, b) && verticalOverlap(a, b);
  }
  function collides(tiles, tile, ignoreId) {
    const list = tiles || [];
    for (let i = 0; i < list.length; i++) {
      const other = list[i];
      if (!other) continue;
      if (ignoreId && other.id === ignoreId) continue;
      if (other.id && tile.id && other.id === tile.id) continue;
      if (overlaps(other, tile)) return true;
    }
    return false;
  }

  function byPosition(a, b) {
    if (Math.abs(a.y - b.y) > 0.001) return a.y - b.y;
    if (Math.abs(a.x - b.x) > 0.001) return a.x - b.x;
    return (a.index || 0) - (b.index || 0);
  }

  function cloneTile(tile) {
    return Object.assign({}, tile);
  }

  // First free slot scanning rows top-to-bottom, columns left-to-right.
  function findFreeSlot(tiles, w, h, cols, fromY) {
    const list = tiles || [];
    const width = clamp(Math.round(num(w, 1)), 1, cols);
    const height = clamp(Math.round(num(h, 1)), 1, MAX_ROWS);
    for (let y = Math.max(0, Math.round(num(fromY, 0))); y < MAX_ROWS; y++) {
      for (let x = 0; x <= cols - width; x++) {
        const probe = { x, y, w: width, h: height };
        if (!collides(list, probe)) return { x, y, w: width, h: height };
      }
    }
    return { x: 0, y: canvasRows(list), w: width, h: height };
  }

  // Pull every tile as high as it can go while keeping its column and order.
  function compact(tiles, cols) {
    const list = (tiles || []).map(cloneTile);
    const order = list.slice().sort(byPosition);
    const placed = [];
    order.forEach((tile) => {
      let y = 0;
      let guard = 0;
      while (collides(placed, Object.assign({}, tile, { y })) && guard < MAX_ROWS * 4) {
        y += 1;
        guard += 1;
      }
      tile.y = y;
      placed.push(tile);
    });
    return list;
  }

  // Keep the anchor where it is and push anything it overlaps downward.
  function pushDown(tiles, anchorId, cols) {
    const list = (tiles || []).map(cloneTile);
    const anchor = list.find((tile) => tile.id && tile.id === anchorId);
    const placed = anchor ? [anchor] : [];
    const rest = list.filter((tile) => tile !== anchor).sort(byPosition);
    rest.forEach((tile) => {
      let guard = 0;
      while (collides(placed, tile) && guard < MAX_ROWS * 4) {
        const blockers = placed.filter((item) => overlaps(item, tile));
        const bottom = blockers.reduce((max, item) => Math.max(max, item.y + item.h), tile.y + 1);
        tile.y = bottom;
        guard += 1;
      }
      placed.push(tile);
    });
    return list;
  }

  // Normalize and make the layout legal for the current canvas mode.
  function settle(tiles, anchorId, canvas) {
    const cfg = canvas && canvas.cols ? canvas : normalizeCanvas(canvas);
    const list = (tiles || []).map((tile) => normalizeTile(tile, cfg, tile.type));
    if (cfg.mode === "free") return list;
    return cfg.compact ? compact(list, cfg.cols) : pushDown(list, anchorId, cfg.cols);
  }

  // Flow layout in visual order, preserving each tile's size.
  function autoArrange(tiles, cols) {
    const list = (tiles || []).map(cloneTile).sort(byPosition);
    let x = 0;
    let y = 0;
    let rowHeight = 0;
    list.forEach((tile) => {
      const w = clamp(Math.round(tile.w), 1, cols);
      const h = clamp(Math.round(tile.h), 1, MAX_ROWS);
      if (x + w > cols) {
        x = 0;
        y += rowHeight || h;
        rowHeight = 0;
      }
      tile.x = x;
      tile.y = y;
      tile.w = w;
      tile.h = h;
      x += w;
      rowHeight = Math.max(rowHeight, h);
      if (x >= cols) {
        x = 0;
        y += rowHeight;
        rowHeight = 0;
      }
    });
    return list;
  }

  function scaleTile(tile, fromCols, toCols, mode) {
    const ratio = (Number(toCols) || 12) / (Number(fromCols) || 12);
    const out = Object.assign({}, tile);
    const q = mode === "free" ? FREE_STEP : 1;
    out.x = roundTo(Math.max(0, num(tile.x, 0) * ratio), q);
    out.w = roundTo(Math.max(mode === "free" ? MIN_FREE : 1, num(tile.w, 4) * ratio), q);
    return out;
  }

  function canvasRows(tiles, minRows) {
    let bottom = 0;
    (tiles || []).forEach((tile) => {
      if (!tile) return;
      bottom = Math.max(bottom, num(tile.y, 0) + num(tile.h, 0));
    });
    return Math.max(num(minRows, MIN_ROWS), Math.ceil(bottom));
  }

  function canvasHeight(tiles, canvas) {
    const cfg = canvas && canvas.cols ? canvas : normalizeCanvas(canvas);
    const rows = canvasRows(tiles);
    return Math.max(120, rows * (cfg.rowHeight + cfg.gap) - cfg.gap);
  }

  // ---------------------------------------------------------------------------
  // Pixels / CSS
  // ---------------------------------------------------------------------------
  function toPixels(tile, canvas, width) {
    const cfg = canvas && canvas.cols ? canvas : normalizeCanvas(canvas);
    const total = Math.max(1, num(width, 0));
    const colWidth = Math.max(1, (total - cfg.gap * (cfg.cols - 1)) / cfg.cols);
    return {
      left: num(tile.x, 0) * (colWidth + cfg.gap),
      top: num(tile.y, 0) * (cfg.rowHeight + cfg.gap),
      width: Math.max(1, num(tile.w, 1) * colWidth + Math.max(0, num(tile.w, 1) - 1) * cfg.gap),
      height: Math.max(1, num(tile.h, 1) * cfg.rowHeight + Math.max(0, num(tile.h, 1) - 1) * cfg.gap),
    };
  }

  function pct(value) {
    return String(Math.round(value * 10000) / 10000) + "%";
  }
  function px(value) {
    return String(Math.round(value * 1000) / 1000) + "px";
  }

  // Percentage-based horizontal placement keeps the layout fluid when the
  // canvas is resized; vertical placement stays in row pixels.
  function placementParts(tile, canvas) {
    const cfg = canvas && canvas.cols ? canvas : normalizeCanvas(canvas);
    const x = num(tile.x, 0);
    const w = clamp(num(tile.w, 1), cfg.mode === "free" ? MIN_FREE : 1, cfg.cols);
    const y = Math.max(0, num(tile.y, 0));
    const h = Math.max(cfg.mode === "free" ? MIN_FREE : 1, num(tile.h, 1));
    return {
      left: "calc(" + pct((x / cfg.cols) * 100) + " + " + px((cfg.gap * x) / cfg.cols) + ")",
      top: px(y * (cfg.rowHeight + cfg.gap)),
      width: "calc(" + pct((w / cfg.cols) * 100) + " - " + px(cfg.gap * (1 - w / cfg.cols)) + ")",
      height: px(h * cfg.rowHeight + Math.max(0, h - 1) * cfg.gap),
    };
  }

  function placementStyle(tile, canvas) {
    const parts = placementParts(tile, canvas);
    return "left:" + parts.left + ";top:" + parts.top + ";width:" + parts.width + ";height:" + parts.height + ";";
  }

  return {
    CANVAS_DEFAULTS: CANVAS_DEFAULTS,
    COLUMN_CHOICES: COLUMN_CHOICES,
    MAX_ROWS: MAX_ROWS,
    MIN_ROWS: MIN_ROWS,
    FREE_STEP: FREE_STEP,
    MIN_FREE: MIN_FREE,
    clamp: clamp,
    normalizeCanvas: normalizeCanvas,
    columnStep: columnStep,
    defaultSize: defaultSize,
    normalizeTile: normalizeTile,
    overlaps: overlaps,
    collides: collides,
    findFreeSlot: findFreeSlot,
    compact: compact,
    pushDown: pushDown,
    settle: settle,
    autoArrange: autoArrange,
    scaleTile: scaleTile,
    canvasRows: canvasRows,
    canvasHeight: canvasHeight,
    toPixels: toPixels,
    placementParts: placementParts,
    placementStyle: placementStyle,
  };
});
