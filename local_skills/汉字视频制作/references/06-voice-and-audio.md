# 06 · 配音、配乐与混音（Voice & Audio）

> 好的汉字教育片：声音是骨架，画面是血肉。先定“谁在说、语速、停顿、关键词”，再定画面怎么跟。本文件所有阈值来自实测成片。

> **v1.5.0 路径**：所有音频与对齐记录写入 `P=W/<汉字>/audio/`（TTS `lines/`、`music/`、`mix/`、`pronunciation-audit.csv`）。单字入口只默认使用 DeepSeek TTS `stella`，不询问 MiniMax key；可选 MiniMax 声线仅在用户明确要求并已有有效区域凭据时启用。

## 1. 声线与角色

**默认（用户指定）：全片主要旁白统一用 DeepSeek TTS 的 `stella` 女声。** KFW 内置 `text_to_speech` 的 `voice_id` 填小写 `"stella"`；独立环境走 DeepSeek `POST /v1/tools/tts`，同样指定 `stella`。`tide` 是男声，只在用户明确要求男声/引文声时用，不替代默认。不要再默认 MiniMax `Radio_Host` 男声。

**整体表演气质：神秘、有趣、严谨。** 主旁白像一位聪明克制的“字侦探”：用好奇、略带悬念的口吻把证据一件件摆出来，关键转折前稍停、关键词轻强调；有趣来自措辞、反问和节奏，不靠夸张喊叫、网络梗或装腔作势。年代、数字、引文与“可能/一种解释/传统说法”等限定词要读得清楚准确，不为了戏剧性省略限定词——这既是严谨，也是全片可信度。

| 角色 / 用途 | 提供方 | voice_id | 说明 |
|---|---|---|---|
| **主旁白 / 字侦探（默认）** | DeepSeek TTS（KFW `text_to_speech`） | `stella` | **女声，全片主要声音**；自然清晰。无 speed/pitch/emotion 参数 |
| 引文 / 男声角色（可选） | DeepSeek TTS | `tide` | 男声；仅在用户明确要求男声或需要引文角色时用，不能替代主旁白 |
| 小问 / 孩童追问（可选） | MiniMax（可选，需 key） | `Chinese (Mandarin)_ExplorativeGirl` | 好奇、俏皮；存在感不超过主旁白 1/3 |
| 故事姐姐 / 儿童版（可选） | MiniMax（可选，需 key） | `Chinese (Mandarin)_Warm_Bestie` | 温暖亲切女声；仅在用户选择儿童版且提供 key 时用 |
| 纪录片女声 / 专业播报（可选） | MiniMax（可选，需 key） | `Chinese (Mandarin)_News_Anchor` / `Mature_Woman` | 权威、沉稳的备选女声 |
| 历史 V6 男声（非默认） | MiniMax（可选，需 key） | `Chinese (Mandarin)_Radio_Host` | 仅用于复现历史 V6 案例或用户明确要求该男声 |

- DeepSeek TTS 在本 Skill 中的可用 `voice_id` 为 `stella`（女声，默认主旁白）与 `tide`（男声）；大小写必须精确，使用小写。
- 只有可选的 MiniMax 路径需调用 `get_voice` 查声线（332 个系统声线，`description` 可筛选）；DeepSeek 路径不需要 `get_voice`，也不支持 MiniMax 的 `speed` / `pitch` / `emotion`。
- **先试一句再批量**：默认主旁白固定 `stella`，先用一句台词试合成，检查读音、语速、时长与停顿；除非用户明确要求，不要把主旁白改成男声。可选的 MiniMax 女声如启用，再按角色记录 voice_id、speed、pitch、emotion。
- `fluent` / `happy` / `calm` 等情感与 speed/pitch 仅适用于可选 MiniMax 路径；DeepSeek TTS 用措辞、标点、拆句控制节奏与语气。
- 声线数量：正片 ≤3；DeepSeek 默认只让 `stella` 承担全部主旁白，`tide` 仅在用户明确要求时作引文/次要角色；不要混入默认男声旁白。
- 多人/儿童参考图与配音无关；不要声称“孩子本人说话”，TTS 是合成声。

### 1.1 多音字审核与自动纠正（默认配音强制流程，v1.16.0 加硬门禁）

多音字不是抽检项：**全片每一句都要认真过一遍**，发现读错立即自动纠正，不等用户提醒。结果写入 `audio/pronunciation-audit.csv`（模板：`templates/voice/pronunciation-audit.template.csv`）。**v1.16.0 起有可执行门禁：`scripts/check_polyphone_audit.py`（覆盖/证据校验，未裁决即退出码 1）+ `scripts/check_tone.py`（F0 声调对照）**，细则与「盛」复盘见 `references/16-polyphone-pronunciation-gate.md`。

1. **全量扫描，不靠手挑**：写完 `script.json` 就运行 `python -B "<S>/scripts/check_polyphone_audit.py" --project "<汉字>" --skeleton "<汉字>/audio/polyphone-skeleton.csv"`——内置 189 字多音字表同时扫每个口播 cue 的 `text` 与 `tts_text`，把全部命中写成待裁决表。**只扫 `tts_text`（同音字改写后风险词被洗掉）或只用手写正则（会漏「盛」）都不合格**。常见对照：中（中间/中国 zhōng；中奖/命中 zhòng）、行（行走 xíng；银行 háng）、重（重复 chóng；重要 zhòng）、长（长短 cháng；成长 zhǎng）、乐（快乐 lè；音乐 yuè）、数（数字 shù；数一数 shǔ）、为（为了 wèi；作为 wéi）、**盛（盛放 chéng；茂盛 shèng）**。不要仅凭字形猜读音，按词义、词典、专名读音和事实核查确定。状态：`pending / ok / wrong / corrected / failed`。
2. **合成后逐句审听 + 声调对照**：用预期读音对照实际音频，逐条填 `expected_reading_here / observed_pronunciation / f0_evidence / status`。ASR 转写只能查漏句、吞字，**不能单独证明多音字读对**：同字异读常会被转写成同一个字。**ASR 转写出与原文不同的字（盛→圣、殹→扛）＝疑似错读，必须 F0/听审复核；禁止写「音近对应，判为读对」**（门禁报 `asr-only-evidence`）。用 `python -B "<S>/scripts/check_tone.py" <wav> --t0 <起> --t1 <止> --expect rising|falling|dip|flat`，并与「同音色旧措辞」`--compare` 对照：阳平升、去声降、上声降后回升、阴平高平；Hz 数据写进 `f0_evidence`。
3. **读错就自动纠错（最多 3 次自动重试，不必逐次问用户）**：
   - ① 只改 `tts_text`：换成语义相同但读音无歧义的词、补足语境、或拆成更短句；`subtitle`/事实文案保持原字原意。
   - ② 仍错：换第二种改写；必要时用同音字给 TTS 做读音提示——选单音常见字（承/成/亦/衣/书），**不要造出默认读另一音的常用词**（「盛装」默认 shèngzhuāng → 用「成装」）；改完重测 F0；字幕仍用原字并加「（拼音）」。
   - ③ 只重合成失败的那一句，保留旧版为 `_v1`、新版 `_v2`，更新实测时长、起点、字幕时间、关键词对齐及混音；`retry_count` 加一。
   - 重录后再次审听 + F0 复核，通过才把状态改为 `corrected`。三次后仍错：先用无歧义改写避开该词；无法解决就列出具体句子和读音问题给用户，绝不能把 `wrong`/`failed` 当成通过或交付。
4. **画面注音**：被纠正读音的多音字，字幕写「字（拼音）」（盛（chéng）弓弩矢器也 / 盛（chéng）装），引文卡加注音行（盛 chéng：装、容纳（动词）），面板同步；注音行不得与上下行重叠/出框（重跑 `check_stage_layout.mjs` + 1:1 裁图）。
5. **门禁闭环**：`check_polyphone_audit.py` 必须 PASS（`logs/polyphone_audit_check.json` 的 `ok:true`、`uncovered:0`、`errors:[]`）才能混音/渲染；重录后重走 `build_timeline.py → build_audio.py → 门禁 → check_stage_layout.mjs → 重渲染全部帧 → encode → prepend_intro → qa_video → 制作说明勘误节`。
6. 每次重录的计费字符、尝试次数、最终文件写入审核表和制作说明。自动重录是有声内容的质量修正，属于已授权任务范围，不另收一次确认。

## 2. 文本准备（TTS 专用）

- 单独文件 `lines.json`，每句有唯一 id；字段：id, speaker, provider, text, tts_text, voice_id, display, subtitle, notes；DeepSeek 默认主旁白 `provider: "deepseek"`, `voice_id: "stella"`。`emotion/speed/pitch` 只在可选 MiniMax 路径使用，DeepSeek 路径忽略。
- `text` 给人/字幕看；`tts_text` 给 TTS 读。**DeepSeek TTS 用普通中文标点与拆句控制停顿，不要放 MiniMax 的 `<#0.12#>` / `<#0.15#>` 标签**；这些标签只属于可选 MiniMax 路径，也不放字幕里。
- 标点影响所有 TTS 的停顿：逗号/破折号常带来停顿。DeepSeek 路径想让语气紧，就删多余标点、改短句或拆句；MiniMax 可选路径才用 speed 或 `<#…#>` 微调。
- 生僻/多音字：用常见词改写，或在 `pronunciation` 里注明。DeepSeek TTS 不返回 MiniMax 的 `pronounce_text`，合成后用 ASR/转写或人听核对；MiniMax 可选路径才查看 `pronounce_text`。实测 MiniMax 路径：「匚」→“芳”（fāng，正确），「矢」→“矢”（shǐ）；若 TTS 读错，可换成同音常见字但字幕保持原字（会失去语音与文字对应，尽量先换措辞）。
- 引号：`「」` 被 TTS 按普通字处理；`“”` 有时在词表里出现。不要给字幕加引号冲突。 
- 每句时间预算约 2–5 s，按实测决定；不要把整段 180 s 合成一条（无法逐句对齐、替换成本高）。
- 拆句对齐示例（以下数值来自 MiniMax 可选路径；DeepSeek 路径须按实测重算）：需要关键词在精确时刻出现时，将一句拆成“前句 + 关键词 clip + 后句”，前后句各自把 clip 尾巴的空静音重叠掉。例：
  - s3 “皮囊一展，张成「匚」；” 起点 5.767 s → “匚”在 clip 内 1.383 s → 字音 7.150 s；
  - s4 “五支箭一笔一画，站成「矢」；” 起点 8.061 s → “矢” 1.659 s → 9.720 s；
  - s5 “合成——「医」字！” 起点 10.395 s → “医” 0.805 s → 11.200 s。
- DeepSeek TTS 返回总时长而不是逐字时间戳，不要假称有 `time_begin/time_end`；按每句实测时长排时间轴。若需关键词级精确对齐，须另行做 ASR/forced alignment 实测；否则只承诺句级同步并写明。

## 3. 时间戳、字幕与画面

- **DeepSeek TTS 主路径**：KFW `text_to_speech` 返回音频路径、计费字符、总时长和 `voice_id`；没有逐字时间戳。每句单独合成后，用实际时长安排该句起点/终点，SRT 整句起止取实测区间，留出 0.1–0.4 s 呼吸。
- **MiniMax 可选路径**：2.8-hd `subtitle_type: word` 才有分段 `time_begin/time_end`（毫秒）与 `timestamped_words`；先用 `json.dumps` 看结构。不要把该结构当作 DeepSeek TTS 的返回。
- 字幕 SRT 以**整句**为单位（不是逐字）；画面内高亮若使用逐字时间，须来自实测的逐字时间戳/forced alignment，不可凭空估算。
- 关键词时间表：`audio_lines_final.json` 的 `keywords` 存绝对秒；DeepSeek 路径只有经 ASR/forced alignment 实测才填精确值，并标注方法；MiniMax 可选路径才用 `clip start + word.time_begin/1000`。VFX/动画脚本从同一 timeline 读取。
- 如果 TTS 的句首/句尾有 0.1–0.4 s 静音：SRT 的 `start/end` 比语音宽一点（前 0.05–0.15，后 0.2–0.4）视觉更稳；关键词/画面仍使用实测的真实语音起点。
- 多音/错读检查：用转录（DeepSeek ASR / Whisper）或对可疑句单独复听；字幕与 TTS 文本不一致是常见 bug，逐句校对。
- H3 原生音频/素材音频：可能含自动人声或自带音乐；使用前要 ASR 检查，避免与旁白重叠。最终版我们的开场不用 H3 原生声，全部自研配乐+VO。

## 4. 原创配乐（无版权风险）

`scripts/synth_instruments.py` 提供自研乐器（全部 numpy/scipy，48 kHz）。**v1.6.0 配乐默认用 `guzheng()`（古筝）为主奏，`xiao()`（箫）与 `dizi()`（笛）只作少量点缀**；旧的 `pluck/glock/...` 与 `music_starter.py` 的历史暖底方向不再是默认。新 `templates/voice/music_starter.py` 是 15 s 古筝主奏起手式（F 宫五声，无采样、无外部音乐）。

**默认配乐口味（v1.6.0 用户要求）：好听、有韵味的古筝；古筝是主角，箫或笛只轻轻点缀。**
- 选调与旋律：F 宫或 D 宫五声；古筝清楚弹出可记忆的主旋律——上行有期待、回落有呼吸，每句有句尾泛音/滑音/长音，低音滚奏与高音旋律交替。避免机械等间隔的随机拨弦，也不要全程平均用力。
- 古筝技法：`guzheng(freq, dur, bright≈.38–.46, glide=±1..2, vibrato_cents≈4–5, harmonic=False)`（默认 `bright=.48`，拨片 Attack 已柔化）；用滚奏和弦铺垫、`glide` 做上/下滑音（按音）、`vibrato_cents` 做吟揉、`harmonic=True` 做句尾泛音、短刮奏连接段落。音色有木质指甲触弦声与余韵，但不要密集高音。
- 箫/笛：只作为稀疏对位或回声，音量明显低于古筝（约古筝主旋律的 1/4–1/2）；`xiao()` 低回气声 3–6 处长音，`dizi()` 只在明亮段落用少量 2–4 个短句点缀。绝不能全曲持续吹奏盖过古筝。
- **默认不用**鼓点、kick、sub_boom、钟琴 glock、沙锤 shaker、木鱼、重 pad、噪声 riser/whoosh：它们会把古筝主奏盖成铺底，也容易抢旁白。需要特殊段落氛围时用古筝留白、低音拨弦与箫的气声解决。
- **混音（v1.8.0 二次试听反馈：0.034/duck −7 仍太大、SFX ×0.95 太小）**：旁白总线先归一（活跃 RMS 约 0.13）；整条配乐先归一至 **RMS 约 0.018–0.022（默认 0.020）**，旁白活动包络出现时 **ducking −8 至 −10 dB（默认 −9 dB，约 0.5 s 平滑包络）**，ducking 后配乐层有效 RMS 约 **0.008–0.014**（陈 v4 实测 0.0113，比旁白低约 21 dB）。若仍觉得大就降 premix 到 0.016 或 duck −10 dB，宁轻勿抢。**SFX 总线 ×2.8（配置 `sfx_gain:2.8`，旧 ×0.95 约 +9.4 dB），有效 RMS 约 0.006–0.010（陈 v4 实测 0.0074）**；逐个验证 pop/ding/paper/stamp/gavel/whoosh/thump 在旁白下清楚但不刺耳、不盖人声。人声保持清楚自然，不靠重压缩/过度混响。
- 听感自检（必须）：至少试听/对比 15–30 s 的两个古筝小样；检查古筝是否始终是主角、旋律是否有韵味、箫/笛是否只是点缀、旁白覆盖处是否不刺耳且人声清楚。可嵌入公版传统名曲的短动机（如《渔舟唱晚》慢板主题，确认来源/保护期，重新配器、慢速轻弹、放在留白段，10–20 秒即可）；不要整段照搬、不用现成录音、不碰仍受版权保护的现代改编。若尖锐、单薄或疲劳，降低高音密度与 `bright`/拨片 Attack，减音符密度、加中低音滚奏及句尾留白；无法直接听时用频谱看刺耳高频（新古筝曲应无持续强高频，主体能量在中频拨弦与泛音）、检查峰值/削波/RMS，并保守减增益。
- 响度（两遍 ffmpeg loudnorm）：整体响度是交付指标，不是把背景音乐推响的理由；不要用压限掩盖刺耳。
  1) 先测 I/TP/LRA/thresh/offset（`print_format=json`）；
  2) 用 `measured_*` 线性归一；最后 `apad/atrim` 到目标时长 + 淡入 .15 s／淡出 .4–.9 s。目标 −14.5 LUFS，TP −1.0 dBFS（实测 MP4 可能在 −14.4～−14.6，TP −0.7～−1.7 波动属正常）。 
- 编码/测量：MP4 完整版 −14.6 LUFS 可接受；要保持片头/正片衔接，避免片头过响/过轻（目标差≤0.3 LUFS）。 
- `assets/sfx/` 含本项目原创生成的 13 个短音效（1.7 MB）：buzzer、ding、ding_high、ding_warm、gavel、paper、pop、riser、shutter、snap、stamp、thump、whoosh。可自由在你的成片中使用/修改。

## 5. 混音实现范式

```python
# 以 48k stereo float 为工作格式
vo_bus   = sum(place(tts_clip, start, [gain])) + hall_reverb(send, wet=.08)
music_bus= music * (1 - 0.34 * smoothed_voice_activity)
sfx_bus  = sum(place(sfx, t, gain))
mix      = vo_bus + music_bus + 2.8*sfx_bus   # v1.8.0 sfx_gain，旧 0.95 太小
# 先限幅（peak<.97）；两遍 loudnorm 输出 24-bit wav；apad/atrim 到 exact duration + afade
```
- 采样率 48 kHz、stereo、24-bit PCM/WAV 为母带；AAC 256 kbps 为交付。
- 人声不要重压缩/过度混响；TTS 原输出单声道 44.1 kHz→脚本里统一重采样 48 kHz。
- 输出 `*_bus.wav`（VO/music/SFX）便于返工；把 loudnorm 的实测 JSON 保存为 QA 证据。

## 6. 配音 QC 清单

- [ ] 每句音频存在、时长合理、无截断；**全片多音字逐句审核完成，`pronunciation-audit.csv` 中无 pending/wrong/failed；错读句已自动改写/重录并复核为 ok/corrected**；没有混入背景乐/第二人声。
- [ ] 背景音乐为**柔声古筝主奏**的原创国风曲，好听有韵味；箫/笛只少量点缀，无鼓点/钟琴/沙锤/噪声 riser 抢戏；名曲只用来源合规的公版短动机并标注；预混配乐 RMS 约 0.018–0.022、旁白 duck −8~−10 dB、有效 RMS 约 0.008–0.014；**SFX 总线 ×2.8、有效 RMS 约 0.006–0.010，逐个确认清楚可闻、不盖人声**；已试听并确认配乐不盖人声。
- [ ] 声线、语速、情绪与角色表一致；没有忽然破音/音调跳变。
- [ ] 关键词/爆点音与画面同帧或 ±1 帧（按起始时间）；字幕不提前剧透、不压脸； 
- [ ] 静音处无突兀噪声；开头/结尾淡入淡出；成片音频无削波（TP≤−0.7 亦可接受但记录）。 
- [ ] 完整版响度与独立开场差 ≤0.3 LUFS（实测 −14.6 vs −14.5）；视频时长=音频时长=容器时长（精确到 ms）。 
- [ ] 不把 TTS 试音/占位音频留在交付目录；旧版本保留但不混淆。
