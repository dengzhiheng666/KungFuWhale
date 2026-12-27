---
name: 汉字视频制作
description: "单字入口的汉字科普与教育视频全流程：用户只需输入一个汉字，即自动完成证据分级考据；成片前先在网上采集公版/开放授权的高质量真实插图与文物影像（必要时预算内用MiniMax补素材），用更多动效、3–4角色声线、预录互动提问和幽默三连梗，做成含10秒固定品牌片头的3.5–4.5分钟丰富成片（3–5分钟也可）。默认神秘、有趣、严谨；柔声古筝配乐不盖主旁白；按字分目录隔离，可并行制作。"
---

# 汉字视频制作（Hanzi Video Production）

**Tools in this app:** `read_file`, `grep`, `glob`, `write_file`, `edit_file`, `run_command`, `ask_user`, `text_to_speech`, `speech_to_text`, `web_search`, `web_fetch`, `load_skill`.

> **本地技能（v1.23.1，非内置）**：本技能由 KFW 安装器作为**本地技能**部署到 `%USERPROFILE%\.kungfu\skills\汉字视频制作`（也可放在项目 `.kungfu/skills/汉字视频制作`，项目副本优先），不是内置技能。下文 `S` = `load_skill(name="汉字视频制作")` 输出中的 `Path:` 目录；可在设置中编辑技能，但执行制作任务时仍把 `S` 当作**只读共享模板目录**，不要把产物或缓存写回 `S`。

> **KFW 模型硬规则（v1.19.0，最高优先级）**：在 KFW 中执行本 skill 时，**全程只允许使用 `DeepSeek Flash`（模型 ID `deepseek-flash`）+ 思考强度 `max`（`reasoning_effort=max`）**；规划、考据、研究、写稿、写代码、检查、重试、总结等所有步骤都用它。**KFW 默认就是 `DeepSeek Flash` + `max`，本 skill 直接沿用这个默认，不要切换到 `DeepSeek V4 Pro` / `deepseek-v4-pro`、任何 Pro 阶段或 `Auto`（KFW 的 Auto 固定用 Pro 做规划器，即使执行阶段显示 Flash 也已经调用过 Pro）。** 正常情况下无需额外设置；**仅当当前会话已显示/实际使用 Pro 或 Auto 时**，立即停止推进并提醒用户切回默认的 `DeepSeek Flash`（思考强度 `Max`），不要用 Pro/Auto 开工，也不要调用 `route_model` 升级到 Pro。此规则只锁定驱动本 skill 的主 LLM，不改变 DeepSeek TTS `stella` 旁白、ASR、可选图像/视频模型与脚本配置。

> **单字入口（v1.5.0 最高优先级）**：**用户只需要输入一个汉字 `CHAR`（如「医」）**。这就是完整输入——不要先问 MiniMax API Key、Brief、风格、受众或请求确认分镜；立即自动加载「考据型资料页制作」完成考据，再在同一个 `W/<CHAR>/` 文件夹继续做到成片、QA 与交付。下文所有 Gate 都是自动检查点，不是等用户点头的关卡。若输入不是恰好一个汉字，才用一句话请用户只给一个汉字。

本 Skill 把“一个汉字的神秘档案”做成可验证、可复用、可自动化的教育影像。它来自一条已经完成的实战流水线：180 秒动态图形正片《一个字，两份档案：汉字「医」》＋ 15 秒 H3 国风皮影开场，共 195 秒；最终版在 `examples/yi-case-study/` 中有完整复盘。

> **一句话目标**：收到一个汉字 → 自动调取考据技能、建立独立汉字文件夹 → 查清事实 → 写一个好看的故事 → 对齐配音与画面 → 用 HTML/Canvas/H3 做成片 → 硬质检 → 交付带字幕、章节、考据资料和制作说明的成片。
> **默认交付（v1.11.0 固定品牌片头）**：**`10.0 s`「字侦探事务所」品牌片头 + 完整 `180.0 s` 正片 = `190.000 s` / 5700 帧 @30fps / 8 个章节**（`1920×1080 / H.264 High / yuv420p + AAC 48 kHz stereo`；外挂 SRT 已整体 +10 s；片头保留原声，正片音轨顺延，交界 0.25 s J-cut 交叉淡化）。固定片头来自 `assets/intro/开头_去水印.mp4`，**默认必加，不裁短正片**。**整体风格默认：神秘、有趣、严谨**（见 §0.2）。**主旁白默认用 DeepSeek TTS `stella` 女声（`voice_id="stella"`），全片统一，不再默认 MiniMax 男声；必须逐句审听多音字并自动纠错。背景音乐默认是原创古筝主奏的国风曲，柔声、清雅有韵味；箫/笛只作少量点缀，绝不让鼓点、钟琴、沙锤或噪声 riser 抢戏。人声必须绝对主导：配乐先归一至低 RMS 再在旁白时深 ducking，音量要明显低于并让位主旁白（见 §6.2.2）。** 原有的可选 MiniMax/H3 国风动漫片头仍默认**跳过**；仅当用户明确要求且已有有效 MiniMax key、确认区域时才可再选加 `10–15 s` 自定义开场（放在固定品牌片头之后，总长再加 10–15 s）。

> **v1.12.0 丰富度升级（最高优先级，覆盖后文旧的固定180/190秒、只做单一Stella声线等默认）**：**成片总时长改为按内容做 3.5–4.5 分钟（210–270 s），不固定3分钟；固定10s品牌片头包含在内，主体正片约200–260 s。** 开工写分镜前先上网搜集**公版/开放授权**高质量真实素材：≥6–10张可用、至少3张真实文物/实景/手稿/地图；逐项登记来源/作者/授权/链接/sha 到 `research/visual-sources/visual-sources.json`，存 `assets/visual/`。把真实图片用推近、扫描、热点、视差、旧书页翻动、地图定位等做成**活的插图**，并增加原创图形动效（拆字换装、倒计时、盖章、卡片弹跳）；不要连续数分钟只有字卡。**总声线3–4个**：Stella主旁白 + 档案助理阿查（活泼提问）+ 字灵小陈（吐槽/追问）+ 老馆长（沉稳引文，可选）；配角贯穿全片、至少每25–35秒出现一次，别全片只有Stella。每45–75秒设一个**预录互动**（投票/抢答，A/B/C，2–3秒倒计时或留白，随后揭晓/留在下段揭晓）；全片放**1–2次幽默但不尬的三连提醒**，明确说“点赞、评论、加关注”，可以借内容梗（如陈字三副马甲/换装），不要打断证据推理。**素材缺口**且已有有效MiniMax key时，可自动用便宜图像/TTS补（单条默认上限US$2；H3昂贵视频不自动用），记录provider/model/费用并明确标AI生成，绝不把AI图冒称真实文物；无key用开放素材+程序化动画，不阻塞。**固定10s品牌片头仍默认必加**（`assets/intro/开头_去水印.mp4`），不裁原片；新片总长做到210–270s。细则、频率、目录、QA与示例见 `references/12-rich-visuals-audience.md`。

> **v1.13.0 修正反馈（优先）**：**新logo必须覆盖全片** — 如果复用已渲染的旧母片，回旧stage把左上旧红章+文字换成官方 transparent logo layers/base+lens/logo-motion并**重渲染全部受影响母片帧**，不能只在新插叙里用新logo；抽≥6帧核左上角。**插入互动要自然**：绝不再问前几十秒刚由原旁白回答过的问题；优先用在无对错偏好/预测或尚未揭晓的真疑问；每段有“接住上一段→新证据/新笑点→交回下段”的接口，3.5–4.5分钟片只放3–5段（陈v7用4段：真迹、三连、时间轴、片尾小纸条），别每章硬塞“下一题A/B/C”；删掉重复已答事实的“双耳旁/淮阳”问答。**历史的字要带朝代时间轴**：讲汉字前世的段落必须列大致使用期+朝代+字体+本字证据/限制，例如陈：商晚期甲骨（约前1250–前1046，只见「東」早期形，不能硬说「陳」已见）→商周至战国金文（约前11世纪–前221，陳从阜从東）→秦—西汉初小篆（前221–前2世纪）→西汉—魏晋隶书（成熟于西汉，隶变阜旁收成阝）→魏晋—今楷书→1956简化（東→东、陳→陈）。模板 `templates/glyph_timeline.template.json`；自检 `references/13-natural-bridges-and-timeline.md`。

> **v1.14.0 时间轴字形可见性（优先；v1.21.0 修订：禁止借字/借形，未见确证就写「未见确证」）**：**朝代时间轴每站主视觉必须是该时期本字字形，或「未见确证 / 已见·无开放摹写」占位卡，不得用甲骨/青铜器/书页照片占主位**；真实照片只放前后文场景。1920×1080 成片中单字字形渲染高度 **140–160px**，双字对照每字 **100–120px**、主字 **135–150px**，占位卡高度 **140–160px**，统一 `object-fit:contain`，禁止 `object-fit:cover` 裁切。甲骨/金文/小篆用公有领域/开放授权**本字**字形（优先 Wikimedia Commons ACC）并登记到 `research/visual-sources/glyph-sources.json`；楷书/简化字用文字字形；**不得用现代字体冒充甲骨/金文/小篆**。**本字在某阶段未见确证时，直接放 `.era-placeholder` 占位卡（大字「未见确证」+ 小字「本片检索所及，未见确证」），不得放任何其它字或构件的字形（禁止「借字」「借形」「借字·X」）；本字已见但本片无开放摹写时放 `.era-placeholder.seen`「已见·无开放摹写」占位卡并写出处；拼合摹写不得进入成片时间轴/封面。** 改完必须跑 `node scripts/check_timeline_glyphs.mjs --html <stage/index.html> --time <时间轴中段秒> --out <logs/timeline_glyphs.json>` 与 `check_stage_layout.mjs`，两者 PASS 后再抽六站帧 1:1 复核。只重渲染受影响帧时必须覆盖整个时间轴场景帧段，重封装另存修正版，不覆盖旧成片。细则与可直接复制的提示词见 `references/14-timeline-glyph-visibility.md`。

> **v1.15.0 封面：古字环绕版（默认必做，替换旧封面）**：**成片 QA 通过后、标记 `delivered` 之前，必须产出 1920×1080 封面（v1.23.0 命名 `汉字【X】（总结）_封面.jpg`，JPEG ≤600 KB），不再用成片抽帧当封面（v1.23.0 起旧封面不保留，换封面直接替换）。** 版式：**中心 = 醒目的现代规范汉字**（约 420 px 金色渐变 + 暗色投影）；**周围 6–8 个节点环绕该字的古字前身**（甲骨/金文/简帛/小篆/正篆/异体/繁体形态；只用已登记开放授权的**本字**真摹写或文字字形；**禁止借字/借形/拼合摹写**（`borrow` 字段会被 `make_cover.py` 拒绝），本字在某阶段未见确证或本片无开放摹写时直接省略该节点；不编造繁体）；**背景 = 与用户附件同风格的「黑底暖光甲骨」**——有 MiniMax key 时用 `minimax_image.py --endpoint edits`（模型 `MiniMax-H3-Image`，size 2720×1536，n=1）以本片真实甲骨照片为参考重制；无 key 或用户已给附件原图则直接用已有开放素材/附件原图（`--bg`）；**左上官方分层 logo、右上标题、底部字形演变链**。一键生成：`python -B "<S>/scripts/make_cover.py" --project "<P>" --nodes "<P>/cover/nodes.json" --minimax-ref "<P>/assets/visual/<甲骨照片>.jpg" --region us`（模板 `templates/cover/glyph-orbit/`，示例 `nodes.example.json`）。必须用 `vision_read` 复检 1–3 轮（中心字醒目、节点字形/标签清晰、无重叠裁切缺字），写 `logs/cover_report.json`，在 `制作说明.md` 追加“封面”一节并披露背景为 AI 图像编辑生成与费用（约 US$0.03）。细则与实战样例见 `references/15-cover-glyph-orbit.md`。

> **v1.16.0 多音字读音门禁（最高优先级，防「盛」类漏检）**：**每句口播都要用内置多音字表全量扫描 `text` + `tts_text`，每条命中都要在 `audio/pronunciation-audit.csv` 里裁决（预期读音 + 依据 + `ok/corrected`），`check_polyphone_audit.py` 不 PASS 不得混音/渲染。** 三个「不许」：**不许**把 ASR「音近对应」当读对（ASR 转写出不同字＝疑似错读，如 盛→圣；同字也不能证明读对）；**不许**让同音字改写把风险词从审核表里洗掉（字幕原文 `text` 必须保留原字并进入审核）；**不许**用会造出「默认读另一音」的常见词做同音字提示（「盛装」默认 shèngzhuāng → 改「成装」）。被纠正读音的多音字必须：字幕加「字（拼音）」（如「盛（chéng）弓弩矢器也」）、引文卡/面板加注音行（如「盛 chéng：装、容纳（动词）」）；用 `check_tone.py` 做 F0 声调对照（阳平升 / 去声降，新旧措辞各一段）并把数据写进审核表 `f0_evidence`。返修闭环：重录 → `build_timeline.py` → `build_audio.py` → 两道门禁 PASS → 重渲染全部帧 → encode → `prepend_intro.py` → `qa_video.py` → `制作说明.md` 写勘误节。细则、复盘与易错表见 `references/16-polyphone-pronunciation-gate.md`。

> **v1.17.0 笔顺字形门禁（防「倒字 / 空心笔画」，优先）**：**笔顺卡/任何用 Makemeahanzi 轮廓画的字形，必须 y 翻转 + 实心填充；全量渲染前必须过 `check_stroke_glyph.mjs`。** 两条硬规则：① Makemeahanzi `strokes`/`medians` 是 **y 向上**，画进 SVG 必须包 `<g transform="scale(1,-1) translate(0,-900)">`（`viewBox="0 0 1024 1024"`），否则整字上下颠倒；② 每笔必须是**实心轮廓** `fill:#0c2725; stroke:none`，**禁止** `fill:none` + 粗 `stroke` 描轮廓（那会得到空心字）；逐笔书写用「实心轮廓 + median 粗线遮罩 + `stroke-dashoffset`」，写完移除 mask。**直接用 `templates/stroke-writer/` 组件**（`HanziStrokeWriter.mount(svg, data, {start, step})`，每帧 `writer.setTime(t)` 更新「n / N 画」计数），不要手写第二套。渲染前跑 `node "<S>/scripts/check_stroke_glyph.mjs" --html "<汉字>/video/stage/index.html" --data "<汉字>/video/stage/assets/<x>_strokes.js" --time <笔顺写完后的秒> --out "<汉字>/logs/stroke_glyph_check.json"`，必须 `ok:true`（IoU ≥ 0.80、无 `glyph-flipped` / `hollow-fill-none` / `glyph-hollow-suspect`）；与 `check_stage_layout.mjs` 并列，不 PASS 不得全量渲染。修完抽 3 帧（书写中 / 刚写完 / 保持段）1:1 复核方向、实心与计数；重渲染整段笔顺可见帧 → encode → `prepend_intro.py` → `qa_video.py` → 制作说明写勘误节。复盘、实测基准与易错表见 `references/17-stroke-glyph-gate.md`。

> **v1.21.0 字形严谨性（最高优先级：未见确证就写「未见确证」，禁止借字/借形/拼合摹写）**：**本字在某时期未见确证时，时间轴/封面直接标注「未见确证」，不得用其它字的字形顶替（「借字」「借形」「借字·X」一律作废），不得用构件拼合摹写冒充本字字形，不得用现代字体模拟古文字。** 时间轴每站主视觉只能是四种：① 该时期**本字**的开放授权真摹写/文字字形（`.era-glyph` / `.era-glyph-text`）；② 本字未见确证 → `.era-placeholder` 占位卡（大字「未见确证」+ 小字「本片检索所及，未见确证」，**卡内不得放任何字形图片**）；③ 本字已见但本片无开放摹写 → `.era-placeholder.seen` 占位卡（「已见·无开放摹写」+ 出处）；④ 楷书/简化字文字字形。构件证据只能写文字（如「构件「土」已见于甲骨」），不展示构件字形；**拼合摹写（土＋不 等）只允许出现在考据资料页并标「示意·非原拓·非本字字形」，不得进入成片时间轴/封面**；封面 `nodes.json` **不得写 `borrow`**（`make_cover.py` 遇 `borrow` 直接报错），未见确证的阶段直接省略该节点。术语纪律：成片/脚本/封面/制作说明/考据页**不得出现「借字」「借形」**。`check_timeline_glyphs.mjs` 已更新：接受 `.era-placeholder`，并对 `borrowed-glyph-forbidden` / `placeholder-with-image` / `placeholder-and-glyph-conflict` / `placeholder-missing-text` 报错阻断。细则见 `references/14-timeline-glyph-visibility.md`、`references/15-cover-glyph-orbit.md`。

> **v1.22.0 字幕拼音 + AI 逐句听审（最高优先级，覆盖 v1.20.0 的「必须真人」条款）**：
> ① **每条字幕都带拼音行**：外挂 SRT 每条 cue = 原文行 + 下一行带调拼音行（如「盛（chéng）弓弩矢器也。」→ `chéng gōng nǔ shǐ qì yě`）。用 `python -B "<S>/scripts/build_srt.py" --from-srt <body.srt> --out <final.srt> [--pinyin-map <overrides.json>]` 生成（默认开拼音；`--no-pinyin` 才关）；多音字/专名用 `--pinyin-map` 覆盖（`{"盛":"chéng"}` 或词级 `{"盛弓":"chéng gōng"}`）；校验用 `--validate <srt> --require-pinyin`，缺拼音行即 FAIL。片头版 SRT 由 `prepend_intro.py` 整体 +10 s，拼音行随原文一起位移。
> ② **AI 逐句听审取代人工听审**：`check_listening_audit.py` 默认 `--mode ai`——对每条口播 cue 用 ASR（`speech_to_text`）逐句听写：`listener` 填 `AI听审·DeepSeek-ASR`，`heard_text` 填 ASR 听写结果，`listened_at` 填听写时间（须晚于该句音频最后修改时间），`polyphone_heard` 填该句多音字实际读音（由 ASR 听写/F0 对照判定），`verdict` 只允许 `ok` / `corrected`，`human_attestation` 填 `AI逐句听审`。AI 听审不要求真人；`--mode human` 仍保留 v1.20.0 的真人门禁（`listener-not-human` / `missing-human-attestation`）。AI 听审发现与原文不符（ASR 听成别的字/读错多音字）→ 判 `corrected`/重录并复听，闭环同 v1.16/v1.20。细则见 `references/16-polyphone-pronunciation-gate.md` §6。

> **v1.23.0 交付命名 + 重修只留最终版（最高优先级）**：
> ① **交付物命名格式**：主片 = `汉字【X】（总结）.mp4`；附属交付物同前缀加后缀：`…_字幕.srt`、`…_封面.jpg`、`…_考据资料页.html`、`…_脚本与事实核查.md`、`…_制作说明.md`。`X` 为汉字；`总结` 取自 `script/script.json` 的 `summary` 字段——由考据结论写的一句 10–25 字、吸引人且有趣的总结（可含逗号、破折号，如「三个狗，一阵风——本义是跑，后来才成了风」），不得含 `\ / : * ? " < > |` 与换行。示例：`汉字【猋】（三个狗，一阵风——本义是跑，后来才成了风）.mp4`。
> ② **重修只保留最终版**：`deliverables/` 只允许存在当前最终版（主片、字幕、封面、考据资料页、脚本与事实核查、制作说明，至多 6 件；明确启用 H3 开场时可加开场相关件）；任何重修/返修（改字、重录、重渲染、重封装、换封面）完成后，删除被替换的旧成片、旧封面、旧 SRT、旧文档等旧版本文件，不再「旧版保留不覆盖」。`build/`、`video/frames/`、`audio/`、`logs/` 等中间产物与门禁证据可保留以便复现与审计（不属于交付目录）；`research/` 保留原版与资源目录。
> ③ **落地**：`script/script.json` 必须有 `summary` 字段（`make_script.py` 输出；缺失时由考据结论补写）；`python -B "<S>/scripts/finalize_deliverables.py" --project "<P>"` 按 `summary` 统一重命名 `deliverables/` 的最终交付物、删除旧版文件、写 `logs/deliverables_sha256.txt`；`make_cover.py` 默认输出 `deliverables/汉字【X】（总结）_封面.jpg`（`--out` 可覆盖）。交付清单、`制作说明.md` 与最终回复里的文件名一律用新格式。

> **v1.20.0 严格人工听审门禁（最高优先级，机器预检不能代替人耳）**：**每一条口播 cue 在混音/渲染/交付前，必须由真人听审人逐句完整试听，并在 `audio/listening-audit.csv` 留痕；`check_listening_audit.py` 不 PASS 不得混音、不得渲染、不得交付。** 三个「必须」：① **必须真人**——`listener` 填真实姓名，AI / ASR / 脚本 / 自动 / 匿名一律判 `listener-not-human`；② **必须逐句完整听**——`listened_full=yes`、`heard_text` 记下实际听到的内容、`listened_at` 是听审时间（必须晚于该句音频最后修改时间，重录后必须重听，否则 `stale-listening`）；③ **必须亲口确认**——`human_attestation` 写「本人亲耳逐句试听」，多音字/风险词句必须填 `polyphone_heard` 实际读音。ASR 转写（`speech_to_text`）与 F0（`check_tone.py`）只是**机器预检 / 烟雾报警**，不能替代人耳，不得把 ASR 同音或同字当作「已听审」；`verdict` 只能是 `ok` / `corrected`（`pending / wrong / failed` 阻断）；`corrected` 行必须写 `issue`、`action`、`retake_file` 与重录后的 `re_listened_at`（早于重录文件修改时间判 `relisten-before-retake`）。工作台：`python -B "<S>/scripts/make_listening_workbook.py" --project "<汉字>"` 生成离线 `audio/listening-workbook.html`（内嵌每句音频、逐句播放、填写、导出 CSV）与 `audio/listening-audit.csv` 骨架；真人听审后导出 CSV 覆盖，再跑 `python -B "<S>/scripts/check_listening_audit.py" --project "<汉字>"`。**若当前环境没有真人可听审（纯自动化会话、无音频输出设备、听不到声音），不得伪造听审记录，也不得宣称通过：必须把阶段停在混音/渲染之前，在 `制作说明.md` 与最终回复中明确写「人工听审未完成（阻塞项）」，并给出工作台路径请用户/真人听审后导出 CSV。** 细则见 `references/16-polyphone-pronunciation-gate.md` §6。

---

> **v1.18.0 默认并行渲染（优先，覆盖旧版单进程叙述）**：调用 `scripts/render_html_frames.mjs` 时默认 **4 个独立 Node+Chrome worker 进程、优先 NVIDIA RTX 5080**（`--force_high_performance_gpu` + 实测 adapter 校验），不是线程。出错自动只补缺失帧并按 `nvidia ×4 → ×2 → ×1+altflags → 默认 Chrome（本机 Intel）×4 → ×2 → ×1` 自愈；`--gpu auto|nvidia|intel` 可切换。**所有本脚本调用共享全局 16 worker 上限**（跨进程 slot，超过自动排队）；默认 4 指每个视频任务，不要理解成全局 4，也不要设超过 16。每次渲染必须传 `--report "<汉字>/logs/render_report.json"` 并检查 `status:"ok"`、`framesCompleted`；报告记录每次尝试、实际 adapter、worker 数、错误/回退、耗时。强制 5080 的逐帧画面可能有极小抗锯齿差异（不保证逐字节一致、肉眼不可见）；要严格一致时显式 `--gpu intel`。云端 MiniMax H3/TTS 的并发不受此上限影响。细则见 `references/07` §4。

> **渲染入口硬规则（v1.19.2，最高优先级）**：必须调用本 skill 的 **`<S>/scripts/render_html_frames.mjs`（v1.18.0+）**，并传 `--report`。**禁止调用项目里复制出来的旧 `render_frames.mjs` 副本**（例如 `虎/enhanced/scripts/render_frames.mjs`）：旧副本是单 worker、没有 `--force_high_performance_gpu`，KFW 实测它只选中 Intel iGPU，RTX 5080 显存占用 13MiB / 利用率 0%，并不是“新优化没生效”。如果项目已有旧 `render_frames.mjs`，不要复制/沿用，改名或忽略；KFW 命令里看到 `node <汉字>/.../render_frames.mjs` 就应立即停用并改用 `<S>/scripts/render_html_frames.mjs`。新入口必须看到 `--report` 与 `status:"ok"`，报告里的 `finalAdapters` 应包含 `NVIDIA ... RTX 5080`（本次实测默认路径）。

---

## 0. 单字入口、默认值与并行隔离（先读）

### 0.1 一个汉字就是完整输入（强制）

- **合法输入**：去掉首尾空白/成对引号后恰好一个 Unicode 汉字码位，记作 `CHAR`。用户只发「医」、或 `/汉字视频制作 医`、或附上技能后只写一个字，都直接开工。用户额外写的明确要求（如“竖屏”“重做配音”）作为覆盖项；不把单字入口变成问卷。
- **不要提问**：不索要 MiniMax Key、预算、受众、风格、时长、声线或人工确认；单字模式默认值已由用户授权。只在输入不是一个合法汉字、额外覆盖项彼此矛盾，或 **KFW 当前模型不是 DeepSeek Flash (Max)** 时才问一句/提醒用户先切换。
- **不要停在中间 Gate**：研究、脚本、配音、关键帧等每道 Gate 都自动自检并推进；只有缺必要凭据/工具、证据完全不足或出现无法自动修复的阻塞时，才保存现状并报告具体阻塞。不要把“先给我看分镜”当作默认停点。
- **付费边界**：单字默认不调用 `minimax_*.py` 等可选付费接口；主旁白走已配置的 DeepSeek TTS `stella`。可选 H3 分支默认关闭，见 §0.4。

| 项 | 单字模式默认 |
|---|---|
| `CHAR` | 用户给的唯一汉字，如「医」；文件夹名与项目名都用原字 |
| 工作文件夹 `W` | KFW 当前选择的工作目录；`P = W/<CHAR>/` 是所有项目文件的唯一根目录 |
| KFW 主模型 | **KFW 默认即 `DeepSeek Flash`（`deepseek-flash`）+ 思考强度 `max`（`reasoning_effort=max`），直接沿用该默认**；禁止切换到 `DeepSeek V4 Pro`/`deepseek-v4-pro`/任何 Pro 阶段/`Auto`；仅当会话被切到 Pro/Auto 时先提醒用户切回默认再开工 |
| 考据 | **自动调取内置技能「考据型资料页制作」**；按它的证据分级与离线单文件要求，全部存入 `P/research/` |
| 成片 | **10.0 s 固定品牌片头 + 180.0 s 正片 = 190.0 s**，1920×1080@30，H.264 High/yuv420p + AAC 48 kHz stereo，8 章节 |
| 语言 / 主旁白 | 简体中文；DeepSeek TTS `stella` 女声（`voice_id="stella"`）；逐句审听多音字并自动纠错 |
| 人工听审（v1.20.0） | **混音/渲染前必须由真人逐句完整试听全部口播 cue**，在 `audio/listening-audit.csv` 留痕（真实姓名、时间、听到的内容、多音字读音、`ok/corrected`），`check_listening_audit.py` PASS；无真人听审 → 阻塞并如实告知，**不得伪造或宣称通过** |
| 风格 | 神秘 · 有趣 · 严谨；素材与字源表述以证据为底线 |
| 配乐 | 原创/已授权、**古筝主奏的柔声清雅国风曲**；可嵌入合适且来源合规的公版传统名曲动机；箫/笛仅少量点缀，不用鼓点/钟琴/沙锤/噪声 riser；**低音量铺底、旁白时深 ducking、不盖主旁白** |
| 开场 | **默认必加 `assets/intro/开头_去水印.mp4` 的 10 s 固定品牌片头**（保留正片完整 180 s）；另可选的 MiniMax/H3 动漫片头仍默认跳过（见 §0.4、§6.5） |

### 0.2 整体风格（默认且贯穿全片）：神秘 · 有趣 · 严谨

- **神秘（气质与叙事）**：用“字侦探事务所 / 午夜档案 / 未解字形悬案”的档案悬疑感统摄标题、冷开场、镜头、色彩与旁白；靠问题、留白、节奏、线索编号与揭晓制造好奇。深青/墨黑/纸白/琥珀金/朱砂是默认色板。**神秘≠装神弄鬼**：不伪造千古之谜、不夸大争议、不用阴森恐怖/惊吓/血腥；答案必须由证据揭晓。
- **有趣（观看动力）**：把抽象知识变成可视化谜题、反差、悬疑短问、拟人化道具/档案卡、适时的小问角色与轻巧转场；每 20–30 秒给新信息、视觉变化或小反转。台词聪明、有画面感、可朗读；允许轻幽默，但不低俗、不用网络烂梗、不幼稚化，不靠与知识无关的卖萌/炫技拖时间。
- **严谨（事实底线）**：先证据后故事；每个硬事实能回指 `claims.csv` 与来源；严格区分古字形、本义、假借/引申、简化字、现代字形拆解；引文有出处/版本，不确定用“一种解释/有学者认为”；动画、比喻、字变 VFX 也不能暗示错误字源。**严谨≠堆术语**：把复杂证据讲得清楚、准确、有分寸。
- **冲突处理**：三者冲突时以真实和准确为底线；在事实边界内设计悬念与趣味。凡“有趣/神秘”需要编造字源、伪造引文、曲解证据或误导性机关，立即删掉重设计。每次审稿只问三句：**够神秘吗？够有意思吗？经得起查吗？**
- 这三项不是可选滤镜：标题/文案、七场节奏、分镜配色、旁白表演、配乐、字幕和最终 QA 都要逐项验收（详见 `references/03-script-and-storyboard.md`、`07-visual-motion-system.md`）。

### 0.3 文件夹、自动调用与并行（v1.5.0 强制协议）

详细操作与交接 schema 见 **`references/00-single-input-and-parallel.md`**。以下四条每次都必须执行：

1. **建唯一项目目录**：`W` 是 KFW 工作文件夹，`S` 是 `load_skill(name="汉字视频制作")` 输出里的本地技能目录路径（`Path:` 字段；生产过程中只读），`P = W/<CHAR>/`。收到单字后先运行
   `python -B "<S>/scripts/hanzi_project.py" init --char <CHAR> --workspace "<W>"`。
   它只创建/补齐 `P` 的标准目录、`research/claims.csv` 与 `sources.csv` 表头、`.hanzi/project.json`；重复调用不覆盖已有文件，不写 `W` 内其他位置。
2. **自动调用考据技能**：下一步立即调用 `load_skill(name="考据型资料页制作")`，读完并照做；不再问主题/Brief。所有检索资料、来源快照、图片与授权清单、HTML 源版/单文件版、事实台账和验证记录都放在 `P/research/`。标准交接文件：`evidence-page/index.html`、`evidence-page/assets/`、`evidence-dossier.html`、`fact-ledger.json`、`claims.csv`、`sources.csv`、`character-dossier.md`、`validation.md`。在 KFW 做它的视觉测试时传 `output_dir="<CHAR>/logs/evidence-page-visual"`。
3. **在同一个 `P` 继续视频**：Gate 通过后才写脚本；后续 `script/`、`audio/`、`video/`、`opening/`、`build/`、`logs/`、`deliverables/` 全部留在 `P` 中。不新建第二个项目、不把输出放到 `W` 根目录。交付物一律按 v1.23.0 命名（`汉字【X】（总结）.mp4` 等）；修订/重修在 `P` 内进行，完成后 `deliverables/` 只保留最终版（删除被替换的旧版文件，见 v1.23.0），`build/` 等中间产物可保留。用 `hanzi_project.py stage --char <CHAR> --set <阶段>` 记录 `research → script → voice → visual → assembly → qa → delivered`。
4. **并行单位是汉字**：同一个 `W` 下，不同汉字各有 `W/<CHAR>/`，可以在 KFW 的多个会话里同时制作。所有读写用 `<CHAR>/...` 前缀（KFW 文件工具相对 `W`；`run_command` 每次 cwd 都是 `W`，`cd` 不跨调用保留）；缓存、字体、临时文件、Chrome profile 都留在各自 `P`，只读共享模板 `S` 和 `.env`。`render_html_frames.mjs`（v1.18.0）默认每任务 4 worker、所有调用跨进程全局 16 worker 自动排队，优先 5080/失败自动回退；各 worker 自动选空闲端口并用独立 profile，勿指定共享端口；KFW `visual_test` 用 `output_dir` 收进本字目录。**同一个汉字不要同时开两个制作会话**；已有 `P` 时 `init` 安全续作，但不要删除/重写别的会话正在写的文件；并行期间不要用覆盖整个 `W` 的 KFW 全工作目录恢复点。

### 0.4 可选 MiniMax / H3 分支（默认关闭，不提问）

- 单字默认**不需要** MiniMax key，也不先问用户。只做 180.0 s 正片（HTML/CSS/Canvas 冷开场或直接进入内容）；不调用 `minimax_h3_video.py`、`minimax_image.py`、`minimax_tts.py`。没有 MiniMax API 不影响成片。
- 仅当用户**明确要求**做国风动漫/H3 片头或额外 MiniMax 声线，且已经在本机 `.env`/环境变量提供有效 key 时，才可选启用 `10–15 s` 片头（常见总长 195 s，`references/04`、`05`）。由用户自己填 key，不要求发到聊天、日志、报告或提交里；已贴出的明文 key 提醒撤销/换新，不复述。
- **国际版（US）**：`https://api.minimax.io` / `MINIMAX_API_KEY_US` / 脚本 `--region us`；**中国版（CN）**：`https://api.minimaxi.com` / `MINIMAX_API_KEY_CN` / `--region cn`。key、端点、环境变量与区域不可混用（混用会返回 `2049 invalid api key`）。版本不确定就不启用该可选分支，不默认按 US 调用。
- 主要旁白始终默认 DeepSeek TTS **`stella` 女声**；MiniMax 只影响可选片头/额外声线，不能因此把主旁白改成男声。用户未明确启用却没配 key 时，不报错卡住，直接按单字默认继续。

---

## 1. 八阶段工作流（必须按 Gate 自动推进）

详细步骤与产出物见 `references/01-workflow.md`；单字/路径/并行规则见 `references/00-single-input-and-parallel.md`。

| 阶段 | 必做 | 产出 / Gate |
|---|---|---|
| **1. 考据与事实核查（自动调用「考据型资料页制作」）** | 先 `load_skill(name="考据型资料页制作")` 并执行其全流程；先立证据后写故事；区分古字、本字、简化字、现代字形拆解；每个断言有来源。**不要把现代字形拆解当作造字本义**；不确定就写“一种解释/传统说法”。 | 全部在 `P/research/`：`evidence-page/index.html`＋`assets/`、真正离线单文件 `evidence-dossier.html`、`fact-ledger.json`、`claims.csv`（结论/证据/来源/置信度）、`sources.csv`、`character-dossier.md`、`validation.md`。Gate：每条硬事实能追溯来源；单页/单文件验证通过。详见 `references/02-hanzi-research.md`。 |
| **2. 脚本与 180 秒结构** | 用“冷开场钩子→身份核对→2–4 条线索→简化/年代→结案陈词”的七场结构；**全片统一神秘、有趣、严谨**：悬疑钩子与线索驱动，反差/小问/可视化谜题增添趣味，每个反转与金句都有证据支撑、不夸大。三幕节奏、每 20–30 s 有新信息或反转；台词可朗读，短句，金句可复述。 | `script/script.json`（cues：文本、语气、角色、时间）、`timeline.json`、`storyboard.md`、`captions.srt`；文案自检“够神秘？够有趣？经得起查？”。模板：`templates/full-180s/`。 |
| **3. 声音设计与 TTS** | **主旁白默认用 DeepSeek TTS `stella` 女声（`voice_id: "stella"`，KFW 调 `text_to_speech`）**：按 cue 逐句合成到 `P/audio/lines/`，记录实测每句时长来排时间轴。DeepSeek TTS 没有 speed/pitch/emotion 参数，也不返回逐字时间戳；停顿用标点和拆句，不发送 MiniMax 的 `<#…#>` 标签。**必须逐句审听多音字；读错立即自动改写 TTS 文本或拆句、只重录失败句并复核，直到通过（见 §6.2.1）。** **v1.20.0 严格人工听审：混音/渲染前必须由真人逐句完整试听全部口播 cue，在 `audio/listening-audit.csv` 留痕（真实姓名、时间、听到的内容、多音字实际读音、`ok/corrected`、亲口确认），`check_listening_audit.py` 不 PASS 不得进入混音/渲染；无真人听审条件时阻塞并如实告知，不得伪造。** MiniMax TTS 仅限用户明确要求的可选分支。 | `audio/lines/*.wav|mp3`、逐句实测时长、`audio/pronunciation-audit.csv`（多音字审核/纠错记录）、`audio/listening-audit.csv`（人工听审留痕）、`audio/listening-workbook.html`（离线听审工作台）、`logs/listening_audit_check.json`、`voice-casting.json`，必要时对齐报告；MiniMax 可选路径另有 `*.subtitles.json`。模板：`templates/voice/`，参考：`references/06-voice-and-audio.md`。 |
| **4. 画面系统** | 设计统一的**神秘档案风**调色板（深青/墨黑/纸白/琥珀金/朱砂）、网格、字体、场景语言；用 HTML/CSS/Canvas + `setTime(t)`/`renderAt(t)` 逐帧渲染；`window.filmReady`/`overlayReady` 等 promise 后截图；**左上角品牌位固定使用用户提供的官方 logo 资源（静态图 `assets/brand/logo_zhizhen.png`；动态版为 base+lens 两层 + `logo-motion.js`，不得用 CSS 印章文字或 AI 重画替代）；全量渲染前必须跑 `check_stage_layout.mjs` 自动布局门禁（计算后位置/文字碰撞/高亮框对齐），失败阻断并自动返修，不进入渲染；笔顺/字形 SVG 必须 y 翻转 + 实心填充（用 `templates/stroke-writer/`），并跑 `check_stroke_glyph.mjs` 笔顺字形门禁（见 §6.1、references/17）**。 | `video/stage/` 源码、`video/frames/` 每场景 K 帧（1920×1080@30fps）、`video/reviewed/` 联系表/审核帧；`logs/stage_layout_check.json` 与 `logs/stroke_glyph_check.json` 必须 `ok:true` 且 `errors:[]`。参考：`references/07-visual-motion-system.md` §4.1、`references/17-stroke-glyph-gate.md`。 |
| **5. 可选 H3 片头 / 严格字变 VFX（默认跳过；仅 §0.4 明确启用时）** | 默认没有用户明确 opt-in 就**跳过本阶段及开头的国风动漫**。启用时 H3 只生成“难用代码画的角色/场景”；中文标题、精确汉字、逐字配音由后期完成。片头 10–15 s：H3 像素材质 + 自定义 VFX 字变；**每个物体对应哪一笔**先写表再写代码。 | H3 任务/参考图/提示词、VFX 帧、片头 timeline、审核联系表。参考：`references/04-openings-guofeng-shadow.md`、`08-vfx-stroke-morph.md`；模板：`templates/openings/guofeng-shadow/`。 |
| **6. 混音、母带与成片拼接** | **前置硬门禁（v1.20.0）：`check_listening_audit.py` 必须 PASS（真人逐句完整听审的 `audio/listening-audit.csv` 齐全、无 pending/wrong、无 AI 代填、重录后已复听）；未 PASS 不得混音。** VO/音乐/音效分轨；**背景音乐默认选古筝主奏、清雅有韵味的原创国风曲，箫/笛只作少量点缀；不刺耳、不抢旁白**（见 §6.2.2）；旁白下压音乐（−8~−10 dB，默认 −9 dB）；**音效 SFX 总线 ×2.8（旧 ×0.95 太小），确保提示音/翻纸/盖章清楚**；两遍 loudnorm 至 −14.5 LUFS、TP −1 dBFS；**最后用 `prepend_intro.py` 把固定 10s 片头加到完整 180s 正片前（总 190s、5700 帧、8 章），片头原声 +6dB 并与正片头 0.25s 交叉淡化，SRT/章节整体 +10s**；主视频流 copy 不重编码。可选 H3 片头若启用则单独拼接，不替代固定片头。 | `audio/final_mix.wav`、`video/body_silent.mp4`、`build/chapters.ffmeta`、`build/intro_norm_video.mp4`、`logs/intro_merge_report.json`、最终 190s MP4、内嵌章节、位移后 SRT。参考：`references/06-voice-and-audio.md`、`09-assembly-chapters-qa.md`。 |
| **7. 封面：古字环绕版（v1.15.0 必做，替换旧封面）** | 成片 QA 通过后生成 1920×1080 封面：**中心醒目现代汉字 + 环绕 6–8 个古字前身节点**（甲骨/金文/简帛/小篆/正篆/异体/繁体形态；只用已登记开放授权的本字真摹写或文字字形；禁止借字/借形/拼合摹写，未见确证的阶段直接省略该节点；不编造繁体）+ **附件同风格「黑底暖光甲骨」背景**（有 key 用 MiniMax 图像 edits 以本片真实甲骨照片为参考重制；无 key 或用户给了附件原图则用 `--bg`）+ 官方分层 logo + 右上标题 + 底部字形演变链。生成后用 `vision_read` 复检 1–3 轮。 | `cover/cover.html`、`cover/cover_raw.png`、`cover/nodes.json`、`assets/cover/*`、`deliverables/<片名>_封面_古字环绕版.jpg`（1920×1080、JPEG ≤600 KB）、`logs/cover_report.json`（背景 model/region/size/usage/耗时/费用 + AIGC 披露）；`制作说明.md` 追加“封面”一节；旧 `<片名>_封面.jpg` 保留不覆盖。脚本 `scripts/make_cover.py`、模板 `templates/cover/glyph-orbit/`；详见 `references/15-cover-glyph-orbit.md`。 |
| **8. QA 与交付** | 逐帧计数/时长/解码/响度/字幕重叠/章节/快速启动；抽帧看每个转场与每句字幕；核对事实表与最终 SRT；写制作说明（提示词、任务号、用量、费用、授权、AIGC）。 | 通过 `references/09-assembly-chapters-qa.md` 的清单；用 `scripts/qa_video.py` 输出到 `P/logs/qa.json`；交付列入 `P/deliverables/`。 |

**不跳阶段**：事实未核不写金句；配音未对齐不做最终剪；没有抽帧检查不交付；没有 QA 数字不宣称通过。**但 Gate 都是自检后自动继续**（除真正外部阻塞），不向用户索要“继续”许可，也不要提前停在研究/分镜只交半成品。

---

## 2. 核心制作原则（硬规则）

1. **事实优先于故事**：不编造字源、年代、出土文献、统计数据。引用原文要准确、注明来源与版本。典型陷阱：“现代楷书拆成某两部分＝古人造字本义”通常不成立；古文字形、本字、简化字是不同层次的问题。
2. **一个主张一张证据卡**：每句可验证的话在 `claims.csv` 中登记（断言、类型、证据、来源、置信度、画面证据）。弱证据用限定词。
3. **先声音、后画面**：主旁白默认用 DeepSeek TTS `stella` 女声，一句一文件并按实测时长排时间轴；让画面去对齐实测声音，不要反过来估算。
4. **关键词同帧（若宣称）**：关键名词的语音起点与视觉事件应落在同一帧或 ±1 帧（≤33 ms）。DeepSeek TTS 默认没有逐字时间戳，需用 ASR/forced alignment 实测；拿不到可靠数据时只做句级触发与整句字幕，不虚称逐字同步。
5. **可控性优先**：模型擅长的（角色、场景、材质、氛围）交给 H3/H3-Image；模型不靠谱的（准确中文字、笔画、数字、logo、字幕）一定用字体/HTML/Canvas/后期。
6. **每一个画面都有目的**：删除与主题无关的“可爱转场/炫技”。一段转场要么推进信息，要么推进情绪。
7. **参考素材合规**：真实人物尤其未成年人须有监护人授权；上传给模型前确认；不把个人照片/密钥/原始素材写进日志与交付包。用 AI 生成角色参考时保留授权记录。
8. **单字自动完成**：用户只需给一个汉字；不把默认值变成问卷，不为可选 API 卡任务，不伪造“已确认/已完成”。需要付费的可选 MiniMax 分支仅按 §0.4 用户明确要求时启用；key 只从 `.env`/环境变量读入内存，永不打印在命令、日志、报告、模板或提交里。
9. **一次只改一类变量**：重做时在 `build/`/`logs/` 留好对照证据（抽帧、旧 QA），完成后交付目录只留最终版（v1.23.0：删除旧版文件）；先解决用户点名的核心问题，不顺手改坏已通过的部分。
10. **交付要可检验**：时长、帧数、分辨率、码率/采样率、LUFS、TP、解码错误、字幕条数、章节表、用量费用、授权与 AIGC 写进制作说明。
11. **考据先行且自动交接**：先真正读取并执行 `考据型资料页制作`，不以自己的记忆替代检索；`evidence-dossier.html` 与事实台账/claims/sources 必须在脚本前完成并一致。
12. **所有项目文件只在 `P = W/<CHAR>/`**：文件工具路径带 `<CHAR>/`，KFW 命令输出参数显式带 `<CHAR>/`；不写 `W` 根、不写到只读 `S`、不写别的字目录；交付目录只留最终版（v1.23.0），`build/` 中间产物可保留。
13. **并行安全**：不同汉字各占 `W/<CHAR>/`；不让两个会话同时写同一个字；不共用可变缓存/端口/Chrome profile；渲染用脚本自动端口。v1.18.0 起 `render_html_frames.mjs` 默认每任务 4 worker、所有调用跨进程全局 16 worker 自动排队；必须看 `--report` 确认 `status:"ok"`，失败时旧成片帧不动。`visual_test` 用本字 `output_dir`；并行期间不用全工作目录恢复点。
14. **不靠肉眼发现布局 Bug（v1.7.0 硬规则）**：HTML/CSS 舞台的全量渲染前必须通过自动布局门禁 `scripts/check_stage_layout.mjs`（检查真实 computed style 与文字矩形）；不能用“截图看起来差不多”代替。`position` 覆盖、inline `left/top` 被 static 忽略、两段独立正文重叠、高亮/描边框未套住当前激活卡片都要自动报错并阻断。失败→修复 CSS/DOM→重跑门禁到绿→才允许全量渲染；重渲染后必须重跑 QA。门禁结果、关键帧截图与修复记录写入 `logs/` 与 `制作说明.md`。
15. **笔顺字形必须「翻转 + 实心」并用门禁验收（v1.17.0 硬规则）**：任何用 Makemeahanzi `strokes`/`medians` 画的字形（笔顺卡、拆字卡、VFX 参考图）——数据是 **y 向上**，SVG 里必须包 `<g transform="scale(1,-1) translate(0,-900)">`（`viewBox="0 0 1024 1024"`）；每笔必须是**实心轮廓**（`fill:#0c2725; stroke:none`），**禁止** `fill:none` + 粗 `stroke` 描轮廓（空心字）；逐笔书写用 `templates/stroke-writer/`（实心轮廓 + median 粗线遮罩，写完移除 mask），不手写第二套。全量渲染前必须跑 `scripts/check_stroke_glyph.mjs` 且 `logs/stroke_glyph_check.json` 为 `ok:true`（无 `glyph-flipped` / `hollow-fill-none` / `glyph-hollow-suspect` / `glyph-iou-low` / `stroke-paths-missing`）；失败→修复→重跑门禁到绿→抽 3 帧 1:1 复核（书写中 / 刚写完 / 保持段）→重渲染整段笔顺可见帧→encode→prepend_intro→qa_video。研究页 `make_stroke_sheet.py` 的主图与单笔卡片同样必须正向。详见 `references/17-stroke-glyph-gate.md`。

---

## 3. 交付包默认结构（全在 `<汉字>/` 内）

```
W/                                  KFW 选定的工作文件夹
└─ <汉字>/                          P：唯一项目文件夹，全部产物在这里
   ├─ .hanzi/                       project.json, project.lock（hanzi_project.py 管理）
   ├─ research/                     考据型资料页制作的全部输出
   │  ├─ evidence-page/             index.html + assets/（本地图片；credits.csv 记录来源/授权）
   │  ├─ evidence-dossier.html      真正离线单文件资料页（建议另复制到 deliverables/）
   │  ├─ fact-ledger.json           claims/fact 台账：id、结论、A/B/C/D/U、citations、notes
   │  ├─ claims.csv sources.csv     character-dossier.md / validation.md
   │  └─ stroke-study/              现代笔画数据/研究页（仅几何，不作字源）
   ├─ script/                       script.json, timeline.json, storyboard.md, captions.srt
   ├─ audio/                        lines/ (wav/mp3), lines.json, pronunciation-audit.csv,
   │                                music/, sfx/, mix/, final_mix.wav
   ├─ video/                        stage/ (HTML/CSS/JS + assets), frames/, reviewed/, body_silent.mp4
   ├─ opening/                      (可选，仅 §0.4 明确启用) prompts/, h3/, vfx/, frames/
   ├─ build/                        chapters.ffmeta, 可选拼接中间文件
   ├─ cover/                        v1.15.0 封面源文件：cover.html, cover_raw.png, nodes.json
   ├─ assets/cover/                 v1.15.0 封面背景（MiniMax 图像 edits 生成 或 用户附件原图 或 已有开放素材）
   ├─ logs/                         qa.json、cover_report.json、minimax/、validation、evidence-page-visual/ 等验证证据
   └─ deliverables/                 只留最终版（v1.23.0）：汉字【X】（总结）.mp4 / _字幕.srt / _封面.jpg / _考据资料页.html / _脚本与事实核查.md / _制作说明.md
```

**最低交付清单**（均在 `P/deliverables/`，**v1.23.0 命名**；`X` = 汉字，`总结` = `script/script.json` 的 `summary`，10–25 字吸引人且有趣的一句话）：**主交付 `汉字【X】（总结）.mp4`（含固定 10s 品牌片头）与 `汉字【X】（总结）_字幕.srt`（带拼音行）**、**`汉字【X】（总结）_封面.jpg`（v1.15.0 古字环绕版：1920×1080；中心今字 + 环绕古字前身 + 附件同风格背景）**、`汉字【X】（总结）_考据资料页.html`、`汉字【X】（总结）_脚本与事实核查.md`、`汉字【X】（总结）_制作说明.md`。**交付目录只留最终版（v1.23.0）**：任何重修/返修后删除被替换的旧成片、旧封面、旧 SRT、旧文档，不再「旧版保留不覆盖」；无片头母版、旧版帧、混音分轨等中间产物留在 `build/`、`audio/`、`video/` 等目录以便复现；`P/research/` 保留原版与资源目录。若用户明确启用 H3 开场，再加开场相关文件（同样 `汉字【X】（总结）_…` 前缀）。`python -B "<S>/scripts/finalize_deliverables.py" --project "<P>"` 负责统一重命名、清理旧版并写 `logs/deliverables_sha256.txt`。

---

## 4. 快速命令索引（scripts/）

**路径约定**：`S` = `load_skill(name="汉字视频制作")` 给出的本地技能目录路径（`Path:` 字段；生产过程中只读）；`<汉字>` = 用户输入的字；从 `W` 运行，所有输出都写 `<汉字>/...`。KFW 的 `run_command` 每次在 `W` 启动，例：`python -B "<S>/scripts/hanzi_project.py" init --char 医 --workspace "<W>"`。下表为简洁用 `S/` 与 `<汉字>/` 占位，实际执行时替换为完整路径。

| 任务 | 命令 / 模板（项目产物一律在 `<汉字>/`） |
|---|---|
| 初始化/恢复项目 | `python -B "<S>/scripts/hanzi_project.py" init --char <汉字> --workspace "<W>"` → 建目录、表头、`.hanzi/project.json`；`stage --char <汉字> --set script` 更新阶段 |
| 读取 `.env`（不打印 key） | `from scripts.env import minimax_settings; base, key, key_name = minimax_settings("us")`（仅用户明确启用的可选 MiniMax 分支；US=`MINIMAX_API_KEY_US`，CN=`MINIMAX_API_KEY_CN`） |
| 取任意汉字的真实笔画轮廓＋笔顺 | `python -B "<S>/scripts/hanzi_strokes.py" --char <汉字> --out-dir "<汉字>/research/stroke-study/cache"` |
| 生成字形笔画研究页 | `python -B "<S>/scripts/make_stroke_sheet.py" --char <汉字> --out-dir "<汉字>/research/stroke-study/cache" --out "<汉字>/research/stroke-study/<汉字>_strokes.html"` |
| **笔顺实心书写组件（v1.17.0，推荐）** | 复制 `S/templates/stroke-writer/`（`stroke-writer.js` + `stroke-writer.css`）到 `<汉字>/video/stage/`；`var writer = HanziStrokeWriter.mount(svg, window.<X>_STROKES, {start, step})`，每帧 `writer.setTime(t)` 更新计数；组件强制 y 翻转 + 实心轮廓 + median 遮罩逐笔书写 |
| **笔顺字形门禁（v1.17.0，强制）** | `node "<S>/scripts/check_stroke_glyph.mjs" --html "<汉字>/video/stage/index.html" --data "<汉字>/video/stage/assets/<x>_strokes.js" --time <笔顺写完后的秒> --out "<汉字>/logs/stroke_glyph_check.json"` → 必须 PASS（`ok:true`、无 `glyph-flipped` / `hollow-fill-none` / `glyph-hollow-suspect` / `glyph-iou-low`），否则不得全量渲染 |
| **主旁白（默认）：DeepSeek Stella 女声** | KFW 调 `text_to_speech`：每句 `{"text":"…","voice_id":"stella","output":"<汉字>/audio/lines/c01.wav","format":"wav"}`；独立环境用 DeepSeek `POST /v1/tools/tts`。**不要用 `tide` 当主旁白。** |
| **多音字审核门禁（v1.16.0，强制）** | `python -B "<S>/scripts/check_polyphone_audit.py" --project "<汉字>"`（合成前可加 `--skeleton "<汉字>/audio/polyphone-skeleton.csv"` 生成待裁决表）→ `logs/polyphone_audit_check.json`；必须 PASS（`ok:true`、`uncovered:0`、`errors:[]`），否则不得混音/渲染 |
| **F0 声调对照（v1.16.0，多音字复核）** | `python -B "<S>/scripts/check_tone.py" "<汉字>/audio/lines/h08.wav" --t0 2.0 --t1 2.2 --expect rising`；或 `--compare old.wav new.wav --t0 … --t1 …`；把 Hz 数据写进审核表 `f0_evidence` |
| 可选：MiniMax TTS（仅明确启用） | `python -B "<S>/scripts/minimax_tts.py" --lines-json "<汉字>/audio/lines.json" --out-dir "<汉字>/audio/tts/" --region us ...`；默认不调用 |
| 可选：H3-Image / MiniMax-H3（仅明确启用） | 需有效 key 与区域；输出放 `<汉字>/opening/`；默认不调用，见 §0.4 |
| **HTML/Canvas 逐帧渲染（v1.18.0 默认 4 worker + 5080 自愈）** | `node "<S>/scripts/render_html_frames.mjs" --html "<汉字>/video/stage/index.html" --out "<汉字>/video/frames" --fps 30 --frames 5400 --hook setTime --report "<汉字>/logs/render_report.json"`；默认4个独立进程优先NVIDIA，失败自动降并发/换flags/回退默认Chrome（本机Intel）；跨任务全局最多16自动排队；成功帧校验后统一提交；不要传共享 `--port`/`--profile-dir`（手动项仅 `--workers 1`）；必查 report `status:"ok"` |
| SRT 位移/合并/校验 | `python -B "<S>/scripts/build_srt.py" --from-srt "<汉字>/script/body.srt" --out "<汉字>/deliverables/final.srt"`（可选启用片头时 `--shift 15 --prepend ...`） |
| 两遍 loudnorm 母带 | `python -B "<S>/scripts/loudnorm_master.py" --in "<汉字>/audio/raw.wav" --out "<汉字>/audio/final_mix.wav" --I -14.5 --TP -1.0` |
| 最终拼接/章节/元数据（可选片头时） | `python -B "<S>/scripts/assemble_final.py" --intro-video "<汉字>/build/intro_silent.mp4" --body-video "<汉字>/video/body_silent.mp4" ... --out "<汉字>/deliverables/final.mp4"` |
| **固定品牌片头拼接（默认必做，v1.11.0）** | `python -B "<S>/scripts/prepend_intro.py" --main "<汉字>/build/main_180s.mp4" --out "<汉字>/deliverables/汉字【X】（总结）.mp4" --srt-in "<汉字>/build/captions_body.srt" --srt-out "<汉字>/build/base.srt" --ffmeta-in "<汉字>/build/chapters.ffmeta" --ffmeta-out "<汉字>/build/base.ffmeta" --title "<新标题>" --report "<汉字>/logs/intro_merge_report.json"`；默认读取 `S/assets/intro/开头_去水印.mp4`，输出 190.000 s / 5700 帧 / 8 章；交付命名见 v1.23.0（中间件放 `build/`，最终字幕带拼音行放 `deliverables/`） |
| 质检报告 | 固定片头版：`python -B "<S>/scripts/qa_video.py" "<最终片头版.mp4>" --expected-duration 190 --frames 5700 --srt "<片头版.srt>" --expected-chapters 8 --json "<汉字>/logs/qa.json"`（无片头母版仍按 180s/5400帧/7章） |
| **封面：古字环绕版（v1.15.0 默认必做）** | `python -B "<S>/scripts/make_cover.py" --project "<P>" --nodes "<P>/cover/nodes.json" --minimax-ref "<P>/assets/visual/<甲骨照片>.jpg" --region us`（有 MiniMax key；无 key 或用户已给附件原图 → 加 `--bg "<P>/assets/cover/<背景>.jpg"`）→ `cover/cover.html`、`cover/cover_raw.png`、`deliverables/汉字【X】（总结）_封面.jpg`（v1.23.0 默认名；`--out` 可覆盖）、`logs/cover_report.json`；节点配置参考 `templates/cover/glyph-orbit/nodes.example.json`（含 prompt_bg.txt、cover.template.html）；写完用 `vision_read` 复检 1–3 轮；细则 `references/15-cover-glyph-orbit.md` |
| **交付定名与清理（v1.23.0，必做）** | `python -B "<S>/scripts/finalize_deliverables.py" --project "<P>"` → 读 `script/script.json` 的 `summary`，把 `deliverables/` 的最终交付物统一命名为 `汉字【X】（总结）.mp4 / _字幕.srt / _封面.jpg / _考据资料页.html / _脚本与事实核查.md / _制作说明.md`，删除被替换的旧成片/旧封面/旧 SRT/旧文档，写 `logs/deliverables_sha256.txt`；`--dry-run` 只预览不改动 |
| 自研古筝配乐（无外部版权音乐） | `S/scripts/synth_instruments.py`（`guzheng`、`xiao`、`dizi`）+ `S/templates/voice/music_starter.py`（15 s 古筝主奏起手式）；输出到 `<汉字>/audio/music/` |
| 国风皮影开场模板 / 180 秒正片 / 配音模板 | `S/templates/openings/guofeng-shadow/`（可选）；`S/templates/full-180s/`；`S/templates/voice/`；先把所需模板读/复制到 `<汉字>/` 再填写 |

**运行前**：Python ≥3.10、Node ≥22、`ffmpeg/ffprobe` 在 PATH、Chrome/Chromium 可执行文件（设置 `CHROME_PATH`）、`pip install requests numpy scipy pillow`。API 脚本只用 `requests`，不依赖 SDK。细节见 `README.md`。

---

## 5. 读取地图（按需加载，不要一次塞满上下文）

| 你要做的事 | 先读 |
|---|---|
| 单字入口、自动考据交接、目录隔离、KFW 并行/恢复 | `references/00-single-input-and-parallel.md`（**v1.5.0 首先读**） |
| 从零做一条汉字片 | `references/00` → `01-workflow.md` → `02-hanzi-research.md` → `03-script-and-storyboard.md` |
| 设计/重做 10–15 秒国风片头（仅明确启用） | `references/04-openings-guofeng-shadow.md` |
| 调 MiniMax H3 / H3-Image / 可选 TTS（仅明确启用） | `references/05-minimax-api-cookbook.md` |
| 配音选角、对齐、混音、响度 | `references/06-voice-and-audio.md` |
| 多音字读音门禁 / 防「盛」类错读 / F0 声调对照 | `references/16-polyphone-pronunciation-gate.md`；脚本 `scripts/check_polyphone_audit.py`、`scripts/check_tone.py` |
| HTML/CSS/Canvas 动画与逐帧渲染 | `references/07-visual-motion-system.md` |
| 笔顺卡/字形 SVG 倒字、空心笔画、笔顺门禁（v1.17.0） | `references/17-stroke-glyph-gate.md`；组件 `templates/stroke-writer/README.md`；脚本 `scripts/check_stroke_glyph.mjs` |
| 做“箭袋/箭→汉字”式严格笔画 VFX | `references/08-vfx-stroke-morph.md` |
| 拼接、章节、SRT、QA、交付 | `references/09-assembly-chapters-qa.md` |
| 做封面（古字环绕版，v1.15.0 替换旧封面） | `references/15-cover-glyph-orbit.md`；模板 `templates/cover/glyph-orbit/README.md`；脚本 `scripts/make_cover.py` |
| 费用、授权、隐私、合规 | `references/10-cost-privacy-compliance.md` |
| 出错/返工/贵/不同步 | `references/11-troubleshooting.md` |
| 看真实成功案例（医） | `examples/yi-case-study/`、`templates/openings/guofeng-shadow/` |
| 国风开头模板（可选） | `templates/openings/guofeng-shadow/README.md` |
| 3 分钟视频模板 | `templates/full-180s/README.md` |
| 配音模板 | `templates/voice/README.md` |

---

## 6. 脚本/模板使用要点

### 6.1 HTML 逐帧渲染（最可靠的“程序化电影”，可并行）
- **左上角动态官方 logo（v1.10.0）**：模板 `S/templates/full-180s/stage/index.html` 的 `#brand` 使用 `#brand-lockup`，内含 `#brand-logo-base`（`assets/brand/logo_zhizhen_base.png`，被放大镜遮住的旧手柄已修补）与 `#brand-lens`（`assets/brand/logo_zhizhen_lens.png`，放大镜透明层）；`logo-motion.js` 以镜片中心 `10.4167% 28.227%` 为轴，**每 7 秒动一次、每次 1.8 秒**（2.0s 首次；pose 0→+8°→−6°→+2.5°→0，镜片亮度轻微脉冲），由 `window.setTime(t)` 调用 `applyBrandLogoMotion(t)`，**无 rAF/setInterval**、逐帧渲染可复现。静态后备仍是 `logo_zhizhen.png`。建立项目 stage 时，把 `S/templates/full-180s/stage/assets/brand/` 三张 logo PNG 与 `logo-motion.js` 整份复制，并保留 `index.html` 中 `logo-motion.js` 在 `film.js` 之前及 `film.js` 里 `applyBrandLogoMotion(t)` 的调用。不要用文字/CSS 印章拼回旧 logo，也不要让图像模型生成新 logo；不要给 `#brand-lens` 加 CSS animation（不可确定性）。CSS 可调尺寸/描边/阴影，但保持 `#brand` 位于左上角且不遮 HUD、标题或正文。若现有项目已有自定义 HUD，可按同一分层方案把旧 `.brand .seal/.bname` 文本替换成动态 logo。
- 每个 stage 暴露 `window.setTime(t)`（或 `renderAt(t)`）和 ready promise（`window.filmReady/overlayReady/vfxReady`）。`render_html_frames.mjs`（v1.18.0）用 headless Chrome 在 1920×1080 下逐帧截图：默认 4 个独立 Node+Chrome worker 进程、优先 RTX 5080，失败自动自愈并回退默认适配器（本机 Intel）；详见下面「并行与自愈」和 `references/07` §4。
- **强制自动布局门禁（v1.7.0，全量渲染前）**：运行
  `node "<S>/scripts/check_stage_layout.mjs" --html "<汉字>/video/stage/index.html" --timeline "<汉字>/script/timeline.json" --spec "<汉字>/script/stage_checks.json" --shots "<汉字>/logs/stage_layout_shots" --json "<汉字>/logs/stage_layout_check.json"`。必须 `ok:true, errors:[]`；失败则禁止全量渲染并自动修到通过，不靠人工读图兜底。
- **门禁必须覆盖的缺陷族**：① `.abs` 类元素被后写 CSS（如 `.quote{position:relative}`）覆盖成 relative；② 带 inline `left/top/right/bottom` 但 computed `position:static`（如高亮框缺 `abs`/`position:absolute`）；③ 两个独立正文文字块重叠（含引文卡与下方解释/拼音叠字）；④ 在 `stage_checks.json` 声明的 `box` 位置/尺寸不符、`align` 高亮框/描边未包住当前激活卡片、`visible` 必显元素缺失；⑤ 生成的关键帧截图空缺/异常小。结构检查是硬门禁，截图只是证据，不是人工替代。
- **检查规格**：在 `P/script/stage_checks.json` 给每个易错状态写断言（`box` 期望坐标/宽高、`align` 高亮框与目标卡、`visible`）；时间点用每个 cue 稳定中点，加上每个高亮/引文入场后的稳定帧。门禁默认记录每个 cue 中点，不要把过渡中间帧的预期交叉淡入当错误。大号装饰字与正文邻接记为警告；正文（字号 <180px）重叠是 error。连续排列的卡片高亮框必须绝对定位并随激活卡片移动：可用 `data-card-index`/`data-glow-index` 配对参与 `align`。
- **笔顺字形门禁（v1.17.0，全量渲染前）**：运行 `node "<S>/scripts/check_stroke_glyph.mjs" --html "<汉字>/video/stage/index.html" --data "<汉字>/video/stage/assets/<x>_strokes.js" --time <笔顺写完后的稳定秒> --out "<汉字>/logs/stroke_glyph_check.json"`。必须 `ok:true`、`errors:[]`。它做真实 headless 渲染像素比对（与正确翻转的实心参考掩码算 IoU；另算「未翻转参考」IoU 抓倒字、墨迹覆盖率抓空心）并检查 DOM `fill` 非 `none`。错误码：`glyph-flipped`（倒字：漏翻转 transform / 没包 `<g transform="scale(1,-1) translate(0,-900)">`）、`hollow-fill-none`（`fill:none` + 粗描边）、`glyph-hollow-suspect`、`glyph-iou-low`、`stroke-paths-missing`。`--time` 要传笔顺**写完后的时刻**（书写中间帧参考是完整字，必然低 IoU）。修复→重跑门禁到绿→抽 3 帧（书写中 / 刚写完 / 保持段）1:1 裁图复核。组件与正确写法见 `templates/stroke-writer/`、`references/17-stroke-glyph-gate.md`。
- **硬门禁执行顺序**：布局门禁 PASS → 笔顺字形门禁 PASS → 全量 `render_html_frames.mjs`（自动端口/独立 profile）→ 编码静音视频 → 混音/封装 → `qa_video.py` → 抽帧归档 → 交付。任何一次 DOM/CSS 修复后必须重新渲染全片并重跑 QA，不能只改补丁帧或只跑旧 QA。
- **并行与自愈（v1.18.0 默认）**：每任务默认 4 个独立 Node+Chrome worker 进程，按帧号均衡分段；每个 worker 自动申请空闲 CDP 端口，并在本次运行的 `.runtime/` 下创建独立随机 Chrome profile，结束清理。不要传共享 `--port`/`--profile-dir`（这两个手动项只允许 `--workers 1`）；不同汉字的 `--out` 必须是各自的 `<汉字>/video/frames`。默认 `--gpu auto`：worker 以 `--force_high_performance_gpu` 启动并探测实际 WebGL adapter 必须是 NVIDIA；出错只重试缺失/失败帧，顺序为 `nvidia×4（标准flags）→nvidia×2→nvidia×1+--use-angle=d3d11 --ignore-gpu-blocklist→intel×4→intel×2→intel×1`（`intel` 指 Chrome 默认适配器，本机实测为 Intel）。若 NVIDIA 初始化阶段确认不可用则跳过剩余 NVIDIA 策略直接回退；`--gpu nvidia` 不切 Intel，`--gpu intel` 直接走默认适配器。每个 worker 默认 30 分钟超时（`--worker-timeout-ms`），超时杀进程树。**全局最多 16 个活跃 worker**：同一机器所有本脚本调用共享跨进程 slot；超出自动排队，释放后自动继续。默认每任务 4：可同时跑 4 个视频×4=16，第 5 个自动排队；`--workers` 不允许超过 16。成功帧先写入 staging，全部校验通过后才统一提交到 `--out`；最终失败时旧成片帧不动。每次渲染必须看 `--report "<汉字>/logs/render_report.json"`（不传时默认 `--out` 上级 `.runtime/render-report-*.json`）：检查 `status:"ok"`、`framesCompleted`、`framesWrittenToOutput`、`fallbackUsed`、`finalGpuMode`、`attempts[].failedWorkers`；必须保留报告作为制作记录。强制 5080 的渲染不保证逐字节一致（极小抗锯齿差异可接受，实测最大约 6/255，肉眼不可见）；需要严格逐字节一致时显式 `--gpu intel`，不要将帧哈希当作 5080 默认模式的硬验收条件。
- 禁止 CSS 动画/实时时钟；所有状态由 `t` 决定。随机用确定性种子。
- 透明叠层（overlay）用「纯黑底高亮层」渲染 JPEG，再在 Python 里用 `ImageChops.screen` 合成；不要直接让 FFmpeg 在 RGB/YUV 之间做 screen（我们实测会偏紫）。
- `requestAnimationFrame` 两次后才截图，避免字体/滤镜未完成。
- 大画面滤镜（drop-shadow / blur）帧耗时高；先渲染联系表（每 0.5 s 一帧）读图确认，再全量渲染。
- VFX 模板 `render_vfx.mjs` 也用自动端口和独立 `.runtime` profile，可与其他字同时跑；不要共用模板目录写产物，要复制到本字 `P/opening/` 再改。

### 6.2 配音与对齐
- **主旁白默认：DeepSeek TTS `stella` 女声**（KFW `text_to_speech`，`voice_id: "stella"`；`tide` 是男声，不用作主旁白）。每句 `output` 写 `<汉字>/audio/lines/cNN.wav`；DeepSeek TTS 不支持 speed/pitch/emotion，也不返回逐字时间戳，合成后用**实测音频时长**排节目。停顿靠标点和拆句；不要给 DeepSeek 发送 MiniMax 的 `<#…#>` 标签。
- **MiniMax 可选路径**：仅 §0.4 明确启用；输出写 `<汉字>/audio/tts/`。若用其逐字时间戳，以 `time_begin/time_end` 的 **ms** 解析（不同版本字段可能不同，先打印结构）；关键词起点 = clip 起点 + word.time_begin/1000。
- **DeepSeek 路径的精确对齐**：缺少逐字时间戳时，可用 ASR（如 KFW `speech_to_text`）或 forced alignment 实测关键词时间；拿不到可靠数据就只做句级触发与整句字幕，并在制作说明写明，不假称逐字同帧。
- 用分句剪辑消除 TTS 内部长停顿；不要硬叠两个人声主体。
- 字幕条与画外音：前者是“画面文本层”，后者是“语音文本层”；最后 SRT 覆盖两者但避免同一时间条重叠。
- 响度：正片至少 −14.5 LUFS / TP ≤ −1.0；不要靠压缩器乱压动态。

### 6.2.1 多音字读音门禁与自动纠正（强制，v1.16.0 加硬）
- **全量扫描，不靠手挑**：写完 `script/script.json` 立刻跑 `python -B "<S>/scripts/check_polyphone_audit.py" --project "<汉字>" --skeleton "<汉字>/audio/polyphone-skeleton.csv"`。脚本用内置常用多音字表（189 字）扫每个口播 cue 的 `text` **与** `tts_text`，输出全部命中；未在 `<汉字>/audio/pronunciation-audit.csv` 裁决的命中报 `uncovered-polyphone` 并退出码 1。**只扫 `tts_text` 或只用手写正则（如漏掉「盛」）都算不合格。**
- **逐条裁决**：每个命中写清“cue_id + 字/词 + 此处正确读音（拼音）+ 其他读音 + 依据（词义/词典/专名/引文）+ 检查方式 + 实际读音 + `f0_evidence` + 状态”。模板 `templates/voice/pronunciation-audit.template.csv`；只有 `ok / corrected` 能进成片，`pending / wrong / failed` 门禁失败。虚词（的/了/着/过/们/语气词）只提醒；**得、地、只、还、都、为、中、看、作、语、数、说、读、解、盛…… 必须逐条裁决**。
- **ASR 只是烟雾报警器**：ASR 转写与原文不同字（盛→圣、殹→扛、毉→笔）＝疑似错读，必须 F0/听审复核；**禁止写「音近对应，判为读对」**（门禁报 `asr-only-evidence`）。ASR 同字也不能证明读对（同字异读会被归一）。
- **声调对照（F0）**：对每个改写后重录的多音字跑 `python -B "<S>/scripts/check_tone.py" <wav> --t0 <起> --t1 <止> --expect rising|falling|dip|flat`，并与「同音色旧措辞」对照（`--compare old.wav new.wav`）。阳平升、去声降、上声降后回升、阴平高平；把 Hz 数据写进审核表 `f0_evidence`。
- **同音字改写规则**：只改 `tts_text`，字幕保留原字原意；选单音常见字（承/成/亦/衣/书）；**不要造出默认读另一音的常用词**（「盛装」默认 shèngzhuāng → 用「成装」）；改完重测 F0。
- **画面注音**：被纠正读音的多音字，字幕写「字（拼音）」（盛（chéng）弓弩矢器也 / 盛（chéng）装），引文卡加注音行（盛 chéng：装、容纳（动词）），面板同步；注音行不得与上下行重叠/出框（重跑 `check_stage_layout.mjs` + 1:1 裁图）。
- **发现错误→自动纠正，不等用户提醒**：立即只重录该句并将其标为 `wrong`；先改写 TTS 文本的上下文或换成同义、读音无歧义的词，或拆成更短句；仍错则换另一种改写（必要时 TTS 文本用同音字提示），**字幕/事实文案保持原字原意**，不要改字幕来迁就错读。重录后必须重新审核，通过后标 `corrected` 并写 `retry_count`、新旧音频路径。每句自动重试上限 3 次；失败句的时长、时间轴、字幕与混音要随之更新。纠正后的版本经审核通过才能进入最终混音/成片；若 3 次仍读错，先用无歧义改写避开该词，再无法解决才列出具体句和读音问题给用户，绝不把错读版本标为通过。
- **门禁闭环**：`check_polyphone_audit.py` 必须 PASS（`logs/polyphone_audit_check.json` 的 `ok:true`、`uncovered:0`、`errors:[]`）才能混音/渲染；任何重录后按 `改 script.json → 重录 → build_timeline.py → build_audio.py → 门禁 PASS → check_stage_layout.mjs PASS → 重渲染全部帧 → encode → prepend_intro → qa_video → 文档勘误节` 重走一遍。细则与「盛」复盘见 `references/16-polyphone-pronunciation-gate.md`。
- 自动重录属于标准配音修正，不需要逐次征求确认；仍记录每次的计费字符、尝试次数和最终文件，不覆盖旧版。
- **严格人工听审（v1.20.0 硬门禁，机器预检不能替代人耳）**：`check_polyphone_audit.py` 的「全量扫描 + 词典裁决 + ASR 抽检 + F0 对照」只是**机器预检**；混音/渲染前还必须由**真人听审人**逐句完整试听**全部**口播 cue（不只多音字句），在 `audio/listening-audit.csv` 留痕：`listener`（真实姓名，AI/ASR/脚本/自动/匿名会被判 `listener-not-human`）、`listened_at`（ISO 时间，须晚于该句音频文件最后修改时间；重录后必须重听，否则 `stale-listening`）、`listened_full=yes`、`heard_text`（照实记下听到的内容）、`polyphone_heard`（多音字/风险词的实际读音）、`verdict`（只允许 `ok` / `corrected`；`pending/wrong/failed` 阻断）、`human_attestation`（「本人亲耳逐句试听」）；`corrected` 行还须 `issue`、`action`、`retake_file`、`re_listened_at`（早于重录文件修改时间判 `relisten-before-retake`）。工作台：`python -B "<S>/scripts/make_listening_workbook.py" --project "<汉字>"` → 离线 `audio/listening-workbook.html`（内嵌每句音频、连续播放、逐句填写、导出 CSV）＋ `audio/listening-audit.csv` 骨架（已有内容默认保留，只补新 cue；`--force` 才重建）；真人导出覆盖后跑 `python -B "<S>/scripts/check_listening_audit.py" --project "<汉字>"`，必须 PASS（`logs/listening_audit_check.json` 的 `ok:true`、`errors:[]`）。**ASR 转写与 F0 不能替代人工听审；没有真人可听审时不得伪造记录或宣称通过，必须停在混音/渲染前并在 `制作说明.md` 与最终回复中写明「人工听审未完成（阻塞项）」。** 返修后（任何重录）该句必须重新听审并更新 `listened_at`（或 `re_listened_at`），再重走 `build_timeline → 混音 → 门禁 → 重渲染 → encode → prepend_intro → qa_video`。

### 6.2.2 背景音乐：柔声古筝主奏、清雅有韵味、绝不盖旁白（默认，v1.8.0）
- **主角是古筝，声音要柔、要让人声。** 默认用原创自研合成或已授权的**古筝主奏曲**：古筝承担可哼唱的主旋律、分解和弦/滚奏、短刮奏、上/下滑音、吟揉颤音与句尾泛音。听感目标：**柔声、温润、清雅、有韵味**，不是争抢注意力的独奏音乐会。v1.6.1 起默认放低音量并降低拨片 Attack 的尖锐度。
- **可选名曲**：可以在一个不抢旁白的段落嵌入合适的**公版传统古筝名曲动机**（如《渔舟唱晚》慢板主题、《高山流水》式流水刮奏），用自己的合成音色重新配器、放慢、轻轻弹，并在制作说明标注曲名、来源与传统整理者。**不要使用仍受版权保护的现代创作、改编版本或任何现成录音/采样**；短小片段也不要整段照搬。不要在旁白密集处放名曲，让名曲段只占 10–20 秒左右并留出呼吸；若版权不确定就不用（用原创古筝旋律）。
- **箫/笛只作少量点缀**：在古筝留白处用 `xiao()`（低回、气声、音量轻）或少量 `dizi()`（清亮短句）作对位/回声；数量少、音量明显低于古筝，绝不能喧宾夺主。默认**不使用**鼓点、钟琴/碰铃、沙锤、木鱼、噪声 riser、低频 boom 或重 pad。
- **古筝编曲与柔化**：F 宫/D 宫等五声音阶；旋律句要有上行与回落、有呼吸留白、有句尾泛音或滑音。`guzheng(..., bright≈0.38–0.46)`（默认 `0.48`），降低高音密度、调低力度、用较长的 `dur` 和略多混响余韵让声音柔和；仍保留 `glide=±1..2`、`vibrato_cents`、`harmonic=True` 与短刮奏。避免机械等间隔的无旋律拨弦、连续明亮高音，以及硬碰硬的拨片 Attack；如听感偏硬，先减音符密度（每小节 2–4 个低声部音即可）、降 `bright` 和音头力度，再降增益。
- **音量、ducking 与 SFX 平衡（硬要求，v1.8.0 二次加重）**：人声必须绝对主导、音效必须清楚可闻，背景音乐只做很轻的底色。整条配乐先归一至 **RMS 约 0.018–0.022（默认 0.020；v1.6.1 的 0.034 经试听仍偏大，已废弃）**；旁白活动包络出现时 **ducking −8 至 −10 dB（默认 −9 dB，包络约 0.5 s）**；ducking 后配乐层有效 RMS 约 **0.008–0.014**（陈 v4 实测 0.0113，比旁白活跃 RMS 0.13 低约 21 dB）。若仍觉得大，降到 premix 0.016 / duck −10 dB；宁轻勿抢。**音效 SFX 另用 `sfx_gain=2.8` 乘总线（旧 0.95，约 +9.4 dB）**，建议 SFX 有效 RMS 约 0.006–0.010（陈 v4 实测 0.0074）；逐个确认 pop、ding、paper、stamp、gavel、whoosh、thump 在旁白下能听清但不刺耳、不盖人声。混音后保留 VO/music/SFX 分轨与 RMS 实测；不要靠压限/提高总响度补救，整体 loudnorm 后旁白清楚、SFX 清楚、BGM 很轻。
- **名曲/选曲自检（必须）**：至少对比两个小样：①纯古筝主奏（`music_starter.py`）；②在一段加入合适公版名曲动机的轻配器；检查古筝是否柔而不尖、主旋律是否有韵味、箫/笛是否只是点缀、旁白处是否明显让路。无法直接听时检查频谱/峰值/RMS，并优先降低高音瞬态、音符密度与音乐 bus 增益。
- 默认输出 `P/audio/music/body_music.wav`（180.0 s，48 kHz stereo），再经 `mix_audio` 的旁白 ducking 和两遍 loudnorm 到最终母带。

### 6.3 H3 参考图生视频（仅 §0.4 明确启用的可选分支）
- **前置条件**：用户明确要求做片头且已有有效 MiniMax API Key 并确认版本（`--region us` / `--region cn`）。**默认单字输入不询问、不启用；没有 key/没明确要求，直接跳过本小节，不调用 H3 / H3-Image。** 中国版目前仅 TTS 经本包实测，H3/H3-Image 的模型可用性与参数以中国版官方文档/控制台为准。
- Prompt 中写清 `reference image 1 (...)` / `reference image 2 (...)` 的外观绑定；明确“无可读文字、无 logo、无水印”；给负向约束（禁止鹿角等）。
- 用 9 秒而非 15 秒，当后半段由自研 VFX/标题承担：更便宜、更可控；H3 只取需要的前几秒。
- 参考图用像素尺寸合规的 PNG；单请求体 < 64 MB；**不要保存请求体或 base64 到日志**。
- 一次生成 1 条、失败再诊断，不要自动盲目重试扣费；产物写 `<汉字>/opening/`。

### 6.4 严格字形 VFX
- 先 `hanzi_strokes.py` 取真实笔画轮廓/中线，输出到 `<汉字>/research/stroke-study/cache`；用**笔画编号表**写清哪块物体→哪一笔；VFX 工程复制到 `<汉字>/opening/` 后再改。
- VFX 的最终轮廓必须来自真实字形数据；物体运动沿中线，不要用“随机粒子成了个字”糊弄，也不要写进共享模板目录。
- 每个中间时间逐帧抽检：笔画缺不缺、错没错、位置对不对。
- 非「医」字不要硬套“箭袋→医”的语义，必须为那个字重新找形义对应物。
- VFX 渲染器自动选端口/独立 profile；可与其他汉字的渲染并行。

### 6.5 最终拼接
- **固定 10s 品牌片头默认必加（v1.11.0，全局 Skill）**：输入源 `S/assets/intro/开头_去水印.mp4`（约 10.048s、1920×1080、24fps、HEVC 10bit、自带 32k stereo 音轨）。规范化为 **10.000s / 300 帧 @30fps / H.264 High yuv420p 8bit / bt709**（视频层），主片完整 180.000s / 5400 帧保持，总 **190.000s / 5700 帧**，章节 **8**（新增「片头｜字侦探事务所」0–10s，原7章整体+10s）。
- 用 `python -B "<S>/scripts/prepend_intro.py" --main ... --out ... --srt-in ... --srt-out ... --ffmeta-in ... --ffmeta-out ... --title ... --report ...`，不要手工截掉主片。脚本会：① 规范化片头；② `-c copy` 串接片头视频 + 主片视频（主片不重编码）；③ **保留片头原声**（默认 +6 dB，原综合 −26.4 LUFS → 约 −20 LUFS，不抢主片）并**把主片音频整体 +10s**；边界 0.25s 做 J-cut：片头最后0.25s淡出，主片头0.25s淡入并置于9.75–10.0s，主片其余从10.0s原速接上（主片声音完整、总音轨190.000s）；④ SRT、FFMETADATA 的所有时间码 **+10000ms**，加片头章节并覆盖 title；⑤ AAC256k stereo + faststart + 报告。任何路径都以 `P` 为准。
- **主片自带的 00:00/03:00 画面 HUD 计时**：默认“在原正片上直接前贴”，主片内部计时不改（片头独立，正片从00:00起）；若改由 stage 重渲染并希望计时显示全片时间，应在重渲染时加10s offset，并在说明中写明，不得把 PTS 改坏。
- 验收：`prepend_intro.py` 报告 `ok:true`，`qa_video.py` 190s / 5700帧 / 8章 / 解码错误0；抽查片头首中尾、片头末帧与主片首帧、主片中间与结尾；检查 SRT 首条 +10s、末条不越界、章节连续无缝；最终响度约 −14.5 LUFS（实测约 −14.6）、TP≤−0.7。无片头母版、位移前 SRT/ffmeta 与 `logs/intro_merge_report.json` 留在 `build/`、`logs/`；`deliverables/` 只放最终片头版（v1.23.0：旧版不保留），最终回复交付片头版。
- 若明确启用了原有可选 H3 国风片头，则它放在固定10s品牌片头之后，不替换固定片头；按 §6.5 其余方式另行拼接并相应把总长、帧数、章节、SRT 再次顺延。
- `qa_video.py` 输出硬数字后再交付；无片头 180s 母版留在 `build/`；`deliverables/` 只留最终版（v1.23.0：旧版文件删除）。

### 6.6 封面：古字环绕版（v1.15.0，替换旧封面，默认必做）

- **时机**：成片 `qa_video.py` 通过后、`hanzi_project.py stage --set delivered` 之前；**不再用成片抽帧当封面**。封面输出 `deliverables/汉字【X】（总结）_封面.jpg`（v1.23.0 命名；`make_cover.py` 默认取 `script.json` 的 `summary`，`--out` 可覆盖）；换封面/重修时旧封面文件直接替换（只留最终版）。
- **版式（硬要求）**：1920×1080；**中心 = 醒目的现代规范汉字**（约 420 px，金色渐变 `#fffaf0→#ffe6ad→#e8b86a→#b5762a` + 暗色 drop-shadow，`top≈514`，与上下节点留呼吸空间）；**周围 6–8 个节点环绕该字的古字前身**（甲骨/金文/简帛/小篆/正篆/异体/繁体形态；米色圆章 168 px + 金环 + 主标签 27 px + 副标签 20 px `#ffeccb`；轨道虚线与连线）；**左上官方分层 logo**（`logo_zhizhen_base.png` + `logo_zhizhen_lens.png`，350×76 @ 58,28）；**右上标题**（60 px 金 + 27 px 副标题）；**底部演变链**（如“甲骨文 → 金文 → 简帛 → 小篆 → 楷书 ｜ 从「辰」「曟」「䢅」到 晨”）；右下「字侦探事务所 · 汉字科普」。
- **背景**：与用户附件同风格的「黑底暖光甲骨」。有 MiniMax key → `make_cover.py --minimax-ref <本片真实甲骨照片>` 走 `minimax_image.py --endpoint edits`（`MiniMax-H3-Image`，2720×1536，n=1；提示词 `templates/cover/glyph-orbit/prompt_bg.txt`）；无 key/失败 → `--bg` 用本片已有开放授权甲骨照片；用户给了附件原图 → 存 `P/assets/cover/attachment.jpg` 后 `--bg` 指向它。背景为 AI 图像编辑生成时**必须披露**，不冒充文物照片。
- **内容边界（v1.21.0）**：**禁止借字/借形/拼合摹写**——节点只用 `glyph-sources.json` 已登记的开放授权**本字真摹写**或文字字形（`"kind":"text"`，正篆/异体/繁体/楷书/简化字）；本字在某阶段未见确证、或本片无开放摹写时**直接省略该节点**（不得用别的字顶替，不得写 `borrow`，`make_cover.py` 遇 `borrow` 直接报错）；**传承字没有独立繁体对子时不编造繁体**（如 晨 → 曟、䢅）；全片/封面/说明不得出现「借字」「借形」字样。
- **命令**：`python -B "<S>/scripts/make_cover.py" --project "<P>" --nodes "<P>/cover/nodes.json" --minimax-ref "<P>/assets/visual/<甲骨照片>.jpg" --region us`（`--bg` 复用背景；`--out`/`--work-dir`/`--name` 可调）。产出 `cover/cover.html`、`cover/cover_raw.png`、`deliverables/汉字【X】（总结）_封面.jpg`（JPEG q93，≤600 KB；默认名，v1.23.0）、`logs/cover_report.json`。
- **验收**：`vision_read` 复检 1–3 轮（初版 → 放大标签/去掉压字说明 → 缩小中心字/提亮副标签），确认中心字醒目、节点字形与主副标签清晰、无重叠/裁切/缺字/豆腐块、无借字/借形/拼合摹写节点；`制作说明.md` 追加“封面”一节（文件、背景来源与 AIGC 披露、节点来源与授权、MiniMax usage/耗时/重试/估算费用、验收结论）。细则与「晨」实战样例见 `references/15-cover-glyph-orbit.md`。

---

## 7. 费用与时长纪律

- 单字默认只发生主旁白 DeepSeek TTS 等基础用量；**不擅自调用 MiniMax 付费接口**。KFW 说明：汉字按 2 个计费字符，每次最多 10,000 计费字符；单价以官方或实际账单为准，并记录用量。
- 可选 MiniMax-H3 2K 输出约 **$0.13/秒**（以最新官方价目为准）；H3-Image 按 token 计费（$2.30/M 文本输入、$1.50/M 图片输入、$3.80/M 图片输出——2026 年标准价，需实时复核）。仅当用户明确启用并确认有效凭据/区域时使用；仍先记录估算范围，一次主生成，不盲目重试。
- 一次 9 秒 H3 + H3-Image + TTS 量级约 **$1.2–1.5**；15 秒 H3 约 **$2**。不要把“生成次数”当质量；成本花在能决定成片观感的地方。
- 交付说明中写：任务 ID、用量回执、耗时、估算费用、失败次数、是否重试；没有使用 MiniMax/H3 时明确写“未使用，0 费用”。
- **封面背景（v1.15.0）**：有 key 时默认自动调用 **一次** `MiniMax-H3-Image` edits（`/v1/images/edits`，2720×1536，n=1）把本片真实甲骨照片改成黑底暖光背景——属预算内默认允许（实测 15.2 s / total_tokens 14330（text 4198 / image in 6052 / image out 4080）≈ **US$0.034**，按 2026 标准价估算，以官方账单为准）；无 key / 调用失败不重试、不阻塞，改用已有开放素材。记录 provider/model/region/size/usage/耗时/重试/估算费用，并在 `logs/cover_report.json` 与 `制作说明.md` 披露 AIGC。

---

## 8. 不能做的事（红线）

- 不伪造历史引文/文献、不把猜测当定论、不编造统计数据；学术结论要核对至少一个权威印刷本/博物馆/学术来源。不能跳过「考据型资料页制作」或伪造资料页。
- 不未授权使用真人（尤其儿童）照片或上传给模型；不把儿童真实影像用于不当场景；不使用恐怖、暴力、成人化内容。
- 不把密钥、`.env`、带签名 URL、参考图 base64、家长信息写进 skill/日志/报告；不重复/打印用户粘贴的明文 key。
- 不冒充官方、不伪造名人代言、不伪造“AI 检测通过”。
- 交付目录 `deliverables/` 只留最终版（v1.23.0：重修后删除被替换的旧成片/旧封面/旧 SRT/旧文档；`build/` 等中间产物可保留）；不删用户的原始材料；写入前确认路径仍在 `P`；不把任何项目产物放 `W` 根/别的字目录/只读 `S`。
- 不并行写同一个汉字；不共用固定端口、共享 Chrome profile 或可变缓存；并行期间不用全工作目录恢复点。
- 不交付“未经抽帧/解码/响度/字幕检查”的成片；不交付读错多音字却未自动纠正/复核的配音；不交付刺耳、喧宾夺主的背景音乐。

---

## 9. 交付前检查清单（全部自动检查并打勾）

- [ ] **入口**：输入只有一个汉字；全程没有把默认值变成问题、没有等人工确认才继续；额外覆盖项（如有）满足。
- [ ] **目录与并行**：`P = W/<汉字>/`；`init` 状态存在且阶段最终为 `delivered`；本次所有项目文件都在 `P`，没有写到 `W` 根、别的字目录或 `S`；未与同字其他会话冲突。
- [ ] **考据交接**：加载并执行了 `考据型资料页制作`；`research/evidence-page/index.html`＋`assets/`、`evidence-dossier.html`、`fact-ledger.json`、`claims.csv`、`sources.csv`、`character-dossier.md`、`validation.md` 齐全；单文件真正可离线打开、图片已内嵌、无外部 CSS/JS/字体；引文与图片授权可查；不确定项未写成结论。
- [ ] 事实表 `claims.csv` 每条都有来源；成片/字幕没有超出证据的断言；台账、HTML、脚本与事实说明一致。
- [ ] **整体风格验收**：全片（标题、钩子、分镜、色彩、旁白、配乐、字幕）统一做到 **神秘、有趣、严谨**；悬念不是装神弄鬼，趣味不是低俗/无关卖萌，动画和比喻不误导字源，每个硬事实经得起查。
- [ ] 脚本时长：口播 + 停顿不超过 180.0 s；没有赶读或长时间空滞；无“成人化/危险动作”。
- [ ] 画面：1920×1080，30 fps，yuv420p，逐帧计数与设计一致；关键帧/转场各至少看 1 次。
- [ ] **固定品牌片头（v1.11.0）**：主交付已用 `prepend_intro.py` 在完整180s正片前加 `assets/intro/开头_去水印.mp4`，总 **190.000s/5700帧**、8章（片头0–10s + 原7章各+10s）；片头原声保留且交界0.25s交叉淡化无爆音；SRT全部+10s且无越界；`logs/intro_merge_report.json` `ok:true`，`qa_video.py` 190s/5700frames/8章通过；无片头母版留在 `build/`。
- [ ] **自动布局门禁**：`logs/stage_layout_check.json` 的 `ok:true`、`errors:[]`；覆盖所有 cue 稳定中点 + `box/align/visible` 规则；所有 `.abs` 和 inline 定位 no errors；引文/拼音不叠字；高亮框对应当前激活卡片；修复后已重渲染全片并重跑 QA（保留门禁前后截图与修复记录）。
- [ ] **笔顺字形门禁（v1.17.0）**：`logs/stroke_glyph_check.json` 的 `ok:true`、`errors:[]`（IoU ≥ 0.80、无 `glyph-flipped` / `hollow-fill-none` / `glyph-hollow-suspect` / `glyph-iou-low` / `stroke-paths-missing`）；笔顺 SVG 用 `templates/stroke-writer/` 或等效实现（`scale(1,-1) translate(0,-900)` y 翻转 + 实心轮廓 `fill` + median 遮罩逐笔书写，写完移除 mask）；抽 3 帧（书写中 / 刚写完 / 保持段）1:1 裁图确认方向正确、实心、计数正确；研究页主图与单笔卡片也正向；修完已重渲染整段笔顺可见帧→encode→prepend_intro→qa_video 并在 `制作说明.md` 写勘误节；详见 `references/17-stroke-glyph-gate.md`。
- [ ] 声音：主旁白为 DeepSeek TTS `stella` 女声（`voice_id: "stella"`），全片统一；若宣称关键词同帧须有实测依据，否则只验收句级对齐并如实写明；无爆音、无声飘、无第二个自动旁白；响度符合目标。
- [ ] **严格人工听审门禁（v1.20.0）**：`logs/listening_audit_check.json` 的 `ok:true`、`errors:[]`；`audio/listening-audit.csv` 覆盖全部口播 cue（无 `missing-cue`），每行有真实听审人姓名（无 `listener-not-human`）、`listened_full=yes`、可解析且不早于音频修改时间的 `listened_at`（无 `stale-listening`）、照实记录的 `heard_text`、多音字/风险词句的 `polyphone_heard`、`verdict` 仅 `ok/corrected`、`human_attestation` 为「本人亲耳逐句试听」；`corrected` 行有 `issue/action/retake_file/re_listened_at` 且复听晚于重录文件；**没有把 ASR/F0 当人工听审**；若确无真人听审条件，已在 `制作说明.md` 与最终回复中写明「人工听审未完成（阻塞项）」且未宣称通过（未伪造 `audio/listening-audit.csv`）；听审工作台 `audio/listening-workbook.html` 与听审表已归档进 `deliverables/`；返修后已重听并重跑时间轴→混音→门禁→重渲染→encode→片头→QA，`制作说明.md` 有听审/勘误节。
- [ ] **多音字读音门禁（v1.16.0）**：`logs/polyphone_audit_check.json` 的 `ok:true`、`uncovered:0`、`errors:[]`（内置多音字表全量扫描 `text`+`tts_text`，每条命中都在 `audio/pronunciation-audit.csv` 裁决，无 `pending/wrong/failed`）；没有「ASR 音近→判为读对」；`corrected` 行有 `f0_evidence`（`check_tone.py` 实测 Hz）或听审记录；被纠正的多音字字幕带「（拼音）」、引文卡/面板有注音行；返修后已重走 timeline→audio→门禁→重渲染→encode→片头→QA 并在 `制作说明.md` 写勘误节；详见 `references/16-polyphone-pronunciation-gate.md`。
- [ ] 背景音乐：默认是**柔声古筝主奏**的原创国风曲，清雅有韵味；古筝承担主旋律/滚奏/刮奏/滑音/泛音，箫/笛只少量点缀，无鼓点、钟琴、沙锤或噪声 riser 抢戏；如需名曲只用来源合规的公版传统动机并在说明中标注；**预混配乐 RMS 约 0.018–0.022（默认 0.020）、旁白时 ducking −8~−10 dB（默认 −9）、有效 RMS 约 0.008–0.014、SFX 总线 ×2.8（有效 RMS 约 0.006–0.010）**；已试听小样与成片，**人声绝对清楚、BGM 柔和且明显不盖旁白**。
- [ ] 字幕：SRT 条数 = 旁白句数；每条 `<start> --> <end>` 合法、无重叠；时间与剪辑后版本一致。
- [ ] 文件：最终 MP4 faststart、章节数与时间正确、元数据 title/artist/comment 合法；AIGC（如有 H3）已披露。
- [ ] 说明文档：提示词、模型、任务 ID、费用、耗时、授权、AIGC、测试结果与所有交付路径；明确写清考据资料页位置。
- [ ] 敏感信息：无 key、无个人照片、无带签名 URL；参考素材授权已确认。
- [ ] **v1.23.0 交付命名与只留最终版**：`deliverables/` 只存在最终版 6 件（`汉字【X】（总结）.mp4`、`…_字幕.srt`、`…_封面.jpg`、`…_考据资料页.html`、`…_脚本与事实核查.md`、`…_制作说明.md`；如启用 H3 开场另有开场件），无旧成片/旧封面/旧 SRT/旧文档；`script/script.json` 有 `summary`（10–25 字、吸引人且有趣、无 `\ / : * ? " < > |`）；`logs/deliverables_sha256.txt` 已写；源文件与中间产物在 `build/`、`research/` 等，临时/草稿与交付目录区分清楚。
- [ ] **v1.12 丰富度/素材/声线/互动**：总时长210–270s（3.5–4.5min，含10s片头）；`research/visual-sources/visual-sources.json` 有≥6–10张开放素材、至少3张真实文物/实景/手稿，逐项有author/license/source_page/local/sha且片上署名；成片中至少3张真实素材以推近/扫描/视差/书页/地图等动态出现；总声线3–4（Stella+配角），配角分布间隔≤35s、`voice-casting.json`/字幕speaker一致；至少3个预录互动问答（A/B/C、2–3秒倒计时/揭晓）；1–2次幽默三连梗并明确出现“点赞、评论、加关注”；更多动画、无未授权素材、无AI假文物冒充实物。
- [ ] **v1.13 自然互动、全片新Logo、朝代时间轴**：每处左上角（含复用旧母片重渲染帧/全部插叙/片尾）已是官方新logo层，无旧#seal/.bname；互动问题未重复刚说过答案，每段有承接/交回且插叙适量（3–5段）；历史视频有时间轴≥5站，每站含朝代+约数年代+字体+本字证据/限制（如陈甲骨只见東，不硬说陳已见）；金文小篆矢量标摹写，不混实物；详见`references/13-natural-bridges-and-timeline.md`。
- [ ] **v1.15 封面（古字环绕版）**：`deliverables/汉字【X】（总结）_封面.jpg` 存在（1920×1080、JPEG ≤600 KB），**中心是醒目的现代规范汉字**，**周围 6–8 个节点环绕该字的古字前身**（甲骨/金文/简帛/小篆/正篆/异体/繁体形态；只用已登记开放授权的本字真摹写或文字字形；**无借字/借形/拼合摹写节点、无 `borrow` 字段**，未见确证的阶段已省略该节点；传承字未编造繁体）；背景为与用户附件同风格的「黑底暖光甲骨」（有 key 用 MiniMax `MiniMax-H3-Image` edits 以本片真实甲骨照片为参考重制并记录 model/region/size/usage/耗时/重试/估算费用与 AIGC 披露；无 key 用已有开放素材/附件原图）；左上官方分层 logo、右上标题、底部演变链；`vision_read` 复检 1–3 轮无重叠/裁切/缺字；`logs/cover_report.json` 已写；`制作说明.md` 有“封面”一节；旧封面文件已删除（v1.23.0 只留最终版）；详见 `references/15-cover-glyph-orbit.md`。
- [ ] 最终回复只展示必须的文件与关键规格；别用“应该/大概”——给实测数字与 `P` 链接。

---

## 10. 最小示例：只发一个汉字

在 KFW 中选好工作文件夹 `W`，**模型保持默认的 `DeepSeek Flash`（KFW 默认；不要切到 `Auto` 或 `DeepSeek V4 Pro`）、思考强度保持默认 `Max`**，切到 Agent 模式，打开一个会话，直接发送：

```text
信
```

（也可以附上本技能后再只写一个字。）不需要再补充任何变量：Agent 自动 `load_skill("考据型资料页制作")`，在 `W/信/` 内完成证据分级资料页与事实台账，然后在同一个 `W/信/` 继续写 180 秒脚本、用 DeepSeek `stella` 逐句配音并审多音字、做画面/古筝主奏的国风配乐/混音/QA，最后在 `W/信/deliverables/` 交付成片与说明。

**并行**：同一个 `W` 再开另一个会话，只发 `茶`；两个会话各自在 `W/信/`、`W/茶/` 独立生产。不要把同一个字同时发到两个会话。完整操作/交接/恢复细节见 `references/00-single-input-and-parallel.md`。

---

*Skill 版本 1.23.1（本地技能版，非内置）· v1.23 交付命名 + 重修只留最终版：主片 `汉字【X】（总结）.mp4`、附属 `…_字幕.srt / …_封面.jpg / …_考据资料页.html / …_脚本与事实核查.md / …_制作说明.md`（`总结` 取 `script.json` 的 `summary`，10–25 字吸引人且有趣）；`deliverables/` 只留最终版，重修后删除旧成片/旧封面/旧 SRT/旧文档（`build/` 中间产物可保留）；`scripts/finalize_deliverables.py` 统一重命名 + 清理旧版 + sha256；`make_cover.py` 默认输出新格式名。· v1.22 字幕拼音 + AI 逐句听审：`build_srt.py` 默认每条字幕追加带调拼音行（`--pinyin-map` 覆盖多音字，`--require-pinyin` 校验）；`check_listening_audit.py` 默认 `--mode ai`（ASR 逐句听写，listener=AI听审·DeepSeek-ASR，human_attestation=AI逐句听审），`--mode human` 保留 v1.20.0 真人门禁。· 历史版本 1.21.0· v1.21 字形严谨性：**未见确证就写「未见确证」，禁止借字/借形/拼合摹写**——时间轴每站主视觉只能是该时期本字真摹写/文字字形，或 `.era-placeholder` 占位卡（未见确证 / 已见·无开放摹写），卡内不得放任何字形图片；`check_timeline_glyphs.mjs` 接受占位卡并对 `borrowed-glyph-forbidden` / `placeholder-with-image` / `placeholder-and-glyph-conflict` / `placeholder-missing-text` 阻断；`make_cover.py` 遇 `borrow` 直接报错，封面未见确证的阶段直接省略节点；全片/文档不得出现「借字」「借形」；模板 `glyph_timeline.template.json`、参考 14/15 同步重写。· v1.20 新增「严格人工听审门禁」：每条口播 cue 在混音/渲染/交付前必须由真人听审人逐句完整试听，并在 `audio/listening-audit.csv` 留痕（真实姓名、听审时间、听到的内容、多音字实际读音、`ok/corrected`、本人亲耳确认）；`scripts/check_listening_audit.py` 不 PASS 不得混音/渲染/交付；`scripts/make_listening_workbook.py` 生成离线听审工作台（内嵌每句音频）与 CSV 骨架；AI/ASR/脚本不得代填，无真人听审条件必须阻塞并如实告知，不得伪造或宣称通过；ASR/F0 只是机器预检（`references/16` §6）。· v1.19 新增 KFW 模型硬规则：KFW 默认即 `DeepSeek Flash`（`deepseek-flash`）+ `reasoning_effort=max`，直接沿用默认；全程禁止 `DeepSeek V4 Pro` / 任何 Pro 阶段 / `Auto`（Auto 的规划器固定用 Pro）；仅当会话被切到 Pro/Auto 时提醒用户切回默认 Flash Max。继承 v1.18 默认并行渲染与 5080 自愈（`render_html_frames.mjs`：每任务 4 worker、全局 16 排队、失败补帧/降并发/换 flags/回退默认 Chrome、`--report` 记录）；保留「笔顺字形门禁」（防「倒字 / 空心笔画」）：`templates/stroke-writer/` 实心笔顺组件（强制 y 翻转 + 实心轮廓 + median 遮罩逐笔书写）；`scripts/check_stroke_glyph.mjs`（真实渲染像素 IoU + DOM 实心检查，抓 `glyph-flipped` / `hollow-fill-none` / `glyph-hollow-suspect`）；`make_stroke_sheet.py` 单笔卡片补 y 翻转；`hanzi_strokes.py` 输出 `coord_system`；`references/17-stroke-glyph-gate.md`；与 `check_stage_layout.mjs` 并列的渲染前硬门禁。*

*历史版本：1.13.0（新官方动态logo覆盖全片、互动自然衔接、朝代时间轴、插叙减量提质，模板 `glyph_timeline.template.json`、参考13）；1.14.0（时间轴主视觉大号字形、`check_timeline_glyphs.mjs`，参考14；其中「借字」条款已被 1.21.0 作废）；1.15.0（古字环绕版封面替换旧封面：`scripts/make_cover.py`、`templates/cover/glyph-orbit/`、`references/15-cover-glyph-orbit.md`）；1.16.0（多音字读音门禁：`scripts/check_polyphone_audit.py`、`scripts/check_tone.py`、`references/16-polyphone-pronunciation-gate.md`）；1.20.0（严格人工听审门禁：`scripts/make_listening_workbook.py`、`scripts/check_listening_audit.py`、`templates/voice/listening-audit.template.csv`、`references/16` §6）；1.21.0（字形严谨性：未见确证就写「未见确证」，禁止借字/借形/拼合摹写；占位卡 `.era-placeholder`、`check_timeline_glyphs.mjs` 更新、`make_cover.py` 禁 `borrow`、参考 14/15 重写）；1.22.0（字幕拼音 + AI 逐句听审：`build_srt.py --pinyin`、`make_listening_workbook.py`、`check_listening_audit.py --mode ai`、参考 16 §6）；1.23.0（交付命名 `汉字【X】（总结）` + 重修只留最终版：`scripts/finalize_deliverables.py`、`deliverables/` 只留最终版、`make_cover.py` 默认新名）。*
