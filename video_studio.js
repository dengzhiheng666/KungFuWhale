/* Kung Fu Whale — Video Studio client (vanilla JS, no build step). */
(function () {
  "use strict";

  const S = {
    open: false, boot: null, project: null, voices: null, caps: null, regions: null,
    tab: "produce", audioSub: "cast", agentView: "chat", agentChatTab: "conversation", agentSearch: "", productionPromptDraft: null,
    editingMessageId: null, editingPromptDraft: "", trash: [],
    selectedClipId: null, selectedClipIds: [], clipboard: null, selectedSceneId: null, playhead: 0, playing: false,
    _drag: null, _justDragged: false,
    modal: null, chatDraft: "", composerChips: [], chatBusy: false, planBusy: false,
    exporting: false, subBusy: false, platformBusy: false, taskBusy: "", pollTimer: null, raf: null, lastTs: 0, finishBusy: false,
    contextMenu: null,
    uploadIntent: null, _lastChatCount: 0, _pendingScrollProposals: false, _followupBusy: false, _followupTried: "",
    _settingsBalances: {}, _directorCollapsed: false, _projectSidebarCollapsed: false, _templates: [],
    _sideWidth: 0, _directorWidth: 0, _previewWidth: 0,
    promptConsult: null, promptConsultDraft: "", promptDraft: null, consultBusy: false, _consultReturnProjectId: null, _consultScroll: false,
    consultAnswers: {}, consultCustomIndex: -1, consultCustomText: "", _consultFocusCustom: false, consultPlanModel: "flash",
    revisionSelections: {}, revisionCustom: {}, revisionKeep: "",
    revisionBaselinePrompt: "", revisionCandidatePrompt: "", revisionBlocks: [], revisionDecisions: {}, revisionDirty: false,
    sceneReviewChoices: {}, sceneReviewNotes: {},
    lookbook: null, lookbookSelectedId: null,
  };
  let root = null;
  let initialized = false;
  let previewResizeObserver = null;

  const ICONS = {
    film: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M7 5v14M17 5v14M3 9h4M3 15h4M17 9h4M17 15h4"/><path d="m10 9 5 3-5 3z" fill="currentColor" stroke="none"/></svg>',
    plus: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M12 5v14M5 12h14"/></svg>',
    settings: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M12 15.2a3.2 3.2 0 1 0 0-6.4 3.2 3.2 0 0 0 0 6.4Z"/><path d="M19.4 15a1.65 1.65 0 0 0 .33 1.82l.06.06a2 2 0 1 1-2.83 2.83l-.06-.06a1.65 1.65 0 0 0-1.82-.33 1.65 1.65 0 0 0-1 1.51V21a2 2 0 1 1-4 0v-.09a1.65 1.65 0 0 0-1.08-1.51 1.65 1.65 0 0 0-1.82.33l-.06.06a2 2 0 1 1-2.83-2.83l.06-.06A1.65 1.65 0 0 0 4.6 15a1.65 1.65 0 0 0-1.51-1H3a2 2 0 1 1 0-4h.09A1.65 1.65 0 0 0 4.6 8.92a1.65 1.65 0 0 0-.33-1.82l-.06-.06a2 2 0 1 1 2.83-2.83l.06.06A1.65 1.65 0 0 0 8.92 4.6H9A1.65 1.65 0 0 0 10 3.09V3a2 2 0 1 1 4 0v.09a1.65 1.65 0 0 0 1 1.51 1.65 1.65 0 0 0 1.82-.33l.06-.06a2 2 0 1 1 2.83 2.83l-.06.06a1.65 1.65 0 0 0-.33 1.82V9c.14.61.66 1.06 1.28 1.09H21a2 2 0 1 1 0 4h-.09a1.65 1.65 0 0 0-1.51 1Z"/></svg>',
    close: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="m6 6 12 12M18 6 6 18"/></svg>',
    play: '<svg viewBox="0 0 24 24" fill="currentColor" stroke="none"><path d="M7 4.8v14.4a1 1 0 0 0 1.53.85l11-7.2a1 1 0 0 0 0-1.7l-11-7.2A1 1 0 0 0 7 4.8Z"/></svg>',
    pause: '<svg viewBox="0 0 24 24" fill="currentColor" stroke="none"><rect x="6" y="4.5" width="4.4" height="15" rx="1.2"/><rect x="13.6" y="4.5" width="4.4" height="15" rx="1.2"/></svg>',
    undo: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M9 7 4 12l5 5"/><path d="M4 12h10a6 6 0 0 1 6 6"/></svg>',
    download: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 3v12m0 0 4-4m-4 4-4-4M4 19h16"/></svg>',
    chat: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M20 11.5a7.5 7.5 0 0 1-7.5 7.5H8l-4 2 .8-4.4A7.5 7.5 0 1 1 20 11.5Z"/></svg>',
    scissors: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="6" r="2.7"/><circle cx="6" cy="18" r="2.7"/><path d="m8.3 7.8 11.2 9.7M8.3 16.2 19.5 6.5"/></svg>',
    trash: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 7h16M9 7V4h6v3m-8 0 1 13h8l1-13M10 11v5M14 11v5"/></svg>',
    copy: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="8" y="8" width="11" height="11" rx="2"/><path d="M16 8V5a2 2 0 0 0-2-2H5a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h3"/></svg>',
    upload: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M12 16V5m0 0L8 9m4-4 4 4M4 19h16"/></svg>',
    spark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3 1.6 5.1L19 10l-5.4 1.9L12 17l-1.6-5.1L5 10l5.4-1.9L12 3Zm7 11 .7 2.3L22 17l-2.3.7L19 20l-.7-2.3L16 17l2.3-.7L19 14ZM5 14l.7 2.3L8 17l-2.3.7L5 20l-.7-2.3L2 17l2.3-.7L5 14Z"/></svg>',
    history: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M3.5 12a8.5 8.5 0 1 0 2.7-6.2"/><path d="M3.5 4.5v5h5"/><path d="M12 7.5v5l3.2 1.9"/></svg>',
    monitor: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="4" width="18" height="13" rx="2"/><path d="M7 20h10M12 17v3M6 12h2.7l2-5 3 8 1.8-3H18"/></svg>',
    edit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"><path d="M4 20h4l11-11a2.2 2.2 0 0 0-3.1-3.1L5 17v3Z"/><path d="m13.8 7 3.2 3.2"/></svg>',
    chevron: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m9 6 6 6-6 6"/></svg>',
  };

  function icon(name) { return `<span class="vs-icon" aria-hidden="true">${ICONS[name] || ""}</span>`; }
  function isZh() { return S.lang === "zh"; }
  function L(en, zh) { return isZh() ? zh : en; }
  function esc(v) {
    return String(v == null ? "" : v).replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  }
  function escAttr(v) { return esc(v).replace(/\n/g, "&#10;"); }
  function loc(value) {
    if (value && typeof value === "object" && !Array.isArray(value) && ("en" in value || "zh" in value)) {
      return String(value[isZh() ? "zh" : "en"] || value.en || value.zh || "");
    }
    return String(value == null ? "" : value);
  }
  function clone(v) { return JSON.parse(JSON.stringify(v)); }
  function pct(n) { return Math.max(0, Math.min(100, Number(n) || 0)) + "%"; }
  function clamp(n, a, b) { return Math.max(a, Math.min(b, n)); }
  function fmtNum(n, d = 2) { const v = Number(n); return Number.isFinite(v) ? v.toFixed(d).replace(/\.?0+$/, m => m.includes(".") ? "" : m) : "—"; }
  function fmtBytes(n) { const v = Number(n) || 0; if (v < 1024) return v + " B"; if (v < 1048576) return (v / 1024).toFixed(1) + " KB"; return (v / 1048576).toFixed(2) + " MB"; }
  function clock(sec, tenths = false) {
    const t = Math.max(0, Number(sec) || 0);
    const m = Math.floor(t / 60), s = Math.floor(t % 60), f = Math.floor((t - Math.floor(t)) * 10);
    return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}${tenths ? "." + f : ""}`;
  }
  function fmtDate(iso) {
    if (!iso) return "";
    const d = new Date(iso);
    if (isNaN(d.getTime())) return String(iso).slice(0, 16).replace("T", " ");
    return d.toLocaleString(isZh() ? "zh-CN" : "en-US", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
  }
  function money(cost) {
    if (!cost || cost.amount == null) return "—";
    if (Number(cost.amount) === 0) return L("Free", "免费");
    const amount = Number(cost.amount);
    const sym = cost.symbol || (cost.currency === "CNY" ? "¥" : "$");
    const digits = amount < 0.1 ? 3 : 2;
    return sym + amount.toFixed(digits);
  }
  function regionLabel(id) { return id === "us" ? L("US / Global", "US / 国际版") : L("CN / China", "CN / 中国版"); }
  function regionBadge(id) { return `<span class="vs-badge ${id === "cn" ? "green" : "blue"}">${esc((id || "cn").toUpperCase())}</span>`; }
  function subjectName(id) {
    const map = { chinese: L("Chinese", "语文"), english: L("English", "英语"), math: L("Math", "数学"), science: L("Science", "科学"), general: L("General", "通用") };
    return map[id] || id || "—";
  }
  function planStatusLabel(s) {
    const map = { draft: L("Draft plan", "草案"), approved: L("Plan approved", "方案已批准") };
    return map[s] || s || L("Draft plan", "草案");
  }
  function statusLabel(s) {
    const map = { pending: L("Needs approval", "等待批准"), running: L("Running", "生成中"), queued: L("Queued", "排队中"),
      succeeded: L("Done", "已完成"), failed: L("Failed", "失败"), dismissed: L("Dismissed", "已忽略"),
      stale: L("Stale", "已失效"), cancelled: L("Cancelled", "已取消") };
    return map[s] || s;
  }
  function badgeForStatus(s) {
    const cls = s === "pending" ? "warn" : s === "running" || s === "queued" ? "green" : s === "failed" || s === "stale" ? "red" : "";
    return `<span class="vs-badge ${cls}">${esc(statusLabel(s))}</span>`;
  }
  function toast(message, kind = "") {
    let host = document.getElementById("vsToasts");
    if (!host) {
      host = document.createElement("div"); host.id = "vsToasts"; host.className = "vs-toast-host";
      document.body.appendChild(host);
    }
    const el = document.createElement("div"); el.className = "vs-toast " + (kind || ""); el.textContent = message;
    host.appendChild(el);
    setTimeout(() => { el.style.opacity = "0"; el.style.transform = "translateY(4px)"; el.style.transition = "all .2s ease"; }, 3400);
    setTimeout(() => el.remove(), 3800);
  }

  async function api(path, opts = {}) {
    const init = { method: opts.method || (opts.body !== undefined ? "POST" : "GET"), headers: {} };
    if (opts.body !== undefined) { init.headers["Content-Type"] = "application/json"; init.body = JSON.stringify(opts.body); }
    let res;
    try { res = await fetch(path, init); }
    catch (err) { const e = new Error(L("Could not reach Kung Fu Whale. Is the local server running?", "无法连接武鲸本地服务。")); e.kind = "network"; throw e; }
    let data = {};
    try { data = await res.json(); } catch (err) { data = {}; }
    if (!res.ok || data.ok === false) {
      const e = new Error(data.error || (L("Request failed", "请求失败") + " (" + res.status + ")")); e.kind = data.kind || "error"; e.status = res.status; throw e;
    }
    return data;
  }
  async function uploadRaw(projectId, kind, file) {
    const url = `/api/video/upload?project_id=${encodeURIComponent(projectId)}&kind=${encodeURIComponent(kind)}&name=${encodeURIComponent(file.name)}`;
    let res;
    try { res = await fetch(url, { method: "POST", headers: { "Content-Type": file.type || "application/octet-stream", "X-Filename": encodeURIComponent(file.name) }, body: file }); }
    catch (err) { throw new Error(L("Upload failed: could not reach the local server.", "上传失败：无法连接本地服务。")); }
    let data = {}; try { data = await res.json(); } catch (err) {}
    if (!res.ok || data.ok === false) { const e = new Error(data.error || L("Upload failed.", "上传失败。")); e.kind = data.kind; throw e; }
    return data;
  }
  function applyState(data, opts = {}) {
    if (!data) return;
    if (data.project) S.project = data.project;
    if (data.voices) S.voices = data.voices;
    if (data.capabilities) S.caps = data.capabilities;
    if (data.regions) { S.regions = data.regions; if (S.boot) S.boot.regions = data.regions; }
    if (data.manim) { S.manim = data.manim; if (S.boot) S.boot.manim = data.manim; }
    if (data.lookbook) S.lookbook = data.lookbook;
    if (Array.isArray(data.trash)) { S.trash = data.trash; if (S.boot) S.boot.trash = data.trash; }
    if (opts.template) S._templates = null;
    normalizeSelection();
  }
  function normalizeSelection() {
    const p = S.project; if (!p) { S.selectedClipId = null; S.selectedClipIds = []; S.selectedSceneId = null; S.playhead = 0; return; }
    const clips = allClips();
    if (S.selectedClipId && !clips.some(c => c.id === S.selectedClipId)) S.selectedClipId = null;
    S.selectedClipIds = (S.selectedClipIds || []).filter(id => clips.some(c => c.id === id));
    if (S.selectedClipId && !S.selectedClipIds.includes(S.selectedClipId)) S.selectedClipIds = [S.selectedClipId];
    if (!S.selectedClipId && S.selectedClipIds.length) S.selectedClipId = S.selectedClipIds[S.selectedClipIds.length - 1];
    const scenes = p.plan?.scenes || [];
    if (S.selectedSceneId && !scenes.some(s => s.id === S.selectedSceneId)) S.selectedSceneId = null;
    S.playhead = Math.max(0, Math.min(timelineDuration(), Number(S.playhead) || 0));
  }
  function bootTemplates() { return []; /* template presets were removed from the product */ }
  function capsFor(region) {
    return (S.caps && S.project && S.project.region === region) ? S.caps : (S.boot?.capabilities?.[region] || S.caps || null);
  }
  function regionInfo(id) { return (S.regions || S.boot?.regions || []).find(r => r.id === id) || null; }
  function projectSummary(id) {
    return (S.boot?.projects || []).find(p => p.id === id) || (S.project && S.project.id === id ? { ...S.project, topic: S.project.brief?.topic } : null);
  }
  function findClip(id) {
    if (!S.project || !id) return null;
    for (const t of S.project.timeline?.tracks || []) for (const c of t.clips || []) if (c.id === id) return { track: t, clip: c };
    return null;
  }
  function allClips() { const out = []; for (const t of S.project?.timeline?.tracks || []) for (const c of t.clips || []) out.push({ ...c, _trackId: t.id, _trackType: t.type }); return out; }
  function findAsset(id) { return (S.project?.assets || []).find(a => a.id === id) || null; }
  function findScene(id) { return (S.project?.plan?.scenes || []).find(s => s.id === id) || null; }
  function findCast(id) { return (S.project?.plan?.cast || []).find(c => c.id === id) || null; }
  function manimRuntime() { return S.manim || S.boot?.manim || {}; }
  function sceneUsesManim(s) {
    if (!s) return false;
    const mode = String(s.visual_mode || "").toLowerCase();
    if (mode === "manim") return true;
    if (mode === "generated") return false;
    return !!(s.manim && Array.isArray(s.manim.beats) && s.manim.beats.length);
  }
  function sceneManimReady(s) { return !!(s && s.manim_render && s.manim_render.asset_id); }
  function manimHasBeats(s) { return !!(s && s.manim && Array.isArray(s.manim.beats) && s.manim.beats.length); }
  function sceneUsesHtml(s) {
    if (!s) return false;
    return String(s.visual_mode || "").toLowerCase() === "html" && !!(s.html && Array.isArray(s.html.beats));
  }
  function sceneHtmlReady(s) { return !!(s && s.html_render && s.html_render.asset_id); }
  function htmlHasBeats(s) { return !!(s && s.html && Array.isArray(s.html.beats) && s.html.beats.length); }
  function htmlKindLabel(kind) {
    const map = { title: L("title card", "标题卡"), kinetic: L("kinetic type", "动态字"), cards: L("key-point cards", "要点卡片"), stats: L("stats", "数据指标"), steps: L("steps", "步骤"), compare: L("compare", "对比"), bars: L("bar chart", "柱状图"), timeline: L("timeline", "时间线"), quote: L("quote", "引言"), bullets: L("bullets", "要点"), custom_html: L("custom HTML", "自定义 HTML") };
    return map[kind] || kind || "HTML";
  }
  function manimThemeLabel(id) {
    const map = { midnight: L("Midnight Lab", "午夜实验室"), paper: L("Paper & Ink", "纸墨"), chalk: L("Chalkboard", "绿黑板"), ocean: L("Ocean Glass", "海洋玻璃") };
    return map[id] || id || "midnight";
  }
  function manimKindLabel(kind) {
    const map = { title: L("title", "标题"), formula: L("formula", "公式"), steps: L("steps", "推导"), character: L("character", "字形"), evolution: L("evolution", "演变"), glyph_evolution: L("glyph evolution", "字形演变"), word: L("word roots", "词根"), plot: L("graph", "图像"), compare: L("comparison", "对照"), bullets: L("key points", "要点"), timeline: L("timeline", "时间线"), flow: L("flow", "流程") };
    return map[kind] || kind || "?";
  }
  function manimBeatPreview(b) {
    if (!b || typeof b !== "object") return "";
    let value = "";
    if (b.kind === "title") value = b.text || b.title || "";
    else if (b.kind === "formula") value = b.heading || b.label || b.tex || "";
    else if (b.kind === "steps") value = (b.heading || L("Step-by-step", "分步推导")) + " · " + (b.steps?.length || 0) + " " + L("steps", "步");
    else if (b.kind === "character") value = (b.heading ? b.heading + " · " : "") + (b.glyph || "") + (b.parts?.length ? " = " + b.parts.map(p => p.glyph || "").join(" + ") : "");
    else if (b.kind === "evolution") value = (b.heading ? b.heading + " · " : "") + (b.stages || []).map(st => `${st.glyph || ""} (${st.label || ""})`).join(" → ");
    else if (b.kind === "glyph_evolution") value = (b.heading ? b.heading + " · " : "") + (b.stages || []).map(st => st.label || st.glyph || st.image || "").join(" → ");
    else if (b.kind === "word") value = (b.heading ? b.heading + " · " : "") + (b.word || "");
    else if (b.kind === "plot") value = (b.heading ? b.heading + " · " : "") + "y = " + (b.function || "f(x)");
    else if (b.kind === "compare") value = (b.heading ? b.heading + " · " : "") + `${b.left?.title || "A"} ↔ ${b.right?.title || "B"}`;
    else if (b.kind === "bullets") value = b.heading || (b.items || []).map(x => x.text || x).join(" · ");
    else if (b.kind === "timeline") value = b.heading || (b.events || []).map(ev => ev.title || ev.label || "").join(" → ");
    else if (b.kind === "flow") value = b.heading || (b.nodes || []).map(nd => nd.label || "").join(" → ");
    value = String(value || "").replace(/\s+/g, " ").trim();
    return value.length > 96 ? value.slice(0, 95) + "…" : value;
  }
  function timelineDuration() {
    const p = S.project; if (!p) return 10;
    let mx = Number(p.plan?.duration_sec) || 0;
    for (const t of p.timeline?.tracks || []) for (const c of t.clips || []) mx = Math.max(mx, (Number(c.start) || 0) + (Number(c.duration) || 0));
    return Math.max(5, Math.ceil(mx * 10) / 10);
  }
  function timelineHasAudibleAudio(p = S.project) {
    if (!p) return false;
    for (const tr of p.timeline?.tracks || []) {
      if (tr.type !== "audio" && tr.type !== "video") continue;
      if (tr.muted || tr.hidden) continue;
      for (const c of tr.clips || []) {
        if (c.muted || !(Number(c.duration) > 0)) continue;
        const vol = c.volume == null ? 1 : Number(c.volume);
        if (!(vol > 0)) continue;
        const a = findAsset(c.asset_id); if (!a) continue;
        if (tr.type === "audio" && a.kind === "audio") return true;
        if (tr.type === "video" && a.has_audio) return true;
      }
    }
    return false;
  }
  function missingNarrationCount(p = S.project) {
    let n = 0;
    for (const s of p?.plan?.scenes || []) for (const line of s.lines || []) {
      const a = line.audio_asset_id ? findAsset(line.audio_asset_id) : null;
      if (!a || a.kind !== "audio") n++;
    }
    return n;
  }
  function playbackEnd() {
    const p = S.project; if (!p) return 0;
    let mx = 0;
    for (const t of p.timeline?.tracks || []) for (const c of t.clips || []) mx = Math.max(mx, (Number(c.start) || 0) + (Number(c.duration) || 0));
    return mx;
  }
  function voiceName(id) {
    const sys = (S.voices?.system || []).concat(S.boot?.voices?.system || []);
    const cloned = (S.voices?.cloned || []).concat(S.boot?.voices?.cloned || []);
    const hit = sys.find(v => v.id === id) || cloned.find(v => v.provider_voice_id === id);
    return hit ? (hit.name || hit.provider_voice_id || hit.id) : (id || "");
  }
  function allSystemVoices() {
    const seen = new Set(), out = [];
    for (const v of [...(S.voices?.system || []), ...(S.boot?.voices?.system || [])]) if (!seen.has(v.id)) { seen.add(v.id); out.push(v); }
    return out;
  }
  function activeVoiceChips() {
    return `<span class="vs-chip">${esc(L("Voice library", "声音库"))} · ${allSystemVoices().length + (S.voices?.cloned || []).length}</span>`;
  }
  function activeProposals() {
    const ps = S.project?.proposals || [];
    return ps.filter(p => p.status === "pending" || p.status === "running" || (p.status === "failed") || (p.status === "succeeded" && p.result?.pending_take))
      .sort((a, b) => String(a.created_at || "").localeCompare(String(b.created_at || "")));
  }
  function signatureOf(p) {
    if (!p) return "";
    return JSON.stringify([
      (p.jobs || []).map(j => {
        const sig = [j.id, j.status, j.provider_status || ""];
        if (Array.isArray(j.items)) sig.push(j.items.map(i => `${i.status}:${i.asset_id || ""}`).join(","));
        return sig;
      }),
      (p.proposals || []).map(x => [x.id, x.status, !!(x.result && x.result.pending_take)]),
      (p.versions || []).length, (p.chat || []).length, (p.accounting || []).length,
      (p.assets || []).length, (p.scenes || []).length,
      p.plan_status || "", !!p._needs_auto_reexport, !!p._auto_advance_running,
      p.quality_review ? [p.quality_review.status || "", p.quality_review.round || 0,
        p.quality_review.frames_checked || 0, p.quality_review.frames_total || 0,
        p.quality_review.batches_done || 0, p.quality_review.batches_total || 0,
        p.quality_review.updated_at || "", p.quality_review.error || "",
        (p.quality_review.issues || []).map(i => i.status || "").join(","),
        (p.quality_review.repairs || []).length] : null,
      (p.agent?.active_session_id || ""),
      (p.agent?.sessions || []).map(s => [s.id, s.title, s.updated_at || "", (s.messages || []).length,
        (s.runs || []).map(r => [r.id, r.status, r.updated_at || "", (r.steps || []).length, (r.steps || []).map(st => st.status || "").join("")]).join("|"),
        (s.restore_points || []).length]),
    ]);
  }

  // ---------------------------------------------------------------------
  // Top-level render
  // ---------------------------------------------------------------------
  function ensureRoot() {
    if (root) return root;
    root = document.createElement("section");
    root.id = "videoStudio"; root.className = "vs-shell"; root.hidden = true;
    root.setAttribute("aria-label", "Video Studio");
    document.body.appendChild(root);
    return root;
  }
  function renderContextMenu() {
    const m = S.contextMenu; if (!m) return "";
    const x = Number(m.x) || 0, y = Number(m.y) || 0;
    const mi = (action, label, extra = "", cls = "") => `<button type="button" role="menuitem" class="${cls}" data-action="${action}" ${extra}><span></span>${label}</button>`;
    if (m.type === "clip") {
      const f = findClip(m.clipId); if (!f) return "";
      const c = f.clip, tr = f.track, isTitle = tr.type === "title", isAudio = tr.type === "audio", isVoice = tr.id === "voice", isVideo = c.asset_kind === "video";
      const inside = S.playhead > Number(c.start) + 0.001 && S.playhead < Number(c.start) + Number(c.duration) - 0.001;
      const data = `data-clip="${esc(c.id)}" data-track="${esc(tr.id)}"`;
      const out = [];
      out.push(`<div class="vs-context-title">${esc(c.name || "Clip")}${(S.selectedClipIds || []).length > 1 && S.selectedClipIds.includes(c.id) ? ` · ${S.selectedClipIds.length} ${L("selected", "项已选")}` : ""}</div>`);
      if (inside) out.push(mi("menu-split", L("Split at playhead", "在播放头分割"), data));
      out.push(mi("menu-duplicate", L("Duplicate", "复制一份"), data));
      if (!isTitle) { out.push(mi("clip-copy", L("Copy", "复制") + " · Ctrl+C", data)); out.push(mi("clip-cut", L("Cut", "剪切") + " · Ctrl+X", data)); }
      out.push(mi("menu-delete", L("Delete", "删除") + " · Del", data, "danger"));
      out.push(mi("menu-ripple-delete", L("Ripple delete (close gap)", "波纹删除（自动补位）"), data, "danger"));
      out.push('<div class="vs-context-sep"></div>');
      if (isVoice) out.push(mi("change-voice", L("🎙 Change voice / tune…", "🎙 换声音 / 调音…"), data));
      if (isAudio) out.push(mi("menu-toggle-mute", c.muted ? L("Unmute clip", "取消静音") : L("Mute clip", "静音"), data));
      if (!isTitle) {
        out.push(mi("menu-fade-in", `${L("Fade in", "淡入")} ${c.fade_in > 0 ? "✓" : "+0.3s"}`, data));
        out.push(mi("menu-fade-out", `${L("Fade out", "淡出")} ${c.fade_out > 0 ? "✓" : "+0.3s"}`, data));
      }
      if (!isTitle && !isAudio || (c.asset_kind === "video")) {
        out.push(mi("menu-slide-in", `${L("Slide transition", "滑入转场")} ${c.transition_in === "slide" ? "✓" : ""}`, data));
        if (isVideo) out.push(mi("menu-freeze", `${L("Freeze frame at playhead", "在播放头定格画面")} ${c.freeze_at != null ? "↺" : ""}`, data));
        out.push(mi("menu-toggle-pip", `${L("Picture-in-picture", "画中画")} ${c.pip ? "✓" : ""}`, data));
        out.push(mi("menu-replace-open", L("Replace media…", "更换素材…"), data));
      }
      out.push('<div class="vs-context-sep"></div>');
      if (!isTitle) out.push(mi("open-clip-settings", L("⚙ Clip settings…", "⚙ 片段高级设置…"), data));
      return `<div class="vs-context-menu vs-edit-menu" role="menu" style="left:${x}px;top:${y}px">${out.join("")}</div>`;
    }
    if (m.type === "track") {
      const tr = (S.project?.timeline?.tracks || []).find(t => t.id === m.trackId); if (!tr) return "";
      const data = `data-track="${esc(tr.id)}"`;
      const out = [`<div class="vs-context-title">${L("Track", "轨道")} · ${esc(loc(tr.name) || tr.id)}</div>`];
      out.push(mi("track-rename-open", L("Rename track…", "重命名轨道…"), data));
      out.push(mi("track-toggle-lock", tr.locked ? L("Unlock track", "解锁轨道") : L("Lock track", "锁定轨道"), data));
      out.push(mi("track-toggle-hidden", tr.hidden ? L("Show track", "显示轨道") : L("Hide track", "隐藏轨道"), data));
      if (tr.type === "audio") out.push(mi("track-toggle-mute", tr.muted ? L("Unmute track", "取消轨道静音") : L("Mute track", "轨道静音"), data));
      out.push('<div class="vs-context-sep"></div>');
      out.push(mi("track-move-up", "↑ " + L("Move track up", "轨道上移"), data));
      out.push(mi("track-move-down", "↓ " + L("Move track down", "轨道下移"), data));
      out.push(mi("track-close-gaps", L("Close gaps on this track", "消除此轨道空隙"), data));
      return `<div class="vs-context-menu vs-edit-menu" role="menu" style="left:${x}px;top:${y}px">${out.join("")}</div>`;
    }
    const p = projectSummary(m.projectId); if (!p) return "";
    return `<div class="vs-context-menu" role="menu" style="left:${x}px;top:${y}px">
      <div class="vs-context-title">${esc(p.name || p.topic || L("Untitled project", "未命名项目"))}</div>
      <button type="button" role="menuitem" data-action="ctx-open" data-id="${esc(p.id)}"><span>↗</span>${L("Open project", "打开项目")}</button>
      <button type="button" role="menuitem" data-action="ctx-new-chat" data-id="${esc(p.id)}"><span>＋</span>${L("New chat in project", "在项目中新建对话")}</button>
      <button type="button" role="menuitem" data-action="ctx-rename" data-id="${esc(p.id)}"><span>✎</span>${L("Rename…", "重命名…")}</button>
      <button type="button" role="menuitem" data-action="ctx-open-folder" data-id="${esc(p.id)}"><span>📂</span>${L("Open containing folder", "打开所在文件夹")}</button>
      <button type="button" role="menuitem" data-action="ctx-move-folder" data-id="${esc(p.id)}"><span>⇄</span>${L("Move folder location…", "转移文件夹位置…")}</button>
      <div class="vs-context-sep"></div>
      <button type="button" role="menuitem" class="danger" data-action="ctx-trash" data-id="${esc(p.id)}"><span>⌫</span>${L("Move to Trash", "移到回收站")}</button>
    </div>`;
  }
  function promptTextBlocks(text) {
    let t = String(text || "").replace(/\r\n?/g, "\n").trim();
    if (!t) return [];
    let parts = t.split(/\n\s*\n/).map(x => x.trim()).filter(Boolean);
    if (parts.length <= 1) {
      const lines = t.split("\n").map(x => x.trim()).filter(Boolean);
      if (lines.length > 1) return lines;
    }
    return parts;
  }
  function promptDiffBlocks(oldText, newText) {
    const a = promptTextBlocks(oldText), b = promptTextBlocks(newText);
    const n = a.length, m = b.length;
    const dp = Array.from({ length: n + 1 }, () => new Array(m + 1).fill(0));
    for (let i = n - 1; i >= 0; i--) for (let j = m - 1; j >= 0; j--) dp[i][j] = a[i] === b[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
    let i = 0, j = 0, seq = 0, oldLines = [], newLines = [], blocks = [];
    const flush = () => {
      if (!oldLines.length && !newLines.length) return;
      const type = oldLines.length && newLines.length ? "change" : (oldLines.length ? "delete" : "add");
      blocks.push({ id: `diff_${seq++}`, type, old: oldLines.slice(), new: newLines.slice() });
      oldLines = []; newLines = [];
    };
    while (i < n || j < m) {
      if (i < n && j < m && a[i] === b[j]) { flush(); blocks.push({ id: `same_${seq++}`, type: "same", text: a[i] }); i++; j++; }
      else if (j < m && (i >= n || dp[i][j + 1] >= dp[i + 1][j])) { newLines.push(b[j]); j++; }
      else { oldLines.push(a[i]); i++; }
    }
    flush(); return blocks;
  }
  function revisionChangedBlocks() { return (S.revisionBlocks || []).filter(b => b.type !== "same"); }
  function revisionPendingCount() { return revisionChangedBlocks().filter(b => !(S.revisionDecisions || {})[b.id]).length; }
  function revisionMergedPrompt() {
    const blocks = S.revisionBlocks || [];
    if (!blocks.length) return String(S.revisionCandidatePrompt || S.promptDraft?.prompt || "");
    const out = [];
    for (const b of blocks) {
      if (b.type === "same") { out.push(b.text); continue; }
      const dec = (S.revisionDecisions || {})[b.id];
      const lines = dec === "reject" ? (b.old || []) : (b.new || []);
      if (lines.length) out.push(lines.join("\n").trim());
    }
    return out.join("\n\n");
  }
  function promptDiffTokens(text) {
    const m = String(text || "").match(/[\u3400-\u9fff]|[A-Za-z0-9_]+|[^\S\n]+|\n+|[^\s]/gu);
    return m || [];
  }
  function promptTokenDiff(oldText, newText) {
    const a = promptDiffTokens(oldText), b = promptDiffTokens(newText);
    const n = a.length, m = b.length;
    // Keep the common prefix/suffix out of the LCS table so normal edits stay fast even for long Prompts.
    let pre = 0; while (pre < n && pre < m && a[pre] === b[pre]) pre++;
    let suf = 0; while (suf < n - pre && suf < m - pre && a[n - 1 - suf] === b[m - 1 - suf]) suf++;
    const ops = [];
    if (pre) ops.push({ kind: "same", text: a.slice(0, pre).join("") });
    const aa = a.slice(pre, n - suf), bb = b.slice(pre, m - suf);
    const lenA = aa.length, lenB = bb.length;
    let middle = [];
    if (lenA * lenB > 2500000) {
      if (lenA) middle.push({ kind: "del", text: aa.join("") });
      if (lenB) middle.push({ kind: "ins", text: bb.join("") });
    } else {
      const dp = Array.from({ length: lenA + 1 }, () => new Uint16Array(lenB + 1));
      for (let i = lenA - 1; i >= 0; i--) for (let j = lenB - 1; j >= 0; j--) dp[i][j] = aa[i] === bb[j] ? dp[i + 1][j + 1] + 1 : Math.max(dp[i + 1][j], dp[i][j + 1]);
      let i = 0, j = 0;
      while (i < lenA || j < lenB) {
        if (i < lenA && j < lenB && aa[i] === bb[j]) { middle.push({ kind: "same", text: aa[i] }); i++; j++; }
        else if (j < lenB && (i >= lenA || dp[i][j + 1] >= dp[i + 1][j])) { middle.push({ kind: "ins", text: bb[j] }); j++; }
        else { middle.push({ kind: "del", text: aa[i] }); i++; }
      }
    }
    for (const op of middle) {
      const last = ops[ops.length - 1];
      if (last && last.kind === op.kind) last.text += op.text; else ops.push(op);
    }
    if (suf) {
      const tail = a.slice(n - suf).join("");
      const last = ops[ops.length - 1];
      if (last && last.kind === "same") last.text += tail; else ops.push({ kind: "same", text: tail });
    }
    return ops;
  }
  function inlinePromptDiffHtml(oldText, newText) {
    return promptTokenDiff(oldText, newText).map(op => op.kind === "del" ? `<del class="vs-inline-del">${esc(op.text)}</del>` : (op.kind === "ins" ? `<ins class="vs-inline-ins">${esc(op.text)}</ins>` : `<span>${esc(op.text)}</span>`)).join("");
  }
  function applyRevisionDecision(blockId, decision) {
    if (!S.promptDraft) return;
    if (S.revisionDirty) { toast(L("Save your manual Prompt edits first, then accept or reject the diff blocks.", "请先点击「保存修改并生成对比」，再接受或拒绝红绿修改块。")); return; }
    S.revisionDecisions[blockId] = decision;
    S.promptDraft.prompt = revisionMergedPrompt();
    render();
  }
  function promptRevisionSections() {
    return [
      { id: "audience", title: L("Audience & tone", "受众与语气"), hint: L("Who is it for, and how should it feel? Choose one direction or add details below.", "先想清楚给谁看、应该是什么语气；选一个方向，或在下方补充。"), placeholder: L("e.g. Explain to middle-school students, friendly and easy to follow; keep the factual claims.", "例如：给初中生看，语言友好易懂；保留原有事实依据。"), options: [L("Easier to understand", "更通俗易懂"), L("More professional & rigorous", "更专业严谨"), L("More playful & engaging", "更轻松有趣"), L("For students / teenagers", "面向学生 / 青少年"), L("For general science audience", "面向大众科普")] },
      { id: "structure", title: L("Content & structure", "内容与结构"), hint: L("Make it tighter, add a story, or add interaction — pick what matters most.", "想更紧凑、更有故事，或加入互动？可选最在意的方向。"), placeholder: L("e.g. Shorten the middle section; add one 5-second pause question; make the ending land on a memorable line.", "例如：精简中间段落；加一个 5 秒互动提问；结尾用一句好记的话总结。"), options: [L("Tighter pacing, fewer scenes", "精简结构，节奏更紧凑"), L("Slow down & explain difficult parts", "放慢讲解，把难点讲清"), L("Stronger story arc & turns", "增强故事线与转折"), L("Add an interactive question / pause", "增加互动提问 / 思考停顿"), L("Stronger ending & memory hook", "强化结尾总结与记忆点")] },
      { id: "visual", title: L("Visual style & imagery", "视觉风格与画面"), hint: L("Pick a visual direction, or describe specific imagery you want to see.", "选择一个视觉方向，或在下方写具体想看的画面。"), placeholder: L("e.g. Warm ink-wash hand-drawn animation, paper texture, one clear diagram of the character structure.", "例如：国风水墨手绘动画、宣纸质感；加一个清晰的字形结构示意图。"), options: [L("Ink-wash / hand-drawn look", "国风水墨 / 手绘质感"), L("Clean infographic animation", "现代信息图动画"), L("Cinematic photoreal look", "电影感写实画面"), L("Brighter, livelier palette", "更明亮活泼的配色"), L("Keep style; polish details only", "保持当前风格，只优化细节")] },
      { id: "characters", title: L("Characters & performance", "人物角色与表演"), hint: L("Character designs stay consistent across the whole video unless you specify a change here.", "默认全片角色保持一致；只有在这里明确说明才会调整。"), placeholder: L("e.g. Make the main character a 30-year-old female medical-history researcher; add a kind old doctor; keep the same outfit in every shot.", "例如：主角改为 30 岁女性医学史研究生；增加一位慈祥的老医师；每个镜头保持同一套服装。"), options: [L("Strengthen character consistency", "强化角色设定与一致性"), L("Change the lead's identity / look", "更换主角的身份 / 外观"), L("Add a new character", "增加一个角色"), L("Adjust costume or age", "调整服装或年龄"), L("Simplify character relationships", "简化人物关系")] },
    ];
  }
  function promptRevisionMessage() {
    const lines = [];
    for (const sec of promptRevisionSections()) {
      const rawPicked = S.revisionSelections[sec.id] || "";
      const picked = rawPicked && rawPicked !== "__custom__" ? rawPicked : "";
      const custom = String((S.revisionCustom || {})[sec.id] || "").trim();
      if (!picked && !custom) continue;
      let block = `【${sec.title}】`;
      if (picked) block += `\n- ${L("Selected direction", "选择的方向")}：${picked}`;
      if (custom) block += `\n- ${L("My extra details", "我的补充说明")}：${custom}`;
      lines.push(block);
    }
    const keep = String(S.revisionKeep || "").trim();
    if (keep) lines.push(`【${L("Must keep unchanged", "必须保留 / 不要改")}】\n${keep}`);
    if (!lines.length) return "";
    return L("I want to revise the current final Prompt using the section choices below. Please treat them as my requested direction, ask focused multiple-choice questions if anything is unclear, then return a complete revised final Prompt for my review. Keep anything not mentioned unchanged. Do not modify the project before I approve the new Prompt.\n\n", "我想按下面的分区修改当前最终 Prompt。请把我的选择和补充当作修改方向；如有不清楚的地方，请用简短的选择题先问我，然后给我一份完整的修订版最终 Prompt 供审阅。未提到的内容保持不变；我批准新的 Prompt 前不要改动项目。\n\n") + lines.join("\n\n");
  }
  function renderPromptReviewWorkspace() {
    const c = S.promptConsult, f = c && c.final_prompt; if (!c || !f) return "";
    const busy = !!S.consultBusy || c.status === "approving";
    const d = S.promptDraft || f;
    const isNew = c.mode !== "replan";
    const scope = isNew ? "full" : (d.scope === "partial" ? "partial" : "full");
    const blocks = S.revisionBlocks || []; const decisions = S.revisionDecisions || {};
    const changed = blocks.filter(b => b.type !== "same");
    const pending = changed.filter(b => !decisions[b.id]).length;
    const accepted = changed.filter(b => decisions[b.id] === "accept").length;
    const rejected = changed.filter(b => decisions[b.id] === "reject").length;
    const msgs = c.messages || []; const lastAssistant = [...msgs].reverse().find(m => m.role !== "user");
    const promptOptimizations = lastAssistant && Array.isArray(lastAssistant.meta?.optimizations) ? lastAssistant.meta.optimizations.slice(0, 3) : [];
    const optimizationsHtml = promptOptimizations.length ? `<div class="vs-consult-optimize-block"><div class="vs-consult-optimize-head"><b>${L("Want to keep improving the Prompt?", "还想继续优化 Prompt？")}</b><span>${L("Pick one optional direction — DeepSeek will revise the Prompt and show new red/green blocks here for your review.", "可以任选一个方向继续优化——DeepSeek 会返回修订稿，并在左侧用红绿对比供你逐块审阅。")}</span></div><div class="vs-consult-optimize-grid">${promptOptimizations.map((o, i) => `<button type="button" class="vs-consult-optimize-option" data-action="prompt-consult-optimize" data-index="${i}" ${(busy || pending || S.revisionDirty) ? "disabled" : ""}><span class="vs-consult-optimize-num">${i + 1}</span><span class="vs-consult-optimize-copy"><b>${esc(o.label || "")}</b><small>${esc(o.description || "")}</small></span></button>`).join("")}</div></div>` : "";
    const diffHtml = blocks.map(b => {
      if (b.type === "same") return `<div class="vs-prompt-diff-block same"><pre>${esc(b.text || "")}</pre></div>`;
      const dec = decisions[b.id] || "pending";
      const label = dec === "accept" ? L("Accepted", "已接受") : (dec === "reject" ? L("Rejected · old content kept", "已拒绝 · 保留旧内容") : L("Needs your review", "待审阅"));
      const inline = inlinePromptDiffHtml((b.old || []).join("\n\n"), (b.new || []).join("\n\n"));
      return `<div class="vs-prompt-diff-block ${b.type} ${dec}" data-diff-block="${b.id}"><div class="vs-prompt-inline-diff">${inline}</div><div class="vs-prompt-diff-actions"><span class="vs-prompt-diff-status">${label}</span><span class="vs-inline-legend"><i class="vs-legend-del">${L("removed", "删除/旧")}</i><i class="vs-legend-ins">${L("added", "新增/改")}</i></span><span class="vs-grow"></span><button type="button" class="vs-btn sm ${dec === "accept" ? "green" : ""}" data-action="revision-accept-block" data-block="${b.id}" ${busy ? "disabled" : ""}>✓ ${L("Accept this change", "接受此修改")}</button><button type="button" class="vs-btn sm ${dec === "reject" ? "accent" : ""}" data-action="revision-reject-block" data-block="${b.id}" ${busy ? "disabled" : ""}>✕ ${L("Reject · keep old", "拒绝 · 保留旧内容")}</button></div></div>`;
    }).join("") || `<div class="vs-prompt-diff-empty">${L("There are no text differences to review. You can directly edit the final Prompt below and click Save.", "当前没有红绿差异需要审阅；你可以在下方直接修改最终 Prompt，然后点击「保存修改并生成对比」。")}</div>`;
    const statusNote = pending ? L(`${pending} change block(s) still need Accept or Reject before approval.`, `还有 ${pending} 个修改块待你接受或拒绝，处理完才能批准。`) : (S.revisionDirty ? L("You have unsaved manual edits — click Save to review their red/green differences.", "你有尚未保存的手动修改——请先点击「保存修改并生成对比」再审阅。") : L("All change blocks are reviewed. You can still edit the Prompt and save before approving.", "所有修改块都已审阅；你仍可继续编辑并保存，再批准。"));
    return `<div class="vs-work vs-prompt-review-work">
      <header class="vs-header"><div class="vs-project-title"><div class="vs-project-name-row"><b>${L("Final Prompt · review & approve", "最终 Prompt · 审阅与批准")}</b><span class="vs-badge green">${L("Review on the left · right side is conversation only", "审阅和批准都在左侧 · 右侧只负责对话")}</span></div><span>${esc(d.title || (S.project && S.project.name) || "")}</span></div><div class="vs-spacer"></div><div class="vs-header-tools"><button type="button" class="vs-btn ghost sm" data-action="open-settings">${icon("settings")}${L("Settings", "设置")}</button></div></header>
      <main class="vs-main" id="vsMain"><div class="vs-prompt-review-work">
        <div class="vs-review-summary"><div><b>${L("Review every change before it becomes your Prompt", "每次修改都先看红绿对比，满意再接受")}</b><span>${L("Red = old content, green = new content. Accept or reject each change block. The editable Prompt on the right reflects your decisions. Saving only updates this review draft — you still need Approve to start planning, and nothing is charged.", "红色 = 旧内容，绿色 = 新内容；可对每个修改块单独点「接受」或「拒绝」。右侧可编辑 Prompt 会同步反映你的决定。保存只更新待审阅草稿；仍需点击「批准并开始实施」才生效，不会直接扣费。")}</span></div><span class="vs-badge ${pending ? "warn" : "green"}">${pending ? L(`${pending} pending`, `待审阅 ${pending}`) : L("Changes reviewed", "修改块已处理")}</span></div>
        <div class="vs-review-grid">
          <section class="vs-review-diff-col" aria-label="${escAttr(L("Red/green changes", "红绿修改对比"))}"><div class="vs-review-diff-head"><div><span class="vs-kicker">${L("RED / GREEN DIFF", "红绿修改对比")}</span><b>${L("Changes by block", "逐块检查修改")}</b></div><div class="vs-row"><button type="button" class="vs-btn sm" data-action="revision-accept-all" ${(!changed.length || busy) ? "disabled" : ""}>✓ ${L("Accept all", "全部接受")}</button><button type="button" class="vs-btn sm" data-action="revision-reject-all" ${(!changed.length || busy) ? "disabled" : ""}>✕ ${L("Reject all · keep old", "全部拒绝 · 保留旧版")}</button></div></div><div class="vs-review-progress">${L(`Accepted ${accepted} · Rejected ${rejected} · Pending ${pending}`, `已接受 ${accepted} · 已拒绝 ${rejected} · 待审阅 ${pending}`)}</div><div class="vs-prompt-diff-list" id="vsPromptDiffList">${diffHtml}</div></section>
          <section class="vs-review-editor-col" aria-label="${escAttr(L("Final Prompt review and approval", "最终 Prompt 审阅与批准"))}"><div class="vs-prompt-review-head"><span class="vs-prompt-review-mark">${icon("spark")}</span><div><b>${L("Final Prompt · editable review", "最终 Prompt · 可直接编辑并审阅")}</b><small>${L("Saving updates only this draft. Approve is the explicit go-ahead.", "保存只更新草稿；只有「批准并开始实施」才会正式生效。")}</small></div><span class="vs-badge green">${L("Awaiting approval", "待批准")}</span></div>
            ${optimizationsHtml}
            <label class="vs-prompt-field"><span>${L("Project title", "项目标题")}</span><input class="vs-input" id="pcTitle" value="${escAttr(d.title || "")}" maxlength="140" ${busy ? "disabled" : ""}></label>
            <label class="vs-prompt-field"><span>${L("Final Prompt · editable", "最终 Prompt · 可直接修改")}</span><textarea class="vs-textarea vs-consult-prompt-text" id="pcPrompt" spellcheck="false" ${busy ? "disabled" : ""}>${esc(d.prompt || "")}</textarea></label>
            <div class="vs-review-save-row"><button type="button" class="vs-btn sm primary" data-action="revision-save-prompt" ${(busy || !S.revisionDirty) ? "disabled" : ""}>${icon("save")}${L("Save edits & create new diff", "保存修改并生成红绿对比")}</button><span class="vs-review-save-note ${S.revisionDirty ? "dirty" : ""}">${S.revisionDirty ? L("Unsaved manual edits", "有未保存的手动修改") : `${L("Saved", "已保存")} · ${esc(S.revisionSavedLabel || L("prompt working draft", "待审阅 Prompt 草稿"))}`}</span></div>
            ${isNew ? `<div class="vs-consult-scope-fixed"><span class="vs-badge">${L("New project · full", "新建项目 · 完整")}</span><span>${L("Approval creates the project and generates three best plans for you to choose from. No scene is generated yet; you will confirm scene details one by one after selecting a plan.", "批准后会创建项目，并生成 3 个完整最佳策划供你选择；此时还不开始生成画面。选定策划后，Agent 会按顺序陪你逐个镜头确认细节。")}</span></div>` : `<div class="vs-prompt-scope-row"><label class="vs-prompt-field"><span>${L("Scope", "修改范围")}</span><select class="vs-select" id="pcScope" ${busy ? "disabled" : ""}><option value="partial" ${scope === "partial" ? "selected" : ""}>${L("Partial changes only", "仅局部修改")}</option><option value="full" ${scope === "full" ? "selected" : ""}>${L("Full re-plan", "全部重新计划")}</option></select></label><div class="vs-consult-scope-hint">${scope === "partial" ? L("Only the listed part changes; everything else stays as approved.", "只修改指定范围，其他内容保持原样。") : L("Rebuild the whole plan from this prompt.", "按此 Prompt 重新策划整个方案。")}</div></div>${scope === "partial" ? `<label class="vs-prompt-field"><span>${L("Scope detail", "局部修改范围说明")}</span><textarea class="vs-textarea vs-consult-scope-text" id="pcScopeDetail" ${busy ? "disabled" : ""}>${esc(d.scope_detail || "")}</textarea></label>` : ""}`}
            <div class="vs-consult-plan-model"><div><b>${L("LLM model for the next plan", "开始策划使用的 LLM 模型")}</b><small>${L("Choose before approving. Flash is faster and cheaper; V4 Pro is deeper and costs more planning tokens.", "批准前先选好：Flash 更快、更省；V4 Pro 思考更深入、规划 token 费用更高。")}</small></div><select class="vs-select" id="pcPlanModel" ${busy ? "disabled" : ""}><option value="flash" ${S.consultPlanModel !== "pro" ? "selected" : ""}>DeepSeek Flash · ${L("faster, lower cost", "更快、更省")}</option><option value="pro" ${S.consultPlanModel === "pro" ? "selected" : ""}>DeepSeek V4 Pro · ${L("deeper, higher cost", "更深入、费用更高")}</option></select></div>
            <div class="vs-review-approve-note ${(!pending && !S.revisionDirty) ? "ready" : ""}">${statusNote}</div>
            <div class="vs-prompt-review-actions"><button type="button" class="vs-btn sm ghost" data-action="prompt-consult-cancel" ${busy ? "disabled" : ""}>${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="prompt-consult-approve" ${(busy || pending || S.revisionDirty) ? "disabled" : ""}>${busy ? `<span class="vs-spinner" style="width:12px;height:12px"></span>${L("Implementing approved prompt…", "正在实施已批准的 Prompt…")}` : `${icon("spark")}${L("Approve & start implementation", "批准并开始实施")}`}</button></div>
          </section>
        </div>
      </div></main></div>`;
  }
  function renderPromptRevisionWork() {
    const c = S.promptConsult;
    if (c && c.final_prompt) return renderPromptReviewWorkspace();
    const p = S.project;
    if (!p || !c) return "";
    const draftPrompt = (S.promptDraft && S.promptDraft.prompt) || (c.final_prompt && c.final_prompt.prompt) || (p.brief && p.brief.prompt) || "";
    const hasNewFinal = !!(c.final_prompt && c.final_prompt.prompt);
    const sections = promptRevisionSections();
    const blocks = sections.map(sec => {
      const selected = S.revisionSelections[sec.id] || "";
      const custom = String((S.revisionCustom || {})[sec.id] || "");
      const customSelected = selected === "__custom__";
      const opts = sec.options.map(opt => `<button type="button" class="vs-revision-choice ${selected === opt ? "selected" : ""}" data-action="revision-pick-option" data-section="${sec.id}" data-value="${escAttr(opt)}" aria-pressed="${selected === opt ? "true" : "false"}">${selected === opt ? "✓ " : ""}${esc(opt)}</button>`).join("") + `<button type="button" class="vs-revision-choice vs-revision-choice-custom ${customSelected ? "selected" : ""}" data-action="revision-pick-option" data-section="${sec.id}" data-value="__custom__" aria-pressed="${customSelected ? "true" : "false"}">${customSelected ? "✓ " : ""}${L("Other · write my own answer", "其他 · 自己输入")}</button>`;
      return `<section class="vs-revision-section"><div class="vs-revision-section-head"><b>${esc(sec.title)}</b><small>${esc(sec.hint)}</small></div><div class="vs-revision-choices" role="group" aria-label="${escAttr(sec.title)}">${opts}</div>${customSelected ? `<div class="vs-revision-custom-box"><div class="vs-revision-custom-label">${L("Your own direction for this section", "写下你在这一分区想怎么改")}</div><textarea class="vs-input vs-revision-input" data-revision-custom="${sec.id}" rows="2" placeholder="${escAttr(sec.placeholder)}">${esc(custom)}</textarea></div>` : ""}</section>`;
    }).join("");
    const changedSections = sections.filter(sec => (S.revisionSelections[sec.id] && S.revisionSelections[sec.id] !== "__custom__") || String((S.revisionCustom || {})[sec.id] || "").trim()).length;
    const hasChanges = changedSections > 0 || String(S.revisionKeep || "").trim().length > 0;
    return `<div class="vs-work vs-prompt-revision-work">
      <header class="vs-header"><div class="vs-project-title"><div class="vs-project-name-row"><b>${L("Revise Prompt", "修订 Prompt")}</b><span class="vs-badge green">${L("Preview only · nothing changes before approval", "只生成修订稿 · 批准前不会改项目")}</span></div><span>${esc(p.name || c.title || "")}</span></div><div class="vs-spacer"></div><div class="vs-header-tools"><button type="button" class="vs-btn ghost sm" data-action="open-settings">${icon("settings")}${L("Settings", "设置")}</button></div></header>
      <main class="vs-main" id="vsMain"><div class="vs-revision-work">
        <div class="vs-revision-intro"><div><b>${L("Make the Prompt better, piece by piece", "按分区，把 Prompt 改得更好")}</b><span>${L("Read the current full Prompt on the left. Pick the sections you want to improve (or type your own notes below each section), then send the choices to DeepSeek on the right. Sections you leave alone stay unchanged.", "左侧是当前完整 Prompt；在右侧按分区勾选想优化的方向，或在每个分区下方写下自己的想法，再交给 DeepSeek。没有选择的分区会保持原样。")}</span></div><span class="vs-badge">${L("No project changes yet", "尚未改动项目")}</span></div>
        <div class="vs-revision-grid">
          <section class="vs-revision-current" aria-label="${escAttr(L("Current full Prompt", "当前完整 Prompt"))}"><div class="vs-revision-current-head"><div><span class="vs-kicker">${hasNewFinal ? L("LATEST FINAL PROMPT · FOR REVIEW", "最新最终 Prompt · 待审阅") : L("CURRENT FULL PROMPT", "当前完整 Prompt")}</span><b>${esc((hasNewFinal ? (S.promptDraft?.title || c.final_prompt?.title) : (c.title || p.name)) || L("Final Prompt", "最终 Prompt"))}</b></div><span class="vs-small vs-muted">${draftPrompt.length} ${L("characters", "字符")}</span></div><pre class="vs-revision-current-prompt" id="vsRevisionCurrentPrompt">${esc(draftPrompt)}</pre><div class="vs-revision-current-note">${L("This is the complete Prompt currently saved for this project (or the newest review draft after a revision). Everything here stays unchanged unless you choose to modify it.", "这里是当前项目保存的完整最终 Prompt（若右侧已生成新稿，则显示最新审阅稿）。除非你在右侧主动选择或填写修改，否则这些内容保持不变。")}</div></section>
          <section class="vs-revision-builder" aria-label="${escAttr(L("Modify by section", "按分区修改"))}"><div class="vs-revision-builder-head"><div><span class="vs-kicker">${L("QUICK REVISION CHOICES", "选择题 + 输入框")}</span><b>${L("What would you like to improve?", "你想改进哪些部分？")}</b></div><span class="vs-small vs-muted">${L("Pick one per section · add details in the input box", "每个分区最多选一个 · 可在下方补充")}</span></div>
            ${blocks}
            <section class="vs-revision-section vs-revision-keep"><div class="vs-revision-section-head"><b>${L("Must keep unchanged (optional)", "必须保留 / 不要改（可选）")}</b><small>${L("Facts, duration, a specific character, a line or visual you want kept exactly.", "事实依据、时长、某个角色或台词、特别想保留的画面等。")}</small></div><textarea class="vs-input vs-revision-input" id="revisionKeep" rows="2" placeholder="${L("e.g. Keep the 180s duration, the sources and the current ink-wash style; do not change the main character.", "例如：保持 180 秒时长、文献出处和现有水墨风格；不要改主角的设定。")}">${esc(S.revisionKeep || "")}</textarea></section>
            <div class="vs-revision-actions"><button type="button" class="vs-btn sm ghost" data-action="revision-clear" ${hasChanges ? "" : "disabled"}>${L("Clear choices", "清空已选")}</button><span class="vs-revision-progress">${changedSections ? L(`${changedSections} section(s) chosen — will send to DeepSeek for a revised Prompt only.`, `已选 ${changedSections} 个分区 — 只会让 DeepSeek 生成修订 Prompt，不会改项目。`) : (hasChanges ? L("Notes added — ready to send.", "已填写补充说明 — 可以提交。") : (Object.values(S.revisionSelections || {}).includes("__custom__") ? L("Custom input selected — type your own direction in the input box above.", "已选择「其他 · 自己输入」——请在上方输入框写下你的想法。") : L("Choose a direction or type your own note to begin.", "请选择一个方向，或选择「其他 · 自己输入」写下你的想法。")))}</span><button type="button" class="vs-btn primary" data-action="revision-submit" ${(!hasChanges || S.consultBusy) ? "disabled" : ""}>${icon("spark")}${S.consultBusy ? L("Sending to DeepSeek…", "正在交给 DeepSeek…") : L("Send my choices to DeepSeek →", "把我的选择交给 DeepSeek →")}</button></div>
          </section>
        </div>
      </div></main></div>`;
  }
  function render() {
    ensureRoot();
    root.hidden = !S.open;
    if (!S.open) return;
    const prevScroll = getScrollState();
    root.innerHTML =
      `<div class="vs-app">${renderLibrary()}${S._projectSidebarCollapsed ? "" : `<div class="vs-resizer vs-resizer-left" id="vsResizerLeft" role="separator" aria-orientation="vertical" aria-label="${L("Resize the project panel", "调整项目面板宽度")}" aria-controls="vsLibrary" tabindex="0" title="${L("Drag to resize · double-click to reset", "拖动调整宽度 · 双击重置")}"></div>`}${renderWork()}${S._directorCollapsed ? "" : `<div class="vs-resizer vs-resizer-right" id="vsResizerRight" role="separator" aria-orientation="vertical" aria-label="${L("Resize the Video Agent panel", "调整视频智能体面板宽度")}" aria-controls="vsDirector" tabindex="0" title="${L("Drag to resize · double-click to reset", "拖动调整宽度 · 双击重置")}"></div>`}${renderAgentPanel()}</div>` + (S._directorCollapsed ? `<button type="button" class="vs-agent-edge-reopen" data-action="toggle-director" title="${L("Expand Video Agent", "展开视频智能体")}" aria-label="${L("Expand Video Agent", "展开视频智能体")}">${icon("chevron")}</button>` : "") + renderContextMenu() +
      (S.modal ? renderModal() : "") + `<input type="file" id="vsGlobalFile" hidden>`;
    restoreScrollState(prevScroll);
    afterRender();
  }
  function getScrollState() {
    const main = document.getElementById("vsMain"); const dir = document.getElementById("vsDirectorScroll"); const lib = document.getElementById("vsProjectList"); const pc = document.getElementById("vsPromptConsultScroll");
    return { main: main ? main.scrollTop : null, dir: dir ? dir.scrollTop : null, lib: lib ? lib.scrollTop : null, consult: pc ? pc.scrollTop : null };
  }
  function restoreScrollState(st) {
    const main = document.getElementById("vsMain"); const dir = document.getElementById("vsDirectorScroll"); const lib = document.getElementById("vsProjectList"); const pc = document.getElementById("vsPromptConsultScroll");
    if (main && st.main != null) main.scrollTop = st.main;
    if (dir && st.dir != null) dir.scrollTop = st.dir;
    if (lib && st.lib != null) lib.scrollTop = st.lib;
    if (pc && st.consult != null) pc.scrollTop = st.consult;
  }
  async function ensureFollowupPrompts() {
    if (!S.open || !S.project || S.promptConsult || S.agentView !== "chat" || S.agentChatTab === "log" || S.chatBusy || S.finishBusy || S._followupBusy) return;
    const session = activeAgentSession(S.project);
    if (!session) return;
    const assistants = (session.messages || []).filter(m => m.role === "assistant" && (m.meta || {}).run_id);
    const last = assistants[assistants.length - 1];
    if (!last) return;
    if (Array.isArray(last.meta?.followups) && last.meta.followups.length === 3) return;
    const key = (session.id || "") + ":" + last.id;
    if (S._followupTried === key) return;
    S._followupBusy = true; S._followupTried = key;
    try {
      const data = await api("/api/video/agent", { body: { project_id: S.project.id, action: "followups", session_id: session.id } });
      S._followupBusy = false;
      applyStateAndSummary(data);
      S._lastChatCount = -1; S._scrollChat = true;
      render();
    } catch (e) { S._followupBusy = false; }
  }
  function afterRender() {
    if (S._revisionFocusSection) { const ci = document.querySelector(`[data-revision-custom="${S._revisionFocusSection}"]`); if (ci) ci.focus(); S._revisionFocusSection = ""; }
    if (S._consultFocusCustom) { const ci = document.getElementById("vsConsultCustomInput"); if (ci) { ci.focus(); try { ci.select(); } catch (e) {} } S._consultFocusCustom = false; }
    if (S._consultScroll) { const pcScroll = document.getElementById("vsPromptConsultScroll"); if (pcScroll) pcScroll.scrollTop = pcScroll.scrollHeight; S._consultScroll = false; }
    // Chat scroll: keep pinned to bottom while waiting, otherwise only on new messages.
    const dir = document.getElementById("vsDirectorScroll");
    const count = activeAgentSession()?.messages?.length || 0;
    if (dir) {
      if (S._scrollChat || count !== S._lastChatCount) dir.scrollTop = dir.scrollHeight;
    }
    S._scrollChat = false; S._lastChatCount = count;
    if (S._pendingScrollProposals) {
      if (dir) dir.scrollTop = dir.scrollHeight;
      S._pendingScrollProposals = false;
    }
    const chatInput = document.getElementById("vsChatInput");
    if (chatInput) {
      chatInput.value = S.chatDraft || "";
      if (S.chatFocus) { chatInput.focus(); S.chatFocus = false; }
      chatInput.style.height = "auto"; chatInput.style.height = Math.min(140, Math.max(45, chatInput.scrollHeight)) + "px";
    }
    const promptEdit = document.getElementById("vsPromptEdit");
    if (promptEdit && S.editingMessageId) {
      if (S._focusPromptEdit) { promptEdit.focus(); S._focusPromptEdit = false; }
      promptEdit.style.height = "auto"; promptEdit.style.height = Math.min(180, Math.max(70, promptEdit.scrollHeight)) + "px";
    }
    if (S.modal?.type === "agentRename") {
      const renameInput = document.getElementById("vsAgentRenameInput");
      if (renameInput && !renameInput.dataset.focused) { renameInput.dataset.focused = "1"; renameInput.focus(); renameInput.select(); }
    }
    if (S.modal?.type === "projectRename") {
      const renameInput = document.getElementById("vsProjectRenameInput");
      if (renameInput && !renameInput.dataset.focused) { renameInput.dataset.focused = "1"; renameInput.focus(); renameInput.select(); }
    }
    if (S.modal?.type === "trackRename") {
      const input = document.getElementById("vsTrackRenameInput");
      if (input && !input.dataset.focused) { input.dataset.focused = "1"; input.focus(); input.select(); }
    }
    if (S.tab === "edit") {
      const stage = document.getElementById("vsStage");
      if (stage) stage.dataset.mediaKey = stageMediaKey();
      const extraHost = document.getElementById("vsStageExtraHost");
      if (extraHost) extraHost.dataset.content = stageExtraHtml();
      syncPreviewMedia(false);
      syncPreviewAudio(false);
    }
    wireVideoResizers();
    wirePreviewResize();
    ensureFollowupPrompts();
  }
  const VIDEO_PANEL_WIDTHS_KEY = "kfw-video-panel-widths-v1";
  function loadVideoPanelWidths() {
    try {
      const saved = JSON.parse(localStorage.getItem(VIDEO_PANEL_WIDTHS_KEY) || "{}");
      S._sideWidth = Number.isFinite(Number(saved.library)) && Number(saved.library) > 0 ? Math.round(Number(saved.library)) : 0;
      S._directorWidth = Number.isFinite(Number(saved.director)) && Number(saved.director) > 0 ? Math.round(Number(saved.director)) : 0;
    } catch (e) { S._sideWidth = 0; S._directorWidth = 0; }
  }
  function saveVideoPanelWidths() {
    try { localStorage.setItem(VIDEO_PANEL_WIDTHS_KEY, JSON.stringify({ library: S._sideWidth || 0, director: S._directorWidth || 0 })); } catch (e) {}
  }
  function clampVideoPanelWidth(kind, width) {
    const app = root && root.querySelector(".vs-app"); if (!app) return width;
    const rect = app.getBoundingClientRect();
    const lib = app.querySelector(".vs-library");
    const dir = app.querySelector(".vs-director:not([hidden])");
    const resizerWidth = ((lib && getComputedStyle(lib).display !== "none") ? 7 : 0) + (dir ? 7 : 0);
    const minMain = 360;
    const minW = kind === "library" ? 190 : 300;
    let maxW;
    if (kind === "library") {
      const other = dir ? dir.getBoundingClientRect().width : 0;
      maxW = rect.width - other - resizerWidth - minMain;
    } else {
      const other = lib && getComputedStyle(lib).display !== "none" ? lib.getBoundingClientRect().width : 0;
      maxW = rect.width - other - resizerWidth - minMain;
    }
    return Math.round(Math.max(minW, Math.min(Math.max(minW, maxW), width)));
  }
  function wireVideoResizers() {
    const app = root && root.querySelector(".vs-app"); if (!app) return;
    const bind = (resizerId, kind) => {
      const handle = app.querySelector("#" + resizerId); if (!handle) return;
      const pane = app.querySelector(kind === "library" ? "#vsLibrary" : "#vsDirector"); if (!pane) return;
      const grow = kind === "library" ? 1 : -1;
      const apply = (width, save) => {
        const clamped = clampVideoPanelWidth(kind, width);
        pane.style.width = clamped + "px";
        if (kind === "library") S._sideWidth = clamped; else S._directorWidth = clamped;
        if (save) saveVideoPanelWidths();
      };
      const reset = () => {
        pane.style.width = "";
        if (kind === "library") S._sideWidth = 0; else S._directorWidth = 0;
        saveVideoPanelWidths();
      };
      handle.addEventListener("keydown", (e) => {
        const step = e.shiftKey ? 48 : 16;
        if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
          e.preventDefault();
          apply(pane.getBoundingClientRect().width + (e.key === "ArrowLeft" ? -step : step) * grow, true);
        } else if (e.key === "Home") { e.preventDefault(); reset(); }
      });
      handle.addEventListener("dblclick", reset);
      handle.addEventListener("mousedown", (e) => {
        if (e.button !== 0) return;
        e.preventDefault();
        const startX = e.clientX, startW = pane.getBoundingClientRect().width;
        handle.classList.add("active");
        document.body.style.cursor = "col-resize";
        document.body.style.userSelect = "none";
        const onMove = (ev) => apply(Math.round(startW + grow * (ev.clientX - startX)), false);
        const onUp = () => {
          window.removeEventListener("mousemove", onMove);
          window.removeEventListener("mouseup", onUp);
          handle.classList.remove("active");
          document.body.style.cursor = "";
          document.body.style.userSelect = "";
          saveVideoPanelWidths();
        };
        window.addEventListener("mousemove", onMove);
        window.addEventListener("mouseup", onUp);
      });
    };
    bind("vsResizerLeft", "library");
    bind("vsResizerRight", "director");
  }
  const PREVIEW_WIDTH_KEY = "kfw-video-preview-width-v1";
  function previewMetrics() {
    if (!root) return null;
    const wrap = root.querySelector(".vs-stage-wrap"), shell = root.querySelector(".vs-preview-shell");
    if (!wrap || !shell) return null;
    const fmt = S.project?.format || {};
    const ratio = Math.max(0.3, Math.min(4, (Number(fmt.width) || 16) / (Number(fmt.height) || 9)));
    const maxW = Math.max(180, Math.min(Math.max(120, wrap.clientWidth - 8), Math.max(80, wrap.clientHeight - 8) * ratio));
    const minW = Math.min(320, maxW);
    return { wrap, shell, ratio, maxW, minW };
  }
  function setPreviewWidth(width, persist) {
    const m = previewMetrics(); if (!m) return;
    const w = Math.round(Math.max(m.minW, Math.min(m.maxW, width)));
    m.shell.style.width = w + "px";
    S._previewWidth = w;
    if (persist) { try { localStorage.setItem(PREVIEW_WIDTH_KEY, String(w)); } catch (e) {} }
  }
  function applyPreviewSize() {
    const m = previewMetrics(); if (!m) return;
    const desired = S._previewWidth || 640;
    m.shell.style.width = Math.round(Math.max(m.minW, Math.min(m.maxW, desired))) + "px";
  }
  function resetPreviewSize() {
    S._previewWidth = 0;
    try { localStorage.removeItem(PREVIEW_WIDTH_KEY); } catch (e) {}
    applyPreviewSize();
  }
  function wirePreviewResize() {
    if (previewResizeObserver) { previewResizeObserver.disconnect(); previewResizeObserver = null; }
    const handles = root.querySelectorAll("[data-preview-resize]");
    if (!handles.length) return;
    applyPreviewSize();
    const wrap = root.querySelector(".vs-stage-wrap");
    if (wrap && typeof ResizeObserver !== "undefined") {
      previewResizeObserver = new ResizeObserver(() => applyPreviewSize());
      previewResizeObserver.observe(wrap);
    }
    handles.forEach((handle) => {
      const kind = handle.dataset.previewResize;
      if (kind === "corner") {
        handle.addEventListener("keydown", (e) => {
          const m = previewMetrics(); if (!m) return;
          const step = e.shiftKey ? 64 : 24;
          if (e.key === "ArrowRight" || e.key === "ArrowDown") { e.preventDefault(); setPreviewWidth(m.shell.getBoundingClientRect().width + step, true); }
          else if (e.key === "ArrowLeft" || e.key === "ArrowUp") { e.preventDefault(); setPreviewWidth(m.shell.getBoundingClientRect().width - step, true); }
          else if (e.key === "Home") { e.preventDefault(); resetPreviewSize(); }
        });
        handle.addEventListener("dblclick", (e) => { e.preventDefault(); resetPreviewSize(); });
      }
      handle.addEventListener("mousedown", (e) => {
        if (e.button !== 0) return;
        e.preventDefault(); e.stopPropagation();
        const m0 = previewMetrics(); if (!m0) return;
        const startX = e.clientX, startY = e.clientY;
        const startW = m0.shell.getBoundingClientRect().width, ratio = m0.ratio;
        handle.classList.add("active");
        document.body.style.cursor = kind === "right" ? "ew-resize" : kind === "bottom" ? "ns-resize" : "nwse-resize";
        document.body.style.userSelect = "none";
        const onMove = (ev) => {
          let w;
          if (kind === "right") w = startW + (ev.clientX - startX);
          else if (kind === "bottom") w = startW + (ev.clientY - startY) * ratio;
          else {
            const dx = ev.clientX - startX, dy = (ev.clientY - startY) * ratio;
            w = startW + (Math.abs(dx) >= Math.abs(dy) ? dx : dy);
          }
          setPreviewWidth(w, false);
        };
        const onUp = () => {
          window.removeEventListener("mousemove", onMove);
          window.removeEventListener("mouseup", onUp);
          handle.classList.remove("active");
          document.body.style.cursor = ""; document.body.style.userSelect = "";
          setPreviewWidth(m0.shell.getBoundingClientRect().width, true);
        };
        window.addEventListener("mousemove", onMove);
        window.addEventListener("mouseup", onUp);
      });
    });
  }
  function renderLibrary() {
    if (S._projectSidebarCollapsed) return "";
    const projects = S.boot?.projects || [];
    const trashCount = (S.trash || S.boot?.trash || []).length;
    const items = projects.map(p => {
      const active = S.project && p.id === S.project.id;
      const status = p.plan_status === "approved" ? L("Approved", "已批准") : L("Draft", "草案");
      const pending = p.pending_proposals ? ` · ${p.pending_proposals} ⏳` : "";
      return `<button type="button" class="vs-project-item ${active ? "active" : ""}" data-action="select-project" data-id="${esc(p.id)}" title="${esc(p.name)}">
        <span class="vs-p-name">${esc(p.name || p.topic || L("Untitled project", "未命名项目"))}</span>
        <span class="vs-p-meta"><span>${esc((p.region || "cn").toUpperCase())}</span><span>·</span><span>${esc(status)}${pending}</span>${p.session_count ? `<span>· ${p.session_count} ${L("chat", "对话")}</span>` : ""}</span>
      </button>`;
    }).join("");
    return `<aside class="vs-library" id="vsLibrary"${S._sideWidth ? ` style="width:${S._sideWidth}px"` : ""}>
      <div class="vs-brand">
        <div class="vs-brand-mark">${ICONS.film}</div>
        <div class="vs-brand-copy"><b>Video Studio</b><span>${L("Agent-led production, from idea to MP4", "智能体主导，从想法到成片")}</span></div>
      </div>
      <div class="vs-side-actions"><button type="button" class="vs-btn primary" style="flex:1" data-action="open-new-project">${icon("plus")}${L("New project", "新建项目")}</button></div>
      <div class="vs-side-label"><span>${L("Projects", "项目")}</span><span>${projects.length}</span></div>
      <div class="vs-project-list" id="vsProjectList">${items || `<div class="vs-empty-projects">${L("No projects yet. Describe your idea and create your first video project.", "还没有项目。直接写下你的主题，创建第一个视频项目。")}</div>`}</div>
      <div class="vs-side-footer">
        <button type="button" class="vs-btn ghost" data-action="open-trash">${icon("trash")}${L("Trash", "回收站")}<span class="vs-side-count">${trashCount}</span></button>
        <button type="button" class="vs-btn ghost" data-action="open-settings">${icon("settings")}${L("MiniMax keys & balance", "MiniMax 密钥与余额")}</button>
      </div>
    </aside>`;
  }
  function renderPlanOptionsWork() {
    const p = S.project, po = p.plan_options || {}, opts = po.options || [];
    const modeName = (mode) => String(mode || "").toLowerCase() === "manim" ? L("Manim vectors", "Manim 矢量") : (String(mode || "").toLowerCase() === "html" ? L("HTML motion", "HTML 动效") : L("H3 live-action feel", "H3 实拍感"));
    const cards = opts.map((o) => {
      const plan = o.plan || {}, scenes = plan.scenes || [], cast = plan.cast || [];
      const modes = [...new Set(scenes.map(sc => modeName(sc.visual_mode)))];
      const castNames = cast.filter(c => !["narrator"].includes(String(c.id || "").toLowerCase())).map(c => c.name || c.id).filter(Boolean).slice(0, 5).join(" · ");
      const scenePreview = scenes.map((sc, i) => {
        const lines = (sc.lines || []).map(l => String(l.text || "").trim()).filter(Boolean);
        return `<li><div class="vs-plan-scene-head"><span class="vs-scene-num">${String(i + 1).padStart(2, "0")}</span><b>${esc(sc.title || sc.id || "")}</b><small>${fmtNum(sc.duration_sec, 1)}s · ${esc(modeName(sc.visual_mode))}</small></div>${lines.length ? `<p>${esc(lines.join(" / ").slice(0, 240))}</p>` : `<p>${esc(String(sc.on_screen_text || sc.visual_prompt || "").slice(0, 180))}</p>`}<details><summary>${L("View this scene's prompts & details", "查看此镜的提示词与细节")}</summary><pre>${esc([sc.visual_prompt || "", sc.image_prompt ? "IMAGE PROMPT: " + sc.image_prompt : "", sc.h3_shot ? "H3 SHOT: " + JSON.stringify(sc.h3_shot) : "", sc.manim ? "MANIM: " + JSON.stringify(sc.manim) : "", sc.html ? "HTML: " + JSON.stringify(sc.html) : ""].filter(Boolean).join("\n\n"))}</pre></details></li>`;
      }).join("");
      return `<article class="vs-plan-option-card" data-plan-option="${esc(o.id || "")}"><div class="vs-plan-option-top"><span class="vs-plan-option-letter">${esc(o.label || "")}</span><div><div class="vs-kicker">${L("PLAN OPTION", "完整策划方案")}</div><h2>${esc(o.title || plan.title || "")}</h2></div><span class="vs-badge">${scenes.length} ${L("scenes", "镜")} · ${fmtNum(plan.duration_sec || o.duration_sec, 1)}s</span></div><p class="vs-plan-option-logline">${esc(o.logline || plan.logline || "")}</p><div class="vs-plan-option-meta"><span>🎬 ${esc(modes.join(" · "))}</span>${castNames ? `<span>👤 ${esc(castNames)}</span>` : ""}</div><details class="vs-plan-option-details" open><summary>${L("Complete executable storyboard · all scenes", "完整可执行分镜 · 全部镜头")}</summary><ol class="vs-plan-scene-list">${scenePreview}</ol></details><button type="button" class="vs-btn primary vs-plan-option-choose" data-action="plan-option-select" data-option="${escAttr(o.id || "")}">${L("Choose this plan · confirm scenes one by one →", "选择这个策划，逐镜确认 →")}</button></article>`;
    }).join("");
    return `<div class="vs-work vs-plan-options-work"><header class="vs-header"><div class="vs-project-title"><div class="vs-project-name-row"><b>${L("Choose the best plan", "选择最佳策划")}</b><span class="vs-badge green">${L("3 complete plans · nothing generated yet", "3 个完整方案 · 尚未开始制作")}</span></div><span>${esc(p.name || "")}</span></div><div class="vs-spacer"></div></header><main class="vs-main" id="vsMain"><div class="vs-plan-options-work"><div class="vs-revision-intro"><div><b>${L("DeepSeek prepared 3 complete executable plans", "DeepSeek 已生成 3 个完整可执行策划")}</b><span>${L("Compare the angle, structure and scene details below. Choosing one does not start rendering: Agent will help you confirm and optimize every scene in order first, and the final plan still needs your approval.", "比较下面的创意方向、结构和分镜细节。选择一个策划不会立刻开始渲染：Agent 会先按顺序陪你确认并优化每一个镜头，全部确认后仍需你最终批准方案。")}</span></div><span class="vs-badge">${L("Model", "模型")}: ${esc(po.model || "")}</span></div><div class="vs-plan-option-grid">${cards || `<div class="vs-card vs-muted">${L("No plan options found.", "没有找到策划方案。")}</div>`}</div></div></main></div>`;
  }
  function renderSceneReviewWork() {
    const p = S.project, sr = p.scene_review || {}, order = sr.order || [], idx = Number(sr.current_index || 0);
    const completed = sr.status === "completed" || idx >= order.length;
    const scenes = p.plan?.scenes || [];
    const confirmed = sr.confirmed || {};
    const steps = order.map((sid, i) => { const sc = scenes.find(x => x.id === sid) || {}; return `<div class="vs-scene-step ${i < idx ? "done" : (i === idx && !completed ? "current" : "")}"><span>${i < idx ? "✓" : i + 1}</span><b>${esc(sc.title || sid)}</b></div>`; }).join("");
    const header = `<header class="vs-header"><div class="vs-project-title"><div class="vs-project-name-row"><b>${L("Confirm scenes one by one", "逐镜确认细节")}</b><span class="vs-badge green">${completed ? L("All scenes confirmed", "全部镜头已确认") : L(`Scene ${idx + 1} / ${order.length}`, `第 ${idx + 1} / ${order.length} 镜`)}</span></div><span>${esc(p.name || "")}</span></div><div class="vs-spacer"></div></header>`;
    if (completed) {
      const rows = order.map((sid, i) => { const sc = scenes.find(x => x.id === sid) || {}; const cf = confirmed[sid] || {}; return `<li><span class="vs-scene-step done"><span>✓</span><b>${esc(sc.title || sid)}</b></span>${cf.notes ? `<small>${esc(cf.notes)}</small>` : ""}${(cf.choices || []).length ? `<div class="vs-small vs-muted">${esc((cf.choices || []).join(" · "))}</div>` : ""}</li>`; }).join("");
      return `<div class="vs-work vs-scene-review-work">${header}<main class="vs-main" id="vsMain"><div class="vs-scene-review-work"><div class="vs-revision-intro"><div><b>${L("All scenes are confirmed — final approval remains", "全部镜头已确认 · 等待你最终批准方案")}</b><span>${L("Your scene confirmations are saved. Clicking the button below approves this plan and resumes the normal production pipeline (free steps first; any paid cards still need your separate approval). You can also keep asking Agent in the right chat to refine anything first.", "你的逐镜确认已保存。点击下方按钮将最终批准这份方案并恢复正常制作流程（先执行免费步骤；任何付费卡片仍需另行批准）。批准前也可继续在右侧对话让 Agent 优化。")}</span></div><span class="vs-badge green">${order.length} / ${order.length}</span></div><div class="vs-scene-complete-card"><ol class="vs-scene-confirmed-list">${rows}</ol><div class="vs-row" style="margin-top:12px"><button type="button" class="vs-btn primary" data-action="approve-plan">${L("Approve plan & start production", "批准方案并开始制作")}</button></div></div></div></main></div>`;
    }
    const sid = order[idx]; const sc = scenes.find(x => x.id === sid) || {};
    const lineList = (sc.lines || []).map(l => `<li><b>${esc(l.cast_name || l.cast_id || "")}</b>：${esc(l.text || "")}</li>`).join("");
    const castIds = new Set(sc.cast_ids || []); const castList = (p.plan?.cast || []).filter(c => castIds.has(c.id)).map(c => `<div class="vs-production-cast-item"><b>${esc(c.name || c.id)}</b>${c.role ? `<span>${esc(c.role)}</span>` : ""}<small>${esc(c.description || "")}</small></div>`).join("");
    const h3 = sc.h3_shot && typeof sc.h3_shot === "object" ? sc.h3_shot : null;
    const shotHtml = h3 ? `<div class="vs-scene-shot"><div><b>${L("Subject", "主体")}</b> ${esc(h3.subject || "")}</div><div><b>${L("Opening state", "开场状态")}</b> ${esc(h3.opening_state || "")}</div>${(h3.action_beats || []).length ? `<div><b>${L("Action beats", "动作节拍")}</b><ul>${h3.action_beats.map(b => `<li>${esc(fmtNum(b.at_sec, 1))}s — ${esc(b.action || "")}</li>`).join("")}</ul></div>` : ""}<div><b>${L("Camera", "镜头")}</b> ${esc(typeof h3.camera === "string" ? h3.camera : JSON.stringify(h3.camera || {}))}</div><div><b>${L("Lighting", "光线")}</b> ${esc(h3.lighting || "")}</div><div><b>${L("Performance", "表演")}</b> ${esc(h3.performance || "")}</div><div><b>${L("Continuity", "连贯性")}</b> ${esc(h3.continuity || "")}</div>${sc.cast_consistency_exception ? `<div class="vs-warn-text"><b>${L("This scene's explicit character exception", "本镜明确的角色例外")}</b> ${esc(sc.cast_consistency_exception)}</div>` : ""}</div>` : `<div class="vs-small vs-muted">${L("No structured h3_shot for this scene (free local renderer or legacy plan).", "此镜没有结构化 h3_shot（免费本地渲染或旧版方案）。")}</div>`;
    const choiceDefs = [L("Tighten narration / pacing", "精简旁白 / 节奏"), L("Strengthen visual description", "强化画面描述"), L("Emphasize character action / expression", "突出人物动作 / 表情"), L("Adjust camera / transition", "调整镜头 / 转场"), L("Improve music / sound cues", "优化配乐 / 音效提示")];
    const picked = S.sceneReviewChoices[sid] || [];
    const chips = choiceDefs.map(v => `<button type="button" class="vs-revision-choice ${picked.includes(v) ? "selected" : ""}" data-action="scene-review-pick" data-scene="${esc(sid)}" data-value="${escAttr(v)}" aria-pressed="${picked.includes(v) ? "true" : "false"}">${picked.includes(v) ? "✓ " : ""}${esc(v)}</button>`).join("");
    const note = S.sceneReviewNotes[sid] || "";
    const conf = confirmed[sid];
    return `<div class="vs-work vs-scene-review-work">${header}<main class="vs-main" id="vsMain"><div class="vs-scene-review-work"><div class="vs-revision-intro"><div><b>${L("Agent will help you refine this scene before moving on", "Agent 会陪你把这个镜头确认清楚，再进入下一镜")}</b><span>${L("Review the details below. Pick optional directions and write what you want changed, then either ask Agent to optimize this scene or confirm it and continue. Nothing is rendered before all scenes are confirmed and the final plan is approved.", "先看下面的镜头细节。可以多选想调整的方向并写下补充说明，再让 Agent 按你的想法优化这一镜；满意后点确认进入下一镜。全部镜头确认并最终批准方案前不会渲染。")}</span></div></div><div class="vs-scene-steps">${steps}</div><div class="vs-scene-review-grid"><section class="vs-scene-detail-card"><div class="vs-scene-detail-head"><span class="vs-scene-num">${String(sc.index || idx + 1).padStart(2, "0")}</span><div><b>${esc(sc.title || "")}</b><small>${fmtNum(sc.duration_sec, 1)}s · ${esc(String(sc.visual_mode || "generated") === "manim" ? L("Manim free vector", "Manim 免费矢量") : (String(sc.visual_mode || "") === "html" ? L("HTML motion · free", "HTML 动效 · 免费") : L("H3 generated shot", "H3 生成镜头")))}</small></div></div><div class="vs-scene-detail-block"><h4>${L("Narration", "旁白 / 台词")}</h4><ul class="vs-scene-lines">${lineList || `<li class="vs-muted">${L("No narration in this scene.", "此镜没有旁白。")}</li>`}</ul></div>${castList ? `<div class="vs-scene-detail-block"><h4>${L("On-camera characters", "出镜角色")}</h4><div class="vs-production-cast-list">${castList}</div></div>` : ""}<div class="vs-scene-detail-block"><h4>${L("Visual direction", "画面与教学意图")}</h4>${sc.on_screen_text ? `<div><b>${L("On-screen text", "屏幕文字")}</b>：${esc(sc.on_screen_text)}</div>` : ""}${sc.purpose ? `<div><b>${L("Purpose", "镜头目的")}</b>：${esc(sc.purpose)}</div>` : ""}${sc.visual_prompt ? `<div><b>${L("Visual prompt", "画面描述")}</b>：${esc(sc.visual_prompt)}</div>` : ""}${sc.image_prompt ? `<details><summary>${L("Static hero image prompt", "静态主画面提示词")}</summary><pre>${esc(sc.image_prompt)}</pre></details>` : ""}${shotHtml}</div></section><section class="vs-scene-edit-card"><div class="vs-kicker">${L("YOUR TURN · SCENE DETAILS", "轮到你 · 确认这一镜")}</div><h3>${L("What would you like to adjust in this scene?", "这一镜还想怎么优化？")}</h3><div class="vs-revision-choices">${chips}</div><textarea class="vs-input vs-revision-input" data-scene-review-note="${escAttr(sid)}" rows="4" placeholder="${escAttr(L("e.g. Add a 2-second pause after the hook; make the character point at the character structure; keep the same outfit and the same warm ink style.","例如：开场钩子后加 2 秒停顿；让主角指着字形结构讲解；保持同一套服装和水墨暖色风格。"))}">${esc(note)}</textarea><div class="vs-small vs-muted">${L("These directions are for Agent optimization or recorded with your confirmation. They do not change the plan until Agent's proposed revision is approved, and the final plan still requires your approval.", "这些方向用于让 Agent 优化，或随你的确认一并记录。它们不会直接改动方案；Agent 的修订需要你批准，方案最终也仍需批准。")}</div><div class="vs-scene-edit-actions"><button type="button" class="vs-btn sm" data-action="scene-review-ask-agent" data-scene="${esc(sid)}" ${S.chatBusy ? "disabled" : ""}>${icon("spark")}${L("Ask Agent to optimize this scene with my notes →", "让 Agent 按我的想法优化这一镜 →")}</button><button type="button" class="vs-btn sm primary" data-action="scene-review-confirm" data-scene="${esc(sid)}">✓ ${L(idx === order.length - 1 ? "Confirm last scene" : "This scene is good · confirm & next", "这一镜没问题 · 确认并进入下一镜")} →</button></div><div class="vs-small vs-muted" style="margin-top:4px">${conf ? L("Already confirmed — waiting for next step.", "已确认，正在等待下一步。") : L("Confirming stores this confirmation; you can still ask Agent to refine later if needed.", "确认会保存本镜确认记录；之后仍可让 Agent 继续优化。")}</div></section></div></div></main></div>`;
  }
  function renderWork() {
    if (S.promptConsult && ((S.promptConsult.mode === "replan" && S.project) || S.promptConsult.final_prompt)) return renderPromptRevisionWork();
    if (S.project && S.project.plan_options && S.project.plan_options.status === "ready") return renderPlanOptionsWork();
    if (S.project && S.project.scene_review && S.project.plan_status !== "approved" && ["in_progress", "completed"].includes(S.project.scene_review.status)) return renderSceneReviewWork();
    if (!S.project) {
      return `<div class="vs-work"><div class="vs-header"><div class="vs-project-title"><b>Video Studio</b><span>${L("Video Agent plans · Manim animates · MiniMax creates", "视频智能体策划 · Manim 动画 · MiniMax 创作")}</span></div><div class="vs-spacer"></div><div class="vs-header-tools"><button type="button" class="vs-btn" data-action="open-settings">${icon("settings")}${L("Settings", "设置")}</button></div></div><main class="vs-main" id="vsMain">${renderWelcome()}</main></div>`;
    }
    const p = S.project, fmt = p.format || {};
    const region = p.region || "cn";
    if (!["produce", "edit", "audio", "history"].includes(S.tab)) S.tab = "produce";
    const running = p.running_jobs || 0;
    const tools = [
      running ? `<span class="vs-badge green"><span class="vs-dot"></span>${L("Generating", "生成中")} · ${running}</span>` : "",
      `<button type="button" class="vs-btn ghost sm" data-action="undo-last" title="${L("Undo the last change", "撤销上一步")}">${icon("undo")}${L("Undo", "撤销")}</button>`,
      `<button type="button" class="vs-btn ghost sm" data-action="open-settings">${icon("settings")}${L("Settings", "设置")}</button>`,
      `<button type="button" class="vs-btn primary sm" data-action="export-mp4" ${S.exporting ? "disabled" : ""}>${icon("download")}${S.exporting ? L("Exporting…", "导出中…") : L("Export MP4", "导出 MP4")}</button>`,
    ].join("");
    const audioCount = (p.plan?.cast || []).length + (p.assets || []).filter(a => ["music", "sfx"].includes(a.role)).length;
    const tabs = [
      ["produce", L("Produce", "制作"), (p.plan?.scenes || []).length],
      ["edit", L("Timeline", "剪辑"), (p.timeline?.tracks || []).reduce((n, t) => n + (t.clips?.length || 0), 0)],
      ["audio", L("Cast & Audio", "角色与声音"), audioCount],
      ["history", L("History", "历史"), (p.versions || []).length],
    ].map(([id, label, count]) => `<button type="button" class="vs-tab ${S.tab === id ? "active" : ""}" data-action="tab" data-tab="${id}">${label}<span class="vs-tab-count">${count}</span></button>`).join("");
    let body = "";
    if (S.tab === "edit") {
      body = `<main class="vs-main no-pad" id="vsMain">${renderEdit()}</main>`;
    } else {
      const view = S.tab === "audio" ? renderAudioTab() : (S.tab === "history" ? renderVersions() : renderProduce());
      body = `<main class="vs-main" id="vsMain">${view}</main>`;
    }
    return `<div class="vs-work">
      <header class="vs-header">
        <div class="vs-project-title"><div class="vs-project-name-row"><b>${esc(p.name || L("Untitled project", "未命名项目"))}</b><button type="button" class="vs-project-trash" data-action="trash-project" title="${L("Move this project to Trash", "将此项目移到回收站")}" aria-label="${L("Move this project to Trash", "将此项目移到回收站")}">${icon("trash")}</button></div><span>${esc(subjectName(p.subject))} · ${esc(planStatusLabel(p.plan_status))} · ${esc((p.template_ref?.id || "").replace("builtin-edu-", "").replace(/-/g, " "))}</span></div>
        <div class="vs-header-tools">
          <button type="button" class="vs-format-pill vs-folder-pill" data-action="open-project-folder" title="${escAttr(p.folder?.path || L("Project storage folder", "项目保存文件夹"))}">📁 ${L("Project folder", "项目文件夹")}${p.folder?.custom ? ` · ${L("custom", "自选")}` : ""}</button>
          <button type="button" class="vs-format-pill" data-action="open-format-modal" title="${L("Project format lock", "项目格式锁定")}">${esc(fmt.width)}×${esc(fmt.height)} · ${esc(fmt.fps)}fps</button>
          <button type="button" class="vs-format-pill" data-action="open-region-modal" title="${L("Primary billing/generation region", "主要计费与生成地区")}">${regionBadge(region)} ${L("region", "地区")}</button>
          ${tools}
        </div>
      </header>
      <nav class="vs-tabs" aria-label="Video Studio tabs">${tabs}</nav>
      ${body}
    </div>`;
  }
  function renderWelcome() {
    return `<section class="vs-empty vs-consult-left-empty">
      <span class="vs-badge green">${L("Video Agent · Prompt first", "视频智能体 · Prompt 先行")}</span>
      <h1>${L("Start with Video Agent on the right.", "请在右侧与视频智能体一起开始。")}</h1>
      <p>${L("Describe your idea in the conversation. Refine it together, review and edit the final prompt, and approve it before any project is created or changed. Paid actions still need their own approval cards.", "在右侧对话中说出想法，与视频智能体一起完善 Prompt；审阅并批准最终 Prompt 之后，才会创建或修改项目。付费动作仍需单独批准。")}</p>
    </section>`;
  }

  // ---------------------------------------------------------------------
  // Plan tab
  // ---------------------------------------------------------------------
  function sceneIsFinal(s) {
    if (!s) return false;
    if (sceneUsesManim(s)) return sceneManimReady(s);
    if (sceneUsesHtml(s)) return sceneHtmlReady(s);
    if (s.quality_tier === "final") return true;
    if (s.quality_tier) return false;
    const cfg = S.project?.settings || {}, gen = s.generation || {};
    return !!(gen.model && gen.model === cfg.video_model && gen.resolution === cfg.video_resolution && (s.video_asset_ids || []).length);
  }
  function batchWorkflowState() {
    const p = S.project || {}, allScenes = p.plan?.scenes || [];
    const scenes = allScenes.filter(s => !sceneUsesManim(s) && !sceneUsesHtml(s));
    const manimScenes = allScenes.filter(sceneUsesManim);
    const htmlScenes = allScenes.filter(sceneUsesHtml);
    const total = scenes.length;
    const caps = capsFor(p.region || "cn") || {}; const settings = p.settings || {};
    let previewModel = caps.video?.[settings.preview_model] ? settings.preview_model : (caps.video?.["MiniMax-H3-Lite"] ? "MiniMax-H3-Lite" : Object.keys(caps.video || {})[0]);
    let previewRes = previewModel ? (caps.video?.[previewModel]?.resolutions?.[settings.preview_resolution] ? settings.preview_resolution : (caps.video?.[previewModel]?.resolutions?.["480P"] ? "480P" : Object.keys(caps.video?.[previewModel]?.resolutions || {})[0])) : "";
    const rate = Number(caps.video?.[previewModel]?.resolutions?.[previewRes] || 0);
    const finalScenes = scenes.filter(sceneIsFinal);
    const nonFinal = scenes.filter(s => !sceneIsFinal(s));
    const finalReady = finalScenes.length, keyNeed = nonFinal.length;
    const keyReady = nonFinal.filter(s => s.keyframe_status === "approved" && !!s.keyframe_approved_asset_id).length;
    const previewCost = nonFinal.reduce((sum, s) => sum + rate * Math.min(15, Math.max(4, Math.round(Number(s.duration_sec) || 5))), 0);
    const imageModel = caps.image?.[settings.image_model] ? settings.image_model : (caps.image?.["MiniMax-H3-Image"] ? "MiniMax-H3-Image" : Object.keys(caps.image || {})[0]);
    const imageUnit = Number(caps.image?.[imageModel]?.typical_image_price || 0);
    return {
      p, scenes, allScenes, manimScenes, htmlScenes, manimCount: manimScenes.length, htmlCount: htmlScenes.length, nonFinal, total, caps, settings, previewModel, previewRes, previewCost, imageModel, imageUnit,
      keyReady, keyNeed, keyMissing: keyNeed - keyReady, finalReady,
      previewReady: scenes.filter(s => sceneIsFinal(s) || s.quality_tier === "preview").length,
      activeKinds: new Set((p.jobs || []).filter(j => ["queued", "running"].includes(j.status)).map(j => j.kind)),
      pendingKinds: new Set((p.proposals || []).filter(x => x.status === "pending").map(x => x.kind)),
    };
  }
  function batchWorkflowHtml() {
    const st = batchWorkflowState();
    if (!st.total) {
      return "";
    }
    const { total, manimCount, htmlCount, keyReady, keyNeed, keyMissing, previewReady, finalReady, activeKinds, pendingKinds, previewModel, previewRes, previewCost } = st;
    const sym = st.caps.symbol || "¥";
    const allKeyReady = keyMissing === 0, allFinal = finalReady === total;
    const keyName = "batch_keyframes", prevName = "batch_video_preview", upName = "batch_video_upgrade";
    const keyBusy = activeKinds.has(keyName) || pendingKinds.has(keyName);
    const prevBusy = activeKinds.has(prevName) || pendingKinds.has(prevName);
    const upBusy = activeKinds.has(upName) || pendingKinds.has(upName);
    let keyLabel;
    if (keyBusy) keyLabel = pendingKinds.has(keyName) ? L("Key-image card awaiting approval", "关键图卡片待批准") : L("Generating key images…", "正在生成关键图…");
    else if (keyNeed === 0) keyLabel = L("All clips are final quality ✓", "全部片段已是最终质量 ✓");
    else if (keyReady === keyNeed) keyLabel = L("Regenerate all remaining key images", "重新生成剩余全部关键图");
    else if (keyReady > 0) keyLabel = L("Generate missing key images", "生成缺失的关键图");
    else keyLabel = L("Generate all needed key images", "生成全部所需关键图");
    if (!keyBusy && keyNeed > 0 && st.imageUnit) keyLabel += ` · ≈${sym}${((keyMissing || keyNeed) * st.imageUnit).toFixed(2)}`;
    const prevBase = finalReady > 0 && !allFinal
      ? L(`Generate ${keyNeed} remaining clips · cheap preview`, `一键生成剩余 ${keyNeed} 个低价预览`)
      : (previewReady === total ? L("Regenerate cheap previews", "重新生成低价预览") : L("Generate all clips · cheap preview", "一键生成全部低价预览"));
    const prevLabel = prevBusy
      ? (pendingKinds.has(prevName) ? L("Preview card awaiting approval", "预览卡片待批准") : L("Generating preview clips…", "正在生成预览片段…"))
      : prevBase + (keyNeed > 0 && previewCost ? ` · ≈${sym}${previewCost.toFixed(2)}` : "");
    const upLabel = upBusy
      ? (pendingKinds.has(upName) ? L("Upgrade card awaiting approval", "升级卡片待批准") : L("Upgrading the remaining clips…", "正在升级剩余片段…"))
      : (allFinal ? L("All clips are final quality ✓", "全部片段已是最终质量 ✓")
        : L(`Upgrade remaining ${total - finalReady} clips with better model…`, `用更好模型升级剩余 ${total - finalReady} 个片段…`));
    const keptNote = finalReady > 0 && keyNeed > 0
      ? L(`${finalReady} final-quality clip(s) from earlier are kept. Only the remaining ${keyNeed} scene(s) are processed by this workflow.`, `已保留 ${finalReady} 个以前的最终质量片段；本流程只处理剩余 ${keyNeed} 个镜头。`) : "";
    const keyDone = keyNeed === 0 || (allKeyReady && keyReady > 0);
    const manimNote = (manimCount + htmlCount) ? `<div class="vs-small vs-muted" style="margin-top:7px">${L(`${manimCount} Manim + ${htmlCount} HTML/GSAP scene(s) are handled by the free local cards above and excluded from these paid batches.`, `有 ${manimCount} 个 Manim + ${htmlCount} 个 HTML/GSAP 镜头由上方免费本地卡片处理，不进入这里的付费批量生成。`)}</div>` : "";
    const lk = S.lookbook || { total: 0, approved: 0, awaiting_review: 0, missing: 0, needs_remake: 0 };
    return `<div class="vs-workflow-card">
      <div class="vs-workflow-head"><div><div class="vs-section-title" style="margin:0">${L("Keyframe-first production flow", "关键图优先制作流程")}<span class="vs-section-sub">${L("get every look approved before paying for motion", "先把每个镜头的画面定下来，再为动态付费")}</span></div><div class="vs-small vs-muted" style="margin-top:4px">${L("Each stage creates one free review card. Nothing is submitted to MiniMax until you approve that card.", "每一步只创建一张免费的待批准卡片；批准后才会提交 MiniMax，并同时处理全部镜头。")}</div></div><span class="vs-badge green">${L("3-stage batch", "三阶段批量制作")}</span></div>
      ${keptNote ? `<div class="vs-small vs-muted" style="margin-top:7px">${esc(keptNote)}</div>` : ""}
      ${manimNote}
      <div class="vs-lookbook-cta"><div class="vs-lookbook-cta-copy"><b>${L("Still Lookbook", "Still Lookbook")} · ${lk.approved || 0} / ${lk.total || 0} ${L("hero pictures confirmed", "张主画面已确认")}</b><span>${L("One reviewed hero still per H3 scene. Generate missing ones in one itemised card, then confirm, refine or ask for a new candidate before any paid video card.", "每个 H3 镜头一张经审阅的主画面。缺失时可一次生成（一张逐项报价卡片），然后确认、微调或要求新候选，之后才能创建付费视频卡片。")}</span></div><button type="button" class="vs-btn sm accent" data-action="open-lookbook">${icon("spark")}${L("Open Still Lookbook", "打开 Still Lookbook")}${(lk.awaiting_review || lk.needs_remake) ? ` · ${lk.awaiting_review || 0} ${L("to confirm", "待确认")}${lk.needs_remake ? ` · ${lk.needs_remake} ${L("to remake", "需重做")}` : ""}` : ""}</button></div>
      <div class="vs-workflow-grid">
        <div class="vs-workflow-step ${keyDone ? "ready" : ""}">
          <div class="vs-workflow-step-head"><span class="vs-workflow-num">1</span><b>${L("Key images", "先出关键图")}</b><span class="vs-workflow-count">${keyNeed === 0 ? "✓" : `${keyReady} / ${keyNeed}`}</span></div>
          <p>${keyNeed === 0 ? L("Every clip is already final quality. No new key images are needed for this batch.", "全部片段已是最终质量，本批次无需再生成关键图。") : L("Every remaining clip gets a reviewable opening frame. Scenes are generated in order so each new key image can reference the previous one, the previous final clip or the cast photos.", "每个待制作镜头先有一张可检查的起始画面。关键图按顺序生成，后一镜会自动引用前一镜关键图、前一最终片段画面或角色参考照。")}</p>
          <button type="button" class="vs-btn sm ${keyDone ? "ghost" : "primary"}" data-action="open-lookbook">${icon("film")}${L("Review pictures in right Agent panel →", "在右侧 Agent 面板审阅画面 →")}</button>
          <div class="vs-small vs-muted">${keyNeed === 0 ? L("No new stills needed for this batch.", "本批次不需要新的主画面。") : L("Each generated picture waits for your explicit confirmation in Still Lookbook before H3 video is unlocked.", "每张生成的主画面都会在 Still Lookbook 等你明确确认，之后才解锁 H3 视频。")}</div>
        </div>
        <div class="vs-workflow-step ${previewReady === total ? "ready" : ""}">
          <div class="vs-workflow-step-head"><span class="vs-workflow-num">2</span><b>${L("Cheap preview clips", "一键低价预览")}</b><span class="vs-workflow-count">${previewReady} / ${total}</span></div>
          <p>${L("One approval starts the remaining clips in parallel with", "一次批准，用低价模型同时生成剩余镜头：")} <b>${esc(previewModel || "—")} ${esc(previewRes || "")}</b>. ${L("Each confirmed key picture is used in its chosen anchor mode (first-frame by default); clips already final are kept.", "每张关键图作为对应片段的首帧；已是最终质量的片段会保留。")}</p>
          <button type="button" class="vs-btn sm ${allKeyReady && previewReady < total && !allFinal ? "accent" : "ghost"}" data-action="batch-preview" ${!allKeyReady || prevBusy || keyNeed === 0 ? "disabled" : ""}>${esc(prevLabel)}</button>
          <div class="vs-small vs-muted">${!allKeyReady ? L("Generate all needed key images first.", "请先生成全部所需关键图。") : (allFinal ? L("Every clip is already final quality.", "全部片段已是最终质量。") : (finalReady > 0 ? L("Existing final clips are kept; previews are generated only for the remaining scenes.", "已有最终片段会保留，只为其餘镜头生成低价预览。") : L("Preview clips are drafts; check pacing, composition and continuity before upgrading.", "预览片段只是草稿；先看节奏、构图和连贯性，满意后再升级。")))}</div>
        </div>
        <div class="vs-workflow-step ${allFinal || previewReady === total ? "ready" : ""}">
          <div class="vs-workflow-step-head"><span class="vs-workflow-num">3</span><b>${L("Upgrade with a better model", "好模型最终升级")}</b><span class="vs-workflow-count">${finalReady} / ${total}</span></div>
          <p>${L("If you are happy with the preview set, approve one batch rerun with your final model. Each remaining clip reuses its approved key image, shot prompt and duration; new takes replace previews as they complete.", "满意预览后，一次批准用最终模型重做剩余镜头。每镜沿用已批准的关键图、提示词和时长；升级片段完成后替换预览，旧版本仍可恢复。")}</p>
          <button type="button" class="vs-btn sm ${previewReady === total && !allFinal ? "primary" : "ghost"}" data-action="batch-upgrade-open" ${previewReady !== total || upBusy || allFinal ? "disabled" : ""}>${esc(upLabel)}</button>
          <div class="vs-small vs-muted">${previewReady !== total ? L("Finish the cheap preview set first.", "请先完成低价预览套装。") : (allFinal ? L("Every clip is final quality.", "全部片段已是最终质量。") : L("The upgrade is a full-price generation for the remaining clips and only starts after you approve its card.", "升级会按剩余镜头的新生成计费，只有批准升级卡片后才会提交。"))}</div>
        </div>
      </div>
    </div>`;
  }
  function manimWorkflowHtml() {
    const p = S.project; if (!p) return "";
    const scenes = (p.plan?.scenes || []).filter(sceneUsesManim);
    if (!scenes.length) return "";
    const rt = manimRuntime(); const available = rt.available !== false;
    const pendingKinds = new Set((p.proposals || []).filter(x => x.status === "pending").map(x => x.kind));
    const activeKinds = new Set((p.jobs || []).filter(j => ["queued", "running"].includes(j.status)).map(j => j.kind));
    const batchBusy = activeKinds.has("batch_manim"), batchPending = pendingKinds.has("batch_manim");
    const readyCount = scenes.filter(sceneManimReady).length;
    const validScenes = scenes.filter(manimHasBeats);
    const invalidCount = scenes.length - validScenes.length;
    const missing = validScenes.filter(s => !sceneManimReady(s));
    const pendingSceneIds = new Set((p.proposals || []).filter(x => x.status === "pending" && x.kind === "manim").map(x => x.params?.scene_id));
    const targets = (missing.length ? missing : validScenes).filter(s => !pendingSceneIds.has(s.id));
    const allDone = readyCount === scenes.length;
    const canBatch = available && !allDone && targets.length > 0 && !batchBusy && !batchPending;
    const sym = p.quote?.symbol || "¥"; const savings = Number(p.quote?.manim_savings?.amount || 0);
    let label;
    if (!available) label = L("Local Manim needs setup", "本地 Manim 尚未就绪");
    else if (batchBusy) label = L("Rendering Manim locally…", "正在本地渲染 Manim…");
    else if (batchPending) label = L("Manim card awaiting approval", "Manim 卡片待批准");
    else if (allDone) label = L("All Manim scenes rendered ✓", "全部 Manim 镜头已渲染 ✓");
    else if (missing.length) label = L(`Render ${missing.length} Manim scene(s) · free`, `免费渲染 ${missing.length} 个 Manim 镜头`);
    else label = L("Render remaining Manim scenes · free", "免费渲染剩余 Manim 镜头");
    const rows = scenes.map(s => {
      const beats = s.manim?.beats || []; const ready = sceneManimReady(s);
      const status = !manimHasBeats(s) ? `<span class="vs-badge red">${L("needs storyboard", "缺少动画分镜")}</span>` : ready ? `<span class="vs-badge green">✓ ${L("rendered", "已渲染")}</span>` : `<span class="vs-badge">${L("planned", "待渲染")}</span>`;
      const kinds = beats.map(b => manimKindLabel(b.kind)).slice(0, 4).join(" / ") || "—";
      return `<button type="button" class="vs-manim-scene-row" data-action="scene-manim" data-scene="${esc(s.id)}" ${available ? "" : "disabled"} title="${escAttr(L("Open Manim options", "打开 Manim 选项"))}">
        <span class="vs-scene-num">${String(s.index || "").padStart(2, "0")}</span>
        <span class="vs-manim-scene-copy"><b>${esc(s.title || "")}</b><small>${esc(beats.length)} ${L("beats", "个动画")} · ${esc(manimThemeLabel(s.manim?.theme))} · ${esc(kinds)}</small></span>
        ${status}
      </button>`;
    }).join("");
    return `<div class="vs-workflow-card vs-manim-card">
      <div class="vs-workflow-head"><div><div class="vs-section-title" style="margin:0">${L("Manim vector scenes", "Manim 矢量动画镜头")}<span class="vs-section-sub">${L("formulas · graphs · character & word history · timelines", "公式 · 图像 · 汉字/词源 · 时间线")}</span></div>
        <div class="vs-small vs-muted" style="margin-top:4px">${available ? L("This plan assigns vector-native animation to these beats. Approve one free card and Manim renders on this computer — no MiniMax video or keyframe charge.", "方案已为这些知识点安排矢量动画。批准一张免费卡片后，由本机 Manim 渲染，不产生 MiniMax 视频或关键帧费用。") : L("These scenes are planned for local vector animation, but the renderer needs a one-time setup.", "这些镜头已规划为本地矢量动画，但渲染器还需要一次安装配置。")}</div></div>
        <span class="vs-badge ${available ? "green" : "warn"}">${available ? `Manim ${esc(rt.manim_version || "")} · ${L("local & free", "本地免费")}` : L("setup needed", "需安装")}</span></div>
      ${available ? "" : `<div class="vs-small vs-manim-setup"><b>${L("How to enable the free renderer:", "如何启用免费渲染器：")}</b> ${esc(rt.install_hint || "")}</div>`}
      ${savings > 0 ? `<div class="vs-manim-saving"><b>${L("Estimated paid-API savings", "预计节省的付费 API 费用")} ${esc(sym + fmtNum(savings, 2))}</b><span>${L("video + keyframes excluded for Manim scenes", "已从 Manim 镜头中扣除视频与关键帧费用")}</span></div>` : ""}
      <div class="vs-manim-scene-list">${rows}</div>
      <div class="vs-row" style="margin-top:9px"><button type="button" class="vs-btn sm ${allDone ? "ghost" : "accent"}" data-action="manim-batch" ${canBatch ? "" : "disabled"}>${batchBusy ? `<span class="vs-spinner" style="width:12px;height:12px"></span>` : icon("play")}${esc(label)}</button>
        <span class="vs-small vs-muted">${invalidCount ? L(`${invalidCount} scene(s) need a valid scoreboard — open a scene to add one or edit the plan.`, `有 ${invalidCount} 个镜头缺少有效动画分镜——可打开该镜头补充，或编辑方案。`) : L("Standard quality matches the project canvas. Draft (long edge 1280) is also free.", "标准画质对齐项目画布；草稿模式（长边 1280）同样免费。")}</span>
      </div>
    </div>`;
  }
  function htmlWorkflowHtml() {
    const p = S.project; if (!p) return "";
    const scenes = (p.plan?.scenes || []).filter(sceneUsesHtml); if (!scenes.length) return "";
    const rt = S.boot?.html_runtime || {}; const available = rt.available !== false;
    const pendingKinds = new Set((p.proposals || []).filter(x => x.status === "pending").map(x => x.kind));
    const activeKinds = new Set((p.jobs || []).filter(j => ["queued", "running"].includes(j.status)).map(j => j.kind));
    const batchBusy = activeKinds.has("batch_html"), batchPending = pendingKinds.has("batch_html");
    const readyCount = scenes.filter(sceneHtmlReady).length, validScenes = scenes.filter(htmlHasBeats), invalidCount = scenes.length - validScenes.length;
    const missing = validScenes.filter(s => !sceneHtmlReady(s));
    const pendingSceneIds = new Set((p.proposals || []).filter(x => x.status === "pending" && x.kind === "html").map(x => x.params?.scene_id));
    const targets = (missing.length ? missing : validScenes).filter(s => !pendingSceneIds.has(s.id));
    const allDone = readyCount === scenes.length;
    const canBatch = available && !allDone && targets.length > 0 && !batchBusy && !batchPending;
    let label;
    if (!available) label = L("HTML renderer needs setup", "HTML 渲染器尚未就绪");
    else if (batchBusy) label = L("Rendering HTML motion locally…", "正在本地渲染 HTML 动效…");
    else if (batchPending) label = L("HTML card awaiting approval", "HTML 卡片待批准");
    else if (allDone) label = L("All HTML scenes rendered ✓", "全部 HTML 镜头已渲染 ✓");
    else if (missing.length) label = L(`Render ${missing.length} HTML scene(s) · free`, `免费渲染 ${missing.length} 个 HTML 镜头`);
    else label = L("Render HTML scenes · free", "免费渲染 HTML 镜头");
    const ds = p.plan?.design_system || {};
    const rows = scenes.map(s => {
      const beats = s.html?.beats || [], ready = sceneHtmlReady(s);
      const status = !htmlHasBeats(s) ? `<span class="vs-badge red">${L("needs storyboard", "缺少动效分镜")}</span>` : ready ? `<span class="vs-badge green">✓ ${L("rendered", "已渲染")}</span>` : `<span class="vs-badge">${L("planned", "待渲染")}</span>`;
      const kinds = beats.map(b => htmlKindLabel(b.kind)).slice(0, 4).join(" / ") || "—";
      return `<button type="button" class="vs-manim-scene-row vs-html-scene-row" data-action="scene-html" data-scene="${esc(s.id)}" ${available ? "" : "disabled"} title="${escAttr(L("Open HTML motion options", "打开 HTML 动效选项"))}">
        <span class="vs-scene-num">${String(s.index || "").padStart(2, "0")}</span><span class="vs-manim-scene-copy"><b>${esc(s.title || "")}</b><small>${esc(beats.length)} ${L("beats", "个动画")} · ${esc(kinds)}</small></span>${status}</button>`;
    }).join("");
    return `<div class="vs-workflow-card vs-manim-card vs-html-card">
      <div class="vs-workflow-head"><div><div class="vs-section-title" style="margin:0">${L("HTML / CSS / GSAP motion scenes", "HTML / CSS / GSAP 动效镜头")}<span class="vs-section-sub">${L("kinetic type · cards · stats · bars · timelines", "动态字 · 卡片 · 数据 · 柱状图 · 时间线")}</span></div>
        <div class="vs-small vs-muted" style="margin-top:4px">${available ? L("DeepSeek chooses HTML motion for web/UI/data/topic explainers. Rendered locally by Playwright Chromium with GSAP; no MiniMax video or keyframe charge and the same design system as Manim.", "DeepSeek 会为网感/UI/数据/主题解释类镜头选择 HTML 动效。由本机 Playwright Chromium + GSAP 渲染，不产生 MiniMax 视频或关键帧费用，并与 Manim 共用同一设计系统。") : esc(rt.install_hint || L("Install the local renderer dependencies.", "请安装本地渲染依赖。"))}</div></div>
        <span class="vs-badge ${available ? "green" : "warn"}">${available ? `HTML · GSAP · ${L("local & free", "本地免费")}` : L("setup needed", "需安装")}</span></div>
      <div class="vs-theme-strip"><span>${L("Shared design system", "统一设计系统")}</span><b>${esc(manimThemeLabel(ds.preset || "paper"))}</b><small>${L("font", "字体")} ${esc(ds.font || "sans")} · ${L("radius", "圆角")} ${esc(ds.radius || 22)} · ${esc(L("fits this project's Manim scenes", "与项目 Manim 镜头使用同一调色板"))}</small></div>
      <div class="vs-manim-scene-list">${rows}</div>
      <div class="vs-row" style="margin-top:9px"><button type="button" class="vs-btn sm ${allDone ? "ghost" : "accent"}" data-action="html-batch" ${canBatch ? "" : "disabled"}>${batchBusy ? `<span class="vs-spinner" style="width:12px;height:12px"></span>` : icon("play")}${esc(label)}</button><span class="vs-small vs-muted">${invalidCount ? L(`${invalidCount} scene(s) need valid HTML beats — open a scene to add them or edit the plan.`, `有 ${invalidCount} 个镜头缺少有效 HTML 分镜——可打开补充或编辑方案。`) : L("Custom HTML is optional and runs offline in a sandboxed browser context.", "自定义 HTML 为可选项，会在离线的沙盒浏览器环境中渲染。")}</span></div>
    </div>`;
  }
  function productionProgress(p = S.project) {
    const scenes = p?.plan?.scenes || [], tracks = p?.timeline?.tracks || [];
    const videoTrack = tracks.find(t => t.type === "video") || { clips: [] };
    const titleClips = tracks.filter(t => t.type === "title").flatMap(t => t.clips || []);
    const clipSceneIds = new Set((videoTrack.clips || []).map(c => c.scene_id).filter(Boolean));
    const manim = scenes.filter(sceneUsesManim), html = scenes.filter(sceneUsesHtml), live = scenes.filter(s => !sceneUsesManim(s) && !sceneUsesHtml(s));
    const manimReady = manim.filter(sceneManimReady).length;
    const htmlReady = html.filter(sceneHtmlReady).length;
    const keyReady = live.filter(s => s.keyframe_status === "approved" && !!s.keyframe_approved_asset_id).length;
    const liveFinal = live.filter(s => sceneIsFinal(s) && !s.video_needs_remake).length;
    const livePreviewReady = live.filter(s => !s.video_needs_remake && (sceneIsFinal(s) || s.quality_tier === "preview")).length;
    const needsRemake = live.filter(s => !!s.video_needs_remake).length;
    const visualReady = manimReady + htmlReady + livePreviewReady;
    const coveredScenes = scenes.filter(s => sceneManimReady(s) || sceneHtmlReady(s) || clipSceneIds.has(s.id) || !!s.active_video_asset_id).length;
    const lines = scenes.flatMap(s => s.lines || []);
    const voiced = lines.filter(l => !!l.audio_asset_id).length;
    const pending = (p?.proposals || []).filter(x => x.status === "pending");
    const running = (p?.jobs || []).filter(j => ["queued", "running"].includes(j.status));
    const pendingPaid = pending.filter(x => Number(x.cost?.amount || 0) > 0);
    const pendingCost = pendingPaid.reduce((n, x) => n + Number(x.cost?.amount || 0), 0);
    const exported = (p?.assets || []).some(a => a.kind === "export" || a.role === "export");
    return { scenes, manim, html, live, manimCount: manim.length, manimReady, manimMissing: manim.length - manimReady, htmlCount: html.length, htmlReady, htmlMissing: html.length - htmlReady, liveCount: live.length,
      liveFinal, livePreviewReady, keyReady, needsRemake, visualReady, visualTotal: scenes.length, coveredScenes, lineCount: lines.length, voiced,
      pending, running, pendingPaid, pendingCost, exported, planApproved: p?.plan_status === "approved",
      unresolved: (p?.plan?.unresolved_questions || []).length, hasCut: (videoTrack.clips || []).length + titleClips.length > 0 };
  }
  function issueIsAdvisory(issue) {
    return ["info", "advisory", "note"].includes(String(issue?.severity || "").trim().toLowerCase());
  }
  function qualityBlockingOpenIssues(q) {
    return ((q?.issues) || []).filter(i => !["fixed", "requested"].includes(i.status) && !issueIsAdvisory(i));
  }
  function qualityReviewPassed(q) {
    const status = q?.status || "";
    if (status === "passed" || status === "passed_with_notes") return true;
    if (status === "needs_attention" && !qualityBlockingOpenIssues(q).length && !(q.issues || []).some(i => i.status === "requested")) return true;
    return false;
  }
  function nextProductionStep(p = S.project) {
    const g = productionProgress(p);
    const pendingActionKind = { "manim-batch": "batch_manim", "html-batch": "batch_html", "batch-keyframes": "batch_keyframes", "batch-preview": "batch_video_preview", "batch-upgrade-open": "batch_video_upgrade" };
    const step = (label, action, title, detail, extra = {}) => {
      const kind = pendingActionKind[action];
      if (kind && g.pending.some(x => x.kind === kind)) {
        return { label: L("Review pending visual card", "查看待批准的视觉卡片"), action: "open-agent", title: L("An approval is waiting", "有一张卡片等待批准"),
          detail: L("The Video Agent panel already has the costed card for this step. Approve it there to start the local job.", "右侧 Video Agent 面板已有这一步的卡片；批准后才会开始本地渲染或生成。") };
      }
      return { label, action, title, detail, ...extra };
    };
    if (!g.planApproved) {
      if (g.unresolved) return step(L("Answer open questions", "回答待确认问题"), "answer-plan-questions", L("Confirm details with DeepSeek", "和 DeepSeek 确认方案细节"), L("DeepSeek asked a few questions while planning (for example subtitle language or style). Answer them here and it will refine the plan around your choices; the plan cannot be approved until they are answered.", "DeepSeek 在策划阶段提出了几个需要你确认的细节（例如字幕语言、风格等）。回答后会按你的选择完善方案；这些问题解决前方案不会自动批准。"));
      return step(L("Approve plan", "批准方案"), "approve-plan", L("Approve the production plan", "批准制作方案"), L("Check the story, cast, voices and budget once. This unlocks visual production and keeps paid actions approval-gated.", "先确认故事、角色、声音与预算。批准后进入制作；所有付费动作仍需单独批准卡片。"));
    }
    if (g.htmlMissing > 0) {
      const valid = g.html.filter(htmlHasBeats);
      if (!valid.length) return step(L("Fix HTML scoreboards", "补充 HTML 分镜"), "edit-plan", L("Add HTML motion beats to your web scenes", "为 HTML 动效镜头补充模板分镜"), L("These scenes are marked HTML but have no scoreboard yet. Edit the plan or ask the Video Agent to draft cards, stats, bars, kinetic type or steps.", "这些镜头标记为 HTML，但缺少动效分镜；请编辑方案或让视频智能体起草卡片、数据、图表、动态字或步骤。"));
      const hr = S.boot?.html_runtime || S.html || {};
      if (hr.available === false) return step(L("HTML renderer needs setup", "HTML 渲染器需要安装"), "edit-plan", L("Local HTML/CSS/GSAP needs setup", "本地 HTML/CSS/GSAP 需要安装"), hr.install_hint || L("Run npm install and install Playwright Chromium, then restart Video Studio.", "请执行 npm install 并安装 Playwright Chromium 后重启 Video Studio。"));
      return step(L(`Render ${Math.min(valid.length, g.htmlMissing)} HTML scene(s) · free`, `免费渲染 ${Math.min(valid.length, g.htmlMissing)} 个 HTML 镜头`), "html-batch", L("Render the web-motion scenes locally", "在本地渲染网感动效镜头"), L("HTML/CSS/GSAP renders with Playwright Chromium on this computer. One free approval; all scenes share the project design system and no MiniMax video/keyframe credits are used.", "使用本机 Playwright Chromium 渲染 HTML/CSS/GSAP。只需批准一次免费卡片；所有镜头共用项目设计系统，不消耗 MiniMax 视频或关键帧费用。"));
    }
    if (g.manimMissing > 0) {
      const valid = g.manim.filter(manimHasBeats);
      if (!valid.length) return step(L("Fix Manim scoreboards", "补充 Manim 分镜"), "edit-plan", L("Add Manim beats to your vector scenes", "为矢量镜头补充动画分镜"), L("These scenes are marked Manim but have no scoreboard yet. Edit the plan or ask the Video Agent to draft them.", "这些镜头标记为 Manim，但缺少动画分镜；请编辑方案或让 Video Agent 起草。"));
      if (manimRuntime().available === false) return step(L("Edit plan", "编辑方案"), "edit-plan", L("Local Manim needs a one-time setup", "本地 Manim 需要一次安装配置"), manimRuntime().install_hint || L("Install the optional Manim runtime, then restart Video Studio.", "安装可选的 Manim 运行时后重启 Video Studio。"));
      return step(L(`Render ${Math.min(valid.length, g.manimMissing)} Manim scene(s) · free`, `免费渲染 ${Math.min(valid.length, g.manimMissing)} 个 Manim 镜头`), "manim-batch", L("Render the vector scenes locally", "在本地渲染矢量镜头"), L("Manim renders crisp character/word/formula animation on this computer. Approve one free card; no MiniMax video or keyframe credits are used.", "Manim 在本机渲染清晰的汉字/词源/公式动画；批准一张免费卡片即可，不消耗 MiniMax 视频或关键帧费用。"));
    }
    if (g.liveCount > 0) {
      const pendingStills = g.live.filter(s => (!sceneIsFinal(s) || s.video_needs_remake) && (s.keyframe_status !== "approved" || !s.keyframe_approved_asset_id));
      if (pendingStills.length) return step(L(`Review ${pendingStills.length} picture(s) in right Agent panel →`, `在右侧 Agent 面板确认 ${pendingStills.length} 张关键画面 →`), "open-lookbook", L("Confirm the pictures before paying for motion", "先确认静态关键画面，再为动态付费"), L("Every H3 scene needs one reviewed hero still. Generate missing stills with one itemised card, then confirm each picture (or ask for a new take / refine / another candidate). The paid video card stays locked until confirmed; this prevents wasting H3 seconds on the wrong look.", "每个 H3 镜头都需要一张经你确认的主画面。用一张逐项报价的卡片生成缺失主图，然后逐张确认（或要求重绘 / 微调 / 另一个候选）。未确认前付费视频卡片保持锁定，避免把 H3 秒数浪费在错误的画面上。"));
      const staleVideos = g.live.filter(s => s.video_needs_remake && s.keyframe_status === "approved" && !!(s.video_asset_ids?.length || s.generation || s.active_video_asset_id));
      if (staleVideos.length) return step(L(`Remake ${staleVideos.length} H3 clip(s) from the new confirmed pictures`, `按新确认画面重做 ${staleVideos.length} 个 H3 镜头`), "open-lookbook", L("The confirmed look changed", "已确认的画面变了"), L("A new picture was confirmed after the existing clip was generated. The old clip is still on the timeline and marked for remake; nothing is charged automatically. Open Still Lookbook and create a new H3 video card for each affected scene, then approve it when ready.", "现有视频生成后又确认了新的关键画面，旧视频仍在时间线上并标记为需重做；系统不会自动扣费。打开 Still Lookbook，为受影响镜头创建新的 H3 视频卡片，核对后再批准。"));
    }
    if (g.liveCount > 0 && g.liveFinal < g.liveCount) {
      if (g.keyReady < g.liveCount) return step(L(`Generate ${g.liveCount - g.keyReady} key image(s)`, `生成 ${g.liveCount - g.keyReady} 张关键图`), "batch-keyframes", L("Lock the look with key images", "先用关键图定下画面"), L("Approve one key-image card, review the stills, then make cheap preview clips before upgrading.", "先批准一张关键图卡片，检查画面后再生成低价预览，满意后升级。"));
      if (g.livePreviewReady < g.liveCount) return step(L("Generate cheap preview clips", "生成低价预览片段"), "batch-preview", L("Generate a low-cost preview set", "生成低成本预览片段"), L("One approval renders all remaining live-action scenes with the preview model. Manim scenes are already handled and excluded.", "一次批准用预览模型生成剩余实拍感镜头；Manim 镜头已单独处理，不在此列。"));
      return step(L("Upgrade remaining clips", "升级剩余片段"), "batch-upgrade-open", L("Upgrade the remaining live-action clips", "升级剩余实拍感片段"), L("Choose the final model and resolution for the remaining scenes. This is the paid quality step and needs its own review card.", "为剩余镜头选择最终模型与分辨率；这是付费画质升级步骤，仍需单独批准卡片。"));
    }
    if (g.lineCount > 0 && g.voiced < g.lineCount) {
      const missing = g.lineCount - g.voiced;
      if (g.running.some(j => ["edge_tts", "batch_tts"].includes(j.kind))) return { label: L("Free narration is generating…", "正在免费生成旁白…"), action: "open-agent", title: L("Edge TTS is voicing the lines", "Edge TTS 正在生成旁白"), detail: L("First-pass narration uses free Microsoft Edge neural TTS. Completed lines are saved immediately; the pipeline will export and run Flash quality review automatically after approval-gated steps finish.", "首次自动配音使用免费的 Microsoft Edge 神经语音，完成的句子会立即保存；后续导出与 Flash 质量检查会自动进行。") };
      if (g.pending.some(x => x.kind === "edge_tts")) return step(L("Start free narration", "开始免费旁白生成"), "voice-batch", L("Free Edge TTS is ready", "免费 Edge TTS 已准备"), L("This free first pass still needs a local start click. It never charges MiniMax.", "免费首次配音只需本地点击即可开始，不会产生 MiniMax 费用。"));
      if (g.pending.some(x => x.kind === "batch_tts")) return { label: L("Review fallback narration card", "查看备用旁白卡片"), action: "open-agent",
        title: L("Free narration needs a fallback approval", "免费旁白需要付费备用卡片"),
        detail: L("Free Edge TTS did not cover these lines. A costed MiniMax narration card is waiting in Video Agent; nothing is charged before you approve it.", "免费 Edge TTS 未能覆盖全部台词。右侧已有带报价的 MiniMax 备用旁白卡片，批准前不会扣费。") };
      if (g.pending.some(x => x.kind === "tts")) return { label: L("Review narration card", "查看待批准配音卡片"), action: "open-agent", title: L("Narration approval is waiting", "旁白配音卡片等待批准"), detail: L("A narration card is waiting in Video Agent. Approve it there; nothing is charged before approval.", "右侧视频智能体有旁白卡片等待批准；批准前不会扣费。") };
      return step(L("Generate all narration free with Edge TTS", "用免费 Edge TTS 生成全部旁白"), "voice-batch", L("Give the story its voice — free first pass", "免费为画面配上声音"), L(`${missing} narration line(s) have no audio yet. First-pass narration uses Microsoft Edge neural TTS, free with no MiniMax credits; a paid fallback card is only created if the free tool cannot finish.`, `还有 ${missing} 句旁白没有配音。首次自动配音使用免费的 Microsoft Edge 神经语音，不消耗 MiniMax 额度；只有免费工具无法完成时才会创建付费备用卡片。`));
    }
    const qr = p?.quality_review || {};
    if (qr.status === "running") return step(L("Inspecting finished video…", "正在检查成片…"), "open-agent", L("DeepSeek Flash is checking screenshots & script", "DeepSeek Flash 正在检查截图与台词"), L(`${qr.frames_checked || 0} / ${qr.frames_total || 0} screenshots checked across ${qr.batches_done || 0} / ${qr.batches_total || 0} vision batches plus a full script review. No screenshot cap; this may take a while.`, `已检查 ${qr.frames_checked || 0} / ${qr.frames_total || 0} 张截图，视觉批次 ${qr.batches_done || 0}/${qr.batches_total || 0}，并同步检查完整台词；截图数量不设上限，请稍候。`));
    if (qr.status === "repairing") return step(L("Auto-repairing quality issues…", "正在自动修复质量问题…"), "open-agent", L("Local auto-repair is running", "本地自动修复进行中"), L("Free local fixes (script/subtitle/readability) are applied, affected lines are re-voiced with free Edge TTS, then the MP4 is re-exported and checked again.", "免费的本地修复（台词/字幕/可读性）已应用，受影响的旁白会用免费 Edge TTS 重新配音，随后自动重新导出并再次检查。"));
    if (qr.status === "needs_attention" && !qualityReviewPassed(qr)) return step(L("Review quality findings", "查看质量检查结果"), "open-agent", L("Quality review needs your attention", "质量检查有待处理项"), L("Flash found items for review. Click “Propose changes · approval needed” at the top-right of the task list: Video Agent only prepares minimal pending change cards, and nothing is applied until you approve each one.", "Flash 发现了需要进一步确认的项。点击任务清单右上角的「生成修改建议 · 需批准」：视频智能体只会给出最小范围的待批准修改卡，不会直接改项目；每张卡都需你批准后才实施。"));
    if (qr.status === "failed") return step(L("Retry quality review", "重试质量检查"), "open-agent", L("Quality review did not finish", "质量检查未完成"), L(qr.error || L("The review failed without a paid MiniMax call. Ask Video Agent to retry the quality check.", "质量检查失败，未产生 MiniMax 付费调用。可在右侧智能体重新运行检查。")));
    if (p?.auto_produce && g.exported) return step(L("View finished video", "查看成片"), "open-finished", L("The final video is ready", "成片已自动生成"), L("Video Agent finished the free local steps, narration and final MP4 export automatically. Open the completed video to review it or download it.", "视频智能体已自动完成免费本地步骤、旁白配音与最终 MP4 导出。打开成片即可查看或下载。"));
    if (g.hasCut) return step(L("Export MP4", "导出 MP4"), "export-mp4", L(g.exported ? "Re-export the latest cut" : "Review and export the finished video", g.exported ? "重新导出当前成片" : "预览并导出完整成片"), L("All planned steps are ready. Export renders locally with FFmpeg, keeps the result in Media & History, and is reversible.", "所有制作步骤已就绪。导出使用本机 FFmpeg 渲染，成片保存到素材库与历史版本，可随时回退。"), { disabled: !!S.exporting });
    return step(L("Edit storyboard", "编辑分镜"), "edit-plan", L("Build the storyboard", "补充分镜"), L("Add scenes or ask the Video Agent to draft a complete plan.", "请先添加镜头，或让 Video Agent 起草完整方案。"));
  }
  function autoTaskBoardHtml(p, g) {
    const q = p.quality_review || {};
    const running = g.running || [];
    const runningKinds = new Set(running.map(j => j.kind));
    const qs = q.status || "idle";
    const reviewPassed = qualityReviewPassed(q);
    const shots = Array.isArray(q.screenshots) ? q.screenshots : [];
    const openIssues = (q.issues || []).filter(i => !["fixed", "requested"].includes(i.status));
    const blockingIssues = qualityBlockingOpenIssues(q);
    const repairs = q.repairs || [];
    const visualRunning = runningKinds.has("batch_manim") || runningKinds.has("manim") || runningKinds.has("batch_html") || runningKinds.has("html");
    const voiceRunning = runningKinds.has("edge_tts") || runningKinds.has("batch_tts") || runningKinds.has("tts");
    const fallbackPending = (p.proposals || []).some(x => x.status === "pending" && x.kind === "batch_tts");
    const tasks = [
      { key: "plan", title: L("Plan & script", "策划与台词"), status: g.planApproved ? "done" : (S.planBusy ? "running" : "pending"),
        detail: g.planApproved ? `${(p.plan?.source === "deepseek" ? "DeepSeek Flash" : L("editable brief plan", "起步方案"))} · ${g.scenes.length} ${L("scenes", "个镜头")} · ${fmtNum(p.plan?.duration_sec, 1)}s` : (S.planBusy ? L("DeepSeek Flash is drafting the storyboard…", "DeepSeek Flash 正在自动起草分镜…") : L("Waiting for plan approval", "等待方案批准")) },
      { key: "visuals", title: L("Free local visuals", "免费本地画面"), status: g.visualReady > 0 && g.visualReady === g.visualTotal ? "done" : (visualRunning ? "running" : "pending"),
        detail: `${g.visualReady}/${g.visualTotal} ${L("ready", "就绪")} · Manim ${g.manimReady}/${g.manimCount} · HTML ${g.htmlReady}/${g.htmlCount}${g.liveCount ? ` · H3 ${g.liveFinal}/${g.liveCount}` : ""}` },
      { key: "voice", title: L("Free Edge TTS narration", "免费 Edge TTS 旁白"), status: (g.lineCount > 0 && g.voiced === g.lineCount) ? "done" : (voiceRunning ? "running" : (fallbackPending ? "attention" : "pending")),
        detail: (g.lineCount > 0 && g.voiced === g.lineCount) ? `${g.voiced}/${g.lineCount} ${L("lines voiced · no MiniMax charge", "句已配音 · 不消耗 MiniMax 额度")}` : (voiceRunning ? `${g.voiced}/${g.lineCount} · ${L("Microsoft Edge neural TTS is working…", "Microsoft Edge 神经语音正在生成…")}` : (fallbackPending ? `${g.voiced}/${g.lineCount} · ${L("free failed; paid fallback card awaits approval", "免费配音失败；付费备用卡等待批准")}` : `${g.voiced}/${g.lineCount} · ${L("first pass starts automatically", "首次配音会自动开始")}`)) },
      { key: "review", title: L("DeepSeek Flash review · visuals + script", "DeepSeek Flash 检查 · 画面 + 台词"), status: reviewPassed ? "done" : (qs === "running" || qs === "repairing" ? "running" : (qs === "needs_attention" || qs === "failed" ? "attention" : "pending")),
        detail: qs === "running" ? `${q.frames_checked || 0}/${q.frames_total || 0} ${L("screenshots checked", "张截图已检查")} · ${q.batches_done || 0}/${q.batches_total || 0} ${L("vision batches (no cap)", "个视觉批次（不设上限）")} · ${L("script checking", "同步检查台词")}` : reviewPassed ? `${q.frames_checked || 0} ${L("screenshots checked", "张截图已检查")} · ${openIssues.length ? L(`${openIssues.length} non-blocking note(s)`, `${openIssues.length} 条非阻塞提示`) : L("no issues on this pass", "本轮未发现问题")}` : qs === "repairing" ? L("Local fixes applied; waiting for re-voice and automatic re-export…", "本地修复已应用；等待自动重新配音和重新导出…") : qs === "needs_attention" ? `${L("round", "第")} ${q.round || 1} ${L("round", "轮")} · ${openIssues.length} ${L("open item(s); review in the right Agent", "项待处理；请在右侧 Agent 查看")}` : qs === "failed" ? (q.error || L("Review failed without a paid call.", "检查失败，未产生付费调用。")) : L("Starts automatically after export · screenshot count has no upper limit", "成片导出后自动开始 · 截图数量不设上限") },
      { key: "repair", title: L("Automatic repair", "自动修复"), status: qs === "repairing" ? "running" : (reviewPassed ? "done" : (blockingIssues.length ? "attention" : (repairs.length ? "done" : "pending"))),
        detail: repairs.length ? (repairs[repairs.length - 1].detail || "") : (reviewPassed ? L("No blocking repair needed", "没有需要继续自动修复的阻塞问题") : L("Clear script/subtitle/readability issues are fixed locally; paid visual fixes create approval cards only", "明显台词/字幕/可读性问题自动本地修复；付费视觉修复只创建审批卡")) },
      { key: "final", title: L("Final MP4 delivery", "最终成片交付"), status: g.exported ? "done" : (S.exporting ? "running" : "pending"),
        detail: g.exported ? L("MP4 is ready to preview, download and deliver", "成片已可预览、下载与交付") : L("Auto-export runs after visuals, narration and checks pass", "画面、旁白与检查通过后自动导出") },
    ];
    const unfinishedTasks = tasks.filter(t => t.status !== "done");
    const anyRunningTask = unfinishedTasks.some(t => t.status === "running");
    const finishBusy = !!S.finishBusy || !!S.chatBusy || !!S.planBusy || !!S.exporting;
    const finishLabel = S.finishBusy ? L("Generating change proposals…", "正在生成修改建议…") : (finishBusy || anyRunningTask ? L("Automatic work is running…", "自动流程进行中…") : L("Propose changes · approval needed", "生成修改建议 · 需批准"));
    const finishButton = unfinishedTasks.length ? `<button type="button" class="vs-btn primary sm vs-finish-pending-btn" data-action="finish-pending" title="${L("Video Agent only inspects and may prepare minimal pending change cards. Nothing is applied until you approve each card; plan revisions are applied only as drafts.", "视频智能体只做只读检查并生成少量待批准的修改卡；批准前不会改动项目，方案修订获批后也只是草案。")}" ${(finishBusy || anyRunningTask) ? "disabled" : ""}>${icon("spark")}<span>${esc(finishLabel)}</span></button>` : "";
    const symbol = s => s === "done" ? "✓" : (s === "running" ? "↻" : (s === "attention" ? "!" : "○"));
    const rows = tasks.map(t => `<div class="vs-task-row ${esc(t.status)}"><span class="vs-task-dot" aria-hidden="true">${symbol(t.status)}</span><div class="vs-task-copy"><b>${esc(t.title)}</b><span>${esc(t.detail)}</span></div><span class="vs-task-pill">${esc(t.status === "done" ? L("done", "完成") : t.status === "running" ? L("working", "进行中") : t.status === "attention" ? L("needs you", "待处理") : L("waiting", "等待"))}</span></div>`).join("");
    const strip = shots.length ? `<div class="vs-review-shots"><div class="vs-review-shots-head"><b>${L("Inspected screenshots", "已检查截图")}</b><span>${shots.length} ${L("frames · automatic sample from the exported film", "张 · 自动从导出成片抽取")}</span></div><div class="vs-review-strip">${shots.map(sh => `<figure><img loading="lazy" src="/api/video/review-frame?project_id=${encodeURIComponent(p.id)}&name=${encodeURIComponent(sh.file || "")}" alt="${L("review frame", "检查截图")} ${fmtNum(sh.at, 1)}s"><figcaption>${fmtNum(sh.at, 1)}s</figcaption></figure>`).join("")}</div></div>` : "";
    const reviewMeta = (qs !== "idle" || shots.length) ? `<div class="vs-review-summary"><span class="vs-badge ${reviewPassed ? "green" : (qs === "running" || qs === "repairing" ? "" : "warn")}">${esc(reviewPassed ? (openIssues.length ? L("Flash review passed · notes", "Flash 检查通过 · 有提示") : L("Flash review passed", "Flash 检查通过")) : qs === "running" ? L("Flash reviewing…", "Flash 检查中…") : qs === "repairing" ? L("Auto-repair in progress", "自动修复中") : qs === "needs_attention" ? L("Needs attention", "等待处理") : qs === "failed" ? L("Review failed", "检查失败") : L("Waiting for export", "等待成片"))}</span>${q.round ? `<span class="vs-small vs-muted">${L("round", "第")} ${esc(q.round)} ${L("round", "轮")}</span>` : ""}${q.summary ? `<span class="vs-review-summary-text">${esc(String(q.summary).slice(0, 500))}</span>` : ""}</div>` : "";
    const issueList = (q.issues || []).length ? `<details class="vs-review-details"><summary>${L("Review findings", "检查结果")} · ${(q.issues || []).length}</summary><div class="vs-review-issues">${(q.issues || []).slice(0, 40).map(i => `<div class="vs-review-issue ${esc(i.status || "open")}"><span class="vs-badge ${i.status === "fixed" || (i.status === "open" && issueIsAdvisory(i)) ? "green" : "warn"}">${esc(i.status === "fixed" ? L("auto-fixed", "已自动修复") : i.status === "requested" ? L("repair card created", "已创建修复卡") : i.status === "open" ? (issueIsAdvisory(i) ? L("note", "提示") : L("open", "待处理")) : (i.severity || "issue"))}</span><div><b>${esc(i.problem || "")}</b>${i.repair ? `<small>${esc(i.repair)}</small>` : (i.evidence ? `<small>${esc(i.evidence)}</small>` : "")}</div>${i.timestamp_sec != null ? `<span class="vs-small vs-muted">${fmtNum(i.timestamp_sec, 1)}s</span>` : ""}</div>`).join("")}</div></details>` : "";
    const repairLog = repairs.length ? `<details class="vs-review-details"><summary>${L("Repair log", "修复记录")} · ${repairs.length}</summary><div class="vs-repair-log">${repairs.slice(-12).map(r => `<div><b>${esc(r.action || "repair")}</b><span>${esc(r.detail || "")}</span></div>`).join("")}</div></details>` : "";
    return `<section class="vs-task-board"><div class="vs-task-board-head"><div><span class="vs-kicker">${L("AUTO WORKFLOW", "自动流程")}</span><b>${L("Task list — right Agent handles approvals", "任务清单 · 在右侧 Agent 交互与批准")}</b></div><div class="vs-task-board-actions"><span class="vs-badge ${g.exported ? "green" : ""}">${g.exported ? L("video ready", "成片已生成") : L("in progress", "制作中")}</span>${finishButton}</div></div><div class="vs-task-list">${rows}</div>${reviewMeta}${strip}${issueList}${repairLog}</section>`;
  }
  function renderProduce() {
    const p = S.project, plan = p.plan || {}, brief = p.brief || {}, scenes = plan.scenes || [], quote = p.quote || {};
    const g = productionProgress(p), next = nextProductionStep(p), approved = g.planApproved;
    const qItems = (quote.items || []).map(it => `<div class="vs-row between" style="padding:4px 0;border-bottom:1px solid var(--border)"><span>${esc(it.label)}</span><b style="font-variant-numeric:tabular-nums">${it.amount == null ? "—" : esc((quote.symbol || "") + Number(it.amount).toFixed(it.amount < 0.1 ? 3 : 2))}</b></div>`).join("");
    const notes = (quote.notes || []).map(n => `<div class="vs-small vs-muted" style="margin-top:4px">• ${esc(n)}</div>`).join("");
    const nextAttrs = (next.sub ? ` data-sub="${esc(next.sub)}"` : "");
    const phase = (num, title, value, detail, done, actions, ratio = null) => `<div class="vs-phase-card ${done ? "done" : ""}">
      <div class="vs-phase-head"><span class="vs-workflow-num">${done ? "✓" : num}</span><b>${title}</b><span class="vs-phase-value">${esc(value)}</span></div>
      ${ratio != null ? `<div class="vs-phase-bar"><i style="width:${pct(ratio)}"></i></div>` : ""}
      <div class="vs-phase-detail">${esc(detail)}</div>
      <div class="vs-phase-actions">${actions || ""}</div>
    </div>`;
    const visualsActions = next.action === "manim-batch" || next.action === "html-batch" || next.action === "open-lookbook" || next.action === "batch-keyframes" || next.action === "batch-preview" || next.action === "batch-upgrade-open"
      ? `<button type="button" class="vs-btn sm accent" data-action="${next.action}" ${next.disabled ? "disabled" : ""}>${esc(next.label)}</button>` : `<button type="button" class="vs-btn sm ghost" data-action="scroll-visuals">${L("Open visuals", "查看视觉制作")}</button>`;
    const audioActions = `${g.lineCount > g.voiced ? `<button type="button" class="vs-btn sm accent" data-action="voice-batch">${L("Generate all narration free with Edge TTS", "用免费 Edge TTS 生成全部旁白")}</button>` : ""}<button type="button" class="vs-btn sm ghost" data-action="open-audio" data-sub="cast">${L("Cast & Audio", "角色与声音")}</button>`;
    const exportActions = `<button type="button" class="vs-btn sm ${g.hasCut ? "primary" : "ghost"}" data-action="export-mp4" ${g.hasCut && !S.exporting ? "" : "disabled"}>${S.exporting ? L("Exporting…", "导出中…") : L("Export MP4", "导出 MP4")}</button>`;
    const phases = `<div class="vs-phase-grid">
      ${phase(1, L("Plan", "方案"), approved ? L("Approved", "已批准") : (g.unresolved ? L("Questions", "待确认") : L("Draft", "草案")), `${scenes.length} ${L("scenes", "个镜头")} · ${fmtNum(plan.duration_sec, 1)}s`, approved, `<button type="button" class="vs-btn sm ghost" data-action="edit-plan">${L("Edit storyboard", "编辑分镜")}</button>`)}
      ${phase(2, L("Visuals", "画面"), `${g.visualReady} / ${g.visualTotal}`, `${g.manimReady}/${g.manimCount} Manim · ${g.htmlReady}/${g.htmlCount} HTML free · ${g.liveFinal}/${g.liveCount} live final`, g.visualTotal > 0 && g.visualReady === g.visualTotal, visualsActions, g.visualTotal ? g.visualReady / g.visualTotal : 0)}
      ${phase(3, L("Audio", "声音"), `${g.voiced} / ${g.lineCount}`, L("narration lines voiced", "句旁白已配音"), g.lineCount === 0 || g.voiced === g.lineCount, audioActions, g.lineCount ? g.voiced / g.lineCount : 1)}
      ${phase(4, L("Finish", "成片"), `${g.coveredScenes} / ${g.visualTotal}`, `${L("scenes placed", "镜头已上时间线")}${g.pending.length ? ` · ${g.pending.length} ${L("pending", "待批准")}` : ""}`, g.hasCut && g.visualTotal > 0 && g.coveredScenes === g.visualTotal, exportActions, g.visualTotal ? g.coveredScenes / g.visualTotal : 0)}
    </div>`;
    const hero = `<div class="vs-produce-hero">
      <div class="vs-produce-intro">
        <div class="vs-row"><span class="vs-badge ${approved ? "green" : "warn"}">${esc(planStatusLabel(p.plan_status))}</span><span class="vs-badge">${esc(plan.source === "deepseek" ? "DeepSeek draft" : plan.source === "curated" ? L("Curated demo plan", "精选演示方案") : L("Editable starter plan", "可编辑起步方案"))}</span>${g.pendingPaid.length ? `<span class="vs-badge warn">${g.pendingPaid.length} ${L("paid card(s) pending", "张付费卡片待批准")}</span>` : ""}</div>
        <h1>${esc(plan.title || p.name)}</h1><p>${esc(plan.logline || "")}</p>
        ${g.unresolved ? `<div class="vs-card warn" style="margin-top:8px"><b>${L("The Video Agent needs answers before approval", "批准前需要先回答")}</b>${(plan.unresolved_questions || []).map(q => `<div class="vs-small" style="margin-top:4px">• ${esc(q)}</div>`).join("")}<div class="vs-row" style="margin-top:7px"><button type="button" class="vs-btn sm primary" data-action="answer-plan-questions">${icon("spark")}${L("Answer & refine plan", "回答并继续策划")}</button></div></div>` : ""}
        <div class="vs-row vs-hero-actions">
          <button type="button" class="vs-btn primary vs-next-cta" data-action="${next.action}"${nextAttrs} ${next.disabled ? "disabled" : ""}>${next.action === "export-mp4" ? icon("download") : next.action === "edit-plan" ? icon("spark") : icon("play")}${esc(next.label)}</button>
          <button type="button" class="vs-btn" data-action="edit-plan">${L("Edit storyboard", "编辑分镜")}</button>
          <button type="button" class="vs-btn accent" data-action="plan-deepseek">${icon("spark")}${L("Re-plan with Video Agent", "让视频智能体重新策划")}</button>
        </div>
      </div>
      <div class="vs-produce-next"><span class="vs-kicker">${L("NEXT BEST STEP", "下一步")}</span><b>${esc(next.title)}</b><p>${esc(next.detail)}</p>
        ${g.pending.length ? `<button type="button" class="vs-btn sm ghost" data-action="open-agent">${L("Review", "查看")} ${g.pending.length} ${L("pending card(s)", "张待批卡片")} →</button>` : ""}
      </div>
    </div>`;
    const visualsSection = `<section class="vs-produce-section" id="vsVisuals">
      <div class="vs-section-head"><div><div class="vs-section-title" style="margin:0">${L("Visuals", "画面制作")}</div><div class="vs-small vs-muted">${L("Free Manim vector scenes first, then paid live-action batches. Every job starts from an approval card.", "先处理免费的 Manim 矢量镜头，再处理付费实拍感画面；每个任务都从待批准卡片开始。")}</div></div>
        <span class="vs-badge ${g.visualTotal && g.visualReady === g.visualTotal ? "green" : ""}">${g.visualReady} / ${g.visualTotal} ${L("ready", "就绪")}</span></div>
      ${manimWorkflowHtml()}${htmlWorkflowHtml()}${batchWorkflowHtml()}
      ${!g.manimCount && !g.htmlCount && !g.liveCount ? `<div class="vs-card vs-muted">${L("No scenes yet. Use Edit storyboard or ask the Video Agent to draft a plan.", "还没有镜头。可编辑分镜，或让 Video Agent 起草方案。")}</div>` : ""}
      ${g.pending.length ? `<div class="vs-small vs-muted" style="margin-top:9px">${L("Pending approvals are in the Video Agent panel → Chat. Paid cards only run after you press Approve.", "待批准卡片位于右侧 Video Agent 的对话视图；只有点击批准后，付费卡片才会执行。")}</div>` : ""}
    </section>`;
    const storyboard = `<section class="vs-produce-section">
      <div class="vs-section-head"><div><div class="vs-section-title" style="margin:0">${L("Storyboard & shots", "分镜与镜头")}</div><div class="vs-small vs-muted">${L("Open a scene to render Manim, edit prompts or request a voice line.", "打开镜头卡片即可渲染 Manim、调整提示词或为该句台词配音。")}</div></div>
        <button type="button" class="vs-btn sm ghost" data-action="edit-plan">${L("Edit storyboard", "编辑分镜")}</button></div>
      <div class="vs-scene-list">${scenes.map(sceneCard).join("") || `<div class="vs-card vs-muted">${L("No scenes yet. Ask the Video Agent to draft a plan.", "还没有镜头。可让 Video Agent 生成方案。")}</div>`}</div>
    </section>`;
    const quoteCard = `<div class="vs-card">
      <div class="vs-row between"><div class="vs-section-title" style="margin:0">${L("Production quote", "制作费用估算")}</div><span class="vs-badge">${esc(quote.currency || S.caps?.currency || "CNY")} · ${L("estimate", "估算")}</span></div>
      <div class="vs-quote-totals" style="margin-top:9px"><div class="vs-quote-total">${esc((quote.symbol || "") + fmtNum(quote.total_amount, 2))}</div><span class="vs-small vs-muted">${quote.manim_scene_count ? L("planned route · Manim + generated", "当前路线 · Manim + 生成镜头") : L("full-motion route", "全动态路线")}</span></div>
      ${quote.manim_savings?.amount > 0 ? `<div class="vs-manim-saving" style="margin-top:8px"><b>${L("Manim saves ≈", "Manim 预计省下 ≈")} ${esc((quote.symbol || "") + fmtNum(quote.manim_savings.amount, 2))}</b><span>${esc(quote.manim_scene_count || 0)} ${L("vector scene(s) · video + keyframes", "个矢量镜头 · 视频与关键帧费用")}</span></div>` : ""}
      ${g.pendingPaid.length ? `<div class="vs-small vs-muted" style="margin-top:7px">${L("Pending paid approvals", "待批准的付费卡片")}：${esc((quote.symbol || "") + fmtNum(g.pendingCost, 2))} · ${g.pendingPaid.length} ${L("card(s) — not charged until approved", "张 — 批准前不会扣费")}</div>` : ""}
      <div class="vs-quote-grid">
        <div class="vs-quote-cell"><span>${L("Low-cost preview", "低成本预览")}</span><b>${esc((quote.symbol || "") + fmtNum(quote.preview_total_amount, 2))}</b><small>${L("preview model + speech + stills", "预览模型 + 配音 + 静帧")}</small></div>
        <div class="vs-quote-cell"><span>${L("Output duration", "成片时长")}</span><b>${fmtNum(quote.duration_sec, 1)}s</b><small>${L("locked before export", "导出前确定节奏")}</small></div>
        <div class="vs-quote-cell"><span>${L("Vector scenes", "矢量镜头")}</span><b>${g.manimCount} · ${L("free", "免费")}</b><small>${L("local Manim renders", "本机 Manim 渲染")}</small></div>
      </div>
      <details style="margin-top:8px"><summary class="vs-small vs-muted" style="cursor:pointer">${L("Itemized estimate & assumptions", "查看明细与假设")}</summary><div style="margin-top:6px">${qItems}</div><div style="margin-top:7px">${notes}</div></details>
    </div>`;
    const briefForm = `<div class="vs-card">
      <div class="vs-row between" style="margin-bottom:10px"><div class="vs-section-title" style="margin:0">${L("Project brief", "项目说明")}<span class="vs-section-sub">${L("the source of truth for this project", "项目创作的依据，可随时修改")}</span></div></div>
      <div class="vs-brief-grid">
        <div class="vs-field wide"><label>${L("Topic / title", "课题 / 标题")}</label><input class="vs-input" id="vsBriefTopic" value="${escAttr(brief.topic || plan.title || "")}" placeholder="${L("e.g. 医 · the story of a character", "例如：医 · 汉字的故事")}"></div>
        <div class="vs-field"><label>${L("Learner level", "适用学段")}</label><input class="vs-input" id="vsBriefGrade" value="${escAttr(brief.grade || "")}" placeholder="${L("e.g. 小学高年级", "例如：小学高年级")}"></div>
        <div class="vs-field"><label>${L("Output language", "成片语言")}</label><select class="vs-select" id="vsBriefLanguage"><option value="zh-CN" ${String(brief.language || "").startsWith("zh") ? "selected" : ""}>中文（普通话）</option><option value="en" ${String(brief.language || "") === "en" ? "selected" : ""}>English</option></select></div>
        <div class="vs-field"><label>${L("Target seconds", "目标时长（秒）")}</label><input class="vs-input" id="vsBriefDuration" type="number" min="4" max="600" step="1" value="${escAttr(brief.duration_sec || plan.duration_sec || 90)}"></div>
        <div class="vs-field full"><label>${L("Learning goals", "学习目标")}</label><textarea class="vs-textarea" id="vsBriefObjectives" placeholder="${L("What should the learner be able to explain or do afterwards?", "学习者看完后能解释或做到什么？")}">${esc(brief.objectives || "")}</textarea></div>
        <div class="vs-field wide"><label>${L("Look & feel", "风格与氛围")}</label><textarea class="vs-textarea" id="vsBriefStyle">${esc(brief.style || "")}</textarea></div>
        <div class="vs-field wide"><label>${L("Must include", "必须包含")}</label><textarea class="vs-textarea" id="vsBriefInclude">${esc(brief.must_include || "")}</textarea></div>
        <div class="vs-field full"><label>${L("Source notes / fact-check material", "参考资料与事实核对")}</label><textarea class="vs-textarea" id="vsBriefNotes" style="min-height:44px">${esc(brief.source_notes || "")}</textarea></div>
      </div>
      <div class="vs-row" style="margin-top:10px"><button type="button" class="vs-btn primary sm" data-action="save-brief">${L("Save brief", "保存说明")}</button><button type="button" class="vs-btn sm" data-action="save-brief-rebuild">${L("Save & rebuild starter", "保存并重建起步方案")}</button><span class="vs-small vs-muted">${L("Saving a brief does not rewrite an edited plan.", "保存说明不会自动覆盖已编辑的方案。")}</span></div>
    </div>`;
    const autoOn = !!p.auto_produce;
    const autoStatus = autoOn
      ? (g.pending.length ? L(`${g.pending.length} approval card(s) need you — review and approve them in Video Agent. Nothing paid runs before approval.`, `有 ${g.pending.length} 张待批准卡片需要你处理，请在右侧视频智能体核对并批准；批准前不会执行付费步骤。`)
        : g.running.length ? L("Video Agent is running free local steps automatically…", "视频智能体正在自动执行免费本地步骤…")
        : L("Free steps run automatically. Paid steps automatically become review cards and wait for your approval.", "免费步骤自动执行；付费步骤自动生成待批准卡片，等你批准后才执行。"))
      : L("Manual mode. Turn on auto-produce to run free steps automatically and prepare paid approval cards without hunting for buttons.", "当前为手动模式。开启自动制作后，免费步骤自动执行，付费步骤自动生成待批准卡片，无需逐个找按钮。");
    const progressLine = `${L("Visuals", "画面")} ${g.visualReady}/${g.visualTotal} · ${L("Narration", "旁白")} ${g.voiced}/${g.lineCount} · ${g.exported ? L("Final MP4 exported", "成片已导出") : L("Final MP4 pending", "成片待导出")}`;
    const autoStrip = `<div class="vs-auto-strip ${autoOn ? "on" : ""}"><div class="vs-auto-strip-copy"><span class="vs-badge ${autoOn ? "green" : ""}">${autoOn ? L("AUTO-PRODUCE ON", "自动制作 · 已开启") : L("MANUAL MODE", "手动模式")}</span><b>${esc(autoStatus)}</b><span>${esc(progressLine)}</span></div><button type="button" class="vs-btn sm ghost" data-action="toggle-auto-produce">${autoOn ? L("Pause auto mode", "暂停自动制作") : L("Enable auto mode", "开启自动制作")}</button></div>`;
    const advanced = `<details class="vs-advanced-drawer"><summary><b>${L("Manual tools & detailed settings", "手动工具与详细设置")}</b><span>${L("Visual workflows · storyboard · brief · quote", "视觉流程 · 分镜 · 项目说明 · 报价")}</span></summary><div class="vs-advanced-body">${visualsSection}${storyboard}<div class="vs-produce-section"><div class="vs-plan-top">${briefForm}${quoteCard}</div></div></div></details>`;
    return `${hero}${autoStrip}${autoTaskBoardHtml(p, g)}${advanced}`;
  }
  function renderPlan() {
    const p = S.project, plan = p.plan || {}, brief = p.brief || {}, scenes = plan.scenes || [], quote = p.quote || {};
    const approved = p.plan_status === "approved";
    const questions = plan.unresolved_questions || [];
    const qItems = (quote.items || []).map(it => `<div class="vs-row between" style="padding:4px 0;border-bottom:1px solid var(--border)"><span>${esc(it.label)}</span><b style="font-variant-numeric:tabular-nums">${it.amount == null ? "—" : esc((quote.symbol || "") + Number(it.amount).toFixed(it.amount < 0.1 ? 3 : 2))}</b></div>`).join("");
    const notes = (quote.notes || []).map(n => `<div class="vs-small vs-muted" style="margin-top:4px">• ${esc(n)}</div>`).join("");
    const planCard = `<div class="vs-card ${approved ? "" : "notice"}">
      <div class="vs-row between" style="align-items:flex-start">
        <div style="min-width:0">
          <div class="vs-row"><span class="vs-badge ${approved ? "green" : "warn"}">${esc(planStatusLabel(p.plan_status))}</span><span class="vs-badge">${esc(plan.source === "deepseek" ? "DeepSeek draft" : L("Editable starter plan", "可编辑起步方案"))}</span></div>
          <h2 style="margin:9px 0 4px;font-size:18px;letter-spacing:-.3px">${esc(plan.title || p.name)}</h2>
          <div class="vs-small vs-muted" style="max-width:640px">${esc(plan.logline || "")}</div>
        </div>
        <div class="vs-row" style="flex:none">
          <button type="button" class="vs-btn accent" data-action="plan-deepseek">${icon("spark")}${L("Plan with DeepSeek", "让 DeepSeek 策划")}</button>
          <button type="button" class="vs-btn" data-action="edit-plan">${L("Edit plan", "编辑方案")}</button>
        </div>
      </div>
      ${questions.length ? `<div class="vs-card warn" style="margin-top:10px"><b>${L("The Director needs answers before approval", "批准前需要先回答")}</b>${questions.map(q => `<div class="vs-small" style="margin-top:4px">• ${esc(q)}</div>`).join("")}</div>` : ""}
      <div class="vs-row" style="margin-top:11px">
        ${approved ? `<span class="vs-badge green">✓ ${L("Plan approved — paid generation still needs a change-card approval", "方案已批准 — 每次付费生成仍需批准变化卡片")}</span>` : `<button type="button" class="vs-btn primary" data-action="approve-plan">${L("Approve plan & continue", "批准方案并继续")}</button>`}
        <button type="button" class="vs-btn ghost sm" data-action="reset-starter">${L("Rebuild starter from brief", "根据说明重建起步方案")}</button>
        <span class="vs-small vs-muted">${scenes.length} ${L("scenes", "个镜头")} · ${fmtNum(plan.duration_sec, 1)}s</span>
      </div>
    </div>`;
    const quoteCard = `<div class="vs-card">
      <div class="vs-row between"><div class="vs-section-title" style="margin:0">${L("Production quote", "制作费用估算")}</div><span class="vs-badge">${esc(quote.currency || S.caps?.currency || "CNY")} · ${L("estimate", "估算")}</span></div>
      <div class="vs-quote-totals" style="margin-top:9px"><div class="vs-quote-total">${esc((quote.symbol || "") + fmtNum(quote.total_amount, 2))}</div><span class="vs-small vs-muted">${quote.manim_scene_count ? L("planned route · Manim + generated", "当前路线 · Manim + 生成镜头") : L("full-motion route", "全动态路线")}</span></div>
      ${quote.manim_savings?.amount > 0 ? `<div class="vs-manim-saving" style="margin-top:8px"><b>${L("Manim saves ≈", "Manim 预计省下 ≈")} ${esc((quote.symbol || "") + fmtNum(quote.manim_savings.amount, 2))}</b><span>${esc(quote.manim_scene_count || 0)} ${L("vector scene(s) · video + keyframes", "个矢量镜头 · 视频与关键帧费用")}</span></div>` : ""}
      <div class="vs-quote-grid">
        <div class="vs-quote-cell"><span>${L("Low-cost preview", "低成本预览")}</span><b>${esc((quote.symbol || "") + fmtNum(quote.preview_total_amount, 2))}</b><small>${L("preview model + speech + stills", "预览模型 + 配音 + 静帧")}</small></div>
        <div class="vs-quote-cell"><span>${L("Output duration", "成片时长")}</span><b>${fmtNum(quote.duration_sec, 1)}s</b><small>${L("fixes timing before paid video", "先定节奏再生成")}</small></div>
        <div class="vs-quote-cell"><span>${L("Smart default", "推荐策略")}</span><b>${L("Pacing first, selective generation", "先定节奏，精选生成")}</b><small>${L("usually much cheaper than all-motion", "通常比全量动态便宜")}</small></div>
      </div>
      <details style="margin-top:8px"><summary class="vs-small vs-muted" style="cursor:pointer">${L("Itemized estimate & assumptions", "查看明细与假设")}</summary><div style="margin-top:6px">${qItems}</div><div style="margin-top:7px">${notes}</div></details>
    </div>`;
    const briefForm = `<div class="vs-card">
      <div class="vs-row between" style="margin-bottom:10px"><div class="vs-section-title" style="margin:0">${L("Brief", "项目说明")}<span class="vs-section-sub">${L("questions the plan is built from", "方案由此生成，可随时修改")}</span></div></div>
      <div class="vs-brief-grid">
        <div class="vs-field wide"><label>${L("Topic / title", "课题 / 标题")}</label><input class="vs-input" id="vsBriefTopic" value="${escAttr(brief.topic || plan.title || "")}" placeholder="${L("e.g. 医 · the story of a character", "例如：医 · 汉字的故事")}"></div>
        <div class="vs-field"><label>${L("Learner level", "适用学段")}</label><input class="vs-input" id="vsBriefGrade" value="${escAttr(brief.grade || "")}" placeholder="${L("e.g. 小学高年级", "例如：小学高年级")}"></div>
        <div class="vs-field"><label>${L("Output language", "成片语言")}</label><select class="vs-select" id="vsBriefLanguage"><option value="zh-CN" ${String(brief.language || "").startsWith("zh") ? "selected" : ""}>中文（普通话）</option><option value="en" ${String(brief.language || "") === "en" ? "selected" : ""}>English</option></select></div>
        <div class="vs-field"><label>${L("Target seconds", "目标时长（秒）")}</label><input class="vs-input" id="vsBriefDuration" type="number" min="4" max="600" step="1" value="${escAttr(brief.duration_sec || plan.duration_sec || 90)}"></div>
        <div class="vs-field full"><label>${L("Learning goals", "学习目标")}</label><textarea class="vs-textarea" id="vsBriefObjectives" placeholder="${L("What should the learner be able to explain or do afterwards?", "学习者看完后能解释或做到什么？")}">${esc(brief.objectives || "")}</textarea></div>
        <div class="vs-field wide"><label>${L("Look & feel", "风格与氛围")}</label><textarea class="vs-textarea" id="vsBriefStyle">${esc(brief.style || "")}</textarea></div>
        <div class="vs-field wide"><label>${L("Must include", "必须包含")}</label><textarea class="vs-textarea" id="vsBriefInclude">${esc(brief.must_include || "")}</textarea></div>
        <div class="vs-field full"><label>${L("Source notes / fact-check material", "参考资料与事实核对")}</label><textarea class="vs-textarea" id="vsBriefNotes" style="min-height:44px">${esc(brief.source_notes || "")}</textarea></div>
      </div>
      <div class="vs-row" style="margin-top:10px"><button type="button" class="vs-btn primary sm" data-action="save-brief">${L("Save brief", "保存说明")}</button><button type="button" class="vs-btn sm" data-action="save-brief-rebuild">${L("Save & rebuild starter", "保存并重建起步方案")}</button><span class="vs-small vs-muted">${L("Saving a brief does not rewrite an edited plan.", "保存说明不会自动覆盖已编辑的方案。")}</span></div>
    </div>`;
    const storyboard = `<div class="vs-section-title" style="margin-top:16px">${L("Storyboard & shots", "分镜与镜头")}<span class="vs-section-sub">${L("drag a scene card into the Director to reference it", "将镜头卡片拖到右侧对话框即可引用")}</span></div>
      <div class="vs-scene-list">${scenes.map(sceneCard).join("") || `<div class="vs-card vs-muted">${L("No scenes yet. Ask the Director to draft a plan.", "还没有镜头。可让导演生成方案。")}</div>`}</div>`;
    return `${planCard}${manimWorkflowHtml()}${batchWorkflowHtml()}<div style="height:12px"></div><div class="vs-plan-top">${briefForm}${quoteCard}</div>${storyboard}`;
  }
  function sceneCard(s) {
    const p = S.project, idx = s.index || 1, hasTakes = (s.video_asset_ids || []).length > 0;
    const isManim = sceneUsesManim(s), isHtml = !isManim && sceneUsesHtml(s), mr = s.manim_render || {}, hr = s.html_render || {}, hasManim = isManim && sceneManimReady(s), hasHtml = isHtml && sceneHtmlReady(s);
    const manimOk = manimHasBeats(s), beats = s.manim?.beats || [];
    const rt = manimRuntime(); const available = rt.available !== false;
    const mrAsset = hasManim ? findAsset(mr.asset_id) : null;
    const lines = (s.lines || []).map(line => `<div class="vs-line-row">
      <span class="vs-line-speaker">${esc(line.cast_name || (findCast(line.cast_id)?.name) || "Voice")}</span>
      <span class="vs-line-text">${esc(line.text)}</span>
      <button type="button" class="vs-btn sm ${line.audio_asset_id ? "" : "accent"}" data-action="scene-voice" data-scene="${esc(s.id)}" data-line="${esc(line.id)}" title="${L("Create a speech review card for this line", "为这句台词创建配音卡片")}">${line.audio_asset_id ? "✓ " + L("voice", "已配") : L("Voice", "配音")}</button>
    </div>`).join("") || `<div class="vs-small vs-muted">${L("No spoken lines yet.", "还没有口播台词。")}</div>`;
    const status = isManim
      ? (hasManim ? `<span class="vs-badge green">${L("Manim ready · free", "Manim 就绪 · 免费")}</span>` : `<span class="vs-badge accent">${L("Manim · free vector", "Manim · 免费矢量")}</span>`)
      : (isHtml ? (hasHtml ? `<span class="vs-badge green">${L("HTML ready · free", "HTML 就绪 · 免费")}</span>` : `<span class="vs-badge accent">${L("HTML/GSAP · free", "HTML/GSAP · 免费")}</span>`)
        : (s.status === "video_ready" ? `<span class="vs-badge green">${L("video ready", "视频就绪")}</span>` : (s.voice_status === "ready" ? `<span class="vs-badge green">${L("voice ready", "配音就绪")}</span>` : `<span class="vs-badge">${L("planned", "待制作")}</span>`)));
    const kinds = beats.map(b => manimKindLabel(b.kind)).slice(0, 4).join(" / ") || "—";
    const manimPanel = isManim ? `<div class="vs-manim-scene"> 
      <div class="vs-row" style="gap:6px"><span class="vs-badge green">Manim</span><b class="vs-small">${esc(beats.length)} ${L("beats", "个动画")} · ${esc(manimThemeLabel(s.manim?.theme))}</b><span class="vs-small vs-muted">${esc(kinds)}</span></div>
      ${beats.length ? `<div class="vs-manim-beat-chips">${beats.slice(0, 6).map((b, i) => `<span class="vs-chip" title="${escAttr(manimBeatPreview(b))}">${i + 1}. ${esc(manimKindLabel(b.kind))}${manimBeatPreview(b) ? " · " + esc(manimBeatPreview(b)) : ""}</span>`).join("")}</div>` : ""}
      ${!manimOk ? `<div class="vs-small" style="color:var(--red);line-height:1.45">${L("This scene is marked for Manim but has no scoreboard yet. Use Edit plan (or ask Video Agent) to add its beats, or switch Visual mode to Generated.", "这个镜头已标记为 Manim，但还没有动画分镜。请在“编辑分镜”中补充，或把 Visual mode 改为 Generated。")}</div>` : ""}
    </div>` : "";
    const htmlPanel = isHtml ? `<div class="vs-manim-scene vs-html-panel"><div class="vs-row" style="gap:6px"><span class="vs-badge accent">HTML/GSAP</span><b class="vs-small">${esc((s.html?.beats || []).length)} ${L("beats", "个动画")} · ${esc(L("free local motion", "免费本地动效"))}</b><span class="vs-small vs-muted">${esc((s.html?.beats || []).map(b => htmlKindLabel(b.kind)).slice(0, 5).join(" / "))}</span></div>${s.html?.beats?.length ? `<div class="vs-manim-beat-chips">${s.html.beats.slice(0, 6).map((b, i) => `<span class="vs-chip">${i + 1}. ${esc(htmlKindLabel(b.kind))} · ${esc(String(b.heading || b.text || b.kicker || "").slice(0, 36))}</span>`).join("")}</div>` : `<div class="vs-small" style="color:var(--red)">${L("This scene is marked HTML but has no motion scoreboard yet.", "此镜头标记为 HTML，但还没有动效分镜。")}</div>`}</div>` : "";
    const htmlAsset = hasHtml ? findAsset(hr.asset_id) : null;
    const lb = (!isManim && !isHtml) ? (S.lookbook?.scenes || []).find(x => x.scene_id === s.id) : null;
    const hasApprovedStill = lb ? lb.status === "approved" : !!(s.keyframe_status === "approved" && s.keyframe_approved_asset_id);
    const kfAsset = !hasManim && !hasHtml && s.keyframe_asset_id ? findAsset(s.keyframe_asset_id) : null;
    const preview = htmlAsset
      ? `<div class="vs-keyframe-preview vs-manim-preview"><video controls preload="metadata" playsinline src="${esc(htmlAsset.url)}"></video><span class="vs-badge accent">HTML · GSAP · ${esc(hr.width || "?")}×${esc(hr.height || "?")} · ${L("free", "免费")}</span></div>`
      : (mrAsset
      ? `<div class="vs-keyframe-preview vs-manim-preview"><video controls preload="metadata" playsinline src="${esc(mrAsset.url)}"></video><span class="vs-badge">Manim · ${esc(mr.width || "?")}×${esc(mr.height || "?")} · ${L("free", "免费")}</span></div>`
      : (kfAsset ? `<div class="vs-keyframe-preview"><img src="${esc(kfAsset.url)}" alt="${escAttr(s.title || "Key image")}"><span class="vs-badge ${hasApprovedStill ? "green" : "warn"}">${hasApprovedStill ? L("Confirmed hero still", "已确认主画面") : L("Hero still · awaiting your confirmation", "主画面 · 待你确认")}</span></div>` : ""));
    const lastNote = isManim
      ? (hasManim ? `<div class="vs-small vs-muted" style="margin-top:7px">${L("Last Manim render", "上次 Manim 渲染")}：${esc(mr.width || "?")}×${esc(mr.height || "?")} · ${esc(mr.fps || p.format?.fps || "?")}fps · ${fmtNum(mr.duration_sec, 1)}s · ${mr.quality === "draft" ? L("draft", "草稿") : L("standard", "标准")} · Manim ${esc(mr.manim_version || "")}${mr.render_seconds ? " · " + fmtNum(mr.render_seconds, 1) + "s " + L("render", "渲染") : ""}</div>` : "")
      : isHtml ? (hasHtml ? `<div class="vs-small vs-muted" style="margin-top:7px">${L("Last HTML render", "上次 HTML 渲染")}：${esc(hr.width || "?")}×${esc(hr.height || "?")} · ${esc(hr.fps || p.format?.fps || "?")}fps · ${fmtNum(hr.duration_sec, 1)}s · ${esc(hr.mode === "custom-sandboxed" ? L("sandboxed custom HTML", "沙盒自定义 HTML") : L("structured library", "结构化模板库"))} · ${esc(hr.theme || "design system")}</div>` : "")
      : (s.generation?.prompt || s.video_asset_ids?.length ? `<div class="vs-small vs-muted" style="margin-top:7px">${L("Last video generation", "上次视频设置")}：${esc(s.generation?.model || "")} ${esc(s.generation?.resolution || "")} · ${esc(s.generation?.duration || "")}s · ${esc((s.generation?.region || p.region || "").toUpperCase())}${s.quality_tier === "final" ? " · " + L("upgraded", "已升级") : s.quality_tier === "preview" ? " · " + L("cheap preview", "低价预览") : ""}</div>` : "");
    const footer = isManim
      ? `<button type="button" class="vs-btn sm accent" data-action="scene-manim" data-scene="${esc(s.id)}" ${available ? "" : "disabled"} title="${escAttr(available ? L("Open Manim options · free local render", "打开 Manim 选项 · 免费本地渲染") : (rt.install_hint || L("Local Manim needs setup", "本地 Manim 尚未就绪")))}">${icon("spark")}${hasManim ? L("Re-render Manim · free", "重新渲染 Manim · 免费") : L("Render Manim · free", "渲染 Manim · 免费")}</button>
        ${mrAsset ? `<button type="button" class="vs-btn sm ghost" data-action="review-asset" data-asset="${esc(mr.asset_id)}">${L("Flash review", "Flash 复核")}</button>` : ""}`
      : isHtml ? `<button type="button" class="vs-btn sm accent" data-action="scene-html" data-scene="${esc(s.id)}" ${(S.boot?.html_runtime?.available === false) ? "disabled" : ""}>${icon("spark")}${hasHtml ? L("Re-render HTML · free", "重新渲染 HTML · 免费") : L("Render HTML · free", "渲染 HTML · 免费")}</button>${htmlAsset ? `<button type="button" class="vs-btn sm ghost" data-action="review-asset" data-asset="${esc(hr.asset_id)}">${L("Flash review", "Flash 复核")}</button>` : ""}`
      : `<button type="button" class="vs-btn sm ${hasApprovedStill ? "" : "accent"}" data-action="open-lookbook" data-scene="${esc(s.id)}">${icon("spark")}${hasApprovedStill ? L("Still Lookbook · confirmed ✓", "Still Lookbook · 已确认 ✓") : L("Open Still Lookbook · confirm picture", "打开 Still Lookbook · 确认画面")}</button>
        ${hasApprovedStill ? `<button type="button" class="vs-btn sm accent" data-action="${hasTakes ? "scene-rerun" : "scene-video"}" data-scene="${esc(s.id)}">${icon("spark")}${hasTakes ? L("Rerun scene", "重做本镜头") : L("Generate video", "生成视频")}</button>` : ""}
        ${s.active_video_asset_id || s.keyframe_asset_id ? `<button type="button" class="vs-btn sm ghost" data-action="review-asset" data-asset="${esc(s.active_video_asset_id || s.keyframe_asset_id)}">${L("Flash review", "Flash 复核")}</button>` : ""}`;
    return `<article class="vs-scene-card" data-scene-id="${esc(s.id)}">
      <div class="vs-scene-head" draggable="true" data-chip-type="scene" data-chip-id="${esc(s.id)}" data-chip-label="${escAttr(`Shot ${idx} · ${s.title || ""}`)}">
        <span class="vs-scene-num">${String(idx).padStart(2, "0")}</span>
        <div class="vs-scene-title"><b>${esc(s.title || L("Untitled scene", "未命名镜头"))}</b><span>${clock(s.start_sec)} – ${clock(s.end_sec)} · ${fmtNum(s.duration_sec, 1)}s${s.purpose ? " · " + esc(s.purpose) : ""}</span></div>
        <span class="vs-drag-hint">⋮⋮ ${L("drag", "拖入")}</span>
        ${status}${(!isManim && !isHtml && s.video_needs_remake) ? `<span class="vs-badge red">${L("Video needs remake", "视频需重做")}</span>` : ""}${(!isManim && !isHtml && kfAsset && !hasApprovedStill) ? `<span class="vs-badge warn">${L("Still awaiting confirmation", "主画面待确认")}</span>` : ""}
      </div>
      <div class="vs-scene-body">
        <div>
          <div class="vs-scene-label">${L("Dialogue & narration", "台词与口播")}</div>
          ${lines}
          ${s.on_screen_text ? `<div class="vs-row" style="margin-top:8px"><span class="vs-badge">${L("On screen", "屏幕文字")}</span><span class="vs-small" style="flex:1">${esc(s.on_screen_text)}</span></div>` : ""}
          ${s.audio_cue ? `<div class="vs-small vs-muted" style="margin-top:6px">♪ ${esc(s.audio_cue === "marker_scribble" ? L("marker writing sound cue", "白板笔书写音效提示") : s.audio_cue === "soft_chime" ? L("soft chime cue", "轻提示音提示") : s.audio_cue)}</div>` : ""}
          ${s.teaching_note ? `<div class="vs-small vs-muted" style="margin-top:6px">${L("Note:", "教学备注：")} ${esc(s.teaching_note)}</div>` : ""}
          ${manimPanel}${htmlPanel}
        </div>
        <div>
          ${preview}
          <div class="vs-scene-label">${L("Visual prompt / shot direction", "画面提示 / 镜头方向")}</div>
          <div class="vs-scene-visual">${esc(s.visual_prompt || s.video_prompt || "—")}</div>
          ${lastNote}
        </div>
      </div>
      <div class="vs-scene-foot">
        ${status}<span class="vs-small vs-muted">${(s.cast_ids || []).length} ${L("characters", "个角色")}</span>
        ${footer}
      </div>
    </article>`;
  }
  function briefFromForm() {
    const val = id => (document.getElementById(id)?.value || "").trim();
    return { topic: val("vsBriefTopic"), grade: val("vsBriefGrade"), language: val("vsBriefLanguage"),
      duration_sec: Number(val("vsBriefDuration") || 90), objectives: val("vsBriefObjectives"),
      style: val("vsBriefStyle"), must_include: val("vsBriefInclude"), source_notes: val("vsBriefNotes") };
  }

  // ---------------------------------------------------------------------
  // Edit tab
  // ---------------------------------------------------------------------
  function defaultTrackForAsset(asset) {
    if (!asset) return "video";
    if (["video", "image", "export"].includes(asset.kind)) return "video";
    if (asset.role === "music") return "music";
    if (asset.role === "sfx") return "sfx";
    return "voice";
  }
  function activeClipAt(t, trackType = "video") {
    const p = S.project; if (!p) return null;
    const track = (p.timeline?.tracks || []).find(x => x.type === trackType);
    if (!track) return null;
    return [...(track.clips || [])].reverse().find(c => t >= Number(c.start) - 0.001 && t < Number(c.start) + Number(c.duration) - 0.001) || null;
  }
  function activeTitleAt(t) { return activeClipAt(t, "title"); }
  function stageMediaKey() {
    const clip = activeClipAt(S.playhead, "video");
    if (!clip) return "none";
    const a = findAsset(clip.asset_id);
    if (!a) return "missing|" + clip.id;
    return [clip.id, clip.asset_id, clip.start, clip.duration, clip.source_start || 0,
      JSON.stringify(clip.crop || {}), clip.opacity ?? 1, clip.fit || "cover"].join("|");
  }
  function stageVisualHtml() {
    const p = S.project; if (!p) return "";
    const t = S.playhead;
    const clip = activeClipAt(t, "video");
    let inner = "";
    if (clip) {
      const a = findAsset(clip.asset_id);
      if (a) {
        const c = clip.crop || { x: 0, y: 0, w: 1, h: 1 };
        const cw = Math.max(0.05, Number(c.w) || 1), ch = Math.max(0.05, Number(c.h) || 1), cx = Number(c.x) || 0, cy = Number(c.y) || 0;
        const st = `width:${(100 / cw).toFixed(3)}%;height:${(100 / ch).toFixed(3)}%;left:${(-cx / cw * 100).toFixed(3)}%;top:${(-cy / ch * 100).toFixed(3)}%;opacity:${clip.opacity ?? 1};`;
        const cssFilter = `brightness(${(1 + (Number(clip.brightness) || 0)).toFixed(3)}) contrast(${(Number(clip.contrast ?? 1) || 1).toFixed(3)}) saturate(${(Number(clip.saturation ?? 1) || 0).toFixed(3)})`;
        const fit = String(clip.fit || "cover");
        if (fit === "blur" || fit === "contain") {
          const fitStyle = `width:100%;height:100%;left:0;top:0;object-fit:contain;opacity:${clip.opacity ?? 1};filter:${cssFilter};`;
          if (a.kind === "image") inner = `<div class="vs-stage-media vs-stage-fit-${fit}">${fit === "blur" ? `<img class="vs-stage-blur-bg" src="${esc(a.url)}" alt="" draggable="false">` : ""}<img src="${esc(a.url)}" alt="" style="${fitStyle}" draggable="false"></div>`;
          else inner = `<div class="vs-stage-media vs-stage-fit-${fit}">${fit === "blur" ? `<video class="vs-stage-blur-bg" src="${esc(a.url)}" muted playsinline preload="auto"></video>` : ""}<video id="vsStageVideo" src="${esc(a.url)}" preload="auto" playsinline style="${fitStyle}"></video></div>`;
        } else if (a.kind === "image") inner = `<div class="vs-stage-media"><img src="${esc(a.url)}" alt="" style="${st}filter:${cssFilter};" draggable="false"></div>`;
        else inner = `<div class="vs-stage-media"><video id="vsStageVideo" src="${esc(a.url)}" preload="auto" playsinline style="${st}filter:${cssFilter};"></video></div>`;
      }
    }
    if (inner) {
      const band = captionBandPct();
      return `${band > 0 ? `<div class="vs-stage-content-area" style="height:${(100 - band).toFixed(2)}%">${inner}</div>` : inner}${band > 0 ? `<div class="vs-stage-band" style="height:${band}%"></div>` : ""}`;
    }
    // A title over a gap should sit on a clean black stage, not on the "empty" helper.
    if (activeTitleAt(t)) return "";
    if (captionBandPct() > 0) return `<div class="vs-stage-empty" style="height:${(100 - captionBandPct()).toFixed(2)}%">${L("Nothing at this frame", "这一帧还没有画面")}</div><div class="vs-stage-band" style="height:${captionBandPct()}%"></div>`;
    return `<div class="vs-stage-empty"><b>${L("Nothing at this frame", "这一帧还没有画面")}</b><span>${L("Select an asset and add it to the timeline, add a title, or generate a shot from Plan.", "从素材库添加视频/图片、添加标题，或在 Plan 中生成镜头。")}</span><em class="vs-timecode" style="font-style:normal">${clock(t, true)}</em></div>`;
  }
  function captionBandPct() { try { return clamp(Number(S.project?.layout?.caption_band_pct ?? 0), 0, 40); } catch (err) { return 0; } }
  function stageExtraHtml() {
    const t = S.playhead;
    const clip = activeClipAt(t, "video");
    const title = activeTitleAt(t);
    let inner = "";
    if (title) {
      const st = title.style || {};
      const pos = ["center", "top", "bottom"].includes(st.position) ? st.position : "center";
      const size = pos === "center" ? `font-size:clamp(15px,${Math.round((Number(st.size_ratio) || 0.085) * 190)}px,34px);font-weight:${st.font_weight === "normal" ? 500 : 750};` : "";
      inner += `<div class="vs-stage-overlay ${pos}" style="color:${esc(st.color || "#ffffff")};${size}"><span style="background:${esc(st.background || "rgba(8,10,14,.66)")}">${esc(title.text || title.name || "")}</span></div>`;
    }
    if (clip || title) {
      inner += `<span class="vs-stage-caption">${clip ? esc(clip.name || "") : L("Title overlay", "标题图层")}</span>`;
    }
    inner += subtitleStageHtml();
    return inner;
  }
  function renderStageContents() {
    return `<div id="vsStageMediaHost">${stageVisualHtml()}</div><div id="vsStageExtraHost">${stageExtraHtml()}</div><div id="vsStageAudioHost" hidden></div>`;
  }
  function renderEdit() {
    const p = S.project; if (!p) return "";
    const total = timelineDuration(), t = clamp(S.playhead, 0, total);
    const sel = findClip(S.selectedClipId);
    const tracks = p.timeline?.tracks || [];
    const missingVoice = missingNarrationCount(p);
    const silentNotice = timelineHasAudibleAudio(p) ? `<div class="vs-audio-ready">🔊 ${L("Timeline audio is ready for playback and export.", "时间线已有声音，可播放和导出。")}</div>` : `<div class="vs-silent-notice"><span class="vs-silent-notice-icon">🔇</span><div><b>${L("This timeline has no sound yet.", "当前时间线没有声音。")}</b><span>${missingVoice ? L(`${missingVoice} narration line(s) still need voice audio — preview and export will be silent.`, `还有 ${missingVoice} 句旁白没有配音，当前预览和导出都是无声的。`) : L("Add narration, music, or upload a video with audio; preview and export will be silent otherwise.", "请添加旁白、音乐，或上传带声音的视频；否则预览和导出都会是无声的。")}</span></div><button type="button" class="vs-btn sm accent" data-action="${missingVoice ? "voice-batch" : "open-audio"}"${missingVoice ? "" : ' data-sub="music"'}>${missingVoice ? L("Generate all narration free with Edge TTS", "用免费 Edge TTS 生成全部旁白") : L("Add sound", "添加声音")}</button></div>`;
    const assets = [...(p.assets || [])].sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")));
    const binTiles = assets.map(a => {
      const isImg = a.kind === "image", isAud = a.kind === "audio";
      const thumb = isImg ? `<img src="${esc(a.url)}" alt="" loading="lazy">` : (a.kind === "video" || a.kind === "export" ? "▶" : isAud ? "♫" : "▧");
      return `<div class="vs-media-tile vs-media-tile-clickable" draggable="true" tabindex="0" role="button" data-action="open-asset" data-asset="${esc(a.id)}" title="${escAttr(L("Click to preview and edit · drag to Video Agent", "点击预览和编辑 · 拖到右侧引用"))}" data-chip-type="asset" data-chip-id="${esc(a.id)}" data-chip-label="${escAttr((a.name || a.kind) + " · " + a.kind)}">
        <div class="vs-media-thumb">${thumb}</div>
        <div class="vs-m-name" title="${escAttr(a.name || "")}">${esc(a.name || a.kind)}<br><span class="vs-muted">${esc(a.kind)}${a.duration ? " · " + fmtNum(a.duration, 1) + "s" : ""}</span></div>
        <button type="button" data-action="add-asset" data-asset="${esc(a.id)}">+ ${L("Add at playhead", "加到播放头")}</button>
      </div>`;
    }).join("") || `<div class="vs-small vs-muted">${L("Upload a clip, music, or generate a keyframe first.", "请先上传素材、导入音乐，或生成关键帧。")}</div>`;
    const clip = sel?.clip, track = sel?.track;
    let inspector = `<div class="vs-inspector"><h4>${L("Inspector", "属性")}</h4><div class="vs-small vs-muted" style="line-height:1.6">${L("Select a clip or title on the timeline to edit its timing, crop, opacity and audio level. Drag any clip into the Director to ask for a targeted change.", "在时间线选择一个片段或标题，可编辑时间、裁剪、透明度与音量。把任意片段拖入右侧对话框，可让导演只改这一处。")}</div>
      <div class="vs-divider"></div><div class="vs-small vs-muted">${L("Tip: the playhead is frame-quantized; use “Split” to cut precisely at the playhead. Export always conforms clips to the project Format Lock.", "提示：播放头会对齐到帧；用“分割”在播放头处精确切开。导出时所有素材都会按项目格式锁定进行适配。")}</div>
      ${p.plan?.accuracy_checklist?.length ? `<div class="vs-divider"></div><div class="vs-section-title" style="font-size:11px;margin-bottom:5px">${L("Accuracy checklist", "事实核对清单")}</div>${p.plan.accuracy_checklist.map(x => `<div class="vs-small vs-muted" style="margin-bottom:4px">☐ ${esc(x)}</div>`).join("")}` : ""}
    </div>`;
    if (clip) {
      const c = clip.crop || { x: 0, y: 0, w: 1, h: 1 };
      const isTitle = track.type === "title";
      inspector = `<div class="vs-inspector" data-inspector="1">
        <div class="vs-row between" style="margin-bottom:8px"><h4 style="margin:0">${isTitle ? L("Title overlay", "标题图层") : L("Clip inspector", "片段属性")}</h4><span class="vs-badge">${esc(track.name || track.id)}</span></div>
        ${!isTitle ? `<div class="vs-row" style="gap:5px;margin-bottom:8px">${track.id === "voice" ? `<button type="button" class="vs-btn primary sm" data-action="change-voice" data-clip="${esc(clip.id)}">🎙 ${L("Change voice / tune", "换声音 / 调音")}</button>` : ""}<button type="button" class="vs-btn sm" data-action="open-clip-settings" data-clip="${esc(clip.id)}">⚙ ${L("Clip settings…", "片段高级设置…")}</button></div>` : ""}
        <div class="vs-field"><label>${L("Name", "名称")}</label><input class="vs-input" id="vsPropName" value="${escAttr(clip.name || "")}"></div>
        <div class="vs-row" style="gap:5px"><div class="vs-field" style="flex:1"><label>${L("Start (s)", "开始（秒）")}</label><input class="vs-input" id="vsPropStart" type="number" step="0.05" value="${escAttr(fmtNum(clip.start, 2))}"></div><div class="vs-field" style="flex:1"><label>${L("Duration (s)", "时长（秒）")}</label><input class="vs-input" id="vsPropDuration" type="number" step="0.05" min="0.05" value="${escAttr(fmtNum(clip.duration, 2))}"></div></div>
        ${isTitle ? `<div class="vs-field"><label>${L("Text", "文字")}</label><textarea class="vs-textarea" id="vsPropText" style="min-height:52px">${esc(clip.text || "")}</textarea></div>
          <div class="vs-row" style="gap:5px"><div class="vs-field" style="flex:1"><label>${L("Position", "位置")}</label><select class="vs-select" id="vsPropPos"><option value="center" ${((clip.style || {}).position || "center") === "center" ? "selected" : ""}>${L("Center", "居中")}</option><option value="bottom" ${(clip.style || {}).position === "bottom" ? "selected" : ""}>${L("Bottom", "底部")}</option><option value="top" ${(clip.style || {}).position === "top" ? "selected" : ""}>${L("Top", "顶部")}</option></select></div><div class="vs-field" style="flex:1"><label>${L("Size", "字号")}</label><input class="vs-input" id="vsPropSize" type="number" step="0.005" min="0.025" max="0.24" value="${escAttr((clip.style || {}).size_ratio || 0.085)}"></div></div>
          <div class="vs-row" style="gap:5px"><div class="vs-field" style="flex:1"><label>${L("Text color", "文字色")}</label><input class="vs-input" id="vsPropColor" type="color" value="${escAttr((clip.style || {}).color || "#ffffff")}" style="height:28px;padding:2px"></div><div class="vs-field" style="flex:1"><label>${L("BG color", "底色")}</label><input class="vs-input" id="vsPropBg" value="${escAttr((clip.style || {}).background || "rgba(12,14,18,0.66)")}"></div></div>
        ` : `<div class="vs-row" style="gap:5px"><div class="vs-field" style="flex:1"><label>${L("Opacity", "不透明度")}</label><input class="vs-input" id="vsPropOpacity" type="number" step="0.05" min="0" max="1" value="${escAttr(clip.opacity ?? 1)}"></div><div class="vs-field" style="flex:1"><label>${L("Volume", "音量")}</label><input class="vs-input" id="vsPropVolume" type="number" step="0.05" min="0" max="4" value="${escAttr(clip.volume ?? 1)}"></div></div>
          <div class="vs-field"><label>${L("Fit on canvas", "画布适配")}</label><select class="vs-select" id="vsPropFit"><option value="cover" ${(clip.fit || "cover") === "cover" ? "selected" : ""}>${L("Cover (fill & crop)", "填充并裁切")}</option><option value="contain" ${clip.fit === "contain" ? "selected" : ""}>${L("Contain (letterbox)", "完整显示并留边")}</option></select></div>
          <div class="vs-field-label">${L("Crop (0–1, left/top/width/height)", "裁剪（左/上/宽/高，0–1）")}</div>
          <div class="vs-crop-fields"><input class="vs-input" id="vsCropX" type="number" step="0.01" min="0" max="1" value="${escAttr(c.x ?? 0)}" title="x"><input class="vs-input" id="vsCropY" type="number" step="0.01" min="0" max="1" value="${escAttr(c.y ?? 0)}" title="y"><input class="vs-input" id="vsCropW" type="number" step="0.01" min="0.05" max="1" value="${escAttr(c.w ?? 1)}" title="w"><input class="vs-input" id="vsCropH" type="number" step="0.01" min="0.05" max="1" value="${escAttr(c.h ?? 1)}" title="h"></div>
        `}
        <div class="vs-row" style="margin-top:9px"><button type="button" class="vs-btn primary sm" data-action="apply-inspector">${L("Apply changes", "应用修改")}</button>${!isTitle ? `<button type="button" class="vs-btn sm ghost" data-action="reset-crop">${L("Reset crop", "重置裁剪")}</button>` : ""}</div>
        <div class="vs-divider"></div><div class="vs-small vs-muted">${L("Changes are saved as a new version; Undo restores the previous one. A paid rerun is never triggered from here.", "修改会保存为新版本；撤销可恢复上一个版本。这里不会触发任何付费重生成。")}</div>
      </div>`;
    }

    const step = total <= 30 ? 5 : total <= 100 ? 10 : total <= 240 ? 30 : 60;
    let ticks = "";
    for (let x = 0; x <= total + 0.01; x += step) ticks += `<span class="vs-ruler-tick" style="left:${Math.min(100, x / total * 100)}%">${clock(x)}</span>`;
    const trackHtml = tracks.map((tr) => {
      const clips = [...(tr.clips || [])].sort((a, b) => a.start - b.start).map(c => {
        const left = c.start / total * 100, width = Math.max(0.8, c.duration / total * 100);
        const selected = S.selectedClipId === c.id || (S.selectedClipIds || []).includes(c.id);
        const badges = [
          c.muted ? "M" : "", c.pip ? "PiP" : "", c.freeze_at != null ? "❄" : "",
          Math.abs(Number(c.speed || 1) - 1) > 0.001 ? `${Number(c.speed).toFixed(2)}×` : "",
          c.transition_in && c.transition_in !== "none" ? "⇢" : "", c.zoom && Number(c.zoom) > 1.01 ? "＋" : ""
        ].filter(Boolean).join(" ");
        const title = `${c.name || "Clip"} · ${clock(c.start)}–${clock(c.start + c.duration)}${badges ? " · " + badges : ""}`;
        const handle = `<span class="vs-clip-handle %s" data-trim="%s" title="${L("Drag to resize duration: fast-forward / slow-motion (keeps full content, not a trim)", "拖拽缩放时长：快进 / 慢放（保留全部内容，不是裁剪）")}"></span>`;
        return `<div class="vs-clip track-${esc(tr.type)} ${selected ? "selected" : ""}" data-clip="${esc(c.id)}" data-track="${esc(tr.id)}" draggable="false" style="left:${left}%;width:${width}%" title="${escAttr(title)}">${handle.replace("%s", "left").replace("%s", "start")}<span class="vs-clip-label">${esc(c.name || "Clip")}</span>${badges ? `<span class="vs-clip-badges">${esc(badges)}</span>` : ""}${handle.replace("%s", "right").replace("%s", "end")}</div>`;
      }).join("");
      const isAudio = tr.type === "audio";
      const name = loc(tr.name) || tr.name || tr.id;
      return `<div class="vs-track ${tr.locked ? "locked" : ""} ${tr.hidden ? "track-hidden" : ""}" data-track-id="${esc(tr.id)}"><div class="vs-track-label" data-track-id="${esc(tr.id)}" title="${escAttr(name)} · ${L("Right-click for track actions", "右键管理轨道")}"><em></em><span class="vs-track-name">${esc(name)}</span><span class="vs-track-tools"><button type="button" class="${tr.locked ? "active" : ""}" data-action="track-toggle-lock" data-track="${esc(tr.id)}" title="${tr.locked ? L("Unlock track", "解锁轨道") : L("Lock track", "锁定轨道")}">L</button><button type="button" class="${tr.hidden ? "active" : ""}" data-action="track-toggle-hidden" data-track="${esc(tr.id)}" title="${tr.hidden ? L("Show track", "显示轨道") : L("Hide track", "隐藏轨道")}">◉</button>${isAudio ? `<button type="button" class="${tr.muted ? "active" : ""}" data-action="track-toggle-mute" data-track="${esc(tr.id)}" title="${tr.muted ? L("Unmute track", "取消静音") : L("Mute track", "静音")}">M</button>` : ""}</span></div><div class="vs-track-lane" data-track-id="${esc(tr.id)}">${clips}</div></div>`;
    }).join("");
    const empty = !allClips().length;
    return `<div class="vs-edit">
      <div class="vs-edit-toolbar">
        <button type="button" class="vs-btn sm ${S.playing ? "accent" : ""}" data-action="toggle-play">${icon(S.playing ? "pause" : "play")}${S.playing ? L("Pause", "暂停") : L("Play", "播放")}</button>
        <span class="vs-timecode">${clock(t, true)} / ${clock(total)}</span>
        <span class="vs-sep"></span>
        <button type="button" class="vs-btn sm" data-action="split-clip" ${clip ? "" : "disabled"} title="${L("Split the selected clip at the playhead", "在播放头处分割所选片段")}">${icon("scissors")}${L("Split", "分割")}</button>
        <button type="button" class="vs-btn sm" data-action="trim-start" title="${L("Explicit crop (removes 0.25s from the head). To fast-forward or slow down, drag clip edges instead.", "明确裁剪：真正移除开头 0.25 秒。若要快进/慢放，请拖片段左右边缘缩放。")}" ${clip ? "" : "disabled"}>${L("Trim start −0.25s", "裁掉开头 0.25s")}</button>
        <button type="button" class="vs-btn sm" data-action="trim-end" title="${L("Explicit crop (removes 0.25s from the end). To fast-forward or slow down, drag clip edges instead.", "明确裁剪：真正移除结尾 0.25 秒。若要快进/慢放，请拖片段左右边缘缩放。")}" ${clip ? "" : "disabled"}>${L("Trim end −0.25s", "裁掉结尾 0.25s")}</button>
        <button type="button" class="vs-btn sm" data-action="duplicate-clip" ${clip ? "" : "disabled"}>${icon("copy")}${L("Duplicate", "复制")}</button>
        <button type="button" class="vs-btn sm danger" data-action="delete-clip" ${clip ? "" : "disabled"}>${icon("trash")}${L("Delete", "删除")}</button>
        <span class="vs-sep"></span>
        <button type="button" class="vs-btn sm" data-action="add-title" ${S.playhead >= total ? "disabled" : ""}>＋ ${L("Title at playhead", "播放头加标题")}</button>
        ${(() => { const sub = subState(); return `<button type="button" class="vs-btn sm ${sub.cues.length ? "" : "accent"}" data-action="open-subtitles" title="${L("Generate, translate and style subtitles", "生成、翻译并设置字幕样式")}">CC · ${sub.cues.length ? `${L("Subtitles", "字幕")} ${sub.cues.length}` : L("Generate subtitles", "生成字幕")}</button><button type="button" class="vs-btn sm accent" data-action="open-platforms" title="${L("Build platform-ready delivery packages", "生成适配各平台的交付包")}">${L("Platform delivery", "平台交付")}${(p.deliveries || []).length ? ` <span class="vs-tab-count">${(p.deliveries || []).length}</span>` : ""}</button>`; })()}
        <div class="vs-spacer"></div>
        <button type="button" class="vs-btn sm ghost" data-action="clip-copy" ${clip ? "" : "disabled"} title="${L("Copy selected clips (Ctrl+C)", "复制所选片段（Ctrl+C）")}">${icon("copy")}${L("Copy", "复制")}</button>
        <button type="button" class="vs-btn sm ghost" data-action="clip-paste" ${S.clipboard?.clips?.length ? "" : "disabled"} title="${L("Paste at playhead (Ctrl+V)", "在播放头粘贴（Ctrl+V）")}">${L("Paste", "粘贴")}</button>
        <button type="button" class="vs-btn sm ghost" data-action="undo-last">${icon("undo")}${L("Undo", "撤销")}</button>
        <button type="button" class="vs-btn sm ghost" data-action="redo-last" ${S.project._redo ? "" : "disabled"}>${L("Redo", "重做")}</button>
      </div>
      <details class="vs-edit-log"><summary>${L("Recent edits & undo stack", "最近编辑与撤销栈")} · ${(p.versions || []).length} ${L("versions", "个版本")}</summary><div class="vs-edit-log-list">${[...(p.versions || [])].slice(-8).reverse().map(v => `<button type="button" class="vs-btn sm ghost ${v.id === p.active_version_id ? "active" : ""}" data-action="restore-version" data-id="${esc(v.id)}" ${v.id === p.active_version_id ? "disabled" : ""}>v${esc(v.number)} · ${esc(v.label || v.kind || "")}</button>`).join("")}</div></details>
      <div class="vs-edit-body">
        <aside class="vs-bin">
          <div class="vs-bin-head"><b>${L("Media", "素材库")}</b><span class="vs-badge">${assets.length}</span></div>
          <div class="vs-media-grid">${binTiles}</div>
          <div class="vs-bin-actions">
            <button type="button" class="vs-btn sm" data-action="upload-media" data-kind="video">${icon("upload")}${L("Upload video", "上传视频")}</button>
            <button type="button" class="vs-btn sm" data-action="upload-media" data-kind="image">${icon("upload")}${L("Upload image", "上传图片")}</button>
            <button type="button" class="vs-btn sm" data-action="upload-media" data-kind="audio">${icon("upload")}${L("Upload audio", "上传音频")}</button>
          </div>
        </aside>
        <section class="vs-preview-pane">
          <div class="vs-stage-wrap"><div class="vs-preview-shell" id="vsPreviewShell"><div class="vs-stage ${captionBandPct() > 0 ? "has-band" : ""}" id="vsStage" style="aspect-ratio:${esc(p.format?.width || 16)}/${esc(p.format?.height || 9)};--vs-band:${captionBandPct()}%">${renderStageContents()}</div><div class="vs-preview-resize right" data-preview-resize="right" aria-hidden="true" title="${L("Drag to resize the preview", "拖动调整预览大小")}"></div><div class="vs-preview-resize bottom" data-preview-resize="bottom" aria-hidden="true" title="${L("Drag to resize the preview", "拖动调整预览大小")}"></div><button type="button" class="vs-preview-resize corner" data-preview-resize="corner" aria-label="${L("Drag to resize the preview", "拖动调整预览大小")}" title="${L("Drag the corner to resize the preview · double-click to reset", "拖动角落调整预览大小 · 双击重置")}"></button></div></div>
          ${silentNotice}
          <div class="vs-transport"><input type="range" id="vsScrubber" min="0" max="${total}" step="0.01" value="${t}" aria-label="${L("Playhead", "播放头")}"><span class="vs-timecode">${clock(t, true)}</span></div>
        </section>
        ${inspector}
        <section class="vs-timeline-panel">
        <div class="vs-timeline-head"><b>${L("Timeline", "时间线")}</b><span class="vs-small vs-muted">${L("drag clip edges = fast-forward / slow-motion (resize, not trim) · editing a scene video auto-syncs its voice, captions and following scenes for free", "拖片段左右边缘 = 快进 / 慢放（缩放，不是裁剪）· 拖动场景视频会自动联动同一场景的配音、字幕与后续场景（本地免费）")}</span><div class="vs-spacer"></div><span class="vs-badge">${p.format?.fps || 30} fps</span></div>
          <div class="vs-timeline-scroll" id="vsTimelineScroll">
            <div class="vs-timeline-inner">
              <div class="vs-ruler">${ticks}</div>
              ${empty ? `<div class="vs-timeline-empty">${L("Empty timeline. Add a media item at the playhead, add a title, or approve a narration/video change card from Video Agent.", "时间线为空。可从素材库添加素材、添加标题，或在右侧批准配音/视频生成卡片。")}</div>` : ""}
              ${trackHtml}
              <div class="vs-playhead-rail"><div class="vs-playhead" style="--pos:${(t / total).toFixed(4)}"></div></div>
            </div>
          </div>
        </section>
      </div>
    </div>`;
  }

  // ---------------------------------------------------------------------
  // Cast & Voices tab
  // ---------------------------------------------------------------------
  function voiceOptions(selectedId) {
    const sys = allSystemVoices();
    const zhFirst = [...sys].sort((a, b) => (a.lang === b.lang ? 0 : a.lang === "zh" ? -1 : 1));
    let html = `<optgroup label="${L("System voices", "系统音色")}">` + zhFirst.map(v => `<option value="${esc(v.id)}" ${v.id === selectedId ? "selected" : ""}>${esc(v.name)}</option>`).join("") + `</optgroup>`;
    const clones = S.voices?.cloned || [];
    if (clones.length) html += `<optgroup label="${L("Cloned voices", "复刻音色")}">` + clones.map(v => `<option value="${esc(v.provider_voice_id)}" ${v.provider_voice_id === selectedId ? "selected" : ""} ${v.expired ? "disabled" : ""}>${esc(v.name)}${v.expired ? " · " + L("expired", "已过期") : " · " + L("clone", "复刻")}</option>`).join("") + `</optgroup>`;
    if (selectedId && !html.includes(`value="${escAttr(selectedId)}"`)) html += `<option value="${esc(selectedId)}" selected>${esc(voiceName(selectedId))}</option>`;
    return html;
  }
  function renderAudioTab() {
    const p = S.project || {};
    const sub = S.audioSub === "music" ? "music" : "cast";
    const castCount = (p.plan?.cast || []).length;
    const audioCount = (p.assets || []).filter(a => ["music", "sfx"].includes(a.role)).length;
    return `<div class="vs-subtabs" role="tablist" aria-label="${L("Cast and audio sections", "角色与声音分区")}">
      <button type="button" class="vs-subtab ${sub === "cast" ? "active" : ""}" data-action="audio-subtab" data-sub="cast">${L("Cast & Voices", "角色与声音")}<span class="vs-tab-count">${castCount}</span></button>
      <button type="button" class="vs-subtab ${sub === "music" ? "active" : ""}" data-action="audio-subtab" data-sub="music">${L("Music & Sound", "音乐与音效")}<span class="vs-tab-count">${audioCount}</span></button>
    </div>
    <div class="vs-audio-pane">${sub === "cast" ? renderCast() : renderMusic()}</div>`;
  }
  function renderCast() {
    const p = S.project, cast = p.plan?.cast || [];
    const castLines = (p.plan?.scenes || []).flatMap(s => s.lines || []);
    const missingLines = castLines.filter(l => !l.audio_asset_id || !findAsset(l.audio_asset_id)).length;
    const pendingBatch = (p.proposals || []).some(x => x.status === "pending" && x.kind === "batch_tts");
    const runningBatch = (p.jobs || []).some(j => ["queued", "running"].includes(j.status) && ["edge_tts", "batch_tts"].includes(j.kind));
    const batchCard = castLines.length ? (missingLines ? `<div class="vs-card vs-narration-batch"><div class="vs-narration-batch-copy"><span class="vs-badge accent">${L("Narration", "旁白配音")}</span><b>${L(`${missingLines} narration line(s) still have no voice`, `还有 ${missingLines} 句旁白没有配音`)}</b><span>${L("The first automatic narration pass uses free Microsoft Edge neural TTS (online, no MiniMax credits). It runs automatically in auto mode; if Edge cannot finish all lines, a paid MiniMax fallback card is created for your approval only.", "首次自动配音使用免费的 Microsoft Edge 神经语音（联网，不消耗 MiniMax 额度）。自动模式下会直接运行；只有 Edge 无法完成全部台词时，才会创建付费 MiniMax 备用卡片等你批准。")}</span></div><button type="button" class="vs-btn ${missingLines ? "accent" : "ghost"}" data-action="voice-batch" ${pendingBatch || runningBatch ? "disabled" : ""}>${icon("spark")}${pendingBatch ? L("Paid fallback card awaiting approval", "付费备用卡片等待批准") : runningBatch ? L("Generating free narration…", "正在免费生成旁白…") : L("Generate all missing narration free with Edge TTS", "用免费 Edge TTS 生成全部缺失旁白")}</button></div>` : `<div class="vs-card flat vs-small" style="color:var(--emerald)">✓ ${L("All narration lines have voice audio.", "所有旁白都有配音了。")}</div>`) : "";
    const cards = cast.map(c => {
      const photo = c.reference_asset_id ? findAsset(c.reference_asset_id) : null;
      const initial = (c.name || "?").trim().slice(0, 1).toUpperCase();
      const cloneStatus = voiceName(c.voice_id);
      return `<article class="vs-cast-card">
        <div class="vs-cast-head" draggable="true" data-chip-type="cast" data-chip-id="${esc(c.id)}" data-chip-label="${escAttr(c.name + " · " + (c.role || "character"))}">
          <div class="vs-avatar">${photo ? `<img src="${esc(photo.url)}" alt="">` : esc(initial)}</div>
          <div style="flex:1;min-width:0"><b>${esc(c.name || c.id)}</b><span>${esc(c.role || L("Character", "角色"))} · ${esc(cloneStatus)}</span></div>
          <span class="vs-drag-hint" title="${L("Drag to Video Agent", "拖入视频智能体")}">⋮⋮</span>
        </div>
        <div class="vs-grid-2">
          <div class="vs-field"><label>${L("Display name", "角色名")}</label><input class="vs-input" id="castName-${esc(c.id)}" value="${escAttr(c.name || "")}"></div>
          <div class="vs-field"><label>${L("Voice", "声音")}</label><select class="vs-select" id="castVoice-${esc(c.id)}">${voiceOptions(c.voice_id)}</select></div>
        </div>
        <div class="vs-field"><label>${L("Consistent appearance / personality", "稳定外貌与性格")}</label><textarea class="vs-textarea" id="castDesc-${esc(c.id)}" style="min-height:50px">${esc(c.description || "")}</textarea></div>
        <div class="vs-field"><label>${L("Voice delivery", "声音表演")}</label><input class="vs-input" id="castStyle-${esc(c.id)}" value="${escAttr(c.voice_style || "")}"></div>
        <div class="vs-cast-photo">
          ${photo ? `<img src="${esc(photo.url)}" alt="">` : `<div class="vs-avatar" style="width:44px;height:44px">${esc(initial)}</div>`}
          <div style="flex:1;min-width:0">${photo ? `${L("Reference photo attached", "已附参考照片")}<br><span class="vs-muted">${L("Consent recorded", "已记录授权确认")} · ${fmtDate(c.reference_consent_at)}</span>` : (c.photo_suggested ? L("No photo yet — text description works. Add a consent-backed photo for stronger character consistency.", "还没有照片。仅用文字描述也可生成；上传经授权的照片可提升角色一致性。") : L("Optional visual reference for this character.", "可选：上传此角色的视觉参考图。"))}</div>
          <button type="button" class="vs-btn sm" data-action="cast-photo" data-cast="${esc(c.id)}">${photo ? L("Change", "更换") : L("Add photo", "添加照片")}</button>
          ${photo ? `<button type="button" class="vs-btn sm ghost" data-action="cast-photo-remove" data-cast="${esc(c.id)}">${L("Remove", "移除")}</button>` : ""}
        </div>
        <div class="vs-row"><button type="button" class="vs-btn primary sm" data-action="save-cast" data-cast="${esc(c.id)}">${L("Save character", "保存角色")}</button>${allClips().some(x => x._trackId === "voice") ? `<button type="button" class="vs-btn accent sm" data-action="change-voice-cast" data-cast="${esc(c.id)}" data-scope="all">🎙 ${L("Change voice / tune", "换声音 / 调音")}</button>` : ""}<span class="vs-small vs-muted">${L("Dragging a character into chat gives Video Agent a structured cast reference.", "把角色拖进对话框，视频智能体会收到结构化角色引用。")}</span></div>
      </article>`;
    }).join("") || `<div class="vs-card vs-muted">${L("No cast in this plan yet. Ask Video Agent to add characters.", "方案里还没有角色。可以让视频智能体添加角色。")}</div>`;
    const clones = S.voices?.cloned || [];
    const clonedHtml = clones.map(v => {
      const exp = v.expires_at ? fmtDate(v.expires_at) : "—";
      return `<div class="vs-voice-row"><div class="vs-avatar" style="width:28px;height:28px;border-radius:8px">♫</div><div class="vs-grow"><b>${esc(v.name)}</b><small>${esc((v.region || "").toUpperCase())} · ${v.kind === "clone" ? L("cloned voice", "复刻音色") : esc(v.kind || "voice")} · ${v.expired ? L("expired — refresh by cloning again", "已过期，请重新复刻") : L("expires", "到期") + " " + esc(exp)}</small></div><span class="vs-badge ${v.expired ? "red" : "green"}">${v.expired ? L("expired", "已过期") : L("ready", "可用")}</span></div>`;
    }).join("") || `<div class="vs-small vs-muted">${L("No cloned voices yet. Clone once here and reuse the voice across projects.", "还没有复刻音色。在这里复刻一次，之后可跨项目复用。")}</div>`;
    const castSelect = cast.map(c => `<option value="${esc(c.id)}">${esc(c.name)}</option>`).join("");
    const cloneRegion = p.region || "cn";
    return `${batchCard}<div class="vs-section-title" style="display:flex;align-items:center;gap:8px;flex-wrap:wrap"><span>${L("Cast & Voices", "角色与声音")}<span class="vs-section-sub">${L("each speaking character gets a consistent voice and reference", "每位说话角色都有稳定的声音与视觉参考")}</span></span><button type="button" class="vs-btn sm accent" data-action="add-cast">${icon("plus")}${L("Add character", "添加角色")}</button></div>
      <div style="display:grid;grid-template-columns:minmax(0,1.5fr) minmax(290px,.85fr);gap:14px;align-items:start">
        <div><div class="vs-cast-grid">${cards}</div></div>
        <div class="vs-stack">
          <div class="vs-card">
            <div class="vs-section-title">${L("Cloned voices", "复刻音色")}<span class="vs-section-sub">${L("temporary: 7-day inactive expiry", "临时音色：7 天未使用会过期")}</span></div>
            ${clonedHtml}
            <div class="vs-divider"></div>
            <div class="vs-section-title" style="font-size:11.5px">${L("Clone a voice", "复刻一个新音色")}</div>
            <div class="vs-field"><label>${L("Voice name", "音色名称")}</label><input class="vs-input" id="vsCloneName" placeholder="${L("e.g. Dad · warm storyteller", "例如：爸爸 · 温暖讲述")}"></div>
            <div class="vs-field" style="margin-top:7px"><label>${L("Description (optional)", "备注（可选）")}</label><input class="vs-input" id="vsCloneDesc" placeholder="${L("Where the sample came from", "录音来源说明")}"></div>
            <div class="vs-field" style="margin-top:7px"><label>${L("Bind to character (optional)", "绑定到角色（可选）")}</label><select class="vs-select" id="vsCloneCast"><option value="">${L("Not bound yet", "暂不绑定")}</option>${castSelect}</select></div>
            <div class="vs-field" style="margin-top:7px"><label>${L("Clean voice sample · 10s–5min · mp3 / m4a / wav", "干净的单人录音 · 10 秒–5 分钟 · mp3 / m4a / wav")}</label><input class="vs-input" id="vsCloneSample" type="file" accept=".mp3,.m4a,.wav,audio/mpeg,audio/wav,audio/x-m4a"></div>
            <label class="vs-row" style="margin-top:8px;align-items:flex-start;font-size:10.7px;line-height:1.5;color:var(--text-2)"><input type="checkbox" id="vsCloneConsent" style="margin-top:2px"> <span>${L("I own this voice or have the speaker's explicit permission to clone it. I understand the clone is stored by MiniMax and expires after 7 days without a TTS call.", "我拥有该声音，或已获得说话者的明确授权。我了解复刻音色保存在 MiniMax，并在 7 天未用于合成后过期。")}</span></label>
            <button type="button" class="vs-btn accent sm" style="width:100%;margin-top:9px" data-action="clone-voice-submit">${icon("spark")}${L("Create voice-clone review card", "创建音色复刻卡片")}</button>
            <div class="vs-small vs-muted" style="margin-top:7px">${L("Region", "地区")}: ${esc(regionLabel(cloneRegion))} · ${L("cloning fee is estimated on the card; MiniMax may require identity verification.", "卡片上会估算复刻费用；MiniMax 可能要求完成实名验证。")}</div>
          </div>
          <div class="vs-card flat"><div class="vs-small vs-muted">${L("Voice direction: system voices are shared across both regions. Cloned voices belong to the account where they were created. Pronunciation can be tuned per line in the plan or by editing the voice script.", "音色说明：系统音色在两个地区通用，复刻音色仅属于创建它的账号。可在台词或方案中调整读音和语气。")}</div></div>
        </div>
      </div>`;
  }

  // ---------------------------------------------------------------------
  // Music & Sound tab
  // ---------------------------------------------------------------------
  function renderMusic() {
    const p = S.project, plan = p.plan || {}, musicCfg = plan.music || {};
    const musicAssets = (p.assets || []).filter(a => a.role === "music" || a.role === "sfx");
    const audioRows = musicAssets.map(a => `<div class="vs-card" style="padding:10px"><div class="vs-row between"><div><b class="vs-small">${esc(a.name)}</b><div class="vs-small vs-muted">${esc(a.role)} · ${a.duration ? fmtNum(a.duration, 1) + "s" : ""} · ${a.source === "local-synth" ? L("local synth", "本地合成") : esc((a.provenance?.source || ""))}</div></div><span class="vs-badge">${esc((a.provenance?.region || "").toUpperCase() || "LOCAL")}</span></div><audio controls preload="none" src="${esc(a.url)}" style="width:100%;height:30px;margin-top:7px"></audio></div>`).join("") || `<div class="vs-small vs-muted">${L("No music or sound effects yet. Upload a licensed track or add a free local sound effect below.", "还没有音乐或音效。可上传已获授权的音乐，或在下方添加免费本地音效。")}</div>`;
    const sfxScene = plan.scenes?.find(s => s.audio_cue === "marker_scribble") || plan.scenes?.[0];
    return `<div class="vs-section-title">${L("Music & Sound", "音乐与音效")}<span class="vs-section-sub">${L("import licensed music, mix levels and place timed effects", "导入授权音乐、调整音量与时间点")}</span></div>
      <div class="vs-grid-2" style="align-items:start">
        <div class="vs-stack">
          <div class="vs-card">
            <div class="vs-section-title">${L("Music direction", "音乐方向")}</div>
            <div class="vs-small" style="line-height:1.6">${esc(musicCfg.direction || L("Warm, unobtrusive instrumental underscore", "温暖不抢戏的器乐铺底"))}</div>
            <div class="vs-row" style="margin-top:8px"><span class="vs-badge">${L("suggested music level", "建议音乐音量")} ${Math.round(Number(musicCfg.volume || 0.1) * 100)}%</span><span class="vs-badge">${L("upload = local only until export", "上传仅在本地，不调用 API")}</span></div>
            <div class="vs-divider"></div>
            <div class="vs-row"><button type="button" class="vs-btn primary sm" data-action="upload-music">${icon("upload")}${L("Upload licensed music", "上传已授权音乐")}</button><span class="vs-small vs-muted">${L("mp3, wav, m4a, flac… added as a low-volume Music track at 0:00.", "mp3、wav、m4a、flac 等，自动加到 Music 轨道 0:00 处并保持低音量。")}</span></div>
          </div>
          <div class="vs-card">
            <div class="vs-section-title">${L("Free local sound effects", "免费本地音效")}<span class="vs-section-sub">${L("synthesized on this computer · no API cost", "在本机合成 · 不产生 API 费用")}</span></div>
            <div class="vs-sfx-grid">
              <div class="vs-sfx-card"><div class="vs-sfx-icon">✎</div><div style="flex:1"><b>${L("Whiteboard marker writing", "白板笔书写声")}</b><span>${L("Dry marker strokes · 2.2s. Cue fits the 医 whiteboard scene.", "白板笔划写与停顿 · 2.2 秒，适合「医」的白板演画场景。")}</span><button type="button" class="vs-btn accent sm" style="margin-top:6px" data-action="add-sfx" data-kind="marker_scribble" data-scene="${esc(sfxScene?.id || "")}">＋ ${L("Add at playhead", "加到播放头")}</button></div></div>
              <div class="vs-sfx-card"><div class="vs-sfx-icon">♪</div><div style="flex:1"><b>${L("Soft chime", "柔和提示音")}</b><span>${L("Three-note reveal cue · 1.4s, sits under speech.", "三音揭示提示 · 1.4 秒，放在人声下方不抢戏。")}</span><button type="button" class="vs-btn sm" style="margin-top:6px" data-action="add-sfx" data-kind="soft_chime" data-scene="">＋ ${L("Add at playhead", "加到播放头")}</button></div></div>
            </div>
            <div class="vs-small vs-muted" style="margin-top:8px">${L("Tip: move the red playhead to a scene start (or cue point) before adding an effect. You can fine-tune its start, duration and volume in Edit.", "提示：先把红色播放头移到镜头起点或书写动作处，再添加音效。可在剪辑页微调开始时间、时长与音量。")}</div>
          </div>
        </div>
        <div class="vs-stack">
          <div class="vs-card">
            <div class="vs-section-title">${L("MiniMax Music · legacy accounts only", "MiniMax Music · 仅历史付费账号")}<span class="vs-badge warn">${L("optional", "可选")}</span></div>
            <div class="vs-small vs-muted" style="line-height:1.55">${L("MiniMax's current docs limit paid music generation to existing paying accounts. Uploading music always works. If your account is entitled, you can propose a generated track; otherwise use MiniMax Audio and import the file.", "MiniMax 当前文档说明付费音乐生成仅向历史付费用户开放。上传音乐始终可用；若账号有权限，可在这里发起生成；否则可在 MiniMax Audio 生成后导入。")}</div>
            <div class="vs-field" style="margin-top:9px"><label>${L("Music prompt", "音乐描述")}</label><textarea class="vs-textarea" id="vsMusicPrompt" placeholder="${L("e.g. warm acoustic piano, light marimba, curious and gentle, no vocals", "例如：温暖原声钢琴、轻木琴、好奇而温柔，无人声")}">${esc(musicCfg.direction || "")}</textarea></div>
            <label class="vs-row" style="margin-top:7px;font-size:11px"><input type="checkbox" id="vsMusicInstrumental" checked> ${L("Instrumental only", "只要纯音乐")}</label>
            <button type="button" class="vs-btn sm" style="margin-top:8px" data-action="propose-music">${icon("spark")}${L("Create music review card", "创建音乐生成卡片")}</button>
            <div class="vs-row" style="margin-top:7px"><a class="vs-small" style="color:var(--emerald);text-decoration:none" href="${esc(regionInfo(p.region)?.audio_console_url || "#")}" target="_blank" rel="noopener">${L("Open MiniMax Audio ↗", "打开 MiniMax Audio ↗")}</a><span class="vs-small vs-muted">${L("Generate there, download, then upload here as licensed music.", "在网页生成并下载后，作为已授权音乐上传。")}</span></div>
          </div>
          <div class="vs-section-title">${L("Music & SFX library", "音乐与音效库")}<span class="vs-section-sub">${musicAssets.length} ${L("files", "个文件")}</span></div>
          <div class="vs-stack">${audioRows}</div>
        </div>
      </div>`;
  }

  // ---------------------------------------------------------------------
  // Templates tab
  // ---------------------------------------------------------------------
  function renderTemplates() {
    const tpls = bootTemplates();
    const cards = tpls.map(tpl => {
      const versions = (tpl.versions || []).slice(0, 4);
      const verRows = versions.map(v => `<div class="vs-ver-row"><span class="vs-badge">v${v.version}</span><span class="vs-grow">${esc(v.note || "")}</span><span>${esc(fmtDate(v.created_at))}</span></div>`).join("");
      return `<article class="vs-tpl-card">
        <div class="vs-tpl-head"><div class="vs-template-icon">${esc(loc(tpl.icon))}</div><div style="flex:1;min-width:0"><b>${esc(loc(tpl.title))}</b><div class="vs-small vs-muted" style="margin-top:3px">${esc(subjectName(tpl.subject))} · ${esc(tpl.default_duration_sec)}s · ${esc(tpl.scene_count)} ${L("scenes", "镜")}</div></div><span class="vs-badge ${tpl.builtin ? "" : "green"}">${tpl.builtin ? L("Built-in", "内置") : L("My template", "我的模板")}</span></div>
        <div class="vs-tpl-desc">${esc(loc(tpl.description))}</div>
        <div class="vs-tpl-meta"><span class="vs-badge">v${esc(tpl.latest_version)}</span><span class="vs-badge">${L("updated", "更新于")} ${esc(fmtDate(tpl.updated_at))}</span>${(tpl.tags || []).slice(0, 3).map(t => `<span class="vs-badge">${esc(t)}</span>`).join("")}</div>
        <div class="vs-row">
          <button type="button" class="vs-btn primary sm" data-action="new-from-template" data-template="${esc(tpl.id)}">${L("Use template", "使用模板")}</button>
          <button type="button" class="vs-btn sm" data-action="template-open" data-id="${esc(tpl.id)}">${tpl.builtin ? L("View blueprint", "查看蓝图") : L("Edit / history", "编辑与历史")}</button>
          ${tpl.builtin ? "" : `<button type="button" class="vs-btn sm ghost" data-action="template-delete" data-id="${esc(tpl.id)}">${L("Delete", "删除")}</button>`}
        </div>
        <div class="vs-tpl-versions">${verRows || `<span class="vs-small vs-muted">v1</span>`}</div>
      </article>`;
    }).join("");
    return `<div class="vs-section-title">${L("Project templates", "项目模板")}<span class="vs-section-sub">${L("versioned blueprints by subject · built-ins stay read-only", "按学科管理版本化蓝图；内置模板只读")}</span><div class="vs-spacer"></div><button type="button" class="vs-btn sm accent" data-action="template-new">＋ ${L("New custom template", "新建自定义模板")}</button></div>
      <div class="vs-card notice"><div class="row" style="display:flex;gap:9px;align-items:flex-start"><div style="font-size:20px">🧬</div><div><b class="vs-small">${L("Enhance safely, revert instantly", "安全增强，随时回退")}</b><div class="vs-small vs-muted" style="margin-top:3px;line-height:1.55">${L("Built-in templates are read-only. “Edit / history” opens a custom copy or your own template. Each save appends a new version; “Restore” creates a new current version without deleting later history. Projects keep the template version they were created with.", "内置模板只读。「编辑/历史」会打开自定义副本；你自己的模板每次保存都会追加新版本，“恢复”会生成新的当前版本，不会删除后续历史。项目创建时固定使用的模板版本，不会因模板升级而悄悄改变。")}</div></div></div></div>
      <div style="height:12px"></div>
      <div class="vs-tpl-list">${cards || `<div class="vs-card vs-muted">${L("Loading templates…", "正在加载模板…")}</div>`}</div>`;
  }

  function renderVersions() {
    const p = S.project, versions = [...(p.versions || [])].reverse(), ledger = [...(p.accounting || [])].reverse();
    const rows = versions.map(v => `<div class="vs-version-item ${v.id === p.active_version_id ? "active" : ""}">
      <div class="vs-version-num">v${esc(v.number)}</div>
      <div class="vs-version-copy"><b>${esc(v.label || "")}${v.id === p.active_version_id ? ` <span class="vs-badge green">${L("active", "当前")}</span>` : ""}</b><span>${esc(fmtDate(v.created_at))} · ${esc(v.kind || "version")} · ${esc(v.summary || "")}</span></div>
      ${v.id === p.active_version_id ? "" : `<button type="button" class="vs-btn sm" data-action="restore-version" data-id="${esc(v.id)}">${L("Restore", "恢复")}</button>`}
    </div>`).join("") || `<div class="vs-small vs-muted">${L("No versions yet.", "还没有历史版本。")}</div>`;
    const costs = ledger.map(a => `<div class="vs-ver-row" style="align-items:flex-start;padding:7px 0;border-bottom:1px solid var(--border)"><span class="vs-badge">${esc((a.region || "").toUpperCase())}</span><span class="vs-grow" style="white-space:normal"><b style="color:var(--text-1)">${esc(a.title || a.kind || "")}</b><br>${esc(fmtDate(a.at))} · ${esc(a.kind || "")}${a.task_id ? " · " + esc(a.task_id) : ""}</span><b>${esc(money(a.cost || {}))}</b></div>`).join("") || `<div class="vs-small vs-muted">${L("No paid generations yet. Approved cards will be recorded here with the provider task id and usage.", "还没有付费生成。批准后的每张卡片都会连同任务 ID 与用量记录在这里。")}</div>`;
    return `<div class="vs-grid-2" style="align-items:start">
      <div><div class="vs-section-title">${L("Version history", "历史版本")}<span class="vs-section-sub">${versions.length} ${L("snapshots", "个快照")} · ${L("restoring never deletes later versions", "恢复不会删除后续版本")}</span></div>
        <div class="vs-card"><div class="vs-version-list">${rows}</div><div class="vs-divider"></div><div class="vs-row"><button type="button" class="vs-btn sm" data-action="undo-last">${icon("undo")}${L("Undo last change", "撤销上一步")}</button><span class="vs-small vs-muted">${L("Undo/restore reverts plan, timeline and project format. Media stays in the local asset library.", "撤销/恢复会回退方案、时间线与项目格式；素材仍保留在本地素材库。")}</span></div></div>
      </div>
      <div><div class="vs-section-title">${L("Generation ledger", "生成费用记录")}<span class="vs-section-sub">${L("estimates; actual billing is on MiniMax", "估算记录；以 MiniMax 账单为准")}</span></div>
        <div class="vs-card">${costs}<div class="vs-small vs-muted" style="margin-top:8px">${L("Restoring a version does not refund completed API calls. No job is ever retried automatically after an uncertain timeout.", "恢复历史版本不会退还已经完成的 API 调用。超时或不确定结果的任务不会自动重试，避免重复扣费。")}</div></div>
      </div>
    </div>`;
  }

  // ---------------------------------------------------------------------
  // Director panel
  // ---------------------------------------------------------------------
  function agentSessions(p = S.project) {
    const a = p?.agent || {};
    return (a.sessions || []).slice().sort((x, y) => (Number(!!y.pinned) - Number(!!x.pinned)) || String(y.updated_at || "").localeCompare(String(x.updated_at || "")));
  }
  function activeAgentSession(p = S.project) {
    const a = p?.agent || {}, list = a.sessions || [];
    return list.find(s => s.id === a.active_session_id) || list[0] || null;
  }
  function findAgentRun(session, runId) { return (session?.runs || []).find(r => r.id === runId) || null; }
  function findAgentRunByMessage(session, messageId) { return (session?.runs || []).find(r => r.user_message_id === messageId) || null; }
  function fmtMs(ms) { const n = Number(ms) || 0; return n < 1000 ? Math.round(n) + "ms" : (n / 1000).toFixed(n < 10000 ? 1 : 0) + "s"; }
  function agentTokens(usage) {
    const u = usage || {};
    return { prompt: Number(u.prompt_tokens) || 0, completion: Number(u.completion_tokens) || 0,
      total: Number(u.total_tokens) || 0, reasoning: Number(u.reasoning_tokens) || 0 };
  }
  function agentRunStatus(run) {
    const map = { running: L("Running", "运行中"), completed: L("Completed", "已完成"), failed: L("Failed", "失败") };
    return map[run?.status] || run?.status || L("Idle", "空闲");
  }
  function agentStepStatusLabel(st) {
    const map = { running: L("running", "进行中"), completed: L("done", "完成"), error: L("error", "出错"), failed: L("failed", "失败") };
    return map[st?.status] || st?.status || "done";
  }
  function agentStepsHtml(run) {
    const steps = run?.steps || [];
    if (!steps.length) return `<div class="vs-small vs-muted">${L("No steps recorded yet.", "还没有步骤记录。")}</div>`;
    return steps.map((st, i) => `<div class="vs-agent-step ${esc(st.status || "completed")}">
      <span class="vs-agent-step-dot"></span>
      <div class="vs-agent-step-copy"><b>${esc(st.title || st.name || L("Step", "步骤"))}</b>
        ${st.summary ? `<span>${esc(st.summary)}</span>` : ""}
        ${st.args ? `<code>${esc(st.args)}</code>` : ""}</div>
      <span class="vs-agent-step-time">${st.elapsed_ms != null ? esc(fmtMs(st.elapsed_ms)) : (st.status === "running" ? "…" : "")}</span>
    </div>`).join("");
  }
  function agentRunDetailsHtml(run) {
    if (!run) return "";
    const u = agentTokens(run.usage), tools = (run.steps || []).filter(s => s.type === "tool").length;
    const summary = `${fmtMs(run.duration_ms)} · ${fmtNum(u.total, 0)} tokens${tools ? ` · ${tools} ${L("tools", "次工具")}` : ""}`;
    return `<details class="vs-run-details"><summary>${icon("monitor")}${esc(summary)}<span>${esc(agentRunStatus(run))}</span></summary><div class="vs-run-steps">${agentStepsHtml(run)}</div></details>`;
  }
  function agentMonitorData(p = S.project) {
    const sessions = agentSessions(p), allRuns = [];
    sessions.forEach(s => (s.runs || []).forEach(r => allRuns.push({ ...r, _sessionTitle: s.title, _sessionId: s.id })));
    allRuns.sort((a, b) => String(b.started_at || "").localeCompare(String(a.started_at || "")));
    const running = allRuns.find(r => r.status === "running") || null;
    const active = activeAgentSession(p);
    const lastActive = allRuns.find(r => r._sessionId === active?.id) || null;
    const usage = { prompt: 0, completion: 0, total: 0, reasoning: 0 }; let toolCalls = 0;
    allRuns.forEach(r => { const u = agentTokens(r.usage); usage.prompt += u.prompt; usage.completion += u.completion; usage.total += u.total; usage.reasoning += u.reasoning; toolCalls += (r.steps || []).filter(s => s.type === "tool").length; });
    return { sessions, runs: allRuns, running, current: running || lastActive || allRuns[0] || null, usage, toolCalls, runCount: allRuns.length };
  }
  function renderAgentHistory() {
    const p = S.project, sessions = agentSessions(p), active = activeAgentSession(p);
    const q = String(S.agentSearch || "").trim().toLowerCase();
    const rows = sessions.map(s => {
      const msgs = s.messages || [];
      const last = [...msgs].reverse().find(m => m.role === "assistant" && m.meta?.kind !== "welcome") || [...msgs].reverse().find(m => m.role === "assistant");
      const userCount = msgs.filter(m => m.role === "user").length;
      const searchText = `${s.title || ""} ${msgs.map(m => m.content || "").join(" ")}`.toLowerCase();
      const hidden = q && !searchText.includes(q);
      const points = (s.restore_points || []).length;
      return `<div class="vs-agent-history-row ${s.id === active?.id ? "active" : ""}" data-session-title="${escAttr(searchText)}" ${hidden ? "hidden" : ""}>
        <button type="button" class="vs-agent-history-open" data-action="agent-select-session" data-session="${esc(s.id)}">
          <span class="vs-agent-history-top"><b>${esc(s.title || L("New chat", "新对话"))}</b>${s.id === active?.id ? `<span class="vs-badge green">${L("active", "当前")}</span>` : ""}</span>
          <span class="vs-agent-history-snippet">${esc(String(last?.content || L("No messages yet.", "还没有消息。")).replace(/\s+/g, " ").slice(0, 105))}</span>
          <span class="vs-agent-history-meta">${userCount} ${L("prompts", "条提问")} · ${msgs.length} ${L("messages", "条消息")}${points ? ` · ${points} ${L("restore points", "个恢复点")}` : ""} · ${esc(fmtDate(s.updated_at))}</span>
        </button>
        <div class="vs-agent-history-actions">
          <button type="button" class="vs-agent-mini-btn" data-action="agent-rename-session" data-session="${esc(s.id)}" title="${L("Rename chat", "重命名对话")}" aria-label="${L("Rename chat", "重命名对话")}">${icon("edit")}</button>
          <button type="button" class="vs-agent-mini-btn danger" data-action="agent-delete-session" data-session="${esc(s.id)}" title="${L("Delete chat", "删除对话")}" aria-label="${L("Delete chat", "删除对话")}">${icon("trash")}</button>
        </div>
      </div>`;
    }).join("");
    const restorePoints = [];
    sessions.forEach(s => (s.restore_points || []).forEach(rp => restorePoints.push({ ...rp, _sessionTitle: s.title, _sessionId: s.id })));
    restorePoints.sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")));
    const restoreRows = restorePoints.slice(0, 12).map(rp => `<div class="vs-restore-point">
      <div class="vs-grow"><b>${esc(rp.label || L("Restore point", "恢复点"))}</b><span>${esc(fmtDate(rp.created_at))} · ${esc(rp._sessionTitle || "")}</span>
        <small>${esc(String(rp.prompt_preview || "").slice(0, 80))}${rp.edited_prompt_preview ? ` → ${esc(String(rp.edited_prompt_preview).slice(0, 80))}` : ""}</small></div>
      <button type="button" class="vs-btn sm accent" data-action="agent-restore-point-open" data-session="${esc(rp._sessionId)}" data-point="${esc(rp.id)}">${L("Restore", "恢复")}</button>
    </div>`).join("");
    return `<div class="vs-agent-view-head"><div><b>${L("Chat history", "对话历史")}</b><span>${sessions.length} ${L("sessions in this project", "个项目内对话")}</span></div>
        <button type="button" class="vs-btn primary sm" data-action="agent-new-chat">${icon("plus")}${L("New chat", "新对话")}</button></div>
      <div class="vs-agent-search"><input class="vs-input" id="vsAgentSearch" value="${escAttr(S.agentSearch || "")}" placeholder="${L("Search chat titles and messages…", "搜索对话标题与消息…")}"></div>
      <div class="vs-agent-history-list">${rows || `<div class="vs-small vs-muted">${L("No chats yet.", "还没有对话。")}</div>`}</div>
      <div class="vs-agent-side-title">${L("Restore points", "恢复点")}<span>${restorePoints.length}</span></div>
      <div class="vs-small vs-muted" style="line-height:1.5">${L("Editing a previous prompt automatically saves the branch it replaces. Completed paid media stays in Media; charges are not refunded.", "编辑历史提示词时，会自动把被替换的分支保存为恢复点。已完成的付费媒体仍保留在素材库，费用不会退还。")}</div>
      <div class="vs-restore-list">${restoreRows || `<div class="vs-small vs-muted">${L("No restore points yet.", "还没有恢复点。")}</div>`}</div>`;
  }
  function renderAgentMonitor() {
    const p = S.project, d = agentMonitorData(p), g = productionProgress(p), next = nextProductionStep(p);
    const run = d.current;
    const runTitle = run ? (run.trigger === "plan" ? L("Production plan draft", "策划制作方案") : run.trigger === "rewind" ? L("Rewind & rerun prompt", "回退并重跑提示词") : L("Agent reply", "智能体回复")) : "";
    const stepHtml = run ? agentStepsHtml(run) : `<div class="vs-monitor-empty">${L("No agent runs in this project yet. Start a chat to see live reasoning and tool steps here.", "这个项目还没有智能体运行记录。开始对话后，这里会显示实时思考与工具步骤。")}</div>`;
    const nextAttrs = next.sub ? ` data-sub="${esc(next.sub)}"` : "";
    const checks = [
      [L("Plan", "方案"), g.planApproved ? L("Approved", "已批准") : (g.unresolved ? L(`${g.unresolved} open question(s)`, `${g.unresolved} 个待确认问题`) : L("Draft — approval needed", "草案 — 待批准")), g.planApproved],
      [L("Vector scenes", "矢量镜头"), `${g.manimReady} / ${g.manimCount} ${L("rendered locally", "已本地渲染")}`, g.manimCount > 0 && g.manimReady === g.manimCount],
      [L("Live-action scenes", "实拍感镜头"), `${g.liveFinal} / ${g.liveCount} ${L("final", "最终完成")}`, g.liveCount === 0 || g.liveFinal === g.liveCount],
      [L("Narration", "旁白配音"), `${g.voiced} / ${g.lineCount} ${L("lines voiced", "句已配音")}`, g.lineCount === 0 || g.voiced === g.lineCount],
      [L("Timeline coverage", "时间线覆盖"), `${g.coveredScenes} / ${g.visualTotal} ${L("scenes placed", "镜头已上时间线")}`, g.visualTotal > 0 && g.coveredScenes === g.visualTotal],
      [L("Pending approvals", "待批准卡片"), `${g.pending.length}${g.pendingPaid.length ? ` · ${g.pendingPaid.length} ${L("paid", "张付费")}` : ""}`, g.pending.length === 0],
      [L("Running jobs", "运行中任务"), `${g.running.length}`, g.running.length === 0],
      [L("Export", "成片导出"), g.exported ? L("Exported locally", "已本地导出") : (g.hasCut ? L("Ready to export", "可以导出") : L("No cut yet", "还没有时间线")), g.exported],
    ];
    const checkRows = checks.map(([label, value, ok]) => `<div class="vs-monitor-row"><span class="vs-monitor-dot ${ok ? "ok" : ""}"></span><span>${esc(label)}</span><b>${esc(value)}</b></div>`).join("");
    return `<div class="vs-agent-view-head"><div><b>${L("Activity & production", "运行与制作监控")}</b><span>${L("live agent steps, usage and delivery readiness", "实时步骤、用量与成片就绪度")}</span></div>
        <button type="button" class="vs-btn sm ghost" data-action="agent-view" data-view="chat">${L("Back to chat", "返回对话")}</button></div>
      <div class="vs-monitor-section">
        <div class="vs-monitor-title"><span>${L("Agent activity", "智能体活动")}</span><span class="vs-badge ${run?.status === "running" ? "green" : run?.status === "failed" ? "red" : ""}">${run?.status === "running" ? `<span class="vs-dot"></span>${esc(agentRunStatus(run))}` : esc(agentRunStatus(run))}</span></div>
        ${run ? `<div class="vs-monitor-run-head"><div><b>${esc(runTitle)}</b><span>${esc(run.model || "DeepSeek")} · ${esc(run._sessionTitle || "")} · ${run.started_at ? esc(fmtDate(run.started_at)) : ""}</span></div><span class="vs-monitor-elapsed">${run.duration_ms != null ? esc(fmtMs(run.duration_ms)) : (run.status === "running" ? L("in progress…", "进行中…") : "")}</span></div>
            <div class="vs-run-steps vs-monitor-steps">${stepHtml}</div>
            <div class="vs-monitor-usage"><span>${L("Tokens", "Token")} <b>${fmtNum(agentTokens(run.usage).total, 0)}</b></span><span>${L("Reasoning", "思考")} <b>${fmtNum(agentTokens(run.usage).reasoning, 0)}</b></span><span>${L("Steps", "步骤")} <b>${(run.steps || []).length}</b></span>${run.error ? `<span style="color:var(--red)">${esc(run.error)}</span>` : ""}</div>` : `<div class="vs-monitor-empty">${L("No agent runs yet. Ask the Video Agent to plan or revise something.", "还没有智能体运行记录。可让 Video Agent 策划或修改方案。")}</div>`}
      </div>
      <div class="vs-monitor-section">
        <div class="vs-monitor-title"><span>${L("Agent usage · this project", "本项目智能体用量")}</span><span class="vs-small vs-muted">${d.runCount} ${L("runs", "次运行")}</span></div>
        <div class="vs-monitor-metrics"><div><span>${L("Input tokens", "输入 Token")}</span><b>${fmtNum(d.usage.prompt, 0)}</b></div><div><span>${L("Output tokens", "输出 Token")}</span><b>${fmtNum(d.usage.completion, 0)}</b></div><div><span>${L("Reasoning", "思考 Token")}</span><b>${fmtNum(d.usage.reasoning, 0)}</b></div><div><span>${L("Tool calls", "工具调用")}</span><b>${d.toolCalls}</b></div></div>
      </div>
      <div class="vs-monitor-section">
        <div class="vs-monitor-title"><span>${L("Production monitor", "制作监控")}</span><span class="vs-badge ${g.visualTotal && g.visualReady === g.visualTotal && g.planApproved ? "green" : ""}">${g.visualReady} / ${g.visualTotal} ${L("visuals", "画面")}</span></div>
        <div class="vs-monitor-checks">${checkRows}</div>
        <div class="vs-monitor-next"><div><span class="vs-kicker">${L("NEXT STEP", "下一步")}</span><b>${esc(next.title)}</b></div><button type="button" class="vs-btn sm accent" data-action="${next.action}"${nextAttrs} ${next.disabled ? "disabled" : ""}>${esc(next.label)}</button></div>
      </div>
      <div class="vs-monitor-section">
        <div class="vs-small vs-muted">${L("Approval cards and job progress stay in the Video Agent conversation. Open chat to review or approve pending actions.", "批准卡与任务进度统一显示在视频智能体对话中。返回对话即可查看或批准待处理动作。")}</div>
        <button type="button" class="vs-btn sm ghost" data-action="agent-view" data-view="chat">${L("Back to conversation →", "返回对话 →")}</button>
      </div>`;
  }
  function closeAgentQuestions(wrap) {
    if (!wrap) return;
    wrap.classList.remove("questions-open");
    const panel = wrap.querySelector("#vsAgentQuestionPanel"); if (panel) panel.hidden = true;
    const bubble = wrap.querySelector(".vs-agent-question-bubble"); if (bubble) bubble.setAttribute("aria-expanded", "false");
  }
  function updateAgentQuestionActiveState(wrap) {
    if (!wrap) return;
    const scroller = wrap.querySelector("#vsDirectorScroll"); if (!scroller) return;
    const items = [...wrap.querySelectorAll(".vs-agent-question-item")]; if (!items.length) return;
    const top = scroller.getBoundingClientRect().top + 86;
    let active = items[0].dataset.msgIndex;
    for (const item of items) {
      const row = scroller.querySelector(`.vs-msg[data-agent-msg-index="${item.dataset.msgIndex}"]`);
      if (row && row.getBoundingClientRect().top <= top) active = item.dataset.msgIndex; else break;
    }
    items.forEach(item => {
      const on = item.dataset.msgIndex === active;
      item.classList.toggle("active", on);
      if (on) item.setAttribute("aria-current", "true"); else item.removeAttribute("aria-current");
    });
  }
  function toggleAgentQuestions(wrap) {
    if (!wrap) return;
    const panel = wrap.querySelector("#vsAgentQuestionPanel"), bubble = wrap.querySelector(".vs-agent-question-bubble");
    if (!panel || !bubble) return;
    const open = panel.hidden;
    panel.hidden = !open; wrap.classList.toggle("questions-open", open);
    bubble.setAttribute("aria-expanded", open ? "true" : "false");
    if (open) { updateAgentQuestionActiveState(wrap); setTimeout(() => updateAgentQuestionActiveState(wrap), 60); }
  }
  function isAgentConversationMessage(m) {
    return m.role === "user" || (m.role === "assistant" && !!m.meta?.run_id);
  }
  function agentProjectLogEntries(project) {
    const seen = new Set(), out = [];
    for (const sess of project?.agent?.sessions || []) {
      for (const m of sess.messages || []) {
        if (m.role === "user" || isAgentConversationMessage(m)) continue;
        if (!seen.has(m.id)) { seen.add(m.id); out.push({ m, session: sess }); }
      }
    }
    out.sort((a, b) => String(a.m.created_at || "").localeCompare(String(b.m.created_at || "")));
    return out;
  }
  function setPromptConsult(c) {
    const previousConsult = S.promptConsult;
    const hadCandidate = S.revisionCandidatePrompt || "";
    S.promptConsult = c || null;
    if (c) {
      try { localStorage.setItem("kfw-video-prompt-consult", c.id); } catch (e) {}
      S.promptConsultDraft = "";
      S.consultAnswers = {}; S.consultCustomIndex = -1; S.consultCustomText = ""; S._consultFocusCustom = false;
      S.revisionSelections = {}; S.revisionCustom = {}; S.revisionKeep = "";
      const nextCandidate = String((c.final_prompt || {}).prompt || "");
      if (c.final_prompt) {
        if (hadCandidate && nextCandidate !== hadCandidate && previousConsult && previousConsult.id === c.id) {
          const pending = (S.revisionBlocks || []).some(b => b.type !== "same" && !(S.revisionDecisions || {})[b.id]);
          if (!pending && !S.revisionDirty) S.revisionBaselinePrompt = String((S.promptDraft || {}).prompt != null ? S.promptDraft.prompt : hadCandidate);
        }
        S.promptDraft = JSON.parse(JSON.stringify(c.final_prompt));
        if (nextCandidate !== hadCandidate || !(S.revisionBlocks || []).length) {
          S.revisionCandidatePrompt = nextCandidate;
          S.revisionBlocks = promptDiffBlocks(S.revisionBaselinePrompt, nextCandidate);
          S.revisionDecisions = {};
          S.revisionDirty = false;
        }
      } else {
        S.promptDraft = null; S.revisionCandidatePrompt = ""; S.revisionBlocks = []; S.revisionDecisions = {}; S.revisionDirty = false;
      }
      S._consultScroll = true; S.agentView = "chat";
    } else {
      try { localStorage.removeItem("kfw-video-prompt-consult"); } catch (e) {}
      S.promptDraft = null; S.promptConsultDraft = "";
      S.revisionBaselinePrompt = ""; S.revisionCandidatePrompt = ""; S.revisionBlocks = []; S.revisionDecisions = {}; S.revisionDirty = false;
    }
  }
  function renderPromptConsultPanel() {
    const c = S.promptConsult;
    const ds = S.boot?.deepseek || {};
    const busy = !!S.consultBusy || c?.status === "approving";
    const dirAttrs = `${S._directorCollapsed ? "hidden" : ""}${S._directorWidth ? ` style="width:${S._directorWidth}px"` : ""}`;
    if (!c) {
      return `<aside class="vs-director vs-agent-panel vs-consult-panel" id="vsDirector" ${dirAttrs}>
        <div class="vs-director-head vs-agent-head"><div class="vs-avatar">VA</div><div class="vs-agent-head-copy"><b>${L("Video Agent · Prompt co-creation", "视频智能体 · Prompt 共创")}</b><span><i class="vs-agent-status-dot"></i>${L("Conversation first · review before implementation", "先对话 · 审阅后再实施")}</span></div><div class="vs-agent-head-actions"><button type="button" class="vs-agent-iconbtn vs-agent-collapse-btn" data-action="toggle-director" title="${escAttr(L("Collapse Video Agent", "收起视频智能体"))}" aria-label="${escAttr(L("Collapse Video Agent", "收起视频智能体"))}">${icon("chevron")}</button></div></div>
        <div class="vs-consult-empty"><div class="vs-agent-welcome-orb">${icon("spark")}</div><b>${L("Let's shape your video prompt together.", "一起把视频 Prompt 想清楚。")}</b><p>${L("Tell Video Agent your idea. It will ask focused questions, help improve the prompt, and show an editable final prompt. Nothing is created or changed until you approve it.", "告诉视频智能体你的想法。它会追问关键细节、和你一起完善 Prompt，并展示可编辑的最终 Prompt；只有你批准后才会创建或修改项目。")}</p><button type="button" class="vs-btn primary" data-action="start-new-consult" ${busy ? "disabled" : ""}>${icon("plus")}${L("Start a new video conversation", "开始讨论新视频")}</button></div>
      </aside>`;
    }
    const isNew = c.mode !== "replan";
    const projectTitle = isNew ? "" : (S.project?.name || S.project?.plan?.title || "");
    const msgs = c.messages || [];
    const messagesHtml = msgs.map(m => `<div class="vs-msg ${m.role === "user" ? "user" : "assistant"}"><div class="vs-bubble">${esc(m.content || "")}</div><div class="vs-msg-meta">${m.role === "user" ? L("You", "你") : "Video Agent"} · ${esc(fmtDate(m.created_at))}</div></div>`).join("");
    const f = c.final_prompt;
    const d = S.promptDraft || f || {};
    const scope = isNew ? "full" : (d.scope === "partial" ? "partial" : "full");
    const lastAssistantMsg = [...msgs].reverse().find(m => m.role !== "user");
    const pendingQuestions = (!busy && !f && lastAssistantMsg && Array.isArray(lastAssistantMsg.meta?.questions)) ? lastAssistantMsg.meta.questions : [];
    let questionsHtml = "";
    if (pendingQuestions.length) {
      const qBlocks = pendingQuestions.map((q, qi) => {
        const ans = S.consultAnswers[qi] || null;
        const opts = (q.options || []).map((o, oi) => `<button type="button" class="vs-consult-option ${ans && !ans.custom && ans.label === o.label ? "selected" : ""}" data-action="prompt-consult-answer-option" data-q="${qi}" data-label="${escAttr(o.label || "")}" data-description="${escAttr(o.description || "")}" aria-pressed="${ans && !ans.custom && ans.label === o.label ? "true" : "false"}"><span class="vs-consult-option-key">${String.fromCharCode(65 + oi)}</span><span class="vs-consult-option-copy"><b>${esc(o.label || "")}</b>${o.description ? `<small>${esc(o.description)}</small>` : ""}</span></button>`).join("");
        const isCustom = !!(ans && ans.custom);
        const customActive = S.consultCustomIndex === qi;
        const customVal = customActive ? (S.consultCustomText || "") : "";
        const customBlock = `<button type="button" class="vs-consult-option vs-consult-option-other ${isCustom ? "selected" : ""}" data-action="prompt-consult-answer-option" data-q="${qi}" data-label="__custom__" aria-pressed="${isCustom ? "true" : "false"}"><span class="vs-consult-option-key">${icon("edit")}</span><span class="vs-consult-option-copy"><b>${isCustom ? esc(ans.label || "") : L("Other · write my own answer", "其他 · 自己输入")}</b><small>${isCustom ? L("Your own answer · click to edit", "你自己输入的回答 · 点击修改") : L("Last option: type your own answer.", "最后一个选项：直接填写你自己的答案。")}</small></span></button>${customActive ? `<div class="vs-consult-custom-row"><input class="vs-input" id="vsConsultCustomInput" value="${escAttr(customVal)}" maxlength="600" placeholder="${escAttr(L("Type your own answer…", "输入你自己的答案…"))}"><button type="button" class="vs-btn primary sm" data-action="prompt-consult-custom-confirm" data-q="${qi}">${L("Use this answer", "使用这个回答")}</button></div>` : ""}`;
        return `<div class="vs-consult-question-card"><div class="vs-consult-q-title"><span class="vs-consult-q-num">${qi + 1}</span><b>${esc(q.question || "")}</b></div><div class="vs-consult-options">${opts}${customBlock}</div></div>`;
      }).join("");
      const answeredCount = pendingQuestions.filter((_, i) => S.consultAnswers[i] && String(S.consultAnswers[i].label || "").trim()).length;
      const allAnswered = pendingQuestions.length > 0 && answeredCount === pendingQuestions.length;
      questionsHtml = `<div class="vs-consult-questions" role="group" aria-label="${escAttr(L("Choose your answers", "选择你的答案"))}"><div class="vs-consult-questions-head"><span class="vs-badge">${L("Quick choices", "选择题")}</span><span>${L("Pick one option per question, or choose “Other” and type your own answer.", "每题选一个选项，或选“其他 · 自己输入”填写自己的答案。")}</span></div>${qBlocks}<div class="vs-consult-answer-actions"><span class="vs-consult-answer-progress">${esc(L(`Selected ${answeredCount}/${pendingQuestions.length} — choose all to submit.`, `已选择 ${answeredCount}/${pendingQuestions.length} — 全部选好后提交。`))}</span><button type="button" class="vs-btn primary sm" data-action="prompt-consult-answers-submit" ${allAnswered ? "" : "disabled"}>${icon("spark")}${L("Submit answers", "提交回答")}</button></div></div>`;
    }
    const promptOptimizations = (f && c.status === "ready" && lastAssistantMsg && Array.isArray(lastAssistantMsg.meta?.optimizations)) ? lastAssistantMsg.meta.optimizations.slice(0, 3) : [];
    let optimizationsHtml = "";
    if (promptOptimizations.length) {
      optimizationsHtml = `<div class="vs-consult-optimize-block"><div class="vs-consult-optimize-head"><b>${L("Want to keep improving the Prompt?", "还想继续优化 Prompt？")}</b><span>${L("Pick one optional direction — DeepSeek will revise the prompt and show it for your review again. Nothing is implemented yet.", "可以任选一个方向继续优化——DeepSeek 会修订 Prompt 并再次请你审阅；仍不会开始制作。")}</span></div><div class="vs-consult-optimize-grid">${promptOptimizations.map((o, i) => `<button type="button" class="vs-consult-optimize-option" data-action="prompt-consult-optimize" data-index="${i}" ${busy ? "disabled" : ""}><span class="vs-consult-optimize-num">${i + 1}</span><span class="vs-consult-optimize-copy"><b>${esc(o.label || "")}</b><small>${esc(o.description || "")}</small></span></button>`).join("")}</div></div>`;
    }
    let reviewHtml = "";
    if (f && c.status === "ready") {
      reviewHtml = `<div class="vs-card vs-consult-moved-note" style="margin:10px 14px;padding:10px;border:1px solid var(--border);border-radius:9px;background:var(--bg-2);font-size:11px;line-height:1.55"><b>${L("Final Prompt is ready on the left", "最终 Prompt 已就绪，请在左侧审阅")}</b><div class="vs-small vs-muted" style="margin-top:3px">${L("Edit, review red/green changes, accept or reject each block, choose a model and approve in the left workspace. This right panel is for conversation only.", "请到左侧直接编辑 Prompt、查看红绿对比、逐块接受或拒绝、选择模型并批准。右侧这里只保留对话与选择题。")}</div></div>`;
    }
    const typing = busy ? `<div class="vs-msg assistant"><div class="vs-bubble"><span class="vs-typing"><i></i><i></i><i></i></span> ${c.status === "approving" ? L("Implementing the approved prompt…", "正在实施已批准的 Prompt…") : L("Video Agent is thinking…", "视频智能体正在思考…")}</div></div>` : "";
    const disabled = busy ? "disabled" : "";
    const composer = `<div class="vs-composer">${ds.configured ? "" : `<div class="vs-small" style="color:var(--warn);line-height:1.45;margin-bottom:5px">${L("No DeepSeek API key configured yet. Add it in Settings to talk to Video Agent.", "还没有配置 DeepSeek API Key，请先在 Settings 中添加。")}</div>`}<div class="vs-composer-box"><textarea class="vs-chat-input" id="vsPromptConsultInput" placeholder="${escAttr(isNew ? L("Describe your video idea… e.g. a 60-second derivative explainer for high-school students, dark math animation, one worked example.", "说说你想做什么视频… 例如：给高中生看的 60 秒导数讲解，深色数学动画，带一个完整例题。") : L("Tell Video Agent what to change or preserve…", "告诉视频智能体你想改什么、保留什么…"))}" ${disabled}>${esc(S.promptConsultDraft || "")}</textarea><div class="vs-composer-foot"><span class="vs-hint">${L("Enter to send · Shift+Enter for a new line · nothing changes before you approve", "Enter 发送 · Shift+Enter 换行 · 批准前不会改动项目")}</span><button type="button" class="vs-btn primary sm" data-action="prompt-consult-send" ${disabled}>${icon("spark")}${L("Send", "发送")}</button></div></div></div>`;
    const modeBadge = isNew ? L("New project · not created yet", "新建项目 · 尚未创建") : (L("Re-plan", "重新策划") + (projectTitle ? " · " + projectTitle : ""));
    const statusLine = c.status === "ready" ? L("Final prompt is ready — review, edit and approve it on the left", "最终 Prompt 已就绪 · 请在左侧审阅、编辑和批准") : (busy ? L("Working on your prompt…", "正在处理你的 Prompt…") : L("Conversation and choices only · review & approve on the left", "右侧只负责对话与选择题 · 审阅和批准在左侧"));
    return `<aside class="vs-director vs-agent-panel vs-consult-panel" id="vsDirector" ${dirAttrs}>
      <div class="vs-director-head vs-agent-head"><div class="vs-avatar">VA</div><div class="vs-agent-head-copy"><b>${L("Video Agent · Prompt co-creation", "视频智能体 · Prompt 共创")}</b><span><i class="vs-agent-status-dot ${ds.configured ? "ok" : ""}"></i>${esc(modeBadge)}</span></div><div class="vs-agent-head-actions"><button type="button" class="vs-agent-iconbtn" data-action="prompt-consult-cancel" title="${escAttr(L("Cancel prompt consultation", "取消 Prompt 共创"))}" aria-label="${escAttr(L("Cancel prompt consultation", "取消 Prompt 共创"))}" ${busy ? "disabled" : ""}>${icon("close")}</button><button type="button" class="vs-agent-iconbtn vs-agent-collapse-btn" data-action="toggle-director" title="${escAttr(L("Collapse Video Agent", "收起视频智能体"))}" aria-label="${escAttr(L("Collapse Video Agent", "收起视频智能体"))}">${icon("chevron")}</button></div></div>
      <div class="vs-consult-banner"><span class="vs-consult-banner-kicker">${L("PROMPT REVIEW", "PROMPT 审阅")}</span><span>${esc(statusLine)}</span></div>
      <div class="vs-agent-chat-body"><div class="vs-director-scroll vs-consult-scroll" id="vsPromptConsultScroll">${messagesHtml}${questionsHtml}${reviewHtml}${typing}</div></div>
      ${composer}
    </aside>`;
  }
  async function startPromptConsult(mode) {
    if (S.consultBusy) return;
    S.consultPlanModel = "flash";
    if (mode === "replan" && !S.project) { toast(L("Open a project before re-planning it.", "请先打开要重新策划的项目。")); return; }
    S.consultBusy = true;
    S.revisionBaselinePrompt = mode === "replan" ? String(S.project?.brief?.prompt || "") : "";
    S.revisionCandidatePrompt = ""; S.revisionBlocks = []; S.revisionDecisions = {}; S.revisionDirty = false;
    try {
      const returnId = S.project?.id || null;
      const data = await api("/api/video/prompt-consult", { body: { action: "start", mode, project_id: mode === "replan" ? returnId : undefined, lang: S.lang || "zh" } });
      if (mode === "new") { S._consultReturnProjectId = returnId; S.project = null; S.modal = null; S.tab = "produce"; }
      setPromptConsult(data.consult);
      S.agentView = "chat"; S._directorCollapsed = false; S._scrollChat = true; S._consultScroll = true;
    } catch (err) { toast(err.message || L("Could not start prompt consultation.", "无法启动 Prompt 共创。"), "error"); }
    finally { S.consultBusy = false; render(); startPolling(); }
  }
  async function sendPromptConsult(messageOverride) {
    const c = S.promptConsult; if (!c || S.consultBusy) return;
    const input = document.getElementById("vsPromptConsultInput");
    const text = String(messageOverride !== undefined ? messageOverride : (input ? input.value : S.promptConsultDraft || "")).trim();
    if (!text) { toast(L("Tell Video Agent your idea or what to change first.", "请先告诉视频智能体你的想法或修改要求。")); if (input) input.focus(); return; }
    S.consultBusy = true; if (messageOverride === undefined) S.promptConsultDraft = ""; S._consultScroll = true; render();
    try {
      const data = await api("/api/video/prompt-consult", { body: { action: "message", consult_id: c.id, message: text, draft: S.promptDraft || undefined } });
      if (!S.promptConsult || S.promptConsult.id !== c.id) return;
      setPromptConsult(data.consult); S._consultScroll = true;
    } catch (err) {
      S.promptConsultDraft = text; toast(err.message, "error");
      try { await reloadBootstrap(false); } catch (e2) {}
    } finally { S.consultBusy = false; S._consultScroll = true; render(); }
  }
  async function approvePromptConsult() {
    const c = S.promptConsult, d = S.promptDraft; if (!c || !d || S.consultBusy) return;
    const titleEl = document.getElementById("pcTitle"), promptEl = document.getElementById("pcPrompt");
    const scopeEl = document.getElementById("pcScope"), detailEl = document.getElementById("pcScopeDetail");
    const title = String(titleEl ? titleEl.value : d.title || "").trim(), prompt = String(promptEl ? promptEl.value : d.prompt || "").trim();
    const scope = c.mode === "new" ? "full" : ((scopeEl ? scopeEl.value : d.scope) === "partial" ? "partial" : "full");
    const scopeDetail = String(detailEl ? detailEl.value : d.scope_detail || "");
    const planModel = (document.getElementById("pcPlanModel")?.value || S.consultPlanModel) === "pro" ? "pro" : "flash";
    S.consultPlanModel = planModel;
    if (!title || !prompt) { toast(L("The project title and final prompt cannot be empty.", "项目标题与最终 Prompt 不能为空。")); return; }
    if (S.revisionDirty) { toast(L("You have unsaved Prompt edits. Click “Save edits & create new diff”, then review and accept or reject the changes before approving.", "你有尚未保存的 Prompt 修改，请先点击「保存修改并生成红绿对比」，逐块接受或拒绝后再批准。")); return; }
    const unReviewed = revisionPendingCount();
    if (unReviewed > 0) { toast(L(`${unReviewed} change block(s) still need Accept or Reject before approval.`, `还有 ${unReviewed} 个修改块需要你接受或拒绝，处理完才能批准。`)); return; }
    S.consultBusy = true; render();
    try {
      const data = await api("/api/video/prompt-consult", { body: { action: "approve", consult_id: c.id, final_prompt: { title, prompt, scope, scope_detail: scopeDetail }, model: planModel } });
      setPromptConsult(null); S._consultReturnProjectId = null; S.consultBusy = false; S._directorCollapsed = false; S.modal = null;
      try { await reloadBootstrap(false); } catch (e2) {}
      await selectProject(data.project_id);
      toast(L(`Final prompt approved — planning with DeepSeek ${planModel === "pro" ? "V4 Pro" : "Flash"} has started.`, `已批准最终 Prompt，正在使用 DeepSeek ${planModel === "pro" ? "V4 Pro" : "Flash"} 开始策划与实施。`));
    } catch (err) {
      S.consultBusy = false; toast(err.message || L("Could not implement the approved prompt.", "无法实施已批准的 Prompt。"), "error"); render();
    }
  }
  async function cancelPromptConsult() {
    const c = S.promptConsult; if (!c || S.consultBusy || c.status === "approving") return;
    try { await api("/api/video/prompt-consult", { body: { action: "cancel", consult_id: c.id } }); } catch (e) {}
    const wasNew = c.mode === "new"; const returnId = S._consultReturnProjectId;
    setPromptConsult(null); S._consultReturnProjectId = null; S.consultBusy = false;
    if (wasNew && returnId && (S.boot?.projects || []).some(x => x.id === returnId)) { await selectProject(returnId); return; }
    render(); startPolling();
  }

  function productionGateConfirmed() { return !!S.project?.production_review?.confirmed; }
  function productionGateBlocked() {
    if (productionGateConfirmed()) return false;
    toast(L("Confirm the final Prompt and characters at the top of the Video Agent panel before this production action.", "请先在右侧视频智能体面板顶部确认最终 Prompt 与角色，再执行这个制作操作。"));
    return true;
  }
  function renderProductionGate() {
    const p = S.project; if (!p || p.plan_status !== "approved") return "";
    const pr = p.production_review || {};
    const confirmed = !!pr.confirmed;
    const cast = Array.isArray(pr.cast) ? pr.cast : (p.plan?.cast || []).map(c => ({ name: c.name, role: c.role, description: c.description }));
    const promptVal = S.productionPromptDraft != null ? S.productionPromptDraft : String(pr.final_prompt != null ? pr.final_prompt : (p.brief?.prompt || ""));
    const lk = S.lookbook || {};
    const pendingStills = Number(lk.awaiting_review || 0) + Number(lk.missing || 0) + Number(lk.needs_remake || 0);
    const castHtml = cast.map(c => `<div class="vs-production-cast-item"><b>${esc(c.name || "")}</b>${c.role ? `<span>${esc(c.role)}</span>` : ""}${c.description ? `<small>${esc(c.description)}</small>` : ""}</div>`).join("");
    return `<section class="vs-production-gate ${confirmed ? "confirmed" : "pending"}" id="vsProductionGate">
      <div class="vs-production-gate-head"><span class="vs-badge ${confirmed ? "green" : "warn"}">${confirmed ? `✓ ${L("Setting confirmed", "设定已确认")}` : L("Needs your confirmation", "需要你确认")}</span><div><b>${L("Before production · Final Prompt & characters", "开拍前确认 · 最终 Prompt 与角色")}</b><small>${confirmed ? L("This is the confirmed setting. You can still review or revise it at any time.", "这是你已确认的设定；仍可随时查看或统一修改。") : (pr.stale ? L("The final Prompt or cast changed — please review and confirm again.", "最终 Prompt 或角色已变化，请重新核对并确认。") : L("Review the final Prompt and cast here before confirming key pictures or creating video cards.", "确认关键画面或创建视频卡片前，先在这里核对最终 Prompt 和角色。"))}</small></div></div>
      <details class="vs-production-gate-details" ${!confirmed ? "open" : ""}><summary>${L("Show / edit final Prompt and cast", "查看 / 修改最终 Prompt 与角色")}</summary>
        <div class="vs-production-gate-body">
          <div class="vs-production-cast-head">${L("Characters", "人物角色")}</div><div class="vs-production-cast-list">${castHtml || `<div class="vs-small vs-muted">${L("No cast planned yet.", "尚未设定角色。")}</div>`}</div>
          <label class="vs-field"><span>${L("Final Prompt · editable", "最终 Prompt · 可直接修改")}</span><textarea class="vs-textarea vs-production-prompt" id="productionPromptText" spellcheck="false" placeholder="${escAttr(L("Describe the topic, audience, style, structure and character roles…", "写清主题、受众、风格、结构与人物角色…"))}">${esc(promptVal)}</textarea></label>
          <div class="vs-small vs-muted">${L("Editing this text does not change the project immediately. Click “Revise with this Prompt” so DeepSeek confirms your intent (including character changes) and returns a new final Prompt for your review.","这里的修改不会直接改动项目。点击“用这份 Prompt 统一修改”后，DeepSeek 会先确认你的修改意图（包括人物角色），再给出新的最终 Prompt 供你审阅。")}</div>
          <div class="vs-row vs-production-gate-actions">
            <button type="button" class="vs-btn sm primary" data-action="confirm-production-prompt" ${confirmed ? "disabled" : ""}>${confirmed ? `✓ ${L("Setting confirmed", "设定已确认")}` : `✓ ${L("Confirm setting & continue", "确认设定，继续制作")}`}</button>
            <button type="button" class="vs-btn sm accent" data-action="revise-production-prompt">${icon("spark")}${L("Revise with this Prompt", "用这份 Prompt 统一修改")}</button>
            <button type="button" class="vs-btn sm" data-action="start-replan-prompt">${L("Chat to change Prompt / characters", "对话修改 Prompt / 角色")}</button>
          </div>
        </div>
      </details>
      ${confirmed && pendingStills ? `<div class="vs-row" style="margin-top:6px"><button type="button" class="vs-btn sm" data-action="open-lookbook">${icon("film")}${L(`Review ${pendingStills} picture item(s) in Lookbook`, `到画面确认处理 ${pendingStills} 项`)}</button></div>` : ""}
    </section>`;
  }
  function renderPlanWorkflowNotice() {
    const p = S.project; if (!p) return "";
    if (p.plan_options && p.plan_options.status === "ready") return `<div class="vs-card flat vs-small" style="margin:8px 12px 0;line-height:1.5">${L("DeepSeek prepared 3 complete plans. Compare and choose one on the left; Agent will then confirm every scene with you in order.", "DeepSeek 已生成 3 个完整策划。请在左侧比较并选择一个；之后 Agent 会按顺序陪你确认每一个镜头。")}</div>`;
    const sr = p.scene_review || {}; const order = sr.order || [];
    if (p.plan_status !== "approved" && sr.status === "in_progress") {
      const sid = order[Number(sr.current_index || 0)]; const sc = (p.plan?.scenes || []).find(x => x.id === sid) || {};
      return `<div class="vs-card flat vs-small" style="margin:8px 12px 0;line-height:1.5">${L(`Scene-by-scene confirmation: ${Number(sr.current_index || 0) + 1}/${order.length} — “${sc.title || sid || ""}”. Confirm on the left, or tell me here how to improve this scene.`, `逐镜确认中：第 ${Number(sr.current_index || 0) + 1}/${order.length} 镜 —「${sc.title || sid || ""}」。可在左侧确认，也可以直接在这里告诉我这一镜想怎么优化。`)}</div>`;
    }
    return "";
  }
  function renderLookbookStepper(sc, gate) {
    const refApproved = sc.status === "approved";
    const hasClip = !!sc.has_video;
    const steps = [
      { t: L("Confirm final Prompt & characters", "确认最终 Prompt 与角色"), done: gate, cur: !gate },
      { t: L("Prepare & confirm reference assets", "准备并确认参考素材"), done: gate && refApproved, cur: gate && !refApproved },
      { t: L("Create H3 video card", "创建 H3 视频卡片"), done: gate && hasClip, cur: gate && refApproved && !hasClip },
      { t: L("Review video & export", "检查成片与导出"), done: false, cur: gate && hasClip },
    ];
    return `<div class="vs-lookbook-stepper">${steps.map((x, i) => `<div class="vs-lookbook-step ${x.done ? "done" : ""} ${x.cur ? "current" : ""}"><span>${x.done ? "✓" : i + 1}</span><b>${esc(x.t)}</b></div>`).join('<i class="vs-step-arrow">→</i>')}</div>`;
  }
  function renderLookbookReferenceHub(sc, gate) {
    const sid = sc.scene_id || "";
    const extras = sc.extra_refs || { images: [], videos: [], audios: [] };
    const opts = sc.extra_ref_options || { images: [], videos: [], audios: [] };
    const defs = [
      { key: "images", kind: "image", title: L("More reference images · reference_image", "更多参考图片 · reference_image"), role: L("Character turnarounds, different angles, wardrobe, props, setting, style…", "角色多角度/全身、服装、道具、场景、风格参考…"), limit: L("Up to 9 images total incl. primary; ≤30 MB each. H3 uses these to keep characters and objects consistent.", "含主图最多 9 张参考图；每张 ≤30MB。适合保持人物外观、服装、道具与画风一致。"), upload: L("Upload image", "上传图片"), purpose: L("Purpose e.g. 小岚 outfit reference / old doctor side profile", "用途，例如：小岚服装参考 / 老医师侧面参考") },
      { key: "videos", kind: "video", title: L("Reference short videos · reference_video", "参考短视频 · reference_video"), role: L("Motion, camera move, performance, lighting or rhythm…", "动作、镜头运动、表演、光线或节奏参考…"), limit: L("Max 3 videos, each 2–15s, total ≤15s, ≤50 MB each; MP4/MOV. The primary short-video choice counts toward these limits.", "最多 3 段；单段 2–15 秒，合计 ≤15 秒；每段 ≤50MB；MP4/MOV。已选的主短视频也计入数量与时长。"), upload: L("Upload video", "上传视频"), purpose: L("Purpose e.g. fast push-in camera move reference", "用途，例如：快速推镜的镜头运动参考") },
      { key: "audios", kind: "audio", title: L("Reference audio · reference_audio", "参考音频 · reference_audio"), role: L("Voice tone, pacing, sound texture or rhythm…", "音色、语气节奏、声音质感或剪辑节奏…"), limit: L("Max 3 clips, each 2–15s, total ≤15s, ≤15 MB each; WAV/MP3. Needs at least one reference image or video; never a new dialogue script.", "最多 3 段；单段 2–15 秒，合计 ≤15 秒；每段 ≤15MB；WAV/MP3。必须同时有参考图或参考视频；音频只参考声音/节奏，不会替代台词脚本。"), upload: L("Upload audio", "上传音频"), purpose: L("Purpose e.g. warm calm narration tone / lively rhythm", "用途，例如：温暖沉静的旁白音色 / 活泼节奏") },
    ];
    const groups = defs.map(def => {
      const selected = Array.isArray(extras[def.key]) ? extras[def.key] : [];
      const chosen = new Set(selected.map(x => x.asset_id));
      const available = (Array.isArray(opts[def.key]) ? opts[def.key] : []).filter(o => !chosen.has(o.asset_id) && !(def.key === "images" && o.asset_id === sc.approved_asset_id) && !(def.key === "videos" && o.asset_id === sc.video_approved_asset_id));
      const eligible = available.filter(o => o.eligible);
      const optionsHtml = eligible.length ? `<option value="">${L("Choose from Media…", "从素材库选择…")}</option>` + eligible.map(o => `<option value="${escAttr(o.asset_id)}">${esc(o.name || o.asset_id)}${o.duration ? " · " + fmtNum(o.duration, 1) + "s" : ""}</option>`).join("") : `<option value="">${available.length ? L("No eligible assets — see limits", "没有符合条件的素材 — 请查看规格") : L("No unused assets in Media — upload one", "素材库没有可用新素材 — 可上传")}</option>`;
      const chosenHtml = selected.length ? selected.map(x => `<div class="vs-ref-extra-item"><div><b>${esc(x.name || x.asset_id)}</b>${x.duration ? `<small>${fmtNum(x.duration, 1)}s</small>` : ""}<span>${esc(x.purpose || L("No purpose note — click remove and add again to describe its use.", "未填写用途 — 可移除后重新添加并写明用途。"))}</span></div><button type="button" class="vs-btn sm ghost" data-action="lookbook-remove-extra-ref" data-scene="${esc(sid)}" data-kind="${def.key}" data-asset="${esc(x.asset_id)}" ${!gate ? "disabled" : ""}>${L("Remove", "移除")}</button></div>`).join("") : `<div class="vs-small vs-muted">${L("No extra references yet. Select an asset + purpose, or upload one.", "还没有额外参考。请选择素材并写用途，或直接上传。")}</div>`;
      const ineligible = available.filter(o => !o.eligible);
      const ineligibleNote = ineligible.length ? `<details class="vs-ref-ineligible"><summary>${L(`${ineligible.length} asset(s) are not eligible — why?`, `${ineligible.length} 个素材不符合规格 — 查看原因`)}</summary>${ineligible.slice(0, 8).map(o => `<div class="vs-small vs-muted">${esc(o.name || o.asset_id)}: ${esc(o.reason || L("not eligible", "不符合条件"))}</div>`).join("")}</details>` : "";
      return `<div class="vs-ref-extra-group"><div class="vs-ref-extra-head"><b>${esc(def.title)}</b><small>${esc(def.limit)}</small></div>${chosenHtml}<div class="vs-ref-extra-add"><select class="vs-select" id="lbExtraRef-${def.key}-${sid}" ${(!gate || !eligible.length) ? "disabled" : ""}>${optionsHtml}</select><input class="vs-input" id="lbExtraPurpose-${def.key}-${sid}" placeholder="${escAttr(def.purpose)}" ${!gate ? "disabled" : ""}></div><div class="vs-row"><button type="button" class="vs-btn sm accent" data-action="lookbook-add-extra-ref" data-scene="${esc(sid)}" data-kind="${def.key}" ${(!gate || !eligible.length) ? "disabled" : ""}>＋ ${L("Add as reference", "添加为参考")}</button><button type="button" class="vs-btn sm" data-action="upload-media" data-kind="${def.kind}" ${!gate ? "disabled" : ""}>${icon("upload")}${esc(def.upload)}</button></div>${ineligibleNote}</div>`;
    }).join("");
    const hasAny = ["images", "videos", "audios"].some(k => (extras[k] || []).length);
    return `<details class="vs-ref-extra-hub" ${hasAny ? "open" : ""}><summary>${icon("layers")}${L("More references · Reference Hub (multiple images / short videos / audio)", "更多参考素材 · Reference Hub（多图 / 短视频 / 音频）")}<span class="vs-badge">${(extras.images || []).length + (extras.videos || []).length + (extras.audios || []).length}</span></summary><div class="vs-ref-extra-hub-body"><div class="vs-small vs-muted">${L("Give each extra reference a clear purpose. Use them to keep characters, objects and visual style consistent; use short videos for motion/camera/performance and audio for tone/rhythm. MiniMax cannot mix first_frame with reference media — adding extra references switches this shot to reference generation.", "每份额外参考都写清用途：图片用于人物/道具/风格一致，短视频用于动作/镜头/表演，音频用于音色/节奏。MiniMax 不允许 first_frame 与参考素材混用——添加额外参考后本镜会使用 reference 生成模式。")}</div>${groups}</div></details>`;
  }
  function renderLookbookReferenceCoach(sc, gate) {
    if (!gate) return "";
    const castIds = Array.isArray(sc.cast_ids) ? sc.cast_ids : [];
    const castCount = castIds.length;
    const extras = sc.extra_refs || { images: [], videos: [], audios: [] };
    const totalExtra = (extras.images || []).length + (extras.videos || []).length + (extras.audios || []).length;
    const tips = [];
    if (castCount >= 1) tips.push(L(`This scene has ${castCount} on-camera character(s). One key picture may not be enough: consider an extra reference image for each character's different angle, full body, wardrobe or expression.`, `本镜有 ${castCount} 位出镜角色。1 张关键画面可能不够：建议为每位角色补充不同角度、全身、服装或表情参考图，提升后续 H3 的人物一致性。`));
    if (castCount >= 2) tips.push(L("For multiple characters, make each character's identity distinct in the reference images and describe who is who in each purpose note.", "多角色时，请用不同的参考图和用途备注明确区分每位角色，避免模型混脸或漏人。"));
    if (arcHasAction(sc)) tips.push(L("To guide a specific action, camera move or performance, add a 2–15s short video as reference_video (max 3, total ≤15s).", "若要控制特定动作、镜头运动或表演，可补充 2–15 秒参考短视频 reference_video（最多 3 段，合计 ≤15 秒）。"));
    if (!(extras.audios || []).length) tips.push(L("Optional: a 2–15s voice/rhythm clip as reference_audio can help tone or pacing — it never replaces the narration script.", "可选：添加 2–15 秒参考音频 reference_audio 帮助控制音色或节奏——它不会替代旁白台词。"));
    const summary = L(`Reference advice from Agent${totalExtra ? ` · ${totalExtra} extra reference(s) chosen` : ""}`, `Agent 的参考素材建议${totalExtra ? ` · 已选 ${totalExtra} 份额外参考` : ""}`);
    return `<details class="vs-ref-coach" ${totalExtra < 2 ? "open" : ""}><summary>${icon("spark")}${esc(summary)}</summary><div class="vs-ref-coach-body"><div class="vs-small vs-muted">${L("Steps connect: final Prompt & cast → reference package → confirm → H3 card. More useful references now mean better consistency in later shots.", "步骤是连贯的：最终 Prompt 与角色 → 参考素材包 → 确认 → H3 视频卡。现在多准备有用的参考，后面的镜头一致性会更好。")}</div><ul>${tips.map(t => `<li>${esc(t)}</li>`).join("")}</ul><button type="button" class="vs-btn sm accent" data-action="lookbook-ask-reference-coach" data-scene="${esc(sc.scene_id || "")}" ${S.chatBusy ? "disabled" : ""}>${icon("spark")}${L("Ask Agent to plan my reference package →", "让 Agent 帮我规划参考素材 →")}</button></div></details>`;
  }
  function arcHasAction(sc) {
    const beats = sc.h3_shot && Array.isArray(sc.h3_shot.action_beats) ? sc.h3_shot.action_beats : [];
    return beats.length >= 2 || !!sc.has_video || Number(sc.duration_sec || 0) >= 8;
  }
  function renderAgentLookbook() {
    const p = S.project; if (!p) return "";
    const lb = S.lookbook || { scenes: [] };
    const scenes = lb.scenes || [];
    const gate = productionGateConfirmed();
    const pendingBatch = (p.proposals || []).some(x => x.status === "pending" && x.kind === "batch_keyframes");
    if (!scenes.some(x => x.scene_id === S.lookbookSelectedId)) {
      const first = scenes.find(x => x.status === "awaiting_review" || x.needs_remake || x.status === "missing") || scenes[0];
      S.lookbookSelectedId = first ? first.scene_id : null;
    }
    const sc = scenes.find(x => x.scene_id === S.lookbookSelectedId) || scenes[0];
    const sceneTabs = scenes.map(x => {
      const st = x.status === "approved" ? L("confirmed", "已确认") : (x.status === "awaiting_review" ? L("to confirm", "待确认") : L("no picture", "未生成"));
      return `<button type="button" class="vs-agent-lookbook-tab ${sc && x.scene_id === sc.scene_id ? "active" : ""}" data-action="agent-lookbook-select" data-scene="${esc(x.scene_id || "")}"><span class="vs-agent-lookbook-tab-num">${String(x.index || "").padStart(2, "0")}</span><span class="vs-agent-lookbook-tab-copy"><b>${esc(x.title || "")}</b><small>${st}${x.needs_remake ? " · " + L("video needs remake", "视频需重做") : ""}</small></span></button>`;
    }).join("");
    let detail = "";
    if (sc) {
      const sid = sc.scene_id;
      const refKind = sc.reference_kind === "video" ? "video" : "picture";
      const refSwitch = `<div class="vs-ref-kind-switch" role="group" aria-label="${escAttr(L("H3 reference source", "H3 参考来源"))}"><button type="button" class="vs-ref-kind-btn ${refKind === "picture" ? "active" : ""}" data-action="lookbook-set-ref-kind" data-scene="${esc(sid)}" data-kind="picture" ${!gate ? "disabled" : ""}>${icon("image")}${L("Key picture", "关键主图")}</button><button type="button" class="vs-ref-kind-btn ${refKind === "video" ? "active" : ""}" data-action="lookbook-set-ref-kind" data-scene="${esc(sid)}" data-kind="video" ${!gate ? "disabled" : ""}>${icon("film")}${L("Key short video", "关键短视频")}</button><span class="vs-small vs-muted">${L("Choose either source for H3; the other one stays saved for switching back.", "二选一作为 H3 参考；另一种来源会保留，可随时切回。")}</span></div>`;
      const videoAssets = Array.isArray(sc.video_assets) ? sc.video_assets : [];
      const chosenVideoId = sc.video_asset_id || sc.video_approved_asset_id || (videoAssets.find(v => v.eligible) || {}).asset_id || "";
      const videoOptions = `<option value="">${L("Select a short video from Media…", "从素材库选择一个短视频…")}</option>` + videoAssets.map(v => `<option value="${escAttr(v.asset_id)}" ${v.asset_id === chosenVideoId ? "selected" : ""} ${v.eligible ? "" : "disabled"}>${esc(v.name)} · ${fmtNum(v.duration, 1)}s · ${v.eligible ? L("eligible", "可用") : esc(v.reason || L("not eligible", "不符合条件"))}</option>`).join("");
      const videoPanel = `<div class="vs-agent-video-ref"><div class="vs-agent-ref-status">${sc.video_approved_asset_id ? `<span class="vs-badge green">✓ ${L("Confirmed reference_video", "已确认为参考短视频")}</span>` : `<span class="vs-badge warn">${L("No confirmed short-video reference yet", "尚未确认参考短视频")}</span>`}</div>${sc.video_url ? `<video class="vs-agent-lookbook-video" src="${esc(sc.video_url)}" controls preload="metadata"></video>` : ""}<label class="vs-field"><span>${L("Key short video for H3 · reference_video", "用于 H3 的关键短视频 · reference_video")}</span><select class="vs-select" id="lbVideoRef-${esc(sid)}" ${!gate ? "disabled" : ""}>${videoOptions}</select></label><div class="vs-small vs-muted">${L("Requirements: MP4/MOV, 2–15 seconds, ≤50 MB. It guides character identity, motion and style — it is not a locked opening frame. Selecting + confirming is required; no generation starts automatically.", "要求：MP4/MOV，2–15 秒，≤50 MB。它用于参考人物身份、动作与风格，不锁定首帧；必须选择并明确确认，不会自动开始生成。")}</div><div class="vs-row"><button type="button" class="vs-btn sm accent" data-action="lookbook-set-video-ref" data-scene="${esc(sid)}" ${!gate ? "disabled" : ""}>${icon("check")}${L("Confirm this short video as H3 reference", "确认此短视频为 H3 参考")}</button><button type="button" class="vs-btn sm" data-action="upload-media" data-kind="video" ${!gate ? "disabled" : ""}>${icon("upload")}${L("Upload a key short video", "上传关键短视频")}</button></div>${videoAssets.length ? "" : `<div class="vs-hint">${L("No video in Media yet. Upload a 2–15s clip here, then select and confirm it.", "素材库里还没有视频。请在这里上传一个 2–15 秒短视频，再从下拉框中选择并确认。")}</div>`}</div>`;
      const videoAction = (sc.generation_model || sc.has_video) ? "scene-rerun" : "scene-video";
      const approveBtn = sc.status === "approved" ? `<button type="button" class="vs-btn sm green" disabled>✓ ${L("Confirmed for H3", "已确认为 H3 依据")}</button>` : `<button type="button" class="vs-btn sm primary" data-action="lookbook-approve" data-scene="${esc(sid)}" ${(!gate || !sc.current_asset_id) ? "disabled" : ""}>✓ ${L("Confirm this picture", "确认这张画面")}</button>`;
      const makeVideo = sc.status === "approved" ? `<button type="button" class="vs-btn sm ${sc.needs_remake ? "accent" : "primary"}" data-action="${videoAction}" data-scene="${esc(sid)}" ${!gate ? "disabled" : ""}>${sc.needs_remake ? L("Create remake H3 card", "创建重做 H3 卡片") : L("Create H3 video card", "创建 H3 视频卡片")}</button>` : `<button type="button" class="vs-btn sm" disabled>${refKind === "video" ? L("Confirm a short-video reference to unlock H3 video", "确认参考短视频后解锁 H3 视频卡片") : L("Confirm a picture to unlock H3 video", "确认画面后解锁 H3 视频卡片")}</button>`;
      const img = sc.current_url ? `<img class="vs-agent-lookbook-image" src="${esc(sc.current_url)}" alt="${esc(L("Current hero picture candidate", "当前主画面候选"))}">` : `<div class="vs-lookbook-empty"><b>${L("No hero still yet", "还没有主画面")}</b><small>${L("Edit the static prompt below, then create a still card on the right.", "在下方编辑静态提示词，然后从右侧创建生图卡片。")}</small></div>`;
      const candidates = (sc.candidates || []).length > 1 ? `<div class="vs-lookbook-candidates"><span>${L("Candidates", "候选")}</span>${sc.candidates.map((cand, i) => `<button type="button" class="vs-lookbook-thumb ${cand.selected ? "selected" : ""}" data-action="lookbook-select" data-scene="${esc(sid)}" data-asset="${esc(cand.asset_id)}" title="${esc(L("Use candidate", "选用此候选"))} ${i + 1}"><img src="${esc(cand.url)}" alt=""><em>${i + 1}${cand.approved ? " ✓" : ""}</em></button>`).join("")}</div>` : "";
      const picturePanel = `<div class="vs-lookbook-visual">${img}${candidates}</div><div class="vs-agent-lookbook-actions"><div class="vs-lookbook-confirm-row">${approveBtn}</div></div><div class="vs-field"><label>${L("How H3 uses the confirmed picture", "H3 如何使用已确认画面")}</label><select class="vs-select" data-lookbook-anchor="1" data-scene="${esc(sid)}" ${!gate ? "disabled" : ""}><option value="first_frame" ${sc.h3_anchor_mode !== "reference" ? "selected" : ""}>${L("First frame at t=0 · most faithful (default)", "首帧锚定 · 最忠实（默认）")}</option><option value="reference" ${sc.h3_anchor_mode === "reference" ? "selected" : ""}>${L("Reference image · camera may start from another angle", "参考图模式 · 可按分镜从其他角度开场")}</option></select></div><div class="vs-field"><label>${L("Static hero still prompt · one clean frame", "静态主画面提示词 · 单帧干净构图")}</label><textarea class="vs-textarea vs-lookbook-prompt" id="lbPrompt-${esc(sid)}" spellcheck="false">${esc(sc.image_prompt || "")}</textarea><div class="vs-hint">${L("Used for fresh stills. Describe one opening frame: cast identity, wardrobe, setting, pose, composition, lighting and palette. Cast consistency is appended automatically.", "用于生成新的静态主图。描述一个开场单帧：角色身份、服装、场景道具、姿态、构图、光线与配色。角色一致性约束会自动附加。")}</div></div><div class="vs-row"><button type="button" class="vs-btn sm accent" data-action="lookbook-generate" data-scene="${esc(sid)}" ${!gate ? "disabled" : ""}>${icon("spark")}${sc.current_asset_id ? L("Generate new still from prompt (paid card)", "按提示词生成新主图（付费卡片）") : L("Create still card from prompt (paid)", "按提示词创建生图卡片（付费）")}</button></div><div class="vs-field"><label>${L("Refine the current picture · image edit", "微调当前画面 · 图像编辑")}</label><input class="vs-input" id="lbRefine-${esc(sid)}" value="${esc(sc.refine_prompt || "")}" placeholder="${esc(L("e.g. Make the window rainy and candle warmer; keep faces, pose and composition.", "例如：把窗外改成雨天、烛光更暖；保持人物、姿态与构图不变。"))}" ${(gate && sc.current_asset_id) ? "" : "disabled"}><div class="vs-row" style="margin-top:5px"><button type="button" class="vs-btn sm" data-action="lookbook-refine" data-scene="${esc(sid)}" ${(gate && sc.current_asset_id) ? "" : "disabled"}>${L("Refine current picture (paid card)", "基于当前图微调（付费卡片）")}</button></div></div>`;
      detail = `<section class="vs-lookbook-card vs-agent-lookbook-card"><div class="vs-lookbook-card-head"><span class="vs-scene-num">${String(sc.index || "").padStart(2, "0")}</span><div class="vs-grow"><b>${esc(sc.title || "")}</b><small>${fmtNum(sc.duration_sec, 1)}s · ${L("H3 scene", "H3 镜头")}</small></div><span class="vs-badge ${sc.status === "approved" ? "green" : (sc.status === "awaiting_review" ? "warn" : "")}">${sc.status === "approved" ? L("Reference confirmed", "参考来源已确认") : (sc.status === "awaiting_review" ? L("Awaiting picture confirmation", "画面待确认") : L("Reference not confirmed", "参考来源未确认"))}</span></div>
        ${refSwitch}
        ${refKind === "picture" ? picturePanel : videoPanel}
        ${renderLookbookReferenceHub(sc, gate)}
        ${renderLookbookReferenceCoach(sc, gate)}
        <div class="vs-agent-lookbook-h3gate"><div class="vs-lookbook-video-row">${makeVideo}</div>${sc.needs_remake ? `<div class="vs-small vs-warn-text">${L("Reference changed after the existing clip was generated — it is marked for remake; nothing is charged automatically.", "已有视频生成后参考来源发生变化，已标记需重做；不会自动扣费。")}</div>` : ""}</div>
        <details class="vs-lookbook-preview"><summary>${L("H3 prompt & whole-video cast consistency", "H3 提示词与全片角色一致性")}</summary><pre>${esc(sc.h3_prompt_preview || "")}</pre>${sc.h3_cast_consistency ? `<div class="vs-small vs-muted" style="margin-bottom:5px">${L("Every H3 shot carries this cast consistency block. Use a scene-level consistency exception only when a deliberate change is specified.", "每个 H3 镜头都会附带全片角色一致性约束；仅当明确需要年龄、服装等例外时，才在镜头中设置 cast_consistency_exception。")}</div>` : ""}</details>
      </section>`;
    }
    const progress = `<div class="vs-agent-lookbook-progress"><span>✓ ${L("Confirmed", "已确认")} ${lb.approved || 0}</span><span>● ${L("To confirm", "待确认")} ${lb.awaiting_review || 0}</span><span>○ ${L("Missing", "未生成")} ${lb.missing || 0}</span>${lb.needs_remake ? `<span>↻ ${L("Remake needed", "需重做")} ${lb.needs_remake}</span>` : ""}</div>`;
    return `<div class="vs-agent-lookbook">
      <div class="vs-agent-workbench-head"><span class="vs-kicker">STILL LOOKBOOK</span><b>${L("Review and confirm key pictures — all actions are here", "审阅并确认关键画面 · 所有操作都在右侧")}</b><small>${L("The left area only previews your project. Confirm, generate, refine and create H3 video cards from this right-hand Agent panel.", "左侧只展示项目预览；确认图片、生成新图、微调和创建 H3 视频卡片都在右侧智能体面板完成。")}</small></div>
      ${renderLookbookStepper(sc, gate)}
      ${renderProductionGate()}
      ${!gate ? `<div class="vs-card warn vs-agent-gate-note">${L("Confirm the final Prompt & characters above first. Picture confirmation, generation, refine and video card buttons are locked until then.", "请先在上方确认最终 Prompt 与角色；确认前，画面确认、生成、微调和视频卡片按钮已锁定。")}</div>` : ""}
      ${progress}
      ${scenes.length ? `<div class="vs-agent-lookbook-tabs">${sceneTabs}</div>${detail}` : `<div class="vs-card vs-muted">${L("This plan has no H3 live-action scenes. Manim and HTML scenes use free local renderers.", "此方案没有 H3 实拍感镜头；Manim 与 HTML 镜头使用免费本地渲染。")}</div>`}
      ${(lb.missing || 0) > 0 ? `<div class="vs-row"><button type="button" class="vs-btn sm accent" data-action="lookbook-batch-missing" ${(!gate || pendingBatch) ? "disabled" : ""}>${pendingBatch ? L("Still batch card awaiting approval", "生图批量卡片待批准") : `${L("Generate missing stills", "生成缺失主画面")} (${lb.missing}) · ${L("one costed card", "一张计费卡片")}`}</button></div>` : ""}
    </div>`;
  }
  function renderAgentChat() {
    const p = S.project, session = activeAgentSession(p);
    const allMsgs = session?.messages || [];
    const conversationMsgs = allMsgs.filter(isAgentConversationMessage);
    const logEntries = agentProjectLogEntries(p);
    const chatTab = S.agentChatTab === "log" ? "log" : "conversation";
    const msgs = chatTab === "log" ? logEntries.slice(-400).map(x => x.m) : conversationMsgs.slice(-100);
    const lastConversationMsg = chatTab === "conversation" ? msgs[msgs.length - 1] : null;
    const latestAssistantId = lastConversationMsg && lastConversationMsg.role === "assistant" && (lastConversationMsg.meta || {}).run_id ? lastConversationMsg.id : "";
    const msgIndexById = new Map(allMsgs.map((m, idx) => [m.id, idx]));
    const questionData = allMsgs.map((m, idx) => ({ m, idx })).filter(x => x.m.role === "user" && String(x.m.content || "").trim());
    const messageHtml = (m, idx) => {
      const absIdx = msgIndexById.has(m.id) ? msgIndexById.get(m.id) : -1;
      const idxAttr = absIdx >= 0 ? ' data-agent-msg-index="' + absIdx + '"' : "";
      const role = m.role === "user" ? "user" : "assistant";
      const chips = Array.isArray(m.chips) && m.chips.length ? `<div class="vs-msg-chips">${m.chips.map(c => `<span class="vs-chip">${esc(c.label || c.id || c.type || "context")}</span>`).join("")}</div>` : "";
      if (role === "user") {
        const run = findAgentRunByMessage(session, m.id);
        if (S.editingMessageId === m.id) {
          return `<div class="vs-msg user editing"${idxAttr}><div class="vs-prompt-edit">
            <textarea class="vs-textarea" id="vsPromptEdit" spellcheck="false" placeholder="${L("Edit this prompt…", "编辑这条历史提示词…")}">${esc(S.editingPromptDraft)}</textarea>
            <div class="vs-prompt-edit-note">${L("Rewinding restores the plan & timeline to before this prompt, archives the later turns as a restore point, then reruns. Completed paid media stays in Media; charges are not refunded.", "回退会把方案与时间线恢复到发出这条提示词之前，把后续对话保存为恢复点，然后重跑。已完成的付费媒体仍在素材库，费用不会退还。")}</div>
            <div class="vs-row"><button type="button" class="vs-btn sm ghost" data-action="prompt-edit-cancel">${L("Cancel", "取消")}</button><button type="button" class="vs-btn sm primary" data-action="prompt-edit-submit" data-message="${esc(m.id)}">${icon("history")}${L("Rewind & rerun", "回退并重跑")}</button></div>
          </div></div>`;
        }
        const editable = !!(run && run.state_before);
        return `<div class="vs-msg user"${idxAttr}><div class="vs-bubble">${esc(m.content || "")}</div>${chips}<div class="vs-msg-meta"><span>${L("You", "你")} · ${esc(fmtDate(m.created_at))}</span>${editable ? `<button type="button" class="vs-edit-prompt-btn" data-action="edit-prompt" data-message="${esc(m.id)}" title="${L("Edit this prompt, rewind and rerun", "编辑这条提示词，回退并重跑")}">${icon("edit")}${L("Edit & rerun", "编辑并重跑")}</button>` : ""}</div></div>`;
      }
      let extra = "";
      if (m.meta?.kind === "questions" && Array.isArray(m.meta.questions)) {
        extra = m.meta.questions.map(q => `<div class="vs-question-card"><p>${esc(q.question)}</p>${(q.options || []).map(o => {
          const payload = escAttr(JSON.stringify({ question: q.question, label: o.label, description: o.description || "" }));
          return `<button type="button" class="vs-question-option" data-action="question-answer" data-answer="${payload}"><b>${esc(o.label)}</b>${o.description ? `<span>${esc(o.description)}</span>` : ""}</button>`;
        }).join("")}</div>`).join("");
      }
      const run = m.meta?.run_id ? findAgentRun(session, m.meta.run_id) : null;
      const followups = m.id === latestAssistantId && Array.isArray(m.meta?.followups) ? m.meta.followups.filter(x => typeof x === "string" && x.trim()).slice(0, 3) : [];
      const followupHtml = followups.length ? `<div class="vs-followups" role="group" aria-label="${escAttr(L("Suggested follow-up prompts", "推荐后续提示"))}"><div class="vs-followups-title"><span class="vs-followups-spark">${icon("spark")}</span><span>${L("Best next prompts", "最佳后续 Prompt")}</span><span class="vs-followups-count">${followups.length}</span></div><div class="vs-followups-list">${followups.map((f, i) => `<button type="button" class="vs-followup-prompt" data-action="followup-send" data-prompt="${escAttr(f)}" ${(S.chatBusy || S.finishBusy) ? "disabled" : ""} title="${escAttr(L("Click to send this prompt now", "点击立即发送这条 Prompt"))}"><span class="vs-followup-index">${i + 1}</span><span class="vs-followup-text">${esc(f)}</span><span class="vs-followup-arrow">${icon("chevron")}</span></button>`).join("")}</div></div>` : "";
      return `<div class="vs-msg assistant"${idxAttr}><div class="vs-bubble">${esc(m.content || "")}</div>${chips}${extra}${run ? agentRunDetailsHtml(run) : ""}<div class="vs-msg-meta">Video Agent · ${esc(fmtDate(m.created_at))}</div>${followupHtml}</div>`;
    };
    const messagesHtml = msgs.map(messageHtml).join("");
    const typing = S.chatBusy && chatTab === "conversation" ? `<div class="vs-msg assistant"><div class="vs-bubble"><span class="vs-typing"><i></i><i></i><i></i></span> ${L("Video Agent is reasoning and using tools…", "视频智能体正在分析并调用工具…")}</div></div>` : "";
    const chipsRow = S.composerChips.map((c, i) => `<span class="vs-chip template">${esc(c.label || c.id || c.type)}<button type="button" data-action="chip-remove" data-index="${i}" aria-label="${L("Remove reference", "移除引用")}">×</button></span>`).join("");
    const ds = S.boot?.deepseek || {};
    const dsNote = ds.configured ? "" : `<div class="vs-small" style="color:var(--warn);line-height:1.45;margin-bottom:5px">${L("No DeepSeek API key configured yet. Add it in Kung Fu Whale Settings to chat with the Video Agent.", "还没有配置 DeepSeek API Key。请先在武鲸 Settings 中添加，才能与视频智能体对话。")}</div>`;
    const props = activeProposals(), proposalsHtml = renderProposals();
    const approvalHtml = proposalsHtml ? `<div class="vs-msg assistant vs-action-message"><div class="vs-bubble vs-action-bubble">${L("Video Agent action updates — approve pending actions right here. Paid actions never run before you confirm.", "视频智能体的动作进展 — 待批准的动作可直接在这里确认；付费动作批准前不会运行。")}</div><div class="vs-proposals-inline" id="vsProposals">${proposalsHtml}</div><div class="vs-msg-meta">Video Agent · ${esc(L("action confirmation", "动作确认"))} · ${props.length}</div></div>` : "";
    const welcomeConversation = !conversationMsgs.length ? `<div class="vs-agent-welcome"><div class="vs-agent-welcome-orb">${icon("spark")}</div><b>${L("What should we create?", "想一起创作什么？")}</b><p>${L("The Video Agent can plan a story, render free Manim scenes, prepare costed generation cards and edit the timeline. Paid actions only run after you approve their card.", "视频智能体可以策划故事、免费渲染 Manim 镜头、准备带报价的生成卡片并修改时间线。付费动作只会在你批准卡片后执行。")}</p><div class="vs-agent-suggestions"><button type="button" data-action="agent-suggestion" data-text="${escAttr(L("Review this project and recommend the next best step.", "请检查这个项目，并建议下一步最值得做的事。"))}">${L("Review project & suggest next step", "检查项目并建议下一步")}</button><button type="button" data-action="agent-suggestion" data-text="${escAttr(L("Plan the remaining shots and use free Manim wherever it suits the topic.", "请规划剩余镜头，并在合适的地方使用免费 Manim。"))}">${L("Plan with free Manim where suitable", "用免费 Manim 完善方案")}</button></div></div>` : "";
    const welcomeLog = !logEntries.length ? `<div class="vs-agent-welcome vs-agent-log-empty"><div class="vs-agent-welcome-orb">${icon("monitor")}</div><b>${L("No agent step logs yet", "还没有智能体步骤日志")}</b><p>${L("Automatic actions such as renders, exports, deliveries, approvals and downloads will appear here with their timestamps.", "渲染、导出、平台交付、审批、下载等自动步骤会按时间记录在这里。")}</p></div>` : "";
    const welcome = chatTab === "log" ? welcomeLog : welcomeConversation;
    const chatTabs = `<div class="vs-agent-chat-tabs" role="tablist" aria-label="${L("Video Agent views", "视频智能体视图")}">
      <button type="button" role="tab" class="vs-agent-chat-tab ${chatTab === "conversation" ? "active" : ""}" aria-selected="${chatTab === "conversation" ? "true" : "false"}" data-action="agent-chat-tab" data-tab="conversation"><span class="vs-agent-chat-tab-icon">${icon("chat")}</span><span>${L("Conversation", "对话")}</span><span class="vs-agent-chat-tab-count">${conversationMsgs.length}</span></button>
      <button type="button" role="tab" class="vs-agent-chat-tab ${chatTab === "log" ? "active" : ""}" aria-selected="${chatTab === "log" ? "true" : "false"}" data-action="agent-chat-tab" data-tab="log" title="${L("All automatic agent steps for this project, across its chats", "本项目所有对话中的智能体步骤日志")}"><span class="vs-agent-chat-tab-icon">${icon("monitor")}</span><span>${L("Log", "日志")}</span><span class="vs-agent-chat-tab-count">${logEntries.length}</span></button>
    </div>`;
    const pointCount = (session?.restore_points || []).length;
    const qDock = questionData.length ? `<aside class="vs-agent-question-dock" id="vsAgentQuestionNav" aria-label="${L("Questions in this conversation", "本对话中的提问")}">
      <button type="button" class="vs-agent-question-bubble" data-action="agent-questions-toggle" aria-haspopup="dialog" aria-expanded="false" aria-controls="vsAgentQuestionPanel" title="${L("Questions in this conversation — click to open the list", "本对话中的提问 · 点击展开列表")}"><span>${questionData.length}</span></button>
      <span class="vs-agent-question-hint">${L("Questions", "问题")}</span>
      <div class="vs-agent-question-panel" id="vsAgentQuestionPanel" role="dialog" aria-label="${L("Questions", "问题导航")}" hidden>
        <div class="vs-agent-question-panel-head"><div class="vs-agent-question-panel-title"><span>${L("Questions", "问题导航")}</span><span class="vs-agent-question-count-pill">${questionData.length}</span></div><button type="button" class="vs-agent-question-panel-close" data-action="agent-questions-close" aria-label="${L("Close", "关闭")}">${icon("close")}</button></div>
        <div class="vs-agent-question-list">${questionData.map((x, n) => `<button type="button" class="vs-agent-question-item" data-action="agent-question-jump" data-msg-index="${x.idx}" title="${escAttr(String(x.m.content || "").trim())}"><span class="vs-agent-question-item-index">${n + 1}</span><span class="vs-agent-question-item-text">${esc(String(x.m.content || "").trim())}</span></button>`).join("")}</div>
        <div class="vs-agent-question-panel-foot">${L("Select a question to jump to it.", "点击问题，跳到对应消息。")}</div>
      </div>
    </aside>` : "";
    const composerHtml = chatTab !== "conversation" ? "" : `      <div class="vs-composer">
        ${dsNote}
        <div class="vs-composer-chips">${chipsRow}</div>
        <div class="vs-composer-box" id="vsComposerBox">
          <textarea class="vs-chat-input" id="vsChatInput" placeholder="${L("Message Video Agent… e.g. “Render the Manim scenes free, then prepare narration cards.”", "给视频智能体发消息… 例如：“先免费渲染 Manim 镜头，再准备旁白配音卡片。”")}" ${(S.chatBusy || S.finishBusy) ? "disabled" : ""}></textarea>
          <div class="vs-composer-foot"><span class="vs-hint">${L("Enter to send · Shift+Enter for a new line · paid cards always need Approve.", "Enter 发送 · Shift+Enter 换行 · 付费卡片始终需要批准。")}</span><button type="button" class="vs-btn primary sm" data-action="send-chat" ${(S.chatBusy || S.finishBusy) ? "disabled" : ""}>${icon("spark")}${L("Send", "发送")}</button></div>
        </div>
      </div>`;
    return `<div class="vs-agent-sessionbar"><div class="vs-agent-session-title"><b title="${escAttr(session?.title || "")}">${esc(session?.title || L("New chat", "新对话"))}</b><span>${(session?.messages || []).length} ${L("messages", "条消息")}${pointCount ? ` · ${pointCount} ${L("restore points", "个恢复点")}` : ""}</span></div><button type="button" class="vs-btn sm ghost" data-action="agent-view" data-view="history" title="${L("Manage chat history and restore points", "管理对话历史与恢复点")}">${icon("history")}${L("Chats", "历史")}</button></div>
      ${renderPlanWorkflowNotice()}
      ${renderProductionGate()}
      ${chatTabs}
      <div class="vs-agent-chat-body"><div class="vs-director-scroll ${chatTab === "log" ? "vs-agent-log-scroll" : ""}" id="vsDirectorScroll">${messagesHtml || welcome}${approvalHtml}${typing}</div>${chatTab === "conversation" ? qDock : ""}</div>
      ${composerHtml}`;
  }
  function renderAgentPanel() {
    if (S.promptConsult || !S.project) return renderPromptConsultPanel();
    const p = S.project;
    if (!p) {
      return `<aside class="vs-director" id="vsDirector"><div class="vs-director-head"><div class="vs-avatar">VA</div><div style="flex:1"><b>${L("Video Agent", "视频智能体")}</b><span>DeepSeek · ${L("project-scoped production agent", "项目专属制作智能体")}</span></div></div>
        <div class="vs-director-scroll"><div class="vs-msg assistant"><div class="vs-bubble">${L("Create or open a project, then tell Video Agent what you want to make. It can plan, use free Manim, prepare costed generation cards and edit only what you approve.", "新建或打开项目后，告诉视频智能体你想做什么。它可以策划、调用免费 Manim、准备带报价的生成卡片，并且只执行你批准的修改。")}</div></div></div></aside>`;
    }
    const view = ["chat", "history", "monitor", "lookbook"].includes(S.agentView) ? S.agentView : "chat";
    const ds = S.boot?.deepseek || {};
    const session = activeAgentSession(p), sessions = agentSessions(p);
    const activeRun = (p.agent?.sessions || []).flatMap(s => s.runs || []).find(r => r.status === "running");
    const lkCount = Number(S.lookbook?.awaiting_review || 0) + Number(S.lookbook?.needs_remake || 0) + Number(S.lookbook?.missing || 0);
    const tabs = [
      ["chat", "chat", L("Chat", "对话")],
      ["lookbook", "film", L("Review pictures · Still Lookbook", "画面确认 · Still Lookbook")],
      ["history", "history", L("Chat history", "对话历史")],
      ["monitor", "monitor", L("Activity monitor", "运行监控")],
    ].map(([id, ic, label]) => `<button type="button" class="vs-agent-iconbtn ${view === id ? "active" : ""}" data-action="agent-view" data-view="${id}" title="${esc(label)}" aria-label="${esc(label)}">${icon(ic)}${id === "history" && sessions.length ? `<span class="vs-agent-btn-count">${sessions.length}</span>` : ""}${id === "lookbook" && lkCount ? `<span class="vs-agent-btn-count">${lkCount}</span>` : ""}${id === "monitor" && activeRun ? `<span class="vs-agent-live-dot"></span>` : ""}</button>`).join("");
    const body = view === "history" ? renderAgentHistory() : view === "monitor" ? renderAgentMonitor() : view === "lookbook" ? renderAgentLookbook() : renderAgentChat();
    return `<aside class="vs-director vs-agent-panel" id="vsDirector" ${S._directorCollapsed ? "hidden" : ""}${S._directorWidth ? ` style="width:${S._directorWidth}px"` : ""}>
      <div class="vs-director-head vs-agent-head"><div class="vs-avatar">VA</div><div class="vs-agent-head-copy"><b>${L("Video Agent", "视频智能体")}</b><span><i class="vs-agent-status-dot ${ds.configured ? "ok" : ""}"></i>${ds.configured ? L("DeepSeek ready · you approve changes", "DeepSeek 已就绪 · 由你批准修改") : L("DeepSeek key needed", "需要 DeepSeek 密钥")}</span></div>
        <div class="vs-agent-head-actions">${tabs}<button type="button" class="vs-agent-iconbtn primary" data-action="agent-new-chat" title="${L("New chat", "新对话")}" aria-label="${L("New chat", "新对话")}">${icon("plus")}</button><button type="button" class="vs-agent-iconbtn vs-agent-collapse-btn" data-action="toggle-director" title="${L("Collapse Video Agent", "收起视频智能体")}" aria-label="${L("Collapse Video Agent", "收起视频智能体")}">${icon("chevron")}</button></div></div>
      ${view === "chat" ? body : `<div class="vs-director-scroll vs-agent-view" id="vsAgentView">${body}</div>`}
    </aside>`;
  }
  function renderDirector() {
    const p = S.project;
    if (!p) {
      return `<aside class="vs-director"><div class="vs-director-head"><div class="vs-avatar">D</div><div style="flex:1"><b>${L("Video Director", "视频导演")}</b><span>DeepSeek · ${L("project-scoped", "项目内会话")}</span></div></div>
        <div class="vs-director-scroll"><div class="vs-msg assistant"><div class="vs-bubble">${L("Create or open a project to start planning with DeepSeek. I will turn your brief into a storyboard, propose paid generation as review cards, and make only the edits you approve.", "新建或打开项目后，就可以让 DeepSeek 开始策划。我会把说明变成分镜，把付费生成做成待批准的卡片，并且只执行你确认的修改。")}</div></div></div></aside>`;
    }
    const chats = (p.chat || []).slice(-80);
    const messagesHtml = chats.map(m => {
      const role = m.role === "user" ? "user" : "assistant";
      const chips = Array.isArray(m.chips) && m.chips.length ? `<div class="vs-msg-chips">${m.chips.map(c => `<span class="vs-chip">${esc(c.label || c.id || c.type || "context")}</span>`).join("")}</div>` : "";
      let extra = "";
      if (m.meta?.kind === "questions" && Array.isArray(m.meta.questions)) {
        extra = m.meta.questions.map(q => `<div class="vs-question-card"><p>${esc(q.question)}</p>${(q.options || []).map(o => {
          const payload = escAttr(JSON.stringify({ question: q.question, label: o.label, description: o.description || "" }));
          return `<button type="button" class="vs-question-option" data-action="question-answer" data-answer="${payload}"><b>${esc(o.label)}</b>${o.description ? `<span>${esc(o.description)}</span>` : ""}</button>`;
        }).join("")}</div>`).join("");
      }
      return `<div class="vs-msg ${role}"><div class="vs-bubble">${esc(m.content || "")}</div>${chips}${extra}<div class="vs-msg-meta">${role === "assistant" ? "Director" : L("You", "你")} · ${esc(fmtDate(m.created_at))}</div></div>`;
    }).join("");
    const typing = S.chatBusy ? `<div class="vs-msg assistant"><div class="vs-bubble"><span class="vs-typing"><i></i><i></i><i></i></span> ${L("Director is checking the project and tools…", "导演正在查看项目并调用工具…")}</div></div>` : "";
    const chipsRow = S.composerChips.map((c, i) => `<span class="vs-chip template">${esc(c.label || c.id || c.type)}<button type="button" data-action="chip-remove" data-index="${i}" aria-label="${L("Remove reference", "移除引用")}">×</button></span>`).join("");
    const ds = S.boot?.deepseek || {};
    const dsNote = ds.configured ? "" : `<div class="vs-small" style="color:var(--warn);line-height:1.45;margin-bottom:5px">${L("No DeepSeek API key configured yet. Add it in Kung Fu Whale Settings to chat with the Director.", "还没有配置 DeepSeek API Key。请先在武鲸 Settings 中添加，才能与导演对话。")}</div>`;
    return `<aside class="vs-director" id="vsDirector" ${S._directorCollapsed ? "hidden" : ""}>
      <div class="vs-director-head"><div class="vs-avatar">D</div><div style="flex:1;min-width:0"><b>${L("Video Director", "视频导演")}</b><span>DeepSeek · ${L("I propose; you approve", "我提议，你批准")}</span></div><span class="vs-badge ${ds.configured ? "green" : "warn"}" title="${esc(ds.model || "")}">${ds.configured ? L("connected", "已连接") : L("no DeepSeek key", "缺 DeepSeek 密钥")}</span></div>
      <div class="vs-proposals" id="vsProposals">${renderProposals()}</div>
      <div class="vs-director-scroll" id="vsDirectorScroll">${messagesHtml}${typing}</div>
      <div class="vs-composer">
        ${dsNote}
        <div class="vs-composer-chips">${chipsRow}</div>
        <div class="vs-composer-box" id="vsComposerBox">
          <textarea class="vs-chat-input" id="vsChatInput" placeholder="${L("Ask the Director… e.g. “Rerun Shot 3 with a calmer background — keep everything else.”", "和导演说… 例如：“只重做镜头 3，让背景更安静，其他都保持不变。”")}" ${(S.chatBusy || S.finishBusy) ? "disabled" : ""}></textarea>
          <div class="vs-composer-foot"><span class="vs-hint">${L("Drag shots, clips, characters or voices here as structured context. Paid proposals always need Approve.", "可把镜头、片段、角色或声音拖到这里作为结构化引用。付费卡片始终需要点 Approve。")}</span><button type="button" class="vs-btn primary sm" data-action="send-chat" ${(S.chatBusy || S.finishBusy) ? "disabled" : ""}>${icon("spark")}${L("Send", "发送")}</button></div>
        </div>
      </div>
    </aside>`;
  }
  function renderProposals() {
    const p = S.project; if (!p) return "";
    let props = activeProposals();
    const failed = props.filter(x => x.status === "failed"), keepFailed = new Set(failed.slice(-3).map(x => x.id));
    props = props.filter(x => x.status !== "failed" || keepFailed.has(x.id));
    return props.map(propCard).join("");
  }
  function propActionLabel(prop) {
   const m = { video: L("Approve & generate", "批准并生成"), rerun: L("Approve rerun", "批准重做"),
     plan_revision: L("Approve revision → draft plan", "批准修订 → 仅存为方案草案"),
      tts: L("Approve & synthesize", "批准并配音"), batch_tts: L("Approve & synthesize all narration", "批准并生成全部旁白"), edge_tts: L("Approve & voice free with Edge TTS", "批准并用免费 Edge TTS 配音"), image: L("Approve & make keyframe", "批准并生成关键帧"),
      clone_voice: L("Approve & clone voice", "批准并复刻音色"), music: L("Approve & generate music", "批准并生成音乐"),
      batch_keyframes: L("Approve & generate key images", "批准并批量生成关键图"),
      batch_video_preview: L("Approve & generate all previews", "批准并生成全部预览"),
      batch_video_upgrade: L("Approve & upgrade all clips", "批准并升级全部片段"),
      manim: L("Approve & render · free", "批准并免费渲染"),
      batch_manim: L("Approve & render all · free", "批准并免费渲染全部"),
      html: L("Approve & render HTML · free", "批准并免费渲染 HTML"),
      batch_html: L("Approve & render all HTML · free", "批准并免费渲染全部 HTML"),
      revoice: L("Approve & change voice", "批准并更换音色"),
      edit: L("Apply edit", "应用编辑") };
    return m[prop.kind] || L("Approve", "批准");
  }
  function propCard(prop) {
    const p = S.project;
    const job = (p.jobs || []).find(j => j.proposal_id === prop.id);
    const running = prop.status === "running";
    const pending = prop.status === "pending";
    const cls = prop.status === "failed" ? "failed" : (pending ? "pending" : (running ? "" : "done"));
    const region = prop.region || p.region || "cn";
    const costHtml = prop.cost ? `<b>${esc(money(prop.cost))}</b><span class="vs-small vs-muted">${prop.cost.label ? esc(prop.cost.label) : (prop.cost.approximate === false ? "" : L("estimated", "估算"))}</span>` : "";
    const warnings = (prop.warnings || []).map(w => `<li>${esc(w)}</li>`).join("");
    const notesHtml = (prop.notes || []).map(n => `<li>${esc(n)}</li>`).join("");
    const contRefs = (prop.params && Array.isArray(prop.params.continuity_refs)) ? prop.params.continuity_refs : [];
    const contHtml = contRefs.length ? `<div class="vs-cont-refs"><span class="vs-badge green">${L("Continuity refs", "连贯参考")}</span>${contRefs.map(r => {
      const a = findAsset(r.asset_id);
      return `<span class="vs-chip" title="${escAttr(r.reason || r.label || "")}">${a ? `<img class="vs-chip-thumb" src="${esc(a.url)}" alt="">` : ""}${esc(r.label || L("Previous-scene frame", "前序镜头参考帧"))}</span>`;
    }).join("")}</div>` : "";
    let actions = "";
    if (pending) {
      actions = `<div class="vs-proposal-actions"><span class="vs-badge">${L("Nothing charged yet", "尚未扣费")}</span><div class="vs-right"><button type="button" class="vs-btn sm ghost" data-action="dismiss-proposal" data-id="${esc(prop.id)}">${L("Dismiss", "忽略")}</button><button type="button" class="vs-btn primary sm" data-action="approve-proposal" data-id="${esc(prop.id)}">${esc(propActionLabel(prop))}</button></div></div>`;
    } else if (running) {
      const localRender = prop.kind === "manim" || prop.kind === "batch_manim" || prop.kind === "html" || prop.kind === "batch_html";
      if (Array.isArray(job?.items) && job.items.length) {
        const done = job.items.filter(i => i.status === "succeeded" || i.status === "failed").length;
        const ok = job.items.filter(i => i.status === "succeeded").length;
        const failed = job.items.filter(i => i.status === "failed").length;
        const active = job.items.filter(i => !["succeeded", "failed", "queued"].includes(i.status)).length;
        actions = `<div class="vs-progress"><i></i></div><div class="vs-proposal-actions"><span class="vs-small vs-muted">${localRender ? esc(L("Local free-render batch progress", "本地免费渲染进度")) : esc(L("Batch progress", "批量进度"))} · ${done} / ${job.items.length} ${esc(L("finished", "已完成"))}${ok ? ` · ${ok} ✓` : ""}${failed ? ` · ${failed} ✕` : ""}${active ? ` · ${active} ${esc(L("active", "进行中"))}` : ""}</span></div>`;
      } else {
        const pst = localRender ? L("rendering", "渲染中") : (job?.provider_status || (job?.task_id ? L("accepted", "已提交") : L("preparing", "准备中")));
        actions = localRender
          ? `<div class="vs-progress"><i></i></div><div class="vs-proposal-actions"><span class="vs-small vs-muted">${(prop.kind === "html" || prop.kind === "batch_html") ? L("Rendering locally with HTML/CSS/GSAP + Playwright — no API charge · ", "正在用 HTML/CSS/GSAP + Playwright 本地渲染 — 不产生 API 费用 · ") : L("Rendering locally with Manim — no API charge · ", "正在用 Manim 本地渲染 — 不产生 API 费用 · ")}${esc(pst)}</span></div>`
          : `<div class="vs-progress"><i></i></div><div class="vs-proposal-actions"><span class="vs-small vs-muted">${L("MiniMax task in progress", "MiniMax 任务进行中")}${job?.task_id ? " · " + esc(job.task_id) : ""} · ${esc(pst)}</span></div>`;
      }
    } else if (prop.status === "succeeded" && prop.result?.pending_take) {
      actions = `<div class="vs-proposal-actions"><span class="vs-badge green">${L("New take ready", "新 take 已就绪")}</span><div class="vs-right"><button type="button" class="vs-btn sm ghost" data-action="dismiss-proposal" data-id="${esc(prop.id)}">${L("Keep old take", "保留旧 take")}</button><button type="button" class="vs-btn primary sm" data-action="accept-take" data-id="${esc(prop.id)}">${L("Use new take", "采用新 take")}</button></div></div>`;
    } else if (prop.status === "failed") {
      actions = `<div class="vs-proposal-actions"><span class="vs-small" style="color:var(--red);flex:1;line-height:1.45">${esc(prop.result?.error || L("The operation failed.", "操作失败。"))}</span>${prop.result?.retryable_download ? `<button type="button" class="vs-btn accent sm" data-action="retry-download" data-id="${esc(prop.id)}">${L("Retry download · free", "重试下载 · 免费")}</button>` : ""}${prop.kind === "image" && prop.params?.scene_id ? `<button type="button" class="vs-btn sm accent" data-action="scene-keyframe" data-scene="${esc(prop.params.scene_id)}">${L("New keyframe card", "新建关键帧卡片")}</button>` : ""}<button type="button" class="vs-btn sm ghost" data-action="dismiss-proposal" data-id="${esc(prop.id)}">${L("Dismiss", "忽略")}</button></div>`;
    }
    const resultMsg = prop.status === "succeeded" && prop.result?.message ? `<div class="vs-proposal-detail">${esc(prop.result.message)}</div>` : "";
    return `<div class="vs-proposal ${cls}" data-proposal-id="${esc(prop.id)}">
      <div class="vs-proposal-head"><span class="vs-badge">${esc(prop.kind || "action")}</span><div class="vs-proposal-title">${esc(prop.title || "")}</div>${regionBadge(region)}</div>
      <div class="vs-proposal-summary">${esc(prop.summary || "")}</div>
      <div class="vs-proposal-cost">${costHtml}</div>
      ${notesHtml ? `<ul class="vs-notes">${notesHtml}</ul>` : ""}${contHtml}
      ${warnings ? `<ul class="vs-warnings">${warnings}</ul>` : ""}
      ${resultMsg}${actions}
    </div>`;
  }

  // ---------------------------------------------------------------------
  // Modals
  // ---------------------------------------------------------------------
  function modalShell(cls, title, sub, body, foot) {
    return `<div class="vs-modal-overlay"><div class="vs-modal ${cls}" role="dialog" aria-modal="true">
      <div class="vs-modal-head"><div class="vs-grow"><h3>${esc(title)}</h3>${sub ? `<p>${esc(sub)}</p>` : ""}</div><button type="button" class="vs-btn ghost icon" data-action="close-modal" aria-label="${L("Close", "关闭")}">${icon("close")}</button></div>
      <div class="vs-modal-body">${body}</div>${foot ? `<div class="vs-modal-foot">${foot}</div>` : ""}
    </div></div>`;
  }
  function renderModal() {
    const m = S.modal; if (!m) return "";
    if (m.type === "newProject") return modalNewProject(m);
    if (m.type === "planGenerate") return modalPlanGenerate(m);
    if (m.type === "planAnswers") return modalPlanAnswers(m);
    if (m.type === "planEdit") return modalPlanEdit(m);
    if (m.type === "manimProposal") return modalManimProposal(m);
    if (m.type === "htmlProposal") return modalHtmlProposal(m);
    if (m.type === "videoProposal") return modalVideoProposal(m);
    if (m.type === "batchUpgrade") return modalBatchUpgrade(m);
    if (m.type === "imageProposal") return modalImageProposal(m);
    if (m.type === "musicProposal") return modalMusicProposal(m);
    if (m.type === "settings") return modalSettings(m);
    if (m.type === "templates") return modalTemplates(m);
    if (m.type === "trash") return modalTrash(m);
    if (m.type === "agentRename") return modalAgentRename(m);
    if (m.type === "projectRename") return modalProjectRename(m);
    if (m.type === "subtitles") return modalSubtitles(m);
    if (m.type === "platforms") return modalPlatforms(m);
    if (m.type === "clipEditor") return modalClipEditor(m);
    if (m.type === "voiceStudio") return modalVoiceStudio(m);
    if (m.type === "trackRename") return modalTrackRename(m);
    if (m.type === "replaceMedia") return modalReplaceMedia(m);
    if (m.type === "addCast") return modalAddCast(m);
    if (m.type === "lookbook") return modalLookbook(m);
    if (m.type === "projectFolder") return modalProjectFolder(m);
    if (m.type === "asset") return modalAsset(m);
    if (m.type === "syncPaidRequest") return modalSyncPaidRequest(m);
    if (m.type === "templateEdit") return modalTemplateEdit(m);
    if (m.type === "format") return modalFormat(m);
    if (m.type === "region") return modalRegion(m);
    if (m.type === "photo") return modalPhoto(m);
    if (m.type === "confirm") return modalConfirm(m);
    return "";
  }
  function modalNewProject(m) {
    const region = m.region || S.project?.region || "cn";
    const defaultLang = S.lang === "zh" ? "zh-CN" : "en";
    const body = `<div class="vs-field"><label>${L("What do you want to make?", "你想做什么视频？")}</label><textarea class="vs-textarea" id="npTopic" style="min-height:96px" placeholder="${escAttr(L("e.g. Explain derivatives to high-school students — make the moment of change visible, with one worked example.", "例如：给高中生讲清楚导数：让“瞬间的变化”看得见，并带一个完整例题。"))}">${escAttr(m.topic || "")}</textarea><div class="vs-hint">${L("Describe the topic, who it is for and what it should explain or show. No template is needed.", "写下主题、给谁看，以及视频要讲清什么。不需要选择模板。")}</div></div>
      <div class="vs-grid-2">
        <div class="vs-field"><label>${L("Project name (optional)", "项目名称（可选）")}</label><input class="vs-input" id="npName" placeholder="${L("Defaults to the topic", "默认使用主题名")}"></div>
        <div class="vs-field"><label>${L("Target seconds", "目标时长（秒）")}</label><input class="vs-input" id="npDuration" type="number" min="4" max="600" value="60"></div>
      </div>
      <div class="vs-grid-2">
        <div class="vs-field"><label>${L("Output language", "成片语言")}</label><select class="vs-select" id="npLanguage"><option value="zh-CN" ${defaultLang === "zh-CN" ? "selected" : ""}>中文（普通话）</option><option value="en" ${defaultLang === "en" ? "selected" : ""}>English</option></select></div>
        <div class="vs-field"><label>${L("Region / billing account", "地区 / 计费账号")}</label><select class="vs-select" id="npRegion"><option value="cn" ${region === "cn" ? "selected" : ""}>CN / 中国版 · CNY</option><option value="us" ${region === "us" ? "selected" : ""}>US / Global · USD</option></select><div class="vs-hint">${esc((S.regions || S.boot?.regions || []).map(r => `${r.short}: ${r.api_key?.configured ? L("key ready", "密钥就绪") : L("no key", "未配置")}`).join(" · "))}</div></div>
      </div>
      <div class="vs-grid-2">
        <div class="vs-field"><label>${L("Audience (optional)", "受众（可选）")}</label><input class="vs-input" id="npGrade" placeholder="${L("e.g. high-school students, families, new teammates…", "例如：高中生、亲子家庭、新同事…")}"></div>
        <div class="vs-field"><label>${L("Style (optional)", "风格（可选）")}</label><input class="vs-input" id="npStyle" placeholder="${L("e.g. light, warm, clear diagrams, calm voice…", "例如：明亮清爽、图解清楚、沉稳讲解…")}"></div>
      </div>
      <div class="vs-field"><label>${L("What should the viewer learn or feel afterwards? (optional)", "希望观众看完后收获什么？（可选）")}</label><textarea class="vs-textarea" id="npObjectives" style="min-height:58px"></textarea></div>
      <div class="vs-field"><label>${L("Must include / extra notes (optional)", "必须包含 / 补充要求（可选）")}</label><textarea class="vs-textarea" id="npInclude" style="min-height:58px"></textarea></div>
      <details><summary class="vs-small vs-muted" style="cursor:pointer">${L("Save location (optional)", "保存位置（可选）")}</summary><div class="vs-field vs-project-folder-field" style="margin-top:8px"><label>${L("Project storage folder (optional)", "项目保存文件夹（可选）")}</label><div class="vs-row" style="gap:6px;align-items:center"><input class="vs-input" id="npFolder" value="${escAttr(m.folder || "")}" placeholder="${L("Leave empty for the default library · or browse to an empty folder", "留空 = 使用默认素材库 · 或选择一个空文件夹")}" style="flex:1"><button type="button" class="vs-btn sm" data-action="folder-browse" data-target="npFolder">📁 ${L("Browse…", "浏览…")}</button></div></div></details>
      <div class="vs-small vs-muted">${L("Creating is free and does not use a template. You get a simple 3-scene starter outline from your brief; Video Agent can re-plan at any time. Rendering visuals alone is silent — narration or music still needs to be added, and paid TTS always waits for your approval.", "创建免费，不使用模板：先从想法生成 3 个简单起步镜头，之后可随时让视频智能体重新策划。只渲染画面不会自动有声音，还需生成旁白或添加音乐；付费配音始终需要你批准。")}</div>`;
    return modalShell("wide", L("New video project", "新建视频项目"), L("Describe your idea directly — no template needed.", "直接描述你的想法，不用选择模板。"),
      body, `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="new-project-submit">${L("Create editable plan", "创建可编辑方案")}</button>`);
  }
  function modalPlanGenerate(m) {
    const body = `<div class="vs-field"><label>${L("Optional instructions for Video Agent (it will follow your brief)", "给视频智能体的补充要求（会遵守项目说明）")}</label><textarea class="vs-textarea" id="pgInstructions" style="min-height:96px" placeholder="${L("e.g. Keep the daughter's question in scene 1. Use whiteboard writing sound. Ask me before assuming historical facts.", "例如：保留第 1 幕女儿的提问；白板书写时加笔声；不确定的历史细节先问我。")}"></textarea></div>
      <div class="vs-grid-2"><div class="vs-field"><label>${L("DeepSeek planner", "DeepSeek 规划模型")}</label><select class="vs-select" id="pgModel"><option value="flash">DeepSeek Flash · ${L("faster, lower cost", "更快、更省")}</option><option value="pro">DeepSeek V4 Pro · ${L("deeper, higher cost", "更深入、费用更高")}</option></select></div>
      <div class="vs-card flat vs-small vs-muted" style="line-height:1.55">${L("This step only spends DeepSeek planning tokens. It never calls a MiniMax video, image or speech model. DeepSeek automatically assigns appropriate formula, graph, character/word-history and diagram beats to free local Manim vector animation; the result stays a draft until you approve it.", "这一步只消耗 DeepSeek 规划 token，不会调用任何 MiniMax 视频、图像或语音模型。DeepSeek 会自动把合适的公式、图像、汉字/词源与图解镜头规划为免费本地 Manim 矢量动画；结果仍是草案，需你批准。")}</div></div>`;
    return modalShell("", L("Plan with Video Agent", "让视频智能体策划"), L("Video Agent returns a complete editable storyboard, cast, voice plan and quote — using free Manim for suitable beats.", "视频智能体会返回可编辑的分镜、角色、配音方案与费用估算，并把合适的知识点自动规划为免费 Manim 动画。"),
      body, `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="plan-generate-submit">${icon("spark")}${L("Draft plan with DeepSeek", "用 DeepSeek 生成草案")}</button>`);
  }
  function modalPlanAnswers(m) {
    const qs = (m.questions || []).slice(0, 20);
    const body = `<div class="vs-small vs-muted" style="line-height:1.55;margin-bottom:10px">${L("DeepSeek asked these questions before finalizing the plan (including subtitle language / burn-in / style when relevant). Your answers below will refine the plan — and automatic subtitles will be generated from the final narration before export.", "DeepSeek 在开始策划时询问了这些细节（包括字幕语言、是否烧录、风格等不确定项）。在下面回答后，它会按你的选择完善方案；最终旁白字幕会在成片前自动生成并加上。")}</div>
      ${qs.map((q, i) => `<div class="vs-field"><label style="line-height:1.5">${i + 1}. ${esc(q)}</label><textarea class="vs-textarea" data-plan-answer="${i}" style="min-height:62px" placeholder="${escAttr(L("Your answer / choice…", "你的回答或选择…"))}"></textarea></div>`).join("")}`;
    return modalShell("", L("Confirm details with DeepSeek", "和 DeepSeek 确认细节"), L("Answer a few questions so the plan can be finalized around your choices.", "回答几个问题，让方案按你的选择确定下来。"), body,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="plan-answers-submit">${icon("spark")}${L("Submit answers & refine plan", "提交回答并更新方案")}</button>`);
  }
  function modalPlanEdit(m) {
    const plan = S.project?.plan || {};
    const castIds = (plan.cast || []).map(c => `${c.id} (${c.name})`).join(", ");
    const scenes = (plan.scenes || []).map((s, i) => `<div class="vs-scene-edit" data-edit-scene="${i}">
      <div class="vs-row between"><b class="vs-small">${L("Scene", "镜头")} ${i + 1} · ${esc(s.id)}</b><span class="vs-small vs-muted">${L("starts", "开始")} ${clock(s.start_sec)}</span></div>
      <div class="vs-grid-2"><div class="vs-field"><label>${L("Title", "标题")}</label><input class="vs-input" data-field="title" value="${escAttr(s.title || "")}"></div><div class="vs-field"><label>${L("Duration (seconds)", "时长（秒）")}</label><input class="vs-input" data-field="duration" type="number" min="0.5" step="1" value="${escAttr(fmtNum(s.duration_sec, 2))}"></div></div>
      <div class="vs-field"><label>${L("Visual mode", "画面方式")}</label><select class="vs-select" data-field="visual_mode"><option value="generated" ${!sceneUsesManim(s) && !sceneUsesHtml(s) ? "selected" : ""}>${L("Generated video / keyframes (paid MiniMax APIs)", "生成视频 / 关键图（MiniMax 付费 API）")}</option><option value="manim" ${sceneUsesManim(s) ? "selected" : ""}>${L("Manim vector animation (local, free, crisp)", "Manim 矢量动画（本地、免费、清晰）")}</option><option value="html" ${sceneUsesHtml(s) ? "selected" : ""}>${L("HTML / CSS / GSAP motion (local, free, web-style)", "HTML / CSS / GSAP 动效（本地免费、网感）")}</option></select><div class="vs-hint">${L("Use Manim for formulas, derivations, graphs, character/word history, timelines and diagrams. Manim scenes are excluded from paid batches.", "公式、推导、图像、汉字/词源、时间线与图解建议用 Manim；Manim 镜头不进入付费批量生成。")}</div></div>
      <details class="vs-manim-json" ${sceneUsesManim(s) ? "open" : ""}><summary>${L("Manim animation scoreboard (JSON)", "Manim 动画分镜（JSON）")}</summary><textarea class="vs-textarea" data-field="manim" spellcheck="false" placeholder="${L("Leave empty to use generated video. For Manim, paste a {title, theme, beats:[…]} scoreboard.", "使用生成视频时留空；使用 Manim 时填写 {title, theme, beats:[…]} 动画分镜。")}">${s.manim ? esc(JSON.stringify(s.manim, null, 2)) : ""}</textarea><div class="vs-hint">${L("Kinds: title, formula, steps, character, evolution, glyph_evolution, word, plot, compare, bullets, timeline, flow. Video Agent can draft this for you; formulas use LaTeX. glyph_evolution writes each stage independently and accepts bundled images oracle-yi, seal-yi, slip-yi.", "可用类型：title、formula、steps、character、evolution、glyph_evolution、word、plot、compare、bullets、timeline、flow。可让视频智能体帮你写；公式使用 LaTeX。glyph_evolution 会逐阶段独立书写，并支持内置字形图 oracle-yi、seal-yi、slip-yi。")}</div></details>
      <details class="vs-manim-json vs-html-json" ${sceneUsesHtml(s) ? "open" : ""}><summary>${L("HTML/CSS/GSAP motion scoreboard (JSON)", "HTML/CSS/GSAP 动效分镜（JSON）")}</summary><textarea class="vs-textarea" data-field="html" spellcheck="false" placeholder="${L("For HTML scenes: {title, beats:[…]}. Kinds: kinetic, cards, stats, steps, compare, bars, timeline, quote, bullets, title, or a sole custom_html beat.", "使用 HTML 时填写 {title, beats:[…]}。类型：kinetic、cards、stats、steps、compare、bars、timeline、quote、bullets、title，或仅一个 custom_html 动画。")}">${s.html ? esc(JSON.stringify(s.html, null, 2)) : ""}</textarea><div class="vs-hint">${L("All scenes share the top-level design system. Custom HTML must run offline and expose window.__timeline with .seek(seconds); network requests are blocked.", "所有镜头共用顶层设计系统。自定义 HTML 必须离线运行，并暴露带 .seek(seconds) 的 window.__timeline；网络请求会被拦截。")}</div></details>
      <div class="vs-field"><label>${L("Dialogue lines · one per line, format [cast_id] text", "台词 · 每行一句，格式 [cast_id] 文本")}</label><textarea class="vs-textarea" data-field="lines">${esc((s.lines || []).map(l => `[${l.cast_id}] ${l.text}`).join("\n"))}</textarea><div class="vs-hint">${L("Cast IDs:", "角色 ID：")} ${esc(castIds)}</div></div>
      <div class="vs-grid-2"><div class="vs-field"><label>${L("On-screen text / graphic label", "屏幕文字 / 图形标注")}</label><input class="vs-input" data-field="on_screen_text" value="${escAttr(s.on_screen_text || "")}"></div><div class="vs-field"><label>${L("Audio cue", "音效提示")}</label><select class="vs-select" data-field="audio_cue"><option value="">${L("None", "无")}</option><option value="soft_chime" ${s.audio_cue === "soft_chime" ? "selected" : ""}>soft_chime</option><option value="marker_scribble" ${s.audio_cue === "marker_scribble" ? "selected" : ""}>marker_scribble</option></select></div></div>
      <div class="vs-field"><label>${L("Visual prompt", "视觉提示")}</label><textarea class="vs-textarea" data-field="visual_prompt" style="min-height:50px">${esc(s.visual_prompt || "")}</textarea></div>
      <div class="vs-field"><label>${L("Static hero still prompt (H3 Still Lookbook, single opening frame)", "静态主画面提示词（H3 Still Lookbook，单帧开场画面）")}</label><textarea class="vs-textarea" data-field="image_prompt" style="min-height:60px" placeholder="${L("Cast identity, wardrobe, setting/props, pose, composition/lens, lighting, palette. One clean frame, no text/collage.", "角色身份、服装、场景道具、姿态、构图/镜头、光线、配色。单帧干净画面，不要文字或拼贴。")}">${esc(s.image_prompt || s.visual_prompt || "")}</textarea></div>
      <div class="vs-field"><label>${L("H3 anchor mode for the confirmed still", "已确认主画面的 H3 锚定模式")}</label><select class="vs-select" data-field="h3_anchor_mode"><option value="first_frame" ${s.h3_anchor_mode !== "reference" ? "selected" : ""}>${L("First frame at t=0 · most faithful (default)", "首帧锚定 · 最忠实（默认）")}</option><option value="reference" ${s.h3_anchor_mode === "reference" ? "selected" : ""}>${L("Reference image · camera may open from another angle", "参考图模式 · 可按分镜从其他角度开场")}</option></select></div>
      <details class="vs-manim-json vs-h3-json" ${s.h3_shot ? "open" : ""}><summary>${L("Structured H3 shot plan (JSON): action beats, camera, lighting, ambient motion", "结构化 H3 分镜规划（JSON）：动作节拍、摄影机、光线、环境微动")}</summary><textarea class="vs-textarea" data-field="h3_shot" spellcheck="false" placeholder="${L("Example: {\"subject\":\"…\",\"opening_state\":\"…\",\"action_beats\":[{\"at_sec\":0.0,\"action\":\"…\"}],\"camera\":{\"movement\":\"one slow push-in\",\"lens\":\"50mm\"},\"lighting\":\"…\",\"environment_motion\":\"…\",\"style\":\"photorealistic cinematic\",\"continuity\":\"…\",\"avoid\":[\"text overlays\"]}", "例如：{\"subject\":\"…\",\"opening_state\":\"…\",\"action_beats\":[{\"at_sec\":0.0,\"action\":\"…\"}],\"camera\":{\"movement\":\"缓慢推近\",\"lens\":\"50mm\"},\"lighting\":\"…\",\"environment_motion\":\"…\",\"style\":\"写实电影感\",\"continuity\":\"…\",\"avoid\":[\"字幕\"]}")}">${s.h3_shot ? esc(JSON.stringify(s.h3_shot, null, 2)) : ""}</textarea><div class="vs-hint">${L("The backend composes this into the final paid H3 prompt and adds anchor rules automatically. Keep 1–1.5 primary actions per beat, 2–4 beats per clip, one main camera move; split shots longer than 15s.", "后端会据此合成最终付费 H3 提示词并自动追加锚定规则。每个节拍 1–1.5 个主要动作、每段 2–4 个节拍、一个主要运镜；超过 15 秒请拆成多个镜头。")}</div></details>
      <div class="vs-field"><label>${L("Video prompt", "视频提示词")}</label><textarea class="vs-textarea" data-field="video_prompt" style="min-height:60px">${esc(s.video_prompt || "")}</textarea></div>
      <div class="vs-field"><label>${L("Teaching / accuracy note", "教学与事实核对备注")}</label><input class="vs-input" data-field="teaching_note" value="${escAttr(s.teaching_note || "")}"></div>
    </div>`).join("");
    const dsEdit = plan.design_system || {};
    const body = `<div class="vs-grid-2"><div class="vs-field"><label>${L("Plan title", "方案标题")}</label><input class="vs-input" id="peTitle" value="${escAttr(plan.title || "")}"></div><div class="vs-field"><label>${L("Music direction", "音乐方向")}</label><input class="vs-input" id="peMusic" value="${escAttr(plan.music?.direction || "")}"></div></div>
      <div class="vs-grid-2"><div class="vs-field"><label>${L("Shared design system preset", "统一设计系统预设")}</label><select class="vs-select" id="peDesignPreset">${[["paper", L("Paper & Ink · editorial, warm", "纸墨 · 编辑感")], ["midnight", L("Midnight Lab · deep navy", "午夜实验室 · 深海蓝")], ["chalk", L("Chalkboard · forest green", "绿黑板 · 墨绿")], ["ocean", L("Ocean Glass · teal", "海洋玻璃 · 青蓝")]].map(([v, l]) => `<option value="${v}" ${(dsEdit.preset || "paper") === v ? "selected" : ""}>${l}</option>`).join("")}</select></div><div class="vs-field"><label>${L("Typography family", "字体风格")}</label><select class="vs-select" id="peDesignFont">${[["sans", L("Modern sans", "现代无衬线")], ["serif", L("Classic serif", "经典衬线")], ["kai", L("Kai / handwritten", "楷体 / 手写感")]].map(([v, l]) => `<option value="${v}" ${(dsEdit.font || "sans") === v ? "selected" : ""}>${l}</option>`).join("")}</select></div></div>
      <div class="vs-field"><label>${L("Logline", "一句话梗概")}</label><input class="vs-input" id="peLogline" value="${escAttr(plan.logline || "")}"></div>
      <div class="vs-grid-2"><div class="vs-field"><label>${L("Assumptions (one per line)", "前提假设（每行一条）")}</label><textarea class="vs-textarea" id="peAssumptions">${esc((plan.assumptions || []).join("\n"))}</textarea></div><div class="vs-field"><label>${L("Unresolved questions (one per line)", "待确认问题（每行一条）")}</label><textarea class="vs-textarea" id="peQuestions">${esc((plan.unresolved_questions || []).join("\n"))}</textarea></div></div>
      <div class="vs-section-title" style="margin-top:4px">${L("Scenes", "分镜")}</div>${scenes}`;
    return modalShell("wide", L("Edit storyboard", "编辑分镜与方案"), L("Changes here stay drafts until you approve the plan. Paid generation never starts from this dialog.", "这里的修改只更新草案，直到你批准方案；此窗口不会启动任何付费生成。"),
      body, `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="plan-editor-submit">${L("Save plan draft", "保存方案草案")}</button>`);
  }
  function manimDimensions(width, height, quality) {
    let w = Math.max(64, Number(width) || 1920), h = Math.max(64, Number(height) || 1080);
    if (quality === "draft") {
      const longEdge = Number(manimRuntime().draft_long_edge || 1280);
      const scale = Math.min(1, longEdge / Math.max(w, h));
      w = Math.round(w * scale); h = Math.round(h * scale);
    }
    return [Math.max(64, Math.floor(w / 2) * 2), Math.max(64, Math.floor(h / 2) * 2)];
  }
  function modalManimProposal(m) {
    const scene = findScene(m.sceneId); if (!scene) return "";
    const rt = manimRuntime(); const available = rt.available !== false;
    const spec = scene.manim && typeof scene.manim === "object" ? scene.manim : {};
    const beats = Array.isArray(spec.beats) ? spec.beats : [];
    const fmt = S.project.format || {}; const quality = m.quality === "draft" ? "draft" : "standard";
    const draftDims = manimDimensions(fmt.width, fmt.height, "draft");
    const stdDims = manimDimensions(fmt.width, fmt.height, "standard");
    const themeIds = (rt.themes || []).map(t => t.id || t);
    const themes = themeIds.length ? themeIds : ["midnight", "paper", "chalk", "ocean"];
    const currentTheme = themes.includes(spec.theme) ? spec.theme : "midnight";
    const themeOpts = themes.map(id => `<option value="${esc(id)}" ${id === currentTheme ? "selected" : ""}>${esc(manimThemeLabel(id))}</option>`).join("");
    const mr = scene.manim_render || {}; const asset = mr.asset_id ? findAsset(mr.asset_id) : null;
    const rows = beats.map((b, i) => `<div class="vs-manim-beat-row"><span class="vs-badge">${i + 1} · ${esc(manimKindLabel(b.kind))}</span><span>${esc(manimBeatPreview(b) || "—")}</span></div>`).join("");
    const setup = available ? "" : `<div class="vs-card warn" style="margin-top:9px"><b class="vs-small">${L("Local Manim needs a one-time setup", "本地 Manim 需要先完成一次安装配置")}</b><div class="vs-small" style="margin-top:4px;line-height:1.55">${esc(rt.install_hint || "")}</div></div>`;
    const body = `<div class="vs-row between"><div class="vs-row"><span class="vs-badge">${L("Scene", "镜头")} ${esc(scene.index)}</span><b>${esc(scene.title || "")}</b></div><span class="vs-badge green">${L("local · free", "本地 · 免费")}</span></div>
      ${setup}
      ${!beats.length ? `<div class="vs-card warn" style="margin-top:9px"><b class="vs-small">${L("No Manim scoreboard yet", "还没有 Manim 动画分镜")}</b><div class="vs-small" style="margin-top:4px">${L("Use Edit storyboard to switch this scene to Generated video, or ask Video Agent to author a formula/character/word/timeline scoreboard.", "可在“编辑分镜”中切回生成视频，或让视频智能体为该镜头编写公式、字形、词源或时间线动画分镜。")}</div></div>` : `<div class="vs-manim-modal-label">${L("What will be animated", "将呈现的动画")} · ${esc(beats.length)} ${L("beats", "个动画")}</div><div class="vs-manim-beat-list">${rows}</div>`}
      ${asset ? `<div class="vs-manim-modal-label">${L("Current Manim render", "当前 Manim 渲染")}</div><div class="vs-keyframe-preview vs-manim-preview" style="max-width:520px"><video controls preload="metadata" playsinline src="${esc(asset.url)}"></video></div>` : ""}
      <div class="vs-grid-2" style="margin-top:10px">
        <div class="vs-field"><label>${L("Visual theme", "画面主题")}</label><select class="vs-select" id="mmTheme">${themeOpts}</select></div>
        <div class="vs-field"><label>${L("Render quality (both free)", "渲染画质（均免费）")}</label><select class="vs-select" id="mmQuality">
          <option value="standard" ${quality === "standard" ? "selected" : ""}>${L("Standard", "标准")} · ${stdDims[0]}×${stdDims[1]} @ ${esc(fmt.fps || 30)}fps</option>
          <option value="draft" ${quality === "draft" ? "selected" : ""}>${L("Draft", "草稿")} · ${draftDims[0]}×${draftDims[1]} @ ${esc(fmt.fps || 30)}fps</option>
        </select><div class="vs-hint">${L("Standard matches the project Format Lock. Draft is quicker to review; both render crisp vector output locally.", "标准画质与项目格式锁定一致；草稿适合快速检查。两者都在本地输出清晰矢量画面。")}</div></div>
      </div>
      <div class="vs-card flat vs-small vs-muted" style="margin-top:10px;line-height:1.55">${L("Approving creates a free local Manim render at the scene duration. It replaces this scene's video-track clip on success; narration, music and other scenes stay untouched. No MiniMax video/image request is made and no API credit is charged. The old clip remains in Media and Versions.", "批准后会在本地按镜头时长免费渲染 Manim，并替换该镜头的视频轨片段；配音、音乐与其他镜头不受影响。不会调用 MiniMax 视频/图像模型，也不产生 API 费用。旧片段仍保留在素材库与历史版本中。")}</div>`;
    return modalShell("wide", L("Render Manim vector animation · Free", "渲染 Manim 矢量动画 · 免费"), L("Crisp typography, formulas and diagrams rendered locally — no paid model call.", "本地渲染公式、字形与图示，画面清晰，不调用付费模型。"),
      body, `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="manim-proposal-submit" data-scene="${esc(scene.id)}" ${available && beats.length ? "" : "disabled"}>${icon("spark")}${L("Create free Manim review card", "创建免费 Manim 卡片")}</button>`);
  }
  function videoModalDefaults(scene, rerun, region) {
    const prev = rerun && scene?.generation ? scene.generation : null;
    const caps = capsFor(region);
    const cfg = S.project.settings || {};
    let model = prev?.model || cfg.video_model || Object.keys(caps?.video || {})[0];
    if (!caps?.video?.[model]) model = Object.keys(caps?.video || {})[0];
    let res = prev?.resolution || cfg.video_resolution || Object.keys(caps?.video?.[model]?.resolutions || {})[0];
    if (!caps?.video?.[model]?.resolutions?.[res]) res = Object.keys(caps?.video?.[model]?.resolutions || {})[0];
    const durationDefault = Math.max(4, Math.min(15, prev?.duration || Math.round(Number(scene?.duration_sec) || 5)));
    const lb = (S.lookbook?.scenes || []).find(x => x.scene_id === scene?.id);
    return { model, res, duration: durationDefault,
      ratio: prev?.ratio || (S.project.format?.width >= S.project.format?.height ? "16:9" : "9:16"),
      prompt: prev?.base_prompt || lb?.h3_base_preview || scene?.video_prompt || scene?.visual_prompt || "",
      prompt_expansion: prev?.prompt_expansion || cfg.prompt_expansion || "balanced",
      include_cast_refs: prev?.include_cast_refs !== undefined ? prev.include_cast_refs : true,
      generate_audio: !!prev?.generate_audio,
      use_continuity: true };
  }
  function modalHtmlProposal(m) {
    const s = findScene(m.sceneId); if (!s) return "";
    const beats = s.html?.beats || [], rr = S.boot?.html_runtime || {};
    const kinds = beats.map(b => `<span class="vs-chip">${esc(htmlKindLabel(b.kind))} · ${esc(String(b.heading || b.text || b.kicker || "").slice(0, 28))}</span>`).join("");
    const ds = S.project.plan?.design_system || {};
    return modalShell("", L("HTML / CSS / GSAP motion · free local render", "HTML / CSS / GSAP 动效 · 免费本地渲染"), L("Rendered offline by Playwright Chromium with GSAP. No MiniMax video, image or keyframe request is made.", "由 Playwright Chromium + GSAP 离线渲染；不会请求 MiniMax 视频、图像或关键帧，也不产生 API 费用。"),
      beats.length ? `<div class="vs-small vs-muted" style="line-height:1.55">${esc(s.title || "")} · ${esc(beats.length)} ${L("beats", "个动画")}</div><div class="vs-row" style="gap:5px;margin-top:8px">${kinds}</div>
        <div class="vs-theme-strip" style="margin-top:12px"><span>${L("Shared design system", "统一设计系统")}</span><b>${esc(manimThemeLabel(ds.preset || "paper"))}</b><small>${L("This HTML scene uses the same palette and typography as the project's Manim scenes.", "此 HTML 镜头与本项目 Manim 镜头使用相同的调色板与字体风格。")}</small></div>
        <div class="vs-field" style="margin-top:12px"><label>${L("Render quality", "渲染质量")}</label><select class="vs-select" id="htmlQuality"><option value="standard">${L("Standard · project size", "标准 · 项目画布")}${(() => { const f = S.project.format || {}; const band = captionBandPct(); return ` · ${esc(f.width || 1920)}×${Math.round((f.height || 1080) * (100 - band) / 100)}`; })()}</option><option value="draft">${L("Draft · faster review", "草稿 · 快速预览")}</option></select></div>
        <div class="vs-hint" style="margin-top:8px">${rr.available === false ? esc(rr.install_hint || L("HTML renderer needs setup.", "HTML 渲染器需要安装。")) : L("Approving creates a zero-cost card in Video Agent. Click its Approve button to start the local render.", "确认后会在视频智能体中创建零费用卡片；点击卡片上的“批准并免费渲染”才会开始本地渲染。")}</div>`
      : `<div class="vs-card warn">${L("This scene has no HTML beats yet. Edit the storyboard or ask Video Agent to plan HTML/CSS/GSAP beats (kinetic, cards, stats, steps, bars, timeline, compare, quote, bullets) or a custom sandboxed HTML page.", "此镜头还没有 HTML 动效分镜。请编辑分镜，或让视频智能体规划 HTML/CSS/GSAP 动效（动态字、卡片、数据、步骤、图表、时间线、对比、引言、要点）或自定义沙盒 HTML 页面。")}</div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button>${beats.length ? `<button type="button" class="vs-btn accent" data-action="html-proposal-submit" data-scene="${esc(s.id)}" ${rr.available === false ? "disabled" : ""}>${L("Create free HTML render card", "创建免费 HTML 渲染卡片")}</button>` : `<button type="button" class="vs-btn accent" data-action="edit-plan">${L("Edit storyboard", "编辑分镜")}</button>`}`);
  }
  function modalVideoProposal(m) {
    const scene = findScene(m.sceneId); if (!scene) return "";
    const region = m.region || S.project.region || "cn";
    const caps = capsFor(region); if (!caps) return "";
    const d = videoModalDefaults(scene, m.rerun, region);
    const model = (m.model && caps.video[m.model]) ? m.model : d.model;
    const mi = caps.video[model];
    const res = (m.resolution && mi.resolutions[m.resolution]) ? m.resolution : (mi.resolutions[d.res] ? d.res : Object.keys(mi.resolutions)[0]);
    const ratios = (caps.ratios || []).filter(r => r !== "adaptive");
    const ratio = m.ratio || (ratios.includes(d.ratio) ? d.ratio : ratios[0]);
    const dur = clamp(Number(m.duration ?? d.duration), mi.min_duration, mi.max_duration);
    const prompt = m.promptDraft !== undefined ? m.promptDraft : d.prompt;
    const canvasH = Number(S.project.format?.height || 1080);
    const tierH = { "480P": 480, "768P": 768, "1080P": 1080, "2K": 1440 }[res] || 0;
    const warnings = [];
    if (tierH && tierH < canvasH) warnings.push(L("Selected resolution is below the project canvas; the result will be upscaled and may look softer.", "所选分辨率低于项目画布，成片会被放大，可能显得偏软。"));
    if (ratio !== (S.project.format?.width >= S.project.format?.height ? "16:9" : "9:16")) warnings.push(L("Aspect ratio differs from the project canvas; it will be fitted or cropped on export.", "宽高比与项目画布不同，导出时会适配或裁切。"));
    if (scene.duration_sec > 15) warnings.push(L("This scene is longer than 15s; MiniMax generates one clip of at most 15s here. Split the rest into another shot.", "此镜头超过 15 秒；这里只能生成一段最长 15 秒的片段，其余需要另建片段。"));
    if (m.rerun) warnings.unshift(L("Rerun targets only this scene. Other scenes, voices, music and titles are not regenerated; the old take stays until you accept the new one.", "重做只针对这个镜头；其他镜头、配音、音乐、标题不会重新生成，旧 take 会保留到你采用新 take。"));
    const regionOpts = ["cn", "us"].map(id => { const r = regionInfo(id); return `<option value="${id}" ${id === region ? "selected" : ""}>${esc(regionLabel(id))}${r?.api_key?.configured ? "" : " · " + L("no key", "无密钥")}</option>`; }).join("");
    const modelOpts = Object.entries(caps.video).map(([id, info]) => `<option value="${esc(id)}" ${id === model ? "selected" : ""}>${esc(id)} · ${esc(info.label)}</option>`).join("");
    const resOpts = Object.entries(mi.resolutions).map(([id, price]) => `<option value="${esc(id)}" ${id === res ? "selected" : ""}>${esc(id)} · ${esc(caps.symbol)}${price}/${L("sec", "秒")}</option>`).join("");
    const ratioOpts = ratios.map(r => `<option value="${esc(r)}" ${r === ratio ? "selected" : ""}>${esc(r)}</option>`).join("");
    const previous = m.rerun && scene.generation;
    const hasPreviousGenerated = (S.project.plan?.scenes || []).some(x => Number(x.index || 0) < Number(scene.index || 0) && ((x.video_asset_ids || []).length > 0 || x.active_video_asset_id));
    const lb = (S.lookbook?.scenes || []).find(x => x.scene_id === scene.id);
    const gateOk = lb ? lb.status === "approved" : !!(scene.keyframe_status === "approved" && scene.keyframe_approved_asset_id);
    const anchorMode = scene.h3_anchor_mode === "reference" ? "reference" : "first_frame";
    const anchorLabel = anchorMode === "reference" ? L("Confirmed reference picture (not a locked opening frame)", "已确认参考图（不锁定首帧）") : L("Confirmed first frame at t=0", "已确认首帧（0 秒起始画面）");
    const canContinuity = anchorMode === "reference" && hasPreviousGenerated;
    const useContinuity = canContinuity && (m.use_continuity !== false);
    const gateHtml = gateOk
      ? `<div class="vs-lookbook-gate ok"><img src="${esc(lb?.approved_url || findAsset(scene.keyframe_approved_asset_id)?.url || "")}" alt=""><div><b>${L("Still Lookbook confirmed", "Still Lookbook 已确认")} · ${esc(anchorLabel)}</b><span>${L("The backend composes the final H3 prompt from the shot plan and appends the confirmed-picture anchor rules. Your text below is the shot description (motion, camera, lighting, continuity).", "后端会从分镜规划合成最终 H3 提示词，并追加已确认画面的锚定规则；下面可编辑的是镜头描述（动作、运镜、光线、连贯性）。")}</span></div></div>`
      : `<div class="vs-card warn"><b>${L("Still Lookbook gate — picture confirmation required", "Still Lookbook 门槛 · 需要先确认关键画面")}</b><div class="vs-small" style="margin:5px 0 8px">${L("No paid H3 video card can be created for this scene until a hero still is explicitly confirmed. Open Still Lookbook to generate, compare, refine or confirm the picture first. Nothing is charged by opening the Lookbook.", "此镜头必须先明确确认一张主画面，才能创建付费 H3 视频卡片。请先打开 Still Lookbook 生成、比较、微调或确认画面；打开 Lookbook 不产生费用。")}</div><button type="button" class="vs-btn accent sm" data-action="open-lookbook" data-scene="${esc(scene.id)}">${L("Open Still Lookbook", "打开 Still Lookbook")}</button></div>`;
    const body = `<div class="vs-row"><span class="vs-badge">${L("Scene", "镜头")} ${esc(scene.index)}</span><b>${esc(scene.title)}</b><span class="vs-small vs-muted">${fmtNum(scene.duration_sec, 1)}s · ${esc(scene.cast_ids?.map(id => findCast(id)?.name || id).join("、") || L("no cast", "无角色"))}</span></div>
      ${gateHtml}
      ${m.rerun && previous ? `<div class="vs-card flat vs-small vs-muted">${L("Previous take:", "上一次设置：")} ${esc(previous.model)} · ${esc(previous.resolution)} · ${esc(previous.duration)}s · ${esc(previous.ratio)}. ${L("Unchanged fields are copied from the previous generation.", "未修改的字段沿用上次生成设置。")}</div>` : ""}
      <div class="vs-grid-3">
        <div class="vs-field"><label>${L("Account / region", "账号 / 地区")}</label><select class="vs-select" id="vpRegion">${regionOpts}</select></div>
        <div class="vs-field"><label>${L("Video model", "视频模型")}</label><select class="vs-select" id="vpModel">${modelOpts}</select></div>
        <div class="vs-field"><label>${L("Resolution", "分辨率")}</label><select class="vs-select" id="vpResolution">${resOpts}</select></div>
      </div>
      <div class="vs-grid-3">
        <div class="vs-field"><label>${L("Duration (seconds)", "时长（秒）")}</label><input class="vs-input" id="vpDuration" type="number" min="${mi.min_duration}" max="${mi.max_duration}" step="1" value="${dur}"></div>
        <div class="vs-field"><label>${L("Aspect ratio", "宽高比")}</label><select class="vs-select" id="vpRatio">${ratioOpts}</select></div>
        <div class="vs-field"><label>${L("Prompt expansion", "提示词增强")}</label><select class="vs-select" id="vpExpansion" ${mi.prompt_expansion ? "" : "disabled"}><option value="balanced" ${d.prompt_expansion === "balanced" ? "selected" : ""}>balanced</option><option value="quality" ${d.prompt_expansion === "quality" ? "selected" : ""}>quality</option><option value="disabled" ${d.prompt_expansion === "disabled" ? "selected" : ""}>disabled</option></select><div class="vs-hint">${mi.prompt_expansion ? L("H3 Max supports prompt expansion.", "H3 Max 支持提示词增强。") : L("Only H3 Max models support this; ignored here.", "仅 H3 Max 系列支持，这里会忽略。")}</div></div>
      </div>
      <div class="vs-field"><label>${L("Shot description — final H3 prompt composed automatically", "镜头描述 · 最终 H3 提示词自动合成")}</label><textarea class="vs-textarea" id="vpPrompt" style="min-height:110px">${esc(prompt)}</textarea><div class="vs-hint">${L("Edit the structured motion description if needed. After approval the backend rebuilds the final prompt from the planned H3 shot and appends the confirmed-picture anchor rules, safety constraints and no-text rules automatically. Do not add subtitles or ask H3 to draw text.", "这里可编辑结构化运动描述。批准后，后端会按规划的 H3 分镜合成最终提示词，并自动追加已确认画面的锚定、安全约束与禁止文字规则；不要要求 H3 绘制汉字、公式、字幕或水印。")}</div></div>
      <div class="vs-row" style="gap:14px"><label class="vs-row" style="font-size:11px"><input type="checkbox" id="vpRefs" ${d.include_cast_refs ? "checked" : ""}> ${L("Attach cast reference photos", "附带角色参考照片")}</label><label class="vs-row" style="font-size:11px"><input type="checkbox" id="vpAudio" ${d.generate_audio ? "checked" : ""}> ${L("Ask H3 to generate its own audio", "让 H3 同时生成音频")}</label></div>
      <label class="vs-continuity-pick ${canContinuity ? "" : "disabled"}"><input type="checkbox" id="vpUseContinuity" ${useContinuity ? "checked" : ""} ${canContinuity ? "" : "disabled"}>
        <span><b>${L("Auto continuity from the previous part · DeepSeek Flash", "自动延续前序片段 · DeepSeek Flash")}</b><small>${canContinuity ? L("Before the card is created, Flash reviews frames from earlier generated scenes, selects up to 3 useful references, and appends them after the confirmed reference picture with a continuity note.", "创建卡片前，Flash 会复核前序已生成镜头，挑选最多 3 张有用的参考图，追加在已确认参考图之后，并补上连贯性说明。") : (anchorMode === "first_frame" ? L("First-frame anchor uses only the confirmed still. H3 accepts frame roles or reference roles, not both, so cast/continuity images are not mixed in this request. Switch to reference in Still Lookbook if you need them.", "首帧锚定只发送已确认主图。H3 同一次请求只能使用帧角色或参考图角色，不能混用，因此不附加角色/连贯参考图；如需这些参考，请在 Still Lookbook 切换为参考图模式。") : L("No earlier generated clip exists yet. Reference mode will attach the confirmed still (and cast photo references if enabled).", "还没有已生成的前序片段；参考图模式会附加已确认主图（以及启用的角色参考照片）。"))}</small></span>
      </label>
      ${warnings.length ? `<ul class="vs-warnings">${warnings.map(w => `<li>${esc(w)}</li>`).join("")}</ul>` : ""}
      <div class="vs-small vs-muted">${L("Creating this card is free. After you approve it in the Video Agent panel, the server submits exactly this request once. No automatic retry.", "创建卡片免费。在右侧视频智能体面板批准后，服务器才会按此请求提交一次，不会自动重试。")}</div>`;
    return modalShell("wide", m.rerun ? L("Rerun this scene", "重做这个镜头") : L("Generate a video shot", "生成视频镜头"),
      L("Choose model, resolution and parameters. Warnings on the card are shown again before approval.", "选择模型、分辨率与参数；批准卡片前会再次显示格式与分辨率提醒。"),
      body, `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="video-proposal-submit" data-scene="${esc(scene.id)}" data-rerun="${m.rerun ? "1" : "0"}" ${gateOk ? "" : "disabled"}>${L("Create review card", "创建待批准卡片")}</button>`);
  }
  function modalBatchUpgrade(m) {
    const p = S.project, scenes = (p.plan?.scenes || []).slice().sort((a, b) => Number(a.index || 0) - Number(b.index || 0));
    const region = m.region || p.region || "cn"; const caps = capsFor(region);
    if (!caps || !scenes.length) return "";
    const st = batchWorkflowState(); const cfg = p.settings || {};
    const targets = scenes.filter(s => !sceneIsFinal(s));
    if (!targets.length) return "";
    const previewModel = st.previewModel, previewRes = st.previewRes;
    const modelIds = Object.keys(caps.video || {}).filter(id => id !== previewModel || Object.keys(caps.video || {}).length === 1);
    const model = (m.model && modelIds.includes(m.model)) ? m.model
      : ((cfg.video_model && modelIds.includes(cfg.video_model)) ? cfg.video_model : (modelIds[0] || Object.keys(caps.video || {})[0]));
    const mi = caps.video?.[model] || {}; const resIds = Object.keys(mi.resolutions || {});
    const res = (m.resolution && mi.resolutions?.[m.resolution]) ? m.resolution
      : ((cfg.video_resolution && mi.resolutions?.[cfg.video_resolution]) ? cfg.video_resolution : (resIds[0] || ""));
    const sym = caps.symbol || "¥"; const audio = !!m.generate_audio;
    const rows = targets.map(s => {
      const dur = Math.min(15, Math.max(4, Number(s.generation?.duration || Math.round(Number(s.duration_sec) || 5))));
      const rate = Number(mi.resolutions?.[res] || 0);
      return { s, dur, rate, cost: rate * dur };
    });
    const total = rows.reduce((sum, r) => sum + r.cost, 0);
    const canvasH = Number(p.format?.height || 1080);
    const tierH = { "480P": 480, "768P": 768, "1080P": 1080, "2K": 1440 }[res] || 0;
    const warnings = [];
    if (tierH && tierH < canvasH) warnings.push(L("This resolution is below the project canvas; final output will be conformed (upscaled) and may look soft.", "此分辨率低于项目画布；最终输出会被放大适配，可能显得偏软。"));
    warnings.push(L(`Upgrade is a new full-price generation for the remaining ${targets.length} clips, not an upscale of the previews. Each upgraded clip replaces its preview as it succeeds; previews remain in Media and prior states remain in Versions.`, `升级是对剩余 ${targets.length} 个镜头重新生成，不是把预览放大。每个升级片段完成后替换对应预览；旧预览仍留在素材库，之前的状态可在历史版本恢复。`));
    const modelOpts = (modelIds.length ? modelIds : [model]).map(id => `<option value="${esc(id)}" ${id === model ? "selected" : ""}>${esc(id)} · ${esc(caps.video?.[id]?.label || "")}</option>`).join("");
    const resOpts = resIds.map(id => `<option value="${esc(id)}" ${id === res ? "selected" : ""}>${esc(id)} · ${esc(sym)}${esc(caps.video?.[model]?.resolutions?.[id])}/${L("sec", "秒")}</option>`).join("");
    const body = `<div class="vs-small vs-muted" style="line-height:1.55">${L("Current previews use", "当前预览使用")} <b>${esc(previewModel || "—")} ${esc(previewRes || "")}</b>. ${L("Choose the final model below. Every remaining clip reuses its approved key image as the first frame, its original shot prompt and its preview duration. Creating this card is free; the batch runs only after you approve it.", "在下面选择最终模型。每个剩余镜头都会沿用已批准关键图作为首帧、原始镜头提示词以及预览时长。创建卡片免费，批准后才会开始整批重做。")}</div>
      <div class="vs-grid-2">
        <div class="vs-field"><label>${L("Better video model", "更好的视频模型")}</label><select class="vs-select" id="buModel">${modelOpts}</select></div>
        <div class="vs-field"><label>${L("Resolution", "分辨率")}</label><select class="vs-select" id="buResolution">${resOpts}</select></div>
      </div>
      <label class="vs-row" style="font-size:11.5px"><input type="checkbox" id="buAudio" ${audio ? "checked" : ""}> ${L("Ask H3 to generate its own audio for each upgraded clip", "让 H3 为每个升级片段同时生成音频")}</label>
      <div class="vs-batch-upgrade-list">${rows.map(r => `<div class="vs-upgrade-row"><span><b>Scene ${esc(r.s.index)}</b> · ${esc(r.s.title || "")}</span><span>${r.dur}s</span><b>${esc(sym + r.cost.toFixed(2))}</b></div>`).join("")}</div>
      <div class="vs-upgrade-total"><span>${L("Estimated total for the upgrade", "升级预计合计")} · ${rows.length} ${L("clips", "个片段")}</span><b>${esc(sym + total.toFixed(2))}</b></div>
      <ul class="vs-warnings">${warnings.map(w => `<li>${esc(w)}</li>`).join("")}</ul>
      <div class="vs-small vs-muted">${L("No audio is generated unless the checkbox is ticked. The upgrade replaces previews only as each final clip succeeds; a failed item does not block the others.", "不勾选就不会生成自带音频。升级片段完成一个替换一个；单个失败不会阻塞其他镜头。")}</div>`;
    return modalShell("wide", L(`Upgrade remaining ${targets.length} clips with a better model`, `用更好模型升级剩余 ${targets.length} 个片段`),
      L("One approval reruns the remaining clips using their approved key images as the first frame.", "一次批准用已批准的关键图作为首帧重做剩余片段。"),
      body, `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="batch-upgrade-submit">${L("Create upgrade card", "创建升级卡片")}</button>`);
  }
  function modalImageProposal(m) {
    const scene = findScene(m.sceneId); if (!scene) return "";
    const region = S.project.region || "cn"; const caps = capsFor(region);
    const cfg = S.project.settings || {};
    const model = m.model && caps.image[m.model] ? m.model : (cfg.image_model in (caps.image || {}) ? cfg.image_model : Object.keys(caps.image || {})[0]);
    const body = `<div class="vs-row"><span class="vs-badge">${L("Keyframe / image", "关键帧 / 图片")}</span><b>${esc(scene.title)}</b></div>
      <div class="vs-grid-2"><div class="vs-field"><label>${L("Image model", "图像模型")}</label><select class="vs-select" id="ipModel">${Object.entries(caps.image || {}).map(([id, info]) => `<option value="${esc(id)}" ${id === model ? "selected" : ""}>${esc(id)} · ${esc(info.label)}</option>`).join("")}</select></div>
        <div class="vs-field"><label>${L("Area tier", "面积档位")}</label><select class="vs-select" id="ipArea"><option value="1K">1K · ${L("recommended draft", "推荐草稿")}</option><option value="2K">2K</option><option value="4K">4K</option></select></div></div>
      <div class="vs-field"><label>${L("Aspect ratio", "宽高比")}</label><select class="vs-select" id="ipRatio">${(caps.ratios || []).filter(r => r !== "adaptive").map(r => `<option value="${esc(r)}" ${r === (S.project.format?.width >= S.project.format?.height ? "16:9" : "9:16") ? "selected" : ""}>${esc(r)}</option>`).join("")}</select></div>
      <div class="vs-field"><label>${L("Image prompt", "图片提示词")}</label><textarea class="vs-textarea" id="ipPrompt" style="min-height:100px">${esc(scene.image_prompt || scene.visual_prompt || "")}</textarea></div>
      <div class="vs-small vs-muted">${L("Image pricing is token-billed and varies with prompt complexity; the review card shows a rough estimate. Image generation is synchronous and is never retried automatically after a timeout.", "图片按 token 计费，会随提示词长度变化；卡片显示粗略估算。图像生成是同步请求，超时后不会自动重试。")}</div>`;
    return modalShell("", L("Generate keyframe", "生成关键帧"), L("A cheap way to confirm look, framing and character consistency before video.", "在生成视频前，用较低成本确认画风、构图与角色一致性。"),
      body, `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="image-proposal-submit" data-scene="${esc(scene.id)}">${L("Create review card", "创建待批准卡片")}</button>`);
  }
  function modalMusicProposal(m) {
    const body = `<div class="vs-field"><label>${L("Style, mood and instrumentation", "风格、情绪与配器")}</label><textarea class="vs-textarea" id="mpPrompt" style="min-height:100px">${esc(S.project.plan?.music?.direction || "")}</textarea></div>
      <label class="vs-row" style="font-size:11.5px"><input type="checkbox" id="mpInstrumental" checked> ${L("Instrumental only", "只要纯音乐")}</label>
      <div class="vs-card warn"><div class="vs-small" style="line-height:1.6">${L("MiniMax's current docs say paid Music Generation is available only to existing paying accounts. If your account is not entitled, this card will fail without a usable track — upload a licensed track or use MiniMax Audio instead. Nothing is submitted until you approve the card.", "MiniMax 文档说明付费音乐生成仅对历史付费用户开放。若账号无权限，卡片会失败且不会得到可用音乐，请改为上传授权音乐或使用 MiniMax Audio。卡片被批准前不会提交任何请求。")}</div></div>`;
    return modalShell("", L("Generate music (legacy accounts)", "生成音乐（历史付费账号）"), L("A pending card will show the cost and policy warning before any request is sent.", "待批准卡片会先显示费用和政策提醒。"),
      body, `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="music-proposal-submit">${L("Create review card", "创建待批准卡片")}</button>`);
  }
  function balanceHtml(region) {
    const b = S._settingsBalances[region];
    if (!b) return `<span class="vs-muted">${L("Click “Check balance” to read the pay-as-you-go wallet. This needs a separate Admin Key; the inference key cannot access it.", "点击“查询余额”读取按量付费钱包。该接口需要单独的 Admin Key，推理密钥无法访问。")}</span>`;
    if (!b.ok) {
      return `<div><b style="font-size:11.5px">${L("Balance unavailable", "暂时无法查询余额")}</b><div style="margin-top:3px">${esc(b.error || "")}</div><div class="vs-small vs-muted" style="margin-top:4px">${L("The Admin API is an invite-only beta. Use the console link to view balance or recharge; no key was sent to the wrong region.", "Admin API 目前是邀请制测试。可用控制台链接查看余额或充值；没有把密钥发往错误地区。")}</div></div>`;
    }
    const x = b.balance || {};
    const sym = b.symbol || "";
    const line = (k, v) => `<div>${esc(k)}<b>${esc(sym)}${esc(v == null ? "—" : v)}</b></div>`;
    return `<div><div class="vs-row between"><span class="vs-small">${L("Available balance", "可用余额")}</span><span class="vs-badge green">${esc(x.currency || b.currency || "")}</span></div><b>${esc(sym)}${esc(x.available_amount ?? "—")}</b>
      <div class="vs-balance-grid">${line(L("Cash", "现金"), x.cash_balance)}${line(L("Vouchers", "代金券"), x.voucher_balance)}${line(L("Owed", "欠费"), x.owed_amount)}${line(L("Overdraft", "透支额度"), x.overdraft_limit)}</div>
      <div class="vs-small vs-muted" style="margin-top:5px">${L("Snapshot", "快照")}: ${x.balance_as_of ? esc(new Date(Number(x.balance_as_of) * 1000).toLocaleString()) : "—"} · ${L("excludes M Plan quotas and resource packs", "不含 M Plan 额度与资源包")}</div></div>`;
  }
  function modalSettings(m) {
    const regs = S.regions || S.boot?.regions || [];
    const cards = regs.map(r => {
      const api = r.api_key || {}, admin = r.admin_key || {};
      const apiSource = api.source === "env" ? L("loaded from .env", "从 .env 读取") : api.source === "runtime" ? L("entered this session", "本次会话输入") : L("not set", "未设置");
      const adminSource = admin.source === "env" ? L("loaded from .env", "从 .env 读取") : admin.source === "runtime" ? L("entered this session", "本次会话输入") : L("not set", "未设置");
      return `<div class="vs-region-card">
        <div class="vs-region-head"><div class="vs-region-flag">${r.id === "us" ? "US" : "CN"}</div><div style="flex:1"><b>${esc(regionLabel(r.id))}</b><small>${esc(r.base_url)} · ${r.id === "us" ? "USD $" : "CNY ¥"} · <a href="${esc(r.docs_url)}" target="_blank" rel="noopener" style="color:var(--emerald);text-decoration:none">${L("API docs ↗", "API 文档 ↗")}</a></small></div><span class="vs-badge ${api.configured ? "green" : "warn"}">${api.configured ? L("inference ready", "推理密钥就绪") : L("no inference key", "缺少推理密钥")}</span></div>
        <div class="vs-field"><label>${L("Inference API Key", "推理 API Key")} · ${esc(apiSource)}${api.hint ? " · " + esc(api.hint) : ""}</label>
          <div class="vs-key-row"><input class="vs-input" type="password" id="vsSetApi-${r.id}" autocomplete="off" spellcheck="false" placeholder="${api.configured ? L("Paste a new key to replace the saved one", "粘贴新密钥以替换已保存的密钥") : L("Paste your MiniMax API key", "粘贴 MiniMax API Key")}"><button type="button" class="vs-btn primary sm" data-action="save-api-key" data-region="${r.id}">${L("Save", "保存")}</button>${api.source === "runtime" ? `<button type="button" class="vs-btn sm ghost" data-action="use-env-api" data-region="${r.id}">${L("Use .env key", "使用 .env 密钥")}</button>` : ""}${api.configured ? `<button type="button" class="vs-btn sm ghost" data-action="clear-api-key" data-region="${r.id}">${L("Remove", "移除")}</button>` : ""}</div>
        </div>
        <div class="vs-field" style="margin-top:9px"><label>${L("Admin Key (optional, separate from inference)", "Admin Key（可选，与推理密钥分开）")} · ${esc(adminSource)}${admin.hint ? " · " + esc(admin.hint) : ""}</label>
          <div class="vs-key-row"><input class="vs-input" type="password" id="vsSetAdmin-${r.id}" autocomplete="off" spellcheck="false" placeholder="${L("Only for the balance endpoint (Admin API beta)", "仅用于余额接口（Admin API 测试）")}"><button type="button" class="vs-btn sm" data-action="save-admin-key" data-region="${r.id}">${L("Save Admin Key", "保存 Admin Key")}</button>${admin.configured ? `<button type="button" class="vs-btn sm ghost" data-action="clear-admin-key" data-region="${r.id}">${L("Remove", "移除")}</button>` : ""}</div>
          <div class="vs-hint" style="margin-top:4px">${L("A normal MiniMax API key cannot read balance. Admin API is invite-only beta and uses its own key type. Without it, use the console arrows below.", "普通 MiniMax API Key 无法查询余额。Admin API 是邀请制测试，并使用单独的密钥类型；没有它时，请用下方控制台链接。")}</div>
        </div>
        <div class="vs-balance-box" id="vsBalance-${r.id}">${balanceHtml(r.id)}</div>
        <div class="vs-row" style="margin-top:8px"><button type="button" class="vs-btn sm" data-action="check-balance" data-region="${r.id}">${L("Check balance", "查询余额")}</button><a class="vs-small" style="color:var(--emerald);text-decoration:none" href="${esc(r.keys_url)}" target="_blank" rel="noopener">${L("Get / manage API keys ↗", "获取 / 管理 API Key ↗")}</a><a class="vs-small" style="color:var(--emerald);text-decoration:none" href="${esc(r.recharge_url)}" target="_blank" rel="noopener">${L("Top up / recharge records ↗", "充值 / 充值记录 ↗")}</a><a class="vs-small" style="color:var(--text-2);text-decoration:none" href="${esc(r.video_docs_url || r.docs_url)}" target="_blank" rel="noopener">${L("Video V2 docs ↗", "视频 V2 文档 ↗")}</a></div>
      </div>`;
    }).join("");
    const ds = S.boot?.deepseek || {};
    const body = `<div class="vs-card flat vs-small vs-muted" style="line-height:1.6">${L("Keys are held server-side. Runtime entries last until the server stops; .env keys load automatically at startup. Keys never appear in project files, prompts, logs or exports. The two regions are completely separate — the Chinese platform uses api.minimax.cn and CNY, the international platform uses api.minimax.io and USD.", "密钥只保存在服务器端。界面输入的密钥在服务停止前有效；.env 密钥会在启动时自动读取。密钥不会出现在项目文件、提示词、日志或导出里。两个地区完全独立：中国版使用 api.minimax.cn 与人民币，国际版使用 api.minimax.io 与美元。")}</div>${cards}
      <div class="vs-card flat"><b class="vs-small">DeepSeek (planning & vision review)</b><div class="vs-small vs-muted" style="margin-top:4px">${ds.configured ? L("Configured in Kung Fu Whale Settings", "已在武鲸 Settings 中配置") + " · " + esc(ds.model || "") : L("Not configured. Add the DeepSeek API key in the main Kung Fu Whale Settings; MiniMax keys are not used for planning.", "尚未配置。请在武鲸主 Settings 添加 DeepSeek API Key；MiniMax 密钥不会用于策划。")}</div></div>`;
    return modalShell("wide", L("MiniMax keys & balance", "MiniMax 密钥与余额"), L("Both region keys can be configured at once. Each stays isolated and bills in its own currency.", "两个地区的密钥可同时配置，相互隔离，并分别按各自货币计费。"),
      body, `<button type="button" class="vs-btn" data-action="close-modal">${L("Done", "完成")}</button>`);
  }
  function modalTemplateEdit(m) {
    const t = m.template;
    const specText = JSON.stringify(t.spec || {}, null, 2);
    const versionCount = (t.all_versions || []).length;
    const versionsHtml = (t.all_versions || []).map(v => `<div class="vs-ver-row"><span class="vs-badge">v${v.version}</span><span class="vs-grow" title="${escAttr(v.note || "")}">${esc(fmtDate(v.created_at))} · ${esc(v.note || "")}</span>${!t.builtin && v.version !== t.latest_version ? `<button type="button" class="vs-btn sm" data-action="template-restore" data-id="${esc(t.id)}" data-version="${v.version}">${L("Restore", "恢复")}</button>` : ""}</div>`).join("");
    const readOnly = !!t.builtin;
    const body = `<div class="vs-grid-2">
        <div class="vs-field"><label>${L("Title (English)", "标题（英文）")}</label><input class="vs-input" id="teTitleEn" value="${escAttr((t.title && t.title.en) || "")}" ${readOnly ? "disabled" : ""}></div>
        <div class="vs-field"><label>${L("Title (Chinese)", "标题（中文）")}</label><input class="vs-input" id="teTitleZh" value="${escAttr((t.title && t.title.zh) || "")}" ${readOnly ? "disabled" : ""}></div>
      </div>
      <div class="vs-field"><label>${L("Description", "说明")}</label><textarea class="vs-textarea" id="teDescription" ${readOnly ? "disabled" : ""}>${esc(loc(t.description))}</textarea></div>
      <div class="vs-field"><label>${L("Change note (shown in version history)", "变更说明（会出现在版本历史）")}</label><input class="vs-input" id="teNote" placeholder="${L("e.g. Add a misconception-check scene and a pause before the worked example", "例如：新增易错点辨析，并在例题前加停顿")}" ${readOnly ? "disabled" : ""}></div>
      <div class="vs-field"><label>${L("Blueprint JSON", "蓝图 JSON")}</label><textarea class="vs-textarea vs-json-editor" id="teSpec" spellcheck="false" ${readOnly ? "readonly" : ""}>${esc(specText)}</textarea><div class="vs-hint">${L("Editable pieces include defaults, questions, outline, cast, prompt_guide, music and accuracy_checklist. Keep valid JSON; each save becomes a new immutable revision.", "可编辑 defaults、questions、outline、cast、prompt_guide、music 与 accuracy_checklist。必须是合法 JSON；每次保存都会生成不可变的新版本。")}</div></div>
      <div class="vs-section-title" style="margin-top:4px">${L("Version history", "版本历史")}<span class="vs-section-sub">${versionCount} ${L("revisions", "个版本")}</span></div>
      <div class="vs-card" style="max-height:150px;overflow:auto">${versionsHtml}</div>`;
    const foot = `<button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button>${readOnly ? `<button type="button" class="vs-btn accent" data-action="template-duplicate-edit" data-id="${esc(t.id)}">${L("Duplicate as my template", "复制为我的模板")}</button>` : `<button type="button" class="vs-btn primary" data-action="template-editor-save" data-id="${esc(t.id)}">${L("Save as new version", "保存为新版本")}</button>`}`;
    return modalShell("wide", readOnly ? L("Built-in blueprint", "内置模板蓝图") : L("Edit template", "编辑模板"), readOnly ? L("Built-in templates are read-only. Duplicate this blueprint to customize it; your copy starts at v1.", "内置模板只读。复制后即可自定义，你的副本从 v1 开始，可继续增补和恢复旧版。") : L("Enhance this template; previous versions are never deleted.", "随时增强此模板，旧版本会保留，可随时恢复。"),
      body, foot);
  }
  function modalFormat(m) {
    const p = S.project; const f = p.format || {};
    const pv = m.preview;
    const body = `<div class="vs-grid-3">
        <div class="vs-field"><label>${L("Canvas width (px)", "画布宽度（像素）")}</label><input class="vs-input" id="fmWidth" type="number" min="256" max="7680" step="2" value="${escAttr(m.width ?? f.width)}"></div>
        <div class="vs-field"><label>${L("Canvas height (px)", "画布高度（像素）")}</label><input class="vs-input" id="fmHeight" type="number" min="256" max="7680" step="2" value="${escAttr(m.height ?? f.height)}"></div>
        <div class="vs-field"><label>${L("Frame rate (fps)", "帧率（fps）")}</label><input class="vs-input" id="fmFps" type="number" min="1" max="60" step="1" value="${escAttr(m.fps ?? f.fps)}"></div>
      </div>
      <div class="vs-card notice vs-small">${L("Current Format Lock", "当前格式锁定")}: <b>${esc(f.width)}×${esc(f.height)} · ${esc(f.fps)} fps</b>. ${L("All elements — generated clips, photos, titles and exports — are conformed to this canvas. Changing it affects everything.", "所有元素（生成片段、照片、标题与导出）都按此画布适配。修改会影响整个项目。")}</div>
      ${pv ? `<div class="vs-card ${pv.warnings?.length ? "warn" : ""}"><b class="vs-small">${L("Impact preview", "影响预览")}</b><div class="vs-small vs-muted" style="margin-top:4px">${L("Affected timeline clips", "受影响时间线片段")}: ${esc(pv.affected_clips)} · ${L("low-resolution assets", "低分辨率素材")}: ${esc(pv.affected_assets)} · ${L("pending cards invalidated", "将失效的待批准卡片")}: ${esc(pv.pending_proposals)}</div>${(pv.warnings || []).map(w => `<div class="vs-small" style="margin-top:5px;line-height:1.55">⚠ ${esc(w)}</div>`).join("")}</div>` : `<div class="vs-small vs-muted">${L("Preview the impact before applying. Nothing changes until you confirm.", "应用前先预览影响；确认前不会改动任何内容。")}</div>`}`;
    const foot = `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn" data-action="format-preview">${L("Preview impact", "预览影响")}</button><button type="button" class="vs-btn primary" data-action="format-apply" ${pv ? "" : "disabled"}>${L("Apply format change", "应用格式修改")}</button>`;
    return modalShell("", L("Project Format Lock", "项目格式锁定"), L("Changing project format is a structural edit; a warning preview is required first.", "修改项目格式属于结构性编辑，必须先预览警告。"),
      body, foot);
  }
  function modalRegion(m) {
    const cur = m.region || S.project.region || "cn";
    const regs = S.regions || S.boot?.regions || [];
    const options = regs.map(r => `<label class="vs-region-card" style="display:flex;gap:10px;cursor:pointer;align-items:flex-start"><input type="radio" name="vsRegionPick" value="${r.id}" ${r.id === cur ? "checked" : ""} style="margin-top:3px"><div style="flex:1"><div class="vs-region-head" style="margin-bottom:4px"><b>${esc(regionLabel(r.id))}</b><span class="vs-badge ${r.api_key?.configured ? "green" : "warn"}">${r.api_key?.configured ? L("key ready", "密钥就绪") : L("no key", "未配置")}</span></div><div class="vs-small vs-muted">${esc(r.base_url)} · ${r.id === "us" ? "USD $" : "CNY ¥"}. ${L("All future generation uses this region's key and currency.", "之后所有生成都使用该地区的密钥与货币。")}</div></div></label>`).join("");
    return modalShell("narrow", L("Primary generation region", "主要生成地区"), L("Choose which MiniMax account this project uses. No silent cross-region fallback.", "选择此项目使用的 MiniMax 账号，不会自动跨地区回退。"),
      `<div class="vs-stack">${options}</div><div class="vs-card warn vs-small">${L("Changing region marks pending review cards stale and stops automatic use of the old account. Existing assets keep their provenance. Wait for running jobs first.", "切换地区会使待批准卡片失效，并停止使用旧账号。已有素材保留原地区标记。请先等待进行中的任务完成。")}</div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="region-apply">${L("Use selected region", "使用所选地区")}</button>`);
  }
  function modalPhoto(m) {
    const c = findCast(m.castId) || {};
    return modalShell("narrow", L("Add a character reference photo", "添加角色参考照片"), L("For stronger likeness only upload a real person's photo with their permission.", "为提升一致性，仅上传经本人同意的真人照片。"),
      `<div class="vs-card flat"><b>${esc(c.name || m.castId)}</b><div class="vs-small vs-muted" style="margin-top:3px">${L("Best results: one person facing the camera, bright even light, face clearly visible, at least 256 px on both sides. Avoid collages, heavy filters, sunglasses or tiny faces.", "最佳效果：单人正面、光线均匀、人脸清晰、两边至少 256 像素。避免拼图、重滤镜、墨镜或过小的人脸。")}</div></div>
      <div class="vs-field"><label>${L("Photo file (JPG / PNG / WEBP)", "照片文件（JPG / PNG / WEBP）")}</label><input class="vs-input" type="file" id="vsPhotoFile" accept=".jpg,.jpeg,.png,.webp,image/jpeg,image/png,image/webp"></div>
      <label class="vs-row" style="align-items:flex-start;font-size:11px;line-height:1.55"><input type="checkbox" id="vsPhotoConsent" style="margin-top:2px"> <span>${L("I confirm this is a real person whose photo may be used for this project, and I have their consent (or it is my own photo).", "我确认这是真人照片，已获得本人同意用于此项目（或这是本人照片）。")}</span></label>
      <div class="vs-small vs-muted">${L("The photo is stored locally in the project. It is only sent to the selected MiniMax region when a video request with cast references is approved.", "照片保存在本地项目；只有在你批准带角色参考的视频请求时，才会上传到所选 MiniMax 地区。")}</div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="photo-submit" data-cast="${esc(m.castId)}">${L("Upload & attach photo", "上传并绑定照片")}</button>`);
  }
  function modalTemplates(m) {
    return modalShell("wide", L("Template library", "模板库"), L("Reusable blueprints for new projects. Built-ins stay read-only; custom templates keep version history.", "用于新项目的可复用蓝图。内置模板只读；自定义模板保留版本历史。"),
      `<div class="vs-template-browser">${renderTemplates()}</div>`, `<button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button>`);
  }
  function modalTrash(m) {
    const trash = S.trash || S.boot?.trash || [];
    const rows = trash.map(t => `<div class="vs-trash-row">
      <div class="vs-trash-icon">${icon("film")}</div>
      <div class="vs-grow"><b>${esc(t.name || L("Untitled project", "未命名项目"))}</b>
        <span>${esc(t.topic || L("Project", "项目"))} · ${esc(t.scene_count || 0)} ${L("scenes", "镜")} · ${fmtNum(t.duration_sec, 0)}s · ${esc((t.region || "cn").toUpperCase())} · ${esc(fmtDate(t.deleted_at))}</span>
        <small>${L("Moved to Trash", "移入回收站")} · ${(Number(t.bytes || 0) / 1048576).toFixed(1)} MB</small>
      </div>
      <div class="vs-trash-actions"><button type="button" class="vs-btn sm accent" data-action="trash-restore" data-trash="${esc(t.trash_id)}">${icon("history")}${L("Restore", "恢复")}</button><button type="button" class="vs-btn sm danger" data-action="trash-delete" data-trash="${esc(t.trash_id)}">${L("Delete forever", "永久删除")}</button></div>
    </div>`).join("");
    return modalShell("wide", L("Trash", "回收站"), L("Deleted projects stay recoverable here — with all media, versions, chats and cards — until you permanently remove them.", "移入回收站的项目会完整保留媒体、版本、对话与卡片，直到你永久删除。"),
      `<div class="vs-trash-note">${icon("trash")}<span>${L("Deleting a project from the library moves it here first. Restoring returns it to the project list unchanged.", "从项目库删除会先移到回收站；恢复后项目会原样回到项目列表。")}</span></div>
      <div class="vs-trash-list">${rows || `<div class="vs-trash-empty">${icon("trash")}<b>${L("Trash is empty", "回收站是空的")}</b><span>${L("Projects you move to Trash will appear here.", "移到回收站的项目会出现在这里。")}</span></div>`}</div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button>${trash.length ? `<button type="button" class="vs-btn danger" data-action="trash-empty">${icon("trash")}${L("Empty Trash", "清空回收站")}</button>` : ""}`);
  }
  function modalAgentRename(m) {
    const s = agentSessions().find(x => x.id === m.sessionId);
    if (!s) return "";
    return modalShell("narrow", L("Rename chat", "重命名对话"), L("Useful names make history easy to scan.", "清晰的名字让历史记录更容易查找。"),
      `<div class="vs-field"><label>${L("Chat title", "对话标题")}</label><input class="vs-input" id="vsAgentRenameInput" maxlength="80" value="${escAttr(s.title || "")}"></div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="agent-rename-submit" data-session="${esc(s.id)}">${L("Save name", "保存名称")}</button>`);
  }
  function modalProjectRename(m) {
    return modalShell("narrow", L("Rename project", "重命名项目"), L("The new name appears in the library and export metadata. Plan, media and chats are unchanged.", "新名称会显示在项目库与导出元数据中；方案、媒体与对话不受影响。"),
      `<div class="vs-field"><label>${L("Project name", "项目名称")}</label><input class="vs-input" id="vsProjectRenameInput" maxlength="140" value="${escAttr(m.currentName || "")}"></div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="project-rename-submit" data-project="${esc(m.projectId || "")}">${esc(L("Save name", "保存名称"))}</button>`);
  }
  function modalConfirm(m) {
    return modalShell("narrow", m.title || L("Please confirm", "请确认"), "", `<div class="vs-small" style="line-height:1.65">${esc(m.message || "")}</div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn ${m.danger ? "danger" : "primary"}" data-action="confirm-yes">${esc(m.confirmLabel || L("Confirm", "确认"))}</button>`);
  }

  // ---------------------------------------------------------------------
  // Subtitles: script/ASR generation, bilingual cues, styling and live preview
  // ---------------------------------------------------------------------
  const SUB_FALLBACK_STYLE = { preset: "clean", font: "sans", bold: true, font_size: 46, color: "#FFFFFF", secondary_color: "#FFE08A", outline_color: "#0B1220", outline_width: 3, bg_color: "#000000", bg_opacity: 0.0, position: "bottom", align: "center", margin_pct: 7, max_width_pct: 86, line_height: 1.18, radius: 16, padding_x: 22, padding_y: 9 };
  function origLang(p = S.project) { return String(p?.brief?.language || p?.plan?.language || "zh").toLowerCase().startsWith("en") ? "en" : "zh"; }
  function subPresetMap() { return S.boot?.subtitle_presets || { clean: SUB_FALLBACK_STYLE }; }
  function subState() {
    const s = S.project?.subtitles || {};
    return { ...s, style: { ...SUB_FALLBACK_STYLE, ...(s.style || {}) }, cues: Array.isArray(s.cues) ? s.cues : [], language: s.language || origLang(), source: s.source || "script", enabled: !!s.enabled, burn_in: s.burn_in !== false };
  }
  function subLines(cue, language, orig = origLang()) {
    const t = cue?.texts || {}, other = orig === "zh" ? "en" : "zh";
    if (language === "bilingual") { const out = []; if (t[orig]) out.push([t[orig], false]); if (t[other]) out.push([t[other], true]); return out; }
    return t[language] ? [[t[language], false]] : [];
  }
  function rgbaHex(hex, alpha) {
    const m = /^#([0-9a-f]{2})([0-9a-f]{2})([0-9a-f]{2})$/i.exec(String(hex || ""));
    if (!m) return `rgba(0,0,0,${alpha})`;
    return `rgba(${parseInt(m[1], 16)},${parseInt(m[2], 16)},${parseInt(m[3], 16)},${alpha})`;
  }
  function subTextStyleCss(st, scalePct) {
    const px = Math.max(10, Math.round((Number(st.font_size) || 46) * scalePct));
    return `font-size:${px}px;line-height:${st.line_height || 1.18};text-shadow:0 0 ${Math.max(1, Math.round(st.outline_width || 0) * 0.45)}px ${escAttr(st.outline_color || "#000")},0 1px 2px rgba(0,0,0,.5);font-weight:${st.bold === false ? 500 : 800};font-family:'Microsoft YaHei','Segoe UI',sans-serif;`;
  }
  function subBlockInlineHtml(st, language, orig, sample) {
    const lines = subLines(sample, language, orig);
    if (!lines.length) lines.push([L("Subtitle preview — generate cues first.", "字幕预览——请先生成字幕。"), false]);
    const txt = lines.map(([text, sec]) => `<span class="vs-sub-line" style="color:${escAttr(sec ? st.secondary_color || "#FFE08A" : st.color || "#FFF")}">${esc(text)}</span>`).join("");
    const padX = Math.max(4, Math.round((Number(st.padding_x) || 22) * 0.55)), padY = Math.max(2, Math.round((Number(st.padding_y) || 9) * 0.55));
    const bg = rgbaHex(st.bg_color, clamp(Number(st.bg_opacity) || 0, 0, 1));
    return `<div class="vs-sub-block" style="${subTextStyleCss(st, 0.64)}max-width:${Number(st.max_width_pct) || 86}%;background:${bg};border-radius:${Math.round((Number(st.radius) || 16) * 0.6)}px;padding:${padY}px ${padX}px;text-align:${escAttr(st.align || "center")}">${txt}</div>`;
  }
  function subtitleStageHtml() {
    const sub = subState(); if (!sub.enabled || !S.project) return "";
    const cue = sub.cues.find(c => Number(c.start) <= S.playhead && S.playhead < Number(c.end)); if (!cue) return "";
    const lines = subLines(cue, sub.language, origLang()); if (!lines.length) return "";
    const st = sub.style, p = S.project, W = Number(p.format?.width) || 1920, H = Number(p.format?.height) || 1080;
    const vertical = H > W, ratio = (Number(st.font_size) || 46) * (vertical ? 1.06 / 1080 : 1 / 1920) * 100;
    const align = ["left", "center", "right"].includes(st.align) ? st.align : "center";
    const pos = ["top", "center", "bottom"].includes(st.position) ? st.position : "bottom";
    const margin = Number(st.margin_pct) || 7;
    const bg = rgbaHex(st.bg_color, clamp(Number(st.bg_opacity) || 0, 0, 1));
    const txt = lines.map(([text, sec]) => `<span class="vs-sub-line" style="color:${escAttr(sec ? st.secondary_color || "#FFE08A" : st.color || "#FFF")}">${esc(text)}</span>`).join("");
    const band = captionBandPct(), inBand = band > 0;
    return `<div class="vs-stage-subtitles ${inBand ? "in-band" : "pos-" + pos} align-${align}" style="font-size:${ratio.toFixed(3)}cqw;${inBand ? `height:${band}%;bottom:0;` : (pos === "center" ? "top:50%;transform:translateY(-50%);" : (pos === "top" ? `top:${margin}%;` : `bottom:${vertical ? Math.max(margin, 14) : margin}%;`))}--sub-font:${ratio.toFixed(3)}cqw">
      <div class="vs-sub-block" style="line-height:${Number(st.line_height) || 1.18};font-weight:${st.bold === false ? 500 : 800};max-width:${Number(st.max_width_pct) || 86}%;font-size:1em;background:${bg};border-radius:${(Number(st.radius) || 16) * 0.016}em;padding:${(Number(st.padding_y) || 9) * 0.018}em ${(Number(st.padding_x) || 22) * 0.02}em;-webkit-text-stroke:${((Number(st.outline_width) || 0) * 0.032).toFixed(3)}em ${escAttr(st.outline_color || "#000")};paint-order:stroke fill;text-shadow:0 .025em .05em rgba(0,0,0,.4);text-align:${align}">${txt}</div>
    </div>`;
  }
  function subtitleStyleFromDom() {
    const v = id => document.getElementById(id)?.value;
    const c = id => document.getElementById(id)?.checked;
    return { preset: v("subPreset") || "custom", font: v("subFont") || "sans", bold: !!c("subBold"), font_size: Number(v("subSize")) || 46,
      color: v("subColor") || "#FFFFFF", secondary_color: v("subSecondary") || "#FFE08A", outline_color: v("subOutline") || "#0B1220",
      outline_width: Number(v("subOutlineW")) || 0, bg_color: v("subBgColor") || "#000000", bg_opacity: (Number(v("subBgOpacity")) || 0) / 100,
      position: v("subPosition") || "bottom", align: v("subAlign") || "center", margin_pct: Number(v("subMargin")) || 7,
      max_width_pct: Number(v("subMaxWidth")) || 86, line_height: Number(v("subLineHeight")) || 1.18,
      radius: Number(v("subRadius")) || 16, padding_x: Number(v("subPaddingX")) || 22, padding_y: Number(v("subPaddingY")) || 9 };
  }
  function updateSubtitlePreviewFromDom() {
    const host = document.getElementById("vsSubPreview"); if (!host) return;
    const st = subtitleStyleFromDom(); const lang = document.getElementById("subLang")?.value || "zh";
    const first = subState().cues[0] || { texts: { zh: "字幕，让每一个字都被看见。", en: "Subtitles, so every word is seen." } };
    host.innerHTML = subBlockInlineHtml(st, lang, origLang(), first);
    host.style.justifyContent = st.align === "left" ? "flex-start" : st.align === "right" ? "flex-end" : "center";
    host.style.alignItems = st.position === "top" ? "flex-start" : st.position === "center" ? "center" : "flex-end";
    host.style.padding = st.position === "bottom" ? `10px 16px ${Math.max(12, st.margin_pct * 2.2)}px` : `10px 16px`;
  }
  function applySubtitlePreset(preset) {
    const st = subPresetMap()[preset]; if (!st) return;
    const set = (id, value) => { const e = document.getElementById(id); if (e) e.value = value; };
    set("subPreset", preset); set("subFont", st.font); set("subSize", st.font_size); set("subColor", st.color); set("subSecondary", st.secondary_color);
    set("subOutline", st.outline_color); set("subOutlineW", st.outline_width); set("subBgColor", st.bg_color); set("subBgOpacity", Math.round((st.bg_opacity || 0) * 100));
    set("subPosition", st.position); set("subAlign", st.align); set("subMargin", st.margin_pct); set("subMaxWidth", st.max_width_pct);
    set("subLineHeight", st.line_height); set("subRadius", st.radius); set("subPaddingX", st.padding_x); set("subPaddingY", st.padding_y);
    const bold = document.getElementById("subBold"); if (bold) bold.checked = st.bold !== false;
    document.querySelectorAll(".vs-sub-preset").forEach(b => b.classList.toggle("active", b.dataset.preset === preset));
    updateSubtitlePreviewFromDom();
  }
  function modalSubtitles(m) {
    const p = S.project; if (!p) return "";
    const sub = subState(), st = sub.style, presets = subPresetMap();
    const presetLabels = { clean: L("Clean", "清晰"), boxed: L("Dark box", "深色底框"), bold: L("Bold pop", "醒目亮色"), serif: L("Classic serif", "典雅宋体"), kai: L("Kai story", "楷体故事") };
    const presetBtns = Object.keys(presetLabels).filter(k => presets[k]).map(k => `<button type="button" class="vs-sub-preset ${st.preset === k ? "active" : ""}" data-action="subtitles-preset" data-preset="${k}">${esc(presetLabels[k])}</button>`).join("");
    const opt = (val, cur, label) => `<option value="${esc(val)}" ${val === cur ? "selected" : ""}>${esc(label)}</option>`;
    const cues = sub.cues;
    const cuesHtml = cues.map((c, i) => `<div class="vs-cue-row" data-cue-id="${esc(c.id)}" data-scene="${esc(c.scene_id || "")}" data-line="${esc(c.line_id || "")}" data-kind="${esc(c.kind || "script")}">
      <span class="vs-cue-num">${i + 1}</span><input type="number" step="0.01" min="0" data-cue-field="start" value="${Number(c.start).toFixed(2)}" title="${L("Start", "开始")}"><input type="number" step="0.01" min="0" data-cue-field="end" value="${Number(c.end).toFixed(2)}" title="${L("End", "结束")}">
      <textarea rows="2" data-cue-field="zh" placeholder="中文">${esc(c.texts.zh || "")}</textarea><textarea rows="2" data-cue-field="en" placeholder="English">${esc(c.texts.en || "")}</textarea></div>`).join("");
    const first = cues[0] || { texts: { zh: "字幕，让每一个字都被看见。", en: "Subtitles, so every word is seen." } };
    const sampleInner = subBlockInlineHtml(st, sub.language, origLang(), first);
    const sourceName = sub.source === "asr" ? L("Audio transcription", "音频语音识别") : L("Narration script", "旁白脚本");
    const busy = !!S.subBusy;
    return modalShell("wide vs-sub-modal", L("Subtitles", "字幕"), L("Generate, translate, edit and style captions; preview here and on the Timeline stage. Exports can burn them in and include SRT/VTT sidecars.", "生成、翻译、编辑并设置字幕样式；在此和剪辑舞台实时预览。导出时可烧录字幕并附带 SRT/VTT 文件。"),
      `<div class="vs-sub-top">
        <div class="vs-sub-gen">
          <div class="vs-kicker">${L("Generate automatically", "自动生成")}</div>
          <div class="vs-grid-3">
            <div class="vs-field"><label>${L("Source", "来源")}</label><select class="vs-select" id="subSource">${opt("script", sub.source, L("Narration script · free", "旁白脚本 · 免费"))}${opt("asr", sub.source, L("Transcribe audio · ASR", "转写音频 · 语音识别"))}</select></div>
            <div class="vs-field"><label>${L("Language", "语言")}</label><select class="vs-select" id="subLang">${opt("zh", sub.language, L("Chinese", "中文"))}${opt("en", sub.language, "English")}${opt("bilingual", sub.language, L("Bilingual · 中英双语", "中英双语"))}</select></div>
            <div class="vs-field"><label>&nbsp;</label><button type="button" class="vs-btn primary" data-action="subtitles-generate" ${busy ? "disabled" : ""}>${busy ? `<span class="vs-spinner"></span>${L("Generating…", "生成中…")}` : `CC · ${cues.length ? L("Regenerate subtitles", "重新生成字幕") : L("Generate subtitles", "自动生成字幕")}`}</button></div>
          </div>
          <div class="vs-hint">${L("Script mode is instant and free. Audio transcription sends the placed voice clips to ASR and may incur provider charges. English uses a small DeepSeek translation call; results are cached per cue.", "脚本模式即时且免费。音频转写会把已排入时间线的旁白发送给语音识别，可能产生第三方费用。英文由 DeepSeek 小额度翻译并逐句缓存。")}</div>
          ${sub.translation_error ? `<div class="vs-sub-warn">${L("Translation warning:", "翻译提醒：")} ${esc(sub.translation_error)}</div>` : ""}
          ${cues.length ? `<div class="vs-sub-meta">${esc(sourceName)} · ${cues.length} ${L("cues", "条")} · ${esc(sub.language === "bilingual" ? L("Bilingual", "中英双语") : sub.language === "zh" ? "中文" : "English")} · ${sub.enabled ? L("visible", "已显示") : L("hidden", "已隐藏")}${sub.burn_in ? " · " + L("burn-in on export", "导出时烧录") : ""}</div>` : `<div class="vs-sub-meta">${L("No subtitles yet. Generate from the script now — works even before voice generation.", "还没有字幕。可直接从旁白脚本生成——即使旁白尚未生成也可使用。")}</div>`}
        </div>
        <div class="vs-sub-preview-side"><div class="vs-kicker">${L("Live style preview", "样式实时预览")}</div><div class="vs-sub-preview" id="vsSubPreview" style="justify-content:center;align-items:flex-end;padding:10px 16px;">${sampleInner}</div><div class="vs-hint">${L("Preview uses your current form values. Click Apply style to save. Export rendering matches the selected position, colours and safe margins.", "预览使用当前表单值；点击“应用样式”保存。导出渲染会按所选位置、颜色与安全边距绘制。")}</div></div>
      </div>
      <div class="vs-sub-panel">
        <div class="vs-sub-panel-head"><div><b>${L("Style & safe area", "样式与安全区")}</b><span>${L("Presets are starting points; every value can be customised.", "预设只是起点，各项数值都可自定义。")}</span></div><div class="vs-row"><label class="vs-sub-check"><input type="checkbox" id="subEnabled" ${sub.enabled ? "checked" : ""}> ${L("Show on stage", "在舞台显示")}</label><label class="vs-sub-check"><input type="checkbox" id="subBurnIn" ${sub.burn_in ? "checked" : ""}> ${L("Burn into exports", "烧录进导出")}</label></div></div>
        <div class="vs-sub-presets">${presetBtns}<input type="hidden" id="subPreset" value="${escAttr(st.preset)}"></div>
        <div class="vs-sub-style-grid">
          <div class="vs-field"><label>${L("Font", "字体")}</label><select class="vs-select" id="subFont">${opt("sans", st.font, L("Modern sans", "现代黑体"))}${opt("heavy", st.font, L("Heavy / impact", "粗黑体"))}${opt("serif", st.font, L("Classic serif", "宋体"))}${opt("kai", st.font, L("Calligraphic kai", "楷体"))}</select></div>
          <div class="vs-field"><label>${L("Font size", "字号")} <output>${st.font_size}px</output></label><input type="range" id="subSize" min="26" max="84" step="1" value="${st.font_size}"></div>
          <div class="vs-field"><label>${L("Text colour", "文字颜色")}</label><input type="color" id="subColor" value="${escAttr(st.color)}"></div>
          <div class="vs-field"><label>${L("Translation colour", "译文颜色")}</label><input type="color" id="subSecondary" value="${escAttr(st.secondary_color)}"></div>
          <div class="vs-field"><label>${L("Outline colour", "描边颜色")}</label><input type="color" id="subOutline" value="${escAttr(st.outline_color)}"></div>
          <div class="vs-field"><label>${L("Outline", "描边粗细")} <output>${st.outline_width}px</output></label><input type="range" id="subOutlineW" min="0" max="8" step="0.5" value="${st.outline_width}"></div>
          <div class="vs-field"><label>${L("Box colour", "底框颜色")}</label><input type="color" id="subBgColor" value="${escAttr(st.bg_color)}"></div>
          <div class="vs-field"><label>${L("Box opacity", "底框不透明度")} <output>${Math.round((st.bg_opacity || 0) * 100)}%</output></label><input type="range" id="subBgOpacity" min="0" max="100" step="1" value="${Math.round((st.bg_opacity || 0) * 100)}"></div>
          <div class="vs-field"><label>${L("Position", "位置")}</label><select class="vs-select" id="subPosition">${opt("bottom", st.position, L("Bottom", "底部"))}${opt("center", st.position, L("Center", "居中"))}${opt("top", st.position, L("Top", "顶部"))}</select></div>
          <div class="vs-field"><label>${L("Alignment", "对齐")}</label><select class="vs-select" id="subAlign">${opt("center", st.align, L("Center", "居中"))}${opt("left", st.align, L("Left", "左对齐"))}${opt("right", st.align, L("Right", "右对齐"))}</select></div>
          <div class="vs-field"><label>${L("Safe margin", "安全边距")} <output>${st.margin_pct}%</output></label><input type="range" id="subMargin" min="2" max="24" step="0.5" value="${st.margin_pct}"></div>
          <div class="vs-field"><label>${L("Max width", "最大宽度")} <output>${st.max_width_pct}%</output></label><input type="range" id="subMaxWidth" min="50" max="96" step="1" value="${st.max_width_pct}"></div>
          <div class="vs-field"><label>${L("Line height", "行高")}</label><input type="number" class="vs-input" id="subLineHeight" min="1" max="1.8" step="0.02" value="${st.line_height}"></div>
          <div class="vs-field"><label>${L("Corner radius", "圆角")}</label><input type="number" class="vs-input" id="subRadius" min="0" max="60" step="1" value="${st.radius}"></div>
          <div class="vs-field"><label>${L("Horizontal padding", "水平内边距")}</label><input type="number" class="vs-input" id="subPaddingX" min="0" max="80" step="1" value="${st.padding_x}"></div>
          <div class="vs-field"><label>${L("Vertical padding", "垂直内边距")}</label><input type="number" class="vs-input" id="subPaddingY" min="0" max="60" step="1" value="${st.padding_y}"></div>
          <div class="vs-field"><label>${L("Weight", "字重")}</label><label class="vs-sub-check"><input type="checkbox" id="subBold" ${st.bold !== false ? "checked" : ""}> ${L("Bold", "加粗")}</label></div>
        </div>
        <div class="vs-row" style="margin-top:9px"><button type="button" class="vs-btn primary" data-action="subtitles-style-save">${L("Apply style & visibility", "应用样式与显示设置")}</button><span class="vs-hint">${L("Vertical exports automatically use ≥14% bottom safe margin and native portrait typography.", "竖屏导出会自动保留至少 14% 底部安全边距，并按竖屏排版。")}</span></div>
      </div>
      <details class="vs-cue-editor"><summary>${L("Edit cue text & timings", "编辑字幕文本与时间")} <span>${cues.length}</span></summary>
        ${cues.length ? `<div class="vs-cue-head"><span>#</span><span>${L("Start s", "开始 秒")}</span><span>${L("End s", "结束 秒")}</span><span>中文</span><span>English</span></div><div class="vs-cue-list">${cuesHtml}</div><div class="vs-row" style="margin-top:8px"><button type="button" class="vs-btn" data-action="subtitles-cues-save">${L("Save cue edits", "保存字幕文本与时间")}</button><span class="vs-hint">${L("Keep start < end. Captions are rendered from these values in stage preview and exports.", "请确保开始早于结束；舞台预览与导出都按这里的值渲染。")}</span></div>` : `<div class="vs-sub-meta">${L("Generate subtitles first to edit individual cues.", "请先生成字幕，再逐条编辑。")}</div>`}
      </details>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button>${cues.length ? `<button type="button" class="vs-btn ghost danger" data-action="subtitles-clear-open">${L("Clear subtitles", "清除字幕")}</button>` : ""}<button type="button" class="vs-btn accent" data-action="open-platforms">${L("Platform delivery →", "平台交付 →")}</button>`);
  }

  // ---------------------------------------------------------------------
  // Platform delivery modal
  // ---------------------------------------------------------------------
  function platformList() { return S.boot?.delivery_platforms || []; }
  function deliveryUrl(d, f) { return `/api/video/delivery-file?project_id=${encodeURIComponent(S.project?.id || "")}&delivery_id=${encodeURIComponent(d.id)}&name=${encodeURIComponent(f.name)}`; }
  function modalPlatforms(m) {
    const p = S.project; if (!p) return "";
    const plats = platformList(); const sub = subState();
    const selected = Array.isArray(m.selected) && m.selected.length ? m.selected : plats.map(x => x.id);
    const lang = m.language || sub.language || origLang();
    const cards = plats.map(pl => `<label class="vs-platform-card ${selected.includes(pl.id) ? "selected" : ""}" data-platform-card="${esc(pl.id)}">
      <input type="checkbox" id="pf_${esc(pl.id)}" ${selected.includes(pl.id) ? "checked" : ""}>
      <span class="vs-platform-icon">${pl.orientation === "vertical" ? "▯" : "▭"}</span>
      <span class="vs-grow"><b>${esc(S.lang === "zh" ? pl.label_zh : pl.label)}</b><span>${esc(pl.width)}×${esc(pl.height)} · ${esc(pl.aspect)} · ${esc(pl.fps)}fps</span></span>
      <span class="vs-badge ${pl.orientation === "vertical" ? "green" : ""}">${pl.orientation === "vertical" ? "9:16" : "16:9"}</span>
    </label>`).join("");
    const deliveries = (p.deliveries || []).slice(0, 12);
    const deliveryRows = deliveries.map(d => {
      const links = (d.files || []).filter(f => /\.(mp4|jpg|json|txt|srt|vtt|md)$/i.test(f.name)).map(f => {
        const isMain = f.name === d.mp4_name; const isCover = f.name === d.cover_name;
        if (!isMain && !isCover && !(f.name === "metadata.json" || f.name === "captions.bilingual.srt" || f.name === "captions.en.srt" || f.name === "captions.zh.srt")) return "";
        return `<a class="vs-dl-link" href="${deliveryUrl(d, f)}" target="_blank" rel="noopener" download>${isMain ? "MP4" : isCover ? L("Cover", "封面") : f.name === "metadata.json" ? L("Metadata", "元数据") : f.name.replace("captions.", "").toUpperCase()}</a>`;
      }).join("");
      return `<div class="vs-delivery-row"><span class="vs-badge ${d.status === "ready" ? "green" : "warn"}">${d.status === "ready" ? "READY" : "REVIEW"}</span><div class="vs-grow"><b>${esc(S.lang === "zh" ? d.label_zh : d.label)} <span>${esc(d.format?.aspect || "")} · ${esc(d.format?.width)}×${esc(d.format?.height)}</span></b><small>${esc(fmtDate(d.created_at))} · ${L("Subtitles", "字幕")} ${esc(d.subtitle_language)}${d.burned_subtitles ? " · " + L("burned in", "已烧录") : ""}${d.orientation === "vertical" ? ` · ${d.vertical_design?.native_manim_scenes || 0} ${L("native Manim", "段原生 Manim")}` : ""}</small><div class="vs-dl-links">${links}</div></div></div>`;
    }).join("") || `<div class="vs-sub-meta">${L("No platform packages yet. The 医 demo can be exported to all eight platforms with one click.", "还没有平台交付包。可一键为演示项目生成 8 个平台的交付包。")}</div>`;
    const warnNoSubs = !sub.cues.length ? `<div class="vs-platform-note warn">${L("No subtitles exist yet. Platform packages can still export, but captions will not be burned in and sidecar files will be empty. Generate subtitles first for caption-ready packages.", "尚未生成字幕。仍可导出平台包，但不会烧录字幕，SRT/VTT 也会为空。建议先生成字幕。")} <button type="button" class="vs-btn sm" data-action="open-subtitles">${L("Open subtitles", "打开字幕")}</button></div>` : (!sub.enabled || !sub.burn_in ? `<div class="vs-platform-note warn">${L("Subtitles exist but display or burn-in is disabled. Sidecars will still be included; the MP4 will not show captions.", "已有字幕，但舞台显示或导出烧录已关闭。仍会附带字幕文件，但视频不会显示字幕。")}</div>` : "");
    const busy = !!S.platformBusy;
    return modalShell("wide vs-platform-modal", L("Platform-ready delivery", "平台成片交付"), L("One click builds tailored packages for every selected platform: correct aspect, native vertical Manim, framed H3, loudness, captions, cover, metadata and a validation report.", "一键为所选平台生成定制交付包：正确画幅、原生竖屏 Manim、氛围画面适框、响度、字幕、封面、元数据与验证报告。"),
      `<div class="vs-platform-summary"><div><span class="vs-kicker">${L("NATIVE VERTICAL MASTER", "原生竖屏母版")}</span><b>${L("1080×1920 · Manim re-laid out in portrait", "1080×1920 · Manim 按竖屏重排")}</b><p>${L("Scenes 2–5 are re-rendered natively in portrait by Manim (free). The H3 hook is framed with a blurred cinematic backdrop so nothing important is cropped. A separate 1920×1080 master serves Bilibili and YouTube.", "第 2–5 段由 Manim 以竖屏原生重排并重新渲染（免费）；H3 钩子采用虚化背景电影感适框，不裁掉主体。另生成 1920×1080 横屏母版供 Bilibili 与 YouTube 使用。")}</p></div><div class="vs-platform-summary-tags"><span class="vs-badge green">H.264 High</span><span class="vs-badge green">AAC · 48 kHz</span><span class="vs-badge green">≈ -14 LUFS</span><span class="vs-badge">MP4 fast-start</span></div></div>
      <div class="vs-grid-2 vs-platform-controls"><div class="vs-field"><label>${L("Subtitle language for burned captions", "烧录字幕语言")}</label><select class="vs-select" id="platformLang"><option value="zh" ${lang === "zh" ? "selected" : ""}>中文</option><option value="en" ${lang === "en" ? "selected" : ""}>English</option><option value="bilingual" ${lang === "bilingual" ? "selected" : ""}>${L("Bilingual · 中英双语", "中英双语")}</option></select></div><div class="vs-field"><label>${L("Delivery package contains", "交付包内容")}</label><div class="vs-hint">${L("MP4 · SRT/VTT for 中文 / English / 双语 · cover.jpg · metadata.json + description.txt · validation.json + validation.md", "MP4 · 中文 / English / 双语 SRT/VTT · cover.jpg · metadata.json 与 description.txt · validation.json 与 validation.md")}</div></div></div>
      ${warnNoSubs}
      <div class="vs-platform-grid">${cards}</div>
      ${busy ? `<div class="vs-platform-busy"><span class="vs-spinner"></span><div><b>${L("Building platform packages…", "正在生成平台交付包…")}</b><span>${L("Rendering the landscape and native-vertical masters, burning captions, framing H3, normalising loudness and validating every package. This can take a few minutes; keep this page open.", "正在渲染横屏与原生竖屏母版、烧录字幕、为 H3 适框、归一化响度并验证每个交付包。可能需要几分钟，请保持此页面打开。")}</span></div></div>` : ""}
      <div class="vs-sub-panel"><div class="vs-sub-panel-head"><div><b>${L("Recent platform packages", "最近的平台交付包")}</b><span>${L("Files are saved locally in this project's deliveries folder; links open or download them.", "文件保存在本项目的 deliveries 文件夹；链接可打开或下载。")}</span></div></div><div class="vs-delivery-list">${deliveryRows}</div></div>`,
      `<button type="button" class="vs-btn" data-action="close-modal" ${busy ? "disabled" : ""}>${L("Close", "关闭")}</button><button type="button" class="vs-btn ghost" data-action="open-subtitles" ${busy ? "disabled" : ""}>${L("Subtitles & style", "字幕与样式")}</button><button type="button" class="vs-btn primary" data-action="platforms-export-submit" ${busy ? "disabled" : ""}>${busy ? `<span class="vs-spinner"></span>${L("Building packages…", "正在生成交付包…")}` : `${icon("download")}${L("Build selected platform packages", "生成所选平台交付包")}`}</button>`);
  }

  function modalAddCast(m) {
    const p = S.project; if (!p) return "";
    const scenes = p.plan?.scenes || [];
    const defaultVoice = (p.plan?.cast || []).find(c => c.voice_id)?.voice_id || "";
    const sceneChecks = scenes.map(sc => `<label class="vs-addcast-scene"><input type="checkbox" data-addcast-scene="${esc(sc.id)}" ${["manim", "html"].includes(String(sc.visual_mode || "").toLowerCase()) ? "" : "checked"}> <span><b>${esc(sc.title || sc.id)}</b><small>${esc(String(sc.visual_mode || "").toLowerCase() === "manim" ? L("Manim · free vector", "Manim · 免费矢量") : (String(sc.visual_mode || "").toLowerCase() === "html" ? L("HTML motion · free", "HTML 动效 · 免费") : L("H3 shot · on-camera character", "H3 镜头 · 出镜角色")))}</small></span></label>`).join("");
    const body = `<div class="vs-small vs-muted" style="line-height:1.55;margin-bottom:8px">${L("Define a new character here — no need to rewrite the whole Prompt. Give a stable name, role and visual description. The same definition is reused for every checked shot; you can also attach a reference photo afterward on the Cast & Voices card. Changing or adding a character invalidates the pre-production confirmation until you confirm again.", "可以直接在这里定义新角色，不必重写整个 Prompt。请写清稳定的角色名、定位和外观描述；勾选的镜头会共用同一设定，保存后还能在角色卡上添加参考照片。新增或修改角色后，开拍前确认会失效，需要你重新确认。")}</div>
      <div class="vs-grid-2"><div class="vs-field"><label>${L("Character name", "角色名")}</label><input class="vs-input" id="acName" maxlength="80" placeholder="${L("e.g. 小岚", "例如：小岚")}"></div><div class="vs-field"><label>${L("Role in the video", "角色定位")}</label><input class="vs-input" id="acRole" maxlength="120" placeholder="${L("e.g. 穿越到商代的医学史研究生", "例如：穿越到商代的医学史研究生")}"></div></div>
      <div class="vs-field"><label>${L("Consistent appearance & personality (required)", "稳定外貌与性格（必填）")}</label><textarea class="vs-textarea" id="acDesc" style="min-height:84px" placeholder="${L("e.g. 28-year-old woman, shoulder-length black hair, light beige trench coat, curious and calm; same face, hairstyle, outfit and accessories in every shot.", "例如：28 岁女性，齐肩黑发，浅米色风衣，神情好奇沉稳；每个镜头保持同样的脸型、发型、服装与配饰。")}"></textarea></div>
      <div class="vs-grid-2"><div class="vs-field"><label>${L("Voice", "声音")}</label><select class="vs-select" id="acVoice">${voiceOptions(defaultVoice)}</select></div><div class="vs-field"><label>${L("Voice delivery", "声音表演")}</label><input class="vs-input" id="acStyle" placeholder="${L("e.g. warm, clear, curious", "例如：清晰、沉静、带一点好奇")}"></div></div>
      <div class="vs-field"><label>${L("Include this character in which shots?", "这个角色出现在哪些镜头？")}</label><div class="vs-addcast-scenes">${sceneChecks || `<span class="vs-small vs-muted">${L("No scenes yet.", "暂无镜头。")}</span>`}</div><div class="vs-hint">${L("The character design is globally consistent across the video. For a deliberate change in one shot (age, costume, disguise…), use that scene's cast consistency exception later.", "角色设定默认全片一致；若某镜头故意需要年龄、服装、伪装等变化，再在该镜头设置 cast_consistency_exception。")}</div></div>`;
    return modalShell("", L("Add a character · Cast & Voices", "新增角色 · 角色与声音"), L("Define a reusable character; no paid action is triggered here.", "定义一个可复用的角色；这里不会触发生成或付费。"), body,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="add-cast-submit">${L("Add character", "添加角色")}</button>`);
  }
  function modalLookbook(m) {
    const lb = S.lookbook || { scenes: [] };
    const scenes = lb.scenes || [];
    const pendingBatch = (S.project?.proposals || []).some(x => x.status === "pending" && x.kind === "batch_keyframes");
    const cards = scenes.map(sc => {
      const sid = sc.scene_id;
      const statusBadge = sc.status === "approved" ? `<span class="vs-badge green">✓ ${L("Confirmed", "已确认")}</span>` : (sc.status === "awaiting_review" ? `<span class="vs-badge warn">${L("Awaiting confirmation", "待确认")}</span>` : `<span class="vs-badge">${L("No picture yet", "尚无关键画面")}</span>`);
      const remakeBadge = sc.needs_remake ? `<span class="vs-badge red">${L("Existing video needs remake", "现有视频需重做")}</span>` : "";
      const videoBadge = sc.has_final_video ? `<span class="vs-badge">${L("Video exists", "已有视频")}</span>` : "";
      const img = sc.current_url
        ? `<img class="vs-lookbook-current" src="${esc(sc.current_url)}" alt="${esc(L("Current key picture candidate", "当前关键画面候选"))}">`
        : `<div class="vs-lookbook-empty"><span class="vs-avatar">${icon("film")}</span><b>${L("No hero still yet", "还没有主画面")}</b><small>${L("Edit the static prompt, then create a still card. One hero still per scene by default.", "编辑静态提示词后创建生图卡片。每个镜头默认只生成一张主画面。")}</small></div>`;
      const candidates = (sc.candidates || []).length > 1
        ? `<div class="vs-lookbook-candidates"><span>${L("Candidates", "候选")}</span>${sc.candidates.map((cand, i) => `<button type="button" class="vs-lookbook-thumb ${cand.selected ? "selected" : ""}" data-action="lookbook-select" data-scene="${esc(sid)}" data-asset="${esc(cand.asset_id)}" title="${esc(L("Use candidate", "选用此候选"))} ${i + 1}"><img src="${esc(cand.url)}" alt=""><em>${i + 1}${cand.approved ? " ✓" : ""}</em>${cand.selected ? `<small>${L("selected", "当前")}</small>` : ""}</button>`).join("")}</div>` : "";
      const approveBtn = sc.status === "approved"
        ? `<button type="button" class="vs-btn sm green" disabled>✓ ${L("Confirmed for H3", "已确认为 H3 依据")}</button>`
        : `<button type="button" class="vs-btn sm primary" data-action="lookbook-approve" data-scene="${esc(sid)}" ${sc.current_asset_id ? "" : "disabled"}>✓ ${L("Confirm this picture", "确认这张画面")}</button>`;
      const anchorSel = `<div class="vs-field"><label>${L("How H3 uses the confirmed picture", "H3 如何使用已确认画面")}</label><select class="vs-select" data-lookbook-anchor="1" data-scene="${esc(sid)}"><option value="first_frame" ${sc.h3_anchor_mode !== "reference" ? "selected" : ""}>${L("First frame at t=0 · most faithful (default)", "首帧锚定 · 最忠实（默认）")}</option><option value="reference" ${sc.h3_anchor_mode === "reference" ? "selected" : ""}>${L("Reference image · camera may start from another angle", "参考图模式 · 可按分镜从其他角度开场")}</option></select></div>`;
      const videoAction = (sc.generation_model || sc.has_video) ? "scene-rerun" : "scene-video";
      const makeVideo = sc.status === "approved"
        ? `<button type="button" class="vs-btn sm ${sc.needs_remake ? "accent" : "primary"}" data-action="${videoAction}" data-scene="${esc(sid)}">${sc.needs_remake ? L("Create remake H3 card", "创建重做 H3 卡片") : L("Create H3 video card", "创建 H3 视频卡片")}</button>`
        : `<button type="button" class="vs-btn sm" disabled title="${escAttr(L("Confirm a picture first", "请先确认一张画面"))}">${L("Confirm a picture to unlock H3 video", "确认画面后解锁 H3 视频卡片")}</button>`;
      const shotWarning = sc.h3_shot_present ? "" : `<div class="vs-small vs-lookbook-shot-warning">${L("This plan has no structured h3_shot yet — the H3 preview falls back to the legacy prompt. Use Edit storyboard or ask Video Agent to add structured action beats, camera, lighting and continuity for best one-shot quality.", "此方案尚未填写结构化 h3_shot；H3 预览回退到旧版提示词。建议在“编辑分镜”或让 Video Agent 补充动作节拍、摄影机、光线与连贯性规划，以提高一次成片质量。")}</div>`;
      return `<section class="vs-lookbook-card ${m.sceneId === sid ? "focused" : ""}" data-lookbook-scene="${esc(sid)}">
        <div class="vs-lookbook-card-head"><span class="vs-scene-num">${String(sc.index || "").padStart(2, "0")}</span><div class="vs-grow"><b>${esc(sc.title || "")}</b><small>${fmtNum(sc.duration_sec, 1)}s · ${L("H3 live-action scene", "H3 实拍感镜头")}</small></div><div class="vs-lookbook-badges">${statusBadge}${remakeBadge}${videoBadge}</div></div>
        <div class="vs-lookbook-grid">
          <div class="vs-lookbook-visual">${img}${candidates}
            <div class="vs-lookbook-confirm-row">${approveBtn}</div>
            ${anchorSel}
            <div class="vs-lookbook-video-row">${makeVideo}${sc.approved_asset_id && sc.current_asset_id && sc.approved_asset_id !== sc.current_asset_id ? `<span class="vs-small vs-muted">${L("Confirmed picture differs from current candidate", "已确认画面与当前候选不同")}</span>` : ""}</div>
            ${sc.needs_remake ? `<div class="vs-lookbook-remake-note">${L("The confirmed picture changed after this video was generated. The old clip stays until you create and approve a new H3 card — no automatic charge.", "已确认的关键画面在此视频生成后发生了变化。旧片段会保留，直到你创建并批准新的 H3 卡片；不会自动扣费。")}</div>` : ""}
          </div>
          <div class="vs-lookbook-fields">
            <div class="vs-field"><label>${L("Static hero still prompt · one clean frame", "静态主画面提示词 · 单帧干净构图")}</label><textarea class="vs-textarea vs-lookbook-prompt" id="lbPrompt-${esc(sid)}" spellcheck="false">${esc(sc.image_prompt || "")}</textarea><div class="vs-hint">${L("Used for fresh stills. Describe one opening frame: cast identity, wardrobe, setting/props, pose, composition/lens, lighting, palette; no text, collage or motion verbs. Edits here are saved when you create a still card.", "用于生成新的静态主图。描述一个开场单帧：角色身份、服装、场景道具、姿态、构图/镜头、光线与配色；不要写文字、拼贴或多格画面或连续动作。这里的编辑会在创建生图卡片时保存。")}</div></div>
            <div class="vs-row vs-lookbook-generate-row"><button type="button" class="vs-btn sm accent" data-action="lookbook-generate" data-scene="${esc(sid)}">${icon("spark")}${sc.current_asset_id ? L("Generate new still from prompt (paid card)", "按提示词生成新主图（付费卡片）") : L("Create still card from prompt (paid)", "按提示词创建生图卡片（付费）")}</button><span class="vs-small vs-muted">${L("One hero still by default; old candidates stay in Media. Approval is always required before H3 uses the new picture.", "默认一张主图；旧候选保留在素材库。新画面仍需你明确确认后 H3 才能使用。")}</span></div>
            <div class="vs-field vs-lookbook-refine"><label>${L("Refine the current picture · image edit", "微调当前画面 · 图像编辑")}</label><input class="vs-input" id="lbRefine-${esc(sid)}" value="${esc(sc.refine_prompt || "")}" placeholder="${esc(L("e.g. Make the window rainy and the candle warmer; keep faces, pose and composition.", "例如：把窗外改成雨天、烛光更暖；保持人物、姿态与构图不变。"))}" ${sc.current_asset_id ? "" : "disabled"}><div class="vs-row" style="margin-top:5px"><button type="button" class="vs-btn sm" data-action="lookbook-refine" data-scene="${esc(sid)}" ${sc.current_asset_id ? "" : "disabled"}>${L("Refine current picture (paid card)", "基于当前图微调（付费卡片）")}</button><span class="vs-small vs-muted">${L("Image-edit keeps the chosen picture's composition while changing only what you ask. Generates a new candidate — confirm it before H3 can use it.", "图生图会保留所选画面的构图，只修改你指定的内容；生成的是新候选，确认后 H3 才能使用。")}</span></div></div>
            ${sc.has_video ? `<div class="vs-small vs-muted">${L("Existing H3 clip: ", "现有 H3 片段：")}${esc(sc.generation_model || "")} ${esc(sc.generation_resolution || "")} ${sc.needs_remake ? " · " + L("marked for remake", "已标记需重做") : (sc.approved_asset_id ? " · " + L("matches latest confirmed picture", "与最新确认画面一致") : " · " + L("legacy clip · no confirmed still yet", "旧版片段 · 尚无已确认主画面"))}</div>` : ""}
          </div>
        </div>
        <details class="vs-lookbook-preview"><summary>${L("Optimized H3 prompt preview", "优化后的 H3 提示词预览")} · ${sc.h3_anchor_mode === "reference" ? L("reference anchor", "参考图锚定") : L("first-frame anchor", "首帧锚定")}</summary><pre>${esc(sc.h3_prompt_preview || "")}</pre>${shotWarning}</details>
      </section>`;
    }).join("");
    const progress = `<div class="vs-lookbook-progress"><div><b>${lb.approved || 0}</b><span>${L("confirmed", "已确认")}</span></div><div><b>${lb.awaiting_review || 0}</b><span>${L("awaiting confirmation", "待确认")}</span></div><div><b>${lb.missing || 0}</b><span>${L("missing", "未生成")}</span></div><div><b>${lb.needs_remake || 0}</b><span>${L("videos need remake", "视频需重做")}</span></div></div>`;
    const intro = `<div class="vs-lookbook-intro"><p><b>${L("Pictures first. Pay for motion second.", "先定画面，再为动态付费。")}</b> ${L("Each paid H3 scene needs one confirmed hero still. Review the static picture before spending on video seconds; new still candidates, refined versions and extra candidates are on demand. The backend builds the final H3 prompt from your structured shot plan and locks it to the confirmed picture (first-frame by default, reference mode on request).", "每个付费 H3 镜头都需要一张经你确认的主视觉静态画面。先看静态图，再决定是否为动态秒数付费；新候选、基于当前图的微调和额外候选都按需生成。后端会从结构化分镜合成最终 H3 提示词，并按所选模式绑定已确认画面（默认首帧锚定，可切换参考图模式）。")}</p><div class="vs-small vs-muted">${L("Strict gate: no H3 video card until the picture is confirmed. Changing the confirmed picture never auto-regenerates video — it is marked for remake; you decide.", "严格门槛：关键画面未确认前不会创建 H3 视频卡片。确认新画面绝不会自动重生成视频——只会标记为需重做，由你决定。")}</div></div>`;
    const footer = `<button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button><button type="button" class="vs-btn" data-action="edit-plan">${L("Edit storyboard / H3 shots", "编辑分镜 / H3 镜头")}</button>${(lb.missing || 0) > 0 ? `<button type="button" class="vs-btn accent" data-action="lookbook-batch-missing" ${pendingBatch ? "disabled" : ""}>${pendingBatch ? L("Still batch card awaiting approval", "生图批量卡片待批准") : `${L("Generate missing stills", "生成缺失主画面")} (${lb.missing}) · ${L("one costed card", "一张计费卡片")}`}</button>` : ""}`;
    return modalShell("wide vs-lookbook-modal", L("Still Lookbook · confirm the pictures before H3 video", "Still Lookbook · 先确认关键画面，再做 H3 视频"), L("User-friendly pre-visual lookbook: one reviewed hero still per H3 scene, editable prompts, on-demand new takes / refinements / candidates, and an auto-composed H3 prompt preview.", "可视化开拍前画册：每个 H3 镜头一张经确认的主画面、可编辑提示词、按需新候选/微调/额外候选，以及自动合成的 H3 提示词预览。"), intro + progress + cards + (scenes.length ? "" : `<div class="vs-card vs-muted">${L("No H3 live-action scenes in this plan. Manim and HTML scenes use free local renderers.", "此方案没有 H3 实拍感镜头；Manim 与 HTML 镜头使用免费本地渲染。")}</div>`), footer);
  }

  function modalAsset(m) {
    const a = findAsset(m.assetId);
    if (!a) return modalShell("narrow", L("Asset not found", "找不到素材"), "", `<div class="vs-small vs-muted">${L("This asset is no longer in the library.", "这个素材已不在素材库中。")}</div>`, `<button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button>`);
    const prov = a.provenance || {};
    const usage = (S.project?.asset_usage || {})[a.id] || [];
    const kindLabel = { image: L("Image", "图片"), video: L("Video", "视频"), export: L("Exported video", "成片视频"), audio: L("Audio", "音频") }[a.kind] || a.kind || "Asset";
    const roleLabel = String(a.role || a.kind || "");
    const preview = a.kind === "image"
      ? `<div class="vs-asset-preview"><img class="vs-asset-image-preview" src="${esc(a.url)}" alt="${escAttr(a.name || "Asset")}"></div>`
      : (a.kind === "audio"
        ? `<div class="vs-asset-preview audio"><div class="vs-asset-audio-art">♫</div><div class="vs-asset-audio-title">${esc(a.name || "Audio")}</div><audio id="vsAssetAudioPreview" controls preload="metadata" src="${esc(a.url)}"></audio></div>`
        : `<div class="vs-asset-preview"><video id="vsAssetVideoPreview" controls preload="metadata" playsinline src="${esc(a.url)}"></video></div>`);
    const rows = [
      [L("Type / role", "类型 / 用途"), `${kindLabel} · ${roleLabel}`],
      [L("File size", "文件大小"), fmtBytes(a.bytes)],
      ...(a.width && a.height ? [[L("Dimensions", "尺寸"), `${a.width} × ${a.height}`]] : []),
      ...(a.duration ? [[L("Duration", "时长"), `${fmtNum(a.duration, 2)}s`]] : []),
      ...(a.fps ? [[L("Frame rate", "帧率"), `${fmtNum(a.fps, 2)} fps`]] : []),
      ...(a.created_at ? [[L("Added", "加入时间"), fmtDate(a.created_at)]] : []),
      ...(prov.source ? [[L("Source", "来源"), String(prov.source)]] : []),
      ...(prov.model ? [[L("Model", "模型"), String(prov.model)]] : []),
      ...(prov.edited ? [[L("Edited", "已编辑"), L("File replaced in place", "文件已原位替换")]] : []),
    ];
    const meta = `<div class="vs-asset-meta">${rows.map(([k, v]) => `<div><span>${esc(k)}</span><b>${esc(v)}</b></div>`).join("")}</div>`;
    const usageHtml = `<div class="vs-asset-usage"><b>${L("Used in project", "项目中使用位置")} · ${usage.length}</b>${usage.length ? `<div class="vs-asset-usage-list">${usage.map(u => `<span class="vs-chip" title="${escAttr(u.kind || "")}">${esc(u.label)}</span>`).join("")}</div>` : `<span class="vs-small vs-muted">${L("Not used by the active plan, timeline or cast. Delete will also verify History and pending cards.", "当前方案、时间线和角色没有使用它；删除时还会检查历史版本与待批准卡片。")}</span>`}</div>`;
    const canReplace = ["image", "video", "audio"].includes(a.kind) && a.role !== "export";
    const prompt = prov.prompt || prov.base_prompt || prov.edited?.original_provenance?.prompt || "";
    const promptHtml = prompt ? `<details class="vs-asset-provenance"><summary>${L("Generation / edit prompt (read-only)", "生成 / 编辑提示词（只读）")}</summary><pre>${esc(prompt)}</pre></details>` : "";
    const edit = `<div class="vs-asset-edit"><div class="vs-field"><label>${L("Asset name", "素材名称")}</label><input class="vs-input" id="vsAssetName" maxlength="180" value="${escAttr(a.name || "")}"></div><div class="vs-field"><label>${L("Notes / management memo", "备注 / 管理说明")}</label><textarea class="vs-textarea" id="vsAssetNotes" style="min-height:60px" placeholder="${L("e.g. hero picture candidate, approved pose, old export — keep for history…", "例如：主画面候选、已确认姿态、旧版成片、保留备查…")}">${esc(a.notes || "")}</textarea></div><div class="vs-row"><button type="button" class="vs-btn primary sm" data-action="asset-save" data-asset="${esc(a.id)}">${L("Save name & notes", "保存名称与备注")}</button><span class="vs-small vs-muted">${L("Saving creates an undoable project version; media and references are unchanged.", "保存会创建可撤销的版本；素材文件和所有引用保持不变。")}</span></div></div>`;
    const deleteBtn = `<button type="button" class="vs-btn danger sm" data-action="asset-delete-open" data-asset="${esc(a.id)}" ${usage.length ? "disabled" : ""} title="${escAttr(usage.length ? L("Asset is still in use", "素材仍在使用中") : L("Delete only if unused and not referenced by History", "仅在未使用且历史版本未引用时可删除"))}">${L("Delete unused asset", "删除未使用素材")}</button>`;
    const replaceBtn = canReplace ? `<button type="button" class="vs-btn sm" data-action="asset-replace-open" data-asset="${esc(a.id)}" title="${escAttr(L("Replace the file in place; all references and timeline clips keep using this asset id", "原位替换文件；所有引用和时间线片段继续使用同一素材 ID"))}">${L("Replace file…", "替换文件…")}</button>` : "";
    return modalShell("wide vs-asset-modal", `${a.name || kindLabel}`, `${kindLabel} · ${roleLabel} · ${L("Click-preview asset editor", "点击预览与素材编辑")}`,
      `<div class="vs-asset-layout"><div class="vs-asset-visual">${preview}${meta}${promptHtml}</div><div class="vs-asset-side">${usageHtml}${edit}<div class="vs-asset-danger"><div class="vs-row" style="flex-wrap:wrap;gap:6px">${replaceBtn}${deleteBtn}</div><div class="vs-small vs-muted" style="margin-top:5px">${canReplace ? L("Replace file keeps the asset id so timeline clips, references and history links stay valid. Images used as key pictures will need confirmation again.", "替换文件会保留素材 ID，时间线片段、引用和历史链接继续有效；若图片用作关键画面，会重新进入待确认状态。") : L("Exported final videos cannot be replaced in place; export again to create a new version.", "成片导出文件不支持原位替换；请重新导出生成新版本。")}</div></div></div></div>`,
      `<a class="vs-btn" href="${esc(a.url)}" download="${escAttr(a.name || "asset")}">${icon("download")}${L("Download", "下载")}</a><button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button><button type="button" class="vs-btn accent" data-action="add-asset" data-asset="${esc(a.id)}">+ ${L("Add to timeline at playhead", "加到播放头")}</button>`);
  }

  function modalSyncPaidRequest(m) {
    const voices = Array.isArray(m.voices) ? m.voices : [];
    const list = voices.map(v => `<div class="vs-sync-paid-row"><b>${esc(v.name || v.clipId)}</b><span>${L("needs", "需要")} ${Number(v.need).toFixed(2)}× · ${L("outside free local 0.25×–4×", "超出本地免费 0.25×–4× 范围")}</span></div>`).join("");
    return modalShell("vs-sync-paid-modal", L("Paid re-sync request required", "需要付费重新同步的请求"), L("The free local sync already finished what it can. Nothing is charged automatically; you decide whether to create a paid TTS request.", "本地免费同步已经完成可处理的部分。系统不会自动扣费；是否创建付费 TTS 请求由你决定。"),
      `<div class="vs-card warn"><b>${L("Free local changes applied", "已免费应用的本地联动")}</b><div class="vs-small" style="line-height:1.6;margin-top:5px">${L("Video speed, subtitle timing, scene metadata and following scenes were updated locally. The following narration clip(s) need a speed outside 0.25×–4×, so they were left untouched rather than being silently clamped or sent to a paid model:", "视频速度、字幕时间、场景时长和后续场景已在本地更新。以下旁白需要的速度超出 0.25×–4× 的免费本地范围，因此保持原样，没有被悄悄截断，也没有自动调用付费模型：")}</div></div>
       <div class="vs-sync-paid-list">${list}</div>
       <div class="vs-small vs-muted" style="line-height:1.55">${L("If you want a new natural-sounding voice take for these lines, create a costed MiniMax TTS review card below. Nothing is submitted until you press Approve on that card. You can also close this request and keep the free local result; or adjust voice/speed manually in the Voice Studio.", "如果希望为这些台词重新生成更自然的旁白，可以在下面创建一张带报价的 MiniMax TTS 审批卡片；只有你在卡片上批准后才会提交。也可以关闭此请求并保留免费本地结果，或在配音工作室中手动微调速度。")}</div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Close · keep free result", "关闭 · 保留免费结果")}</button><button type="button" class="vs-btn accent" data-action="sync-paid-create" data-scene="${esc(m.sceneId || "")}" data-clips="${escAttr(voices.map(v => v.clipId).join(","))}">${L("Create costed TTS re-sync request", "创建付费 TTS 同步请求卡片")}</button>`);
  }

  function modalProjectFolder(m) {
    const p = S.project; if (!p) return "";
    const info = p.folder || {};
    const path = String(info.path || "");
    const custom = !!info.custom;
    return modalShell("vs-folder-modal", L("Project storage folder", "项目保存文件夹"), L("Choose where this project's entire working directory lives. Change the folder at any time; all files move together.", "选择此项目整个工作目录保存的位置。随时可以更换；全部文件会一起迁移，历史、素材链接和交付包继续可用。"),
      `<div class="vs-folder-current"><span>${L("Current project folder", "当前项目文件夹")}</span><span class="vs-badge ${custom ? "accent" : ""}">${custom ? L("User-chosen folder", "自选文件夹") : L("Default app library", "应用默认素材库")}</span><code>${esc(path)}</code></div>
       <div class="vs-folder-contents">${L("Everything in this folder belongs to this project:", "这个文件夹完整保存此项目的全部文件：")}<div class="vs-folder-chips"><span>project.json</span><span>${L("assets / media", "assets 素材")}</span><span>${L("exports", "exports 导出")}</span><span>${L("deliveries", "deliveries 平台交付包")}</span><span>${L("variants", "variants 变体缓存")}</span><span>${L("history / versions", "历史 / 版本")}</span></div></div>
       <div class="vs-field"><label>${L("Move this project to another folder", "将项目迁移到新的文件夹")}</label><div class="vs-row" style="gap:6px;align-items:center"><input class="vs-input" id="vsProjectFolderInput" value="${escAttr(m.folder || "")}" placeholder="${L("Choose an empty folder with Browse… or paste its full path", "点击“浏览…”选择空文件夹，或粘贴完整路径")}" style="flex:1"><button type="button" class="vs-btn sm" data-action="folder-browse" data-target="vsProjectFolderInput">📁 ${L("Browse…", "浏览…")}</button></div></div>
       <div class="vs-card flat vs-small vs-muted" style="line-height:1.55">${L("Safety rules: only an empty folder (or the project's current folder) is accepted. Folders containing other files or belonging to another project are rejected without touching anything. A move is blocked while queued/running generation jobs exist. Every existing asset, export, platform delivery, variant cache and version history moves with the project root.", "安全规则：只能选择空文件夹（或当前项目自己的文件夹）。如果文件夹里有其他文件或属于另一个项目，会直接拒绝且不改动任何文件。有排队/运行中的生成任务时会暂时禁止迁移。所有现有素材、导出、平台交付包、变体缓存与版本历史都会随项目根目录一起移动。")}</div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn" data-action="project-folder-open">📂 ${L("Open current folder", "打开当前文件夹")}</button>${custom ? `<button type="button" class="vs-btn ghost" data-action="project-folder-default">${L("Move back to app default", "移回应用默认位置")}</button>` : ""}<button type="button" class="vs-btn primary" data-action="project-folder-move">${L("Move project to this folder", "迁移到此文件夹")}</button>`);
  }
  function modalClipEditor(m) {
    const f = findClip(m.clipId); if (!f) return "";
    const c = f.clip, tr = f.track, isVideo = tr.type === "video" && c.asset_kind !== "image", isVisual = tr.type === "video";
    const num = (id, label, val, step = 0.05, extra = "") => `<div class="vs-field"><label>${label}</label><input class="vs-input" id="${id}" type="number" step="${step}" value="${escAttr(val ?? 0)}" ${extra}></div>`;
    const sel = (id, val, opts) => `<select class="vs-select" id="${id}">${opts.map(([v, l]) => `<option value="${esc(v)}" ${String(val || "") === v ? "selected" : ""}>${esc(l)}</option>`).join("")}</select>`;
    const visual = isVisual ? `<div class="vs-sub-panel"><div class="vs-sub-panel-head"><div><b>${L("Picture, timing & transitions", "画面、时间与转场")}</b><span>${L("All adjustments are local and free.", "以下调整全部在本地完成，不产生费用。")}</span></div></div>
      <div class="ce-grid">
        <div class="vs-field"><label>${L("Opacity", "不透明度")}</label><input class="vs-input" id="ceOpacity" type="number" min="0" max="1" step="0.05" value="${c.opacity ?? 1}"></div>
        <div class="vs-field"><label>${L("Fit on content area", "内容区适配")}</label>${sel("ceFit", c.fit || "cover", [["cover", L("Cover (fill & crop)", "填充并裁切")], ["contain", L("Contain (letterbox)", "完整显示并留边")], ["blur", L("Blur frame (full picture)", "虚化适框（保留全图）")]])}</div>
        ${num("ceBrightness", L("Brightness (-1…1)", "亮度"), c.brightness ?? 0, 0.02, 'min="-1" max="1"')}
        ${num("ceContrast", L("Contrast (1 = normal)", "对比度"), c.contrast ?? 1, 0.05, 'min="0.2" max="2.5"')}
        ${num("ceSaturation", L("Saturation", "饱和度"), c.saturation ?? 1, 0.05, 'min="0" max="3"')}
        ${num("ceZoom", L("Zoom (1…4)", "缩放"), c.zoom ?? 1, 0.05, 'min="1" max="4"')}
        ${num("cePanX", L("Pan X (-1…1)", "水平平移"), c.pan_x ?? 0, 0.05, 'min="-1" max="1"')}
        ${num("cePanY", L("Pan Y (-1…1)", "垂直平移"), c.pan_y ?? 0, 0.05, 'min="-1" max="1"')}
        <div class="vs-field"><label>${L("Transition in", "入场转场")}</label>${sel("ceTIn", c.transition_in || "none", [["none", L("None", "无")], ["fade", L("Fade", "淡入")], ["slide", L("Slide", "滑入")]])}</div>
        <div class="vs-field"><label>${L("Transition out", "出场转场")}</label>${sel("ceTOut", c.transition_out || "none", [["none", L("None", "无")], ["fade", L("Fade", "淡出")], ["slide", L("Slide", "滑出")]])}</div>
        ${num("ceTDur", L("Transition duration (s)", "转场时长（秒）"), c.transition_dur ?? 0.3, 0.05, 'min="0.05" max="2"')}
        ${isVideo ? num("ceFreeze", L("Freeze frame at local second (blank = motion)", "定格在片段内第几秒（留空=正常运动）"), c.freeze_at ?? "", 0.05, 'min="0"') : ""}
        <div class="vs-field"><label>${L("Picture-in-picture", "画中画")}</label><label class="vs-sub-check"><input type="checkbox" id="cePip" ${c.pip ? "checked" : ""}> ${L("Overlay smaller", "以较小画幅叠加")}</label></div>
        ${num("cePipW", L("PiP width % of canvas", "画中画宽度 %"), c.pip_width_pct ?? 32, 1, 'min="10" max="80"')}
        ${num("cePipX", L("PiP left %", "画中画左位置 %"), c.pip_x_pct ?? 64, 1, 'min="0" max="90"')}
        ${num("cePipY", L("PiP top %", "画中画顶位置 %"), c.pip_y_pct ?? 6, 1, 'min="0" max="90"')}
      </div></div>` : "";
    const audio = (tr.type === "audio" || (isVisual && isVideo)) ? `<div class="vs-sub-panel"><div class="vs-sub-panel-head"><div><b>${L("Sound polish", "声音润色")}</b><span>${L("Free local level, fades, speed and pitch. Pitch uses semitones; speed preserves pitch.", "本地免费的增益、淡入淡出、变速与变调。音调以半音为单位；变速保持音调。")}</span></div></div>
      <div class="ce-grid">
        ${num("ceVolume", L("Volume (1 = original)", "音量"), c.volume ?? 1, 0.05, 'min="0" max="4"')}
        <div class="vs-field"><label>${L("Mute", "静音")}</label><label class="vs-sub-check"><input type="checkbox" id="ceMuted" ${c.muted ? "checked" : ""}> ${L("No sound", "不播放声音")}</label></div>
        ${num("ceFadeIn", L("Fade in (s)", "淡入（秒）"), c.fade_in ?? 0, 0.05, 'min="0" max="30"')}
        ${num("ceFadeOut", L("Fade out (s)", "淡出（秒）"), c.fade_out ?? 0, 0.05, 'min="0" max="30"')}
        ${num("ceSpeed", L("Speed (0.25…4×, pitch preserved)", "速度（保持音调）"), c.speed ?? 1, 0.05, 'min="0.25" max="4"')}
        ${num("cePitch", L("Pitch (semitones)", "音调（半音）"), c.pitch ?? 0, 0.5, 'min="-12" max="12"')}
        <div class="vs-field"><label>${L("Duck music under voice", "旁白时压低音乐")}</label><label class="vs-sub-check"><input type="checkbox" id="ceDuck" ${c.duck_under_voice ? "checked" : ""}> ${L("Lower this clip while Voice plays", "Voice 播放时自动降音量")}</label></div>
      </div></div>` : "";
    const name = `<div class="vs-field"><label>${L("Clip name", "片段名称")}</label><input class="vs-input" id="ceName" value="${escAttr(c.name || "")}"></div>`;
    return modalShell("wide vs-clip-modal", L("Clip settings", "片段高级设置"), L("Free local adjustments. Save creates a new version; copy, cut, drag, trim and right-click actions are also available directly on the Timeline.", "全部为本地免费调整。保存会创建新版本；时间线上也可直接复制、剪切、拖动、裁剪和右键操作。"),
      `${name}${visual}${audio}
       <div class="vs-row"><button type="button" class="vs-btn primary" data-action="clip-editor-save" data-clip="${esc(c.id)}">${L("Save clip settings", "保存片段设置")}</button>${tr.id === "voice" ? `<button type="button" class="vs-btn accent" data-action="change-voice" data-clip="${esc(c.id)}">🎙 ${L("Change voice…", "更换音色…")}</button>` : ""}<button type="button" class="vs-btn" data-action="open-subtitles">CC ${L("Subtitle style & band", "字幕样式与区域")}</button></div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button>`);
  }
  function modalVoiceStudio(m) {
    const clips = allClips().filter(c => c._trackId === "voice");
    if (!clips.length) return modalShell("narrow", L("Voice studio", "配音工作室"), "", `<div class="vs-sub-meta">${L("No generated voice clips yet. Generate narration first or ask Video Agent to create TTS cards.", "还没有可调整的配音片段。请先生成旁白，或让视频智能体创建 TTS 卡片。")}</div>`, `<button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button>`);
    let ctx = m.clipId ? voiceContextForClip(m.clipId) : null;
    if (!ctx || !ctx.found || ctx.found.track.id !== "voice") ctx = voiceContextForClip(clips[0].id);
    const c = ctx.clip, curVoice = ctx.currentVoice || "";
    const allN = clips.length;
    const scope = m.scope === "all" || !m.clipId ? "all" : (m.scope || "clip");
    return modalShell("wide vs-voice-modal", L("Voice studio · make it sound right", "配音工作室 · 轻松调整声音"), L("Use the obvious controls to tune the current narration for free, or choose another voice and create a costed approval card.", "用直观的控件免费调整现有旁白；或选择新音色并创建带报价的审批卡片。未批准不会发起新的语音合成。"),
      `<div class="vs-voice-now"><div class="vs-avatar" style="width:36px;height:36px">🎙</div><div class="vs-grow"><b>${esc(ctx.cast?.name || L("Narrator", "旁白"))} · ${esc(voiceName(curVoice) || curVoice || "—")}</b><span>${esc(ctx.line?.text || c.name || "").slice(0, 170)}</span></div><button type="button" class="vs-btn accent sm" data-action="change-voice-cast" data-cast="${esc(ctx.cast?.id || "")}" data-clip="${esc(c.id)}">↻ ${L("Choose another clip / scope", "选择其他片段 / 范围")}</button></div>
      <div class="vs-grid-2 vs-voice-top">
        <div class="vs-field"><label>${L("Target", "调整范围")}</label><select class="vs-select" id="voiceScope"><option value="clip" ${scope === "clip" ? "selected" : ""}>${L("Only this Voice clip", "仅当前 Voice 片段")}</option><option value="all" ${scope === "all" ? "selected" : ""}>${L("All narration lines", "全部旁白")} (${allN})</option></select></div>
        <div class="vs-field"><label>${L("New voice (for paid re-voice)", "新音色（用于付费重配）")}</label><select class="vs-select" id="voicePick">${voiceOptions(curVoice)}</select></div>
      </div>
      <div class="vs-sub-panel"><div class="vs-sub-panel-head"><div><b>${L("Free tuning — applies immediately", "免费调音 · 立即生效")}</b><span>${L("Speed changes duration inside the clip slot; speed preserves pitch; pitch is semitones. Fades are in seconds.", "变速在现有片段时长内处理并保持音调；音调以半音计；淡入淡出单位为秒。")}</span></div></div>
        <div class="ce-grid">
          <div class="vs-field"><label>${L("Speed", "语速")} <output id="voiceSpeedOut">${c.speed ?? 1}×</output></label><input type="range" id="voiceSpeed" min="0.5" max="2" step="0.01" value="${c.speed ?? 1}"></div>
          <div class="vs-field"><label>${L("Pitch", "音调")} <output id="voicePitchOut">${c.pitch ?? 0} st</output></label><input type="range" id="voicePitch" min="-6" max="6" step="0.5" value="${c.pitch ?? 0}"></div>
          <div class="vs-field"><label>${L("Volume", "音量")} <output id="voiceVolumeOut">${Math.round((c.volume ?? 1) * 100)}%</output></label><input type="range" id="voiceVolume" min="0" max="2" step="0.02" value="${c.volume ?? 1}"></div>
          <div class="vs-field"><label>${L("Fade in", "淡入")} <output>${c.fade_in ?? 0}s</output></label><input type="range" id="voiceFadeIn" min="0" max="2" step="0.05" value="${c.fade_in ?? 0}"></div>
          <div class="vs-field"><label>${L("Fade out", "淡出")} <output>${c.fade_out ?? 0}s</output></label><input type="range" id="voiceFadeOut" min="0" max="2" step="0.05" value="${c.fade_out ?? 0}"></div>
        </div>
        <div class="vs-row"><button type="button" class="vs-btn primary" data-action="voice-tune-apply" data-clip="${esc(c.id)}">${L("Apply free tuning", "应用免费调音")}</button><span class="vs-hint">${L("No API call and no charge. Creates a new version you can undo.", "不调用 API，也不产生费用；会创建可撤销的新版本。")}</span></div>
      </div>
      <div class="vs-sub-panel vs-voice-paid"><div class="vs-sub-panel-head"><div><b>${L("Change the voice itself — paid TTS, approval first", "真正换音色 · 付费 TTS，先批准")}</b><span>${L("Choosing a new voice and applying re-synthesizes the selected narration with MiniMax. The next step creates a review card with the exact estimate; no charge happens until you approve that card.", "选择新音色后会使用 MiniMax 重新合成所选旁白。下一步会生成一张带精确报价的审批卡片；只有批准后才会扣费。")}</span></div></div>
        <div class="vs-row"><button type="button" class="vs-btn accent" data-action="voice-revoice-request" data-clip="${esc(c.id)}">${icon("spark")}${L("Preview cost & create voice change card", "查看费用并创建换声音卡片")}</button><span class="vs-hint">${L("One card can change this line or all narration. Original clips remain in Media and versions.", "一张卡片可更换当前句或全部旁白；原音频仍保留在素材库与历史版本中。")}</span></div></div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button><button type="button" class="vs-btn accent" data-action="change-voice-cast" data-cast="${esc(ctx.cast?.id || "")}" data-clip="${esc(c.id)}">🎙 ${L("Change voice…", "更换音色…")}</button>`);
  }
  function modalTrackRename(m) {
    const tr = (S.project?.timeline?.tracks || []).find(t => t.id === m.trackId); if (!tr) return "";
    return modalShell("narrow", L("Rename track", "重命名轨道"), L("The name is only a label; clips and timing stay unchanged.", "名称只是显示标签，片段和时间保持不变。"),
      `<div class="vs-field"><label>${L("Track name", "轨道名称")}</label><input class="vs-input" id="vsTrackRenameInput" maxlength="60" value="${escAttr(loc(tr.name) || tr.name || tr.id)}"></div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Cancel", "取消")}</button><button type="button" class="vs-btn primary" data-action="track-rename-submit" data-track="${esc(tr.id)}">${L("Save name", "保存名称")}</button>`);
  }
  function modalReplaceMedia(m) {
    const f = findClip(m.clipId); if (!f) return "";
    const tr = f.track, c = f.clip;
    const candidates = (S.project.assets || []).filter(a => tr.type === "video" ? ["video", "image", "export"].includes(a.kind) : ["audio", "video"].includes(a.kind));
    const rows = candidates.map(a => `<button type="button" class="vs-btn sm" style="margin:3px" data-action="replace-media-submit" data-clip="${esc(c.id)}" data-asset="${esc(a.id)}">${esc(a.name || a.kind)} · ${esc(a.kind)}${a.duration ? " · " + fmtNum(a.duration, 1) + "s" : ""}</button>`).join("");
    return modalShell("wide", L("Replace clip media", "更换片段素材"), L("The clip keeps its timeline position and length. Choose another local asset.", "片段保留时间线位置与时长，请选择另一个本地素材。"),
      `<div class="vs-sub-meta">${rows || L("No other compatible media in this project. Upload media in the Media bin first.", "项目里还没有兼容的媒体，请先在素材库上传。")}</div>`,
      `<button type="button" class="vs-btn" data-action="close-modal">${L("Close", "关闭")}</button>`);
  }

  // ---------------------------------------------------------------------
  // Playback & preview sync
  // ---------------------------------------------------------------------
  function syncPreviewMedia(force = false) {
    const v = document.getElementById("vsStageVideo");
    if (!v || !S.project) return;
    const clip = activeClipAt(S.playhead, "video");
    if (!clip || !v.src) return;
    const expectedAsset = clip.asset_id;
    const apply = () => {
      if (!v.isConnected || !S.project) return;
      const cur = activeClipAt(S.playhead, "video");
      if (!cur || cur.asset_id !== expectedAsset) return;
      const speed = clamp(Number(cur.speed) || 1, 0.25, 4);
      const frozen = cur.freeze_at != null;
      const desired = frozen ? Math.max(0, Number(cur.source_start || 0) + Number(cur.freeze_at || 0))
        : Math.max(0, Number(cur.source_start || 0) + (S.playhead - Number(cur.start || 0)) * speed);
      try {
        if (Number.isFinite(v.duration) && v.duration > 0) {
          if (force || Math.abs((v.currentTime || 0) - desired) > 0.18) v.currentTime = clamp(desired, 0, Math.max(0, v.duration - 0.02));
        } else if (force) {
          v.currentTime = desired;
        }
      } catch (err) {}
      try { v.volume = clamp(Number(cur.volume == null ? 1 : cur.volume), 0, 1); } catch (err) {}
      try { const vt = (S.project?.timeline?.tracks || []).find(t => t.id === "video"); v.muted = !!cur.muted || !!vt?.muted; } catch (err) {}
      try { v.playbackRate = frozen ? 1 : speed; } catch (err) {}
      const bg = document.querySelector("#vsStageMediaHost .vs-stage-blur-bg");
      if (bg) { try { bg.currentTime = v.currentTime || 0; bg.playbackRate = frozen ? 1 : speed; } catch (err) {} try { if (S.playing && !frozen) { const bp = bg.play(); if (bp && bp.catch) bp.catch(() => {}); } else if (!bg.paused) bg.pause(); } catch (err) {} }
      if (S.playing && !frozen) { const p = v.play(); if (p && p.catch) p.catch(() => {}); }
      else if (!v.paused) { try { v.pause(); } catch (err) {} }
    };
    v.onloadedmetadata = apply;
    v.oncanplay = apply;
    if (v.readyState >= 1) {
      apply();
    } else if (!v.dataset.vsLoadStarted) {
      v.dataset.vsLoadStarted = "1";
      try { v.load(); } catch (err) {}
      apply();
    }
  }
  function activeAudioClips(t = S.playhead) {
    const out = [];
    for (const tr of S.project?.timeline?.tracks || []) {
      if (tr.type !== "audio") continue;
      if (tr.muted || tr.hidden) continue;
      for (const c of tr.clips || []) {
        const s = Number(c.start) || 0, d = Number(c.duration) || 0;
        if (d > 0 && !c.muted && Number(c.volume == null ? 1 : c.volume) > 0 && t >= s && t < s + d && findAsset(c.asset_id)) out.push(c);
      }
    }
    return out;
  }
  function syncPreviewAudio(force = false) {
    const host = document.getElementById("vsStageAudioHost");
    if (!host || !S.project) return;
    const clips = activeAudioClips(S.playhead);
    const key = clips.map(c => `${c.id}|${c.asset_id}|${c.start}|${c.source_start || 0}`).join(",");
    if (host.dataset.key !== key) {
      host.dataset.key = key;
      host.innerHTML = clips.map(c => `<audio preload="auto" src="${esc(findAsset(c.asset_id).url)}" data-clip-id="${esc(c.id)}"></audio>`).join("");
      host.querySelectorAll("audio").forEach(a => {
        const c = clips.find(x => x.id === a.dataset.clipId); if (!c) return;
        a.onloadedmetadata = () => {
          try { a.playbackRate = clamp(Number(c.speed) || 1, 0.25, 4); a.currentTime = clamp(Number(c.source_start || 0) + (S.playhead - Number(c.start || 0)) * a.playbackRate, 0, Math.max(0, (a.duration || c.duration) - 0.02)); } catch (err) {}
          if (S.playing && a.paused) { const pr = a.play(); if (pr && pr.catch) pr.catch(() => {}); }
        };
      });
    }
    host.querySelectorAll("audio").forEach(a => {
      const c = clips.find(x => x.id === a.dataset.clipId); if (!c) return;
      if (force && a.readyState >= 1) {
        try { a.playbackRate = clamp(Number(c.speed) || 1, 0.25, 4); a.currentTime = clamp(Number(c.source_start || 0) + (S.playhead - Number(c.start || 0)) * a.playbackRate, 0, Math.max(0, (a.duration || c.duration) - 0.02)); } catch (err) {}
      }
      try { a.playbackRate = clamp(Number(c.speed) || 1, 0.25, 4); } catch (err) {}
      try { a.volume = clamp(Number(c.volume == null ? 1 : c.volume), 0, 1); } catch (err) {}
      if (S.playing) { if (a.paused) { const pr = a.play(); if (pr && pr.catch) pr.catch(() => {}); } }
      else if (!a.paused) { try { a.pause(); } catch (err) {} }
    });
  }
  function refreshPlayheadUI(force = false) {
    if (!S.open || !S.project) return;
    const total = timelineDuration(), t = clamp(S.playhead, 0, total);
    const stage = document.getElementById("vsStage");
    if (stage) {
      const mediaHost = document.getElementById("vsStageMediaHost");
      const extraHost = document.getElementById("vsStageExtraHost");
      if (force || !mediaHost || !extraHost) {
        stage.innerHTML = renderStageContents();
        stage.dataset.mediaKey = stageMediaKey();
        const ex = document.getElementById("vsStageExtraHost");
        if (ex) ex.dataset.content = stageExtraHtml();
        syncPreviewMedia(true);
      } else {
        const key = stageMediaKey();
        if (stage.dataset.mediaKey !== key) {
          mediaHost.innerHTML = stageVisualHtml();
          stage.dataset.mediaKey = key;
          syncPreviewMedia(true);
        } else {
          // Do not rebuild the <video> element while it is playing: replacing it every
          // frame cancels decoding and leaves the stage black.
          syncPreviewMedia(false);
        }
        const extra = stageExtraHtml();
        if (extraHost.dataset.content !== extra) {
          extraHost.innerHTML = extra;
          extraHost.dataset.content = extra;
        }
      }
    }
    const scrub = document.getElementById("vsScrubber"); if (scrub) scrub.value = t;
    const tc = document.querySelector(".vs-transport .vs-timecode"); if (tc) tc.textContent = clock(t, true);
    const topTc = document.querySelector(".vs-edit-toolbar .vs-timecode"); if (topTc) topTc.textContent = `${clock(t, true)} / ${clock(total)}`;
    const ph = document.querySelector(".vs-playhead"); if (ph) ph.style.setProperty("--pos", (t / total).toFixed(4));
    syncPreviewAudio(force);
  }
  function startPlayback() {
    if (S.tab !== "edit" || !S.project) return;
    const end = playbackEnd();
    if (end <= 0.02) { toast(L("Add a clip or title to the timeline before playing.", "请先在时间线添加片段或标题再播放。")); return; }
    // The timeline canvas may extend to the planned duration (90s), while only
    // existing clips are playable. Stop at the last real clip instead of rolling
    // through a long empty placeholder tail.
    if (S.playhead >= end - 0.02 || S.playhead > end) S.playhead = 0;
    S.playing = true; S.lastTs = performance.now();
    render();
    let step = (ts) => {
      if (!S.playing || !S.open) return;
      const dt = Math.min(0.12, Math.max(0, (ts - S.lastTs) / 1000)); S.lastTs = ts;
      S.playhead += dt;
      if (S.playhead >= end - 0.001) { finishPlaybackAtEnd(end); return; }
      refreshPlayheadUI();
      S.raf = requestAnimationFrame(step);
    };
    S.raf = requestAnimationFrame(step);
  }
  function finishPlaybackAtEnd(end) {
    S.playing = false;
    if (S.raf) cancelAnimationFrame(S.raf); S.raf = null;
    // Keep the existing <video> element on screen so its last decoded frame stays
    // visible. A full re-render here would briefly show a fresh, not-yet-decoded
    // black video element at the end of every clip.
    const v = document.getElementById("vsStageVideo");
    let holdTime = Math.max(0, end - 0.03);
    if (v) {
      try {
        v.pause();
        if (Number.isFinite(v.currentTime) && v.currentTime > 0) holdTime = Math.min(holdTime, v.currentTime);
      } catch (err) {}
    }
    document.querySelectorAll("#vsStageAudioHost audio").forEach(a => { try { a.pause(); } catch (err) {} });
    S.playhead = Math.max(0, holdTime);
    const btn = document.querySelector('.vs-edit-toolbar [data-action="toggle-play"]');
    if (btn) {
      btn.classList.remove("accent");
      btn.innerHTML = `${icon("play")}${L("Play", "播放")}`;
    }
    refreshPlayheadUI(false);
  }
  function stopPlayback(rerender = true) {
    S.playing = false;
    if (S.raf) cancelAnimationFrame(S.raf); S.raf = null;
    const v = document.getElementById("vsStageVideo"); if (v) { try { v.pause(); } catch (err) {} }
    document.querySelectorAll("#vsStageAudioHost audio").forEach(a => { try { a.pause(); } catch (err) {} });
    if (rerender) render();
  }
  function togglePlayback() { if (S.playing) stopPlayback(); else startPlayback(); }

  // ---------------------------------------------------------------------
  // State loading and project switching
  // ---------------------------------------------------------------------
  async function reloadBootstrap(doRender = true) {
    const data = await api("/api/video/bootstrap");
    S.boot = data; S.regions = data.regions;
    if (data.manim) S.manim = data.manim;
    S.trash = Array.isArray(data.trash) ? data.trash : [];
    if (!S.project) S.voices = data.voices;
    if (doRender) render();
    return data;
  }
  function syncProjectSummary() {
    if (!S.boot || !S.project) return;
    const p = S.project;
    const sum = {
      id: p.id, name: p.name, subject: p.subject, region: p.region, created_at: p.created_at, updated_at: p.updated_at,
      plan_status: p.plan_status, template_ref: p.template_ref, format: p.format,
      scene_count: (p.plan?.scenes || []).length, asset_count: (p.assets || []).length,
      version_count: (p.versions || []).length,
      pending_proposals: (p.proposals || []).filter(x => x.status === "pending").length,
      topic: p.brief?.topic || "", quote: p.quote || {}, folder: p.folder || null,
    };
    const list = S.boot.projects || (S.boot.projects = []);
    const i = list.findIndex(x => x.id === p.id);
    if (i >= 0) list[i] = sum; else list.unshift(sum);
    list.sort((a, b) => String(b.updated_at || "").localeCompare(String(a.updated_at || "")));
  }
  function applyStateAndSummary(data) { applyState(data); syncProjectSummary(); }
  async function refreshProject(opts = {}) {
    if (!S.project) return null;
    const pid = S.project.id;
    const data = await api(`/api/video/state?id=${encodeURIComponent(pid)}`);
    if (!S.project || S.project.id !== pid) return null;
    applyStateAndSummary(data);
    if (opts.render !== false) render();
    return data;
  }
  async function selectProject(pid) {
    if (!pid) return;
    stopPlayback(false);
    const data = await api(`/api/video/state?id=${encodeURIComponent(pid)}`);
    S.project = data.project; S.voices = data.voices; S.caps = data.capabilities; S.regions = data.regions || S.regions;
    S.lookbook = data.lookbook || null;
    if (Array.isArray(data.trash)) { S.trash = data.trash; if (S.boot) S.boot.trash = data.trash; }
    S.selectedClipId = null; S.selectedSceneId = null; S.playhead = 0; S.composerChips = []; S.chatDraft = ""; S.modal = null;
    S.tab = "produce"; S.audioSub = "cast"; S.agentView = "chat"; S.agentChatTab = "conversation"; S.agentSearch = ""; S.editingMessageId = null; S.finishBusy = false; S.editingPromptDraft = ""; S.productionPromptDraft = null; S.lookbookSelectedId = null; S.sceneReviewChoices = {}; S.sceneReviewNotes = {};
    S.promptConsult = null; S.promptDraft = null; S.promptConsultDraft = ""; S._consultReturnProjectId = null; S.consultBusy = false;
    S._lastChatCount = -1; S._scrollChat = true; S._pendingScrollProposals = false; S.playing = false;
    localStorage.setItem("kfw-video-project", pid);
    syncProjectSummary();
    render();
    startPolling();
  }
  function startPolling() {
    if (S.pollTimer) clearInterval(S.pollTimer);
    S.pollTimer = setInterval(async () => {
      if (!S.open || !S.project) return;
      const p = S.project;
      const agentRunning = (p.agent?.sessions || []).some(s => (s.runs || []).some(r => r.status === "running"));
      const active = S.chatBusy || S.planBusy || S.finishBusy || agentRunning || (p.running_jobs || 0) > 0 || (p.proposals || []).some(x => x.status === "running") || (p.jobs || []).some(j => ["queued", "running"].includes(j.status)) || p.quality_review?.status === "running" || p.quality_review?.status === "repairing";
      if (!active) return;
      const ae = document.activeElement;
      if (!S.chatBusy && !S.planBusy && ae && root.contains(ae) && ["INPUT", "TEXTAREA", "SELECT"].includes(ae.tagName) && !["vsChatInput", "vsPromptEdit"].includes(ae.id)) return;
      try {
        const data = await api(`/api/video/state?id=${encodeURIComponent(p.id)}`);
        if (!S.project || S.project.id !== p.id) return;
        if (signatureOf(data.project) !== signatureOf(S.project)) {
          if (ae && ae.id === "vsChatInput" && !S.chatBusy) S.chatDraft = ae.value;
          if (ae && ae.id === "vsPromptEdit" && S.editingMessageId) S.editingPromptDraft = ae.value;
          applyStateAndSummary(data); S._scrollChat = !S.editingMessageId;
          if (S.modal?.type !== "planGenerate" && !S.planBusy) render();
        } else if (S._pollTick !== true) { S._pollTick = true; }
      } catch (err) {}
    }, 1800);
  }

  // ---------------------------------------------------------------------
  // Upload / file flow
  // ---------------------------------------------------------------------
  function openFilePicker(accept, intent) {
    const inp = document.getElementById("vsGlobalFile"); if (!inp) return;
    S.uploadIntent = intent; inp.accept = accept || ""; inp.value = ""; inp.click();
  }
  async function handleGlobalFile(file) {
    if (!file || !S.project) return;
    const intent = S.uploadIntent || { type: "asset", kind: "video" }; S.uploadIntent = null;
    try {
      if (intent.type === "asset_replace") {
        const up = await uploadRaw(S.project.id, intent.kind || "video", file);
        try {
          const data = await api("/api/video/asset", { body: { project_id: S.project.id, asset_id: intent.assetId, action: "replace_file", source_asset_id: up.asset.id } });
          applyStateAndSummary(data); S.modal = { type: "asset", assetId: intent.assetId }; render();
          toast(L("Asset file replaced in place. All references kept; key-picture confirmations were refreshed if needed.", "素材文件已原位替换，所有引用保持有效；关键画面如受影响会重新进入待确认。"));
        } catch (err) {
          try { await refreshProject(); } catch (e2) {}
          toast(err.message, "error");
        }
      } else if (intent.type === "music") {
        const up = await uploadRaw(S.project.id, "music", file);
        await api("/api/video/edit", { body: { project_id: S.project.id, label: L("Imported music · ", "导入音乐 · ") + file.name,
          operations: [{ op: "add_clip", track_id: "music", asset_id: up.asset.id, start: 0, duration: up.asset.duration || undefined, volume: 0.12, name: up.asset.name }] } });
        await refreshProject();
        toast(L("Music added to the Music track at low volume. Adjust it in Edit.", "音乐已加到 Music 轨道并保持较低音量，可在剪辑页调整。"));
      } else {
        const kind = intent.kind || "video";
        const up = await uploadRaw(S.project.id, kind, file);
        await refreshProject();
        const msg = [L("Uploaded locally.", "已上传到本地。"), ...(up.hints || []), ...(up.warnings || []), ...(up.conform_warnings || [])].join(" ");
        toast(msg.length > 380 ? msg.slice(0, 380) + "…" : msg);
      }
    } catch (err) { toast(err.message, "error"); }
  }

  // ---------------------------------------------------------------------
  // Director chat & proposal actions
  // ---------------------------------------------------------------------
  function addChipFromDrag(raw) {
    try {
      const obj = JSON.parse(raw);
      if (!obj || !obj.type || !obj.id || !obj.label) return;
      const exists = S.composerChips.some(c => c.type === obj.type && c.id === obj.id);
      if (!exists) S.composerChips.push({ type: obj.type, id: obj.id, label: obj.label });
      S._scrollChat = true;
      S.chatFocus = true;
      render();
      toast(L("Added as structured context. Add your instruction and send.", "已加入结构化引用，填写指令后发送。"));
    } catch (err) {}
  }
  function finishLoopHasActiveWork(p) {
    if (!p) return false;
    if (p._auto_advance_running) return true;
    if ((p.jobs || []).some(j => ["queued", "running"].includes(j.status))) return true;
    if ((p.proposals || []).some(x => x.status === "running")) return true;
    if ((p.quality_review || {}).status === "running" || (p.quality_review || {}).status === "repairing") return true;
    if ((p.agent?.sessions || []).some(s => (s.runs || []).some(r => r.status === "running"))) return true;
    return false;
  }
  function finishLoopNeedsMore(p) {
    if (!p) return false;
    const q = p.quality_review || {};
    if (q.status === "failed" || qualityBlockingOpenIssues(q).length > 0) return true;
    const g = productionProgress(p);
    if (!g.planApproved) return true;
    if (g.visualTotal > 0 && g.visualReady < g.visualTotal) return true;
    if (g.lineCount > 0 && g.voiced < g.lineCount) return true;
    if (!g.exported) return true;
    return false;
  }
  function finishLoopProgressKey(p) {
    const q = p?.quality_review || {};
    const open = (q.issues || []).filter(i => !["fixed", "requested"].includes(i.status)).length;
    return [p?.versions?.length || 0, (p?.assets || []).filter(a => a.kind === "export").length, q.round || 0, q.status || "", open, (p?.proposals || []).length].join(":");
  }
  async function runFinishLoop() {
    const p0 = S.project; if (!p0 || S.finishBusy) return;
    if (S.chatBusy) { toast(L("Video Agent is already working. Wait for the current reply or job to finish.", "视频智能体正在处理当前任务，请等待本轮回复或任务完成。")); return; }
    const pid = p0.id;
    S.finishBusy = true; S.agentView = "chat"; S.agentChatTab = "conversation"; S._directorCollapsed = false; S._scrollChat = true; S._pendingScrollProposals = true;
    render(); startPolling();
    try {
      const data = await api("/api/video/finish-pending", { body: { project_id: pid } });
      if (!S.open || !S.project || S.project.id !== pid) return;
      applyStateAndSummary(data); S._pendingScrollProposals = true; S._scrollChat = true; render();
      const pending = (S.project.proposals || []).filter(x => x.status === "pending");
      if (pending.length) toast(L(`Video Agent proposed ${pending.length} change card(s). Nothing changed yet — review the diff and approve each card explicitly.`, `视频智能体只生成了 ${pending.length} 张修改建议卡；项目尚未改动，请核对差异并逐张批准后才实施。`));
      else toast(L("Video Agent reviewed the project and made no new change proposal. See its explanation in the conversation.", "视频智能体已完成只读检查，本次没有提出修改；它认为不建议改时会保持现状。"));
      startPolling();
    } catch (err) {
      toast(err.message || L("Could not generate change proposals.", "无法生成修改建议。"), "error");
      try { await refreshProject({ render: false }); } catch (e2) {}
    } finally { S.finishBusy = false; S._scrollChat = true; render(); }
  }
  async function sendChat(messageOverride) {
    if (S.finishBusy) { toast(L("Video Agent is generating change proposals. Please wait for the current request to finish.", "视频智能体正在生成修改建议，请稍候再发送消息。")); return; }
    if (!S.project || S.chatBusy) return;
    const input = document.getElementById("vsChatInput");
    const message = (messageOverride !== undefined ? messageOverride : (input?.value || "")).trim();
    if (!message) { toast(L("Type an instruction for Video Agent first.", "请先输入给视频智能体的指令。")); if (input) input.focus(); return; }
    const chips = S.composerChips.slice();
    const session = activeAgentSession();
    S.chatDraft = ""; S.composerChips = []; S.chatBusy = true; S._scrollChat = true;
    S.agentView = "chat"; S.editingMessageId = null; S.editingPromptDraft = "";
    if (input) { try { input.blur(); } catch (err) {} }
    render();
    try {
      const data = await api("/api/video/chat", { body: { project_id: S.project.id, message, chips, session_id: session?.id || undefined } });
      applyStateAndSummary(data); S._pendingScrollProposals = true; S._scrollChat = true;
    } catch (err) {
      toast(err.message, "error");
      try { await refreshProject({ render: false }); } catch (e2) {}
    } finally {
      S.chatBusy = false; S._scrollChat = true; render();
    }
  }
  async function submitPromptEdit(el) {
    if (!S.project || !S.editingMessageId || S.chatBusy) return;
    const draft = String(S.editingPromptDraft || "").trim();
    if (!draft) { toast(L("The edited prompt cannot be empty.", "编辑后的提示词不能为空。")); return; }
    if (draft.length > 12000) { toast(L("That prompt is too long. Keep it under 12,000 characters.", "提示词过长，请控制在 12,000 字符以内。")); return; }
    const session = activeAgentSession(); const messageId = el.dataset.message || S.editingMessageId;
    S.chatBusy = true; S._scrollChat = true; S.editingMessageId = null; S.editingPromptDraft = ""; S.agentView = "chat";
    render();
    try {
      const data = await api("/api/video/agent", { body: { project_id: S.project.id, action: "rewind", session_id: session?.id || undefined,
        message_id: messageId, new_message: draft } });
      applyStateAndSummary(data); S._scrollChat = true; S._pendingScrollProposals = true;
      toast(L("Prompt edited. Plan and timeline were rewound automatically and the prompt reran; the old branch is saved as a restore point.", "已编辑历史提示词，方案与时间线已自动回退并重跑；原分支已保存为恢复点。"));
    } catch (err) {
      toast(err.message, "error");
      try { await refreshProject({ render: false }); } catch (e2) {}
    } finally {
      S.chatBusy = false; S._scrollChat = true; render();
    }
  }
  async function agentAction(action, payload = {}, opts = {}) {
    if (!S.project) return null;
    const data = await api("/api/video/agent", { body: { project_id: S.project.id, action, ...payload } });
    applyStateAndSummary(data);
    if (opts.render !== false) render();
    return data;
  }
  async function createProposal(kind, payload, opts = {}) {
    if (!S.project) return false;
    try {
      await api("/api/video/proposal", { body: { project_id: S.project.id, kind, payload } });
      if (opts.closeModal) S.modal = null;
      S._pendingScrollProposals = true; S._scrollChat = true;
      await refreshProject();
      toast(L("Review card added to the Video Agent panel. Check the cost and warnings, then approve if it looks right.", "待批准卡片已加到右侧视频智能体面板。请核对费用和提醒，再决定是否 Approve。"));
      return true;
    } catch (err) { toast(err.message, "error"); return false; }
  }
  async function approveProposal(id) {
    const gateProp = (S.project?.proposals || []).find(x => x.id === id);
    if (gateProp && Number(gateProp.cost?.amount || 0) > 0 && !productionGateConfirmed()) {
      toast(L("Confirm the final Prompt & cast at the top of the Video Agent panel before approving a paid production card.", "请先在右侧视频智能体面板顶部确认最终 Prompt 与角色，再批准付费制作卡片。"));
      S.agentView = "chat"; S._directorCollapsed = false; render(); return;
    }
    try {
      const data = await api("/api/video/proposal/approve", { body: { project_id: S.project.id, proposal_id: id } });
      applyStateAndSummary(data); S._scrollChat = true; render(); startPolling();
      const prop = (S.project.proposals || []).find(x => x.id === id);
   if (prop?.kind === "plan_revision") toast(L("Plan revision stored as a DRAFT. Review and approve the plan on Produce before anything is re-rendered or exported.", "方案修订已按批准存为草案；请到制作页核对并单独批准方案后，才会重新渲染或导出。"));
   else if (prop?.kind === "edit") toast(L("Local edit applied. Undo or restore an earlier version any time.", "本地编辑已应用，可随时撤销或恢复旧版本。"));
      else if (prop?.kind === "manim" || prop?.kind === "batch_manim") toast(L("Free local Manim render started. No MiniMax request or API charge.", "免费本地 Manim 渲染已开始，不会调用 MiniMax 或产生 API 费用。"));
      else if (prop?.kind === "html" || prop?.kind === "batch_html") toast(L("Free local HTML/CSS/GSAP render started. No MiniMax request or API charge.", "免费本地 HTML/CSS/GSAP 渲染已开始，不会调用 MiniMax 或产生 API 费用。"));
      else if (prop?.kind === "revoice") toast(L("Paid voice change submitted. The new voice replaces the selected narration when the TTS call completes.", "付费换音色已提交；TTS 完成后将原位替换所选旁白的音轨。"));
      else if (prop?.kind === "batch_tts") toast(L("Batch narration started. Missing lines are synthesized sequentially; completed voices are saved immediately. Keep this app open.", "批量配音已开始：缺失的旁白会按顺序逐句生成，完成的句子会立即保存；请保持应用运行。"));
      else if (prop?.kind === "edge_tts") toast(L("Free Edge TTS narration started — no MiniMax charge. Completed voices are saved immediately.", "免费 Edge TTS 旁白已开始生成，不产生 MiniMax 费用；完成的句子会立即保存。"));
    } catch (err) { toast(err.message, "error"); try { await refreshProject(); } catch (e2) {} }
  }
  async function dismissProposal(id) {
    try {
      const data = await api("/api/video/proposal/dismiss", { body: { project_id: S.project.id, proposal_id: id } });
      applyStateAndSummary(data); render();
    } catch (err) { toast(err.message, "error"); }
  }
  async function acceptTake(id) {
    try {
      const data = await api("/api/video/take/accept", { body: { project_id: S.project.id, proposal_id: id } });
      applyStateAndSummary(data); render(); toast(L("New take is now on the timeline. The old version remains in Versions.", "新 take 已替换到时间线，旧版本仍保留在历史版本中。"));
    } catch (err) { toast(err.message, "error"); }
  }
  async function reviewAsset(assetId) {
    if (!assetId) return;
    S.chatBusy = true; S._scrollChat = true; render();
    try {
      const data = await api("/api/video/review", { body: { project_id: S.project.id, asset_id: assetId } });
      applyStateAndSummary(data); toast(L("Flash vision review finished — findings were added to Video Agent chat. Nothing was regenerated.", "Flash 视觉复核完成，结果已加入视频智能体对话；没有自动重生成。"));
    } catch (err) { toast(err.message, "error"); try { await refreshProject({ render: false }); } catch (e2) {} }
    finally { S.chatBusy = false; S._scrollChat = true; render(); }
  }

  // ---------------------------------------------------------------------
  // Actions
  // ---------------------------------------------------------------------
  async function editOps(ops, label, opts = {}) {
    const before = new Set(allClips().map(c => c.id));
    const data = await api("/api/video/edit", { body: { project_id: S.project.id, operations: ops, label } });
    applyStateAndSummary(data);
    if (opts.selectNewest) {
      const fresh = allClips().filter(c => !before.has(c.id));
      if (fresh.length) { S.selectedClipId = fresh[fresh.length - 1].id; S.selectedClipIds = fresh.map(c => c.id); }
    }
    if (opts.playhead !== undefined) S.playhead = opts.playhead;
    render();
    return data;
  }
  function selectedClipIdsNow(primaryId) {
    const ids = (S.selectedClipIds || []).filter(id => allClips().some(c => c.id === id));
    if (primaryId) return ids.includes(primaryId) && ids.length ? ids : [primaryId];
    if (S.selectedClipId && ids.includes(S.selectedClipId) && ids.length) return ids;
    if (S.selectedClipId) return [S.selectedClipId];
    return ids;
  }
  async function copyClipboard(cut = false) {
    const ids = selectedClipIdsNow();
    const clips = allClips().filter(c => ids.includes(c.id) && c._trackType !== "title");
    if (!clips.length) { toast(L("Select a clip to copy first.", "请先选择一个片段再复制。")); return; }
    const minStart = Math.min(...clips.map(c => Number(c.start) || 0));
    S.clipboard = { clips: clips.map(c => ({ ...clone(c), _offset: (Number(c.start) || 0) - minStart })), label: clips.length === 1 ? clips[0].name : `${clips.length} clips` };
    if (cut) {
      try { await editOps(clips.map(c => ({ op: "delete", clip_id: c.id })), "Cut clip(s)"); S.selectedClipIds = []; S.selectedClipId = null; render(); toast(L("Copied and cut from the timeline.", "已复制并从时间线剪切。")); } catch (err) { toast(err.message, "error"); }
    } else { render(); toast(L("Copied to the local clip clipboard.", "已复制到本地片段剪贴板。")); }
  }
  async function pasteClipboard() {
    if (!S.clipboard?.clips?.length) { toast(L("Clipboard is empty.", "剪贴板为空。")); return; }
    const ops = [];
    for (const c of S.clipboard.clips) {
      const trackId = c._trackId || (c.asset_kind === "audio" ? "voice" : "video");
      if (trackId === "titles") continue;
      ops.push({ op: "paste_clip", track_id: trackId, start: Math.max(0, S.playhead + Number(c._offset || 0)), clip: clone(c) });
    }
    if (!ops.length) { toast(L("This clipboard cannot be pasted on the timeline.", "剪贴板内容不能粘贴到时间线。")); return; }
    try { await editOps(ops, "Pasted clip(s) at playhead", { selectNewest: true }); toast(L("Pasted at the playhead.", "已在播放头处粘贴。")); } catch (err) { toast(err.message, "error"); }
  }
  async function deleteSelectedClips(ids, ripple = false) {
    if (!ids.length) return;
    try { await editOps(ids.map(id => ({ op: ripple ? "ripple_delete" : "delete", clip_id: id })), ripple ? "Ripple deleted clip(s)" : "Deleted clip(s)"); S.selectedClipId = null; S.selectedClipIds = []; render(); } catch (err) { toast(err.message, "error"); }
  }
  async function duplicateSelectedClips(ids) {
    if (!ids.length) return;
    try { await editOps(ids.map(id => ({ op: "duplicate", clip_id: id })), "Duplicated clip(s)", { selectNewest: true }); } catch (err) { toast(err.message, "error"); }
  }
  function voiceContextForClip(clipId) {
    const found = findClip(clipId); if (!found) return null;
    const clip = found.clip, p = S.project;
    let scene = findScene(clip.scene_id);
    let line = null;
    for (const sc of p.plan?.scenes || []) { const ln = (sc.lines || []).find(x => x.audio_asset_id === clip.asset_id); if (ln) { line = ln; scene = sc; break; } }
    if (!line && scene) {
      const same = allClips().filter(c => c._trackId === "voice" && c.scene_id === scene.id).sort((a, b) => Number(a.start) - Number(b.start));
      const idx = same.findIndex(c => c.id === clip.id); if (idx >= 0 && scene.lines && idx < scene.lines.length) line = scene.lines[idx];
    }
    const cast = line ? findCast(line.cast_id) : null;
    const asset = findAsset(clip.asset_id);
    const currentVoice = cast?.voice_id || asset?.provenance?.voice_id || "";
    return { found, clip, scene, line, cast, currentVoice };
  }
  async function exportMp4Now() {
    if (S.exporting) return;
    S.exporting = true; render();
    try {
      const data = await api("/api/video/export", { body: { project_id: S.project.id } });
      applyStateAndSummary(data); S.exporting = false; render();
      S._lastChatCount = -1; S._scrollChat = true; render();
      toast(L("MP4 exported locally and added to Media & Versions.", "MP4 已在本地导出，并保存到素材库和历史版本。"));
    } catch (err) { S.exporting = false; render(); toast(err.message, "error"); }
  }
  async function createProjectFromModal() {
    const brief = {
      topic: (document.getElementById("npTopic")?.value || "").trim(),
      grade: (document.getElementById("npGrade")?.value || "").trim(),
      language: document.getElementById("npLanguage")?.value || "zh-CN",
      duration_sec: Number(document.getElementById("npDuration")?.value || 90),
      objectives: (document.getElementById("npObjectives")?.value || "").trim(),
      style: (document.getElementById("npStyle")?.value || "").trim(),
      must_include: (document.getElementById("npInclude")?.value || "").trim(),
    };
    if (!brief.topic) { toast(L("Give the lesson or video a topic first.", "请先填写课题或视频主题。")); return; }
    if (!(brief.duration_sec >= 4 && brief.duration_sec <= 600)) { toast(L("Target duration must be between 4 and 600 seconds.", "目标时长应在 4–600 秒之间。")); return; }
    const name = (document.getElementById("npName")?.value || "").trim();
    const region = document.getElementById("npRegion")?.value || "cn";
    const folder = (document.getElementById("npFolder")?.value || "").trim();
    const data = await api("/api/video/projects", { body: { name, template_id: "", brief, region, lang: S.lang, folder: folder || undefined } });
    await reloadBootstrap(false);
    S.project = null; S.modal = null; S.tab = "produce"; S.audioSub = "cast"; S.agentView = "chat"; S.agentChatTab = "conversation"; S.selectedClipId = null; S.selectedSceneId = null;
    S.playhead = 0; S.composerChips = []; S.chatDraft = ""; S._lastChatCount = -1; S._scrollChat = true;
    applyStateAndSummary(data);
    S.project = data.project;
    localStorage.setItem("kfw-video-project", S.project.id);
    render(); startPolling();
    toast(L("Project created without a template. You have a simple editable starter plan — ask Video Agent to re-plan when ready.", "项目已创建，不使用模板；现在有 3 个简单的可编辑起步镜头，需要时可让视频智能体重新策划。"));
    if (data.project?.auto_produce) autoDraftNewProject();
  }
  async function autoDraftNewProject() {
    const pid = S.project?.id; if (!pid) return;
    S.planBusy = true; S.chatBusy = true; S._scrollChat = true; render();
    try {
      const data = await api("/api/video/plan", { body: { project_id: pid, action: "generate", instructions: "", model: "flash" } });
      if (!S.project || S.project.id !== pid) return;
      applyStateAndSummary(data); S._pendingScrollProposals = true; startPolling();
      toast(L("Video Agent drafted and approved the plan automatically. Free local scenes and the next approval card were prepared for you.", "视频智能体已自动策划并批准方案；免费本地画面与下一张待批准卡片已自动准备好。"));
    } catch (err) {
      if (S.project?.id === pid) toast(L("Automatic planning was not available: ", "自动策划暂不可用：") + (err.message || String(err)));
    } finally {
      if (S.project?.id === pid) { S.planBusy = false; S.chatBusy = false; render(); startPolling(); }
    }
  }
  async function postSubtitles(action, extra = {}) {
    const data = await api("/api/video/subtitles", { body: { project_id: S.project.id, action, ...extra } });
    applyStateAndSummary(data);
    return data;
  }
  async function generateSubtitlesFromModal(source, languageOverride = "") {
    if (S.subBusy || !S.project) return;
    const language = languageOverride || document.getElementById("subLang")?.value || subState().language || "zh";
    S.subBusy = true; S.modal = { type: "subtitles" }; render();
    try {
      const data = await postSubtitles("generate", { source, language });
      S.subBusy = false; S.modal = { type: "subtitles" }; render();
      const sub = data.project?.subtitles || {};
      toast(L(`Generated ${sub.cues?.length || 0} subtitle cues from ${source === "asr" ? "audio transcription" : "the narration script"}.`, `已${source === "asr" ? "通过语音识别" : "从旁白脚本"}生成 ${sub.cues?.length || 0} 条字幕。`));
      if (sub.translation_error) toast(L("Translation warning: ", "翻译提醒：") + sub.translation_error, "error");
    } catch (err) {
      S.subBusy = false; S.modal = { type: "subtitles" }; render();
      toast(err.message, "error");
    }
  }
  async function saveSubtitleStyle() {
    if (S.subBusy) return;
    const style = subtitleStyleFromDom();
    const enabled = !!document.getElementById("subEnabled")?.checked;
    const burn_in = !!document.getElementById("subBurnIn")?.checked;
    S.subBusy = true; render();
    try {
      await postSubtitles("style", { style });
      await postSubtitles("toggle", { enabled, burn_in });
      S.subBusy = false; S.modal = { type: "subtitles" }; render();
      toast(L("Subtitle style and visibility applied. Timeline preview and exports now use them.", "字幕样式与显示设置已应用；时间线预览和导出都会使用这些设置。"));
    } catch (err) { S.subBusy = false; S.modal = { type: "subtitles" }; render(); toast(err.message, "error"); }
  }
  async function saveSubtitleCues() {
    if (S.subBusy) return;
    const rows = Array.from(document.querySelectorAll(".vs-cue-row"));
    const cues = [];
    for (const row of rows) {
      const fld = n => row.querySelector(`[data-cue-field="${n}"]`);
      const start = Number(fld("start")?.value), end = Number(fld("end")?.value);
      const zh = (fld("zh")?.value || "").trim(), en = (fld("en")?.value || "").trim();
      if (!Number.isFinite(start) || !Number.isFinite(end) || end <= start) { toast(L("Every cue needs numeric start and end times with start < end.", "每条字幕都需要数字开始/结束时间，且开始早于结束。"), "error"); return; }
      if (!zh && !en) { toast(L("A subtitle cue cannot have both text fields empty.", "字幕的中英文文本不能同时为空。"), "error"); return; }
      const texts = {}; if (zh) texts.zh = zh; if (en) texts.en = en;
      cues.push({ id: row.dataset.cueId, scene_id: row.dataset.scene || null, line_id: row.dataset.line || null, kind: row.dataset.kind || "script", start, end, texts });
    }
    if (!cues.length) { toast(L("There are no subtitle cues to save.", "没有可保存的字幕。"), "error"); return; }
    const language = document.getElementById("subLang")?.value || subState().language;
    S.subBusy = true; render();
    try {
      await postSubtitles("cues", { cues, language });
      const orig = origLang(), other = orig === "zh" ? "en" : "zh";
      if ((language === other || language === "bilingual") && (S.project.subtitles?.cues || []).some(c => !(c.texts || {})[other])) {
        await postSubtitles("language", { language });
      }
      S.subBusy = false; S.modal = { type: "subtitles" }; render();
      toast(L("Subtitle text and timings saved.", "字幕文本与时间已保存。"));
    } catch (err) { S.subBusy = false; S.modal = { type: "subtitles" }; render(); toast(err.message, "error"); }
  }
  async function handleAction(action, el, ev) {
    if (S.contextMenu) S.contextMenu = null;
    switch (action) {
      case "close-modal": S.modal = null; render(); return;
      case "close-studio": closeStudio(); return;
      case "open-asset": {
        const a = findAsset(el.dataset.asset); if (!a) { toast(L("Asset not found.", "找不到该素材。")); return; }
        S.modal = { type: "asset", assetId: a.id }; render(); return;
      }
      case "sync-paid-create": {
        const ids = String(el.dataset.clips || "").split(",").map(x => x.trim()).filter(Boolean);
        if (!ids.length) { toast(L("No voice clip is available for a paid re-sync request.", "没有可用于付费重新同步的语音片段。")); return; }
        const ctx = voiceContextForClip(ids[0]); const voiceId = ctx?.currentVoice || "";
        if (!voiceId) { toast(L("Could not determine the voice for these clips. Open Voice Studio from the clip instead.", "无法确定这些片段的音色，请从片段打开配音工作室处理。")); return; }
        try {
          const data = await api("/api/video/proposal", { body: { project_id: S.project.id, kind: "revoice", payload: { clip_ids: ids, scope: "clip", voice_id: voiceId, source: "scene-sync-request" } } });
          await refreshProject({ render: false }); S.modal = null; S.agentView = "chat"; S._scrollChat = true; render();
          const cost = data?.proposal?.cost; toast((data?.proposal?.summary || "") + (cost ? ` · ${cost.symbol || ""}${cost.amount}` : "") + L(" — a paid review card was created, nothing charged yet. Approve it in Video Agent to regenerate these voice lines, then use Voice Studio if you want a target speed.", " · 已创建付费审批卡片，尚未扣费。在视频智能体中批准后会重新生成这些旁白；如需目标速度，可再在配音工作室中微调。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "asset-save": {
        const aid = el.dataset.asset;
        const name = (document.getElementById("vsAssetName")?.value || "").trim();
        if (!name) { toast(L("Asset name cannot be empty.", "素材名称不能为空。")); return; }
        const notes = document.getElementById("vsAssetNotes")?.value || "";
        try {
          const data = await api("/api/video/asset", { body: { project_id: S.project.id, asset_id: aid, action: "update", changes: { name, notes } } });
          applyStateAndSummary(data); S.modal = { type: "asset", assetId: aid }; render();
          toast(L("Asset name and notes saved as a new version.", "素材名称与备注已保存为新版本。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "asset-replace-open": {
        const a = findAsset(el.dataset.asset); if (!a) return;
        if (!["image", "video", "audio"].includes(a.kind) || a.role === "export") { toast(L("This asset cannot be replaced in place.", "此素材不支持原位替换。")); return; }
        const kind = a.kind; const accept = kind === "image" ? ".png,.jpg,.jpeg,.webp,image/*" : kind === "video" ? ".mp4,.mov,.m4v,.webm,video/*" : ".mp3,.wav,.m4a,.aac,.flac,.ogg,audio/*";
        openFilePicker(accept, { type: "asset_replace", assetId: a.id, kind, name: a.name || "" });
        return;
      }
      case "asset-delete-open": {
        const a = findAsset(el.dataset.asset); if (!a) return;
        S.modal = { type: "confirm", action: "asset-delete", danger: true, payload: { asset_id: a.id, name: a.name || "" },
          title: L("Delete this unused asset?", "删除这个未使用素材？"), confirmLabel: L("Delete permanently", "永久删除"),
          message: L("“", "“") + (a.name || a.kind) + L("” will be removed from the media library and its local file deleted. The backend will refuse if any timeline clip, plan reference, pending card or History version still uses it. This cannot be undone.", "”会从素材库移除并删除本地文件。如果任何时间线片段、方案引用、待批准卡片或历史版本仍在使用它，后端会拒绝删除。此操作不可撤销。") };
        render(); return;
      }
      case "open-project-folder": S.contextMenu = null; S.modal = { type: "projectFolder" }; render(); return;
      case "folder-browse": {
        const targetId = el.dataset.target || "";
        try {
          const res = await fetch("/api/folder/select", { method: "POST", headers: { "Content-Type": "application/json" }, body: "{}" });
          const data = await res.json().catch(() => ({}));
          if (data.cancelled) return;
          if (!res.ok || data.ok === false) throw new Error(data.error || L("Could not open the folder picker.", "无法打开文件夹选择窗口。"));
          const input = document.getElementById(targetId); if (input) { input.value = data.path || ""; input.focus(); }
        } catch (err) { toast(err.message || String(err), "error"); }
        return;
      }
      case "project-folder-move": {
        const folder = (document.getElementById("vsProjectFolderInput")?.value || "").trim();
        if (!folder) { toast(L("Choose an empty folder or paste its full path first.", "请先选择空文件夹或粘贴完整路径。")); return; }
        try {
          const data = await api("/api/video/project-folder", { body: { project_id: S.project.id, action: "move", folder } });
          await reloadBootstrap(false); applyStateAndSummary(data); S.modal = null; render();
          toast(L("Project moved. All assets, exports, deliveries, variants and history now live in the new folder.", "项目已迁移；全部素材、导出、交付包、变体缓存和历史都已保存在新文件夹。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "project-folder-default": {
        try {
          const data = await api("/api/video/project-folder", { body: { project_id: S.project.id, action: "default" } });
          await reloadBootstrap(false); applyStateAndSummary(data); S.modal = null; render();
          toast(L("Project moved back to the app's default project library.", "项目已移回应用默认项目库。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "open-lookbook": {
        S.contextMenu = null; S.modal = null; S.agentView = "lookbook"; S._directorCollapsed = false;
        if (el.dataset.scene) S.lookbookSelectedId = el.dataset.scene;
        render(); return;
      }
      case "agent-lookbook-select": { S.lookbookSelectedId = el.dataset.scene || null; render(); return; }
      case "confirm-production-prompt": {
        if (el.disabled) return;
        try { const data = await api("/api/video/production-confirm", { body: { project_id: S.project.id } }); applyStateAndSummary(data); render(); toast(L("Final Prompt & cast confirmed. Picture confirmation and production actions are now unlocked.", "已确认最终 Prompt 与角色；画面确认和制作操作现已解锁。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "revise-production-prompt": {
        const box = document.getElementById("productionPromptText"); const text = String(box ? box.value : (S.productionPromptDraft != null ? S.productionPromptDraft : (S.project?.brief?.prompt || ""))).trim();
        if (!text) { toast(L("The final Prompt cannot be empty.", "最终 Prompt 不能为空。")); return; }
        S.productionPromptDraft = text;
        await startPromptConsult("replan");
        if (S.promptConsult && S.promptConsult.mode === "replan") {
          const seed = L(`I want to revise the final Prompt for this project as one unified change (this may include characters, content or visual style). Below is my edited version. Please use it as the baseline; if my intent or character changes need confirmation, ask me with multiple-choice questions. Then return the complete revised final Prompt for my review. Do not modify the project before I approve the new final Prompt.\n\n`, `我想统一修改当前项目的最终 Prompt（可能涉及人物角色、内容节奏或视觉风格）。下面是我手动修订后的版本，请以它为基准；如果修改意图或人物角色变化需要确认，请用选择题先问我，然后返回完整的修订版最终 Prompt 供我审阅。在我再次批准前不要改动项目。\n\n`) + text;
          await sendPromptConsult(seed);
        }
        return;
      }
      case "start-replan-prompt": { await startPromptConsult("replan"); return; }
      case "lookbook-batch-missing": {
        if (el.disabled) return;
        if (productionGateBlocked()) return;
        await createProposal("batch_keyframes", { source: "lookbook" });
        return;
      }
      case "lookbook-generate": {
        const sid = el.dataset.scene; const scene = findScene(sid); if (!scene) return;
        if (productionGateBlocked()) return;
        const prompt = (document.getElementById(`lbPrompt-${sid}`)?.value || "").trim();
        if (!prompt) { toast(L("Write a static hero still prompt first.", "请先填写静态主画面提示词。")); return; }
        if (el.dataset.busy) return; el.dataset.busy = "1"; el.disabled = true;
        const ok = await createProposal("image", { scene_id: sid, prompt, area: "1K", regen_mode: "prompt_new", source: "lookbook" });
        if (el.isConnected) { delete el.dataset.busy; el.disabled = false; }
        if (ok) toast(L("Still card created as a paid approval item. Approve it in Video Agent; when ready, the new candidate appears here awaiting your confirmation.", "生图卡片已创建，需在 Video Agent 中批准后才调用；生成后会作为新候选出现在这里，等待你确认。"));
        return;
      }
      case "lookbook-refine": {
        const sid = el.dataset.scene; const scene = findScene(sid); if (!scene) return;
        if (productionGateBlocked()) return;
        const lb = (S.lookbook?.scenes || []).find(x => x.scene_id === sid);
        if (!lb?.current_asset_id) { toast(L("There is no current picture to refine yet. Generate a hero still first.", "还没有可微调的当前画面，请先生成主画面。")); return; }
        const instruction = (document.getElementById(`lbRefine-${sid}`)?.value || "").trim();
        if (!instruction) { toast(L("Describe the refinement you want first (for example: make the window rainy, keep faces and pose unchanged).", "请先填写微调要求（例如：窗外改雨天，保持人脸与姿态不变）。")); return; }
        if (el.dataset.busy) return; el.dataset.busy = "1"; el.disabled = true;
        const ok = await createProposal("image", { scene_id: sid, refine_instruction: instruction, regen_mode: "refine_current", source_asset_id: lb.current_asset_id, area: "1K", source: "lookbook" });
        if (el.isConnected) { delete el.dataset.busy; el.disabled = false; }
        if (ok) toast(L("Refine card created (paid image edit). After approval, the refined picture appears as a new candidate; confirm it before H3 uses it.", "微调卡片已创建（付费图像编辑）；批准后新候选会出现在这里，需确认后 H3 才可使用。"));
        return;
      }
      case "lookbook-select": {
        try { const data = await api("/api/video/lookbook", { body: { project_id: S.project.id, action: "select", payload: { scene_id: el.dataset.scene, asset_id: el.dataset.asset } } }); applyStateAndSummary(data); render(); toast(L("Candidate selected. Confirm it explicitly before creating an H3 video card.", "已选用此候选；请明确确认后再创建 H3 视频卡片。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "lookbook-add-extra-ref": {
        if (productionGateBlocked()) return;
        const sid = el.dataset.scene || "", kind = el.dataset.kind || "";
        const assetId = document.getElementById(`lbExtraRef-${kind}-${sid}`)?.value || "";
        const purpose = document.getElementById(`lbExtraPurpose-${kind}-${sid}`)?.value || "";
        if (!assetId) { toast(L("Select an eligible asset from Media first, or upload one.", "请先从素材库选择符合条件的素材，或先上传。")); return; }
        try { const data = await api("/api/video/lookbook", { body: { project_id: S.project.id, action: "add_extra_reference", payload: { scene_id: sid, kind, asset_id: assetId, purpose } } }); applyStateAndSummary(data); render(); toast(L("Reference added to this scene's reference package. If it is a video or audio, check total length limits and confirm the H3 card when ready.", "参考素材已加入本镜参考包。若为短视频或音频，请留意合计时长限制，准备好后再确认 H3 视频卡。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "lookbook-remove-extra-ref": {
        if (productionGateBlocked()) return;
        try { const data = await api("/api/video/lookbook", { body: { project_id: S.project.id, action: "remove_extra_reference", payload: { scene_id: el.dataset.scene || "", kind: el.dataset.kind || "", asset_id: el.dataset.asset || "" } } }); applyStateAndSummary(data); render(); toast(L("Extra reference removed.", "已移除额外参考素材。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "lookbook-ask-reference-coach": {
        const sid = el.dataset.scene || ""; const sc = (S.lookbook?.scenes || []).find(x => x.scene_id === sid); if (!sc || S.chatBusy) return;
        const extras = sc.extra_refs || { images: [], videos: [], audios: [] };
        const summary = ["images", "videos", "audios"].map(k => `${k}: ${(extras[k] || []).map(x => `${x.name || x.asset_id}${x.purpose ? " (" + x.purpose + ")" : ""}`).join(", ") || "none"}`).join("; ");
        const message = L(`Act as a MiniMax H3 reference-asset coach for the current scene. Please review this scene's current reference package and plan what extra references would genuinely help downstream H3 video quality: reference_image for character consistency/multiple characters/wardrobe/props/layout/style (up to 9 images total); reference_video for motion/camera/performance (up to 3 clips, each 2–15s, total ≤15s, MP4/MOV ≤50MB); reference_audio for voice tone/pacing/rhythm (up to 3 clips, total ≤15s, WAV/MP3 ≤15MB). Current scene: ${sid} “${sc.title || ""}”. Current extras: ${summary}. Reference kind: ${sc.reference_kind}; prompt status: ${sc.status}. Give concrete, prioritized suggestions with purposes, explain the step order (final Prompt/cast → reference package → confirm → H3 card), warn that first_frame cannot mix with reference media, and if new images/videos are needed create only pending approval cards — never generate or charge directly. The user can add/remove references in the right-panel Reference Hub.`, `请作为当前镜头的 MiniMax H3 参考素材顾问：检查这一镜已有的参考包，并规划哪些额外参考真正有助于后续 H3 成片质量：reference_image 用于人物一致性/多角色区分/服装/道具/场景/风格（含主图最多 9 张）；reference_video 用于动作/镜头/表演（最多 3 段，单段 2–15 秒，合计 ≤15 秒，MP4/MOV ≤50MB）；reference_audio 用于音色/语气/节奏（最多 3 段，合计 ≤15 秒，WAV/MP3 ≤15MB）。当前镜头：${sid}《${sc.title || ""}》；现有额外参考：${summary}；参考来源类型：${sc.reference_kind}；当前参考状态：${sc.status}。请给出具体、按优先级排序的补充建议，每份素材写清用途，并说明步骤之间的衔接：最终 Prompt/角色 → 参考素材包 → 确认 → H3 视频卡。提醒 first_frame 不能与 reference 素材混用；如需新增图片/视频，只创建待批准的生成卡片，绝不能直接生成或扣费。用户可在右侧 Reference Hub 添加/移除参考。`);
        await sendChat(message); return;
      }
      case "lookbook-set-ref-kind": {
        if (productionGateBlocked()) return;
        try { const data = await api("/api/video/lookbook", { body: { project_id: S.project.id, action: "set_reference_kind", payload: { scene_id: el.dataset.scene, kind: el.dataset.kind === "video" ? "video" : "picture" } } }); applyStateAndSummary(data); render(); toast(el.dataset.kind === "video" ? L("H3 reference source set to key short video. Select and confirm a 2–15s clip to unlock the video card.", "H3 参考来源已切换为关键短视频；请选择并确认一个 2–15 秒短视频后解锁视频卡片。") : L("H3 reference source set to key picture. Confirm the hero still before creating the video card.", "H3 参考来源已切换为关键主图；确认主画面后即可创建视频卡片。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "lookbook-set-video-ref": {
        if (productionGateBlocked()) return;
        const sid = el.dataset.scene;
        const assetId = document.getElementById(`lbVideoRef-${sid}`)?.value || "";
        if (!assetId) { toast(L("Select a 2–15s short video from Media first.", "请先从素材库选择一个 2–15 秒短视频。")); return; }
        try { const data = await api("/api/video/lookbook", { body: { project_id: S.project.id, action: "set_video_reference", payload: { scene_id: sid, asset_id: assetId } } }); applyStateAndSummary(data); render(); toast(L("Key short video confirmed as the H3 reference_video. It is not a locked opening frame and nothing is generated automatically.", "已确认关键短视频作为 H3 的 reference_video 参考；它不锁定首帧，也不会自动开始生成。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "lookbook-approve": {
        if (productionGateBlocked()) return;
        try { const data = await api("/api/video/lookbook", { body: { project_id: S.project.id, action: "approve", payload: { scene_id: el.dataset.scene } } }); applyStateAndSummary(data); render(); const info = (S.lookbook?.scenes || []).find(x => x.scene_id === el.dataset.scene); toast(info?.needs_remake ? L("Picture confirmed. Existing video is marked for remake — create a new H3 card when ready; nothing is charged automatically.", "画面已确认。现有视频已标记为需重做；准备好后请创建新的 H3 卡片，不会自动扣费。") : L("Picture confirmed for H3. You can now create a paid H3 video card and review its prompt and cost.", "已确认作为 H3 依据；现在可以创建付费 H3 视频卡片，并核对提示词与费用。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "redo-last": {
        try { const data = await api("/api/video/version", { body: { project_id: S.project.id, action: "redo" } }); applyStateAndSummary(data); S._lastChatCount = -1; render(); toast(L("Redid the last undone change.", "已重做上一步撤销的修改。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "clip-copy": await copyClipboard(false); return;
      case "clip-cut": await copyClipboard(true); return;
      case "clip-paste": await pasteClipboard(); return;
      case "menu-split": {
        const cid = el.dataset.clip; const f = findClip(cid); if (!f) return;
        if (!(S.playhead > f.clip.start + 0.001 && S.playhead < f.clip.start + f.clip.duration - 0.001)) { toast(L("Move the playhead inside this clip to split it.", "请把播放头移到此片段内部再分割。")); return; }
        try { await editOps([{ op: "split", clip_id: cid, at: S.playhead }], "Split clip at playhead"); toast(L("Clip split at the playhead.", "已在播放头处分割片段。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "menu-duplicate": await duplicateSelectedClips(selectedClipIdsNow(el.dataset.clip)); return;
      case "menu-delete": await deleteSelectedClips(selectedClipIdsNow(el.dataset.clip), false); return;
      case "menu-ripple-delete": await deleteSelectedClips(selectedClipIdsNow(el.dataset.clip), true); return;
      case "menu-toggle-mute": {
        const ids = selectedClipIdsNow(el.dataset.clip); const first = findClip(el.dataset.clip)?.clip; if (!first) return;
        try { await editOps(ids.map(id => ({ op: "set_props", clip_id: id, props: { muted: !first.muted } })), "Toggle clip mute"); toast(first.muted ? L("Clip unmuted.", "片段已取消静音。") : L("Clip muted.", "片段已静音。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "menu-fade-in":
      case "menu-fade-out": {
        const ids = selectedClipIdsNow(el.dataset.clip); const first = findClip(el.dataset.clip)?.clip; if (!first) return;
        const key = action === "menu-fade-in" ? "fade_in" : "fade_out"; const on = Number(first[key] || 0) <= 0;
        try { await editOps(ids.map(id => ({ op: "set_props", clip_id: id, props: { [key]: on ? 0.3 : 0 } })), on ? "Added audio fade" : "Cleared audio fade"); toast(on ? L("0.3s fade added. Open Clip settings for a custom duration.", "已添加 0.3 秒淡入淡出；可在片段高级设置中调整时长。") : L("Fade cleared.", "淡入淡出已清除。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "menu-slide-in": {
        const ids = selectedClipIdsNow(el.dataset.clip); const first = findClip(el.dataset.clip)?.clip; if (!first) return;
        const on = first.transition_in !== "slide";
        try { await editOps(ids.map(id => ({ op: "set_props", clip_id: id, props: { transition_in: on ? "slide" : "none" } })), on ? "Added slide-in transition" : "Removed slide-in transition"); toast(on ? L("Slide transition enabled for the clip entrance.", "已为片段入场启用滑入转场。") : L("Slide transition removed.", "滑入转场已移除。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "menu-toggle-pip": {
        const ids = selectedClipIdsNow(el.dataset.clip); const first = findClip(el.dataset.clip)?.clip; if (!first) return;
        try { await editOps(ids.map(id => ({ op: "set_props", clip_id: id, props: { pip: !first.pip } })), "Toggle picture-in-picture"); toast(!first.pip ? L("Picture-in-picture enabled. Open Clip settings to change width or position.", "已启用画中画；可在片段高级设置中调整宽度与位置。") : L("Picture-in-picture disabled.", "画中画已关闭。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "menu-freeze": {
        const f = findClip(el.dataset.clip); if (!f) return; if (f.clip.asset_kind !== "video") return;
        const on = f.clip.freeze_at == null; const local = Math.max(0, Math.min(f.clip.duration - 0.01, S.playhead - f.clip.start));
        try { await editOps([{ op: "set_props", clip_id: f.clip.id, props: { freeze_at: on ? local : null } }], on ? "Freeze frame" : "Unfreeze frame"); toast(on ? L("Clip now holds a still for its duration. Split or trim it to choose the freeze length.", "此片段现以定格画面播放；可分割/裁剪来决定定格时长。") : L("Motion restored.", "已恢复运动画面。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "open-clip-settings": S.contextMenu = null; S.modal = { type: "clipEditor", clipId: el.dataset.clip }; render(); return;
      case "change-voice": S.contextMenu = null; S.modal = { type: "voiceStudio", clipId: el.dataset.clip, scope: "clip" }; render(); return;
      case "change-voice-cast": {
        S.contextMenu = null;
        let cid = el.dataset.clip || "";
        if (!cid) {
          const castId = el.dataset.cast || "";
          const v = allClips().find(c => c._trackId === "voice" && voiceContextForClip(c.id)?.cast?.id === castId);
          if (v) cid = v.id;
        }
        if (!cid) { toast(L("No generated Voice clip is available to tune yet.", "还没有可调整的已生成配音片段。")); return; }
        S.modal = { type: "voiceStudio", clipId: cid, scope: el.dataset.scope || (el.dataset.cast ? "all" : "clip") }; render(); return;
      }
      case "voice-tune-apply": {
        const cid = el.dataset.clip, scope = document.getElementById("voiceScope")?.value || "clip";
        const ids = scope === "all" ? allClips().filter(c => c._trackId === "voice").map(c => c.id) : [cid];
        if (!ids.length) return;
        const props = { speed: Number(document.getElementById("voiceSpeed")?.value) || 1, pitch: Number(document.getElementById("voicePitch")?.value) || 0,
          volume: Number(document.getElementById("voiceVolume")?.value) ?? 1, fade_in: Number(document.getElementById("voiceFadeIn")?.value) || 0, fade_out: Number(document.getElementById("voiceFadeOut")?.value) || 0 };
        try { await editOps(ids.map(id => ({ op: "set_props", clip_id: id, props })), "Voice studio · free tuning"); S.modal = null; render(); toast(scope === "all" ? L("Free voice tuning applied to all narration clips.", "已对全部旁白应用免费调音。") : L("Free voice tuning applied to this clip.", "已对当前配音片段应用免费调音。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "voice-revoice-request": {
        const cid = el.dataset.clip; const scope = document.getElementById("voiceScope")?.value || "clip"; const voiceId = document.getElementById("voicePick")?.value || "";
        if (!voiceId) { toast(L("Choose a new voice first.", "请先选择新音色。")); return; }
        const ctx = voiceContextForClip(cid);
        try {
          const data = await api("/api/video/proposal", { body: { project_id: S.project.id, kind: "revoice", payload: { clip_id: cid, scope, voice_id: voiceId, cast_id: ctx?.cast?.id || undefined,
            speed: Number(document.getElementById("voiceSpeed")?.value) || 1, pitch: Math.round(Number(document.getElementById("voicePitch")?.value) || 0), volume: Number(document.getElementById("voiceVolume")?.value) ?? 1, source: "ui" } } });
          await refreshProject({ render: false }); S.modal = null; S.agentView = "chat"; S._scrollChat = true; render();
          const cost = data?.proposal?.cost; toast((data?.proposal?.summary || "") + (cost ? ` · ${cost.symbol || ""}${cost.amount}` : "") + " — " + L("review and approve the new card in Video Agent. Nothing was charged yet.", " · 请在视频智能体中核对并批准新卡片；目前未扣费。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "clip-editor-save": {
        const cid = el.dataset.clip; const f = findClip(cid); if (!f) return;
        const val = id => document.getElementById(id)?.value;
        const chk = id => document.getElementById(id)?.checked;
        const props = { name: (val("ceName") || "").trim() };
        if (f.track.type === "video") {
          Object.assign(props, { opacity: Number(val("ceOpacity")), fit: val("ceFit"), brightness: Number(val("ceBrightness")) || 0, contrast: Number(val("ceContrast")) || 1, saturation: Number(val("ceSaturation")) ?? 1,
            zoom: Number(val("ceZoom")) || 1, pan_x: Number(val("cePanX")) || 0, pan_y: Number(val("cePanY")) || 0, transition_in: val("ceTIn") || "none", transition_out: val("ceTOut") || "none",
            transition_dur: Number(val("ceTDur")) || 0.3, pip: !!chk("cePip"), pip_width_pct: Number(val("cePipW")) || 32, pip_x_pct: Number(val("cePipX")) ?? 64, pip_y_pct: Number(val("cePipY")) ?? 6 });
          if (f.clip.asset_kind === "video") props.freeze_at = String(val("ceFreeze") ?? "").trim() === "" ? null : Number(val("ceFreeze"));
        }
        if (document.getElementById("ceVolume")) Object.assign(props, { volume: Number(val("ceVolume")), muted: !!chk("ceMuted"), fade_in: Number(val("ceFadeIn")) || 0, fade_out: Number(val("ceFadeOut")) || 0, speed: Number(val("ceSpeed")) || 1, pitch: Number(val("cePitch")) || 0, duck_under_voice: !!chk("ceDuck") });
        try { await editOps([{ op: "set_props", clip_id: cid, props }], "Clip settings updated"); S.modal = null; render(); toast(L("Clip settings saved.", "片段设置已保存。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "menu-replace-open": S.contextMenu = null; S.modal = { type: "replaceMedia", clipId: el.dataset.clip }; render(); return;
      case "replace-media-submit": {
        try { await editOps([{ op: "swap_asset", clip_id: el.dataset.clip, asset_id: el.dataset.asset }], "Replaced clip media"); S.modal = null; render(); toast(L("Clip media replaced; timing and effects kept.", "片段素材已更换；时长、位置与效果保留。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "track-toggle-lock": case "track-toggle-hidden": case "track-toggle-mute": {
        const tr = (S.project.timeline?.tracks || []).find(t => t.id === el.dataset.track); if (!tr) return;
        const map = { "track-toggle-lock": ["locked", !tr.locked], "track-toggle-hidden": ["hidden", !tr.hidden], "track-toggle-mute": ["muted", !tr.muted] };
        const [key, value] = map[action];
        try { await editOps([{ op: "set_track", track_id: tr.id, [key]: value }], (value ? "Track " + key : "Track " + key + " off")); toast(L("Track setting updated.", "轨道设置已更新。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "track-move-up": case "track-move-down": {
        try { await editOps([{ op: "move_track", track_id: el.dataset.track, direction: action === "track-move-up" ? "up" : "down" }], "Reordered tracks"); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "track-close-gaps": {
        try { await editOps([{ op: "close_gaps", track_id: el.dataset.track }], "Closed gaps on track"); toast(L("Gaps closed on this track.", "此轨道的空隙已消除。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "track-rename-open": S.contextMenu = null; S.modal = { type: "trackRename", trackId: el.dataset.track }; render(); return;
      case "track-rename-submit": {
        const name = (document.getElementById("vsTrackRenameInput")?.value || "").trim(); if (!name) { toast(L("Enter a track name.", "请输入轨道名称。")); return; }
        try { await editOps([{ op: "set_track", track_id: el.dataset.track, name }], "Renamed track"); S.modal = null; render(); toast(L("Track renamed.", "轨道已重命名。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "toggle-director": S._directorCollapsed = !S._directorCollapsed; render(); return;
      case "select-project": await selectProject(el.dataset.id); return;
      case "open-templates": await startPromptConsult("new"); return;
      case "start-new-consult": await startPromptConsult("new"); return;
      case "open-trash": S.modal = { type: "trash" }; render(); return;
      case "open-subtitles": S.modal = { type: "subtitles" }; render(); return;
      case "open-platforms": S.modal = { type: "platforms", selected: null, language: subState().language || origLang() }; render(); return;
      case "ctx-open": { const id = el.dataset.id; S.contextMenu = null; await selectProject(id); return; }
      case "ctx-new-chat": {
        const id = el.dataset.id; S.contextMenu = null;
        try {
          if (!S.project || S.project.id !== id) await selectProject(id);
          await agentAction("new_session", {}, { render: false });
          S.agentView = "chat"; S._scrollChat = true; S.chatFocus = true; render();
          toast(L("New Video Agent chat created in this project.", "已在此项目中新建视频智能体对话。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "ctx-rename": {
        const id = el.dataset.id; const p = projectSummary(id); S.contextMenu = null;
        S.modal = { type: "projectRename", projectId: id, currentName: p?.name || "" }; render(); return;
      }
      case "ctx-open-folder": {
        const id = el.dataset.id; S.contextMenu = null; render();
        try {
          await api("/api/video/project-folder/open", { body: { project_id: id } });
          toast(L("Project folder opened in the file manager.", "已在文件管理器中打开项目所在文件夹。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "ctx-move-folder": {
        const id = el.dataset.id; S.contextMenu = null;
        try {
          if (!S.project || S.project.id !== id) await selectProject(id);
          S.modal = { type: "projectFolder" }; render();
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "project-folder-open": {
        try {
          const r = await api("/api/video/project-folder/open", { body: { project_id: S.project.id } });
          toast(L("Opened folder: ", "已打开文件夹：") + (r.path || S.project.folder?.path || ""));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "ctx-trash": {
        const id = el.dataset.id; const p = projectSummary(id); S.contextMenu = null;
        S.modal = { type: "confirm", action: "trash-project", danger: false, payload: { project_id: id },
          title: L("Move this project to Trash?", "把这个项目移到回收站？"),
          message: L("“", "“") + (p?.name || "") + L("” will disappear from the library but all scenes, media, versions, chats and cards stay recoverable from Trash until you permanently delete it.", "”会从项目库消失，但所有分镜、媒体、版本、对话与卡片都会保留在回收站，可随时恢复；只有永久删除后才会彻底移除。"),
          confirmLabel: L("Move to Trash", "移到回收站") };
        render(); return;
      }
      case "project-rename-submit": {
        const pid = el.dataset.project || S.modal?.projectId; const name = (document.getElementById("vsProjectRenameInput")?.value || "").trim();
        if (!name) { toast(L("Enter a project name.", "请输入项目名称。")); return; }
        try {
          const data = await api("/api/video/projects/rename", { body: { project_id: pid, name } });
          const wasActive = S.project?.id === pid;
          await reloadBootstrap(false);
          S.modal = null; S.contextMenu = null;
          if (wasActive) { applyStateAndSummary(data); render(); } else { if (S.boot.projects) S.boot.projects = data.projects || S.boot.projects; if (!S.project) await selectProject(pid); else render(); }
          toast(L("Project renamed.", "项目已重命名。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "subtitles-generate": {
        const source = document.getElementById("subSource")?.value || "script";
        const language = document.getElementById("subLang")?.value || subState().language;
        if (source === "asr") {
          S.modal = { type: "confirm", action: "subtitles-asr", payload: { language },
            title: L("Transcribe voice clips with ASR?", "使用语音识别转写旁白音频？"),
            message: L("This sends each placed Voice clip to the configured ASR service, which may incur provider charges. Script-based subtitles remain free; transcription replaces the cue text with what the audio actually says.", "这会把已排入时间线的 Voice 片段发送到已配置的语音识别服务，可能产生第三方费用。脚本字幕仍然免费；转写会用音频里实际说出的话替换字幕文本。"),
            confirmLabel: L("Transcribe & generate", "转写并生成") };
          render(); return;
        }
        await generateSubtitlesFromModal("script", language); return;
      }
      case "subtitles-preset": applySubtitlePreset(el.dataset.preset); return;
      case "subtitles-style-save": await saveSubtitleStyle(); return;
      case "subtitles-cues-save": await saveSubtitleCues(); return;
      case "subtitles-clear-open": S.modal = { type: "confirm", action: "subtitles-clear", danger: true,
        title: L("Clear all subtitles?", "清除全部字幕？"), message: L("All generated cues and their translations will be removed from this project. Previous versions remain restorable from History, but the current subtitle state will be empty.", "所有字幕及译文都会从当前项目中移除。历史版本仍可在历史记录中恢复，但当前字幕将为空。"), confirmLabel: L("Clear subtitles", "清除字幕") }; render(); return;
      case "platforms-export-submit": {
        if (S.platformBusy) return;
        const plats = Array.from(document.querySelectorAll(".vs-platform-card input[type=checkbox]:checked")).map(x => x.id.replace(/^pf_/, ""));
        if (!plats.length) { toast(L("Select at least one platform.", "请至少选择一个平台。")); return; }
        const language = document.getElementById("platformLang")?.value || subState().language || origLang();
        S.platformBusy = true; S.modal = { type: "platforms", selected: plats, language }; render();
        try {
          const data = await api("/api/video/deliveries", { body: { project_id: S.project.id, action: "export", platforms: plats, language } });
          applyStateAndSummary(data); S.platformBusy = false; S.modal = { type: "platforms", selected: plats, language }; render();
          toast(L(`Built ${plats.length} platform package(s) with captions, covers, metadata and validation reports.`, `已生成 ${plats.length} 个平台交付包，包含字幕、封面、元数据与验证报告。`));
        } catch (err) { S.platformBusy = false; S.modal = { type: "platforms", selected: plats, language }; render(); toast(err.message, "error"); }
        return;
      }
      case "open-audio": S.tab = "audio"; S.audioSub = el.dataset.sub === "music" ? "music" : "cast"; render(); return;
      case "audio-subtab": S.audioSub = el.dataset.sub === "music" ? "music" : "cast"; render(); return;
      case "finish-pending": await runFinishLoop(); return;
      case "open-agent": S.agentView = "chat"; S._directorCollapsed = false; S._scrollChat = true; render(); return;
      case "scroll-visuals": { const v = document.getElementById("vsVisuals"); if (v) v.scrollIntoView({ behavior: "smooth", block: "start" }); return; }
      case "trash-project": {
        S.modal = { type: "confirm", action: "trash-project", danger: false,
          title: L("Move this project to Trash?", "把这个项目移到回收站？"),
          message: L("The project disappears from the library immediately, but all scenes, media, versions, chats and cards stay recoverable from Trash. You can restore it at any time before permanently deleting it.", "项目会立刻从项目库消失，但所有分镜、媒体、版本、对话与卡片都会保留在回收站，可随时恢复；只有永久删除后才会彻底移除。"),
          confirmLabel: L("Move to Trash", "移到回收站") };
        render(); return;
      }
      case "trash-restore": {
        try {
          const data = await api("/api/video/trash/restore", { body: { trash_id: el.dataset.trash } });
          await reloadBootstrap(false);
          await selectProject(data.project.id);
          toast(L("Project restored from Trash with all media, versions and chats.", "项目已从回收站恢复，媒体、版本与对话完整保留。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "trash-delete": {
        S.modal = { type: "confirm", action: "trash-delete", danger: true, payload: { trash_id: el.dataset.trash },
          title: L("Permanently delete this project?", "永久删除这个项目？"),
          message: L("This cannot be undone. All local files for this project — media, versions, chats and cards — will be permanently removed. Completed API charges are never refunded.", "此操作无法撤销。项目的所有本地文件——媒体、版本、对话和卡片——都会被永久删除。已完成的 API 费用不会退还。"),
          confirmLabel: L("Delete forever", "永久删除") };
        render(); return;
      }
      case "trash-empty": {
        S.modal = { type: "confirm", action: "trash-empty", danger: true,
          title: L("Empty Trash permanently?", "清空回收站？"),
          message: L("Every project in Trash will be permanently deleted from this computer, including all media and history. This cannot be undone.", "回收站中的所有项目及媒体、历史都会被永久删除，且无法撤销。"),
          confirmLabel: L("Empty Trash", "清空回收站") };
        render(); return;
      }
      case "agent-chat-tab": {
        const nextTab = el.dataset.tab === "log" ? "log" : "conversation";
        if (S.agentChatTab !== nextTab) { S.agentChatTab = nextTab; S._scrollChat = true; render(); }
        return;
      }
      case "agent-questions-toggle": { const wrap = el.closest(".vs-agent-chat-body"); toggleAgentQuestions(wrap); return; }
      case "agent-questions-close": { const wrap = el.closest(".vs-agent-chat-body"); closeAgentQuestions(wrap); const bubble = wrap?.querySelector(".vs-agent-question-bubble"); if (bubble) bubble.focus(); return; }
      case "agent-question-jump": {
        const wrap = el.closest(".vs-agent-chat-body"); const idx = el.dataset.msgIndex;
        const row = wrap?.querySelector(`.vs-msg[data-agent-msg-index="${idx}"]`), scroller = wrap?.querySelector("#vsDirectorScroll");
        if (row && scroller) {
          const r = scroller.getBoundingClientRect(), rr = row.getBoundingClientRect();
          scroller.scrollTo({ top: Math.max(0, scroller.scrollTop + (rr.top - r.top) - 18), behavior: "smooth" });
          row.classList.remove("vs-msg-flash"); void row.offsetWidth; row.classList.add("vs-msg-flash");
          setTimeout(() => row.classList.remove("vs-msg-flash"), 1400);
          wrap.querySelectorAll(".vs-agent-question-item").forEach(item => { const on = item.dataset.msgIndex === idx; item.classList.toggle("active", on); if (on) item.setAttribute("aria-current", "true"); else item.removeAttribute("aria-current"); });
        }
        closeAgentQuestions(wrap); return;
      }
      case "agent-view": S.agentView = ["history", "monitor", "chat", "lookbook"].includes(el.dataset.view) ? el.dataset.view : "chat"; if (S.agentView !== "chat") S.editingMessageId = null; if (S.agentView !== "history") S.agentSearch = ""; render(); return;
      case "agent-new-chat": {
        try {
          S.agentView = "chat"; S.agentChatTab = "conversation"; S.editingMessageId = null; S.editingPromptDraft = ""; S.chatDraft = ""; S.composerChips = [];
          await agentAction("new_session", {}, { render: false });
          S._scrollChat = true; S.chatFocus = true; render();
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "agent-select-session": {
        try {
          S.agentView = "chat"; S.agentChatTab = "conversation"; S.editingMessageId = null; S.editingPromptDraft = "";
          await agentAction("select_session", { session_id: el.dataset.session }, { render: false });
          S._scrollChat = true; render();
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "agent-rename-session": S.modal = { type: "agentRename", sessionId: el.dataset.session }; render(); return;
      case "agent-rename-submit": {
        const title = (document.getElementById("vsAgentRenameInput")?.value || "").trim();
        if (!title) { toast(L("Give the chat a title first.", "请先填写对话名称。")); return; }
        try {
          await agentAction("rename_session", { session_id: el.dataset.session, title });
          S.modal = null; render(); toast(L("Chat renamed.", "对话已重命名。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "agent-delete-session": {
        const s = agentSessions().find(x => x.id === el.dataset.session);
        S.modal = { type: "confirm", action: "agent-delete-session", danger: true, payload: { session_id: el.dataset.session },
          title: L("Delete this chat?", "删除这段对话？"),
          message: L("This permanently removes the chat branch and its restore points: “", "这会永久删除这段对话分支及其恢复点：“") + (s?.title || "") + L("”. Your project files and version history are not deleted.", "”。项目文件和历史版本不会被删除。"),
          confirmLabel: L("Delete chat", "删除对话") };
        render(); return;
      }
      case "agent-restore-point-open": {
        const s = agentSessions().find(x => x.id === el.dataset.session);
        const rp = (s?.restore_points || []).find(x => x.id === el.dataset.point);
        S.modal = { type: "confirm", action: "agent-restore-point", danger: false, payload: { session_id: el.dataset.session, restore_point_id: el.dataset.point },
          title: L("Restore this agent branch?", "恢复这个智能体分支？"),
          message: L("The project plan/timeline and this chat will return to the selected restore point: “", "项目方案/时间线与当前对话将回到所选恢复点：“") + (rp?.prompt_preview || "") + L("”. Pending cards will be marked stale; the branch you leave is saved as another restore point. Completed paid media stays in Media and charges are not refunded.", "”。待批准的卡片会标记为失效；你离开的当前分支会另存为新的恢复点。已完成的付费媒体仍在素材库，费用不会退还。"),
          confirmLabel: L("Restore branch", "恢复分支") };
        render(); return;
      }
      case "edit-prompt": {
        const m = (activeAgentSession()?.messages || []).find(x => x.id === el.dataset.message);
        if (!m) return;
        S.agentView = "chat"; S.editingMessageId = m.id; S.editingPromptDraft = m.content || ""; S._focusPromptEdit = true; S._scrollChat = true;
        render(); return;
      }
      case "prompt-edit-cancel": S.editingMessageId = null; S.editingPromptDraft = ""; S.chatFocus = true; render(); return;
      case "prompt-edit-submit": await submitPromptEdit(el); return;
      case "agent-suggestion": S.chatDraft = el.dataset.text || ""; S.agentView = "chat"; S.chatFocus = true; render(); return;
      case "open-new-project": await startPromptConsult("new"); return;
      case "toggle-auto-produce": {
        if (!S.project) return;
        const nextAuto = !S.project.auto_produce;
        try {
          const data = await api("/api/video/meta", { body: { project_id: S.project.id, fields: { auto_produce: nextAuto } } });
          applyStateAndSummary(data); render();
          if (nextAuto) startPolling();
          toast(nextAuto
            ? L("Auto-produce enabled. Free local steps run automatically; paid steps only create review cards and wait for your approval.", "自动制作已开启：免费本地步骤会自动执行；付费步骤只会创建待批准卡片，等你批准后才执行。")
            : L("Auto-produce paused. Nothing new will run or be created automatically.", "自动制作已暂停：不会自动执行或创建新的步骤。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "open-finished": {
        const ex = [...(S.project?.assets || [])].filter(a => a.kind === "export" || a.role === "export")
          .sort((a, b) => String(b.created_at || "").localeCompare(String(a.created_at || "")))[0];
        if (!ex) { toast(L("No exported video is available yet.", "还没有可查看的导出成片。")); return; }
        S.modal = { type: "asset", assetId: ex.id }; render(); return;
      }
      case "new-project-submit": await createProjectFromModal(); return;
      case "new-from-template": {
        S.modal = { type: "newProject", region: S.project?.region || "cn" };
        render(); return;
      }
      case "open-settings": S.modal = { type: "settings" }; render(); return;
      case "tab": {
        if (S.playing) stopPlayback(false);
        let tab = el.dataset.tab || "produce";
        if (tab === "plan") tab = "produce";
        if (tab === "versions") tab = "history";
        if (tab === "cast") { tab = "audio"; S.audioSub = "cast"; }
        if (tab === "music") { tab = "audio"; S.audioSub = "music"; }
        if (tab === "templates") { S.modal = { type: "templates" }; render(); return; }
        if (el.dataset.sub === "music" || el.dataset.sub === "cast") S.audioSub = el.dataset.sub;
        S.tab = tab;
        render();
        const main = document.getElementById("vsMain"); if (main) main.scrollTop = 0;
        return;
      }
      case "open-format-modal": {
        const f = S.project.format || {};
        S.modal = { type: "format", width: f.width, height: f.height, fps: f.fps, preview: null };
        render(); return;
      }
      case "open-region-modal": S.modal = { type: "region", region: S.project.region || "cn" }; render(); return;
      case "undo-last": {
        try {
          const data = await api("/api/video/version", { body: { project_id: S.project.id, action: "undo" } });
          applyStateAndSummary(data); S._lastChatCount = -1; S._scrollChat = true; render();
          toast(L("Undid the last change by restoring the previous snapshot.", "已恢复到上一个快照，撤销了上一步。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "export-mp4": {
        if (S.exporting) return;
        if (!timelineHasAudibleAudio()) {
          const missing = missingNarrationCount();
          S.modal = { type: "confirm", action: "export-mp4-silent", danger: true,
            title: L("Export a silent video?", "导出无声视频？"), confirmLabel: L("Still export silent MP4", "仍然导出无声 MP4"),
            message: missing
              ? L(`The timeline currently has no playable sound. ${missing} narration line(s) still have no voice audio. The exported MP4 will be silent. Generate narration first (free Edge TTS first pass; a paid fallback still needs approval) for a video with sound.`, `当前时间线没有任何可播放的声音：还有 ${missing} 句旁白没有配音。现在导出的 MP4 会是无声的。建议先用免费的 Edge TTS 生成首次旁白（如免费工具失败，付费备用仍需批准），再导出有声视频。`)
              : L("The timeline currently has no playable sound: there are no narration, music or audio-bearing video clips, or they are muted at volume 0. The exported MP4 will be silent. Add sound first for a video with audio.", "当前时间线没有任何可播放的声音：没有旁白、音乐或带声音的视频，或它们已被静音/音量为 0。现在导出的 MP4 会是无声的。请先添加声音，再导出有声视频。") };
          render(); return;
        }
        await exportMp4Now();
        return;
      }
      case "plan-deepseek": await startPromptConsult("replan"); return;
      case "answer-plan-questions": {
        const qs = (S.project?.plan?.unresolved_questions || []).slice();
        if (!qs.length) return;
        S.modal = { type: "planAnswers", questions: qs }; render(); return;
      }
      case "plan-answers-submit": {
        const p = S.project; if (!p || S.planBusy) return;
        const qs = S.modal?.questions || [];
        const areas = Array.from(document.querySelectorAll("[data-plan-answer]"));
        const answers = areas.map(t => String(t.value || "").trim());
        if (!qs.length || answers.length !== qs.length || answers.some(x => !x)) { toast(L("Answer every question so DeepSeek can finalize the plan.", "请回答全部问题，DeepSeek 才能确定并完善方案。")); return; }
        const instructions = "The user answered the planning questions. Keep the existing brief and revise the complete production plan using these answers (they may include subtitle language / burn-in / style choices; set subtitle_plan accordingly and remove resolved questions).\n" + qs.map((q, i) => `Q${i + 1}: ${q}\nA${i + 1}: ${answers[i]}`).join("\n");
        S.modal = null; S.planBusy = true; S.chatBusy = true; S._scrollChat = true; render();
        try {
          const data = await api("/api/video/plan", { body: { project_id: p.id, action: "generate", instructions, model: "flash" } });
          applyStateAndSummary(data); S.tab = "produce";
          const left = (data.project?.plan?.unresolved_questions || []).length;
          toast(left ? L("Plan updated; a few questions still need your confirmation.", "方案已更新，但仍有待确认的问题。") : L("Answers applied — the plan is refined and ready; automatic subtitles are included before export.", "已应用你的回答并更新方案；成片前会自动生成字幕。"));
        } catch (err) { toast(err.message, "error"); }
        finally { S.planBusy = false; S.chatBusy = false; S._scrollChat = true; render(); }
        return;
      }
      case "edit-plan": S.modal = { type: "planEdit" }; render(); return;
      case "plan-generate-submit": {
        const instructions = (document.getElementById("pgInstructions")?.value || "").trim();
        const model = document.getElementById("pgModel")?.value || "flash";
        S.modal = null; S.planBusy = true; S.chatBusy = true; S._scrollChat = true; render();
        try {
          const data = await api("/api/video/plan", { body: { project_id: S.project.id, action: "generate", instructions, model } });
          applyStateAndSummary(data); S.tab = "produce"; toast(L("Video Agent drafted a fresh plan. Review every scene and fact-check note before approving.", "视频智能体已起草新方案。批准前请核对每个镜头和事实核对备注。"));
        } catch (err) { toast(err.message, "error"); }
        finally { S.planBusy = false; S.chatBusy = false; S._scrollChat = true; render(); }
        return;
      }
      case "plan-editor-submit": {
        try {
          const p = clone(S.project.plan || {});
          p.title = (document.getElementById("peTitle")?.value || "").trim() || p.title;
          p.logline = (document.getElementById("peLogline")?.value || "").trim();
          p.assumptions = (document.getElementById("peAssumptions")?.value || "").split(/\r?\n/).map(s => s.trim()).filter(Boolean);
          p.unresolved_questions = (document.getElementById("peQuestions")?.value || "").split(/\r?\n/).map(s => s.trim()).filter(Boolean);
          p.music = { ...(p.music || {}), direction: (document.getElementById("peMusic")?.value || "").trim() };
          const origScenes = p.scenes || [];
          p.scenes = Array.from(document.querySelectorAll("[data-edit-scene]")).map((block, i) => {
            const orig = origScenes[i] || {};
            const fld = n => block.querySelector(`[data-field="${n}"]`);
            const lines = (fld("lines")?.value || "").split(/\r?\n/).map(s => s.trim()).filter(Boolean).map((line, j) => {
              const m = line.match(/^\[([^\]]+)\]\s*(.*)$/);
              const cid = m ? m[1].trim() : ((p.cast?.[0]?.id) || "");
              const text = m ? m[2].trim() : line;
              const prev = (orig.lines || []).find(l => l.cast_id === cid && l.text === text);
              return { id: (orig.lines || [])[j]?.id || `s${i + 1}_l${j + 1}`, cast_id: cid, text,
                ...(prev?.audio_asset_id ? { audio_asset_id: prev.audio_asset_id } : {}) };
            });
            const manimText = (fld("manim")?.value || "").trim();
            let manimSpec;
            if (manimText) {
              try { manimSpec = JSON.parse(manimText); }
              catch (err) { throw new Error(L(`Scene ${i + 1}: Manim scoreboard is not valid JSON — `, `镜头 ${i + 1}：Manim 动画分镜不是有效 JSON — `) + err.message); }
              if (!manimSpec || typeof manimSpec !== "object" || Array.isArray(manimSpec)) throw new Error(L(`Scene ${i + 1}: Manim scoreboard must be a JSON object.`, `镜头 ${i + 1}：Manim 动画分镜必须是 JSON 对象。`));
            }
            const h3Text = (fld("h3_shot")?.value || "").trim();
            let h3Spec;
            if (h3Text) {
              try { h3Spec = JSON.parse(h3Text); }
              catch (err) { throw new Error(L(`Scene ${i + 1}: H3 shot plan is not valid JSON — `, `镜头 ${i + 1}：H3 分镜规划不是有效 JSON — `) + err.message); }
              if (!h3Spec || typeof h3Spec !== "object" || Array.isArray(h3Spec)) throw new Error(L(`Scene ${i + 1}: H3 shot plan must be a JSON object.`, `镜头 ${i + 1}：H3 分镜规划必须是 JSON 对象。`));
            }
            const htmlText = (fld("html")?.value || "").trim();
            let htmlSpec;
            if (htmlText) {
              try { htmlSpec = JSON.parse(htmlText); }
              catch (err) { throw new Error(L(`Scene ${i + 1}: HTML scoreboard is not valid JSON — `, `镜头 ${i + 1}：HTML 动效分镜不是有效 JSON — `) + err.message); }
              if (!htmlSpec || typeof htmlSpec !== "object" || Array.isArray(htmlSpec)) throw new Error(L(`Scene ${i + 1}: HTML scoreboard must be a JSON object.`, `镜头 ${i + 1}：HTML 动效分镜必须是 JSON 对象。`));
            }
            const resolvedMode = fld("visual_mode")?.value || "generated";
            const visualMode = resolvedMode === "manim" ? (!manimText && orig.visual_mode !== "manim" ? "generated" : "manim") : (resolvedMode === "html" ? (!htmlText && orig.visual_mode !== "html" ? "generated" : "html") : "generated");
            const updated = { ...orig, title: (fld("title")?.value || "").trim() || orig.title, duration_sec: Number(fld("duration")?.value) || orig.duration_sec || 10,
              lines, on_screen_text: (fld("on_screen_text")?.value || "").trim(), audio_cue: fld("audio_cue")?.value || "",
              visual_prompt: (fld("visual_prompt")?.value || "").trim(), video_prompt: (fld("video_prompt")?.value || "").trim(),
              image_prompt: (fld("image_prompt")?.value || "").trim(), h3_anchor_mode: fld("h3_anchor_mode")?.value === "reference" ? "reference" : "first_frame",
              teaching_note: (fld("teaching_note")?.value || "").trim(), visual_mode: visualMode };
            if (manimSpec) updated.manim = manimSpec;
            else delete updated.manim;
            if (htmlSpec) updated.html = htmlSpec;
            else delete updated.html;
            if (h3Spec) updated.h3_shot = h3Spec;
            else delete updated.h3_shot;
            return updated;
          });
          p.design_system = { ...(p.design_system || {}), preset: document.getElementById("peDesignPreset")?.value || p.design_system?.preset || "paper", font: document.getElementById("peDesignFont")?.value || p.design_system?.font || "sans" };
          const data = await api("/api/video/plan", { body: { project_id: S.project.id, action: "save", plan: p, label: "Edited plan" } });
          S.modal = null; applyStateAndSummary(data); render();
          toast(L("Plan draft saved. Approve it when you are happy with the storyboard.", "方案草案已保存；确认分镜后请点批准。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "approve-plan": {
        try {
          const data = await api("/api/video/plan", { body: { project_id: S.project.id, action: "approve" } });
          applyStateAndSummary(data); render();
          toast(L("Plan approved. Each paid generation still needs its own change-card approval.", "方案已批准；每次付费生成仍需单独批准变化卡片。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "save-brief":
      case "save-brief-rebuild": {
        const brief = briefFromForm();
        if (!brief.topic) { toast(L("The topic cannot be empty.", "课题不能为空。")); return; }
        try {
          let data = await api("/api/video/meta", { body: { project_id: S.project.id, fields: { brief } } });
          if (action === "save-brief-rebuild") {
            data = await api("/api/video/plan", { body: { project_id: S.project.id, action: "reset" } });
            toast(L("Brief saved and starter plan rebuilt from your brief.", "说明已保存，并已按你的想法重建起步方案。"));
          } else {
            toast(L("Brief saved.", "说明已保存。"));
          }
          applyStateAndSummary(data); render();
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "reset-starter":
        S.modal = { type: "confirm", action: "reset-starter", title: L("Rebuild starter plan?", "重建起步方案？"), message: L("This replaces the current plan draft with a simple starter outline built from your brief. Your previous plan stays in Versions and can be restored. No paid generation is triggered.", "这会按当前说明重建一份简单的起步方案草案。旧方案保留在历史版本中，可恢复。不会触发任何付费生成。"), confirmLabel: L("Rebuild draft", "重建草案") };
        render(); return;
      case "scene-voice": await createProposal("tts", { scene_id: el.dataset.scene, line_id: el.dataset.line }); return;
      case "voice-batch": {
        const p = S.project; if (!p) return;
        if ((p.jobs || []).some(j => ["queued", "running"].includes(j.status) && ["edge_tts", "batch_tts"].includes(j.kind))) {
          toast(L("Narration is already generating. Watch its progress in the Video Agent panel.", "旁白正在生成，可在右侧视频智能体查看进度。")); return;
        }
        if ((p.proposals || []).some(x => x.status === "pending" && x.kind === "batch_tts")) {
          S.agentView = "chat"; S.agentChatTab = "conversation"; S._pendingScrollProposals = true; render();
          toast(L("Free Edge TTS could not cover all lines. A paid fallback narration card is waiting in Video Agent; review its cost and approve there if you want premium voices.", "免费 Edge TTS 未能覆盖全部台词。右侧有付费备用旁白卡片，可核对报价后决定是否批准。")); return;
        }
        const missing = missingNarrationCount(p);
        if (!missing) { toast(L("All narration lines already have voice audio.", "所有旁白都已有配音。")); return; }
        if (el.dataset.busy) return;
        const oldHtml = el.innerHTML; el.dataset.busy = "1"; el.disabled = true;
        el.innerHTML = `<span class="vs-spinner" style="width:12px;height:12px"></span>${L("Starting free Edge TTS…", "正在启动免费 Edge TTS…")}`;
        try {
          let proposalId = (p.proposals || []).find(x => x.status === "pending" && x.kind === "edge_tts")?.id;
          if (!proposalId) {
            const created = await api("/api/video/proposal", { body: { project_id: p.id, kind: "edge_tts", payload: { source: "ui" } } });
            proposalId = created.proposal?.id;
          }
          if (!proposalId) throw new Error(L("Could not create the free narration batch.", "无法创建免费旁白批次。"));
          const data = await api("/api/video/proposal/approve", { body: { project_id: p.id, proposal_id: proposalId } });
          applyStateAndSummary(data); render(); startPolling();
          toast(L("Free Edge TTS narration started. No MiniMax credits are used for this first pass; completed lines are saved immediately.", "免费 Edge TTS 旁白已开始生成，本次不消耗 MiniMax 额度；完成的句子会立即保存。"));
        } catch (err) {
          toast((L("Could not start free narration: ", "无法启动免费旁白：") + (err.message || String(err))), "error");
          if (el.isConnected) { delete el.dataset.busy; el.disabled = false; el.innerHTML = oldHtml; }
        }
        return;
      }
      case "scene-manim": {
        const scene = findScene(el.dataset.scene); if (!scene) { toast(L("Scene not found.", "找不到镜头。")); return; }
        if (manimRuntime().available === false) {
          toast(L("Local Manim needs setup: ", "本地 Manim 尚未就绪：") + (manimRuntime().install_hint || ""));
          return;
        }
        S.modal = { type: "manimProposal", sceneId: scene.id, quality: "standard" };
        render(); return;
      }
      case "manim-proposal-submit": {
        const scene = findScene(el.dataset.scene); if (!scene) return;
        if (el.dataset.busy) return;
        const spec = clone(scene.manim && typeof scene.manim === "object" ? scene.manim : {});
        const theme = document.getElementById("mmTheme")?.value; if (theme) spec.theme = theme;
        const quality = document.getElementById("mmQuality")?.value === "draft" ? "draft" : "standard";
        if (!Array.isArray(spec.beats) || !spec.beats.length) { toast(L("This scene has no Manim beats yet. Add a scoreboard in Edit plan first.", "这个镜头还没有 Manim 动画分镜，请先在“编辑方案”中补充。")); return; }
        const oldHtml = el.innerHTML; el.dataset.busy = "1"; el.disabled = true;
        el.innerHTML = `<span class="vs-spinner" style="width:12px;height:12px"></span>${L("Creating free review card…", "正在创建免费卡片…")}`;
        const ok = await createProposal("manim", { scene_id: scene.id, spec, quality }, { closeModal: true });
        if (!ok && el.isConnected) { el.disabled = false; delete el.dataset.busy; el.innerHTML = oldHtml; }
        return;
      }
      case "manim-batch": {
        if (el.disabled) return;
        const st = batchWorkflowState();
        const valid = st.manimScenes.filter(manimHasBeats);
        const missing = valid.filter(s => !sceneManimReady(s));
        const pendingIds = new Set((S.project.proposals || []).filter(x => x.status === "pending" && x.kind === "manim").map(x => x.params?.scene_id));
        const targets = (missing.length ? missing : valid).filter(s => !pendingIds.has(s.id)).map(s => s.id);
        if (!targets.length) { toast(L("No Manim scenes are ready to render right now.", "目前没有可渲染的 Manim 镜头。")); return; }
        const oldHtml = el.innerHTML; el.disabled = true;
        el.innerHTML = `<span class="vs-spinner" style="width:12px;height:12px"></span>${L("Creating free Manim card…", "正在创建免费 Manim 卡片…")}`;
        const ok = await createProposal("batch_manim", { scene_ids: targets, quality: "standard", source: "ui" });
        if (!ok && el.isConnected) { el.disabled = false; el.innerHTML = oldHtml; }
        return;
      }
      case "scene-html": {
        const scene = findScene(el.dataset.scene); if (!scene) { toast(L("Scene not found.", "找不到镜头。")); return; }
        if ((S.boot?.html_runtime || {}).available === false) { toast(L("Local HTML renderer needs setup: ", "本地 HTML 渲染器尚未就绪：") + (S.boot?.html_runtime?.install_hint || "")); return; }
        S.modal = { type: "htmlProposal", sceneId: scene.id }; render(); return;
      }
      case "html-proposal-submit": {
        const scene = findScene(el.dataset.scene); if (!scene || el.dataset.busy) return;
        const quality = document.getElementById("htmlQuality")?.value === "draft" ? "draft" : "standard";
        if (!htmlHasBeats(scene)) { toast(L("This scene has no HTML beats yet. Add a scoreboard in Edit plan first.", "这个镜头还没有 HTML 动效分镜，请先在“编辑方案”中补充。")); return; }
        el.dataset.busy = "1"; el.disabled = true; await createProposal("html", { scene_id: scene.id, quality, source: "ui" }, { closeModal: true });
        if (el.isConnected) { delete el.dataset.busy; el.disabled = false; }
        return;
      }
      case "html-batch": {
        if (el.disabled) return;
        const scenes = (S.project.plan?.scenes || []).filter(sceneUsesHtml), valid = scenes.filter(htmlHasBeats);
        const missing = valid.filter(s => !sceneHtmlReady(s));
        const pendingIds = new Set((S.project.proposals || []).filter(x => x.status === "pending" && x.kind === "html").map(x => x.params?.scene_id));
        const targets = (missing.length ? missing : valid).filter(s => !pendingIds.has(s.id)).map(s => s.id);
        if (!targets.length) { toast(L("No HTML scenes are ready to render right now.", "目前没有可渲染的 HTML 镜头。")); return; }
        el.disabled = true; await createProposal("batch_html", { scene_ids: targets, quality: "standard", source: "ui" });
        if (el.isConnected) el.disabled = false;
        return;
      }
      case "scene-video":
      case "scene-rerun": {
        const scene = findScene(el.dataset.scene); if (!scene) { toast(L("Scene not found.", "找不到镜头。")); return; }
        if (productionGateBlocked()) return;
        const rerun = action === "scene-rerun" || !!scene.generation;
        const region = S.project.region || "cn";
        const d = videoModalDefaults(scene, rerun, region);
        S.modal = { type: "videoProposal", sceneId: scene.id, rerun, region, model: d.model, resolution: d.res, duration: d.duration, ratio: d.ratio, prompt_expansion: d.prompt_expansion, promptDraft: d.prompt, include_cast_refs: d.include_cast_refs, generate_audio: d.generate_audio, use_continuity: d.use_continuity };
        render(); return;
      }
      case "video-proposal-submit": {
        const sceneId = el.dataset.scene, rerun = el.dataset.rerun === "1";
        if (el.dataset.busy) return;
        const payload = { region: document.getElementById("vpRegion")?.value || S.modal?.region || S.project.region,
          model: document.getElementById("vpModel")?.value, resolution: document.getElementById("vpResolution")?.value,
          duration: Number(document.getElementById("vpDuration")?.value), ratio: document.getElementById("vpRatio")?.value,
          prompt: (document.getElementById("vpPrompt")?.value || "").trim(), prompt_expansion: document.getElementById("vpExpansion")?.value,
          include_cast_refs: !!document.getElementById("vpRefs")?.checked, generate_audio: !!document.getElementById("vpAudio")?.checked,
          use_continuity: !!document.getElementById("vpUseContinuity")?.checked };
        if (!payload.prompt) { toast(L("The shot prompt cannot be empty.", "镜头提示词不能为空。")); return; }
        const oldHtml = el.innerHTML;
        el.dataset.busy = "1"; el.disabled = true;
        el.innerHTML = `<span class="vs-spinner" style="width:12px;height:12px"></span>` + (payload.use_continuity
          ? L("Flash is choosing continuity references…", "Flash 正在挑选连贯参考…")
          : L("Creating review card…", "正在创建待批准卡片…"));
        const ok = await createProposal(rerun ? "rerun" : "video", { scene_id: sceneId, ...payload }, { closeModal: true });
        if (!ok && el.isConnected) { el.disabled = false; delete el.dataset.busy; el.innerHTML = oldHtml; }
        return;
      }
      case "batch-keyframes": {
        if (el.disabled) return;
        const st = batchWorkflowState();
        const missing = st.nonFinal.filter(s => !s.keyframe_asset_id).map(s => s.id);
        const sceneIds = missing.length ? missing : st.nonFinal.map(s => s.id);
        if (!sceneIds.length) return;
        const oldHtml = el.innerHTML; el.disabled = true;
        el.innerHTML = `<span class="vs-spinner" style="width:12px;height:12px"></span>${esc(L("Creating key-image card…", "正在创建关键图卡片…"))}`;
        const ok = await createProposal("batch_keyframes", { scene_ids: sceneIds, source: "ui" });
        if (!ok && el.isConnected) { el.disabled = false; el.innerHTML = oldHtml; }
        return;
      }
      case "batch-preview": {
        if (el.disabled) return;
        const oldHtml = el.innerHTML; el.disabled = true;
        el.innerHTML = `<span class="vs-spinner" style="width:12px;height:12px"></span>${esc(L("Creating preview card…", "正在创建预览卡片…"))}`;
        const ok = await createProposal("batch_video_preview", { source: "ui" });
        if (!ok && el.isConnected) { el.disabled = false; el.innerHTML = oldHtml; }
        return;
      }
      case "batch-upgrade-open": {
        S.modal = { type: "batchUpgrade", region: S.project.region || "cn", generate_audio: false };
        render(); return;
      }
      case "batch-upgrade-submit": {
        if (el.disabled) return;
        const model = document.getElementById("buModel")?.value, resolution = document.getElementById("buResolution")?.value;
        if (!model || !resolution) { toast(L("Choose a model and resolution for the upgrade.", "请选择升级用的模型和分辨率。")); return; }
        const payload = { model, resolution, generate_audio: !!document.getElementById("buAudio")?.checked, source: "ui" };
        const oldHtml = el.innerHTML; el.disabled = true;
        el.innerHTML = `<span class="vs-spinner" style="width:12px;height:12px"></span>${esc(L("Creating upgrade card…", "正在创建升级卡片…"))}`;
        const ok = await createProposal("batch_video_upgrade", payload, { closeModal: true });
        if (!ok && el.isConnected) { el.disabled = false; el.innerHTML = oldHtml; }
        return;
      }
      case "scene-keyframe": {
        const scene = findScene(el.dataset.scene); if (!scene) return;
        S.modal = { type: "imageProposal", sceneId: scene.id }; render(); return;
      }
      case "image-proposal-submit": {
        const payload = { scene_id: el.dataset.scene, prompt: (document.getElementById("ipPrompt")?.value || "").trim(),
          model: document.getElementById("ipModel")?.value, area: document.getElementById("ipArea")?.value,
          aspect_ratio: document.getElementById("ipRatio")?.value };
        if (!payload.prompt) { toast(L("The image prompt cannot be empty.", "图片提示词不能为空。")); return; }
        await createProposal("image", payload, { closeModal: true }); return;
      }
      case "propose-music": S.modal = { type: "musicProposal" }; render(); return;
      case "music-proposal-submit": {
        const payload = { prompt: (document.getElementById("mpPrompt")?.value || "").trim(), instrumental: !!document.getElementById("mpInstrumental")?.checked, model: "music-3.0" };
        if (!payload.prompt) { toast(L("Describe the music first.", "请先描述音乐风格。")); return; }
        await createProposal("music", payload, { closeModal: true }); return;
      }
      case "review-asset": await reviewAsset(el.dataset.asset); return;
      case "approve-proposal": await approveProposal(el.dataset.id); return;
      case "dismiss-proposal": await dismissProposal(el.dataset.id); return;
      case "retry-download": {
        el.disabled = true;
        try {
          const data = await api("/api/video/proposal/retry-download", { body: { project_id: S.project.id, proposal_id: el.dataset.id } });
          applyStateAndSummary(data); S._scrollChat = true; render(); startPolling();
          toast(L("Retrying the file download only — no new image is being generated and no generation fee is incurred.", "正在只重试文件下载，不会重新生成图片，也不会再次产生生成费用。"));
        } catch (err) { el.disabled = false; toast(err.message, "error"); }
        return;
      }
      case "accept-take": await acceptTake(el.dataset.id); return;
      case "chip-remove": { const i = Number(el.dataset.index); if (Number.isInteger(i)) S.composerChips.splice(i, 1); render(); return; }
      case "send-chat": await sendChat(); return;
      case "prompt-consult-send": await sendPromptConsult(); return;
      case "prompt-consult-approve": await approvePromptConsult(); return;
      case "prompt-consult-answer-option": {
        const qi = parseInt(el.dataset.q || "-1", 10); const label = String(el.dataset.label || "");
        if (qi < 0) return;
        if (label === "__custom__") { S.consultCustomIndex = qi; const cur = S.consultAnswers[qi]; S.consultCustomText = cur && cur.custom ? cur.label : ""; S._consultFocusCustom = true; }
        else { S.consultAnswers[qi] = { label, description: String(el.dataset.description || ""), custom: false }; S.consultCustomIndex = -1; S.consultCustomText = ""; }
        render(); return;
      }
      case "prompt-consult-custom-confirm": {
        const qi = parseInt(el.dataset.q || "-1", 10); const inp = document.getElementById("vsConsultCustomInput"); const text = String(inp ? inp.value : S.consultCustomText || "").trim();
        if (qi < 0) return;
        if (!text) { toast(L("Type your own answer first.", "请先输入你自己的答案。")); if (inp) inp.focus(); return; }
        S.consultAnswers[qi] = { label: text, description: "", custom: true }; S.consultCustomIndex = -1; S.consultCustomText = ""; render(); return;
      }
      case "prompt-consult-answers-submit": {
        const c = S.promptConsult; if (!c || S.consultBusy) return;
        const msgs = c.messages || []; const last = [...msgs].reverse().find(m => m.role !== "user");
        const qs = Array.isArray(last?.meta?.questions) ? last.meta.questions : [];
        if (!qs.length) return;
        const missing = qs.findIndex((_, i) => !(S.consultAnswers[i] && String(S.consultAnswers[i].label || "").trim()));
        if (missing >= 0) { toast(L(`Choose an answer for question ${missing + 1} first.`, `请先选择第 ${missing + 1} 题。`)); return; }
        const lines = qs.map((q, i) => { const a = S.consultAnswers[i]; return `${i + 1}. ${q.question}\n   ${L("My choice", "我的选择")}：${a.label}${a.description ? " — " + a.description : ""}`; });
        const message = L("Here are my choices for your questions:\n", "关于你提出的问题，我的选择是：\n") + lines.join("\n");
        await sendPromptConsult(message); return;
      }
      case "revision-accept-block": { applyRevisionDecision(el.dataset.block || "", "accept"); return; }
      case "revision-reject-block": { applyRevisionDecision(el.dataset.block || "", "reject"); return; }
      case "revision-accept-all": {
        if (S.revisionDirty) { toast(L("Save your manual Prompt edits first, then accept or reject the diff blocks.", "请先点击「保存修改并生成对比」，再接受或拒绝红绿修改块。")); return; }
        for (const b of revisionChangedBlocks()) S.revisionDecisions[b.id] = "accept";
        if (S.promptDraft) S.promptDraft.prompt = revisionMergedPrompt(); render(); return;
      }
      case "revision-reject-all": {
        if (S.revisionDirty) { toast(L("Save your manual Prompt edits first, then accept or reject the diff blocks.", "请先点击「保存修改并生成对比」，再接受或拒绝红绿修改块。")); return; }
        for (const b of revisionChangedBlocks()) S.revisionDecisions[b.id] = "reject";
        if (S.promptDraft) S.promptDraft.prompt = revisionMergedPrompt(); render(); return;
      }
      case "revision-save-prompt": {
        const c = S.promptConsult, d = S.promptDraft; if (!c || !d || S.consultBusy) return;
        const box = document.getElementById("pcPrompt"); const text = String(box ? box.value : (d.prompt || ""));
        d.prompt = text; S.promptDraft = d; S.revisionCandidatePrompt = text;
        S.revisionBlocks = promptDiffBlocks(S.revisionBaselinePrompt, text); S.revisionDecisions = {}; S.revisionDirty = false;
        render(); toast(L("Saved as a review draft. Check the red/green changes and accept or reject each block; Approve is still required.", "已保存为待审阅草稿；请查看红绿修改并逐块接受或拒绝；仍需点击「批准并开始实施」才生效。"));
        return;
      }
      case "plan-option-select": {
        const oid = el.dataset.option || ""; if (!oid || !S.project) return;
        try { const data = await api("/api/video/plan-options", { body: { project_id: S.project.id, action: "select", option_id: oid } }); applyStateAndSummary(data); S.tab = "produce"; render(); toast(L("Plan selected. Let’s confirm the scenes one by one on the left.", "已选择策划。请在左侧从上到下逐镜确认细节。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "scene-review-pick": {
        const sid = el.dataset.scene || "", val = el.dataset.value || ""; if (!sid || !val) return;
        const arr = Array.isArray(S.sceneReviewChoices[sid]) ? S.sceneReviewChoices[sid].slice() : [];
        const at = arr.indexOf(val); if (at >= 0) arr.splice(at, 1); else arr.push(val);
        S.sceneReviewChoices[sid] = arr; render(); return;
      }
      case "scene-review-confirm": {
        const sid = el.dataset.scene || ""; if (!sid || !S.project || S.chatBusy) return;
        const box = document.querySelector(`[data-scene-review-note="${sid}"]`); const notes = String(box ? box.value : (S.sceneReviewNotes[sid] || "")).trim();
        const choices = (S.sceneReviewChoices[sid] || []).slice();
        try { const data = await api("/api/video/scene-review", { body: { project_id: S.project.id, action: "confirm", scene_id: sid, choices, notes } }); applyStateAndSummary(data); render(); const sr = S.project?.scene_review || {}; toast(sr.status === "completed" ? L("All scenes are confirmed. Review the summary and approve the plan to start production.", "全部镜头已确认；请查看摘要并最终批准方案开始制作。") : L("Scene confirmed. The next scene is ready for your review.", "本镜已确认；下一镜已准备好，请继续审阅。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "scene-review-ask-agent": {
        const sid = el.dataset.scene || ""; const sc = findScene(sid); if (!sc || !S.project || S.chatBusy) return;
        const box = document.querySelector(`[data-scene-review-note="${sid}"]`); const notes = String(box ? box.value : (S.sceneReviewNotes[sid] || "")).trim();
        const choices = (S.sceneReviewChoices[sid] || []).slice();
        if (!notes && !choices.length) { toast(L("Pick at least one direction or write a note so Agent knows how you want this scene improved.", "请先选择至少一个优化方向，或写下你希望这一镜怎么改，再让 Agent 帮你优化。")); return; }
        const message = L(`We are confirming the chosen plan scene by scene. Please help me optimize ONLY the current Scene ${sc.index || ""} “${sc.title || ""}” (${sid}) — keep all other scenes and the whole-video character consistency unchanged.\nMy directions: ${choices.join(", ") || "(none selected)"}\nMy notes: ${notes || "(none)"}\nReview this scene against my notes, explain concrete improvements, and if plan changes are needed create the normal pending revision card (ask me with multiple-choice questions first if anything is unclear). Do not generate images or videos and do not change other scenes.`, `我们正在按顺序逐镜确认选定的策划。请只帮我优化当前的 Scene ${sc.index || ""}《${sc.title || ""}》（${sid}），保持其他镜头和全片人物一致性不变。\n我选择的优化方向：${choices.join("、") || "（未选）"}\n我的补充说明：${notes || "（无）"}\n请结合这些说明给出这一镜的具体优化建议；如需改方案，请按高修改门槛生成待批准的方案修订卡（不确定先用选择题问我）。不要生成图片或视频，也不要改动其他镜头。`);
        await sendChat(message); return;
      }
      case "revision-pick-option": {
        const sec = el.dataset.section || ""; const val = el.dataset.value || "";
        if (!sec || !val) return;
        if (S.revisionSelections[sec] === val) delete S.revisionSelections[sec]; else S.revisionSelections[sec] = val;
        if (val === "__custom__" && S.revisionSelections[sec] === "__custom__") S._revisionFocusSection = sec;
        render(); return;
      }
      case "revision-clear": { S.revisionSelections = {}; S.revisionCustom = {}; S.revisionKeep = ""; S._revisionFocusSection = ""; render(); return; }
      case "revision-submit": {
        if (S.consultBusy) return;
        const message = promptRevisionMessage();
        if (!message) { toast(L("Choose at least one direction or type your own note first.", "请先选择至少一个修改方向，或填写自己的补充说明。")); return; }
        await sendPromptConsult(message); return;
      }
      case "prompt-consult-optimize": {
        const c = S.promptConsult; if (!c || S.consultBusy) return;
        const idx = parseInt(el.dataset.index || "-1", 10);
        const msgs = c.messages || []; const last = [...msgs].reverse().find(m => m.role !== "user");
        const opts = Array.isArray(last?.meta?.optimizations) ? last.meta.optimizations : [];
        const opt = opts[idx]; if (!opt) return;
        const message = L(`Continue optimizing the final Prompt in this direction: ${opt.label}. ${opt.description || ""}

${opt.instruction || ""}`, `请按这个方向继续优化最终 Prompt：${opt.label}。${opt.description || ""}

具体要求：${opt.instruction || ""}`);
        await sendPromptConsult(message); return;
      }
      case "prompt-consult-cancel": await cancelPromptConsult(); return;
      case "followup-send": {
        if (S.chatBusy || S.finishBusy) { toast(L("Video Agent is still working. Wait for the current turn to finish.", "视频智能体正在处理，请稍候。")); return; }
        const prompt = String(el.dataset.prompt || "").trim();
        if (!prompt) return;
        await sendChat(prompt);
        return;
      }
      case "question-answer": {
        const a = JSON.parse(el.dataset.answer || "{}");
        const msg = isZh() ? `关于这个问题：“${a.question}”，我选择：${a.label}${a.description ? " — " + a.description : ""}` : `For your question "${a.question}", I choose: ${a.label}${a.description ? " — " + a.description : ""}`;
        await sendChat(msg); return;
      }
      case "toggle-play": togglePlayback(); return;
      case "select-clip": {
        S.selectedClipId = el.dataset.clip || null;
        const found = findClip(S.selectedClipId);
        if (found) S.playhead = clamp(Number(found.clip.start) + Math.min(0.05, Number(found.clip.duration) / 2), 0, timelineDuration());
        render(); return;
      }
      case "split-clip": {
        if (!S.selectedClipId) return;
        try { await editOps([{ op: "split", clip_id: S.selectedClipId, at: S.playhead }], "Split clip at playhead"); toast(L("Clip split at the playhead.", "已在播放头处分割片段。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "trim-start": {
        if (!S.selectedClipId) return;
        try { await editOps([{ op: "trim", clip_id: S.selectedClipId, edge: "start", delta: 0.25 }], "Trim clip start"); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "trim-end": {
        if (!S.selectedClipId) return;
        try { await editOps([{ op: "trim", clip_id: S.selectedClipId, edge: "end", delta: 0.25 }], "Trim clip end"); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "duplicate-clip": {
        await duplicateSelectedClips(selectedClipIdsNow()); return;
      }
      case "delete-clip": {
        await deleteSelectedClips(selectedClipIdsNow(), false); return;
      }
      case "add-title": {
        try {
          await editOps([{ op: "add_title", start: S.playhead, duration: 3, text: L("New title", "新标题") }], "Added title overlay", { selectNewest: true });
          toast(L("Title added at the playhead. Edit its text, position and color in the Inspector.", "已在播放头处添加标题，可在右侧属性面板修改文字、位置和颜色。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "add-asset": {
        const a = findAsset(el.dataset.asset); if (!a) return;
        const track = defaultTrackForAsset(a);
        const dur = Number(a.duration) > 0 ? Number(a.duration) : 5;
        const start = track === "music" ? 0 : S.playhead;
        try {
          await editOps([{ op: "add_clip", track_id: track, asset_id: a.id, start, duration: Math.min(dur, Math.max(0.2, timelineDuration() - start + 0.01)), volume: track === "music" ? 0.15 : 1 }], L("Added media · ", "添加素材 · ") + (a.name || a.kind), { selectNewest: true });
          toast(L("Asset added to the timeline.", "素材已添加到时间线。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "apply-inspector": {
        const sel = findClip(S.selectedClipId); if (!sel) return;
        const c = sel.clip, track = sel.track, ops = [];
        const newStart = Number(document.getElementById("vsPropStart")?.value);
        const newDur = Number(document.getElementById("vsPropDuration")?.value);
        if (Number.isFinite(newStart) && Math.abs(newStart - Number(c.start)) > 0.001) ops.push({ op: "move", clip_id: c.id, start: newStart });
        if (Number.isFinite(newDur) && newDur < Number(c.duration) - 0.001) ops.push({ op: "trim", clip_id: c.id, edge: "end", delta: Number(c.duration) - newDur });
        if (Number.isFinite(newDur) && newDur > Number(c.duration) + 0.001) { toast(L("The Inspector can shorten a clip here. To extend it, use a longer source or make a rerun proposal.", "属性面板这里可缩短片段；若要延长，请使用更长的素材或创建重做卡片。")); return; }
        const name = (document.getElementById("vsPropName")?.value || "").trim();
        if (track.type === "title") {
          ops.push({ op: "set_props", clip_id: c.id, props: { name, text: document.getElementById("vsPropText")?.value || "",
            style: { position: document.getElementById("vsPropPos")?.value, size_ratio: Number(document.getElementById("vsPropSize")?.value), color: document.getElementById("vsPropColor")?.value || "#ffffff", background: document.getElementById("vsPropBg")?.value || "rgba(12,14,18,0.66)" } } });
        } else {
          ops.push({ op: "set_props", clip_id: c.id, props: { name, opacity: Number(document.getElementById("vsPropOpacity")?.value), volume: Number(document.getElementById("vsPropVolume")?.value), fit: document.getElementById("vsPropFit")?.value } });
          ops.push({ op: "crop", clip_id: c.id, crop: { x: Number(document.getElementById("vsCropX")?.value), y: Number(document.getElementById("vsCropY")?.value), w: Number(document.getElementById("vsCropW")?.value), h: Number(document.getElementById("vsCropH")?.value) } });
        }
        if (!ops.length) { toast(L("Nothing changed.", "没有修改。")); return; }
        try { await editOps(ops, "Adjusted clip properties"); toast(L("Changes applied as a new version.", "修改已保存为新版本。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "reset-crop": {
        if (!S.selectedClipId) return;
        try { await editOps([{ op: "crop", clip_id: S.selectedClipId, crop: { x: 0, y: 0, w: 1, h: 1 }, fit: "cover" }], "Reset crop"); toast(L("Crop reset to the full frame.", "裁剪已重置为完整画面。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "upload-media": openFilePicker(el.dataset.kind === "video" ? ".mp4,.mov,.m4v,.webm,video/*" : el.dataset.kind === "image" ? ".png,.jpg,.jpeg,.webp,image/*" : ".mp3,.wav,.m4a,.flac,.ogg,audio/*", { type: "asset", kind: el.dataset.kind || "video" }); return;
      case "upload-music": openFilePicker(".mp3,.wav,.m4a,.aac,.flac,.ogg,audio/*", { type: "music" }); return;
      case "add-sfx": {
        const kind = el.dataset.kind || "marker_scribble"; const sid = el.dataset.scene || "";
        let start = S.playhead;
        const sc = sid ? findScene(sid) : null;
        if (sc && Number(S.playhead) === 0) start = Number(sc.start_sec || 0) + 1.5;
        try {
          const data = await api("/api/video/sfx", { body: { project_id: S.project.id, kind, scene_id: sid || undefined, start, duration: kind === "marker_scribble" ? 2.2 : 1.4 } });
          applyStateAndSummary(data); S.tab = "edit"; render();
          toast(L("Free local sound effect added to the SFX track at ", "免费本地音效已加入 SFX 轨道：") + clock(start) + ".");
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "add-cast": { S.modal = { type: "addCast" }; render(); return; }
      case "add-cast-submit": {
        const name = (document.getElementById("acName")?.value || "").trim();
        const role = (document.getElementById("acRole")?.value || "").trim();
        const description = (document.getElementById("acDesc")?.value || "").trim();
        if (!name || !description) { toast(L("Write the character name and a consistent appearance description first.", "请先填写角色名和稳定外貌描述。")); return; }
        const sceneIds = Array.from(document.querySelectorAll("[data-addcast-scene]:checked")).map(x => x.dataset.addcastScene);
        try { const data = await api("/api/video/cast/add", { body: { project_id: S.project.id, name, role, description, voice_id: document.getElementById("acVoice")?.value || "", voice_style: document.getElementById("acStyle")?.value || "", scene_ids: sceneIds } }); applyStateAndSummary(data); S.modal = null; render(); toast(L("Character added. Review and confirm the new final Prompt & cast before production continues.", "角色已添加；请核对并重新确认新的最终 Prompt 与角色后继续制作。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "save-cast": {
        const cid = el.dataset.cast;
        const changes = { name: document.getElementById(`castName-${cid}`)?.value || "", voice_id: document.getElementById(`castVoice-${cid}`)?.value || "", description: document.getElementById(`castDesc-${cid}`)?.value || "", voice_style: document.getElementById(`castStyle-${cid}`)?.value || "" };
        try { const data = await api("/api/video/cast", { body: { project_id: S.project.id, cast_id: cid, changes } }); applyStateAndSummary(data); render(); toast(L("Character saved.", "角色已保存。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "cast-photo": S.modal = { type: "photo", castId: el.dataset.cast }; render(); return;
      case "cast-photo-remove": {
        try { const data = await api("/api/video/cast", { body: { project_id: S.project.id, cast_id: el.dataset.cast, changes: { reference_asset_id: null, consent: false } } }); applyStateAndSummary(data); render(); toast(L("Reference photo removed from the character.", "已移除角色的参考照片。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "photo-submit": {
        const castId = el.dataset.cast, file = document.getElementById("vsPhotoFile")?.files?.[0];
        if (!file) { toast(L("Choose a photo file first.", "请先选择照片文件。")); return; }
        if (!document.getElementById("vsPhotoConsent")?.checked) { toast(L("Please confirm you have permission to use this real person's photo.", "请确认已获得使用这张真人照片的授权。")); return; }
        try {
          const up = await uploadRaw(S.project.id, "photo", file);
          const data = await api("/api/video/cast", { body: { project_id: S.project.id, cast_id: castId, changes: { reference_asset_id: up.asset.id, consent: true, reference_photo_note: file.name } } });
          S.modal = null; applyStateAndSummary(data); render();
          const warn = [...(up.hints || []), ...(up.warnings || []), ...(up.conform_warnings || [])].join(" ");
          toast(warn ? warn.slice(0, 360) : L("Photo attached as a character reference.", "照片已作为角色参考附上。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "clone-voice-submit": {
        const name = (document.getElementById("vsCloneName")?.value || "").trim();
        const file = document.getElementById("vsCloneSample")?.files?.[0];
        if (!name) { toast(L("Give the cloned voice a name.", "请给复刻音色起个名字。")); return; }
        if (!file) { toast(L("Choose a clean voice sample first (10s–5min, mp3/m4a/wav).", "请选择干净的复刻音频（10 秒–5 分钟，mp3/m4a/wav）。")); return; }
        if (!document.getElementById("vsCloneConsent")?.checked) { toast(L("Please confirm you have permission to clone this voice.", "请确认已获得复刻该声音的授权。")); return; }
        try {
          const up = await uploadRaw(S.project.id, "voice_sample", file);
          const payload = { name, description: (document.getElementById("vsCloneDesc")?.value || "").trim(), sample_asset_id: up.asset.id, consent: true, cast_id: document.getElementById("vsCloneCast")?.value || undefined };
          await createProposal("clone_voice", payload);
          const warn = [...(up.hints || []), ...(up.warnings || [])].join(" ");
          if (warn) toast(warn.slice(0, 300));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "restore-version": {
        try { const data = await api("/api/video/version", { body: { project_id: S.project.id, action: "restore", version_id: el.dataset.id } }); applyStateAndSummary(data); S._lastChatCount = -1; S._scrollChat = true; render(); toast(L("Restored. Later versions remain in history; completed API charges are not refunded.", "已恢复。后续版本仍保留在历史中；已完成的 API 费用不会退还。")); } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "template-open": {
        try {
          const data = await api(`/api/video/template?id=${encodeURIComponent(el.dataset.id || "")}`);
          S.modal = { type: "templateEdit", template: data.template }; render();
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "template-new": {
        try {
          const data = await api("/api/video/templates", { body: { action: "create", from_template: "builtin-edu-chinese",
            title: { en: "My new video blueprint", zh: "我的新视频模板" },
            description: "A custom blueprint. Edit the JSON below to change structure, questions, defaults and prompt guidance." } });
          await reloadBootstrap(false);
          const detail = await api(`/api/video/template?id=${encodeURIComponent(data.template.id)}`);
          S.modal = { type: "templateEdit", template: detail.template }; render();
          toast(L("Custom template created at v1. Edit it and save a new version when ready.", "已创建自定义模板 v1。修改后可保存为新版本。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "template-duplicate-edit": {
        try {
          const src = S.modal?.template || {};
          const data = await api("/api/video/templates", { body: { action: "create", from_template: src.id,
            title: { en: (src.title?.en || "Custom template") + " (copy)", zh: (src.title?.zh || "自定义模板") + "（副本）" },
            description: loc(src.description) } });
          await reloadBootstrap(false);
          const detail = await api(`/api/video/template?id=${encodeURIComponent(data.template.id)}`);
          S.modal = { type: "templateEdit", template: detail.template }; render();
          toast(L("Copied as your own template at v1. Built-in originals stay untouched.", "已复制为你的模板 v1，内置原模板保持不变。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "template-editor-save": {
        const id = el.dataset.id || S.modal?.template?.id;
        let spec;
        try { spec = JSON.parse(document.getElementById("teSpec")?.value || "{}"); }
        catch (err) { toast(L("Blueprint JSON is invalid: ", "蓝图 JSON 格式错误：") + err.message, "error"); return; }
        if (!spec || !Array.isArray(spec.outline) || !spec.outline.length) { toast(L("The blueprint needs a non-empty outline array.", "蓝图需要包含非空的 outline 场景数组。")); return; }
        try {
          const data = await api("/api/video/templates", { body: { action: "update", id,
            title: { en: (document.getElementById("teTitleEn")?.value || "").trim(), zh: (document.getElementById("teTitleZh")?.value || "").trim() },
            description: (document.getElementById("teDescription")?.value || "").trim(),
            note: (document.getElementById("teNote")?.value || "").trim() || "Blueprint enhanced",
            spec } });
          await reloadBootstrap(false);
          const detail = await api(`/api/video/template?id=${encodeURIComponent(id)}`);
          S.modal = { type: "templateEdit", template: detail.template }; render();
          toast(L("Saved as a new template version. Earlier versions remain available to restore.", "已保存为新的模板版本，旧版本仍可随时恢复。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "template-restore": {
        try {
          const data = await api("/api/video/templates", { body: { action: "restore", id: el.dataset.id, version: Number(el.dataset.version),
            note: L("Restored from v", "恢复到 v") + el.dataset.version } });
          await reloadBootstrap(false);
          const detail = await api(`/api/video/template?id=${encodeURIComponent(el.dataset.id)}`);
          S.modal = { type: "templateEdit", template: detail.template }; render();
          toast(L("Restored as a new current revision; the later versions are still in history.", "已恢复为新的当前版本；后续版本仍保留在历史中。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "template-delete": {
        const t = (S.boot?.templates || []).find(x => x.id === el.dataset.id);
        S.modal = { type: "confirm", action: "template-delete", payload: { id: el.dataset.id }, danger: true,
          title: L("Delete this custom template?", "删除这个自定义模板？"),
          message: L("This removes “", "这会删除“") + loc(t?.title) + L("” and all its revisions from the local template library. Projects already created from it keep their content. Built-in templates cannot be deleted.", "”及其所有版本。已创建的项目内容不受影响。内置模板不可删除。"),
          confirmLabel: L("Delete template", "删除模板") };
        render(); return;
      }
      case "save-api-key":
      case "save-admin-key": {
        const region = el.dataset.region; const isApi = action === "save-api-key";
        const input = document.getElementById(isApi ? `vsSetApi-${region}` : `vsSetAdmin-${region}`);
        const value = (input?.value || "").trim();
        if (!value) { toast(L("Paste a key first.", "请先粘贴密钥。")); return; }
        try {
          const data = await api("/api/video/settings", { body: { region, [isApi ? "api_key" : "admin_key"]: value } });
          S.regions = data.regions; if (S.boot) S.boot.regions = data.regions;
          render(); toast(isApi ? L("Inference key saved in server memory for this session.", "推理密钥已保存在本次会话的服务器内存。") : L("Admin Key saved in server memory for this session.", "Admin Key 已保存在本次会话的服务器内存。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "clear-api-key":
      case "clear-admin-key": {
        const region = el.dataset.region; const isApi = action === "clear-api-key";
        try {
          const data = await api("/api/video/settings", { body: { region, [isApi ? "api_key" : "admin_key"]: "" } });
          S.regions = data.regions; if (S.boot) S.boot.regions = data.regions;
          S._settingsBalances[region] = null;
          render(); toast(L("Credential cleared for this session.", "本次会话的该凭据已清除。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "use-env-api":
      case "use-env-admin": {
        const region = el.dataset.region; const isApi = action === "use-env-api";
        try {
          const data = await api("/api/video/settings", { body: { region, [isApi ? "use_env_api" : "use_env_admin"]: true } });
          S.regions = data.regions; if (S.boot) S.boot.regions = data.regions;
          render(); toast(L("Using the .env value for this region.", "已改用该地区 .env 中的值。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "check-balance": {
        const region = el.dataset.region;
        const box = document.getElementById(`vsBalance-${region}`);
        if (box) box.innerHTML = `<span class="vs-loading-line"><span class="vs-spinner"></span>${L("Checking balance…", "正在查询余额…")}</span>`;
        try {
          const res = await fetch(`/api/video/balance?region=${encodeURIComponent(region)}`);
          const data = await res.json();
          S._settingsBalances[region] = data;
          if (box) box.innerHTML = balanceHtml(region);
        } catch (err) {
          S._settingsBalances[region] = { ok: false, error: L("Could not reach the local balance endpoint.", "无法连接本地余额接口。") };
          if (box) box.innerHTML = balanceHtml(region);
        }
        return;
      }
      case "format-preview": {
        const width = Number(document.getElementById("fmWidth")?.value), height = Number(document.getElementById("fmHeight")?.value), fps = Number(document.getElementById("fmFps")?.value);
        try {
          const data = await api("/api/video/format", { body: { project_id: S.project.id, action: "preview", width, height, fps } });
          S.modal = { type: "format", width, height, fps, preview: data.preview }; render();
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "format-apply": {
        const m = S.modal; if (!m?.preview) { toast(L("Preview the impact before applying.", "请先预览影响再应用。")); return; }
        try {
          const data = await api("/api/video/format", { body: { project_id: S.project.id, action: "apply", width: m.width, height: m.height, fps: m.fps } });
          S.modal = null; applyStateAndSummary(data); S._lastChatCount = -1; S._scrollChat = true; render();
          toast(L("Format Lock updated. Existing assets were kept and pending cards were marked stale.", "项目格式已更新，已有素材保留，待批准卡片已标记为失效。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "region-apply": {
        const picked = document.querySelector('input[name="vsRegionPick"]:checked')?.value;
        if (!picked) { toast(L("Choose a region first.", "请先选择地区。")); return; }
        try {
          const data = await api("/api/video/meta", { body: { project_id: S.project.id, fields: { region: picked } } });
          S.modal = null; applyStateAndSummary(data); S._lastChatCount = -1; S._scrollChat = true; render();
          toast(L("Primary region updated. Only this region's account will be used for future generation.", "主要生成地区已更新，后续只会使用该地区的账号。"));
        } catch (err) { toast(err.message, "error"); }
        return;
      }
      case "confirm-yes": {
        const m = S.modal; if (!m) return;
        if (m.action === "export-mp4-silent") {
          S.modal = null; await exportMp4Now();
        } else if (m.action === "asset-delete") {
          try {
            const data = await api("/api/video/asset", { body: { project_id: S.project.id, asset_id: m.payload?.asset_id, action: "delete" } });
            applyStateAndSummary(data); S.modal = null; render();
            toast(L("Asset deleted from the library and local storage.", "素材已从素材库移除并删除本地文件。"));
          } catch (err) { toast(err.message, "error"); }
        } else if (m.action === "reset-starter") {
          S.modal = null;
          try { const data = await api("/api/video/plan", { body: { project_id: S.project.id, action: "reset" } }); applyStateAndSummary(data); render(); toast(L("Starter draft rebuilt from your brief. Your previous plan is still in Versions.", "已按说明重建起步草案，旧方案仍保留在历史版本中。")); } catch (err) { toast(err.message, "error"); }
        } else if (m.action === "trash-project") {
          S.modal = null;
          try {
            const targetId = m.payload?.project_id || S.project?.id;
            const activeTarget = !!S.project && S.project.id === targetId;
            await api("/api/video/projects/delete", { body: { project_id: targetId } });
            const boot = await reloadBootstrap(false);
            if (!activeTarget) { render(); toast(L("Project moved to Trash. Restore it any time from Trash in the sidebar.", "项目已移到回收站，可随时从左侧回收站恢复。")); return; }
            const next = (boot.projects || [])[0];
            if (next) await selectProject(next.id);
            else { S.project = null; S.tab = "produce"; S.agentView = "chat"; S.modal = null; render(); }
            toast(L("Project moved to Trash. Restore it any time from Trash in the sidebar.", "项目已移到回收站，可随时从左侧回收站恢复。"));
          } catch (err) { toast(err.message, "error"); }
        } else if (m.action === "trash-delete") {
          try {
            const data = await api("/api/video/trash/delete", { body: { trash_id: m.payload?.trash_id } });
            S.trash = data.trash || []; if (S.boot) S.boot.trash = S.trash; S.modal = { type: "trash" }; render();
            toast(L("Project permanently deleted from Trash.", "项目已从回收站永久删除。"));
          } catch (err) { toast(err.message, "error"); }
        } else if (m.action === "trash-empty") {
          try {
            const data = await api("/api/video/trash/empty", { body: {} });
            S.trash = []; if (S.boot) S.boot.trash = []; S.modal = { type: "trash" }; render();
            toast(L(`Permanently removed ${data.removed || 0} project(s) from Trash.`, `已从回收站永久删除 ${data.removed || 0} 个项目。`));
          } catch (err) { toast(err.message, "error"); }
        } else if (m.action === "agent-delete-session") {
          S.modal = null;
          try {
            S.agentView = "history";
            await agentAction("delete_session", { session_id: m.payload?.session_id }, { render: false });
            S.editingMessageId = null; S.editingPromptDraft = ""; render();
            toast(L("Chat deleted. Project files and version history were not touched.", "对话已删除；项目文件和历史版本未受影响。"));
          } catch (err) { toast(err.message, "error"); }
        } else if (m.action === "agent-restore-point") {
          S.modal = null;
          try {
            await agentAction("restore_point", { session_id: m.payload?.session_id, restore_point_id: m.payload?.restore_point_id }, { render: false });
            S.agentView = "chat"; S.editingMessageId = null; S.editingPromptDraft = ""; S._scrollChat = true; render();
            toast(L("Agent branch restored. The branch you left was saved as a new restore point.", "智能体分支已恢复；离开的分支已另存为新的恢复点。"));
          } catch (err) { toast(err.message, "error"); }
        } else if (m.action === "subtitles-asr") {
          await generateSubtitlesFromModal("asr", m.payload?.language || "");
        } else if (m.action === "subtitles-clear") {
          try {
            await postSubtitles("clear", {});
            S.modal = { type: "subtitles" }; render();
            toast(L("Subtitles cleared. Earlier versions remain in History.", "字幕已清除；旧版本仍保留在历史记录中。"));
          } catch (err) { toast(err.message, "error"); }
        } else if (m.action === "template-delete") {
          S.modal = null;
          try {
            await api("/api/video/templates", { body: { action: "delete", id: m.payload?.id } });
            await reloadBootstrap(false); render(); toast(L("Custom template deleted.", "自定义模板已删除。"));
          } catch (err) { toast(err.message, "error"); }
        }
        return;
      }
      default:
        toast(L("That action is not wired up yet.", "这个操作还没有接好。"), "error");
    }
  }

  // ---------------------------------------------------------------------
  // Event wiring
  // ---------------------------------------------------------------------
  async function onRootClick(ev) {
    if (S._justDragged) { S._justDragged = false; ev.preventDefault(); return; }
    if (S.contextMenu && !(ev.target.closest && ev.target.closest(".vs-context-menu"))) { S.contextMenu = null; render(); return; }
    if (ev.target && ev.target.classList && ev.target.classList.contains("vs-modal-overlay")) {
      S.modal = null; render(); return;
    }
    const el = ev.target.closest ? ev.target.closest("[data-action]") : null;
    if (!el) return;
    if (el.tagName === "A") return;
    ev.preventDefault();
    if (el.disabled) return;
    try { await handleAction(el.dataset.action, el, ev); }
    catch (err) { toast(err.message || String(err), "error"); }
  }
  function onRootInput(ev) {
    const t = ev.target;
    if (!t) return;
    if (t.id === "vsScrubber") {
      if (S.playing) stopPlayback(false);
      S.playhead = clamp(Number(t.value) || 0, 0, timelineDuration());
      refreshPlayheadUI(true);
    } else if (t.id === "vsChatInput") {
      S.chatDraft = t.value;
      t.style.height = "auto"; t.style.height = Math.min(140, Math.max(45, t.scrollHeight)) + "px";
    } else if (t.id === "vsPromptEdit") {
      S.editingPromptDraft = t.value;
      t.style.height = "auto"; t.style.height = Math.min(180, Math.max(70, t.scrollHeight)) + "px";
    } else if (t.id === "vsPromptConsultInput") {
      S.promptConsultDraft = t.value;
      t.style.height = "auto"; t.style.height = Math.min(180, Math.max(45, t.scrollHeight)) + "px";
    } else if (t.id === "vsConsultCustomInput") {
      S.consultCustomText = t.value;
    } else if (t.id === "productionPromptText") {
      S.productionPromptDraft = t.value;
    } else if (t.matches && t.matches("[data-scene-review-note]")) {
      S.sceneReviewNotes[t.dataset.sceneReviewNote] = t.value;
    } else if (t.matches && t.matches("[data-revision-custom]")) {
      S.revisionCustom[t.dataset.revisionCustom] = t.value;
      const sb = document.querySelector('[data-action="revision-submit"]'); if (sb) sb.disabled = !promptRevisionMessage();
      const secs = promptRevisionSections().filter(sec => (S.revisionSelections[sec.id] && S.revisionSelections[sec.id] !== "__custom__") || String((S.revisionCustom || {})[sec.id] || "").trim()).length;
      const prog = document.querySelector(".vs-revision-progress"); if (prog) prog.textContent = L(`${secs} section(s) chosen — will send to DeepSeek for a revised Prompt only.`, `已选 ${secs} 个分区 — 只会让 DeepSeek 生成修订 Prompt，不会改项目。`);
    } else if (t.id === "revisionKeep") {
      S.revisionKeep = t.value;
      const sb = document.querySelector('[data-action="revision-submit"]'); if (sb) sb.disabled = !promptRevisionMessage();
    } else if (t.id === "pcTitle" && S.promptDraft) {
      S.promptDraft.title = t.value;
    } else if (t.id === "pcPrompt" && S.promptDraft) {
      S.promptDraft.prompt = t.value;
      S.revisionDirty = true;
      const saveBtn = document.querySelector('[data-action="revision-save-prompt"]'); if (saveBtn) saveBtn.disabled = false;
      const saveNote = document.querySelector(".vs-review-save-note"); if (saveNote) { saveNote.textContent = L("Unsaved manual edits — click Save to generate new red/green changes", "有未保存的手动修改 — 请点击保存并生成红绿对比"); saveNote.classList.add("dirty"); }
      const approveBtn = document.querySelector('[data-action="prompt-consult-approve"]'); if (approveBtn) approveBtn.disabled = true;
    } else if (t.id === "pcScopeDetail" && S.promptDraft) {
      S.promptDraft.scope_detail = t.value;
    } else if (t.id === "vsAgentSearch") {
      S.agentSearch = t.value;
      const q = String(t.value || "").trim().toLowerCase();
      document.querySelectorAll(".vs-agent-history-row").forEach(row => { row.hidden = !!q && !String(row.dataset.sessionTitle || "").includes(q); });
    } else if (t.closest && t.closest(".vs-sub-modal") && !t.closest(".vs-cue-editor")) {
      updateSubtitlePreviewFromDom();
    } else if (t.id === "voiceSpeed" || t.id === "voicePitch" || t.id === "voiceVolume") {
      const out = document.getElementById(t.id + "Out");
      if (out) out.textContent = t.id === "voiceSpeed" ? `${t.value}×` : t.id === "voicePitch" ? `${t.value} st` : `${Math.round(Number(t.value) * 100)}%`;
    }
  }
  async function onRootChange(ev) {
    const t = ev.target; if (!t) return;
    if (t.id === "pcPlanModel") { S.consultPlanModel = t.value === "pro" ? "pro" : "flash"; return; }
    if (t.id === "pcScope" && S.promptDraft) {
      S.promptDraft.scope = t.value === "partial" ? "partial" : "full";
      render(); return;
    }
    if (t.matches && t.matches("[data-lookbook-anchor]") && S.project) {
      try {
        const data = await api("/api/video/lookbook", { body: { project_id: S.project.id, action: "set_anchor_mode", payload: { scene_id: t.dataset.scene, h3_anchor_mode: t.value } } });
        applyStateAndSummary(data); render();
        toast(t.value === "reference" ? L("Anchor mode: reference picture. The next H3 card will follow the shot prompt from a free opening framing.", "锚定模式：参考图。下一张 H3 卡片会按分镜从自由开场构图生成，不再锁定首帧。") : L("Anchor mode: first frame at t=0. The next H3 card starts exactly from the confirmed still.", "锚定模式：首帧。下一张 H3 卡片会从已确认画面作为 0 秒首帧开始。"));
      } catch (err) { toast(err.message, "error"); try { await refreshProject(); } catch (e2) {} }
      return;
    }
    if (t.id === "vsGlobalFile") {
      const f = t.files && t.files[0]; t.value = "";
      if (f) await handleGlobalFile(f);
      return;
    }
    if (t.id === "vpRegion" && S.modal?.type === "videoProposal") {
      const md = S.modal; md.promptDraft = document.getElementById("vpPrompt")?.value || md.promptDraft; md.region = t.value;
      const scene = findScene(md.sceneId); const d = videoModalDefaults(scene, md.rerun, md.region);
      Object.assign(md, { model: d.model, resolution: d.res, duration: d.duration, ratio: d.ratio, prompt_expansion: d.prompt_expansion, include_cast_refs: d.include_cast_refs, generate_audio: d.generate_audio });
      render(); return;
    }
    if (t.id === "vpModel" && S.modal?.type === "videoProposal") {
      const region = document.getElementById("vpRegion")?.value || S.modal.region; const caps = capsFor(region); const mi = caps?.video?.[t.value];
      if (mi) {
        const select = document.getElementById("vpResolution");
        if (select) select.innerHTML = Object.entries(mi.resolutions).map(([id, price]) => `<option value="${esc(id)}">${esc(id)} · ${esc(caps.symbol)}${price}/${L("sec", "秒")}</option>`).join("");
        const dur = document.getElementById("vpDuration"); if (dur) { dur.min = mi.min_duration; dur.max = mi.max_duration; dur.value = clamp(Number(dur.value) || mi.min_duration, mi.min_duration, mi.max_duration); }
        S.modal.promptDraft = document.getElementById("vpPrompt")?.value || S.modal.promptDraft;
      }
      return;
    }
    if (S.modal?.type === "batchUpgrade") {
      if (t.id === "buModel") { S.modal.model = t.value; S.modal.resolution = null; render(); return; }
      if (t.id === "buResolution") { S.modal.resolution = t.value; render(); return; }
      if (t.id === "buAudio") { S.modal.generate_audio = !!t.checked; return; }
    }
    if (S.modal?.type === "platforms" && t.id && t.id.startsWith("pf_")) {
      const card = t.closest(".vs-platform-card"); if (card) card.classList.toggle("selected", !!t.checked);
      S.modal.selected = Array.from(document.querySelectorAll(".vs-platform-card input[type=checkbox]:checked")).map(x => x.id.replace(/^pf_/, ""));
      return;
    }
    if (S.modal?.type === "platforms" && t.id === "platformLang") { S.modal.language = t.value; return; }
    if (S.modal?.type === "subtitles" && (t.id === "subLang" || t.id === "subSource")) { updateSubtitlePreviewFromDom(); return; }
  }
  function onRootContextMenu(ev) {
    const item = ev.target.closest ? ev.target.closest(".vs-project-item[data-id]") : null;
    if (item) {
      ev.preventDefault(); S.modal = null;
      S.contextMenu = { type: "project", projectId: item.dataset.id, x: Math.max(8, Math.min(ev.clientX || 0, window.innerWidth - 250)), y: Math.max(8, Math.min(ev.clientY || 0, window.innerHeight - 318)) };
      render(); const first = root.querySelector(".vs-context-menu button"); if (first) first.focus(); return;
    }
    if (!S.project || S.tab !== "edit") return;
    const ce = ev.target.closest ? ev.target.closest(".vs-clip[data-clip]") : null;
    if (ce) {
      ev.preventDefault();
      const f = findClip(ce.dataset.clip); if (!f) return;
      if (f.track.locked) { toast(L("This track is locked. Unlock it from the track header first.", "此轨道已锁定，请先在轨道标题中解锁。")); return; }
      if (!S.selectedClipIds.includes(ce.dataset.clip)) { S.selectedClipIds = [ce.dataset.clip]; S.selectedClipId = ce.dataset.clip; }
      S.contextMenu = { type: "clip", clipId: ce.dataset.clip, x: Math.max(8, Math.min(ev.clientX || 0, window.innerWidth - 264)), y: Math.max(8, Math.min(ev.clientY || 0, window.innerHeight - 365)) };
      render(); const first = root.querySelector(".vs-context-menu button"); if (first) first.focus(); return;
    }
    const te = ev.target.closest ? ev.target.closest(".vs-track[data-track-id]") : null;
    if (te) {
      ev.preventDefault();
      S.contextMenu = { type: "track", trackId: te.dataset.trackId, x: Math.max(8, Math.min(ev.clientX || 0, window.innerWidth - 250)), y: Math.max(8, Math.min(ev.clientY || 0, window.innerHeight - 280)) };
      render(); const first = root.querySelector(".vs-context-menu button"); if (first) first.focus();
    }
  }
  function onRootDragStart(ev) {
    const el = ev.target.closest ? ev.target.closest("[data-chip-type]") : null; if (!el) return;
    const chip = { type: el.dataset.chipType, id: el.dataset.chipId, label: el.dataset.chipLabel || el.dataset.chipId };
    try {
      ev.dataTransfer.setData("application/x-kfw-chip", JSON.stringify(chip));
      ev.dataTransfer.effectAllowed = "copy";
    } catch (err) {}
  }
  function onRootDragOver(ev) {
    if (!S.project) return;
    const dir = ev.target.closest ? ev.target.closest("#vsDirector") : null; if (!dir) return;
    ev.preventDefault(); try { ev.dataTransfer.dropEffect = "copy"; } catch (err) {}
    const box = document.getElementById("vsComposerBox"); if (box) box.classList.add("drag-over");
  }
  function onRootDragLeave(ev) {
    if (ev.target.closest && !ev.relatedTarget?.closest?.("#vsDirector")) {
      const box = document.getElementById("vsComposerBox"); if (box) box.classList.remove("drag-over");
    }
  }
  function onRootDrop(ev) {
    const dir = ev.target.closest ? ev.target.closest("#vsDirector") : null; if (!dir) return;
    ev.preventDefault();
    const box = document.getElementById("vsComposerBox"); if (box) box.classList.remove("drag-over");
    let raw = "";
    try { raw = ev.dataTransfer.getData("application/x-kfw-chip") || ""; } catch (err) {}
    if (!raw) { try { raw = ev.dataTransfer.getData("text/plain") || ""; } catch (err) {} }
    if (raw && raw.trim().startsWith("{")) addChipFromDrag(raw.trim());
  }
  function snapTimelineTime(raw, excludeIds, fps, pxPerSec) {
    const quant = arr => Math.round(arr * fps) / fps;
    let best = quant(raw); const thr = Math.max(0.035, 9 / Math.max(1, pxPerSec));
    const cands = [0, quant(S.playhead)];
    for (const c of allClips()) if (!excludeIds.includes(c.id) && c._trackType !== "title") { cands.push(quant(c.start), quant(c.start + c.duration)); }
    for (const c of cands) if (Math.abs(c - raw) <= thr && Math.abs(c - raw) < Math.abs(best - raw)) best = c;
    return best;
  }
  function onRootPointerDown(ev) {
    if (!S.open || !S.project || S.tab !== "edit" || ev.button !== 0 || S.playing) return;
    if (ev.target.closest && ev.target.closest("input,textarea,select,button,a,.vs-context-menu,.vs-modal-overlay")) return;
    const total = timelineDuration(); if (total <= 0.05) return;
    const ruler = ev.target.closest ? ev.target.closest(".vs-ruler") : null;
    if (ruler) {
      const r = ruler.getBoundingClientRect(); if (r.width > 0) { S.playhead = clamp((ev.clientX - r.left) / r.width * total, 0, total); render(); ev.preventDefault(); }
      return;
    }
    const clipEl = ev.target.closest ? ev.target.closest(".vs-clip[data-clip]") : null; if (!clipEl) return;
    const f = findClip(clipEl.dataset.clip); if (!f) return;
    if (f.track.locked) return;
    const lane = clipEl.closest(".vs-track-lane"); const laneW = lane ? lane.getBoundingClientRect().width : 1; if (laneW <= 0) return;
    const fps = Number(S.project.format?.fps) || 30, c = f.clip;
    const handle = ev.target.closest(".vs-clip-handle[data-trim]");
    if (handle) {
      S.selectedClipId = c.id; S.selectedClipIds = [c.id]; S.contextMenu = null;
      const sourceStart = Math.max(0, Number(c.source_start) || 0);
      const asset = findAsset(c.asset_id);
      const timeScale = c.asset_kind === "audio" || (c.asset_kind === "video" && c.freeze_at == null);
      const origSpeed = clamp(Number(c.speed) || 1, 0.25, 4);
      const origSpan = Number(c.duration) * origSpeed;
      S._drag = { kind: handle.dataset.trim === "start" ? "trimStart" : "trimEnd", clipId: c.id, startX: ev.clientX, laneW, total, fps,
        origStart: Number(c.start), origDuration: Number(c.duration), sourceStart, assetDur: Number(asset?.duration || c.duration),
        origSpeed, origSpan, timeScale, sceneId: c.scene_id || "", sceneSync: f.track.type === "video" && timeScale && !!c.scene_id,
        minSpeed: 0.25, maxSpeed: 4, minDur: 1 / fps, moved: false };
      render(); ev.preventDefault(); return;
    }
    let ids = [...(S.selectedClipIds || [])];
    const allOrdered = allClips().filter(x => x._trackType !== "title").sort((a, b) => Number(a.start) - Number(b.start));
    if (ev.ctrlKey || ev.metaKey) {
      ids = ids.includes(c.id) ? ids.filter(x => x !== c.id) : ids.concat([c.id]);
      S.selectedClipId = ids[ids.length - 1] || null;
    } else if (ev.shiftKey && S.selectedClipId && allOrdered.some(x => x.id === S.selectedClipId)) {
      const a = allOrdered.findIndex(x => x.id === S.selectedClipId), b = allOrdered.findIndex(x => x.id === c.id);
      const lo = Math.min(a, b), hi = Math.max(a, b); ids = allOrdered.slice(lo, hi + 1).map(x => x.id); S.selectedClipId = c.id;
    } else {
      if (!ids.includes(c.id)) ids = [c.id];
      S.selectedClipId = c.id;
    }
    S.selectedClipIds = ids; S.contextMenu = null; render();
    const items = allClips().filter(x => ids.includes(x.id)).map(x => ({ id: x.id, start: Number(x.start), duration: Number(x.duration), trackId: x._trackId })).filter(x => { const ff = findClip(x.id); return ff && !ff.track.locked; });
    if (!items.length) return;
    S._drag = { kind: "move", startX: ev.clientX, laneW, total, fps, primary: c.id, items, moved: false, delta: 0 };
    ev.preventDefault();
  }
  function onDocPointerMove(ev) {
    const d = S._drag; if (!d) return;
    const dx = ev.clientX - d.startX, dt = dx / d.laneW * d.total;
    if (d.kind === "move") {
      const primary = d.items.find(x => x.id === d.primary) || d.items[0];
      let delta = dt; const nsRaw = primary.start + delta;
      if (!ev.altKey) { const sps = d.laneW / d.total; const sn = snapTimelineTime(nsRaw, d.items.map(x => x.id), d.fps, sps); delta += sn - nsRaw; }
      if (Math.min(...d.items.map(x => x.start + delta)) < 0) delta = -Math.min(...d.items.map(x => x.start));
      d.delta = delta; d.moved = Math.abs(dx) > 2;
      for (const it of d.items) { const el = root.querySelector(`.vs-clip[data-clip="${it.id}"]`); if (el) el.style.left = `${Math.max(0, it.start + delta) / d.total * 100}%`; }
    } else {
      const f = findClip(d.clipId); if (!f) return;
      const sps = d.laneW / d.total; const el = root.querySelector(`.vs-clip[data-clip="${d.clipId}"]`); if (!el) return;
      d.moved = Math.abs(dx) > 2;
      if (d.kind === "trimStart") {
        const origEnd = d.origStart + d.origDuration;
        let ns;
        if (d.timeScale) {
          const minDur = d.origSpan / d.maxSpeed, maxDur = d.origSpan / d.minSpeed;
          const minStart = Math.max(0, origEnd - maxDur), maxStart = origEnd - minDur;
          ns = Math.max(minStart, Math.min(maxStart, d.origStart + dt));
          if (!ev.altKey) ns = snapTimelineTime(ns, [d.clipId], d.fps, sps);
          ns = Math.max(minStart, Math.min(maxStart, ns));
          d.newStart = ns; d.newDuration = origEnd - ns;
          d.newSpeed = clamp(d.origSpan / d.newDuration, d.minSpeed, d.maxSpeed);
        } else {
          const minStart = Math.max(0, d.origStart - d.sourceStart), maxStart = origEnd - d.minDur;
          ns = Math.max(minStart, Math.min(maxStart, d.origStart + dt));
          if (!ev.altKey) ns = snapTimelineTime(ns, [d.clipId], d.fps, sps);
          ns = Math.max(minStart, Math.min(maxStart, ns));
          d.newStart = ns; d.newDuration = origEnd - ns;
        }
        el.style.left = `${ns / d.total * 100}%`; el.style.width = `${d.newDuration / d.total * 100}%`;
      } else {
        if (d.timeScale) {
          const minDur = d.origSpan / d.maxSpeed, maxDur = d.origSpan / d.minSpeed;
          let ne = d.origStart + clamp(d.origDuration + dt, minDur, maxDur);
          if (!ev.altKey) ne = snapTimelineTime(ne, [d.clipId], d.fps, sps);
          d.newDuration = Math.max(minDur, Math.min(maxDur, ne - d.origStart));
          d.newEnd = d.origStart + d.newDuration;
          d.newSpeed = clamp(d.origSpan / d.newDuration, d.minSpeed, d.maxSpeed);
        } else {
          const maxDur = Math.max(d.origDuration, d.assetDur - d.sourceStart);
          let ne = Math.max(d.origStart + d.minDur, Math.min(d.origStart + maxDur, d.origStart + d.origDuration + dt));
          if (!ev.altKey) ne = snapTimelineTime(ne, [d.clipId], d.fps, sps);
          d.newEnd = Math.max(d.origStart + d.minDur, Math.min(d.origStart + maxDur, ne));
          d.newDuration = d.newEnd - d.origStart;
        }
        el.style.width = `${d.newDuration / d.total * 100}%`;
      }
      // Live speed hint while resizing (badge is replaced by a fresh render after commit).
      if (d.timeScale && d.newSpeed) { el.dataset.speedHint = d.newSpeed.toFixed(2) + "×"; el.title = (d.newSpeed > 1 ? "快进 " : d.newSpeed < 1 ? "慢放 " : "原速 ") + d.newSpeed.toFixed(2) + "×"; const badges = el.querySelector(".vs-clip-badges"); if (badges) badges.textContent = d.newSpeed.toFixed(2) + "×"; }
    }
  }
  function onDocPointerUp(ev) {
    const d = S._drag; if (!d) return; S._drag = null;
    if (!d.moved) return;
    if (d.kind === "move") {
      const ops = d.items.filter(it => Math.abs(d.delta) > 0.0001).map(it => ({ op: "move", clip_id: it.id, start: Math.max(0, it.start + d.delta) }));
      if (ops.length) editOps(ops, "Moved clip(s) on timeline").catch(err => toast(err.message, "error"));
    } else if (d.kind === "trimStart" || d.kind === "trimEnd") {
      if (d.timeScale) {
        const speedChanged = Math.abs((d.newSpeed || d.origSpeed) - d.origSpeed) > 0.002;
        const spanChanged = Math.abs((d.newDuration || d.origDuration) - d.origDuration) > 0.002 || (d.kind === "trimStart" && Math.abs((d.newStart || d.origStart) - d.origStart) > 0.002);
        if (speedChanged || spanChanged) {
          const ratio = d.newDuration / d.origDuration;
          const unsupportedVoices = d.sceneSync ? allClips().filter(c => c.id !== d.clipId && c._trackType === "audio" && c.scene_id === d.sceneId && c.asset_kind === "audio").map(c => ({ clipId: c.id, name: c.name || c.id, need: (Number(c.speed) || 1) / ratio })).filter(x => x.need < 0.25 - 1e-6 || x.need > 4 + 1e-6) : [];
          const op = { op: d.sceneSync ? "time_scale_scene" : "scale_clip", clip_id: d.clipId, duration: d.newDuration, speed: d.newSpeed || d.origSpeed };
          if (d.kind === "trimStart") op.start = d.newStart;
          editOps([op], d.sceneSync ? "Scene sync · video/voice time-scale + subtitle timing + following scenes (free)" : "Time-scaled clip (fast-forward / slow-motion)").then(() => {
            const sp = Number(d.newSpeed || d.origSpeed);
            if (d.sceneSync) {
              const voiceAll = allClips().filter(c => c._trackType === "audio" && c.scene_id === d.sceneId).length;
              const voiceN = Math.max(0, voiceAll - unsupportedVoices.length);
              const cueN = (S.project?.subtitles?.cues || []).length;
              toast((sp > 1.001 ? L(`Fast-forward ${sp.toFixed(2)}×`, `快进 ${sp.toFixed(2)}×`) : sp < 0.999 ? L(`Slow motion ${sp.toFixed(2)}×`, `慢放 ${sp.toFixed(2)}×`) : L("Speed unchanged", "速度不变")) + L(` — scene synced locally & free: ${voiceN} voice clip(s), subtitle timing${cueN ? ` (${cueN} cues total)` : ""}, following scenes/clips.`, ` · 已本地免费联动：${voiceN} 个语音片段、字幕时间${cueN ? `（共 ${cueN} 条）` : ""}、后续场景与片段已顺移。`) + (unsupportedVoices.length ? L(` ${unsupportedVoices.length} voice clip(s) exceed the free speed range — a paid request is shown; nothing charged.`, ` 另有 ${unsupportedVoices.length} 个语音片段超出免费变速范围，已弹出付费同步请求，未自动扣费。`) : ""));
            } else {
              toast(sp > 1.001 ? L(`Fast-forward: ${sp.toFixed(2)}× speed. The content was not cropped.`, `快进：${sp.toFixed(2)}× 速度；内容未被裁剪。`) : sp < 0.999 ? L(`Slow motion: ${sp.toFixed(2)}× speed. Full content preserved.`, `慢放：${sp.toFixed(2)}× 速度；完整内容保留。`) : L(`Playback speed: ${sp.toFixed(2)}×.`, `播放速度：${sp.toFixed(2)}×。`));
            }
            if (unsupportedVoices.length) {
              S.modal = { type: "syncPaidRequest", sceneId: d.sceneId, voices: unsupportedVoices, ratio, speed: sp };
              render();
            }
          }).catch(err => { toast(err.message, "error"); render(); });
        }
      } else if (d.kind === "trimStart") {
        const delta = d.newStart - d.origStart; if (Math.abs(delta) > 0.0001) editOps([{ op: "trim", clip_id: d.clipId, edge: "start", delta }], "Trimmed clip start").catch(err => { toast(err.message, "error"); render(); });
      } else {
        const delta = d.origDuration - d.newDuration; if (Math.abs(delta) > 0.0001) editOps([{ op: "trim", clip_id: d.clipId, edge: "end", delta }], "Trimmed clip end").catch(err => { toast(err.message, "error"); render(); });
      }
    }
    S._justDragged = true; setTimeout(() => { S._justDragged = false; }, 80);
  }
  function onRootKeyDown(ev) {
    if (ev.key === "Escape" && S.contextMenu) { ev.preventDefault(); S.contextMenu = null; render(); return; }
    if ((ev.key === "Enter" || ev.key === " ") && ev.target?.matches?.(".vs-media-tile-clickable[data-action]")) { ev.preventDefault(); handleAction("open-asset", ev.target, ev).catch(err => toast(err.message, "error")); return; }
    if (ev.target?.id === "vsChatInput") {
      if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); sendChat().catch(err => toast(err.message, "error")); }
      return;
    }
    if (ev.target?.id === "vsPromptConsultInput") {
      if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); sendPromptConsult().catch(err => toast(err.message, "error")); }
      return;
    }
    if (ev.target?.id === "vsConsultCustomInput") {
      if (ev.key === "Enter" && !ev.shiftKey && !ev.isComposing) { ev.preventDefault(); const btn = ev.target.closest(".vs-consult-custom-row")?.querySelector('[data-action="prompt-consult-custom-confirm"]'); if (btn) handleAction("prompt-consult-custom-confirm", btn, ev).catch(err => toast(err.message, "error")); }
      return;
    }
    if (ev.target?.id === "vsPromptEdit") {
      if (ev.key === "Enter" && (ev.ctrlKey || ev.metaKey)) {
        ev.preventDefault();
        const btn = document.querySelector('[data-action="prompt-edit-submit"]');
        if (btn) submitPromptEdit(btn).catch(err => toast(err.message, "error"));
      } else if (ev.key === "Escape") { ev.preventDefault(); S.editingMessageId = null; S.editingPromptDraft = ""; S.chatFocus = true; render(); }
      return;
    }
    if (ev.target?.id === "vsAgentRenameInput" && ev.key === "Enter") {
      ev.preventDefault();
      const btn = document.querySelector('[data-action="agent-rename-submit"]');
      if (btn) handleAction("agent-rename-submit", btn, ev).catch(err => toast(err.message, "error"));
      return;
    }
    if (ev.key === "Escape" && S.editingMessageId && !S.modal) { ev.preventDefault(); S.editingMessageId = null; S.editingPromptDraft = ""; S.chatFocus = true; render(); return; }
    if (ev.key === "Escape" && S.modal) { ev.preventDefault(); S.modal = null; render(); }
  }
  function onDocumentKeyDown(ev) {
    if (!S.open) return;
    const tag = (ev.target?.tagName || "").toLowerCase();
    if (["input", "textarea", "select"].includes(tag) || ev.target?.isContentEditable) return;
    if (S.modal) return;
    if (ev.code === "Space" && S.tab === "edit") { ev.preventDefault(); togglePlayback(); }
    else if ((ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "z" && !ev.shiftKey) {
      ev.preventDefault();
      api("/api/video/version", { body: { project_id: S.project?.id, action: "undo" } }).then(data => { applyStateAndSummary(data); S._lastChatCount = -1; S._scrollChat = true; render(); }).catch(err => toast(err.message, "error"));
    } else if ((ev.ctrlKey || ev.metaKey) && ((ev.key.toLowerCase() === "z" && ev.shiftKey) || ev.key.toLowerCase() === "y")) {
      ev.preventDefault();
      api("/api/video/version", { body: { project_id: S.project?.id, action: "redo" } }).then(data => { applyStateAndSummary(data); S._lastChatCount = -1; S._scrollChat = true; render(); }).catch(err => toast(err.message, "error"));
    } else if (S.tab === "edit" && (ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "c") {
      ev.preventDefault(); copyClipboard(false);
    } else if (S.tab === "edit" && (ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "x") {
      ev.preventDefault(); copyClipboard(true);
    } else if (S.tab === "edit" && (ev.ctrlKey || ev.metaKey) && ev.key.toLowerCase() === "v") {
      ev.preventDefault(); pasteClipboard();
    } else if (S.tab === "edit" && ev.key.toLowerCase() === "s" && !ev.ctrlKey && !ev.metaKey) {
      const btn = root.querySelector('[data-action="split-clip"]'); if (btn && !btn.disabled) { ev.preventDefault(); handleAction("split-clip", btn, ev).catch(err => toast(err.message, "error")); }
    } else if (S.tab === "edit" && (ev.key === "Delete" || ev.key === "Backspace")) {
      if (selectedClipIdsNow().length) { ev.preventDefault(); deleteSelectedClips(selectedClipIdsNow(), ev.shiftKey); }
    } else if (S.tab === "edit" && (ev.key === "ArrowLeft" || ev.key === "ArrowRight")) {
      ev.preventDefault(); const step = (Number(S.project.format?.fps) || 30); const delta = (ev.key === "ArrowRight" ? 1 : -1) * (ev.shiftKey ? step * 10 : 1) / step; S.playhead = clamp(S.playhead + delta, 0, timelineDuration()); render();
    } else if (S.tab === "edit" && ev.key.toLowerCase() === "m" && !ev.ctrlKey && !ev.metaKey) {
      const ids = selectedClipIdsNow(); if (ids.length) {
        ev.preventDefault(); const first = findClip(ids[0])?.clip; if (first) editOps(ids.map(id => ({ op: "set_props", clip_id: id, props: { muted: !first.muted } })), "Toggle mute").catch(err => toast(err.message, "error"));
      }
    }
  }

  // ---------------------------------------------------------------------
  // Open / close / boot
  // ---------------------------------------------------------------------
  async function openStudio() {
    ensureRoot();
    if (S.open) return;
    const ds = document.getElementById("dataStudio");
    if (ds && !ds.hidden) { const close = document.getElementById("studioClose"); if (close) close.click(); else ds.hidden = true; }
    if (S.playing) stopPlayback(false);
    S._projectSidebarCollapsed = false;
    S.open = true; root.hidden = false;
    document.body.classList.add("video-studio-open");
    const rail = document.getElementById("railVideo"); if (rail) { rail.classList.add("active"); rail.setAttribute("aria-expanded", "true"); }
    root.innerHTML = `<div class="vs-app"><aside class="vs-library"></aside><div class="vs-work"><main class="vs-main"><div class="vs-loading-line"><span class="vs-spinner"></span>${L("Opening Video Studio…", "正在打开 Video Studio…")}</div></main></div></aside></div>`;
    try {
      const boot = await reloadBootstrap(false);
      const saved = localStorage.getItem("kfw-video-project") || "";
      const valid = (boot.projects || []).find(p => p.id === saved) || (boot.projects || [])[0];
      if (valid) await selectProject(valid.id);
      else { S.project = null; S.tab = "produce"; S.agentView = "chat"; setPromptConsult(null); render(); await startPromptConsult("new"); }
    } catch (err) {
      root.innerHTML = `<div class="vs-empty"><h1>${L("Could not open Video Studio", "无法打开 Video Studio")}</h1><p>${esc(err.message)}</p><button type="button" class="vs-btn primary" data-action="close-studio">${L("Close", "关闭")}</button></div>`;
      // The error view still needs the action handler; root listeners are attached once in init.
    }
  }
  function closeStudio(silent = false) {
    if (!S.open) return;
    if (S.playing) stopPlayback(false);
    if (S.pollTimer) clearInterval(S.pollTimer); S.pollTimer = null;
    S.open = false; S.modal = null; S._projectSidebarCollapsed = false;
    if (root) root.hidden = true;
    document.body.classList.remove("video-studio-open");
    const rail = document.getElementById("railVideo"); if (rail) { rail.classList.remove("active"); rail.removeAttribute("aria-expanded"); }
    if (!silent) { const inp = document.getElementById("input"); if (inp) { try { inp.focus(); } catch (err) {} } }
  }
  function onRailOtherClick(ev) {
    if (!S.open) return;
    const btn = ev.target.closest ? ev.target.closest("#railExplorer,#railStudio,#railSettings") : null;
    if (btn) closeStudio(true);
  }
  function init() {
    if (initialized) return; initialized = true;
    S.lang = currentLang();
    loadVideoPanelWidths();
    try { const pw = parseInt(localStorage.getItem(PREVIEW_WIDTH_KEY) || "", 10); S._previewWidth = pw >= 280 && pw <= 1600 ? pw : 0; } catch (e) { S._previewWidth = 0; }
    ensureRoot();
    root.addEventListener("click", onRootClick);
    root.addEventListener("pointerdown", onRootPointerDown);
    window.addEventListener("pointermove", onDocPointerMove);
    window.addEventListener("pointerup", onDocPointerUp);
    window.addEventListener("pointercancel", onDocPointerUp);
    root.addEventListener("contextmenu", onRootContextMenu);
    root.addEventListener("input", onRootInput);
    root.addEventListener("change", onRootChange);
    root.addEventListener("dragstart", onRootDragStart);
    root.addEventListener("dragover", onRootDragOver);
    root.addEventListener("dragleave", onRootDragLeave);
    root.addEventListener("drop", onRootDrop);
    root.addEventListener("keydown", onRootKeyDown);
    document.addEventListener("keydown", onDocumentKeyDown);
    document.addEventListener("click", onRailOtherClick, true);
    root.addEventListener("scroll", (e) => { if (e.target && e.target.id === "vsDirectorScroll") { const wrap = e.target.closest(".vs-agent-chat-body"); if (wrap && wrap.classList.contains("questions-open")) updateAgentQuestionActiveState(wrap); } }, true);
    document.addEventListener("click", (e) => { if (!S.open) return; const wrap = root.querySelector(".vs-agent-chat-body.questions-open"); if (wrap && !(e.target.closest && e.target.closest(".vs-agent-question-dock"))) closeAgentQuestions(wrap); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape" && S.open) { const wrap = root.querySelector(".vs-agent-chat-body.questions-open"); if (wrap) { closeAgentQuestions(wrap); const bubble = wrap.querySelector(".vs-agent-question-bubble"); if (bubble) bubble.focus(); } } });
    const railVideo = document.getElementById("railVideo");
    if (railVideo) railVideo.addEventListener("click", () => {
      if (S.open) { S._projectSidebarCollapsed = !S._projectSidebarCollapsed; render(); }
      else { S._projectSidebarCollapsed = false; openStudio(); }
    });
    const openKeysFromSettings = document.getElementById("openVideoStudioSettings");
    if (openKeysFromSettings) openKeysFromSettings.addEventListener("click", async () => {
      const sc = document.getElementById("settingsClose"); if (sc) sc.click();
      await openStudio();
      if (S.open) { S.modal = { type: "settings" }; render(); }
    });
    const railLang = document.getElementById("railLang");
    if (railLang) railLang.addEventListener("click", () => {
      setTimeout(() => { const nl = currentLang(); if (nl !== S.lang) { S.lang = nl; if (S.open) { reloadBootstrap(false).then(() => render()).catch(() => render()); } } }, 80);
    });
    window.addEventListener("resize", () => { if (S.open && S.playing) stopPlayback(false); });
    window.VideoStudio = { open: openStudio, close: closeStudio, refresh: () => S.open ? refreshProject() : null };
    if (location.hash === "#video" || (new URLSearchParams(location.search)).get("video") === "1") setTimeout(openStudio, 500);
  }
  function currentLang() {
    let v = "";
    try { v = localStorage.getItem("llm-chat-lang") || document.documentElement.lang || "en"; } catch (err) {}
    return String(v || "").toLowerCase().startsWith("zh") ? "zh" : "en";
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
