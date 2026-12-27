# Worked example · quiver → 匚 + arrows → 矢 → 医（201 帧 VFX）

这是最终用户确认“非常好”的 V6 VFX 源码，完整跑通：201 帧、6.70 s、1920×1080@30。它**只用于「医」的“藏箭袋＋五箭”语义**；不是把任意汉字自动变成视频的通用工具。做其他汉字请按 `references/08-vfx-stroke-morph.md` 重做“物体→笔画对应表”和代码。

## 文件

- `vfx.html` + `shadow_vfx.js`：Canvas 2D VFX（核心）；逻辑包括皮壳带、箭矢、真笔画蒙版、3D 字。
- `render_vfx.mjs`：用 `scripts/cdp.mjs` 逐帧截图（输出 `frames/v_0000.jpg`…`v_0200.jpg`）。
- `assets/stage_closeup.jpg`：无人物国风戏台背景（1920×1080）。
- `preview_hero.jpg`：VFX 本地 5.97 s 的 3D 金「医」效果预览（1920×1080，供快速辨认成品）。
- **缺** `strokes_data.js`：按上游数据许可，本 Skill 不打包 Makemeahanzi 数据；请生成。

## 运行

在 skill 根目录下执行（或把相对路径换成实际路径）：

```powershell
# 1) 取 U+533B 真实笔画轮廓/中线；worked example 的 shadow_vfx.js 用 window.YI_DATA，因此 js-var 指定 YI_DATA
python scripts/hanzi_strokes.py --char 医 --out-js templates/openings/guofeng-shadow/quiver_to_yi/strokes_data.js --js-var YI_DATA

# 2) 逐帧渲染 201 帧（需 Node ≥22 + Chrome；可用 CHROME_PATH 指定）
cd templates/openings/guofeng-shadow/quiver_to_yi
node render_vfx.mjs
# -> frames/v_0000.jpg ... v_0200.jpg

# 3) 编码静音视频
ffmpeg -y -framerate 30 -start_number 0 -i frames/v_%04d.jpg -frames:v 201 `
  -an -c:v libx264 -preset medium -crf 15 -profile:v high -level 4.2 -pix_fmt yuv420p `
  -g 60 -keyint_min 60 -sc_threshold 0 -movflags +faststart quiver_to_yi_silent.mp4
```

> `vfx.html` 当前指向同目录的 `strokes_data.js`、`shadow_vfx.js` 和 `assets/stage_closeup.jpg`。`render_vfx.mjs` 用 `../../../../scripts/cdp.mjs`；若你移动了文件，请相应修正相对路径。**v1.5.0 已改为自动选空闲 CDP 端口，并在本目录 `.runtime/` 创建带 PID+随机 UUID 的 Chrome profile（结束清理）**，可并行渲染；不要指定共享端口/profile。实际项目请把示例复制到 `W/<汉字>/opening/` 后修改并输出到该字目录。
> 首次运行请确认 `document.fonts.ready` 与 stage 图片加载；VFX 不依赖外部字体，所以不需要额外字体文件。

## 时间常数（改时间轴时同时改这里与字幕/旁白）

`shadow_vfx.js` 顶部：`DUR=6.70`, `T_OPEN0=.55`, `T_OPEN1=1.55`, `T_SNAP=5.60`, `T_FADE0=6.26`, `T_FADE1=6.62`；五箭：`ARROW_FLY0=[1.25,1.62,1.99,2.36,2.73]`、`FLY=.46`、`WRITE_DUR=[.84,.82,.85,.90,.93]`。绝对时间（VFX 从成片 5.60 s 起）：展开完成 7.15；写字完成 9.72；爆点 11.20；淡出 11.86–12.22；VFX 结束 12.30 s。完整值见 `../timeline.example.json`。

## 审计/验收

- 只预览（不用改文件）：`python scripts/qa_video.py ...` 不适用静帧；用 PIL 拼联系表读出 `frames/v_*.jpg` 的 0.1/0.4/0.7/1.0/1.3/1.55/2.0/2.5/3.0/3.5/4.0/4.2/4.7/5.1/5.45/5.62/5.75/6.1/6.35 等；重点看：
  - 0.4 s：箭袋＋ 5 支清楚箭；
  - 1.0 s：旋转/摊平过程，不穿帮；
  - 1.55 s：完整「匚」出现（真实笔画）；
  - 2.0–4.1 s：每支箭从袋口→目标笔画起点→沿中线写字， feather褪成金粉；无缺笔/重笔；
  - 4.2–5.55 s：完整平面「医」蓄势；5.62 s 爆点闪；6.1–6.35 s 3D 金「医」。
- 用 `make_stroke_sheet.py --char 医` 对照笔画编号/形状；检查 `strokes[1..5]` 确实对应「矢」五笔（不是任意顺序）。 
- 若换另一个字、同样用“物→笔画”思路：保留本文件的结构思想（真实轮廓/中线、折叠、沿中线书写、同 masks 做 3D），但 **重新设计物体和对应表** 并全面重调坐标。不要在未改代码的情况下只改字/只改旁白。

## 已知限制

- 需要 `window.YI_DATA`（由 `hanzi_strokes.py --char 医 --out-js ... --js-var YI_DATA` 生成）；原项目里它来自 `v6/vfx/strokes_data.js`。
- 代码写死了 `医` 的 7 笔、5 箭数量、坐标与时间；不支持任意汉字自动迁移。
- Canvas 使用了 `ctx.filter`/复杂阴影等少量效果；在我们的 Windows Chrome 中 201 帧约 23 s。若你的环境慢，可减少粒子/阴影或分段渲染。 
- `shadow_vfx.js` 里的 console 日志 `glyph bbox`/`mouth`/`arrowsHero` 是调试输出，不影响渲染。 
- 许可：脚本为本项目原创；Makemeahanzi 数据不随包分发，请遵守其仓库许可；背景 `stage_closeup.jpg` 为本项目 H3-Image 生成的空舞台，AI 生成，不含人物。
