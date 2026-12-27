# 配音 / 配乐 / 混音模板

本目录是「声音先定、画面后跟」的落地工具：角色试音表、逐句台词 JSON、混音示例、原创配乐起手式。完整原理与声线表见 `references/06-voice-and-audio.md`、API 细节见 `references/05-minimax-api-cookbook.md`。

## 文件

| 文件 | 说明 |
|---|---|
| `voice-casting.template.json` | 主旁白固定 DeepSeek `stella` 女声（无 speed/pitch/emotion）；可选 MiniMax 角色才填写额外参数。 |
| `lines.template.json` | 逐句配音字段（provider、文本、TTS 文本、voice_id、起点、字幕、关键词）；主旁白默认 `provider: deepseek`, `voice_id: stella`，复制后填 ~45 条。 |
| `pronunciation-audit.template.csv` | **多音字审核与自动纠错表**：逐句记录风险字/词、预期与实际读音、审听方式、状态、重录次数、最终音频；进入混音前必须无 `pending/wrong/failed`。 |
| `listening-audit.template.csv` | **逐句人工听审表（v1.20.0）**：18 列（cue_id / text / tts_text / polyphone_terms / audio_file / listener / listened_at / listened_full / heard_text / polyphone_heard / verdict / issue / action / retake_file / re_listened_at / human_attestation / notes），含 ok 与 corrected 两行示例；由**真人**用 `scripts/make_listening_workbook.py` 生成的离线工作台逐句完整试听后导出，`scripts/check_listening_audit.py` 不 PASS 不得混音/渲染。 |
| `mix_template.py` | 可运行的混音起手式：把 `mix_config.template.json` 复制为 `mix_config.json` 并填好路径，把 VO clips/音乐/SFX 排到时间轴、旁白 ducking、响度报告输出。 |
| `music_starter.py` | **15 s 原创古筝主奏起手式**（v1.6.0）：F 宫五声，古筝负责旋律/滚奏/滑音/泛音，箫、笛只稀疏点缀，无鼓点/钟琴/沙锤/噪声 riser；使用 `scripts/synth_instruments.py` 的 `guzheng/xiao/dizi`，`--out` 输出到本字 `audio/music/`；可扩写旋律。 |
| `mix_config.template.json` | `mix_template.py` 的配置模板。 |

## 推荐流程（声音）

> **默认主旁白：DeepSeek TTS `stella` 女声（不是 MiniMax 男声）。** KFW 用 `text_to_speech`（`voice_id: "stella"`）；独立环境走 DeepSeek `/v1/tools/tts` + `DEEPSEEK_API_KEY`。`tide` 是男声，只在用户明确需要引文/男声角色时用。DeepSeek TTS 无 speed/pitch/emotion 参数，也不返回逐字时间戳；用普通中文标点/短句控节奏，并按实测音频时长排时间轴。
>
> **MiniMax 是默认关闭的可选分支：** 单字输入不询问 key、不调用 MiniMax，跳过可选 H3 片头，仍做 180 s 正片，主旁白照常用 DeepSeek Stella 女声。只有用户明确要求片头或额外 MiniMax 声线且已有有效区域凭据时，才由其自行填本机 `.env`/环境变量（国际版 `MINIMAX_API_KEY_US` + `--region us`，中国版 `MINIMAX_API_KEY_CN` + `--region cn`），不发聊天、不混用。全部音频输出在 `W/<汉字>/audio/` 内。

1. **主旁白先试一句**：固定 `stella`（DeepSeek 女声），检查读音、时长与停顿；不要改成 `tide` 或历史 `Radio_Host` 男声作主旁白。可选 MiniMax 额外角色才试 2–4 个候选。
2. **定稿表**：填 `voice-casting.json`；主旁白 `provider: deepseek`, `voice_id: stella`（不填 speed/pitch/emotion）。可选 MiniMax 角色才记录 speed/emotion/pitch，且必须确认用户提供了对应区域 key。
3. **逐句合成（默认主路径）**：KFW 调 `text_to_speech`：每句 `{"text":"…","voice_id":"stella","format":"wav"|"mp3","output":"audio/lines/cXX.wav"}`；一次一句，不要把整段 180 s 合成一条。可选 MiniMax 才用 `scripts/minimax_tts.py --lines-json lines.json --out-dir audio/tts`（额外 `.subtitles.json`）。
4. **多音字逐句审核 + 自动纠错（必做）**：填 `pronunciation-audit.csv`；合成前逐句标出多音字和**此处预期读音**（词义/词典/专名依据）。合成后逐句听审确认实际发音；DeepSeek 没有 `pronounce_text`，ASR 仅辅助（同字异读可能被转写成同一个字，不能只看转写）。**读错立刻自动改写 TTS 文本（换无歧义同义词/补语境/拆句）→ 只重录该句 → 再审听，最多 3 次**；必要时 TTS 文本可用同音字提示但字幕保持原字。状态记录为 `ok`/`corrected` 才通过，不能把错读版本交付。可选 MiniMax 可参考 `pronounce_text`，但仍须审听。
4b. **严格人工听审（v1.20.0，必做，混音/渲染前）**：`python -B "<S>/scripts/make_listening_workbook.py" --project "<汉字>"` 生成 `audio/listening-workbook.html`（内嵌每句音频、连续播放、逐句填写、导出 CSV）与 `audio/listening-audit.csv` 骨架；**真人听审人**逐句完整试听全部口播 cue，勾选「已完整试听」、记下 `heard_text`、多音字句填 `polyphone_heard`、`verdict` 只填 `ok/corrected`、勾选「本人亲耳逐句试听」，导出 CSV 覆盖 `audio/listening-audit.csv`；再跑 `python -B "<S>/scripts/check_listening_audit.py" --project "<汉字>"` 必须 PASS（`logs/listening_audit_check.json` 的 `ok:true`）。**ASR / F0 只是机器预检，不能替代人耳；没有真人听审条件时停在混音前并如实告知，不得伪造记录或宣称通过。** 任何重录后该句必须重新听审（`listened_at` 须晚于音频修改时间，`corrected` 行 `re_listened_at` 须晚于重录文件）。
5. **实测对齐**：DeepSeek 用每句实际时长排起点/终点；关键词时间若需精确到字，用 ASR/forced alignment 实测后填入，否则只做句级触发和整句字幕并注明，不虚称逐字同步。可选 MiniMax 有逐字时间戳时用 `abs_time = line.start + word.time_begin/1000`。 
6. **对齐**：字幕、旁白、画面都读同一份 `script.json`/`timeline.json`；关键词若宣称同帧须有实测依据。 
7. **默认背景音乐**：选**古筝主奏、清雅有韵味**的原创曲；古筝担纲主旋律与滚奏/刮奏/滑音/泛音，箫/笛只作稀疏气声点缀；不用鼓点、钟琴、沙锤、噪声 riser 或重 pad 抢戏。先试听对比 2–3 个 15–30 s 古筝小样，`music_starter.py` 是 15 s 起手式，可按此扩展旋律/和弦。 
8. **混音**：`mix_template.py` 或自写码；音乐/音效分轨；BGM 做很轻的铺底：premix 配乐 RMS 约 **0.020**，旁白时 duck **−9 dB**，有效约 **0.0113**；SFX 总线 **×2.8**（有效 RMS 约 0.0074），提示音/翻纸/盖章清楚但不盖人声；2-pass loudnorm 输出母带。 
9. **质检**：逐句确认多音字审核已全部通过；完整试听 BGM 与最终混音，刺耳就减高频/铃音/密度/增益再重做。见 `references/06` 的 QC 清单。

## 历史实测参考：V6 国风皮影 6 句旁白（Radio_Host 男声，非当前默认）

> 下表是历史 V6 使用 MiniMax `Radio_Host` 男声的实测记录，仅用于学习节奏/混音；**当前默认主旁白是 DeepSeek TTS `stella` 女声**。若换用 `stella`，需重新合成并按实际时长重排，不能直接沿用这些时间数值。

| id | text | start abs | dur s | 关键词 |
|---|---|---:|---:|---|
| s1 | 月夜，古戏台的灯忽然亮了。 | 0.300 | 2.403 | — |
| s2 | 看！皮影里的藏箭袋活了！ | 2.850 | 2.847 | 活 4.789 |
| s3 | 皮囊一展，张成「匚」； | 5.767 | 1.959 | **匚 7.150** |
| s4 | 五支箭一笔一画，站成「矢」； | 8.061 | 2.273 | **矢 9.720** |
| s5 | 合成——「医」字！ | 10.395 | 2.011 | **医 11.200** |
| s6 | 一个字，两份档案。 | 12.080 | 1.646 | 两 12.523 |

历史参数（仅可选 MiniMax 路径）：`Chinese (Mandarin)_Radio_Host`，`speech-2.8-hd`，speed 1.10（s1/s2）、1.08（s3/s4）、1.06（s5）、1.03–1.06（s6），pitch −1（s6 −2），emotion fluent/happy。`<#…#>` 停顿不需要时必须删掉，否则时长会膨胀；**这些参数不能传给 DeepSeek TTS**。
全片 VO 起点/结尾见 `examples/yi-case-study/timeline_v6.json`（`voice_starts`）。

## 混音参数（实战推荐）

- 采样：48 kHz stereo float；交付母带 24-bit WAV；AAC 256 kbps。
- 默认柔和国风配乐：VO 活跃 RMS 目标 ≈ 0.13；premix music bus RMS ≈ **0.018–0.022（默认 0.020）**；旁白 ducking **−8~−10 dB（默认 −9 dB，约 0.5 s 平滑包络）**；ducking 后有效 RMS 约 **0.008–0.014**（陈 v4 实测 0.0113）。旧版 0.034/−7 仍偏响，不再默认；宁可音乐更轻。
- VO EQ：highpass 65 Hz；160 Hz +1.1 dB；3.2 kHz +1.0 dB；短厅混响湿 0.08；95 ms 回声 0.08。
- **SFX 总线 ×2.8（旧 ×0.95 太小）；有效 SFX RMS 约 0.006–0.010（陈 v4 实测 0.0074）**；逐个确认提示音、翻纸、盖章、木槌在旁白下清楚可闻但不刺耳、不盖旁白；peak 控制 <0.97；两遍 loudnorm 目标 **−14.5 LUFS / TP −1.0 dBFS**；独立开场/完整版差 ≤0.3 LUFS。 
- 旁白 clip 首尾 5 ms 淡入淡出；整体开头 0.12–0.18 s 淡入，结尾 0.4–0.95 s 淡出；`apad/atrim` 精确总长。 
- 用 `scripts/loudnorm_master.py` 完成第二遍/精确裁切；`scripts/qa_video.py` 实测（ebur128）。 
- `assets/sfx/` 13 个原创短音效：`thump`, `whoosh`, `gavel`, `ding`, `ding_warm`, `ding_high`, `snap`, `pop`, `paper`, `stamp`, `shutter`, `riser`, `buzzer`。本模板片头使用的：thump/whoosh/gavel/ding_warm。

## 注意

- **不自动重试付费 TTS**；先试一句，再批量。无论 DeepSeek `text_to_speech` 还是可选 MiniMax 脚本，合成字符都可能计费；MiniMax 脚本的 `--text` / `--lines-json` 仅用于可选 MiniMax 路径。 
- **多音字错了要自动纠正**：每句读错只重录该句（最多 3 次），不等待用户逐个确认；保存每次尝试与计费字符，复核通过后才进入成片。 
- **背景音乐默认是古筝主奏、清雅有韵味**：古筝是主角，箫/笛只少量点缀；不要高音铃铛、鼓点、噪亮合成音或轰炸式重击抢戏。可在留白段嵌入来源合规的公版传统名曲短动机（不整段照搬、不用现成录音）；先试听小样与成片；若刺耳/疲劳/抢旁白就降低高音/密度/增益或继续降 premix/加深 ducking，所有配乐原创或有授权。
- 不要把 H3 原生音轨直接叠到自研配乐上：先 ASR/人听检查；V6 成片没有使用 H3 原生声音。 
- 多声源：主旁白/小问/引文不要抢；小问不超过主旁白存在感的 1/3。 
- 背景音乐全部原创或有明确授权；`assets/sfx` 与 `synth_instruments.py` 是自研，可放心使用。 
- 口播字幕与最终 SRT 要一致：不要只在文案 JSON 改了字，忘了改 SRT 或画面字幕。
