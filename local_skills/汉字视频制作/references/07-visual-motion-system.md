# 07 · 画面系统：HTML / CSS / Canvas 逐帧动效

> 为什么不用“录屏/实时动画”：逐帧截图完全确定、可重跑、可单帧修复、可拼 30fps；每一帧都是 `t` 的函数。本 Skill 的 180 s 正片、15 s 国风皮影 VFX、标题叠层都由这套方法渲染。

> **目录与并行（v1.5.0）**：下列相对路径都在本字项目 `P = W/<汉字>/` 内。脚本位于本地技能目录 `S`（生产过程中只读），从 `W` 调用并显式把 `--html/--out` 写到本字目录，例如 `node "<S>/scripts/render_html_frames.mjs" --html "信/video/stage/index.html" --out "信/video/frames" ...`。不同汉字可同时渲染；渲染器自动申请空闲端口并在本字 `video/.runtime/` 创建唯一 Chrome profile，勿指定共享端口/共享 profile。

> **v1.18.0 默认渲染（优先）**：`render_html_frames.mjs` 每次默认 4 个独立 Node+Chrome worker 进程（multiprocessing，不是线程），优先 RTX 5080（NVIDIA 强制 + adapter 校验）；失败只补缺失帧、自动降并发/换 flags，最后回退 Chrome 默认适配器（本机 Intel）。所有调用跨进程共享全局 16 worker 上限，超出自动排队。默认强制 5080 产生的极小抗锯齿差异可接受，不保证逐字节一致；严格一致用 `--gpu intel`。详见 §4。

## 1. 总体架构

```
stage.html (1920×1080 固定) + stage.css + stage.js
    window.filmReady = document.fonts.ready.then(loadAssets→setTime(0))
    window.setTime(t) / window.renderAt(t)
frames/  ← render_html_frames.mjs（headless Chrome 截图，JPEG 96 或 PNG）
↓ ffmpeg -framerate 30 -i frames/f_%04d.jpg ... → 无声 H.264
```

- 画布固定 1920×1080；不要依赖 viewport 缩放/系统 DPI。CDP 设 `width=1920,height=1080`（设备缩放 1）。
- 资源：字体 @font-face（Noto Serif/Sans SC、标题字体）、SVG 字/笔画（Makemeahanzi）、图片/纹理、音效不入 HTML（后期混音）。
- Ready promise 必须等字体、图片加载完毕；截图前两次 `requestAnimationFrame`。 
- 逐帧确定性：无 `Date.now()`、无 CSS `animation`/`transition`（除非你禁用并手动算）、无随机（使用固定 seed PRNG）；每次 `setTime(t)` 必须完整设置所有 opacity/transform/text，不留上一帧状态。
- 时间轴是唯一真相：`timeline.json` 定义场景和 cues；`stage.js` 最好直接读取/内嵌同一份数据，避免手改两套。

## 2. 视觉语言模板（实战验证）

**默认整体气质：神秘、有趣、严谨。** 未指定新风格时，以“字侦探事务所 / 午夜档案”为视觉母题：深青墨黑暗场、纸白档案卡、琥珀金强调、朱砂印章，低照度聚光＋轻微纸纹/暗角/金尘；用线索编号、放大镜、红章、档案袋、虚线连线和分步揭示制造悬疑与趣味。神秘但不恐怖（不要鬼脸、血污、惊吓闪帧）；暗场也要保证文字对比与阅读舒适。趣味来自有意义的动效与可视化谜题（例如部件像证物一样被归档/盖章/连线），不是无关贴纸或过度炫技。严谨体现在每屏证据脚注（作者/书名/版本/篇名/年代）、清楚的“古文字形/本义/简化字/现代字形拆解”标签、不确定处用“一种解释/传统说法”，绝不把推测画面伪装成定论。

### A）档案/侦探（正片 180 s）
- 品牌位（v1.10.0）：左上角用官方透明 logo 的分层动效版（1200×261，来自附件「字侦探事务所」去背/去水印）：`#brand-logo-base`（`assets/brand/logo_zhizhen_base.png`，底图，原放大镜手柄已从红章/笔画背景修补移除）＋`#brand-lens`（`assets/brand/logo_zhizhen_lens.png`，透明放大镜层，以镜片中心 `transform-origin:10.4167% 28.227%` 旋转）。模板 `#brand-lockup` 置于 `#brand` 胶囊内：高约 76px、宽 350px，左上 `left:58px;top:12px`，后接细分隔线与栏目副题；亮场保留深色半透明胶囊。`logo-motion.js` 的 `window.setTime(t)` 驱动：**每 7.0 秒一次、每次 1.8 秒**，从 2.0 秒首次开始；角度 0→+8°→−6°→+2.5°→0（平滑 ease），同时镜片 brightness 1→1.18→1 与 3px 微金光；其余时间完全静止。**禁止 rAF/setInterval/CSS animation**（会破坏逐帧确定性）；用 `node --check logo-motion.js` 或 `window.logoBrandPose(t)` 回归，在 t=2.432/2.954 应得到约 +8°/−6°，t=3.8 回到 0。静态后备 `assets/brand/logo_zhizhen.png` 保留；不得用 CSS 红章+文字冒充或让 H3/H3-Image 重画品牌字样。
- 色板：深青 `#0C2225/#071B1D`、纸白 `#F4EAD6`、琥珀金 `#F2BD5C`、朱砂 `#C84532`、墨绿黑 `#051517`；纸感底用浅米/淡青，暗场用深青。 
- 字体：标题思源宋体 900（或 Noto Serif SC heavy）、正文思源黑体、数字 Bahnschrift/窄体。 
- 母题：档案卡、卷宗夹、红章、放大镜、线索编号（案卷 001 / 线索一）、虚线、金色分隔线、行号、手写圈注。 
- 网格：左 96–128 px 留白；顶部品牌栏（左上印章+事务所、右上栏目/集数）；底部字幕区固定 Y≈960–1024；主体内容 y≈160–860。 
- 动效：0.3–0.6 s 淡入/上移 10–30px、clip 揭示（stroke 按笔顺/横线扩展）、push-in 1.0→1.06、少量粒子（每场景≤40）。场景切换用 0.3–0.5 s 遮罩/墨迹/切；避免每句都换转场。 
- 字幕层：底部字幕放在 overscan 之上（底部 74 px 是底线）；与主体保持≥40 px 间距；字幕底色/阴影要保证对比。 
- 章节卡片：每场进入时左上角编号/标题/小标，0.8 s 内完成；不要挡住字幕或大标题。

### B）3D 软萌卡通 + 国风皮影（v5/v6 开场）
- 色板：深青 `#071B1D/#154A4A`、朱红 `#B63427/#8B2A1F`、金 `#F2BD5C/#F6CE84`、象牙 `#F7E8C7`；高光暖白。
- 角色与场景由 H3/H3-Image 渲染；UI/字幕/片名用 HTML/CSS 叠层；舞台背景 H3-Image 做空景，前景由 Canvas 自绘 VFX。
- 字体叠层：米白宋体大标题、金小标（点横线菱形）；所有文字后期叠，视频模型画面保持无字。
- 画中画/舞台内 VFX 的色彩要与 H3 画面统一（深青＋暖金）；转场用金色 flash/叠化，而不是硬切到亮色。

### C）儿童 Storybook
- 色板更亮：奶油黄、水蓝、珊瑚粉、草绿；圆角 24px；手绘纸纹/贴纸质感；标题圆体（需有版权字体）。3D/2.5D 角色 + 纸片拼贴 UI。
- 音色用故事姐姐；每 20–30 s 一个小互动（问题、拟声词、数数）；不要出现恐怖/暴力/危险动作。

## 3. 逐帧渲染技巧

- **透明叠层（标题/字幕）**：用黑色背景的 HTML 输出 JPEG（比透明 PNG 快且稳），再用 Pillow `ImageChops.screen(base, overlay)` 合成；**不要用 FFmpeg `blend=all_mode=screen`**（我们实测出现偏紫/色彩矩阵问题）。 
- **遮幅/安全区**：在叠层/Scrim 中画上/下 30 px 黑条、上下渐变（上 290 px、下 310 px）、径向暗角；确保字幕与片名不撞边。 
- **SVG 字形**：用 `Path2D(d)` + `ctx.setTransform(s,0,0,-s,ox,oy)`（Makemeahanzi 坐标 y 向上）；不同字形的 bbox 需先测量再居中。**在 SVG 里画 Makemeahanzi 轮廓必须包 `<g transform="scale(1,-1) translate(0,-900)">`（y 向上 → y 向下），否则整字上下颠倒；笔顺笔画必须是实心轮廓 `fill:#0c2725; stroke:none`，禁止 `fill:none` + 粗 `stroke` 描轮廓（空心字）。逐笔书写用 `templates/stroke-writer/` 组件（实心轮廓 + median 粗线遮罩 + `stroke-dashoffset`，写完移除 mask），全量渲染前跑 `scripts/check_stroke_glyph.mjs`（v1.17.0，见 `references/17-stroke-glyph-gate.md`）。** 
- **逐帧性能**：全屏 `ctx.filter='blur'`、`drop-shadow` 大字在 Chrome 截图中可能很慢或卡住（透明 PNG 更严重）；避免在干净输出里加大量实时滤镜；优先离屏预渲染→drawImage。 
- **大文件**：每帧 JPEG q96 约 0.1–0.6 MB；5400 帧需 ~1.5–3 GB 临时空间；可分场景渲染再拼接或及时清理；用足够磁盘。 
- **联系表**：在每 0.5 s 或所有关键时间点抽 16–40 帧，拼 3 列联系表并标注时间，用 `read_image` 观看；重点检查文字、转场、人物脸部。不要把全片都逐帧目检（时间不允许）。 
- **字幕/叠层用两套语言**：底部 SRT 是纯文本；画面内 burn-in 字幕可有金色 `<em>` 高亮；SRT 不做 HTML 标签。 
- **字体加载**：`document.fonts.load('900 820px FilmSerif','医')`、`await document.fonts.ready`；字体文件路径相对 HTML；缺失时 fallback（需目视确认没有回退成丑字）。

## 4. 通用逐帧渲染器（`scripts/render_html_frames.mjs`）

```powershell
node "<S>/scripts/render_html_frames.mjs" --html "<汉字>/video/stage/index.html" --out "<汉字>/video/frames" --fps 30 --frames 5400 --hook setTime --report "<汉字>/logs/render_report.json"
```

### 4.1 v1.18.0 默认：4 worker + RTX 5080 + 自愈回退
- **进程模型**：每个视频默认 4 个独立 worker（Node 进程 + 自己启动的 headless Chrome，独立自动空闲端口/随机 `.runtime` profile），按帧号均衡分段；worker 之间不共享内存、无锁。每次调用使用自己的 `--out`；同一字不要两个会话同时写同一字目录。
- **默认自适应 GPU**：`--gpu auto`（默认）先用 `--force_high_performance_gpu` 启动 Chrome，并通过页面 WebGL `WEBGL_debug_renderer_info` 校验实际 adapter 包含 `NVIDIA`。本机实测：默认 Chrome 是 Intel iGPU，加该 flag 后是 `ANGLE (NVIDIA, NVIDIA GeForce RTX 5080 ... D3D11)`。`--gpu nvidia` 只走 NVIDIA（失败不切回），`--gpu intel` 直接使用默认 Chrome 适配器（本机 Intel），不强制 dGPU。
- **只补缺失帧的分层重试**：`nvidia×4（标准flags）→ nvidia×2 → nvidia×1 + --use-angle=d3d11 --ignore-gpu-blocklist → intel×4 → intel×2 → intel×1`（`intel`=Chrome 默认适配器）。每次失败后仅保留已通过文件签名/大小校验的帧进入下一次；若 NVIDIA 初始化阶段确认不可用（adapter 不是 NVIDIA/启动失败），跳过剩余 NVIDIA 策略直接尝试 Intel。每个 worker 默认 30 分钟超时（`--worker-timeout-ms`），超时杀进程树。
- **全局并发上限（跨调用）**：所有 `render_html_frames.mjs` 调用共享 `%TEMP%/hanzi-render-slots-v1/`（或系统临时目录）里的跨进程 slot；硬上限 **16 个活跃 worker**。`--workers` 默认 4、不允许 >16；4 个视频各 4 worker 可同时，第 5 个自动排队并在有额度时启动。死掉的 PID 自动清理 slot。`HANZI_RENDER_GLOBAL_MAX` / `HANZI_RENDER_SLOT_DIR` 只建议测试隔离使用。
- **输出原子性与报告**：所有请求帧先写入本次 `--out` 上级 `.runtime/render-*/committed/` 的 staging，全部请求帧校验通过后才一起提交到 `--out`（覆盖同名帧）；最终失败时旧成片帧保持原样。`--report "<汉字>/logs/render_report.json"` 必查：`status:"ok"`、`framesCompleted=frames`、`framesWrittenToOutput=frames`；失败看 `missingFrames`、`attempts[].failedWorkers`；留意 `finalGpuMode`（nvidia/intel）、`finalAdapters`、`fallbackUsed`、`queueWaitMs`。不传 `--report` 默认写 `<out>/../.runtime/render-report-*.json`。
- **质量注意**：默认强制 5080 的 Canvas 栅格化与默认 Intel 路径、以及同一块 5080 不同 worker 间可能出现极小抗锯齿差异（实测最大 6/255，每帧约几十至 248 个像素；整帧与 1:1 裁图肉眼无差别）。不要把逐字节 hash 相等当作默认 5080 模式的验收条件；如果项目要求严格逐字节一致，显式加 `--gpu intel`，并单独验证目标机器默认适配器。**这不改变脚本级确定性要求**：仍必须所有状态由 `setTime(t)` 决定、无实时时钟/随机；GPU 路径差异本身不算内容错误。
- **并发/手动项**：`--port` 不传自动选空闲端口；带 PID+随机 UUID profile 自动清理。`--port` / `--profile-dir` 仅允许 `--workers 1`（手动单实例调试）；不要给多 worker 传共享值。
- `--ready` 是页面上的 promise 变量名（默认依次尝试 `filmReady`/`overlayReady`/`vfxReady`/`renderReady`）；`--hook` 是每帧要调用的函数名（`setTime` 或 `renderAt`）。
- `--frames` 与 `--duration` 二选一；`--start` 可跳段（如只渲染某场景做测试）。文件名 `f_0000.jpg`…。 
- 透明背景：`--transparent`（设置 `Emulation.setDefaultBackgroundColorOverride` 透明；PNG）。**大滤镜/阴影在透明 PNG 截图可能卡死；优先黑底 JPEG + screen 合成**（我们踩过坑）。 
- CHROME_PATH：脚本会找环境变量、Windows 常见 Chrome 路径、macOS/Linux 常见路径；也可 `node ... --chrome "C:\...\chrome.exe"`。若使用 Playwright 已有浏览器，可改传到其可执行文件。 
- 只修少数坏帧：优先让脚本自动补帧并看 report；未成功的个别帧也可用同一脚本 `--workers 1 --gpu intel --start N --frames 1 --out <临时目录>` 单帧复查，再进 QA/重封装；不要默认重渲全部 5400 帧。
- Node ESM 依赖：`scripts/cdp.mjs` 仅用 Node 内置模块+原生 WebSocket？如你的 Node 无原生 WebSocket，`cdp.mjs` 会尝试内置/回退；请先运行 `--help`/小测试。若失败，可改用 Playwright/Puppeteer 截图（但保持 `setTime` 协议）。

## 5. 起跑模板与文件

- `templates/full-180s/stage/`：一个最小可跑的 180 s HTML 舞台（含 `filmReady`、`setTime`、7 场占位时间轴），用它可以先验证渲染/编码，再替换成你的美术。 
- `templates/openings/guofeng-shadow/quiver_to_yi/`：完整 201 帧 VFX 的 HTML/JS（Canvas）与 renderer；也是大动画的实例。 
- `scripts/render_html_frames.mjs` 与 `scripts/cdp.mjs` 通用；不包含任何个人图片/字体大文件。

## 6. 视觉 QA 清单

- [ ] 1920×1080、30 fps、画面无黑边/裁切/拉伸；每帧尺寸/数量正确（`ffprobe -count_frames`）。 
- [ ] 所有文字是正确字形/内容，无错别字，无遮挡、无过小（正文≥26 px 时在 1080p 手机可读；字幕≥38 px）。 
- [ ] 所有中文出现在正确位置（CJK 字体），无“豆腐块”；标点不溢出。 
- [ ] 颜色统一、对比度足够；字幕在任何背景上可读（暗底/描边/渐变）。 
- [ ] 镜头/转场无跳色、闪黑、穿帮；片名在 2 s 内能读完；片名出现在安全区。 
- [ ] H3/生成画面：角色一致、无畸形手/多余人物、无可读乱码、无明显水印；不能出现用户禁止的元素（例如鹿角）。 
- [ ] 所有随机元素（金尘/粒子）确定性；无实时时钟依赖。默认 5080 渲染允许极小 GPU 抗锯齿差异（不要求逐字节一致）；单/多 worker 不产生可见接缝。若要求逐字节一致，使用 `--gpu intel` 并验证。 
- [ ] 关键帧与事实表述一致；不把“示意/道具”误述为真实文物。
- [ ] **整体风格验收（神秘、有趣、严谨）**：有统一悬疑档案气质与色调，暗场仍清晰不恐怖；至少 2 处有意义的趣味可视化/小反转，不喧宾夺主；证据出处与不确定性标注随画面清楚呈现；未用误导性字形/VFX 暗示无证据的结论。

## 7. 自动布局门禁 `check_stage_layout.mjs`（v1.7.0 强制，先于全量渲染）

**为什么必须有**：逐帧截图看缩略图很容易漏掉两个高发问题——① CSS 后写规则覆盖了 `.abs{position:absolute}`（例如 `.quote{position:relative}` 把 `class="abs quote"` 变回普通文档流，引文卡被推下，与下方拼音/释义叠进同一张卡）；② 高亮框/描边只写了 inline `left/top` 却忘记 `position:absolute`，computed `position:static` 时 left/top 被忽略，金框要么留在左侧要么向下堆叠，不套住激活卡片。这类问题**不能靠人眼逐帧看**，必须作为渲染前的硬门禁自动发现并阻断。

### 7.1 运行

```powershell
node "<S>/scripts/check_stage_layout.mjs" `
  --html "<汉字>/video/stage/index.html" `
  --timeline "<汉字>/script/timeline.json" `
  --spec "<汉字>/script/stage_checks.json" `
  --shots "<汉字>/logs/stage_layout_shots" `
  --json "<汉字>/logs/stage_layout_check.json"
```

- 成功：退出码 0，报告 `ok:true, errors:[]`；失败：退出码 1，按错误码列出时间点/元素/矩形/提示，**禁止进入全量渲染**。先修 CSS/DOM，再重跑本命令直到绿；全量渲染/编码/QA 必须重跑。
- 自动检查真实 computed style 和 headless Chrome 中文字节点的 `Range.getClientRects()`，比源码搜索可靠：
  - `abs-position-overridden`：class 含 `abs` 但 computed `position` 不是 absolute/fixed。
  - `inline-offset-ignored`：有 inline left/top/right/bottom 但 computed `position:static`。
  - `text-overlap`：两个不同正文块（字号<180px）的可见文字矩形相交，排除同段 inline 文本，并对行高留白留有余量；大号装饰字重叠记 warning。
  - `rule-box-mismatch` / `rule-box-missing`：声明式位置/尺寸不符合/不可见。
  - `rule-align-mismatch` / `rule-align-missing`：高亮框与当前激活卡片中心/大小偏离超过 tolerance 或不可见。
  - `rule-required-element-hidden`：该状态必须可见的元素缺失。
  - `text-outside-stage`：文字越出 1920×1080 舞台（warning；如需阻断用 box 规则）。
  - `screenshot-looks-blank`：关键帧截图异常小；截图同时存 `logs/stage_layout_shots/t_XXXX.XX.jpg` 作为证据。
- 默认采样：`--timeline` 为每条 cue 的中位稳定时间（不是过渡帧）；`--spec.times` 补充每个关键状态/高亮稳定帧。`--times` 可手动补充。过渡交叉淡入的临时叠化不属于错误。

### 7.2 `stage_checks.json` 声明式规格

```json
{
  "times": [112.5, 162.0, 163.6, 165.3],
  "box": [
    {"name": "c35 引文卡回到绝对坐标", "time": 112.5, "selector": "[data-role=c35-quote]", "x": 120, "y": 230, "w": 1680, "tolerance": 2},
    {"name": "c35 读音提问独立在卡下方", "time": 112.5, "selector": "[data-role=c35-reading-question]", "x": 120, "y": 540, "w": 1680, "tolerance": 2}
  ],
  "align": [
    {"name": "v3 金框套住激活卡①", "time": 162.0, "a": "[data-card-index=\"0\"]", "b": "[data-glow-index=\"0\"]", "tolerance": 10}
  ],
  "visible": [
    {"name": "v3 金框可见", "time": 162.0, "selector": "[data-glow-index=\"0\"]"}
  ]
}
```

- 给每张卡的可见高亮框加不同 `data-*`（例如卡 `data-card-index="0"`、框 `data-glow-index="0"`），并用**同一个绝对定位父级 + 同 left/top/width/height**，不要用 static 占位或写死屏幕坐标。
- 每个高亮切换状态都要一条 `align`；每个引文/提示卡写 `box`（位置由 inline 定位意图确定）；`visible` 保证当前卡、金框、提示文字真的可见。
- 检查规格模板：`templates/full-180s/stage_checks.template.json`。正确与错误样例见 `templates/full-180s/stage/` 与本条 bug 家族回归测试。**不要求人工看截图才能放行**：门禁失败自动回到改 CSS/布局→复测循环，不能用“大概对齐了”交付。

### 7.3 通用防复发规则

1. `.abs{position:absolute}` 不要被后定义的 `.quote{position:relative}` 等组件规则覆盖；共享组件带定位类时用 `.quote:not(.abs){position:relative}` 或更高特异性，不要靠 inline `!important` 打补丁。任何 `.abs` computed 不是 absolute/fixed 都是阻塞错误。
2. 高亮/描边/指示框必须自身绝对定位，并与目标卡共享父坐标系、位置和尺寸；不要省略 `abs`，不要用隐藏的 static div 当框。卡片缩放/平移时框用同一缓动公式或同一 CSS 变量，避免框和卡分叉。
3. 引文卡下的提问/拼音不塞进卡片 absolute 坐标重叠区；用正常流（卡片 margin-bottom）或明确分区的绝对定位。任何两段正文矩形重叠都先当 Bug，除非能通过语义分段/调整坐标消除。
4. **修复后必须重渲染全片**：只改 CSS 也可能改变几百帧；不能复用旧成片。重编静音视频→封装→重跑 `qa_video.py`；交付说明记新门禁报告、修复前后截图与视频流哈希；交付目录只留最终版（v1.23.0）。
