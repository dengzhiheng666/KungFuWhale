# 17 · 笔顺字形门禁：防「倒字 / 空心笔画」（v1.17.0）

> 复盘对象：汉字「宸」成片（2026-12-23 用户反馈）。「身份档案」场右侧「笔顺 · 一笔一笔写给你看」卡片里，**字形上下颠倒**，且**每一笔都是空心描边**。返修记录见 `宸/deliverables/制作说明.md §十`。

## 1. 两个根因（都不是偶发）

| 现象 | 根因 | 为什么会发生 |
|---|---|---|
| 字形上下颠倒 | `hanzi_strokes.py` 取到的 Makemeahanzi `strokes`/`medians` 是 **y 向上**（原点左下，基线 ≈0，字顶 ≈900）；直接放进 `viewBox="0 0 1024 1024"`（y 向下）的 SVG，没有翻转 | 研究页主图（`make_stroke_sheet.py` 主 SVG）做了 `translate(0,900) scale(1,-1)`，**单笔放大卡片却漏了**；成片 stage 照抄了 path 数据却没抄 transform |
| 笔画空心 | `#stroke-svg path{fill:none; stroke:#0c2725; stroke-width:54}` —— 用 54px 粗描边去“描”笔画轮廓，内部不填充；`stroke-dashoffset` 还直接作用在轮廓 path 上 | 把「描边动画」的思路套在**轮廓 path** 上，而不是「实心轮廓 + 中线遮罩」 |

**共同点**：两处错误都是「用眼睛看一帧觉得像字」就能糊弄过去，旧门禁（`check_stage_layout.mjs`）只查布局矩形、不查字形方向与填充方式，所以没有拦住。

## 2. 硬规则（R1–R6）

- **R1 · 坐标必须翻转**：Makemeahanzi 数据是 y-up。任何画它的 SVG 都必须把 path 包在 `<g transform="scale(1,-1) translate(0,-900)">`（等价 `translate(0,900) scale(1,-1)`）里，`viewBox="0 0 1024 1024"`。**不要**在外部再套第二层翻转，也不要只翻一半（比如只翻轮廓不翻 median）。
- **R2 · 笔画必须实心**：每笔是真实轮廓 `<path d=outline fill="#0c2725" stroke="none">`。**禁止** `fill:none` + 粗 `stroke` 画轮廓（那必然是空心字）；也禁止只画 median 粗线（不是规范字形）。
- **R3 · 逐笔书写用遮罩，不用轮廓描边**：每笔一个 `<mask>`，里面是该笔 **median 折线的白色粗线**（`stroke-width = 2 × 轮廓到中线最大距离 + 余量`，组件自动算），用 `stroke-dashoffset` 推进；`pr>=1` 时**移除 mask** 显示完整实心轮廓（防遮罩残差缺角）。未写部分用 10% 淡实心底稿提示。
- **R4 · 用现成组件，不手写第二套**：`templates/stroke-writer/`（`stroke-writer.js` + `stroke-writer.css` + `demo.html`）。`mount(svg, data, {start, step})` 后每帧 `writer.setTime(t)` 拿 `{done,total}` 更新「n / 10 画」。组件强制翻转、强制实心、自动算遮罩宽度。
- **R5 · 渲染前必须过 `check_stroke_glyph.mjs`**：在笔顺写完后的稳定时刻（如 10/10 之后 0.5–2 s）检查。必须 `ok:true, errors:[]`，否则**禁止全量渲染**。它与 `check_stage_layout.mjs` 并列，顺序：`check_stage_layout` PASS → `check_stroke_glyph` PASS → 全量渲染。
- **R6 · 只看最终帧不够，要抽 3 帧**：书写中（约第 3–5 笔）、刚写完（n/n）、保持段各一帧 1:1 裁图复核方向/实心/计数。修完必须重渲染**整段笔顺卡可见帧**（不是只补一帧）→ 重编码 → 拼片头 → `qa_video.py` → 制作说明写勘误节。

## 3. 正确写法（最小示例）

```html
<svg id="stroke-svg" viewBox="0 0 1024 1024" width="420" height="420"></svg>
<script src="assets/chen_strokes.js"></script>   <!-- window.CHEN_STROKES = {strokes:[...], medians:[...]} -->
<script src="stroke-writer.js"></script>
<script>
  var writer = HanziStrokeWriter.mount(document.getElementById('stroke-svg'), window.CHEN_STROKES,
    { start: 25.35, step: 0.42 });           // 第 1 笔起点 / 每笔秒数
  // window.setTime(t) 内：
  var r = writer.setTime(t);
  document.getElementById('stroke-num').textContent = String(r.done);
</script>
```

组件内部结构（不要改坏）：`<g class="hsw-root" transform="scale(1,-1) translate(0,-900)">` → `<defs><mask id=...><path class="hsw-mask-line" stroke="#fff" stroke-width=自动 .../></mask></defs>` → `<path class="hsw-ghost" fill=10%>` → `<path class="hsw-fill" fill="#0c2725" mask=...>`。

## 4. 门禁：`scripts/check_stroke_glyph.mjs`

```powershell
node "<S>/scripts/check_stroke_glyph.mjs" --html "宸/video/stage/index.html" \
  --data "宸/video/stage/assets/chen_strokes.js" --time 30 \
  --out "宸/logs/stroke_glyph_check.json" --screenshot "宸/logs/stroke_glyph_check.png"
```

- `--time`：**笔顺全部写完后的稳定时刻**（本例 10 笔 × 0.42 s + 起点 25.35 ≈ 29.55 s，取 30 s）。不要传书写中间时刻（参考是完整字形，必然低 IoU）。
- `--selector`：笔顺 SVG 选择器，默认 `#stroke-svg`；`--data` 支持 `hanzi_strokes.py` 的 JSON 或 `window.X = {...}` JS；`--min-iou` 默认 0.80；`--baseline` 默认 900（翻转基线）。
- 它做三件事（真实 headless Chrome 渲染，不是源码正则）：
  1. **DOM**：每条 stroke 的 `d` 必须在 `--selector` 内有匹配 `<path>`，且至少一个可见匹配元素是**实心填充**（`fill` 非 `none`/透明、`fill-opacity>0.3`、可见）→ 否则 `stroke-paths-missing` / `hollow-fill-none`。
  2. **像素 IoU**：截取 SVG 区域，与「同一 strokes 正确翻转 + 实心填充」的参考掩码算 IoU；`< --min-iou` 报 `glyph-iou-low`。
  3. **诊断**：与「未翻转参考」（y-up 数字直接当 y-down 画）算 `flipped_iou`；若 `flipped_iou > iou + 0.05` 报 `glyph-flipped`（颠倒）。`coverage = 截图墨迹 / 参考墨迹 < 0.72` 报 `glyph-hollow-suspect`（空心/缺笔）。
- 输出 JSON：`ok / matched_paths / missing_strokes / hollow_strokes / solid_strokes / metrics{iou, flipped_iou, coverage} / errors`；退出码 0 PASS、1 FAIL、2 调用错误。截图存 `--screenshot`（默认与 `--out` 同名 `.png`）。

### 实测基准（2026-12-23，汉字「宸」）

| 场景 | 结果 | iou | flipped_iou | coverage | 错误码 |
|---|---|---|---|---|---|
| 修正后的 stage（t=30 s） | **PASS** | 0.9633 | 0.1420 | 1.0381 | — |
| 去掉翻转 transform（倒字） | **FAIL** (exit 1) | 0.1415 | **0.9669** | 1.0185 | `glyph-iou-low`, `glyph-flipped` |
| 恢复 `fill:none;stroke-width:54`（空心） | **FAIL** (exit 1) | 0.4155 | 0.2085 | 2.2184 | `hollow-fill-none`, `glyph-iou-low` |

（负向用例由 `宸/logs/stroke_gate_selftest/` 保存报告与截图；`宸/logs/stroke_glyph_check.json` 为正向报告。）

## 5. 其它同类隐患（本次一并修掉）

- `scripts/make_stroke_sheet.py`：**单笔放大卡片**的 SVG 漏了 y 翻转（主图有、卡片没有）→ 已补 `<g transform="translate(0,900) scale(1,-1)">`；docstring 写明坐标约定。
- `scripts/hanzi_strokes.py`：输出 JSON 增加 `coord_system` 字段（说明 y-up 与翻转 transform），docstring 加坐标警告。
- `references/07` 第 3 节「SVG 字形」、`references/08` 数据节、`references/02` 第 5 步：补充 y-up 翻转 / 实心 / 门禁提示。

## 6. 检查清单（每次做笔顺/字形 SVG 都过一遍）

- [ ] 用的是 `templates/stroke-writer/`（或至少 `scale(1,-1) translate(0,-900)` + 实心 `fill` + median 遮罩）。
- [ ] CSS 里没有 `#stroke-svg path{fill:none;stroke:...}` 这类「描轮廓」规则。
- [ ] `check_stroke_glyph.mjs` 在笔顺完成时刻 `ok:true`（iou ≥ 0.80、无 `glyph-flipped` / `hollow-fill-none`）。
- [ ] 抽 3 帧（书写中 / 刚写完 / 保持段）1:1 裁图：方向正确、实心、无缺笔、计数正确。
- [ ] 只重渲染笔顺卡可见帧段，重编码 + 重拼片头 + `qa_video.py` 通过；交付目录只留最终版（旧版删除）；制作说明写勘误节。
- [ ] `make_stroke_sheet.py` 生成的研究页主图 + 单笔卡片都正向（研究页也要看，不只是成片）。
