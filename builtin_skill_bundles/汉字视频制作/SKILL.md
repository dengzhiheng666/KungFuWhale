---
name: 汉字视频制作
description: "单字入口的汉字科普与教育视频全流程：用户只需输入一个汉字（如「医」），即自动调用「考据型资料页制作」完成证据分级与可核验引用，再在同一 <汉字>/ 文件夹继续剧本、分镜、DeepSeek TTS stella 女声、多音字逐句纠错与 180 秒成片。默认神秘、有趣、严谨；配乐为柔声低音量的古筝主奏国风曲（箫/笛仅少量点缀，不刺耳、不盖主旁白，可选公版名曲动机）；按字分目录隔离，可在 KFW 并行制作多个汉字。"
---

# 汉字视频制作（Hanzi Video Production）

**Tools in this app:** `read_file`, `grep`, `glob`, `write_file`, `edit_file`, `run_command`, `ask_user`, `text_to_speech`, `speech_to_text`, `web_search`, `web_fetch`, `load_skill`.

> **单字入口（v1.5.0 最高优先级）**：**用户只需要输入一个汉字 `CHAR`（如「医」）**。这就是完整输入——不要先问 MiniMax API Key、Brief、风格、受众或请求确认分镜；立即自动加载「考据型资料页制作」完成考据，再在同一个 `W/<CHAR>/` 文件夹继续做到成片、QA 与交付。下文所有 Gate 都是自动检查点，不是等用户点头的关卡。若输入不是恰好一个汉字，才用一句话请用户只给一个汉字。

本 Skill 把“一个汉字的神秘档案”做成可验证、可复用、可自动化的教育影像。它来自一条已经完成的实战流水线：180 秒动态图形正片《一个字，两份档案：汉字「医」》＋ 15 秒 H3 国风皮影开场，共 195 秒；最终版在 `examples/yi-case-study/` 中有完整复盘。

> **一句话目标**：收到一个汉字 → 自动调取考据技能、建立独立汉字文件夹 → 查清事实 → 写一个好看的故事 → 对齐配音与画面 → 用 HTML/Canvas/H3 做成片 → 硬质检 → 交付带字幕、章节、考据资料和制作说明的成片。
> **默认交付**：`180.0 s` 正片（`1920×1080 / 30 fps / H.264 High / yuv420p + AAC 48 kHz stereo`；外挂 SRT，7 个章节；响度约 −14.5 LUFS，TP ≤ −1 dBFS）。**整体风格默认：神秘、有趣、严谨**（见 §0.2）。**主旁白默认用 DeepSeek TTS `stella` 女声（`voice_id="stella"`），全片统一，不再默认 MiniMax 男声；必须逐句审听多音字并自动纠错。背景音乐默认是原创古筝主奏的国风曲，柔声、清雅有韵味；箫/笛只作少量点缀，绝不让鼓点、钟琴、沙锤或噪声 riser 抢戏。人声必须绝对主导：配乐先归一至低 RMS 再在旁白时深 ducking，音量要明显低于并让位主旁白（见 §6.2.2）。** 单字默认**跳过**可选的 MiniMax/H3 国风动漫片头，只做 180 s；仅当用户明确要求片头且已有有效 MiniMax key、确认区域时才可选加 `10–15 s` 开场（常见总长 195 s，8 个章节）。

---

## 0. 单字入口、默认值与并行隔离（先读）

### 0.1 一个汉字就是完整输入（强制）

- **合法输入**：去掉首尾空白/成对引号后恰好一个 Unicode 汉字码位，记作 `CHAR`。用户只发「医」、或 `/汉字视频制作 医`、或附上技能后只写一个字，都直接开工。用户额外写的明确要求（如“竖屏”“重做配音”）作为覆盖项；不把单字入口变成问卷。
- **不要提问**：不索要 MiniMax Key、预算、受众、风格、时长、声线或人工确认；单字模式默认值已由用户授权。只在输入不是一个合法汉字，或额外覆盖项彼此矛盾时才问一句。
- **不要停在中间 Gate**：研究、脚本、配音、关键帧等每道 Gate 都自动自检并推进；只有缺必要凭据/工具、证据完全不足或出现无法自动修复的阻塞时，才保存现状并报告具体阻塞。不要把“先给我看分镜”当作默认停点。
- **付费边界**：单字默认不调用 `minimax_*.py` 等可选付费接口；主旁白走已配置的 DeepSeek TTS `stella`。可选 H3 分支默认关闭，见 §0.4。

| 项 | 单字模式默认 |
|---|---|
| `CHAR` | 用户给的唯一汉字，如「医」；文件夹名与项目名都用原字 |
| 工作文件夹 `W` | KFW 当前选择的工作目录；`P = W/<CHAR>/` 是所有项目文件的唯一根目录 |
| 考据 | **自动调取内置技能「考据型资料页制作」**；按它的证据分级与离线单文件要求，全部存入 `P/research/` |
| 成片 | 180.0 s 正片，1920×1080@30，H.264 High/yuv420p + AAC 48 kHz stereo，7 章节 |
| 语言 / 主旁白 | 简体中文；DeepSeek TTS `stella` 女声（`voice_id="stella"`）；逐句审听多音字并自动纠错 |
| 风格 | 神秘 · 有趣 · 严谨；素材与字源表述以证据为底线 |
| 配乐 | 原创/已授权、**古筝主奏的柔声清雅国风曲**；可嵌入合适且来源合规的公版传统名曲动机；箫/笛仅少量点缀，不用鼓点/钟琴/沙锤/噪声 riser；**低音量铺底、旁白时深 ducking、不盖主旁白** |
| 开场 | **默认跳过** MiniMax/H3 动漫片头；只做 180 s 正片（见 §0.4） |

### 0.2 整体风格（默认且贯穿全片）：神秘 · 有趣 · 严谨

- **神秘（气质与叙事）**：用“字侦探事务所 / 午夜档案 / 未解字形悬案”的档案悬疑感统摄标题、冷开场、镜头、色彩与旁白；靠问题、留白、节奏、线索编号与揭晓制造好奇。深青/墨黑/纸白/琥珀金/朱砂是默认色板。**神秘≠装神弄鬼**：不伪造千古之谜、不夸大争议、不用阴森恐怖/惊吓/血腥；答案必须由证据揭晓。
- **有趣（观看动力）**：把抽象知识变成可视化谜题、反差、悬疑短问、拟人化道具/档案卡、适时的小问角色与轻巧转场；每 20–30 秒给新信息、视觉变化或小反转。台词聪明、有画面感、可朗读；允许轻幽默，但不低俗、不用网络烂梗、不幼稚化，不靠与知识无关的卖萌/炫技拖时间。
- **严谨（事实底线）**：先证据后故事；每个硬事实能回指 `claims.csv` 与来源；严格区分古字形、本义、假借/引申、简化字、现代字形拆解；引文有出处/版本，不确定用“一种解释/有学者认为”；动画、比喻、字变 VFX 也不能暗示错误字源。**严谨≠堆术语**：把复杂证据讲得清楚、准确、有分寸。
- **冲突处理**：三者冲突时以真实和准确为底线；在事实边界内设计悬念与趣味。凡“有趣/神秘”需要编造字源、伪造引文、曲解证据或误导性机关，立即删掉重设计。每次审稿只问三句：**够神秘吗？够有意思吗？经得起查吗？**
- 这三项不是可选滤镜：标题/文案、七场节奏、分镜配色、旁白表演、配乐、字幕和最终 QA 都要逐项验收（详见 `references/03-script-and-storyboard.md`、`07-visual-motion-system.md`）。

### 0.3 文件夹、自动调用与并行（v1.5.0 强制协议）

详细操作与交接 schema 见 **`references/00-single-input-and-parallel.md`**。以下四条每次都必须执行：

1. **建唯一项目目录**：`W` 是 KFW 工作文件夹，`S` 是 `load_skill(name="汉字视频制作")` 输出里的内置技能只读路径，`P = W/<CHAR>/`。收到单字后先运行
   `python -B "<S>/scripts/hanzi_project.py" init --char <CHAR> --workspace "<W>"`。
   它只创建/补齐 `P` 的标准目录、`research/claims.csv` 与 `sources.csv` 表头、`.hanzi/project.json`；重复调用不覆盖已有文件，不写 `W` 内其他位置。
2. **自动调用考据技能**：下一步立即调用 `load_skill(name="考据型资料页制作")`，读完并照做；不再问主题/Brief。所有检索资料、来源快照、图片与授权清单、HTML 源版/单文件版、事实台账和验证记录都放在 `P/research/`。标准交接文件：`evidence-page/index.html`、`evidence-page/assets/`、`evidence-dossier.html`、`fact-ledger.json`、`claims.csv`、`sources.csv`、`character-dossier.md`、`validation.md`。在 KFW 做它的视觉测试时传 `output_dir="<CHAR>/logs/evidence-page-visual"`。
3. **在同一个 `P` 继续视频**：Gate 通过后才写脚本；后续 `script/`、`audio/`、`video/`、`opening/`、`build/`、`logs/`、`deliverables/` 全部留在 `P` 中。不新建第二个项目、不把输出放到 `W` 根目录、不覆盖旧版；修订在 `P` 内另起版本文件名。用 `hanzi_project.py stage --char <CHAR> --set <阶段>` 记录 `research → script → voice → visual → assembly → qa → delivered`。
4. **并行单位是汉字**：同一个 `W` 下，不同汉字各有 `W/<CHAR>/`，可以在 KFW 的多个会话里同时制作。所有读写用 `<CHAR>/...` 前缀（KFW 文件工具相对 `W`；`run_command` 每次 cwd 都是 `W`，`cd` 不跨调用保留）；缓存、字体、临时文件、Chrome profile 都留在各自 `P`，只读共享模板 `S` 和 `.env`。`render_html_frames.mjs` 自动选空闲端口并用独立 profile，勿指定共享端口；KFW `visual_test` 用 `output_dir` 收进本字目录。**同一个汉字不要同时开两个制作会话**；已有 `P` 时 `init` 安全续作，但不要删除/重写别的会话正在写的文件；并行期间不要用覆盖整个 `W` 的 KFW 全工作目录恢复点。

### 0.4 可选 MiniMax / H3 分支（默认关闭，不提问）

- 单字默认**不需要** MiniMax key，也不先问用户。只做 180.0 s 正片（HTML/CSS/Canvas 冷开场或直接进入内容）；不调用 `minimax_h3_video.py`、`minimax_image.py`、`minimax_tts.py`。没有 MiniMax API 不影响成片。
- 仅当用户**明确要求**做国风动漫/H3 片头或额外 MiniMax 声线，且已经在本机 `.env`/环境变量提供有效 key 时，才可选启用 `10–15 s` 片头（常见总长 195 s，`references/04`、`05`）。由用户自己填 key，不要求发到聊天、日志、报告或提交里；已贴出的明文 key 提醒撤销/换新，不复述。
- **国际版（US）**：`https://api.minimax.io` / `MINIMAX_API_KEY_US` / 脚本 `--region us`；**中国版（CN）**：`https://api.minimaxi.com` / `MINIMAX_API_KEY_CN` / `--region cn`。key、端点、环境变量与区域不可混用（混用会返回 `2049 invalid api key`）。版本不确定就不启用该可选分支，不默认按 US 调用。
- 主要旁白始终默认 DeepSeek TTS **`stella` 女声**；MiniMax 只影响可选片头/额外声线，不能因此把主旁白改成男声。用户未明确启用却没配 key 时，不报错卡住，直接按单字默认继续。

---

## 1. 七阶段工作流（必须按 Gate 自动推进）

详细步骤与产出物见 `references/01-workflow.md`；单字/路径/并行规则见 `references/00-single-input-and-parallel.md`。

| 阶段 | 必做 | 产出 / Gate |
|---|---|---|
| **1. 考据与事实核查（自动调用「考据型资料页制作」）** | 先 `load_skill(name="考据型资料页制作")` 并执行其全流程；先立证据后写故事；区分古字、本字、简化字、现代字形拆解；每个断言有来源。**不要把现代字形拆解当作造字本义**；不确定就写“一种解释/传统说法”。 | 全部在 `P/research/`：`evidence-page/index.html`＋`assets/`、真正离线单文件 `evidence-dossier.html`、`fact-ledger.json`、`claims.csv`（结论/证据/来源/置信度）、`sources.csv`、`character-dossier.md`、`validation.md`。Gate：每条硬事实能追溯来源；单页/单文件验证通过。详见 `references/02-hanzi-research.md`。 |
| **2. 脚本与 180 秒结构** | 用“冷开场钩子→身份核对→2–4 条线索→简化/年代→结案陈词”的七场结构；**全片统一神秘、有趣、严谨**：悬疑钩子与线索驱动，反差/小问/可视化谜题增添趣味，每个反转与金句都有证据支撑、不夸大。三幕节奏、每 20–30 s 有新信息或反转；台词可朗读，短句，金句可复述。 | `script/script.json`（cues：文本、语气、角色、时间）、`timeline.json`、`storyboard.md`、`captions.srt`；文案自检“够神秘？够有趣？经得起查？”。模板：`templates/full-180s/`。 |
| **3. 声音设计与 TTS** | **主旁白默认用 DeepSeek TTS `stella` 女声（`voice_id: "stella"`，KFW 调 `text_to_speech`）**：按 cue 逐句合成到 `P/audio/lines/`，记录实测每句时长来排时间轴。DeepSeek TTS 没有 speed/pitch/emotion 参数，也不返回逐字时间戳；停顿用标点和拆句，不发送 MiniMax 的 `<#…#>` 标签。**必须逐句审听多音字；读错立即自动改写 TTS 文本或拆句、只重录失败句并复核，直到通过（见 §6.2.1）。** MiniMax TTS 仅限用户明确要求的可选分支。 | `audio/lines/*.wav|mp3`、逐句实测时长、`audio/pronunciation-audit.csv`（多音字审核/纠错记录）、`voice-casting.json`，必要时对齐报告；MiniMax 可选路径另有 `*.subtitles.json`。模板：`templates/voice/`，参考：`references/06-voice-and-audio.md`。 |
| **4. 画面系统** | 设计统一的**神秘档案风**调色板（深青/墨黑/纸白/琥珀金/朱砂）、网格、字体、场景语言；用 HTML/CSS/Canvas + `setTime(t)`/`renderAt(t)` 逐帧渲染；`window.filmReady`/`overlayReady` 等 promise 后截图；**左上角品牌位固定使用用户提供的官方 logo 资源（静态图 `assets/brand/logo_zhizhen.png`；动态版为 base+lens 两层 + `logo-motion.js`，不得用 CSS 印章文字或 AI 重画替代）；全量渲染前必须跑 `check_stage_layout.mjs` 自动布局门禁（计算后位置/文字碰撞/高亮框对齐），失败阻断并自动返修，不进入渲染**。 | `video/stage/` 源码、`video/frames/` 每场景 K 帧（1920×1080@30fps）、`video/reviewed/` 联系表/审核帧；`logs/stage_layout_check.json` 必须 `ok:true` 且 `errors:[]`。参考：`references/07-visual-motion-system.md` §4.1。 |
| **5. 可选 H3 片头 / 严格字变 VFX（默认跳过；仅 §0.4 明确启用时）** | 默认没有用户明确 opt-in 就**跳过本阶段及开头的国风动漫**。启用时 H3 只生成“难用代码画的角色/场景”；中文标题、精确汉字、逐字配音由后期完成。片头 10–15 s：H3 像素材质 + 自定义 VFX 字变；**每个物体对应哪一笔**先写表再写代码。 | H3 任务/参考图/提示词、VFX 帧、片头 timeline、审核联系表。参考：`references/04-openings-guofeng-shadow.md`、`08-vfx-stroke-morph.md`；模板：`templates/openings/guofeng-shadow/`。 |
| **6. 混音、母带与成片拼接** | VO/音乐/音效分轨；**背景音乐默认选古筝主奏、清雅有韵味的原创国风曲，箫/笛只作少量点缀；不刺耳、不抢旁白**（见 §6.2.2）；旁白下压音乐（−8~−10 dB，默认 −9 dB）；**音效 SFX 总线 ×2.8（旧 ×0.95 太小），确保提示音/翻纸/盖章清楚**；两遍 loudnorm 至 −14.5 LUFS、TP −1 dBFS；默认只封装 180 s 正片；仅在启用可选片头时正片与片头分别造好后拼接。优先流复制（copy）保留正片。 | `audio/final_mix.wav`、`video/body_silent.mp4`、（可选 `intro_silent.mp4`）、`build/chapters.ffmeta`、最终 MP4、内嵌章节。参考：`references/06-voice-and-audio.md`、`09-assembly-chapters-qa.md`。 |
| **7. QA 与交付** | 逐帧计数/时长/解码/响度/字幕重叠/章节/快速启动；抽帧看每个转场与每句字幕；核对事实表与最终 SRT；写制作说明（提示词、任务号、用量、费用、授权、AIGC）。 | 通过 `references/09-assembly-chapters-qa.md` 的清单；用 `scripts/qa_video.py` 输出到 `P/logs/qa.json`；交付列入 `P/deliverables/`。 |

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
9. **一次只改一类变量**：重做时保留旧版，用新版本文件名；对比抽帧；先解决用户点名的核心问题，不顺手改坏已通过的部分。
10. **交付要可检验**：时长、帧数、分辨率、码率/采样率、LUFS、TP、解码错误、字幕条数、章节表、用量费用、授权与 AIGC 写进制作说明。
11. **考据先行且自动交接**：先真正读取并执行 `考据型资料页制作`，不以自己的记忆替代检索；`evidence-dossier.html` 与事实台账/claims/sources 必须在脚本前完成并一致。
12. **所有项目文件只在 `P = W/<CHAR>/`**：文件工具路径带 `<CHAR>/`，KFW 命令输出参数显式带 `<CHAR>/`；不写 `W` 根、不写到只读 `S`、不写别的字目录；旧版保留。
13. **并行安全**：不同汉字各占 `W/<CHAR>/`；不让两个会话同时写同一个字；不共用可变缓存/端口/Chrome profile；渲染用脚本自动端口；`visual_test` 用本字 `output_dir`；并行期间不用全工作目录恢复点。
14. **不靠肉眼发现布局 Bug（v1.7.0 硬规则）**：HTML/CSS 舞台的全量渲染前必须通过自动布局门禁 `scripts/check_stage_layout.mjs`（检查真实 computed style 与文字矩形）；不能用“截图看起来差不多”代替。`position` 覆盖、inline `left/top` 被 static 忽略、两段独立正文重叠、高亮/描边框未套住当前激活卡片都要自动报错并阻断。失败→修复 CSS/DOM→重跑门禁到绿→才允许全量渲染；重渲染后必须重跑 QA。门禁结果、关键帧截图与修复记录写入 `logs/` 与 `制作说明.md`。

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
   ├─ logs/                         qa.json、validation、evidence-page-visual/ 等验证证据
   └─ deliverables/                 *.mp4, *.srt, cover.jpg, 制作说明.md, 考据资料页副本
```

**最低交付清单**（均在 `P/deliverables/`）：`<片名>_180秒教育视频.mp4`、`<片名>_180秒_字幕.srt`、`<片名>_封面.jpg`、`<片名>_脚本与事实核查.md`、`<片名>_考据资料页.html`、`制作说明.md`；`P/research/` 保留原版与资源目录。可选启用片头时再加：`<片名>_开场版.mp4`、`<片名>_独立开场.mp4`、`<片名>_开场版_字幕.srt`、封面/角色设定。所有旧版本保留，不覆盖。

---

## 4. 快速命令索引（scripts/）

**路径约定**：`S` = `load_skill(name="汉字视频制作")` 给出的内置只读路径；`<汉字>` = 用户输入的字；从 `W` 运行，所有输出都写 `<汉字>/...`。KFW 的 `run_command` 每次在 `W` 启动，例：`python -B "<S>/scripts/hanzi_project.py" init --char 医 --workspace "<W>"`。下表为简洁用 `S/` 与 `<汉字>/` 占位，实际执行时替换为完整路径。

| 任务 | 命令 / 模板（项目产物一律在 `<汉字>/`） |
|---|---|
| 初始化/恢复项目 | `python -B "<S>/scripts/hanzi_project.py" init --char <汉字> --workspace "<W>"` → 建目录、表头、`.hanzi/project.json`；`stage --char <汉字> --set script` 更新阶段 |
| 读取 `.env`（不打印 key） | `from scripts.env import minimax_settings; base, key, key_name = minimax_settings("us")`（仅用户明确启用的可选 MiniMax 分支；US=`MINIMAX_API_KEY_US`，CN=`MINIMAX_API_KEY_CN`） |
| 取任意汉字的真实笔画轮廓＋笔顺 | `python -B "<S>/scripts/hanzi_strokes.py" --char <汉字> --out-dir "<汉字>/research/stroke-study/cache"` |
| 生成字形笔画研究页 | `python -B "<S>/scripts/make_stroke_sheet.py" --char <汉字> --out-dir "<汉字>/research/stroke-study/cache" --out "<汉字>/research/stroke-study/<汉字>_strokes.html"` |
| **主旁白（默认）：DeepSeek Stella 女声** | KFW 调 `text_to_speech`：每句 `{"text":"…","voice_id":"stella","output":"<汉字>/audio/lines/c01.wav","format":"wav"}`；独立环境用 DeepSeek `POST /v1/tools/tts`。**不要用 `tide` 当主旁白。** |
| 可选：MiniMax TTS（仅明确启用） | `python -B "<S>/scripts/minimax_tts.py" --lines-json "<汉字>/audio/lines.json" --out-dir "<汉字>/audio/tts/" --region us ...`；默认不调用 |
| 可选：H3-Image / MiniMax-H3（仅明确启用） | 需有效 key 与区域；输出放 `<汉字>/opening/`；默认不调用，见 §0.4 |
| HTML/Canvas 逐帧渲染（并行安全） | `node "<S>/scripts/render_html_frames.mjs" --html "<汉字>/video/stage/film.html" --out "<汉字>/video/frames" --fps 30 --frames 5400 --hook setTime`；自动选端口与独立 profile，**不要传共享 `--port`** |
| SRT 位移/合并/校验 | `python -B "<S>/scripts/build_srt.py" --from-srt "<汉字>/script/body.srt" --out "<汉字>/deliverables/final.srt"`（可选启用片头时 `--shift 15 --prepend ...`） |
| 两遍 loudnorm 母带 | `python -B "<S>/scripts/loudnorm_master.py" --in "<汉字>/audio/raw.wav" --out "<汉字>/audio/final_mix.wav" --I -14.5 --TP -1.0` |
| 最终拼接/章节/元数据（可选片头时） | `python -B "<S>/scripts/assemble_final.py" --intro-video "<汉字>/build/intro_silent.mp4" --body-video "<汉字>/video/body_silent.mp4" ... --out "<汉字>/deliverables/final.mp4"` |
| 质检报告 | `python -B "<S>/scripts/qa_video.py" "<汉字>/deliverables/final.mp4" --expected-duration 180 --frames 5400 --srt "<汉字>/deliverables/final.srt" --json "<汉字>/logs/qa.json"` |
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
| HTML/CSS/Canvas 动画与逐帧渲染 | `references/07-visual-motion-system.md` |
| 做“箭袋/箭→汉字”式严格笔画 VFX | `references/08-vfx-stroke-morph.md` |
| 拼接、章节、SRT、QA、交付 | `references/09-assembly-chapters-qa.md` |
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
- 每个 stage 暴露 `window.setTime(t)`（或 `renderAt(t)`）和 ready promise（`window.filmReady/overlayReady/vfxReady`）。`render_html_frames.mjs` 用 headless Chrome 在 1920×1080 下逐帧截图。
- **强制自动布局门禁（v1.7.0，全量渲染前）**：运行
  `node "<S>/scripts/check_stage_layout.mjs" --html "<汉字>/video/stage/index.html" --timeline "<汉字>/script/timeline.json" --spec "<汉字>/script/stage_checks.json" --shots "<汉字>/logs/stage_layout_shots" --json "<汉字>/logs/stage_layout_check.json"`。必须 `ok:true, errors:[]`；失败则禁止全量渲染并自动修到通过，不靠人工读图兜底。
- **门禁必须覆盖的缺陷族**：① `.abs` 类元素被后写 CSS（如 `.quote{position:relative}`）覆盖成 relative；② 带 inline `left/top/right/bottom` 但 computed `position:static`（如高亮框缺 `abs`/`position:absolute`）；③ 两个独立正文文字块重叠（含引文卡与下方解释/拼音叠字）；④ 在 `stage_checks.json` 声明的 `box` 位置/尺寸不符、`align` 高亮框/描边未包住当前激活卡片、`visible` 必显元素缺失；⑤ 生成的关键帧截图空缺/异常小。结构检查是硬门禁，截图只是证据，不是人工替代。
- **检查规格**：在 `P/script/stage_checks.json` 给每个易错状态写断言（`box` 期望坐标/宽高、`align` 高亮框与目标卡、`visible`）；时间点用每个 cue 稳定中点，加上每个高亮/引文入场后的稳定帧。门禁默认记录每个 cue 中点，不要把过渡中间帧的预期交叉淡入当错误。大号装饰字与正文邻接记为警告；正文（字号 <180px）重叠是 error。连续排列的卡片高亮框必须绝对定位并随激活卡片移动：可用 `data-card-index`/`data-glow-index` 配对参与 `align`。
- **硬门禁执行顺序**：布局门禁 PASS → 全量 `render_html_frames.mjs`（自动端口/独立 profile）→ 编码静音视频 → 混音/封装 → `qa_video.py` → 抽帧归档 → 交付。任何一次 DOM/CSS 修复后必须重新渲染全片并重跑 QA，不能只改补丁帧或只跑旧 QA。
- **并行**：渲染器默认自动申请空闲调试端口，并在 `--out` 同级的 `.runtime/` 下为每次调用建带 PID/随机 UUID 的 Chrome profile，结束清理；不要手动固定 `--port 9390` 或共用 `--profile-dir`。不同汉字的 `--out` 必须是各自的 `<汉字>/video/frames`。如显式指定 `--port`/`--profile-dir`，自行保证跨并发唯一。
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

### 6.2.1 多音字逐句审核与自动纠正（强制）
- **先建风险表**：对全片每句台词筛查多音字，重点是目标汉字、人名/地名/专名、古书引文、成语、数字与单位（如「中」在“中国/中间”读 zhōng，在“中奖/命中”读 zhòng；以词典、词义和事实核查为准）。逐条写清“句子 + 字/词 + 此处正确读音 + 依据”，写到 `<汉字>/audio/pronunciation-audit.csv`，模板见 `templates/voice/pronunciation-audit.template.csv`。
- **逐句认真过一遍，不得只抽检或只看文本**：每句合成后按预期读音逐条审听核对（可用可靠听审工具/人听；ASR 只作辅助，因为 ASR 常把同字异读归一成同一个字，不能单凭转写文本判定读对）。记录实际读音、依据与状态 `pending / ok / wrong / corrected / failed`。
- **发现错误→自动纠正，不等用户提醒**：立即只重录该句并将其标为 `wrong`；先改写 TTS 文本的上下文或换成同义、读音无歧义的词，或拆成更短句；仍错则换另一种改写（必要时 TTS 文本用同音字提示），**字幕/事实文案保持原字原意**，不要改字幕来迁就错读。重录后必须重新审核，通过后标 `corrected` 并写 `retry_count`、新旧音频路径。每句自动重试上限 3 次；失败句的时长、时间轴、字幕与混音要随之更新。纠正后的版本经审核通过才能进入最终混音/成片；若 3 次仍读错，先用无歧义改写避开该词，再无法解决才列出具体句和读音问题给用户，绝不把错读版本标为通过。
- 自动重录属于标准配音修正，不需要逐次征求确认；仍记录每次的计费字符、尝试次数和最终文件，不覆盖旧版。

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
- 片头/正片**各自**先做成 1920×1080@30、同 codec 参数的静音 H.264；concat demuxer `-c copy` 拼视频（只做 180s 正片时跳过拼接）。所有文件都在 `P`。
- 音频单独 `concat`，一次性 AAC 256 kbps stereo；最后统一加章节、metadata、faststart。
- SRT 给正片的每条时间码加片头时长（如 +15.000 s）；检查无重叠、无越界。
- 用 `qa_video.py` 输出硬数字后再交付。

---

## 7. 费用与时长纪律

- 单字默认只发生主旁白 DeepSeek TTS 等基础用量；**不擅自调用 MiniMax 付费接口**。KFW 说明：汉字按 2 个计费字符，每次最多 10,000 计费字符；单价以官方或实际账单为准，并记录用量。
- 可选 MiniMax-H3 2K 输出约 **$0.13/秒**（以最新官方价目为准）；H3-Image 按 token 计费（$2.30/M 文本输入、$1.50/M 图片输入、$3.80/M 图片输出——2026 年标准价，需实时复核）。仅当用户明确启用并确认有效凭据/区域时使用；仍先记录估算范围，一次主生成，不盲目重试。
- 一次 9 秒 H3 + H3-Image + TTS 量级约 **$1.2–1.5**；15 秒 H3 约 **$2**。不要把“生成次数”当质量；成本花在能决定成片观感的地方。
- 交付说明中写：任务 ID、用量回执、耗时、估算费用、失败次数、是否重试；没有使用 MiniMax/H3 时明确写“未使用，0 费用”。

---

## 8. 不能做的事（红线）

- 不伪造历史引文/文献、不把猜测当定论、不编造统计数据；学术结论要核对至少一个权威印刷本/博物馆/学术来源。不能跳过「考据型资料页制作」或伪造资料页。
- 不未授权使用真人（尤其儿童）照片或上传给模型；不把儿童真实影像用于不当场景；不使用恐怖、暴力、成人化内容。
- 不把密钥、`.env`、带签名 URL、参考图 base64、家长信息写进 skill/日志/报告；不重复/打印用户粘贴的明文 key。
- 不冒充官方、不伪造名人代言、不伪造“AI 检测通过”。
- 不覆盖旧版；不删用户的原始材料；写入前确认路径仍在 `P`；不把任何项目产物放 `W` 根/别的字目录/只读 `S`。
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
- [ ] **自动布局门禁**：`logs/stage_layout_check.json` 的 `ok:true`、`errors:[]`；覆盖所有 cue 稳定中点 + `box/align/visible` 规则；所有 `.abs` 和 inline 定位 no errors；引文/拼音不叠字；高亮框对应当前激活卡片；修复后已重渲染全片并重跑 QA（保留门禁前后截图与修复记录）。
- [ ] 声音：主旁白为 DeepSeek TTS `stella` 女声（`voice_id: "stella"`），全片统一；若宣称关键词同帧须有实测依据，否则只验收句级对齐并如实写明；无爆音、无声飘、无第二个自动旁白；响度符合目标。
- [ ] 多音字审核：`audio/pronunciation-audit.csv` 覆盖全片风险字/词，每项有预期读音、检查结果和状态；所有 `wrong` 已自动改写/重录并复核为 `ok/corrected`，无 `pending/wrong/failed` 进入成片；审核不只依赖 ASR 文本。
- [ ] 背景音乐：默认是**柔声古筝主奏**的原创国风曲，清雅有韵味；古筝承担主旋律/滚奏/刮奏/滑音/泛音，箫/笛只少量点缀，无鼓点、钟琴、沙锤或噪声 riser 抢戏；如需名曲只用来源合规的公版传统动机并在说明中标注；**预混配乐 RMS 约 0.018–0.022（默认 0.020）、旁白时 ducking −8~−10 dB（默认 −9）、有效 RMS 约 0.008–0.014、SFX 总线 ×2.8（有效 RMS 约 0.006–0.010）**；已试听小样与成片，**人声绝对清楚、BGM 柔和且明显不盖旁白**。
- [ ] 字幕：SRT 条数 = 旁白句数；每条 `<start> --> <end>` 合法、无重叠；时间与剪辑后版本一致。
- [ ] 文件：最终 MP4 faststart、章节数与时间正确、元数据 title/artist/comment 合法；AIGC（如有 H3）已披露。
- [ ] 说明文档：提示词、模型、任务 ID、费用、耗时、授权、AIGC、测试结果与所有交付路径；明确写清考据资料页位置。
- [ ] 敏感信息：无 key、无个人照片、无带签名 URL；参考素材授权已确认。
- [ ] 旧版本与源文件保留；临时/草稿与交付目录区分清楚。
- [ ] 最终回复只展示必须的文件与关键规格；别用“应该/大概”——给实测数字与 `P` 链接。

---

## 10. 最小示例：只发一个汉字

在 KFW 中选好工作文件夹 `W`、切到 Agent 模式，打开一个会话，直接发送：

```text
信
```

（也可以附上本技能后再只写一个字。）不需要再补充任何变量：Agent 自动 `load_skill("考据型资料页制作")`，在 `W/信/` 内完成证据分级资料页与事实台账，然后在同一个 `W/信/` 继续写 180 秒脚本、用 DeepSeek `stella` 逐句配音并审多音字、做画面/古筝主奏的国风配乐/混音/QA，最后在 `W/信/deliverables/` 交付成片与说明。

**并行**：同一个 `W` 再开另一个会话，只发 `茶`；两个会话各自在 `W/信/`、`W/茶/` 独立生产。不要把同一个字同时发到两个会话。完整操作/交接/恢复细节见 `references/00-single-input-and-parallel.md`。

---

*Skill 版本 1.10.0 · 单字入口/自动考据/并行隔离；v1.7.0 渲染前自动布局硬门禁；v1.8.0 配乐更低、音效更清楚；v1.9.0 左上角换成官方透明 logo；v1.10.0 放大镜定时轻摆动效（每 7 秒一次、1.8 秒，setTime 确定性驱动）。模板中未包含任何 API key、个人照片或儿童素材。*
