# 16 · 多音字读音门禁（v1.16.0，硬规则）

> 适用：每一条汉字片（含返修/重剪/复用旧母片）。目标：**不再出现「盛」被读成 shèng 这类漏检**。
> 依据：2026-12-24《医》v1.1 勘误返修（`D:\汉字\医\deliverables\制作说明.md §14`）复盘出的 4 个失效点。
> 脚本：`scripts/check_polyphone_audit.py`（审核表门禁）、`scripts/check_tone.py`（F0 声调对照）。

## 1. 复盘：为什么 v1.0 漏掉了「盛」

《医》v1.0 已做「多音字逐句审核」，仍把《说文》「盛弓弩矢器也」的 **盛（chéng，动词：盛放、容纳）** 读成 shèng：

| 失效点 | v1.0 的做法 | 后果 | v1.16 的修法 |
|---|---|---|---|
| ① 风险表靠手写正则 | `RISK = 匚\|匸\|矢\|殹\|…\|了` 一串手挑字 | 没列「盛」，整句不进入审核 | 用**内置 189 字多音字表**全量扫描 `text` + `tts_text`，不靠人挑 |
| ② 只扫 TTS 文本 | 同音字改写后，原字从 `tts_text` 消失 | 风险词被「洗掉」，复审也看不见 | **双文本**扫描：字幕原文 `text` 永远保留原字并进入审核表 |
| ③ 把 ASR「音近」当读对 | ASR 转写「一**圣**公奴使器也…」→ 写「音近对应，判为读对」 | 「圣」= shèng 正是错读的铁证，却被合理化 | **ASR 不同字 = 红灯**；禁止「音近对应判为读对」；必须 F0/听审 |
| ④ 没有声调级证据 | ASR 无法分辨 chéng / shèng（同字异调会被归一） | 只有「听起来像」没有客观数据 | `check_tone.py` 测 F0 走向：阳平升、去声降，改写前后对照 |
| ⑤ 画面无注音 | 说文卡、面板、字幕只写「盛弓弩矢器也」 | 观众读不出正确读音，错了也看不出 | 被纠正的多音字：字幕加「盛（chéng）」，卡片加注音行 |

> 一句话：**不是「没审」，而是「风险表不全 + 证据不硬」。** 门禁必须同时堵住这两头。

## 2. 硬规则（六条，全部可执行）

### R1 全量扫描（合成前）
写完 `script/script.json` 立刻跑：

```powershell
python -B "<S>/scripts/check_polyphone_audit.py" --project "<汉字>" --skeleton "<汉字>/audio/polyphone-skeleton.csv"
```

- 脚本用内置多音字表扫每个口播 cue 的 `text` **与** `tts_text`，输出全部命中（`logs/polyphone_audit_check.json`）。
- 未在 `audio/pronunciation-audit.csv` 里裁决的命中 → `uncovered-polyphone` **错误**，退出码 1。
- 只提醒不阻断（warning）的只有虚词/语气词：的、了、着、过、们、吧、呢、吗、啊、呀、嘛、啦、哦、哪。**得、地、只、还、都、为、中、看、作、语、数、说、读、解、盛…… 全部必须逐条裁决。**
- `--skeleton` 把未覆盖命中写成待裁决 CSV 骨架（`status=pending`），照表填 `expected_reading_here` / `context_evidence`。

### R2 每条命中都要有裁决
`audio/pronunciation-audit.csv`（模板 `templates/voice/pronunciation-audit.template.csv`）每行必须写清：

`cue_id | review_term | expected_reading_here（拼音） | other_readings | context_evidence（词义/词典/引文依据） | check_method | observed_pronunciation | f0_evidence | status | correction_action | retry_count | final_audio_file`

- `status` 只能是 `ok`（读对）/ `corrected`（改后读对）；`pending / wrong / failed / 空` 一律门禁失败。
- 门禁还会拒绝：`expected_reading_here` 为空（有该列时）、`note` 为空、`asr-only-evidence`（见 R3）。
- 允许「全局行」：`cue_id` 写 `*` 的行的 `review_term` 视为全片通用裁决（同一字全片同一读音且无争议时才用）。

### R3 ASR 只是烟雾报警器，不是判据
- ASR 转写与字幕原文**不同字**（如 盛→圣、殹→扛、毉→笔）→ **视为疑似错读**，必须 F0/听审复核，**禁止**写「音近对应，判为读对」结案（门禁报 `asr-only-evidence`）。
- ASR 转写与原文**同字**也不能证明读对：同字异读（chéng/shèng）ASR 一律写成同一个字。
- 判对证据只认：**人耳听审**、**F0 声调对照（check_tone.py）**、**可信拼音/音素标注**。

### R4 声调对照（F0）
对每个「被改写后重录」的多音字，用 `check_tone.py` 测目标字窗口的基频走向，并与「同音色合成的旧措辞/错误读音」对照：

```powershell
python -B "<S>/scripts/check_tone.py" "<汉字>/audio/lines/h08.wav" --t0 2.0 --t1 2.2 --expect rising
python -B "<S>/scripts/check_tone.py" --compare "<旧措辞.wav>" "<新录音.wav>" --t0 2.0 --t1 2.2 --json "<汉字>/logs/tone_h08.json"
```

| 声调 | 期望形状 | 门禁取值 |
|---|---|---|
| 阴平（1 声） | 高平 | `flat` |
| 阳平（2 声） | 上升（语流中可低起后升） | `rising`（含 `dip-rise`） |
| 上声（3 声） | 降后回升（回不到起点） | `dip`（含 `dip-fall`/`dip-rise`） |
| 去声（4 声） | 下降 | `falling` |

- 实测样例（《医》v1.1）：`承` 96→139 Hz（rising，阳平）对 `盛` 134→100 Hz（falling，去声）；`成` 239→211→239 Hz（dip-rise，阳平）对 `盛` 308→239 Hz（falling）。
- 结果写进审核表 `f0_evidence` 列（如 `承 96→139 Hz 上升（阳平）`）。
- F0 是**辅助证据**：结论仍是「与旧措辞对照 + 人耳终审」，脚本分类是启发式。

### R5 同音字改写规则（改 TTS 文本时）
1. 只改 `tts_text`；**字幕 `text` 保留原字原意**，并加注音（见 R6）。
2. 选**单音、常见、不变义**的同音字：承（chéng）、成（chéng）、亦（yì）、衣（yī）、书（shū，殳）……
3. **别造出「常用词但默认读另一音」的组合**：「盛装」默认 shèngzhuāng（华丽装束）→ 改「成装」；「重」→「崇」等。
4. 改完必须重测 F0（R4），并把新旧 F0 写进审核表。
5. 同音字只作读音提示，不得改字幕去迁就 TTS。

### R6 画面注音（观众看得见）
凡被纠正读音的多音字，**至少 1 处画面注音 + 字幕注音**：
- 字幕：`盛（chéng）弓弩矢器也` / `盛（chéng）装`（`text` 字段带拼音，SRT 同步）。
- 引文卡/说文卡：卡片内加注音行，如「盛 chéng：装、容纳（动词）」（26 px 小字，放在引文下方、出处上方，不重叠不溢出）。
- 面板：同句面板文案同步加「（chéng）」。
- 画面注音后必须重跑 `check_stage_layout.mjs`（注音行不能与上下行重叠/出框），并 1:1 裁图确认。

### R7 返修闭环（任何重录之后）
`改 script.json → 重录该句 → build_timeline.py → build_audio.py → check_polyphone_audit.py(PASS) → check_stage_layout.mjs(PASS) → 重渲染全部帧 → encode → prepend_intro → qa_video → 更新脚本与事实核查/制作说明（勘误节）`。
- 时长会变：帧数、章节、SRT 全部随之更新；v1.23.0 起交付目录只留最终版，旧版文件删除、勘误写入制作说明。

## 3. 命令速查

```powershell
# 1) 全量扫描 + 生成待裁决骨架
python -B "<S>/scripts/check_polyphone_audit.py" --project "<汉字>" --skeleton "<汉字>/audio/polyphone-skeleton.csv"
# 2) 填完审核表后复跑（必须 PASS，退出码 0）
python -B "<S>/scripts/check_polyphone_audit.py" --project "<汉字>"
# 3) 声调对照（目标字窗口）
python -B "<S>/scripts/check_tone.py" "<汉字>/audio/lines/h08.wav" --t0 2.0 --t1 2.2 --expect rising
python -B "<S>/scripts/check_tone.py" --compare "<old.wav>" "<new.wav>" --t0 2.0 --t1 2.2
```

- 门禁报告：`<汉字>/logs/polyphone_audit_check.json`（`ok`、`polyphone_hits`、`uncovered`、`errors[]`、`warnings[]`）。
- 合成前（只有 `text` 时）可先跑一次把骨架写出来；合成后把 `status` 改成 `ok/corrected` 并补 `observed_pronunciation`、`f0_evidence`。
- `--no-fail` 只用于「老项目体检」；新片不得用。

## 4. 常见易错多音字对照（节选）

| 字 | 此处读 | 别读成 | 例 |
|---|---|---|---|
| 盛 | **chéng**（盛放、容纳） | shèng（茂盛） | 盛弓弩矢器也；盛饭 |
| 得 | **dé**（得到） | děi / de | 得酒而使 |
| 数 | **shǔ**（数一数） | shù（数字） | 我数过了 |
| 中 | **zhòng**（中了箭） | zhōng（中间） | 腋下中了箭 |
| 朝 | **cháo**（朝代） | zhāo（朝阳） | 朝代的尺子上 |
| 行 | **xíng**（行走）/ háng（银行） | — | 翳行而医废矣 |
| 长 | **zhǎng**（成长）/ cháng（长短） | — | 长大 |
| 重 | **chóng**（重复）/ zhòng（重要） | — | 重录 |
| 为 | **wéi**（作为）/ wèi（为了） | — | 或释为医 |
| 读 | **dú**（读书） | dòu（句读） | 读 yì |
| 解 | **jiě**（解释） | jiè / xiè | 兵不解医 |
| 宿 | **sù**（住宿） | xiǔ / xiù | 星宿 |
| 说 | **shuō**（说话） | shuì（游说） | 说文解字 |
| 乐 | **yuè**（音乐）/ lè（快乐） | — | 礼乐 |

> 表是「找出来」的起点，不是答案：每个命中都要按**本句词义/词典/专名/引文**裁决，写进审核表。

## 5. 检查清单（并入 §9）

- [ ] `logs/polyphone_audit_check.json` 的 `ok:true`、`uncovered:0`、`errors:[]`。
- [ ] 审核表无 `pending/wrong/failed`；每条有 `expected_reading_here`、`context_evidence`、`observed_pronunciation`、`status`。
- [ ] 所有 `corrected` 行有 `f0_evidence`（F0 数字）或听审记录；没有「ASR 音近 → 判为读对」的写法。
- [ ] 被纠正的多音字：字幕带「（拼音）」，引文卡有注音行，面板同步；布局门禁 PASS + 1:1 裁图确认。
- [ ] 返修后已重跑 timeline → audio → 门禁 → 重渲染 → encode → 片头 → QA，并在 `制作说明.md` 写勘误节。
- [ ] **v1.20.0 严格人工听审**：`logs/listening_audit_check.json` 的 `ok:true`、`errors:[]`；`audio/listening-audit.csv` 覆盖全部口播 cue，每行有真实听审人、可解析且不早于音频修改时间的 `listened_at`、`listened_full=yes`、`heard_text`、多音字句的 `polyphone_heard`、`verdict` 仅 `ok/corrected`、`human_attestation`；`corrected` 行有 `issue/action/retake_file/re_listened_at`；没有把 ASR/F0 当人工听审；无真人听审条件时已写明阻塞且未伪造（见 §6）。

## 6. 严格人工听审门禁（v1.20.0，硬规则）

> 起因：v1.16.0 的「全量扫描 + 词典裁决 + ASR 抽检 + F0 对照」仍只是**机器预检**。实际制作中，ASR 会把同音字归一（「读批→独批」「古字→骨字」「秦公簋→情宫鬼」），F0 只能测单个音节的声调走向，二者都听不出「褱」被读成 xì、「结案」被读成「杰儿」这类**整句层面的错读/含糊**。所以混音/渲染前必须再加一道**真人逐句完整试听**的硬门禁。

### R8 三条「必须」

1. **必须真人**：`audio/listening-audit.csv` 每行的 `listener` 填真实姓名/工号；`AI`、`ASR`、`auto`、`bot`、`gpt`、`脚本`、`自动`、`模型`、`助手`、`匿名`、`无` 等一律判 `listener-not-human`（退出码 1）。
2. **必须逐句完整听**：覆盖 `script.json` 的**全部口播 cue**（不只多音字句）。每行 `listened_full=yes`、`heard_text` 照实记下听到的内容（≥2 字）、`listened_at` 为 ISO 时间且**不得早于该句音频文件的修改时间**（重录后没有重听 → `stale-listening`）；多音字/风险词句还必须填 `polyphone_heard` 实际读音（`missing-polyphone-heard`）。
3. **必须亲口确认**：`human_attestation` 写「本人亲耳逐句试听」（`missing-human-attestation` 阻断）；`verdict` 只能是 `ok` 或 `corrected`，`pending / wrong / failed / 空` 一律 `bad-verdict` 阻断；`corrected` 行必须有 `issue`、`action`、`retake_file`、`re_listened_at`（且复听时间不得早于重录文件修改时间，否则 `relisten-before-retake`）。

### R9 机器预检 ≠ 人工听审

- `speech_to_text`（ASR）转写、`check_tone.py`（F0）、`check_polyphone_audit.py`（多音字表）都是**机器预检 / 烟雾报警**，可以帮你快速定位可疑句，但**不能**写进 `listener`，**不能**代替 `listened_full` / `heard_text` / `human_attestation`。
- 禁止把 ASR「同音字归一」或「同字」写成「已听审/读对」；禁止由 AI/脚本批量生成 `ok` 行冒充人工听审。
- **没有真人听审条件时（纯自动化会话、无音频输出设备、听不到声音）**：不得伪造记录，不得宣称通过；把阶段停在**混音/渲染之前**，在 `制作说明.md` 与最终回复写明「人工听审未完成（阻塞项）」，给出 `audio/listening-workbook.html` 与 `audio/listening-audit.csv` 路径，请用户/真人听审后导出 CSV 再继续。

### R10 工作台与命令

```powershell
# 1) 生成离线听审工作台（内嵌每句音频）+ CSV 骨架；已有 CSV 默认保留已填内容、只补新 cue
python -B "<S>/scripts/make_listening_workbook.py" --project "<汉字>"
#    → <汉字>/audio/listening-workbook.html（单文件离线：连续播放、逐句勾选「已完整试听」、填 heard_text / polyphone_heard / verdict、勾选「本人亲耳逐句试听」、导出 listening-audit.csv）
#    → <汉字>/audio/listening-audit.csv（每个口播 cue 一行，初始 verdict=pending）
# 2) 真人听审后：用导出的 CSV 覆盖 <汉字>/audio/listening-audit.csv
# 3) 硬门禁（混音/渲染前必须 PASS，退出码 0）
python -B "<S>/scripts/check_listening_audit.py" --project "<汉字>"
#    → <汉字>/logs/listening_audit_check.json（ok / cues_total / audited_ok / corrected / pending / listeners / errors[]）
```

- CSV 列：`cue_id, speaker, text, tts_text, polyphone_terms, audio_file, listener, listened_at, listened_full, heard_text, polyphone_heard, verdict, issue, action, retake_file, re_listened_at, human_attestation, notes`（模板 `templates/voice/listening-audit.template.csv`）。
- 门禁错误码：`missing-audit` / `missing-cue` / `duplicate-cue` / `missing-listener` / `listener-not-human` / `missing-human-attestation` / `not-fully-listened` / `missing-listened-at` / `bad-listened-at` / `listened-at-future` / `stale-listening` / `missing-heard-text` / `bad-verdict` / `missing-polyphone-heard` / `corrected-incomplete` / `retake-file-missing` / `missing-relisten` / `relisten-before-retake`。
- 时间按 ISO 8601 解析：带时区（`+08:00` / `Z`）按所给时区；不带时区按**本机本地时间**解释（工作台导出的 `listened_at` 带本地时区偏移）。
- `--allow-stale` 只用于老项目体检（忽略 `stale-listening`）；新片不得用。`--no-fail` 只报告不阻断，新片不得用。
- 返修闭环追加一步：任何重录之后，该句必须**重新听审**（更新 `listened_at`，或 `corrected` 行更新 `re_listened_at`）→ `check_listening_audit.py` PASS → 才允许重走 `build_timeline → 混音 → 布局/字形门禁 → 重渲染 → encode → prepend_intro → qa_video`；`制作说明.md` 增加「逐句听审与勘误」节，并把 `listening-audit.csv` / `listening-workbook.html` / `listening_audit_check.json` 归档进 `deliverables/`。

### R11 实测样例（2026-12-24，汉字「坏」v2 返修）

- 工作台：62 条 cue、62 段音频内嵌、44 句带多音字/风险词；骨架 62 行 `pending`。
- 骨架直接送门禁 → FAIL（416 errors：`bad-verdict`、`missing-listener`、`missing-listened-at`、`missing-heard-text`、`missing-human-attestation`、`not-fully-listened`、`missing-polyphone-heard`）。
- 伪造 `listener=AI助手` → FAIL（`listener-not-human`）。
- 听审时间早于音频修改时间 → FAIL（`stale-listening`）；`corrected` 行复听早于重录文件 → FAIL（`relisten-before-retake`）。
- 有效真人样本（62 行 `ok` + 1 行 `corrected` 且 `re_listened_at` 晚于重录文件）→ **PASS**（`ok:true`、`errors:0`、`audited_ok:62`）。


## 7. v1.22.0 更新：字幕拼音 + AI 逐句听审

- **字幕拼音**：`build_srt.py --from-srt body.srt --out final.srt [--pinyin-map ov.json]` 默认在每条 cue 原文下追加带调拼音行；`--validate final.srt --require-pinyin` 校验；多音字用 `--pinyin-map`（字级或词级，长词优先）覆盖。
- **AI 逐句听审**：`check_listening_audit.py --project <汉字>` 默认 `--mode ai`——逐句 ASR 听写（`speech_to_text`），`listener=AI听审·DeepSeek-ASR`、`heard_text`=ASR 听写、`human_attestation=AI逐句听审`、`verdict` 仅 `ok`/`corrected`；`--mode human` 仍按 v1.20.0 真人门禁。
