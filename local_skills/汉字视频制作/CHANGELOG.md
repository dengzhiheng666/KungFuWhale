# CHANGELOG

## 1.23.1（本地技能打包） — 2026-12-27
- **定位改为本地技能**：`汉字视频制作` 不再以 KFW 内置技能或 `builtin_skill_bundles` 资源分发；安装器首装时将完整技能包写入用户全局本地技能目录 `%USERPROFILE%\.kungfu\skills\汉字视频制作`（已有副本则保留用户版本，不覆盖），在 KFW 设置中显示为「全局」技能，可正常编辑、复制、启用/禁用；项目 `.kungfu/skills/汉字视频制作` 仍按优先级覆盖全局副本。
- **路径说明同步**：`SKILL.md`、`README.md`、`references/00`、`references/07`、`references/09`、`scripts/README.md`、`templates/README.md`、`templates/full-180s/README.md` 与 Copilot 适配器把“内置只读路径”改为“本地技能目录（`load_skill` 的 `Path:` 字段；生产过程中只读）”；`考据型资料页制作` 仍为内置技能。
- **清单同步**：`VERSION`、`manifest.json` 更新到 1.23.1；`manifest.json` 记录全部文件大小与 SHA-256。

## 1.23.0（交付命名 + 重修只留最终版） — 2026-12-24
- **交付物命名格式（强制）**：主片 `汉字【X】（总结）.mp4`；附属交付物同前缀加后缀：`…_字幕.srt`、`…_封面.jpg`、`…_考据资料页.html`、`…_脚本与事实核查.md`、`…_制作说明.md`。`X` 为汉字；`总结` 取自 `script/script.json` 的 `summary` 字段——由考据结论写的一句 10–25 字、吸引人且有趣的总结（可含逗号、破折号，如「三个狗，一阵风——本义是跑，后来才成了风」），不得含 `\ / : * ? " < > |` 与换行。示例：`汉字【猋】（三个狗，一阵风——本义是跑，后来才成了风）.mp4`。
- **重修只保留最终版**：`deliverables/` 只允许存在当前最终版 6 件（主片、字幕、封面、考据资料页、脚本与事实核查、制作说明；明确启用 H3 开场时可加开场相关件）；任何重修/返修（改字、重录、重渲染、重封装、换封面）完成后，**删除被替换的旧成片、旧封面、旧 SRT、旧文档**，不再「旧版保留不覆盖」。`build/`、`video/frames/`、`audio/`、`logs/` 等中间产物与门禁证据可保留以便复现与审计；`research/` 保留原版与资源目录。
- **新增 `scripts/deliverable_names.py`**：命名单一来源——`base_name(project, char=None)` 读 `script/script.json` 的 `char` + `summary`，返回 `汉字【X】（总结）`；`sanitize_summary()` 去非法字符/换行；`deliverable_path(project, kind)` 返回 6 类最终交付物路径（`main / srt / cover / dossier / factcheck / readme`）。
- **新增 `scripts/finalize_deliverables.py`**：`python -B "<S>/scripts/finalize_deliverables.py" --project "<P>"` → 读 `char`/`summary` → 把 `deliverables/` 的最终交付物按类型重命名为 `汉字【X】（总结）.mp4 / _字幕.srt / _封面.jpg / _考据资料页.html / _脚本与事实核查.md / _制作说明.md` → 删除被替换的旧成片/旧封面/旧 SRT/旧文档等旧版文件 → 写 `logs/deliverables_sha256.txt` 与 `logs/finalize_report.json`；`--dry-run` 只预览；`--keep <glob>` 可保留额外件（如开场件）。缺 `summary` 时先报错提示补写 `script.json`（不猜）。
- **`scripts/make_cover.py`**：默认输出名改为 `deliverables/汉字【X】（总结）_封面.jpg`（读 `script.json` 的 `summary`，缺省回退 `汉字{char}_封面_古字环绕版.jpg` 并提示补 summary）；`--out` 仍可覆盖。
- **SKILL.md / README.md / references / templates**：SKILL.md 顶部新增 v1.23.0 规则块；§0.3、§4 命令索引、§6.5、§6.6、最低交付清单、§8 红线、§9 清单、页脚版本与历史版本同步；`README.md` 顶部要点与页脚版本同步；`references/00`、`01`、`09`、`15`、`templates/full-180s/*`、`templates/openings/guofeng-shadow/checklist.md`、`scripts/README.md` 同步。
- **已落地样例**：《猋》`deliverables/` 重命名为 `汉字【猋】（三个狗，一阵风——本义是跑，后来才成了风）…` 6 件（mp4 / _字幕.srt / _封面.jpg / _考据资料页.html / _脚本与事实核查.md / _制作说明.md），删除旧封面 `汉字猋_封面_古字环绕版.jpg`；`script.json` 增加 `summary` 字段。

## 1.22.0（字幕拼音 + AI 逐句听审） — 2026-12-24
- **字幕拼音（默认必做）**：`scripts/build_srt.py` 新增 `--pinyin`（默认开）/`--no-pinyin`/`--pinyin-map`/`--require-pinyin`。每条 SRT cue 在原文行下追加一行带调拼音（`pypinyin` 逐字注音、标点丢弃、音节空格分隔）；`--pinyin-map` 可做字级/词级覆盖（多音字如 盛→chéng，长词优先）；`--validate --require-pinyin` 校验每条都有拼音行。片头版 SRT 由 `prepend_intro.py` 整体 +10 s，拼音行随原文位移。
- **AI 逐句听审取代人工听审**：`scripts/check_listening_audit.py` 新增 `--mode {ai,human}`，默认 `ai`：AI 用 ASR（`speech_to_text`）对每条口播 cue 逐句听写，`listener=AI听审·DeepSeek-ASR`、`heard_text`=ASR 听写、`human_attestation=AI逐句听审`、`verdict∈{ok,corrected}`，不再要求真人；`--mode human` 保留 v1.20.0 的严格人工门禁（`listener-not-human`/`missing-human-attestation`）。AI 模式新增 `missing-ai-attestation` 错误码；policy 字段记录 `mode`。
- **SKILL.md**：顶部新增 v1.22.0 规则块（覆盖 v1.20.0「必须真人」条款），页脚版本与历史版本同步。
- **依赖**：`pypinyin`（`pip install pypinyin`）。

## 1.21.0（字形严谨性：未见确证就写「未见确证」，禁止借字/借形/拼合摹写） — 2026-12-24
- **起因**：用户追问《坏》时间轴里的「借字·土」「拼合摹写」是否严谨。复盘结论：①「借字」在古文字学里指假借/通假（如秦公簋「壞德」读「褱德」），用它指「借用别的字的字形作展示」有术语歧义；② 借来的字形再标注也容易被看成「目标字在该期已出现」；③ 拼合摹写（土＋不）不是任何出土器物上的本字字形；④ 原 v1.14.0 规则本身允许「借字字形占主视觉」，偏宽松。**用户明确要求：未见确证就直接标注「未见确证」，不要借字、不要借形，严谨最重要。**
- **规则重写（v1.14.0 借字条款全部作废）**：时间轴每站主视觉只能是四种——① 该时期**本字**开放授权真摹写/文字字形；② 本字**未见确证** → `.era-placeholder` 占位卡（大字「未见确证」+ 小字「本片检索所及，未见确证」，卡内不得放任何字形图片）；③ 本字**已见但本片无开放摹写** → `.era-placeholder.seen` 占位卡（「已见·无开放摹写」+ 出处）；④ 楷书/简化字文字字形。构件证据只写文字（不展示构件字形）；**拼合摹写只允许留在考据资料页并标「示意·非原拓·非本字字形」，不得进入成片时间轴/封面**；全片/脚本/封面/制作说明/考据页不得出现「借字」「借形」「借字·X」。
- **`scripts/check_timeline_glyphs.mjs` 更新**：接受 `.era-placeholder`（高度 ≥126px、文字含「未见确证 / 无开放摹写 / 已见」、不得与字形同站、不得含 `<img>`、不得被角标遮挡或裁切）；新增错误码 `borrowed-glyph-forbidden`（卡片文字出现「借字」/「借形」）、`placeholder-and-glyph-conflict`、`placeholder-with-image`、`placeholder-missing-text`、`placeholder height …`。
- **`scripts/make_cover.py` 更新**：`nodes.json` 任一节点带 `borrow` 直接 `SystemExit` 报错；删除借字小标的渲染；`templates/cover/glyph-orbit/cover.template.html` 删除 `.lab .borrow` 样式；`nodes.example.json` 删除 `borrow` 字段并更新注释（未见确证/无开放摹写的阶段直接省略节点）。
- **模板与文档同步**：`templates/glyph_timeline.template.json`（删除 `loan_label`/借字字段，新增 `placeholder`、`placeholder_height_px`、`forbidden` 规则）；`references/14-timeline-glyph-visibility.md` 全文重写（八条硬规则、`.era-placeholder` DOM/CSS 模板、提示词、门禁与验收清单）；`references/15-cover-glyph-orbit.md`（证据边界改为「未见确证省略节点、禁借字/借形/拼合摹写」、删除 `borrow` 字段与借字小标验收，历史「晨」样例标注作废）；`references/13`、`references/12` 同步；`SKILL.md`（顶部新增 v1.21.0 规则块，v1.14.0/v1.15.0 块、工作流第 7 行、§6.6 封面、§9 清单、页脚与历史版本同步）；`README.md`、`scripts/README.md`、`VERSION`、`manifest.json` 同步。
- **自测**（`坏/logs/skill_selftest/glyph_gate/`）：占位卡 + 真摹写 + 文字字形的 6 站样例 → `check_timeline_glyphs.mjs` **PASS**；带「借字·土」的样例 → **FAIL** `borrowed-glyph-forbidden`；占位卡里塞 `<img>` → **FAIL** `placeholder-with-image`；`make_cover.py --nodes`（含 `borrow`）→ 直接报错退出；《坏》当前旧时间轴（借字/拼合摹写）→ **FAIL**（需按新规返修）。

## 1.20.0（严格人工听审门禁：机器预检不能代替人耳） — 2026-12-24
- **起因**：《坏》v1 交付前只做了「多音字表全量扫描 + 词典裁决 + ASR 抽检 + F0 对照」，并如实标注「未逐句人工听审」。补做逐句听审时发现 6 处 ASR/F0 很难自动抓到的整句层面问题：`tts_text` 里的「褱」被 TTS 误读为 xì / gè（c23、c29，ASR 听为「细」「个」）、「从土怀声」被听成「从土还生/环生」（f3、c22）、「这坏什么意思」被听成「这话什么意思」（i2g）、0.8 s 短句「结案。」被误识为「杰儿」（v1）。结论：**ASR 同音字归一与 F0 声调对照只是机器预检/烟雾报警，不能替代真人逐句完整试听。**
- **新增 `scripts/make_listening_workbook.py`**：生成离线单文件 `audio/listening-workbook.html`（内嵌每句音频 data URI、连续播放、逐句勾选「已完整试听」、填 `heard_text` / `polyphone_heard` / `verdict`、勾选「本人亲耳逐句试听」、导出 `listening-audit.csv`；localStorage 自动保存）与 `audio/listening-audit.csv` 骨架（每个口播 cue 一行，默认 `pending`；已有 CSV 默认保留已填内容、只补新 cue，`--force` 才重建；多音字/风险词从 `pronunciation-audit.csv` 自动带入）。
- **新增 `scripts/check_listening_audit.py`（硬门禁，混音/渲染前必须 PASS）**：逐句校验 `audio/listening-audit.csv`：`missing-audit` / `missing-cue` / `duplicate-cue` / `missing-listener` / `listener-not-human`（AI/ASR/auto/脚本/自动/模型/助手/匿名/无 等一律拒绝）/ `missing-human-attestation` / `not-fully-listened` / `missing-listened-at` / `bad-listened-at` / `listened-at-future` / `stale-listening`（听审早于该句音频修改时间＝重录后未复听）/ `missing-heard-text` / `bad-verdict`（仅 `ok` / `corrected`）/ `missing-polyphone-heard` / `corrected-incomplete`（缺 issue/action/retake_file）/ `retake-file-missing` / `missing-relisten` / `relisten-before-retake`。ISO 时间带时区按所给时区、不带时区按本机本地时间解释；`--allow-stale` / `--no-fail` 只供老项目体检、新片不得用；报告写 `logs/listening_audit_check.json`。
- **新增 `templates/voice/listening-audit.template.csv`**：18 列模板（cue_id, speaker, text, tts_text, polyphone_terms, audio_file, listener, listened_at, listened_full, heard_text, polyphone_heard, verdict, issue, action, retake_file, re_listened_at, human_attestation, notes），含 ok 与 corrected 两行示例。
- **同步文档**：`SKILL.md` 顶部新增「v1.20.0 严格人工听审门禁」最高优先级规则块；§0.1 默认表新增「人工听审」行；§1 工作流表第 3 行（产出增加 `listening-audit.csv` / `listening-workbook.html` / `listening_audit_check.json`）与第 6 行（混音前置硬门禁）；§6.2.1 新增「严格人工听审」条；§9 清单新增一条；页脚版本 1.20.0 与历史版本。`references/16-polyphone-pronunciation-gate.md` 新增 §6（R8 三条必须、R9 机器预检≠人工听审、R10 工作台与命令/错误码、R11 实测样例）并补检查清单。`scripts/README.md` 新增 2 行；`templates/voice/README.md` 新增模板行与流程第 4 步；`README.md` 同步；`VERSION`、`manifest.json` 同步。
- **实测（《坏》62 条 cue，`坏/logs/skill_selftest/`）**：工作台生成 62 行 `pending`、62 段音频内嵌、44 句带多音字/风险词；骨架送门禁 FAIL（416 errors，7 类错误码）；伪造 `listener=AI助手` FAIL（`listener-not-human`）；听审时间早于音频修改时间 FAIL（`stale-listening`）；`corrected` 行复听早于重录文件 FAIL（`relisten-before-retake`）；有效真人样本（62 行 ok + 1 行 corrected 且复听晚于重录文件）PASS（`ok:true`、`errors:0`、`audited_ok:62`）。`py_compile` 与 `--help` 通过。

## 1.19.2（渲染入口硬规则：禁用旧项目副本） — 2026-12-23
- **KFW 实测根因**：运行《虎》时 KFW 实际执行的是旧项目本地副本 `虎/enhanced/scripts/render_frames.mjs`（mtime 2026-12-21，单 worker，无 `--force_high_performance_gpu`），不是本 skill 的 `render_html_frames.mjs`；CDP 实测其 Chrome WebGL adapter 为 `ANGLE (Intel, Intel(R) Graphics ...)`，RTX 5080 显存 13MiB / 利用率 0%。所以本次优化渲染器根本没有被调用。
- **SKILL.md 新增「渲染入口硬规则」**：必须调用 `<S>/scripts/render_html_frames.mjs`（v1.18.0+）并传 `--report`；禁止调用/复制项目里旧的 `render_frames.mjs` 副本；命令里若出现 `node <汉字>/.../render_frames.mjs` 就立即停用改走 skill 入口。检查报告 `finalAdapters` 应含 `NVIDIA ... RTX 5080`。README 同步提示；未修改 KFW 或项目内旧脚本。
- **验证**：在 D:\汉字\虎\enhanced 的正在运行 Node 进程命令行、Chrome 启动参数（无 GPU 强制 flag）与 CDP WebGL adapter 三方确认；manifest 哈希校验通过。

## 1.19.1（澄清：KFW 默认即 Flash Max） — 2026-12-23
- 用户确认：**KFW 默认模型已是 DeepSeek Flash（`deepseek-flash`），默认思考强度是 `max`**，不需要每次手动切换。
- 修正 `SKILL.md` 顶部模型硬规则、默认表、最小示例与 `README.md`：**直接沿用 KFW 默认 Flash Max**，不得切到 DeepSeek V4 Pro、任何 Pro 阶段或 Auto（Auto 的规划器固定用 Pro，即使执行阶段显示 Flash 也已调用过 Pro）；只有当前会话实际显示/使用了 Pro 或 Auto 时，才停止并提醒用户切回默认的 DeepSeek Flash（Max）。规则范围仍仅为主 LLM，不改变 TTS、ASR、图像/视频或脚本。`VERSION`、`manifest.json` 同步。

## 1.19.0（KFW 模型硬规则：全用 DeepSeek Flash Max，不用 Pro） — 2026-12-23
- **用户要求（已确认只改 skill 文案，不动 KFW 程序/配置）**：在 KFW 中执行「汉字视频制作」时全程只使用 **DeepSeek Flash**（模型 ID `deepseek-flash`）+ 思考强度 **max**（`reasoning_effort=max`），**不得使用 DeepSeek V4 Pro（`deepseek-v4-pro`）、任何 Pro 阶段或 `Auto`**。KFW 的 Auto 固定用 Pro 做规划器，因此即使执行阶段选了 Flash 也已经调用过 Pro，本 skill 禁止 Auto。
- **skill 同步**：`SKILL.md` 顶部新增最高优先级「KFW 模型硬规则」、§0.1 默认表新增「KFW 主模型」行、最小示例遵循默认 `DeepSeek Flash`、思考强度 `Max`；若会话已在 Auto/Pro 中启动，立即停止推进并提醒用户切换，不调用 `route_model` 升级到 Pro。`README.md` 顶部与页脚同步。（1.19.1 进一步确认 KFW 默认即 Flash Max，无需手动切换。）
- **范围**：只约束驱动本 skill 的主 LLM（规划/考据/研究/写稿/代码/QA/总结全部步骤）；不改变 DeepSeek TTS `stella` 旁白、ASR、可选图像/视频模型或脚本配置。KFW 默认已符合 Flash Max，无需手动切换；仅会话被切到 Auto/Pro 时提醒切回默认。
- **未改代码**：`scripts/`、KFW 源码/配置均未改。验证：`SKILL.md`/`README.md` 文本检查通过（含 `deepseek-flash`、`reasoning_effort=max`、禁止 Pro/Auto），`manifest.json` 哈希校验通过。

## 1.18.0（默认 4 worker 并行 + RTX 5080 自动回退） — 2026-12-23
- **默认进程级并行**：重写 `scripts/render_html_frames.mjs`。每次渲染默认启动 **4 个独立 Node + Chrome worker 进程**（不是线程），各自独立端口与 `.runtime` Chrome profile，按帧号均衡分段；不共享帧状态。成功帧先写入本次运行的 staging，全部校验通过后才统一提交到 `--out`；失败时旧成片帧保持不变。
- **默认优先 RTX 5080，失败自动分层自愈**：worker 以 `--force_high_performance_gpu` 启动 Chrome 并探测实际 WebGL adapter，必须是 NVIDIA。出错只补缺失帧：`nvidia ×4（标准 flags）→ nvidia ×2 → nvidia ×1 + --use-angle=d3d11 --ignore-gpu-blocklist → 默认 Chrome（本机 Intel）×4 → ×2 → ×1`。若 NVIDIA 在初始化阶段确认不可用（未选中 NVIDIA 或 GPU 初始化失败），跳过余下 NVIDIA 策略直接回退。每个 worker 默认 30 分钟超时（`--worker-timeout-ms`），超时杀进程树。`--gpu auto|nvidia|intel`（默认 `auto`；`nvidia` 不切 Intel；`intel` 强制默认 Chrome 适配器）。
- **每次尝试写报告**：`--report FILE`（默认 `<out>/../.runtime/render-report-<timestamp>-<pid>.json`），记录 status、queueWaitMs、每次策略/并发/flags、各 worker 的 adapter、退出码、错误码、耗时、缺失帧、fallbackUsed。成功输出最终 `status:"ok"`、`framesCompleted`、`framesWrittenToOutput`；失败输出 `status:"failed"` 与 `missingFrames`。
- **全局 16 worker 上限**：所有 `render_html_frames.mjs` 调用共享跨进程 slot 状态（默认 `%TEMP%/hanzi-render-slots-v1/`），最多同时 16 个活跃 worker；超出自动排队，有 worker 释放后自动继续。默认每任务 4 个：可同时跑 4 个视频 ×4=16；第 5 个自动排队。`--workers` 不允许超过 16；卡死的持有者 PID 退出后由下一个进程清理。`HANZI_RENDER_GLOBAL_MAX` / `HANZI_RENDER_SLOT_DIR` 仅用于隔离测试。
- **画质取舍（已确认）**：默认强制 5080 的 Canvas 渲染与默认 Intel 路径/不同 worker 之间可能有极小抗锯齿差异（实测同一块 5080 不同 worker 最大 6/255，每帧约几十至 248 个像素；完整帧与 1:1 裁图肉眼看不出）。默认接受这种速度优先差异；不将逐字节 hash 作为默认 5080 模式的验收条件。需要严格一致时显式 `--gpu intel`（本机默认 Chrome 路径在 1/2/4 worker 间实测 240 帧逐字节一致；更高并发未做字节一致性验证）。
- **兼容性**：保留原 `--html --out --fps --start --frames/--duration --hook --ready --format --quality --transparent --width --height --chrome --prefix`；`--port`/`--profile-dir` 仅允许与 `--workers 1` 联用；检查脚本 `check_*`、`cdp.mjs`、模板 VFX 渲染器不改。只改全局 skill；不改任何已生产项目或旧成片。云端 MiniMax H3/TTS 并发不受此上限影响。
- **验证**：`node --check` 与 `--help` 通过；skill 起跑台 24 帧默认自动路径：attempt1 `nvidia x4` 选中 `ANGLE (NVIDIA, NVIDIA GeForce RTX 5080...)`，24/24 成功、2.4s；全局上限隔离测试（上限4、3个任务×2 worker）：观测峰值4、第3个排队2747ms、全部18/18成功、最终 slots 清空；模拟 NVIDIA 不可用：`nvidia x4` 报 `gpu-adapter-not-nvidia` 后跳过余下 NVIDIA 策略，`intel x4` 成功12/12，`fallbackUsed:true`；模拟一个 worker 瞬时失败：attempt1 验证11/12，attempt2 `nvidia x2` 实际1 worker补渲1帧，12/12成功；以上均在临时目录，旧成片未动。额外验证：超时隔离测试（`--workers 1 --gpu nvidia --frames 1 --worker-timeout-ms 3000` + 临时副本注入 hang）两次尝试均 `timedOut:true`/`errorCode:"timeout"`，exit1、`framesWrittenToOutput:0`、无残留 Chrome/槽位；真实《中》stage 40 帧（2700–2739）默认4worker 5080一次成功40/40、2.8s；`--gpu intel --workers 1 --duration 0.2` 兼容选项6/6成功。

## 1.17.0（笔顺字形门禁：防「倒字 / 空心笔画」） — 2026-12-23
- **起因**：汉字「宸」成片「身份档案」场笔顺卡片，字形上下颠倒且笔画空心。复盘两个根因：① Makemeahanzi `strokes`/`medians` 是 **y 向上**，画进 y 向下的 SVG 时漏了翻转（研究页主图翻了，单笔放大卡片漏了；成片 stage 照抄 path 数据没抄 transform）；② CSS `#stroke-svg path{fill:none;stroke:#0c2725;stroke-width:54}` 用粗描边“描”轮廓 → 空心字；`stroke-dashoffset` 还直接作用在轮廓 path 上。旧门禁只查布局矩形，不查字形方向/填充方式。返修记录见 `宸/deliverables/制作说明.md §十`。
- **新增 `templates/stroke-writer/`（实心笔顺组件）**：`stroke-writer.js`（IIFE，`HanziStrokeWriter.mount(svg, data, {start, step})` → `writer.setTime(t)` 返回 `{done,total}`；强制 `transform="scale(1,-1) translate(0,-900)"` 翻转、实心轮廓 `fill`、median 粗线遮罩逐笔书写、写完移除 mask；自动按轮廓到中线最大距离计算逐笔遮罩宽度）、`stroke-writer.css`、`demo.html`、`README.md`。用「宸」数据实测渲染正确（方向/实心/完整）。
- **新增 `scripts/check_stroke_glyph.mjs`（硬门禁，全量渲染前）**：真实 headless 渲染截图 vs 正确翻转+实心参考掩码算 IoU（另算未翻转参考 IoU 抓倒字、墨迹覆盖率抓空心），并检查 DOM 每条 stroke 的 `fill` 非 `none`/透明；错误码 `glyph-flipped` / `hollow-fill-none` / `glyph-hollow-suspect` / `glyph-iou-low` / `stroke-paths-missing`；`--time` 传笔顺写完后的时刻；退出码 1 阻断。
- **修同类隐患**：`scripts/make_stroke_sheet.py` 单笔放大卡片补 y 翻转（主图原本有）；`scripts/hanzi_strokes.py` 输出 JSON 增加 `coord_system` 字段与 docstring 坐标警告。
- **新增 `references/17-stroke-glyph-gate.md`**：复盘、R1–R6 硬规则、正确写法、门禁用法与实测基准（修正后 iou 0.9633 / flipped_iou 0.142；去翻转 → flipped_iou 0.9669 报 `glyph-flipped`；恢复 fill:none → 报 `hollow-fill-none`）、易错清单。
- **同步**：`SKILL.md`（顶部 v1.17.0 硬规则块、工作流表第 4 行、§2 硬规则第 15 条、命令索引 2 行、读取地图 1 行、§6.1 笔顺字形门禁与执行顺序、§9 清单 1 条、页脚 1.17.0）；`references/07` SVG 字形段、`references/08` 坐标变换段、`references/02` 第 5 步、`references/11` 常见技术问题 1 行；`templates/full-180s/QA-checklist.md` 1 条；`scripts/README.md` 3 处；`README.md` 4 处；`VERSION`、`manifest.json`。
- **验证**：`node --check` 通过；`check_stroke_glyph.mjs` 在 宸 stage（t=30s）→ PASS（strokes=10 matched=10 iou=0.9633 flipped_iou=0.142 coverage=1.0381）；负向自测（`宸/logs/stroke_gate_selftest/`）→ 颠倒 exit 1 `glyph-flipped`、空心 exit 1 `hollow-fill-none`，`SELFTEST PASS`；`templates/stroke-writer/demo` 用宸数据渲染 t=30s 复核方向正确/实心/完整。

## 1.16.0（多音字读音门禁：防「盛」类漏检） — 2026-12-24
- **起因**：《医》v1.0 已做「多音字逐句审核」，仍把《说文》「盛弓弩矢器也」的 **盛（chéng，盛放、容纳）** 读成 shèng。复盘 5 个失效点：① 风险词表靠手写正则，漏字；② 只扫 `tts_text`，同音字改写后风险词被洗掉；③ 把 ASR「音近对应」当读对（ASR 写出「圣」= shèng 正是错读铁证）；④ 没有声调级证据（ASR 分不出 chéng/shèng）；⑤ 画面无注音。v1.1 已按此返修（`医/deliverables/制作说明.md §14`）。
- **新增 `scripts/check_polyphone_audit.py`（硬门禁）**：内置 189 字常用多音字表，同时扫每个口播 cue 的 `text` 与 `tts_text`；每个命中都必须在 `audio/pronunciation-audit.csv` 裁决（`expected_reading_here`+依据+`ok/corrected`），未覆盖即 `uncovered-polyphone` 退出码 1；检查 `bad-status` / `missing-expected-reading` / `asr-only-evidence`（ASR+「音近/判为读对」且无声调证据）；`--skeleton` 生成待裁决 CSV 骨架；虚词（的/了/着/过/们/语气词）只警告，**得/地/只/还/都/为/中/看/作/语/数/说/读/解/盛 等必须逐条裁决**；报告写 `logs/polyphone_audit_check.json`。
- **新增 `scripts/check_tone.py`（F0 声调对照）**：自相关基频轮廓，判 rising（阳平，含语流低起后升 `dip-rise`）/ falling（去声）/ dip（上声）/ flat（阴平）；`--expect` 断言、`--compare old new` 对照改写前后、`--json` 落盘。实测：`承` 96→139 Hz rising vs 旧 `盛` 134→100 Hz falling；`成` 239→211→239 Hz dip-rise vs `盛` 308→239 Hz falling。
- **新增 `references/16-polyphone-pronunciation-gate.md`**：复盘表 + R1–R7 硬规则（全量扫描 / 逐条裁决 / ASR 只作烟雾报警器 / F0 对照 / 同音字改写规则：不造默认读另一音的常用词（盛装 shèngzhuāng → 成装）/ 画面注音（字幕「盛（chéng）」+ 引文卡注音行）/ 返修闭环）+ 命令速查 + 易错多音字表 + 检查清单。
- **同步**：`SKILL.md`（顶部 v1.16.0 硬规则块、§6.2.1 扩写、命令索引 2 行、读取地图 1 行、§9 清单条目、页脚 1.16.0）；`references/01-workflow.md` P4 Audio Gate；`references/06-voice-and-audio.md §1.1`；`templates/voice/pronunciation-audit.template.csv` 新增 `f0_evidence` 列与「盛」正反例；`scripts/README.md` 2 行；`README.md` 2 处；`VERSION`、`manifest.json`。
- **验证**：`check_polyphone_audit.py --project 医` → hits=91 / uncovered=29（旧手写正则漏掉的 29 个命中全部被拦）；`check_tone.py --compare` 医 m01 旧措辞 vs 新录音 → old=falling / new=rising；`check_tone.py h08 --expect rising` PASS；两脚本 `--help` 与 `python -m py_compile` 通过。

## 1.15.0（古字环绕版封面，替换旧封面） — 2026-12-23
- **封面成为独立必做阶段**：成片 `qa_video.py` 通过后、`stage=delivered` 之前，产出 `deliverables/<片名>_封面_古字环绕版.jpg`（1920×1080、JPEG ≤600 KB）；**不再用成片抽帧当封面**，旧 `<片名>_封面.jpg` 保留不覆盖。工作流表由七阶段改为八阶段（新增“7. 封面”，原 QA 与交付改为“8”）。
- **版式硬规则**：中心 = 醒目的现代规范汉字（约 420 px 金色渐变 + 暗色投影，top≈514）；周围 6–8 个节点环绕该字的古字前身（甲骨/金文/简帛/小篆/正篆/异体/繁体形态；米色圆章 168 px + 金环 + 主标签 27 px + 副标签 20 px `#ffeccb`；借字标红「借字」；传承字没有独立繁体对子时不编造繁体，用正篆/异体/前身字，如 晨→曟、䢅）；左上官方分层 logo；右上标题；底部字形演变链。
- **背景（附件同风格「黑底暖光甲骨」）**：有 MiniMax key 时默认自动调用一次 `minimax_image.py --endpoint edits`（`MiniMax-H3-Image`，2720×1536，n=1）以本片真实甲骨照片为参考重制（实测 15.2 s / total_tokens 14330 / 约 US$0.034）；无 key 或用户已给附件原图则 `--bg` 直接用已有开放素材/附件原图；AI 编辑生成必须披露，不冒充文物照片。
- **新增文件**：`references/15-cover-glyph-orbit.md`（规范+操作+验收+晨实战样例）、`templates/cover/glyph-orbit/`（`cover.template.html`、`prompt_bg.txt`、`nodes.example.json`、`README.md`）、`scripts/make_cover.py`（一键：MiniMax 背景 → 填模板 → 无头 Chrome 截图 → JPEG → `logs/cover_report.json`）。
- **SKILL.md 同步**：顶部 v1.15.0 优先说明、工作流表新行、交付树（新增 `cover/`、`assets/cover/`）、最低交付清单、快速命令索引、读取地图、§6.6 封面规则、§7 费用（封面背景约 US$0.03 属预算内默认允许）、§9 检查清单新增 v1.15 条目、页脚版本；`references/00`、`templates/full-180s/QA-checklist.md`、`templates/full-180s/README.md`、`templates/openings/guofeng-shadow/checklist.md`、`scripts/README.md` 同步“封面”表述。

## 1.14.0（时间轴字形可见性） — 2026-12-22
- **时间轴主视觉改为大号字形**：新增 `references/14-timeline-glyph-visibility.md`，明确六站卡片不得用甲骨/青铜器/书页照片占主位；单字字形高度 140–160px，双字每字 100–120px、主字 135–150px，统一 `object-fit:contain`，禁止 `object-fit:cover` 裁切。
- **古文字来源与借字标注**：甲骨/金文/小篆优先用 Wikimedia Commons ACC 公有领域字形并登记 `research/visual-sources/glyph-sources.json`；楷书/简化字用矢量轮廓；本字未见确证时必须标「借字·X」「本字未见确证」，不得用现代字体冒充古文字。
- **新增自动门禁脚本**：`scripts/check_timeline_glyphs.mjs` 检查 `.era` 卡片字形加载、尺寸、裁切与角标遮挡；渲染前必须与 `check_stage_layout.mjs` 一起 PASS，并抽六站帧 1:1 复核。
- **重渲染与交付**：只重渲染受影响帧时必须覆盖整个时间轴场景帧段；重封装另存修正版，不覆盖旧成片；制作说明记录字形来源、尺寸、QA 与旧版保留。
- 更新 `templates/glyph_timeline.template.json` 增加 `glyph_rules`、`glyph`、`glyph_asset`、`glyph_badge` 字段；`SKILL.md`、`references/12`、`references/13` 同步加入硬规则与提示词。

## 1.13.0（全局用户版） — 2026-12-22
- **全片新Logo**：修正“旧母片+新插叙”logo不一致。要求复用旧母版时回旧stage把旧 `.brand .seal/.bname` 文本换成官方 `logo_zhizhen_base.png + logo_zhizhen_lens.png + logo-motion.js`，重渲染全部母片帧；交付抽帧核全片左上角。陈v7已重渲染原5400帧，片头/原片/新插叙/片尾全用新动态logo。
- **自然互动**：不重复前文已答事实；互动只在无对错偏好/预测/尚未揭晓的真疑问；每段有承接/交回；3.5–4.5min只放3–5段。删掉陈v6生硬的“双耳旁是什么/淮阳是哪儿”两个复读问答和开场强行提问；保留3次投票→改为1次时间轴小考+片尾评论小纸条+2处三连梗，改用自然语气与上下文回指。
- **汉字前世时间轴**：新增`references/13-natural-bridges-and-timeline.md`、`templates/glyph_timeline.template.json`。朝代分期：商晚期甲骨（约前1250—前1046；只称東早期字形，不硬说陳已见）、商周—战国金文（约前11世纪—前221；陳从阜从東）、秦—西汉初小篆、西汉—魏晋隶书（隶变收阜旁为阝）、魏晋—今楷书、1956简化（東→东/陳→陈，2013规范0914）；图文/口播/来源分离实物与摹写、通说与证据边界。
## 1.12.0（全局用户版） — 2026-12-22
- **时长与丰富度默认升级**：成片由固定180s/190s改为按内容3.5–4.5分钟（210–270s，含10s片头），不硬凑3分钟；3–5分钟可接受。新增 `references/12-rich-visuals-audience.md`：先网上采≥6–10张公版/开放授权真实高清素材（至少3张真实文物/实景/手稿/古地图），逐项登记授权/署名/哈希；真实素材须以推近扫描/视差/旧书页/地图定位等动态出现，并加更多原创图形动画。素材缺口且已有有效MiniMax key时，默认US$2/片内可自动用便宜图像或TTS补，不自动用昂贵H3；无key/失败不阻塞；AI图必须标示意，不得冒充真实文物。
- **多角色声线**：总声线3–4（Stella主旁白+阿查活泼提问+字灵小陈吐槽+老馆长沉稳引文）；配角分布间隔≤25–35s、字幕带speaker、`voice-casting.json`记录provider/voice_id；本次陈样例因无MiniMax key用Edge TTS三种神经声线，保留原DeepSeek Stella主旁白。
- **互动与三连**：每45–75s一个线性预录互动（投票/预测/抢答，A/B/C选项、2–3秒倒计时，随后揭晓或下段揭晓）；全片1–2次幽默但不尬的三连提醒，明确“点赞、评论、加关注”，用本片知识梗（如陈字三副马甲）。
- 新增 `scripts/check_visual_sources.py`、`templates/visual_sources.template.json`；SKILL 顶部覆盖旧默认，§9新增丰富度检查项。样例：《陈》v6互动增强版 = 原190s完整保留 + 6段角色插叙79.5s = 269.5s/8085帧；3个新声线、6个开放素材（5个入片）、3次投票抢答、2处三连梗；QA见陈项目。
## 1.11.0（全局用户版） — 2026-12-22
- **固定品牌片头自动前贴**：内置源复制到全局 `~/.kungfu/skills/汉字视频制作`；加入用户提供的 `assets/intro/开头_去水印.mp4`（10.048s / 1920×1080 / 24fps / HEVC10bit / 自带32k立体声音轨）。新增 `scripts/prepend_intro.py`：规范化成10.000s/300帧/30fps/H.264 High yuv420p；视频流 `-c copy` 无损拼完整180s主片（总190.000s/5700帧/8章）；保留片头原声并+6dB，主片音频整体后移10s，交界0.25s J-cut 淡入淡出；SRT与FFMETADATA整体+10000ms并加片头章节；输出报告含哈希/帧数/总时长。
- SKILL/README/ref09 改为 v1.11.0 默认交付：190s 片头版、8章、字幕+10s；主片180s母版保留；主片内部HUD计时不改。内置旧版源（v1.10.0）保留分发，用户状态 `builtin:汉字视频制作` 停用，全局版生效。

## 1.10.0 — 2026-12-22
- **左上角 logo 变为克制的定时动效**：官方 logo 拆为透明底层 `logo_zhizhen_base.png`（原放大镜已从底图移除并修补被遮区域）与放大镜透明层 `logo_zhizhen_lens.png`；新增 `templates/full-180s/stage/logo-motion.js`，由 `window.setTime(t)` 确定性驱动——每 **7.0 秒**轻摆一次，每次 **1.8 秒**，从 2.0s 首次：0→+8°→−6°→+2.5°→0，镜片亮度 1→1.18→1 并带 3px 微金光；其余时间静止。无 CSS animation/rAF/setInterval，逐帧渲染可复现。
- 起跑台 `index.html` 改 `#brand-lockup`（底图 + `#brand-lens`），`style.css` 设 350×76、镜片旋转中心；`film.js` 在 `setTime(t)` 调用 `applyBrandLogoMotion(t)`；静态 `logo_zhizhen.png` 保留作后备；实例只更新模板，未重渲染已交付的《陈》。文档/测试同步（PNG 分层哈希、透明通道、模板引用、Node 驱动 pose 回归）。

## 1.9.0 — 2026-12-22
- **左上角品牌 logo 替换为附件官方图**：从用户提供的「字侦探事务所」logo（含红底放大镜「字」章＋金色字标）抠出透明前景，去掉深蓝底及右下角“AI生成”水印，输出 1200×261 透明 PNG `assets/brand/logo_zhizhen.png`（与 `templates/full-180s/stage/assets/brand/logo_zhizhen.png` 同一文件）。
- 起跑台 `templates/full-180s/stage/index.html` 的旧 CSS 字章+文字 `#seal` 品牌位改为 `<img id="brand-logo" src="assets/brand/logo_zhizhen.png">`，`style.css` 设置左上 `left:58px;top:12px`、logo 高 76px、深色半透明品牌胶囊与分隔副题，亮/暗场都清晰不遮正文；SKILL/README/参考文档说明如何复制与禁止模型重画。
- 测试新增加 logo 资源存在性/透明度/哈希一致/模板引用检查；旧列表仍保留历史文件。

## 1.8.0 — 2026-12-22
- **二次试听反馈：配乐还是太大、效果音太小**。默认配乐预混 RMS 从 0.034 再降到 **0.020（0.018–0.022）**、旁白 ducking 从 −7 深化到 **−9 dB（−8~−10）**，旁白下有效配乐 RMS 约 **0.008–0.014**（陈 v4 实测 **0.0113**，较 v3 的 0.0211 再降约 5.4 dB，较早期 v2 的 0.0445 降约 12 dB，比旁白活跃 RMS 0.13 低约 21 dB）。**SFX 总线乘数从 0.95 提到 2.8（约 +9.4 dB）**，新增可配置 `sfx_gain`，要求逐项确认提示音/翻纸/盖章/木槌在旁白下清楚可闻但不刺耳、不盖人声（陈 v4 有效 SFX RMS 0.0074）。
- 同步更新 `SKILL.md` §6.2.2/P6/检查清单、`references/01/04/06/11`、`templates/voice/mix_template.py`（默认 `rms=.020, duck_db=9.0, sfx_gain=2.8`）、`mix_config.template.json`、QA 清单与文档；测试断言更新。
- 《陈》v4 平衡重混：复用 v3.1 全部 5400 帧（布局门禁 PASS 保留），只重混音频/重封装；当前成片 79,239,279 B，`qa_video.py`: 180.000 s / 5400 帧 / 7 章 / −14.5 LUFS / TP −0.9 dBFS（在 ≤−0.7 实测容差内）/ LRA 2.2 / 解码错误 0。v3.1 旧混音成片归档 `archive/20261222_v3.1_layoutfix_oldmix/`。

## 1.7.0 — 2026-12-21
- **新增全量渲染前自动布局门禁 `scripts/check_stage_layout.mjs`**：在真实 headless Chrome 中读取 computed style + 文字节点 Range 矩形，自动抓两类高危缺陷——CSS 后写规则覆盖 `.abs{position:absolute}`（如 `.quote{position:relative}` 致引文卡被推下并与下方拼音/解释叠字）、inline `left/top` 落在 `position:static` 元素上（如高亮金框缺绝对定位而不套当前激活卡）。另含正文矩形重叠、声明式 `box` 坐标/宽高、`align` 高亮框与激活卡中心/大小对齐、`visible` 必显，并保存关键帧截图与 JSON 报告；`errors` 非空退出码 1，**硬阻断全量渲染**。
- 文档/流程更新：`SKILL.md` 阶段 4 与硬规则 14、§6.1 门禁与执行顺序、QA 清单；`references/07` §7 完整用法与 `stage_checks.json` schema；`references/11` 两类根因与排查；新增 `templates/full-180s/stage_checks.template.json`。规则要求门禁→全量渲染→编码/封装→`qa_video.py`，修复后必须重渲染全片并重跑 QA，不靠人工看截图。
- 回归测试：`tests/test_hanzi_parallel.py` 新增故障夹具（`.abs` 被覆盖、static 高亮框、正文叠字）被门禁拒绝并返回对应错误码；修复后的夹具通过；真实双汉字并发渲染仍通过。
- 《陈》项目按截图修复：`style.css` 将 `.quote` 的 relative 限定到 `:not(.abs)`，`film.js` 给高亮框加 `abs` 与 `data-card-index`/`data-glow-index`，给 c35 引文/提问加 `data-role`；`script/stage_checks.json` 锁定 c35 引文卡 `(120,230,1680)`、读音提问 `(120,540,1680)` 与 v3/v4/v5 金框对齐。旧版 v3 原片/音轨/脚本归档；全量重渲染 5400 帧、重编、封装、重跑 QA 与布局门禁。

## 1.6.1 — 2026-12-21
- **按试听反馈柔化古筝并压低配乐（解决盖过主旁白）**：`guzheng()` 默认 `bright` 降至 0.48，拨片/指甲 Attack 瞬态降低约 4–5 dB；`music_starter.py` 降低弹奏力度、改用 6000 Hz 柔化低通；`templates/voice/mix_template.py` 默认 `rms=.034`、`duck_db=7.0`（旧 `.058/3.4`）。
- **混音硬规则更新**：古筝配乐先归一到 RMS **0.030–0.036（默认 0.034）**，旁白出现时 **ducking −6~−8 dB（默认 −7 dB）**，有效配乐 RMS 约 **0.016–0.026**，远低于旁白活跃 RMS 0.13；音量大/硬时继续降密度、`bright` 或 premix，宁轻勿抢。`templates/full-180s/timeline.template.json` 的 `voice_duck_music_db` 同步为 7.0。
- **可选名曲段**：可在留白段嵌入公版传统古筝名曲短动机（如《渔舟唱晚》慢板主题、《高山流水》式流水刮奏），重新配器、放慢轻弹并注明来源；不整段照搬，不使用受版权保护的现代改编或任何现成录音/采样。默认无旁白的密集处不强行塞名曲。
- 《陈》v3 柔化重混：`make_music_guzheng_soft.py` 将古筝/箫/笛整体力度压低、和弦分解减半、低通 6400→5500Hz并嵌入《渔舟唱晚》主题（131.1–146.0 s）；`mix_audio.py` premix `.034`、duck `−7 dB`，有效配乐 RMS **0.0211**（v2 为 0.0445，约降 6.5 dB），最终 QA：−14.5 LUFS / TP −1.0 / LRA 2.2 / 7章 / 5400帧 / 0错误。v2 完整归档 `D:\汉字\陈\archive\20261221_v2_guzheng_lead\`。

## 1.6.0 — 2026-12-21
- **默认配乐改为：好听有韵味的古筝主奏，箫/笛只少量点缀**。古筝承担可记忆的五声旋律、滚奏/分解和弦、刮奏、按音上/下滑音、吟揉颤音与句尾泛音；箫回低声气声、笛作少量清亮短句。明确不再默认使用鼓点、钟琴、沙锤、木鱼、暖 pad、噪声 riser 等把古筝盖成铺底的编曲。
- `scripts/synth_instruments.py` 新增原创合成音色 `guzheng()`（模态拨弦 + 拨片噪声 + 滑音/颤音/泛音）、`xiao()`、`dizi()`（气声吹管，无采样）；`templates/voice/music_starter.py` 改写为 15 s 古筝主奏起手式《弦上·清韵》（F 宫五声，`--out` 必填，保留旧 `pluck/glock/...` 供特殊用途）。
- 同步更新 `SKILL.md` 描述/默认值/P6 Gate/§6.2.2/QA 清单、`references/01/04/06/11`、模板、README 与测试；默认混音仍按古筝让位旁白（有效 RMS 约 0.035–0.055，duck −3~−4 dB）。

## 1.5.0 — 2026-12-21
- **单字入口成为唯一必需输入**：用户只发一个汉字（如「医」）即自动开工，不再先问 MiniMax Key、Brief、风格、受众或等人工确认；默认 180 s、神秘·有趣·严谨、DeepSeek TTS `stella`、温润国风配乐，可选 MiniMax/H3 片头默认关闭（仅用户明确要求且有有效区域凭据时启用）。Gate 改为自动自检并继续，只有真正外部阻塞才报告。
- **自动调取 `考据型资料页制作` 并固定交接**：先 `load_skill(name="考据型资料页制作")`，全部采集/页面/验证落入 `W/<汉字>/research/`：`evidence-page/index.html`＋`assets/`、真离线单文件 `evidence-dossier.html`、`fact-ledger.json`、`claims.csv`、`sources.csv`、`character-dossier.md`、`validation.md`；随后在同一 `<汉字>/` 继续视频，新增 `references/00-single-input-and-parallel.md` 与 `scripts/hanzi_project.py`（幂等初始化、状态/阶段、交接清单）。
- **并行安全落地**：每个汉字独占 `W/<汉字>/` 项目目录与状态；`render_html_frames.mjs`/`cdp.mjs` 改为自动空闲 CDP 端口 + 每次唯一 Chrome profile（放本字 `.runtime/` 并清理），VFX 模板同步；笔画缓存默认落本字 `research/stroke-study/cache`。KFW 侧把文件变更捕获改为 `ContextVar` 隔离，`visual_test` 每次独立输出目录并新增 `output_dir` 指向本字 `logs/`。
- 同步更新 `SKILL.md`、KFW 内置 `考据型资料页制作` 调用约定、参考/模板/适配器/README 与并发回归测试。

## 1.4.0 — 2026-12-21
- **整体风格定为“神秘、有趣、严谨”**：全片默认以“字侦探事务所 / 午夜档案”式悬疑档案感统筹标题、冷开场、线索节奏、配色、旁白与配乐；每 20–30 秒加入可视化谜题、反差、小问或轻巧转场带来趣味；以可追溯证据、引文出处/版本、字形层次与不确定性限定词守住严谨底线。
- 明确风格边界：神秘≠装神弄鬼/恐怖/伪造未解之谜；有趣≠低俗/无关卖萌/牺牲事实；严谨≠堆术语。三者冲突时以真实准确为底线，审稿必问“够神秘吗？够有趣吗？经得起查吗？”。
- 同步更新 `SKILL.md` 的 §0.2、七阶段工作流、交付清单与示例提示词，以及 `references/01`、`03`、`06`、`07`、脚本/分镜/时间轴/声音模板、README 与 QA 清单；默认视觉色板与温润国风 BGM 的方向保持一致。

## 1.3.0 — 2026-12-21
- **多音字逐句审核 + 自动纠正**：新增强制流程与 `templates/voice/pronunciation-audit.template.csv`；合成前按语境/词典/专名依据标出预期读音，合成后逐句听审（ASR 仅辅助，不能以同字转写代替听审）；发现错读立即自动改写 TTS 文本（无歧义同义表达/补语境/拆句）并只重录失败句，最多 3 次，复核为 `ok/corrected` 才可进入成片；字幕保原字。同步更新 `SKILL.md`、`references/01`、`03`、`06`、`11`、QA 清单、配音模板与主流程。
- **默认背景音乐改为温润国风器乐**：古筝/琵琶感柔拨弦、箫笛柔长音、暖 pad、木鱼轻鼓；明确避免高音铃铛堆叠、过亮拨弦、尖啸噪声与连续重击，舒服、不刺耳、不抢旁白；配乐层 RMS 默认降至约 0.035–0.055，旁白时压低 3–4 dB；要求试听 2–3 个候选并完整复听成片。
- `templates/voice/music_starter.py` 默认编曲调柔：降低拨弦亮度与高八度铃音/重击密度和增益，并增加默认高频柔化处理；`README.md`、配音/混音模板与故障排查同步更新。

## 1.2.0 — 2026-12-21
- 更换主旁白默认声线：**主要声音改为 DeepSeek TTS `stella` 女声**（KFW `text_to_speech`，`voice_id: "stella"`；独立环境用 DeepSeek `/v1/tools/tts`），不再默认 MiniMax `Chinese (Mandarin)_Radio_Host` 男声。`tide` 是男声，只在明确需要引文/男声角色时用；MiniMax TTS 仅作为用户提供 key 时的可选额外声线。
- 同步更新 `SKILL.md`、`README.md`、配音与故障排查参考、国风片头/正片/配音模板、声线示例及 `minimax_tts.py` 的可选默认女声；历史 V6 案例明确标注为 Radio_Host 男声的历史记录，非当前默认。
- 按 DeepSeek TTS 能力修正对齐指引：不支持 speed/pitch/emotion 或 `<#…#>` 停顿标记，不返回逐字时间戳；主路径逐句合成并按实测时长对齐，关键词精确同帧须用 ASR/forced alignment 实测，拿不到可靠数据时如实降为句级对齐。

## 1.1.0 — 2026-12-21
- 开工流程新增必问项：先询问用户是否提供 MiniMax API Key，并确认是**国际版（`api.minimax.io` / `MINIMAX_API_KEY_US` / `--region us`）**还是**中国版（`api.minimaxi.com` / `MINIMAX_API_KEY_CN` / `--region cn`）**；key 不得混用，也不要求在聊天中粘贴明文。
- 明确降级路径：没有 MiniMax API、用户不愿提供或 key 不可用时，**跳过开头的国风动漫/H3 片头**，不因缺少 key 卡住任务；直接交付 180.0 s 正片（5400 帧、8 章节），配音可改用当前环境可用的 TTS 或用户旁白。
- 同步完善 `SKILL.md`、`README.md`、`references/01-workflow.md`、`04-openings-guofeng-shadow.md`、`05-minimax-api-cookbook.md`、`11-troubleshooting.md` 与三个 MiniMax 脚本的 `--region` 帮助。

## 1.0.0 — 2026-12-21
- 首次发布为可移植 Agent Skill（agentskills.io 风格 `SKILL.md`）。
- 总结汉字「医」v1–v6 全部制作过程，最终基线 v6：H3 国风皮影 15 s + 180 s 正片 = 195 s。
- 参考手册 11 篇：工作流、汉字研究、脚本/分镜、国风皮影开场、MiniMax API、配音/混音、HTML 画面系统、严格笔画 VFX、拼接/章节/QA、费用/合规、故障排查。
- 模板：
  - 3 分钟正片：script/timeline/storyboard/SRT/chapters/QA 清单 + 可跑最小 HTML 起跑台。
  - 国风皮影开场：H3-Image/H3 提示词模板、15 s 时间轴、分镜、验收清单、**quiver→医 VFX worked example（201 帧源码）**。
  - 配音：声线试音表、逐句 lines、混音配置与脚本、原创配乐起手式。
  - 午夜档案（HTML 冷开场）模板。
  - 研究： dossier、claims、sources、事实核查报告模板。
- 可运行脚本：TTS、H3-Image、H3 视频、汉字笔画下载/研究页、HTML 逐帧渲染（便携 CDP）、SRT 工具、响度母带、最终封装、QA、自研乐器库、Noto 字体下载。
- 适配：Claude Code、GitHub Copilot（Agent Skills / 旧版 instructions）、通用 AGENTS.md / Cursor / Cline 等说明。
- 案例资料：医 v2 脚本/时间轴、v6 时间轴、V6 完整制作说明（脱敏版）。
- 不含 API key、`.env`、用户原始照片、儿童影像或 Makemeahanzi 数据本体。
