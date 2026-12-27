/* ============================================================================
   Kung Fu Whale — Data Studio
   Vanilla JS, no build. Talks to the local Python studio endpoints.
   ========================================================================== */
(function () {
  "use strict";

  const $ = (id) => document.getElementById(id);
  const $$ = (sel, root) => Array.from((root || document).querySelectorAll(sel));

  // ---------------------------------------------------------------------------
  // Icons
  // ---------------------------------------------------------------------------
  const ICON_PATHS = {
    database: '<ellipse cx="12" cy="5" rx="8.5" ry="3"/><path d="M20.5 5v14c0 1.66-3.8 3-8.5 3s-8.5-1.34-8.5-3V5"/><path d="M3.5 12c0 1.66 3.8 3 8.5 3s8.5-1.34 8.5-3"/>',
    diagram: '<rect x="3" y="4" width="7" height="5" rx="1.5"/><rect x="14" y="15" width="7" height="5" rx="1.5"/><rect x="3" y="15" width="7" height="5" rx="1.5"/><path d="M6.5 9v3a2 2 0 0 0 2 2H10M17.5 15v-3a2 2 0 0 0-2-2H14"/>',
    fit: '<path d="M8 3H5a2 2 0 0 0-2 2v3M16 3h3a2 2 0 0 1 2 2v3M8 21H5a2 2 0 0 1-2-2v-3M16 21h3a2 2 0 0 0 2-2v-3"/>',
    folder: '<path d="M3 19V5a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v2"/><path d="M3 19l3-8h16l-3 8z"/>',
    folderOpen: '<path d="M3 19V5a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v2"/><path d="M3 19l3-8h16l-3 8z"/>',
    chat: '<path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/>',
    search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4.2-4.2"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    close: '<path d="M6 6l12 12M18 6L6 18"/>',
    refresh: '<path d="M21 4v6h-6"/><path d="M20.49 15a9 9 0 1 1-2.12-9.36L21 10"/>',
    save: '<path d="M19 21H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h11l5 5v11a2 2 0 0 1-2 2z"/><path d="M17 21v-8H7v8M7 3v5h8"/>',
    play: '<path d="M7 4l13 8-13 8z" fill="currentColor" stroke="none"/>',
    stop: '<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor" stroke="none"/>',
    download: '<path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M4 21h16"/>',
    upload: '<path d="M12 16V4"/><path d="M7 9l5-5 5 5"/><path d="M4 20h16"/>',
    trash: '<path d="M3 6h18"/><path d="M19 6v14a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2V6"/><path d="M8 6V4a2 2 0 0 1 2-2h4a2 2 0 0 1 2 2v2"/>',
    chart: '<path d="M3 20h18"/><path d="M5 20V9M10 20V4M15 20v-7M20 20V7"/>',
    chartLine: '<path d="M3 19l5-6 4 3 4-7 5 4"/><path d="M3 21h18"/>',
    chartPie: '<path d="M21 12a9 9 0 1 1-9-9v9z"/><path d="M12 3a9 9 0 0 1 9 9h-9z"/>',
    sparkle: '<path d="M12 2l1.9 6.1L20 10l-6.1 1.9L12 18l-1.9-6.1L4 10l6.1-1.9z" fill="currentColor" stroke="none"/><path d="M19 16l.8 2.2L22 19l-2.2.8L19 22l-.8-2.2L16 19l2.2-.8z" fill="currentColor" stroke="none"/>',
    wand: '<path d="M15 4V2M15 10V8M11 6H9M21 6h-2"/><path d="M18 9l-3-3"/><path d="M3 21L17 7"/><path d="M14 21l1-3 3-1-3-1-1-3-1 3-3 1 3 1z" fill="currentColor" stroke="none"/>',
    code: '<path d="M8 6l-6 6 6 6M16 6l6 6-6 6"/>',
    table: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9.5h18M3 15h18M9 4v16M15 4v16"/>',
    columns: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16M15 4v16"/>',
    rows: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9.5h18M3 15h18"/>',
    dashboard: '<rect x="3" y="3" width="7" height="9" rx="1.5"/><rect x="14" y="3" width="7" height="5" rx="1.5"/><rect x="14" y="12" width="7" height="9" rx="1.5"/><rect x="3" y="16" width="7" height="5" rx="1.5"/>',
    analysis: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/><path d="M8 13h8M8 17h5M8 9h2"/>',
    automation: '<path d="M13 2L4 14h7l-1 8 9-12h-7z"/>',
    bolt: '<path d="M13 2L4 14h7l-1 8 9-12h-7z" fill="currentColor" stroke="none"/>',
    chevronRight: '<path d="M9 6l6 6-6 6"/>',
    chevronDown: '<path d="M6 9l6 6 6-6"/>',
    chevronLeft: '<path d="M15 6l-6 6 6 6"/>',
    more: '<circle cx="5" cy="12" r="1.4" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.4" fill="currentColor" stroke="none"/><circle cx="19" cy="12" r="1.4" fill="currentColor" stroke="none"/>',
    link: '<path d="M10 13a5 5 0 0 0 7.07.07l2-2A5 5 0 0 0 12 4l-1.1 1.1"/><path d="M14 11a5 5 0 0 0-7.07-.07l-2 2A5 5 0 0 0 12 20l1.1-1.1"/>',
    external: '<path d="M14 3h7v7"/><path d="M10 14L21 3"/><path d="M21 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h5"/>',
    arrowRight: '<path d="M4 12h16M13 5l7 7-7 7"/>',
    arrowLeft: '<path d="M20 12H4M11 19l-7-7 7-7"/>',
    check: '<path d="M20 6L9 17l-5-5"/>',
    warning: '<path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><path d="M12 9v4"/><path d="M12 17h.01"/>',
    info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5"/><path d="M12 8h.01"/>',
    file: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6"/>',
    csv: '<path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><path d="M14 2v6h6M8 13h8M8 17h8"/>',
    server: '<rect x="3" y="3" width="18" height="7" rx="2"/><rect x="3" y="14" width="18" height="7" rx="2"/><path d="M7 6.5h.01M7 17.5h.01"/>',
    sqlite: '<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 1.66 3.6 3 8 3s8-1.34 8-3V5"/><path d="M4 12c0 1.66 3.6 3 8 3s8-1.34 8-3"/>',
    sql: '<path d="M4 5h16M4 12h10M4 19h7"/><path d="M16 14l4 3-4 3"/>',
    pivot: '<rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M9 9v12"/><path d="M14 13l3 3-3 3"/>',
    filter: '<path d="M3 5h18l-7 8v6l-4 2v-8z"/>',
    sort: '<path d="M8 4v16M4 16l4 4 4-4"/><path d="M16 20V4M12 8l4-4 4 4"/>',
    copy: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    edit: '<path d="M12 20h9"/><path d="M16.5 3.5a2.1 2.1 0 0 1 3 3L7 19l-4 1 1-4z"/>',
    eye: '<path d="M1 12s4-7 11-7 11 7 11 7-4 7-11 7S1 12 1 12z"/><circle cx="12" cy="12" r="3"/>',
    settings: '<circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 0 1-4 0v-.09A1.65 1.65 0 0 0 9 19.4a1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06a1.65 1.65 0 0 0 .33-1.82 1.65 1.65 0 0 0-1.51-1H3a2 2 0 0 1 0-4h.09A1.65 1.65 0 0 0 4.6 9a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06a1.65 1.65 0 0 0 1.82.33H9a1.65 1.65 0 0 0 1-1.51V3a2 2 0 0 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9a1.65 1.65 0 0 0 1.51 1H21a2 2 0 0 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1z"/>',
    help: '<circle cx="12" cy="12" r="9"/><path d="M9.1 9a3 3 0 0 1 5.8 1c0 2-3 3-3 3"/><circle cx="12" cy="17" r="0.5" fill="currentColor" stroke="none"/>',
    moon: '<path d="M21 12.79A9 9 0 1 1 11.21 3 7 7 0 0 0 21 12.79z"/>',
    sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M4.93 4.93l1.41 1.41M17.66 17.66l1.41 1.41M2 12h2M20 12h2M4.93 19.07l1.41-1.41M17.66 6.34l1.41-1.41"/>',
    terminal: '<path d="M4 17l6-6-6-6M12 19h8"/>',
    history: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    duplicate: '<rect x="9" y="9" width="12" height="12" rx="2"/><path d="M5 15H4a2 2 0 0 1-2-2V4a2 2 0 0 1 2-2h9a2 2 0 0 1 2 2v1"/>',
    sidebar: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M9 4v16"/>',
    panel: '<rect x="3" y="4" width="18" height="16" rx="2"/><path d="M15 4v16"/>',
    hash: '<path d="M5 9h15M4 15h15M10 3.5L8 20.5M16 3.5l-2 17"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M16 3v4M8 3v4M3 10h18"/>',
    checkCircle: '<circle cx="12" cy="12" r="9"/><path d="M8 12l3 3 5-6"/>',
    xCircle: '<circle cx="12" cy="12" r="9"/><path d="M9 9l6 6M15 9l-6 6"/>',
    layers: '<path d="M12 2l9 5-9 5-9-5z"/><path d="M3 12l9 5 9-5M3 17l9 5 9-5"/>',
    pin: '<path d="M12 22s7-6.1 7-12a7 7 0 1 0-14 0c0 5.9 7 12 7 12z"/><circle cx="12" cy="10" r="2.5"/>',
    lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6 8-6s8 2 8 6"/>',
    palette: '<circle cx="12" cy="12" r="9"/><circle cx="7.5" cy="10" r="1"/><circle cx="12" cy="7" r="1"/><circle cx="16.5" cy="10" r="1"/><path d="M12 21a3 3 0 0 1 0-6h2a2 2 0 0 0 0-4"/>',
    grip: '<circle cx="9" cy="6" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="6" r="1" fill="currentColor" stroke="none"/><circle cx="9" cy="12" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="12" r="1" fill="currentColor" stroke="none"/><circle cx="9" cy="18" r="1" fill="currentColor" stroke="none"/><circle cx="15" cy="18" r="1" fill="currentColor" stroke="none"/>',
    undo: '<path d="M9 14L4 9l5-5"/><path d="M4 9h9a7 7 0 0 1 0 14h-3"/>',
    redo: '<path d="M15 14l5-5-5-5"/><path d="M20 9h-9a7 7 0 0 0 0 14h3"/>',
    monitor: '<rect x="2" y="4" width="20" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
    tablet: '<rect x="5" y="2" width="14" height="20" rx="2"/><path d="M12 18h.01"/>',
    mobile: '<rect x="7" y="2" width="10" height="20" rx="2"/><path d="M12 18h.01"/>',
    present: '<rect x="3" y="4" width="18" height="13" rx="2"/><path d="M10 9l5 3-5 3z" fill="currentColor" stroke="none"/><path d="M8 21h8M12 17v4"/>',
    sliders: '<path d="M4 6h9M18 6h2M4 12h3M12 12h8M4 18h11M20 18h0"/><circle cx="15.5" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/>',
    tag: '<path d="M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9z"/><circle cx="8" cy="8" r="1.3"/>',
    image: '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="M21 16l-5-5-8 8"/>',
    tidy: '<rect x="3" y="4" width="7" height="6" rx="1.5"/><rect x="14" y="4" width="7" height="6" rx="1.5"/><rect x="3" y="14" width="18" height="6" rx="1.5"/>',
    maximize: '<path d="M4 9V4h5M20 9V4h-5M4 15v5h5M20 15v5h-5"/>',
    minimize: '<path d="M9 4v5H4M15 4v5h5M9 20v-5H4M15 20v-5h5"/>',
    arrowUp: '<path d="M12 20V4M5 11l7-7 7 7"/>',
    arrowDown: '<path d="M12 4v16M5 13l7 7 7-7"/>',
    reset: '<path d="M3 12a9 9 0 1 0 3-6.7"/><path d="M3 4v5h5"/>',
    swap: '<path d="M4 8h13M13 4l4 4-4 4"/><path d="M20 16H7M11 12l-4 4 4 4"/>',
  };
  function icon(name, cls) {
    const path = ICON_PATHS[name] || ICON_PATHS.info;
    return '<svg class="ico' + (cls ? " " + cls : "") + '" viewBox="0 0 24 24" aria-hidden="true">' + path + "</svg>";
  }

  // ---------------------------------------------------------------------------
  // Small helpers
  // ---------------------------------------------------------------------------
  const esc = (value) => String(value == null ? "" : value)
    .replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;").replace(/'/g, "&#39;");
  const uid = (prefix) => (prefix || "id") + "_" + Date.now().toString(36) + "_" + Math.random().toString(36).slice(2, 7);
  const clamp = (n, low, high) => Math.max(low, Math.min(high, n));
  const pluralWord = (n, singular, plural) => Number(n) === 1 ? singular : (plural || (singular + "s"));
  const isNum = (v) => typeof v === "number" && Number.isFinite(v);
  const toNum = (v) => {
    if (typeof v === "number") return Number.isFinite(v) ? v : null;
    if (typeof v === "boolean") return v ? 1 : 0;
    if (typeof v !== "string" || !v.trim()) return null;
    const n = Number(v.replace(/[$,%\s]/g, "").replace(/,/g, ""));
    return Number.isFinite(n) ? n : null;
  };
  function fmtNumber(value, format) {
    if (value == null || value === "") return "—";
    const n = toNum(value);
    if (n == null) return String(value);
    if (format === "percent") return new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 2 }).format(n);
    if (format === "compact") return new Intl.NumberFormat(undefined, { notation: "compact", maximumFractionDigits: 2 }).format(n);
    return new Intl.NumberFormat(undefined, { maximumFractionDigits: Math.abs(n) < 10 ? 2 : 4 }).format(n);
  }
  function fmtCompact(value) {
    const n = toNum(value);
    if (n == null) return String(value == null ? "" : value);
    if (Math.abs(n) >= 1e9) return (n / 1e9).toFixed(1).replace(/\.0$/, "") + "B";
    if (Math.abs(n) >= 1e6) return (n / 1e6).toFixed(1).replace(/\.0$/, "") + "M";
    if (Math.abs(n) >= 1e3) return (n / 1e3).toFixed(1).replace(/\.0$/, "") + "K";
    return new Intl.NumberFormat(undefined, { maximumFractionDigits: 2 }).format(n);
  }
  function fmtBytes(n) {
    n = Number(n) || 0;
    if (n >= 1024 * 1024 * 1024) return (n / 1073741824).toFixed(1).replace(/\.0$/, "") + " GB";
    if (n >= 1024 * 1024) return (n / 1048576).toFixed(1).replace(/\.0$/, "") + " MB";
    if (n >= 1024) return Math.round(n / 1024) + " KB";
    return n + " B";
  }
  function fmtTime(iso) {
    if (!iso) return "—";
    const d = new Date(iso);
    if (Number.isNaN(d.getTime())) return "—";
    const now = new Date();
    const sameDay = d.toDateString() === now.toDateString();
    const time = d.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
    return sameDay ? time : d.toLocaleDateString([], { month: "short", day: "numeric" }) + " · " + time;
  }
  function relTime(iso) {
    if (!iso) return "—";
    const t = new Date(iso).getTime();
    if (!Number.isFinite(t)) return "—";
    const diff = Math.round((Date.now() - t) / 1000);
    if (diff < 30) return "just now";
    if (diff < 3600) return Math.floor(diff / 60) + "m ago";
    if (diff < 86400) return Math.floor(diff / 3600) + "h ago";
    if (diff < 86400 * 14) return Math.floor(diff / 86400) + "d ago";
    return new Date(t).toLocaleDateString([], { month: "short", day: "numeric" });
  }
  function fmtDuration(ms) {
    if (ms == null) return "—";
    return ms < 1000 ? ms + " ms" : (ms / 1000).toFixed(ms < 10000 ? 2 : 1) + " s";
  }
  function baseName(path) {
    return String(path || "").split(/[\\/]/).filter(Boolean).pop() || String(path || "");
  }
  function stripExt(name) {
    return String(name || "").replace(/\.[^.]+$/, "");
  }
  function extOfPath(path) {
    const m = String(path || "").match(/\.([A-Za-z0-9]+)$/);
    return m ? m[1].toLowerCase() : "";
  }
  function pathJoin(base, name) {
    const sep = String(base || "").includes("\\") ? "\\" : "/";
    return String(base || "").replace(/[\\/]+$/, "") + sep + name;
  }
  function unique(list) {
    return Array.from(new Set((list || []).filter(Boolean)));
  }
  function clone(value) {
    try { return JSON.parse(JSON.stringify(value)); } catch (e) { return value; }
  }
  function debounce(fn, ms) {
    let timer = null;
    return function () {
      const args = arguments, self = this;
      clearTimeout(timer);
      timer = setTimeout(() => fn.apply(self, args), ms);
    };
  }
  function deepFind(arr, id) {
    return (arr || []).find((item) => item.id === id) || null;
  }
  function downloadBlob(filename, content, mime) {
    const blob = content instanceof Blob ? content : new Blob([content], { type: mime || "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1500);
  }
  async function copyText(text) {
    try {
      await navigator.clipboard.writeText(String(text == null ? "" : text));
      toast("Copied to clipboard", "ok");
    } catch (e) {
      toast("Clipboard access was blocked", "error");
    }
  }
  function cssVar(name) {
    return getComputedStyle(document.documentElement).getPropertyValue(name).trim() || "";
  }
  const SL = window.StudioLayout;

  function toast(message, kind, ms) {
    const host = $("toastHost");
    if (!host || !message) return;
    const el = document.createElement("div");
    el.className = "toast" + (kind === "error" ? " error" : "");
    el.textContent = window.StudioI18N ? window.StudioI18N.tr(message) : String(message);
    host.appendChild(el);
    setTimeout(() => {
      el.style.opacity = "0";
      setTimeout(() => el.remove(), 250);
    }, ms || 3600);
  }
  function markdownInline(text) {
    let s = esc(text);
    s = s.replace(/`([^`]+)`/g, "<code>$1</code>");
    s = s.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    s = s.replace(/__([^_]+)__/g, "<strong>$1</strong>");
    s = s.replace(/(^|[\s(])\*([^*\n]+)\*(?=[\s).,!?:;]|$)/g, "$1<em>$2</em>");
    s = s.replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    s = s.replace(/(^|\s)(https?:\/\/[^\s<]+)/g, '$1<a href="$2" target="_blank" rel="noopener">$2</a>');
    return s;
  }
  function markdownTableToHtml(lines) {
    if (!lines || lines.length < 2) return "";
    const parse = (line) => line.replace(/^\s*\|/, "").replace(/\|\s*$/, "").split("|").map((c) => c.trim());
    const head = parse(lines[0]);
    if (!head.length) return "";
    let html = "<table><thead><tr>" + head.map((c) => "<th>" + markdownInline(c) + "</th>").join("") + "</tr></thead><tbody>";
    for (let i = 2; i < lines.length; i++) {
      if (/^\s*\|?\s*[-: ]+\|/.test(lines[i])) continue;
      const cells = parse(lines[i]);
      html += "<tr>" + head.map((_, j) => "<td>" + markdownInline(cells[j] || "") + "</td>").join("") + "</tr>";
    }
    return html + "</tbody></table>";
  }
  function markdownToHtml(md) {
    const text = String(md || "").replace(/\r\n/g, "\n").trim();
    if (!text) return "";
    const blocks = [];
    let work = text.replace(/```([^\n]*)\n([\s\S]*?)```/g, (m, lang, code) => {
      const token = "@@CODE" + blocks.length + "@@";
      blocks.push("<pre><code>" + esc(code) + "</code></pre>");
      return token;
    });
    const lines = work.split("\n");
    const out = [];
    let i = 0;
    while (i < lines.length) {
      const line = lines[i];
      if (!line.trim()) { i++; continue; }
      if (/^@@CODE\d+@@$/.test(line.trim())) { out.push(line.trim()); i++; continue; }
      const fence = line.match(/^@@CODE(\d+)@@$/);
      if (fence) { out.push(blocks[Number(fence[1])] || ""); i++; continue; }
      const h = line.match(/^(#{1,4})\s+(.+)$/);
      if (h) { const lvl = h[1].length; out.push("<h" + lvl + ">" + markdownInline(h[2]) + "</h" + lvl + ">"); i++; continue; }
      if (/^\s*([-*+])\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*([-*+])\s+/.test(lines[i])) { items.push(lines[i].replace(/^\s*[-*+]\s+/, "")); i++; }
        out.push("<ul>" + items.map((item) => "<li>" + markdownInline(item) + "</li>").join("") + "</ul>");
        continue;
      }
      if (/^\s*\d+\.\s+/.test(line)) {
        const items = [];
        while (i < lines.length && /^\s*\d+\.\s+/.test(lines[i])) { items.push(lines[i].replace(/^\s*\d+\.\s+/, "")); i++; }
        out.push("<ol>" + items.map((item) => "<li>" + markdownInline(item) + "</li>").join("") + "</ol>");
        continue;
      }
      if (/^>\s?/.test(line)) {
        const quote = [];
        while (i < lines.length && /^>\s?/.test(lines[i])) { quote.push(lines[i].replace(/^>\s?/, "")); i++; }
        out.push("<blockquote>" + markdownInline(quote.join(" ")) + "</blockquote>");
        continue;
      }
      if (/^\s*\|/.test(line) && i + 1 < lines.length && /^\s*\|?\s*[-:| ]+\s*\|?\s*$/.test(lines[i + 1])) {
        const table = [];
        while (i < lines.length && /^\s*\|/.test(lines[i])) { table.push(lines[i]); i++; }
        out.push(markdownTableToHtml(table));
        continue;
      }
      if (/^\s*(-{3,}|\*{3,})\s*$/.test(line)) { out.push("<hr>"); i++; continue; }
      const para = [];
      while (i < lines.length && lines[i].trim() && !/^(#{1,4}\s|[-*+]\s|\d+\.\s|>\s?|\s*\|)/.test(lines[i]) && !/^@@CODE/.test(lines[i].trim())) {
        para.push(lines[i]); i++;
      }
      if (para.length) out.push("<p>" + markdownInline(para.join(" ")) + "</p>");
      else { i++; }
    }
    return out.join("\n");
  }

  // ---------------------------------------------------------------------------
  // API
  // ---------------------------------------------------------------------------
  async function apiJSON(url, opts) {
    const response = await fetch(url, opts || {});
    let data = null;
    try { data = await response.json(); } catch (e) { data = null; }
    if (!response.ok || (data && data.ok === false)) {
      const error = new Error((data && (data.error || data.message)) || ("Request failed (HTTP " + response.status + ")"));
      error.kind = data && data.kind;
      error.status = response.status;
      error.data = data;
      throw error;
    }
    if (!data) throw new Error("The server returned an empty response.");
    return data;
  }
  function postJSON(url, body) {
    return apiJSON(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body || {}),
    });
  }
  async function fetchFolder() {
    try {
      const res = await fetch("/api/memory");
      const data = await res.json();
      return data && data.ok ? (data.folder || "") : "";
    } catch (e) { return ""; }
  }

  // ---------------------------------------------------------------------------
  // Runtime state
  // ---------------------------------------------------------------------------
  const BUILTIN_TEMPLATES = [
    {
      id: "tpl_exec_review", name: "Executive performance review", builtin: true,
      description: "A board-ready review of performance, drivers, risks and next moves.",
      sections: [
        { title: "Executive summary", prompt: "Summarize the headline result, the two strongest pieces of evidence, and the most important implication for leadership." },
        { title: "Performance overview", prompt: "Describe overall performance with the most important totals, growth/decline and comparisons available in the data." },
        { title: "Drivers and segments", prompt: "Identify which dimensions (region, product, channel, segment or time) drive the result. Compare the strongest and weakest performers." },
        { title: "Risks and anomalies", prompt: "Surface data-quality limits, unusual values, concentration risks and anything that could change the interpretation." },
        { title: "Recommendations", prompt: "Give three to five specific, prioritized actions grounded in the evidence, with the expected impact and how to measure it." },
      ],
    },
    {
      id: "tpl_sales", name: "Sales performance review", builtin: true,
      description: "Pipeline and revenue diagnostics for a commercial review.",
      sections: [
        { title: "Revenue snapshot", prompt: "Quantify total revenue, units, average price and the trend over the available periods." },
        { title: "Winners and laggards", prompt: "Rank regions, products, channels and segments by revenue and contribution. Call out concentration and outliers." },
        { title: "Conversion and mix", prompt: "Analyze status, mix shift and unit economics. Explain which mix changes helped or hurt revenue." },
        { title: "Actions for next period", prompt: "Recommend focused commercial actions with owners implied by the available dimensions and a measurement plan." },
      ],
    },
    {
      id: "tpl_quality", name: "Data quality assessment", builtin: true,
      description: "A practical audit of completeness, consistency and trust in a dataset.",
      sections: [
        { title: "Dataset profile", prompt: "Describe the dataset grain, row count, key dimensions and measures." },
        { title: "Completeness and validity", prompt: "Assess nulls, empty values, duplicate identifiers, impossible values and inconsistent categories." },
        { title: "Distribution and outliers", prompt: "Describe notable distributions, outliers and skew that could distort analysis." },
        { title: "Remediation plan", prompt: "Prioritize concrete data remediation and validation steps." },
      ],
    },
  ];

  const runtime = {
    loaded: false,
    loading: false,
    loadPromise: null,
    saving: false,
    saveQueued: false,
    saveTimer: null,
    dirty: false,
    rev: 0,
    restoring: false,
    folder: "",
    scope: "app",
    lastSavedAt: null,
    schemas: new Map(),
    results: new Map(),
    pivotCache: new Map(),
    credentials: new Map(),
    files: [],
    filesScanned: false,
    expandedTables: new Set(),
    expandedSources: new Set(),
    activeSourceId: null,
    activeTab: "sql",
    sql: { queryId: null, dirty: false, error: "", resultPane: "grid", visualConfig: null, gridSearch: "", sortCol: -1, sortDir: 0, autocomplete: { open: false, index: 0, items: [] } },
    ai: { messages: [], busy: false, task: "", context: "" },
    activePivotId: null,
    activeChartId: null,
    activeDashboardId: null,
    activeAnalysisId: null,
    activeAutomationId: null,
    dashboardEditMode: false,
    pivotUi: { filterModalOpen: false },
    modals: [],
    menuEl: null,
    insertAI: false,
    lastAIUsage: null,
    dashboardLoadFailures: new Set(),
    runningAutomations: new Set(),
    analysisPreview: false,
    demoMode: false,
    demoLoading: false,
    demoMeta: null,
    data: {
      loaded: false,
      loading: false,
      loadedAt: 0,
      loadToken: 0,
      error: "",
      catalog: null,
      mode: "browse",
      navSearch: "",
      selected: null,
      collapsed: new Set(),
      subtab: "data",
      grid: {
        key: "", loadedKey: "", loading: false, error: "", columns: [], columnTypes: [], rows: [],
        page: 0, pageSize: 100, sortCol: "", sortDir: 0, filter: "", filters: [], match: "all",
        filteredTotal: null, filterSignature: "", elapsed: null, token: 0, filterTimer: null,
      },
      rel: {
        showInferred: true, showAllColumns: false, zoom: 1, panX: 0, panY: 0,
        fitPending: true, selected: null, hover: null, layout: null, inspectorOpen: false,
        orientation: "oneToMany",
      },
    },
  };

  const state = {
    version: 1,
    sources: [],
    queries: [],
    pivots: [],
    charts: [],
    dashboards: [],
    analyses: [],
    analysesTemplates: [],
    automations: [],
    settings: {
      activeTab: "sql",
      aiOpen: true,
      aiModel: "deepseek",
      sidebarWidth: 258,
      numberFormat: "auto",
    },
  };

  // ---------------------------------------------------------------------------
  // Modal + menu primitives
  // ---------------------------------------------------------------------------
  function closeTopModal() {
    const entry = runtime.modals[runtime.modals.length - 1];
    if (!entry) return false;
    entry.close();
    return true;
  }
  function closeAllModals() {
    while (runtime.modals.length) runtime.modals[runtime.modals.length - 1].close();
  }
  function openModal(options) {
    const opts = options || {};
    const previouslyFocused = document.activeElement;
    const overlay = document.createElement("div");
    overlay.className = "studio-modal-overlay";
    overlay.innerHTML = '<div class="studio-modal' + (opts.wide ? " wide" : "") + (opts.narrow ? " narrow" : "") + '" role="dialog" aria-modal="true">' +
      '<div class="studio-modal-head"><div class="title-wrap"><h3>' + esc(opts.title || "") + '</h3>' +
      (opts.subtitle ? "<p>" + esc(opts.subtitle) + "</p>" : "") +
      '</div><button type="button" class="studio-iconbtn" data-close aria-label="Close">' + icon("close") + "</button></div>" +
      '<div class="studio-modal-body"></div><div class="studio-modal-foot"></div></div>';
    document.body.appendChild(overlay);
    const body = overlay.querySelector(".studio-modal-body");
    const foot = overlay.querySelector(".studio-modal-foot");
    function close() {
      overlay.remove();
      const idx = runtime.modals.findIndex((m) => m.overlay === overlay);
      if (idx >= 0) runtime.modals.splice(idx, 1);
      if (!runtime.modals.length && previouslyFocused && previouslyFocused.focus) {
        try { previouslyFocused.focus(); } catch (err) {}
      }
      if (opts.onClose) opts.onClose();
    }
    overlay.querySelector("[data-close]").addEventListener("click", close);
    overlay.addEventListener("mousedown", (e) => { if (e.target === overlay) close(); });
    // Keep keyboard focus inside the dialog while it is open.
    overlay.addEventListener("keydown", (e) => {
      if (e.key !== "Tab") return;
      const focusables = $$('button:not([disabled]),[href],input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex]:not([tabindex="-1"])', overlay)
        .filter((el) => el.offsetParent !== null);
      if (!focusables.length) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
      else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
    });
    const entry = { overlay, body, foot, close };
    runtime.modals.push(entry);
    if (opts.content) {
      if (typeof opts.content === "string") body.innerHTML = opts.content;
      else body.appendChild(opts.content);
    }
    requestAnimationFrame(() => {
      if (!overlay.isConnected) return;
      const target = overlay.querySelector("input:not([type=hidden]),select,textarea")
        || overlay.querySelector(".studio-modal-body button:not([disabled])")
        || overlay.querySelector("[data-close]");
      if (target) { try { target.focus(); } catch (err) {} }
    });
    return entry;
  }
  function setModalFoot(modal, buttons, left) {
    if (!modal || !modal.foot) return;
    modal.foot.innerHTML = "";
    if (left) {
      const wrap = document.createElement("div");
      wrap.className = "left";
      if (typeof left === "string") wrap.innerHTML = left;
      else wrap.appendChild(left);
      modal.foot.appendChild(wrap);
    }
    (buttons || []).forEach((b) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "s-btn" + (b.primary ? " primary" : "") + (b.danger ? " danger" : "") + (b.ghost ? " ghost" : "");
      btn.innerHTML = (b.icon ? icon(b.icon) : "") + "<span>" + esc(b.label) + "</span>";
      if (b.disabled) btn.disabled = true;
      btn.addEventListener("click", () => b.onClick && b.onClick(btn, modal));
      modal.foot.appendChild(btn);
    });
  }
  function confirmStudio(options) {
    return new Promise((resolve) => {
      const modal = openModal({ title: options.title || "Please confirm", narrow: true });
      modal.body.innerHTML = '<div class="modal-note ' + (options.danger ? "warn" : "") + '">' + esc(options.message || "") + "</div>" +
        (options.detail ? '<div class="s-form-hint" style="margin-top:8px">' + esc(options.detail) + "</div>" : "");
      setModalFoot(modal, [
        { label: "Cancel", onClick: () => { modal.close(); resolve(false); } },
        { label: options.confirmLabel || "Confirm", primary: !options.danger, danger: !!options.danger, onClick: () => { modal.close(); resolve(true); } },
      ]);
    });
  }
  function closeMenu() {
    if (runtime.menuEl) { runtime.menuEl.remove(); runtime.menuEl = null; }
  }
  function openMenu(anchor, items, options) {
    closeMenu();
    if (!anchor) return;
    const menu = document.createElement("div");
    menu.className = "studio-menu";
    (items || []).forEach((item) => {
      if (item.sep) {
        const sep = document.createElement("div");
        sep.className = "menu-sep";
        menu.appendChild(sep);
        return;
      }
      if (item.label && !item.onClick) {
        const lab = document.createElement("div");
        lab.className = "menu-label";
        lab.textContent = item.label;
        menu.appendChild(lab);
        return;
      }
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = item.danger ? "danger" : "";
      btn.innerHTML = (item.icon ? icon(item.icon) : "") + "<span>" + esc(item.label || "") + "</span>" +
        (item.hint ? '<span style="margin-left:auto;color:var(--text-2);font-size:9px">' + esc(item.hint) + "</span>" : "");
      btn.addEventListener("click", (e) => {
        e.stopPropagation();
        closeMenu();
        item.onClick && item.onClick();
      });
      menu.appendChild(btn);
    });
    document.body.appendChild(menu);
    runtime.menuOpenedAt = Date.now();
    const rect = anchor.getBoundingClientRect();
    const width = menu.offsetWidth || 190;
    const height = menu.offsetHeight || 100;
    let left = rect.right - width;
    let top = rect.bottom + 4;
    if (left < 8) left = 8;
    if (top + height > window.innerHeight - 8) top = Math.max(8, rect.top - height - 4);
    menu.style.left = left + "px";
    menu.style.top = top + "px";
    runtime.menuEl = menu;
  }

  // ---------------------------------------------------------------------------
  // State persistence
  // ---------------------------------------------------------------------------
  const ARRAY_KEYS = ["sources", "queries", "pivots", "charts", "dashboards", "analyses", "analysesTemplates", "automations"];
  function normalizeLoadedState(raw) {
    const src = raw && typeof raw === "object" ? raw : {};
    ARRAY_KEYS.forEach((key) => {
      state[key] = Array.isArray(src[key]) ? src[key] : [];
    });
    state.settings = Object.assign({}, state.settings, src.settings || {});
    // Remove accidental secrets from anything the browser previously persisted.
    state.sources.forEach((s) => { delete s.password; delete s.pwd; });
    state.queries.forEach((q) => {
      if (!Array.isArray(q.history)) q.history = [];
      if (/^\*\s*[·.]\s*/.test(String(q.name || ""))) q.name = "Preview " + String(q.name).replace(/^\*\s*[·.]\s*/, "");
    });
    state.pivots.forEach((p) => {
      p.rows = Array.isArray(p.rows) ? p.rows : [];
      p.columns = Array.isArray(p.columns) ? p.columns : [];
      p.values = Array.isArray(p.values) ? p.values : [];
      p.filters = Array.isArray(p.filters) ? p.filters : [];
      if (!p.numberFormat) p.numberFormat = "auto";
    });
    state.charts.forEach((c) => {
      if (!c.type) c.type = "bar";
      if (!c.agg) c.agg = "sum";
    });
    state.dashboards.forEach((d) => {
      if (!Array.isArray(d.widgets)) d.widgets = [];
      normalizeDashboardModel(d);
    });
    state.analyses.forEach((a) => {
      if (!Array.isArray(a.sections)) a.sections = [];
      if (!Array.isArray(a.attachments)) a.attachments = [];
    });
    state.automations.forEach((a) => {
      if (!Array.isArray(a.steps)) a.steps = [];
      if (!Array.isArray(a.logs)) a.logs = [];
      if (!a.trigger) a.trigger = { type: "manual" };
    });
  }
  function activeTabValid(tab) {
    return ["sql", "data", "pivot", "chart", "dashboard", "analysis", "automation"].includes(tab);
  }
  function hydrateWorkspaceData(data, options) {
    const quiet = !!(options && options.quiet);
    normalizeLoadedState(data.state || {});
    invalidateDataCatalog();
    runtime.scope = data.scope || (runtime.folder ? "workspace" : "app");
    runtime.lastSavedAt = data.savedAt || null;
    runtime.loaded = true;
    runtime.activeTab = activeTabValid(state.settings.activeTab) ? state.settings.activeTab : "sql";
    runtime.activeSourceId = state.settings.activeSourceId && deepFind(state.sources, state.settings.activeSourceId)
      ? state.settings.activeSourceId
      : (state.sources[0] ? state.sources[0].id : null);
    runtime.activePivotId = state.settings.activePivotId && deepFind(state.pivots, state.settings.activePivotId)
      ? state.settings.activePivotId : (state.pivots[0] ? state.pivots[0].id : null);
    runtime.activeChartId = state.settings.activeChartId && deepFind(state.charts, state.settings.activeChartId)
      ? state.settings.activeChartId : (state.charts[0] ? state.charts[0].id : null);
    runtime.activeDashboardId = state.settings.activeDashboardId && deepFind(state.dashboards, state.settings.activeDashboardId)
      ? state.settings.activeDashboardId : (state.dashboards[0] ? state.dashboards[0].id : null);
    runtime.activeAnalysisId = state.settings.activeAnalysisId && deepFind(state.analyses, state.settings.activeAnalysisId)
      ? state.settings.activeAnalysisId : (state.analyses[0] ? state.analyses[0].id : null);
    runtime.activeAutomationId = state.settings.activeAutomationId && deepFind(state.automations, state.settings.activeAutomationId)
      ? state.settings.activeAutomationId : (state.automations[0] ? state.automations[0].id : null);
    runtime.activeQueryId = state.settings.activeQueryId || null;
    const savedQuery = queryById(runtime.activeQueryId);
    if (!savedQuery || (runtime.activeSourceId && savedQuery.sourceId !== runtime.activeSourceId)) {
      const fallbackQuery = latestQueryForSource(runtime.activeSourceId);
      runtime.activeQueryId = fallbackQuery ? fallbackQuery.id : null;
    }
    runtime.credentials.clear();
    state.sources.forEach((s) => {
      if (s.kind === "file" || s.kind === "sqlite") s.status = "connected";
      else s.status = s.status === "connected" ? "idle" : (s.status || "idle");
    });
    initializeAutomationSchedules();
    if (!quiet) {
      updateWorkspaceChrome();
      renderAll();
    }
    return data;
  }
  async function loadWorkspaceState(force, options) {
    const opts = options || {};
    if (runtime.loadPromise) return runtime.loadPromise;
    // Mark loading before the folder lookup so a demo launched at app start waits for the
    // quiet boot load instead of racing it.
    runtime.loading = true;
    const task = (async () => {
      try {
        const folder = await fetchFolder();
        if (!force && runtime.loaded && folder === runtime.folder) return true;
        runtime.folder = folder;
        setStudioStatus("Loading workspace…");
        try {
          const data = await apiJSON("/api/studio/state?folder=" + encodeURIComponent(folder));
          hydrateWorkspaceData(data, opts);
          if (!state.sources.length && runtime.folder && isStudioOpen()) scanWorkspaceFiles();
          if (data.warning) toast(data.warning, "error", 6000);
          setSaveStatus("saved");
          return data;
        } catch (err) {
          runtime.loaded = false;
          setSaveStatus("error");
          setStudioStatus("Could not load workspace: " + err.message);
          toast("Could not load Data Studio: " + err.message, "error", 6000);
          return null;
        }
      } finally {
        runtime.loading = false;
      }
    })();
    runtime.loadPromise = task;
    try {
      return await task;
    } finally {
      if (runtime.loadPromise === task) runtime.loadPromise = null;
    }
  }
  // ---------------------------------------------------------------------------
  // Insurance demo (temporary, in-memory)
  // ---------------------------------------------------------------------------
  const DEMO_AI_PROMPT = "Summarize the 2025 insurance sales demo: what drove premium growth, which products carry loss-ratio risk, and what should we focus on next quarter?";
  function setDemoUI(on) {
    const banner = $("studioDemoBanner");
    if (banner) banner.hidden = !on;
    const launch = $("studioDemoBtn");
    if (launch) launch.hidden = !!on;
    const dataDemo = $("dataDemoBtn");
    if (dataDemo) dataDemo.hidden = !!on;
    document.body.classList.toggle("studio-demo-mode", !!on);
  }
  async function loadDemo(options) {
    const opts = options || {};
    if (runtime.demoLoading) return false;
    runtime.demoLoading = true;
    const restoringTab = runtime.demoMode ? runtime.activeTab : null;
    try {
      // Let the regular workspace load finish first; otherwise it could land
      // after the demo and overwrite it.
      for (let i = 0; i < 50 && (runtime.loading || (isStudioOpen() && !runtime.loaded)); i++) {
        await new Promise((resolve) => setTimeout(resolve, 100));
      }
      if (!runtime.demoMode && runtime.loaded && runtime.dirty) {
        await saveStudioState(true).catch(() => {});
      }
      const folder = runtime.folder || await fetchFolder();
      const lang = window.StudioI18N ? window.StudioI18N.lang() : "zh";
      setStudioStatus("Loading the insurance demo…");
      const data = await postJSON("/api/studio/demo", { folder: folder || "", lang: lang });
      if (!data || !data.state) throw new Error("Demo data is unavailable");
      clearTimeout(runtime.saveTimer);
      runtime.demoMode = true;
      runtime.demoMeta = { lang: data.lang || lang, root: data.root || "", rowCount: data.rowCount || 0 };
      runtime.dirty = false;
      hydrateWorkspaceData({ state: data.state, scope: "demo", savedAt: null });
      if (restoringTab && activeTabValid(restoringTab)) runtime.activeTab = restoringTab;
      setDemoUI(true);
      setSaveStatus("demo");
      activateTab(runtime.activeTab || "sql", { skipRender: false });
      if (runtime.activeTab === "sql" && activeQuery()) {
        setTimeout(() => { if (runtime.demoMode) runSQL().catch(() => {}); }, 150);
      }
      if (!opts.quiet) toast(opts.silent ? "Insurance demo reloaded" : "Insurance demo loaded", "ok", 2200);
      return true;
    } catch (err) {
      setStudioStatus("Could not load the demo");
      toast("Could not load the insurance demo: " + err.message, "error", 6000);
      return false;
    } finally {
      runtime.demoLoading = false;
    }
  }
  async function exitDemo(options) {
    if (!runtime.demoMode || runtime.restoring) return;
    const opts = options || {};
    // Keep demoMode on while the real workspace is being restored: closing Data Studio or
    // pressing Ctrl+S during this window must never persist demo data over the real workspace.
    runtime.restoring = true;
    setSaveStatus("loading");
    try {
      const restored = await loadWorkspaceState(true);
      if (!restored || !runtime.loaded) {
        throw new Error("Could not load your saved workspace");
      }
      runtime.demoMode = false;
      runtime.demoMeta = null;
      setDemoUI(false);
      renderAll();
      activateTab(runtime.activeTab || "sql", { skipRender: false });
      if (!opts.silent) toast("Exited the demo — your workspace is back", "ok", 2200);
    } catch (err) {
      setSaveStatus("demo");
      toast("Could not restore your workspace: " + err.message, "error", 5500);
    } finally {
      runtime.restoring = false;
    }
  }
  function askDemoAI() {
    if (!runtime.demoMode) return;
    const body = $("studioMainBody");
    if (body && body.classList.contains("ai-collapsed")) toggleAI();
    const input = $("aiInput");
    if (!input) return;
    input.value = window.StudioI18N ? window.StudioI18N.tr(DEMO_AI_PROMPT) : DEMO_AI_PROMPT;
    input.dispatchEvent(new Event("input"));
    input.focus();
  }
  document.addEventListener("kf:langchange", () => {
    if (runtime.demoMode && isStudioOpen()) loadDemo({ reload: true, silent: true });
  });
  window.KFStudio = {
    open: function () { openStudio(); },
    close: function () { closeStudio(); },
    demo: function (opts) { return loadDemo(opts); },
    exitDemo: function () { return exitDemo(); },
    showTab: function (tab) { activateTab(tab, { skipRender: false }); },
    showDataView: function (view) {
      if (runtime.activeTab !== "data") activateTab("data", { skipRender: false });
      if (view === "relationships" || view === "browse") {
        runtime.data.mode = view;
        if (view === "relationships") runtime.data.rel.fitPending = true;
        renderDataView();
      }
    },
    isDemo: function () { return !!runtime.demoMode; },
    isOpen: function () { return isStudioOpen(); },
  };
  function serializeState() {
    const payload = {
      sources: state.sources.map((s) => {
        const copy = Object.assign({}, s);
        delete copy.password; delete copy.pwd;
        copy.status = copy.status === "connected" ? "connected" : (copy.status || "idle");
        return copy;
      }),
      queries: state.queries,
      pivots: state.pivots,
      charts: state.charts,
      dashboards: state.dashboards,
      analyses: state.analyses,
      analysesTemplates: state.analysesTemplates,
      automations: state.automations,
      settings: Object.assign({}, state.settings, {
        activeTab: runtime.activeTab,
        activeSourceId: runtime.activeSourceId,
        activeQueryId: runtime.activeQueryId,
        activePivotId: runtime.activePivotId,
        activeChartId: runtime.activeChartId,
        activeDashboardId: runtime.activeDashboardId,
        activeAnalysisId: runtime.activeAnalysisId,
        activeAutomationId: runtime.activeAutomationId,
        aiOpen: !$("studioMainBody").classList.contains("ai-collapsed"),
        aiModel: $("aiModelSelect") ? $("aiModelSelect").value : state.settings.aiModel,
      }),
    };
    return payload;
  }
  function markDirty() {
    runtime.rev += 1;
    runtime.dirty = true;
    if (runtime.demoMode) { setSaveStatus("demo"); return; }
    setSaveStatus("dirty");
    scheduleSave();
  }
  function scheduleSave() {
    if (runtime.demoMode) return;
    clearTimeout(runtime.saveTimer);
    runtime.saveTimer = setTimeout(() => { saveStudioState().catch(() => {}); }, 850);
  }
  async function saveStudioState(force) {
    if (runtime.demoMode) { setSaveStatus("demo"); return false; }
    // Never persist an empty/partial state before the workspace has been hydrated (or while a
    // demo is being restored). `force` only skips the debounce, not this safety guard.
    if (!runtime.loaded || runtime.restoring) {
      if (!force) setSaveStatus("idle");
      return false;
    }
    if (runtime.saving) {
      runtime.saveQueued = true;
      return false;
    }
    runtime.saving = true;
    const rev = runtime.rev;
    setSaveStatus("saving");
    try {
      const payload = serializeState();
      const result = await postJSON("/api/studio/state", { folder: runtime.folder, state: payload });
      runtime.lastSavedAt = result.savedAt;
      runtime.dirty = runtime.rev !== rev;
      runtime.scope = result.scope || runtime.scope;
      setSaveStatus(runtime.dirty ? "dirty" : "saved");
      if (runtime.dirty) runtime.saveQueued = true;
      return true;
    } catch (err) {
      setSaveStatus("error");
      setStudioStatus("Autosave failed: " + err.message);
      console.warn("Data Studio save failed", err);
      return false;
    } finally {
      runtime.saving = false;
      if (runtime.saveQueued) {
        runtime.saveQueued = false;
        scheduleSave();
      }
    }
  }
  function saveWithToast(label) {
    return saveStudioState(true).then((ok) => {
      if (ok) toast(label + " saved", "ok", 1600);
      else toast("Could not save " + String(label || "Data Studio").toLowerCase()
        + " — check the save status in the title bar.", "error", 3500);
    }).catch((err) => toast(err.message, "error"));
  }
  function setSaveStatus(kind) {
    const status = $("studioSaveStatus");
    if (!status) return;
    const map = {
      saved: ["All changes saved", "saved"],
      dirty: ["Unsaved changes", "dirty"],
      saving: ["Saving…", "busy"],
      error: ["Autosave failed", "error"],
      demo: ["Demo mode · not saved", "demo"],
      loading: ["Restoring workspace…", "busy"],
    };
    const item = map[kind] || map.saved;
    status.className = "studio-save-status" + (kind === "saving" || kind === "loading" ? " busy" : "") + (kind === "error" ? " error" : "") + (kind === "demo" ? " demo" : "");
    status.innerHTML = '<span class="dot"></span><span>' + item[0] + "</span>";
    const mini = $("studioSaveMini");
    if (mini) mini.className = "studio-save-mini " + (kind === "dirty" || kind === "demo" ? "dirty" : kind === "error" ? "error" : "");
  }
  function setStudioStatus(text, right) {
    const left = $("studioStatusLeft");
    if (left) left.textContent = text || "Ready";
    if (right != null) {
      const r = $("studioStatusRight");
      if (r) r.textContent = right;
    }
  }
  function updateTabBadges() {
    const badge = $("pivotTabBadge");
    if (badge) {
      badge.hidden = !state.pivots.length;
      badge.textContent = state.pivots.length > 99 ? "99+" : String(state.pivots.length);
    }
  }
  function updateWorkspaceChrome() {
    updateTabBadges();
    const folderText = $("studioFolderText");
    if (folderText) {
      folderText.textContent = runtime.folder || "App storage";
      folderText.title = runtime.folder || "No working folder selected";
    }
    const badge = $("railStudioBadge");
    if (badge) {
      const count = state.sources.length;
      badge.hidden = count === 0;
      badge.textContent = count > 99 ? "99+" : String(count);
    }
    const active = activeSource();
    updateTopbar(active);
  }
  function updateTopbar(active) {
    const dot = $("studioTopDot");
    const name = $("studioTopSourceName");
    const dialect = $("studioDialect");
    if (name) name.textContent = active ? active.name : "No source selected";
    if (dot) dot.className = "dot" + (active && active.status === "connected" ? " online" : "");
    if (dialect) dialect.textContent = active ? (active.dialect || kindLabel(active.kind)) : "Add a source to begin";
    const status = $("studioStatusLeft");
    if (status && !active) status.textContent = "Add a data source to begin";
    else if (status && /^Add a data source/.test(status.textContent)) status.textContent = "Ready";
    updateAIContext();
  }

  function activeSource() {
    return deepFind(state.sources, runtime.activeSourceId);
  }
  function activeQuery() {
    return deepFind(state.queries, runtime.activeQueryId);
  }
  function queryById(id) { return deepFind(state.queries, id); }
  function pivotById(id) { return deepFind(state.pivots, id); }
  function chartById(id) { return deepFind(state.charts, id); }
  function dashboardById(id) { return deepFind(state.dashboards, id); }
  function analysisById(id) { return deepFind(state.analyses, id); }
  function automationById(id) { return deepFind(state.automations, id); }
  function sourceForQuery(query) {
    if (!query) return null;
    return deepFind(state.sources, query.sourceId) || null;
  }
  function sourcePayload(source) {
    if (!source) return null;
    const copy = Object.assign({}, source);
    const password = runtime.credentials.get(source.id);
    if (password != null) copy.password = password;
    delete copy.tables;
    delete copy.status;
    delete copy.latencyMs;
    delete copy.tableCount;
    delete copy.dialect;
    delete copy.createdAt;
    return copy;
  }
  function kindLabel(kind) {
    return ({
      file: "Data file", sqlite: "SQLite", sqlserver: "SQL Server", oracle: "Oracle",
      access: "Access", trino: "Trino", postgres: "PostgreSQL", mysql: "MySQL",
    })[kind] || "Data source";
  }
  function sourceIcon(kind) {
    if (kind === "file") return icon("csv");
    if (kind === "sqlite") return icon("sqlite");
    if (kind === "access") return icon("file");
    if (kind === "sqlserver" || kind === "postgres" || kind === "mysql" || kind === "oracle" || kind === "trino") return icon("server");
    return icon("database");
  }
  function sourceDialect(source) {
    const kind = String((source && source.kind) || "sqlite").toLowerCase();
    if (kind === "sqlserver" || kind === "access" || kind === "oracle" || kind === "mysql"
        || kind === "postgres" || kind === "trino") return kind;
    return "sqlite";
  }
  function qualifiedTable(schema, table, source) {
    if (!schema || schema === "main") return quoteIdent(table, source);
    return quoteIdent(schema, source) + "." + quoteIdent(table, source);
  }
  function quoteIdent(name, source) {
    const text = String(name || "");
    const dialect = typeof source === "string" ? source : sourceDialect(source);
    if (dialect === "sqlserver" || dialect === "access") {
      return "[" + text.replace(/]/g, "]]") + "]";
    }
    if (dialect === "mysql") return "`" + text.replace(/`/g, "``") + "`";
    return '"' + text.replace(/"/g, '""') + '"';
  }
  function activeSourceForDialect() {
    return deepFind(state.sources, runtime.activeSourceId) || null;
  }
  function tableDisplay(table) {
    return table.schema && table.schema !== "main" ? table.schema + "." + table.name : table.name;
  }

  // ---------------------------------------------------------------------------
  // Shell markup
  // ---------------------------------------------------------------------------
  function buildShell() {
    const shell = document.createElement("section");
    shell.className = "studio-shell";
    shell.id = "dataStudio";
    shell.hidden = true;
    shell.setAttribute("aria-label", "Data Studio");
    shell.innerHTML = `
      <aside class="studio-sidebar" id="studioSidebar">
        <div class="studio-side-head">
          <div class="studio-brand-mark">${icon("database")}</div>
          <div class="studio-brand-copy"><b>Data Studio</b></div>
          <button type="button" class="studio-iconbtn bordered" id="studioRefreshSidebar" title="Refresh sources">${icon("refresh")}</button>
        </div>
        <div class="studio-side-actions">
          <button type="button" class="studio-add-source" id="studioAddSource">${icon("plus")}<span>Add data source</span></button>
        </div>
        <div class="studio-side-search">${icon("search")}<input class="studio-search-input" id="studioSourceSearch" placeholder="Search sources and objects…" autocomplete="off" spellcheck="false"></div>
        <div class="studio-side-scroll">
          <div class="studio-side-section">
            <div class="studio-side-label"><span>Connections</span><span class="spacer"></span><span class="count" id="studioSourceCount">0</span></div>
            <div class="studio-source-list" id="studioSourceList"></div>
          </div>
          <div class="studio-side-section" id="studioSchemaSection">
            <div class="studio-side-label"><span>Object explorer</span><span class="spacer"></span><span class="count" id="studioObjectCount">0</span><button type="button" id="studioSchemaRefresh" title="Refresh schema">${icon("refresh")}</button></div>
            <div class="studio-tree" id="studioSchemaTree"></div>
          </div>
          <div class="studio-side-section" id="studioWorkspaceFilesSection">
            <div class="studio-side-label"><span>Workspace data files</span><span class="spacer"></span><button type="button" id="studioScanFiles" title="Scan workspace">${icon("search")}</button></div>
            <div class="studio-file-list" id="studioWorkspaceFiles"></div>
          </div>
        </div>
        <div class="studio-side-foot">
          <span class="folder-name">${icon("folder")}<span id="studioFolderText">App storage</span></span>
          <span class="studio-save-mini" id="studioSaveMini" title="Saved"></span>
        </div>
      </aside>
      <div class="studio-resizer" id="studioSideResizer" title="Resize sidebar"></div>
      <section class="studio-workspace">
        <header class="studio-topbar">
          <div class="studio-top-left">
            <div class="studio-top-breadcrumb">
              <span class="root">Workspace</span><span class="sep">/</span>
              <span class="studio-top-source"><span class="dot" id="studioTopDot"></span><span class="name" id="studioTopSourceName">No source selected</span></span>
              <span class="studio-dialect" id="studioDialect">Add a source to begin</span>
            </div>
          </div>
          <div class="studio-top-actions">
            <button type="button" class="studio-demo-launch" id="studioDemoBtn" title="Load the insurance demo">${icon("sparkle")}<span>Demo</span></button>
            <span class="studio-save-status" id="studioSaveStatus"><span class="dot"></span><span>All changes saved</span></span>
            <button type="button" class="studio-iconbtn" id="studioRefreshAll" title="Refresh active workspace">${icon("refresh")}</button>
            <button type="button" class="studio-iconbtn" id="studioAIHeaderBtn" title="Toggle Data Agent">${icon("sparkle")}</button>
          </div>
        </header>
        <div class="studio-demo-banner" id="studioDemoBanner" hidden>
          <span class="studio-demo-tag">DEMO</span>
          <span class="studio-demo-copy" id="studioDemoCopy">Insurance demo — explore freely. Changes stay in this demo and are not saved to your workspace.</span>
          <span class="grow"></span>
          <button type="button" class="s-btn small" id="studioDemoAsk">Ask AI</button>
          <button type="button" class="s-btn small primary" id="studioDemoExit">Exit demo</button>
        </div>
        <nav class="studio-tabs" id="studioTabs" role="tablist">
          <button type="button" class="studio-tab" data-tab="sql" role="tab">${icon("sql")}<span>SQL Editor</span></button>
          <button type="button" class="studio-tab" data-tab="data" role="tab">${icon("diagram")}<span>Data Manager</span></button>
          <button type="button" class="studio-tab" data-tab="pivot" role="tab">${icon("pivot")}<span>Pivot Table</span><span class="studio-tab-badge" id="pivotTabBadge" hidden>0</span></button>
          <button type="button" class="studio-tab" data-tab="chart" role="tab">${icon("chart")}<span>Pivot Chart</span></button>
          <button type="button" class="studio-tab" data-tab="dashboard" role="tab">${icon("dashboard")}<span>Dashboard</span></button>
          <button type="button" class="studio-tab" data-tab="analysis" role="tab">${icon("analysis")}<span>Analysis</span></button>
          <button type="button" class="studio-tab" data-tab="automation" role="tab">${icon("automation")}<span>Automation</span></button>
          <div class="studio-tabs-right"><span class="studio-tabs-hint"><kbd>⌘/Ctrl</kbd> <kbd>K</kbd> commands</span></div>
        </nav>
        <div class="studio-main-body" id="studioMainBody">
          <div class="studio-views" id="studioViews">
            ${sqlViewMarkup()}
            ${dataViewMarkup()}
            ${pivotViewMarkup()}
            ${chartViewMarkup()}
            ${dashboardViewMarkup()}
            ${analysisViewMarkup()}
            ${automationViewMarkup()}
          </div>
          <div class="studio-resizer studio-ai-resizer" id="studioAiResizer" role="separator" aria-orientation="vertical" aria-label="Resize Data Agent" aria-controls="studioAiPanel" title="Resize Data Agent" tabindex="0"></div>
          ${aiPanelMarkup()}
        </div>
        <button type="button" class="studio-agent-reopen" id="studioAIReopenBtn" title="Expand Data Agent" aria-label="Expand Data Agent">${icon("chevronLeft")}</button>
        <footer class="studio-statusbar">
          <span class="status-item" id="studioStatusLeft">Ready</span>
          <span class="grow"></span>
          <span class="status-item" id="studioStatusRight"></span>
          <button type="button" class="status-item" id="studioShortcutsBtn" title="Keyboard shortcuts">${icon("help")}Shortcuts</button>
        </footer>
      </section>
    `;
    document.body.appendChild(shell);
    // Drag/drop veil for file import.
    const veil = document.createElement("div");
    veil.className = "studio-drop-veil";
    veil.id = "studioDropVeil";
    veil.innerHTML = '<div class="drop-card">' + icon("upload") + "<b>Drop data files here</b><span>CSV, TSV, TXT, JSON, JSONL, XLSX, Parquet, SQLite</span></div>";
    document.body.appendChild(veil);
    return shell;
  }

  function sqlViewMarkup() {
    return `
      <section class="studio-view" data-view="sql" role="tabpanel">
        <div class="studio-toolbar sql-toolbar">
          <button type="button" class="s-btn primary" id="sqlRunBtn" title="Run query (Ctrl+Enter)">${icon("play")}<span>Run</span></button>
          <span class="sep"></span>
          <button type="button" class="s-btn ghost" id="sqlNewBtn" title="New query">${icon("plus")}<span>New</span></button>
          <select class="s-select small" id="sqlQuerySelect" title="Saved queries" style="max-width:205px"></select>
          <input class="name-input" id="sqlQueryName" placeholder="Untitled query" spellcheck="false" aria-label="Query name">
          <button type="button" class="studio-iconbtn" id="sqlSaveBtn" title="Save query">${icon("save")}</button>
          <span class="sep"></span>
          <button type="button" class="s-btn ghost" id="sqlFormatBtn" title="Format SQL">${icon("wand")}<span>Format</span></button>
          <button type="button" class="s-btn ghost" id="sqlAIBtn" title="Generate SQL with AI">${icon("sparkle")}<span>AI Generate</span></button>
          <span class="sep"></span>
          <button type="button" class="s-btn ghost" id="sqlHistoryBtn" title="Query history">${icon("history")}<span>History</span></button>
          <span class="grow"></span>
          <span class="source-pill">${icon("database")}<span id="sqlSourceLabel" data-no-i18n>No source</span></span>
          <button type="button" class="studio-iconbtn" id="sqlMoreBtn" title="More query actions">${icon("more")}</button>
        </div>
        <div class="sql-editor-area">
          <div class="sql-editor-section" id="sqlEditorSection">
            <div class="sql-editor-head">
              <span class="query-dot" id="sqlDirtyDot"></span>
              <span id="sqlEditorTitle">SELECT statement</span>
              <span class="grow"></span>
              <span class="s-kbd">Ctrl</span><span>+</span><span class="s-kbd">Enter</span><span>run</span>
              <span class="s-kbd">Ctrl</span><span>+</span><span class="s-kbd">Space</span><span>fields</span>
            </div>
            <div class="sql-code-wrap">
              <div class="sql-line-numbers" id="sqlLineNumbers">1</div>
              <div class="sql-code-layer">
                <pre class="sql-highlight" id="sqlHighlight" aria-hidden="true"><code></code></pre>
                <textarea class="sql-textarea" id="sqlEditor" spellcheck="false" autocomplete="off" autocapitalize="off" aria-label="SQL query editor" placeholder="Write a read-only SQL query…"></textarea>
                <div class="sql-autocomplete" id="sqlAutocomplete" hidden></div>
              </div>
            </div>
            <div class="sql-editor-foot">
              <span id="sqlCursor">Ln 1, Col 1</span>
              <span>Read-only</span>
              <span class="grow"></span>
              <span id="sqlEditorStatus">Ready</span>
            </div>
          </div>
          <div class="sql-splitter" id="sqlSplitter" title="Drag to resize results"></div>
          <div class="sql-results-section">
            <div class="result-toolbar">
              <div class="result-tabs">
                <button type="button" class="result-tab active" data-result-pane="grid">${icon("table")}<span>Results</span><span class="count" id="resultCountBadge">—</span></button>
                <button type="button" class="result-tab" data-result-pane="chart">${icon("chart")}<span>Visual</span></button>
                <button type="button" class="result-tab" data-result-pane="insights">${icon("sparkle")}<span>AI Insights</span></button>
              </div>
              <span class="grow"></span>
              <div class="result-search" id="resultSearchWrap" hidden>${icon("search")}<input id="resultSearch" placeholder="Filter rows…" autocomplete="off" spellcheck="false"></div>
              <span class="result-meta" id="resultMeta"></span>
              <button type="button" class="s-btn ghost small" id="resultExportBtn" title="Export results">${icon("download")}<span>CSV</span></button>
              <button type="button" class="studio-iconbtn" id="resultRefreshBtn" title="Re-run query">${icon("refresh")}</button>
            </div>
            <div class="result-panes">
              <div class="result-pane active" data-result-content="grid"><div class="sql-grid-wrap" id="sqlGridWrap"></div></div>
              <div class="result-pane" data-result-content="chart">
                <div class="chart-result-wrap">
                  <div class="chart-result-controls">
                    <select class="s-select small" id="resultChartType" aria-label="Chart type"></select>
                    <select class="s-select small" id="resultChartX" aria-label="Chart category"></select>
                    <select class="s-select small" id="resultChartY" aria-label="Chart measure"></select>
                    <select class="s-select small" id="resultChartAgg" aria-label="Aggregation"></select>
                    <select class="s-select small" id="resultChartSeries" aria-label="Split into series" title="Split into series"></select>
                    <select class="s-select small" id="resultChartPalette" aria-label="Colour palette" title="Colour palette"></select>
                    <button type="button" class="s-btn ghost small" id="resultChartLabels" aria-pressed="false" title="Show data labels">${icon("tag")}<span>Labels</span></button>
                    <span class="grow"></span>
                    <button type="button" class="studio-iconbtn" id="resultChartSvg" title="Export chart as SVG">${icon("image")}</button>
                    <button type="button" class="s-btn ghost small" id="resultChartPng" title="Export chart as PNG">${icon("download")}<span>PNG</span></button>
                    <button type="button" class="s-btn ghost small" id="resultChartInsightBtn">${icon("sparkle")}<span>Explain</span></button>
                  </div>
                  <div class="chart-canvas" id="resultChartCanvas"></div>
                </div>
              </div>
              <div class="result-pane" data-result-content="insights"><div class="insight-wrap" id="resultInsights"></div></div>
            </div>
          </div>
        </div>
      </section>`;
  }

  function dataViewMarkup() {
    return `
      <section class="studio-view" data-view="data" role="tabpanel" aria-label="Data Manager">
        <div class="studio-toolbar data-toolbar">
          <div class="s-seg data-mode" id="dataModeSeg" role="tablist" aria-label="Data Manager mode">
            <button type="button" class="active" data-data-mode="browse" role="tab" aria-selected="true">${icon("table")}<span>Browse</span></button>
            <button type="button" data-data-mode="relationships" role="tab" aria-selected="false">${icon("diagram")}<span>Relationships</span></button>
          </div>
          <span class="sep"></span>
          <button type="button" class="s-btn ghost" id="dataRefreshBtn" title="Reload databases and relationships">${icon("refresh")}<span>Refresh</span></button>
          <span class="grow"></span>
          <span class="data-toolbar-summary" id="dataSummary">No databases yet</span>
          <button type="button" class="s-btn ghost" id="dataDemoBtn" title="Load the linked demo databases">${icon("sparkle")}<span>Load demo databases</span></button>
        </div>
        <div class="data-body" id="dataBody">
          <aside class="data-nav" id="dataNav" aria-label="Databases">
            <div class="data-nav-head"><span class="title">Databases</span><span class="count" id="dataDbCount">0</span></div>
            <div class="data-nav-search">${icon("search")}<input id="dataNavSearch" placeholder="Search databases, tables, columns…" autocomplete="off" spellcheck="false" aria-label="Search databases, tables and columns"></div>
            <div class="data-nav-list" id="dataDbList"></div>
            <div class="data-nav-foot"><span id="dataNavFoot">No databases loaded</span><span class="grow"></span><button type="button" id="dataNavRefresh" title="Refresh catalog">${icon("refresh")}</button></div>
          </aside>
          <section class="data-main" id="dataMain">
            <div class="data-browse" id="dataBrowse"></div>
            <div class="data-rel" id="dataRel" hidden>
              <div class="data-rel-head">
                <div class="title"><h2>Database relationship map</h2><span class="sub" id="dataRelSub"></span></div>
                <span class="grow"></span>
                <div class="data-rel-controls">
                  <label class="rel-toggle"><input type="checkbox" id="relShowInferred" checked> Inferred links</label>
                  <label class="rel-toggle"><input type="checkbox" id="relShowAllColumns"> All columns</label>
                  <button type="button" class="s-btn ghost small rel-inspector-btn" id="relInspectorBtn" title="Show table details" aria-pressed="false"><span>Details</span></button>
                  <button type="button" class="s-btn ghost small" id="relFit" title="Fit the map to the screen">${icon("fit")}<span>Fit</span></button>
                  <span class="rel-zoom"><button type="button" id="relZoomOut" aria-label="Zoom out">−</button><span id="relZoomLabel">100%</span><button type="button" id="relZoomIn" aria-label="Zoom in">+</button></span>
                </div>
              </div>
              <div class="data-rel-legend rel-card-legend" id="relCardLegend">
                <span class="rel-legend-label">Cardinality</span>
                <span class="rel-card-items" id="relCardItems"></span>
                <span class="rel-notation-hint">Bar = one · Crow's foot = many</span>
                <span class="grow"></span>
                <span class="rel-dir-label">Direction</span>
                <button type="button" class="rel-dir-btn" id="relSwapDir" title="Swap the reading direction" aria-label="Swap the reading direction"></button>
              </div>
              <div class="data-rel-legend" id="dataRelLegend">
                <span class="rel-legend-item"><i class="rel-legend-line"></i><span>Declared foreign key</span></span>
                <span class="rel-legend-item"><i class="rel-legend-line inferred"></i><span>Inferred from primary keys</span></span>
                <span class="rel-legend-item"><i class="rel-legend-line shared"></i><span>Shared dimension key</span></span>
                <span class="rel-legend-item"><i class="rel-legend-line junction"></i><span>Many-to-many bridge</span></span>
                <span class="grow"></span>
                <span id="dataRelHint">Drag to pan · Ctrl/⌘ + wheel to zoom</span>
              </div>
              <div class="data-rel-work">
                <div class="rel-canvas" id="dataRelCanvas">
                  <div class="rel-stage" id="relStage">
                    <svg class="rel-edges" id="relEdges" aria-hidden="true"></svg>
                    <div id="relNodes"></div>
                  </div>
                  <div class="rel-labels" id="relLabels"></div>
                  <div id="relOverlay"></div>
                </div>
                <aside class="rel-inspector" id="relInspector"></aside>
              </div>
            </div>
          </section>
        </div>
      </section>`;
  }

  function pivotViewMarkup() {
    return `
      <section class="studio-view" data-view="pivot" role="tabpanel">
        <div class="studio-toolbar">
          <button type="button" class="s-btn primary" id="pivotRefreshBtn">${icon("refresh")}<span>Refresh</span></button>
          <span class="sep"></span>
          <select class="s-select small" id="pivotSelect" style="max-width:210px" title="Saved pivots"></select>
          <input class="name-input" id="pivotName" placeholder="Untitled pivot" spellcheck="false" aria-label="Pivot name">
          <button type="button" class="s-btn ghost" id="pivotNewBtn">${icon("plus")}<span>New</span></button>
          <button type="button" class="studio-iconbtn" id="pivotSaveBtn" title="Save pivot">${icon("save")}</button>
          <button type="button" class="studio-iconbtn" id="pivotMoreBtn" title="More pivot actions">${icon("more")}</button>
          <span class="grow"></span>
          <button type="button" class="s-btn ghost" id="pivotAiBtn">${icon("sparkle")}<span>AI Build</span></button>
          <button type="button" class="s-btn ghost" id="pivotExportBtn">${icon("download")}<span>CSV</span></button>
        </div>
        <div class="pivot-layout">
          <aside class="pivot-config">
            <div class="pivot-config-head">
              <div class="label">Dataset</div>
              <div class="pivot-dataset"><select class="s-select" id="pivotDataset"></select><button type="button" class="studio-iconbtn bordered" id="pivotDatasetRefresh" title="Refresh dataset">${icon("refresh")}</button></div>
            </div>
            <div class="pivot-config-scroll">
              <div class="pivot-field-head"><span>Fields</span><span class="count" id="pivotFieldCount">0</span></div>
              <div class="pivot-field-list" id="pivotFieldList"><div class="studio-tree-empty">Run a query to expose fields.</div></div>
              <div class="pivot-field-head"><span>Rows</span><span class="count" id="pivotRowsCount">0</span></div>
              <div class="pivot-zone" data-zone="rows" id="pivotZoneRows"><div class="pivot-zone-empty">Drop category fields here</div></div>
              <div class="pivot-field-head"><span>Columns</span><span class="count" id="pivotColumnsCount">0</span></div>
              <div class="pivot-zone" data-zone="columns" id="pivotZoneColumns"><div class="pivot-zone-empty">Optional: split measures across categories</div></div>
              <div class="pivot-field-head"><span>Values</span><span class="count" id="pivotValuesCount">0</span></div>
              <div class="pivot-zone" data-zone="values" id="pivotZoneValues"><div class="pivot-zone-empty">Drop numeric fields here</div></div>
              <div class="pivot-field-head"><span>Filters</span><span class="count" id="pivotFiltersCount">0</span><button type="button" class="studio-iconbtn" id="pivotAddFilter" title="Add filter" style="width:20px;height:20px">${icon("plus")}</button></div>
              <div class="pivot-zone" data-zone="filters" id="pivotZoneFilters"><div class="pivot-zone-empty">Filter the dataset</div></div>
              <div class="pivot-hint">Drag fields into a zone, or double-click a field to add it. Values can be aggregated differently per field.</div>
            </div>
          </aside>
          <div class="pivot-content">
            <div class="pivot-meta-bar">
              <span class="s-badge accent" id="pivotRowsBadge">0 rows</span>
              <span class="meta" id="pivotMeta">Choose rows and values</span>
              <span class="grow"></span>
              <label class="s-chip" title="Number format"><span>Format</span><select id="pivotNumberFormat" style="border:none;background:transparent;color:inherit;font-size:10px;outline:none"><option value="auto">Auto</option><option value="number">Number</option><option value="compact">Compact</option><option value="percent">Percent</option></select></label>
              <label class="s-chip" title="Heatmap"><input type="checkbox" class="s-checkbox" id="pivotHeatmap"> Heatmap</label>
              <label class="s-chip" title="Show totals"><input type="checkbox" class="s-checkbox" id="pivotTotals"> Totals</label>
            </div>
            <div class="pivot-main" id="pivotMain">
              <div class="s-empty" id="pivotEmpty">
                <div class="s-empty-icon">${icon("pivot")}</div>
                <h3>Shape a pivot table</h3>
                <p>Choose a dataset, then drag fields into Rows and Values. Add Columns to compare categories and Filters to focus the analysis.</p>
                <button type="button" class="s-btn" id="pivotEmptyAI">${icon("sparkle")}<span>Describe it with AI</span></button>
              </div>
              <div class="pivot-table-shell s-hidden" id="pivotTableShell">
                <div class="pivot-grid-wrap" id="pivotGridWrap"></div>
              </div>
            </div>
            <div class="pivot-footer"><span id="pivotFooterMeta">—</span><span class="grow"></span><span>Read-only query data</span></div>
          </div>
        </div>
      </section>`;
  }

  function chartViewMarkup() {
    return `
      <section class="studio-view" data-view="chart" role="tabpanel">
        <div class="studio-toolbar">
          <button type="button" class="s-btn primary" id="chartRefreshBtn">${icon("refresh")}<span>Refresh</span></button>
          <span class="sep"></span>
          <select class="s-select small" id="chartSelect" style="max-width:200px" title="Saved charts"></select>
          <input class="name-input" id="chartName" placeholder="Untitled chart" spellcheck="false" aria-label="Chart name">
          <button type="button" class="s-btn ghost" id="chartNewBtn">${icon("plus")}<span>New</span></button>
          <button type="button" class="studio-iconbtn" id="chartSaveBtn" title="Save chart">${icon("save")}</button>
          <button type="button" class="studio-iconbtn" id="chartMoreBtn" title="More chart actions">${icon("more")}</button>
          <span class="grow"></span>
          <button type="button" class="s-btn ghost" id="chartAiBtn">${icon("sparkle")}<span>AI Build</span></button>
          <button type="button" class="s-btn ghost" id="chartDownloadBtn" title="Export as SVG">${icon("image")}<span>SVG</span></button>
          <button type="button" class="s-btn ghost" id="chartPngBtn" title="Export as PNG">${icon("download")}<span>PNG</span></button>
        </div>
        <div class="chart-layout">
          <aside class="chart-config" id="chartConfig">
            <div class="cfg-section">
              <div class="cfg-title">Data</div>
              <div class="field-row">
                <label class="lbl">Data source</label>
                <select class="s-select" id="chartLinkType"><option value="pivot">Linked pivot table</option><option value="query">Query dataset</option></select>
              </div>
              <div class="field-row" id="chartPivotRow">
                <label class="lbl">Pivot table</label>
                <select class="s-select" id="chartPivotSelect"></select>
              </div>
              <div class="field-row s-hidden" id="chartQueryRow">
                <label class="lbl">Dataset</label>
                <select class="s-select" id="chartQuerySelect"></select>
              </div>
              <div class="field-row" id="chartSeriesRow">
                <label class="lbl">Series</label>
                <select class="s-select" id="chartSeriesSelect"></select>
              </div>
              <div class="field-row s-hidden" id="chartQueryFields">
                <label class="lbl">Category (X)</label>
                <select class="s-select" id="chartXSelect"></select>
                <div style="height:7px"></div>
                <label class="lbl">Measure (Y)</label>
                <div class="two-col"><select class="s-select" id="chartYSelect"></select><select class="s-select" id="chartAggSelect"><option value="sum">Sum</option><option value="avg">Average</option><option value="count">Count</option><option value="min">Min</option><option value="max">Max</option><option value="countDistinct">Distinct</option></select></div>
                <div style="height:7px"></div>
                <label class="lbl">Split into series</label>
                <select class="s-select" id="chartSplitSelect"></select>
              </div>
            </div>
            <div class="cfg-section">
              <div class="cfg-title">Chart type</div>
              <div class="type-grid" id="chartTypeGrid"></div>
              <div class="type-hint" id="chartTypeHint"></div>
            </div>
            <div class="cfg-section">
              <div class="cfg-title">Appearance</div>
              <div class="field-row">
                <label class="lbl">Title</label>
                <input class="s-input" id="chartTitleInput" placeholder="Chart title">
              </div>
              <div class="two-col field-row">
                <div><label class="lbl">Palette</label><select class="s-select" id="chartPaletteSelect"></select></div>
                <div><label class="lbl">Number format</label><select class="s-select" id="chartFormatSelect"></select></div>
              </div>
              <div class="field-row" id="chartSortRow">
                <label class="lbl">Sort categories</label>
                <select class="s-select" id="chartSortSelect"></select>
              </div>
              <div class="switch-row"><span>Show legend</span><input type="checkbox" id="chartShowLegend" checked></div>
              <div class="switch-row"><span>Show data labels</span><input type="checkbox" id="chartShowLabels"></div>
              <div class="switch-row" id="chartStackedRow"><span>Stack series</span><input type="checkbox" id="chartStacked"></div>
              <div class="switch-row" id="chartSmoothRow"><span>Smooth lines</span><input type="checkbox" id="chartSmooth"></div>
              <div class="field-row" id="chartGaugeRow">
                <label class="lbl">Gauge maximum</label>
                <input class="s-input" id="chartGaugeMax" type="number" placeholder="Auto">
              </div>
            </div>
            <div class="cfg-section" id="chartCfSection">
              <div class="cfg-title">Conditional formatting</div>
              <div class="field-row">
                <select class="s-select" id="chartCfMode"></select>
              </div>
              <div class="field-row s-hidden" id="chartCfThresholdRow">
                <label class="lbl">Threshold</label>
                <input class="s-input" id="chartCfThreshold" type="number" placeholder="Average">
                <div class="cf-colors"><label><input type="color" id="chartCfHigh" value="#12a37f"><span>At or above</span></label><label><input type="color" id="chartCfLow" value="#e5484d"><span>Below</span></label></div>
              </div>
              <div class="type-hint" style="margin-bottom:8px">Colour rules apply to single-series charts.</div>
            </div>
            <div class="modal-note" id="chartLinkNote">Charts linked to a pivot follow its rows, values and filters automatically.</div>
            <div class="modal-note">Hover for a crosshair tooltip, drag across a column, line or waterfall chart to zoom, and click a legend entry to hide a series.</div>
          </aside>
          <div class="chart-content">
            <div class="chart-main">
              <div class="chart-stage" id="chartStage"></div>
              <div class="chart-footer"><span id="chartMeta">—</span><span class="grow"></span><span class="chart-link-badge" id="chartLinkBadge">${icon("link")}Pivot linked</span><span id="chartRenderMeta"></span></div>
            </div>
          </div>
        </div>
      </section>`;
  }

  function dashboardViewMarkup() {
    return `
      <section class="studio-view dash-view" data-view="dashboard" role="tabpanel">
        <div class="studio-toolbar dash-toolbar">
          <button type="button" class="s-btn ghost" id="dashNewBtn">${icon("plus")}<span>New</span></button>
          <select class="s-select small" id="dashSelect" style="max-width:205px" title="Saved dashboards"></select>
          <input class="name-input" id="dashName" placeholder="Untitled dashboard" spellcheck="false" aria-label="Dashboard name">
          <button type="button" class="studio-iconbtn" id="dashSaveBtn" title="Save dashboard">${icon("save")}</button>
          <span class="sep"></span>
          <button type="button" class="s-btn ghost" id="dashAddWidgetBtn">${icon("plus")}<span>Add widget</span></button>
          <button type="button" class="s-btn ghost" id="dashAIWidgetBtn">${icon("sparkle")}<span>AI Build</span></button>
          <span class="grow"></span>
          <button type="button" class="studio-iconbtn" id="dashUndoBtn" title="Undo layout change">${icon("undo")}</button>
          <button type="button" class="studio-iconbtn" id="dashRedoBtn" title="Redo layout change">${icon("redo")}</button>
          <button type="button" class="s-btn ghost dash-width-btn" id="dashWidthBtn" title="Preview width">${icon("monitor")}<span id="dashWidthLabel">Auto</span></button>
          <button type="button" class="studio-iconbtn" id="dashSettingsBtn" title="Dashboard settings">${icon("sliders")}</button>
          <button type="button" class="studio-iconbtn" id="dashPresentBtn" title="Present dashboard">${icon("present")}</button>
          <button type="button" class="s-btn ghost" id="dashEditBtn">${icon("edit")}<span>Edit layout</span></button>
          <button type="button" class="s-btn ghost" id="dashExportBtn">${icon("download")}<span>Export</span></button>
        </div>
        <div class="dash-edit-banner" id="dashEditBanner">
          ${icon("grip")}
          <span class="dash-banner-copy">Layout mode — drag a card by its header to move it and pull any edge or corner to resize. Arrow keys nudge, Shift + Arrow resizes, Delete removes, Ctrl + Z undoes.</span>
          <span class="grow"></span>
          <button type="button" class="s-btn small" id="dashTidyBtn" title="Close gaps and pull cards up">${icon("tidy")}<span>Tidy</span></button>
          <button type="button" class="s-btn small" id="dashArrangeBtn" title="Reflow every card into reading order">${icon("rows")}<span>Auto arrange</span></button>
          <button type="button" class="s-btn small" id="dashFitBtn" title="Reset the canvas to full width">${icon("fit")}<span>Fit</span></button>
          <button type="button" class="s-btn small primary" id="dashDoneEdit">Done</button>
        </div>
        <div class="dash-present-head" id="dashPresentHead" hidden>
          <h2 id="dashPresentTitle"></h2>
          <p id="dashPresentDesc"></p>
        </div>
        <div class="dash-content">
          <div class="dash-canvas-wrap" id="dashCanvasWrap">
            <div class="dash-preview-badge" id="dashPreviewBadge" hidden></div>
            <div class="dash-canvas-host" id="dashCanvasHost">
              <div class="dash-canvas" id="dashCanvas" role="region" aria-label="Dashboard canvas"></div>
            </div>
          </div>
        </div>
        <button type="button" class="dash-present-exit" id="dashPresentExit" hidden>${icon("minimize")}<span>Exit presentation</span><kbd>Esc</kbd></button>
      </section>`;
  }

  function analysisViewMarkup() {
    return `
      <section class="studio-view" data-view="analysis" role="tabpanel">
        <div class="studio-toolbar analysis-actions-bar">
          <button type="button" class="s-btn primary" id="analysisNewBtn">${icon("plus")}<span>New analysis</span></button>
          <select class="s-select small" id="analysisSelect" style="max-width:210px" title="Saved analyses"></select>
          <span class="sep"></span>
          <button type="button" class="s-btn ghost" id="analysisTemplateBtn">${icon("layers")}<span>Templates</span></button>
          <button type="button" class="s-btn ghost" id="analysisAttachBtn">${icon("link")}<span>Attach</span></button>
          <button type="button" class="s-btn ghost" id="analysisGenerateBtn">${icon("sparkle")}<span>Generate all</span></button>
          <span class="grow"></span>
          <button type="button" class="s-btn ghost" id="analysisPreviewBtn">${icon("eye")}<span>Preview</span></button>
          <button type="button" class="s-btn ghost" id="analysisExportBtn">${icon("download")}<span>Export</span></button>
          <button type="button" class="studio-iconbtn" id="analysisMoreBtn" title="More analysis actions">${icon("more")}</button>
        </div>
        <div class="analysis-progress" id="analysisProgress"><span id="analysisProgressText">Generating…</span><div class="bar"><i id="analysisProgressFill"></i></div></div>
        <div class="analysis-body">
          <aside class="analysis-outline">
            <div class="analysis-outline-head">Report outline</div>
            <div class="analysis-outline-list" id="analysisOutline"></div>
            <div class="analysis-outline-foot"><button type="button" class="s-btn small ghost" id="analysisAddSectionBtn" style="width:100%">${icon("plus")}<span>Add section</span></button></div>
          </aside>
          <div class="analysis-main">
            <div class="analysis-scroll" id="analysisScroll">
              <div class="s-empty" id="analysisEmpty">
                <div class="s-empty-icon">${icon("analysis")}</div>
                <h3>Turn data into a decision-ready report</h3>
                <p>Start with a goal, a dataset and a template. Data Agent drafts each section; you can redraft any part, attach exhibits and export the result.</p>
                <div class="s-empty-actions"><button type="button" class="s-btn primary" id="analysisEmptyNew">${icon("plus")}<span>Create analysis</span></button><button type="button" class="s-btn" id="analysisEmptyTemplate">${icon("layers")}<span>Use a template</span></button></div>
              </div>
              <div class="analysis-doc s-hidden" id="analysisDoc"></div>
            </div>
          </div>
        </div>
      </section>`;
  }

  function automationViewMarkup() {
    return `
      <section class="studio-view" data-view="automation" role="tabpanel">
        <div class="studio-toolbar">
          <button type="button" class="s-btn primary" id="automationNewBtn">${icon("plus")}<span>New automation</span></button>
          <span class="sep"></span>
          <button type="button" class="s-btn ghost" id="automationAIAllBtn">${icon("sparkle")}<span>Describe an automation</span></button>
          <span class="grow"></span>
          <span class="s-chip" title="Automations run while Kung Fu Whale is open">${icon("clock")}Runs while app is open</span>
          <button type="button" class="studio-iconbtn" id="automationRefreshBtn" title="Check schedules">${icon("refresh")}</button>
        </div>
        <div class="automation-body">
          <aside class="automation-list">
            <div class="automation-list-head"><span class="label">Automations</span><span class="count s-badge" id="automationCount">0</span></div>
            <div class="automation-items" id="automationItems"></div>
          </aside>
          <div class="automation-main">
            <div class="s-empty" id="automationEmpty">
              <div class="s-empty-icon">${icon("automation")}</div>
              <h3>Put recurring analysis on autopilot</h3>
              <p>Describe a recurring task in plain language. Data Agent turns it into a schedule and an ordered runbook you can review before enabling.</p>
              <div class="s-empty-actions"><button type="button" class="s-btn primary" id="automationEmptyNew">${icon("plus")}<span>Create automation</span></button><button type="button" class="s-btn" id="automationEmptyAI">${icon("sparkle")}<span>Describe it for me</span></button></div>
            </div>
            <div class="automation-scroll s-hidden" id="automationScroll">
              <div class="automation-doc" id="automationDoc"></div>
            </div>
          </div>
        </div>
      </section>`;
  }

  function aiPanelMarkup() {
    return `
      <aside class="studio-ai" id="studioAiPanel">
        <div class="studio-ai-head">
          <div class="ai-orb">${icon("sparkle")}</div>
          <div class="ai-head-copy"><b>Data Agent</b><span id="aiContextLabel">SQL editor</span></div>
          <select class="ai-model-select" id="aiModelSelect" title="Data Agent model"><option value="deepseek">Flash</option><option value="deepseek-v4-pro">V4 Pro</option></select>
          <button type="button" class="studio-iconbtn ai-collapse-btn" id="aiCloseBtn" title="Collapse Data Agent" aria-label="Collapse Data Agent">${icon("chevronRight")}</button>
        </div>
        <div class="ai-context-strip">${icon("database")}<span class="ctx" id="aiContextStrip" data-no-i18n>No source selected</span><span class="sep">·</span><span id="aiContextMeta">read-only</span></div>
        <div class="ai-conversation-body">
          <div class="ai-messages" id="aiMessages"></div>
          <aside class="ai-question-dock" id="aiQuestionNav" hidden>
            <button type="button" class="ai-question-bubble" id="aiQuestionBubble" aria-haspopup="dialog" aria-expanded="false" aria-controls="aiQuestionPanel" title="Questions in this conversation — click to open the list"><span id="aiQuestionCount">0</span></button>
            <div class="ai-question-panel" id="aiQuestionPanel" role="dialog" aria-label="Questions" hidden>
              <div class="ai-question-panel-head">
                <div class="ai-question-panel-title"><span>Questions</span><span class="ai-question-count-pill" id="aiQuestionPanelCount">0</span></div>
                <button type="button" class="ai-question-panel-close" id="aiQuestionPanelClose" title="Close" aria-label="Close">${icon("close")}</button>
              </div>
              <div class="ai-question-list" id="aiQuestionList"></div>
              <div class="ai-question-panel-foot">Select a question to jump to it.</div>
            </div>
          </aside>
        </div>
        <div class="ai-compose">
          <div class="ai-compose-box">
            <textarea class="ai-input" id="aiInput" placeholder="Ask about this data, or describe a result…" rows="2"></textarea>
            <div class="ai-compose-row"><span class="hint">⌘/Ctrl + Enter to send</span><button type="button" class="ai-send" id="aiSendBtn" title="Send">${icon("arrowRight")}</button></div>
          </div>
        </div>
      </aside>`;
  }

  // ---------------------------------------------------------------------------
  // Data Manager: database browser + cross-database relationship map
  // ---------------------------------------------------------------------------
  const DATA_REL_PALETTE = 8;
  const DATA_REL_LANE_W = 272;
  const DATA_REL_LANE_GAP = 66;
  const DATA_REL_LANE_LEFT = 44;
  const DATA_REL_LANE_TOP = 22;
  const DATA_REL_HEAD = 56;
  const DATA_REL_CARD_W = 236;
  const DATA_REL_COL_H = 24;
  const DATA_REL_CARD_HEAD = 34;

  function dataDbColor(index) {
    return "var(--studio-chart-" + ((index % DATA_REL_PALETTE) + 1) + ")";
  }
  function dataTableKey(sourceId, table) {
    return sourceId + "|" + ((table && table.schema) || "main") + "." + ((table && table.name) || "");
  }
  function dataCatalog() {
    return runtime.data.catalog;
  }
  function dataDbById(sourceId) {
    const catalog = dataCatalog();
    if (!catalog || !sourceId) return null;
    return (catalog.databases || []).find((db) => db.sourceId === sourceId) || null;
  }
  function dataFindTable(key) {
    const catalog = dataCatalog();
    if (!catalog || !key) return null;
    for (const db of catalog.databases || []) {
      for (const table of db.tables || []) {
        if (dataTableKey(db.sourceId, table) === key) return { db: db, table: table, key: key };
      }
    }
    return null;
  }
  function dataEnsureSelection() {
    const current = dataFindTable(runtime.data.selected);
    if (current) return current;
    const catalog = dataCatalog();
    if (!catalog || !(catalog.databases || []).length) {
      runtime.data.selected = null;
      return null;
    }
    const withTables = (catalog.databases || []).filter((db) => (db.tables || []).length);
    const preferred = withTables.find((db) => db.sourceId === runtime.activeSourceId) || withTables[0];
    runtime.data.selected = preferred ? dataTableKey(preferred.sourceId, preferred.tables[0]) : null;
    return dataFindTable(runtime.data.selected);
  }
  function dataRelationshipsFor(key) {
    const catalog = dataCatalog();
    if (!catalog) return [];
    return (catalog.relationships || []).filter((rel) => rel.from.tableKey === key || rel.to.tableKey === key);
  }
  function dataSourcePayload(source) {
    const payload = sourcePayload(source);
    if (payload && Array.isArray(source.tables) && source.tables.length) payload.cachedTables = source.tables;
    return payload;
  }
  function dataResetGrid(key) {
    const grid = runtime.data.grid;
    clearTimeout(grid.filterTimer);
    grid.filterTimer = null;
    grid.key = key || "";
    grid.loadedKey = "";
    grid.columns = [];
    grid.columnTypes = [];
    grid.rows = [];
    grid.error = "";
    grid.elapsed = null;
    grid.page = 0;
    grid.sortCol = "";
    grid.sortDir = 0;
    grid.filter = "";
    grid.filters = [];
    grid.match = "all";
    grid.filteredTotal = null;
    grid.filterSignature = "";
    grid.loading = false;
    grid.token++;
  }
  function invalidateDataCatalog() {
    const grid = runtime.data.grid;
    runtime.data.loaded = false;
    runtime.data.loading = false;
    runtime.data.loadToken++;
    runtime.data.loadedAt = 0;
    runtime.data.error = "";
    runtime.data.catalog = null;
    runtime.data.selected = null;
    runtime.data.rel.selected = null;
    runtime.data.rel.layout = null;
    runtime.data.rel.zoom = 1;
    runtime.data.rel.panX = 0;
    runtime.data.rel.panY = 0;
    runtime.data.rel.fitPending = true;
    runtime.data.subtab = "data";
    clearTimeout(grid.filterTimer);
    grid.filterTimer = null;
    grid.key = "";
    grid.loadedKey = "";
    grid.columns = [];
    grid.columnTypes = [];
    grid.rows = [];
    grid.error = "";
    grid.loading = false;
    grid.page = 0;
    grid.sortCol = "";
    grid.sortDir = 0;
    grid.filter = "";
    grid.filters = [];
    grid.match = "all";
    grid.filteredTotal = null;
    grid.filterSignature = "";
    grid.elapsed = null;
    grid.token++;
  }
  function refreshDataManagerIfActive() {
    if (isStudioOpen() && runtime.activeTab === "data") loadDataCatalog({ force: true });
  }

  async function loadDataCatalog(options) {
    const opts = options || {};
    if (runtime.data.loading) return;
    if (!opts.force && runtime.data.loaded && Date.now() - runtime.data.loadedAt < 12000) return;
    const token = ++runtime.data.loadToken;
    runtime.data.loading = true;
    runtime.data.error = "";
    if (!state.sources.length) {
      runtime.data.catalog = {
        databases: [], relationships: [],
        summary: { databaseCount: 0, tableCount: 0, relationshipCount: 0, explicitCount: 0, inferredCount: 0, sharedKeyCount: 0, crossDatabaseCount: 0, rowCount: 0 },
      };
      runtime.data.loaded = true;
      runtime.data.loading = false;
      runtime.data.loadedAt = Date.now();
      runtime.data.selected = null;
      renderDataView();
      return;
    }
    renderDataView();
    try {
      const data = await postJSON("/api/studio/catalog", { sources: state.sources.map(dataSourcePayload) });
      if (token !== runtime.data.loadToken) return;
      runtime.data.catalog = data;
      runtime.data.loaded = true;
      runtime.data.loadedAt = Date.now();
      runtime.data.rel.layout = null;
      runtime.data.rel.fitPending = true;
      runtime.data.rel.selected = null;
      const before = runtime.data.selected;
      const selection = dataEnsureSelection();
      if (before !== runtime.data.selected) dataResetGrid(selection ? selection.key : "");
      if (data.warnings && data.warnings.length) {
        toast("Some sources could not be inspected: " + data.warnings[0], "error", 5000);
      }
    } catch (err) {
      if (token !== runtime.data.loadToken) return;
      runtime.data.error = err.message || "Could not inspect the databases";
      runtime.data.catalog = null;
      runtime.data.loaded = false;
    } finally {
      if (token === runtime.data.loadToken) {
        runtime.data.loading = false;
        if (isStudioOpen() && runtime.activeTab === "data") renderDataView();
      }
    }
  }

  function dataUpdateSummary() {
    const el = $("dataSummary");
    if (!el) return;
    const summary = (dataCatalog() && dataCatalog().summary) || null;
    if (runtime.data.loading) {
      el.textContent = "Reading databases…";
      return;
    }
    if (!summary || !summary.databaseCount) {
      el.textContent = "No databases yet";
      return;
    }
    el.textContent = summary.databaseCount + " databases · " + summary.tableCount + " tables · " + summary.relationshipCount + " relationships";
  }
  function renderDataView() {
    if (!isStudioOpen()) return;
    const mode = runtime.data.mode;
    const shell = $("dataStudio");
    if (shell) {
      shell.classList.toggle("data-tab", runtime.activeTab === "data");
      shell.classList.toggle("data-rel-mode", runtime.activeTab === "data" && mode === "relationships");
    }
    $$("#dataModeSeg [data-data-mode]").forEach((btn) => {
      const active = btn.dataset.dataMode === mode;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    const body = $("dataBody");
    if (body) body.classList.toggle("mode-rel", mode === "relationships");
    const browse = $("dataBrowse");
    const rel = $("dataRel");
    if (browse) browse.hidden = mode !== "browse";
    if (rel) rel.hidden = mode !== "relationships";
    renderDataNav();
    if (mode === "relationships") renderRelationshipMap();
    else renderDataBrowse();
    dataUpdateSummary();
  }
  function setDataMode(mode) {
    if (mode !== "browse" && mode !== "relationships") return;
    runtime.data.mode = mode;
    if (mode === "relationships") runtime.data.rel.fitPending = true;
    renderDataView();
    if (mode === "relationships") setTimeout(fitRelationshipMap, 30);
  }

  // --- Database tree --------------------------------------------------------
  function renderDataNav() {
    const list = $("dataDbList");
    if (!list) return;
    const focus = document.activeElement;
    const restoreSearch = focus && focus.id === "dataNavSearch";
    const search = runtime.data.navSearch.toLowerCase().trim();
    const catalog = dataCatalog();
    $("dataDbCount").textContent = catalog ? String((catalog.databases || []).length) : "0";
    if (runtime.data.loading && !catalog) {
      list.innerHTML = '<div class="data-nav-skeleton"><i style="width:86%"></i><i style="width:72%"></i><i style="width:92%"></i><i style="width:64%"></i><i style="width:80%"></i></div>';
      if ($("dataNavFoot")) $("dataNavFoot").textContent = "Reading databases…";
      return;
    }
    if (runtime.data.error && !catalog) {
      list.innerHTML = '<div class="data-nav-empty">Could not read the databases.<br><button type="button" class="s-btn small" data-data-action="retry-catalog" style="margin-top:8px">Retry</button></div>';
      if ($("dataNavFoot")) $("dataNavFoot").textContent = "Catalog unavailable";
      return;
    }
    if (!catalog) {
      list.innerHTML = '<div class="data-nav-empty">Open Data Manager to browse databases.</div>';
      return;
    }
    if (!(catalog.databases || []).length) {
      list.innerHTML = '<div class="data-nav-empty">No databases yet.<br>Add a SQLite file or load the demo workspace.</div>';
      if ($("dataNavFoot")) $("dataNavFoot").textContent = "0 databases";
      return;
    }
    const html = [];
    let visibleDatabases = 0;
    (catalog.databases || []).forEach((db, index) => {
      const tables = (db.tables || []).filter((table) => {
        if (!search) return true;
        if (String(db.name || "").toLowerCase().includes(search)) return true;
        if (String(table.name || "").toLowerCase().includes(search)) return true;
        return (table.columns || []).some((col) => String(col.name || "").toLowerCase().includes(search));
      });
      const dbMatches = search && (String(db.name || "").toLowerCase().includes(search) || String(db.path || "").toLowerCase().includes(search));
      if (search && !dbMatches && !tables.length) return;
      visibleDatabases++;
      const shownTables = dbMatches ? (db.tables || []) : tables;
      const open = search ? true : !runtime.data.collapsed.has(db.sourceId);
      const color = dataDbColor(index);
      html.push('<div class="data-db' + (open ? " open" : "") + '" style="--db-color:' + color + '">');
      html.push('<button type="button" class="data-db-head" data-data-db="' + esc(db.sourceId) + '" title="' + esc(db.path || db.name) + '">');
      html.push('<span class="data-db-dot"></span>');
      html.push('<span class="data-db-name" data-no-i18n>' + esc(db.name) + "</span>");
      html.push('<span class="data-db-meta">' + ((db.tables || []).length || 0) + " " + pluralWord((db.tables || []).length, "table") + "</span>");
      html.push('<span class="data-db-chevron">▸</span>');
      html.push("</button>");
      if (open) {
        if (!shownTables.length) {
          const note = db.status === "error" ? (db.error || "Could not inspect this database.") : db.status === "offline" ? "Connect once in SQL Editor to cache its schema." : "No tables found.";
          html.push('<div class="data-nav-empty" style="padding:3px 7px 7px 20px">' + esc(note) + "</div>");
        } else {
          html.push('<div class="data-db-tables">');
          shownTables.forEach((table) => {
            const key = dataTableKey(db.sourceId, table);
            const active = runtime.data.selected === key;
            const rowLabel = table.rowCount == null ? "—" : fmtNumber(table.rowCount, "compact");
            html.push('<button type="button" class="data-table-row' + (active ? " active" : "") + '" data-data-table="' + esc(key) + '" title="' + esc(table.name + " · " + (table.columns || []).length + " columns") + '">');
            html.push(icon(table.type === "view" ? "eye" : "table"));
            html.push('<span class="name" data-no-i18n>' + esc(table.name) + "</span>");
            html.push('<span class="rows">' + esc(rowLabel) + "</span>");
            html.push("</button>");
          });
          html.push("</div>");
        }
      }
      html.push("</div>");
    });
    if (!visibleDatabases) {
      html.push('<div class="data-nav-empty">No matching tables.</div>');
    }
    list.innerHTML = html.join("");
    if ($("dataNavFoot")) {
      const totalTables = (catalog.summary && catalog.summary.tableCount) || 0;
      $("dataNavFoot").textContent = (catalog.databases || []).length + " " + pluralWord((catalog.databases || []).length, "database") + " · " + totalTables + " " + pluralWord(totalTables, "table");
    }
    if (restoreSearch) {
      const input = $("dataNavSearch");
      if (input) { input.focus(); input.setSelectionRange(input.value.length, input.value.length); }
    }
  }

  // --- Table browser --------------------------------------------------------
  function dataNumType(type) {
    return /int|real|num|dec|float|double|money|percent/i.test(String(type || ""));
  }
  function dataCellHTML(value, numeric) {
    if (value == null) return '<span class="data-null">NULL</span>';
    let raw = value;
    if (typeof raw === "object") {
      try { raw = JSON.stringify(raw); } catch (err) { raw = String(raw); }
    }
    const text = String(raw);
    const display = numeric && isNum(value) ? fmtNumber(value, "auto") : text;
    return '<span class="cell-clip" title="' + esc(text) + '">' + esc(display) + "</span>";
  }
  const DATA_FILTER_OPS = {
    text: [
      { v: "contains", label: "contains", arity: 1 },
      { v: "ncontains", label: "does not contain", arity: 1 },
      { v: "equals", label: "equals", arity: 1 },
      { v: "nequals", label: "not equals", arity: 1 },
      { v: "starts", label: "starts with", arity: 1 },
      { v: "ends", label: "ends with", arity: 1 },
      { v: "empty", label: "is empty", arity: 0 },
      { v: "notempty", label: "is not empty", arity: 0 },
    ],
    number: [
      { v: "equals", label: "equals", arity: 1 },
      { v: "nequals", label: "not equals", arity: 1 },
      { v: "gt", label: "greater than", arity: 1 },
      { v: "gte", label: "greater or equal", arity: 1 },
      { v: "lt", label: "less than", arity: 1 },
      { v: "lte", label: "less or equal", arity: 1 },
      { v: "between", label: "between", arity: 2 },
      { v: "empty", label: "is empty", arity: 0 },
      { v: "notempty", label: "is not empty", arity: 0 },
    ],
    date: [
      { v: "on", label: "on", arity: 1 },
      { v: "before", label: "before", arity: 1 },
      { v: "after", label: "after", arity: 1 },
      { v: "between", label: "between", arity: 2 },
      { v: "empty", label: "is empty", arity: 0 },
      { v: "notempty", label: "is not empty", arity: 0 },
    ],
    boolean: [
      { v: "istrue", label: "is true", arity: 0 },
      { v: "isfalse", label: "is false", arity: 0 },
      { v: "empty", label: "is empty", arity: 0 },
      { v: "notempty", label: "is not empty", arity: 0 },
    ],
  };
  const DATA_FILTER_DEFAULT_OP = { text: "contains", number: "equals", date: "on", boolean: "istrue" };
  const DATA_FILTER_VALUE_LIMIT = 200; // Distinct values fetched for the filter value dropdown.
  function dataFilterTypeOfCol(col) {
    const raw = String((col && col.type) || "").toUpperCase();
    if (/\b(BOOL|BOOLEAN|BIT)\b/.test(raw)) return "boolean";
    if (/\b(INT|INTEGER|BIGINT|SMALLINT|TINYINT|REAL|NUMERIC|DECIMAL|FLOAT|DOUBLE|MONEY|NUMBER)\b/.test(raw)) return "number";
    if (/\b(DATE|DATETIME|TIME|TIMESTAMP|TIMESTAMPTZ)\b/.test(raw)) return "date";
    return "text";
  }
  function dataFilterType(selection, columnName) {
    const col = (selection && selection.table && (selection.table.columns || [])).find((item) => item.name === columnName);
    return dataFilterTypeOfCol(col);
  }
  function dataFilterOps(type) {
    return DATA_FILTER_OPS[type] || DATA_FILTER_OPS.text;
  }
  function dataFilterOpLabel(op) {
    for (const type of Object.keys(DATA_FILTER_OPS)) {
      const found = DATA_FILTER_OPS[type].find((item) => item.v === op);
      if (found) return found.label;
    }
    return op || "";
  }
  function dataFilterOp(type, op) {
    return dataFilterOps(type).find((item) => item.v === op) || dataFilterOps(type)[0];
  }
  function dataCastText(source, ident) {
    const kind = (source && source.kind) || "sqlite";
    if (kind === "mysql") return "CAST(" + ident + " AS CHAR)";
    if (kind === "sqlserver") return "CAST(" + ident + " AS NVARCHAR(MAX))";
    if (kind === "oracle") return "TO_CHAR(" + ident + ")";
    if (kind === "access") return "CStr(" + ident + ")";
    if (kind === "trino") return "CAST(" + ident + " AS VARCHAR)";
    return "CAST(" + ident + " AS TEXT)";
  }
  function dataSqlString(value) {
    return "'" + String(value == null ? "" : value).replace(/'/g, "''") + "'";
  }
  function dataSqlNumber(value) {
    const n = toNum(value);
    return n == null || !Number.isFinite(Number(n)) ? null : String(Number(n));
  }
  function dataLikePattern(value, mode) {
    const escaped = String(value == null ? "" : value)
      .replace(/!/g, "!!").replace(/%/g, "!%").replace(/_/g, "!_").replace(/'/g, "''");
    if (mode === "starts") return "'" + escaped + "%'";
    if (mode === "ends") return "'%" + escaped + "'";
    return "'%" + escaped + "%'";
  }
  function dataBoolSQL(source, value) {
    const kind = (source && source.kind) || "sqlite";
    if (kind === "postgres" || kind === "trino") return value ? "TRUE" : "FALSE";
    if (kind === "access") return value ? "True" : "False";
    return value ? "1" : "0";
  }
  function dataFilterConditionSQL(source, table, filter) {
    if (!filter || !filter.column || !filter.op) return "";
    const col = (table.columns || []).find((item) => item.name === filter.column);
    if (!col) return "";
    const type = dataFilterTypeOfCol(col);
    const ident = quoteIdent(col.name, source);
    const text = dataCastText(source, ident);
    const op = filter.op;
    const value = filter.value == null ? "" : String(filter.value);
    const value2 = filter.value2 == null ? "" : String(filter.value2);
    const number = type === "number";
    const quoted = dataSqlString(value);
    const quoted2 = dataSqlString(value2);
    if (op === "empty") {
      return type === "text" && (!source || source.kind !== "oracle") ? "(" + ident + " IS NULL OR " + text + " = '')" : ident + " IS NULL";
    }
    if (op === "notempty") {
      return type === "text" && (!source || source.kind !== "oracle") ? "(" + ident + " IS NOT NULL AND " + text + " <> '')" : ident + " IS NOT NULL";
    }
    if (op === "contains" || op === "ncontains" || op === "starts" || op === "ends") {
      if (!String(value).trim()) return "";
      return text + (op === "ncontains" ? " NOT LIKE " : " LIKE ") + dataLikePattern(value, op === "starts" ? "starts" : op === "ends" ? "ends" : "contains") + " ESCAPE '!'";
    }
    if (op === "between") {
      if (!String(value).trim() || !String(value2).trim()) return "";
      if (number) {
        const n1 = dataSqlNumber(value), n2 = dataSqlNumber(value2);
        if (n1 == null || n2 == null) return "";
        return ident + " BETWEEN " + n1 + " AND " + n2;
      }
      return ident + " BETWEEN " + quoted + " AND " + quoted2;
    }
    if (op === "istrue" || op === "isfalse") {
      return ident + " = " + dataBoolSQL(source, op === "istrue");
    }
    if (!String(value).trim()) return "";
    if (number) {
      const n = dataSqlNumber(value);
      if (n == null) return "";
      const map = { equals: "=", nequals: "<>", gt: ">", gte: ">=", lt: "<", lte: "<=" };
      return ident + " " + (map[op] || "=") + " " + n;
    }
    if (type === "date") {
      const map = { on: "=", before: "<", after: ">" };
      return ident + " " + (map[op] || "=") + " " + quoted;
    }
    const textMap = { equals: "=", nequals: "<>" };
    if (textMap[op]) return text + " " + textMap[op] + " " + quoted;
    return "";
  }
  function dataQuickFilterSQL(selection, filter) {
    const value = String(filter == null ? "" : filter).trim();
    if (!value) return "";
    const source = deepFind(state.sources, selection.db.sourceId);
    const columns = (selection.table.columns || []).slice(0, 80);
    if (!columns.length) return "";
    const pattern = dataLikePattern(value, "contains");
    return columns.map((col) => dataCastText(source, quoteIdent(col.name, source)) + " LIKE " + pattern + " ESCAPE '!'").join("\n    OR ");
  }
  function dataFilterWhere(selection) {
    if (!selection) return "";
    const grid = runtime.data.grid;
    const source = deepFind(state.sources, selection.db.sourceId);
    const clauses = (grid.filters || [])
      .map((filter) => dataFilterConditionSQL(source, selection.table, filter))
      .filter(Boolean);
    const quick = dataQuickFilterSQL(selection, grid.filter);
    const parts = [];
    if (clauses.length) {
      const separator = grid.match === "any" ? "\n    OR " : "\n    AND ";
      parts.push("(\n    " + clauses.join(separator) + "\n  )");
    }
    if (quick) parts.push("(\n    " + quick + "\n  )");
    return parts.length ? " WHERE " + parts.join("\n  AND ") : "";
  }
  function dataHasFilters() {
    const grid = runtime.data.grid;
    return !!String(grid.filter || "").trim() || !!(grid.filters || []).length;
  }
  function dataFilterSignature() {
    const grid = runtime.data.grid;
    return JSON.stringify({
      q: String(grid.filter || "").trim(),
      match: grid.match,
      filters: (grid.filters || []).map((filter) => [filter.column, filter.op, String(filter.value == null ? "" : filter.value), String(filter.value2 == null ? "" : filter.value2)]),
    });
  }
  function dataEffectiveTotal(selection) {
    if (!selection) return null;
    if (dataHasFilters()) return runtime.data.grid.filteredTotal;
    return selection.table.rowCount;
  }
  function dataPagingSQL(source, limit, offset, hasOrder) {
    const kind = (source && source.kind) || "sqlite";
    if (kind === "access") return "";
    if (kind === "sqlserver") {
      return (hasOrder ? "" : "\nORDER BY (SELECT NULL)") + "\nOFFSET " + offset + " ROWS FETCH NEXT " + limit + " ROWS ONLY";
    }
    if (kind === "oracle") return "\nOFFSET " + offset + " ROWS FETCH NEXT " + limit + " ROWS ONLY";
    return "\nLIMIT " + limit + " OFFSET " + offset;
  }
  function dataBrowseSelectSQL(source, selection, where, limit, offset, hasOrder) {
    const table = qualifiedTable(selection.table.schema, selection.table.name, source);
    const grid = runtime.data.grid;
    const order = grid.sortCol && grid.sortDir
      ? " ORDER BY " + quoteIdent(grid.sortCol, source) + (grid.sortDir > 0 ? " ASC" : " DESC")
      : "";
    if (sourceDialect(source) === "access") {
      // Access has no OFFSET; the first page is the only page that can be fetched reliably.
      return "SELECT TOP " + limit + " * FROM " + table + where + order + ";";
    }
    return "SELECT * FROM " + table + where + order + dataPagingSQL(source, limit, offset, hasOrder) + ";";
  }
  function dataBuildSelectSQL(selection, options) {
    const opts = options || {};
    if (!selection) return "";
    const source = deepFind(state.sources, selection.db.sourceId);
    const grid = runtime.data.grid;
    const columns = selection.table.columns || [];
    let sql = "SELECT ";
    if (opts.explicitColumns && columns.length) {
      sql += "\n  " + columns.map((col) => quoteIdent(col.name, source)).join(",\n  ") + "\n";
    } else {
      sql += "*\n";
    }
    sql += "FROM " + qualifiedTable(selection.table.schema, selection.table.name, source);
    sql += dataFilterWhere(selection).replace(/^ WHERE /, "\nWHERE ");
    if (grid.sortCol && grid.sortDir) {
      sql += "\nORDER BY " + quoteIdent(grid.sortCol, source) + (grid.sortDir > 0 ? " ASC" : " DESC");
    }
    if (opts.includePaging) {
      sql += dataPagingSQL(source, grid.pageSize, grid.page * grid.pageSize, !!(grid.sortCol && grid.sortDir));
    }
    return sql + ";";
  }
  async function loadDataRows() {
    const grid = runtime.data.grid;
    const selection = dataFindTable(grid.key);
    if (!selection) { grid.loading = false; return; }
    const source = deepFind(state.sources, selection.db.sourceId);
    if (!source) {
      grid.loading = false;
      grid.loadedKey = grid.key;
      grid.error = "This database is no longer in the workspace.";
      renderDataBrowse();
      return;
    }
    const token = ++grid.token;
    grid.loading = true;
    grid.error = "";
    if (runtime.data.mode === "browse") renderDataBrowse();
    try {
      const where = dataFilterWhere(selection);
      if (dataHasFilters()) {
        const signature = dataFilterSignature();
        if (grid.filterSignature !== signature) {
          try {
            const countSql = "SELECT COUNT(*) AS n FROM " + qualifiedTable(selection.table.schema, selection.table.name, source) + where + ";";
            const countResult = await postJSON("/api/studio/query", {
              source: sourcePayload(source),
              sql: countSql,
              limit: 1,
            });
            if (token !== grid.token) return;
            grid.filteredTotal = countResult.rows && countResult.rows[0] ? Number(countResult.rows[0][0]) : null;
            grid.filterSignature = signature;
          } catch (countError) {
            if (token !== grid.token) return;
            grid.filteredTotal = null;
            grid.filterSignature = signature;
          }
        }
      } else {
        grid.filteredTotal = null;
        grid.filterSignature = "";
      }
      const sql = dataBrowseSelectSQL(source, selection, where, grid.pageSize, grid.page * grid.pageSize, !!(grid.sortCol && grid.sortDir));
      const result = await postJSON("/api/studio/query", {
        source: sourcePayload(source),
        sql: sql,
        limit: grid.pageSize,
      });
      if (token !== grid.token || grid.key !== dataTableKey(selection.db.sourceId, selection.table)) return;
      grid.columns = result.columns || [];
      grid.columnTypes = result.columnTypes || [];
      grid.rows = result.rows || [];
      grid.elapsed = result.elapsedMs;
      grid.loadedKey = grid.key;
      grid.loading = false;
    } catch (err) {
      if (token !== grid.token) return;
      grid.loadedKey = grid.key;
      grid.loading = false;
      grid.error = err.message || "Could not load this table";
    }
    if (runtime.activeTab === "data" && runtime.data.mode === "browse") renderDataBrowse();
  }
  function dataPageCount(selection) {
    const grid = runtime.data.grid;
    const source = selection && deepFind(state.sources, selection.db.sourceId);
    if (sourceDialect(source) === "access") return 1;
    const total = dataEffectiveTotal(selection);
    if (total == null) {
      return grid.rows.length < grid.pageSize ? grid.page + 1 : grid.page + 2;
    }
    return Math.max(1, Math.ceil(total / grid.pageSize));
  }
  function dataSetPage(page) {
    const selection = dataFindTable(runtime.data.grid.key);
    if (!selection) return;
    const grid = runtime.data.grid;
    const source = deepFind(state.sources, selection.db.sourceId);
    const pages = dataPageCount(selection);
    grid.page = sourceDialect(source) === "access" ? 0 : clamp(page, 0, Math.max(0, pages - 1));
    grid.loading = true;
    renderDataBrowse();
    loadDataRows();
  }
  function dataSortBy(column) {
    const grid = runtime.data.grid;
    if (grid.sortCol !== column) {
      grid.sortCol = column;
      grid.sortDir = 1;
    } else if (grid.sortDir === 1) {
      grid.sortDir = -1;
    } else {
      grid.sortCol = "";
      grid.sortDir = 0;
    }
    grid.page = 0;
    grid.loading = true;
    renderDataBrowse();
    loadDataRows();
  }
  function dataActiveFilterCount() {
    const grid = runtime.data.grid;
    return (grid.filters || []).length + (String(grid.filter || "").trim() ? 1 : 0);
  }
  function dataFilterChipsHTML() {
    const grid = runtime.data.grid;
    const chips = [];
    const quick = String(grid.filter || "").trim();
    if (quick) {
      chips.push('<span class="data-filter-chip quick">' + icon("search") +
        '<span class="chip-label">Any column contains</span><b data-no-i18n title="' + esc(quick) + '">' + esc(quick) + "</b>" +
        '<button type="button" class="chip-x" data-remove-filter="quick" title="Remove filter" aria-label="Remove filter">×</button></span>');
    }
    (grid.filters || []).forEach((filter) => {
      const op = dataFilterOpLabel(filter.op);
      const hasValue = filter.op !== "empty" && filter.op !== "notempty" && filter.op !== "istrue" && filter.op !== "isfalse";
      let valueLabel = "";
      if (hasValue) {
        valueLabel = filter.op === "between" ? (filter.value + " – " + filter.value2) : filter.value;
      }
      chips.push('<span class="data-filter-chip">' +
        '<button type="button" class="chip-main" data-filter-chip="' + esc(filter.column) + '" title="Edit filter">' +
        icon("filter") + '<span class="chip-col" data-no-i18n>' + esc(filter.column) + '</span><span class="chip-op">' + esc(op) + "</span>" +
        (hasValue ? '<b data-no-i18n title="' + esc(valueLabel) + '">' + esc(valueLabel) + "</b>" : "") +
        "</button>" +
        '<button type="button" class="chip-x" data-remove-filter="' + esc(filter.column) + '" title="Remove filter" aria-label="Remove filter">×</button></span>');
    });
    if (!chips.length) return "";
    const match = (grid.filters || []).length > 1
      ? '<span class="data-filter-match"><span class="lbl">Match</span><button type="button" data-match-mode="all" class="' + (grid.match !== "any" ? "active" : "") + '">All</button><button type="button" data-match-mode="any" class="' + (grid.match === "any" ? "active" : "") + '">Any</button></span>'
      : "";
    return '<div class="data-filter-chips">' + chips.join("") + match +
      '<span class="grow"></span><button type="button" class="data-filter-clear" data-data-action="clear-filters">Clear all</button></div>';
  }
  function dataRelLinkHTML(rel, direction) {
    const source = dataFindTable(rel.from.tableKey);
    const target = dataFindTable(rel.to.tableKey);
    if (!source || !target) return "";
    const fromLabel = (direction === "in" || direction === "mm" ? rel.from.databaseName + " · " : "") + rel.from.table + "." + rel.from.column;
    const toLabel = (direction === "out" || direction === "mm" ? rel.to.databaseName + " · " : "") + rel.to.table + "." + rel.to.column;
    const type = dataRelPerspectiveType(rel, direction);
    const pair = dataRelPairForType(type);
    const viaLabel = direction === "mm" && rel.via
      ? '<span class="via" title="Junction table">' + icon("diagram") + '<span data-no-i18n>' + esc(rel.via.table) + "</span></span>"
      : "";
    return '<button type="button" class="data-link" data-data-relation="' + esc(rel.id) + '" title="' + esc(dataRelTypeName(type) + " · " + rel.from.table + "." + rel.from.column + " → " + rel.to.table + "." + rel.to.column) + '">' +
      '<span class="kind ' + esc(rel.kind) + '">' + esc(dataRelKindShort(rel.kind)) + "</span>" +
      '<span class="data-link-pair ' + type + '">' + esc(pair) + "</span>" +
      '<span class="path"><b data-no-i18n>' + esc(fromLabel) + '</b><span class="arrow">→</span><span data-no-i18n>' + esc(toLabel) + "</span></span>" + viaLabel + "</button>";
  }
  function renderDataBrowse() {
    const host = $("dataBrowse");
    if (!host) return;
    const focus = document.activeElement;
    const focusId = focus && host.contains(focus) ? focus.id : "";
    const focusStart = focusId ? focus.selectionStart : null;
    const focusEnd = focusId ? focus.selectionEnd : null;

    if (runtime.data.loading && !dataCatalog()) {
      host.innerHTML = '<div class="data-empty"><div class="icon">' + icon("diagram") + '</div><h3>Reading databases…</h3><p>Inspecting tables, row counts and keys. This stays on your machine.</p><div class="data-grid-skeleton" style="width:min(520px,80%);margin-top:14px"><i></i><i style="width:72%"></i><i style="width:88%"></i><i style="width:64%"></i></div></div>';
      return;
    }
    if (runtime.data.error && !dataCatalog()) {
      host.innerHTML = '<div class="data-empty"><div class="icon" style="color:var(--studio-danger);background:color-mix(in srgb,var(--studio-danger) 8%,transparent);border-color:color-mix(in srgb,var(--studio-danger) 30%,transparent)">' + icon("warning") + '</div><h3>Could not read the databases</h3><p class="data-grid-error">' + esc(runtime.data.error) + '</p><div class="actions"><button type="button" class="s-btn primary" data-data-action="retry-catalog">' + icon("refresh") + '<span>Retry</span></button></div></div>';
      return;
    }
    const catalog = dataCatalog();
    if (!catalog) {
      host.innerHTML = '<div class="data-empty"><div class="icon">' + icon("diagram") + '</div><h3>Data Manager</h3><p>Inspect tables, browse rows and explore relationships across every database in this workspace.</p><div class="actions"><button type="button" class="s-btn primary" data-data-action="retry-catalog">' + icon("refresh") + '<span>Inspect databases</span></button></div></div>';
      return;
    }
    if (!(catalog.databases || []).length) {
      host.innerHTML = '<div class="data-empty"><div class="icon">' + icon("database") + '</div><h3>No databases yet</h3><p>Add a SQLite file or load the linked demo databases. The map can then show tables, keys and cross-database joins.</p><div class="actions"><button type="button" class="s-btn primary" data-data-action="load-demo">' + icon("sparkle") + '<span>Load demo databases</span></button><button type="button" class="s-btn" data-data-action="add-source">' + icon("plus") + '<span>Add data source</span></button></div></div>';
      return;
    }
    const selection = dataEnsureSelection();
    if (!selection) {
      host.innerHTML = '<div class="data-empty"><div class="icon">' + icon("table") + '</div><h3>No tables cached</h3><p>These sources are connected but have no tables yet. Open SQL Editor once to cache a remote schema, or add another database.</p><div class="actions"><button type="button" class="s-btn" data-data-action="add-source">' + icon("plus") + '<span>Add data source</span></button><button type="button" class="s-btn" data-data-action="refresh-catalog">' + icon("refresh") + '<span>Refresh</span></button></div></div>';
      return;
    }
    const grid = runtime.data.grid;
    if (grid.key !== selection.key) dataResetGrid(selection.key);
    if (grid.loadedKey !== selection.key && !grid.loading) loadDataRows();
    const dbIndex = (catalog.databases || []).findIndex((db) => db.sourceId === selection.db.sourceId);
    const dbColor = dataDbColor(Math.max(0, dbIndex));
    const relationships = dataRelationshipsFor(selection.key);
    const outbound = relationships.filter((rel) => rel.kind !== "junction" && rel.from.tableKey === selection.key);
    const inbound = relationships.filter((rel) => rel.kind !== "junction" && rel.to.tableKey === selection.key);
    const manyMany = relationships.filter((rel) => rel.kind === "junction");
    const bridges = dataRelNMForJunction(selection.key);
    const columns = selection.table.columns || [];
    const keyCount = relationships.length;
    const page = grid.page;
    const pageSize = grid.pageSize;
    const total = dataEffectiveTotal(selection);
    const hasFilters = dataHasFilters();
    const filterCount = dataActiveFilterCount();
    const visible = grid.rows;
    const rowStart = total != null && total > 0 ? page * pageSize + 1 : 0;
    const rowEnd = total != null ? Math.min(total, page * pageSize + visible.length) : visible.length;
    const pages = dataPageCount(selection);
    const source = deepFind(state.sources, selection.db.sourceId);

    const chips = [];
    const chipColumns = columns.slice(0, 10);
    chipColumns.forEach((col) => {
      const linked = outbound.some((rel) => rel.from.column === col.name) || inbound.some((rel) => rel.to.column === col.name);
      chips.push('<button type="button" class="data-col-chip' + (col.pk || linked ? " fk" : "") + '" data-data-col="' + esc(col.name) + '" title="' + esc(col.name + " · " + (col.type || "TEXT") + (col.pk ? " · primary key" : "")) + '">' +
        (col.pk ? icon("hash") : linked ? icon("link") : "") +
        '<span data-no-i18n>' + esc(col.name) + '</span><span class="type">' + esc(String(col.type || "").slice(0, 10)) + "</span></button>");
    });
    if (columns.length > chipColumns.length) chips.push('<span class="data-col-chip more">+' + (columns.length - chipColumns.length) + " more</span>");

    let bodyHTML = "";
    if (runtime.data.subtab === "columns") {
      bodyHTML = '<div class="data-columns-wrap"><table class="s-grid"><thead><tr><th>#</th><th>Column</th><th>Type</th><th>Nullable</th><th>Key</th><th>References</th></tr></thead><tbody>' +
        (columns.length ? columns.map((col, index) => {
          const refs = outbound.filter((rel) => rel.from.column === col.name);
          const refHTML = refs.length
            ? refs.slice(0, 3).map((rel) => '<button type="button" class="data-col-ref" data-data-table="' + esc(rel.to.tableKey) + '">' + esc(rel.to.databaseName + " · " + rel.to.table + "." + rel.to.column) + "</button>").join("")
            : '<span class="s-muted">—</span>';
          return '<tr><td class="row-num">' + (index + 1) + '</td><td data-no-i18n><b>' + esc(col.name) + '</b></td><td class="s-mono" style="font-size:9.5px;color:var(--text-2)">' + esc(col.type || "—") + "</td><td>" + (col.nullable === false ? "No" : "Yes") + "</td><td>" +
            (col.pk ? '<span class="s-badge accent">PK</span>' : col.fk ? '<span class="s-badge">FK</span>' : '<span class="s-muted">—</span>') + "</td><td>" + refHTML + "</td></tr>";
        }).join("") : '<tr><td colspan="6"><div class="data-link-empty">No columns returned.</div></td></tr>') +
        "</tbody></table></div>";
    } else if (runtime.data.subtab === "links") {
      const section = (title, items, direction) => '<div class="data-link-section"><div class="data-link-head"><span>' + title + '</span><span class="count">' + items.length + "</span></div>" +
        (items.length ? items.map((rel) => dataRelLinkHTML(rel, direction)).join("") : '<div class="data-link-empty">No ' + title.toLowerCase() + ".</div>") + "</div>";
      bodyHTML = '<div class="data-link-list">' + section("Outgoing relationships", outbound, "out") + section("Incoming relationships", inbound, "in") +
        (manyMany.length ? section("Many-to-many", manyMany, "mm") : "") +
        (bridges.length ? section("Many-to-many bridge", bridges, "mm") : "") +
        (relationships.length ? "" : '<div class="rel-callout">No key relationships were detected for this table. Declared foreign keys appear first; matching primary-key names across databases are shown as inferred links.</div>') + "</div>";
    } else {
      let gridHTML = "";
      if (grid.loading) {
        gridHTML = '<div class="data-grid-skeleton" style="padding:16px 18px"><i style="width:92%"></i><i style="width:78%"></i><i style="width:88%"></i><i style="width:69%"></i><i style="width:84%"></i><i style="width:74%"></i><i style="width:90%"></i><i style="width:61%"></i></div>';
      } else if (grid.error) {
        gridHTML = '<div class="data-grid-empty"><div class="ico">' + icon("warning") + '</div><b>Could not load this table</b><div class="data-grid-error">' + esc(grid.error) + '</div><button type="button" class="s-btn small" data-data-action="reload-table">' + icon("refresh") + '<span>Retry</span></button></div>';
      } else if (!visible.length) {
        gridHTML = '<div class="data-grid-empty"><div class="ico">' + icon("table") + '</div><b>' + (hasFilters ? "No rows match these filters" : "This table is empty") + "</b><div>" + (hasFilters ? "Clear the filters or adjust a condition." : "Rows will appear here once the table has data.") + "</div>" + (hasFilters ? '<button type="button" class="s-btn small" data-data-action="clear-filters">Clear filters</button>' : "") + "</div>";
      } else {
        const numericCols = grid.columns.map((name, index) => dataNumType(grid.columnTypes[index]) || (grid.rows[0] && isNum(grid.rows[0][index])));
        const head = '<tr><th class="row-num">#</th>' + grid.columns.map((name, index) => {
          const sort = grid.sortCol === name && grid.sortDir ? (grid.sortDir > 0 ? " ▲" : " ▼") : "";
          const activeFilter = (grid.filters || []).find((filter) => filter.column === name);
          return '<th data-sort-col="' + esc(name) + '" title="' + esc(name + " · " + (grid.columnTypes[index] || "")) + '"><span class="th-inner"><span class="th-name" data-no-i18n>' + esc(name) + '</span><span class="th-type">' + esc(String(grid.columnTypes[index] || "").slice(0, 10)) + '</span><span class="sort-ind">' + sort + '</span><button type="button" class="data-filter-btn' + (activeFilter ? " active" : "") + '" data-filter-col="' + esc(name) + '" title="Filter this column" aria-label="Filter this column">' + icon("filter") + "</button></span></th>";
        }).join("") + "</tr>";
        const rows = visible.map((row, rowIndex) => '<tr><td class="row-num">' + (page * pageSize + rowIndex + 1) + "</td>" +
          grid.columns.map((name, columnIndex) => '<td class="' + (numericCols[columnIndex] ? "num" : "") + '">' + dataCellHTML(row[columnIndex], numericCols[columnIndex]) + "</td>").join("") + "</tr>").join("");
        gridHTML = '<div class="data-grid-wrap"><table class="s-grid" id="dataTableGrid"><thead>' + head + "</thead><tbody>" + rows + "</tbody></table></div>";
      }
      const tableMeta = grid.loading ? "Loading rows…" : (grid.error ? "Query failed" : (visible.length + " " + pluralWord(visible.length, "row") + " loaded"));
      const filterChips = dataFilterChipsHTML();
      bodyHTML = '<div class="data-grid-toolbar">' +
        '<div class="data-grid-search">' + icon("search") + '<input id="dataGridSearch" value="' + esc(grid.filter) + '" placeholder="Search all columns…" autocomplete="off" spellcheck="false" aria-label="Search all columns"></div>' +
        '<button type="button" class="s-btn ghost small data-filter-toggle' + (filterCount ? " active" : "") + '" data-data-action="add-filter" title="Add a column filter">' + icon("filter") + '<span>Filter</span>' + (filterCount ? '<span class="data-filter-count">' + filterCount + "</span>" : "") + "</button>" +
        '<span class="s-chip accent">' + icon("eye") + '<span>Read-only preview</span></span>' +
        '<span class="grow"></span><span class="meta">' + esc(tableMeta) + "</span>" +
        '<span class="s-chip">' + (total == null ? "Row count unavailable" : (fmtNumber(total, "auto") + " rows" + (hasFilters ? " · filtered" : ""))) + "</span>" +
        '<button type="button" class="s-btn ghost small" data-data-action="sql-preview" title="Convert this filtered view to a query">' + icon("code") + '<span>SQL</span></button>' +
        '<button type="button" class="s-btn ghost small" data-data-action="export-csv" title="Export this table as CSV">' + icon("download") + '<span>CSV</span></button>' +
        "</div>" + filterChips + gridHTML +
        '<div class="data-grid-foot"><span>' + (grid.loading ? "Loading…" : (total != null ? (total === 0 ? ("0 rows" + (hasFilters ? " · filtered" : "")) : (rowStart + "–" + rowEnd + " of " + fmtNumber(total, "auto") + " rows" + (hasFilters ? " · filtered" : ""))) : (visible.length + " " + pluralWord(visible.length, "row") + " · page " + (page + 1)))) + "</span>" +
        (grid.elapsed != null ? '<span class="s-muted">· ' + fmtDuration(grid.elapsed) + "</span>" : "") +
        '<span class="grow"></span><span class="page-size">Rows <select data-page-size>' + [50, 100, 250].map((n) => '<option value="' + n + '"' + (n === pageSize ? " selected" : "") + ">" + n + "</option>").join("") + "</select></span>" +
        '<button type="button" class="data-pagebtn" data-data-action="first-page" title="First page"' + (page <= 0 ? " disabled" : "") + ">«</button>" +
        '<button type="button" class="data-pagebtn" data-data-action="prev-page" title="Previous page"' + (page <= 0 ? " disabled" : "") + ">‹</button>" +
        '<span style="min-width:58px;text-align:center">Page ' + (page + 1) + " of " + pages + "</span>" +
        '<button type="button" class="data-pagebtn" data-data-action="next-page" title="Next page"' + (page + 1 >= pages ? " disabled" : "") + ">›</button>" +
        '<button type="button" class="data-pagebtn" data-data-action="last-page" title="Last page"' + (page + 1 >= pages ? " disabled" : "") + ">»</button></div>";
    }

    host.innerHTML =
      '<div class="data-hero" style="--db-color:' + dbColor + '">' +
        '<div class="data-hero-top"><div class="data-hero-copy">' +
          '<div class="data-hero-kicker"><span class="dot"></span><span data-no-i18n>' + esc(selection.db.name) + '</span><span>·</span><span>' + esc(kindLabel(selection.db.kind)) + "</span></div>" +
          '<h2 class="data-hero-title"><span class="name" data-no-i18n>' + esc(selection.table.name) + '</span><span class="type">' + (selection.table.type === "view" ? "View" : "Table") + "</span></h2>" +
          '<div class="data-hero-sub"><span>' + icon("table") + (selection.table.rowCount == null ? "Row count unavailable" : (fmtNumber(selection.table.rowCount, "auto") + " " + pluralWord(selection.table.rowCount, "row"))) + "</span>" +
            "<span>" + icon("columns") + columns.length + " " + pluralWord(columns.length, "column") + "</span>" +
            "<span>" + icon("link") + keyCount + " " + pluralWord(keyCount, "key link") + "</span>" +
            (selection.table.primaryKey && selection.table.primaryKey.length ? "<span>" + icon("hash") + "PK: <b data-no-i18n>" + esc(selection.table.primaryKey.join(", ")) + "</b></span>" : "") +
            (source && source.path ? '<span class="s-muted" data-no-i18n title="' + esc(source.path) + '">' + esc(baseName(source.path)) + "</span>" : "") +
          "</div>" +
          '<div class="data-column-strip">' + chips.join("") + "</div>" +
        "</div>" +
        '<div class="data-hero-actions">' +
          '<button type="button" class="s-btn ghost small" data-data-action="open-rel" title="Show this table on the relationship map">' + icon("diagram") + '<span>Map</span></button>' +
          '<button type="button" class="s-btn ghost small" data-data-action="reload-table" title="Reload rows">' + icon("refresh") + "</button>" +
          '<button type="button" class="s-btn primary" data-data-action="open-sql" title="Open this table in the SQL editor">' + icon("sql") + '<span>Open in SQL</span></button>' +
        "</div></div>" +
        '<div class="data-subtabs">' +
          '<button type="button" class="data-subtab' + (runtime.data.subtab === "data" ? " active" : "") + '" data-subtab="data">' + icon("table") + "<span>Data</span></button>" +
          '<button type="button" class="data-subtab' + (runtime.data.subtab === "columns" ? " active" : "") + '" data-subtab="columns">' + icon("columns") + '<span>Columns</span><span class="count">' + columns.length + "</span></button>" +
          '<button type="button" class="data-subtab' + (runtime.data.subtab === "links" ? " active" : "") + '" data-subtab="links">' + icon("link") + '<span>Links</span><span class="count">' + relationships.length + "</span></button>" +
          '<span class="grow"></span><span class="meta" data-no-i18n>' + esc(selection.db.name) + " / " + esc(selection.table.name) + "</span>" +
        "</div>" +
      "</div>" + bodyHTML;
    if (focusId) {
      const el = $(focusId);
      if (el) {
        el.focus();
        if (focusStart != null && el.setSelectionRange) {
          try { el.setSelectionRange(focusStart, focusEnd == null ? focusStart : focusEnd); } catch (err) {}
        }
      }
    }
  }

  // --- Relationship map -----------------------------------------------------
  function dataRelKeyColumns(tableKey) {
    const names = new Set();
    const selection = dataFindTable(tableKey);
    if (!selection) return names;
    (selection.table.primaryKey || []).forEach((name) => names.add(name));
    (dataRelationshipsFor(tableKey) || []).forEach((rel) => {
      if (rel.from.tableKey === tableKey) names.add(rel.from.column);
      if (rel.to.tableKey === tableKey) names.add(rel.to.column);
    });
    return names;
  }
  function dataRelShownColumns(table, tableKey) {
    const all = table.columns || [];
    const keys = dataRelKeyColumns(tableKey);
    let shown;
    if (runtime.data.rel.showAllColumns) {
      shown = all.slice(0, 16);
    } else {
      // The map is about keys: show primary/foreign/inferred key columns only.
      // "All columns" expands the cards when more context is needed.
      shown = all.filter((col) => keys.has(col.name)).slice(0, 10);
      if (!shown.length) shown = all.slice(0, 3);
    }
    const order = new Map(all.map((col, index) => [col.name, index]));
    shown = shown.slice().sort((a, b) => (order.get(a.name) || 0) - (order.get(b.name) || 0));
    return { shown: shown, hidden: Math.max(0, all.length - shown.length) };
  }
  function buildRelationshipLayout() {
    const catalog = dataCatalog();
    const lanes = [];
    const nodes = {};
    const databases = catalog ? (catalog.databases || []) : [];
    let x = DATA_REL_LANE_LEFT;
    let maxHeight = 0;
    databases.forEach((db, index) => {
      const tables = db.tables || [];
      const color = dataDbColor(index);
      let y = DATA_REL_LANE_TOP + DATA_REL_HEAD + 10;
      const laneNodes = [];
      tables.forEach((table) => {
        const key = dataTableKey(db.sourceId, table);
        const visible = dataRelShownColumns(table, key);
        const height = DATA_REL_CARD_HEAD + DATA_REL_COL_H * Math.max(1, visible.shown.length) + 9 + (visible.hidden ? 13 : 0);
        const node = {
          key: key, db: db, table: table, cols: visible.shown, hidden: visible.hidden,
          x: x + 18, y: y, w: DATA_REL_CARD_W, h: height, color: color, laneIndex: index,
        };
        laneNodes.push(node);
        nodes[key] = node;
        y += height + 12;
      });
      const height = Math.max(DATA_REL_HEAD + 76, y - 12 - DATA_REL_LANE_TOP + 12);
      lanes.push({ db: db, x: x, y: DATA_REL_LANE_TOP, w: DATA_REL_LANE_W, h: height, color: color, nodes: laneNodes, index: index });
      maxHeight = Math.max(maxHeight, height);
      x += DATA_REL_LANE_W + DATA_REL_LANE_GAP;
    });
    return {
      lanes: lanes,
      nodes: nodes,
      width: Math.max(360, x - DATA_REL_LANE_GAP + DATA_REL_LANE_LEFT),
      height: maxHeight + DATA_REL_LANE_TOP * 2,
    };
  }
  function dataRelVisibleRelationships() {
    const catalog = dataCatalog();
    if (!catalog) return [];
    return (catalog.relationships || []).filter((rel) => runtime.data.rel.showInferred ||
      rel.kind === "foreign_key" || rel.kind === "junction");
  }
  function dataRelColorForKind(kind) {
    if (kind === "inferred") return "inferred";
    if (kind === "shared_key") return "shared_key";
    if (kind === "junction") return "junction";
    return "foreign_key";
  }
  function dataRelKindShort(kind) {
    if (kind === "foreign_key") return "FK";
    if (kind === "shared_key") return "shared";
    if (kind === "junction") return "bridge";
    return "inferred";
  }

  // Relationship cardinality.  The API reports the multiplicity of each end;
  // the map can be read from either side, so the same link is one-to-many in
  // one direction and many-to-one in the other.  Crow's-foot end caps always
  // show both ends of the underlying link.
  const DATA_REL_TYPE_NAMES = {
    "one-to-one": "One-to-one",
    "one-to-many": "One-to-many",
    "many-to-one": "Many-to-one",
    "many-to-many": "Many-to-many",
  };
  function dataRelCardinalityForEnds(fromEnd, toEnd) {
    if (fromEnd === "one" && toEnd === "one") return "one-to-one";
    if (fromEnd === "one") return "one-to-many";
    if (toEnd === "one") return "many-to-one";
    return "many-to-many";
  }
  function dataRelBaseCardinality(rel) {
    const known = rel && rel.cardinality;
    if (known && DATA_REL_TYPE_NAMES[known]) return known;
    if (rel && rel.kind === "shared_key") return "one-to-one";
    if (rel && rel.kind === "junction") return "many-to-many";
    return "many-to-one";
  }
  function dataRelTypeName(type) {
    return DATA_REL_TYPE_NAMES[type] || DATA_REL_TYPE_NAMES["many-to-one"];
  }
  function dataRelInverseType(type) {
    if (type === "one-to-many") return "many-to-one";
    if (type === "many-to-one") return "one-to-many";
    return type;
  }
  function dataRelPairForEnds(fromEnd, toEnd) {
    if (fromEnd === "one" && toEnd === "one") return "1:1";
    if (fromEnd === "many" && toEnd === "many") return "N:M";
    return fromEnd === "one" ? "1→N" : "N→1";
  }
  function dataRelPairForType(type) {
    if (type === "one-to-one") return "1:1";
    if (type === "many-to-many") return "N:M";
    return type === "one-to-many" ? "1→N" : "N→1";
  }
  function dataRelOrientation() {
    return runtime.data.rel.orientation === "manyToOne" ? "manyToOne" : "oneToMany";
  }
  function dataRelDisplay(rel) {
    const base = dataRelBaseCardinality(rel);
    const orientation = dataRelOrientation();
    const flip = (base === "many-to-one" && orientation === "oneToMany") ||
      (base === "one-to-many" && orientation === "manyToOne");
    let fromEnd = rel.fromEnd;
    let toEnd = rel.toEnd;
    if (!fromEnd || !toEnd) {
      if (base === "one-to-one") {
        fromEnd = "one";
        toEnd = "one";
      } else if (base === "many-to-many") {
        fromEnd = "many";
        toEnd = "many";
      } else if (base === "one-to-many") {
        fromEnd = "one";
        toEnd = "many";
      } else {
        fromEnd = "many";
        toEnd = "one";
      }
    }
    if (flip) {
      const end = fromEnd;
      fromEnd = toEnd;
      toEnd = end;
    }
    return {
      base: base,
      type: dataRelCardinalityForEnds(fromEnd, toEnd),
      flip: flip,
      from: flip ? rel.to : rel.from,
      to: flip ? rel.from : rel.to,
      fromEnd: fromEnd,
      toEnd: toEnd,
      pair: dataRelPairForEnds(fromEnd, toEnd),
    };
  }
  function dataRelPerspectiveType(rel, direction) {
    const base = dataRelBaseCardinality(rel);
    if (direction === "in") return dataRelInverseType(base);
    if (direction === "mm") return "many-to-many";
    return base;
  }
  function dataRelJunctionKeys() {
    const keys = new Set();
    (dataCatalog() && (dataCatalog().relationships || []) || []).forEach((rel) => {
      if (rel.kind === "junction" && rel.via && rel.via.tableKey) keys.add(rel.via.tableKey);
    });
    return keys;
  }
  function dataRelNMForJunction(key) {
    return (dataCatalog() && (dataCatalog().relationships || []) || []).filter(
      (rel) => rel.kind === "junction" && rel.via && rel.via.tableKey === key
    );
  }
  function dataRelCapSvg(endKind, x, y, inwardX, inwardY) {
    const round = (value) => Math.round(value * 10) / 10;
    const px = -inwardY;
    const py = inwardX;
    if (endKind !== "many") {
      const cx = x + inwardX * 5;
      const cy = y + inwardY * 5;
      return "M" + round(cx - px * 5) + "," + round(cy - py * 5) +
        "L" + round(cx + px * 5) + "," + round(cy + py * 5);
    }
    const ax = x + inwardX * 11;
    const ay = y + inwardY * 11;
    return "M" + round(ax) + "," + round(ay) + "L" + round(x + px * 6) + "," + round(y + py * 6) +
      "M" + round(ax) + "," + round(ay) + "L" + round(x) + "," + round(y) +
      "M" + round(ax) + "," + round(ay) + "L" + round(x - px * 6) + "," + round(y - py * 6);
  }
  function dataRelLegendSymbol(type) {
    const color = type === "many-to-many" ? "junction" : type === "one-to-one" ? "shared_key" : "foreign_key";
    let fromEnd = "one";
    let toEnd = "many";
    if (type === "one-to-one") toEnd = "one";
    if (type === "many-to-one") {
      fromEnd = "many";
      toEnd = "one";
    }
    if (type === "many-to-many") {
      fromEnd = "many";
      toEnd = "many";
    }
    return '<svg class="rel-card-icon ' + color + '" viewBox="0 0 46 14" aria-hidden="true">' +
      '<path class="rel-card-line" d="M9 7H37"/>' +
      '<path class="rel-card-cap" d="' + dataRelCapSvg(fromEnd, 9, 7, 1, 0) + '"/>' +
      '<path class="rel-card-cap" d="' + dataRelCapSvg(toEnd, 37, 7, -1, 0) + '"/></svg>';
  }
  function dataRelTypeCounts(rels) {
    const counts = { "one-to-one": 0, "one-to-many": 0, "many-to-one": 0, "many-to-many": 0 };
    (rels || []).forEach((rel) => {
      const base = dataRelBaseCardinality(rel);
      if (base === "one-to-one" || base === "many-to-many") counts[base]++;
      else {
        counts["one-to-many"]++;
        counts["many-to-one"]++;
      }
    });
    return counts;
  }
  function renderRelCardLegend(rels) {
    const host = $("relCardItems");
    if (!host) return;
    const counts = dataRelTypeCounts(rels);
    const orientation = dataRelOrientation();
    const item = (type, count, direction) => {
      const active = type === "one-to-one" || type === "many-to-many" ||
        (type === "one-to-many" && orientation === "oneToMany") ||
        (type === "many-to-one" && orientation === "manyToOne");
      return '<button type="button" class="rel-card-item' + (active ? " active" : "") + '"' +
        (direction ? ' data-rel-direction="' + direction + '"' : ' disabled tabindex="-1"') +
        ' title="' + esc(type === "one-to-many" ? "Read links from the one side to the many side" :
          type === "many-to-one" ? "Read links from the many side to the one side" : dataRelTypeName(type)) + '">' +
        dataRelLegendSymbol(type) +
        '<span class="rel-card-name">' + dataRelTypeName(type) + '</span>' +
        '<span class="rel-card-count">' + count + "</span></button>";
    };
    host.innerHTML = item("one-to-one", counts["one-to-one"], "") +
      item("one-to-many", counts["one-to-many"], "oneToMany") +
      item("many-to-one", counts["many-to-one"], "manyToOne") +
      item("many-to-many", counts["many-to-many"], "");
    const swap = $("relSwapDir");
    if (swap) {
      const oneToMany = orientation === "oneToMany";
      swap.innerHTML = icon("swap") + "<span>" + (oneToMany ? "1 → N" : "N → 1") + "</span>";
    }
  }
  function dataRelEndLabel(end) {
    return end === "one" ? "1" : "N";
  }
  function dataRelTypeEvidence(rel, display) {
    const source = dataFindTable(rel.from.tableKey);
    const target = dataFindTable(rel.to.tableKey);
    const column = (selection, name) => {
      if (!selection) return null;
      return (selection.table.columns || []).find((col) => col.name === name) || null;
    };
    const fromCol = column(source, rel.from.column);
    const toCol = column(target, rel.to.column);
    const describe = (selection, col) => {
      if (!col) return "";
      if (col.pk) {
        const primary = (selection && selection.table.primaryKey) || [];
        return primary.length === 1 && primary[0] === col.name ? "primary key" : "composite key";
      }
      if (col.unique) return "unique";
      return "not unique";
    };
    const fromRole = describe(source, fromCol);
    const toRole = describe(target, toCol);
    return display && display.flip
      ? { from: toRole, to: fromRole }
      : { from: fromRole, to: toRole };
  }
  function renderRelationshipMap() {
    const canvas = $("dataRelCanvas");
    const stage = $("relStage");
    const nodesHost = $("relNodes");
    const edges = $("relEdges");
    const overlay = $("relOverlay");
    if (!canvas || !stage || !nodesHost || !edges || !overlay) return;
    const work = document.querySelector(".data-rel-work");
    if (work) work.classList.toggle("inspector-open", !!runtime.data.rel.inspectorOpen);
    const inspectorBtn = $("relInspectorBtn");
    if (inspectorBtn) {
      inspectorBtn.classList.toggle("active", !!runtime.data.rel.inspectorOpen);
      inspectorBtn.setAttribute("aria-pressed", runtime.data.rel.inspectorOpen ? "true" : "false");
    }
    const catalog = dataCatalog();
    $("relShowInferred").checked = !!runtime.data.rel.showInferred;
    $("relShowAllColumns").checked = !!runtime.data.rel.showAllColumns;
    if (!catalog) {
      nodesHost.innerHTML = "";
      edges.innerHTML = "";
      if ($("relLabels")) $("relLabels").innerHTML = "";
      renderRelCardLegend([]);
      overlay.innerHTML = '<div class="rel-empty">' + icon("diagram") + '<b>' + (runtime.data.loading ? "Reading databases…" : "No relationship map yet") + "</b><span>" + (runtime.data.loading ? "Tables and keys will appear here." : "Add a database or load the demo workspace.") + "</span></div>";
      if ($("relInspector")) $("relInspector").innerHTML = "";
      return;
    }
    if (!(catalog.databases || []).length) {
      nodesHost.innerHTML = "";
      edges.innerHTML = "";
      if ($("relLabels")) $("relLabels").innerHTML = "";
      renderRelCardLegend([]);
      overlay.innerHTML = '<div class="rel-empty">' + icon("diagram") + '<b>No databases to map</b><span>Add a SQLite file or load the demo workspace to see tables and cross-database keys.</span><div class="actions" style="margin-top:6px"><button type="button" class="s-btn small primary" data-data-action="load-demo">' + icon("sparkle") + '<span>Load demo databases</span></button></div></div>';
      if ($("relInspector")) $("relInspector").innerHTML = "";
      return;
    }
    const layout = buildRelationshipLayout();
    runtime.data.rel.layout = layout;
    stage.style.width = layout.width + "px";
    stage.style.height = layout.height + "px";
    edges.setAttribute("width", String(layout.width));
    edges.setAttribute("height", String(layout.height));
    edges.setAttribute("viewBox", "0 0 " + layout.width + " " + layout.height);

    const junctionKeys = dataRelJunctionKeys();
    nodesHost.innerHTML = layout.lanes.map((lane) => {
      const db = lane.db;
      const tableWord = (db.tables || []).length + " " + pluralWord((db.tables || []).length, "table");
      let body = "";
      if (!(db.tables || []).length) {
        const note = db.status === "error" ? (db.error || "Could not inspect this database.") : db.status === "offline" ? "Connect once in SQL Editor to cache its schema." : "No tables.";
        body = '<div class="rel-lane-empty">' + esc(note) + "</div>";
      } else {
        body = lane.nodes.map((node) => {
          const rows = node.table.rowCount == null ? "—" : fmtNumber(node.table.rowCount, "compact");
          const junction = junctionKeys.has(node.key);
          const colRows = node.cols.length ? node.cols.map((col) => {
            const linked = dataRelKeyColumns(node.key).has(col.name);
            const keyLabel = col.pk ? "PK" : col.fk ? "FK" : linked ? "KEY" : "";
            return '<div class="rel-col' + (linked ? " linked" : "") + '" data-rel-col="' + esc(col.name) + '">' +
              '<span class="rel-col-key' + (linked && !col.pk ? " linked" : "") + '">' + keyLabel + "</span>" +
              '<span class="rel-col-name" data-no-i18n title="' + esc(col.name) + '">' + esc(col.name) + "</span>" +
              '<span class="rel-col-type">' + esc(String(col.type || "").slice(0, 9)) + "</span></div>";
          }).join("") : '<div class="rel-col"><span class="rel-col-name">No columns</span></div>';
          return '<div class="rel-table' + (junction ? " junction" : "") + '" role="button" tabindex="0" data-rel-table="' + esc(node.key) + '" data-db="' + esc(db.sourceId) + '" style="left:' + (node.x - lane.x) + "px;top:" + (node.y - lane.y) + "px;width:" + node.w + "px;height:" + node.h + "px;--db-color:" + node.color + '" title="' + esc(db.name + " · " + node.table.name + (junction ? " · many-to-many junction" : "")) + '">' +
            '<div class="rel-table-head">' + icon(node.table.type === "view" ? "eye" : "table") + '<b data-no-i18n>' + esc(node.table.name) + '</b>' +
            (junction ? '<span class="rel-junction-mark" title="Many-to-many junction table">N:M</span>' : "") +
            '<span class="rows">' + esc(rows) + "</span></div>" +
            '<div class="rel-table-cols">' + colRows + (node.hidden ? '<div class="rel-more">+' + node.hidden + " more</div>" : "") + "</div></div>";
        }).join("");
      }
      return '<div class="rel-lane" style="left:' + lane.x + "px;top:" + lane.y + "px;width:" + lane.w + "px;height:" + lane.h + "px;--db-color:" + lane.color + '">' +
        '<div class="rel-lane-head"><div class="rel-lane-icon">' + icon(db.kind === "sqlite" ? "sqlite" : db.kind === "file" ? "csv" : "database") + "</div>" +
        '<div class="rel-lane-copy"><b data-no-i18n>' + esc(db.name) + '</b><span>' + esc(db.kindLabel || kindLabel(db.kind)) + " · " + esc(tableWord) + "</span></div>" +
        '<span class="rel-lane-badge">' + (db.tables || []).length + "</span></div>" + body + "</div>";
    }).join("");

    const rels = dataRelVisibleRelationships().filter((rel) => layout.nodes[rel.from.tableKey] && layout.nodes[rel.to.tableKey]);
    const anchor = (node, column, side) => {
      const index = (node.cols || []).findIndex((col) => col.name === column);
      const row = index >= 0 ? index : 0;
      return {
        x: side === "left" ? node.x : node.x + node.w,
        y: node.y + DATA_REL_CARD_HEAD + row * DATA_REL_COL_H + DATA_REL_COL_H / 2 + 4,
      };
    };
    const unit = (x, y) => {
      const length = Math.hypot(x, y) || 1;
      return { x: x / length, y: y / length };
    };
    let svg = "";
    const labelItems = [];
    runtime.data.rel.labelGeo = {};
    rels.forEach((rel) => {
      const display = dataRelDisplay(rel);
      const from = layout.nodes[display.from.tableKey];
      const to = layout.nodes[display.to.tableKey];
      if (!from || !to) return;
      const sameLane = from.laneIndex === to.laneIndex;
      let p1;
      let p2;
      let c1;
      let c2;
      if (sameLane) {
        const lane = layout.lanes[from.laneIndex];
        const side = rel.kind === "junction" ? "right" : "left";
        const bend = side === "right" ? lane.x + lane.w + 26 : lane.x - 28;
        p1 = anchor(from, display.from.column, side);
        p2 = anchor(to, display.to.column, side);
        c1 = { x: bend, y: p1.y };
        c2 = { x: bend, y: p2.y };
      } else {
        const dir = to.x > from.x ? 1 : -1;
        p1 = anchor(from, display.from.column, dir > 0 ? "right" : "left");
        p2 = anchor(to, display.to.column, dir > 0 ? "left" : "right");
        const dx = Math.max(46, Math.abs(p2.x - p1.x) * 0.45);
        c1 = { x: p1.x + dir * dx, y: p1.y };
        c2 = { x: p2.x - dir * dx, y: p2.y };
      }
      const d = "M" + p1.x + "," + p1.y + " C" + c1.x + "," + c1.y + " " + c2.x + "," + c2.y + " " + p2.x + "," + p2.y;
      const startInward = unit(c1.x - p1.x, c1.y - p1.y);
      const endInward = unit(c2.x - p2.x, c2.y - p2.y);
      const midX = (p1.x + 3 * c1.x + 3 * c2.x + p2.x) / 8;
      const midY = (p1.y + 3 * c1.y + 3 * c2.y + p2.y) / 8;
      const tangent = unit(c2.x - c1.x, c2.y - c1.y);
      const kindClass = dataRelColorForKind(rel.kind);
      const capStart = dataRelCapSvg(display.fromEnd, p1.x, p1.y, startInward.x, startInward.y);
      const capEnd = dataRelCapSvg(display.toEnd, p2.x, p2.y, endInward.x, endInward.y);
      const pair = display.pair;
      const label = dataRelTypeName(display.type) + ": " + display.from.databaseName + " · " +
        display.from.table + "." + display.from.column + " (" + (display.fromEnd === "one" ? "one" : "many") + ") → " +
        display.to.databaseName + " · " + display.to.table + "." + display.to.column + " (" +
        (display.toEnd === "one" ? "one" : "many") + ")" +
        (rel.kind === "junction" && rel.via ? " via " + rel.via.table : "");
      runtime.data.rel.labelGeo[rel.id] = { x: midX, y: midY, nx: -tangent.y, ny: tangent.x };
      labelItems.push('<button type="button" class="rel-label ' + kindClass + '" data-rel-edge="' + esc(rel.id) + '" title="' + esc(label) + '">' +
        '<span class="rel-label-pair">' + esc(pair) + "</span></button>");
      svg += '<g class="rel-edge-group ' + kindClass + '" data-rel-edge="' + esc(rel.id) + '">' +
        '<title>' + esc(label) + "</title>" +
        '<path class="rel-edge ' + kindClass + '" d="' + d + '"/>' +
        '<path class="rel-cap ' + kindClass + '" d="' + capStart + '"/>' +
        '<path class="rel-cap ' + kindClass + '" d="' + capEnd + '"/></g>';
    });
    edges.innerHTML = svg;
    const labelsHost = $("relLabels");
    if (labelsHost) labelsHost.innerHTML = labelItems.join("");
    overlay.innerHTML = "";
    const counts = {
      databases: (catalog.databases || []).length,
      tables: (catalog.summary && catalog.summary.tableCount) || 0,
      links: rels.length,
      inferred: rels.filter((rel) => rel.kind === "inferred" || rel.kind === "shared_key").length,
      junction: rels.filter((rel) => rel.kind === "junction").length,
    };
    renderRelCardLegend(rels);
    if ($("dataRelSub")) $("dataRelSub").textContent = counts.databases + " databases · " + counts.tables + " tables · " + counts.links + " relationships";
    applyRelHighlight(null);
    renderRelInspector();
    requestAnimationFrame(() => {
      if (runtime.data.rel.fitPending) fitRelationshipMap();
      else applyRelTransform();
    });
  }
  function setRelOrientation(orientation) {
    runtime.data.rel.orientation = orientation === "manyToOne" ? "manyToOne" : "oneToMany";
    if (runtime.data.mode === "relationships") renderRelationshipMap();
  }
  function relNodeFor(key) {
    return (runtime.data.rel.layout && runtime.data.rel.layout.nodes[key]) || null;
  }
  function applyRelTransform() {
    const stage = $("relStage");
    if (!stage) return;
    const zoom = runtime.data.rel.zoom;
    stage.style.transform = "translate(" + runtime.data.rel.panX + "px," + runtime.data.rel.panY + "px) scale(" + zoom + ")";
    const label = $("relZoomLabel");
    if (label) label.textContent = Math.round(zoom * 100) + "%";
    layoutRelationshipLabels();
  }
  function layoutRelationshipLabels() {
    const canvas = $("dataRelCanvas");
    const host = $("relLabels");
    const layout = runtime.data.rel.layout;
    const geo = runtime.data.rel.labelGeo;
    if (!canvas || !host || !layout || !geo) return;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    const zoom = runtime.data.rel.zoom;
    const panX = runtime.data.rel.panX;
    const panY = runtime.data.rel.panY;
    const placed = [];
    Object.keys(layout.nodes || {}).forEach((key) => {
      const node = layout.nodes[key];
      placed.push({
        x: panX + (node.x + node.w / 2) * zoom,
        y: panY + (node.y + node.h / 2) * zoom,
        w: node.w * zoom,
        h: node.h * zoom,
      });
    });
    (layout.lanes || []).forEach((lane) => {
      placed.push({
        x: panX + (lane.x + lane.w / 2) * zoom,
        y: panY + (lane.y + 28) * zoom,
        w: lane.w * zoom,
        h: 56 * zoom,
      });
    });
    const labels = Array.from(host.children);
    labels.forEach((el) => {
      const point = geo[el.dataset.relEdge];
      if (!point) {
        el.style.display = "none";
        return;
      }
      const baseX = panX + point.x * zoom;
      const baseY = panY + point.y * zoom;
      if (baseX < -40 || baseX > width + 40 || baseY < -30 || baseY > height + 30) {
        el.style.display = "none";
        return;
      }
      el.style.display = "";
      const w = el.offsetWidth || 34;
      const h = el.offsetHeight || 18;
      // Spread the pills around the curve when several edges arrive at the
      // same lane gap, then keep the first non-overlapping spot.
      const attempts = [
        [0, 0],
        [point.nx * 22, point.ny * 22], [-point.nx * 22, -point.ny * 22],
        [point.nx * 44, point.ny * 44], [-point.nx * 44, -point.ny * 44],
        [point.nx * 66, point.ny * 66], [-point.nx * 66, -point.ny * 66],
        [point.ny * 30, -point.nx * 30], [-point.ny * 30, point.nx * 30],
      ];
      let chosen = null;
      for (let i = 0; i < attempts.length; i++) {
        const x = baseX + attempts[i][0];
        const y = baseY + attempts[i][1];
        if (x - w / 2 < 4 || x + w / 2 > width - 4 || y - h / 2 < 4 || y + h / 2 > height - 4) continue;
        const clash = placed.some((box) => Math.abs(box.x - x) < (box.w + w) / 2 + 3 &&
          Math.abs(box.y - y) < (box.h + h) / 2 + 3);
        if (!clash) {
          chosen = { x: x, y: y };
          break;
        }
      }
      if (!chosen) {
        // Last resort: scan a small ring around the curve midpoint so dense
        // maps keep every pill readable instead of stacking labels on top of
        // each other.
        const step = 22;
        for (let radius = 1; radius <= 7 && !chosen; radius++) {
          for (let dx = -radius; dx <= radius && !chosen; dx++) {
            for (let dy = -radius; dy <= radius && !chosen; dy++) {
              if (Math.max(Math.abs(dx), Math.abs(dy)) !== radius) continue;
              const x = baseX + dx * step;
              const y = baseY + dy * step;
              if (x - w / 2 < 4 || x + w / 2 > width - 4 || y - h / 2 < 4 || y + h / 2 > height - 4) continue;
              const clash = placed.some((box) => Math.abs(box.x - x) < (box.w + w) / 2 + 3 &&
                Math.abs(box.y - y) < (box.h + h) / 2 + 3);
              if (!clash) chosen = { x: x, y: y };
            }
          }
        }
      }
      if (!chosen) {
        chosen = {
          x: clamp(baseX, w / 2 + 4, Math.max(w / 2 + 4, width - w / 2 - 4)),
          y: clamp(baseY, h / 2 + 4, Math.max(h / 2 + 4, height - h / 2 - 4)),
        };
      }
      el.style.left = Math.round(chosen.x) + "px";
      el.style.top = Math.round(chosen.y) + "px";
      placed.push({ x: chosen.x, y: chosen.y, w: w, h: h });
    });
  }
  function fitRelationshipMap() {
    const canvas = $("dataRelCanvas");
    const layout = runtime.data.rel.layout;
    if (!canvas || !layout) return;
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    if (!width || !height) return;
    // Fit the width first so table text stays readable; allow vertical panning
    // when the map is taller than the canvas.
    const zoom = Math.min(1, (width - 38) / layout.width);
    runtime.data.rel.zoom = Math.max(0.26, zoom);
    const scaledHeight = layout.height * runtime.data.rel.zoom;
    runtime.data.rel.panX = (width - layout.width * runtime.data.rel.zoom) / 2;
    runtime.data.rel.panY = scaledHeight <= height - 30 ? (height - scaledHeight) / 2 : 16;
    runtime.data.rel.fitPending = false;
    applyRelTransform();
  }
  function zoomRelationshipMap(factor, origin) {
    const canvas = $("dataRelCanvas");
    if (!canvas) return;
    const zoom = runtime.data.rel.zoom;
    const next = clamp(zoom * factor, 0.26, 2.4);
    if (next === zoom) return;
    const rect = canvas.getBoundingClientRect();
    const cx = (origin && origin.x != null ? origin.x : rect.width / 2);
    const cy = (origin && origin.y != null ? origin.y : rect.height / 2);
    runtime.data.rel.panX = cx - (cx - runtime.data.rel.panX) * (next / zoom);
    runtime.data.rel.panY = cy - (cy - runtime.data.rel.panY) * (next / zoom);
    runtime.data.rel.zoom = next;
    runtime.data.rel.fitPending = false;
    applyRelTransform();
  }
  function focusRelNode(key) {
    const node = relNodeFor(key);
    const canvas = $("dataRelCanvas");
    if (!node || !canvas) return;
    runtime.data.rel.selected = { type: "table", key: key };
    const width = canvas.clientWidth;
    const height = canvas.clientHeight;
    const zoom = Math.max(0.75, Math.min(1.2, runtime.data.rel.zoom));
    runtime.data.rel.zoom = zoom;
    runtime.data.rel.panX = width / 2 - (node.x + node.w / 2) * zoom;
    runtime.data.rel.panY = height / 2 - (node.y + node.h / 2) * zoom;
    runtime.data.rel.fitPending = false;
    applyRelTransform();
    applyRelHighlight(key);
    renderRelInspector();
  }
  function applyRelHighlight(key) {
    const nodes = $$("#relNodes .rel-table");
    if (!nodes.length) return;
    if (!key) {
      nodes.forEach((node) => node.classList.remove("dim", "hovered"));
      $$("#relEdges .rel-edge-group").forEach((edge) => edge.classList.remove("dim", "hot"));
      $$("#relLabels .rel-label").forEach((label) => label.classList.remove("dim", "hot"));
      return;
    }
    const connected = new Set([key]);
    dataRelVisibleRelationships().forEach((rel) => {
      if (rel.from.tableKey === key) connected.add(rel.to.tableKey);
      if (rel.to.tableKey === key) connected.add(rel.from.tableKey);
      if (rel.kind === "junction" && rel.via && rel.via.tableKey === key) {
        connected.add(rel.from.tableKey);
        connected.add(rel.to.tableKey);
      }
    });
    nodes.forEach((node) => {
      const nodeKey = node.dataset.relTable;
      node.classList.toggle("dim", !connected.has(nodeKey));
      node.classList.toggle("hovered", nodeKey === key);
    });
    $$("#relEdges .rel-edge-group").forEach((edge) => {
      const rel = (dataCatalog().relationships || []).find((item) => item.id === edge.dataset.relEdge);
      const active = !!rel && (rel.from.tableKey === key || rel.to.tableKey === key ||
        (rel.kind === "junction" && rel.via && rel.via.tableKey === key));
      edge.classList.toggle("hot", active);
      edge.classList.toggle("dim", !active);
    });
    $$("#relLabels .rel-label").forEach((label) => {
      const rel = (dataCatalog().relationships || []).find((item) => item.id === label.dataset.relEdge);
      const active = !!rel && (rel.from.tableKey === key || rel.to.tableKey === key ||
        (rel.kind === "junction" && rel.via && rel.via.tableKey === key));
      label.classList.toggle("hot", active);
      label.classList.toggle("dim", !active);
    });
  }
  function applyEdgeHighlight(relId) {
    const edges = $$("#relEdges .rel-edge-group");
    if (!edges.length) return;
    edges.forEach((edge) => {
      edge.classList.toggle("hot", !!relId && edge.dataset.relEdge === relId);
      edge.classList.toggle("dim", !!relId && edge.dataset.relEdge !== relId);
    });
    $$("#relLabels .rel-label").forEach((label) => {
      label.classList.toggle("hot", !!relId && label.dataset.relEdge === relId);
      label.classList.toggle("dim", !!relId && label.dataset.relEdge !== relId);
    });
    const nodes = $$("#relNodes .rel-table");
    const rel = (dataCatalog().relationships || []).find((item) => item.id === relId);
    const keep = new Set();
    if (rel) {
      keep.add(rel.from.tableKey);
      keep.add(rel.to.tableKey);
      if (rel.via && rel.via.tableKey) keep.add(rel.via.tableKey);
    }
    nodes.forEach((node) => node.classList.toggle("dim", !!rel && !keep.has(node.dataset.relTable)));
  }
  function renderRelInspector() {
    const host = $("relInspector");
    if (!host) return;
    const catalog = dataCatalog();
    if (!catalog || !(catalog.databases || []).length) {
      host.innerHTML = "";
      return;
    }
    const selected = runtime.data.rel.selected;
    if (selected && selected.type === "relationship") {
      const rel = (catalog.relationships || []).find((item) => item.id === selected.id);
      if (rel) {
        const display = dataRelDisplay(rel);
        const typeName = dataRelTypeName(display.type);
        const evidence = dataRelTypeEvidence(rel, display);
        const kindLabelText = rel.kind === "foreign_key" ? "Declared foreign key" :
          rel.kind === "shared_key" ? "Shared dimension key" :
            rel.kind === "junction" ? "Many-to-many bridge" : "Inferred key link";
        const sentence = display.type === "one-to-one"
          ? "Each row on the source side matches at most one row on the target side."
          : display.type === "one-to-many"
            ? "One row on the source side can match many rows on the target side."
            : display.type === "many-to-one"
              ? "Many rows on the source side match one row on the target side."
              : "Many rows on the source side match many rows on the target side.";
        const endBlock = (label, side, end, role) => '<div class="rel-insp-section"><div class="rel-insp-label">' +
          label + " · " + end + '</div><div class="rel-callout" style="margin-top:0">' +
          '<b data-no-i18n>' + esc(side.databaseName + " · " + side.table) + '</b><br>' +
          '<span data-no-i18n>' + esc(side.column) + '</span> <span class="rel-end-role">' + esc(role) + "</span></div></div>";
        const via = rel.kind === "junction" && rel.via ? rel.via : null;
        host.innerHTML = '<div class="rel-type-head"><span class="rel-type-badge ' + display.type + '">' + esc(display.pair) +
          '</span><span class="rel-type-word">' + esc(typeName) + "</span></div>" +
          '<h3 class="rel-insp-title">' + esc(kindLabelText) + '</h3>' +
          '<div class="rel-insp-sub">' + (rel.crossDatabase ? "Cross-database" : "Within one database") + " · " +
          Math.round((rel.confidence || 0) * 100) + "% confidence</div>" +
          '<div class="rel-card-help">' + esc(sentence) + "</div>" +
          endBlock("From", display.from, dataRelEndLabel(display.fromEnd), evidence.from) +
          endBlock("To", display.to, dataRelEndLabel(display.toEnd), evidence.to) +
          (via ? '<div class="rel-insp-section"><div class="rel-insp-label">Many-to-many via</div>' +
            '<button type="button" class="rel-insp-link" data-data-action="view-table" data-key="' + esc(via.tableKey) + '">' +
            '<span class="ico" style="color:var(--studio-violet)">' + icon("diagram") + '</span>' +
            '<span data-no-i18n>' + esc(via.databaseName + " · " + via.table) + '</span></button>' +
            '<div class="rel-insp-sub" style="margin-top:6px">Join columns: <span data-no-i18n>' + esc((via.columns || []).join(", ")) +
            '</span><br>Primary key: <span data-no-i18n>' + esc((via.primaryKey || []).join(", ")) + "</span></div></div>" : "") +
          (rel.kind === "inferred" ? '<div class="rel-callout">No foreign key is declared for this pair. The link is inferred because both columns share the same primary-key name. Verify it before joining across databases.</div>' : "") +
          '<div class="rel-insp-actions"><button type="button" class="s-btn small" data-data-action="view-table" data-key="' + esc(display.from.tableKey) + '">' + icon("table") + '<span>View source</span></button>' +
          '<button type="button" class="s-btn small" data-data-action="view-table" data-key="' + esc(display.to.tableKey) + '">' + icon("table") + '<span>View target</span></button>' +
          (display.type === "one-to-many" || display.type === "many-to-one"
            ? '<button type="button" class="s-btn small" data-data-action="swap-rel-direction">' + icon("swap") + '<span>Swap direction</span></button>'
            : "") + "</div>";
        return;
      }
    }
    if (selected && selected.type === "table") {
      const selection = dataFindTable(selected.key);
      if (selection) {
        const rels = dataRelationshipsFor(selected.key);
        const outgoing = rels.filter((rel) => rel.kind !== "junction" && rel.from.tableKey === selected.key);
        const incoming = rels.filter((rel) => rel.kind !== "junction" && rel.to.tableKey === selected.key);
        const manyMany = rels.filter((rel) => rel.kind === "junction");
        const bridges = dataRelNMForJunction(selected.key);
        const linkButton = (rel, direction) => {
          let other;
          let type;
          if (direction === "mm") {
            other = rel.from.tableKey === selected.key ? rel.to : rel.from;
            type = "many-to-many";
          } else {
            other = direction === "out" ? rel.to : rel.from;
            type = dataRelPerspectiveType(rel, direction);
          }
          return '<button type="button" class="rel-insp-link" data-data-action="select-rel" data-rel-id="' + esc(rel.id) + '">' +
            '<span class="rel-insp-pair ' + type + '">' + dataRelPairForType(type) + '</span>' +
            '<span class="ico" style="color:var(--studio-blue)">' + icon("link") + '</span>' +
            '<span class="db" data-no-i18n>' + esc(other.databaseName) + '</span>' +
            '<span data-no-i18n>' + esc(other.table + "." + other.column) + "</span></button>";
        };
        const bridgeButton = (rel) => '<button type="button" class="rel-insp-link" data-data-action="select-rel" data-rel-id="' + esc(rel.id) + '">' +
          '<span class="rel-insp-pair many-to-many">N:M</span><span class="ico" style="color:var(--studio-violet)">' + icon("diagram") + '</span>' +
          '<span data-no-i18n>' + esc(rel.from.table + " ↔ " + rel.to.table) + "</span></button>";
        host.innerHTML = '<div class="rel-pill ' + (relKindForTable(rels) === "inferred" ? "inferred" : "") + '">' +
          esc(selection.table.type === "view" ? "View" : "Table") + "</div>" +
          (bridges.length ? '<div class="rel-pill junction" style="margin-left:4px">N:M junction</div>' : "") +
          '<h3 class="rel-insp-title" style="margin-top:8px" data-no-i18n>' + esc(selection.table.name) + '</h3>' +
          '<div class="rel-insp-sub" data-no-i18n>' + esc(selection.db.name) + "</div>" +
          '<div class="rel-stats"><div class="rel-stat"><b>' + (selection.table.rowCount == null ? "—" : fmtNumber(selection.table.rowCount, "compact")) + '</b><span>rows</span></div><div class="rel-stat"><b>' + (selection.table.columns || []).length + '</b><span>columns</span></div><div class="rel-stat"><b>' + outgoing.length + '</b><span>outgoing</span></div><div class="rel-stat"><b>' + incoming.length + '</b><span>incoming</span></div></div>' +
          ((selection.table.primaryKey || []).length ? '<div class="rel-insp-label">Primary key</div><div class="rel-callout" style="margin-top:0" data-no-i18n>' + esc(selection.table.primaryKey.join(", ")) + "</div>" : "") +
          '<div class="rel-insp-section"><div class="rel-insp-label">Outgoing links</div>' + (outgoing.length ? outgoing.slice(0, 8).map((rel) => linkButton(rel, "out")).join("") : '<div class="rel-insp-sub">No outgoing links.</div>') + "</div>" +
          '<div class="rel-insp-section"><div class="rel-insp-label">Incoming links</div>' + (incoming.length ? incoming.slice(0, 8).map((rel) => linkButton(rel, "in")).join("") : '<div class="rel-insp-sub">No incoming links.</div>') + "</div>" +
          (manyMany.length ? '<div class="rel-insp-section"><div class="rel-insp-label">Many-to-many</div>' + manyMany.slice(0, 6).map((rel) => linkButton(rel, "mm")).join("") + "</div>" : "") +
          (bridges.length ? '<div class="rel-insp-section"><div class="rel-insp-label">Many-to-many bridge</div>' +
            '<div class="rel-insp-sub">This table joins its linked tables many-to-many.</div>' +
            bridges.slice(0, 6).map(bridgeButton).join("") + "</div>" : "") +
          '<div class="rel-insp-actions"><button type="button" class="s-btn small primary" data-data-action="view-table" data-key="' + esc(selected.key) + '">' + icon("table") + '<span>View data</span></button><button type="button" class="s-btn small" data-data-action="open-sql" data-key="' + esc(selected.key) + '">' + icon("sql") + '<span>Open in SQL</span></button></div>';
        return;
      }
    }
    const summary = catalog.summary || {};
    const visibleRelationships = dataRelVisibleRelationships();
    const cross = visibleRelationships.filter((rel) => rel.crossDatabase).slice(0, 7);
    const typeCounts = dataRelTypeCounts(visibleRelationships);
    const typeRow = (type) => '<div class="rel-type-row"><span class="rel-type-badge ' + type + '">' +
      dataRelPairForType(type) + '</span><span class="rel-type-name">' + dataRelTypeName(type) + '</span>' +
      '<b>' + (typeCounts[type] || 0) + "</b></div>";
    host.innerHTML = '<h3 class="rel-insp-title">Database relationship map</h3><div class="rel-insp-sub">Key links between every database in this workspace. Crow\'s-foot caps mark the one and many ends; switch the reading direction above the map to see the same links as one-to-many or many-to-one.</div>' +
      '<div class="rel-stats"><div class="rel-stat"><b>' + (summary.databaseCount || 0) + '</b><span>databases</span></div><div class="rel-stat"><b>' + (summary.tableCount || 0) + '</b><span>tables</span></div><div class="rel-stat"><b>' + (summary.relationshipCount || 0) + '</b><span>relationships</span></div><div class="rel-stat"><b>' + (summary.crossDatabaseCount || 0) + '</b><span>cross-database</span></div></div>' +
      '<div class="rel-insp-section"><div class="rel-insp-label">Relationship types</div><div class="rel-type-list">' +
      typeRow("one-to-one") + typeRow("one-to-many") + typeRow("many-to-one") + typeRow("many-to-many") +
      '</div><div class="rel-type-note">One-to-many and many-to-one are the same link read from opposite ends. A many-to-many link is detected through a junction table.</div></div>' +
      '<div class="rel-insp-section"><div class="rel-insp-label">Cross-database links</div>' +
      (cross.length ? cross.map((rel) => {
        const display = dataRelDisplay(rel);
        return '<button type="button" class="rel-insp-link" data-data-action="select-rel" data-rel-id="' + esc(rel.id) + '" title="' +
          esc(display.from.databaseName + "." + display.from.table + "." + display.from.column + " → " +
            display.to.databaseName + "." + display.to.table + "." + display.to.column) + '">' +
          '<span class="rel-insp-pair ' + display.type + '">' + esc(display.pair) + '</span>' +
          '<span class="ico" style="color:var(--studio-violet)">' + icon("link") + '</span>' +
          '<span data-no-i18n>' + esc(display.from.table + "." + display.from.column) + "</span>" +
          '<span class="arrow">→</span><span data-no-i18n>' + esc(display.to.table + "." + display.to.column) + "</span></button>";
      }).join("") : '<div class="rel-insp-sub">No cross-database links detected.</div>') +
      "</div>" +
      '<div class="rel-callout">Tip: select a table card to inspect its keys, or switch to <b>Browse</b> to read the rows behind it.</div>';
  }
  function relKindForTable(rels) {
    if (!rels.length) return "";
    return rels.some((rel) => rel.kind === "foreign_key") ? "" : "inferred";
  }

  // --- Data Manager actions -------------------------------------------------
  function dataOpenSQL(key) {
    const selection = dataFindTable(key || runtime.data.selected);
    if (!selection) { toast("Choose a table first", "error"); return; }
    const source = deepFind(state.sources, selection.db.sourceId);
    if (!source) { toast("This database is no longer in the workspace", "error"); return; }
    openTableQueryFor(source, selection.table);
  }
  function openTableQueryFor(source, table) {
    if (!source || !table) return;
    const changedSource = runtime.activeSourceId !== source.id;
    runtime.activeSourceId = source.id;
    if (changedSource) {
      updateTopbar(source);
      renderSources();
      renderSchemaTree();
    }
    const tableName = qualifiedTable(table.schema, table.name, source);
    const sql = "SELECT *\nFROM " + tableName + (dataPagingSQL(source, 100, 0, false) || "") + ";";
    const query = {
      id: uid("q"),
      name: "Preview " + table.name,
      sourceId: source.id,
      sql: sql,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
      history: [],
    };
    state.queries.push(query);
    runtime.activeQueryId = query.id;
    setSQLText(sql);
    runtime.sql.dirty = false;
    activateTab("sql");
    renderSQLView();
    markDirty();
  }
  function browseSourceData(sourceId) {
    const source = deepFind(state.sources, sourceId);
    if (source && runtime.activeSourceId !== sourceId) {
      runtime.activeSourceId = sourceId;
      updateTopbar(source);
      renderSources();
      renderSchemaTree();
      markDirtyQuiet();
    }
    runtime.data.mode = "browse";
    if (runtime.data.catalog) {
      const db = dataDbById(sourceId);
      const table = db && (db.tables || [])[0];
      if (table) {
        dataSelectTable(dataTableKey(sourceId, table));
        return;
      }
    }
    runtime.data.selected = null;
    activateTab("data");
  }
  async function dataExportCSV() {
    const selection = dataFindTable(runtime.data.grid.key);
    if (!selection) return;
    const source = deepFind(state.sources, selection.db.sourceId);
    if (!source) { toast("This database is no longer in the workspace", "error"); return; }
    const grid = runtime.data.grid;
    const pageSize = 1000;
    const maxRows = 20000;
    const where = dataFilterWhere(selection);
    const access = sourceDialect(source) === "access";
    let columns = [];
    let rows = [];
    let truncated = false;
    try {
      while (rows.length < maxRows) {
        const limit = Math.min(pageSize, maxRows - rows.length);
        const sql = dataBrowseSelectSQL(source, selection, where, limit, rows.length, !!(grid.sortCol && grid.sortDir));
        const data = await postJSON("/api/studio/query", { source: sourcePayload(source), sql: sql, limit: limit });
        if (!columns.length) columns = data.columns || [];
        const pageRows = data.rows || [];
        rows = rows.concat(pageRows);
        if (data.truncated) { truncated = true; break; }
        if (pageRows.length < limit) break;
        if (access) { truncated = true; break; } // Access has no OFFSET; only the first page is fetched.
        if (rows.length >= maxRows) { truncated = true; break; }
      }
      if (!rows.length) { toast("No rows to export", "error"); return; }
      const csv = [columns, ...rows].map((row) => row.map(csvCell).join(",")).join("\r\n");
      downloadBlob((selection.table.name + ".csv").replace(/[^\w.-]+/g, "_"), "\ufeff" + csv);
      toast(truncated ? "CSV exported (first " + fmtNumber(rows.length, "auto") + " rows)" : "CSV exported", "ok");
    } catch (err) {
      toast("Could not export this table: " + err.message, "error", 5000);
    }
  }
  function dataViewTable(key) {
    if (!dataFindTable(key)) return;
    runtime.data.mode = "browse";
    dataSelectTable(key);
  }
  function dataShowRelationship(id) {
    runtime.data.mode = "relationships";
    runtime.data.rel.selected = { type: "relationship", id: id };
    runtime.data.rel.fitPending = false;
    renderDataView();
    const rel = (dataCatalog() && (dataCatalog().relationships || []).find((item) => item.id === id)) || null;
    if (rel && runtime.data.rel.layout) {
      const node = relNodeFor(rel.from.tableKey);
      if (node) focusRelNode(rel.from.tableKey);
      runtime.data.rel.selected = { type: "relationship", id: id };
      renderRelInspector();
      applyEdgeHighlight(id);
    }
  }

  // --- Data Manager events --------------------------------------------------
  function bindDataEvents() {
    const modeSeg = $("dataModeSeg");
    if (modeSeg) {
      modeSeg.addEventListener("click", (e) => {
        const btn = e.target.closest("[data-data-mode]");
        if (btn) setDataMode(btn.dataset.dataMode);
      });
    }
    const refresh = $("dataRefreshBtn");
    if (refresh) refresh.addEventListener("click", () => loadDataCatalog({ force: true }));
    const demo = $("dataDemoBtn");
    if (demo) demo.addEventListener("click", () => loadDemo());
    const navRefresh = $("dataNavRefresh");
    if (navRefresh) navRefresh.addEventListener("click", () => loadDataCatalog({ force: true }));
    const navSearch = $("dataNavSearch");
    if (navSearch) {
      navSearch.addEventListener("input", () => {
        runtime.data.navSearch = navSearch.value;
        renderDataNav();
      });
    }
    const dbList = $("dataDbList");
    if (dbList) {
      dbList.addEventListener("click", (e) => {
        const tableBtn = e.target.closest("[data-data-table]");
        if (tableBtn) {
          dataSelectTable(tableBtn.dataset.dataTable);
          return;
        }
        const dbBtn = e.target.closest("[data-data-db]");
        if (dbBtn) {
          const id = dbBtn.dataset.dataDb;
          if (runtime.data.collapsed.has(id)) runtime.data.collapsed.delete(id);
          else runtime.data.collapsed.add(id);
          renderDataNav();
        }
      });
    }
    const browse = $("dataBrowse");
    if (browse) {
      browse.addEventListener("click", (e) => {
        const action = e.target.closest("[data-data-action]");
        if (action) {
          dataHandleAction(action.dataset.dataAction, action);
          return;
        }
        const tableBtn = e.target.closest("[data-data-table]");
        if (tableBtn) { dataSelectTable(tableBtn.dataset.dataTable); return; }
        const subtab = e.target.closest("[data-subtab]");
        if (subtab) {
          runtime.data.subtab = subtab.dataset.subtab;
          renderDataBrowse();
          return;
        }
        const filterBtn = e.target.closest("[data-filter-col]");
        if (filterBtn) { openDataFilterPopover(filterBtn, filterBtn.dataset.filterCol); return; }
        const chipMain = e.target.closest("[data-filter-chip]");
        if (chipMain) { openDataFilterPopover(chipMain, chipMain.dataset.filterChip); return; }
        const removeFilter = e.target.closest("[data-remove-filter]");
        if (removeFilter) {
          clearTimeout(runtime.data.grid.filterTimer);
          const name = removeFilter.dataset.removeFilter;
          if (name === "quick") runtime.data.grid.filter = "";
          else runtime.data.grid.filters = (runtime.data.grid.filters || []).filter((filter) => filter.column !== name);
          runtime.data.grid.page = 0;
          runtime.data.grid.filteredTotal = null;
          runtime.data.grid.filterSignature = "";
          runtime.data.grid.loading = true;
          renderDataBrowse();
          loadDataRows();
          return;
        }
        const match = e.target.closest("[data-match-mode]");
        if (match) {
          clearTimeout(runtime.data.grid.filterTimer);
          runtime.data.grid.match = match.dataset.matchMode === "any" ? "any" : "all";
          runtime.data.grid.page = 0;
          runtime.data.grid.filteredTotal = null;
          runtime.data.grid.filterSignature = "";
          runtime.data.grid.loading = true;
          renderDataBrowse();
          loadDataRows();
          return;
        }
        const sort = e.target.closest("[data-sort-col]");
        if (sort) { dataSortBy(sort.dataset.sortCol); return; }
        const chip = e.target.closest("[data-data-col]");
        if (chip) {
          runtime.data.subtab = "columns";
          renderDataBrowse();
          return;
        }
        const relBtn = e.target.closest("[data-data-relation]");
        if (relBtn) { dataShowRelationship(relBtn.dataset.dataRelation); }
      });
      browse.addEventListener("scroll", closeDataFilterPopover, true);
      browse.addEventListener("change", (e) => {
        const size = e.target.closest("[data-page-size]");
        if (size) {
          runtime.data.grid.pageSize = Number(size.value) || 100;
          runtime.data.grid.page = 0;
          runtime.data.grid.loading = true;
          renderDataBrowse();
          loadDataRows();
        }
      });
      browse.addEventListener("input", (e) => {
        if (!e.target.matches("#dataGridSearch")) return;
        const value = e.target.value;
        const grid = runtime.data.grid;
        grid.filter = value;
        grid.page = 0;
        grid.filteredTotal = null;
        grid.filterSignature = "";
        clearTimeout(grid.filterTimer);
        grid.filterTimer = setTimeout(() => {
          grid.loading = true;
          renderDataBrowse();
          loadDataRows();
        }, 420);
      });
      browse.addEventListener("keydown", (e) => {
        if (e.target.matches("#dataGridSearch") && e.key === "Enter") {
          e.preventDefault();
          clearTimeout(runtime.data.grid.filterTimer);
          const grid = runtime.data.grid;
          grid.filter = e.target.value;
          grid.page = 0;
          grid.filteredTotal = null;
          grid.filterSignature = "";
          grid.loading = true;
          renderDataBrowse();
          loadDataRows();
        }
      });
    }
    const rel = $("dataRel");
    if (rel) {
      rel.addEventListener("click", (e) => {
        const action = e.target.closest("[data-data-action]");
        if (action) { dataHandleAction(action.dataset.dataAction, action); return; }
        const edge = e.target.closest("[data-rel-edge]");
        if (edge) {
          runtime.data.rel.selected = { type: "relationship", id: edge.dataset.relEdge };
          renderRelInspector();
          applyEdgeHighlight(edge.dataset.relEdge);
          return;
        }
        const node = e.target.closest("[data-rel-table]");
        if (node) {
          runtime.data.rel.selected = { type: "table", key: node.dataset.relTable };
          $$("#relNodes .rel-table").forEach((el) => el.classList.toggle("selected", el === node));
          renderRelInspector();
          applyRelHighlight(node.dataset.relTable);
          return;
        }
        if (e.target === $("dataRelCanvas") || e.target === $("relStage") || e.target === $("relNodes")) {
          runtime.data.rel.selected = null;
          $$("#relNodes .rel-table").forEach((el) => el.classList.remove("selected"));
          applyRelHighlight(null);
          renderRelInspector();
        }
      });
      rel.addEventListener("dblclick", (e) => {
        const node = e.target.closest("[data-rel-table]");
        if (node) dataViewTable(node.dataset.relTable);
      });
      rel.addEventListener("keydown", (e) => {
        const node = e.target.closest("[data-rel-table]");
        if (node && (e.key === "Enter" || e.key === " ")) {
          e.preventDefault();
          runtime.data.rel.selected = { type: "table", key: node.dataset.relTable };
          $$("#relNodes .rel-table").forEach((el) => el.classList.toggle("selected", el === node));
          renderRelInspector();
          applyRelHighlight(node.dataset.relTable);
        }
      });
      rel.addEventListener("mouseover", (e) => {
        const node = e.target.closest("[data-rel-table]");
        if (node) { applyRelHighlight(node.dataset.relTable); return; }
        const edge = e.target.closest("[data-rel-edge]");
        if (edge) applyEdgeHighlight(edge.dataset.relEdge);
      });
      rel.addEventListener("mouseout", (e) => {
        const node = e.target.closest("[data-rel-table]");
        const edge = e.target.closest("[data-rel-edge]");
        if (node || edge) {
          const selected = runtime.data.rel.selected;
          if (selected && selected.type === "table") applyRelHighlight(selected.key);
          else if (selected && selected.type === "relationship") applyEdgeHighlight(selected.id);
          else { applyRelHighlight(null); applyEdgeHighlight(null); }
        }
      });
      const inferred = $("relShowInferred");
      if (inferred) inferred.addEventListener("change", () => {
        runtime.data.rel.showInferred = inferred.checked;
        renderRelationshipMap();
      });
      const allColumns = $("relShowAllColumns");
      if (allColumns) allColumns.addEventListener("change", () => {
        runtime.data.rel.showAllColumns = allColumns.checked;
        runtime.data.rel.fitPending = true;
        renderRelationshipMap();
      });
      const fit = $("relFit");
      if (fit) fit.addEventListener("click", fitRelationshipMap);
      const inspectorBtn = $("relInspectorBtn");
      if (inspectorBtn) inspectorBtn.addEventListener("click", () => {
        runtime.data.rel.inspectorOpen = !runtime.data.rel.inspectorOpen;
        renderRelationshipMap();
      });
      const swapDir = $("relSwapDir");
      if (swapDir) swapDir.addEventListener("click", () => {
        setRelOrientation(dataRelOrientation() === "oneToMany" ? "manyToOne" : "oneToMany");
      });
      const cardItems = $("relCardItems");
      if (cardItems) cardItems.addEventListener("click", (e) => {
        const btn = e.target.closest("[data-rel-direction]");
        if (btn) setRelOrientation(btn.dataset.relDirection);
      });
      const zoomIn = $("relZoomIn");
      if (zoomIn) zoomIn.addEventListener("click", () => zoomRelationshipMap(1.15));
      const zoomOut = $("relZoomOut");
      if (zoomOut) zoomOut.addEventListener("click", () => zoomRelationshipMap(1 / 1.15));
    }

    const canvas = $("dataRelCanvas");
    if (canvas) {
      canvas.addEventListener("wheel", (e) => {
        if (!runtime.data.rel.layout) return;
        e.preventDefault();
        const rect = canvas.getBoundingClientRect();
        if (e.ctrlKey || e.metaKey) {
          zoomRelationshipMap(e.deltaY < 0 ? 1.1 : 1 / 1.1, { x: e.clientX - rect.left, y: e.clientY - rect.top });
        } else {
          runtime.data.rel.panX -= e.deltaX;
          runtime.data.rel.panY -= e.deltaY;
          runtime.data.rel.fitPending = false;
          applyRelTransform();
        }
      }, { passive: false });
      let pan = null;
      canvas.addEventListener("pointerdown", (e) => {
        if (e.button !== 0) return;
        if (e.target.closest("[data-rel-table], [data-rel-edge]")) return;
        pan = { sx: e.clientX, sy: e.clientY, px: runtime.data.rel.panX, py: runtime.data.rel.panY, moved: 0 };
        canvas.classList.add("dragging");
        try { canvas.setPointerCapture(e.pointerId); } catch (err) {}
        e.preventDefault();
      });
      canvas.addEventListener("pointermove", (e) => {
        if (!pan) return;
        const dx = e.clientX - pan.sx;
        const dy = e.clientY - pan.sy;
        pan.moved = Math.max(pan.moved, Math.abs(dx) + Math.abs(dy));
        runtime.data.rel.panX = pan.px + dx;
        runtime.data.rel.panY = pan.py + dy;
        runtime.data.rel.fitPending = false;
        applyRelTransform();
      });
      const endPan = (e) => {
        if (!pan) return;
        const moved = pan.moved;
        pan = null;
        canvas.classList.remove("dragging");
        try { canvas.releasePointerCapture(e.pointerId); } catch (err) {}
        if (moved < 4 && !e.target.closest("[data-rel-table], [data-rel-edge]")) {
          runtime.data.rel.selected = null;
          $$("#relNodes .rel-table").forEach((el) => el.classList.remove("selected"));
          applyRelHighlight(null);
          renderRelInspector();
        }
      };
      canvas.addEventListener("pointerup", endPan);
      canvas.addEventListener("pointercancel", endPan);
      window.addEventListener("resize", () => {
        closeDataFilterPopover();
        if (runtime.activeTab === "data" && runtime.data.mode === "relationships") applyRelTransform();
      });
    }
  }
  function dataSelectTable(key) {
    closeDataFilterPopover();
    const selection = dataFindTable(key);
    if (!selection) return;
    const changed = runtime.data.selected !== key;
    runtime.data.selected = key;
    runtime.data.mode = "browse";
    runtime.data.subtab = "data";
    if (runtime.activeSourceId !== selection.db.sourceId) {
      runtime.activeSourceId = selection.db.sourceId;
      const source = deepFind(state.sources, selection.db.sourceId);
      updateTopbar(source);
      renderSources();
      renderSchemaTree();
      markDirtyQuiet();
    }
    if (changed) dataResetGrid(key);
    renderDataView();
  }
  let dataFilterPop = null;
  let dataFilterPopCleanup = null;
  function closeDataFilterPopover() {
    if (!dataFilterPop) return;
    if (dataFilterPopCleanup) {
      try { dataFilterPopCleanup(); } catch (err) {}
      dataFilterPopCleanup = null;
    }
    dataFilterPop.remove();
    dataFilterPop = null;
  }
  function dataFilterInputValue(value) {
    if (value == null) return "";
    if (typeof value === "object") {
      try { return JSON.stringify(value); } catch (err) { return String(value); }
    }
    return String(value);
  }
  function openDataFilterPopover(anchor, columnName) {
    closeDataFilterPopover();
    const selection = dataFindTable(runtime.data.grid.key);
    if (!selection) return;
    const columns = selection.table.columns || [];
    if (!columns.length) return;
    const existingFor = (name) => (runtime.data.grid.filters || []).find((filter) => filter.column === name) || null;
    let selectedColumn = columns.some((col) => col.name === columnName)
      ? columnName
      : ((columns.find((col) => !existingFor(col.name)) || columns[0]).name);
    let currentFilter = existingFor(selectedColumn);
    let draftType = dataFilterType(selection, selectedColumn);
    let draftValue = currentFilter ? dataFilterInputValue(currentFilter.value) : "";
    let draftValue2 = currentFilter ? dataFilterInputValue(currentFilter.value2) : "";

    const pop = document.createElement("div");
    pop.className = "data-filter-pop";
    pop.setAttribute("role", "dialog");
    pop.setAttribute("aria-label", "Filter column");
    pop.innerHTML =
      '<div class="data-filter-pop-head"><div><b>Filter column</b><span class="data-filter-pop-col" data-no-i18n>' + esc(selectedColumn) + "</span></div>" +
      '<button type="button" class="studio-iconbtn" data-df-close title="Close">' + icon("close") + "</button></div>" +
      '<div class="data-filter-pop-body">' +
        '<label class="data-filter-field"><span>Column</span><select class="s-select small" data-df-column>' +
          columns.map((col) => '<option value="' + esc(col.name) + '"' + (col.name === selectedColumn ? " selected" : "") + " data-no-i18n>" + esc(col.name) + "</option>").join("") +
        "</select></label>" +
        '<label class="data-filter-field"><span>Condition</span><select class="s-select small" data-df-op></select></label>' +
        '<div class="data-filter-value-area" data-df-value-area></div>' +
      "</div>" +
      '<div class="data-filter-pop-foot">' +
        '<button type="button" class="s-btn small danger" data-df-remove>' + icon("trash") + '<span>Remove</span></button>' +
        '<span class="grow"></span>' +
        '<button type="button" class="s-btn small" data-df-cancel>Cancel</button>' +
        '<button type="button" class="s-btn small primary" data-df-apply>Apply filter</button>' +
      "</div>";
    document.body.appendChild(pop);
    dataFilterPop = pop;

    // Distinct-value dropdown shared by the value field(s) of the current column.
    const comboMenu = document.createElement("div");
    comboMenu.className = "data-filter-combo-menu";
    comboMenu.hidden = true;
    comboMenu.innerHTML =
      '<div class="data-filter-combo-head"><span>Distinct values</span><span class="meta" data-df-combo-meta></span>' +
        '<button type="button" class="data-filter-combo-refresh" data-df-combo-refresh title="Refresh values" aria-label="Refresh values">' + icon("refresh") + "</button></div>" +
      '<div class="data-filter-combo-list" data-df-combo-list></div>' +
      '<div class="data-filter-combo-foot">Type to narrow the list.</div>';
    pop.appendChild(comboMenu);

    const columnSelect = pop.querySelector("[data-df-column]");
    const opSelect = pop.querySelector("[data-df-op]");
    const valueArea = pop.querySelector("[data-df-value-area]");
    const comboList = comboMenu.querySelector("[data-df-combo-list]");
    comboList.id = uid("dfValues");
    comboList.setAttribute("role", "listbox");
    const comboMeta = comboMenu.querySelector("[data-df-combo-meta]");
    const removeBtn = pop.querySelector("[data-df-remove]");
    const combo = { input: null, rows: null, truncated: false, loading: false, error: "", search: "", index: -1, open: false };
    const comboCache = new Map();
    let comboRequest = 0;
    let comboDismissBound = false;

    function syncFilterState() {
      currentFilter = existingFor(selectedColumn);
      draftValue = currentFilter ? dataFilterInputValue(currentFilter.value) : "";
      draftValue2 = currentFilter ? dataFilterInputValue(currentFilter.value2) : "";
      closeCombo();
    }
    function renderOperator() {
      const ops = dataFilterOps(draftType);
      const wanted = currentFilter && ops.some((item) => item.v === currentFilter.op) ? currentFilter.op : DATA_FILTER_DEFAULT_OP[draftType];
      opSelect.innerHTML = ops.map((item) => '<option value="' + esc(item.v) + '"' + (item.v === wanted ? " selected" : "") + ">" + esc(item.label) + "</option>").join("");
      renderValueArea();
    }
    // Value fields stay free-text, with a chevron that opens the column's distinct values.
    function valueFieldHTML(second) {
      const dataAttr = second ? "data-df-v2" : "data-df-v1";
      const value = second ? draftValue2 : draftValue;
      const placeholder = second ? "" : (draftType === "number" ? "Number" : draftType === "date" ? "YYYY-MM-DD" : "Text");
      return '<div class="data-filter-combo">' +
        '<input class="s-input small" ' + dataAttr + ' value="' + esc(value) + '" autocomplete="off" spellcheck="false" role="combobox" aria-autocomplete="list" aria-haspopup="listbox" aria-expanded="false"' +
          (placeholder ? ' placeholder="' + esc(placeholder) + '"' : "") + ">" +
        '<button type="button" class="data-filter-combo-toggle" data-df-combo-toggle title="Show distinct values" aria-label="Show distinct values">' + icon("chevronDown") + "</button>" +
      "</div>";
    }
    function renderValueArea() {
      closeCombo();
      const op = opSelect.value;
      const def = dataFilterOp(draftType, op);
      const arity = def ? def.arity : 0;
      if (!arity) {
        valueArea.innerHTML = '<div class="data-filter-hint">This condition does not need a value.</div>';
        return;
      }
      if (arity === 2) {
        valueArea.innerHTML = '<div class="data-filter-value-row">' +
          '<label class="data-filter-field"><span>From</span>' + valueFieldHTML(false) + "</label>" +
          '<label class="data-filter-field"><span>To</span>' + valueFieldHTML(true) + "</label></div>";
      } else {
        valueArea.innerHTML = '<label class="data-filter-field"><span>Value</span>' + valueFieldHTML(false) + "</label>";
      }
      valueArea.querySelectorAll("[data-df-v1], [data-df-v2]").forEach((input) => {
        const second = input.hasAttribute("data-df-v2");
        input.addEventListener("input", () => {
          if (second) draftValue2 = input.value; else draftValue = input.value;
          if (combo.open && combo.input === input) {
            combo.search = input.value;
            combo.index = -1;
            renderComboList();
          }
        });
        input.addEventListener("keydown", (event) => handleComboKey(event, input));
        const toggle = input.parentElement.querySelector("[data-df-combo-toggle]");
        if (toggle) {
          toggle.addEventListener("mousedown", (event) => event.preventDefault());
          toggle.addEventListener("click", (event) => {
            event.preventDefault();
            if (combo.open && combo.input === input) closeCombo();
            else openCombo(input);
          });
        }
      });
    }
    function comboFilteredRows() {
      const rows = combo.rows || [];
      const query = combo.search.trim().toLowerCase();
      if (!query) return rows;
      return rows.filter((value) => value.toLowerCase().indexOf(query) >= 0);
    }
    function comboMetaText() {
      const rows = combo.rows || [];
      if (combo.loading || !rows.length) return "";
      return rows.length + " " + pluralWord(rows.length, "value") + (combo.truncated ? " · first " + DATA_FILTER_VALUE_LIMIT : "");
    }
    function positionComboMenu() {
      if (!combo.open || !combo.input) return;
      const rect = combo.input.getBoundingClientRect();
      const width = Math.max(220, Math.round(rect.width));
      comboMenu.style.width = width + "px";
      const height = comboMenu.offsetHeight || 250;
      let left = rect.left;
      let top = rect.bottom + 4;
      if (left + width > window.innerWidth - 8) left = window.innerWidth - width - 8;
      if (left < 8) left = 8;
      if (top + height > window.innerHeight - 8) {
        const above = rect.top - height - 4;
        top = above >= 8 ? above : Math.max(8, window.innerHeight - height - 8);
      }
      comboMenu.style.left = Math.round(left) + "px";
      comboMenu.style.top = Math.round(top) + "px";
    }
    function renderComboList() {
      if (!combo.open) return;
      comboMeta.textContent = comboMetaText();
      if (combo.loading) {
        comboList.innerHTML = '<div class="data-filter-combo-empty"><span class="s-loading"><i></i>Reading values…</span></div>';
      } else if (combo.error) {
        comboList.innerHTML = '<div class="data-filter-combo-empty error">' + esc(combo.error) + "</div>";
      } else {
        const rows = comboFilteredRows();
        if (!rows.length) {
          comboList.innerHTML = '<div class="data-filter-combo-empty">' + (combo.search.trim() ? "No matching values." : "No values found.") + "</div>";
        } else {
          const current = combo.input ? dataFilterInputValue(combo.input.value) : "";
          comboList.innerHTML = rows.map((value, index) =>
            '<button type="button" class="data-filter-combo-option' + (index === combo.index ? " active" : "") + '" id="' + comboList.id + "-" + index + '" role="option" aria-selected="' + (value === current ? "true" : "false") + '" data-combo-index="' + index + '" data-combo-value="' + esc(value) + '" data-no-i18n>' +
              "<span>" + esc(value) + "</span>" + (value === current ? icon("check") : "") + "</button>"
          ).join("");
        }
      }
      if (combo.input && combo.index < 0) combo.input.removeAttribute("aria-activedescendant");
      positionComboMenu();
    }
    function updateComboActive() {
      const options = comboList.querySelectorAll("[data-combo-index]");
      options.forEach((option, index) => option.classList.toggle("active", index === combo.index));
      if (combo.input) {
        if (combo.index >= 0 && options[combo.index]) combo.input.setAttribute("aria-activedescendant", options[combo.index].id);
        else combo.input.removeAttribute("aria-activedescendant");
      }
      const active = options[combo.index];
      if (active && active.scrollIntoView) active.scrollIntoView({ block: "nearest" });
    }
    function highlightComboValue() {
      if (!combo.open || !combo.input) return;
      const current = dataFilterInputValue(combo.input.value);
      combo.index = current ? comboFilteredRows().indexOf(current) : -1;
      updateComboActive();
    }
    async function loadComboValues(force) {
      const column = selectedColumn;
      const source = deepFind(state.sources, selection.db.sourceId);
      if (!source) {
        combo.loading = false;
        combo.error = "This database is no longer in the workspace";
        renderComboList();
        return;
      }
      if (force) comboCache.delete(column);
      const cached = comboCache.get(column);
      if (cached) {
        combo.rows = cached.rows;
        combo.truncated = cached.truncated;
        combo.loading = false;
        combo.error = "";
        renderComboList();
        highlightComboValue();
        return;
      }
      const request = ++comboRequest;
      combo.rows = null;
      combo.truncated = false;
      combo.loading = true;
      combo.error = "";
      renderComboList();
      try {
        const sql = "SELECT DISTINCT " + quoteIdent(column, source) + " AS filter_value FROM " + qualifiedTable(selection.table.schema, selection.table.name, source) +
          " WHERE " + quoteIdent(column, source) + " IS NOT NULL ORDER BY filter_value";
        const data = await postJSON("/api/studio/query", { source: sourcePayload(source), sql: sql, limit: DATA_FILTER_VALUE_LIMIT });
        if (request !== comboRequest || column !== selectedColumn) return;
        const rows = (data.rows || []).map((row) => dataFilterInputValue(row[0]));
        combo.rows = rows;
        combo.truncated = !!data.truncated;
        combo.loading = false;
        comboCache.set(column, { rows: rows, truncated: combo.truncated });
        renderComboList();
        highlightComboValue();
      } catch (err) {
        if (request !== comboRequest || column !== selectedColumn) return;
        combo.loading = false;
        combo.error = err && err.message ? err.message : "Could not read values";
        renderComboList();
      }
    }
    function openCombo(input) {
      if (!input) return;
      if (combo.open && combo.input === input) { closeCombo(); return; }
      if (combo.open) closeCombo();
      combo.input = input;
      combo.open = true;
      combo.search = "";
      combo.index = -1;
      comboMenu.hidden = false;
      input.setAttribute("aria-expanded", "true");
      input.setAttribute("aria-controls", comboList.id);
      input.focus();
      bindComboDismiss();
      positionComboMenu();
      loadComboValues(false);
    }
    function closeCombo() {
      if (!combo.open) { comboMenu.hidden = true; return; }
      combo.open = false;
      combo.index = -1;
      combo.search = "";
      if (combo.input) {
        combo.input.removeAttribute("aria-activedescendant");
        combo.input.setAttribute("aria-expanded", "false");
        combo.input.removeAttribute("aria-controls");
      }
      combo.input = null;
      comboMenu.hidden = true;
      unbindComboDismiss();
    }
    function chooseComboValue(value) {
      if (!combo.input) return;
      const input = combo.input;
      if (input.hasAttribute("data-df-v2")) draftValue2 = value;
      else draftValue = value;
      input.value = value;
      closeCombo();
      input.focus();
    }
    function handleComboKey(event, input) {
      if (event.key === "ArrowDown") {
        event.preventDefault();
        if (!combo.open || combo.input !== input) { openCombo(input); return; }
        const rows = comboFilteredRows();
        if (!rows.length) return;
        combo.index = combo.index < 0 ? 0 : Math.min(rows.length - 1, combo.index + 1);
        updateComboActive();
        return;
      }
      if (event.key === "ArrowUp") {
        if (!combo.open || combo.input !== input) return;
        event.preventDefault();
        const rows = comboFilteredRows();
        if (!rows.length) return;
        combo.index = combo.index <= 0 ? rows.length - 1 : combo.index - 1;
        updateComboActive();
        return;
      }
      if (event.key === "Escape" && combo.open) {
        event.preventDefault();
        event.stopPropagation();
        closeCombo();
        return;
      }
      if (event.key === "Tab" && combo.open) closeCombo();
      if (event.key === "Enter") {
        if (combo.open && combo.index >= 0) {
          const value = comboFilteredRows()[combo.index];
          if (value != null) {
            event.preventDefault();
            event.stopPropagation();
            chooseComboValue(value);
            return;
          }
        }
        event.preventDefault();
        apply();
      }
    }
    function onComboPointerDown(event) {
      if (!combo.open) return;
      const target = event.target;
      if (comboMenu.contains(target)) return;
      if (combo.input && (combo.input === target || combo.input.parentElement.contains(target))) return;
      closeCombo();
    }
    function onComboScroll(event) {
      if (!combo.open || comboMenu.contains(event.target)) return;
      closeCombo();
    }
    function bindComboDismiss() {
      if (comboDismissBound) return;
      comboDismissBound = true;
      document.addEventListener("pointerdown", onComboPointerDown, true);
      document.addEventListener("scroll", onComboScroll, true);
      window.addEventListener("resize", closeCombo);
      window.addEventListener("blur", closeCombo);
    }
    function unbindComboDismiss() {
      if (!comboDismissBound) return;
      comboDismissBound = false;
      document.removeEventListener("pointerdown", onComboPointerDown, true);
      document.removeEventListener("scroll", onComboScroll, true);
      window.removeEventListener("resize", closeCombo);
      window.removeEventListener("blur", closeCombo);
    }
    comboList.addEventListener("mousedown", (event) => {
      if (event.target.closest("[data-combo-value]")) event.preventDefault();
    });
    comboList.addEventListener("click", (event) => {
      const option = event.target.closest("[data-combo-value]");
      if (option) chooseComboValue(option.getAttribute("data-combo-value"));
    });
    const comboRefresh = comboMenu.querySelector("[data-df-combo-refresh]");
    comboRefresh.addEventListener("mousedown", (event) => event.preventDefault());
    comboRefresh.addEventListener("click", () => {
      if (!combo.open) return;
      combo.index = -1;
      loadComboValues(true);
    });
    function validValue() {
      const op = opSelect.value;
      const def = dataFilterOp(draftType, op);
      const arity = def ? def.arity : 0;
      if (!arity) return true;
      if (arity === 2 && (!String(draftValue).trim() || !String(draftValue2).trim())) return false;
      if (arity === 1 && !String(draftValue).trim()) return false;
      if (draftType === "number") {
        if (dataSqlNumber(draftValue) == null) return false;
        if (arity === 2 && dataSqlNumber(draftValue2) == null) return false;
      }
      return true;
    }
    function apply() {
      if (!validValue()) { toast("Enter a valid filter value", "error"); return; }
      const op = opSelect.value;
      const def = dataFilterOp(draftType, op);
      const filter = { column: selectedColumn, op: op, type: draftType };
      if (def && def.arity >= 1) filter.value = draftValue;
      if (def && def.arity === 2) filter.value2 = draftValue2;
      runtime.data.grid.filters = (runtime.data.grid.filters || []).filter((item) => item.column !== selectedColumn);
      clearTimeout(runtime.data.grid.filterTimer);
      runtime.data.grid.filters.push(filter);
      runtime.data.grid.page = 0;
      runtime.data.grid.filteredTotal = null;
      runtime.data.grid.filterSignature = "";
      closeDataFilterPopover();
      runtime.data.grid.loading = true;
      if (runtime.data.mode === "browse") renderDataBrowse();
      loadDataRows();
    }
    function remove() {
      clearTimeout(runtime.data.grid.filterTimer);
      runtime.data.grid.filters = (runtime.data.grid.filters || []).filter((item) => item.column !== selectedColumn);
      runtime.data.grid.page = 0;
      runtime.data.grid.filteredTotal = null;
      runtime.data.grid.filterSignature = "";
      closeDataFilterPopover();
      runtime.data.grid.loading = true;
      if (runtime.data.mode === "browse") renderDataBrowse();
      loadDataRows();
    }
    function syncColumn() {
      selectedColumn = columnSelect.value;
      draftType = dataFilterType(selection, selectedColumn);
      syncFilterState();
      renderOperator();
      removeBtn.disabled = !existingFor(selectedColumn);
      pop.querySelector(".data-filter-pop-col").textContent = selectedColumn;
      pop.querySelector(".data-filter-pop-col").setAttribute("data-no-i18n", "true");
    }
    columnSelect.addEventListener("change", syncColumn);
    opSelect.addEventListener("change", renderValueArea);
    removeBtn.addEventListener("click", remove);
    pop.querySelector("[data-df-close]").addEventListener("click", closeDataFilterPopover);
    pop.querySelector("[data-df-cancel]").addEventListener("click", closeDataFilterPopover);
    pop.querySelector("[data-df-apply]").addEventListener("click", apply);
    pop.addEventListener("keydown", (event) => {
      if (event.key === "Escape") { event.preventDefault(); closeDataFilterPopover(); }
    });
    dataFilterPopCleanup = () => {
      comboRequest++;
      closeCombo();
      comboCache.clear();
    };
    syncColumn();
    const rect = anchor ? anchor.getBoundingClientRect() : null;
    const width = pop.offsetWidth || 370;
    const height = pop.offsetHeight || 300;
    let left = rect ? rect.left : (window.innerWidth - width) / 2;
    let top = rect ? rect.bottom + 6 : (window.innerHeight - height) / 2;
    if (left + width > window.innerWidth - 8) left = window.innerWidth - width - 8;
    if (left < 8) left = 8;
    if (top + height > window.innerHeight - 8) top = Math.max(8, (rect ? rect.top : window.innerHeight / 2) - height - 6);
    pop.style.left = Math.round(left) + "px";
    pop.style.top = Math.round(top) + "px";
    const focusTarget = pop.querySelector("[data-df-v1]") || opSelect;
    if (focusTarget) setTimeout(() => focusTarget.focus(), 30);
  }
  function dataOpenSQLPreview() {
    const selection = dataFindTable(runtime.data.grid.key);
    if (!selection) { toast("Choose a table first", "error"); return; }
    const source = deepFind(state.sources, selection.db.sourceId);
    if (!source) { toast("This database is no longer in the workspace", "error"); return; }
    const options = { includePaging: false, explicitColumns: false };
    const modal = openModal({
      title: "Query from filtered view",
      subtitle: "Review and edit the generated SELECT, then open it as a new saved query. The existing query is not changed.",
      wide: true,
    });
    const pagingSupported = source.kind !== "access";
    modal.body.innerHTML =
      '<div class="data-sql-options">' +
        '<label class="s-chip"><input type="checkbox" class="s-checkbox" id="dataSqlPaging"' + (pagingSupported ? "" : " disabled") + '> Include current page</label>' +
        '<label class="s-chip"><input type="checkbox" class="s-checkbox" id="dataSqlColumns"> List columns explicitly</label>' +
        '<span class="grow"></span><span class="s-muted">' + dataActiveFilterCount() + " " + pluralWord(dataActiveFilterCount(), "filter") + "</span>" +
      "</div>" +
      '<textarea class="data-sql-textarea" id="dataSqlPreview" spellcheck="false" aria-label="Generated SQL"></textarea>' +
      '<div class="modal-note">Filters, match mode and sort order are applied. Paging is optional so the query can return the full filtered set. Nothing runs until you press Run in SQL Editor.</div>';
    const textarea = $("dataSqlPreview");
    const paging = $("dataSqlPaging");
    const explicit = $("dataSqlColumns");
    function refresh() {
      options.includePaging = !!(paging && paging.checked);
      options.explicitColumns = !!(explicit && explicit.checked);
      textarea.value = dataBuildSelectSQL(selection, options);
    }
    refresh();
    if (paging) paging.addEventListener("change", refresh);
    if (explicit) explicit.addEventListener("change", refresh);
    setModalFoot(modal, [
      { label: "Cancel", onClick: () => modal.close() },
      { label: "Copy SQL", icon: "copy", onClick: () => copyText(textarea.value) },
      { label: "Open as query", primary: true, icon: "sql", onClick: () => {
        const sql = textarea.value.trim();
        if (!sql) { toast("The generated query is empty", "error"); return; }
        const filterSuffix = dataHasFilters() ? " · filtered" : "";
        const query = {
          id: uid("q"),
          name: (selection.table.name + filterSuffix).slice(0, 90),
          sourceId: source.id,
          sql: sql,
          createdAt: new Date().toISOString(),
          updatedAt: new Date().toISOString(),
          history: [],
        };
        state.queries.push(query);
        const changedSource = runtime.activeSourceId !== source.id;
        runtime.activeSourceId = source.id;
        if (changedSource) {
          updateTopbar(source);
          renderSources();
          renderSchemaTree();
        }
        runtime.activeQueryId = query.id;
        setSQLText(sql);
        runtime.sql.dirty = false;
        modal.close();
        activateTab("sql");
        renderSQLView();
        markDirty();
        toast("Query created from filtered view", "ok", 3200);
      } },
    ]);
    setTimeout(() => {
      if (!textarea) return;
      textarea.focus();
      try { textarea.setSelectionRange(0, 0); textarea.scrollTop = 0; } catch (err) {}
    }, 40);
  }
  function dataHandleAction(action, el) {
    if (!action) return;
    if (action === "retry-catalog" || action === "refresh-catalog") { loadDataCatalog({ force: true }); return; }
    if (action === "load-demo") { loadDemo(); return; }
    if (action === "add-source") { openSourceModal(); return; }
    if (action === "reload-table") {
      runtime.data.grid.filterSignature = "";
      runtime.data.grid.loading = true;
      renderDataBrowse();
      loadDataRows();
      return;
    }
    if (action === "export-csv") { dataExportCSV(); return; }
    if (action === "add-filter") { openDataFilterPopover(el, null); return; }
    if (action === "clear-filters") {
      const grid = runtime.data.grid;
      clearTimeout(grid.filterTimer);
      grid.filter = "";
      grid.filters = [];
      grid.page = 0;
      grid.filteredTotal = null;
      grid.filterSignature = "";
      grid.loading = true;
      renderDataBrowse();
      loadDataRows();
      return;
    }
    if (action === "sql-preview") { dataOpenSQLPreview(); return; }
    if (action === "open-sql") { dataOpenSQL(el.dataset.key || runtime.data.selected); return; }
    if (action === "open-rel") {
      runtime.data.mode = "relationships";
      runtime.data.rel.selected = { type: "table", key: runtime.data.selected };
      runtime.data.rel.fitPending = true;
      renderDataView();
      setTimeout(() => { if (runtime.data.selected) focusRelNode(runtime.data.selected); }, 60);
      return;
    }
    if (action === "view-table") { dataViewTable(el.dataset.key); return; }
    if (action === "select-rel") {
      runtime.data.rel.selected = { type: "relationship", id: el.dataset.relId };
      renderRelInspector();
      applyEdgeHighlight(el.dataset.relId);
      return;
    }
    if (action === "swap-rel-direction") {
      setRelOrientation(dataRelOrientation() === "oneToMany" ? "manyToOne" : "oneToMany");
      return;
    }
    if (action === "first-page") { dataSetPage(0); return; }
    if (action === "prev-page") { dataSetPage(runtime.data.grid.page - 1); return; }
    if (action === "next-page") { dataSetPage(runtime.data.grid.page + 1); return; }
    if (action === "last-page") {
      const selection = dataFindTable(runtime.data.grid.key);
      if (selection) dataSetPage(dataPageCount(selection) - 1);
      return;
    }
    if (action === "fit-map") { fitRelationshipMap(); }
  }
  // __STUDIO_APPEND__

  // ---------------------------------------------------------------------------
  // Shell events / open-close
  // ---------------------------------------------------------------------------
  let shellBuilt = false;
  function initStudio() {
    if (shellBuilt) return;
    buildShell();
    shellBuilt = true;
    // Translate the hidden shell immediately; the observer only runs while
    // Data Studio (or one of its dialogs) is open.
    if (window.StudioI18N) window.StudioI18N.apply();
    bindRail();
    bindShell();
    bindSourceEvents();
    bindDataEvents();
    bindSQLEvents();
    bindPivotEvents();
    bindChartEvents();
    bindDashboardEvents();
    bindAnalysisEvents();
    bindAutomationEvents();
    bindAIEvents();
    bindStudioGlobals();
    if (state.settings.aiModel) {
      const sel = $("aiModelSelect");
      if (sel) sel.value = state.settings.aiModel;
    }
    updateRailActive();
    setInterval(checkAutomationSchedules, 30000);
    maybeRestoreOpenFromHash();
  }
  function bindRail() {
    const railExplorer = $("railExplorer");
    const railStudio = $("railStudio");
    railExplorer.addEventListener("click", () => {
      if (isStudioOpen()) {
        closeStudio();
        showExplorer();
      } else {
        const fileExplorer = $("fileExplorer");
        if (fileExplorer) {
          if (fileExplorer.classList.contains("hidden")) showExplorer();
          else fileExplorer.classList.add("hidden");
        }
      }
      updateRailActive();
    });
    // Like the Explorer icon, the active Data Studio rail icon toggles the left panel.
    railStudio.addEventListener("click", () => {
      if (isStudioOpen()) toggleSidebar();
      else openStudio();
      updateRailActive();
    });
  }
  function showExplorer() {
    const fileExplorer = $("fileExplorer");
    if (fileExplorer) fileExplorer.classList.remove("hidden");
  }
  function isStudioOpen() {
    const el = $("dataStudio");
    return !!el && !el.hidden;
  }
  function openStudio() {
    const el = $("dataStudio");
    if (!el) return;
    el.hidden = false;
    document.body.classList.add("studio-open");
    applyAIWidthPreference();
    updateRailActive();
    if (window.StudioI18N) window.StudioI18N.start();
    loadWorkspaceState(false).then(() => {
      if (!runtime.loaded) return;
      if (!state.sources.length && runtime.folder && !runtime.filesScanned) scanWorkspaceFiles();
      renderAll();
      requestAnimationFrame(() => { applyAIWidthPreference(); redrawVisibleCharts(); });
      setTimeout(() => {
        const editor = $("sqlEditor");
        if (editor && (runtime.activeTab === "sql")) editor.focus();
      }, 80);
    });
  }
  function closeStudio(silent) {
    const el = $("dataStudio");
    if (!el || el.hidden) return;
    closeDataFilterPopover();
    const wasDemo = runtime.demoMode;
    if (wasDemo) {
      runtime.demoMode = false;
      runtime.demoMeta = null;
      runtime.loaded = false;
      runtime.dirty = false;
      setDemoUI(false);
    }
    closeAllModals();
    closeMenu();
    runtime.dashboardPresent = false;
    el.classList.remove("studio-presenting");
    document.body.classList.remove("studio-presenting");
    el.hidden = true;
    document.body.classList.remove("studio-open");
    const sidebar = $("studioSidebar");
    if (sidebar) sidebar.classList.remove("mobile-open");
    if (window.StudioI18N) window.StudioI18N.stop();
    // Only persist a hydrated workspace; saving before the first load (or during a demo
    // restore) would overwrite the user's saved state with empty/demo data.
    if (!silent && !wasDemo && runtime.loaded && !runtime.restoring) saveStudioState(true).catch(() => {});
    updateRailActive();
    if (!silent) {
      const input = $("input");
      if (input) input.focus();
    }
  }
  function sidebarCollapsed() {
    const sidebar = $("studioSidebar");
    if (!sidebar) return false;
    if (window.innerWidth <= 920) return !sidebar.classList.contains("mobile-open");
    return sidebar.classList.contains("collapsed");
  }
  function updateRailActive() {
    const open = isStudioOpen();
    const studio = $("railStudio");
    const explorer = $("railExplorer");
    if (studio) {
      studio.classList.toggle("active", open);
      if (open) studio.setAttribute("aria-expanded", sidebarCollapsed() ? "false" : "true");
      else studio.removeAttribute("aria-expanded");
    }
    if (explorer) explorer.classList.toggle("active", !open && !$("fileExplorer").classList.contains("hidden"));
  }
  function maybeRestoreOpenFromHash() {
    if (location.hash === "#studio" || (new URLSearchParams(location.search)).get("studio") === "1") {
      openStudio();
    }
  }
  function bindStudioGlobals() {
    $("studioDemoBtn").addEventListener("click", () => loadDemo());
    $("studioDemoExit").addEventListener("click", () => exitDemo());
    $("studioDemoAsk").addEventListener("click", askDemoAI);
    $("studioRefreshAll").addEventListener("click", refreshActiveView);
    $("studioAIHeaderBtn").addEventListener("click", toggleAI);
    $("studioShortcutsBtn").addEventListener("click", showShortcutsModal);
    $("studioAddSource").addEventListener("click", () => openSourceModal());
    $("studioRefreshSidebar").addEventListener("click", refreshSources);
    $("studioScanFiles").addEventListener("click", scanWorkspaceFiles);
    $("studioSchemaRefresh").addEventListener("click", () => {
      const source = activeSource();
      if (source) ensureSchema(source, true).then(() => { renderSchemaTree(); toast("Schema refreshed"); }).catch((e) => toast(e.message, "error"));
    });
    $("studioSourceSearch").addEventListener("input", () => { renderSources(); renderSchemaTree(); });
    $("studioTabs").addEventListener("click", (e) => {
      const btn = e.target.closest("[data-tab]");
      if (btn) activateTab(btn.dataset.tab);
    });
    document.addEventListener("click", (e) => {
      if (runtime.menuEl && Date.now() - (runtime.menuOpenedAt || 0) > 80
        && !e.target.closest(".studio-menu")
        && !e.target.closest("[data-widget-menu], #sqlMoreBtn, #pivotMoreBtn, #chartMoreBtn, #analysisMoreBtn, .studio-source-menu")) {
        closeMenu();
      }
      if (dataFilterPop && !e.target.closest(".data-filter-pop")
        && !e.target.closest("[data-filter-col], [data-filter-chip], [data-data-action='add-filter']")) {
        closeDataFilterPopover();
      }
      const sidebar = $("studioSidebar");
      if (sidebar && window.innerWidth <= 920 && sidebar.classList.contains("mobile-open")
        && !e.target.closest("#studioSidebar") && !e.target.closest("#railStudio")) {
        sidebar.classList.remove("mobile-open");
        updateRailActive();
      }
    });
    // Sidebar resize.
    setupSidebarResizer();
    // Data Agent (right panel) resize.
    setupAIResizer();
    // Theme observer keeps chart colors in sync with the app theme.
    new MutationObserver(() => { redrawVisibleCharts(); }).observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    // The legacy folder button also toggles the explorer; keep the rail indicator in sync.
    const fileExplorerEl = $("fileExplorer");
    if (fileExplorerEl) new MutationObserver(() => updateRailActive()).observe(fileExplorerEl, { attributes: true, attributeFilter: ["class"] });
    // The activity-rail Studio icon is the panel toggle; keep its expanded state accurate
    // when the layout switches between the docked and drawer sidebar.
    window.addEventListener("resize", () => { if (isStudioOpen()) updateRailActive(); });
    // Escape handling.
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && isStudioOpen()) {
        if (dataFilterPop) { e.preventDefault(); closeDataFilterPopover(); return; }
        if (runtime.modals.length) { e.preventDefault(); closeTopModal(); return; }
        if (runtime.menuEl) { e.preventDefault(); closeMenu(); return; }
        if ($("sqlAutocomplete") && !$("sqlAutocomplete").hidden) { $("sqlAutocomplete").hidden = true; return; }
        e.preventDefault();
        closeStudio();
      }
      if (e.key === "s" && (e.metaKey || e.ctrlKey) && isStudioOpen() && !e.shiftKey) {
        if (["INPUT", "TEXTAREA", "SELECT"].includes((document.activeElement || {}).tagName)) {
          // Let native save behavior fall through only for non-studio inputs.
        }
        e.preventDefault();
        saveWithToast("Data Studio");
      }
      if (e.key.toLowerCase() === "d" && e.shiftKey && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        if (isStudioOpen()) closeStudio(); else openStudio();
      }
      if (e.key.toLowerCase() === "k" && (e.metaKey || e.ctrlKey) && isStudioOpen()) {
        e.preventDefault();
        openCommandPalette();
      }
    }, true);
    window.addEventListener("beforeunload", () => {
      if (runtime.demoMode) return;
      if (isStudioOpen() && runtime.dirty) {
        try {
          const data = JSON.stringify({ folder: runtime.folder, state: serializeState() });
          navigator.sendBeacon("/api/studio/state", new Blob([data], { type: "application/json" }));
        } catch (err) {}
      }
    });
    // Drag and drop data files.
    let dragDepth = 0;
    document.addEventListener("dragenter", (e) => {
      if (!isStudioOpen()) return;
      if (!(e.dataTransfer && Array.from(e.dataTransfer.types || []).includes("Files"))) return;
      dragDepth++;
      $("studioDropVeil").classList.add("show");
    });
    document.addEventListener("dragleave", () => {
      dragDepth = Math.max(0, dragDepth - 1);
      if (!dragDepth) $("studioDropVeil").classList.remove("show");
    });
    document.addEventListener("dragover", (e) => {
      if (isStudioOpen() && e.dataTransfer && Array.from(e.dataTransfer.types || []).includes("Files")) {
        e.preventDefault();
      }
    });
    document.addEventListener("drop", (e) => {
      if (!isStudioOpen()) return;
      if (!e.dataTransfer || !e.dataTransfer.files || !e.dataTransfer.files.length) return;
      e.preventDefault();
      dragDepth = 0;
      $("studioDropVeil").classList.remove("show");
      handleDroppedFiles(Array.from(e.dataTransfer.files));
    });
  }
  function toggleSidebar() {
    const sidebar = $("studioSidebar");
    const resizer = $("studioSideResizer");
    if (!sidebar) return;
    if (window.innerWidth <= 920) {
      sidebar.classList.remove("collapsed");
      sidebar.classList.toggle("mobile-open");
      if (resizer) resizer.hidden = true;
      updateRailActive();
      return;
    }
    const collapsed = sidebar.classList.toggle("collapsed");
    if (resizer) resizer.hidden = collapsed;
    try { localStorage.setItem("kf-studio-sidebar-collapsed", collapsed ? "1" : "0"); } catch (e) {}
    updateRailActive();
  }
  function setupSidebarResizer() {
    const resizer = $("studioSideResizer");
    const sidebar = $("studioSidebar");
    if (!resizer || !sidebar) return;
    try {
      const collapsed = localStorage.getItem("kf-studio-sidebar-collapsed") === "1";
      if (collapsed) { sidebar.classList.add("collapsed"); resizer.hidden = true; }
      const width = parseInt(localStorage.getItem("kf-studio-sidebar-width") || "", 10);
      if (width >= 210 && width <= 380) sidebar.style.width = width + "px";
    } catch (e) {}
    resizer.addEventListener("mousedown", (e) => {
      e.preventDefault();
      resizer.classList.add("active");
      const startX = e.clientX;
      const startW = sidebar.getBoundingClientRect().width;
      const move = (ev) => {
        const w = clamp(Math.round(startW + ev.clientX - startX), 210, 380);
        sidebar.style.width = w + "px";
      };
      const up = () => {
        document.removeEventListener("mousemove", move);
        document.removeEventListener("mouseup", up);
        resizer.classList.remove("active");
        try { localStorage.setItem("kf-studio-sidebar-width", String(parseInt(sidebar.style.width, 10))); } catch (err) {}
        redrawVisibleCharts();
      };
      document.addEventListener("mousemove", move);
      document.addEventListener("mouseup", up);
    });
  }

  // ---------------------------------------------------------------------------
  // Data Agent (right panel) width resizer
  // ---------------------------------------------------------------------------
  const AI_WIDTH_KEY = "kf-studio-ai-width";
  let aiWidthPreference = null;

  function aiPanelWidthLimits(totalWidth, resizerWidth, viewportWidth) {
    // Desktop: keep the main workspace usable (at least 320px) and cap the agent at 760px.
    // Narrow layouts render the agent as an overlay, so it may cover all but a slim edge.
    if (viewportWidth <= 920) {
      const max = Math.max(200, Math.round(totalWidth - 16));
      return { min: Math.min(260, max), max: max };
    }
    const min = 260;
    const max = Math.max(min, Math.min(760, Math.round(totalWidth - 320 - (resizerWidth || 5))));
    return { min: min, max: max };
  }
  function aiPanelBounds() {
    const body = $("studioMainBody");
    const resizer = $("studioAiResizer");
    const total = body ? body.getBoundingClientRect().width : 0;
    const gutter = resizer ? (resizer.getBoundingClientRect().width || 5) : 5;
    return aiPanelWidthLimits(total, gutter, window.innerWidth);
  }
  function clampAIWidth(width) {
    const bounds = aiPanelBounds();
    return clamp(Math.round(Number(width) || 0), bounds.min, bounds.max);
  }
  function syncAIResizerUI() {
    const shell = $("dataStudio"), body = $("studioMainBody");
    const panel = $("studioAiPanel"), resizer = $("studioAiResizer");
    if (!shell || !body || !panel || !resizer) return;
    const collapsed = body.classList.contains("ai-collapsed");
    resizer.hidden = collapsed;
    if (shell.hidden || collapsed) return;
    const bounds = aiPanelBounds();
    const actual = Math.round(panel.getBoundingClientRect().width);
    shell.style.setProperty("--studio-ai-current-w", actual + "px");
    resizer.setAttribute("aria-valuemin", String(bounds.min));
    resizer.setAttribute("aria-valuemax", String(bounds.max));
    resizer.setAttribute("aria-valuenow", String(clamp(actual, bounds.min, bounds.max)));
    resizer.setAttribute("aria-valuetext", actual + " px");
  }
  function applyAIWidthPreference() {
    const shell = $("dataStudio"), panel = $("studioAiPanel");
    if (!shell || !panel) return;
    if (aiWidthPreference == null) {
      panel.style.width = "";
      if (!shell.hidden) {
        const bounds = aiPanelBounds();
        const actual = panel.getBoundingClientRect().width;
        if (actual > bounds.max) panel.style.width = bounds.max + "px";
        else if (actual < bounds.min) panel.style.width = bounds.min + "px";
      }
    } else {
      panel.style.width = Math.max(0, Math.round(shell.hidden ? aiWidthPreference : clampAIWidth(aiWidthPreference))) + "px";
    }
    syncAIResizerUI();
  }
  function setAIWidth(width, persist) {
    const panel = $("studioAiPanel");
    if (!panel) return;
    const value = clampAIWidth(width);
    aiWidthPreference = value;
    panel.style.width = value + "px";
    if (persist) {
      try { localStorage.setItem(AI_WIDTH_KEY, String(value)); } catch (err) {}
    }
    syncAIResizerUI();
  }
  function setupAIResizer() {
    const resizer = $("studioAiResizer"), panel = $("studioAiPanel"), shell = $("dataStudio");
    if (!resizer || !panel || !shell) return;
    try {
      const saved = parseInt(localStorage.getItem(AI_WIDTH_KEY) || "", 10);
      if (Number.isFinite(saved) && saved >= 200 && saved <= 1200) aiWidthPreference = saved;
    } catch (err) {}

    let drag = null;
    const finishDrag = (ev) => {
      if (!drag) return;
      const current = drag;
      if (ev && ev.pointerId !== undefined && ev.pointerId !== current.pointerId) return;
      if (current.raf) { cancelAnimationFrame(current.raf); current.raf = 0; }
      if (current.pendingWidth != null) {
        current.lastWidth = current.pendingWidth;
        current.pendingWidth = null;
        panel.style.width = current.lastWidth + "px";
        shell.style.setProperty("--studio-ai-current-w", current.lastWidth + "px");
      }
      drag = null;
      resizer.removeEventListener("pointermove", current.move);
      resizer.removeEventListener("pointerup", current.up);
      resizer.removeEventListener("pointercancel", current.up);
      resizer.removeEventListener("lostpointercapture", current.up);
      try { resizer.releasePointerCapture(current.pointerId); } catch (err) {}
      resizer.classList.remove("active");
      document.body.classList.remove("studio-ai-resizing");
      if (current.moved) {
        aiWidthPreference = current.lastWidth;
        try { localStorage.setItem(AI_WIDTH_KEY, String(aiWidthPreference)); } catch (err) {}
        redrawVisibleCharts();
      }
      syncAIResizerUI();
    };

    resizer.addEventListener("pointerdown", (e) => {
      if (drag || (e.button !== undefined && e.button !== 0)) return;
      e.preventDefault();
      const startX = e.clientX;
      const startWidth = panel.getBoundingClientRect().width;
      const bounds = aiPanelBounds();
      const current = {
        pointerId: e.pointerId, startX, startWidth, bounds, lastWidth: startWidth,
        pendingWidth: null, raf: 0, moved: false, move: null, up: finishDrag,
      };
      drag = current;
      resizer.classList.add("active");
      document.body.classList.add("studio-ai-resizing");
      try { resizer.setPointerCapture(e.pointerId); } catch (err) {}

      // Keep the drag on the compositor-friendly path: compute from bounds captured at
      // pointerdown, paint width once per animation frame, and do not read layout or touch
      // localStorage inside pointermove. syncAIResizerUI() (which measures the DOM) runs only
      // after the gesture ends; the mobile fixed handle follows --studio-ai-current-w.
      const move = (ev) => {
        if (drag !== current || ev.pointerId !== current.pointerId) return;
        if (!current.moved && Math.abs(ev.clientX - startX) < 2) return;
        const next = clamp(Math.round(startWidth + (startX - ev.clientX)), bounds.min, bounds.max);
        if (next === current.lastWidth) {
          current.pendingWidth = null;
          if (current.raf) { cancelAnimationFrame(current.raf); current.raf = 0; }
          return;
        }
        current.moved = true;
        current.pendingWidth = next;
        if (!current.raf) {
          current.raf = requestAnimationFrame(() => {
            current.raf = 0;
            if (drag !== current || current.pendingWidth == null) return;
            const value = current.pendingWidth;
            current.pendingWidth = null;
            current.lastWidth = value;
            aiWidthPreference = value;
            panel.style.width = value + "px";
            shell.style.setProperty("--studio-ai-current-w", value + "px");
            resizer.setAttribute("aria-valuemin", String(bounds.min));
            resizer.setAttribute("aria-valuemax", String(bounds.max));
            resizer.setAttribute("aria-valuenow", String(value));
            resizer.setAttribute("aria-valuetext", value + " px");
          });
        }
      };
      current.move = move;
      resizer.addEventListener("pointermove", move);
      resizer.addEventListener("pointerup", current.up);
      resizer.addEventListener("pointercancel", current.up);
      resizer.addEventListener("lostpointercapture", current.up);
    });

    resizer.addEventListener("keydown", (e) => {
      const bounds = aiPanelBounds();
      const current = Math.round(panel.getBoundingClientRect().width);
      const step = e.shiftKey ? 48 : 16;
      let next = null;
      if (e.key === "ArrowLeft") next = current + step;   // separator moves left -> agent widens
      else if (e.key === "ArrowRight") next = current - step;
      else if (e.key === "Home") next = bounds.min;
      else if (e.key === "End") next = bounds.max;
      if (next === null) return;
      e.preventDefault();
      setAIWidth(next, true);
      redrawVisibleCharts();
    });

    resizer.addEventListener("dblclick", (e) => {
      e.preventDefault();
      aiWidthPreference = null;
      try { localStorage.removeItem(AI_WIDTH_KEY); } catch (err) {}
      applyAIWidthPreference();
      redrawVisibleCharts();
    });

    window.addEventListener("resize", () => {
      if (!isStudioOpen()) return;
      applyAIWidthPreference();
      redrawVisibleCharts();
    });
    applyAIWidthPreference();
  }
  function activateTab(tab, options) {
    closeDataFilterPopover();
    if (!activeTabValid(tab)) tab = "sql";
    runtime.activeTab = tab;
    state.settings.activeTab = tab;
    const shell = $("dataStudio");
    if (shell) {
      shell.classList.toggle("data-tab", tab === "data");
      shell.classList.toggle("data-rel-mode", tab === "data" && runtime.data.mode === "relationships");
    }
    $$("#studioTabs .studio-tab").forEach((btn) => {
      const active = btn.dataset.tab === tab;
      btn.classList.toggle("active", active);
      btn.setAttribute("aria-selected", active ? "true" : "false");
    });
    $$("#studioViews .studio-view").forEach((view) => view.classList.toggle("active", view.dataset.view === tab));
    updateAIContext();
    if (!options || !options.skipRender) {
      if (tab === "sql") renderSQLView();
      if (tab === "data") {
        renderDataView();
        if (!runtime.data.loaded) loadDataCatalog();
        else if (runtime.data.catalog && !runtime.data.selected) dataEnsureSelection();
      }
      if (tab === "pivot") renderPivotView();
      if (tab === "chart") renderChartView();
      if (tab === "dashboard") renderDashboardView();
      if (tab === "analysis") renderAnalysisView();
      if (tab === "automation") renderAutomationView();
    }
    markDirtyQuiet();
  }
  function markDirtyQuiet() {
    // Changing the active tab is persisted, but it should not flash a "dirty" badge.
    if (runtime.demoMode) { setSaveStatus("demo"); return; }
    runtime.rev += 1;
    clearTimeout(runtime.saveTimer);
    runtime.saveTimer = setTimeout(() => { saveStudioState().catch(() => {}); }, 600);
  }
  function toggleAI() {
    const body = $("studioMainBody");
    const collapsed = body.classList.toggle("ai-collapsed");
    const resizer = $("studioAiResizer");
    if (resizer) resizer.hidden = collapsed;
    $("studioAIHeaderBtn").classList.toggle("active", !collapsed);
    try { localStorage.setItem("kf-studio-ai-open", collapsed ? "0" : "1"); } catch (e) {}
    if (!collapsed) {
      applyAIWidthPreference();
      renderAIPanel();
      setTimeout(() => { applyAIWidthPreference(); redrawVisibleCharts(); }, 60);
    } else {
      setTimeout(redrawVisibleCharts, 60);
    }
    markDirtyQuiet();
  }
  function refreshActiveView() {
    const tab = runtime.activeTab;
    if (tab === "sql") {
      if (activeQuery()) runSQL();
      else toast("Add a data source and write a query first");
    } else if (tab === "data") {
      loadDataCatalog({ force: true });
    } else if (tab === "pivot") {
      refreshPivotData(true);
    } else if (tab === "chart") {
      renderChartView({ refreshData: true });
    } else if (tab === "dashboard") {
      renderDashboardView({ refreshData: true });
    } else if (tab === "analysis") {
      renderAnalysisView();
    } else if (tab === "automation") {
      renderAutomationView();
    }
  }
  function openCommandPalette() {
    const modal = openModal({ title: "Command palette", subtitle: "Jump to a workspace or action", narrow: true });
    modal.body.innerHTML = '<input class="s-input" id="commandSearch" placeholder="Type a command…" autocomplete="off" spellcheck="false" style="width:100%;margin-bottom:8px"><div id="commandList" style="display:flex;flex-direction:column;gap:2px"></div>';
    const commands = [
      { label: "Open SQL Editor", icon: "sql", run: () => activateTab("sql") },
      { label: "Open Data Manager", icon: "diagram", run: () => activateTab("data") },
      { label: "Open relationship map", icon: "diagram", run: () => { activateTab("data"); setDataMode("relationships"); } },
      { label: "Open Pivot Table", icon: "pivot", run: () => activateTab("pivot") },
      { label: "Open Pivot Chart", icon: "chart", run: () => activateTab("chart") },
      { label: "Open Dashboard", icon: "dashboard", run: () => activateTab("dashboard") },
      { label: "Open Analysis", icon: "analysis", run: () => activateTab("analysis") },
      { label: "Open Automation", icon: "automation", run: () => activateTab("automation") },
      { label: "Add data source", icon: "plus", run: () => openSourceModal() },
      { label: "New SQL query", icon: "plus", run: () => { activateTab("sql"); newQuery(); } },
      { label: "New pivot table", icon: "plus", run: () => { activateTab("pivot"); newPivot(); } },
      { label: "New chart", icon: "plus", run: () => { activateTab("chart"); newChart(); } },
      { label: "New dashboard", icon: "plus", run: () => { activateTab("dashboard"); newDashboard(); } },
      { label: "New analysis", icon: "plus", run: () => openNewAnalysisModal() },
      { label: "Describe an automation", icon: "sparkle", run: () => openAutomationAIModal() },
      { label: "Load insurance demo", icon: "sparkle", run: () => loadDemo() },
      { label: "Load demo databases", icon: "database", run: () => loadDemo() },
      { label: "Save Data Studio", icon: "save", run: () => saveWithToast("Data Studio") },
      { label: "Close Data Studio", icon: "close", run: () => closeStudio() },
    ];
    const list = $("commandList");
    const input = $("commandSearch");
    let filtered = commands.slice();
    let index = 0;
    function render() {
      list.innerHTML = "";
      if (!filtered.length) { list.innerHTML = '<div class="s-muted" style="padding:10px">No commands found</div>'; return; }
      filtered.forEach((cmd, i) => {
        const btn = document.createElement("button");
        btn.type = "button";
        btn.className = "ac-item" + (i === index ? " active" : "");
        btn.style.width = "100%";
        btn.innerHTML = '<span class="ac-icon">' + icon(cmd.icon) + "</span><span class=\"ac-name\">" + esc(cmd.label) + "</span>";
        btn.addEventListener("click", () => { modal.close(); cmd.run(); });
        list.appendChild(btn);
      });
    }
    input.addEventListener("input", () => {
      const q = input.value.toLowerCase().trim();
      filtered = commands.filter((c) => c.label.toLowerCase().includes(q));
      index = 0;
      render();
    });
    input.addEventListener("keydown", (e) => {
      if (e.key === "ArrowDown") { e.preventDefault(); index = Math.min(filtered.length - 1, index + 1); render(); }
      if (e.key === "ArrowUp") { e.preventDefault(); index = Math.max(0, index - 1); render(); }
      if (e.key === "Enter" && filtered[index]) { e.preventDefault(); modal.close(); filtered[index].run(); }
    });
    render();
    setTimeout(() => input.focus(), 30);
  }
  function showShortcutsModal() {
    const rows = [
      ["Ctrl / ⌘ + Enter", "Run SQL query or send Data Agent prompt"],
      ["Ctrl / ⌘ + K", "Command palette"],
      ["Ctrl / ⌘ + S", "Save Data Studio"],
      ["Ctrl / ⌘ + Shift + D", "Toggle Data Studio"],
      ["Ctrl + Space", "SQL field autocomplete"],
      ["Esc", "Close modal, menu or Data Studio"],
    ];
    const modal = openModal({ title: "Data Studio shortcuts", narrow: true });
    modal.body.innerHTML = rows.map((r) => '<div style="display:flex;align-items:center;gap:12px;padding:8px 0;border-bottom:1px solid var(--border)"><span style="flex:1;font-size:11px;color:var(--text-1)">' + esc(r[1]) + '</span><span class="s-kbd">' + esc(r[0]) + "</span></div>").join("");
    setModalFoot(modal, [{ label: "Close", onClick: () => modal.close() }]);
  }

  function bindShell() {
    // Restore the Data Agent visibility for this browser session.
    const aiOpen = desiredAIOpen();
    $("studioMainBody").classList.toggle("ai-collapsed", !aiOpen);
    $("studioAIHeaderBtn").classList.toggle("active", aiOpen);
    applyAIWidthPreference();
  }
  function bindSourceEvents() {
    // Source cards, schema rows and workspace files are wired during render because they are
    // data-dependent. This hook exists for future global source interactions.
  }

  // Render the whole shell state.
  function renderAll() {
    updateWorkspaceChrome();
    renderSources();
    renderSchemaTree();
    renderWorkspaceFiles();
    activateTab(runtime.activeTab || "sql", { skipRender: true });
    if (runtime.activeTab === "sql") renderSQLView();
    if (runtime.activeTab === "data") {
      renderDataView();
      if (!runtime.data.loaded) loadDataCatalog();
    }
    if (runtime.activeTab === "pivot") renderPivotView();
    if (runtime.activeTab === "chart") renderChartView();
    if (runtime.activeTab === "dashboard") renderDashboardView();
    if (runtime.activeTab === "analysis") renderAnalysisView();
    if (runtime.activeTab === "automation") renderAutomationView();
    updateAIContext();
    renderAIPanel();
    const aiOpen = desiredAIOpen();
    $("studioMainBody").classList.toggle("ai-collapsed", !aiOpen);
    $("studioAIHeaderBtn").classList.toggle("active", aiOpen);
    applyAIWidthPreference();
    setSaveStatus("saved");
  }
  function desiredAIOpen() {
    let pref = null;
    try { pref = localStorage.getItem("kf-studio-ai-open"); } catch (e) {}
    if (pref != null) return pref !== "0";
    return state.settings.aiOpen !== false && window.innerWidth > 920;
  }

  // ---------------------------------------------------------------------------
  // Source explorer
  // ---------------------------------------------------------------------------
  function renderSources() {
    const list = $("studioSourceList");
    if (!list) return;
    const q = ($("studioSourceSearch") ? $("studioSourceSearch").value : "").toLowerCase().trim();
    const filtered = state.sources.filter((s) => !q || (s.name || "").toLowerCase().includes(q) || (s.path || "").toLowerCase().includes(q));
    $("studioSourceCount").textContent = String(state.sources.length);
    list.innerHTML = "";
    if (!filtered.length) {
      if (state.sources.length) {
        list.innerHTML = '<div class="studio-tree-empty">No matching sources.</div>';
      } else {
        list.innerHTML = '<div class="studio-tree-empty">No sources yet. Add a CSV, SQLite database or connect a warehouse.' +
          '<div class="studio-demo-card"><b>Try a complete example</b>' +
          '<span>Monthly insurance sales analysis with queries, pivots, charts, a dashboard, an AI report and an automation.</span>' +
          '<button type="button" class="s-btn small primary" id="studioDemoEmptyBtn">Load insurance demo</button></div></div>';
        const demoBtn = $("studioDemoEmptyBtn");
        if (demoBtn) demoBtn.addEventListener("click", () => loadDemo());
      }
      return;
    }
    filtered.forEach((source) => {
      const item = document.createElement("div");
      item.className = "studio-source" + (source.id === runtime.activeSourceId ? " active" : "");
      item.dataset.kind = source.kind;
      item.innerHTML = '<span class="studio-source-icon">' + sourceIcon(source.kind) + "</span>" +
        '<span class="studio-source-main"><span class="studio-source-name" data-no-i18n>' + esc(source.name) + "</span>" +
        '<span class="studio-source-meta"><span class="studio-source-dot ' + (source.status === "connected" ? "online" : source.status === "error" ? "error" : "") + '"></span>' +
        esc(kindLabel(source.kind)) + (source.tableCount ? " · " + source.tableCount + " " + pluralWord(source.tableCount, "object") : "") + "</span></span>" +
        '<button type="button" class="studio-source-menu" title="Source actions">' + icon("more") + "</button>";
      item.addEventListener("click", (e) => {
        if (e.target.closest(".studio-source-menu")) return;
        selectSource(source.id);
      });
      item.querySelector(".studio-source-menu").addEventListener("click", (e) => {
        e.stopPropagation();
        openSourceMenu(source, e.currentTarget);
      });
      list.appendChild(item);
    });
  }
  function selectSource(id) {
    const source = deepFind(state.sources, id);
    if (!source) return;
    runtime.activeSourceId = id;
    runtime.expandedSources.add(id);
    updateTopbar(source);
    renderSources();
    renderSchemaTree();
    ensureSchema(source, false).then(() => renderSchemaTree()).catch(() => {});
    const query = state.queries.filter((q) => q.sourceId === id).sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")))[0];
    if (query && runtime.activeTab === "sql") {
      runtime.activeQueryId = query.id;
      loadQueryIntoEditor(query);
    }
    updateAIContext();
    setStudioStatus("Source selected", source.tableCount ? source.tableCount + " " + pluralWord(source.tableCount, "object") : "");
    if (runtime.activeTab === "data" && runtime.data.catalog) {
      const db = dataDbById(id);
      const table = db && (db.tables || [])[0];
      if (table) {
        runtime.data.mode = "browse";
        dataSelectTable(dataTableKey(id, table));
      }
    }
    markDirtyQuiet();
  }
  async function refreshSources() {
    const source = activeSource();
    if (source) {
      await ensureSchema(source, true).catch((e) => toast(e.message, "error"));
      renderSchemaTree();
      invalidateDataCatalog();
      refreshDataManagerIfActive();
    }
    await scanWorkspaceFiles();
    toast("Sources refreshed", "ok", 1600);
  }
  function openSourceMenu(source, anchor) {
    openMenu(anchor, [
      { label: source.name, icon: source.kind === "file" ? "csv" : "database" },
      { sep: true },
      { label: "Refresh schema", icon: "refresh", onClick: () => ensureSchema(source, true).then(() => { renderSchemaTree(); toast("Schema refreshed", "ok"); }).catch((e) => toast(e.message, "error")) },
      { label: "Reconnect / edit…", icon: "link", onClick: () => openSourceModal(source) },
      { label: "Copy file path", icon: "copy", onClick: () => copyText(source.path || "") },
      { label: "Query this source", icon: "sql", onClick: () => { activateTab("sql"); newQuery(source); } },
      { label: "Browse tables", icon: "diagram", onClick: () => browseSourceData(source.id) },
      { sep: true },
      { label: "Remove source", icon: "trash", danger: true, onClick: () => removeSource(source) },
    ]);
  }
  async function removeSource(source) {
    const linked = state.queries.filter((q) => q.sourceId === source.id).length;
    const ok = await confirmStudio({
      title: "Remove data source?",
      message: '"' + source.name + '" will be removed from this workspace.',
      detail: linked ? linked + " saved quer" + (linked === 1 ? "y" : "ies") + " reference this source and will remain, but must be repointed to run." : "",
      confirmLabel: "Remove source",
      danger: true,
    });
    if (!ok) return;
    state.sources = state.sources.filter((s) => s.id !== source.id);
    runtime.schemas.delete(source.id);
    runtime.credentials.delete(source.id);
    invalidateDataCatalog();
    refreshDataManagerIfActive();
    if (runtime.activeSourceId === source.id) runtime.activeSourceId = state.sources[0] ? state.sources[0].id : null;
    updateWorkspaceChrome();
    renderSources();
    renderSchemaTree();
    renderSQLView();
    markDirty();
  }
  async function ensureSchema(source, force) {
    if (!source) return null;
    if (!force && runtime.schemas.has(source.id)) return runtime.schemas.get(source.id);
    if (!force && Array.isArray(source.tables) && source.tables.length) {
      const schema = { tables: source.tables, dialect: source.dialect, tableCount: source.tableCount || source.tables.length };
      if (source.kind === "file" || source.kind === "sqlite") source.status = "connected";
      runtime.schemas.set(source.id, schema);
      renderSchemaTree();
      return schema;
    }
    if (source._schemaPromise) return source._schemaPromise;
    source.status = "connecting";
    renderSources();
    const request = (async () => {
      try {
        const result = await postJSON("/api/studio/test", { source: sourcePayload(source) });
        source.tables = result.tables || [];
        source.dialect = result.dialect || source.dialect || kindLabel(source.kind);
        source.tableCount = result.tableCount || source.tables.length;
        source.serverVersion = result.serverVersion || "";
        source.latencyMs = result.latencyMs;
        source.status = "connected";
        source.lastConnectedAt = new Date().toISOString();
        source.warnings = result.warnings || [];
        if (!source.table && source.tables[0]) source.table = source.tables[0].name;
        runtime.schemas.set(source.id, result);
        updateTopbar(activeSource());
        renderSources();
        markDirtyQuiet();
        return result;
      } catch (err) {
        source.status = "error";
        source.error = err.message;
        renderSources();
        throw err;
      } finally {
        delete source._schemaPromise;
      }
    })();
    source._schemaPromise = request;
    return request;
  }
  function renderSchemaTree() {
    const tree = $("studioSchemaTree");
    if (!tree) return;
    const source = activeSource();
    let q = ($("studioSourceSearch") ? $("studioSourceSearch").value : "").toLowerCase().trim();
    if (q && source && (source.name || "").toLowerCase().includes(q)) q = "";
    if (!source) {
      tree.innerHTML = '<div class="studio-tree-empty">Select a source to browse its tables and columns.</div>';
      $("studioObjectCount").textContent = "0";
      return;
    }
    let schema = runtime.schemas.get(source.id);
    if (!schema && Array.isArray(source.tables) && source.tables.length) schema = { tables: source.tables };
    if (!schema) {
      tree.innerHTML = '<div class="studio-tree-empty"><span class="s-loading"><i></i> Loading schema…</span></div>';
      ensureSchema(source, false).then(() => renderSchemaTree()).catch((e) => {
        tree.innerHTML = '<div class="studio-tree-empty">Could not load schema.<br>' + esc(e.message) + '<br><button type="button" class="s-btn small" id="schemaRetry" style="margin-top:7px">Retry</button></div>';
        const retry = $("schemaRetry");
        if (retry) retry.addEventListener("click", () => ensureSchema(source, true).then(() => renderSchemaTree()).catch(() => {}));
      });
      $("studioObjectCount").textContent = "0";
      return;
    }
    const tables = (schema.tables || []).filter((t) => !q || (t.name || "").toLowerCase().includes(q) || (t.columns || []).some((c) => String(c.name).toLowerCase().includes(q)));
    $("studioObjectCount").textContent = String((schema.tables || []).length);
    tree.innerHTML = "";
    if (!tables.length) {
      tree.innerHTML = '<div class="studio-tree-empty">No tables or views found.</div>';
      return;
    }
    tables.forEach((table) => {
      const key = source.id + ":" + (table.schema || "") + "." + table.name;
      const expanded = runtime.expandedTables.has(key);
      const group = document.createElement("div");
      group.className = "studio-tree-group";
      const row = document.createElement("div");
      row.className = "studio-tree-table";
      row.title = tableDisplay(table) + " · double-click to query";
      row.innerHTML = '<span class="studio-tree-chevron">' + (expanded ? "▾" : "▸") + "</span>" +
        icon(table.type === "view" ? "eye" : "table") +
        '<span class="name" data-no-i18n>' + esc(table.name) + "</span>" +
        (table.rowCount != null ? '<span class="rows">' + fmtNumber(table.rowCount, "compact") + "</span>" : "") +
        '<button type="button" class="studio-iconbtn" title="Query table" style="width:20px;height:20px">' + icon("play") + "</button>";
      row.addEventListener("click", (e) => {
        if (e.target.closest(".studio-iconbtn")) return;
        if (expanded) runtime.expandedTables.delete(key);
        else runtime.expandedTables.add(key);
        renderSchemaTree();
      });
      row.addEventListener("dblclick", () => openTableQuery(table));
      row.querySelector(".studio-iconbtn").addEventListener("click", (e) => { e.stopPropagation(); openTableQuery(table); });
      group.appendChild(row);
      if (expanded) {
        const cols = document.createElement("div");
        cols.className = "studio-tree-columns";
        (table.columns || []).forEach((col) => {
          const colRow = document.createElement("div");
          colRow.className = "studio-tree-column";
          colRow.innerHTML = '<span class="col-name" data-no-i18n title="' + esc(col.name) + '">' + esc(col.name) + "</span>" +
            (col.pk ? '<span class="pk">PK</span>' : "") +
            '<span class="col-type">' + esc(col.type || "") + "</span>" +
            '<button type="button" class="col-action" title="Insert column into SQL">+</button>';
          colRow.querySelector(".col-action").addEventListener("click", (e) => { e.stopPropagation(); insertIntoSQL(quoteIdent(col.name, source)); });
          cols.appendChild(colRow);
        });
        if (!(table.columns || []).length) cols.innerHTML = '<div class="studio-tree-column">No columns returned</div>';
        group.appendChild(cols);
      }
      tree.appendChild(group);
    });
  }
  function openTableQuery(table) {
    const source = activeSource();
    if (!source) return;
    openTableQueryFor(source, table);
  }
  function insertIntoSQL(text) {
    if (runtime.activeTab !== "sql") activateTab("sql");
    const editor = $("sqlEditor");
    if (!editor) return;
    const start = editor.selectionStart || editor.value.length;
    const end = editor.selectionEnd || start;
    const before = editor.value.slice(0, start);
    const after = editor.value.slice(end);
    const separator = before && !/[\s(.,]$/.test(before) ? " " : "";
    editor.value = before + separator + text + after;
    const caret = start + separator.length + text.length;
    editor.focus();
    editor.setSelectionRange(caret, caret);
    syncSQLEditor();
  }

  // ---------------------------------------------------------------------------
  // Add/edit source modal
  // ---------------------------------------------------------------------------
  const SOURCE_TYPES = [
    { kind: "file", label: "Data file", desc: "CSV, TSV, TXT, JSON, XLSX", icon: "csv" },
    { kind: "sqlite", label: "SQLite", desc: ".db / .sqlite file", icon: "sqlite" },
    { kind: "sqlserver", label: "SQL Server", desc: "On-prem or Azure SQL", icon: "server" },
    { kind: "oracle", label: "Oracle", desc: "Oracle Database", icon: "database" },
    { kind: "access", label: "Access", desc: ".accdb / .mdb file", icon: "file" },
    { kind: "trino", label: "Trino", desc: "Federated warehouse", icon: "layers" },
    { kind: "postgres", label: "PostgreSQL", desc: "Postgres 12+", icon: "database" },
    { kind: "mysql", label: "MySQL", desc: "MySQL / MariaDB", icon: "database" },
  ];
  function openSourceModal(editing) {
    const isEdit = !!editing;
    let currentKind = editing ? editing.kind : "file";
    const modal = openModal({
      title: isEdit ? "Reconnect data source" : "Add a data source",
      subtitle: isEdit ? "Credentials are kept in memory only. Reconnect to run live queries." : "Connect a file, database or warehouse. Credentials never leave this machine.",
      wide: true,
    });
    modal.body.innerHTML = `
      <div class="source-type-grid" id="sourceTypeGrid">
        ${SOURCE_TYPES.map((t) => '<button type="button" class="source-type-card' + (t.kind === currentKind ? " active" : "") + '" data-kind="' + t.kind + '">' + icon(t.icon) + "<b>" + esc(t.label) + "</b><span>" + esc(t.desc) + "</span></button>").join("")}
      </div>
      <div id="sourceForm" class="source-form-section"></div>
      <div class="source-test-result" id="sourceTestResult" hidden></div>
    `;
    let tested = false;
    let testData = null;
    const footer = [];
    function collect() {
      const form = $("sourceForm");
      const val = (name) => {
        const el = form.querySelector('[name="' + name + '"]');
        return el ? el.value.trim() : "";
      };
      const checked = (name) => {
        const el = form.querySelector('[name="' + name + '"]');
        return el ? !!el.checked : false;
      };
      const base = {
        kind: currentKind,
        name: val("name") || (val("path") ? stripExt(baseName(val("path"))) : kindLabel(currentKind) + " source"),
      };
      if (currentKind === "file" || currentKind === "sqlite" || currentKind === "access") {
        base.path = val("path");
        if (currentKind === "file") {
          base.options = {
            delimiter: val("delimiter") || "auto",
            header: checked("header"),
            encoding: val("encoding") || "",
          };
        }
        if (currentKind === "access") {
          base.user = val("user");
          base.password = val("password");
        }
      } else {
        base.host = val("host");
        base.port = val("port");
        base.user = val("user");
        base.password = val("password");
        base.database = val("database");
        base.service = val("service");
        base.catalog = val("catalog");
        base.schema = val("schema");
        base.httpScheme = val("httpScheme") || "http";
        if (currentKind === "sqlserver") {
          base.encrypt = checked("encrypt");
          base.trustCertificate = checked("trustCertificate");
          base.odbcDriver = val("odbcDriver");
        }
        if (currentKind === "oracle") base.dsn = val("dsn");
      }
      if (isEdit && editing && editing.id) base.id = editing.id;
      return base;
    }
    function formMarkup() {
      const type = SOURCE_TYPES.find((t) => t.kind === currentKind) || SOURCE_TYPES[0];
      if (currentKind === "file" || currentKind === "sqlite" || currentKind === "access") {
        const fileLabel = currentKind === "sqlite" ? "SQLite file path" : currentKind === "access" ? "Access file path" : "Data file path";
        const placeholder = currentKind === "sqlite" ? "C:\\data\\analytics.sqlite" : currentKind === "access" ? "C:\\data\\sales.accdb" : "C:\\data\\sales.csv";
        return `
          <div class="s-form-field"><label>Source name</label><input class="s-input" name="name" value="${esc(editing ? editing.name : "")}" placeholder="${esc(type.label + " source")}"></div>
          <div class="s-form-field"><label>${esc(fileLabel)}</label>
            <div style="display:flex;gap:6px"><input class="s-input" name="path" value="${esc(editing ? editing.path || "" : "")}" placeholder="${esc(placeholder)}" spellcheck="false" style="flex:1"><button type="button" class="s-btn" id="sourceBrowse">${icon("folderOpen")}<span>Browse</span></button></div>
          </div>
          ${currentKind === "file" ? `
          <div class="source-form-section">
            <div class="s-form-row three">
              <div class="s-form-field"><label>Delimiter</label><select class="s-select" name="delimiter"><option value="auto" selected>Auto-detect</option><option value="comma">Comma</option><option value="tab">Tab</option><option value="semicolon">Semicolon</option><option value="pipe">Pipe</option></select></div>
              <div class="s-form-field"><label>Encoding</label><select class="s-select" name="encoding"><option value="">Auto-detect</option><option value="utf-8-sig">UTF-8</option><option value="cp1252">Windows-1252</option></select></div>
              <div class="s-form-field"><label>First row</label><label class="checkbox-line" style="margin-top:8px"><input type="checkbox" class="s-checkbox" name="header" checked> Header</label></div>
            </div>
            <div class="s-form-hint">Excel, JSON and Parquet are auto-detected from the file extension. Header and delimiter options apply to delimited text files.</div>
          </div>` : ""}
          ${currentKind === "access" ? `
          <div class="source-form-section"><div class="s-form-row"><div class="s-form-field"><label>User <span class="optional">optional</span></label><input class="s-input" name="user" value="${esc(editing ? editing.user || "" : "Admin")}"></div><div class="s-form-field"><label>Password <span class="optional">optional</span></label><input class="s-input" type="password" name="password" value=""></div></div></div>` : ""}
        `;
      }
      const portDefaults = { sqlserver: "1433", oracle: "1521", trino: "8080", postgres: "5432", mysql: "3306" };
      const hostLabel = currentKind === "oracle" ? "Host" : "Server / host";
      return `
        <div class="s-form-row">
          <div class="s-form-field"><label>Source name</label><input class="s-input" name="name" value="${esc(editing ? editing.name : "")}" placeholder="${esc(type.label + " warehouse")}"></div>
          <div class="s-form-field"><label>Port</label><input class="s-input" name="port" value="${esc(editing ? editing.port || "" : portDefaults[currentKind] || "")}" placeholder="${esc(portDefaults[currentKind] || "")}"></div>
        </div>
        <div class="s-form-row">
          <div class="s-form-field"><label>${esc(hostLabel)}</label><input class="s-input" name="host" value="${esc(editing ? editing.host || "" : "localhost")}" placeholder="localhost" spellcheck="false"></div>
          <div class="s-form-field"><label>${currentKind === "oracle" ? "Service name" : "Database"}</label><input class="s-input" name="${currentKind === "oracle" ? "service" : "database"}" value="${esc(editing ? (currentKind === "oracle" ? editing.service || "" : editing.database || "") : "")}" placeholder="${currentKind === "oracle" ? "ORCLPDB1" : currentKind === "trino" ? "hive" : "analytics"}"></div>
        </div>
        <div class="s-form-row">
          <div class="s-form-field"><label>User</label><input class="s-input" name="user" value="${esc(editing ? editing.user || "" : "")}" autocomplete="username"></div>
          <div class="s-form-field"><label>Password</label><input class="s-input" type="password" name="password" value="" autocomplete="current-password" placeholder="${isEdit ? "Re-enter password" : "Password"}"></div>
        </div>
        ${currentKind === "trino" ? `
        <div class="s-form-row">
          <div class="s-form-field"><label>Catalog</label><input class="s-input" name="catalog" value="${esc(editing ? editing.catalog || "hive" : "hive")}"></div>
          <div class="s-form-field"><label>Schema</label><input class="s-input" name="schema" value="${esc(editing ? editing.schema || "default" : "default")}"></div>
        </div>
        <div class="s-form-field"><label>Protocol</label><select class="s-select" name="httpScheme"><option value="http"${(!editing || editing.httpScheme !== "https") ? " selected" : ""}>HTTP</option><option value="https"${editing && editing.httpScheme === "https" ? " selected" : ""}>HTTPS</option></select></div>` : ""}
        ${currentKind === "oracle" ? '<div class="s-form-field"><label>Advanced DSN <span class="optional">optional</span></label><input class="s-input" name="dsn" value="' + esc(editing ? editing.dsn || "" : "") + '" placeholder="host:port/service"></div>' : ""}
        ${currentKind === "sqlserver" ? `
        <div class="source-form-section">
          <div class="s-form-row">
            <div class="s-form-field"><label>ODBC driver <span class="optional">auto</span></label><input class="s-input" name="odbcDriver" value="${esc(editing ? editing.odbcDriver || "" : "")}" placeholder="ODBC Driver 18 for SQL Server"></div>
            <div class="s-form-field"><label>Connection options</label><div style="display:flex;flex-direction:column;gap:5px;padding-top:5px"><label class="checkbox-line"><input type="checkbox" class="s-checkbox" name="encrypt" ${(!editing || editing.encrypt !== false) ? "checked" : ""}> Encrypt connection</label><label class="checkbox-line"><input type="checkbox" class="s-checkbox" name="trustCertificate" ${(!editing || editing.trustCertificate !== false) ? "checked" : ""}> Trust server certificate</label></div></div>
          </div>
          <div class="s-form-hint">Requires the optional connector pack: <code>pyodbc</code> and Microsoft ODBC Driver 18 for SQL Server. SQL Server 2019+ and Azure SQL are supported.</div>
        </div>` : ""}
        ${currentKind === "access" ? "" : ""}
        <div class="s-form-hint">${currentKind === "trino" ? "Requires <code>pip install trino</code>." : currentKind === "oracle" ? "Requires <code>pip install oracledb</code>. Thin mode needs no Oracle Client." : currentKind === "postgres" ? "Requires <code>pip install psycopg[binary]</code>." : currentKind === "mysql" ? "Requires <code>pip install pymysql</code>." : ""} Passwords are kept in memory for this session and are never written to disk.</div>
      `;
    }
    function renderForm() {
      $("sourceForm").innerHTML = formMarkup();
      tested = false;
      testData = null;
      const testResult = $("sourceTestResult");
      if (testResult) { testResult.hidden = true; testResult.className = "source-test-result"; }
      const browse = $("sourceBrowse");
      if (browse) browse.addEventListener("click", pickSourceFile);
      const form = $("sourceForm");
      form.addEventListener("input", () => { tested = false; });
      form.addEventListener("change", () => { tested = false; });
      updateFoot();
    }
    function updateFoot() {
      setModalFoot(modal, [
        { label: "Cancel", onClick: () => modal.close() },
        { label: "Test connection", icon: "play", onClick: (btn) => testConnection(btn) },
        { label: isEdit ? "Save & reconnect" : "Add source", primary: true, icon: "plus", onClick: (btn) => addOrUpdateSource(btn) },
      ]);
    }
    async function testConnection(btn) {
      const source = collect();
      if (btn) { btn.classList.add("loading"); btn.disabled = true; }
      const box = $("sourceTestResult");
      box.hidden = false; box.className = "source-test-result"; box.innerHTML = '<span class="s-loading"><i></i> Connecting and reading schema…</span>';
      try {
        const result = await postJSON("/api/studio/test", { source });
        testData = result; tested = true;
        box.className = "source-test-result ok";
        box.innerHTML = "<b>Connected successfully.</b> " + esc(String(result.tableCount || 0)) + " objects found · " + esc(String(result.latencyMs || 0)) + " ms" +
          (result.serverVersion ? '<div style="margin-top:4px;color:var(--text-2)">' + esc(String(result.serverVersion).slice(0, 240)) + "</div>" : "") +
          (result.warnings && result.warnings.length ? '<div style="margin-top:4px">' + esc(result.warnings.join(" ")) + "</div>" : "");
        return result;
      } catch (err) {
        tested = false; testData = null;
        box.className = "source-test-result error";
        box.innerHTML = "<b>Could not connect.</b><div style=\"margin-top:4px\">" + esc(err.message) + "</div>" +
          (err.kind === "driver_missing" ? '<div style="margin-top:6px;color:var(--text-2)">The base install intentionally ships without enterprise database drivers. Install the optional connector pack, then try again.</div>' : "");
        throw err;
      } finally {
        if (btn) { btn.classList.remove("loading"); btn.disabled = false; }
      }
    }
    async function addOrUpdateSource(btn) {
      const source = collect();
      if (!source.name) { toast("Give this source a name", "error"); return; }
      if ((source.kind === "file" || source.kind === "sqlite" || source.kind === "access") && !source.path) {
        toast("Choose a file first", "error"); return;
      }
      if (btn) { btn.classList.add("loading"); btn.disabled = true; }
      try {
        if (!tested || !testData) await testConnection(null);
        const result = testData;
        source.tables = (result.tables || []).slice(0, 260);
        source.tableCount = result.tableCount || source.tables.length;
        source.dialect = result.dialect || kindLabel(source.kind);
        source.serverVersion = result.serverVersion || "";
        source.latencyMs = result.latencyMs;
        source.status = "connected";
        source.lastConnectedAt = new Date().toISOString();
        source.warnings = result.warnings || [];
        if (!source.table && source.tables[0]) source.table = source.tables[0].name;
        source.updatedAt = new Date().toISOString();
        if (isEdit) {
          const existing = deepFind(state.sources, editing.id);
          const password = source.password;
          Object.assign(existing, source);
          if (password) runtime.credentials.set(existing.id, password);
          runtime.activeSourceId = existing.id;
        } else {
          source.id = uid("src");
          source.createdAt = new Date().toISOString();
          const password = source.password;
          delete source.password;
          state.sources.push(source);
          if (password) runtime.credentials.set(source.id, password);
          runtime.activeSourceId = source.id;
        }
        const finalSource = deepFind(state.sources, runtime.activeSourceId);
        runtime.schemas.set(finalSource.id, { tables: source.tables, dialect: source.dialect });
        invalidateDataCatalog();
        refreshDataManagerIfActive();
        modal.close();
        updateWorkspaceChrome();
        renderSources();
        renderSchemaTree();
        renderSQLView();
        updateAIContext();
        setStudioStatus(isEdit ? "Source reconnected" : "Source connected", source.tableCount + " " + pluralWord(source.tableCount, "object"));
        markDirty();
        toast(isEdit ? "Source reconnected" : "Source added", "ok");
      } catch (err) {
        // testConnection already displays the error in the modal.
      } finally {
        if (btn) { btn.classList.remove("loading"); btn.disabled = false; }
      }
    }
    async function pickSourceFile() {
      try {
        const response = await fetch("/api/studio/pick-file", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
        const result = await response.json();
        if (!response.ok || !result.ok) {
          if (result && result.cancelled) return;
          throw new Error((result && result.error) || "Could not open the file picker");
        }
        if (result.cancelled) return;
        const input = $("sourceForm").querySelector('[name="path"]');
        if (input) input.value = result.path;
        currentKind = ['db', 'sqlite', 'sqlite3', 'db3'].includes(result.ext) ? "sqlite" : currentKind;
        if (result.ext === "accdb" || result.ext === "mdb") currentKind = "access";
        renderForm();
        const newPath = $("sourceForm").querySelector('[name="path"]');
        if (newPath) newPath.value = result.path;
      } catch (err) {
        toast(err.message, "error");
      }
    }
    $("sourceTypeGrid").addEventListener("click", (e) => {
      const card = e.target.closest("[data-kind]");
      if (!card) return;
      currentKind = card.dataset.kind;
      $$("#sourceTypeGrid .source-type-card").forEach((c) => c.classList.toggle("active", c.dataset.kind === currentKind));
      renderForm();
    });
    renderForm();
    if (isEdit && editing) {
      // Prefill the fields that came from the saved source.
      setTimeout(() => {
        const form = $("sourceForm");
        if (!form) return;
        ["name", "host", "port", "database", "service", "catalog", "schema", "user", "httpScheme", "path"].forEach((name) => {
          const input = form.querySelector('[name="' + name + '"]');
          if (input && editing[name] != null) input.value = editing[name];
        });
      }, 0);
    }
  }

  // ---------------------------------------------------------------------------
  // Workspace file detection + import
  // ---------------------------------------------------------------------------
  async function scanWorkspaceFiles() {
    if (!runtime.folder) {
      runtime.files = [];
      renderWorkspaceFiles();
      return;
    }
    const section = $("studioWorkspaceFiles");
    if (section) section.innerHTML = '<div class="studio-tree-empty"><span class="s-loading"><i></i> Scanning…</span></div>';
    try {
      const result = await postJSON("/api/studio/scan", { folder: runtime.folder });
      runtime.files = result.files || [];
      runtime.filesScanned = true;
      renderWorkspaceFiles();
    } catch (err) {
      runtime.files = [];
      renderWorkspaceFiles();
    }
  }
  function renderWorkspaceFiles() {
    const list = $("studioWorkspaceFiles");
    if (!list) return;
    const knownPaths = new Set(state.sources.map((s) => (s.path || "").toLowerCase()));
    const files = (runtime.files || []).filter((f) => !knownPaths.has((f.path || "").toLowerCase()));
    list.innerHTML = "";
    if (!runtime.folder) {
      list.innerHTML = '<div class="studio-tree-empty">Choose a working folder to discover data files automatically.</div>';
      return;
    }
    if (!runtime.filesScanned) {
      list.innerHTML = '<div class="studio-tree-empty"><button type="button" class="s-btn small" id="studioScanNow">' + icon("search") + "<span>Scan workspace</span></button></div>";
      const btn = $("studioScanNow");
      if (btn) btn.addEventListener("click", scanWorkspaceFiles);
      return;
    }
    if (!files.length) {
      list.innerHTML = '<div class="studio-tree-empty">No unconnected data files in this workspace.</div>';
      return;
    }
    files.slice(0, 30).forEach((file) => {
      const row = document.createElement("div");
      row.className = "studio-file";
      row.title = file.relativePath;
      row.innerHTML = icon(file.kind === "sqlite" ? "sqlite" : "csv") + '<span class="name" data-no-i18n>' + esc(file.relativePath) + '</span><span class="add">Add</span>';
      row.addEventListener("click", () => addWorkspaceFile(file));
      list.appendChild(row);
    });
    if (files.length > 30) {
      const more = document.createElement("div");
      more.className = "studio-tree-empty";
      more.textContent = "+" + (files.length - 30) + " more files";
      list.appendChild(more);
    }
  }
  async function addWorkspaceFile(file) {
    const kind = file.kind === "sqlite" ? "sqlite" : "file";
    const source = { id: uid("src"), name: stripExt(file.name), kind, path: file.path, options: { delimiter: "auto", header: true }, createdAt: new Date().toISOString() };
    await addQuickSource(source);
  }
  async function addQuickSource(source) {
    try {
      toast("Connecting " + source.name + "…", "ok", 2200);
      const result = await postJSON("/api/studio/test", { source });
      source.tables = result.tables || [];
      source.tableCount = result.tableCount || source.tables.length;
      source.dialect = result.dialect;
      source.table = source.tables[0] ? source.tables[0].name : "";
      source.status = "connected";
      source.tableCount = result.tableCount || source.tables.length;
      source.lastConnectedAt = new Date().toISOString();
      state.sources.push(source);
      runtime.schemas.set(source.id, result);
      runtime.activeSourceId = source.id;
      invalidateDataCatalog();
      refreshDataManagerIfActive();
      updateWorkspaceChrome();
      renderSources();
      renderSchemaTree();
      renderSQLView();
      renderWorkspaceFiles();
      updateAIContext();
      setStudioStatus("Source connected", source.tableCount + " " + pluralWord(source.tableCount, "object"));
      markDirty();
      toast(source.name + " added", "ok");
    } catch (err) {
      toast("Could not add " + source.name + ": " + err.message, "error", 5500);
    }
  }
  async function handleDroppedFiles(files) {
    const dataExts = ["csv", "tsv", "txt", "json", "jsonl", "ndjson", "xlsx", "xlsm", "parquet", "db", "sqlite", "sqlite3"];
    for (const file of files) {
      const ext = extOfPath(file.name);
      if (!dataExts.includes(ext)) { toast("Unsupported file: " + file.name, "error"); continue; }
      if (file.size > 25 * 1024 * 1024) { toast(file.name + " is larger than 25 MB; use Add source → Browse file instead.", "error", 5000); continue; }
      try {
        const base64 = await fileToBase64(file);
        const uploaded = await postJSON("/api/studio/upload", { folder: runtime.folder, filename: file.name, data: base64 });
        const kind = ["db", "sqlite", "sqlite3"].includes(ext) ? "sqlite" : "file";
        await addQuickSource({ id: uid("src"), name: stripExt(file.name), kind, path: uploaded.path, options: { delimiter: "auto", header: true }, createdAt: new Date().toISOString() });
      } catch (err) {
        toast("Import failed: " + err.message, "error");
      }
    }
  }
  function fileToBase64(file) {
    return new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || "").split(",").pop());
      reader.onerror = () => reject(reader.error || new Error("Could not read file"));
      reader.readAsDataURL(file);
    });
  }

  // ---------------------------------------------------------------------------
  // SQL editor
  // ---------------------------------------------------------------------------
  const SQL_KEYWORDS = new Set(("SELECT FROM WHERE GROUP BY ORDER LIMIT OFFSET JOIN LEFT RIGHT INNER OUTER FULL CROSS ON AS AND OR NOT NULL IS IN LIKE BETWEEN CASE WHEN THEN ELSE END WITH UNION ALL DISTINCT HAVING EXISTS ASC DESC OVER PARTITION ROW_NUMBER RANK DENSE_RANK CAST CONVERT COALESCE NULLIF COUNT SUM AVG MIN MAX ROUND DATE TRUNC EXTRACT SUBSTR LOWER UPPER LENGTH").split(" "));
  const SQL_FUNCTIONS = new Set(("COUNT SUM AVG MIN MAX ROUND COALESCE CAST CONVERT DATE TRUNC EXTRACT SUBSTR LOWER UPPER LENGTH ROW_NUMBER RANK DENSE_RANK ABS CEIL FLOOR NOW CURRENT_DATE").split(" "));

  function getSQLText() {
    const editor = $("sqlEditor");
    return editor ? editor.value : "";
  }
  function setSQLText(text) {
    const editor = $("sqlEditor");
    if (!editor) return;
    editor.value = text || "";
    syncSQLEditor();
  }
  function syncSQLEditor() {
    const editor = $("sqlEditor");
    if (!editor) return;
    const highlight = $("sqlHighlight");
    const code = highlight ? highlight.querySelector("code") : null;
    if (code) code.innerHTML = highlightSQL(editor.value) || " ";
    renderSQLLineNumbers(editor.value);
    updateSQLCursor();
    const query = activeQuery();
    runtime.sql.dirty = !!(query && query.sql !== editor.value);
    const dot = $("sqlDirtyDot");
    if (dot) dot.classList.toggle("dirty", runtime.sql.dirty);
    const status = $("sqlEditorStatus");
    if (status) status.textContent = runtime.sql.dirty ? "Unsaved changes" : "Ready";
    if (query) {
      query.sql = editor.value;
      query.updatedAt = new Date().toISOString();
    }
    scheduleSave();
    syncSQLScroll();
  }
  function highlightSQL(sql) {
    if (!sql) return "";
    // Tokenise the raw SQL first and escape each token when emitting HTML. Escaping before
    // tokenising used to split `&lt;`/`&gt;` so comparison operators rendered as `&lt;`.
    const raw = String(sql);
    let out = "";
    let last = 0;
    const re = /(--[^\n]*|\/\*[\s\S]*?\*\/)|('(?:''|[^'])*')|("(?:""|[^"])*"|`[^`]*`|\[[^\]]*\])|\b(\d+(?:\.\d+)?)\b|\b([A-Za-z_][\w$]*)\b/g;
    let m;
    while ((m = re.exec(raw)) !== null) {
      if (m.index > last) out += '<span class="tok-punct">' + esc(raw.slice(last, m.index)) + "</span>";
      if (m[1]) out += '<span class="tok-comment">' + esc(m[1]) + "</span>";
      else if (m[2]) out += '<span class="tok-string">' + esc(m[2]) + "</span>";
      else if (m[3]) out += '<span class="tok-quoted">' + esc(m[3]) + "</span>";
      else if (m[4]) out += '<span class="tok-number">' + esc(m[4]) + "</span>";
      else if (m[5]) {
        const up = m[5].toUpperCase();
        const following = raw.slice(re.lastIndex).match(/^\s*\(/);
        if (SQL_KEYWORDS.has(up)) out += '<span class="tok-keyword">' + esc(m[5]) + "</span>";
        else if (following || SQL_FUNCTIONS.has(up)) out += '<span class="tok-func">' + esc(m[5]) + "</span>";
        else out += '<span class="tok-ident">' + esc(m[5]) + "</span>";
      }
      last = re.lastIndex;
    }
    if (last < raw.length) out += '<span class="tok-punct">' + esc(raw.slice(last)) + "</span>";
    return out;
  }
  function renderSQLLineNumbers(sql) {
    const el = $("sqlLineNumbers");
    if (!el) return;
    const n = String(sql || "").split("\n").length;
    let out = "";
    for (let i = 1; i <= n; i++) out += i + "\n";
    el.textContent = out;
  }
  function syncSQLScroll() {
    const editor = $("sqlEditor"), highlight = $("sqlHighlight"), lines = $("sqlLineNumbers");
    if (!editor) return;
    if (highlight) { highlight.scrollTop = editor.scrollTop; highlight.scrollLeft = editor.scrollLeft; }
    if (lines) lines.scrollTop = editor.scrollTop;
  }
  function updateSQLCursor() {
    const editor = $("sqlEditor");
    if (!editor) return;
    const pos = editor.selectionStart || 0;
    const before = editor.value.slice(0, pos);
    const lines = before.split("\n");
    const row = lines.length;
    const col = lines[lines.length - 1].length + 1;
    const el = $("sqlCursor");
    if (el) el.textContent = "Ln " + row + ", Col " + col;
  }
  function queryIsEmpty(query) {
    return !query || !String(query.sql || "").trim() || String(query.sql).trim() === "SELECT 1;";
  }
  function defaultSQLForSource(source) {
    const schema = runtime.schemas.get(source.id);
    const table = schema && schema.tables && schema.tables[0];
    if (table) {
      const paging = dataPagingSQL(source, 100, 0, false);
      return "SELECT *\nFROM " + qualifiedTable(table.schema, table.name, source) + (paging || "") + ";";
    }
    return "SELECT 1;";
  }
  function ensureQueryForSource(source) {
    if (!source) return null;
    let query = state.queries.filter((q) => q.sourceId === source.id).sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")))[0];
    if (!query) {
      query = { id: uid("q"), name: "Query " + (state.queries.length + 1), sourceId: source.id, sql: defaultSQLForSource(source), createdAt: new Date().toISOString(), updatedAt: new Date().toISOString(), history: [] };
      state.queries.push(query);
    }
    runtime.activeQueryId = query.id;
    return query;
  }
  function newQuery(source) {
    const src = source || activeSource();
    if (!src) { toast("Add a data source first", "error"); openSourceModal(); return; }
    runtime.activeSourceId = src.id;
    const query = { id: uid("q"), name: "Query " + (state.queries.length + 1), sourceId: src.id, sql: defaultSQLForSource(src), createdAt: new Date().toISOString(), updatedAt: new Date().toISOString(), history: [] };
    state.queries.push(query);
    runtime.activeQueryId = query.id;
    runtime.activeTab = "sql";
    renderSQLView();
    activateTab("sql");
    markDirty();
  }
  function loadQueryIntoEditor(query) {
    if (!query) return;
    const source = deepFind(state.sources, query.sourceId);
    if (source) runtime.activeSourceId = source.id;
    runtime.activeQueryId = query.id;
    setSQLText(query.sql || "");
    syncSQLEditor();
    updateTopbar(source);
  }
  function renderSQLView() {
    if (!runtime.loaded) return;
    const source = activeSource();
    let query = activeQuery();
    if (source && query && query.sourceId !== source.id) query = null;
    if (!query && source) { query = ensureQueryForSource(source); setSQLText(query.sql || ""); }
    const select = $("sqlQuerySelect");
    if (select) {
      const items = state.queries.slice().sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")));
      select.innerHTML = items.length ? items.map((q) => '<option value="' + q.id + '">' + esc(q.name || "Untitled query") + "</option>").join("") : '<option value="">No saved queries</option>';
      if (query) select.value = query.id;
    }
    const nameInput = $("sqlQueryName");
    if (nameInput) nameInput.value = query ? query.name || "" : "";
    const sourceLabel = $("sqlSourceLabel");
    if (sourceLabel) sourceLabel.textContent = source ? source.name : "No source";
    const editor = $("sqlEditor");
    if (editor) {
      editor.disabled = !source;
      if (!editor.value && query) editor.value = query.sql || "";
      if (query && document.activeElement !== editor && editor.value !== query.sql && !runtime.sql.dirty) editor.value = query.sql || "";
    }
    syncSQLEditor();
    if (query && runtime.results.has(query.id)) {
      const cached = runtime.results.get(query.id);
      runtime.sql.error = "";
      renderSQLResult(cached, { fromCache: true });
    } else if (!query || !runtime.results.has(query.id)) {
      if (!runtime.sql.error) renderSQLResult(null);
    }
    updateResultTabs();
    if (runtime.sql.error) renderSQLError(runtime.sql.error);
    if (!runtime.sql.error && source && !runtime.sql.loading) {
      const cachedResult = query ? runtime.results.get(query.id) : null;
      setStudioStatus("SQL ready", cachedResult ? cachedResult.rowCount + " " + pluralWord(cachedResult.rowCount, "row") : "No result yet");
    }
  }
  async function runSQL(options) {
    const opts = options || {};
    const source = activeSource();
    if (!source) { toast("Add a data source first", "error"); openSourceModal(); return; }
    let query = activeQuery();
    if (!query || query.sourceId !== source.id) query = ensureQueryForSource(source);
    const editor = $("sqlEditor");
    let sql = opts.sql != null ? opts.sql : (editor ? editor.value : (query ? query.sql : ""));
    const selection = editor && editor.selectionStart !== editor.selectionEnd ? editor.value.slice(editor.selectionStart, editor.selectionEnd).trim() : "";
    if (!opts.ignoreSelection && selection) sql = selection;
    if (!String(sql || "").trim()) { toast("Write a query first", "error"); return; }
    runtime.sql.error = "";
    const runBtn = $("sqlRunBtn");
    if (runBtn) { runBtn.classList.add("loading"); runBtn.disabled = true; }
    setStudioStatus("Running query…");
    const resultPanes = $("studioViews").querySelector('[data-result-content="grid"]');
    const grid = $("sqlGridWrap");
    if (grid) grid.innerHTML = '<div class="s-empty"><div class="s-empty-icon">' + icon("play") + '</div><h3>Running query</h3><p>Waiting for the source to respond…</p></div>';
    try {
      const result = await postJSON("/api/studio/query", { source: sourcePayload(source), sql, limit: 1000 });
      result.sql = sql;
      result.finishedAt = new Date().toISOString();
      runtime.results.set(query.id, result);
      query.lastRun = { at: result.finishedAt, ms: result.elapsedMs, rows: result.rowCount, error: "" };
      query.updatedAt = new Date().toISOString();
      if (!query.name || /^Query \d+$/.test(query.name)) {
        query.name = deriveQueryName(sql);
        if ($("sqlQueryName")) $("sqlQueryName").value = query.name;
      }
      query.history = [{ sql, at: result.finishedAt, ms: result.elapsedMs, rows: result.rowCount, error: "" }, ...(query.history || [])].slice(0, 30);
      if (opts.sql != null) { if (editor) editor.value = sql; syncSQLEditor(); }
      runtime.sql.resultPane = "grid";
      renderSQLResult(result);
      source.status = "connected";
      renderSources();
      updateTopbar(source);
      updateAIContext();
      setStudioStatus("Query completed", result.rowCount.toLocaleString() + " rows · " + fmtDuration(result.elapsedMs));
      markDirtyQuiet();
      saveStudioState().catch(() => {});
      if (opts.autoVisual !== false) prepareResultVisual(result);
      if (opts.insight) requestSQLInsights(false);
    } catch (err) {
      runtime.sql.error = err.message;
      query.lastRun = { at: new Date().toISOString(), ms: null, rows: null, error: err.message };
      query.history = [{ sql, at: new Date().toISOString(), ms: null, rows: null, error: err.message }, ...(query.history || [])].slice(0, 30);
      renderSQLError(err.message);
      setStudioStatus("Query failed");
      markDirtyQuiet();
    } finally {
      if (runBtn) { runBtn.classList.remove("loading"); runBtn.disabled = false; }
    }
  }
  function deriveQueryName(sql) {
    const text = String(sql || "").replace(/\s+/g, " ").trim();
    const m = text.match(/^select\s+([\s\S]{0,90}?)\s+from\s+([^\s;]+)/i);
    if (m) {
      const table = m[2].replace(/[`"\[\]]/g, "").split(".").pop();
      const cols = m[1].trim();
      if (cols === "*" || /^[\w."`\[\]]+\.\*$/.test(cols)) return "Preview " + table;
      const names = cols.replace(/[`"\[\]]/g, "").split(",").slice(0, 3).join(", ");
      return (names.length > 48 ? names.slice(0, 48) + "…" : names) + " · " + table;
    }
    return "Query " + new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
  }
  function renderSQLResult(result, options) {
    const opts = options || {};
    const wrap = $("sqlGridWrap");
    const insight = $("resultInsights");
    const badge = $("resultCountBadge");
    const meta = $("resultMeta");
    if (!wrap) return;
    if (!result) {
      wrap.innerHTML = '<div class="s-empty"><div class="s-empty-icon">' + icon("table") + '</div><h3>Run a query to see results</h3><p>Results stay on this machine and are never uploaded. AI actions send only the schema and a small sample.</p></div>';
      if (badge) badge.textContent = "—";
      if (meta) meta.textContent = "";
      $("resultChartCanvas").innerHTML = chartState("empty", "No visual yet", "Run a query to generate a chart from its result.");
      $("resultInsights").innerHTML = insightEmptyMarkup();
      return;
    }
    const columns = result.columns || [];
    const rows = result.rows || [];
    runtime.sql.result = result;
    if (badge) badge.textContent = rows.length.toLocaleString() + (result.truncated ? "+" : "");
    if (meta) meta.textContent = rows.length.toLocaleString() + " rows · " + fmtDuration(result.elapsedMs || 0) + (result.truncated ? " · truncated" : "");
    if (!rows.length) {
      wrap.innerHTML = '<div class="s-empty"><div class="s-empty-icon">' + icon("checkCircle") + '</div><h3>Query completed with no rows</h3><p>' + esc(result.warning || "Try widening a filter or checking the selected dataset.") + "</p></div>";
    } else {
      const stateGrid = runtime.sql;
      const search = (stateGrid.gridSearch || "").toLowerCase();
      let display = rows.map((row, idx) => ({ row, idx }));
      if (search) display = display.filter(({ row }) => row.some((cell) => String(cell == null ? "" : cell).toLowerCase().includes(search)));
      if (stateGrid.sortCol >= 0) {
        display.sort((a, b) => {
          const av = a.row[stateGrid.sortCol], bv = b.row[stateGrid.sortCol];
          const an = toNum(av), bn = toNum(bv);
          let cmp;
          if (an != null && bn != null) cmp = an - bn;
          else cmp = String(av == null ? "" : av).localeCompare(String(bv == null ? "" : bv), undefined, { numeric: true });
          return stateGrid.sortDir < 0 ? -cmp : cmp;
        });
      }
      let html = '<table class="s-grid" id="sqlResultGrid"><thead><tr><th class="row-no">#</th>';
      const numericCols = columns.map((_, i) => {
        const sample = rows.slice(0, 50).map((row) => row[i]).filter((cell) => cell != null && cell !== "");
        return sample.length > 0 && sample.every((cell) => typeof cell === "number" || (typeof cell === "string" && /^[-+]?[\d.,\s]+$/.test(cell) && !Number.isNaN(Number(cell))));
      });
      columns.forEach((col, i) => {
        const type = (result.columnTypes || [])[i] || "";
        const selected = stateGrid.sortCol === i;
        html += '<th data-col="' + i + '" title="Click to sort"' + (numericCols[i] ? ' class="num"' : "") + '><div class="th-inner"><span class="th-name">' + esc(fieldLabel(col)) + '</span><span class="th-type">' + esc(type) + "</span>" +
          (selected ? '<span class="sort-ind">' + (stateGrid.sortDir < 0 ? "▼" : "▲") + "</span>" : "") + "</div></th>";
      });
      html += "</tr></thead><tbody>";
      display.forEach(({ row, idx }) => {
        html += '<tr><td class="row-no">' + (idx + 1) + "</td>";
        row.forEach((cell) => {
          const numeric = typeof cell === "number" || (typeof cell === "string" && cell.trim() !== "" && !Number.isNaN(Number(cell)) && /^[-+]?[\d.,\s]+$/.test(cell));
          const cls = cell == null ? "null" : numeric ? "num" : "";
          html += '<td class="' + cls + '"><span class="cell-clip" title="' + esc(cell == null ? "NULL" : String(cell).slice(0, 500)) + '">' + (cell == null ? "NULL" : esc(String(cell))) + "</span></td>";
        });
        html += "</tr>";
      });
      html += "</tbody></table>";
      wrap.innerHTML = html;
      wrap.querySelectorAll("th[data-col]").forEach((th) => {
        th.addEventListener("click", () => {
          const idx = Number(th.dataset.col);
          if (stateGrid.sortCol === idx) stateGrid.sortDir = stateGrid.sortDir > 0 ? -1 : 1;
          else { stateGrid.sortCol = idx; stateGrid.sortDir = 1; }
          renderSQLResult(result, { fromSort: true });
        });
      });
    }
    $("resultSearchWrap").hidden = false;
    $("resultSearch").value = runtime.sql.gridSearch || "";
    if (!opts.keepVisual) prepareResultVisual(result);
    if (!opts.keepInsight) {
      $("resultInsights").innerHTML = insightEmptyMarkup();
    }
  }
  function renderSQLError(message) {
    const wrap = $("sqlGridWrap");
    if (!wrap) return;
    wrap.innerHTML = '<div class="s-empty"><div class="s-empty-icon" style="color:var(--studio-danger);border-color:color-mix(in srgb,var(--studio-danger) 35%,transparent);background:color-mix(in srgb,var(--studio-danger) 8%,transparent)">' + icon("warning") + '</div><h3>Query error</h3><p>' + esc(message) + '</p><div class="s-empty-actions"><button type="button" class="s-btn primary" id="sqlFixAI">' + icon("sparkle") + '<span>Fix with AI</span></button><button type="button" class="s-btn" id="sqlErrorEdit">' + icon("edit") + '<span>Edit query</span></button></div></div>';
    $("resultCountBadge").textContent = "error";
    $("resultMeta").textContent = "";
    const fix = $("sqlFixAI");
    if (fix) fix.addEventListener("click", () => fixSQLWithAI());
    const edit = $("sqlErrorEdit");
    if (edit) edit.addEventListener("click", () => { $("sqlEditor").focus(); });
    setResultPane("grid");
    $("resultInsights").innerHTML = '<div class="insight-empty">' + icon("sparkle") + "<h3>Fix the query to analyze results</h3><p>AI can explain the error and propose a correction.</p></div>";
  }
  function insightEmptyMarkup() {
    return '<div class="insight-empty">' + icon("sparkle") + "<h3>Let Data Agent read the result</h3><p>Get a plain-English summary, notable observations and a recommended chart. Only a small sample is sent.</p><button type=\"button\" class=\"s-btn primary\" id=\"insightGenerate\">" + icon("sparkle") + "<span>Generate insights</span></button></div>";
  }
  function setResultPane(pane) {
    runtime.sql.resultPane = pane;
    $$("[data-result-pane]").forEach((btn) => btn.classList.toggle("active", btn.dataset.resultPane === pane));
    $$("[data-result-content]").forEach((el) => el.classList.toggle("active", el.dataset.resultContent === pane));
    $("resultSearchWrap").hidden = pane !== "grid" || !runtime.sql.result;
    if (pane === "chart") redrawVisibleCharts();
    if (pane === "insights") bindInsightEmptyButton();
  }
  function bindInsightEmptyButton() {
    const btn = $("insightGenerate");
    if (btn && !btn._bound) {
      btn._bound = true;
      btn.addEventListener("click", () => requestSQLInsights(true));
    }
  }
  function updateResultTabs() {
    $$("[data-result-pane]").forEach((btn) => btn.classList.toggle("active", btn.dataset.resultPane === runtime.sql.resultPane));
    $$("[data-result-content]").forEach((el) => el.classList.toggle("active", el.dataset.resultContent === runtime.sql.resultPane));
  }
  async function requestSQLInsights(showToast) {
    const result = runtime.sql.result;
    if (!result) { toast("Run a query first", "error"); return; }
    const wrap = $("resultInsights");
    if (!wrap) return;
    setResultPane("insights");
    wrap.innerHTML = '<div class="insight-empty"><span class="s-loading"><i></i> Reading the result…</span><p>Data Agent is looking for patterns, outliers and a chart.</p></div>';
    try {
      const data = await aiTask("insight", "Analyze this query result. Summarize the headline, notable observations and recommended next actions. Suggest the best chart.", {
        columns: result.columns,
        columnTypes: result.columnTypes,
        sample: (result.rows || []).slice(0, 20),
        rowCount: result.rowCount,
        sql: result.sql,
        statistics: computeColumnStats(result),
      }, { silent: true });
      const r = data.result;
      wrap.innerHTML = '<div class="s-md insight-summary">' + markdownToHtml(r.summary || "") + "</div>" +
        (r.observations && r.observations.length ? '<div class="insight-cols"><div class="insight-block"><h4>Observations</h4><ul>' + r.observations.map((x) => "<li>" + markdownInline(x) + "</li>").join("") + "</ul></div>" : "") +
        (r.recommendations && r.recommendations.length ? '<div class="insight-block"><h4>Recommended actions</h4><ul>' + r.recommendations.map((x) => "<li>" + markdownInline(x) + "</li>").join("") + "</ul></div></div>" : "") +
        '<div class="insight-foot">Data Agent · ' + esc(data.model || "DeepSeek") + " · " + fmtDuration(data.elapsedMs) + " · only a sample was shared</div>";
      if (r.chart) {
        runtime.sql.autoChart = Object.assign({}, r.chart, { title: r.chart.title || "AI suggested visual" });
        prepareResultVisual(result, runtime.sql.autoChart);
      }
      setStudioStatus("Insights ready", (r.observations || []).length + " observations");
      if (showToast) toast("Insights ready", "ok");
    } catch (err) {
      wrap.innerHTML = '<div class="insight-empty">' + icon("warning") + "<h3>Could not generate insights</h3><p>" + esc(err.message) + "</p><button type=\"button\" class=\"s-btn\" id=\"insightRetry\">Retry</button></div>";
      const retry = $("insightRetry");
      if (retry) retry.addEventListener("click", () => requestSQLInsights(true));
    }
  }
  function computeColumnStats(result) {
    const out = {};
    (result.columns || []).forEach((col, i) => {
      let nulls = 0, nums = [], uniques = new Set();
      (result.rows || []).slice(0, 1000).forEach((row) => {
        const v = row[i];
        if (v == null || v === "") nulls++;
        const n = toNum(v);
        if (n != null) nums.push(n);
        if (uniques.size < 50) uniques.add(String(v));
      });
      out[col] = {
        nulls: nulls,
        numeric: nums.length > 0,
        min: nums.length ? Math.min.apply(null, nums) : null,
        max: nums.length ? Math.max.apply(null, nums) : null,
        sum: nums.length ? nums.reduce((a, b) => a + b, 0) : null,
        distinctSample: Array.from(uniques).slice(0, 12),
      };
    });
    return out;
  }
  function defaultChartType(valueY) {
    return "bar";
  }
  function prepareResultVisual(result, preset) {
    if (!result || !result.columns || !result.rows || !result.rows.length) return;
    const numericCols = [];
    result.columns.forEach((col, i) => {
      if (result.rows.some((row) => toNum(row[i]) != null)) numericCols.push({ name: col, index: i });
    });
    if (!numericCols.length) {
      $("resultChartCanvas").innerHTML = chartState("empty", "No numeric measure", "This result has no numeric column to visualize.");
      return;
    }
    const xDefault = result.columns.find((col, i) => !numericCols.some((n) => n.index === i)) || result.columns[0];
    const yDefault = numericCols[0].name;
    const config = preset || { type: "bar", x: xDefault, value: yDefault, agg: "sum", series: "" };
    runtime.sql.visualConfig = config;
    const typeSel = $("resultChartType"), xSel = $("resultChartX"), ySel = $("resultChartY"), aggSel = $("resultChartAgg");
    const serSel = $("resultChartSeries"), palSel = $("resultChartPalette");
    if (typeSel && !typeSel.options.length) {
      CHART_TYPES.forEach((t) => typeSel.appendChild(new Option(t.label, t.id)));
      [["sum", "Sum"], ["avg", "Avg"], ["count", "Count"], ["min", "Min"], ["max", "Max"], ["countDistinct", "Distinct"]].forEach(([v, label]) => aggSel.appendChild(new Option(label, v)));
      CHART_PALETTE_OPTIONS.forEach((p) => palSel.appendChild(new Option(p.label, p.id)));
    }
    if (xSel) { xSel.innerHTML = result.columns.map((c) => '<option value="' + esc(c) + '">' + esc(fieldLabel(c)) + "</option>").join(""); xSel.value = config.x || xDefault; }
    if (ySel) { ySel.innerHTML = result.columns.map((c) => '<option value="' + esc(c) + '">' + esc(fieldLabel(c)) + "</option>").join(""); ySel.value = config.value || yDefault; }
    if (serSel) { serSel.innerHTML = '<option value="">No series split</option>' + result.columns.map((c) => '<option value="' + esc(c) + '">' + esc("Series: " + fieldLabel(c)) + "</option>").join(""); serSel.value = result.columns.includes(config.series) ? config.series : ""; }
    if (typeSel) typeSel.value = config.type || "bar";
    if (aggSel) aggSel.value = config.agg || "sum";
    if (palSel) palSel.value = config.palette || "";
    const labelsBtn = $("resultChartLabels");
    if (labelsBtn) { labelsBtn.setAttribute("aria-pressed", String(!!config.showLabels)); labelsBtn.classList.toggle("active", !!config.showLabels); }
    runtime.sql.visualConfig = {
      type: typeSel ? typeSel.value : config.type, x: xSel ? xSel.value : config.x, value: ySel ? ySel.value : config.value,
      agg: aggSel ? aggSel.value : config.agg, series: serSel ? serSel.value : (config.series || ""),
      palette: palSel ? palSel.value : (config.palette || ""), showLabels: !!config.showLabels,
    };
    renderResultChart(result);
  }
  function renderResultChart(result) {
    const canvas = $("resultChartCanvas");
    if (!canvas) return;
    const config = runtime.sql.visualConfig || { type: "bar", x: result.columns[0], value: result.columns[1], agg: "sum" };
    const data = buildAggregatedData(result, config.x, config.value, config.agg, config.series);
    drawChart(canvas, data, Object.assign({}, config, { title: "", subtitle: "", compact: false, showLegend: data.series.length > 1, showLabels: !!config.showLabels }), { height: canvas.clientHeight || 180 });
  }
  function buildAggregatedData(result, xField, yField, agg, seriesField) {
    const xIndex = (result.columns || []).indexOf(xField);
    const yIndex = (result.columns || []).indexOf(yField);
    const sIndex = seriesField ? (result.columns || []).indexOf(seriesField) : -1;
    if (xIndex < 0 || yIndex < 0) return { categories: [], series: [], metadata: {} };
    const groups = new Map();
    (result.rows || []).forEach((row) => {
      const cat = row[xIndex] == null ? "(blank)" : String(row[xIndex]);
      const series = sIndex >= 0 ? (row[sIndex] == null ? "(blank)" : String(row[sIndex])) : yField;
      if (!groups.has(cat)) groups.set(cat, new Map());
      const bucket = groups.get(cat);
      if (!bucket.has(series)) bucket.set(series, []);
      bucket.get(series).push(row[yIndex]);
    });
    const categories = Array.from(groups.keys()).slice(0, 100);
    const seriesNames = unique((result.rows || []).map((row) => sIndex >= 0 ? String(row[sIndex] == null ? "(blank)" : row[sIndex]) : yField)).slice(0, 10);
    const series = seriesNames.map((name) => ({
      name: sIndex >= 0 ? name : fieldLabel(name),
      values: categories.map((cat) => aggregateValues((groups.get(cat) || new Map()).get(name) || [], agg)),
    }));
    return { categories: categories, series, metadata: { xField, yField, agg } };
  }
  function aggregateValues(values, agg) {
    if (agg === "count") return values.length;
    if (agg === "countDistinct") return new Set(values.map((v) => String(v))).size;
    const nums = values.map(toNum).filter((v) => v != null);
    if (!nums.length) return 0;
    if (agg === "sum") return nums.reduce((a, b) => a + b, 0);
    if (agg === "avg") return nums.reduce((a, b) => a + b, 0) / nums.length;
    if (agg === "min") return Math.min.apply(null, nums);
    if (agg === "max") return Math.max.apply(null, nums);
    return nums.reduce((a, b) => a + b, 0);
  }
  function openHistoryModal() {
    const query = activeQuery();
    if (!query) { toast("No query selected"); return; }
    const history = query.history || [];
    const modal = openModal({ title: "Query history", subtitle: "The last " + history.length + " runs for " + (query.name || "this query"), wide: true });
    if (history.length) {
      modal.body.innerHTML = '<div style="display:flex;flex-direction:column;gap:6px">' + history.map((h, i) => {
        const statusClass = h.error ? "warn" : "accent";
        const meta = h.error ? h.error.slice(0, 100) : ((h.rows || 0) + " rows · " + fmtDuration(h.ms));
        return '<button type="button" class="asset-option" data-history="' + i + '" style="display:block;text-align:left">' +
          '<div style="display:flex;gap:8px;align-items:center">' +
          '<span class="s-badge ' + statusClass + '">' + (h.error ? "ERROR" : "OK") + '</span>' +
          '<span style="color:var(--text-2);font-size:9.5px">' + esc(fmtTime(h.at)) + " · " + esc(meta) + '</span>' +
          '<span style="margin-left:auto;color:var(--text-2);font-size:9px">Load</span></div>' +
          '<pre style="margin:6px 0 0;white-space:pre-wrap;color:var(--text-1);font-family:ui-monospace,monospace;font-size:10px;line-height:1.5;max-height:90px;overflow:hidden">' + esc(h.sql) + '</pre></button>';
      }).join("") + "</div>";
    } else {
      modal.body.innerHTML = '<div class="s-empty"><div class="s-empty-icon">' + icon("history") + '</div><h3>No runs recorded yet</h3><p>Every query you execute is stored locally for quick reuse.</p></div>';
    }
    modal.body.querySelectorAll("[data-history]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const item = history[Number(btn.dataset.history)];
        if (!item) return;
        setSQLText(item.sql || "");
        modal.close();
        activateTab("sql");
      });
    });
  }
  function renameCurrentQuery(name) {
    const query = activeQuery();
    if (!query) return;
    query.name = name || "Untitled query";
    query.updatedAt = new Date().toISOString();
    // Updating the option label is enough; a full renderSQLView() would rebuild the result
    // grid on every keystroke and make typing in the name field lag.
    const select = $("sqlQuerySelect");
    if (select) {
      const option = Array.prototype.slice.call(select.options).find((item) => item.value === query.id);
      if (option) option.textContent = query.name;
    }
    markDirty();
  }
  async function deleteCurrentQuery() {
    const query = activeQuery();
    if (!query) return;
    const ok = await confirmStudio({ title: "Delete query?", message: "This removes the saved query and its local history.", confirmLabel: "Delete", danger: true });
    if (!ok) return;
    state.queries = state.queries.filter((q) => q.id !== query.id);
    runtime.results.delete(query.id);
    runtime.activeQueryId = state.queries[0] ? state.queries[0].id : null;
    renderSQLView();
    markDirty();
  }
  async function fixSQLWithAI() {
    const query = activeQuery();
    if (!query) return;
    const modal = openModal({ title: "Fix query with AI", subtitle: "Data Agent sees the SQL, error and schema — never the full dataset.", wide: true });
    modal.body.innerHTML = '<div class="s-form-field"><label>What is wrong?</label><textarea id="fixPrompt" style="min-height:70px">The query failed with this error:\n' + esc(runtime.sql.error || "") + "\n\nFix it and keep the same intent.</textarea></div><div class=\"modal-note\">The corrected SQL is applied to the editor; nothing runs until you press Run.</div>";
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Generate fix", primary: true, icon: "sparkle", onClick: async (btn) => {
      btn.classList.add("loading"); btn.disabled = true;
      try {
        const prompt = $("fixPrompt").value.trim();
        const data = await aiTask("fix_sql", prompt, { sql: query.sql, error: runtime.sql.error, columns: runtime.sql.result ? runtime.sql.result.columns : [] }, { silent: false });
        if (data.result.sql) {
          setSQLText(data.result.sql);
          runtime.sql.error = "";
          query.sql = data.result.sql;
          modal.close();
          toast(data.result.explanation || "SQL corrected", "ok", 4800);
        } else {
          toast((data.result.warnings || []).join(" ") || "Data Agent did not return a valid read-only query.", "error", 5000);
        }
      } catch (err) { toast(err.message, "error", 5000); }
      finally { btn.classList.remove("loading"); btn.disabled = false; }
    } }]);
  }
  function openGenerateSQLModal() {
    const source = activeSource();
    if (!source) { toast("Add a data source first", "error"); return; }
    const modal = openModal({ title: "Generate SQL", subtitle: "Describe the result you need. Data Agent writes a read-only query for " + source.name + ".", wide: true });
    modal.body.innerHTML = `
      <div class="s-form-field"><label>What do you want to know?</label><textarea id="genSQLPrompt" placeholder="e.g. Show monthly revenue by region for 2026, only won deals, sorted by revenue" style="min-height:92px"></textarea></div>
      <div class="s-form-row"><div class="s-form-field"><label>Model</label><select class="s-select" id="genSQLModel"><option value="deepseek">DeepSeek Flash — fast</option><option value="deepseek-v4-pro">DeepSeek V4 Pro — deeper reasoning</option></select></div><div class="s-form-field"><label>After generating</label><select class="s-select" id="genSQLAfter"><option value="run">Apply and run</option><option value="apply">Apply to editor only</option></select></div></div>
      <div class="s-form-field"><label>Questions or constraints <span class="optional">optional</span></label><input class="s-input" id="genSQLConstraints" placeholder="e.g. exclude refunded orders; use gross revenue"></div>
      <div class="modal-note">Schema only and a small sample are shared with DeepSeek. The generated statement is checked by the read-only guard before running.</div>
    `;
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Generate", primary: true, icon: "sparkle", onClick: async (btn) => {
      const prompt = $("genSQLPrompt").value.trim();
      if (!prompt) { $("genSQLPrompt").focus(); return; }
      const extra = $("genSQLConstraints").value.trim();
      const after = $("genSQLAfter") ? $("genSQLAfter").value : "run";
      const model = $("genSQLModel") ? $("genSQLModel").value : "deepseek";
      btn.classList.add("loading"); btn.disabled = true;
      try {
        const schema = await ensureSchema(source, false).catch(() => null);
        const context = buildAIBaseContext({ schema: schema || { tables: source.tables || [] }, activeResult: runtime.sql.result });
        const data = await aiTask("nl2sql", prompt + (extra ? "\nAdditional constraints: " + extra : ""), context, { model, silent: true });
        if (!data.result.sql) { toast((data.result.warnings || []).join(" ") || "No valid query was generated. Add more detail.", "error", 5000); return; }
        modal.close();
        setSQLText(data.result.sql);
        if (data.result.title) {
          const q = activeQuery();
          if (q) { q.name = data.result.title; $("sqlQueryName").value = q.name; }
        }
        toast(data.result.explanation || "SQL generated", "ok", 4200);
        if (after === "run") runSQL({ sql: data.result.sql, insight: false });
        markDirty();
        appendAIMessage("assistant", data.result.explanation || "Generated SQL applied to the editor.", data);
      } catch (err) { toast(err.message, "error", 5000); }
      finally { btn.classList.remove("loading"); btn.disabled = false; }
    } }]);
    setTimeout(() => $("genSQLPrompt").focus(), 30);
  }
  function formatSQLText(sql) {
    const tokens = [];
    const text = String(sql || "");
    // Protect string literals and quoted identifiers.
    const masked = text.replace(/('(?:''|[^'])*'|"(?:""|[^"])*"|`[^`]*`|\[[^\]]*\])/g, (m) => {
      const token = "\u0000" + tokens.length + "\u0000";
      tokens.push(m);
      return token;
    });
    let out = masked.replace(/\s+/g, " ").trim();
    const keywords = ["FROM", "WHERE", "GROUP BY", "ORDER BY", "HAVING", "LIMIT", "OFFSET", "LEFT JOIN", "RIGHT JOIN", "INNER JOIN", "FULL JOIN", "CROSS JOIN", "JOIN", "UNION ALL", "UNION", "WITH"];
    keywords.forEach((kw) => {
      out = out.replace(new RegExp("\\s+" + kw.replace(/ /g, "\\s+") + "\\s+", "gi"), "\n" + kw + " ");
    });
    out = out.replace(/\s+(AND|OR)\s+/gi, "\n  $1 ");
    out = out.replace(/,\s*/g, ",\n  ");
    out = out.replace(/\n\s*\n/g, "\n");
    tokens.forEach((token, i) => {
      out = out.split("\u0000" + i + "\u0000").join(token);
    });
    return out.trim();
  }

  // ---------------------------------------------------------------------------
  // SQL events
  // ---------------------------------------------------------------------------
  function bindSQLEvents() {
    const editor = $("sqlEditor");
    if (!editor) return;
    editor.addEventListener("input", () => { syncSQLEditor(); closeAutocomplete(); });
    editor.addEventListener("scroll", syncSQLScroll);
    editor.addEventListener("keyup", updateSQLCursor);
    editor.addEventListener("click", updateSQLCursor);
    editor.addEventListener("keydown", (e) => {
      if (e.key === "Tab") {
        e.preventDefault();
        const start = editor.selectionStart, end = editor.selectionEnd;
        editor.value = editor.value.slice(0, start) + "  " + editor.value.slice(end);
        editor.setSelectionRange(start + 2, start + 2);
        syncSQLEditor();
        return;
      }
      if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        runSQL();
        return;
      }
      if (e.key === " " && (e.metaKey || e.ctrlKey)) {
        e.preventDefault();
        showAutocomplete();
        return;
      }
      handleAutocompleteKeys(e);
    });
    $("sqlRunBtn").addEventListener("click", () => runSQL());
    $("sqlNewBtn").addEventListener("click", () => newQuery());
    $("sqlSaveBtn").addEventListener("click", () => { const q = activeQuery(); if (q) { q.name = $("sqlQueryName").value.trim() || q.name; q.updatedAt = new Date().toISOString(); } saveWithToast("Query"); });
    $("sqlQueryName").addEventListener("input", (e) => renameCurrentQuery(e.target.value));
    $("sqlQuerySelect").addEventListener("change", (e) => {
      const q = deepFind(state.queries, e.target.value);
      if (q) { loadQueryIntoEditor(q); const src = sourceForQuery(q); if (src) ensureSchema(src, false).then(() => renderSchemaTree()).catch(() => {}); }
    });
    $("sqlFormatBtn").addEventListener("click", () => {
      const sql = getSQLText();
      if (!sql.trim()) return;
      setSQLText(formatSQLText(sql));
      toast("SQL formatted", "ok", 1400);
    });
    $("sqlAIBtn").addEventListener("click", openGenerateSQLModal);
    $("sqlHistoryBtn").addEventListener("click", openHistoryModal);
    $("sqlMoreBtn").addEventListener("click", (e) => openMenu(e.currentTarget, [
      { label: "Explain query", icon: "sparkle", onClick: () => explainSQL() },
      { label: "Copy SQL", icon: "copy", onClick: () => copyText(getSQLText()) },
      { label: "Duplicate query", icon: "duplicate", onClick: () => duplicateQuery() },
      { label: "Delete query", icon: "trash", danger: true, onClick: deleteCurrentQuery },
      { sep: true },
      { label: "Export results CSV", icon: "download", onClick: exportResultCSV },
    ]));
    $$("[data-result-pane]").forEach((btn) => btn.addEventListener("click", () => setResultPane(btn.dataset.resultPane)));
    $("resultExportBtn").addEventListener("click", exportResultCSV);
    $("resultRefreshBtn").addEventListener("click", () => runSQL());
    $("resultSearch").addEventListener("input", debounce((e) => {
      runtime.sql.gridSearch = e.target.value;
      if (runtime.sql.result) renderSQLResult(runtime.sql.result, { keepVisual: true, keepInsight: true });
    }, 180));
    ["resultChartType", "resultChartX", "resultChartY", "resultChartAgg", "resultChartSeries", "resultChartPalette"].forEach((id) => {
      const el = $(id);
      if (el) el.addEventListener("change", () => {
        runtime.sql.visualConfig = Object.assign({}, runtime.sql.visualConfig, {
          type: $("resultChartType").value,
          x: $("resultChartX").value,
          value: $("resultChartY").value,
          agg: $("resultChartAgg").value,
          series: $("resultChartSeries").value,
          palette: $("resultChartPalette").value,
        });
        if (runtime.sql.result) renderResultChart(runtime.sql.result);
      });
    });
    $("resultChartLabels").addEventListener("click", (e) => {
      const next = !(runtime.sql.visualConfig && runtime.sql.visualConfig.showLabels);
      runtime.sql.visualConfig = Object.assign({}, runtime.sql.visualConfig, { showLabels: next });
      e.currentTarget.setAttribute("aria-pressed", String(next));
      e.currentTarget.classList.toggle("active", next);
      if (runtime.sql.result) renderResultChart(runtime.sql.result);
    });
    $("resultChartSvg").addEventListener("click", () => exportChartImage($("resultChartCanvas"), "query-chart", "svg"));
    $("resultChartPng").addEventListener("click", () => exportChartImage($("resultChartCanvas"), "query-chart", "png"));
    $("resultChartInsightBtn").addEventListener("click", () => requestSQLInsights(true));
    $("sqlEmpty...") && null;
    setupSQLSplitter();
    // Initial insight empty button.
    setTimeout(bindInsightEmptyButton, 0);
  }
  function setupSQLSplitter() {
    const splitter = $("sqlSplitter");
    const editorSection = $("sqlEditorSection");
    if (!splitter || !editorSection) return;
    const saved = parseInt(localStorage.getItem("kf-studio-sql-split") || "", 10);
    if (saved >= 20 && saved <= 75) editorSection.style.height = saved + "%";
    splitter.addEventListener("mousedown", (e) => {
      e.preventDefault();
      const area = editorSection.parentElement;
      const startY = e.clientY;
      const startH = editorSection.getBoundingClientRect().height;
      splitter.classList.add("active");
      const move = (ev) => {
        const max = area.getBoundingClientRect().height - 110;
        const h = clamp(startH + (ev.clientY - startY), 110, max);
        editorSection.style.height = h + "px";
      };
      const up = () => {
        document.removeEventListener("mousemove", move);
        document.removeEventListener("mouseup", up);
        splitter.classList.remove("active");
        const pct = Math.round(editorSection.getBoundingClientRect().height / area.getBoundingClientRect().height * 100);
        try { localStorage.setItem("kf-studio-sql-split", String(pct)); } catch (err) {}
        redrawVisibleCharts();
      };
      document.addEventListener("mousemove", move);
      document.addEventListener("mouseup", up);
    });
  }
  function duplicateQuery() {
    const query = activeQuery();
    if (!query) return;
    const copy = clone(query);
    copy.id = uid("q");
    copy.name = (query.name || "Query") + " copy";
    copy.createdAt = new Date().toISOString();
    copy.updatedAt = copy.createdAt;
    copy.history = [];
    state.queries.push(copy);
    runtime.activeQueryId = copy.id;
    renderSQLView();
    markDirty();
    toast("Query duplicated", "ok", 1600);
  }
  async function explainSQL() {
    const query = activeQuery();
    if (!query || !query.sql) return;
    const modal = openModal({ title: "Explain query", subtitle: query.name || "SQL query", wide: true });
    modal.body.innerHTML = '<div class="s-loading"><i></i> Reading the query…</div>';
    try {
      const data = await aiTask("explain_sql", "Explain this SQL query for a data analyst.", { sql: query.sql, columns: runtime.sql.result ? runtime.sql.result.columns : [] }, { silent: true });
      modal.body.innerHTML = '<div class="s-md">' + markdownToHtml(data.result.explanation || "") + '</div><div class="s-form-hint" style="margin-top:10px">' + esc(data.model) + " · " + fmtDuration(data.elapsedMs) + "</div>";
      appendAIMessage("assistant", data.result.explanation || "", data);
    } catch (err) {
      modal.body.innerHTML = '<div class="modal-note warn">' + esc(err.message) + "</div>";
    }
  }
  function exportResultCSV() {
    const result = runtime.sql.result;
    if (!result || !result.rows || !result.rows.length) { toast("No result rows to export", "error"); return; }
    const csv = [result.columns, ...result.rows].map((row) => row.map(csvCell).join(",")).join("\r\n");
    downloadBlob((activeQuery() ? activeQuery().name : "query").replace(/[^\w.-]+/g, "_") + ".csv", "\ufeff" + csv, "text/csv;charset=utf-8");
    toast(result.truncated ? "CSV exported (first " + fmtNumber(result.rows.length, "auto") + " rows)" : "CSV exported", "ok");
  }
  function csvCell(value) {
    if (value == null) return "";
    let s = String(value);
    // Neutralise spreadsheet formula injection: a leading =, +, @, tab/CR (or - followed by
    // something that is not a number) can be executed as a formula by Excel / LibreOffice.
    if (/^[=+@\t\r]/.test(s) || /^-[^\d.]/.test(s)) s = "'" + s;
    return /[",\r\n]/.test(s) ? '"' + s.replace(/"/g, '""') + '"' : s;
  }
  function showAutocomplete() {
    const editor = $("sqlEditor");
    const popup = $("sqlAutocomplete");
    const source = activeSource();
    if (!editor || !popup || !source) return;
    const schema = runtime.schemas.get(source.id);
    const items = [];
    ((schema && schema.tables) || source.tables || []).forEach((table) => {
      items.push({ name: table.name, insert: qualifiedTable(table.schema, table.name, source), kind: table.type === "view" ? "view" : "table", icon: "table" });
      (table.columns || []).forEach((col) => items.push({ name: col.name, insert: quoteIdent(col.name, source), kind: col.type || "column", icon: "columns", parent: table.name }));
    });
    if (!items.length) { toast("Schema is still loading", "error", 1800); return; }
    const cursor = editor.selectionStart;
    const before = editor.value.slice(0, cursor);
    const match = before.match(/([A-Za-z_][\w$]*)?$/);
    const prefix = (match && match[1] || "").toLowerCase();
    const filtered = items.filter((item) => !prefix || item.name.toLowerCase().startsWith(prefix)).slice(0, 40);
    if (!filtered.length) { popup.hidden = true; return; }
    runtime.sql.autocomplete = { open: true, index: 0, items: filtered, prefix: prefix };
    renderAutocomplete();
    positionAutocomplete();
  }
  function renderAutocomplete() {
    const popup = $("sqlAutocomplete");
    const ac = runtime.sql.autocomplete;
    if (!popup) return;
    popup.innerHTML = ac.items.map((item, i) =>
      '<div class="ac-item' + (i === ac.index ? " active" : "") + '" data-index="' + i + '"><span class="ac-icon">' + icon(item.icon) + '</span><span class="ac-name">' + esc(item.name) + (item.parent ? ' <span style="color:var(--text-2);font-size:9px">' + esc(item.parent) + "</span>" : "") + '</span><span class="ac-kind">' + esc(item.kind) + "</span></div>"
    ).join("");
    popup.hidden = false;
    $$("#sqlAutocomplete .ac-item").forEach((el) => {
      el.addEventListener("mousedown", (e) => { e.preventDefault(); applyAutocomplete(Number(el.dataset.index)); });
    });
  }
  function positionAutocomplete() {
    const popup = $("sqlAutocomplete");
    const editor = $("sqlEditor");
    if (!popup || !editor) return;
    const rect = editor.getBoundingClientRect();
    const style = getComputedStyle(editor);
    const fontSize = parseFloat(style.fontSize) || 12.5;
    const lineHeight = parseFloat(style.lineHeight) || fontSize * 1.65;
    const before = editor.value.slice(0, editor.selectionStart);
    const lines = before.split("\n");
    const top = rect.top + 11 + lines.length * lineHeight - editor.scrollTop;
    const left = rect.left + 16 + Math.min(360, (lines[lines.length - 1].length) * fontSize * 0.6);
    popup.style.left = Math.min(window.innerWidth - 220, left) + "px";
    popup.style.top = Math.min(window.innerHeight - 240, top) + "px";
  }
  function closeAutocomplete() {
    const popup = $("sqlAutocomplete");
    if (popup) popup.hidden = true;
    runtime.sql.autocomplete.open = false;
  }
  function handleAutocompleteKeys(e) {
    const ac = runtime.sql.autocomplete;
    if (!ac.open || !ac.items.length) return;
    if (e.key === "ArrowDown") { e.preventDefault(); ac.index = Math.min(ac.items.length - 1, ac.index + 1); renderAutocomplete(); }
    else if (e.key === "ArrowUp") { e.preventDefault(); ac.index = Math.max(0, ac.index - 1); renderAutocomplete(); }
    else if (e.key === "Enter" || e.key === "Tab") { e.preventDefault(); applyAutocomplete(ac.index); }
    else if (e.key === "Escape") { e.preventDefault(); closeAutocomplete(); }
  }
  function applyAutocomplete(index) {
    const ac = runtime.sql.autocomplete;
    const item = ac.items[index];
    const editor = $("sqlEditor");
    if (!item || !editor) return;
    const cursor = editor.selectionStart;
    const before = editor.value.slice(0, cursor);
    const match = before.match(/([A-Za-z_][\w$]*)?$/);
    const prefix = match ? match[1] : "";
    const start = cursor - prefix.length;
    editor.value = editor.value.slice(0, start) + item.insert + editor.value.slice(cursor);
    const caret = start + item.insert.length;
    editor.focus();
    editor.setSelectionRange(caret, caret);
    closeAutocomplete();
    syncSQLEditor();
  }

  // ---------------------------------------------------------------------------
  // AI Data Agent core
  // ---------------------------------------------------------------------------
  const AI_QUICK_PROMPTS = {
    sql: [
      "Show monthly revenue by region for the latest year",
      "Find the top 10 products by total sales",
      "Compare average order value by customer segment",
      "Are there any duplicate or invalid records?",
    ],
    data: [
      "Explain how these databases relate to each other",
      "Which tables should I join across databases, and on which keys?",
      "Find orphaned foreign keys or missing dimension records",
      "Summarize the row counts and key coverage of this workspace",
    ],
    pivot: [
      "Build a pivot of revenue by region and product",
      "Summarize units sold by channel with totals",
      "Compare average deal size by segment",
    ],
    chart: [
      "Show revenue by region as a bar chart",
      "Visualize the monthly trend of revenue",
      "Which chart best explains the mix by product?",
    ],
    dashboard: [
      "Build an executive dashboard from my best assets",
      "Arrange these exhibits as a sales review",
      "Create a dashboard narrative with KPIs and charts",
    ],
    analysis: [
      "What are the most important findings in this data?",
      "Which claims in this analysis need stronger evidence?",
      "Suggest a sharper executive summary",
      "What risks should leadership know about?",
    ],
    automation: [
      "Every Monday at 8am, refresh my sales pivots and export the executive analysis",
      "Each morning, refresh the dashboard and notify me if revenue drops",
      "Weekly, rebuild the sales review and save a CSV of the top products",
    ],
  };
  const AI_TASK_LABEL = { sql: "SQL editor", data: "Data Manager", pivot: "Pivot table", chart: "Pivot chart", dashboard: "Dashboard", analysis: "Analysis", automation: "Automation" };

  function updateAIContext() {
    const source = activeSource();
    const label = $("aiContextLabel");
    const strip = $("aiContextStrip");
    const meta = $("aiContextMeta");
    if (label) label.textContent = AI_TASK_LABEL[runtime.activeTab] || "Data Studio";
    if (strip) strip.textContent = source ? source.name : "No source selected";
    if (meta) {
      const summary = dataCatalog() && dataCatalog().summary;
      meta.textContent = runtime.activeTab === "data" && summary
        ? (summary.databaseCount || 0) + " databases · " + (summary.tableCount || 0) + " tables"
        : runtime.activeTab === "sql" && runtime.sql.result ? (runtime.sql.result.rowCount || 0) + " rows in result" : source ? (source.dialect || kindLabel(source.kind)) : "read-only";
    }
    renderAIPanel();
  }
  function aiText(text) {
    try { return window.StudioI18N && typeof window.StudioI18N.tr === "function" ? window.StudioI18N.tr(text) : text; } catch (e) { return text; }
  }
  function renderAIPanel() {
    const messages = $("aiMessages");
    if (!messages) return;
    if (!runtime.ai.messages.length) {
      const quick = AI_QUICK_PROMPTS[runtime.activeTab] || AI_QUICK_PROMPTS.sql;
      messages.innerHTML = '<div class="ai-empty"><div class="ai-greeting">Make the data answer back.</div><div class="ai-sub">Ask for a query, a pivot, a visual or a decision-ready narrative. Data Agent sees only the schema and a small sample.</div><div class="ai-quick-list">' +
      quick.map((q) => '<button type="button" class="ai-quick" data-quick="' + esc(q) + '">' + icon("sparkle") + "<span>" + esc(q) + "</span></button>").join("") + "</div></div>";
      $$("[data-quick]", messages).forEach((btn) => btn.addEventListener("click", () => { $("aiInput").value = btn.dataset.quick; $("aiInput").focus(); }));
      renderAIQuestionNav();
      return;
    }
    messages.innerHTML = runtime.ai.messages.map((msg, idx) => {
      if (msg.role === "user") {
        return '<div class="ai-msg user" data-ai-msg-index="' + idx + '"><div class="ai-msg-head"><span class="avatar">' + icon("user") + '</span><span>You</span></div><div class="ai-bubble">' + esc(msg.content) + '</div></div>';
      }
      if (msg.role === "loading") {
        return '<div class="ai-msg assistant" data-ai-msg-index="' + idx + '"><div class="ai-msg-head"><span class="avatar">' + icon("sparkle") + '</span><span>' + aiText("Data Agent") + '</span></div><div class="ai-bubble"><span class="ai-thinking"><i></i><i></i><i></i></span> <span class="s-muted">' + esc(msg.content || "Thinking…") + '</span></div></div>';
      }
      if (msg.role === "error") {
        return '<div class="ai-msg assistant" data-ai-msg-index="' + idx + '"><div class="ai-msg-head"><span class="avatar" style="color:var(--studio-danger)">' + icon("warning") + '</span><span>' + aiText("Data Agent") + '</span></div><div class="ai-bubble"><div class="ai-error">' + esc(msg.content) + '</div></div></div>';
      }
      return '<div class="ai-msg assistant" data-ai-msg-index="' + idx + '"><div class="ai-msg-head"><span class="avatar">' + icon("sparkle") + '</span><span>' + aiText("Data Agent") + '</span></div><div class="ai-bubble s-md">' + markdownToHtml(msg.content || "") + '</div><div class="ai-msg-foot"><span>' + esc(msg.meta || "AI") + "</span><span class=\"grow\"></span>" + (msg.actions || []).map((a, i) => '<button type="button" data-ai-action="' + idx + ":" + i + '">' + esc(a.label) + "</button>").join("") + '</div></div>';
    }).join("");
    messages.querySelectorAll("[data-ai-action]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const [mi, ai] = btn.dataset.aiAction.split(":").map(Number);
        const action = (runtime.ai.messages[mi] && runtime.ai.messages[mi].actions || [])[ai];
        if (action && action.run) action.run();
      });
    });
    messages.scrollTop = messages.scrollHeight;
    renderAIQuestionNav();
    if (aiQuestionNavOpen) updateAIQuestionActiveState();
  }
  let aiQuestionNavOpen = false;
  let aiQuestionActiveIndex = null;
  function aiQuestionData() {
    const out = [];
    (runtime.ai.messages || []).forEach((msg, idx) => {
      if (msg.role === "user") out.push({ index: idx, question: String(msg.content || "").trim() });
    });
    return out;
  }
  function markAIQuestionActive(index) {
    aiQuestionActiveIndex = index;
    $$("#aiQuestionList .ai-question-item").forEach((item) => {
      const on = Number(item.dataset.aiMsgIndex) === Number(index);
      item.classList.toggle("active", on);
      if (on) item.setAttribute("aria-current", "true"); else item.removeAttribute("aria-current");
    });
  }
  function updateAIQuestionActiveState() {
    const messages = $("aiMessages");
    const data = aiQuestionData();
    if (!messages || !data.length) return;
    const top = messages.getBoundingClientRect().top + 76;
    let active = data[0].index;
    for (const d of data) {
      const row = messages.querySelector('.ai-msg[data-ai-msg-index="' + d.index + '"]');
      if (!row) continue;
      if (row.getBoundingClientRect().top <= top) active = d.index; else break;
    }
    markAIQuestionActive(active);
  }
  function setAIQuestionPanelOpen(open) {
    const dock = $("aiQuestionNav"), panel = $("aiQuestionPanel"), bubble = $("aiQuestionBubble");
    if (!dock || !panel || !bubble) return;
    const next = !!open && !dock.hidden;
    aiQuestionNavOpen = next;
    dock.classList.toggle("open", next);
    panel.hidden = !next;
    bubble.setAttribute("aria-expanded", next ? "true" : "false");
    if (next) updateAIQuestionActiveState();
  }
  function jumpToAIMessage(index) {
    const messages = $("aiMessages");
    if (!messages) return;
    const row = messages.querySelector('.ai-msg[data-ai-msg-index="' + index + '"]');
    if (!row) return;
    const r = messages.getBoundingClientRect(), rr = row.getBoundingClientRect();
    const target = messages.scrollTop + (rr.top - r.top) - 16;
    messages.scrollTo({ top: Math.max(0, target), behavior: "smooth" });
    row.classList.remove("flash");
    void row.offsetWidth;
    row.classList.add("flash");
    setTimeout(() => row.classList.remove("flash"), 1400);
    markAIQuestionActive(index);
  }
  function renderAIQuestionNav() {
    const dock = $("aiQuestionNav"), bubble = $("aiQuestionBubble"), panel = $("aiQuestionPanel"), list = $("aiQuestionList");
    const count = $("aiQuestionCount"), panelCount = $("aiQuestionPanelCount");
    if (!dock || !bubble || !panel || !list) return;
    const data = aiQuestionData();
    if (!data.length) {
      dock.hidden = true; aiQuestionNavOpen = false; aiQuestionActiveIndex = null;
      panel.hidden = true; bubble.setAttribute("aria-expanded", "false"); list.innerHTML = "";
      return;
    }
    dock.hidden = false;
    if (count) count.textContent = String(data.length);
    if (panelCount) panelCount.textContent = String(data.length);
    panel.hidden = !aiQuestionNavOpen;
    dock.classList.toggle("open", aiQuestionNavOpen);
    bubble.setAttribute("aria-expanded", aiQuestionNavOpen ? "true" : "false");
    list.innerHTML = "";
    data.forEach((d, n) => {
      const item = document.createElement("button");
      item.type = "button"; item.className = "ai-question-item"; item.dataset.aiMsgIndex = String(d.index); item.title = d.question || "";
      const idx = document.createElement("span"); idx.className = "ai-question-item-index"; idx.textContent = String(n + 1);
      const txt = document.createElement("span"); txt.className = "ai-question-item-text"; txt.textContent = d.question || "…";
      item.appendChild(idx); item.appendChild(txt);
      item.addEventListener("click", () => { jumpToAIMessage(d.index); setAIQuestionPanelOpen(false); });
      list.appendChild(item);
    });
    if (data.some(d => d.index === aiQuestionActiveIndex)) markAIQuestionActive(aiQuestionActiveIndex);
    else updateAIQuestionActiveState();
  }

  function appendAIMessage(role, content, data, actions) {
    runtime.ai.messages.push({ role, content, meta: data ? ((data.model || "DeepSeek") + " · " + fmtDuration(data.elapsedMs)) : "", actions: actions || [] });
    renderAIPanel();
  }
  function setAIBusy(busy, text) {
    runtime.ai.busy = busy;
    const send = $("aiSendBtn");
    if (send) send.disabled = busy;
    if (busy) {
      runtime.ai.messages.push({ role: "loading", content: text || "Thinking…" });
      renderAIPanel();
    } else {
      runtime.ai.messages = runtime.ai.messages.filter((m) => m.role !== "loading");
      renderAIPanel();
    }
  }
  function buildAIBaseContext(extra) {
    const source = activeSource();
    const schema = source ? runtime.schemas.get(source.id) : null;
    const query = activeQuery();
    const result = runtime.sql.result || (query && runtime.results.get(query.id));
    const tables = ((extra && extra.schema && extra.schema.tables) || (schema && schema.tables) || (source && source.tables) || []).slice(0, 30).map((t) => ({
      name: t.name, schema: t.schema, type: t.type,
      columns: (t.columns || []).slice(0, 80).map((c) => ({ name: c.name, type: c.type, pk: !!c.pk })),
    }));
    const context = {
      source: source ? { name: source.name, kind: source.kind, dialect: source.dialect || kindLabel(source.kind) } : null,
      tables: tables,
      query: query ? { name: query.name, sql: query.sql } : null,
      result: result ? {
        columns: result.columns,
        columnTypes: result.columnTypes,
        sample: (result.rows || []).slice(0, 8),
        rowCount: result.rowCount,
        statistics: computeColumnStats(result),
      } : null,
      assets: listAssetsForAI(),
      tab: runtime.activeTab,
    };
    if (runtime.activeTab === "data") {
      const catalog = dataCatalog();
      if (catalog) {
        context.dataManager = {
          mode: runtime.data.mode,
          selected: runtime.data.selected || "",
          filters: (runtime.data.grid.filters || []).map((filter) => ({ column: filter.column, op: filter.op, value: filter.value, value2: filter.value2 })),
          match: runtime.data.grid.match,
          quickFilter: runtime.data.grid.filter,
          databases: (catalog.databases || []).slice(0, 8).map((db) => ({
            name: db.name,
            kind: db.kind,
            tables: (db.tables || []).slice(0, 30).map((table) => ({
              name: table.name,
              rowCount: table.rowCount,
              columns: (table.columns || []).slice(0, 40).map((col) => ({ name: col.name, type: col.type, pk: !!col.pk, fk: !!col.fk })),
            })),
          })),
          relationships: (catalog.relationships || []).slice(0, 60).map((rel) => ({
            from: rel.from.databaseName + "." + rel.from.table + "." + rel.from.column,
            to: rel.to.databaseName + "." + rel.to.table + "." + rel.to.column,
            kind: rel.kind,
            cardinality: rel.cardinality,
            via: rel.via ? rel.via.table : "",
            confidence: rel.confidence,
            crossDatabase: rel.crossDatabase,
          })),
        };
      }
    }
    return Object.assign(context, extra || {});
  }
  function listAssetsForAI() {
    return [
      ...state.pivots.map((p) => ({ id: p.id, type: "pivot", name: p.name, queryId: p.queryId, config: { rows: p.rows, columns: p.columns, values: p.values } })),
      ...state.charts.map((c) => ({ id: c.id, type: "chart", name: c.name, chartType: c.type, pivotId: c.pivotId, queryId: c.queryId })),
      ...state.dashboards.map((d) => ({ id: d.id, type: "dashboard", name: d.name, widgets: (d.widgets || []).length })),
      ...state.analyses.map((a) => ({ id: a.id, type: "analysis", name: a.name, sections: (a.sections || []).length })),
      ...state.queries.map((q) => ({ id: q.id, type: "query", name: q.name, sourceId: q.sourceId })),
    ].slice(0, 60);
  }
  async function aiTask(task, prompt, context, options) {
    const opts = options || {};
    const model = opts.model || ($("aiModelSelect") ? $("aiModelSelect").value : state.settings.aiModel || "deepseek");
    const data = await postJSON("/api/studio/ai", {
      task,
      prompt,
      model,
      context: context || {},
      history: opts.history || [],
    });
    runtime.lastAIUsage = data.usage || runtime.lastAIUsage;
    return data;
  }
  function aiTaskForTab() {
    return ({ sql: "nl2sql", pivot: "pivot", chart: "chart", dashboard: "dashboard", automation: "automation", analysis: "chat" })[runtime.activeTab] || "chat";
  }
  function buildTaskContextForTab() {
    const base = buildAIBaseContext();
    if (runtime.activeTab === "pivot") {
      const pivot = activePivot();
      base.pivot = pivot ? { name: pivot.name, rows: pivot.rows, columns: pivot.columns, values: pivot.values, filters: pivot.filters } : null;
      base.columns = currentDatasetColumns();
      base.sample = currentDatasetSample();
    }
    if (runtime.activeTab === "chart") {
      const chart = activeChart();
      base.chart = chart ? { name: chart.name, type: chart.type, pivotId: chart.pivotId, queryId: chart.queryId, x: chart.x, value: chart.value } : null;
      base.columns = currentDatasetColumns();
      base.sample = currentDatasetSample();
    }
    if (runtime.activeTab === "dashboard") {
      base.dashboard = activeDashboard() ? { name: activeDashboard().name, widgets: activeDashboard().widgets } : null;
      base.assets = listAssetsForAI();
    }
    if (runtime.activeTab === "automation") {
      base.automation = activeAutomation() ? { name: activeAutomation().name, trigger: activeAutomation().trigger, steps: activeAutomation().steps } : null;
      base.assets = listAssetsForAI();
    }
    if (runtime.activeTab === "analysis") {
      const analysis = activeAnalysis();
      base.analysis = analysis ? { name: analysis.name, goal: analysis.goal, sections: (analysis.sections || []).map((s) => ({ title: s.title, content: (s.content || "").slice(0, 2000) })) } : null;
      base.attachments = analysis ? (analysis.attachments || []) : [];
    }
    return base;
  }
  async function sendAIPrompt() {
    if (runtime.ai.busy) return;
    const input = $("aiInput");
    const prompt = input ? input.value.trim() : "";
    if (!prompt) return;
    if (input) input.value = "";
    await runCopilotPrompt(prompt, { source: "chat" });
  }
  async function runCopilotPrompt(prompt, options) {
    if (runtime.ai.busy) return;
    const opts = options || {};
    const task = opts.task || aiTaskForTab();
    const history = task === "chat"
      ? runtime.ai.messages.filter((m) => m.role === "user" || m.role === "assistant").slice(-8).map((m) => ({ role: m.role, content: m.content }))
      : [];
    appendAIMessage("user", prompt);
    setAIBusy(true, "Reading the workspace…");
    const context = buildTaskContextForTab();
    try {
      const data = await aiTask(task, prompt, context, { history });
      setAIBusy(false);
      if (task === "nl2sql") {
        applySQLFromAI(data.result, data);
      } else if (task === "pivot") {
        applyPivotFromAI(data.result, data);
      } else if (task === "chart") {
        applyChartFromAI(data.result, data);
      } else if (task === "dashboard") {
        applyDashboardFromAI(data.result, data);
      } else if (task === "automation") {
        applyAutomationFromAI(data.result, data);
      } else if (task === "chat") {
        appendAIMessage("assistant", data.result.markdown || "", data);
      } else {
        appendAIMessage("assistant", data.result.explanation || data.result.markdown || "Done.", data);
      }
    } catch (err) {
      setAIBusy(false);
      appendAIMessage("error", err.message);
    }
  }
  function applySQLFromAI(result, data) {
    if (!result || !result.sql) {
      appendAIMessage("assistant", "I couldn't build a safe query from that request." + (result && result.warnings ? "\n\n" + result.warnings.join("\n") : ""), data || null);
      return;
    }
    activateTab("sql");
    const source = activeSource();
    if (!source) { appendAIMessage("error", "Add a data source first so the SQL can be applied."); return; }
    if (!activeQuery() || activeQuery().sourceId !== source.id) ensureQueryForSource(source);
    setSQLText(result.sql);
    const q = activeQuery();
    if (q && result.title) { q.name = result.title; $("sqlQueryName").value = result.title; }
    renderSQLView();
    markDirty();
    appendAIMessage("assistant", (result.explanation || "SQL applied to the editor.") + "\n\nThe query is in the editor and has not run yet.", data || null, [
      { label: "Run query", run: () => runSQL({ sql: result.sql, insight: false }) },
    ]);
  }
  function pushCopilotError(err) {
    appendAIMessage("error", err && err.message ? err.message : String(err));
  }
  function bindAIEvents() {
    $("aiSendBtn").addEventListener("click", sendAIPrompt);
    $("aiCloseBtn").addEventListener("click", toggleAI);
    $("aiModelSelect").addEventListener("change", (e) => { state.settings.aiModel = e.target.value; markDirtyQuiet(); });
    $("aiInput").addEventListener("keydown", (e) => {
      if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); sendAIPrompt(); }
    });
    $("aiInput").addEventListener("input", (e) => { e.target.style.height = "auto"; e.target.style.height = Math.min(150, e.target.scrollHeight) + "px"; });
    const aiReopen = $("studioAIReopenBtn"); if (aiReopen) aiReopen.addEventListener("click", toggleAI);
    const aiBubble = $("aiQuestionBubble"), aiDock = $("aiQuestionNav"), aiMessages = $("aiMessages");
    if (aiBubble) aiBubble.addEventListener("click", (e) => { e.stopPropagation(); setAIQuestionPanelOpen(!aiQuestionNavOpen); });
    $("aiQuestionPanelClose") && $("aiQuestionPanelClose").addEventListener("click", (e) => { e.stopPropagation(); setAIQuestionPanelOpen(false); aiBubble && aiBubble.focus(); });
    if (aiDock) aiDock.addEventListener("click", (e) => e.stopPropagation());
    document.addEventListener("click", (e) => { if (aiQuestionNavOpen && aiDock && !aiDock.contains(e.target)) setAIQuestionPanelOpen(false); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && aiQuestionNavOpen) { setAIQuestionPanelOpen(false); aiBubble && aiBubble.focus(); } });
    if (aiMessages) aiMessages.addEventListener("scroll", () => { if (aiQuestionNavOpen) updateAIQuestionActiveState(); }, { passive: true });
  }

  // ---------------------------------------------------------------------------
  // Shared chart tooltip + redraw
  // ---------------------------------------------------------------------------
  function redrawVisibleCharts() {
    if (!isStudioOpen()) return;
    if (runtime.activeTab === "chart") renderChartPreview();
    if (runtime.activeTab === "dashboard") renderDashboardWidgets();
    if (runtime.activeTab === "sql" && runtime.sql.result && runtime.sql.resultPane === "chart") renderResultChart(runtime.sql.result);
    if (runtime.activeTab === "analysis") drawAnalysisCharts();
  }
  // Drawing lives in studio_charts.js (window.StudioCharts); these wrappers keep one call surface
  // for the SQL visual, Pivot Chart, Dashboard, Analysis and the exports.
  const SC_CHARTS = window.StudioCharts;
  const CHART_TYPES = SC_CHARTS.TYPES.map((t) => ({ id: t.id, label: t.label, group: t.group, hint: t.hint }));
  const CHART_PALETTE_OPTIONS = SC_CHARTS.PALETTES.map((p) => ({ id: p.id, label: p.label }));
  const CHART_FORMAT_OPTIONS = [
    { id: "auto", label: "Auto" },
    { id: "number", label: "Number" },
    { id: "compact", label: "Compact (K / M / B)" },
    { id: "percent", label: "Percent (%)" },
    { id: "currency", label: "Currency ($)" },
  ];
  const CHART_SORT_OPTIONS = [
    { id: "", label: "Data order" },
    { id: "desc", label: "Largest first" },
    { id: "asc", label: "Smallest first" },
  ];
  const CHART_CF_OPTIONS = [
    { id: "none", label: "Off" },
    { id: "threshold", label: "Above / below a threshold" },
    { id: "gradient", label: "Intensity gradient" },
  ];
  function drawChart(host, data, config, options) {
    return SC_CHARTS.draw(host, data, config, options);
  }
  // One consistent empty / loading / error panel for every chart surface.
  function chartState(kind, title, message) {
    return SC_CHARTS.stateHtml(kind, title, message);
  }
  function chartFileName(name, ext) {
    return (String(name || "chart").replace(/[^\w.-]+/g, "_") || "chart") + "." + ext;
  }
  function chartBackground() {
    return cssVar("--bg-1") || "#ffffff";
  }

  // ---------------------------------------------------------------------------
  // Pivot table
  // ---------------------------------------------------------------------------
  function activePivot() {
    return pivotById(runtime.activePivotId);
  }
  function activeChart() {
    return chartById(runtime.activeChartId);
  }
  function activeDashboard() {
    return dashboardById(runtime.activeDashboardId);
  }
  function activeAnalysis() {
    return analysisById(runtime.activeAnalysisId);
  }
  function activeAutomation() {
    return automationById(runtime.activeAutomationId);
  }
  function latestQueryForSource(sourceId) {
    return state.queries
      .filter((q) => !sourceId || q.sourceId === sourceId)
      .sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")))[0] || null;
  }
  function currentPivotQuery() {
    const pivot = activePivot();
    if (pivot) {
      const q = queryById(pivot.queryId);
      if (q) return q;
      const fallback = latestQueryForSource(activeSource() ? activeSource().id : null);
      if (fallback) pivot.queryId = fallback.id;
      return fallback;
    }
    return activeQuery() || latestQueryForSource(activeSource() ? activeSource().id : null);
  }
  function currentDatasetResult() {
    const query = currentPivotQuery();
    return query ? runtime.results.get(query.id) || null : null;
  }
  function currentDatasetColumns() {
    const result = currentDatasetResult();
    return result ? result.columns : [];
  }
  function currentDatasetSample() {
    const result = currentDatasetResult();
    return result ? (result.rows || []).slice(0, 10) : [];
  }
  function inferFieldKind(name, type) {
    const t = String(type || "").toLowerCase();
    if (/int|dec|num|real|double|float|money|numeric/.test(t)) return "num";
    if (/date|time|timestamp/.test(t)) return "date";
    if (!t) {
      const lower = String(name || "").toLowerCase();
      if (/(revenue|amount|sales|price|cost|units|qty|quantity|count|total|margin|profit|rate|score|age)/.test(lower)) return "num";
    }
    return "text";
  }
  function ensureStaticExhibitAssets(analysis) {
    if (!analysis) return;
    (analysis.attachments || []).forEach((att) => {
      if (att.type === "pivot") {
        const p = pivotById(att.id);
        if (!p) return;
        if (!p.rows.length && !p.values.length) {
          const r = runtime.results.get(p.queryId);
          if (r) autoConfigurePivot(p, r);
        }
        const table = computePivotData(p);
        if (table) runtime.pivotCache.set(p.id, { table: table, builtAt: Date.now(), queryId: p.queryId });
      }
    });
  }
  function columnKindMap(result) {
    const map = {};
    if (!result) return map;
    (result.columns || []).forEach((col, i) => {
      map[col] = inferFieldKind(col, (result.columnTypes || [])[i] || "");
      if (map[col] !== "num") {
        const sample = (result.rows || []).slice(0, 40).map((r) => r[i]).filter((v) => v != null && v !== "");
        if (sample.length && sample.every((v) => toNum(v) != null) && !/id$/i.test(col)) map[col] = "num";
      }
    });
    return map;
  }
  function ensurePivotForView() {
    if (runtime.activePivotId && pivotById(runtime.activePivotId)) return activePivot();
    if (state.pivots.length) {
      runtime.activePivotId = state.pivots[state.pivots.length - 1].id;
      return activePivot();
    }
    const query = activeQuery() || latestQueryForSource(activeSource() ? activeSource().id : null);
    if (!query) return null;
    return newPivot({ queryId: query.id, silent: true });
  }
  function newPivot(options) {
    const opts = options || {};
    const query = queryById(opts.queryId) || activeQuery() || latestQueryForSource(activeSource() ? activeSource().id : null);
    if (!query) { toast("Run a SQL query first to create a pivot dataset", "error"); activateTab("sql"); return null; }
    const pivot = {
      id: uid("pivot"),
      name: opts.name || "Pivot " + (state.pivots.length + 1),
      queryId: query.id,
      rows: [],
      columns: [],
      values: [],
      filters: [],
      numberFormat: "auto",
      showHeatmap: false,
      showTotals: false,
      sort: { by: "row", index: 0, dir: "asc" },
      createdAt: new Date().toISOString(),
    };
    state.pivots.push(pivot);
    runtime.activePivotId = pivot.id;
    if (!opts.silent) {
      activateTab("pivot");
      renderPivotView();
      markDirty();
    }
    return pivot;
  }
  function renderPivotView() {
    if (!runtime.loaded) return;
    const pivot = ensurePivotForView();
    const select = $("pivotSelect");
    if (select) {
      select.innerHTML = state.pivots.length ? state.pivots.map((p) => '<option value="' + p.id + '">' + esc(p.name || "Untitled pivot") + "</option>").join("") : '<option value="">No pivots</option>';
      if (pivot) select.value = pivot.id;
    }
    const nameInput = $("pivotName");
    if (nameInput) nameInput.value = pivot ? pivot.name || "" : "";
    updateTabBadges();
    if (!pivot) {
      $("pivotFieldList").innerHTML = '<div class="studio-tree-empty">Run a SQL query, then come back to shape a pivot.</div>';
      setPivotEmpty(true);
      $("pivotDataset").innerHTML = '<option value="">No datasets</option>';
      return;
    }
    const dataset = $("pivotDataset");
    if (dataset) {
      const queries = state.queries.slice().sort((a, b) => String(b.updatedAt || "").localeCompare(String(a.updatedAt || "")));
      dataset.innerHTML = queries.length ? queries.map((q) => {
        const src = sourceForQuery(q);
        return '<option value="' + q.id + '">' + esc(q.name || "Untitled query") + (src ? " — " + esc(src.name) : "") + "</option>";
      }).join("") : '<option value="">No datasets</option>';
      dataset.value = pivot.queryId || "";
    }
    // Pull the dataset if it is not cached; then draw fields.
    const cached = runtime.results.get(pivot.queryId);
    if (!cached) {
      setPivotEmpty(false);
      $("pivotFieldList").innerHTML = '<div class="studio-tree-empty"><span class="s-loading"><i></i> Loading dataset…</span></div>';
      $("pivotGridWrap").innerHTML = '<div class="s-empty" style="min-height:240px"><div class="s-empty-icon">' + icon("table") + '</div><h3>Loading dataset</h3><p>Running the linked query once to shape this pivot.</p></div>';
      $("pivotTableShell").classList.remove("s-hidden");
      const empty = $("pivotEmpty"); if (empty) empty.classList.add("s-hidden");
      ensureDataset(pivot.queryId, false, { reason: "pivot" }).then((result) => {
        if (!result) return;
        if (!pivot.rows.length && !pivot.values.length) autoConfigurePivot(pivot, result);
        renderPivotView();
      }).catch((err) => {
        $("pivotGridWrap").innerHTML = pivotErrorMarkup(err.message);
        bindPivotError();
      });
      return;
    }
    if (!pivot.rows.length && !pivot.values.length) autoConfigurePivot(pivot, cached);
    renderPivotFields(pivot, cached);
    renderPivotZones(pivot, cached);
    const missingFields = [...(pivot.rows || []), ...(pivot.columns || []), ...(pivot.values || []).map((v) => v.field)]
      .filter((f) => !(cached.columns || []).includes(f));
    const table = computePivotData(pivot);
    if (table) {
      setPivotEmpty(false);
      $("pivotTableShell").classList.remove("s-hidden");
      if (table.measureCols.length) renderPivotTable(pivot, table);
      else {
        $("pivotGridWrap").innerHTML = '<div class="s-empty" style="min-height:220px"><div class="s-empty-icon">' + icon("columns") + '</div><h3>Add a measure</h3><p>Drag a numeric field into Values to calculate the pivot.</p></div>';
        $("pivotTableShell").classList.remove("s-hidden");
      }
      if (missingFields.length) {
        const badge = $("pivotRowsBadge");
        if (badge) { badge.textContent = "Needs update"; badge.className = "s-badge warn"; }
        const meta = $("pivotMeta");
        if (meta) meta.textContent = "Dataset columns changed · missing: " + unique(missingFields).join(", ");
        const foot = $("pivotFooterMeta");
        if (foot) foot.textContent = "Update the pivot fields or rebuild it with AI to match the new dataset.";
      } else {
        const badge = $("pivotRowsBadge");
        if (badge) badge.className = "s-badge accent";
      }
    }
    // Sync settings controls.
    const fmt = $("pivotNumberFormat");
    if (fmt) fmt.value = pivot.numberFormat || "auto";
    const heat = $("pivotHeatmap"); if (heat) heat.checked = !!pivot.showHeatmap;
    const totals = $("pivotTotals"); if (totals) totals.checked = !!pivot.showTotals;
    const rowsCount = $("pivotRowsCount"); if (rowsCount) rowsCount.textContent = String((pivot.rows || []).length);
    const colsCount = $("pivotColumnsCount"); if (colsCount) colsCount.textContent = String((pivot.columns || []).length);
    const valsCount = $("pivotValuesCount"); if (valsCount) valsCount.textContent = String((pivot.values || []).length);
    const filtersCount = $("pivotFiltersCount"); if (filtersCount) filtersCount.textContent = String((pivot.filters || []).length);
  }
  function autoConfigurePivot(pivot, result) {
    if (!result || !result.columns || !result.columns.length) return pivot;
    const kinds = columnKindMap(result);
    const numeric = result.columns.filter((c) => kinds[c] === "num");
    const categorical = result.columns.filter((c) => kinds[c] !== "num");
    const lowCardinality = (col) => {
      const i = result.columns.indexOf(col);
      return new Set((result.rows || []).slice(0, 300).map((r) => r[i])).size <= 40;
    };
    const rowField = categorical.find(lowCardinality) || categorical[0] || result.columns[0];
    pivot.rows = rowField ? [rowField] : [];
    if (numeric.length) pivot.values = [{ field: numeric[0], agg: "sum" }];
    else pivot.values = [{ field: result.columns[0], agg: "count" }];
    pivot.columns = [];
    pivot.filters = [];
    return pivot;
  }
  async function ensureDataset(queryId, force, options) {
    const opts = options || {};
    const query = queryById(queryId);
    if (!query) return null;
    if (!force && runtime.results.has(query.id)) return runtime.results.get(query.id);
    const source = sourceForQuery(query);
    if (!source) throw new Error("The dataset's source is no longer available.");
    if (!String(query.sql || "").trim()) throw new Error("The dataset query is empty. Edit it in SQL Editor first.");
    setStudioStatus("Loading " + (query.name || "dataset") + "…");
    try {
      const result = await postJSON("/api/studio/query", {
        source: sourcePayload(source),
        sql: query.sql,
        limit: opts.limit || 1000,
      });
      result.sql = query.sql;
      runtime.results.set(query.id, result);
      query.lastRun = { at: new Date().toISOString(), ms: result.elapsedMs, rows: result.rowCount, error: "" };
      source.status = "connected";
      updateTopbar(activeSource());
      renderSources();
      markDirtyQuiet();
      return result;
    } catch (err) {
      setStudioStatus("Dataset failed: " + err.message);
      throw err;
    }
  }
  function renderPivotFields(pivot, result) {
    const list = $("pivotFieldList");
    if (!list) return;
    const kinds = columnKindMap(result);
    $("pivotFieldCount").textContent = String(result.columns.length);
    list.innerHTML = result.columns.map((col) => {
      const kind = kinds[col] || "text";
      return '<div class="pivot-field" draggable="true" data-field="' + esc(col) + '" data-type="' + kind + '" title="Drag to a zone, or double-click to add"><span class="type-dot"></span><span class="name" data-no-i18n>' + esc(fieldLabel(col)) + '</span><span class="type">' + (kind === "num" ? "123" : kind === "date" ? "date" : "abc") + "</span></div>";
    }).join("");
  }
  function renderPivotZones(pivot, result) {
    ["rows", "columns", "values", "filters"].forEach((zone) => {
      const el = $("pivotZone" + zone.charAt(0).toUpperCase() + zone.slice(1));
      if (!el) return;
      const items = pivot[zone] || [];
      if (!items.length) {
        const placeholders = {
          rows: "Drop category fields here",
          columns: "Optional: split measures across categories",
          values: "Drop numeric fields here",
          filters: "Filter the dataset",
        };
        el.innerHTML = '<div class="pivot-zone-empty">' + placeholders[zone] + "</div>";
        return;
      }
      if (zone === "values") {
        el.innerHTML = items.map((item, i) => '<span class="zone-pill"><span class="pill-name" data-no-i18n title="' + esc(fieldLabel(item.field)) + '">' + esc(fieldLabel(item.field)) + '</span><select data-agg="' + i + '" title="Aggregation">' +
          ["sum", "avg", "count", "min", "max", "countDistinct"].map((agg) => '<option value="' + agg + '"' + (item.agg === agg ? " selected" : "") + ">" + aggLabel(agg) + "</option>").join("") +
          '</select><button type="button" data-remove="' + i + '" title="Remove">✕</button></span>').join("");
      } else if (zone === "filters") {
        el.innerHTML = items.map((item, i) => '<span class="zone-pill"><span class="pill-name" data-no-i18n title="' + esc(filterLabel(item)) + '">' + esc(filterLabel(item)) + '</span><button type="button" data-remove="' + i + '" title="Remove">✕</button></span>').join("");
      } else {
        el.innerHTML = items.map((field, i) => '<span class="zone-pill"><span class="pill-name" data-no-i18n title="' + esc(fieldLabel(field)) + '">' + esc(fieldLabel(field)) + '</span><button type="button" data-remove="' + i + '" title="Remove">✕</button></span>').join("");
      }
    });
  }
  function aggLabel(agg) {
    const label = ({ sum: "Sum", avg: "Avg", count: "Count", min: "Min", max: "Max", countDistinct: "Distinct" })[agg] || agg;
    return window.StudioI18N ? window.StudioI18N.tr(label) : label;
  }
  // Friendly field labels for the built-in insurance demo. User workspaces keep
  // their original column names untouched.
  const DEMO_FIELD_LABELS = {
    en: {
      month: "Month", month_num: "Month no.", quarter: "Quarter", product_line: "Product line", region: "Region", channel: "Channel",
      policies_new: "New policies", policies_renewal: "Renewal policies", lapsed_policies: "Lapsed policies",
      new_premium: "New premium", renewal_premium: "Renewal premium", total_premium: "Total premium",
      premium_m: "Premium (¥M)", new_premium_m: "New premium (¥M)", renewal_premium_m: "Renewal premium (¥M)",
      claims_paid: "Claims paid", claims_m: "Claims (¥M)", commission: "Commission", expenses: "Expenses",
      new_customers: "New customers", target_premium: "Target premium", target_m: "Target (¥M)",
      prior_year_premium: "Prior-year premium", prior_m: "Prior year (¥M)",
      retention_rate: "Retention", retention_pct: "Retention (%)", loss_ratio: "Loss ratio", loss_ratio_pct: "Loss ratio (%)",
      policies: "Policies", new_policies: "New policies", annual_target_m: "Annual target (¥M)",
      attainment_pct: "Attainment (%)", gap_m: "Gap (¥M)", owner: "Owner", avg_premium: "Avg premium", cost_ratio_pct: "Cost ratio (%)",
      target_attainment_pct: "Target attainment (%)", yoy_growth_pct: "YoY growth (%)",
      commission_ratio_pct: "Commission ratio (%)", expense_ratio_pct: "Expense ratio (%)", renewal_share_pct: "Renewal share (%)",
    },
    zh: {
      month: "月份", month_num: "月份序号", quarter: "季度", product_line: "产品线", region: "区域", channel: "渠道",
      policies_new: "新单件数", policies_renewal: "续期件数", lapsed_policies: "流失件数",
      new_premium: "新单保费", renewal_premium: "续期保费", total_premium: "总保费",
      premium_m: "保费（百万元）", new_premium_m: "新单保费（百万元）", renewal_premium_m: "续期保费（百万元）",
      claims_paid: "赔付支出", claims_m: "赔付（百万元）", commission: "佣金", expenses: "费用",
      new_customers: "新客户", target_premium: "目标保费", target_m: "目标保费（百万元）",
      prior_year_premium: "上年保费", prior_m: "上年保费（百万元）",
      retention_rate: "续保率", retention_pct: "续保率 (%)", loss_ratio: "赔付率", loss_ratio_pct: "赔付率 (%)",
      policies: "保单件数", new_policies: "新单件数", annual_target_m: "年度目标（百万元）",
      attainment_pct: "达成率 (%)", gap_m: "缺口（百万元）", owner: "负责人", avg_premium: "件均保费", cost_ratio_pct: "成本率 (%)",
      target_attainment_pct: "目标达成率 (%)", yoy_growth_pct: "同比增长 (%)",
      commission_ratio_pct: "佣金率 (%)", expense_ratio_pct: "费用率 (%)", renewal_share_pct: "续期占比 (%)",
    },
  };
  function fieldLabel(name) {
    if (!runtime.demoMode) return name;
    const lang = window.StudioI18N ? window.StudioI18N.lang() : "zh";
    const labels = DEMO_FIELD_LABELS[lang] || DEMO_FIELD_LABELS.zh;
    return labels[name] || name;
  }
  function filterLabel(filter) {
    const opLabels = { equals: "=", notEquals: "≠", contains: "contains", notEmpty: "not empty", isEmpty: "is empty", gt: ">", gte: "≥", lt: "<", lte: "≤" };
    return fieldLabel(filter.field) + " " + (opLabels[filter.op] || filter.op) + (filter.value ? " " + filter.value : "");
  }
  function demoText(en, zh) {
    const zhMode = (window.StudioI18N ? window.StudioI18N.lang() : "zh") === "zh";
    if (runtime.demoMode) return zhMode ? zh : en;
    // Non-demo labels are generated into .s-grid (excluded from the i18n DOM walker), so
    // translate them explicitly here.
    return zhMode && window.StudioI18N ? window.StudioI18N.tr(en) : en;
  }
  function addPivotField(zone, field, sourceType) {
    const pivot = activePivot();
    if (!pivot || !field) return;
    if (zone === "filters") { openPivotFilterModal(null, field); return; }
    if (zone === "values") {
      if (pivot.values.some((v) => v.field === field)) { toast("That field is already a value. Change its aggregation instead.", "ok", 2200); return; }
      const kind = (columnKindMap(currentDatasetResult())[field]) || sourceType;
      pivot.values.push({ field, agg: kind === "num" ? (pivot.numberFormat === "percent" ? "avg" : "sum") : "count" });
    } else {
      if (pivot[zone].includes(field)) return;
      if (pivot[zone].length >= (zone === "rows" ? 4 : 3)) { toast("Use up to " + (zone === "rows" ? 4 : 3) + " " + zone + " fields for a readable pivot", "error", 3000); return; }
      pivot[zone].push(field);
    }
    pivot.sort = { by: "row", index: 0, dir: "asc" };
    renderPivotView();
    markDirty();
  }
  function removePivotField(zone, index) {
    const pivot = activePivot();
    if (!pivot) return;
    if (zone === "values") pivot.values.splice(index, 1);
    else if (zone === "filters") pivot.filters.splice(index, 1);
    else pivot[zone].splice(index, 1);
    renderPivotView();
    markDirty();
  }
  function computePivotData(pivot) {
    const result = runtime.results.get(pivot.queryId);
    if (!result || !result.columns) return null;
    const columns = result.columns;
    const rows = result.rows || [];
    const rowFields = (pivot.rows || []).filter((f) => columns.includes(f));
    const colFields = (pivot.columns || []).filter((f) => columns.includes(f));
    const values = (pivot.values || []).filter((v) => columns.includes(v.field));
    if (!values.length) return { rowLabels: [], measureCols: [], rows: [], grandTotals: [], meta: { rawRows: rows.length, shownRows: 0 } };
    const indices = {
      rows: rowFields.map((f) => columns.indexOf(f)),
      cols: colFields.map((f) => columns.indexOf(f)),
      values: values.map((v) => columns.indexOf(v.field)),
    };
    const filtered = rows.filter((row) => (pivot.filters || []).every((filter) => pivotFilterMatches(row, columns, filter)));
    const rowMap = new Map();
    const colMap = new Map();
    const grand = values.map(() => []);
    filtered.forEach((row) => {
      const rowVals = indices.rows.map((i) => row[i]);
      const colVals = indices.cols.map((i) => row[i]);
      const rowKey = JSON.stringify(rowVals);
      const colKey = JSON.stringify(colVals);
      if (!rowMap.has(rowKey)) {
        const item = { key: rowKey, labels: rowVals, cells: new Map(), allValues: values.map(() => []) };
        rowMap.set(rowKey, item);
      }
      if (!colMap.has(colKey)) colMap.set(colKey, { key: colKey, labels: colVals });
      const rowItem = rowMap.get(rowKey);
      values.forEach((spec, vi) => {
        const raw = row[indices.values[vi]];
        rowItem.allValues[vi].push(raw);
        grand[vi].push(raw);
        const cellKey = colKey + "|" + vi;
        if (!rowItem.cells.has(cellKey)) rowItem.cells.set(cellKey, []);
        rowItem.cells.get(cellKey).push(raw);
      });
    });
    const colGroups = Array.from(colMap.values());
    if (!colGroups.length) colGroups.push({ key: "[]", labels: [] });
    const measureCols = [];
    const multiValue = values.length > 1;
    colGroups.forEach((cg) => {
      values.forEach((spec, vi) => {
        const agg = spec.agg || "sum";
        let label = aggLabel(agg) + " of " + fieldLabel(spec.field);
        if (colGroups.length > 1 || colFields.length) {
          const colLabel = cg.labels.length ? cg.labels.join(" · ") : "Total";
          label = (multiValue ? aggLabel(agg) + " " + fieldLabel(spec.field) + " · " + colLabel : colLabel + " · " + (colGroups.length === 1 ? aggLabel(agg) + " " + fieldLabel(spec.field) : aggLabel(agg) + " " + fieldLabel(spec.field)));
          if (multiValue) label = aggLabel(agg) + " " + fieldLabel(spec.field) + " · " + colLabel;
        }
        measureCols.push({ label: label, colKey: cg.key, valueSpec: spec, vi: vi, colLabels: cg.labels, agg: agg });
      });
    });
    const outRows = Array.from(rowMap.values()).map((rowItem) => {
      const cells = measureCols.map((mc) => aggregateValues(rowItem.cells.get(mc.colKey + "|" + mc.vi) || [], mc.agg));
      const rowTotals = values.map((spec, vi) => aggregateValues(rowItem.allValues[vi] || [], spec.agg || "sum"));
      return { labels: rowItem.labels, cells: cells, rowTotals: rowTotals, sortValue: cells[0] };
    });
    // Sorting: row dimension or a measure column.
    const sort = pivot.sort || { by: "row", index: 0, dir: "asc" };
    const dir = sort.dir === "desc" ? -1 : 1;
    if (sort.by === "value" && measureCols[sort.index]) {
      outRows.sort((a, b) => (toNum(a.cells[sort.index]) || 0) - (toNum(b.cells[sort.index]) || 0) ? dir * ((toNum(a.cells[sort.index]) || 0) - (toNum(b.cells[sort.index]) || 0)) : 0);
    } else {
      const rowIndex = Math.min(sort.index || 0, Math.max(0, rowFields.length - 1));
      outRows.sort((a, b) => {
        const av = a.labels[rowIndex], bv = b.labels[rowIndex];
        const an = toNum(av), bn = toNum(bv);
        if (an != null && bn != null) return dir * (an - bn);
        return dir * String(av == null ? "" : av).localeCompare(String(bv == null ? "" : bv), undefined, { numeric: true });
      });
    }
    const grandTotals = values.map((spec, vi) => aggregateValues(grand[vi], spec.agg || "sum"));
    return {
      rowFields: rowFields,
      colFields: colFields,
      values: values,
      measureCols: measureCols,
      rowLabels: rowFields,
      rows: outRows,
      grandTotals: grandTotals,
      colGroups: colGroups,
      meta: { rawRows: rows.length, filteredRows: filtered.length, groups: outRows.length, cells: outRows.length * measureCols.length },
    };
  }
  function pivotFilterMatches(row, columns, filter) {
    const idx = columns.indexOf(filter.field);
    if (idx < 0) return true;
    const cell = row[idx];
    const op = filter.op || "contains";
    if (op === "notEmpty") return cell != null && String(cell).trim() !== "";
    if (op === "isEmpty") return cell == null || String(cell).trim() === "";
    const a = cell == null ? "" : String(cell);
    const b = filter.value == null ? "" : String(filter.value);
    if (op === "equals") return a.toLowerCase() === b.toLowerCase();
    if (op === "notEquals") return a.toLowerCase() !== b.toLowerCase();
    if (op === "contains") return a.toLowerCase().includes(b.toLowerCase());
    const an = toNum(cell), bn = toNum(b);
    if (an == null || bn == null) return false;
    if (op === "gt") return an > bn;
    if (op === "gte") return an >= bn;
    if (op === "lt") return an < bn;
    if (op === "lte") return an <= bn;
    return true;
  }
  function renderPivotTable(pivot, table) {
    const wrap = $("pivotGridWrap");
    if (!wrap) return;
    runtime.pivotCache.set(pivot.id, { table: table, builtAt: Date.now(), queryId: pivot.queryId });
    const rowFields = table.rowFields;
    const colFields = table.colFields;
    const measures = table.measureCols;
    const showTotals = !!pivot.showTotals;
    const showRowTotals = showTotals && colFields.length > 0;
    let maxByMeasure = measures.map((mc, mi) => {
      let max = 0;
      table.rows.forEach((r) => { const v = toNum(r.cells[mi]); if (v != null) max = Math.max(max, Math.abs(v)); });
      return max || 1;
    });
    let html = '<table class="s-grid pivot-grid"><thead>';
    if (colFields.length) {
      html += '<tr><th rowspan="2" class="pivot-dim">' + (rowFields.length ? rowFields.map((f) => esc(fieldLabel(f))).join(" / ") : demoText("Total", "总计")) + "</th>";
      const groups = [];
      measures.forEach((mc) => {
        const label = mc.colLabels && mc.colLabels.length ? mc.colLabels.join(" · ") : demoText("Total", "总计");
        const last = groups[groups.length - 1];
        if (last && last.label === label) last.count++;
        else groups.push({ label: label, count: 1 });
      });
      groups.forEach((g) => {
        html += '<th class="group-head" colspan="' + g.count + '">' + esc(g.label) + "</th>";
      });
      if (showRowTotals) html += '<th rowspan="2" class="pivot-measure group-head" style="vertical-align:bottom">' + demoText("Total", "总计") + "</th>";
      html += "</tr><tr>";
      measures.forEach((mc, mi) => {
        const activeSort = pivot.sort && pivot.sort.by === "value" && pivot.sort.index === mi;
        html += '<th class="pivot-measure" data-sort-value="' + mi + '" title="' + esc(mc.label) + '"><div class="th-inner" style="justify-content:flex-end"><span class="th-name">' + esc(mc.agg === "count" ? aggLabel("count") : aggLabel(mc.agg)) + '</span>' + (activeSort ? '<span class="sort-ind">' + (pivot.sort.dir === "desc" ? "▼" : "▲") + "</span>" : "") + "</div></th>";
      });
      html += "</tr>";
    } else {
      html += "<tr>" + (rowFields.length ? rowFields.map((f, i) => '<th class="pivot-dim" data-sort-row="' + i + '" title="Sort by ' + esc(fieldLabel(f)) + '">' + esc(fieldLabel(f)) + (pivot.sort && pivot.sort.by === "row" && pivot.sort.index === i ? " " + (pivot.sort.dir === "desc" ? "▼" : "▲") : "") + "</th>").join("") : "<th>" + demoText("Total", "总计") + "</th>") +
        measures.map((mc, mi) => '<th class="pivot-measure" data-sort-value="' + mi + '" title="' + esc(mc.label) + '">' + esc(mc.label) + (pivot.sort && pivot.sort.by === "value" && pivot.sort.index === mi ? " " + (pivot.sort.dir === "desc" ? "▼" : "▲") : "") + "</th>").join("") +
        (showRowTotals ? '<th class="pivot-measure">' + demoText("Row total", "行总计") + "</th>" : "") + "</tr>";
    }
    html += "</thead><tbody>";
    table.rows.forEach((row) => {
      html += "<tr>";
      if (rowFields.length) {
        row.labels.forEach((label, i) => html += '<td class="pivot-dim' + (i === 0 ? " sticky-first" : "") + '">' + esc(label == null ? "(blank)" : label) + "</td>");
      } else {
        html += '<td class="pivot-dim">' + demoText("Total", "总计") + '</td>';
      }
      row.cells.forEach((value, mi) => {
        const heat = pivot.showHeatmap ? ' heat" style="--heat:' + Math.round(Math.abs(toNum(value) || 0) / maxByMeasure[mi] * 55) + '%' : "";
        html += '<td class="pivot-measure' + heat + '">' + esc(formatPivotValue(value, pivot.numberFormat, table.values[measures[mi].vi])) + "</td>";
      });
      if (showRowTotals) {
        row.rowTotals.forEach((value, vi) => {
          html += '<td class="pivot-measure pivot-total">' + esc(formatPivotValue(value, pivot.numberFormat, table.values[vi])) + "</td>";
        });
      }
      html += "</tr>";
    });
    if (!table.rows.length) {
      html += '<tr><td colspan="' + (rowFields.length + measures.length + (showRowTotals ? table.values.length : 0)) + '" style="text-align:center;color:var(--text-2);padding:30px">' + demoText("No rows match the current filters.", "没有行匹配当前筛选条件。") + "</td></tr>";
    }
    if (showTotals && table.rows.length) {
      html += '<tr class="pivot-total">';
      if (rowFields.length) html += '<td class="pivot-total-label" colspan="' + rowFields.length + '">' + demoText("Grand total", "总计") + "</td>";
      else html += '<td class="pivot-total-label">' + demoText("Grand total", "总计") + "</td>";
      table.grandTotals.forEach((value, vi) => {
        html += '<td class="pivot-measure">' + esc(formatPivotValue(value, pivot.numberFormat, table.values[vi])) + "</td>";
      });
      if (showRowTotals) {
        table.grandTotals.forEach((value, vi) => {
          html += '<td class="pivot-measure">' + esc(formatPivotValue(value, pivot.numberFormat, table.values[vi])) + "</td>";
        });
      }
      html += "</tr>";
    }
    html += "</tbody></table>";
    wrap.innerHTML = html;
    const meta = $("pivotMeta");
    if (meta) meta.textContent = table.meta.filteredRows.toLocaleString() + " source rows · " + table.rows.length.toLocaleString() + " " + pluralWord(table.rows.length, "group") + " · " + table.measureCols.length + " " + pluralWord(table.measureCols.length, "measure");
    const foot = $("pivotFooterMeta");
    if (foot) foot.textContent = demoText("Built ", "生成于 ") + fmtTime(new Date().toISOString()) + demoText(" · query dataset: ", " · 查询数据集：") + (queryById(pivot.queryId) ? queryById(pivot.queryId).name : "—") + (table.meta.filteredRows !== table.meta.rawRows ? demoText(" · ", " · ") + (table.meta.rawRows - table.meta.filteredRows).toLocaleString() + demoText(" filtered", " 行已筛选") : "");
    const rowsBadge = $("pivotRowsBadge");
    if (rowsBadge) rowsBadge.textContent = table.rows.length.toLocaleString() + " " + pluralWord(table.rows.length, "group");
    setStudioStatus(demoText("Pivot ready", "透视表就绪"), table.rows.length + " " + pluralWord(table.rows.length, "group") + " · " + table.measureCols.length + " " + pluralWord(table.measureCols.length, "measure"));
    wrap.querySelectorAll("[data-sort-value]").forEach((th) => {
      th.addEventListener("click", () => {
        const index = Number(th.dataset.sortValue);
        if (pivot.sort && pivot.sort.by === "value" && pivot.sort.index === index) pivot.sort.dir = pivot.sort.dir === "desc" ? "asc" : "desc";
        else pivot.sort = { by: "value", index: index, dir: "desc" };
        renderPivotView();
        markDirty();
      });
    });
    wrap.querySelectorAll("[data-sort-row]").forEach((th) => {
      th.addEventListener("click", () => {
        const index = Number(th.dataset.sortRow);
        if (pivot.sort && pivot.sort.by === "row" && pivot.sort.index === index) pivot.sort.dir = pivot.sort.dir === "desc" ? "asc" : "desc";
        else pivot.sort = { by: "row", index: index, dir: "asc" };
        renderPivotView();
        markDirty();
      });
    });
  }
  function formatPivotValue(value, format, spec) {
    if (value == null || value === "") return "—";
    if (format === "percent") {
      const n = toNum(value);
      if (n == null) return String(value);
      return new Intl.NumberFormat(undefined, { style: "percent", maximumFractionDigits: 2 }).format(spec && spec.agg === "avg" ? n : n / 100);
    }
    if (format === "number") return fmtNumber(value, "number");
    if (format === "compact") return fmtCompact(value);
    const n = toNum(value);
    if (n == null) return String(value);
    if (spec && spec.agg === "count" || spec && spec.agg === "countDistinct") return new Intl.NumberFormat().format(n);
    return new Intl.NumberFormat(undefined, { maximumFractionDigits: Math.abs(n) < 10 ? 2 : 0 }).format(n);
  }
  function setPivotEmpty(show) {
    const empty = $("pivotEmpty");
    const shell = $("pivotTableShell");
    if (empty) empty.classList.toggle("s-hidden", !show);
    if (shell && show) shell.classList.add("s-hidden");
    if (shell && !show) shell.classList.remove("s-hidden");
    if (show) {
      const main = $("pivotMain");
      if (main) main.scrollTop = 0;
    }
  }
  function pivotErrorMarkup(message) {
    return '<div class="s-empty" style="min-height:240px"><div class="s-empty-icon" style="color:var(--studio-danger);border-color:color-mix(in srgb,var(--studio-danger) 35%,transparent)">' + icon("warning") + '</div><h3>Could not build pivot</h3><p>' + esc(message) + '</p><div class="s-empty-actions"><button type="button" class="s-btn" id="pivotOpenSql">' + icon("sql") + "<span>Open SQL editor</span></button></div></div>";
  }
  function bindPivotError() {
    const btn = $("pivotOpenSql");
    if (btn) btn.addEventListener("click", () => activateTab("sql"));
  }
  async function refreshPivotData(force) {
    const pivot = activePivot();
    if (!pivot) { toast("Create a pivot first", "error"); return; }
    try {
      await ensureDataset(pivot.queryId, !!force, { reason: "pivot" });
      const result = runtime.results.get(pivot.queryId);
      if (result && !pivot.rows.length && !pivot.values.length) autoConfigurePivot(pivot, result);
      renderPivotView();
      toast("Pivot refreshed", "ok", 1600);
    } catch (err) {
      toast(err.message, "error", 5000);
      if ($("pivotGridWrap")) $("pivotGridWrap").innerHTML = pivotErrorMarkup(err.message);
      bindPivotError();
    }
  }
  function openPivotFilterModal(existing, preselectField) {
    const pivot = activePivot();
    const result = currentDatasetResult();
    if (!pivot || !result) return;
    const columns = result.columns;
    const editingIndex = existing == null ? -1 : pivot.filters.indexOf(existing);
    const current = existing || { field: preselectField || columns[0], op: "equals", value: "" };
    const modal = openModal({ title: editingIndex >= 0 ? "Edit pivot filter" : "Add pivot filter", narrow: true });
    modal.body.innerHTML = `
      <div class="s-form-field"><label>Field</label><select class="s-select" id="pfField">${columns.map((c) => '<option value="' + esc(c) + '"' + (c === current.field ? " selected" : "") + ">" + esc(c) + "</option>").join("")}</select></div>
      <div class="s-form-field"><label>Condition</label><select class="s-select" id="pfOp">${[["equals", "Equals"], ["notEquals", "Does not equal"], ["contains", "Contains"], ["gt", "Greater than"], ["gte", "Greater than or equal"], ["lt", "Less than"], ["lte", "Less than or equal"], ["notEmpty", "Is not empty"], ["isEmpty", "Is empty"]].map(([v, l]) => '<option value="' + v + '"' + (current.op === v ? " selected" : "") + ">" + l + "</option>").join("")}</select></div>
      <div class="s-form-field" id="pfValueWrap"><label>Value</label><input class="s-input" id="pfValue" value="${esc(current.value || "")}" placeholder="Filter value"></div>
    `;
    function syncOp() {
      const op = $("pfOp").value;
      $("pfValueWrap").style.display = (op === "notEmpty" || op === "isEmpty") ? "none" : "";
    }
    $("pfOp").addEventListener("change", syncOp);
    syncOp();
    setModalFoot(modal, [
      { label: "Cancel", onClick: () => modal.close() },
      { label: editingIndex >= 0 ? "Save filter" : "Add filter", primary: true, onClick: () => {
        const filter = { field: $("pfField").value, op: $("pfOp").value, value: $("pfValue") ? $("pfValue").value : "" };
        if (editingIndex >= 0) pivot.filters[editingIndex] = filter;
        else pivot.filters.push(filter);
        modal.close();
        renderPivotView();
        markDirty();
      } },
    ]);
  }
  function openPivotAIModal() {
    const source = activeSource();
    if (!source) { toast("Add a data source first", "error"); return; }
    const modal = openModal({ title: "AI pivot builder", subtitle: "Describe the comparison you need. Data Agent configures rows, columns, measures and filters.", wide: true });
    modal.body.innerHTML = `
      <div class="s-form-field"><label>What should the pivot show?</label><textarea id="pivotAIPrompt" placeholder="e.g. Revenue by region and product, only won deals, newest regions first" style="min-height:88px"></textarea></div>
      <div class="s-form-row"><div class="s-form-field"><label>Model</label><select class="s-select" id="pivotAIModel"><option value="deepseek">DeepSeek Flash</option><option value="deepseek-v4-pro">DeepSeek V4 Pro</option></select></div><div class="s-form-field"><label>Dataset</label><select class="s-select" id="pivotAIDataset">${state.queries.map((q) => '<option value="' + q.id + '"' + (activePivot() && activePivot().queryId === q.id ? " selected" : "") + ">" + esc(q.name || "Untitled query") + "</option>").join("")}</select></div></div>
      <div class="modal-note">Only the dataset schema and a sample of up to 8 rows are sent to DeepSeek.</div>
    `;
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Build pivot", primary: true, icon: "sparkle", onClick: async (btn) => {
      const prompt = $("pivotAIPrompt").value.trim();
      if (!prompt) { $("pivotAIPrompt").focus(); return; }
      btn.classList.add("loading"); btn.disabled = true;
      try {
        const qid = $("pivotAIDataset").value;
        const result = await ensureDataset(qid, false, { reason: "pivot-ai" });
        const context = buildAIBaseContext({ columns: result.columns, sample: (result.rows || []).slice(0, 8), dataset: qid });
        const data = await aiTask("pivot", prompt, context, { model: $("pivotAIModel").value, silent: true });
        let pivot = activePivot();
        if (!pivot) pivot = newPivot({ queryId: qid, silent: true });
        pivot.queryId = qid;
        applyPivotConfig(pivot, data.result, result);
        modal.close();
        activateTab("pivot");
        renderPivotView();
        markDirty();
        appendAIMessage("assistant", "Pivot configured: **" + pivot.name + "**. Rows: " + (pivot.rows.join(", ") || "none") + "; values: " + pivot.values.map((v) => aggLabel(v.agg) + " of " + v.field).join(", ") + ".", data);
        toast("Pivot built by AI", "ok");
      } catch (err) { toast(err.message, "error", 5500); }
      finally { btn.classList.remove("loading"); btn.disabled = false; }
    } }]);
    setTimeout(() => $("pivotAIPrompt").focus(), 30);
  }
  function applyPivotConfig(pivot, config, result) {
    if (!pivot) return;
    const columns = result.columns || [];
    pivot.name = config.name || pivot.name || "AI pivot";
    pivot.rows = (config.rows || []).filter((f) => columns.includes(f)).slice(0, 4);
    pivot.columns = (config.columns || []).filter((f) => columns.includes(f)).slice(0, 3);
    pivot.values = (config.values || []).filter((v) => v && columns.includes(v.field)).map((v) => ({ field: v.field, agg: (["sum", "avg", "count", "min", "max", "countDistinct"].includes(v.agg) ? v.agg : "sum") })).slice(0, 4);
    pivot.filters = (config.filters || []).filter((f) => f && columns.includes(f.field));
    if (!pivot.rows.length && !pivot.values.length) autoConfigurePivot(pivot, result);
    if (!pivot.values.length) pivot.values = [{ field: columns[0], agg: "count" }];
    pivot.sort = config.sort ? { by: "value", index: 0, dir: config.sort.direction === "asc" ? "asc" : "desc" } : { by: "row", index: 0, dir: "asc" };
    pivot.updatedAt = new Date().toISOString();
  }
  function applyPivotFromAI(config, data) {
    const pivot = activePivot() || newPivot({ queryId: currentPivotQuery() ? currentPivotQuery().id : null, silent: true });
    if (!pivot) return;
    const result = currentDatasetResult() || runtime.results.get(pivot.queryId);
    if (!result) { appendAIMessage("error", "The pivot dataset has not been loaded. Run the query in SQL Editor first."); return; }
    applyPivotConfig(pivot, config, result);
    activateTab("pivot");
    renderPivotView();
    markDirty();
    appendAIMessage("assistant", "Pivot configured: **" + pivot.name + "**." + (pivot.rows.length ? "\n\nRows: `" + pivot.rows.join(", ") + "`" : "") + (pivot.values.length ? "\nValues: " + pivot.values.map((v) => aggLabel(v.agg) + " of `" + v.field + "`").join(", ") : ""), data || null);
  }
  function exportPivotCSV() {
    const pivot = activePivot();
    const table = pivot ? computePivotData(pivot) : null;
    if (!pivot || !table || !table.rows.length) { toast("Build a pivot with rows first", "error"); return; }
    const header = [...table.rowFields, ...table.measureCols.map((m) => m.label)];
    const lines = [header.map(csvCell).join(",")];
    table.rows.forEach((row) => {
      lines.push([...row.labels, ...row.cells].map(csvCell).join(","));
    });
    if (pivot.showTotals) lines.push(["Grand total", ...table.grandTotals].map(csvCell).join(","));
    downloadBlob((pivot.name || "pivot").replace(/[^\w.-]+/g, "_") + ".csv", "\ufeff" + lines.join("\r\n"), "text/csv;charset=utf-8");
    toast("Pivot CSV exported", "ok");
  }
  function bindPivotEvents() {
    const name = $("pivotName");
    if (name) name.addEventListener("input", () => { const p = activePivot(); if (p) { p.name = name.value; markDirtyQuiet(); renderPivotSelectOnly(); } });
    $("pivotSelect").addEventListener("change", (e) => {
      runtime.activePivotId = e.target.value;
      renderPivotView();
      markDirtyQuiet();
    });
    $("pivotNewBtn").addEventListener("click", () => { const p = newPivot(); if (p) markDirty(); });
    $("pivotSaveBtn").addEventListener("click", () => { const p = activePivot(); if (p && $("pivotName")) p.name = $("pivotName").value.trim() || p.name; saveWithToast("Pivot"); });
    $("pivotRefreshBtn").addEventListener("click", () => refreshPivotData(true));
    $("pivotDatasetRefresh").addEventListener("click", () => refreshPivotData(true));
    $("pivotExportBtn").addEventListener("click", exportPivotCSV);
    $("pivotAiBtn").addEventListener("click", openPivotAIModal);
    $("pivotEmptyAI").addEventListener("click", openPivotAIModal);
    $("pivotDataset").addEventListener("change", (e) => {
      const p = activePivot();
      if (!p) return;
      p.queryId = e.target.value;
      p.rows = []; p.columns = []; p.values = []; p.filters = [];
      renderPivotView();
      markDirty();
    });
    $("pivotMoreBtn").addEventListener("click", (e) => {
      const p = activePivot();
      if (!p) return;
      openMenu(e.currentTarget, [
        { label: "Duplicate pivot", icon: "duplicate", onClick: () => {
          const copy = clone(p); copy.id = uid("pivot"); copy.name = p.name + " copy"; state.pivots.push(copy); runtime.activePivotId = copy.id; renderPivotView(); markDirty();
        } },
        { label: "Auto-configure fields", icon: "wand", onClick: () => { const r = currentDatasetResult(); if (r) { autoConfigurePivot(p, r); renderPivotView(); markDirty(); } } },
        { label: "Copy SQL", icon: "code", onClick: () => copyText((queryById(p.queryId) || {}).sql || "") },
        { sep: true },
        { label: "Delete pivot", icon: "trash", danger: true, onClick: async () => {
          if (!(await confirmStudio({ title: "Delete pivot?", message: "This removes the pivot configuration. The underlying query is not deleted.", confirmLabel: "Delete", danger: true }))) return;
          state.pivots = state.pivots.filter((x) => x.id !== p.id);
          runtime.pivotCache.delete(p.id);
          runtime.activePivotId = state.pivots[0] ? state.pivots[0].id : null;
          renderPivotView(); markDirty();
        } },
      ]);
    });
    $("pivotAddFilter").addEventListener("click", () => openPivotFilterModal(null));
    $("pivotNumberFormat").addEventListener("change", (e) => { const p = activePivot(); if (!p) return; p.numberFormat = e.target.value; renderPivotView(); markDirty(); });
    $("pivotHeatmap").addEventListener("change", (e) => { const p = activePivot(); if (!p) return; p.showHeatmap = e.target.checked; renderPivotView(); markDirty(); });
    $("pivotTotals").addEventListener("change", (e) => { const p = activePivot(); if (!p) return; p.showTotals = e.target.checked; renderPivotView(); markDirty(); });
    // Drag and drop from fields into zones.
    const fieldList = $("pivotFieldList");
    fieldList.addEventListener("dragstart", (e) => {
      const field = e.target.closest(".pivot-field");
      if (!field) return;
      e.dataTransfer.setData("text/plain", JSON.stringify({ field: field.dataset.field, type: field.dataset.type }));
      e.dataTransfer.effectAllowed = "copy";
    });
    fieldList.addEventListener("dblclick", (e) => {
      const field = e.target.closest(".pivot-field");
      if (!field) return;
      const zone = field.dataset.type === "num" ? "values" : "rows";
      addPivotField(zone, field.dataset.field, field.dataset.type);
    });
    $$("#studioViews [data-zone]").forEach((zoneEl) => {
      zoneEl.addEventListener("dragover", (e) => { e.preventDefault(); e.dataTransfer.dropEffect = "copy"; zoneEl.classList.add("drag-over"); });
      zoneEl.addEventListener("dragleave", () => zoneEl.classList.remove("drag-over"));
      zoneEl.addEventListener("drop", (e) => {
        e.preventDefault();
        zoneEl.classList.remove("drag-over");
        let payload;
        try { payload = JSON.parse(e.dataTransfer.getData("text/plain") || "{}"); } catch (err) { return; }
        if (!payload.field) return;
        addPivotField(zoneEl.dataset.zone, payload.field, payload.type);
      });
      zoneEl.addEventListener("click", (e) => {
        const remove = e.target.closest("[data-remove]");
        if (remove) { removePivotField(zoneEl.dataset.zone, Number(remove.dataset.remove)); return; }
      });
      zoneEl.addEventListener("change", (e) => {
        const agg = e.target.closest("[data-agg]");
        if (!agg) return;
        const p = activePivot();
        if (!p) return;
        const idx = Number(agg.dataset.agg);
        if (p.values[idx]) { p.values[idx].agg = agg.value; renderPivotView(); markDirty(); }
      });
    });
  }
  function renderPivotSelectOnly() {
    const select = $("pivotSelect");
    if (!select) return;
    const current = activePivot();
    select.innerHTML = state.pivots.map((p) => '<option value="' + p.id + '">' + esc(p.name || "Untitled pivot") + "</option>").join("");
    if (current) select.value = current.id;
  }

  // ---------------------------------------------------------------------------
  // Pivot chart
  // ---------------------------------------------------------------------------
  function ensureChartForView() {
    if (runtime.activeChartId && chartById(runtime.activeChartId)) return activeChart();
    if (state.charts.length) {
      runtime.activeChartId = state.charts[state.charts.length - 1].id;
      return activeChart();
    }
    return newChart({ silent: true });
  }
  function newChart(options) {
    const opts = options || {};
    const pivot = activePivot();
    const query = activeQuery() || latestQueryForSource(activeSource() ? activeSource().id : null);
    const usePivot = !!(pivot && (opts.usePivot !== false));
    const chart = {
      id: uid("chart"),
      name: opts.name || "Chart " + (state.charts.length + 1),
      type: opts.type || "bar",
      pivotId: usePivot && pivot ? pivot.id : "",
      queryId: usePivot && pivot ? pivot.queryId : (query ? query.id : ""),
      measure: "",
      x: "",
      value: "",
      agg: "sum",
      series: "",
      title: "",
      showLegend: true,
      showLabels: false,
      stacked: false,
      createdAt: new Date().toISOString(),
    };
    state.charts.push(chart);
    runtime.activeChartId = chart.id;
    if (!opts.silent) {
      activateTab("chart");
      renderChartView();
      markDirty();
    }
    return chart;
  }
  function renderChartView(options) {
    if (!runtime.loaded) return;
    const opts = options || {};
    let chart = ensureChartForView();
    const select = $("chartSelect");
    if (select) {
      select.innerHTML = state.charts.length ? state.charts.map((c) => '<option value="' + c.id + '">' + esc(c.name || "Untitled chart") + "</option>").join("") : '<option value="">No charts</option>';
      if (chart) select.value = chart.id;
    }
    const nameInput = $("chartName");
    if (nameInput) nameInput.value = chart ? chart.name || "" : "";
    if (!chart) return;
    const linkType = chart.pivotId ? "pivot" : "query";
    $("chartLinkType").value = linkType;
    $("chartPivotRow").classList.toggle("s-hidden", linkType !== "pivot");
    $("chartQueryRow").classList.toggle("s-hidden", linkType !== "query");
    $("chartQueryFields").classList.toggle("s-hidden", linkType !== "query");
    $("chartSeriesRow").classList.toggle("s-hidden", linkType !== "pivot");
    $("chartLinkNote").textContent = linkType === "pivot" ? "Charts linked to a pivot follow its rows, values and filters automatically." : "This chart uses its own query dataset and aggregation, independent of the pivot table.";
    $("chartLinkBadge").hidden = linkType !== "pivot";
    $("chartLinkBadge").innerHTML = icon("link") + "Pivot linked";
    const pivotSelect = $("chartPivotSelect");
    pivotSelect.innerHTML = state.pivots.length ? state.pivots.map((p) => '<option value="' + p.id + '">' + esc(p.name || "Untitled pivot") + "</option>").join("") : '<option value="">No pivots yet</option>';
    if (chart.pivotId) pivotSelect.value = chart.pivotId;
    const querySelect = $("chartQuerySelect");
    querySelect.innerHTML = state.queries.length ? state.queries.map((q) => '<option value="' + q.id + '">' + esc(q.name || "Untitled query") + "</option>").join("") : '<option value="">No queries yet</option>';
    if (chart.queryId) querySelect.value = chart.queryId;
    // Chart type buttons.
    const grid = $("chartTypeGrid");
    grid.innerHTML = CHART_TYPES.map((t) => '<button type="button" class="chart-type-btn' + (chart.type === t.id ? " active" : "") + '" data-chart-type="' + t.id + '" title="' + esc(t.label + " — " + t.hint) + '">' + SC_CHARTS.typeIcon(t.id) + "<span>" + esc(t.label) + "</span></button>").join("");
    const typeMeta = CHART_TYPES.find((t) => t.id === chart.type);
    $("chartTypeHint").textContent = typeMeta ? typeMeta.label + " — " + typeMeta.hint : "";
    grid.querySelectorAll("[data-chart-type]").forEach((btn) => btn.addEventListener("click", () => {
      chart.type = btn.dataset.chartType;
      if (["pie", "donut", "stacked", "stacked100", "combo", "waterfall"].includes(chart.type)) { chart.showLegend = true; }
      markDirty();
      renderChartView();
    }));
    syncChartOptionControls(chart);
    // Query field controls.
    const cached = chart.queryId ? runtime.results.get(chart.queryId) : null;
    const columns = cached ? cached.columns : [];
    const kinds = columnKindMap(cached);
    $("chartXSelect").innerHTML = columns.length ? columns.map((c) => '<option value="' + esc(c) + '">' + esc(fieldLabel(c)) + "</option>").join("") : '<option value="">Load dataset…</option>';
    $("chartYSelect").innerHTML = columns.length ? columns.map((c) => '<option value="' + esc(c) + '">' + esc(fieldLabel(c)) + "</option>").join("") : '<option value="">Load dataset…</option>';
    if (!chart.x && columns.length) chart.x = columns.find((c) => kinds[c] !== "num") || columns[0];
    if (!chart.value && columns.length) chart.value = columns.find((c) => kinds[c] === "num") || columns[0];
    if (chart.x) $("chartXSelect").value = chart.x;
    if (chart.value) $("chartYSelect").value = chart.value;
    $("chartAggSelect").value = chart.agg || "sum";
    const splitSelect = $("chartSplitSelect");
    splitSelect.innerHTML = '<option value="">No split</option>' + columns.map((c) => '<option value="' + esc(c) + '">' + esc(fieldLabel(c)) + "</option>").join("");
    splitSelect.value = columns.includes(chart.series) ? chart.series : "";
    $("chartTitleInput").value = chart.title || "";
    $("chartShowLegend").checked = chart.showLegend !== false;
    $("chartShowLabels").checked = !!chart.showLabels;
    $("chartStacked").checked = !!chart.stacked;
    // Pivot series options.
    const pivot = chart.pivotId ? pivotById(chart.pivotId) : null;
    const pivotTable = pivot ? (runtime.pivotCache.get(pivot.id) || {}).table : null;
    const seriesSelect = $("chartSeriesSelect");
    if (pivotTable && pivotTable.measureCols) {
      seriesSelect.innerHTML = '<option value="">All measures</option>' + pivotTable.measureCols.map((m) => '<option value="' + esc(m.label) + '">' + esc(m.label) + "</option>").join("");
      seriesSelect.value = chart.measure || "";
    } else {
      seriesSelect.innerHTML = '<option value="">All measures</option>';
    }
    // Load data lazily.
    const needsPivot = linkType === "pivot" && pivot && (!pivotTable || opts.refreshData);
    const needsQuery = linkType === "query" && chart.queryId && (!cached || opts.refreshData);
    if (needsPivot || needsQuery) {
      $("chartStage").innerHTML = chartState("loading", "Loading chart data…", "Preparing the dataset for this chart.");
      $("chartMeta").textContent = "Loading dataset…";
      loadChartData(chart, { refresh: !!opts.refreshData }).then(() => {
        if (runtime.activeTab === "chart" && runtime.activeChartId === chart.id) {
          renderChartView();
        }
      }).catch((err) => {
        $("chartStage").innerHTML = chartErrorMarkup(err.message);
        $("chartMeta").textContent = "Could not load data";
      });
      return;
    }
    renderChartPreview();
  }
  function syncChartOptionControls(chart) {
    const fill = (id, options, value) => {
      const sel = $(id);
      if (!sel) return;
      if (!sel.options.length) options.forEach((o) => sel.appendChild(new Option(o.label, o.id)));
      sel.value = value;
    };
    fill("chartPaletteSelect", CHART_PALETTE_OPTIONS, chart.palette || "");
    fill("chartFormatSelect", CHART_FORMAT_OPTIONS, chart.valueFormat || "auto");
    fill("chartSortSelect", CHART_SORT_OPTIONS, chart.sort || "");
    fill("chartCfMode", CHART_CF_OPTIONS, chart.cfMode || "none");
    $("chartSmooth").checked = !!chart.smooth;
    $("chartGaugeMax").value = chart.gaugeMax == null ? "" : chart.gaugeMax;
    $("chartCfThreshold").value = chart.cfThreshold == null ? "" : chart.cfThreshold;
    $("chartCfHigh").value = chart.cfHigh || "#12a37f";
    $("chartCfLow").value = chart.cfLow || "#e5484d";
    const type = chart.type;
    const noAxisSort = ["line", "area", "combo", "waterfall", "scatter", "bubble", "radar", "histogram", "box"].includes(type);
    $("chartSortRow").classList.toggle("s-hidden", noAxisSort);
    $("chartStackedRow").classList.toggle("s-hidden", !["hbar", "area"].includes(type));
    $("chartSmoothRow").classList.toggle("s-hidden", !["line", "area", "combo"].includes(type));
    $("chartGaugeRow").classList.toggle("s-hidden", type !== "gauge");
    $("chartCfSection").classList.toggle("s-hidden", !["bar", "hbar", "combo", "histogram", "gauge", "waterfall"].includes(type));
    $("chartCfThresholdRow").classList.toggle("s-hidden", (chart.cfMode || "none") !== "threshold" && type !== "waterfall");
    $("chartCfMode").closest(".field-row").classList.toggle("s-hidden", type === "waterfall");
  }
  async function loadChartData(chart, options) {
    const opts = options || {};
    if (chart.pivotId) {
      const pivot = pivotById(chart.pivotId);
      if (!pivot) throw new Error("The linked pivot no longer exists.");
      if (!runtime.results.has(pivot.queryId) || opts.refresh) await ensureDataset(pivot.queryId, !!opts.refresh);
      if (!pivot.rows.length && !pivot.values.length) {
        const result = runtime.results.get(pivot.queryId);
        if (result) autoConfigurePivot(pivot, result);
      }
      const table = computePivotData(pivot);
      if (table) runtime.pivotCache.set(pivot.id, { table: table, builtAt: Date.now(), queryId: pivot.queryId });
      return table;
    }
    if (chart.queryId) {
      return ensureDataset(chart.queryId, !!opts.refresh);
    }
    throw new Error("This chart has no dataset. Choose a query or link a pivot table.");
  }
  function chartDataForView(chart) {
    if (!chart) return { categories: [], series: [], metadata: {} };
    if (chart.pivotId) {
      const pivot = pivotById(chart.pivotId);
      if (!pivot) return { categories: [], series: [], metadata: {} };
      const table = (runtime.pivotCache.get(pivot.id) || {}).table || computePivotData(pivot);
      if (!table || !table.rows || !table.rows.length || !table.measureCols.length) {
        return { categories: [], series: [], metadata: { empty: true } };
      }
      const categories = table.rows.map((r) => r.labels.length ? r.labels.join(" · ") : "Total");
      const seriesCols = table.measureCols.filter((m) => !chart.measure || m.label === chart.measure);
      return {
        categories: categories,
        series: seriesCols.map((m) => ({
          name: m.label,
          values: table.rows.map((r) => r.cells[table.measureCols.indexOf(m)]),
        })),
        metadata: { rows: table.rows.length, measures: seriesCols.length },
      };
    }
    const result = chart.queryId ? runtime.results.get(chart.queryId) : null;
    if (!result) return { categories: [], series: [], metadata: {} };
    const data = buildAggregatedData(result, chart.x, chart.value, chart.agg, chart.series);
    data.metadata.rows = (result.rows || []).length;
    return data;
  }
  function renderChartPreview() {
    const chart = activeChart();
    const stage = $("chartStage");
    if (!chart || !stage) return;
    const linkType = chart.pivotId ? "pivot" : "query";
    const pivot = chart.pivotId ? pivotById(chart.pivotId) : null;
    const result = chart.queryId ? runtime.results.get(chart.queryId) : null;
    if (linkType === "pivot" && (!pivot || !pivot.values.length)) {
      stage.innerHTML = chartState("empty", "Configure the linked pivot first", "A linked chart inherits the rows and measures of its pivot table.") ;
      stage.querySelector(".chart-state").insertAdjacentHTML("beforeend", '<button type="button" class="s-btn" id="chartGoPivot">' + icon("pivot") + "<span>Open pivot table</span></button>");
      const go = $("chartGoPivot");
      if (go) go.addEventListener("click", () => activateTab("pivot"));
      $("chartMeta").textContent = "No pivot measures";
      return;
    }
    if (linkType === "query" && !result) {
      stage.innerHTML = chartState("empty", "No dataset loaded", "Choose a dataset to load its data.");
      return;
    }
    const data = chartDataForView(chart);
    if (!data.categories.length || !data.series.length) {
      stage.innerHTML = chartState("empty", "Nothing to plot yet", linkType === "pivot" ? "Add rows and measures to the linked pivot." : "Choose a category and a measure for this chart.");
      $("chartMeta").textContent = "No chartable data";
      return;
    }
    const config = Object.assign({}, chart, {
      title: chart.title || chart.name,
      subtitle: linkType === "pivot" ? data.series.map((s) => s.name).slice(0, 3).join(", ") + (data.series.length > 3 ? " +" + (data.series.length - 3) : "") + " by category"
        : (chart.agg || "sum") + " of " + fieldLabel(chart.value || "value") + " by " + fieldLabel(chart.x || "category"),
      x: linkType === "pivot" ? "Category" : chart.x,
      value: linkType === "pivot" ? (data.series[0] ? data.series[0].name : "Value") : chart.value,
    });
    drawChart(stage, data, config, { height: stage.clientHeight || 360 });
    const totalPoints = data.categories.length * data.series.length;
    $("chartMeta").textContent = totalPoints.toLocaleString() + " points · " + data.categories.length + " " + pluralWord(data.categories.length, "category", "categories") + " · " + data.series.length + " " + pluralWord(data.series.length, "series") + (linkType === "pivot" && pivot ? " · linked to " + pivot.name : "");
    $("chartRenderMeta").textContent = "Updated " + fmtTime(new Date().toISOString());
    setStudioStatus("Chart ready", data.categories.length + " " + pluralWord(data.categories.length, "category", "categories") + " · " + data.series.length + " " + pluralWord(data.series.length, "series"));
  }
  function chartErrorMarkup(message) {
    return chartState("error", "Could not render chart", message);
  }
  function openChartAIModal() {
    const source = activeSource();
    if (!source) { toast("Add a data source first", "error"); return; }
    const chart = activeChart();
    const modal = openModal({ title: "AI chart builder", subtitle: "Describe the story you want to see. Data Agent picks the chart and measures.", wide: true });
    modal.body.innerHTML = `
      <div class="s-form-field"><label>What should the chart communicate?</label><textarea id="chartAIPrompt" placeholder="e.g. Revenue trend by month, highlighting the strongest quarter" style="min-height:82px"></textarea></div>
      <div class="s-form-row"><div class="s-form-field"><label>Dataset</label><select class="s-select" id="chartAIDataset">${state.queries.map((q) => '<option value="' + q.id + '"' + (chart && chart.queryId === q.id ? " selected" : "") + ">" + esc(q.name || "Untitled query") + "</option>").join("")}</select></div><div class="s-form-field"><label>Model</label><select class="s-select" id="chartAIModel"><option value="deepseek">DeepSeek Flash</option><option value="deepseek-v4-pro">DeepSeek V4 Pro</option></select></div></div>
      <div class="modal-note">The chart will be built from the chosen query dataset. You can relink it to a pivot afterwards.</div>
    `;
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Build chart", primary: true, icon: "sparkle", onClick: async (btn) => {
      const prompt = $("chartAIPrompt").value.trim();
      if (!prompt) { $("chartAIPrompt").focus(); return; }
      btn.classList.add("loading"); btn.disabled = true;
      try {
        const qid = $("chartAIDataset").value;
        const result = await ensureDataset(qid, false, { reason: "chart-ai" });
        const context = buildAIBaseContext({ columns: result.columns, sample: (result.rows || []).slice(0, 8), dataset: qid });
        const data = await aiTask("chart", prompt, context, { model: $("chartAIModel").value, silent: true });
        let target = activeChart();
        if (!target) target = newChart({ silent: true });
        applyChartConfigAsQuery(target, data.result, qid);
        modal.close();
        activateTab("chart");
        renderChartView();
        markDirty();
        appendAIMessage("assistant", "Chart created: **" + target.name + "** (" + target.type + ") using `" + (target.x || "category") + "` and `" + (target.value || "measure") + "`.", data);
        toast("Chart built by AI", "ok");
      } catch (err) { toast(err.message, "error", 5500); }
      finally { btn.classList.remove("loading"); btn.disabled = false; }
    } }]);
    setTimeout(() => $("chartAIPrompt").focus(), 30);
  }
  function applyChartConfigAsQuery(chart, config, queryId) {
    if (!chart) return;
    chart.name = config.name || chart.name || "AI chart";
    chart.type = CHART_TYPES.some((t) => t.id === config.type) ? config.type : "bar";
    chart.pivotId = "";
    chart.queryId = queryId || chart.queryId;
    const result = chart.queryId ? runtime.results.get(chart.queryId) : null;
    const cols = result ? result.columns : [];
    const kinds = columnKindMap(result);
    chart.x = config.x || chart.x;
    chart.value = config.value || chart.value;
    if (cols.length) {
      if (!cols.includes(chart.x)) chart.x = cols.find((c) => kinds[c] !== "num") || cols[0];
      if (!cols.includes(chart.value)) chart.value = cols.find((c) => kinds[c] === "num") || cols[cols.length - 1];
    }
    chart.agg = config.agg || "sum";
    chart.title = config.title || chart.title || "";
    chart.updatedAt = new Date().toISOString();
  }
  function applyChartFromAI(config, data) {
    let chart = activeChart();
    if (!chart) chart = newChart({ silent: true });
    if (!chart) return;
    const qid = chart.queryId || (activeQuery() ? activeQuery().id : (latestQueryForSource(activeSource() ? activeSource().id : null) || {}).id);
    if (!qid) { appendAIMessage("error", "Run a query first so the chart has a dataset."); return; }
    applyChartConfigAsQuery(chart, config, qid);
    activateTab("chart");
    renderChartView();
    markDirty();
    appendAIMessage("assistant", "Chart applied: **" + chart.name + "** (" + chart.type + "). You can change the type or link it to a pivot in the configuration panel.", data || null);
  }
  async function exportChartImage(stage, name, format) {
    const svg = stage ? stage.querySelector("svg.chart-svg") : null;
    if (!svg) { toast("Render a chart first", "error"); return; }
    const options = { background: chartBackground() };
    try {
      if (format === "png") {
        const blob = await SC_CHARTS.toPng(svg, Object.assign({ scale: 2 }, options));
        downloadBlob(chartFileName(name, "png"), blob);
        toast("PNG exported", "ok");
      } else {
        downloadBlob(chartFileName(name, "svg"), SC_CHARTS.serialize(svg, options), "image/svg+xml;charset=utf-8");
        toast("SVG exported", "ok");
      }
    } catch (err) {
      toast(err.message || "Could not export the chart", "error");
    }
  }
  function exportChartSVG(format) {
    const chart = activeChart();
    return exportChartImage($("chartStage"), chart ? chart.name : "chart", format === "png" ? "png" : "svg");
  }
  function bindChartEvents() {
    $("chartName").addEventListener("input", (e) => {
      const chart = activeChart();
      if (!chart) return;
      chart.name = e.target.value;
      markDirtyQuiet();
      renderChartSelectOnly();
    });
    $("chartTitleInput").addEventListener("input", (e) => { const c = activeChart(); if (!c) return; c.title = e.target.value; markDirty(); renderChartPreview(); });
    $("chartSelect").addEventListener("change", (e) => { runtime.activeChartId = e.target.value; renderChartView(); markDirtyQuiet(); });
    $("chartNewBtn").addEventListener("click", () => { const c = newChart(); if (c) markDirty(); });
    $("chartSaveBtn").addEventListener("click", () => { const c = activeChart(); if (c && $("chartName")) c.name = $("chartName").value.trim() || c.name; saveWithToast("Chart"); });
    $("chartRefreshBtn").addEventListener("click", () => renderChartView({ refreshData: true }));
    $("chartDownloadBtn").addEventListener("click", () => exportChartSVG("svg"));
    $("chartPngBtn").addEventListener("click", () => exportChartSVG("png"));
    $("chartAiBtn").addEventListener("click", openChartAIModal);
    $("chartLinkType").addEventListener("change", (e) => {
      const chart = activeChart();
      if (!chart) return;
      if (e.target.value === "pivot") {
        if (!state.pivots.length) { toast("Create a pivot table first", "error"); return; }
        chart.pivotId = $("chartPivotSelect").value || state.pivots[0].id;
        const p = pivotById(chart.pivotId);
        if (p) chart.queryId = p.queryId;
      } else {
        chart.pivotId = "";
        chart.queryId = chart.queryId || ($("chartQuerySelect").value || "");
      }
      renderChartView();
      markDirty();
    });
    $("chartPivotSelect").addEventListener("change", (e) => {
      const c = activeChart(); if (!c) return;
      c.pivotId = e.target.value;
      const p = pivotById(c.pivotId); if (p) c.queryId = p.queryId;
      c.measure = "";
      renderChartView();
      markDirty();
    });
    $("chartQuerySelect").addEventListener("change", (e) => {
      const c = activeChart(); if (!c) return;
      c.queryId = e.target.value; c.pivotId = ""; c.x = ""; c.value = "";
      renderChartView();
      markDirty();
    });
    $("chartSeriesSelect").addEventListener("change", (e) => { const c = activeChart(); if (!c) return; c.measure = e.target.value; renderChartPreview(); markDirty(); });
    ["chartXSelect", "chartYSelect", "chartAggSelect", "chartSplitSelect"].forEach((id) => $(id).addEventListener("change", () => {
      const c = activeChart(); if (!c) return;
      c.x = $("chartXSelect").value; c.value = $("chartYSelect").value; c.agg = $("chartAggSelect").value; c.series = $("chartSplitSelect").value;
      renderChartPreview(); markDirty();
    }));
    ["chartShowLegend", "chartShowLabels", "chartStacked", "chartSmooth"].forEach((id) => $(id).addEventListener("change", () => {
      const c = activeChart(); if (!c) return;
      c.showLegend = $("chartShowLegend").checked;
      c.showLabels = $("chartShowLabels").checked;
      c.stacked = $("chartStacked").checked;
      c.smooth = $("chartSmooth").checked;
      renderChartPreview(); markDirty();
    }));
    [["chartPaletteSelect", "palette"], ["chartFormatSelect", "valueFormat"], ["chartSortSelect", "sort"], ["chartCfMode", "cfMode"]].forEach(([id, key]) => $(id).addEventListener("change", (e) => {
      const c = activeChart(); if (!c) return;
      c[key] = e.target.value;
      syncChartOptionControls(c);
      renderChartPreview(); markDirty();
    }));
    [["chartGaugeMax", "gaugeMax"], ["chartCfThreshold", "cfThreshold"]].forEach(([id, key]) => $(id).addEventListener("input", (e) => {
      const c = activeChart(); if (!c) return;
      c[key] = e.target.value === "" ? null : Number(e.target.value);
      renderChartPreview(); markDirtyQuiet();
    }));
    [["chartCfHigh", "cfHigh"], ["chartCfLow", "cfLow"]].forEach(([id, key]) => $(id).addEventListener("input", (e) => {
      const c = activeChart(); if (!c) return;
      c[key] = e.target.value;
      renderChartPreview(); markDirtyQuiet();
    }));
    $("chartMoreBtn").addEventListener("click", (e) => {
      const c = activeChart();
      if (!c) return;
      openMenu(e.currentTarget, [
        { label: "Duplicate chart", icon: "duplicate", onClick: () => { const copy = clone(c); copy.id = uid("chart"); copy.name += " copy"; state.charts.push(copy); runtime.activeChartId = copy.id; renderChartView(); markDirty(); } },
        { label: "Unlink from pivot", icon: "link", onClick: () => { c.pivotId = ""; renderChartView(); markDirty(); } },
        { label: "Copy chart spec", icon: "copy", onClick: () => copyText(JSON.stringify(c, null, 2)) },
        { sep: true },
        { label: "Delete chart", icon: "trash", danger: true, onClick: async () => {
          if (!(await confirmStudio({ title: "Delete chart?", message: "This removes the saved chart. Linked pivots and queries are not deleted.", confirmLabel: "Delete", danger: true }))) return;
          state.charts = state.charts.filter((x) => x.id !== c.id);
          runtime.activeChartId = state.charts[0] ? state.charts[0].id : null;
          renderChartView(); markDirty();
        } },
      ]);
    });
  }
  function renderChartSelectOnly() {
    const select = $("chartSelect");
    if (!select) return;
    const chart = activeChart();
    select.innerHTML = state.charts.map((c) => '<option value="' + c.id + '">' + esc(c.name || "Untitled chart") + "</option>").join("");
    if (chart) select.value = chart.id;
  }

  // ---------------------------------------------------------------------------
  // Dashboard
  // ---------------------------------------------------------------------------
  // The canvas supports a configurable grid (12 / 16 / 24 columns) and a
  // freeform mode, flexible resizing from any edge, per-widget styling, layout
  // history and a responsive stacked preview. All geometry lives in
  // studio_layout.js so it can be unit-tested without a browser.
  const DASH_ACCENTS = [
    { id: "", label: "Theme accent" },
    { id: "emerald", label: "Emerald" },
    { id: "blue", label: "Blue" },
    { id: "violet", label: "Violet" },
    { id: "amber", label: "Amber" },
    { id: "rose", label: "Rose" },
    { id: "cyan", label: "Cyan" },
    { id: "slate", label: "Slate" },
  ];
  const DASH_FILLS = [
    { id: "", label: "Default" },
    { id: "tint", label: "Tinted" },
    { id: "outline", label: "Outline" },
    { id: "solid", label: "Solid" },
  ];
  const DASH_BACKGROUNDS = [
    { id: "grid", label: "Grid" },
    { id: "dots", label: "Dots" },
    { id: "plain", label: "Plain" },
    { id: "glow", label: "Glow" },
  ];
  const DASH_ALIGNMENTS = [
    { id: "", label: "Default" },
    { id: "left", label: "Left" },
    { id: "center", label: "Center" },
    { id: "right", label: "Right" },
  ];
  const DASH_CHART_TYPES = [{ id: "", label: "Chart setting" }].concat(CHART_TYPES.map((t) => ({ id: t.id, label: t.label })));
  const DASH_PALETTES = CHART_PALETTE_OPTIONS;
  const DASH_KPI_FORMATS = [
    { id: "auto", label: "Auto" },
    { id: "number", label: "Number" },
    { id: "compact", label: "Compact" },
    { id: "percent", label: "Percent" },
    { id: "currency", label: "Currency" },
  ];
  const DASH_DENSITIES = [
    { id: "compact", label: "Compact", rowHeight: 56, gap: 8, pad: 10 },
    { id: "comfortable", label: "Comfortable", rowHeight: 70, gap: 10, pad: 14 },
    { id: "spacious", label: "Spacious", rowHeight: 88, gap: 14, pad: 20 },
  ];
  const DASH_WIDTHS = [
    { width: 0, label: "Auto", icon: "fit" },
    { width: 1440, label: "1440", icon: "monitor" },
    { width: 1200, label: "1200", icon: "monitor" },
    { width: 1024, label: "1024", icon: "tablet" },
    { width: 768, label: "768", icon: "tablet" },
    { width: 420, label: "420", icon: "mobile" },
  ];
  const DASH_RESIZE_DIRS = ["n", "s", "e", "w", "ne", "nw", "se", "sw"];

  function dashCanvas(dash) {
    const canvas = SL.normalizeCanvas(dash ? dash.canvas : null);
    if (dash) dash.canvas = canvas;
    return canvas;
  }
  function dashTileFor(dash, widget) {
    return SL.normalizeTile((widget && widget.layout) || {}, dashCanvas(dash), widget ? widget.type : "");
  }
  function dashTiles(dash) {
    return (dash.widgets || []).map((widget, index) => SL.normalizeTile({
      id: widget.id,
      type: widget.type,
      index: index,
      x: (widget.layout || {}).x,
      y: (widget.layout || {}).y,
      w: (widget.layout || {}).w,
      h: (widget.layout || {}).h,
    }, dashCanvas(dash), widget.type));
  }
  function dashApplyTiles(dash, tiles) {
    const byId = new Map((dash.widgets || []).map((widget) => [widget.id, widget]));
    (tiles || []).forEach((tile) => {
      const widget = byId.get(tile.id);
      if (!widget) return;
      widget.layout = { x: tile.x, y: tile.y, w: tile.w, h: tile.h };
    });
  }
  function dashboardHasOverlap(widgets) {
    const tiles = (widgets || []).map((widget) => {
      const layout = widget.layout || {};
      return { id: widget.id, x: Number(layout.x) || 0, y: Number(layout.y) || 0, w: Number(layout.w) || 1, h: Number(layout.h) || 1 };
    });
    for (let i = 0; i < tiles.length; i++) {
      for (let j = i + 1; j < tiles.length; j++) {
        if (SL.overlaps(tiles[i], tiles[j])) return true;
      }
    }
    return false;
  }
  function ensureDashboardLayouts(dash) {
    if (!dash) return;
    const cfg = dashCanvas(dash);
    if (!Array.isArray(dash.widgets)) dash.widgets = [];
    const placed = [];
    dash.widgets.forEach((widget) => {
      if (!widget || typeof widget !== "object") return;
      if (!widget.id) widget.id = uid("widget");
      if (!widget.type) widget.type = "text";
      if (!widget.layout) {
        const size = SL.defaultSize(widget.type, cfg.cols);
        widget.layout = SL.findFreeSlot(placed, size.w, size.h, cfg.cols);
      }
      widget.layout = SL.normalizeTile(widget.layout, cfg, widget.type);
      placed.push(widget.layout);
      if (widget.style && typeof widget.style !== "object") delete widget.style;
      if (!widget.kpi || typeof widget.kpi !== "object") widget.kpi = widget.kpi || {};
    });
  }
  function normalizeDashboardModel(dash) {
    if (!dash || typeof dash !== "object") return dash;
    ensureDashboardLayouts(dash);
    const cfg = dashCanvas(dash);
    if (cfg.mode === "grid" && dashboardHasOverlap(dash.widgets)) {
      dashApplyTiles(dash, SL.compact(dashTiles(dash), cfg.cols));
    }
    return dash;
  }
  function widgetStyle(widget) {
    const style = (widget && widget.style) || {};
    const numeric = (value, low, high) => {
      const n = Number(value);
      if (!Number.isFinite(n)) return null;
      return clamp(Math.round(n), low, high);
    };
    return {
      subtitle: typeof style.subtitle === "string" ? style.subtitle : "",
      accent: DASH_ACCENTS.some((a) => a.id === style.accent) ? style.accent : "",
      fill: DASH_FILLS.some((f) => f.id === style.fill) ? style.fill : "",
      align: ["left", "center", "right"].includes(style.align) ? style.align : "",
      radius: numeric(style.radius, 0, 20),
      shadow: style.shadow !== false,
      hideHeader: !!style.hideHeader,
      valueSize: numeric(style.valueSize, 18, 72),
      pad: numeric(style.pad, 0, 32),
      chartType: DASH_CHART_TYPES.some((c) => c.id && c.id === style.chartType) ? style.chartType : "",
      showLegend: style.showLegend == null ? null : !!style.showLegend,
      showLabels: style.showLabels == null ? null : !!style.showLabels,
      stacked: style.stacked == null ? null : !!style.stacked,
      palette: DASH_PALETTES.some((p) => p.id && p.id === style.palette) ? style.palette : "",
      textSize: numeric(style.textSize, 9, 24),
      pivotRows: numeric(style.pivotRows, 3, 60),
    };
  }
  function widgetStyleInline(widget, cfg) {
    const style = widgetStyle(widget);
    const parts = [];
    if (style.radius != null) parts.push("--dash-widget-radius:" + style.radius + "px");
    if (style.valueSize != null) parts.push("--dash-kpi-size:" + style.valueSize + "px");
    if (style.textSize != null) parts.push("--dash-text-size:" + style.textSize + "px");
    if (style.pad != null) parts.push("--dash-widget-pad:" + style.pad + "px");
    if (style.subtitle) parts.push("--dash-has-sub:1");
    return parts.length ? parts.join(";") + ";" : "";
  }

  // ---------------------------------------------------------------------------
  // History
  // ---------------------------------------------------------------------------
  function dashSnapshot(dash) {
    return JSON.stringify({
      name: dash.name || "",
      description: dash.description || "",
      canvas: dash.canvas || {},
      widgets: dash.widgets || [],
    });
  }
  function dashRestoreSnapshot(dash, snapshot) {
    let data = null;
    try { data = JSON.parse(snapshot); } catch (err) { return false; }
    if (!data) return false;
    dash.name = data.name || "";
    dash.description = data.description || "";
    dash.canvas = SL.normalizeCanvas(data.canvas);
    dash.widgets = Array.isArray(data.widgets) ? data.widgets : [];
    dash.updatedAt = new Date().toISOString();
    ensureDashboardLayouts(dash);
    return true;
  }
  function dashHistory() {
    const id = runtime.activeDashboardId || "";
    if (!runtime.dashHistory || runtime.dashHistory.dashId !== id) {
      runtime.dashHistory = { dashId: id, stack: [], index: -1 };
    }
    return runtime.dashHistory;
  }
  function updateDashHistoryButtons() {
    const history = dashHistory();
    const undo = $("dashUndoBtn");
    const redo = $("dashRedoBtn");
    if (undo) undo.disabled = history.index < 0;
    if (redo) redo.disabled = history.index >= history.stack.length - 1;
  }
  function dashRecord(dash, before, label) {
    const after = dashSnapshot(dash);
    if (after === before) return false;
    const history = dashHistory();
    history.stack = history.stack.slice(0, history.index + 1);
    history.stack.push({ label: label || "Edit dashboard", before: before, after: after });
    if (history.stack.length > 60) history.stack.shift();
    history.index = history.stack.length - 1;
    dash.updatedAt = new Date().toISOString();
    updateDashHistoryButtons();
    return true;
  }
  function dashMutate(dash, label, mutate) {
    if (!dash) return false;
    const before = dashSnapshot(dash);
    mutate();
    ensureDashboardLayouts(dash);
    const changed = dashRecord(dash, before, label);
    if (changed) markDirty();
    return changed;
  }
  function dashUndo() {
    const dash = activeDashboard();
    const history = dashHistory();
    if (!dash || history.index < 0) return;
    const entry = history.stack[history.index];
    if (!dashRestoreSnapshot(dash, entry.before)) return;
    history.index -= 1;
    runtime.dashSelectedId = null;
    renderDashboardView();
    markDirty();
    setStudioStatus("Undid · " + (entry.label || "change"), dash.widgets.length + " widgets");
  }
  function dashRedo() {
    const dash = activeDashboard();
    const history = dashHistory();
    if (!dash || history.index >= history.stack.length - 1) return;
    const entry = history.stack[history.index + 1];
    if (!dashRestoreSnapshot(dash, entry.after)) return;
    history.index += 1;
    runtime.dashSelectedId = null;
    renderDashboardView();
    markDirty();
    setStudioStatus("Redid · " + (entry.label || "change"), dash.widgets.length + " widgets");
  }

  // ---------------------------------------------------------------------------
  // View rendering
  // ---------------------------------------------------------------------------
  function ensureDashboard() {
    if (runtime.activeDashboardId && dashboardById(runtime.activeDashboardId)) return activeDashboard();
    if (state.dashboards.length) {
      runtime.activeDashboardId = state.dashboards[0].id;
      return activeDashboard();
    }
    return null;
  }
  function newDashboard(options) {
    const opts = options || {};
    const dash = {
      id: uid("dash"),
      name: opts.name || "Dashboard " + (state.dashboards.length + 1),
      description: opts.description || "",
      canvas: SL.normalizeCanvas(opts.canvas || (state.dashboards[0] ? state.dashboards[0].canvas : null)),
      widgets: [],
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    state.dashboards.push(dash);
    runtime.activeDashboardId = dash.id;
    runtime.dashSelectedId = null;
    runtime.dashHistory = { dashId: dash.id, stack: [], index: -1 };
    if (!opts.silent) {
      activateTab("dashboard");
      renderDashboardView();
      markDirty();
    }
    return dash;
  }
  function renderDashboardView(options) {
    if (!runtime.loaded) return;
    const opts = options || {};
    const dash = ensureDashboard();
    if (dash) ensureDashboardLayouts(dash);
    const select = $("dashSelect");
    if (select) {
      select.innerHTML = state.dashboards.length
        ? state.dashboards.map((item) => '<option value="' + item.id + '">' + esc(item.name || "Untitled dashboard") + "</option>").join("")
        : '<option value="">No dashboards</option>';
      if (dash) select.value = dash.id;
    }
    const nameInput = $("dashName");
    if (nameInput) nameInput.value = dash ? dash.name || "" : "";
    const banner = $("dashEditBanner");
    if (banner) banner.classList.toggle("show", runtime.dashboardEditMode && !!dash);
    const editBtn = $("dashEditBtn");
    if (editBtn) {
      editBtn.classList.toggle("active", runtime.dashboardEditMode);
      editBtn.innerHTML = runtime.dashboardEditMode ? icon("eye") + "<span>Preview</span>" : icon("edit") + "<span>Layout</span>";
      editBtn.disabled = !dash;
    }
    ["dashSettingsBtn", "dashPresentBtn", "dashAddWidgetBtn", "dashAIWidgetBtn", "dashExportBtn", "dashWidthBtn"].forEach((id) => {
      const el = $(id);
      if (el) el.disabled = !dash;
    });
    const presentExit = $("dashPresentExit");
    if (presentExit) presentExit.hidden = !runtime.dashboardPresent;
    const presentHead = $("dashPresentHead");
    if (presentHead) {
      presentHead.hidden = !runtime.dashboardPresent || !dash;
      if (dash) {
        const title = $("dashPresentTitle");
        if (title) title.textContent = dash.name || "Dashboard";
        const description = $("dashPresentDesc");
        if (description) {
          description.textContent = dash.description || "";
          description.hidden = !dash.description;
        }
      }
    }
    updateDashHistoryButtons();
    updateDashWidthButton();
    if (!dash) {
      runtime.dashSelectedId = null;
      const canvas = $("dashCanvas");
      if (canvas) {
        canvas.className = "dash-canvas empty";
        canvas.style.height = "";
        canvas.innerHTML = dashboardEmptyMarkup(null);
      }
      bindDashboardEmptyActions(null);
      setStudioStatus("Dashboard", "No dashboards yet");
      return;
    }
    renderDashboardWidgets();
    if (runtime.activeTab === "dashboard" && !(dash.widgets || []).length) {
      setStudioStatus("Dashboard ready", "Add your first widget");
    }
    if (opts.refreshData) refreshDashboardData();
  }
  function dashboardEmptyMarkup(dash) {
    const hasAssets = state.pivots.length || state.charts.length;
    if (!dash) {
      return '<div class="dash-empty"><div class="s-empty-icon">' + icon("dashboard") + '</div><h3>Build a live dashboard</h3><p>Compose saved pivots, charts, KPI cards and notes into a review-ready canvas. Every card stays linked to its source asset.</p><div class="dash-empty-actions"><button type="button" class="s-btn primary" id="dashEmptyCreate">' + icon("plus") + '<span>Create dashboard</span></button><button type="button" class="s-btn" id="dashEmptyAI">' + icon("sparkle") + '<span>Build with AI</span></button></div></div>';
    }
    return '<div class="dash-empty"><div class="s-empty-icon">' + icon("dashboard") + '</div><h3>Your canvas is empty</h3><p>' + (hasAssets
      ? "Add a pivot, chart, KPI card or note — then drag it anywhere and resize it from any edge."
      : "Create a pivot table or chart first, or let Data Agent lay out a dashboard from your saved assets.") + '</p><div class="dash-empty-actions"><button type="button" class="s-btn primary" id="dashEmptyAdd">' + icon("plus") + '<span>Add widget</span></button><button type="button" class="s-btn" id="dashEmptyAI">' + icon("sparkle") + '<span>Build with AI</span></button></div></div>';
  }
  function bindDashboardEmptyActions(dash) {
    const create = $("dashEmptyCreate");
    if (create) create.addEventListener("click", () => { newDashboard(); renderDashboardView(); markDirty(); });
    const add = $("dashEmptyAdd");
    if (add) add.addEventListener("click", openAddWidgetModal);
    const ai = $("dashEmptyAI");
    if (ai) ai.addEventListener("click", () => openDashboardAIModal(true));
  }
  function renderDashboardWidgets() {
    const canvas = $("dashCanvas");
    const dash = activeDashboard();
    if (!canvas) return;
    if (!dash) { renderDashboardView(); return; }
    ensureDashboardLayouts(dash);
    const cfg = dashCanvas(dash);
    if (!(dash.widgets || []).length) {
      canvas.className = "dash-canvas empty";
      canvas.style.height = "";
      canvas.innerHTML = dashboardEmptyMarkup(dash);
      const badge = $("dashPreviewBadge");
      if (badge) badge.hidden = true;
      bindDashboardEmptyActions(dash);
      return;
    }
    if (runtime.dashSelectedId && !dash.widgets.some((widget) => widget.id === runtime.dashSelectedId)) {
      runtime.dashSelectedId = null;
    }
    canvas.className = "dash-canvas";
    canvas.classList.toggle("empty", false);
    const ctx = { needLoad: [] };
    canvas.innerHTML = dash.widgets.map((widget) => dashboardWidgetMarkup(dash, widget, cfg, ctx)).join("");
    applyCanvasChrome(dash, cfg);
    drawDashboardCharts(dash);
    bindDashboardWidgetChrome(dash);
    if (runtime.dashboardEditMode) bindDashboardLayout();
    applyDashboardSelectionStyles();
    if (ctx.needLoad.length) loadDashboardData(ctx.needLoad);
    else if (runtime.activeTab === "dashboard") {
      setStudioStatus((runtime.dashboardEditMode ? "Layout mode" : "Dashboard ready"), (dash.widgets || []).length + " " + pluralWord((dash.widgets || []).length, "widget"));
    }
  }
  function applyCanvasChrome(dash, cfg) {
    const canvas = $("dashCanvas");
    const wrap = $("dashCanvasWrap");
    const host = $("dashCanvasHost");
    if (!canvas || !dash) return;
    const preview = Number(runtime.dashPreviewWidth) || 0;
    const available = wrap ? wrap.clientWidth - cfg.pad * 2 : 0;
    const stacked = preview ? preview <= 760 : (available > 0 && available < 640);
    canvas.classList.toggle("mode-free", cfg.mode === "free");
    canvas.classList.toggle("stacked", !!stacked);
    canvas.classList.toggle("no-shadow", !cfg.shadow);
    canvas.classList.toggle("no-headers", !cfg.showHeaders);
    canvas.dataset.background = cfg.background;
    canvas.dataset.accent = cfg.accent || "";
    canvas.dataset.cols = String(cfg.cols);
    canvas.dataset.mode = cfg.mode;
    canvas.style.setProperty("--dash-gap", cfg.gap + "px");
    canvas.style.setProperty("--dash-widget-radius", cfg.radius + "px");
    canvas.style.setProperty("--dash-pad", cfg.pad + "px");
    if (wrap) {
      wrap.style.setProperty("--dash-pad", cfg.pad + "px");
      wrap.classList.toggle("previewing", !!preview);
      wrap.classList.toggle("preview-narrow", preview > 0 && preview <= 760);
    }
    if (host) {
      host.style.maxWidth = preview ? preview + "px" : (cfg.fixedWidth ? cfg.fixedWidth + "px" : "");
      host.classList.toggle("dash-bounded", !!preview || !!cfg.fixedWidth);
    }
    const badge = $("dashPreviewBadge");
    if (badge) {
      badge.hidden = !preview;
      badge.textContent = preview ? preview + " px" : "";
    }
    const tiles = dashTiles(dash);
    let bottom = 0;
    canvas.querySelectorAll(".dash-widget").forEach((el) => {
      const tile = tiles.find((item) => item.id === el.dataset.widgetId);
      if (!tile) return;
      bottom = Math.max(bottom, tile.y + tile.h);
      el.style.order = stacked ? String(Math.round(tile.y * 1000 + tile.x)) : "";
      if (stacked) {
        el.style.left = "";
        el.style.top = "";
        el.style.width = "";
        el.style.height = "";
      } else {
        const parts = SL.placementParts(tile, cfg);
        el.style.left = parts.left;
        el.style.top = parts.top;
        el.style.width = parts.width;
        el.style.height = parts.height;
      }
      const badgeEl = el.querySelector(".dash-size-badge");
      if (badgeEl) badgeEl.textContent = sizeLabel(tile, cfg);
    });
    canvas.style.height = stacked ? "" : SL.canvasHeight(tiles, cfg) + "px";
    if (badge) {
      const badgeTitle = preview ? "Preview width — the saved layout is unchanged" : "";
      badge.title = badgeTitle && window.StudioI18N ? window.StudioI18N.tr(badgeTitle) : badgeTitle;
    }
  }
  function sizeLabel(tile, cfg) {
    const formatter = (value) => (cfg.mode === "free" ? String(Math.round(value * 100) / 100) : String(Math.round(value)));
    return formatter(tile.w) + " × " + formatter(tile.h);
  }
  function dashboardWidgetMarkup(dash, widget, cfg, ctx) {
    const tile = SL.normalizeTile(widget.layout, cfg, widget.type);
    const style = widgetStyle(widget);
    const title = widget.title || widgetTitle(widget);
    const classes = ["dash-widget"];
    if (runtime.dashboardEditMode) classes.push("edit");
    if (runtime.dashSelectedId === widget.id) classes.push("selected");
    const attrs = [
      'class="' + classes.join(" ") + '"',
      'data-widget-id="' + esc(widget.id) + '"',
      'data-widget-type="' + esc(widget.type) + '"',
      'tabindex="0"',
      'role="group"',
      'aria-label="' + esc(title + " — " + widget.type + " widget") + '"',
      'style="' + SL.placementStyle(tile, cfg) + widgetStyleInline(widget, cfg) + '"',
    ];
    if (style.accent) attrs.push('data-accent="' + esc(style.accent) + '"');
    if (style.fill) attrs.push('data-fill="' + esc(style.fill) + '"');
    if (style.align) attrs.push('data-align="' + esc(style.align) + '"');
    if (style.hideHeader) attrs.push('data-head="hidden"');
    if (!style.shadow) attrs.push('data-shadow="off"');
    // Keep headers visible while laying out so cards always have a drag handle;
    // hidden headers apply to preview, presentation and export.
    const hideHeader = (style.hideHeader || !cfg.showHeaders) && !runtime.dashboardEditMode;
    const head = hideHeader
      ? '<div class="dash-widget-overlay">' +
        '<button type="button" class="studio-iconbtn dash-widget-btn" data-widget-settings="' + esc(widget.id) + '" title="Widget settings" aria-label="Widget settings">' + icon("settings") + "</button>" +
        '<button type="button" class="studio-iconbtn dash-widget-btn" data-widget-menu="' + esc(widget.id) + '" title="Widget actions" aria-label="Widget actions">' + icon("more") + "</button>" +
        "</div>"
      : widgetHeaderMarkup(widget, style, title);
    return '<article ' + attrs.join(" ") + ">" +
      head +
      '<div class="dash-widget-body' + widgetBodyClass(widget) + '">' + widgetBodyHTML(dash, widget, style, ctx) + "</div>" +
      (runtime.dashboardEditMode ? '<span class="dash-size-badge">' + esc(sizeLabel(tile, cfg)) + "</span>" + DASH_RESIZE_DIRS.map((dir) => '<span class="dash-resize" data-dir="' + dir + '" role="separator" aria-label="Resize widget"></span>').join("") : "") +
      "</article>";
  }
  function widgetBodyClass(widget) {
    if (widget.type === "chart") return " dash-chart-body";
    if (widget.type === "kpi") return " dash-kpi-body";
    if (widget.type === "pivot") return " dash-pivot-body";
    return " dash-text-body";
  }
  function widgetHeaderMarkup(widget, style, title) {
    const headIcons = { pivot: "pivot", chart: "chart", kpi: "chart", text: "analysis" };
    const lead = runtime.dashboardEditMode
      ? '<span class="dash-drag-handle" title="Drag to move">' + icon("grip") + "</span>"
      : '<span class="dash-widget-icon">' + icon(headIcons[widget.type] || "chart") + "</span>";
    return '<div class="dash-widget-head">' + lead +
      '<div class="dash-widget-heading">' +
        '<span class="dash-widget-title" title="' + esc(title) + '">' + esc(title) + "</span>" +
        (style.subtitle ? '<span class="dash-widget-sub">' + esc(style.subtitle) + "</span>" : "") +
      "</div>" +
      '<button type="button" class="studio-iconbtn dash-widget-btn" data-widget-settings="' + esc(widget.id) + '" title="Widget settings" aria-label="Widget settings">' + icon("settings") + "</button>" +
      '<button type="button" class="studio-iconbtn dash-widget-btn" data-widget-menu="' + esc(widget.id) + '" title="Widget actions" aria-label="Widget actions">' + icon("more") + "</button>" +
      "</div>";
  }
  function widgetTitle(widget) {
    if (widget.type === "pivot") { const pivot = pivotById(widget.refId); return pivot ? pivot.name : "Pivot"; }
    if (widget.type === "chart") { const chart = chartById(widget.refId); return chart ? chart.name : "Chart"; }
    if (widget.type === "kpi") return (widget.kpi && (widget.kpi.label || widget.kpi.field)) || "KPI";
    return "Note";
  }
  function dashboardWidgetMissing(text) {
    return chartState("empty", text, "");
  }
  function widgetBodyHTML(dash, widget, style, ctx) {
    if (widget.type === "pivot") {
      const pivot = pivotById(widget.refId);
      if (!pivot) return dashboardWidgetMissing("Pivot not found");
      const table = (runtime.pivotCache.get(pivot.id) || {}).table;
      if (!table && runtime.dashboardLoadFailures.has("pivot:" + pivot.id)) return dashboardWidgetMissing("Could not load this pivot");
      if (!table) {
        ctx.needLoad.push({ type: "pivot", id: pivot.id, queryId: pivot.queryId });
        return '<div class="s-loading dash-loading"><i></i> Loading pivot…</div>';
      }
      return pivotWidgetHTML(pivot, table, { rows: style.pivotRows || 12 });
    }
    if (widget.type === "chart") {
      const chart = chartById(widget.refId);
      if (!chart) return dashboardWidgetMissing("Chart not found");
      if (chart.pivotId) {
        const pivot = pivotById(chart.pivotId);
        if (!pivot || (!(runtime.pivotCache.get(pivot.id) || {}).table && runtime.dashboardLoadFailures.has("pivot:" + pivot.id))) return dashboardWidgetMissing("Could not load this chart");
        if (!(runtime.pivotCache.get(pivot.id) || {}).table) {
          if (pivot) ctx.needLoad.push({ type: "pivot", id: pivot.id, queryId: pivot.queryId });
          return '<div class="s-loading dash-loading"><i></i> Loading chart…</div>';
        }
        return '<div class="widget-chart" data-widget-chart="' + esc(chart.id) + '"></div>';
      }
      if (!runtime.results.get(chart.queryId) && runtime.dashboardLoadFailures.has("query:" + chart.queryId)) return dashboardWidgetMissing("Could not load this chart");
      if (!runtime.results.get(chart.queryId)) {
        ctx.needLoad.push({ type: "query", id: chart.queryId });
        return '<div class="s-loading dash-loading"><i></i> Loading chart…</div>';
      }
      return '<div class="widget-chart" data-widget-chart="' + esc(chart.id) + '"></div>';
    }
    if (widget.type === "kpi") {
      const kpi = widget.kpi || {};
      const qid = widget.queryId || (activeQuery() ? activeQuery().id : "");
      if (!qid) return dashboardWidgetMissing("Choose a dataset for this KPI");
      const result = qid ? runtime.results.get(qid) : null;
      if (!result && qid && runtime.dashboardLoadFailures.has("query:" + qid)) return dashboardWidgetMissing("Could not load this KPI");
      if (!result) {
        if (qid) ctx.needLoad.push({ type: "query", id: qid });
        return '<div class="s-loading dash-loading"><i></i> Loading KPI…</div>';
      }
      const headerShown = !((style.hideHeader || !dashCanvas(dash).showHeaders) && !runtime.dashboardEditMode);
      return kpiWidgetHTML(widget, result, { headerShown: headerShown });
    }
    return '<div class="dash-text s-md">' + markdownToHtml(widget.text || "") + "</div>";
  }
  function drawDashboardCharts(dash) {
    const canvas = $("dashCanvas");
    if (!canvas) return;
    canvas.querySelectorAll("[data-widget-chart]").forEach((hostEl) => {
      const chart = chartById(hostEl.dataset.widgetChart);
      const widgetEl = hostEl.closest(".dash-widget");
      const widget = widgetEl ? (dash.widgets || []).find((item) => item.id === widgetEl.dataset.widgetId) : null;
      const style = widget ? widgetStyle(widget) : widgetStyle({});
      const height = Math.max(96, hostEl.clientHeight || 180);
      if (!chart) { hostEl.innerHTML = chartState("error", "Chart not found", "It may have been deleted."); return; }
      const data = chartDataForView(chart);
      if (!data.categories.length || !data.series.length) {
        hostEl.innerHTML = chartState("empty", "No chartable data", "");
        return;
      }
      const config = Object.assign({}, chart, {
        type: style.chartType || chart.type,
        compact: true,
        title: "",
        showLegend: style.showLegend == null ? chart.showLegend !== false : style.showLegend,
        showLabels: style.showLabels == null ? !!chart.showLabels : style.showLabels,
        stacked: style.stacked == null ? !!chart.stacked : style.stacked,
        palette: style.palette || chart.palette,
      });
      drawChart(hostEl, data, config, { height: height });
    });
  }
  function applyDashboardSelectionStyles() {
    const canvas = $("dashCanvas");
    if (!canvas) return;
    canvas.querySelectorAll(".dash-widget").forEach((el) => {
      el.classList.toggle("selected", el.dataset.widgetId === runtime.dashSelectedId);
    });
  }
  function selectDashboardWidget(id) {
    runtime.dashSelectedId = id || null;
    applyDashboardSelectionStyles();
    const dash = activeDashboard();
    const widget = dash && (dash.widgets || []).find((item) => item.id === runtime.dashSelectedId);
    if (!widget) {
      if (dash) setStudioStatus(runtime.dashboardEditMode ? "Layout mode" : "Dashboard ready", (dash.widgets || []).length + " " + pluralWord((dash.widgets || []).length, "widget"));
      return;
    }
    const tile = dashTileFor(dash, widget);
    const position = "column " + (Math.floor(tile.x) + 1) + ", row " + (Math.floor(tile.y) + 1);
    setStudioStatus("Selected " + (widget.title || widgetTitle(widget)), sizeLabel(tile, dashCanvas(dash)) + " · " + position);
  }

  // ---------------------------------------------------------------------------
  // Widget bodies
  // ---------------------------------------------------------------------------
  function pivotWidgetHTML(pivot, table, options) {
    const opts = options || {};
    const limit = clamp(Math.round(Number(opts.rows) || 12), 3, 60);
    if (!table || !table.rows || !table.rows.length) return '<div class="chart-empty">' + esc(pivot.name) + " has no rows</div>";
    const rows = table.rows.slice(0, limit);
    const measures = table.measureCols.slice(0, 5);
    let html = '<div class="dash-pivot-wrap"><table class="s-grid pivot-grid"><thead><tr>' +
      table.rowFields.map((field) => "<th>" + esc(fieldLabel(field)) + "</th>").join("") +
      measures.map((measure) => '<th class="num">' + esc(measure.label) + "</th>").join("") +
      "</tr></thead><tbody>";
    rows.forEach((row) => {
      html += "<tr>" + row.labels.map((label) => "<td>" + esc(label == null ? "(blank)" : label) + "</td>").join("") +
        measures.map((measure) => '<td class="num pivot-measure">' + esc(formatPivotValue(row.cells[table.measureCols.indexOf(measure)], pivot.numberFormat, measure.valueSpec)) + "</td>").join("") + "</tr>";
    });
    html += "</tbody></table>";
    if (table.rows.length > limit) html += '<div class="dash-pivot-more">+' + (table.rows.length - limit) + " more groups</div>";
    return html + "</div>";
  }
  function formatKpiValue(value, kpi) {
    if (value == null || value === "") return "—";
    const n = toNum(value);
    if (n == null) return String(value);
    const format = kpi.format || "auto";
    const decimals = Number.isFinite(Number(kpi.decimals)) && kpi.decimals !== "" && kpi.decimals != null
      ? clamp(Math.round(Number(kpi.decimals)), 0, 6) : null;
    const numberOptions = decimals == null
      ? { maximumFractionDigits: 2 }
      : { minimumFractionDigits: decimals, maximumFractionDigits: decimals };
    let text;
    if (format === "compact") {
      text = decimals == null ? fmtCompact(n) : new Intl.NumberFormat(undefined, Object.assign({ notation: "compact" }, numberOptions)).format(n);
    } else if (format === "percent") {
      text = new Intl.NumberFormat(undefined, numberOptions).format(n) + "%";
    } else if (format === "currency") {
      text = (kpi.currency || "$") + new Intl.NumberFormat(undefined, numberOptions).format(n);
    } else if (format === "number") {
      text = new Intl.NumberFormat(undefined, numberOptions).format(n);
    } else if (decimals != null) {
      text = new Intl.NumberFormat(undefined, numberOptions).format(n);
    } else {
      text = formatPivotValue(value, "auto", { agg: kpi.agg });
    }
    return String(kpi.prefix || "") + text + String(kpi.suffix || "");
  }
  function kpiDeltaHTML(widget, result) {
    const kpi = widget.kpi || {};
    const compare = kpi.compare;
    if (!compare || !compare.field) return "";
    const columns = (result && result.columns) || [];
    const rows = (result && result.rows) || [];
    const currentIndex = columns.indexOf(kpi.field);
    const compareIndex = columns.indexOf(compare.field);
    if (currentIndex < 0 || compareIndex < 0) return "";
    const agg = kpi.agg || "sum";
    const current = aggregateValues(rows.map((row) => row[currentIndex]), agg);
    const base = aggregateValues(rows.map((row) => row[compareIndex]), compare.agg || agg);
    if (!Number.isFinite(current) || !Number.isFinite(base)) return "";
    const diff = current - base;
    if (Math.abs(diff) < 1e-9) {
      return '<span class="dash-kpi-delta flat">No change</span><span class="dash-kpi-vs">vs ' + esc(compare.label || fieldLabel(compare.field)) + "</span>";
    }
    const up = diff > 0;
    let text;
    if (compare.mode === "value") text = (up ? "+" : "") + fmtNumber(diff, "number");
    else if (base === 0) text = (up ? "+" : "") + fmtNumber(diff, "number");
    else text = (up ? "+" : "") + fmtNumber((diff / Math.abs(base)) * 100, "number") + "%";
    return '<span class="dash-kpi-delta ' + (up ? "up" : "down") + '"><span class="dash-kpi-arrow">' + (up ? "▲" : "▼") + "</span>" + esc(text) + "</span>" +
      '<span class="dash-kpi-vs">vs ' + esc(compare.label || fieldLabel(compare.field)) + "</span>";
  }
  function kpiSparklineHTML(widget, result) {
    const kpi = widget.kpi || {};
    if (!kpi.sparkline) return "";
    const columns = (result && result.columns) || [];
    const index = columns.indexOf(kpi.sparklineField || kpi.field || "");
    if (index < 0) return "";
    const values = ((result && result.rows) || []).map((row) => toNum(row[index])).filter((value) => value != null).slice(-42);
    if (values.length < 2) return "";
    const width = 220;
    const height = 36;
    const pad = 3;
    const min = Math.min.apply(null, values);
    const max = Math.max.apply(null, values);
    const span = max - min || 1;
    const step = (width - pad * 2) / (values.length - 1);
    const points = values.map((value, index2) => [pad + index2 * step, height - pad - ((value - min) / span) * (height - pad * 2)]);
    const line = points.map((point, index2) => (index2 ? "L" : "M") + point[0].toFixed(1) + " " + point[1].toFixed(1)).join(" ");
    const area = line + " L" + points[points.length - 1][0].toFixed(1) + " " + (height - pad) + " L" + points[0][0].toFixed(1) + " " + (height - pad) + " Z";
    return '<svg class="dash-kpi-spark" viewBox="0 0 ' + width + " " + height + '" preserveAspectRatio="none" aria-hidden="true"><path class="dash-kpi-spark-area" d="' + area + '"/><path class="dash-kpi-spark-line" d="' + line + '"/></svg>';
  }
  function kpiWidgetHTML(widget, result, options) {
    const opts = options || {};
    const kpi = widget.kpi || {};
    const columns = (result && result.columns) || [];
    const rows = (result && result.rows) || [];
    const index = Math.max(0, columns.indexOf(kpi.field || ""));
    const agg = kpi.agg || "sum";
    const value = aggregateValues(rows.map((row) => row[index]), agg);
    const explicitLabel = kpi.label || "";
    const label = explicitLabel || widget.title || (aggLabel(agg) + " " + (kpi.field || ""));
    const headerShown = opts.headerShown != null ? !!opts.headerShown : !(widget.style && widget.style.hideHeader);
    const showLabel = !headerShown || !!(explicitLabel && explicitLabel !== (widget.title || ""));
    const caption = kpi.caption || (aggLabel(agg) + " of " + fieldLabel(kpi.field || "value") + " · " + rows.length + " " + pluralWord(rows.length, "row"));
    return '<div class="dash-kpi">' +
      (showLabel ? '<div class="dash-kpi-label">' + esc(label) + "</div>" : "") +
      '<div class="dash-kpi-value">' + esc(formatKpiValue(value, kpi)) + "</div>" +
      '<div class="dash-kpi-meta">' + kpiDeltaHTML(widget, result) + '<span class="dash-kpi-caption">' + esc(caption) + "</span></div>" +
      kpiSparklineHTML(widget, result) +
      "</div>";
  }

  // ---------------------------------------------------------------------------
  // Dashboard data
  // ---------------------------------------------------------------------------
  async function loadDashboardData(items) {
    const seen = new Set();
    for (const item of items) {
      const key = item.type + ":" + item.id;
      if (seen.has(key)) continue;
      seen.add(key);
      try {
        if (item.type === "pivot") {
          const pivot = pivotById(item.id);
          if (!pivot) continue;
          await ensureDataset(pivot.queryId, false);
          if (!pivot.rows.length && !pivot.values.length) {
            const result = runtime.results.get(pivot.queryId);
            if (result) autoConfigurePivot(pivot, result);
          }
          const table = computePivotData(pivot);
          if (table) runtime.pivotCache.set(pivot.id, { table: table, builtAt: Date.now(), queryId: pivot.queryId });
        } else if (item.type === "query") {
          await ensureDataset(item.id, false);
        }
      } catch (err) {
        runtime.dashboardLoadFailures.add(key);
        console.warn("Dashboard data load failed", err);
      }
    }
    if (runtime.activeTab === "dashboard") renderDashboardWidgets();
  }
  async function refreshDashboardData() {
    const dash = activeDashboard();
    if (!dash) return;
    runtime.dashboardLoadFailures.clear();
    const queryIds = new Set();
    (dash.widgets || []).forEach((widget) => {
      if (widget.type === "pivot") { const pivot = pivotById(widget.refId); if (pivot) queryIds.add(pivot.queryId); }
      if (widget.type === "kpi" && widget.queryId) queryIds.add(widget.queryId);
      if (widget.type === "chart") {
        const chart = chartById(widget.refId);
        if (chart) {
          if (chart.pivotId) { const pivot = pivotById(chart.pivotId); if (pivot) queryIds.add(pivot.queryId); }
          else if (chart.queryId) queryIds.add(chart.queryId);
        }
      }
    });
    for (const qid of queryIds) {
      try { await ensureDataset(qid, true); } catch (err) { toast(err.message, "error"); }
    }
    (dash.widgets || []).forEach((widget) => {
      if (widget.type !== "pivot") return;
      const pivot = pivotById(widget.refId);
      if (!pivot) return;
      if (!pivot.rows.length && !pivot.values.length) {
        const result = runtime.results.get(pivot.queryId);
        if (result) autoConfigurePivot(pivot, result);
      }
      const table = computePivotData(pivot);
      if (table) runtime.pivotCache.set(pivot.id, { table: table, builtAt: Date.now(), queryId: pivot.queryId });
    });
    renderDashboardWidgets();
    toast("Dashboard refreshed", "ok", 1500);
  }
  function bindDashboardWidgetChrome(dash) {
    const canvas = $("dashCanvas");
    if (!canvas) return;
    canvas.querySelectorAll("[data-widget-menu]").forEach((button) => {
      button.addEventListener("click", (event) => {
        event.stopPropagation();
        const widget = (dash.widgets || []).find((item) => item.id === button.dataset.widgetMenu);
        openWidgetMenu(widget, button);
      });
    });
    canvas.querySelectorAll("[data-widget-settings]").forEach((button) => {
      button.addEventListener("click", (event) => {
        event.stopPropagation();
        openWidgetSettings(button.dataset.widgetSettings);
      });
    });
    canvas.querySelectorAll(".dash-widget").forEach((element) => {
      element.addEventListener("dblclick", (event) => {
        if (event.target.closest("button, .dash-resize")) return;
        openWidgetSettings(element.dataset.widgetId);
      });
      element.addEventListener("focusin", () => {
        if (runtime.activeTab === "dashboard") selectDashboardWidget(element.dataset.widgetId);
      });
    });
  }
  // ---------------------------------------------------------------------------
  // Dashboard interactions
  // ---------------------------------------------------------------------------
  function isTypingTarget(target) {
    if (!target) return false;
    const tag = String(target.tagName || "").toUpperCase();
    return tag === "INPUT" || tag === "TEXTAREA" || tag === "SELECT" || target.isContentEditable === true;
  }
  function bindDashboardLayout() {
    const canvas = $("dashCanvas");
    const dash = activeDashboard();
    if (!canvas || !dash || !runtime.dashboardEditMode) return;
    const cfg = dashCanvas(dash);
    if (canvas.classList.contains("stacked")) return;
    canvas.onpointerdown = (event) => {
      if (event.target === canvas) selectDashboardWidget(null);
    };
    canvas.querySelectorAll(".dash-widget").forEach((element) => {
      const widget = (dash.widgets || []).find((item) => item.id === element.dataset.widgetId);
      if (!widget) return;
      element.addEventListener("pointerdown", (event) => {
        if (event.button !== 0) return;
        if (event.target.closest("button, a, input, textarea, select, [data-widget-menu], [data-widget-settings], .dash-resize")) return;
        selectDashboardWidget(widget.id);
        if (event.target.closest(".dash-widget-head")) {
          beginDashboardGesture(event, "move", widget, element, cfg, dash, null);
        }
      });
      element.querySelectorAll(".dash-resize").forEach((handle) => {
        handle.addEventListener("pointerdown", (event) => {
          if (event.button !== 0) return;
          selectDashboardWidget(widget.id);
          beginDashboardGesture(event, "resize", widget, element, cfg, dash, handle.dataset.dir || "se");
        });
      });
    });
  }
  function beginDashboardGesture(event, kind, widget, element, cfg, dash, direction) {
    if (!runtime.dashboardEditMode) return;
    const canvas = $("dashCanvas");
    const wrap = $("dashCanvasWrap");
    if (!canvas || !wrap) return;
    event.stopPropagation();
    const width = canvas.clientWidth;
    const colWidth = Math.max(4, (width - cfg.gap * (cfg.cols - 1)) / cfg.cols);
    const colStep = colWidth + cfg.gap;
    const rowStep = cfg.rowHeight + cfg.gap;
    const start = dashTileFor(dash, widget);
    const startX = event.clientX;
    const startY = event.clientY;
    const before = dashSnapshot(dash);
    const minW = cfg.mode === "free" ? SL.MIN_FREE : 1;
    const minH = cfg.mode === "free" ? SL.MIN_FREE : 1;
    let current = Object.assign({}, start);
    let moved = false;
    let finished = false;
    const quantize = (value) => (cfg.mode === "free" ? Math.round(value / SL.FREE_STEP) * SL.FREE_STEP : Math.round(value));
    document.body.classList.add("dash-gesture");
    canvas.classList.add("gesture");
    element.classList.add("gesture");
    element.style.zIndex = "30";
    function paint() {
      if (canvas.classList.contains("stacked")) return;
      const parts = SL.placementParts(current, cfg);
      element.style.left = parts.left;
      element.style.top = parts.top;
      element.style.width = parts.width;
      element.style.height = parts.height;
    }
    function updateBadge() {
      const badge = element.querySelector(".dash-size-badge");
      if (badge) badge.textContent = sizeLabel(current, cfg);
    }
    function highlight() {
      const others = dashTiles(dash).filter((tile) => tile.id !== widget.id);
      const hit = new Set(others.filter((tile) => SL.overlaps(tile, current)).map((tile) => tile.id));
      canvas.querySelectorAll(".dash-widget").forEach((node) => node.classList.toggle("will-shift", hit.has(node.dataset.widgetId)));
    }
    function clearHighlight() {
      canvas.querySelectorAll(".dash-widget.will-shift").forEach((node) => node.classList.remove("will-shift"));
    }
    function autoScroll(ev) {
      const rect = wrap.getBoundingClientRect();
      const margin = 42;
      if (ev.clientY < rect.top + margin) wrap.scrollTop -= Math.ceil((rect.top + margin - ev.clientY) / 3);
      else if (ev.clientY > rect.bottom - margin) wrap.scrollTop += Math.ceil((ev.clientY - (rect.bottom - margin)) / 3);
      if (ev.clientX < rect.left + margin) wrap.scrollLeft -= 8;
      else if (ev.clientX > rect.right - margin) wrap.scrollLeft += 8;
    }
    function onMove(ev) {
      const dx = ev.clientX - startX;
      const dy = ev.clientY - startY;
      if (!moved && Math.abs(dx) + Math.abs(dy) > 3) moved = true;
      if (!moved) return;
      const unitsX = quantize(dx / colStep);
      const unitsY = quantize(dy / rowStep);
      if (kind === "move") {
        current.x = clamp(start.x + unitsX, 0, cfg.cols - start.w);
        current.y = clamp(start.y + unitsY, 0, SL.MAX_ROWS - start.h);
      } else {
        if (direction.includes("e")) current.w = clamp(start.w + unitsX, minW, cfg.cols - start.x);
        if (direction.includes("s")) current.h = clamp(start.h + unitsY, minH, SL.MAX_ROWS - start.y);
        if (direction.includes("w")) {
          const limit = start.x + start.w - minW;
          const nextX = clamp(start.x + unitsX, 0, limit);
          current.x = nextX;
          current.w = start.x + start.w - nextX;
        }
        if (direction.includes("n")) {
          const limit = start.y + start.h - minH;
          const nextY = clamp(start.y + unitsY, 0, limit);
          current.y = nextY;
          current.h = start.y + start.h - nextY;
        }
      }
      current = SL.normalizeTile(current, cfg, widget.type);
      paint();
      updateBadge();
      highlight();
      autoScroll(ev);
    }
    function cleanup() {
      document.removeEventListener("pointermove", onMove);
      document.removeEventListener("pointerup", onUp);
      document.removeEventListener("pointercancel", onUp);
      window.removeEventListener("keydown", onKey, true);
      document.body.classList.remove("dash-gesture");
      canvas.classList.remove("gesture");
      element.classList.remove("gesture");
      element.style.zIndex = "";
      clearHighlight();
    }
    function onUp(ev) {
      if (finished) return;
      if (ev && ev.pointerId !== event.pointerId) return;
      finished = true;
      cleanup();
      if (!moved) return;
      const tiles = dashTiles(dash).map((tile) => (tile.id === widget.id ? Object.assign({}, tile, current) : tile));
      dashApplyTiles(dash, SL.settle(tiles, widget.id, cfg));
      const changed = dashRecord(dash, before, kind === "move" ? "Move widget" : "Resize widget");
      if (changed) markDirty();
      renderDashboardWidgets();
      selectDashboardWidget(widget.id);
      if (changed) {
        const finalTile = dashTileFor(dash, widget);
        setStudioStatus((kind === "move" ? "Moved " : "Resized ") + (widget.title || widgetTitle(widget)), sizeLabel(finalTile, cfg));
      }
    }
    function onKey(ev) {
      if (ev.key !== "Escape") return;
      ev.preventDefault();
      ev.stopImmediatePropagation();
      finished = true;
      cleanup();
      renderDashboardWidgets();
      selectDashboardWidget(widget.id);
    }
    document.addEventListener("pointermove", onMove);
    document.addEventListener("pointerup", onUp);
    document.addEventListener("pointercancel", onUp);
    window.addEventListener("keydown", onKey, true);
  }
  function nudgeSelectedWidget(dx, dy, resize) {
    const dash = activeDashboard();
    if (!dash) return;
    const widget = (dash.widgets || []).find((item) => item.id === runtime.dashSelectedId);
    if (!widget) return;
    const cfg = dashCanvas(dash);
    const before = dashSnapshot(dash);
    const tile = dashTileFor(dash, widget);
    const step = cfg.mode === "free" ? 0.25 : 1;
    const minW = cfg.mode === "free" ? SL.MIN_FREE : 1;
    const minH = cfg.mode === "free" ? SL.MIN_FREE : 1;
    if (resize) {
      tile.w = clamp(tile.w + dx * step, minW, cfg.cols - tile.x);
      tile.h = clamp(tile.h + dy * step, minH, SL.MAX_ROWS - tile.y);
    } else {
      tile.x = clamp(tile.x + dx * step, 0, cfg.cols - tile.w);
      tile.y = clamp(tile.y + dy * step, 0, SL.MAX_ROWS - tile.h);
    }
    widget.layout = { x: tile.x, y: tile.y, w: tile.w, h: tile.h };
    dashApplyTiles(dash, SL.settle(dashTiles(dash), widget.id, cfg));
    if (dashRecord(dash, before, resize ? "Resize widget" : "Move widget")) markDirty();
    renderDashboardWidgets();
    selectDashboardWidget(widget.id);
  }
  function removeDashboardWidget(widgetId) {
    const dash = activeDashboard();
    if (!dash) return;
    const widget = (dash.widgets || []).find((item) => item.id === widgetId);
    if (!widget) return;
    dashMutate(dash, "Remove widget", () => {
      dash.widgets = dash.widgets.filter((item) => item.id !== widgetId);
    });
    if (runtime.dashSelectedId === widgetId) runtime.dashSelectedId = null;
    renderDashboardWidgets();
    toast("Widget removed", "ok", 1600);
  }
  function duplicateDashboardWidget(widgetId) {
    const dash = activeDashboard();
    if (!dash) return;
    const widget = (dash.widgets || []).find((item) => item.id === widgetId);
    if (!widget) return;
    const cfg = dashCanvas(dash);
    const copy = clone(widget);
    copy.id = uid("widget");
    const tile = dashTileFor(dash, widget);
    copy.layout = SL.findFreeSlot(dashTiles(dash), tile.w, tile.h, cfg.cols);
    dashMutate(dash, "Duplicate widget", () => { dash.widgets.push(copy); });
    runtime.dashSelectedId = copy.id;
    renderDashboardWidgets();
    selectDashboardWidget(copy.id);
  }
  function reorderDashboardWidget(widgetId, toFront) {
    const dash = activeDashboard();
    if (!dash) return;
    const widgets = dash.widgets || [];
    const index = widgets.findIndex((item) => item.id === widgetId);
    if (index < 0) return;
    dashMutate(dash, toFront ? "Bring widget to front" : "Send widget to back", () => {
      const [widget] = dash.widgets.splice(index, 1);
      if (toFront) dash.widgets.push(widget);
      else dash.widgets.unshift(widget);
    });
    renderDashboardWidgets();
    selectDashboardWidget(widgetId);
  }
  function moveWidgetToTop(widgetId) {
    const dash = activeDashboard();
    if (!dash) return;
    const widget = (dash.widgets || []).find((item) => item.id === widgetId);
    if (!widget) return;
    const cfg = dashCanvas(dash);
    dashMutate(dash, "Move widget to top", () => {
      const tile = dashTileFor(dash, widget);
      widget.layout = { x: tile.x, y: 0, w: tile.w, h: tile.h };
      dashApplyTiles(dash, SL.settle(dashTiles(dash), widget.id, cfg));
    });
    renderDashboardWidgets();
    selectDashboardWidget(widgetId);
  }
  function resizeWidgetTo(widgetId, how, options) {
    const dash = activeDashboard();
    if (!dash) return;
    const widget = (dash.widgets || []).find((item) => item.id === widgetId);
    if (!widget) return;
    const cfg = dashCanvas(dash);
    const silent = !!(options && options.silent);
    const applyResize = () => {
      const tile = dashTileFor(dash, widget);
      if (how === "full") { tile.x = 0; tile.w = cfg.cols; }
      else if (how === "half") { tile.w = Math.max(1, Math.round(cfg.cols / 2)); tile.x = Math.min(tile.x, cfg.cols - tile.w); }
      else if (how === "third") { tile.w = Math.max(1, Math.round(cfg.cols / 3)); tile.x = Math.min(tile.x, cfg.cols - tile.w); }
      else if (how === "reset") {
        const size = SL.defaultSize(widget.type, cfg.cols);
        tile.w = size.w;
        tile.h = size.h;
        tile.x = Math.min(tile.x, cfg.cols - tile.w);
      } else if (how === "tall") { tile.h = Math.min(SL.MAX_ROWS - tile.y, 6); }
      else if (how === "short") { tile.h = 2; }
      widget.layout = { x: tile.x, y: tile.y, w: tile.w, h: tile.h };
      dashApplyTiles(dash, SL.settle(dashTiles(dash), widget.id, cfg));
    };
    if (silent) applyResize();
    else dashMutate(dash, "Resize widget", applyResize);
    renderDashboardWidgets();
    selectDashboardWidget(widgetId);
  }
  function openWidgetMenu(widget, anchor) {
    if (!widget) return;
    const dash = activeDashboard();
    if (!dash) return;
    const cfg = dashCanvas(dash);
    const items = [
      { label: "Widget settings", icon: "sliders", onClick: () => openWidgetSettings(widget.id) },
      { label: "Open source asset", icon: "external", onClick: () => {
        if (widget.type === "pivot") { runtime.activePivotId = widget.refId; activateTab("pivot"); }
        else if (widget.type === "chart") { runtime.activeChartId = widget.refId; activateTab("chart"); }
        else if (widget.type === "kpi") { activateTab("sql"); }
      } },
      { sep: true },
      { label: "Duplicate widget", icon: "duplicate", onClick: () => duplicateDashboardWidget(widget.id) },
      { label: "Move to top", icon: "arrowUp", onClick: () => moveWidgetToTop(widget.id) },
      { label: "Make full width", icon: "columns", onClick: () => resizeWidgetTo(widget.id, "full") },
      { label: "Reset size", icon: "reset", onClick: () => resizeWidgetTo(widget.id, "reset") },
    ];
    if (cfg.mode === "free") {
      items.push({ sep: true });
      items.push({ label: "Bring to front", icon: "layers", onClick: () => reorderDashboardWidget(widget.id, true) });
      items.push({ label: "Send to back", icon: "layers", onClick: () => reorderDashboardWidget(widget.id, false) });
    }
    items.push({ sep: true });
    items.push({ label: "Remove from dashboard", icon: "trash", danger: true, onClick: () => removeDashboardWidget(widget.id) });
    openMenu(anchor, items);
  }

  // ---------------------------------------------------------------------------
  // Widget settings
  // ---------------------------------------------------------------------------
  function dashFormField(label, inner, hint) {
    return '<div class="s-form-field"><label>' + esc(label) + (hint ? ' <span class="optional">' + esc(hint) + "</span>" : "") + "</label>" + inner + "</div>";
  }
  function dashFormRow() {
    return '<div class="s-form-row">' + Array.prototype.slice.call(arguments).join("") + "</div>";
  }
  function dashSection(title, inner) {
    return '<section class="dash-set-section"><h4 class="dash-set-title">' + esc(title) + "</h4>" + inner + "</section>";
  }
  function dashSelectOptions(options, selected) {
    return options.map((option) => '<option value="' + esc(option.id) + '"' + (String(option.id) === String(selected) ? " selected" : "") + ">" + esc(option.label) + "</option>").join("");
  }
  function dashSwatchesMarkup(selected, id) {
    return '<div class="dash-swatches" id="' + esc(id) + '">' + DASH_ACCENTS.map((accent) =>
      '<button type="button" class="dash-swatch' + (accent.id ? " dash-swatch-" + accent.id : "") + (accent.id === selected ? " active" : "") + '" data-accent="' + esc(accent.id) + '" title="' + esc(accent.label) + '" aria-label="' + esc(accent.label) + '"></button>').join("") + "</div>";
  }
  function dashRangeField(label, id, value, min, max, step, unit) {
    return '<div class="s-form-field"><label>' + esc(label) + ' <span class="dash-range-value" id="' + id + 'Value">' + esc(String(value) + (unit || "")) + "</span></label>" +
      '<input type="range" class="dash-range" id="' + id + '" min="' + min + '" max="' + max + '" step="' + step + '" value="' + value + '"></div>';
  }
  function dashGeometryInputs(dash, widget) {
    const cfg = dashCanvas(dash);
    const tile = dashTileFor(dash, widget);
    const step = cfg.mode === "free" ? "0.05" : "1";
    const minW = cfg.mode === "free" ? SL.MIN_FREE : 1;
    return dashFormRow(
      dashFormField("Column position", '<input class="s-input" type="number" id="wsX" min="0" max="' + (cfg.cols - 1) + '" step="' + step + '" value="' + tile.x + '">') +
      dashFormField("Row position", '<input class="s-input" type="number" id="wsY" min="0" step="' + step + '" value="' + tile.y + '">')
    ) + dashFormRow(
      dashFormField("Width", '<input class="s-input" type="number" id="wsW" min="' + minW + '" max="' + cfg.cols + '" step="' + step + '" value="' + tile.w + '">') +
      dashFormField("Height", '<input class="s-input" type="number" id="wsH" min="' + minW + '" max="' + SL.MAX_ROWS + '" step="' + step + '" value="' + tile.h + '">')
    );
  }
  function populateKpiWidgetFields(queryId, selectedField, fieldId) {
    const fieldSelect = $(fieldId || "wsKpiField");
    if (!fieldSelect) return;
    const result = queryId ? runtime.results.get(queryId) : null;
    if (!result) {
      fieldSelect.innerHTML = '<option value="">Run the dataset first</option>';
      return;
    }
    const columns = result.columns || [];
    const kinds = columnKindMap(result);
    const chosen = selectedField || columns.find((column) => kinds[column] === "num") || columns[0] || "";
    fieldSelect.innerHTML = columns.length
      ? columns.map((column) => '<option value="' + esc(column) + '"' + (column === chosen ? " selected" : "") + ">" + esc(column) + " (" + esc(friendlyKind(kinds[column])) + ")</option>").join("")
      : '<option value="">No columns</option>';
    if (columns.includes(chosen)) fieldSelect.value = chosen;
  }
  function populateCompareFields(queryId, selected) {
    const select = $("wsKpiCompare");
    if (!select) return;
    const result = queryId ? runtime.results.get(queryId) : null;
    const kinds = result ? columnKindMap(result) : {};
    const columns = result ? (result.columns || []).filter((column) => kinds[column] === "num") : [];
    select.innerHTML = '<option value="">None</option>' + columns.map((column) => '<option value="' + esc(column) + '"' + (column === selected ? " selected" : "") + ">" + esc(column) + "</option>").join("");
    if (columns.includes(selected)) select.value = selected;
  }
  function populateSparkFields(queryId, selected) {
    const select = $("wsKpiSparkField");
    if (!select) return;
    const result = queryId ? runtime.results.get(queryId) : null;
    const columns = result ? result.columns || [] : [];
    select.innerHTML = columns.length
      ? columns.map((column) => '<option value="' + esc(column) + '"' + (column === selected ? " selected" : "") + ">" + esc(column) + "</option>").join("")
      : '<option value="">No columns</option>';
    if (columns.includes(selected)) select.value = selected;
  }
  function friendlyKind(kind) {
    return ({ num: "number", date: "date", bool: "boolean" })[kind] || "text";
  }
  function openWidgetSettings(widgetId) {
    const dash = activeDashboard();
    const widget = dash && (dash.widgets || []).find((item) => item.id === widgetId);
    if (!widget) return;
    const cfg = dashCanvas(dash);
    const style = widgetStyle(widget);
    const kpi = widget.kpi || {};
    const dashBefore = dashSnapshot(dash);
    let committed = false;
    let closed = false;
    const queryId = widget.queryId || (activeQuery() ? activeQuery().id : "");
    const queryResult = queryId ? runtime.results.get(queryId) : null;
    const queryColumns = queryResult ? queryResult.columns : [];
    const numericColumns = queryResult ? queryColumns.filter((column) => columnKindMap(queryResult)[column] === "num") : [];
    const modal = openModal({
      title: "Widget settings",
      subtitle: "Tune the content, appearance and size. Changes preview live on the canvas.",
      wide: true,
      onClose: () => {
        closed = true;
        if (committed) return;
        committed = true;
        dashRestoreSnapshot(dash, dashBefore);
        renderDashboardView();
      },
    });
    const queryOptions = state.queries.length
      ? state.queries.map((query) => '<option value="' + query.id + '"' + (query.id === queryId ? " selected" : "") + ">" + esc(query.name || "Untitled query") + "</option>").join("")
      : '<option value="">No query datasets</option>';
    const fieldOptions = queryResult
      ? queryColumns.map((column) => '<option value="' + esc(column) + '"' + (column === kpi.field ? " selected" : "") + ">" + esc(column) + "</option>").join("")
      : '<option value="">Run the dataset first</option>';
    const compareOptions = '<option value="">None</option>' + numericColumns.map((column) => '<option value="' + esc(column) + '"' + (kpi.compare && kpi.compare.field === column ? " selected" : "") + ">" + esc(column) + "</option>").join("");
    const sparkOptions = queryColumns.map((column) => '<option value="' + esc(column) + '"' + ((kpi.sparklineField || kpi.field) === column ? " selected" : "") + ">" + esc(column) + "</option>").join("");
    let html = dashSection("Content",
      dashFormRow(
        dashFormField("Title", '<input class="s-input" id="wsTitle" value="' + esc(widget.title || "") + '" placeholder="' + esc(widgetTitle(widget)) + '">') +
        dashFormField("Subtitle", '<input class="s-input" id="wsSubtitle" value="' + esc(style.subtitle) + '" placeholder="Optional context line">', "optional")
      )
    );
    if (widget.type === "kpi") {
      html += dashSection("KPI", dashFormRow(
        dashFormField("Dataset", '<select class="s-select" id="wsKpiQuery">' + queryOptions + "</select>") +
        dashFormField("Measure field", '<select class="s-select" id="wsKpiField">' + fieldOptions + "</select>")
      ) + dashFormRow(
        dashFormField("Aggregation", '<select class="s-select" id="wsKpiAgg">' + [["sum", "Sum"], ["avg", "Average"], ["count", "Count"], ["min", "Min"], ["max", "Max"], ["countDistinct", "Distinct"]].map(([value, label]) => '<option value="' + value + '"' + ((kpi.agg || "sum") === value ? " selected" : "") + ">" + label + "</option>").join("") + "</select>") +
        dashFormField("Label", '<input class="s-input" id="wsKpiLabel" value="' + esc(kpi.label || "") + '" placeholder="Total premium">')
      ) + dashFormField("Caption", '<input class="s-input" id="wsKpiCaption" value="' + esc(kpi.caption || "") + '" placeholder="Comparison note shown under the value">', "optional") +
      dashFormRow(
        dashFormField("Format", '<select class="s-select" id="wsKpiFormat">' + dashSelectOptions(DASH_KPI_FORMATS, kpi.format || "auto") + "</select>") +
        dashFormField("Decimals", '<input class="s-input" id="wsKpiDecimals" type="number" min="0" max="6" step="1" value="' + (Number.isFinite(Number(kpi.decimals)) ? kpi.decimals : "") + '" placeholder="Auto">')
      ) + dashFormRow(
        dashFormField("Prefix", '<input class="s-input" id="wsKpiPrefix" value="' + esc(kpi.prefix || "") + '" placeholder="¥">') +
        dashFormField("Suffix", '<input class="s-input" id="wsKpiSuffix" value="' + esc(kpi.suffix || "") + '" placeholder="M">')
      ) + dashFormField("Currency symbol", '<input class="s-input" id="wsKpiCurrency" value="' + esc(kpi.currency || "$") + '" placeholder="$">', "currency format only") +
      dashFormRow(
        dashFormField("Compare with", '<select class="s-select" id="wsKpiCompare">' + compareOptions + "</select>") +
        dashFormField("Comparison mode", '<select class="s-select" id="wsKpiCompareMode">' + [["percent", "Percent change"], ["value", "Absolute difference"]].map(([value, label]) => '<option value="' + value + '"' + ((kpi.compare && kpi.compare.mode === value) ? " selected" : "") + ">" + label + "</option>").join("") + "</select>")
      ) + dashFormRow(
        dashFormField("Comparison aggregate", '<select class="s-select" id="wsKpiCompareAgg">' + [["sum", "Sum"], ["avg", "Average"], ["count", "Count"], ["min", "Min"], ["max", "Max"], ["countDistinct", "Distinct"]].map(([value, label]) => '<option value="' + value + '"' + ((kpi.compare && kpi.compare.agg === value) ? " selected" : "") + ">" + label + "</option>").join("") + "</select>") +
        dashFormField("Comparison label", '<input class="s-input" id="wsKpiCompareLabel" value="' + esc(kpi.compare && kpi.compare.label || "") + '" placeholder="Last year">', "optional")
      ) + '<label class="checkbox-line"><input type="checkbox" class="s-checkbox" id="wsKpiSpark"' + (kpi.sparkline ? " checked" : "") + ">Show a sparkline of the measure</label>" +
      (queryColumns.length ? dashFormField("Sparkline field", '<select class="s-select" id="wsKpiSparkField">' + sparkOptions + "</select>") : ""));
    } else if (widget.type === "chart") {
      html += dashSection("Chart", dashFormRow(
        dashFormField("Chart type", '<select class="s-select" id="wsChartType">' + dashSelectOptions(DASH_CHART_TYPES, style.chartType) + "</select>") +
        dashFormField("Palette", '<select class="s-select" id="wsChartPalette">' + dashSelectOptions(DASH_PALETTES, style.palette) + "</select>")
      ) + dashFormRow(
        dashFormField("Legend", '<select class="s-select" id="wsChartLegend">' + [["", "Chart setting"], ["1", "Show"], ["0", "Hide"]].map(([value, label]) => '<option value="' + value + '"' + (style.showLegend == null ? (value === "" ? " selected" : "") : String(style.showLegend ? "1" : "0") === value ? " selected" : "") + ">" + label + "</option>").join("") + "</select>") +
        dashFormField("Data labels", '<select class="s-select" id="wsChartLabels">' + [["", "Chart setting"], ["1", "Show"], ["0", "Hide"]].map(([value, label]) => '<option value="' + value + '"' + (style.showLabels == null ? (value === "" ? " selected" : "") : String(style.showLabels ? "1" : "0") === value ? " selected" : "") + ">" + label + "</option>").join("") + "</select>")
      ) + dashFormField("Stacked", '<select class="s-select" id="wsChartStacked">' + [["", "Chart setting"], ["1", "Stacked"], ["0", "Grouped"]].map(([value, label]) => '<option value="' + value + '"' + (style.stacked == null ? (value === "" ? " selected" : "") : String(style.stacked ? "1" : "0") === value ? " selected" : "") + ">" + label + "</option>").join("") + "</select>"));
    } else if (widget.type === "pivot") {
      html += dashSection("Pivot", dashFormField("Rows shown", '<input class="s-input" id="wsPivotRows" type="number" min="3" max="60" step="1" value="' + (style.pivotRows || 12) + '">', "scroll the card for more"));
    } else if (widget.type === "text") {
      html += dashSection("Note", dashFormField("Markdown", '<textarea id="wsText" style="min-height:150px">' + esc(widget.text || "") + "</textarea>") + dashFormRow(
        dashFormField("Text size", '<input class="s-input" id="wsTextSize" type="number" min="9" max="24" step="1" value="' + (style.textSize || 11.5) + '">') +
        dashFormField("Alignment", '<select class="s-select" id="wsTextAlign">' + dashSelectOptions(DASH_ALIGNMENTS, style.align) + "</select>")
      ));
    }
    const valueSizeField = widget.type === "kpi" ? dashRangeField("Value size", "wsValueSize", style.valueSize || 36, 18, 72, 1, " px") : "";
    html += dashSection("Appearance",
      dashFormField("Accent", dashSwatchesMarkup(style.accent, "wsAccent")) +
      dashFormRow(
        dashFormField("Fill", '<select class="s-select" id="wsFill">' + dashSelectOptions(DASH_FILLS, style.fill) + "</select>") +
        dashFormField("Alignment", '<select class="s-select" id="wsAlign2">' + dashSelectOptions(DASH_ALIGNMENTS, style.align) + "</select>")
      ) +
      dashRangeField("Corner radius", "wsRadius", style.radius == null ? cfg.radius : style.radius, 0, 20, 1, " px") +
      dashRangeField("Card padding", "wsPad", style.pad == null ? 12 : style.pad, 0, 32, 1, " px") +
      valueSizeField +
      dashFormRow(
        '<label class="checkbox-line"><input type="checkbox" class="s-checkbox" id="wsShadow"' + (style.shadow ? " checked" : "") + ">Card shadow</label>",
        '<label class="checkbox-line"><input type="checkbox" class="s-checkbox" id="wsHideHeader"' + (style.hideHeader ? " checked" : "") + ">Hide header</label>"
      ) +
      '<div class="s-form-hint">Hidden headers stay visible in layout mode; they are hidden in preview, presentation and export.</div>'
    );
    html += dashSection("Size and position", dashGeometryInputs(dash, widget) +
      '<div class="dash-size-presets"><button type="button" class="s-btn small" data-ws-size="full">Full width</button><button type="button" class="s-btn small" data-ws-size="half">Half</button><button type="button" class="s-btn small" data-ws-size="third">Third</button><button type="button" class="s-btn small" data-ws-size="short">Short</button><button type="button" class="s-btn small" data-ws-size="tall">Tall</button><button type="button" class="s-btn small" data-ws-size="reset">Reset</button></div>' +
      '<div class="s-form-hint">' + esc(cfg.mode === "free" ? "Freeform canvas: any size is allowed and cards can overlap." : "Grid canvas: " + cfg.cols + " columns. Drag any edge or corner on the canvas to resize.") + "</div>");
    modal.body.innerHTML = html;
    const preview = debounce(() => {
      if (closed) return;
      readWidgetForm();
      renderDashboardWidgets();
    }, 90);
    function value(id) {
      const el = $(id);
      return el ? el.value : "";
    }
    function checked(id) {
      const el = $(id);
      return !!(el && el.checked);
    }
    function numberOrNull(id) {
      const raw = value(id);
      if (raw === "" || raw == null) return null;
      const n = Number(raw);
      return Number.isFinite(n) ? n : null;
    }
    function triState(id) {
      const raw = value(id);
      if (raw === "1") return true;
      if (raw === "0") return false;
      return null;
    }
    function readWidgetForm() {
      widget.title = value("wsTitle").trim();
      const nextStyle = Object.assign({}, widget.style || {});
      nextStyle.subtitle = value("wsSubtitle").trim();
      const accentButton = modal.body.querySelector("#wsAccent .active");
      nextStyle.accent = accentButton ? accentButton.dataset.accent : "";
      nextStyle.fill = value("wsFill");
      nextStyle.align = value("wsAlign2") || value("wsTextAlign") || "";
      const hadStyle = !!widget.style;
      const touched = (id) => {
        const el = $(id);
        return !!(el && el.dataset.touched === "1");
      };
      nextStyle.radius = (touched("wsRadius") || (hadStyle && widget.style.radius != null)) ? numberOrNull("wsRadius") : null;
      nextStyle.pad = (touched("wsPad") || (hadStyle && widget.style.pad != null)) ? numberOrNull("wsPad") : null;
      nextStyle.shadow = checked("wsShadow");
      nextStyle.hideHeader = checked("wsHideHeader");
      if (widget.type === "chart") {
        nextStyle.chartType = value("wsChartType");
        nextStyle.palette = value("wsChartPalette");
        nextStyle.showLegend = triState("wsChartLegend");
        nextStyle.showLabels = triState("wsChartLabels");
        nextStyle.stacked = triState("wsChartStacked");
      }
      if (widget.type === "kpi") nextStyle.valueSize = (touched("wsValueSize") || (hadStyle && widget.style.valueSize != null)) ? numberOrNull("wsValueSize") : null;
      if (widget.type === "text") {
        nextStyle.textSize = (touched("wsTextSize") || (hadStyle && widget.style.textSize != null)) ? numberOrNull("wsTextSize") : null;
        widget.text = value("wsText");
      }
      if (widget.type === "pivot") nextStyle.pivotRows = (touched("wsPivotRows") || (hadStyle && widget.style.pivotRows != null)) ? numberOrNull("wsPivotRows") : null;
      widget.style = nextStyle;
      if (widget.type === "kpi") {
        widget.queryId = value("wsKpiQuery") || widget.queryId || "";
        widget.kpi = Object.assign({}, widget.kpi || {}, {
          field: value("wsKpiField") || (widget.kpi || {}).field || "",
          agg: value("wsKpiAgg") || "sum",
          label: value("wsKpiLabel").trim(),
          caption: value("wsKpiCaption").trim(),
          format: value("wsKpiFormat") || "auto",
          decimals: numberOrNull("wsKpiDecimals"),
          prefix: value("wsKpiPrefix"),
          suffix: value("wsKpiSuffix"),
          currency: value("wsKpiCurrency") || "$",
          sparkline: checked("wsKpiSpark"),
          sparklineField: value("wsKpiSparkField") || "",
        });
        const compareField = value("wsKpiCompare");
        widget.kpi.compare = compareField ? {
          field: compareField,
          agg: value("wsKpiCompareAgg") || widget.kpi.agg,
          mode: value("wsKpiCompareMode") || "percent",
          label: value("wsKpiCompareLabel").trim(),
        } : null;
      }
      const tile = dashTileFor(dash, widget);
      const x = numberOrNull("wsX");
      const y = numberOrNull("wsY");
      const w = numberOrNull("wsW");
      const h = numberOrNull("wsH");
      widget.layout = SL.normalizeTile({
        x: x == null ? tile.x : x,
        y: y == null ? tile.y : y,
        w: w == null ? tile.w : w,
        h: h == null ? tile.h : h,
      }, cfg, widget.type);
    }
    function markTouched(event) {
      const target = event.target;
      if (target && target.id) target.dataset.touched = "1";
    }
    modal.body.addEventListener("input", (event) => {
      const target = event.target;
      markTouched(event);
      if (target && target.type === "range") {
        const output = $(target.id + "Value");
        if (output) output.textContent = target.value + " px";
      }
      preview();
    });
    modal.body.addEventListener("change", (event) => {
      markTouched(event);
      preview();
    });
    modal.body.querySelectorAll("#wsAccent .dash-swatch").forEach((button) => {
      button.addEventListener("click", () => {
        if (closed) return;
        modal.body.querySelectorAll("#wsAccent .dash-swatch").forEach((item) => item.classList.toggle("active", item === button));
        readWidgetForm();
        renderDashboardWidgets();
      });
    });
    modal.body.querySelectorAll("[data-ws-size]").forEach((button) => {
      button.addEventListener("click", () => {
        if (closed) return;
        resizeWidgetTo(widget.id, button.dataset.wsSize, { silent: true });
        const tile = dashTileFor(dash, widget);
        ["wsX", "wsY", "wsW", "wsH"].forEach((id, index) => {
          const el = $(id);
          if (el) el.value = [tile.x, tile.y, tile.w, tile.h][index];
        });
      });
    });
      const querySelect = $("wsKpiQuery");
    if (querySelect) {
      querySelect.addEventListener("change", async () => {
        const nextQueryId = querySelect.value;
        const currentKpi = widget.kpi || {};
        try { await ensureDataset(nextQueryId, false); } catch (err) { toast(err.message, "error"); }
        if (closed) return;
        populateKpiWidgetFields(nextQueryId, currentKpi.field, "wsKpiField");
        populateCompareFields(nextQueryId, currentKpi.compare ? currentKpi.compare.field : "");
        populateSparkFields(nextQueryId, currentKpi.sparklineField || currentKpi.field);
        readWidgetForm();
        renderDashboardWidgets();
      });
    }
    setModalFoot(modal, [
      { label: "Cancel", onClick: () => { closed = true; committed = true; dashRestoreSnapshot(dash, dashBefore); modal.close(); renderDashboardView(); } },
      { label: "Apply", primary: true, icon: "check", onClick: () => {
        closed = true;
        committed = true;
        readWidgetForm();
        dashApplyTiles(dash, SL.settle(dashTiles(dash), widget.id, cfg));
        dashRecord(dash, dashBefore, "Edit widget");
        markDirty();
        modal.close();
        renderDashboardView();
        selectDashboardWidget(widget.id);
      } },
    ], '<button type="button" class="s-btn small" id="wsDuplicate">' + icon("duplicate") + "<span>Duplicate</span></button>" +
      '<button type="button" class="s-btn small danger" id="wsRemove">' + icon("trash") + "<span>Remove</span></button>");
    const duplicate = $("wsDuplicate");
    if (duplicate) duplicate.addEventListener("click", () => { closed = true; committed = true; modal.close(); duplicateDashboardWidget(widget.id); });
    const remove = $("wsRemove");
    if (remove) remove.addEventListener("click", () => { closed = true; committed = true; modal.close(); removeDashboardWidget(widget.id); });
    setTimeout(() => { const title = $("wsTitle"); if (title) { title.focus(); title.select(); } }, 40);
  }

  // ---------------------------------------------------------------------------
  // Dashboard settings
  // ---------------------------------------------------------------------------
  function openDashboardSettings() {
    const dash = activeDashboard();
    if (!dash) return;
    const cfg = dashCanvas(dash);
    const dashBefore = dashSnapshot(dash);
    let committed = false;
    let closed = false;
    const modal = openModal({
      title: "Dashboard settings",
      subtitle: "Control the canvas grid, density, look and presentation.",
      wide: true,
      onClose: () => {
        closed = true;
        if (committed) return;
        committed = true;
        dashRestoreSnapshot(dash, dashBefore);
        renderDashboardView();
      },
    });
    const densityId = DASH_DENSITIES.find((item) => item.rowHeight === cfg.rowHeight && item.gap === cfg.gap && item.pad === cfg.pad);
    modal.body.innerHTML =
      dashSection("Basics",
        dashFormRow(
          dashFormField("Name", '<input class="s-input" id="dsName" value="' + esc(dash.name || "") + '">') +
          dashFormField("Content width", '<select class="s-select" id="dsFixedWidth">' + [[0, "Fluid"], [1200, "1200 px"], [1440, "1440 px"], [1600, "1600 px"]].map(([value, label]) => '<option value="' + value + '"' + (Number(cfg.fixedWidth) === value ? " selected" : "") + ">" + label + "</option>").join("") + "</select>")
        ) +
        dashFormField("Description", '<textarea id="dsDescription" style="min-height:58px" placeholder="What this dashboard is for">' + esc(dash.description || "") + "</textarea>", "optional")
      ) +
      dashSection("Canvas",
        dashFormRow(
          dashFormField("Layout mode", '<select class="s-select" id="dsMode"><option value="grid"' + (cfg.mode === "grid" ? " selected" : "") + '>Grid — snap to columns</option><option value="free"' + (cfg.mode === "free" ? " selected" : "") + '>Freeform — place anywhere</option></select>') +
          dashFormField("Columns", '<select class="s-select" id="dsCols">' + SL.COLUMN_CHOICES.map((count) => '<option value="' + count + '"' + (count === cfg.cols ? " selected" : "") + ">" + count + "</option>").join("") + "</select>")
        ) +
        dashFormRow(
          dashFormField("Density", '<select class="s-select" id="dsDensity"><option value="">Custom</option>' + DASH_DENSITIES.map((item) => '<option value="' + item.id + '"' + (densityId && densityId.id === item.id ? " selected" : "") + ">" + esc(item.label) + "</option>").join("") + "</select>") +
          dashFormField("Gap", '<input class="s-input" id="dsGap" type="number" min="0" max="28" step="1" value="' + cfg.gap + '">')
        ) +
        dashFormRow(
          dashFormField("Row height", '<input class="s-input" id="dsRowHeight" type="number" min="40" max="140" step="2" value="' + cfg.rowHeight + '">') +
          dashFormField("Padding", '<input class="s-input" id="dsPad" type="number" min="0" max="40" step="1" value="' + cfg.pad + '">')
        ) +
        '<label class="checkbox-line"><input type="checkbox" class="s-checkbox" id="dsCompact"' + (cfg.compact ? " checked" : "") + (cfg.mode === "free" ? " disabled" : "") + ">Pull cards up to close vertical gaps</label>"
      ) +
      dashSection("Appearance",
        dashFormRow(
          dashFormField("Background", '<select class="s-select" id="dsBackground">' + dashSelectOptions(DASH_BACKGROUNDS, cfg.background) + "</select>") +
          dashFormField("Corner radius", '<input class="s-input" id="dsRadius" type="number" min="0" max="20" step="1" value="' + cfg.radius + '">')
        ) +
        dashFormField("Accent", dashSwatchesMarkup(cfg.accent, "dsAccent")) +
        '<label class="checkbox-line"><input type="checkbox" class="s-checkbox" id="dsShadow"' + (cfg.shadow ? " checked" : "") + ">Card shadows</label>" +
        '<label class="checkbox-line" style="margin-top:7px"><input type="checkbox" class="s-checkbox" id="dsHeaders"' + (cfg.showHeaders ? " checked" : "") + ">Show card headers</label>"
      ) +
      dashSection("Layout tools",
        '<div class="dash-size-presets"><button type="button" class="s-btn small" id="dsTidy">' + icon("tidy") + "<span>Tidy</span></button>" +
        '<button type="button" class="s-btn small" id="dsArrange">' + icon("rows") + "<span>Auto arrange</span></button>" +
        '<button type="button" class="s-btn small" id="dsFit">' + icon("fit") + "<span>Full width</span></button></div>" +
        '<div class="s-form-hint" style="margin-top:7px">Tidy closes gaps. Auto arrange keeps the visual order and flows every card into rows. Your canvas can be undone after applying.</div>'
      );
    function value(id) {
      const el = $(id);
      return el ? el.value : "";
    }
    function checked(id) {
      const el = $(id);
      return !!(el && el.checked);
    }
    function applyCanvasPatch(patch, structural) {
      const previousCols = dashCanvas(dash).cols;
      dash.canvas = Object.assign({}, dash.canvas || {}, patch);
      const next = dashCanvas(dash);
      if (patch.cols && next.cols !== previousCols) {
        const tiles = dashTiles(dash).map((tile) => SL.scaleTile(tile, previousCols, next.cols, next.mode));
        dashApplyTiles(dash, SL.settle(tiles, null, next));
      }
      if (structural) renderDashboardWidgets();
      else applyCanvasChrome(dash, next);
    }
    function readCanvasForm() {
      const current = dashCanvas(dash);
      dash.name = value("dsName").trim() || dash.name;
      dash.description = value("dsDescription").trim();
      const density = DASH_DENSITIES.find((item) => item.id === value("dsDensity"));
      const activeSwatch = modal.body.querySelector("#dsAccent .active");
      return {
        mode: value("dsMode") === "free" ? "free" : "grid",
        cols: Number(value("dsCols")) || current.cols,
        rowHeight: density ? density.rowHeight : (Number(value("dsRowHeight")) || current.rowHeight),
        gap: density ? density.gap : Math.max(0, Number(value("dsGap")) || 0),
        pad: density ? density.pad : Math.max(0, Number(value("dsPad")) || 0),
        compact: checked("dsCompact"),
        background: value("dsBackground") || "grid",
        accent: activeSwatch ? activeSwatch.dataset.accent : "",
        radius: Number(value("dsRadius")) || 0,
        shadow: checked("dsShadow"),
        showHeaders: checked("dsHeaders"),
        fixedWidth: Number(value("dsFixedWidth")) || 0,
      };
    }
    const preview = debounce(() => {
      if (closed) return;
      const patch = readCanvasForm();
      const previous = dash.canvas || {};
      const structural = ["mode", "cols", "showHeaders"].some((key) => String(previous[key]) !== String(patch[key]));
      applyCanvasPatch(patch, structural);
    }, 90);
    modal.body.addEventListener("input", preview);
    modal.body.addEventListener("change", preview);
    ["dsGap", "dsRowHeight", "dsPad"].forEach((id) => {
      const input = $(id);
      if (input) input.addEventListener("input", () => { const densitySelect = $("dsDensity"); if (densitySelect) densitySelect.value = ""; });
    });
    const modeSelect = $("dsMode");
    if (modeSelect) {
      modeSelect.addEventListener("change", () => {
        const compactBox = $("dsCompact");
        if (compactBox) compactBox.disabled = modeSelect.value === "free";
      });
    }
    const densitySelect = $("dsDensity");
    if (densitySelect) {
      densitySelect.addEventListener("change", () => {
        const density = DASH_DENSITIES.find((item) => item.id === densitySelect.value);
        if (!density) return;
        if ($("dsRowHeight")) $("dsRowHeight").value = density.rowHeight;
        if ($("dsGap")) $("dsGap").value = density.gap;
        if ($("dsPad")) $("dsPad").value = density.pad;
      });
    }
    modal.body.querySelectorAll("#dsAccent .dash-swatch").forEach((button) => {
      button.addEventListener("click", () => {
        if (closed) return;
        modal.body.querySelectorAll("#dsAccent .dash-swatch").forEach((item) => item.classList.toggle("active", item === button));
        const patch = readCanvasForm();
        applyCanvasPatch(patch, false);
      });
    });
    $("dsTidy").addEventListener("click", () => {
      const next = dashCanvas(dash);
      dashApplyTiles(dash, SL.compact(dashTiles(dash), next.cols));
      renderDashboardWidgets();
    });
    $("dsArrange").addEventListener("click", () => {
      const next = dashCanvas(dash);
      dashApplyTiles(dash, SL.settle(SL.autoArrange(dashTiles(dash), next.cols), null, next));
      renderDashboardWidgets();
    });
    $("dsFit").addEventListener("click", () => {
      const patch = readCanvasForm();
      patch.fixedWidth = 0;
      $("dsFixedWidth").value = "0";
      applyCanvasPatch(patch, false);
    });
    setModalFoot(modal, [
      { label: "Cancel", onClick: () => { closed = true; committed = true; dashRestoreSnapshot(dash, dashBefore); modal.close(); renderDashboardView(); } },
      { label: "Apply", primary: true, icon: "check", onClick: () => {
        closed = true;
        committed = true;
        const patch = readCanvasForm();
        applyCanvasPatch(patch, false);
        dash.name = value("dsName").trim() || dash.name;
        dash.description = value("dsDescription").trim();
        dashApplyTiles(dash, SL.settle(dashTiles(dash), null, dashCanvas(dash)));
        dashRecord(dash, dashBefore, "Dashboard settings");
        markDirty();
        modal.close();
        renderDashboardView();
      } },
    ], '<button type="button" class="s-btn small" id="dsDuplicate">' + icon("duplicate") + "<span>Duplicate</span></button>" +
      '<button type="button" class="s-btn small danger" id="dsDelete">' + icon("trash") + "<span>Delete dashboard</span></button>");
    $("dsDuplicate").addEventListener("click", () => {
      // Commit any live canvas edits so the duplicate and its undo entry agree.
      applyCanvasPatch(readCanvasForm(), false);
      dashRecord(dash, dashBefore, "Dashboard settings");
      const copy = clone(dash);
      copy.id = uid("dash");
      copy.name = (dash.name || "Dashboard") + (window.StudioI18N && window.StudioI18N.lang() === "zh" ? " 副本" : " copy");
      copy.widgets = (dash.widgets || []).map((widget) => Object.assign(clone(widget), { id: uid("widget") }));
      copy.createdAt = new Date().toISOString();
      copy.updatedAt = copy.createdAt;
      state.dashboards.push(copy);
      runtime.activeDashboardId = copy.id;
      runtime.dashHistory = { dashId: copy.id, stack: [], index: -1 };
      runtime.dashSelectedId = null;
      closed = true;
      committed = true;
      modal.close();
      renderDashboardView();
      markDirty();
      toast("Dashboard duplicated", "ok", 1800);
    });
    $("dsDelete").addEventListener("click", async () => {
      const ok = await confirmStudio({
        title: "Delete this dashboard?",
        message: "The dashboard and its layout will be removed. Source pivots and charts are kept.",
        confirmLabel: "Delete dashboard",
        danger: true,
      });
      if (!ok) return;
      closed = true;
      committed = true;
      modal.close();
      state.dashboards = state.dashboards.filter((item) => item.id !== dash.id);
      runtime.activeDashboardId = state.dashboards[0] ? state.dashboards[0].id : null;
      runtime.dashHistory = { dashId: runtime.activeDashboardId || "", stack: [], index: -1 };
      runtime.dashSelectedId = null;
      renderDashboardView();
      markDirty();
      toast("Dashboard deleted", "ok", 1800);
    });
    setTimeout(() => { const name = $("dsName"); if (name) { name.focus(); name.select(); } }, 40);
  }

  // ---------------------------------------------------------------------------
  // Add widget
  // ---------------------------------------------------------------------------
  function openAddWidgetModal() {
    let dash = ensureDashboard();
    if (!dash) dash = newDashboard({ silent: true });
    const cfg = dashCanvas(dash);
    const modal = openModal({ title: "Add dashboard widget", subtitle: "Compose saved assets into the dashboard canvas.", wide: true });
    modal.body.innerHTML = `
      <div class="s-form-field"><label>Widget type</label><div class="s-seg dash-type-seg" id="widgetTypeSeg" style="width:100%"><button type="button" class="active" data-widget-type="pivot" style="flex:1">${icon("pivot")}Pivot</button><button type="button" data-widget-type="chart" style="flex:1">${icon("chart")}Chart</button><button type="button" data-widget-type="kpi" style="flex:1">${icon("chart")}KPI</button><button type="button" data-widget-type="text" style="flex:1">${icon("analysis")}Note</button></div></div>
      <div class="s-form-field" id="widgetTitleField"><label>Widget title <span class="optional">optional</span></label><input class="s-input" id="widgetTitle" placeholder="Leave blank to use the asset name"></div>
      <div id="widgetSpecific"></div>
      <div class="modal-note" id="widgetHint">Widgets stay linked: edits to the source pivot or chart update every dashboard that uses it.</div>
    `;
    let type = "pivot";
    function specific() {
      const el = $("widgetSpecific");
      if (type === "pivot" || type === "chart") {
        const options = type === "pivot" ? state.pivots : state.charts;
        el.innerHTML = '<div class="s-form-field"><label>' + (type === "pivot" ? "Pivot table" : "Pivot chart") + '</label><select class="s-select" id="widgetAsset">' + (options.length ? options.map((asset) => '<option value="' + asset.id + '">' + esc(asset.name || "Untitled") + "</option>").join("") : '<option value="">None available</option>') + "</select></div>" +
          (options.length ? "" : '<div class="modal-note warn">Create a ' + type + ' first, then add it here.</div>');
      } else if (type === "kpi") {
        el.innerHTML = '<div class="s-form-row"><div class="s-form-field"><label>Dataset</label><select class="s-select" id="widgetKpiQuery">' + state.queries.map((query) => '<option value="' + query.id + '">' + esc(query.name || "Untitled query") + "</option>").join("") + '</select></div><div class="s-form-field"><label>Measure field</label><select class="s-select" id="widgetKpiField"></select></div></div><div class="s-form-row"><div class="s-form-field"><label>Aggregation</label><select class="s-select" id="widgetKpiAgg"><option value="sum">Sum</option><option value="avg">Average</option><option value="count">Count</option><option value="min">Min</option><option value="max">Max</option><option value="countDistinct">Distinct</option></select></div><div class="s-form-field"><label>Label</label><input class="s-input" id="widgetKpiLabel" placeholder="Total revenue"></div></div>';
        setTimeout(() => populateKpiWidgetFields($("widgetKpiQuery") ? $("widgetKpiQuery").value : "", "", "widgetKpiField"), 0);
        const querySelect = $("widgetKpiQuery");
        if (querySelect) querySelect.addEventListener("change", () => populateKpiWidgetFields(querySelect.value, "", "widgetKpiField"));
      } else {
        el.innerHTML = '<div class="s-form-field"><label>Note content</label><textarea id="widgetText" placeholder="Add context, a takeaway or a decision prompt. Markdown is supported." style="min-height:100px"></textarea></div>';
      }
    }
    modal.body.querySelectorAll("[data-widget-type]").forEach((button) => button.addEventListener("click", () => {
      type = button.dataset.widgetType;
      modal.body.querySelectorAll("[data-widget-type]").forEach((item) => item.classList.toggle("active", item === button));
      specific();
    }));
    specific();
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Add widget", primary: true, icon: "plus", onClick: () => {
      const title = $("widgetTitle").value.trim();
      const widget = { id: uid("widget"), type: type, title: title };
      if (type === "pivot" || type === "chart") {
        const refId = $("widgetAsset").value;
        if (!refId) { toast("Create a " + type + " first", "error"); return; }
        widget.refId = refId;
        const asset = type === "pivot" ? pivotById(refId) : chartById(refId);
        widget.title = title || (asset ? asset.name : (type === "pivot" ? "Pivot" : "Chart"));
      } else if (type === "kpi") {
        const qid = $("widgetKpiQuery").value;
        const result = runtime.results.get(qid);
        if (!result) { toast("Run the selected query before using it as a KPI", "error"); return; }
        widget.queryId = qid;
        widget.kpi = { field: $("widgetKpiField").value, agg: $("widgetKpiAgg").value, label: $("widgetKpiLabel").value.trim() || title, format: "auto" };
        widget.title = title || widget.kpi.label || (aggLabel(widget.kpi.agg) + " " + widget.kpi.field);
      } else {
        widget.text = $("widgetText").value.trim();
        widget.title = title || "Note";
        if (!widget.text) { toast("Write a note first", "error"); return; }
      }
      const size = SL.defaultSize(type, cfg.cols);
      widget.layout = SL.findFreeSlot(dashTiles(dash), size.w, size.h, cfg.cols);
      dashMutate(dash, "Add widget", () => { dash.widgets.push(widget); });
      modal.close();
      runtime.activeDashboardId = dash.id;
      runtime.dashboardEditMode = true;
      runtime.dashSelectedId = widget.id;
      renderDashboardView();
      selectDashboardWidget(widget.id);
    } }]);
  }

  // ---------------------------------------------------------------------------
  // AI dashboard builder
  // ---------------------------------------------------------------------------
  async function ensureDashboardAssets() {
    let query = activeQuery() || latestQueryForSource(activeSource() ? activeSource().id : null);
    if (!query) return false;
    await ensureDataset(query.id, false).catch(() => null);
    if (!state.pivots.length) {
      const pivot = newPivot({ queryId: query.id, silent: true });
      const result = runtime.results.get(query.id);
      if (result) autoConfigurePivot(pivot, result);
      const table = computePivotData(pivot);
      if (table) runtime.pivotCache.set(pivot.id, { table: table, builtAt: Date.now(), queryId: pivot.queryId });
    }
    if (!state.charts.length) {
      const chart = newChart({ silent: true, usePivot: true });
      if (chart) {
        const pivot = activePivot();
        if (pivot) { chart.pivotId = pivot.id; chart.queryId = pivot.queryId; }
        else { chart.pivotId = ""; chart.queryId = query.id; chart.x = chart.x || ""; chart.value = chart.value || ""; }
      }
    }
    return true;
  }
  function buildDashboardAIWidgets(dash, result) {
    const cfg = dashCanvas(dash);
    const widgets = [];
    (result && result.widgets || []).forEach((item) => {
      if (!item || !["pivot", "chart", "kpi", "text"].includes(item.type)) return;
      if ((item.type === "pivot" || item.type === "chart") && !deepFind(item.type === "pivot" ? state.pivots : state.charts, item.refId)) return;
      const base = SL.defaultSize(item.type, cfg.cols);
      const ratio = cfg.cols / 12;
      const width12 = Number(item.w) || SL.defaultSize(item.type, 12).w;
      const width = clamp(Math.round(width12 * ratio), 1, cfg.cols);
      const height = clamp(Math.round(Number(item.h) || base.h), 1, SL.MAX_ROWS);
      const widget = { id: uid("widget"), type: item.type, title: item.title || "", refId: item.refId || "", layout: { x: 0, y: 0, w: width, h: height } };
      if (item.type === "kpi") {
        const query = activeQuery() || latestQueryForSource(activeSource() ? activeSource().id : null);
        const queryResult = query ? runtime.results.get(query.id) : null;
        widget.queryId = query ? query.id : "";
        widget.kpi = Object.assign({ format: "auto" }, item.kpi || {});
        if (!queryResult || !(queryResult.columns || []).includes(widget.kpi.field)) {
          const columns = queryResult ? queryResult.columns : [];
          const kinds = columnKindMap(queryResult);
          widget.kpi.field = columns.find((column) => kinds[column] === "num") || columns[0] || "";
        }
        widget.title = widget.title || widget.kpi.label || "KPI";
      }
      if (item.type === "text") widget.text = item.text || "";
      widgets.push(widget);
    });
    return widgets;
  }
  function applyDashboardAILayout(dash, result, data) {
    if (!result || !Array.isArray(result.widgets) || !result.widgets.length) return 0;
    const cfg = dashCanvas(dash);
    const before = dashSnapshot(dash);
    const widgets = buildDashboardAIWidgets(dash, result);
    if (!widgets.length) return 0;
    dash.widgets = widgets;
    dashApplyTiles(dash, SL.settle(SL.autoArrange(dashTiles(dash), cfg.cols), null, cfg));
    if (result.name) dash.name = result.name;
    if (result.description) dash.description = result.description;
    dash.updatedAt = new Date().toISOString();
    dashRecord(dash, before, "AI layout");
    markDirty();
    return widgets.length;
  }
  async function openDashboardAIModal(allowCreate) {
    const dash = ensureDashboard() || newDashboard({ silent: true });
    const hasAssets = state.pivots.length || state.charts.length;
    if (!hasAssets) {
      const ok = await ensureDashboardAssets();
      if (!ok) { toast("Run a SQL query first so Data Agent has data to arrange", "error"); return; }
    }
    const modal = openModal({ title: "AI dashboard builder", subtitle: "Describe the story. Data Agent arranges your saved pivots, charts and KPIs into a dashboard.", wide: true });
    modal.body.innerHTML = `
      <div class="s-form-field"><label>What is this dashboard for?</label><textarea id="dashAIPrompt" placeholder="e.g. Executive sales review focused on regional performance, product mix and risks" style="min-height:84px"></textarea></div>
      <div class="s-form-row"><div class="s-form-field"><label>Model</label><select class="s-select" id="dashAIModel"><option value="deepseek">DeepSeek Flash</option><option value="deepseek-v4-pro">DeepSeek V4 Pro</option></select></div><div class="s-form-field"><label>Assets available</label><input class="s-input" value="${state.pivots.length} pivots · ${state.charts.length} charts" data-i18n-value="${state.pivots.length} pivots · ${state.charts.length} charts" disabled></div></div>
      <div class="modal-note">Data Agent only references existing assets by id, so every widget remains linked and refreshable. The result is laid out with your current canvas settings.</div>
    `;
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Build dashboard", primary: true, icon: "sparkle", onClick: async (btn) => {
      const prompt = $("dashAIPrompt").value.trim();
      if (!prompt) { $("dashAIPrompt").focus(); return; }
      btn.classList.add("loading");
      btn.disabled = true;
      try {
        const context = buildAIBaseContext({ assets: listAssetsForAI(), dashboard: dash ? { name: dash.name, widgets: dash.widgets } : null });
        const data = await aiTask("dashboard", prompt, context, { model: $("dashAIModel").value, silent: true });
        const count = applyDashboardAILayout(dash, data.result, data);
        if (!count) {
          toast("Data Agent needs at least one pivot or chart to arrange. Create assets first.", "error", 5000);
          return;
        }
        runtime.activeDashboardId = dash.id;
        modal.close();
        activateTab("dashboard");
        runtime.dashboardEditMode = true;
        renderDashboardView();
        appendAIMessage("assistant", "Dashboard **" + dash.name + "** created with " + count + " widgets." + (dash.description ? "\n\n" + dash.description : ""), data);
        toast("Dashboard built by AI", "ok");
      } catch (err) { toast(err.message, "error", 5500); }
      finally { btn.classList.remove("loading"); btn.disabled = false; }
    } }]);
    setTimeout(() => $("dashAIPrompt").focus(), 30);
  }
  function applyDashboardFromAI(result, data) {
    const dash = ensureDashboard() || newDashboard({ silent: true });
    const count = applyDashboardAILayout(dash, result, data);
    if (!count) {
      appendAIMessage("assistant", "I need at least one saved pivot or chart to arrange into a dashboard. Create an asset first, then ask again.", data || null);
      return;
    }
    runtime.activeDashboardId = dash.id;
    activateTab("dashboard");
    runtime.dashboardEditMode = true;
    renderDashboardView();
    appendAIMessage("assistant", "Dashboard **" + dash.name + "** created with " + count + " widgets." + (dash.description ? "\n\n" + dash.description : ""), data || null);
  }
  // ---------------------------------------------------------------------------
  // Dashboard chrome: width preview, presentation, layout tools
  // ---------------------------------------------------------------------------
  function updateDashWidthButton() {
    const width = Number(runtime.dashPreviewWidth) || 0;
    const preset = DASH_WIDTHS.find((item) => item.width === width) || DASH_WIDTHS[0];
    const label = $("dashWidthLabel");
    if (label) label.textContent = preset.label;
    const button = $("dashWidthBtn");
    if (button) {
      button.classList.toggle("active", !!width);
      const title = width ? "Preview width " + width + " px" : "Preview width";
      button.title = window.StudioI18N ? window.StudioI18N.tr(title) : title;
      button.innerHTML = icon(preset.icon) + '<span id="dashWidthLabel">' + esc(preset.label) + "</span>";
    }
  }
  function setDashPreviewWidth(width) {
    runtime.dashPreviewWidth = Number(width) || 0;
    updateDashWidthButton();
    const wrap = $("dashCanvasWrap");
    if (wrap) wrap.scrollTop = 0;
    const dash = activeDashboard();
    if (dash) renderDashboardWidgets();
    const preset = DASH_WIDTHS.find((item) => item.width === runtime.dashPreviewWidth);
    setStudioStatus("Preview width", preset ? preset.label + (preset.width ? " px" : " · fluid") : "Auto");
  }
  function openDashWidthMenu(anchor) {
    openMenu(anchor, DASH_WIDTHS.map((preset) => ({
      label: preset.label + (preset.width ? " px" : " · fluid"),
      icon: preset.icon,
      onClick: () => setDashPreviewWidth(preset.width),
    })));
  }
  function setDashboardPresentation(on) {
    const shell = $("dataStudio");
    if (!shell) return;
    const next = !!on;
    if (next === !!runtime.dashboardPresent) return;
    runtime.dashboardPresent = next;
    shell.classList.toggle("studio-presenting", next);
    document.body.classList.toggle("studio-presenting", next);
    const exit = $("dashPresentExit");
    if (exit) exit.hidden = !next;
    if (next) {
      runtime.dashboardEditMode = false;
      runtime.dashSelectedId = null;
      runtime.dashPreviewWidth = 0;
      updateDashWidthButton();
      renderDashboardView();
      setStudioStatus("Presenting", "Press Esc to exit");
      const wrap = $("dashCanvasWrap");
      if (wrap) wrap.scrollTop = 0;
      const stage = document.querySelector(".dash-view") || wrap;
      if (document.documentElement.requestFullscreen && stage && !document.fullscreenElement) {
        try {
          const promise = stage.requestFullscreen();
          if (promise && promise.catch) promise.catch(() => {});
        } catch (err) { /* fullscreen can be blocked; the class still hides the chrome */ }
      }
    } else {
      if (document.fullscreenElement) {
        try {
          const promise = document.exitFullscreen();
          if (promise && promise.catch) promise.catch(() => {});
        } catch (err) {}
      }
      renderDashboardView();
      setStudioStatus("Dashboard ready", (activeDashboard() ? (activeDashboard().widgets || []).length : 0) + " widgets");
    }
  }
  function tidyDashboardLayout() {
    const dash = activeDashboard();
    if (!dash) return;
    const cfg = dashCanvas(dash);
    if (cfg.mode === "free") { toast("Freeform layouts keep their positions", "ok", 1800); return; }
    const before = dashSnapshot(dash);
    dashApplyTiles(dash, SL.compact(dashTiles(dash), cfg.cols));
    if (dashRecord(dash, before, "Tidy layout")) markDirty();
    renderDashboardWidgets();
    toast("Layout tidied", "ok", 1600);
  }
  function autoArrangeDashboard() {
    const dash = activeDashboard();
    if (!dash) return;
    const cfg = dashCanvas(dash);
    const before = dashSnapshot(dash);
    dashApplyTiles(dash, SL.settle(SL.autoArrange(dashTiles(dash), cfg.cols), null, cfg));
    if (dashRecord(dash, before, "Auto arrange")) markDirty();
    renderDashboardWidgets();
    toast("Cards arranged in reading order", "ok", 1800);
  }
  function fitDashboardWidth() {
    runtime.dashPreviewWidth = 0;
    updateDashWidthButton();
    const dash = activeDashboard();
    if (!dash) return;
    dashMutate(dash, "Fit to width", () => {
      dash.canvas = Object.assign({}, dash.canvas || {}, { fixedWidth: 0 });
    });
    renderDashboardView();
  }
  function renderDashboardSelectOnly() {
    const select = $("dashSelect");
    if (!select) return;
    const dash = activeDashboard();
    select.innerHTML = state.dashboards.length
      ? state.dashboards.map((item) => '<option value="' + item.id + '">' + esc(item.name || "Untitled dashboard") + "</option>").join("")
      : '<option value="">No dashboards</option>';
    if (dash) select.value = dash.id;
  }

  // ---------------------------------------------------------------------------
  // Export
  // ---------------------------------------------------------------------------
  async function ensureDashboardExportData(dash) {
    const queryIds = new Set();
    (dash.widgets || []).forEach((widget) => {
      if (widget.type === "pivot") { const pivot = pivotById(widget.refId); if (pivot) queryIds.add(pivot.queryId); }
      if (widget.type === "kpi" && widget.queryId) queryIds.add(widget.queryId);
      if (widget.type === "chart") {
        const chart = chartById(widget.refId);
        if (chart) {
          if (chart.pivotId) { const pivot = pivotById(chart.pivotId); if (pivot) queryIds.add(pivot.queryId); }
          else if (chart.queryId) queryIds.add(chart.queryId);
        }
      }
    });
    for (const qid of queryIds) await ensureDataset(qid, false).catch(() => null);
    (dash.widgets || []).forEach((widget) => {
      if (widget.type !== "pivot") return;
      const pivot = pivotById(widget.refId);
      if (!pivot) return;
      if (!pivot.rows.length && !pivot.values.length) {
        const result = runtime.results.get(pivot.queryId);
        if (result) autoConfigurePivot(pivot, result);
      }
      const table = computePivotData(pivot);
      if (table) runtime.pivotCache.set(pivot.id, { table: table, builtAt: Date.now(), queryId: pivot.queryId });
    });
  }
  function dashboardChartSnapshot(chart, style, width, height) {
    const data = chartDataForView(chart);
    if (!data.categories.length || !data.series.length) return '<div class="chart-empty">No chartable data</div>';
    const temp = document.createElement("div");
    temp.style.cssText = "position:fixed;left:-99999px;top:0;width:" + Math.max(120, width) + "px;height:" + Math.max(120, height) + "px;";
    document.body.appendChild(temp);
    try {
      drawChart(temp, data, Object.assign({}, chart, {
        type: style.chartType || chart.type,
        compact: true,
        lightTheme: true,
        title: "",
        showLegend: style.showLegend == null ? data.series.length > 1 : style.showLegend,
        showLabels: style.showLabels == null ? !!chart.showLabels : style.showLabels,
        stacked: style.stacked == null ? !!chart.stacked : style.stacked,
        palette: style.palette || chart.palette,
      }), { height: Math.max(120, height) });
      return chartSnapshotHTML(temp);
    } finally {
      temp.remove();
    }
  }
  function dashboardExportBody(widget, style, pixelWidth, pixelHeight, headerShown) {
    if (widget.type === "pivot") {
      const pivot = pivotById(widget.refId);
      if (!pivot) return '<div class="chart-empty">Pivot not found</div>';
      const table = (runtime.pivotCache.get(pivot.id) || {}).table || computePivotData(pivot);
      if (!table) return '<div class="chart-empty">No pivot data</div>';
      return pivotWidgetHTML(pivot, table, { rows: style.pivotRows || 12 });
    }
    if (widget.type === "chart") {
      const chart = chartById(widget.refId);
      if (!chart) return '<div class="chart-empty">Chart not found</div>';
      return '<div class="widget-chart">' + dashboardChartSnapshot(chart, style, pixelWidth, pixelHeight) + "</div>";
    }
    if (widget.type === "kpi") {
      const result = runtime.results.get(widget.queryId);
      return result ? kpiWidgetHTML(widget, result, { headerShown: headerShown !== false }) : '<div class="chart-empty">No KPI data</div>';
    }
    return '<div class="dash-text s-md">' + markdownToHtml(widget.text || "") + "</div>";
  }
  function dashboardExportCSS(cfg, height) {
    const accentHex = ({ emerald: "#0f9f80", blue: "#2f7cf6", violet: "#7c6cf6", amber: "#d99a12", rose: "#d94f8a", cyan: "#0e8fa8", slate: "#64748b" })[cfg.accent] || "#0f9f80";
    const background = {
      grid: "background-color:#fbfcfd;background-image:linear-gradient(#eef1f4 1px,transparent 1px),linear-gradient(90deg,#eef1f4 1px,transparent 1px);background-size:24px 24px;",
      dots: "background-color:#fbfcfd;background-image:radial-gradient(#dfe4ea 1px,transparent 1px);background-size:18px 18px;",
      plain: "background:#fbfcfd;",
      glow: "background:radial-gradient(600px 320px at 15% 0%,color-mix(in srgb," + accentHex + " 11%,transparent),transparent 70%),#fbfcfd;",
    }[cfg.background] || "background:#fbfcfd;";
    return "*{box-sizing:border-box}" +
      "body{margin:0;background:#f4f5f6;color:#17212b;font-family:Inter,'Segoe UI',system-ui,-apple-system,sans-serif;padding:34px 38px 26px}" +
      ".page{max-width:" + (cfg.fixedWidth || 1200) + "px;margin:0 auto}" +
      ".dash-hero h1{font-size:26px;margin:0 0 4px;letter-spacing:-.5px}" +
      ".dash-hero .sub{color:#5f6b79;font-size:12.5px;margin:0 0 5px;line-height:1.5;max-width:760px}" +
      ".dash-hero .meta{color:#98a2ad;font-size:10px;margin:0 0 18px;text-transform:uppercase;letter-spacing:.5px}" +
      ".dash-canvas{position:relative;height:" + height + "px;border:1px solid #e7ebef;border-radius:14px;" + background + "overflow:hidden}" +
      ".dash-widget{position:absolute;display:flex;flex-direction:column;min-width:0;min-height:0;background:#fff;border:1px solid #e5e9ee;border-radius:var(--dash-widget-radius,10px);overflow:hidden;box-shadow:0 2px 10px rgba(15,23,42,.06)}" +
      ".dash-widget[data-shadow='off']{box-shadow:none}" +
      ".dash-widget[data-fill='tint']{background:color-mix(in srgb,var(--dw-accent,#0f9f80) 6%,#fff);border-color:color-mix(in srgb,var(--dw-accent,#0f9f80) 22%,#e5e9ee)}" +
      ".dash-widget[data-fill='outline']{background:#fff;border-color:color-mix(in srgb,var(--dw-accent,#0f9f80) 45%,#e5e9ee)}" +
      ".dash-widget[data-fill='solid']{background:color-mix(in srgb,var(--dw-accent,#0f9f80) 12%,#fff);border-color:color-mix(in srgb,var(--dw-accent,#0f9f80) 30%,#e5e9ee)}" +
      ".dash-widget[data-accent='blue']{--dw-accent:#2f7cf6}.dash-widget[data-accent='violet']{--dw-accent:#7c6cf6}.dash-widget[data-accent='amber']{--dw-accent:#e4a11b}.dash-widget[data-accent='rose']{--dw-accent:#d94f8a}.dash-widget[data-accent='cyan']{--dw-accent:#0e8fa8}.dash-widget[data-accent='slate']{--dw-accent:#64748b}" +
      ".dash-widget[data-accent]::before{content:'';position:absolute;left:0;right:0;top:0;height:2px;background:var(--dw-accent);opacity:.85}" +
      ".dash-widget-head{flex:none;display:flex;align-items:center;gap:7px;height:36px;padding:0 11px;border-bottom:1px solid #eef1f4;background:#fbfcfd}" +
      ".dash-widget-heading{min-width:0;display:flex;flex-direction:column}" +
      ".dash-widget-title{font-size:11.5px;font-weight:650;color:#243141;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
      ".dash-widget-sub{font-size:9.5px;color:#8a94a0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}" +
      ".dash-widget-body{flex:1;min-height:0;position:relative;overflow:hidden}" +
      ".dash-widget-body.dash-kpi-body{padding:0}.dash-widget-body.dash-chart-body{padding:var(--dash-widget-pad,7px 9px 5px)}" +
      ".dash-widget-body.dash-pivot-body{padding:var(--dash-widget-pad,0);overflow:auto}.dash-widget-body.dash-text-body{padding:0;overflow:auto}" +
      ".dash-kpi{height:100%;display:flex;flex-direction:column;justify-content:center;padding:var(--dash-widget-pad,10px 16px);gap:2px}" +
      "[data-align='center'] .dash-kpi{align-items:center;text-align:center}[data-align='right'] .dash-kpi{align-items:flex-end;text-align:right}" +
      ".dash-kpi-label{font-size:9.5px;text-transform:uppercase;letter-spacing:.7px;color:#6f7a87;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:100%}" +
      ".dash-kpi-value{margin-top:4px;font-size:var(--dash-kpi-size,34px);line-height:1.05;font-weight:700;letter-spacing:-.8px;color:#101b26;font-variant-numeric:tabular-nums}" +
      ".dash-kpi-meta{margin-top:5px;display:flex;align-items:center;gap:7px;flex-wrap:wrap;font-size:10px;color:#6f7a87}" +
      ".dash-kpi-delta{display:inline-flex;align-items:center;gap:2px;font-weight:650;color:#0f8a70}.dash-kpi-delta.down{color:#c2413c}.dash-kpi-delta.flat{color:#6f7a87}" +
      ".dash-kpi-vs{color:#8a94a0}" +
      ".dash-kpi-spark{width:100%;height:34px;margin-top:6px;color:#0f9f80}" +
      ".dash-kpi-spark-line{fill:none;stroke:currentColor;stroke-width:1.6;stroke-linejoin:round;stroke-linecap:round}" +
      ".dash-kpi-spark-area{fill:color-mix(in srgb,currentColor 14%,transparent);stroke:none}" +
      ".dash-text{padding:var(--dash-widget-pad,11px 14px);font-size:var(--dash-text-size,11.5px);line-height:1.65;color:#34404d;text-align:left}" +
      "[data-align='center'] .dash-text{text-align:center}[data-align='right'] .dash-text{text-align:right}" +
      ".s-md h1,.s-md h2,.s-md h3,.s-md h4{margin:12px 0 5px;color:#101b26;line-height:1.3}.s-md h1{font-size:18px}.s-md h2{font-size:15px}.s-md h3{font-size:13px}" +
      ".s-md p{margin:0 0 8px}.s-md ul,.s-md ol{margin:4px 0 9px 18px}.s-md strong{color:#101b26}" +
      ".s-md code{background:#f1f4f6;border-radius:3px;padding:1px 4px;font-size:10.5px}" +
      ".s-md table{border-collapse:collapse;width:100%;font-size:11px;margin:7px 0}.s-md th,.s-md td{border:1px solid #e5e9ee;padding:4px 7px;text-align:left}" +
      ".dash-pivot-wrap{height:100%;overflow:hidden}" +
      ".s-grid{border-collapse:collapse;width:100%;font-size:9.5px;table-layout:fixed}.s-grid th,.s-grid td{padding:4px 6px;border-bottom:1px solid #eef1f4;text-align:left;white-space:normal;word-break:break-word;overflow:hidden}" +
      ".s-grid th{background:#f8fafb;color:#5f6b79;font-weight:600}.s-grid td.num{text-align:right;font-variant-numeric:tabular-nums}" +
      ".dash-pivot-more{padding:6px 9px;color:#98a2ad;font-size:9px}" +
      ".widget-chart{width:100%;height:100%}.widget-chart svg{width:100%;height:100%;display:block}" +
      ".chart-svg{font-family:inherit}" +
      ".chart-empty,.chart-state{display:flex;height:100%;flex-direction:column;gap:3px;align-items:center;justify-content:center;color:#98a2ad;font-size:11px;padding:14px;text-align:center}" +
      ".chart-state-glyph{display:none}.chart-state strong{font-weight:600;color:#5f6b79}" +
      ".dash-foot{margin-top:12px;color:#98a2ad;font-size:9.5px;text-align:right}" +
      "@page{size:A4 landscape;margin:9mm}" +
      "@media print{body{background:#fff;padding:0}.dash-canvas{border:none}.dash-widget{break-inside:avoid;box-shadow:none}.dash-pivot-wrap{overflow:hidden}.dash-foot{display:none}}";
  }
  async function buildDashboardSnapshotHTML(dash) {
    if (!dash) return "";
    await ensureDashboardExportData(dash);
    ensureDashboardLayouts(dash);
    const cfg = dashCanvas(dash);
    const tiles = dashTiles(dash);
    const height = SL.canvasHeight(tiles, cfg);
    const exportWidth = cfg.fixedWidth || 1200;
    const widgetsHTML = (dash.widgets || []).map((widget) => {
      const tile = tiles.find((item) => item.id === widget.id);
      if (!tile) return "";
      const style = widgetStyle(widget);
      const pixel = SL.toPixels(tile, cfg, exportWidth);
      const hideHeader = style.hideHeader || !cfg.showHeaders;
      const headHeight = hideHeader ? 0 : 36;
      const body = dashboardExportBody(widget, style, Math.max(120, pixel.width - 18), Math.max(120, pixel.height - headHeight - 12), !hideHeader);
      const attrs = [
        'class="dash-widget"',
        'data-widget-type="' + esc(widget.type) + '"',
        'style="' + SL.placementStyle(tile, cfg) + widgetStyleInline(widget, cfg) + '"',
      ];
      if (style.accent) attrs.push('data-accent="' + esc(style.accent) + '"');
      if (style.fill) attrs.push('data-fill="' + esc(style.fill) + '"');
      if (style.align) attrs.push('data-align="' + esc(style.align) + '"');
      if (!style.shadow || !cfg.shadow) attrs.push('data-shadow="off"');
      const title = widget.title || widgetTitle(widget);
      const head = hideHeader ? "" : '<div class="dash-widget-head"><span class="dash-widget-heading"><span class="dash-widget-title">' + esc(title) + "</span>" +
        (style.subtitle ? '<span class="dash-widget-sub">' + esc(style.subtitle) + "</span>" : "") + "</span></div>";
      return "<article " + attrs.join(" ") + ">" + head + '<div class="dash-widget-body' + widgetBodyClass(widget) + '">' + body + "</div></article>";
    }).join("");
    const title = dash.name || "Dashboard";
    const accentHex = ({ emerald: "#0f9f80", blue: "#2f7cf6", violet: "#7c6cf6", amber: "#d99a12", rose: "#d94f8a", cyan: "#0e8fa8", slate: "#64748b" })[cfg.accent] || "#0f9f80";
    const canvasStyle = "height:" + height + "px;--dw-accent:" + accentHex + ";--dash-widget-radius:" + cfg.radius + "px;";
    return '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>' + esc(title) + "</title><style>" +
      dashboardExportCSS(cfg, height) + '</style></head><body><div class="page"><div class="dash-hero"><h1>' + esc(title) + "</h1>" +
      (dash.description ? '<p class="sub">' + esc(dash.description) + "</p>" : "") +
      '<div class="meta">Kung Fu Whale · Data Studio · exported ' + esc(new Date().toLocaleString()) + "</div></div>" +
      '<div class="dash-canvas" style="' + canvasStyle + '">' + widgetsHTML + "</div>" +
      '<div class="dash-foot">' + (dash.widgets || []).length + " widgets · " + cfg.cols + "-column " + (cfg.mode === "free" ? "freeform" : "grid") + " canvas · " + cfg.rowHeight + " px rows</div>" +
      "</div></body></html>";
  }
  function exportDashboard() {
    const dash = activeDashboard();
    if (!dash) { toast("Create a dashboard first", "error"); return; }
    const safeName = (dash.name || "dashboard").replace(/[^\w.-]+/g, "_");
    openMenu($("dashExportBtn"), [
      { label: "Export HTML", icon: "file", onClick: async () => {
        try {
          const html = await buildDashboardSnapshotHTML(dash);
          const saved = await postJSON("/api/studio/export", { folder: runtime.folder, filename: safeName + ".html", content: html });
          toast("Dashboard exported", "ok");
          window.open("/api/file/raw?path=" + encodeURIComponent(saved.path) + "&download=1", "_blank");
        } catch (err) { toast(err.message, "error"); }
      } },
      { label: "Print / PDF", icon: "file", onClick: async () => {
        try {
          const html = await buildDashboardSnapshotHTML(dash);
          const win = window.open("", "_blank");
          if (!win) { toast("Allow pop-ups to print the dashboard", "error"); return; }
          win.document.write(html);
          win.document.close();
          setTimeout(() => { try { win.focus(); win.print(); } catch (err) {} }, 600);
        } catch (err) { toast(err.message, "error"); }
      } },
      { label: "Export JSON", icon: "code", onClick: () => downloadBlob(safeName + ".json", JSON.stringify(dash, null, 2), "application/json") },
      { label: "Copy layout JSON", icon: "copy", onClick: () => copyText(JSON.stringify({ canvas: dash.canvas, widgets: (dash.widgets || []).map((widget) => ({ id: widget.id, type: widget.type, layout: widget.layout, style: widget.style })) }, null, 2)) },
    ]);
  }

  // ---------------------------------------------------------------------------
  // Dashboard events
  // ---------------------------------------------------------------------------
  function ensureDashResizeObserver() {
    if (runtime.dashResizeObserver || typeof ResizeObserver === "undefined") return;
    const wrap = $("dashCanvasWrap");
    if (!wrap) return;
    runtime.dashResizeObserver = new ResizeObserver(debounce(() => {
      if (runtime.activeTab !== "dashboard" || runtime.dashboardPresent) return;
      const dash = activeDashboard();
      if (dash) applyCanvasChrome(dash, dashCanvas(dash));
    }, 120));
    runtime.dashResizeObserver.observe(wrap);
  }
  function bindDashboardKeys() {
    document.addEventListener("keydown", (event) => {
      if (runtime.activeTab !== "dashboard" || !isStudioOpen()) return;
      if (event.key === "Escape" && runtime.dashboardPresent) {
        event.preventDefault();
        event.stopImmediatePropagation();
        setDashboardPresentation(false);
        return;
      }
      if (runtime.modals.length || isTypingTarget(event.target)) return;
      const dash = activeDashboard();
      if (!dash) return;
      const meta = event.metaKey || event.ctrlKey;
      const key = String(event.key || "").toLowerCase();
      if (meta && key === "z") {
        event.preventDefault();
        event.stopImmediatePropagation();
        if (event.shiftKey) dashRedo();
        else dashUndo();
        return;
      }
      if (meta && key === "y") {
        event.preventDefault();
        event.stopImmediatePropagation();
        dashRedo();
        return;
      }
      if (meta && key === "d" && runtime.dashSelectedId) {
        event.preventDefault();
        event.stopImmediatePropagation();
        duplicateDashboardWidget(runtime.dashSelectedId);
        return;
      }
      if (event.key === "Escape") {
        if (runtime.dashSelectedId) {
          event.preventDefault();
          event.stopImmediatePropagation();
          selectDashboardWidget(null);
          return;
        }
        if (runtime.dashboardEditMode) {
          event.preventDefault();
          event.stopImmediatePropagation();
          runtime.dashboardEditMode = false;
          renderDashboardView();
          return;
        }
        if (runtime.dashPreviewWidth) {
          event.preventDefault();
          event.stopImmediatePropagation();
          setDashPreviewWidth(0);
          return;
        }
        return;
      }
      if (!runtime.dashSelectedId) return;
      const widget = (dash.widgets || []).find((item) => item.id === runtime.dashSelectedId);
      if (!widget) return;
      const directions = { arrowleft: [-1, 0], arrowright: [1, 0], arrowup: [0, -1], arrowdown: [0, 1] };
      const direction = directions[key];
      if (direction) {
        event.preventDefault();
        event.stopImmediatePropagation();
        nudgeSelectedWidget(direction[0], direction[1], event.shiftKey);
        return;
      }
      if (event.key === "Delete" || event.key === "Backspace") {
        event.preventDefault();
        event.stopImmediatePropagation();
        removeDashboardWidget(widget.id);
        return;
      }
      if (event.key === "Enter") {
        event.preventDefault();
        event.stopImmediatePropagation();
        openWidgetSettings(widget.id);
        return;
      }
      if (event.key === "]") {
        event.preventDefault();
        event.stopImmediatePropagation();
        reorderDashboardWidget(widget.id, true);
        return;
      }
      if (event.key === "[") {
        event.preventDefault();
        event.stopImmediatePropagation();
        reorderDashboardWidget(widget.id, false);
      }
    }, true);
  }
  function bindDashboardEvents() {
    $("dashNewBtn").addEventListener("click", () => { newDashboard(); markDirty(); });
    $("dashSaveBtn").addEventListener("click", () => {
      const dash = activeDashboard();
      if (dash && $("dashName")) dash.name = $("dashName").value.trim() || dash.name;
      saveWithToast("Dashboard");
    });
    $("dashName").addEventListener("input", (event) => {
      const dash = activeDashboard();
      if (!dash) return;
      dash.name = event.target.value;
      markDirtyQuiet();
      renderDashboardSelectOnly();
    });
    $("dashSelect").addEventListener("change", (event) => {
      runtime.activeDashboardId = event.target.value || null;
      runtime.dashboardEditMode = false;
      runtime.dashSelectedId = null;
      runtime.dashHistory = { dashId: runtime.activeDashboardId || "", stack: [], index: -1 };
      renderDashboardView();
      markDirtyQuiet();
    });
    $("dashAddWidgetBtn").addEventListener("click", openAddWidgetModal);
    $("dashAIWidgetBtn").addEventListener("click", () => openDashboardAIModal(false));
    $("dashExportBtn").addEventListener("click", exportDashboard);
    $("dashEditBtn").addEventListener("click", () => {
      if (!activeDashboard()) return;
      runtime.dashboardEditMode = !runtime.dashboardEditMode;
      if (!runtime.dashboardEditMode) runtime.dashSelectedId = null;
      renderDashboardView();
    });
    $("dashDoneEdit").addEventListener("click", () => {
      runtime.dashboardEditMode = false;
      runtime.dashSelectedId = null;
      renderDashboardView();
      markDirty();
    });
    $("dashUndoBtn").addEventListener("click", dashUndo);
    $("dashRedoBtn").addEventListener("click", dashRedo);
    $("dashSettingsBtn").addEventListener("click", openDashboardSettings);
    $("dashPresentBtn").addEventListener("click", () => setDashboardPresentation(!runtime.dashboardPresent));
    $("dashWidthBtn").addEventListener("click", (event) => openDashWidthMenu(event.currentTarget));
    $("dashTidyBtn").addEventListener("click", tidyDashboardLayout);
    $("dashArrangeBtn").addEventListener("click", autoArrangeDashboard);
    $("dashFitBtn").addEventListener("click", fitDashboardWidth);
    $("dashPresentExit").addEventListener("click", () => setDashboardPresentation(false));
    bindDashboardKeys();
    ensureDashResizeObserver();
    document.addEventListener("kf:langchange", () => {
      updateDashWidthButton();
      const dash = activeDashboard();
      if (dash) applyCanvasChrome(dash, dashCanvas(dash));
    });
    document.addEventListener("fullscreenchange", () => {
      if (!document.fullscreenElement && runtime.dashboardPresent) {
        runtime.dashboardPresent = false;
        const shell = $("dataStudio");
        if (shell) shell.classList.remove("studio-presenting");
        document.body.classList.remove("studio-presenting");
        const exit = $("dashPresentExit");
        if (exit) exit.hidden = true;
        renderDashboardView();
      }
    });
  }

  // ---------------------------------------------------------------------------
  // Analysis
  // ---------------------------------------------------------------------------
  function allTemplates() {
    return [...BUILTIN_TEMPLATES, ...state.analysesTemplates];
  }
  function templateById(id) {
    return allTemplates().find((t) => t.id === id) || null;
  }
  function analysisSectionsFromTemplate(template) {
    return (template && template.sections || []).map((s) => ({
      id: uid("sec"),
      title: s.title || "Untitled section",
      prompt: s.prompt || "",
      content: "",
      status: "idle",
      updatedAt: null,
    }));
  }
  function fallbackAnalysisSections(goal) {
    return [
      { id: uid("sec"), title: "Executive summary", prompt: "Summarize the answer to: " + goal, content: "", status: "idle" },
      { id: uid("sec"), title: "What the data shows", prompt: "Present the strongest evidence, totals and comparisons relevant to: " + goal, content: "", status: "idle" },
      { id: uid("sec"), title: "Risks and limitations", prompt: "Identify risks, outliers, missing evidence and limitations in the analysis of: " + goal, content: "", status: "idle" },
      { id: uid("sec"), title: "Recommendations", prompt: "Recommend prioritized actions grounded in the data for: " + goal, content: "", status: "idle" },
    ];
  }
  function openNewAnalysisModal(preselectTemplateId) {
    const templateOptions = allTemplates();
    const defaultTpl = preselectTemplateId || (templateOptions[0] ? templateOptions[0].id : "");
    const defaultQuery = activeQuery() || latestQueryForSource(activeSource() ? activeSource().id : null);
    const modal = openModal({ title: "Create analysis", subtitle: "Start with a goal, a dataset and an outline. Data Agent can plan and draft every section.", wide: true });
    modal.body.innerHTML = `
      <div class="s-form-field"><label>Analysis goal</label><textarea id="analysisGoalInput" placeholder="e.g. Explain Q1 revenue performance, identify the strongest regions and recommend where to focus next quarter." style="min-height:86px"></textarea></div>
      <div class="s-form-row"><div class="s-form-field"><label>Dataset</label><select class="s-select" id="analysisDatasetSelect">${state.queries.length ? state.queries.map((q) => '<option value="' + q.id + '"' + (defaultQuery && q.id === defaultQuery.id ? " selected" : "") + ">" + esc(q.name || "Untitled query") + "</option>").join("") : '<option value="">No query datasets</option>'}</select></div><div class="s-form-field"><label>Template</label><select class="s-select" id="analysisTemplateSelect">${templateOptions.map((t) => '<option value="' + t.id + '"' + (t.id === defaultTpl ? " selected" : "") + ">" + esc(t.name) + (t.builtin ? "" : " · saved") + "</option>").join("")}</select></div></div>
      <div class="s-form-field"><label>Model</label><select class="s-select" id="analysisModelSelect"><option value="deepseek">DeepSeek Flash</option><option value="deepseek-v4-pro">DeepSeek V4 Pro</option></select></div>
      <div class="s-form-field"><label>Attach exhibits <span class="optional">optional</span></label><div class="asset-picker" id="analysisAttachPicker">${attachmentPickerMarkup([])}</div></div>
      <div class="modal-note">Create &amp; plan uses Data Agent to tailor the outline to your goal. Generation is a separate step, so you can review the outline first.</div>
    `;
    setModalFoot(modal, [
      { label: "Cancel", onClick: () => modal.close() },
      { label: "Create analysis", onClick: (btn) => createAnalysisFromModal(modal, false) },
      { label: "Create & plan", primary: true, icon: "sparkle", onClick: (btn) => createAnalysisFromModal(modal, true) },
    ]);
    setTimeout(() => $("analysisGoalInput").focus(), 30);
  }
  function attachmentPickerMarkup(selected) {
    const sel = new Set(selected || []);
    const groups = [
      { type: "pivot", label: "Pivot tables", items: state.pivots },
      { type: "chart", label: "Pivot charts", items: state.charts },
      { type: "dashboard", label: "Dashboards", items: state.dashboards },
    ];
    const html = groups.map((g) => g.items.length ? g.items.map((a) => {
      const key = g.type + ":" + a.id;
      return '<label class="asset-option"><input type="checkbox" value="' + key + '"' + (sel.has(key) ? " checked" : "") + '><span><b style="font-size:10.5px;color:var(--text-1)">' + esc(a.name || "Untitled") + '</b><span class="sub">' + esc(g.label.slice(0, -1)) + "</span></span></label>";
    }).join("") : "").join("");
    return html || '<div class="s-muted" style="font-size:10px">Build a pivot or chart to attach exhibits.</div>';
  }
  function selectedAttachmentsFromPicker() {
    return $$("#analysisAttachPicker input[type=checkbox]:checked").map((cb) => {
      const [type, id] = cb.value.split(":");
      return { type, id };
    });
  }
  async function createAnalysisFromModal(modal, useAI) {
    const goal = $("analysisGoalInput").value.trim();
    if (!goal) { $("analysisGoalInput").focus(); toast("Describe the analysis goal first", "error"); return; }
    const queryId = $("analysisDatasetSelect").value;
    if (!queryId) { toast("Create and run a SQL query to provide the dataset", "error"); return; }
    const template = templateById($("analysisTemplateSelect").value);
    const attachments = selectedAttachmentsFromPicker();
    const model = $("analysisModelSelect").value;
    const analysis = {
      id: uid("analysis"),
      name: "Analysis " + (state.analyses.length + 1),
      goal,
      subtitle: template ? template.description : "",
      queryId,
      sourceId: (queryById(queryId) || {}).sourceId || (activeSource() ? activeSource().id : ""),
      templateId: template ? template.id : "",
      model,
      sections: analysisSectionsFromTemplate(template || { sections: fallbackAnalysisSections(goal) }),
      attachments,
      createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(),
    };
    if (!analysis.sections.length) analysis.sections = fallbackAnalysisSections(goal);
    modal.close();
    state.analyses.push(analysis);
    runtime.activeAnalysisId = analysis.id;
    activateTab("analysis");
    renderAnalysisView();
    markDirty();
    if (useAI) {
      setAnalysisProgress("Planning the analysis…", 0.25);
      try {
        await ensureDataset(queryId, false).catch(() => null);
        const context = buildAnalysisContext(analysis, null);
        const data = await aiTask("analysis_plan", "Plan a " + (template ? template.name : "business") + " analysis for this goal: " + goal, context, { model, silent: true });
        if (data.result.sections && data.result.sections.length) {
          analysis.sections = data.result.sections.map((s) => ({ id: uid("sec"), title: s.title, prompt: s.prompt, content: "", status: "idle", updatedAt: null }));
        }
        analysis.name = data.result.title || analysis.name;
        analysis.subtitle = data.result.subtitle || analysis.subtitle;
        analysis.updatedAt = new Date().toISOString();
        renderAnalysisView();
        markDirty();
        appendAIMessage("assistant", "I planned **" + analysis.name + "** with " + analysis.sections.length + " sections. Review the outline, then use **Generate all** when you're ready.", data);
        toast("Analysis outline ready", "ok");
      } catch (err) {
        toast("Using the template outline — AI planning failed: " + err.message, "error", 5500);
      } finally {
        setAnalysisProgress("", null);
      }
    } else {
      toast("Analysis created", "ok");
    }
  }
  function ensureAnalysisForView() {
    if (runtime.activeAnalysisId && analysisById(runtime.activeAnalysisId)) return activeAnalysis();
    if (state.analyses.length) { runtime.activeAnalysisId = state.analyses[0].id; return activeAnalysis(); }
    return null;
  }
  function renderAnalysisView() {
    if (!runtime.loaded) return;
    const analysis = ensureAnalysisForView();
    const select = $("analysisSelect");
    if (select) {
      select.innerHTML = state.analyses.length ? state.analyses.map((a) => '<option value="' + a.id + '">' + esc(a.name || "Untitled analysis") + "</option>").join("") : '<option value="">No analyses</option>';
      if (analysis) select.value = analysis.id;
    }
    $("analysisEmpty").classList.toggle("s-hidden", !!analysis);
    $("analysisDoc").classList.toggle("s-hidden", !analysis);
    if (!analysis) {
      $("analysisOutline").innerHTML = '<div class="s-muted" style="padding:10px;font-size:10px;line-height:1.6">Create an analysis to build its outline.</div>';
      return;
    }
    renderAnalysisDoc(analysis);
    renderAnalysisOutline(analysis);
    if (!analysis.sections.some((s) => s.status === "running")) {
      setStudioStatus("Analysis ready", analysis.sections.length + " " + pluralWord(analysis.sections.length, "section"));
    }
    if (runtime.analysisPreview) drawAnalysisCharts();
  }
  function renderAnalysisDoc(analysis) {
    const doc = $("analysisDoc");
    if (!doc) return;
    const query = queryById(analysis.queryId);
    const source = query ? deepFind(state.sources, query.sourceId) : null;
    const preview = !!runtime.analysisPreview;
    const updated = analysis.updatedAt ? relTime(analysis.updatedAt) : "not yet generated";
    doc.innerHTML = `
      <div class="analysis-doc-head">
        <div class="analysis-kicker">${icon("analysis")} AI-assisted analysis${analysis.templateId ? " · " + esc((templateById(analysis.templateId) || {}).name || "template") : ""}</div>
        ${preview ? '<h1 data-no-i18n style="font-size:27px;line-height:1.22;margin:7px 0 4px;letter-spacing:-.6px">' + esc(analysis.name || "Untitled analysis") + "</h1>" : '<input class="analysis-title" id="analysisTitleInput" value="' + esc(analysis.name || "") + '" aria-label="Analysis title">'}
        <div class="analysis-subtitle" data-no-i18n>${esc(analysis.subtitle || analysis.goal || "")}</div>
        <div class="analysis-meta"><span class="s-chip">${icon("database")}${esc(query ? query.name : "No dataset")}</span><span class="s-chip">${icon("file")}${esc(analysis.sections.length)} ${pluralWord(analysis.sections.length, "section")}</span><span class="s-chip">${icon("clock")}${esc(updated)}</span>${source ? '<span class="s-chip">' + esc(source.name) + "</span>" : ""}</div>
      </div>
      <div id="analysisSections">${analysis.sections.map((section, i) => analysisSectionHTML(analysis, section, i, preview)).join("")}</div>
      ${analysis.attachments && analysis.attachments.length ? '<div class="analysis-exhibits" id="analysisExhibits"><h3>Supporting exhibits</h3><div class="exhibit-grid">' + analysis.attachments.map((att) => exhibitHTML(att)).join("") + '</div></div>' : ""}
      <div class="s-form-hint" style="margin-top:24px;text-align:right">Generated with Data Agent · review before sharing</div>
    `;
    const titleInput = $("analysisTitleInput");
    if (titleInput) titleInput.addEventListener("input", () => { analysis.name = titleInput.value; analysis.updatedAt = new Date().toISOString(); markDirtyQuiet(); renderAnalysisOutline(analysis); });
    doc.querySelectorAll("[data-sec-action]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const idx = Number(btn.dataset.idx);
        const action = btn.dataset.secAction;
        const section = analysis.sections[idx];
        if (!section) return;
        if (action === "generate" || action === "regenerate") generateAnalysisSection(analysis, section, { showToast: true });
        if (action === "edit") openSectionEditor(analysis, idx);
        if (action === "redraft") openRedraftModal(analysis, idx);
        if (action === "copy") copyText(section.content || section.prompt || "");
        if (action === "delete") deleteAnalysisSection(analysis, idx);
      });
    });
    if (!preview) drawAnalysisCharts();
    bindAnalysisExhibitCharts();
  }
  function renderAnalysisOutline(analysis) {
    const outline = $("analysisOutline");
    if (!outline) return;
    outline.innerHTML = (analysis.sections || []).map((section, i) => {
      const done = section.status === "done" || section.content;
      return '<div class="analysis-outline-item' + (done ? " done" : "") + '" data-outline-index="' + i + '"><span class="num">' + (done ? "✓" : String(i + 1)) + '</span><span class="grow"><span class="title">' + esc(section.title) + '</span><span class="state">' + (section.status === "running" ? "Generating…" : done ? "Drafted" : "Not started") + "</span></span></div>";
    }).join("");
    outline.querySelectorAll("[data-outline-index]").forEach((el) => {
      el.addEventListener("click", () => {
        const sectionEl = $("analysisSections") ? $("analysisSections").children[Number(el.dataset.outlineIndex)] : null;
        if (sectionEl) sectionEl.scrollIntoView({ behavior: "smooth", block: "start" });
      });
    });
  }
  function analysisSectionHTML(analysis, section, index, preview) {
    const running = section.status === "running";
    const content = section.content ? '<div class="s-md">' + markdownToHtml(section.content) + "</div>" : (preview ? '<div class="s-muted">Not yet drafted.</div>' : '<div class="analysis-section-empty"><span>' + esc(section.prompt || "Generate this section from the dataset.") + '</span><button type="button" class="s-btn small primary" data-sec-action="generate" data-idx="' + index + '">' + icon("sparkle") + "<span>Generate</span></button></div>");
    const actions = preview ? "" : '<div class="analysis-section-actions"><button type="button" class="studio-iconbtn" data-sec-action="' + (section.content ? "regenerate" : "generate") + '" data-idx="' + index + '" title="' + (section.content ? "Regenerate" : "Generate") + '">' + icon("refresh") + '</button><button type="button" class="studio-iconbtn" data-sec-action="redraft" data-idx="' + index + '" title="Redraft with AI">' + icon("sparkle") + '</button><button type="button" class="studio-iconbtn" data-sec-action="edit" data-idx="' + index + '" title="Edit Markdown">' + icon("edit") + '</button><button type="button" class="studio-iconbtn" data-sec-action="delete" data-idx="' + index + '" title="Remove section">' + icon("trash") + '</button></div>';
    return '<section class="analysis-section ' + (running ? "running" : section.content ? "done" : "") + '" data-section-index="' + index + '">' +
      '<div class="analysis-section-head"><span class="analysis-section-num">' + (section.content ? "✓" : String(index + 1)) + '</span><h2 class="analysis-section-title" data-no-i18n>' + esc(section.title) + "</h2>" + actions + "</div>" +
      (running ? '<div class="analysis-section-empty"><span class="s-loading"><i></i> Drafting with Data Agent…</span></div>' : content) +
      (!preview && section.content ? '<div class="analysis-section-prompt" data-no-i18n>' + esc(section.prompt || "") + "</div>" : "") +
      "</section>";
  }
  function exhibitHTML(att) {
    if (!att || !att.id) return "";
    if (att.type === "pivot") {
      const p = pivotById(att.id);
      if (!p) return "";
      const t = (runtime.pivotCache.get(p.id) || {}).table || computePivotData(p);
      if (t) runtime.pivotCache.set(p.id, { table: t, builtAt: Date.now(), queryId: p.queryId });
      return '<div class="exhibit" data-exhibit-type="pivot" data-exhibit-id="' + p.id + '"><div class="exhibit-head">' + icon("pivot") + esc(p.name) + '</div><div class="exhibit-body">' + (t ? pivotWidgetHTML(p, t) : '<div class="s-loading" style="padding:12px"><i></i> Loading pivot…</div>') + "</div></div>";
    }
    if (att.type === "chart") {
      const c = chartById(att.id);
      if (!c) return "";
      return '<div class="exhibit" data-exhibit-type="chart" data-exhibit-id="' + c.id + '"><div class="exhibit-head">' + icon("chart") + esc(c.name) + '</div><div class="exhibit-body"><div class="exhibit-chart" data-analysis-chart="' + c.id + '"></div></div></div>';
    }
    if (att.type === "dashboard") {
      const d = dashboardById(att.id);
      if (!d) return "";
      const widgets = (d.widgets || []).slice(0, 4);
      return '<div class="exhibit" data-exhibit-type="dashboard" data-exhibit-id="' + d.id + '"><div class="exhibit-head">' + icon("dashboard") + esc(d.name) + '</div><div class="exhibit-body"><div style="display:flex;flex-direction:column;gap:5px">' +
        widgets.map((w) => '<div class="s-chip" style="justify-content:space-between">' + icon(w.type === "pivot" ? "pivot" : w.type === "chart" ? "chart" : w.type === "kpi" ? "chart" : "analysis") + "<span style=\"flex:1;overflow:hidden;text-overflow:ellipsis\">" + esc(w.title || widgetTitle(w)) + "</span><span class=\"s-muted\">" + esc(w.type) + "</span></div>").join("") +
        (d.widgets.length > 4 ? '<div class="s-muted" style="font-size:9.5px">+' + (d.widgets.length - 4) + " more widgets</div>" : "") +
        "</div></div></div>";
    }
    return "";
  }
  function bindAnalysisExhibitCharts() {
    const wrap = $("analysisExhibits");
    if (!wrap) return;
    wrap.querySelectorAll("[data-analysis-chart]").forEach((hostEl) => {
      const chart = chartById(hostEl.dataset.analysisChart);
      if (!chart) return;
      const data = chartDataForView(chart);
      if (data.categories.length && data.series.length) {
        drawChart(hostEl, data, Object.assign({}, chart, { compact: true, title: "", showLegend: data.series.length > 1, showLabels: !!chart.showLabels }), { height: hostEl.clientHeight || 180 });
      } else {
        hostEl.innerHTML = chartState("empty", "No chartable data", "");
      }
    });
    // Lazy-load missing data for exhibits, then redraw.
    (activeAnalysis() || {}).attachments && activeAnalysis().attachments.forEach((att) => {
      if (att.type === "pivot") {
        const p = pivotById(att.id);
        if (p && !runtime.results.has(p.queryId) && !runtime.dashboardLoadFailures.has("pivot:" + p.id)) {
          ensureDataset(p.queryId, false).then(() => {
            if (runtime.activeTab === "analysis") renderAnalysisView();
          }).catch(() => runtime.dashboardLoadFailures.add("pivot:" + p.id));
        }
      }
      if (att.type === "chart") {
        const c = chartById(att.id);
        if (!c) return;
        if (c.pivotId) {
          const p = pivotById(c.pivotId);
          if (p && !runtime.pivotCache.get(p.id) && !runtime.dashboardLoadFailures.has("pivot:" + p.id)) {
            ensureDataset(p.queryId, false).then(() => {
              const t = computePivotData(p); if (t) runtime.pivotCache.set(p.id, { table: t, builtAt: Date.now(), queryId: p.queryId });
              if (runtime.activeTab === "analysis") renderAnalysisView();
            }).catch(() => runtime.dashboardLoadFailures.add("pivot:" + p.id));
          }
        } else if (c.queryId && !runtime.results.get(c.queryId)) {
          ensureDataset(c.queryId, false).then(() => { if (runtime.activeTab === "analysis") renderAnalysisView(); }).catch(() => {});
        }
      }
    });
  }
  function drawAnalysisCharts() {
    bindAnalysisExhibitCharts();
  }
  function setAnalysisProgress(text, ratio) {
    const bar = $("analysisProgress");
    if (!bar) return;
    bar.classList.toggle("show", !!text);
    $("analysisProgressText").textContent = text || "";
    $("analysisProgressFill").style.width = ratio == null ? "0%" : Math.round(ratio * 100) + "%";
  }
  function analysisEvidence(analysis) {
    const query = queryById(analysis.queryId);
    const result = query ? runtime.results.get(query.id) : null;
    return {
      analysis: { name: analysis.name, goal: analysis.goal, templateId: analysis.templateId },
      dataset: query ? { id: query.id, name: query.name, sql: query.sql, sourceId: query.sourceId } : null,
      result: result ? {
        columns: result.columns,
        columnTypes: result.columnTypes,
        rowCount: result.rowCount,
        sample: (result.rows || []).slice(0, 12),
        statistics: computeColumnStats(result),
      } : null,
      attachments: (analysis.attachments || []).map((att) => {
        if (att.type === "pivot") {
          const p = pivotById(att.id);
          const table = p && (runtime.pivotCache.get(p.id) || {}).table;
          return p ? { type: "pivot", name: p.name, rows: p.rows, columns: p.columns, values: p.values, sample: table ? table.rows.slice(0, 10).map((r) => ({ labels: r.labels, cells: r.cells })) : [] } : null;
        }
        if (att.type === "chart") {
          const c = chartById(att.id);
          return c ? { type: "chart", name: c.name, chartType: c.type, x: c.x, value: c.value } : null;
        }
        if (att.type === "dashboard") {
          const d = dashboardById(att.id);
          return d ? { type: "dashboard", name: d.name, widgets: (d.widgets || []).map((w) => ({ type: w.type, title: w.title })) } : null;
        }
        return null;
      }).filter(Boolean),
      previousSections: (analysis.sections || []).filter((s) => s.content).map((s) => ({ title: s.title, excerpt: String(s.content).slice(0, 800) })),
    };
  }
  function buildAnalysisContext(analysis, section) {
    const context = buildAIBaseContext(analysisEvidence(analysis));
    if (section) {
      context.section = {
        title: section.title,
        prompt: section.prompt,
        currentContent: section.content || "",
        index: (analysis.sections || []).indexOf(section),
      };
    }
    return context;
  }
  async function generateAnalysisSection(analysis, section, options) {
    const opts = options || {};
    if (!analysis || !section) return false;
    section.status = "running";
    renderAnalysisView();
    try {
      if (!runtime.results.has(analysis.queryId)) await ensureDataset(analysis.queryId, false).catch(() => null);
      const context = buildAnalysisContext(analysis, section);
      const data = await aiTask("analysis_section", "Write the section \"" + section.title + "\".\n\nSection brief: " + section.prompt + "\n\nReturn a focused, evidence-led draft.", context, { model: analysis.model || "deepseek", silent: true });
      section.content = data.result.markdown || "";
      section.status = "done";
      section.updatedAt = new Date().toISOString();
      analysis.updatedAt = new Date().toISOString();
      renderAnalysisView();
      setStudioStatus("Section drafted", section.title + " · " + analysis.sections.length + " sections");
      markDirty();
      if (opts.showToast) toast("Section drafted", "ok", 1600);
      return true;
    } catch (err) {
      section.status = section.content ? "done" : "idle";
      section.error = err.message;
      renderAnalysisView();
      if (opts.showToast) toast(err.message, "error", 5500);
      return false;
    }
  }
  async function generateAnalysisAll(regenerate) {
    const analysis = activeAnalysis();
    if (!analysis) { toast("Create an analysis first", "error"); return; }
    let sections = analysis.sections.slice();
    if (!regenerate) sections = sections.filter((s) => !s.content);
    if (!sections.length) {
      if (!(await confirmStudio({ title: "Regenerate every section?", message: "All current section drafts will be replaced by new AI drafts.", confirmLabel: "Regenerate all" }))) return;
      sections = analysis.sections.slice();
    }
    if (!sections.length) { toast("Add sections first", "error"); return; }
    setAnalysisProgress("Generating " + sections.length + " sections…", 0);
    let done = 0;
    for (const section of sections) {
      setAnalysisProgress("Drafting " + section.title + "…", done / sections.length);
      const ok = await generateAnalysisSection(analysis, section, { showToast: false });
      done++;
      if (!ok) break;
    }
    setAnalysisProgress("", null);
    analysis.updatedAt = new Date().toISOString();
    markDirty();
    renderAnalysisView();
    toast(done + " section" + (done === 1 ? "" : "s") + " drafted", "ok");
  }
  function openSectionEditor(analysis, index) {
    const section = analysis.sections[index];
    if (!section) return;
    const modal = openModal({ title: "Edit section", subtitle: section.title, wide: true });
    modal.body.innerHTML = '<div class="s-form-field"><label>Section title</label><input class="s-input" id="sectionEditTitle" value="' + esc(section.title) + '"></div><div class="s-form-field"><label>Markdown</label><textarea id="sectionEditContent" style="min-height:300px;font-family:ui-monospace,SFMono-Regular,Consolas,monospace;font-size:11px">' + esc(section.content || "") + "</textarea></div>";
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Save section", primary: true, onClick: () => {
      section.title = $("sectionEditTitle").value.trim() || section.title;
      section.content = $("sectionEditContent").value;
      section.status = section.content ? "done" : "idle";
      section.updatedAt = new Date().toISOString();
      analysis.updatedAt = new Date().toISOString();
      modal.close();
      renderAnalysisView();
      markDirty();
    } }]);
  }
  function openRedraftModal(analysis, index) {
    const section = analysis.sections[index];
    if (!section) return;
    const modal = openModal({ title: "Redraft section", subtitle: section.title, wide: true });
    modal.body.innerHTML = '<div class="s-form-field"><label>How should it change?</label><textarea id="redraftPrompt" placeholder="e.g. Make it more concise and lead with the revenue number; add a risk about data completeness." style="min-height:84px"></textarea></div><div class="modal-note">The Data Agent sees the current draft, the dataset evidence and the attached exhibits.</div>';
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Redraft", primary: true, icon: "sparkle", onClick: async (btn) => {
      const instruction = $("redraftPrompt").value.trim();
      if (!instruction) { $("redraftPrompt").focus(); return; }
      btn.classList.add("loading"); btn.disabled = true;
      try {
        await ensureDataset(analysis.queryId, false).catch(() => null);
        const context = buildAnalysisContext(analysis, section);
        context.redraft = { instruction, currentContent: section.content };
        const data = await aiTask("analysis_redraft", "Revise the section \"" + section.title + "\" according to this instruction: " + instruction, context, { model: analysis.model || "deepseek", silent: true });
        section.content = data.result.markdown || section.content;
        section.status = "done";
        section.updatedAt = new Date().toISOString();
        analysis.updatedAt = new Date().toISOString();
        modal.close();
        renderAnalysisView();
        markDirty();
        toast("Section redrafted", "ok");
        appendAIMessage("assistant", "Redrafted **" + section.title + "**.", data);
      } catch (err) { toast(err.message, "error", 5500); }
      finally { btn.classList.remove("loading"); btn.disabled = false; }
    } }]);
  }
  async function deleteAnalysisSection(analysis, index) {
    const section = analysis.sections[index];
    if (!section) return;
    if (!(await confirmStudio({ title: "Remove section?", message: '"' + section.title + '" will be removed from this analysis.', confirmLabel: "Remove", danger: true }))) return;
    analysis.sections.splice(index, 1);
    analysis.updatedAt = new Date().toISOString();
    renderAnalysisView();
    markDirty();
  }
  function openAddSectionModal() {
    const analysis = activeAnalysis();
    if (!analysis) { toast("Create an analysis first", "error"); return; }
    const modal = openModal({ title: "Add section", narrow: true });
    modal.body.innerHTML = '<div class="s-form-field"><label>Title</label><input class="s-input" id="newSectionTitle" placeholder="Market context"></div><div class="s-form-field"><label>Section brief</label><textarea id="newSectionPrompt" placeholder="What should this section cover? Which evidence should it use?" style="min-height:90px"></textarea></div>';
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Add section", primary: true, onClick: () => {
      const title = $("newSectionTitle").value.trim();
      const prompt = $("newSectionPrompt").value.trim();
      if (!title) { $("newSectionTitle").focus(); return; }
      analysis.sections.push({ id: uid("sec"), title, prompt: prompt || title, content: "", status: "idle" });
      analysis.updatedAt = new Date().toISOString();
      modal.close();
      renderAnalysisView();
      markDirty();
    } }]);
  }
  function openAnalysisAttachmentsModal() {
    const analysis = activeAnalysis();
    if (!analysis) { toast("Create an analysis first", "error"); return; }
    const selected = new Set((analysis.attachments || []).map((a) => a.type + ":" + a.id));
    const modal = openModal({ title: "Attach exhibits", subtitle: "Link pivots, charts and dashboards into the report. They refresh with their source.", wide: true });
    modal.body.innerHTML = '<div class="asset-picker" id="analysisAttachPicker">' + attachmentPickerMarkup(selected) + "</div>";
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Save exhibits", primary: true, onClick: () => {
      analysis.attachments = selectedAttachmentsFromPicker();
      analysis.updatedAt = new Date().toISOString();
      modal.close();
      renderAnalysisView();
      markDirty();
      toast("Exhibits updated", "ok", 1600);
    } }]);
  }
  function openTemplatesModal() {
    const modal = openModal({ title: "Analysis templates", subtitle: "Reusable outlines for recurring analyses. Built-ins and your own templates appear in the new-analysis flow.", wide: true });
    function templateRow(t, custom) {
      return '<div class="asset-option" style="align-items:center;justify-content:space-between">' +
        "<div><b style=\"font-size:11px;color:var(--text-0)\">" + esc(t.name) + '</b><div class="sub">' + esc(t.description || ((t.sections || []).length + " sections")) + "</div></div>" +
        '<div style="display:flex;gap:4px">' +
        '<button type="button" class="s-btn small" data-use-template="' + esc(t.id) + '">Use</button>' +
        (custom ? '<button type="button" class="s-btn small ghost" data-edit-template="' + esc(t.id) + '" title="Edit">' + icon("edit") + "</button>" : "") +
        '<button type="button" class="s-btn small ghost" data-export-template="' + esc(t.id) + '" title="Export JSON">' + icon("download") + "</button>" +
        (custom ? '<button type="button" class="s-btn small ghost danger" data-delete-template="' + esc(t.id) + '" title="Delete">' + icon("trash") + "</button>" : "") +
        "</div></div>";
    }
    function body() {
      const builtins = BUILTIN_TEMPLATES;
      const custom = state.analysesTemplates;
      const sections = [];
      sections.push('<div style="display:flex;align-items:center;gap:7px;margin-bottom:9px"><span class="s-badge accent">Built-in</span><span class="grow"></span><button type="button" class="s-btn small" id="templateNewBtn">' + icon("plus") + "<span>New template</span></button></div>");
      sections.push('<div style="display:flex;flex-direction:column;gap:6px">' + builtins.map((t) => templateRow(t, false)).join("") + "</div>");
      sections.push('<div class="s-divider"></div><div style="display:flex;align-items:center;gap:7px;margin-bottom:9px"><span class="s-badge">Saved</span><span class="grow"></span><button type="button" class="s-btn small" id="templateImportBtn">' + icon("upload") + "<span>Import JSON</span></button></div>");
      if (custom.length) {
        sections.push('<div style="display:flex;flex-direction:column;gap:6px">' + custom.map((t) => templateRow(t, true)).join("") + "</div>");
      } else {
        sections.push('<div class="s-muted" style="font-size:10.5px">No saved templates yet.' + (activeAnalysis() ? " Create one from the current analysis." : "") + "</div>");
      }
      sections.push('<div class="modal-note" style="margin-top:12px">Templates store section titles and briefs, not generated content. They can be exported and shared as JSON.</div>');
      return sections.join("");
    }
    function render() {
      modal.body.innerHTML = body();
      modal.body.querySelectorAll("[data-use-template]").forEach((btn) => btn.addEventListener("click", () => {
        modal.close();
        openNewAnalysisModal(btn.dataset.useTemplate);
      }));
      modal.body.querySelectorAll("[data-export-template]").forEach((btn) => btn.addEventListener("click", () => {
        const t = templateById(btn.dataset.exportTemplate);
        if (t) downloadBlob((t.name || "template").replace(/[^\w.-]+/g, "_") + ".json", JSON.stringify({ name: t.name, description: t.description, sections: t.sections }, null, 2), "application/json");
      }));
      modal.body.querySelectorAll("[data-edit-template]").forEach((btn) => btn.addEventListener("click", () => openTemplateEditor(templateById(btn.dataset.editTemplate), false, render)));
      modal.body.querySelectorAll("[data-delete-template]").forEach((btn) => btn.addEventListener("click", async () => {
        if (!(await confirmStudio({ title: "Delete template?", message: "This removes the saved template from this workspace.", confirmLabel: "Delete", danger: true }))) return;
        state.analysesTemplates = state.analysesTemplates.filter((t) => t.id !== btn.dataset.deleteTemplate);
        markDirty(); render();
      }));
      const newBtn = $("templateNewBtn");
      if (newBtn) newBtn.addEventListener("click", () => {
        const analysis = activeAnalysis();
        const seed = analysis ? { name: analysis.name + " template", description: analysis.subtitle || analysis.goal || "", sections: (analysis.sections || []).map((s) => ({ title: s.title, prompt: s.prompt })) } : null;
        openTemplateEditor(seed, true, render);
      });
      const importBtn = $("templateImportBtn");
      if (importBtn) importBtn.addEventListener("click", () => {
        const input = document.createElement("input");
        input.type = "file";
        input.accept = ".json,application/json";
        input.addEventListener("change", async () => {
          const file = input.files && input.files[0];
          if (!file) return;
          try {
            const parsed = JSON.parse(await file.text());
            if (!parsed || !parsed.name || !Array.isArray(parsed.sections)) throw new Error("Expected a JSON object with name and sections.");
            state.analysesTemplates.push({ id: uid("tpl"), name: String(parsed.name).slice(0, 160), description: String(parsed.description || "").slice(0, 500), sections: parsed.sections.filter((s) => s && s.title).map((s) => ({ title: String(s.title).slice(0, 180), prompt: String(s.prompt || s.title).slice(0, 3000) })) });
            markDirty(); render(); toast("Template imported", "ok");
          } catch (err) { toast("Import failed: " + err.message, "error", 5000); }
        });
        input.click();
      });
    }
    render();
  }
  function openTemplateEditor(seed, isNew, onSaved) {
    const template = seed ? clone(seed) : { name: "", description: "", sections: [{ title: "Executive summary", prompt: "Summarize the headline answer and why it matters." }] };
    const modal = openModal({ title: template.id ? "Edit template" : "New analysis template", subtitle: "Define reusable section titles and briefs.", wide: true });
    modal.body.innerHTML = `
      <div class="s-form-row"><div class="s-form-field"><label>Template name</label><input class="s-input" id="tplName" value="${esc(template.name || "")}" placeholder="Quarterly business review"></div><div class="s-form-field"><label>Description</label><input class="s-input" id="tplDesc" value="${esc(template.description || "")}" placeholder="What this analysis is for"></div></div>
      <div style="display:flex;align-items:center;gap:6px;margin:7px 0"><span class="s-badge">Sections</span><span class="grow"></span><button type="button" class="s-btn small" id="tplAddSection">${icon("plus")}Add section</button></div>
      <div id="tplSections" style="display:flex;flex-direction:column;gap:7px"></div>
    `;
    function renderList() {
      const list = $("tplSections");
      list.innerHTML = template.sections.map((s, i) => '<div class="automation-card" data-tpl-section="' + i + '" style="border-radius:8px"><div class="automation-card-body"><div style="display:flex;gap:7px"><input class="s-input" data-tpl-title="' + i + '" value="' + esc(s.title) + '" placeholder="Section title" style="flex:1"><button type="button" class="studio-iconbtn" data-tpl-remove="' + i + '" title="Remove">' + icon("trash") + '</button></div><div style="height:6px"></div><textarea class="s-input" data-tpl-prompt="' + i + '" style="width:100%;min-height:60px;padding:7px 8px;height:auto;resize:vertical" placeholder="What should this section cover?">' + esc(s.prompt) + "</textarea></div></div>").join("");
      list.querySelectorAll("[data-tpl-title]").forEach((input) => input.addEventListener("input", () => { template.sections[Number(input.dataset.tplTitle)].title = input.value; }));
      list.querySelectorAll("[data-tpl-prompt]").forEach((input) => input.addEventListener("input", () => { template.sections[Number(input.dataset.tplPrompt)].prompt = input.value; }));
      list.querySelectorAll("[data-tpl-remove]").forEach((btn) => btn.addEventListener("click", () => {
        template.sections.splice(Number(btn.dataset.tplRemove), 1);
        if (!template.sections.length) template.sections.push({ title: "", prompt: "" });
        renderList();
      }));
    }
    renderList();
    $("tplAddSection").addEventListener("click", () => { template.sections.push({ title: "", prompt: "" }); renderList(); });
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Save template", primary: true, onClick: () => {
      const name = $("tplName").value.trim();
      if (!name) { $("tplName").focus(); return; }
      const saved = {
        id: template.id || uid("tpl"),
        name,
        description: $("tplDesc").value.trim(),
        sections: template.sections.filter((s) => s.title.trim()).map((s) => ({ title: s.title.trim(), prompt: s.prompt.trim() || s.title.trim() })),
      };
      if (!saved.sections.length) { toast("Add at least one section", "error"); return; }
      if (template.id) {
        const existing = state.analysesTemplates.find((t) => t.id === template.id);
        if (existing) Object.assign(existing, saved);
      } else {
        state.analysesTemplates.push(saved);
      }
      modal.close();
      markDirty();
      toast("Template saved", "ok");
      if (onSaved) onSaved();
    } }]);
  }
  function analysisMarkdownExport(analysis) {
    const lines = [];
    lines.push("# " + (analysis.name || "Analysis"));
    if (analysis.subtitle) lines.push("", "_" + analysis.subtitle + "_");
    lines.push("", "> Generated " + fmtTime(new Date().toISOString()) + " · Goal: " + analysis.goal, "");
    analysis.sections.forEach((s) => {
      lines.push("## " + s.title, "", s.content || "_Not yet drafted._", "");
    });
    if (analysis.attachments && analysis.attachments.length) {
      lines.push("## Supporting exhibits", "");
      analysis.attachments.forEach((att) => {
        const name = att.type === "pivot" ? (pivotById(att.id) || {}).name : att.type === "chart" ? (chartById(att.id) || {}).name : (dashboardById(att.id) || {}).name;
        lines.push("- " + att.type + ": " + (name || att.id));
      });
    }
    return lines.join("\n");
  }
  function chartSnapshotHTML(host) {
    host.querySelectorAll(".chart-ui, .chart-zoom-reset").forEach((node) => node.remove());
    return host.innerHTML;
  }
  function chartSnapshotMarkup(chart, width, height) {
    if (!chart) return '<div class="s-muted">Chart not found</div>';
    const data = chartDataForView(chart);
    if (!data.categories.length || !data.series.length) return '<div class="s-muted">No chartable data</div>';
    const temp = document.createElement("div");
    temp.style.cssText = "position:fixed;left:-99999px;top:0;width:" + (width || 620) + "px;height:" + (height || 260) + "px;";
    document.body.appendChild(temp);
    try {
      drawChart(temp, data, Object.assign({}, chart, { compact: true, lightTheme: true, title: "", showLegend: data.series.length > 1, showLabels: !!chart.showLabels }), { height: height || 260 });
      return chartSnapshotHTML(temp);
    } finally {
      temp.remove();
    }
  }
  function staticExhibitHTML(att) {
    if (!att || !att.id) return "";
    if (att.type === "pivot") {
      const p = pivotById(att.id);
      if (!p) return "";
      const t = (runtime.pivotCache.get(p.id) || {}).table || computePivotData(p);
      if (t) runtime.pivotCache.set(p.id, { table: t, builtAt: Date.now(), queryId: p.queryId });
      return '<div class="exhibit"><div class="exhibit-head">Pivot · ' + esc(p.name) + '</div><div class="exhibit-body">' + (t ? pivotWidgetHTML(p, t) : '<span class="s-muted">No data</span>') + "</div></div>";
    }
    if (att.type === "chart") {
      const c = chartById(att.id);
      if (!c) return "";
      return '<div class="exhibit"><div class="exhibit-head">Chart · ' + esc(c.name) + '</div><div class="exhibit-body"><div class="exhibit-chart">' + chartSnapshotMarkup(c, 620, 210) + "</div></div></div>";
    }
    if (att.type === "dashboard") {
      const d = dashboardById(att.id);
      if (!d) return "";
      return '<div class="exhibit"><div class="exhibit-head">Dashboard · ' + esc(d.name) + '</div><div class="exhibit-body"><div class="s-muted" style="font-size:10px;line-height:1.6">' + (d.widgets || []).length + " linked widgets: " + esc((d.widgets || []).map((w) => w.title || widgetTitle(w)).join(" · ")) + "</div></div></div>";
    }
    return "";
  }
  function analysisExhibitsFallbackHTML(analysis) {
    if (!analysis.attachments || !analysis.attachments.length) return "";
    ensureStaticExhibitAssets(analysis);
    return '<div class="analysis-exhibits"><h2>Supporting exhibits</h2><div class="exhibit-grid">' +
      analysis.attachments.map((att) => staticExhibitHTML(att)).join("") + "</div></div>";
  }
  function analysisHTMLExport(analysis, useLiveExhibits) {
    const sectionsHtml = analysis.sections.map((s) => '<section><h2>' + esc(s.title) + '</h2><div class="s-md">' + markdownToHtml(s.content || "_Not yet drafted._") + "</div></section>").join("");
    const exhibits = useLiveExhibits === false ? null : $("analysisExhibits");
    const exhibitsHtml = exhibits ? '<h2>Supporting exhibits</h2>' + exhibits.innerHTML : analysisExhibitsFallbackHTML(analysis);
    return '<!DOCTYPE html><html><head><meta charset="utf-8"><title>' + esc(analysis.name) + '</title><style>' +
      'body{margin:0;background:#f5f6f7;color:#18222d;font-family:Inter,Segoe UI,system-ui,sans-serif}.page{max-width:920px;margin:0 auto;padding:50px 64px;background:#fff;min-height:100vh}h1{font-size:32px;margin:6px 0 4px;letter-spacing:-.5px}.sub{color:#6b7280;font-size:13px;margin-bottom:6px}.meta{color:#8a94a3;font-size:10px;margin-bottom:28px}h2{font-size:19px;margin:28px 0 9px;border-bottom:1px solid #e8ecf0;padding-bottom:5px}p{line-height:1.72;font-size:13px;color:#34404d}table{border-collapse:collapse;width:100%;font-size:11px;margin:8px 0}th,td{border:1px solid #e5e9ee;padding:5px 8px;text-align:left}th{background:#f6f8fa}ul,ol{line-height:1.7}.analysis-exhibits{margin-top:32px}.exhibit{page-break-inside:avoid;border:1px solid #e5e9ee;border-radius:8px;margin:12px 0;overflow:hidden}.exhibit-head{padding:7px 10px;background:#f6f8fa;border-bottom:1px solid #e5e9ee;font-size:11px;font-weight:600}.exhibit-body{padding:8px}.exhibit-grid{display:grid;grid-template-columns:1fr 1fr;gap:10px}.s-muted{color:#9ca3af}.s-md p{margin:0 0 9px}.s-md h1,.s-md h2,.s-md h3{margin:15px 0 5px}.s-md code{background:#f0f2f4;border-radius:3px;padding:1px 4px;font-size:11px}.s-md table{width:100%}.chart-svg{width:100%;height:auto}.exhibit-chart{height:200px}.s-chip{display:inline-block;border:1px solid #e5e9ee;border-radius:4px;padding:2px 5px;margin-right:4px}@media print{body{background:#fff}.page{padding:20px;max-width:none}.exhibit-grid{grid-template-columns:1fr 1fr}}' +
      '</style></head><body><div class="page"><div class="sub">KUNG FU WHALE · DATA STUDIO</div><h1>' + esc(analysis.name) + '</h1><div class="sub">' + esc(analysis.subtitle || analysis.goal || "") + '</div><div class="meta">Generated ' + esc(new Date().toLocaleString()) + " · Dataset: " + esc((queryById(analysis.queryId) || {}).name || "—") + '</div>' +
      sectionsHtml + (exhibitsHtml ? '<div class="analysis-exhibits">' + exhibitsHtml + "</div>" : "") +
      "</div></body></html>";
  }
  function openAnalysisExportModal() {
    const analysis = activeAnalysis();
    if (!analysis) { toast("Create an analysis first", "error"); return; }
    const modal = openModal({ title: "Export analysis", subtitle: "Choose a format. HTML and PDF keep the formatted narrative and embedded exhibits.", wide: true });
    modal.body.innerHTML = '<div class="export-format-list"><button type="button" class="export-format" data-export-analysis="md">' + icon("file") + "<b>Markdown</b><span>Portable source with headings and tables.</span></button>" +
      '<button type="button" class="export-format" data-export-analysis="html">' + icon("file") + "<b>HTML</b><span>Formatted report with inline charts.</span></button>" +
      '<button type="button" class="export-format" data-export-analysis="pdf">' + icon("file") + "<b>Print / PDF</b><span>Open the print dialog and save as PDF.</span></button></div><div class=\"modal-note\" style=\"margin-top:12px\">The current section drafts and linked exhibits are included. Review before sharing.</div>";
    modal.body.querySelectorAll("[data-export-analysis]").forEach((btn) => btn.addEventListener("click", async () => {
      const format = btn.dataset.exportAnalysis;
      const base = (analysis.name || "analysis").replace(/[^\w.-]+/g, "_");
      if (format === "md") {
        downloadBlob(base + ".md", analysisMarkdownExport(analysis), "text/markdown;charset=utf-8");
        modal.close(); toast("Markdown exported", "ok");
      } else if (format === "html") {
        try {
          const saved = await postJSON("/api/studio/export", { folder: runtime.folder, filename: base + ".html", content: analysisHTMLExport(analysis) });
          modal.close();
          window.open("/api/file/raw?path=" + encodeURIComponent(saved.path) + "&download=1", "_blank");
          toast("HTML exported", "ok");
        } catch (err) { toast(err.message, "error"); }
      } else {
        const win = window.open("", "_blank");
        if (!win) { toast("Allow pop-ups to print the report", "error"); return; }
        win.document.write(analysisHTMLExport(analysis));
        win.document.close();
        setTimeout(() => { try { win.print(); } catch (e) {} }, 350);
        modal.close();
      }
    }));
  }
  function bindAnalysisEvents() {
    $("analysisNewBtn").addEventListener("click", () => openNewAnalysisModal());
    $("analysisEmptyNew").addEventListener("click", () => openNewAnalysisModal());
    $("analysisEmptyTemplate").addEventListener("click", openTemplatesModal);
    $("analysisSelect").addEventListener("change", (e) => { runtime.activeAnalysisId = e.target.value; runtime.analysisPreview = false; renderAnalysisView(); markDirtyQuiet(); });
    $("analysisTemplateBtn").addEventListener("click", openTemplatesModal);
    $("analysisAttachBtn").addEventListener("click", openAnalysisAttachmentsModal);
    $("analysisGenerateBtn").addEventListener("click", () => generateAnalysisAll(false));
    $("analysisAddSectionBtn").addEventListener("click", openAddSectionModal);
    $("analysisExportBtn").addEventListener("click", openAnalysisExportModal);
    $("analysisPreviewBtn").addEventListener("click", () => {
      runtime.analysisPreview = !runtime.analysisPreview;
      $("analysisPreviewBtn").classList.toggle("active", runtime.analysisPreview);
      $("analysisPreviewBtn").innerHTML = runtime.analysisPreview ? icon("edit") + "<span>Edit</span>" : icon("eye") + "<span>Preview</span>";
      renderAnalysisView();
    });
    $("analysisMoreBtn").addEventListener("click", (e) => {
      const analysis = activeAnalysis();
      if (!analysis) return;
      openMenu(e.currentTarget, [
        { label: "Create template from this analysis", icon: "layers", onClick: () => openTemplateEditor({ name: analysis.name, description: analysis.subtitle || analysis.goal, sections: analysis.sections.map((s) => ({ title: s.title, prompt: s.prompt })) }, true, () => {}) },
        { label: "Rename analysis", icon: "edit", onClick: () => {
          const renameModal = openModal({ title: "Rename analysis", narrow: true });
          renameModal.body.innerHTML = '<div class="s-form-field"><label>Name</label><input class="s-input" id="analysisRenameInput" value="' + esc(analysis.name) + '"></div>';
          setModalFoot(renameModal, [{ label: "Cancel", onClick: () => renameModal.close() }, { label: "Save", primary: true, onClick: () => {
            const name = $("analysisRenameInput").value.trim();
            if (!name) return;
            analysis.name = name;
            renameModal.close();
            renderAnalysisView();
            markDirty();
          } }]);
          setTimeout(() => $("analysisRenameInput")?.select(), 30);
        } },
        { label: "Copy Markdown", icon: "copy", onClick: () => copyText(analysisMarkdownExport(analysis)) },
        { sep: true },
        { label: "Delete analysis", icon: "trash", danger: true, onClick: async () => {
          if (!(await confirmStudio({ title: "Delete analysis?", message: "The report, sections and attachments will be removed.", confirmLabel: "Delete", danger: true }))) return;
          state.analyses = state.analyses.filter((a) => a.id !== analysis.id);
          runtime.activeAnalysisId = state.analyses[0] ? state.analyses[0].id : null;
          renderAnalysisView(); markDirty();
        } },
      ]);
    });
  }

  // ---------------------------------------------------------------------------
  // Automation
  // ---------------------------------------------------------------------------
  const AUTOMATION_STEPS = {
    refresh_source: { label: "Refresh query data", icon: "refresh", target: "query" },
    refresh_pivot: { label: "Refresh pivot table", icon: "pivot", target: "pivot" },
    refresh_chart: { label: "Refresh pivot chart", icon: "chart", target: "chart" },
    create_pivot: { label: "Create a new pivot table", icon: "pivot", target: "query", brief: true },
    create_chart: { label: "Create a new pivot chart", icon: "chart", target: "query", brief: true },
    create_dashboard: { label: "Create a new dashboard", icon: "dashboard", target: "none", brief: true },
    create_analysis: { label: "Create a new AI analysis", icon: "analysis", target: "query", brief: true },
    run_analysis: { label: "Generate analysis", icon: "analysis", target: "analysis" },
    export_csv: { label: "Export data as CSV", icon: "download", target: "data" },
    export_analysis: { label: "Export analysis", icon: "file", target: "analysis" },
    export_dashboard: { label: "Export dashboard", icon: "dashboard", target: "dashboard" },
    notify: { label: "Send notification", icon: "chat", target: "none" },
  };
  function ensureAutomationForView() {
    if (runtime.activeAutomationId && automationById(runtime.activeAutomationId)) return activeAutomation();
    if (state.automations.length) { runtime.activeAutomationId = state.automations[state.automations.length - 1].id; return activeAutomation(); }
    return null;
  }
  function newAutomation(options) {
    const opts = options || {};
    const automation = {
      id: uid("auto"),
      name: opts.name || "Automation " + (state.automations.length + 1),
      description: opts.description || "",
      trigger: opts.trigger || { type: "manual", everyMinutes: 60, time: "08:00", days: [1, 2, 3, 4, 5] },
      steps: opts.steps || [],
      enabled: false,
      lastRun: null,
      nextRun: null,
      logs: [],
      createdAt: new Date().toISOString(),
    };
    state.automations.push(automation);
    runtime.activeAutomationId = automation.id;
    if (!opts.silent) { activateTab("automation"); renderAutomationView(); markDirty(); }
    return automation;
  }
  function automationTypeLabel(type) {
    return ({ manual: "Manual only", interval: "At an interval", daily: "Every day", weekly: "Every week", monthly: "Every month" })[type] || type;
  }
  function scheduleDescription(trigger) {
    const t = trigger || {};
    if (t.type === "interval") return "Every " + (t.everyMinutes || 60) + " min";
    if (t.type === "daily") return "Daily at " + (t.time || "08:00");
    if (t.type === "monthly") return "Monthly on day " + (t.day || 1) + " at " + (t.time || "08:00");
    if (t.type === "weekly") {
      const days = (t.days || [1, 2, 3, 4, 5]).map((d) => ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"][d - 1] || "").filter(Boolean).join(", ");
      return days + " at " + (t.time || "08:00");
    }
    return "Run manually";
  }
  function computeNextRun(trigger, from) {
    const now = from ? new Date(from) : new Date();
    if (!trigger || trigger.type === "manual") return null;
    if (trigger.type === "interval") {
      return new Date(now.getTime() + Math.max(5, Number(trigger.everyMinutes) || 60) * 60000).toISOString();
    }
    const parts = String(trigger.time || "08:00").split(":").map(Number);
    const hour = clamp(Number(parts[0]) || 0, 0, 23);
    const minute = clamp(Number(parts[1]) || 0, 0, 59);
    if (trigger.type === "daily") {
      const next = new Date(now.getFullYear(), now.getMonth(), now.getDate(), hour, minute, 0, 0);
      if (next.getTime() <= now.getTime()) next.setDate(next.getDate() + 1);
      return next.toISOString();
    }
    if (trigger.type === "weekly") {
      const days = (trigger.days && trigger.days.length ? trigger.days : [1, 2, 3, 4, 5]).map(Number);
      for (let add = 0; add < 8; add++) {
        const candidate = new Date(now.getFullYear(), now.getMonth(), now.getDate() + add, hour, minute, 0, 0);
        let day = candidate.getDay();
        day = day === 0 ? 7 : day;
        if (days.includes(day) && candidate.getTime() > now.getTime()) return candidate.toISOString();
      }
    }
    if (trigger.type === "monthly") {
      const day = clamp(Number(trigger.day) || 1, 1, 28);
      for (let add = 0; add < 3; add++) {
        const candidate = new Date(now.getFullYear(), now.getMonth() + add, day, hour, minute, 0, 0);
        if (candidate.getTime() > now.getTime()) return candidate.toISOString();
      }
    }
    return null;
  }
  function refreshAutomationSchedule(automation) {
    automation.nextRun = automation.enabled ? computeNextRun(automation.trigger) : null;
    return automation.nextRun;
  }
  function renderAutomationView() {
    if (!runtime.loaded) return;
    const automation = ensureAutomationForView();
    renderAutomationList();
    $("automationEmpty").classList.toggle("s-hidden", !!automation);
    $("automationScroll").classList.toggle("s-hidden", !automation);
    $("automationCount").textContent = String(state.automations.length);
    if (!automation) {
      setStudioStatus("Automation ready", "No automations");
      return;
    }
    renderAutomationDoc(automation);
    if (!runtime.runningAutomations.has(automation.id)) {
      setStudioStatus("Automation ready", scheduleDescription(automation.trigger));
    }
  }
  function renderAutomationList() {
    const list = $("automationItems");
    if (!list) return;
    if (!state.automations.length) {
      list.innerHTML = '<div class="s-muted" style="padding:14px 10px;font-size:10.5px;line-height:1.6">No automations yet.</div>';
      return;
    }
    list.innerHTML = state.automations.map((a) => '<div class="automation-item' + (a.id === runtime.activeAutomationId ? " active" : "") + '" data-automation-id="' + a.id + '">' +
      '<span class="icon-wrap">' + icon("automation") + '</span><div class="main"><div class="name">' + esc(a.name) + '</div><div class="meta">' + esc(scheduleDescription(a.trigger)) + (a.enabled ? " · enabled" : "") + '</div></div><span class="state-dot ' + (a.lastRun && a.lastRun.status === "error" ? "error" : a.enabled ? "on" : "") + '"></span></div>').join("");
    list.querySelectorAll("[data-automation-id]").forEach((el) => el.addEventListener("click", () => { runtime.activeAutomationId = el.dataset.automationId; renderAutomationView(); markDirtyQuiet(); }));
  }
  function renderAutomationDoc(a) {
    const wrap = $("automationDoc");
    if (!wrap) return;
    const running = runtime.runningAutomations.has(a.id);
    const enabled = !!a.enabled;
    const trigger = a.trigger || { type: "manual" };
    const dayNames = [["1", "Mon"], ["2", "Tue"], ["3", "Wed"], ["4", "Thu"], ["5", "Fri"], ["6", "Sat"], ["7", "Sun"]];
    wrap.innerHTML = `
      <div style="display:flex;align-items:center;gap:7px;margin-bottom:2px"><span class="s-badge ${enabled ? "accent" : ""}">${enabled ? "Enabled" : "Disabled"}</span><span class="automation-schedule-badge">${icon("clock")}${esc(scheduleDescription(trigger))}</span><span class="grow" style="flex:1"></span><label class="checkbox-line" title="Enable scheduled runs">${icon("bolt")}<span>Enabled</span><input type="checkbox" class="s-checkbox" id="automationEnabled" ${enabled ? "checked" : ""}></label></div>
      <div class="automation-title-row"><input class="automation-title-input" id="automationName" value="${esc(a.name)}" aria-label="Automation name"><button type="button" class="studio-iconbtn" id="automationDelete" title="Delete automation">${icon("trash")}</button></div>
      <textarea class="automation-desc-input" id="automationDesc" placeholder="What does this automation do, and why?">${esc(a.description || "")}</textarea>
      <div class="automation-actions">
        <button type="button" class="s-btn primary" id="automationRunNow" ${running ? "disabled" : ""}>${running ? '<span class="s-loading"><i></i>Running…</span>' : icon("play") + "<span>Run now</span>"}</button>
        <button type="button" class="s-btn" id="automationSaveBtn">${icon("save")}<span>Save</span></button>
        <span class="grow"></span>
        <button type="button" class="s-btn ghost" id="automationAIBtn">${icon("sparkle")}<span>Rewrite with AI</span></button>
      </div>
      <div class="automation-grid">
        <div>
          <div class="automation-card">
            <div class="automation-card-head">${icon("clock")}Schedule<span class="grow"></span><span id="automationNextRunLabel" style="text-transform:none;letter-spacing:0;font-weight:500">${esc(a.nextRun ? "Next " + fmtTime(a.nextRun) : "Not scheduled")}</span></div>
            <div class="automation-card-body">
              <div class="automation-trigger-row"><select class="s-select" id="automationTriggerType"><option value="manual"${trigger.type === "manual" ? " selected" : ""}>Manual only</option><option value="interval"${trigger.type === "interval" ? " selected" : ""}>At an interval</option><option value="daily"${trigger.type === "daily" ? " selected" : ""}>Every day</option><option value="weekly"${trigger.type === "weekly" ? " selected" : ""}>Every week</option><option value="monthly"${trigger.type === "monthly" ? " selected" : ""}>Every month</option></select><span class="s-muted" style="font-size:9.5px">local time</span></div>
              <div class="automation-trigger-extra" id="automationTriggerExtra">${triggerExtraMarkup(trigger)}</div>
              <div class="s-form-hint" style="margin-top:9px">Schedules run while Kung Fu Whale is open. Missed runs execute once when the app reopens.</div>
            </div>
          </div>
          <div class="automation-card" style="margin-top:11px">
            <div class="automation-card-head">${icon("bolt")}Runbook<span class="grow"></span><button type="button" class="s-btn small ghost" id="automationAddStep">${icon("plus")}Add step</button></div>
            <div class="automation-card-body"><div class="automation-steps">${(a.steps || []).length ? a.steps.map((step, i) => automationStepHTML(step, i)).join("") : '<div class="automation-empty-steps">No steps yet. Add refresh, export, analysis or notification steps.</div>'}</div></div>
          </div>
        </div>
        <div>
          <div class="automation-card">
            <div class="automation-card-head">${icon("history")}Activity</div>
            <div class="automation-card-body"><div class="automation-log">${(a.logs || []).slice().reverse().slice(0, 12).map((log) => '<div class="automation-log-row ' + (log.status === "ok" ? "ok" : log.status === "error" ? "error" : "") + '"><span class="dot"></span><span class="time">' + esc(fmtTime(log.at)) + '</span><span class="text">' + esc(log.message) + "</span></div>").join("") || '<div class="s-muted" style="font-size:10px;padding:6px 0">No runs yet.</div>'}</div></div>
          </div>
          <div class="automation-card" style="margin-top:11px"><div class="automation-card-head">${icon("info")}What happens</div><div class="automation-card-body"><div class="s-form-hint" style="margin:0">Steps execute in order. Exports are saved to <code class="s-mono">.kungfu-studio/exports/</code> so they survive the browser closing. AI steps use the workspace DeepSeek key.</div></div></div>
        </div>
      </div>
    `;
    bindAutomationDocEvents(a);
  }
  function triggerExtraMarkup(trigger) {
    if (trigger.type === "interval") {
      return '<label><span>Every</span><input class="s-input small" id="automationEvery" type="number" min="5" max="10080" value="' + clamp(Number(trigger.everyMinutes) || 60, 5, 10080) + '" style="width:80px"> minutes</label>';
    }
    if (trigger.type === "daily" || trigger.type === "weekly" || trigger.type === "monthly") {
      const days = (trigger.days || [1, 2, 3, 4, 5]);
      return (trigger.type === "monthly"
          ? '<label><span>Day</span><input class="s-input small" id="automationMonthDay" type="number" min="1" max="28" value="' + clamp(Number(trigger.day) || 1, 1, 28) + '" style="width:64px"> of the month</label>'
          : "") +
        '<label><span>At</span><input class="s-input small" id="automationTime" type="time" value="' + esc(trigger.time || "08:00") + '"></label>' +
        (trigger.type === "weekly" ? '<div style="display:flex;gap:3px;flex-wrap:wrap;width:100%">' + [["1", "Mon"], ["2", "Tue"], ["3", "Wed"], ["4", "Thu"], ["5", "Fri"], ["6", "Sat"], ["7", "Sun"]].map(([v, d]) => '<label style="border:1px solid var(--border);border-radius:4px;padding:2px 5px"><input type="checkbox" class="s-checkbox" data-automation-day="' + v + '"' + (days.includes(Number(v)) ? " checked" : "") + ">" + d + "</label>").join("") + "</div>" : "");
    }
    return '<span class="s-muted" style="font-size:9.5px">Runs only when you press Run now.</span>';
  }
  function automationStepHTML(step, index) {
    const def = AUTOMATION_STEPS[step.type] || { label: step.type, icon: "bolt", target: "none" };
    const metaBits = [];
    if (step.assetId) metaBits.push(assetLabel(step.assetId));
    if (step.format) metaBits.push(step.format);
    return '<div class="automation-step" data-step-index="' + index + '"><span class="step-num">' + (index + 1) + '</span><div class="step-main"><div class="step-label">' + esc(step.label || def.label) + '</div><div class="step-meta">' + esc(metaBits.join(" · ")) + "</div></div>" + automationStepActions(step, index) + '<button type="button" class="studio-iconbtn" data-remove-step="' + index + '" title="Remove step">' + icon("trash") + "</button></div>";
  }
  function automationStepActions(step, index) {
    const def = AUTOMATION_STEPS[step.type] || {};
    if (def.target === "none") return "";
    return '<select class="s-select small" data-step-target="' + index + '">' + targetOptions(def.target, step.assetId) + "</select>";
  }
  function targetOptions(target, selected) {
    let items = [];
    if (target === "query") items = state.queries.map((q) => ({ id: q.id, name: q.name }));
    if (target === "pivot") items = state.pivots.map((p) => ({ id: p.id, name: p.name }));
    if (target === "chart") items = state.charts.map((c) => ({ id: c.id, name: c.name }));
    if (target === "analysis") items = state.analyses.map((a) => ({ id: a.id, name: a.name }));
    if (target === "dashboard") items = state.dashboards.map((d) => ({ id: d.id, name: d.name }));
    if (target === "data") items = [...state.queries.map((q) => ({ id: q.id, name: "Query · " + q.name })), ...state.pivots.map((p) => ({ id: p.id, name: "Pivot · " + p.name }))];
    return (items.length ? "" : '<option value="">No target</option>') + items.map((item) => '<option value="' + esc(item.id) + '"' + (item.id === selected ? " selected" : "") + ">" + esc(item.name || "Untitled") + "</option>").join("");
  }
  function assetLabel(id) {
    const q = queryById(id); if (q) return "Query · " + q.name;
    const p = pivotById(id); if (p) return "Pivot · " + p.name;
    const c = chartById(id); if (c) return "Chart · " + c.name;
    const a = analysisById(id); if (a) return "Analysis · " + a.name;
    const d = dashboardById(id); if (d) return "Dashboard · " + d.name;
    return id || "No target";
  }
  function bindAutomationDocEvents(a) {
    const name = $("automationName");
    if (name) name.addEventListener("input", () => { a.name = name.value; renderAutomationList(); markDirtyQuiet(); });
    const desc = $("automationDesc");
    if (desc) desc.addEventListener("input", () => { a.description = desc.value; markDirtyQuiet(); });
    const enabled = $("automationEnabled");
    if (enabled) enabled.addEventListener("change", () => {
      a.enabled = enabled.checked;
      refreshAutomationSchedule(a);
      markDirty();
      renderAutomationView();
      toast(a.enabled ? "Automation enabled" : "Automation paused", "ok", 1600);
    });
    const typeSelect = $("automationTriggerType");
    if (typeSelect) typeSelect.addEventListener("change", () => {
      a.trigger.type = typeSelect.value;
      if (a.trigger.type === "interval" && !a.trigger.everyMinutes) a.trigger.everyMinutes = 60;
      if ((a.trigger.type === "daily" || a.trigger.type === "weekly" || a.trigger.type === "monthly") && !a.trigger.time) a.trigger.time = "08:00";
      if (a.trigger.type === "monthly" && !a.trigger.day) a.trigger.day = 1;
      refreshAutomationSchedule(a);
      markDirty();
      renderAutomationView();
    });
    const every = $("automationEvery");
    if (every) every.addEventListener("change", () => { a.trigger.everyMinutes = clamp(Number(every.value) || 60, 5, 10080); refreshAutomationSchedule(a); markDirty(); updateAutomationScheduleLabel(a); });
    const monthDay = $("automationMonthDay");
    if (monthDay) monthDay.addEventListener("change", () => { a.trigger.day = clamp(Number(monthDay.value) || 1, 1, 28); refreshAutomationSchedule(a); markDirty(); updateAutomationScheduleLabel(a); });
    const time = $("automationTime");
    if (time) time.addEventListener("change", () => { a.trigger.time = time.value || "08:00"; refreshAutomationSchedule(a); markDirty(); updateAutomationScheduleLabel(a); });
    $$("[data-automation-day]").forEach((cb) => cb.addEventListener("change", () => {
      a.trigger.days = $$("[data-automation-day]:checked").map((x) => Number(x.dataset.automationDay));
      if (!a.trigger.days.length) a.trigger.days = [1, 2, 3, 4, 5];
      refreshAutomationSchedule(a); markDirty(); updateAutomationScheduleLabel(a);
    }));
    const run = $("automationRunNow");
    if (run) run.addEventListener("click", () => runAutomation(a, { manual: true }));
    const save = $("automationSaveBtn");
    if (save) save.addEventListener("click", () => { refreshAutomationSchedule(a); saveWithToast("Automation"); });
    const add = $("automationAddStep");
    if (add) add.addEventListener("click", () => openAddAutomationStepModal(a));
    const del = $("automationDelete");
    if (del) del.addEventListener("click", async () => {
      if (!(await confirmStudio({ title: "Delete automation?", message: "The runbook, logs and schedule will be removed. Exported files are kept.", confirmLabel: "Delete", danger: true }))) return;
      state.automations = state.automations.filter((x) => x.id !== a.id);
      runtime.activeAutomationId = state.automations[0] ? state.automations[0].id : null;
      renderAutomationView(); markDirty();
    });
    const aiBtn = $("automationAIBtn");
    if (aiBtn) aiBtn.addEventListener("click", () => openAutomationAIModal(a));
    $$("[data-step-target]").forEach((sel) => sel.addEventListener("change", () => {
      const idx = Number(sel.dataset.stepTarget);
      if (a.steps[idx]) { a.steps[idx].assetId = sel.value; if (a.steps[idx].type === "export_analysis" || a.steps[idx].type === "export_dashboard") a.steps[idx].format = a.steps[idx].format || "html"; markDirty(); }
    }));
    $$("[data-remove-step]").forEach((btn) => btn.addEventListener("click", () => {
      a.steps.splice(Number(btn.dataset.removeStep), 1); renderAutomationView(); markDirty();
    }));
  }
  function updateAutomationScheduleLabel(a) {
    const el = $("automationNextRunLabel");
    if (el) el.textContent = a.nextRun ? "Next " + fmtTime(a.nextRun) : (a.enabled ? "Next run pending" : "Not scheduled");
  }
  function openAddAutomationStepModal(a) {
    const modal = openModal({ title: "Add automation step", subtitle: "Steps run from top to bottom in the saved order.", wide: true });
    modal.body.innerHTML = `
      <div class="s-form-field"><label>Step type</label><select class="s-select" id="autoStepType">${Object.entries(AUTOMATION_STEPS).map(([v, d]) => '<option value="' + v + '">' + esc(d.label) + "</option>").join("")}</select></div>
      <div class="s-form-field" id="autoStepTargetWrap"><label>Target</label><select class="s-select" id="autoStepTarget"></select></div>
      <div class="s-form-field" id="autoStepFormatWrap"><label>Export format</label><select class="s-select" id="autoStepFormat"><option value="html">HTML (print-ready)</option><option value="markdown">Markdown</option><option value="csv">CSV</option></select></div>
      <div class="s-form-field" id="autoStepMessageWrap"><label id="autoStepMessageLabel">Notification</label><textarea id="autoStepMessage" placeholder="e.g. Weekly sales review is ready" style="min-height:62px"></textarea></div>
      <div class="modal-note">AI-driven create and analysis steps may incur DeepSeek usage. Exports are written to the workspace .kungfu-studio/exports folder.</div>
    `;
    function sync() {
      const type = $("autoStepType").value;
      const def = AUTOMATION_STEPS[type];
      $("autoStepTargetWrap").style.display = def.target === "none" ? "none" : "";
      $("autoStepTarget").innerHTML = targetOptions(def.target, "");
      $("autoStepFormatWrap").style.display = (type === "export_analysis" || type === "export_dashboard") ? "" : "none";
      const needsMessage = type === "notify" || !!def.brief;
      $("autoStepMessageWrap").style.display = needsMessage ? "" : "none";
      $("autoStepMessageLabel").textContent = type === "notify" ? "Notification" : "Analytical brief / prompt";
      $("autoStepMessage").placeholder = type === "notify" ? "e.g. Weekly sales review is ready" : "e.g. Compare revenue and order value by region, highlighting where to focus next quarter";
    }
    $("autoStepType").addEventListener("change", sync);
    sync();
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Add step", primary: true, icon: "plus", onClick: () => {
      const type = $("autoStepType").value;
      const def = AUTOMATION_STEPS[type];
      const assetId = def.target === "none" ? "" : $("autoStepTarget").value;
      if (def.target !== "none" && !assetId) { toast("Choose a target", "error"); return; }
      const step = { type, label: def.label, assetId: assetId || "", format: (type === "export_analysis" || type === "export_dashboard") ? $("autoStepFormat").value : "", message: (type === "notify" || def.brief) ? $("autoStepMessage").value.trim() : "" };
      if (def.brief && !step.message) { toast("Describe what the AI should create", "error"); return; }
      a.steps.push(step);
      modal.close();
      renderAutomationView();
      markDirty();
    } }]);
  }
  function openAutomationAIModal(existing) {
    const modal = openModal({ title: "Describe an automation", subtitle: "Turn a recurring business task into a schedule and an ordered runbook you can review.", wide: true });
    modal.body.innerHTML = `
      <div class="s-form-field"><label>Recurring task in plain language</label><textarea id="autoAIPrompt" placeholder="e.g. Every Monday at 8am, refresh the sales pivot, generate the executive analysis and export it as HTML, then notify me." style="min-height:100px"></textarea></div>
      <div class="s-form-row"><div class="s-form-field"><label>Model</label><select class="s-select" id="autoAIModel"><option value="deepseek">DeepSeek Flash</option><option value="deepseek-v4-pro">DeepSeek V4 Pro</option></select></div><div class="s-form-field"><label>Assets</label><input class="s-input" disabled value="${state.queries.length} queries · ${state.pivots.length} pivots · ${state.analyses.length} analyses" data-i18n-value="${state.queries.length} queries · ${state.pivots.length} pivots · ${state.analyses.length} analyses"></div></div>
      <div class="modal-note">Data Agent only schedules refresh, export, analysis and notification steps. Nothing is enabled until you switch it on.</div>
    `;
    setModalFoot(modal, [{ label: "Cancel", onClick: () => modal.close() }, { label: "Draft automation", primary: true, icon: "sparkle", onClick: async (btn) => {
      const prompt = $("autoAIPrompt").value.trim();
      if (!prompt) { $("autoAIPrompt").focus(); return; }
      btn.classList.add("loading"); btn.disabled = true;
      try {
        const context = buildAIBaseContext({ assets: listAssetsForAI(), automation: existing ? { name: existing.name, steps: existing.steps, trigger: existing.trigger } : null });
        const data = await aiTask("automation", prompt, context, { model: $("autoAIModel").value, silent: true });
        const plan = data.result;
        const automation = existing || newAutomation({ silent: true });
        automation.name = plan.name || automation.name;
        automation.description = plan.description || prompt;
        automation.trigger = plan.trigger || { type: "manual" };
        automation.steps = (plan.steps || []).map((step) => ({ type: step.type, label: step.label || (AUTOMATION_STEPS[step.type] || {}).label || step.type, assetId: step.assetId || suggestAssetForStep(step.type), format: step.format === "pdf" ? "html" : (step.format || ""), message: step.message || "" }));
        refreshAutomationSchedule(automation);
        modal.close();
        activateTab("automation");
        runtime.activeAutomationId = automation.id;
        renderAutomationView();
        markDirty();
        appendAIMessage("assistant", "Automation **" + automation.name + "** drafted with " + automation.steps.length + " steps · " + scheduleDescription(automation.trigger) + ". Review the targets, then enable it.", data);
        toast("Automation drafted — review before enabling", "ok", 4500);
      } catch (err) { toast(err.message, "error", 5500); }
      finally { btn.classList.remove("loading"); btn.disabled = false; }
    } }]);
    setTimeout(() => $("autoAIPrompt").focus(), 30);
  }
  function suggestAssetForStep(type) {
    if (type === "refresh_source" || type === "export_csv" || type === "create_pivot" || type === "create_chart" || type === "create_analysis") return state.queries[0] ? state.queries[0].id : "";
    if (type === "refresh_pivot") return state.pivots[0] ? state.pivots[0].id : "";
    if (type === "refresh_chart") return state.charts[0] ? state.charts[0].id : "";
    if (type === "run_analysis" || type === "export_analysis") return state.analyses[0] ? state.analyses[0].id : "";
    if (type === "export_dashboard") return state.dashboards[0] ? state.dashboards[0].id : "";
    if (type === "create_dashboard") return "";
    return "";
  }
  function applyAutomationFromAI(plan, data) {
    if (!plan) return;
    let automation = activeAutomation();
    if (!automation) automation = newAutomation({ silent: true });
    automation.name = plan.name || automation.name;
    automation.description = plan.description || automation.description;
    automation.trigger = plan.trigger || automation.trigger;
    automation.steps = (plan.steps || []).map((step) => ({ type: step.type, label: step.label || (AUTOMATION_STEPS[step.type] || {}).label || step.type, assetId: step.assetId || suggestAssetForStep(step.type), format: step.format === "pdf" ? "html" : (step.format || ""), message: step.message || "" }));
    refreshAutomationSchedule(automation);
    runtime.activeAutomationId = automation.id;
    activateTab("automation");
    renderAutomationView();
    markDirty();
    appendAIMessage("assistant", "Automation **" + automation.name + "** drafted · " + scheduleDescription(automation.trigger) + ". Enable it when the runbook looks right.", data || null);
  }
  function automationTargetExists(step) {
    if (!step.assetId) return !AUTOMATION_STEPS[step.type] || AUTOMATION_STEPS[step.type].target === "none";
    if (step.type === "refresh_source" || step.type === "create_pivot" || step.type === "create_chart" || step.type === "create_analysis") return !!queryById(step.assetId);
    if (step.type === "refresh_pivot") return !!pivotById(step.assetId);
    if (step.type === "refresh_chart") return !!chartById(step.assetId);
    if (step.type === "run_analysis" || step.type === "export_analysis") return !!analysisById(step.assetId);
    if (step.type === "export_dashboard") return !!dashboardById(step.assetId);
    if (step.type === "export_csv") return !!(queryById(step.assetId) || pivotById(step.assetId));
    return true;
  }
  async function runAutomation(automation, options) {
    const opts = options || {};
    if (!automation || runtime.runningAutomations.has(automation.id)) return;
    runtime.runningAutomations.add(automation.id);
    renderAutomationView();
    const startedAt = new Date().toISOString();
    automation.logs = automation.logs || [];
    automation.logs.push({ at: startedAt, status: "running", message: "Run started" + (opts.scheduled ? " on schedule" : " manually") });
    markDirtyQuiet();
    let failed = false;
    let lastMessage = "";
    for (const step of automation.steps || []) {
      try {
        if (!automationTargetExists(step)) throw new Error("Missing target for " + step.type + ". Choose an asset in the runbook.");
        const message = await executeAutomationStep(automation, step);
        lastMessage = message || (AUTOMATION_STEPS[step.type] || {}).label || step.type;
        automation.logs.push({ at: new Date().toISOString(), status: "ok", message: message || step.label });
      } catch (err) {
        failed = true;
        automation.logs.push({ at: new Date().toISOString(), status: "error", message: (step.label || step.type) + ": " + err.message });
        lastMessage = err.message;
        break;
      }
      markDirtyQuiet();
    }
    automation.lastRun = { at: new Date().toISOString(), status: failed ? "error" : "ok", message: lastMessage };
    automation.logs.push({ at: automation.lastRun.at, status: failed ? "error" : "ok", message: failed ? "Run failed: " + lastMessage : "Run completed · " + (automation.steps || []).length + " step" + ((automation.steps || []).length === 1 ? "" : "s") });
    automation.logs = automation.logs.slice(-80);
    automation.lastRunAt = automation.lastRun.at;
    automation.nextRun = automation.enabled ? computeNextRun(automation.trigger) : null;
    runtime.runningAutomations.delete(automation.id);
    renderAutomationView();
    setStudioStatus(failed ? "Automation failed" : "Automation completed", scheduleDescription(automation.trigger));
    markDirty();
    saveStudioState().catch(() => {});
    toast(failed ? "Automation failed: " + lastMessage : "Automation completed", failed ? "error" : "ok", failed ? 5000 : 2600);
    if (opts.scheduled && !failed) {
      try { if (window.Notification && Notification.permission === "granted") new Notification("Automation complete", { body: automation.name }); } catch (e) {}
    }
  }
  function buildDatasetAIContext(query, result, extra) {
    const source = query ? sourceForQuery(query) : activeSource();
    const schema = source ? runtime.schemas.get(source.id) : null;
    const tables = ((schema && schema.tables) || (source && source.tables) || []).slice(0, 30).map((t) => ({
      name: t.name, schema: t.schema, type: t.type,
      columns: (t.columns || []).slice(0, 80).map((c) => ({ name: c.name, type: c.type, pk: !!c.pk })),
    }));
    return Object.assign({
      source: source ? { name: source.name, kind: source.kind, dialect: source.dialect || kindLabel(source.kind) } : null,
      tables: tables,
      query: query ? { id: query.id, name: query.name, sql: query.sql } : null,
      result: result ? {
        columns: result.columns,
        columnTypes: result.columnTypes,
        rowCount: result.rowCount,
        sample: (result.rows || []).slice(0, 12),
        statistics: computeColumnStats(result),
      } : null,
      assets: listAssetsForAI(),
    }, extra || {});
  }
  async function automationCreatePivot(step) {
    const query = queryById(step.assetId) || latestQueryForSource(activeSource() ? activeSource().id : null);
    if (!query) throw new Error("No query dataset is available for the pivot");
    const result = await ensureDataset(query.id, true);
    const context = buildDatasetAIContext(query, result);
    const data = await aiTask("pivot", step.message || "Create a useful pivot table for this dataset.", context, { silent: true });
    const pivot = {
      id: uid("pivot"), name: data.result.name || ("Scheduled pivot " + dateStamp()), queryId: query.id,
      rows: [], columns: [], values: [], filters: [], numberFormat: "auto", showHeatmap: false,
      showTotals: false, sort: { by: "row", index: 0, dir: "asc" }, createdAt: new Date().toISOString(), automationId: step.automationId || "",
    };
    applyPivotConfig(pivot, data.result, result);
    state.pivots.push(pivot);
    const table = computePivotData(pivot);
    if (table) runtime.pivotCache.set(pivot.id, { table: table, builtAt: Date.now(), queryId: pivot.queryId });
    markDirty();
    updateTabBadges();
    return "Created pivot " + pivot.name;
  }
  async function automationCreateChart(step) {
    const query = queryById(step.assetId) || latestQueryForSource(activeSource() ? activeSource().id : null);
    if (!query) throw new Error("No query dataset is available for the chart");
    const result = await ensureDataset(query.id, true);
    const context = buildDatasetAIContext(query, result);
    const data = await aiTask("chart", step.message || "Choose the clearest chart for this dataset.", context, { silent: true });
    const chart = {
      id: uid("chart"), name: data.result.name || ("Scheduled chart " + dateStamp()), type: "bar", pivotId: "",
      queryId: query.id, measure: "", x: "", value: "", agg: "sum", series: "", title: "",
      showLegend: true, showLabels: false, stacked: false, createdAt: new Date().toISOString(), automationId: step.automationId || "",
    };
    applyChartConfigAsQuery(chart, data.result, query.id);
    state.charts.push(chart);
    markDirty();
    return "Created chart " + chart.name;
  }
  async function automationCreateDashboard(step) {
    const assets = listAssetsForAI();
    if (!state.pivots.length && !state.charts.length) throw new Error("Create a pivot or chart before creating a dashboard");
    const context = buildAIBaseContext({ assets: assets });
    const data = await aiTask("dashboard", step.message || "Arrange the available assets into an executive dashboard.", context, { silent: true });
    const result = data.result;
    if (!result.widgets || !result.widgets.length) throw new Error("Data Agent did not return usable dashboard widgets");
    const dash = {
      id: uid("dash"), name: result.name || ("Scheduled dashboard " + dateStamp()),
      description: result.description || "", widgets: [], createdAt: new Date().toISOString(),
      updatedAt: new Date().toISOString(), automationId: step.automationId || "",
      canvas: SL.normalizeCanvas(activeDashboard() ? activeDashboard().canvas : null),
    };
    const widgets = buildDashboardAIWidgets(dash, result);
    if (!widgets.length) throw new Error("No usable widgets remained for the dashboard");
    dash.widgets = widgets;
    const layoutCanvas = dashCanvas(dash);
    dashApplyTiles(dash, SL.settle(SL.autoArrange(dashTiles(dash), layoutCanvas.cols), null, layoutCanvas));
    state.dashboards.push(dash);
    markDirty();
    return "Created dashboard " + dash.name;
  }
  async function automationCreateAnalysis(step) {
    const query = queryById(step.assetId) || latestQueryForSource(activeSource() ? activeSource().id : null);
    if (!query) throw new Error("No query dataset is available for the analysis");
    const result = await ensureDataset(query.id, true);
    const goal = String(step.message || "").trim() || "Create a decision-ready analysis of this dataset.";
    const context = buildDatasetAIContext(query, result, { goal });
    const planData = await aiTask("analysis_plan", "Plan a scheduled analysis for this goal: " + goal, context, { silent: true });
    const plan = planData.result;
    const analysis = {
      id: uid("analysis"), name: plan.title || ("Scheduled analysis " + dateStamp()), goal,
      subtitle: plan.subtitle || "", queryId: query.id, sourceId: query.sourceId,
      templateId: "", model: $("aiModelSelect") ? $("aiModelSelect").value : "deepseek",
      sections: (plan.sections || []).slice(0, 7).map((s) => ({ id: uid("sec"), title: s.title, prompt: s.prompt, content: "", status: "idle" })),
      attachments: [], createdAt: new Date().toISOString(), updatedAt: new Date().toISOString(),
      automationId: step.automationId || "",
    };
    if (!analysis.sections.length) analysis.sections = fallbackAnalysisSections(goal);
    state.analyses.push(analysis);
    let drafted = 0;
    for (const section of analysis.sections) {
      const sectionContext = buildDatasetAIContext(query, result, {
        goal,
        analysis: { name: analysis.name, goal: goal },
        section: { title: section.title, prompt: section.prompt, index: analysis.sections.indexOf(section) },
        previousSections: analysis.sections.filter((s) => s.content).map((s) => ({ title: s.title, excerpt: s.content.slice(0, 600) })),
      });
      const data = await aiTask("analysis_section", "Write the section \"" + section.title + "\".\n\nSection brief: " + section.prompt, sectionContext, { silent: true });
      section.content = data.result.markdown || "";
      section.status = section.content ? "done" : "idle";
      section.updatedAt = new Date().toISOString();
      drafted++;
    }
    analysis.updatedAt = new Date().toISOString();
    markDirty();
    renderAnalysisView();
    return "Created analysis " + analysis.name + " (" + drafted + " sections)";
  }
  async function executeAutomationStep(automation, step) {
    if (step.type === "create_pivot") {
      step.automationId = automation.id;
      return automationCreatePivot(step);
    }
    if (step.type === "create_chart") {
      step.automationId = automation.id;
      return automationCreateChart(step);
    }
    if (step.type === "create_dashboard") {
      step.automationId = automation.id;
      return automationCreateDashboard(step);
    }
    if (step.type === "create_analysis") {
      step.automationId = automation.id;
      return automationCreateAnalysis(step);
    }
    if (step.type === "refresh_source") {
      const q = queryById(step.assetId);
      if (!q) throw new Error("Query not found");
      const result = await ensureDataset(q.id, true);
      return "Refreshed query " + q.name + " (" + (result.rowCount || 0) + " rows)";
    }
    if (step.type === "refresh_pivot") {
      const p = pivotById(step.assetId);
      if (!p) throw new Error("Pivot not found");
      await ensureDataset(p.queryId, true);
      const r = runtime.results.get(p.queryId);
      if (r && !p.rows.length && !p.values.length) autoConfigurePivot(p, r);
      const table = computePivotData(p);
      if (table) runtime.pivotCache.set(p.id, { table: table, builtAt: Date.now(), queryId: p.queryId });
      return "Refreshed pivot " + p.name + " (" + (table ? table.rows.length : 0) + " groups)";
    }
    if (step.type === "refresh_chart") {
      const c = chartById(step.assetId);
      if (!c) throw new Error("Chart not found");
      await loadChartData(c, { refresh: true });
      return "Refreshed chart " + c.name;
    }
    if (step.type === "run_analysis") {
      const analysis = analysisById(step.assetId);
      if (!analysis) throw new Error("Analysis not found");
      await ensureDataset(analysis.queryId, true).catch(() => null);
      const empty = (analysis.sections || []).filter((s) => !s.content);
      const sections = empty.length ? empty : analysis.sections;
      for (const section of sections) {
        await generateAnalysisSection(analysis, section, { showToast: false });
      }
      return "Generated " + sections.length + " analysis sections · " + analysis.name;
    }
    if (step.type === "export_csv") {
      let csv = "";
      let name = "export";
      const q = queryById(step.assetId);
      if (q) {
        const result = await ensureDataset(q.id, true, { limit: 2000, reason: "export" });
        csv = [result.columns, ...(result.rows || [])].map((row) => row.map(csvCell).join(",")).join("\r\n");
        name = q.name || "query";
        if (result.truncated) name += " (first " + (result.rows || []).length + " rows)";
      } else {
        const p = pivotById(step.assetId);
        if (!p) throw new Error("CSV target not found");
        const table = computePivotData(p);
        if (!table) throw new Error("Pivot has no data");
        csv = [[...table.rowFields, ...table.measureCols.map((m) => m.label)].map(csvCell).join(","), ...table.rows.map((r) => [...r.labels, ...r.cells].map(csvCell).join(","))].join("\r\n");
        name = p.name || "pivot";
      }
      const saved = await postJSON("/api/studio/export", { folder: runtime.folder, filename: (automation.name + "-" + name + "-" + dateStamp() + ".csv").replace(/[^\w.-]+/g, "_"), content: "\ufeff" + csv });
      return "Saved CSV · " + baseName(saved.path);
    }
    if (step.type === "export_analysis") {
      const analysis = analysisById(step.assetId);
      if (!analysis) throw new Error("Analysis not found");
      const format = step.format === "markdown" ? "md" : step.format === "pdf" ? "html" : "html";
      await ensureDataset(analysis.queryId, false).catch(() => null);
      const content = format === "md" ? analysisMarkdownExport(analysis) : analysisHTMLExport(analysis, false);
      const saved = await postJSON("/api/studio/export", { folder: runtime.folder, filename: (automation.name + "-" + analysis.name + "-" + dateStamp() + "." + format).replace(/[^\w.-]+/g, "_"), content });
      return "Saved analysis " + format.toUpperCase() + " · " + baseName(saved.path);
    }
    if (step.type === "export_dashboard") {
      const dash = dashboardById(step.assetId);
      if (!dash) throw new Error("Dashboard not found");
      const content = await buildDashboardSnapshotHTML(dash);
      const saved = await postJSON("/api/studio/export", { folder: runtime.folder, filename: (automation.name + "-" + dash.name + "-" + dateStamp() + ".html").replace(/[^\w.-]+/g, "_"), content });
      return "Saved dashboard HTML · " + baseName(saved.path);
    }
    if (step.type === "notify") {
      const message = step.message || step.label || "Automation completed";
      toast(message, "ok", 4200);
      return message;
    }
    throw new Error("Unsupported step: " + step.type);
  }
  function dateStamp() {
    const d = new Date();
    const pad = (n) => String(n).padStart(2, "0");
    return d.getFullYear() + pad(d.getMonth() + 1) + pad(d.getDate()) + "-" + pad(d.getHours()) + pad(d.getMinutes());
  }
  function initializeAutomationSchedules() {
    let changed = false;
    state.automations.forEach((a) => {
      if (!a.trigger) a.trigger = { type: "manual" };
      if (a.enabled && !a.nextRun) { a.nextRun = computeNextRun(a.trigger); changed = true; }
      if (!a.enabled) a.nextRun = null;
    });
    if (changed) markDirtyQuiet();
  }
  function checkAutomationSchedules() {
    if (!runtime.loaded) return;
    const now = Date.now();
    let changed = false;
    state.automations.forEach((a) => {
      if (!a.enabled || !a.trigger || a.trigger.type === "manual") return;
      if (!a.nextRun) {
        a.nextRun = computeNextRun(a.trigger);
        changed = true;
        return;
      }
      const due = new Date(a.nextRun).getTime();
      if (Number.isFinite(due) && due <= now && !runtime.runningAutomations.has(a.id)) {
        runAutomation(a, { scheduled: true });
      }
    });
    if (changed) markDirtyQuiet();
  }
  function bindAutomationEvents() {
    $("automationNewBtn").addEventListener("click", () => {
      const a = newAutomation({ silent: true });
      activateTab("automation");
      runtime.activeAutomationId = a.id;
      renderAutomationView();
      markDirty();
    });
    $("automationEmptyNew").addEventListener("click", () => { const a = newAutomation(); activateTab("automation"); renderAutomationView(); });
    $("automationEmptyAI").addEventListener("click", () => openAutomationAIModal(null));
    $("automationAIAllBtn").addEventListener("click", () => openAutomationAIModal(activeAutomation()));
    $("automationRefreshBtn").addEventListener("click", () => { checkAutomationSchedules(); renderAutomationView(); toast("Schedules checked", "ok", 1400); });
  }

  // ---------------------------------------------------------------------------
  // Final binding / boot
  // ---------------------------------------------------------------------------
  function bootStudio() {
    try {
      initStudio();
    } catch (err) {
      console.error("Data Studio failed to initialize", err);
    }
    // Load the saved workspace at app start so schedules keep running while the app is open,
    // even when the user never opens Data Studio during this session. Quiet mode hydrates the
    // data and schedules without rendering/querying hidden views.
    loadWorkspaceState(false, { quiet: true }).catch(() => {});
  }
  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", bootStudio);
  } else {
    bootStudio();
  }

})();
