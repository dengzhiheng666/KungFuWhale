# Scripts · 工具说明

运行环境：Python ≥3.10（`requests numpy scipy pillow`），Node.js ≥22（内置 WebSocket/fetch），Chrome/Chromium，`ffmpeg/ffprobe` 在 PATH 或通过 `FFMPEG_PATH`、`FFPROBE_PATH`、`CHROME_PATH` 指定。所有脚本可 `--help`（Node 的 `--help` 是自定义提示）。**脚本不会输出/记录 API key**；读取 `.env` 时以当前目录向上找并优先使用已有环境变量。

> **路径与并行（v1.5.0）**：脚本位于技能只读目录 `S`，**不要写到 `S`**。KFW 中 `W` 是工作目录、`P=W/<汉字>/` 是该字唯一项目目录；从 `W` 调用时所有 `--out/--out-dir/--log-dir/--json` 都显式写 `<汉字>/...`（或用 `python -B` 避免在 `S` 生成 `__pycache__`）。不同汉字可并行：`render_html_frames.mjs` 默认自动选空闲端口并使用 `--out` 上层 `.runtime/` 的 PID+随机UUID profile，`render_vfx.mjs` 同样；**不要传共享端口或共享 `--profile-dir`**。

| 脚本 | 功能 | 示例 |
|---|---|---|
| `hanzi_project.py` | 单字项目初始化/恢复、阶段追踪、交接文件清单 | `python -B hanzi_project.py init --char 医 --workspace "<W>"`；`stage --char 医 --set script`；`status --char 医` |
| `check_stage_layout.mjs` | **v1.7.0 全量渲染前自动布局门禁**：computed style（`.abs`/inline 定位）、正文矩形重叠、`stage_checks.json` 的 box/align/visible、关键帧截图+JSON 报告；有错退出 1 阻断 | `node "<S>/scripts/check_stage_layout.mjs" --html "<汉字>/video/stage/index.html" --timeline "<汉字>/script/timeline.json" --spec "<汉字>/script/stage_checks.json" --shots "<汉字>/logs/stage_layout_shots" --json "<汉字>/logs/stage_layout_check.json"` |
| `env.py` | `.env` 读取、区域配置、错误脱敏 | `from env import minimax_settings` |
| `hanzi_strokes.py` | 任意汉字的 Makemeahanzi 轮廓+中线 | `python -B "<S>/scripts/hanzi_strokes.py" --char 医 --out-dir "医/research/stroke-study/cache" --print-summary`（省略目录时默认 `<cwd>/<汉字>/research/stroke-study/cache`） |
| `make_stroke_sheet.py` | 分笔上色+中线的研究 HTML/SVG | `python -B "<S>/scripts/make_stroke_sheet.py" --char 医 --out-dir "医/research/stroke-study/cache" --out "医/research/stroke-study/医_strokes.html"` |
| `minimax_tts.py` | **可选** MiniMax TTS 逐句合成+逐字时间戳+manifest（默认主旁白是 DeepSeek `text_to_speech` 的 `stella` 女声） | `--lines-json lines.json --out-dir audio/tts --region us --voice-id "Chinese (Mandarin)_Warm_Bestie"` |
| `minimax_image.py` | H3-Image 文生图/参考图编辑 | `--endpoint edits --refs ref.png --prompt-file p.txt --name pair` |
| `minimax_h3_video.py` | H3 视频 text/reference/first_frame/first_last | `--prompt-file p.txt --refs a.png,b.png --duration 9 --resolution 2K --out h3/take1.mp4` |
| `render_html_frames.mjs` + `cdp.mjs` | headless Chrome 逐帧渲染；自动空闲端口、唯一 profile、清理 | `node "<S>/scripts/render_html_frames.mjs" --html "<汉字>/video/stage/index.html" --out "<汉字>/video/frames" --fps 30 --frames 5400 --hook setTime`；可并行 |
| `build_srt.py` | SRT 位移/合并/校验 | `--from-srt body.srt --shift 15 --prepend intro.json --out final.srt` |
| `loudnorm_master.py` | 两遍 loudnorm+精确裁切+淡入淡出 | `--in raw.wav --out mix.wav --duration 15 --fade-out .53` |
| `assemble_final.py` | 流复制拼视频、拼音频、章节/metadata/faststart | `--intro-video ... --body-video ... --intro-audio ... --body-audio ... --chapters ... --out final.mp4` |
| `qa_video.py` | 容器/帧数/解码/响度/章节/SRT/faststart QA | `final.mp4 --expected-duration 195 --frames 5850 --srt final.srt --json logs/qa.json` |
| `synth_instruments.py` | 原创合成乐器库：新增 `guzheng()`、`xiao()`、`dizi()`（v1.6.0 默认配乐）；旧 pluck/glock/pad 等保留供特殊用途，不默认用于背景音乐 | 见 `templates/voice/music_starter.py`：15 s 古筝主奏、箫/笛少量点缀、无鼓点/钟琴/沙锤 |
| `get_fonts.py` | 可选下载 Noto Serif/Sans SC（OFL） | `python scripts/get_fonts.py --out-dir assets/fonts` |

## 常用工作流片段

### A. 汉字的笔画数据（研究 / VFX 用）
```powershell
python -B "<S>/scripts/hanzi_strokes.py" --char 信 --out-dir "信/research/stroke-study/cache" --print-summary
python -B "<S>/scripts/make_stroke_sheet.py" --char 信 --out-dir "信/research/stroke-study/cache" --out "信/research/stroke-study/信_strokes.html"
```
首次下载约 30 MB（缓存 `graphics.txt`）；没有联网可使用你自己已有的数据，但请保留来源/许可。输出 JSON 字段：`character, strokes[], medians[][], stroke_count`。

### B. TTS 批量（可选 MiniMax 分支；单字默认不运行，主旁白用 DeepSeek `stella`）
`lines.json` 列表示例见 `templates/voice/lines.template.json`；输出路径务必写 `<汉字>/audio/tts`：
```powershell
python scripts/minimax_tts.py --lines-json lines.json --out-dir audio/tts --region us
```
输出每句 `<id>.mp3`、`<id>.subtitles.json` 与 `manifest.json`。`--text` 可单独试读；`--only s1,s3` 重录指定句；`--skip-existing` 跳过已存在（注意 manifest 只记录本次调用）。`pronounce_text`/计时打印在终端；原始响应中带签名的 subtitle URL 不落盘。生成后核对：错读、时长、词级时间。 

### C. 逐帧渲染
```powershell
node "<S>/scripts/render_html_frames.mjs" --html "信/video/stage/index.html" --out "信/video/frames" --fps 30 --frames 5400 --hook setTime
node "<S>/scripts/render_html_frames.mjs" --html "信/opening/vfx/vfx.html" --out "信/opening/vfx/frames" --fps 30 --frames 201 --hook renderAt --prefix v_
```
`--duration` 与 `--frames` 二选一；`--start` 可单段渲染；`--transparent --format png` 透明截图（大滤镜可能慢/挂起，优先黑底 JPEG）。**默认不传 `--port` 即自动选空闲端口**；Chrome profile 自动创建在 `--out` 上级 `.runtime/` 的随机目录，结束自动清理；`--profile-dir` 只用于自行保证唯一的高级场景。见 `references/07`。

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
