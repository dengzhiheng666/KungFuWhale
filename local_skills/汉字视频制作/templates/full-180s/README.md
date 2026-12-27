# 3 分钟汉字教育正片模板（180.0 s）

这套模板用于任何汉字的 180 秒正片。它对应 `references/01-workflow.md` 的七阶段、`03-script-and-storyboard.md` 的七场结构、`06-voice-and-audio.md` 的配音/混音与 `09-assembly-chapters-qa.md` 的交付规格。

## 文件

| 文件 | 用途 |
|---|---|
| `script.template.json` | 脚本 schema：meta / voices / cues（45 条左右）。复制后填你的汉字。 |
| `timeline.template.json` | 七场时间轴 + 片头/片名/字幕规则；所有渲染、字幕、章节都从这里出时间。 |
| `storyboard.template.md` | 每场的视觉/声音/文字/证据分镜；先写它再做动画。 |
| `intro_cues.template.json` | 如果加 15 s 片头，用这里的开场旁白字幕（5–6 条）；正片字幕整体后移。 |
| `chapters.template.ffmeta` | 正片 7 章（0–180 s）的 ffmetadata 模板；若前面加 15 s 片头，在文件开头加 0–15000 ms 的片头章，并把全部正片 START/END +15000（共 8 章）。 |
| `QA-checklist.md` | 交付前逐项验收清单。 |
| `stage/` | 最小可跑的 1080p30 HTML 起跑台（`index.html`、`style.css`、`film.js`）。用 `render_html_frames.mjs` 逐帧渲染，验证流程后再换你的视觉设计。 |

## 建议工作顺序

1. 先用 `hanzi_project.py init --char <汉字>` 建/恢复 `W/<汉字>/` 的标准目录；别在 `W` 根建项目。
2. 自动调用并执行 `考据型资料页制作`，完成 `research/evidence-page/`、单文件 `evidence-dossier.html`、`fact-ledger.json`、`claims.csv`/`sources.csv`、`character-dossier.md`、`validation.md`；Research Gate 通过后才写台词。
3. 填 `script.template.json` 的 cues：先写 7 个场景的“一句话任务”，每条 cue 只讲一个意思。用 TTS 实测每一句时长，再把 `timeline.template.json` 的时间改为最终值。
4. 配音：主旁白默认用 **DeepSeek TTS `stella` 女声**（KFW `text_to_speech`，`voice_id: "stella"`，每句单独合成并指定输出路径）。DeepSeek TTS 不支持 speed/emotion/pitch，也不返回 word timestamps；用标点和拆句控制节奏，把每句实测时长填回时间轴。**按 `templates/voice/pronunciation-audit.template.csv` 逐句审听多音字；读错立即自动改写 TTS 文本/拆句并只重录该句、再复核（最多 3 次），全部 `ok/corrected` 后才能进入混音**。关键词如要精确同帧，须用 ASR/forced alignment 实测，否则只做句级对齐。只有用户提供 MiniMax key 并启用额外声线时，才按 `templates/voice/` 的可选 MiniMax 字段处理。
5. 做分镜与关键帧；然后按 `references/07` 用 HTML/CSS/Canvas 逐帧渲染 5400 帧（或先做低分辨率/联系表）。 
6. **左上角动态品牌**：`stage/index.html` 已使用官方「字侦探事务所」logo 的分层动效：`stage/assets/brand/logo_zhizhen_base.png`（底图）+ `logo_zhizhen_lens.png`（放大镜透明层），由 `stage/logo-motion.js` 通过 `window.setTime(t)` 每 7 秒轻摆一次（1.8 秒）。复制 `stage/` 时务必连同三张 logo PNG（静态后备 `logo_zhizhen.png`）和 `logo-motion.js` 整个复制；不要加 CSS `animation`/timer，不要再加文字版 `#seal` 或让模型重画 logo。
7. 做**古筝主奏的清雅原创国风配乐**（好听的五声旋律、滚奏/刮奏/按音滑音/句尾泛音；箫/笛只少量点缀，不用鼓点/钟琴/沙锤/噪声 riser 抢戏；不刺耳、不抢旁白，详见 `references/06` §4）与低增益音效、混音、loudnorm；试听确认后封装 `180.0 s` 正片。 
8. 如做片头：按 `templates/openings/guofeng-shadow/` 产出 15 s 独立开场；把它拼到正片前，全部字幕/章节整体 +15 s。 
9. 先跑 `scripts/check_stage_layout.mjs` 自动布局门禁（`stage_checks.json`），失败阻断并返修；通过后用 `scripts/qa_video.py` 验证，写制作说明与交付文件。

## 时间要求

- 正片默认 **180.0 s = 5400 帧 @30**。本包所有示例数字（如 7 场的 0–15.6–38.5…）来自「医」案例；你可以保留比例或调整，但要把最终值同时写进 `timeline.json`、TTS 对齐表、字幕、章节和 QA。
- 如果加 15.0 s 片头：总长 195.0 s / 5850 帧；正片 SRT 整体 +15.000 s，正片章节 +15000 ms。 
- 不要做“音频比设计多 0.4 s”的成片：`-t`/`atrim` 和帧数必须精确。

## 起跑台用法

```powershell
# 可选：下载 Noto 字体到 stage/assets/fonts，并更新 style.css 的 @font-face 路径；否则用系统字体回退。
python ../../scripts/get_fonts.py --out-dir stage/assets/fonts
node ../../scripts/render_html_frames.mjs --html stage/index.html --out video/frames --fps 30 --frames 5400 --hook setTime --report logs/render_report.json
ffmpeg -y -framerate 30 -i video/frames/f_%04d.jpg -frames:v 5400 -c:v libx264 -preset medium -crf 15 -profile:v high -level 4.2 -pix_fmt yuv420p -g 60 -movflags +faststart build/body_silent.mp4
```
（命令假定你当前在 `templates/full-180s/` 下；若把模板复制到新项目，请把 `../../scripts` 改为新项目中 Skill scripts 的相对路径。首次可先 `--duration 6` 渲染 6 秒检查。）

> **KFW / v1.18.0 路径**：渲染脚本从本地技能目录 `S` 调用（生产过程中只读）（`node "<S>/scripts/render_html_frames.mjs"`），`--html/--out` 指向 `W/<汉字>/...`，不要写回模板/技能目录。每次渲染默认 **4 个独立 worker 进程**、优先 **RTX 5080**，失败自动自愈/回退到默认 Chrome（本机 Intel）；同一机器所有调用共享 **全局 16 worker 上限**，超出自动排队。成功帧全部校验后才提交到输出；每次必须传 `--report "<汉字>/logs/render_report.json"` 并检查 `status:"ok"`（见 `references/07` §4、`references/00-single-input-and-parallel.md`）。

`stage/film.js` 的最上方有 `SCENES` 数组；把七个场景的 `label`, `kicker`, `line`, `body`, `tone` 换成你的内容。HTML/CSS 的视觉只是起跑版：真正的正片应替换成你自己的版式/插画/动效；不要直接把占位文字交付。

## 验收最低标准

- 事实：脚本/字幕/画面不超出 `claims.csv`；文件里附 `claims` 与来源。 
- 时长/帧数：180.000 s / 5400 帧（加片头则 195.000 s / 5850 帧）；30 fps；yuv420p。
- 声音：旁白-字幕-画面关键词同帧；响度 −14.5 LUFS 左右；解码 0 错误。
- 交付（v1.23.0，`deliverables/` 只留最终版）：`汉字【X】（总结）.mp4` / `…_字幕.srt` / **`…_封面.jpg`（v1.15.0 古字环绕版，见 `references/15-cover-glyph-orbit.md`）** / `…_考据资料页.html` / `…_脚本与事实核查.md` / `…_制作说明.md`（有片头再加 4 件套）。
