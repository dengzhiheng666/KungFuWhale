# stroke-writer · 实心笔顺书写组件（v1.17.0）

> 起因：汉字「宸」成片的笔顺卡片出现 **字形上下颠倒 + 笔画空心描边**。根因是 Makemeahanzi 数据 y 向上未翻转，且用 `fill:none; stroke-width:54` 粗描边画轮廓。本组件把正确做法封装成一个可直接复用的确定性组件，任何项目都不要手写第二套笔顺 SVG 逻辑。

## 文件

| 文件 | 说明 |
|---|---|
| `stroke-writer.js` | 组件本体（无依赖，IIFE，暴露 `window.HanziStrokeWriter`） |
| `stroke-writer.css` | 默认外观（淡实心底稿 / 实心笔画 / 白色遮罩线）；不引入也能工作（JS 已设内联 presentation attributes） |
| `demo.html` | 本地演示页（读同目录 `strokes_data.js`，`?t=3.2` 冻结时刻，否则循环播放） |

## 用法

1. 取数据（`hanzi_strokes.py` 输出的 `strokes` + `medians`）：
   ```powershell
   python -B "<S>/scripts/hanzi_strokes.py" --char 宸 --out-dir "宸/research/stroke-study/cache" --out-js "宸/video/stage/assets/chen_strokes.js" --js-var CHEN_STROKES
   ```
2. 页面：
   ```html
   <svg id="stroke-svg" viewBox="0 0 1024 1024" width="420" height="420"></svg>
   <script src="assets/chen_strokes.js"></script>
   <script src="stroke-writer.js"></script>
   ```
3. `film.js`（确定性，无 rAF / 定时器）：
   ```js
   var writer = HanziStrokeWriter.mount(document.getElementById('stroke-svg'), window.CHEN_STROKES, {
     start: cueMap['f02'].speech_start + 0.15,  // 第 1 笔起点（秒）
     step: 0.42                                 // 每笔用时（秒）
   });
   // 在 window.setTime(t) 内：
   var r = writer.setTime(t);
   strokeNum.textContent = String(r.done);      // "10 / 10 画" 计数
   ```
   也可用 `writer.setProgress(0..1)` 按整字进度驱动。`writer.strokeWidths` 是自动算出的逐笔遮罩宽度（调试用）。

## 组件替你做的 4 件事（也是硬规则）

1. **强制 y 翻转**：根节点固定 `transform="scale(1,-1) translate(0,-900)"`（Makemeahanzi y-up → SVG y-down），并把 `viewBox` 缺省设为 `0 0 1024 1024`。**不要**再在外部套第二层翻转。
2. **实心填充**：每笔是真实轮廓 `<path class="hsw-fill" fill="#0c2725" stroke="none">`；**禁止** `fill:none` + 粗 `stroke` 画轮廓（那会得到空心字）。
3. **沿中线逐笔书写**：每笔一个 `<mask>`，里面是该笔 median 折线的粗线（`stroke:#fff`，逐笔自动计算宽度 = 2×轮廓到中线最大距离 + 20），用 `stroke-dashoffset` 推进；`pr>=1` 时移除 mask，显示完整实心轮廓（避免遮罩残差缺角）。
4. **未写底稿**：`hsw-ghost` 以 10% 淡实心提示整字，写完隐藏。

## 自定义

- `opts.fill` / `opts.ghostFill`：笔画色 / 底稿色（也可用 `stroke-writer.css` 覆盖 `.hsw-fill` / `.hsw-ghost`）。
- `opts.maskPad`（默认 20）：遮罩宽度余量；笔画拐角特别大时组件会自动加宽，无需手调。
- `opts.idPrefix`：同页多个笔顺 SVG 时区分 `<mask id>`。
- 笔画很多（如 20+ 画）时把 `opts.step` 调小（如 0.28），保证总时长与旁白匹配。

## 验收（强制）

渲染前跑笔顺字形门禁（见 `references/17-stroke-glyph-gate.md`）：

```powershell
node "<S>/scripts/check_stroke_glyph.mjs" --html "宸/video/stage/index.html" --data "宸/video/stage/assets/chen_strokes.js" --time 30 --out "宸/logs/stroke_glyph_check.json"
```

它会在笔顺写完的时刻对 `#stroke-svg` 做真实渲染像素比对（与正确翻转的实心参考掩码算 IoU），并检查 DOM `fill` 不是 `none`/透明。**颠倒、空心、缺笔都会 FAIL 并退出码 1。**
