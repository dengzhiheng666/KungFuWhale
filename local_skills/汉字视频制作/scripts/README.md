# Scripts · 工具说明

运行环境：Python ≥3.10（`requests numpy scipy pillow`），Node.js ≥22（内置 WebSocket/fetch），Chrome/Chromium，`ffmpeg/ffprobe` 在 PATH 或通过 `FFMPEG_PATH`、`FFPROBE_PATH`、`CHROME_PATH` 指定。所有脚本可 `--help`（Node 的 `--help` 是自定义提示）。**脚本不会输出/记录 API key**；读取 `.env` 时以当前目录向上找并优先使用已有环境变量。

> **路径与并行（v1.5.0）**：脚本位于本地技能目录 `S`（生产过程中只读），**不要写到 `S`**。KFW 中 `W` 是工作目录、`P=W/<汉字>/` 是该字唯一项目目录；从 `W` 调用时所有 `--out/--out-dir/--log-dir/--json` 都显式写 `<汉字>/...`（或用 `python -B` 避免在 `S` 生成 `__pycache__`）。不同汉字可并行：`render_html_frames.mjs` 默认自动选空闲端口并使用 `--out` 上层 `.runtime/` 的 PID+随机UUID profile，`render_vfx.mjs` 同样；**不要传共享端口或共享 `--profile-dir`**。

> **v1.21.0 字形严谨性（禁借字/借形/拼合摹写）**：本字在某时期未见确证时，时间轴直接放 `.era-placeholder` 占位卡写「未见确证」（+「本片检索所及，未见确证」），**不得放任何其它字或构件的字形**；已见但本片无开放摹写时放 `.era-placeholder.seen`「已见·无开放摹写」+ 出处；拼合摹写不得进入成片时间轴/封面。`check_timeline_glyphs.mjs` 接受占位卡并对「借字」「借形」报 `borrowed-glyph-forbidden`；`make_cover.py` 遇 `borrow` 字段直接报错（封面未见确证的阶段省略节点）。详见 `references/14-timeline-glyph-visibility.md`、`references/15-cover-glyph-orbit.md`。

> **v1.20.0 严格人工听审**：`check_polyphone_audit.py`（多音字表）+ `speech_to_text`（ASR）+ `check_tone.py`（F0）都是**机器预检**，不能替代人耳。混音/渲染前必须由真人用 `make_listening_workbook.py` 生成的离线工作台逐句完整试听全部口播 cue，导出 `audio/listening-audit.csv`，并让 `check_listening_audit.py` **PASS**；AI/脚本不得代填，无真人听审条件时必须阻塞并如实告知，不得伪造或宣称通过。详见 `references/16-polyphone-pronunciation-gate.md` §6。

> **v1.18.0 渲染默认**：`render_html_frames.mjs` 每次渲染默认 4 个独立 Node+Chrome worker 进程（multiprocessing），优先 `--force_high_performance_gpu` 并校验实际 adapter 为 NVIDIA（本机 RTX 5080）；失败只补缺失帧并按 `nvidia×4→×2→×1+altflags→intel×4→×2→×1` 自愈。同一机器所有本脚本调用共享跨进程全局 16 worker 上限，超出排队。`--report` 必查；`--gpu auto|nvidia|intel`；`--port/--profile-dir` 仅 `--workers 1`。详见 `references/07` §4。

| 脚本 | 功能 | 示例 |
|---|---|---|
| `hanzi_project.py` | 单字项目初始化/恢复、阶段追踪、交接文件清单 | `python -B hanzi_project.py init --char 医 --workspace "<W>"`；`stage --char 医 --set script`；`status --char 医` |
| `check_stage_layout.mjs` | **v1.7.0 全量渲染前自动布局门禁**：computed style（`.abs`/inline 定位）、正文矩形重叠、`stage_checks.json` 的 box/align/visible、关键帧截图+JSON 报告；有错退出 1 阻断 | `node "<S>/scripts/check_stage_layout.mjs" --html "<汉字>/video/stage/index.html" --timeline "<汉字>/script/timeline.json" --spec "<汉字>/script/stage_checks.json" --shots "<汉字>/logs/stage_layout_shots" --json "<汉字>/logs/stage_layout_check.json"` |
| `env.py` | `.env` 读取、区域配置、错误脱敏 | `from env import minimax_settings` |
| `hanzi_strokes.py` | 任意汉字的 Makemeahanzi 轮廓+中线（输出含 `coord_system`：**y 向上**，SVG 必须 `scale(1,-1) translate(0,-900)` 翻转） | `python -B "<S>/scripts/hanzi_strokes.py" --char 医 --out-dir "医/research/stroke-study/cache" --print-summary`（省略目录时默认 `<cwd>/<汉字>/research/stroke-study/cache`） |
| `make_stroke_sheet.py` | 分笔上色+中线的研究 HTML/SVG（主图与**单笔放大卡片**都已做 y 翻转） | `python -B "<S>/scripts/make_stroke_sheet.py" --char 医 --out-dir "医/research/stroke-study/cache" --out "医/research/stroke-study/医_strokes.html"` |
| `check_stroke_glyph.mjs` | **v1.17.0 笔顺字形门禁（全量渲染前，强制）**：真实 headless 渲染截图 vs「正确翻转+实心」参考掩码算 IoU（另算未翻转参考 IoU 抓倒字、墨迹覆盖率抓空心），并检查 DOM 每条 stroke 的 `fill` 非 `none`；错误码 `glyph-flipped` / `hollow-fill-none` / `glyph-hollow-suspect` / `glyph-iou-low` / `stroke-paths-missing`；有错退出 1 阻断 | `node "<S>/scripts/check_stroke_glyph.mjs" --html "<汉字>/video/stage/index.html" --data "<汉字>/video/stage/assets/<x>_strokes.js" --time <笔顺写完后的秒> --out "<汉字>/logs/stroke_glyph_check.json"` |
| `minimax_tts.py` | **可选** MiniMax TTS 逐句合成+逐字时间戳+manifest（默认主旁白是 DeepSeek `text_to_speech` 的 `stella` 女声） | `--lines-json lines.json --out-dir audio/tts --region us --voice-id "Chinese (Mandarin)_Warm_Bestie"` |
| `minimax_image.py` | H3-Image 文生图/参考图编辑 | `--endpoint edits --refs ref.png --prompt-file p.txt --name pair` |
| `minimax_h3_video.py` | H3 视频 text/reference/first_frame/first_last | `--prompt-file p.txt --refs a.png,b.png --duration 9 --resolution 2K --out h3/take1.mp4` |
| `render_html_frames.mjs` + `cdp.mjs` | **v1.18.0 默认 4 个独立 Node+Chrome worker 进程**；优先 NVIDIA RTX 5080、adapter 校验、只补缺失帧的分层重试与默认 Intel 回退；全局 16 worker 自动排队；JSON report；成功帧全部校验后统一提交，失败旧帧不动 | `node "<S>/scripts/render_html_frames.mjs" --html "<汉字>/video/stage/index.html" --out "<汉字>/video/frames" --fps 30 --frames 5400 --hook setTime --report "<汉字>/logs/render_report.json"`；不要传共享 `--port/--profile-dir` |
| `build_srt.py` | SRT 位移/合并/校验 | `--from-srt body.srt --shift 15 --prepend intro.json --out final.srt` |
| `loudnorm_master.py` | 两遍 loudnorm+精确裁切+淡入淡出 | `--in raw.wav --out mix.wav --duration 15 --fade-out .53` |
| `assemble_final.py` | 流复制拼视频、拼音频、章节/metadata/faststart | `--intro-video ... --body-video ... --intro-audio ... --body-audio ... --chapters ... --out final.mp4` |
| `qa_video.py` | 容器/帧数/解码/响度/章节/SRT/faststart QA | `final.mp4 --expected-duration 195 --frames 5850 --srt final.srt --json logs/qa.json` |
| `check_polyphone_audit.py` | **v1.16.0 多音字审核门禁**：内置 189 字多音字表同时扫每个口播 cue 的 `text`+`tts_text`；每个命中都必须在 `audio/pronunciation-audit.csv` 裁决（`expected_reading_here`+依据+`ok/corrected`）；拒绝「ASR 音近→判为读对」；`--skeleton` 生成待裁决 CSV；未覆盖/坏状态退出码 1 | `python -B "<S>/scripts/check_polyphone_audit.py" --project "<汉字>"`；合成前加 `--skeleton "<汉字>/audio/polyphone-skeleton.csv"` → `logs/polyphone_audit_check.json` |
| `check_tone.py` | **v1.16.0 F0 声调对照**：自相关测基频轮廓，判 升（阳平）/降（去声）/降升（上声）/平（阴平）；`--expect` 断言、`--compare old new` 对照改写前后 | `python -B "<S>/scripts/check_tone.py" h08.wav --t0 2.0 --t1 2.2 --expect rising`；`--compare old.wav new.wav --t0 0.6 --t1 0.95 --json logs/tone.json` |
| `check_timeline_glyphs.mjs` | **v1.14.0 时间轴字形门禁（v1.21.0 起：支持占位卡、禁止借字/借形）**：每站 `.era` 必须有 `.era-glyph`/`.era-glyph-text` **或** `.era-placeholder`（二者只能居其一）；字形高度 ≥140px（双字 ≥95px、主字 ≥128.8px）；占位卡高度 ≥126px、文字含「未见确证 / 无开放摹写 / 已见」、不得含 `<img>`、不得被角标遮挡或裁切；错误码 `borrowed-glyph-forbidden`（出现「借字」/「借形」）、`placeholder-and-glyph-conflict`、`placeholder-with-image`、`placeholder-missing-text` 等；有错退出 1 阻断 | `node "<S>/scripts/check_timeline_glyphs.mjs" --html "<汉字>/video/stage/index.html" --time <时间轴中段秒> --out "<汉字>/logs/timeline_glyphs.json"` |
| `make_listening_workbook.py` | **v1.20.0 逐句人工听审工作台**：生成离线单文件 `audio/listening-workbook.html`（内嵌每句音频 data URI、连续播放、逐句勾选「已完整试听」、填 `heard_text` / `polyphone_heard` / `verdict`、勾选「本人亲耳逐句试听」、导出 CSV；localStorage 自动保存）与 `audio/listening-audit.csv` 骨架（每个口播 cue 一行、默认 `pending`；已有 CSV 默认保留已填内容、只补新 cue，`--force` 才重建；多音字/风险词从 `pronunciation-audit.csv` 带入） | `python -B "<S>/scripts/make_listening_workbook.py" --project "<汉字>"`；选项 `--script/--audio-dir/--poly-audit/--audit-out/--html-out/--force/--no-html/--no-csv` |
| `check_listening_audit.py` | **v1.20.0 严格人工听审门禁（混音/渲染前强制）**：每个口播 cue 必须有**真人**逐句完整试听留痕——`listener` 真实姓名（AI/ASR/auto/脚本/自动/模型/助手/匿名/无 → `listener-not-human`）、`listened_at` 可解析且不早于该句音频修改时间（否则 `stale-listening`）、`listened_full=yes`、`heard_text`、多音字/风险词句的 `polyphone_heard`、`verdict` 仅 `ok`/`corrected`、`human_attestation`；`corrected` 行须有 `issue/action/retake_file/re_listened_at`（复听早于重录文件 → `relisten-before-retake`）；未覆盖/坏状态退出码 1 阻断。ASR/F0 只是机器预检，不能替代人耳 | `python -B "<S>/scripts/check_listening_audit.py" --project "<汉字>"` → `logs/listening_audit_check.json`；`--allow-stale`/`--no-fail` 仅老项目体检 |
| `make_cover.py` | **v1.15.0 古字环绕版封面**（替换旧封面）：可选 MiniMax 图像 edits 生成“黑底暖光甲骨”背景 → 填 `templates/cover/glyph-orbit/cover.template.html` → 无头 Chrome 1920×1080 截图 → JPEG 到 `deliverables/汉字【X】（总结）_封面.jpg`（v1.23.0 默认名）→ 写 `logs/cover_report.json` | `python -B "<S>/scripts/make_cover.py" --project "<P>" --nodes "<P>/cover/nodes.json" --minimax-ref "<P>/assets/visual/<甲骨照片>.jpg" --region us`；无 key 用 `--bg "<P>/assets/cover/<背景>.jpg"`；节点配置示例 `templates/cover/glyph-orbit/nodes.example.json`；细则 `references/15-cover-glyph-orbit.md` |
| `deliverable_names.py` | **v1.23.0 命名单一来源**：读 `script/script.json` 的 `char`+`summary` → `汉字【X】（总结）`；`deliverable_path()` 返回 6 类最终交付物路径（main/srt/cover/dossier/factcheck/readme） | — |
| `finalize_deliverables.py` | **v1.23.0 交付定名 + 只留最终版**：按 `summary` 重命名 `deliverables/` 最终交付物、删除被替换的旧成片/旧封面/旧 SRT/旧文档、写 `logs/deliverables_sha256.txt` | `python -B "<S>/scripts/finalize_deliverables.py" --project "<P>"`（`--dry-run` 预览） |
| `synth_instruments.py` | 原创合成乐器库：新增 `guzheng()`、`xiao()`、`dizi()`（v1.6.0 默认配乐）；旧 pluck/glock/pad 等保留供特殊用途，不默认用于背景音乐 | 见 `templates/voice/music_starter.py`：15 s 古筝主奏、箫/笛少量点缀、无鼓点/钟琴/沙锤 |
| `get_fonts.py` | 可选下载 Noto Serif/Sans SC（OFL） | `python scripts/get_fonts.py --out-dir assets/fonts` |

## 常用工作流片段

### A. 汉字的笔画数据（研究 / VFX 用）
```powershell
python -B "<S>/scripts/hanzi_strokes.py" --char 信 --out-dir "信/research/stroke-study/cache" --print-summary
python -B "<S>/scripts/make_stroke_sheet.py" --char 信 --out-dir "信/research/stroke-study/cache" --out "信/research/stroke-study/信_strokes.html"
```
首次下载约 30 MB（缓存 `graphics.txt`）；没有联网可使用你自己已有的数据，但请保留来源/许可。输出 JSON 字段：`character, strokes[], medians[][], stroke_count, coord_system`。
**坐标是 y 向上**：SVG 里画轮廓必须包 `<g transform="scale(1,-1) translate(0,-900)">`（`viewBox="0 0 1024 1024"`），笔画必须实心填充；成片笔顺用 `templates/stroke-writer/` 组件，渲染前跑 `node "<S>/scripts/check_stroke_glyph.mjs" --html "<汉字>/video/stage/index.html" --data "<汉字>/video/stage/assets/<x>_strokes.js" --time <笔顺写完后的秒> --out "<汉字>/logs/stroke_glyph_check.json"`（v1.17.0 硬门禁，倒字/空心直接退出 1）。

### B. TTS 批量（可选 MiniMax 分支；单字默认不运行，主旁白用 DeepSeek `stella`）
`lines.json` 列表示例见 `templates/voice/lines.template.json`；输出路径务必写 `<汉字>/audio/tts`：
```powershell
python scripts/minimax_tts.py --lines-json lines.json --out-dir audio/tts --region us
```
输出每句 `<id>.mp3`、`<id>.subtitles.json` 与 `manifest.json`。`--text` 可单独试读；`--only s1,s3` 重录指定句；`--skip-existing` 跳过已存在（注意 manifest 只记录本次调用）。`pronounce_text`/计时打印在终端；原始响应中带签名的 subtitle URL 不落盘。生成后核对：错读、时长、词级时间。 

### C. 逐帧渲染
```powershell
node "<S>/scripts/render_html_frames.mjs" --html "信/video/stage/index.html" --out "信/video/frames" --fps 30 --frames 5400 --hook setTime --report "信/logs/render_report.json"
node "<S>/scripts/render_html_frames.mjs" --html "信/opening/vfx/vfx.html" --out "信/opening/vfx/frames" --fps 30 --frames 201 --hook renderAt --prefix v_
```
- **默认 4 worker + 5080 自动回退**：每个 worker 是独立 Node 进程+独立 headless Chrome（不是同一进程里的线程），自动空闲 CDP 端口与本次运行 `.runtime/` 随机 profile；不需要、也不要手传共享 `--port`/`--profile-dir`（手动项只允许 `--workers 1`）。`--workers N` 默认 4、不得超过全局上限 16；`--gpu auto`（默认，先 NVIDIA，最后回退本机默认适配器 Intel）、`nvidia`（不切 Intel）、`intel`（不强制 dGPU）。同一个运行的所有尝试只补未通过校验的帧；自动顺序 `nvidia×4（标准flags）→nvidia×2→nvidia×1+--use-angle=d3d11 --ignore-gpu-blocklist→intel×4→intel×2→intel×1`；NVIDIA 初始化不可用则跳过余下 NVIDIA 直接 Intel。每 worker 默认 30 分钟超时（`--worker-timeout-ms`）。全局 16 worker 是所有并发调用共享的跨进程上限：4 个任务×4 可同时，第 5 个自动排队。
- **检查报告**：`--report "<汉字>/logs/render_report.json"`（不传时默认 `--out` 上级 `.runtime/render-report-*.json`）必须 `status:"ok"`、`framesCompleted == framesRequested`；看 `finalGpuMode`、`finalAdapters`、`fallbackUsed`、`attempts[].failedWorkers`。成功帧先进 staging，全部校验后统一提交 `--out`；最终失败旧成片帧不动，报告 `framesWrittenToOutput:0` 与 `missingFrames` 便于定位。强制 5080 的帧与默认路径可能有极细微抗锯齿差异（肉眼不可见，不保证逐字节一致）；严格逐字节验收请用 `--gpu intel`，不要以 hash 不等判 5080 失败。
`--duration` 与 `--frames` 二选一；`--start` 可单段渲染；`--transparent --format png` 透明截图（大滤镜可能慢/挂起，优先黑底 JPEG）。`--ready` 默认自动尝试 `filmReady/overlayReady/vfxReady/renderReady`。见 `references/07`。

### D. 字幕/拼接/QA
```powershell
python -B "<S>/scripts/build_srt.py" --from-srt "信/script/body.srt" --out "信/deliverables/final.srt"  # 可选片头才加 --shift 15 --prepend ...
python -B "<S>/scripts/loudnorm_master.py" --in "信/audio/raw.wav" --out "信/audio/final_mix.wav" --I -14.5 --TP -1.0
python -B "<S>/scripts/assemble_final.py" --intro-video "信/build/intro_silent.mp4" --body-video "信/video/body_silent.mp4" --intro-audio "信/audio/intro_mix.wav" --body-audio "信/audio/final_mix.wav" --chapters "信/build/chapters.ffmeta" --out "信/deliverables/final.mp4"
python -B "<S>/scripts/qa_video.py" "信/deliverables/final.mp4" --expected-duration 180 --frames 5400 --srt "信/deliverables/final.srt" --expected-chapters 7 --json "信/logs/qa.json"
```
- `assemble_final.py` 假定片头/正片静音视频编码参数一致；脚本会打印检查项。若参数不一致，先统一重编码再拼接（不要直接 copy）。 
- `qa_video.py` 的 `--tp-max` 默认 −0.5 dBFS（ebur128 实测可能比 loudnorm 设定的 −1.0 高 0.2–0.3，仍可接受；绝对禁止削波）。退出码 1 表示有硬指标未过，不要忽略。 
- `loudnorm_master.py` 的 `--duration` 精确裁切/补齐；若 `--fade-out` 不给则无淡出；第一遍测量输出 `_loudnorm_stats.json`。

### E. 环境变量与默认声线
- **默认主旁白：DeepSeek TTS `stella` 女声**（KFW 内置 `text_to_speech`，`voice_id: "stella"`；独立环境 `DEEPSEEK_API_KEY` 调 `/v1/tools/tts`）。`stella` 是女声、`tide` 是男声（仅明确要求引文/男声角色时用）。DeepSeek TTS 无 speed/pitch/emotion 与逐字时间戳，按句实测时长对齐，不要传 `<#…#>`。
- **MiniMax 是默认关闭的可选分支（v1.5.0）**：单字输入不询问 key，不调用 `minimax_*.py`，直接跳过 H3 片头做 180.0 s HTML/CSS/Canvas 正片（QA：`--expected-duration 180 --frames 5400`），主旁白仍用 DeepSeek Stella 女声。仅当用户明确要求片头/额外声线且已有有效区域凭据时才由用户在本机 `.env`/环境变量配置：国际版（US）= `MINIMAX_API_KEY_US` + `https://api.minimax.io` + `--region us`；中国版（CN）= `MINIMAX_API_KEY_CN` + `https://api.minimaxi.com` + `--region cn`。二者不可混用；不把 key 发聊天/日志。
- `FFMPEG_PATH` / `FFPROBE_PATH` / `CHROME_PATH`：为 Windows 便携 FFmpeg 或非标准 Chrome 安装路径而设。 
- `scripts/env.py` 的 `.env` 查找：cwd 向上到 git 根，也可手动 `load_env('path/.env')`。 

### F. 许可
- 本包 `scripts/` 与 `templates/` 为本项目原创整理（具体以你所在组织政策为准）；`assets/sfx` 为原创合成音效；`templates/openings/guofeng-shadow/quiver_to_yi/assets/stage_closeup.jpg` 为 H3-Image 生成的 AI 空背景。 
- `hanzi_strokes.py` 下载的数据来自 Makemeahanzi（见根 THIRD_PARTY_NOTICES）；不随包分发。
