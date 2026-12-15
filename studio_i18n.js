/* ============================================================================
   Data Studio — localization runtime
   English source strings are localized in place at render time. The lookup
   table lives in studio_zh.js (window.STUDIO_ZH). English remains the source
   of truth: switching back to English restores the original text nodes.
   ========================================================================== */
(function () {
  "use strict";

  const ROOT_SEL = ".studio-shell, .studio-modal-overlay, .studio-menu, .studio-drop-veil, .studio-tip, .data-filter-pop";
  const TEXT_SKIP = [
    "pre", "code", "kbd", "textarea", "input", "script", "style", "svg",
    ".s-table", ".s-grid",
    ".ai-bubble", ".ai-msg", ".s-md", ".sql-highlight",
    ".dash-widget-title", ".dash-widget-sub", ".dash-kpi-label", ".dash-kpi-caption", ".pill-name", ".pivot-field .name",
    "[data-no-i18n]", "[contenteditable='true']", "select[data-no-i18n]",
  ].join(",");
  const ATTR_SKIP = "[data-no-i18n], [contenteditable='true'], .s-md, .ai-bubble, .studio-source-list, .studio-tree, .studio-file-list, .s-table, .s-grid, select[data-no-i18n], .dash-widget-title, .pill-name, .pivot-field .name";

  // Selects whose <option> labels are user data (asset names, dataset/field names).
  const DYNAMIC_OPTION_SELECTS = new Set([
    "sqlQuerySelect", "resultChartX", "resultChartY",
    "pivotSelect", "pivotDataset", "pivotAIDataset",
    "chartSelect", "chartPivotSelect", "chartQuerySelect", "chartSeriesSelect",
    "chartXSelect", "chartYSelect", "chartAIDataset",
    "dashSelect", "analysisSelect", "analysisDatasetSelect", "analysisTemplateSelect",
    "pfField", "widgetAsset", "widgetKpiQuery", "widgetKpiField", "autoStepTarget",
  ]);
  function isDynamicOption(node) {
    const opt = node.parentElement;
    if (!opt || opt.tagName !== "OPTION") return false;
    const sel = opt.closest("select");
    if (!sel) return false;
    return sel.hasAttribute("data-step-target") || DYNAMIC_OPTION_SELECTS.has(sel.id);
  }
  const ATTRS = ["title", "placeholder", "aria-label"];

  const textOriginals = new WeakMap();
  const attrOriginals = new WeakMap();
  let observer = null;
  let scheduled = false;
  let queue = new Set();

  function isZh() {
    return document.documentElement.lang === "zh";
  }
  function dict() {
    return window.STUDIO_ZH || {};
  }

  // Dynamic, data-dependent strings: translate the frame, keep the values.
  const PATTERNS = [
    [/^(\d[\d,]*)\s+rows?$/i, "$1 行"],
    [/^(\d[\d,]*)\s+columns?$/i, "$1 列"],
    [/^(\d[\d,]*)\s+databases?$/i, "$1 个数据库"],
    [/^(\d[\d,]*)\s+values?$/i, "$1 个值"],
    [/^(\d[\d,]*)\s+filters?$/i, "$1 个筛选条件"],
    [/^(\d[\d,]*)\s+relationships?$/i, "$1 个关系"],
    [/^(\d[\d,]*)\s+many-to-many$/i, "$1 个多对多"],
    [/^(\d[\d,]*)\s+key links?$/i, "$1 个键关联"],
    [/^(\d[\d,]*)[–-](\d[\d,]*)\s+of\s+(\d[\d,]*)\s+rows$/i, "$3 行中的第 $1–$2 行"],
    [/^(\d[\d,]*)\s+rows? loaded$/i, "已加载 $1 行"],
    [/^\+(\d[\d,]*)\s+more$/i, "还有 $1 项"],
    [/^(\d[\d,]*)\s+sources?$/i, "$1 个数据源"],
    [/^(\d[\d,]*)\s+tables?$/i, "$1 张表"],
    [/^(\d[\d,]*)\s+fields?$/i, "$1 个字段"],
    [/^(\d[\d,]*)\s+charts?$/i, "$1 个图表"],
    [/^(\d[\d,]*)\s+pivots?$/i, "$1 个透视表"],
    [/^(\d[\d,]*)\s+widgets?$/i, "$1 个组件"],
    [/^Selected ([\s\S]+)$/i, "已选择 $1"],
    [/^Moved ([\s\S]+)$/i, "已移动 $1"],
    [/^Resized ([\s\S]+)$/i, "已调整大小 $1"],
    [/^Undid ([\s\S]+)$/i, "已撤销 $1"],
    [/^Redid ([\s\S]+)$/i, "已重做 $1"],
    [/^vs ([\s\S]+)$/i, "对比 $1"],
    [/^column (\d+(?:\.\d+)?), row (\d+(?:\.\d+)?)$/i, "第 $1 列，第 $2 行"],
    [/^Preview width (\d+) px$/i, "预览宽度 $1 px"],
    [/^Grid canvas: (\d+) columns\. Drag any edge or corner on the canvas to resize\.$/i, "网格画布：$1 列。在画布上拖动任意边或角可调整大小。"],
    [/^(\d[\d,]*)\s+sections?$/i, "$1 个章节"],
    [/^(\d[\d,]*)\s+analyses$/i, "$1 个分析"],
    [/^(\d[\d,]*)\s+results?$/i, "$1 条结果"],
    [/^(\d[\d,]*)\s+chars$/i, "$1 个字符"],
    [/^just now$/i, "刚刚"],
    [/^Every (\d+) min$/i, "每 $1 分钟"],
    [/^Daily at (\d{1,2}:\d{2})$/i, "每天 $1"],
    [/^Monthly on day (\d+) at (\d{1,2}:\d{2})$/i, "每月 $1 日 $2"],
    [/^Updated ([\s\S]+)$/i, "已更新 $1"],
    [/^Next ([\s\S]+)$/i, "下次 $1"],
    [/^Saved ([\s\S]+)$/i, "已保存 $1"],
    [/^Created ([\s\S]+)$/i, "已创建 $1"],
    [/^Deleted ([\s\S]+)$/i, "已删除 $1"],
    [/^(\d+)\s*s ago$/i, "$1 秒前"],
    [/^(\d+)\s*m ago$/i, "$1 分钟前"],
    [/^(\d+)\s*h ago$/i, "$1 小时前"],
    [/^(\d+)\s*d ago$/i, "$1 天前"],
    [/^(\d[\d,]*)\s+objects? found$/i, "找到 $1 个对象"],
    [/^(\d[\d,]*)\s+analysis sections?$/i, "$1 个分析章节"],
    [/^(\d[\d,]*)\s+source rows?$/i, "$1 行源数据"],
    [/^(\d[\d,]*)\s+rows? in result$/i, "结果共 $1 行"],
    [/^(\d[\d,]*)\s+points?$/i, "$1 个数据点"],
    [/^(\d[\d,]*)\s+steps?$/i, "$1 个步骤"],
    [/^(\d[\d,]*)\s+groups?$/i, "$1 组"],
    [/^(\d[\d,]*)\s+measures?$/i, "$1 个度量"],
    [/^(\d[\d,]*)\s+charts?$/i, "$1 个图表"],
    [/^(\d[\d,]*)\s+queries$/i, "$1 个查询"],
    [/^(\d[\d,]*)\s+objects?$/i, "$1 个对象"],
    [/^(\d[\d,]*)\s+views?$/i, "$1 个视图"],
    [/^(\+?\d[\d,]*)\s+more\s+files?$/i, "$1 个文件"],
    [/^(.+?)\s+·\s+double-click to query$/i, "$1 · 双击查询"],
    [/^(.+?)\s+·\s+saved$/i, "$1 · 已保存"],
    [/^(\d[\d,]*)\s+more\s+groups?$/i, "另外 $1 组"],
    [/^Ln (\d+), Col (\d+)$/i, "第 $1 行，第 $2 列"],
    [/^Page (\d+) of (\d+)$/i, "第 $1 / $2 页"],
    [/^(\d+)% confidence$/i, "$1% 置信度"],
    [/^(.+?) has no rows$/i, "$1 没有数据行"],
  ];

  const PREFIXES = [
    [/^Connecting ([\s\S]+)…$/i, "正在连接 $1…"],
    [/^(.+) added$/i, "$1 已添加"],
    [/^Use up to ([\d,]+) rows?$/i, "最多使用 $1 行"],
    [/^The last ([\s\S]+)$/i, "最近 $1"],
    [/^Describe the result you need\. The copilot writes a read-only query for ([\s\S]+)$/i, "描述你需要的结果。Copilot 会为其编写只读查询：$1"],
    [/^Could not add ([\s\S]+?)[：:]\s*([\s\S]+)$/i, "无法添加 $1：$2"],
    [/^Could not load Data Studio:\s*([\s\S]+)$/i, "无法加载 Data Studio：$1"],
    [/^Some sources could not be inspected:\s*([\s\S]+)$/i, "部分数据源无法检查：$1"],
    [/^Could not export this table:\s*([\s\S]+)$/i, "无法导出此表：$1"],
    [/^Could not save:\s*([\s\S]+)$/i, "无法保存：$1"],
    [/^Could not save Data Studio:\s*([\s\S]+)$/i, "无法保存 Data Studio：$1"],
    [/^Could not open "([^"]+)":\s*([\s\S]+)$/i, "无法打开「$1」：$2"],
    [/^Could not ([\s\S]+)$/i, "无法$1"],
  ];

  const WEEKDAY_ZH = { Mon: "周一", Tue: "周二", Wed: "周三", Thu: "周四", Fri: "周五", Sat: "周六", Sun: "周日" };

  function lookupSimple(text) {
    if (!text || !/[A-Za-z]/.test(text)) return null;
    const table = dict();
    if (Object.prototype.hasOwnProperty.call(table, text)) return table[text];
    // "Mon, Tue, Wed at 08:00" schedule description.
    const weekly = /^(Mon|Tue|Wed|Thu|Fri|Sat|Sun)((?:,\s*(?:Mon|Tue|Wed|Thu|Fri|Sat|Sun))*)\s+at\s+(\d{1,2}:\d{2})$/i.exec(text);
    if (weekly) {
      const days = [weekly[1]].concat(weekly[2] ? weekly[2].split(",").map((d) => d.trim()) : []);
      return days.map((d) => WEEKDAY_ZH[d] || d).join("、") + " " + weekly[3];
    }
    for (let i = 0; i < PATTERNS.length; i++) {
      if (PATTERNS[i][0].test(text)) return text.replace(PATTERNS[i][0], PATTERNS[i][1]);
    }
    return null;
  }

  // Exact match, dynamic pattern, or a " · " separated composite such as
  // "Data file · 12 objects" where each segment can be localized on its own.
  function lookup(text) {
    const direct = lookupSimple(text);
    if (direct != null) return direct;
    if (text.indexOf(" · ") >= 0) {
      const parts = text.split(" · ");
      let changed = false;
      const out = parts.map((part) => {
        const translated = lookupSimple(part);
        if (translated != null && translated !== part) { changed = true; return translated; }
        return part;
      });
      if (changed) return out.join(" · ");
    }
    return null;
  }

  // Translate a standalone message (toasts, tooltips) outside the DOM walker.
  function tr(message) {
    const original = String(message == null ? "" : message);
    if (!isZh()) return original;
    const trimmed = original.trim();
    const direct = lookup(trimmed);
    if (direct) return direct;
    for (let i = 0; i < PREFIXES.length; i++) {
      if (PREFIXES[i][0].test(trimmed)) return trimmed.replace(PREFIXES[i][0], PREFIXES[i][1]);
    }
    return original;
  }

  function translateTextNode(node) {
    const raw = node.nodeValue;
    if (!raw) return;
    if (isDynamicOption(node)) {
      const opt = node.parentElement;
      // Empty-value options are "no data yet" placeholders; tpl_ options are
      // built-in analysis templates. Real asset/field names stay untouched.
      const staticPlaceholder = opt && (opt.value === "" || String(opt.value).indexOf("tpl_") === 0);
      if (!staticPlaceholder) return;
    }
    const m = /^(\s*)([\s\S]*?)(\s*)$/.exec(raw);
    const core = m[2];
    if (!core || !/[A-Za-z]/.test(core)) return;
    const translated = lookup(core);
    if (translated == null || translated === core) return;
    if (!textOriginals.has(node)) textOriginals.set(node, raw);
    node.nodeValue = m[1] + translated + m[3];
  }

  function restoreTextNode(node) {
    if (textOriginals.has(node)) {
      node.nodeValue = textOriginals.get(node);
    }
  }

  function translateAttrs(el) {
    if (!el || el.nodeType !== 1) return;
    if (el.closest(ATTR_SKIP)) return;
    for (let i = 0; i < ATTRS.length; i++) {
      const name = ATTRS[i];
      const value = el.getAttribute(name);
      if (!value || !/[A-Za-z]/.test(value)) continue;
      const translated = lookup(value.trim());
      if (translated == null || translated === value) continue;
      let store = attrOriginals.get(el);
      if (!store) { store = {}; attrOriginals.set(el, store); }
      if (!Object.prototype.hasOwnProperty.call(store, name)) store[name] = value;
      el.setAttribute(name, translated);
    }
    const valueSource = el.getAttribute("data-i18n-value");
    if (valueSource != null) {
      const translatedValue = lookup(valueSource.trim());
      if (translatedValue != null && translatedValue !== valueSource) {
        let store = attrOriginals.get(el);
        if (!store) { store = {}; attrOriginals.set(el, store); }
        if (!Object.prototype.hasOwnProperty.call(store, "value")) store.value = el.value;
        el.value = translatedValue;
      }
    }
  }

  function restoreAttrs(el) {
    if (!el || el.nodeType !== 1) return;
    const store = attrOriginals.get(el);
    if (!store) return;
    Object.keys(store).forEach((name) => el.setAttribute(name, store[name]));
  }

  function isStudioNode(el) {
    return !!el && !!el.closest && !!el.closest(ROOT_SEL);
  }

  function localizeNode(root) {
    if (!root || !root.isConnected) return;
    if (root.nodeType === 3) {
      const parent = root.parentElement;
      if (parent && isStudioNode(parent) && !parent.closest(TEXT_SKIP)) translateTextNode(root);
      return;
    }
    if (root.nodeType !== 1) return;
    if (!isStudioNode(root) || root.closest(TEXT_SKIP)) return;
    translateAttrs(root);
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    let node;
    while ((node = walker.nextNode())) {
      const parent = node.parentElement;
      if (!parent || parent.closest(TEXT_SKIP)) continue;
      translateTextNode(node);
    }
    const elements = root.querySelectorAll("*");
    for (let i = 0; i < elements.length; i++) {
      if (elements[i].closest(ATTR_SKIP)) continue;
      translateAttrs(elements[i]);
    }
  }

  function restoreNode(root) {
    if (!root || !root.isConnected) return;
    if (root.nodeType === 3) { restoreTextNode(root); return; }
    if (root.nodeType !== 1) return;
    restoreAttrs(root);
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, null);
    let node;
    while ((node = walker.nextNode())) restoreTextNode(node);
    const elements = root.querySelectorAll("*");
    for (let i = 0; i < elements.length; i++) restoreAttrs(elements[i]);
  }

  function studioRoots() {
    return Array.prototype.slice.call(document.querySelectorAll(ROOT_SEL));
  }

  function apply() {
    const roots = studioRoots();
    for (let i = 0; i < roots.length; i++) {
      if (isZh()) localizeNode(roots[i]);
      else restoreNode(roots[i]);
    }
  }

  function flush() {
    scheduled = false;
    const nodes = queue;
    queue = new Set();
    nodes.forEach((node) => {
      if (!node.isConnected) return;
      if (isZh()) localizeNode(node);
      else restoreNode(node);
    });
  }

  function schedule(node) {
    queue.add(node);
    if (scheduled) return;
    scheduled = true;
    requestAnimationFrame(flush);
  }

  function onMutations(mutations) {
    for (let i = 0; i < mutations.length; i++) {
      const added = mutations[i].addedNodes;
      for (let j = 0; j < added.length; j++) {
        const node = added[j];
        if (node.nodeType === 3) {
          const parent = node.parentElement;
          if (parent && isStudioNode(parent)) schedule(node);
          continue;
        }
        if (node.nodeType !== 1) continue;
        if (isStudioNode(node)) { schedule(node); continue; }
        if (node.querySelector && node.querySelector(ROOT_SEL)) schedule(node);
      }
    }
  }

  function start() {
    apply();
    if (observer) return;
    observer = new MutationObserver(onMutations);
    observer.observe(document.body, { childList: true, subtree: true });
  }

  function stop() {
    if (!observer) return;
    observer.disconnect();
    observer = null;
  }

  document.addEventListener("kf:langchange", () => apply());

  window.StudioI18N = { start: start, stop: stop, apply: apply, tr: tr, lang: function () { return isZh() ? "zh" : "en"; } };
})();
