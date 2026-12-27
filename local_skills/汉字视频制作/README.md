# 汉字视频制作 · 汉字教育视频制作 Skill（Hanzi Video Production）

一个可移植的 **Agent Skill**：把任意汉字做成有考据、有事实核查、有故事、有配音配乐、可验证交付的教育视频。适用于 Claude Code、GitHub Copilot、Codex、Cursor、Cline、Windsurf，以及以本地技能方式提供本技能的 **KFW（功夫鲸）** 等能读取文件并执行脚本的 coding agent。

- **v1.23.1 本地技能打包**：本技能由 KFW 安装器作为**本地技能**安装到 `%USERPROFILE%\.kungfu\skills\汉字视频制作`（可在设置中编辑；已有副本不覆盖），不再注册为内置技能；`load_skill(name="汉字视频制作")` 输出中的 `Path:` 即下文 `S`。

- **v1.23.0 交付命名 + 重修只留最终版（最高优先级）**：交付物统一命名——主片 `汉字【X】（总结）.mp4`；附属同前缀加后缀 `…_字幕.srt`、`…_封面.jpg`、`…_考据资料页.html`、`…_脚本与事实核查.md`、`…_制作说明.md`。`总结` 取 `script/script.json` 的 `summary` 字段：由考据结论写的一句 10–25 字、吸引人且有趣的总结（可含逗号、破折号，如「三个狗，一阵风——本义是跑，后来才成了风」），不得含 `\ / : * ? " < > |` 与换行。**`deliverables/` 只留最终版**：任何重修/返修（改字、重录、重渲染、重封装、换封面）完成后删除被替换的旧成片、旧封面、旧 SRT、旧文档，不再「旧版保留不覆盖」；`build/`、`video/frames/`、`audio/`、`logs/` 等中间产物与门禁证据可保留以便复现。`python -B "<S>/scripts/finalize_deliverables.py" --project "<P>"` 统一重命名 + 清理旧版 + 写 `logs/deliverables_sha256.txt`；`make_cover.py` 默认输出 `deliverables/汉字【X】（总结）_封面.jpg`。
- **v1.19.1 KFW 模型硬规则（最高优先级）**：在 KFW 中执行本 skill，**全程只用 `DeepSeek Flash`（模型 ID `deepseek-flash`）+ 思考强度 `max`（`reasoning_effort=max`）**；禁止 `DeepSeek V4 Pro`/`deepseek-v4-pro`、任何 Pro 阶段、以及 `Auto`（KFW 的 Auto 固定用 Pro 规划器，即使执行阶段选了 Flash 也已经调用过 Pro）。**KFW 默认即 DeepSeek Flash + max，本 skill 直接沿用默认，无需额外手动选择**；只有当前会话被切换到 Pro/Auto 时，skill 会提醒先切回默认 Flash Max，不用 Pro/Auto 开工。此规则只限制驱动 skill 的主 LLM，不改变 DeepSeek TTS `stella` 旁白、ASR、可选图像/视频模型或脚本配置。
- **v1.20.0 严格人工听审门禁（最高优先级，机器预检不能代替人耳）**：每条口播 cue 在混音/渲染/交付前，必须由**真人听审人**逐句完整试听，并在 `audio/listening-audit.csv` 留痕（真实姓名、`listened_at` 不早于该句音频修改时间、`listened_full=yes`、`heard_text`、多音字/风险词句的 `polyphone_heard`、`verdict` 仅 `ok`/`corrected`、`human_attestation`「本人亲耳逐句试听」；`corrected` 行须有 `issue/action/retake_file/re_listened_at`）。`scripts/check_listening_audit.py` 不 PASS 不得混音/渲染/交付（`logs/listening_audit_check.json` 必须 `ok:true`）。`scripts/make_listening_workbook.py` 生成离线单文件听审工作台 `audio/listening-workbook.html`（内嵌每句音频、连续播放、逐句填写、导出 CSV）与 `audio/listening-audit.csv` 骨架；模板 `templates/voice/listening-audit.template.csv`。**ASR（`speech_to_text`）与 F0（`check_tone.py`）只是机器预检/烟雾报警，不能替代人工听审；AI/ASR/脚本不得代填（`listener-not-human`）；没有真人听审条件时必须停在混音/渲染前，在 `制作说明.md` 与最终回复写明「人工听审未完成（阻塞项）」，不得伪造记录或宣称通过。** 任何重录后该句必须重新听审。详见 `references/16-polyphone-pronunciation-gate.md` §6。
- **v1.18.0 默认并行渲染（本地 HTML/Canvas 成片）**：`scripts/render_html_frames.mjs` 默认每任务 **4 个独立 Node+Chrome worker 进程**，优先强制 **NVIDIA RTX 5080**（`--force_high_performance_gpu` + adapter 校验）；失败只补缺失帧并自动降并发/换 flags，最后回退 Chrome 默认适配器（本机 Intel）。同一机器所有本脚本调用共享 **全局 16 worker 上限**，超出自动排队；默认每任务 4 = 4 个视频×4=16 可并发，不是每个视频 16。每次尝试写 `--report`；成功帧校验后统一提交，最终失败保留旧帧。强制 5080 可能有极小抗锯齿差异（肉眼无感、不保证逐字节一致）；需要严格一致用 `--gpu intel`。只影响本地逐帧渲染，不提升云端 MiniMax H3/TTS 并发。**必须调用本 skill 的 `scripts/render_html_frames.mjs`（v1.18.0+）；项目里旧的 `render_frames.mjs` 副本是单 worker、无 GPU flag，实测只用 Intel iGPU，禁止沿用。** 详见 `references/07` §4。
- **v1.5.0 单字入口：唯一必需输入是一个汉字。** 用户直接发「医」即可：不先问 Key / Brief / 风格 / 时长，自动 `load_skill("考据型资料页制作")` 做证据分级考据，再在同一个 `W/医/` 文件夹继续做到成片。所有考据资料、脚本、音频、帧、日志、交付与资料页副本都在该字文件夹内。
- **v1.13.0 反馈修正：全片新Logo、自然插话、朝代时间轴**：官方动态logo必须覆盖全片；复用旧母片时必须回旧stage替换品牌并重渲染全部旧母片帧，不能只在新插叙里用新logo。互动要问真问题（偏好/预测/未揭晓或分歧），绝不再问前几十秒已经回答过的事实；少而精（3.5–4.5min放3–5段），每段接住上一段、交代新实物/观点/笑点、再交回正片；陈v7删掉重复的“双耳旁/淮阳”问答，只留真迹、三连梗、时间轴与片尾小纸条。历史字源片必须带朝代时间轴（朝代+大致年代+字体+本字证据/限制）：甲骨商晚期约前1250–前1046→商周至战国金文约前11世纪–前221→秦—西汉初小篆→西汉—魏晋隶书（隶变）→魏晋—今楷书→1956简化/2013规范；甲骨已见「東」不等于「陳」已见。详见`references/13-natural-bridges-and-timeline.md`与`templates/glyph_timeline.template.json`。
- **v1.14.0 时间轴字形可见性（v1.21.0 修订：禁止借字/借形，未见确证就写「未见确证」）**：朝代时间轴每站主视觉只能是该时期**本字**字形，或「未见确证 / 已见·无开放摹写」占位卡（`.era-placeholder`），不得用甲骨/青铜器/书页照片占主位；单字字形渲染高度 140–160px，双字每字 100–120px、主字 135–150px，占位卡高度 140–160px，`object-fit:contain`，禁止裁切。甲骨/金文/小篆用公有领域/开放授权的本字字形并登记 `research/visual-sources/glyph-sources.json`；楷书/简化字用文字字形；**本字未见确证就直接标注「未见确证」（大字 + 「本片检索所及，未见确证」），禁止借字、禁止借形（不得放任何其它字或构件的字形）；已见但本片无开放摹写时放「已见·无开放摹写」占位卡并写出处；拼合摹写不得进入成片时间轴/封面**；不得用现代字体冒充古文字。渲染前跑 `scripts/check_timeline_glyphs.mjs`（已支持 `.era-placeholder`，并对 `borrowed-glyph-forbidden` / `placeholder-with-image` / `placeholder-and-glyph-conflict` / `placeholder-missing-text` 阻断）+ `check_stage_layout.mjs`，再抽六站帧 1:1 复核。详见 `references/14-timeline-glyph-visibility.md`。
- **v1.15.0 封面：古字环绕版（默认必做，替换旧封面）**：成片 QA 通过后、`stage=delivered` 之前，生成 1920×1080 封面 `<片名>_封面_古字环绕版.jpg`（JPEG ≤600 KB）——**中心是醒目的现代规范汉字**（约 420px 金色渐变 + 暗色投影），**周围 6–8 个节点环绕该字的古字前身**（甲骨/金文/简帛/小篆/正篆/异体/繁体形态；只用已登记开放授权的本字真摹写或文字字形；**禁止借字/借形/拼合摹写**，`nodes.json` 不得写 `borrow`（`make_cover.py` 遇 `borrow` 直接报错），本字未见确证或本片无开放摹写的阶段直接省略该节点；传承字不编造繁体），**背景是与用户附件同风格的「黑底暖光甲骨」**（有 MiniMax key 时默认用 `MiniMax-H3-Image` edits 以本片真实甲骨照片为参考重制一次，约 US$0.03；无 key 或用户给了附件原图则用 `--bg` 直接当背景），左上官方分层 logo、右上标题、底部字形演变链。**不再用成片抽帧当封面**，旧 `<片名>_封面.jpg` 保留不覆盖。一键：`python -B "<S>/scripts/make_cover.py" --project "<P>" --nodes "<P>/cover/nodes.json" --minimax-ref "<P>/assets/visual/<甲骨照片>.jpg" --region us`；`vision_read` 复检 1–3 轮；写 `logs/cover_report.json` 与 `制作说明.md`“封面”一节。详见 `references/15-cover-glyph-orbit.md` 与 `templates/cover/glyph-orbit/`。
- **v1.12.0 更丰富：真实素材 + 多角色 + 互动 + 三连（3.5–4.5分钟）**：不再固定3分钟，总长按内容210–270s（含10s片头）。写分镜前先网上采≥6–10张公版/CC0/CC BY/博物馆开放高清实图（至少3张真实文物/实景/手稿/古地图），逐项来源/作者/授权/sha 入 `research/visual-sources/visual-sources.json`，用推近/扫描/视差/翻页/地图定位等让真实图片动起来，并加拆字换装/倒计时/印章等图形动效；素材缺口且已有有效key时可在US$2/片内自动用便宜MiniMax图像/配音（不自动用昂贵H3；无key不阻塞，AI图不得冒充实物）。总声线3–4：Stella主旁白+阿查（活泼提问）+字灵小陈（吐槽追问）+老馆长（沉稳引文）；配角至少每25–35秒出现一次。每45–75秒一次A/B/C预录互动（2–3秒倒计时/揭晓），全片1–2次自然幽默的三连提醒（明确点赞、评论、加关注）。详见 `references/12-rich-visuals-audience.md` 与 `scripts/check_visual_sources.py`。
- **v1.11.0 固定 10 秒品牌片头（默认必加）**：所有新成片自动在完整 180 s 正片前拼接 `assets/intro/开头_去水印.mp4`，总时长 **190.000 s / 5700 帧 @30fps / 8 章**；用 `scripts/prepend_intro.py` 规范化片头（24fps→30fps、HEVC10→H.264 yuv420p）并 `-c copy` 主片视频，保留片头原声（+6dB）且交界 0.25s J-cut 交叉淡化，正片音轨顺延 10s，SRT/章节整体 +10s。**完整 180s 正片不裁短**。此版本为本地技能副本 `~/.kungfu/skills/汉字视频制作`（随安装器部署，也可复制到项目 `.kungfu/skills`），不再作为内置技能；主片内部 HUD 计时仍从 00:00 起。
- **自动考据交接**：`research/evidence-page/index.html`（原版+本地 assets）、`evidence-dossier.html`（真离线单文件）、`fact-ledger.json`、`claims.csv`、`sources.csv`、`character-dossier.md`、`validation.md`；不把现代字形拆解当字源，不把猜测写成定论。
- **可并行**：同一个 KFW 工作目录 `W` 开多个会话，分别只发不同汉字；每个字有 `W/<汉字>/` 的独立项目状态/缓存/帧/日志。内置逐帧渲染器（v1.18.0）默认每任务 4 个独立 Node+Chrome worker 进程、优先 RTX 5080 并自动回退 Intel；自动选空闲 CDP 端口与本字 `.runtime` 独立 Chrome profile，跨调用全局最多 16 worker 自动排队；KFW 的并发文件变更与 `visual_test` 输出也按会话/目录隔离。同一字只开一个制作会话。
- 默认结构：先交付 **180.0 s 正片**（1920×1080 / 30 fps / H.264 High yuv420p / AAC 48 kHz stereo）；单字默认**跳过**可选 MiniMax/H3 国风动漫片头，不调用 `minimax_*.py`、不询问 key。仅当用户明确要求片头且已有有效 MiniMax API Key（确认区域）时才可选加 **10–15 s 国风片头**（195.0 s 是含片头的实战档）。
- **左上角动态官方品牌 logo（v1.10.0）**：起跑台 `templates/full-180s/stage/` 用官方透明 logo 的分层版——底图 `logo_zhizhen_base.png` + 放大镜 `logo_zhizhen_lens.png`，`logo-motion.js` 通过 `setTime(t)` 每 7 秒让放大镜轻摆一次（1.8 秒：约 +8°/−6° 回正，镜片微微泛光），无 CSS timer/rAF，逐帧可复现。静态版 `logo_zhizhen.png` 保留作后备。模板 HTML 使用 `#brand-lockup/#brand-lens`，亮/暗场均有深色胶囊托底；复制起跑台时整目录连 `assets/brand/` 与 `logo-motion.js` 一起复制，旧 CSS 红印章/文字 logo 不再使用。
- **整体风格默认：神秘、有趣、严谨。** 以“字侦探事务所 / 午夜档案”式悬疑统摄标题、冷开场、色彩与旁白（深青/墨黑/纸白/琥珀金/朱砂）；每 20–30 秒用可视化谜题、反差、小问或轻巧转场给好奇点；所有事实、引文、字形与不确定性标注都须可追溯、有分寸。**严谨是底线**：神秘不等于装神弄鬼，有趣不等于低俗/无关卖萌，不能为剧情编造字源或夸大结论。
- **主要旁白默认：DeepSeek TTS `stella` 女声**（`voice_id: "stella"`；KFW 用内置 `text_to_speech`）。全片统一用女声，不再默认 MiniMax `Radio_Host` 男声；`tide` 是男声，只用于用户明确要求的引文/男声角色。DeepSeek TTS 不提供 speed/pitch/emotion 或逐字时间戳，按句合成后用实测时长对齐。
- **多音字读音门禁（v1.16.0，防「盛」类漏检）**：写完 `script.json` 用 `scripts/check_polyphone_audit.py` 内置 189 字多音字表全量扫描每句 `text`+`tts_text`，每条命中都要在 `audio/pronunciation-audit.csv` 裁决（预期读音+依据+`ok/corrected`，`--skeleton` 可生成待裁决表）；未裁决即门禁失败，不得混音/渲染。**ASR 转写与原文不同字＝疑似错读**（盛→圣），禁止「音近对应判为读对」；用 `scripts/check_tone.py` 做 F0 声调对照（阳平升/去声降，新旧措辞 `--compare`）并把 Hz 写进 `f0_evidence`。同音字提示选单音常见字、不造默认读另一音的常用词（「盛装」默认 shèngzhuāng→「成装」）；被纠正的多音字字幕写「字（拼音）」、引文卡/面板加注音行；返修后重走 timeline→audio→门禁→重渲染→encode→片头→QA 并在制作说明写勘误节。细则见 `references/16-polyphone-pronunciation-gate.md`。
- **笔顺字形门禁（v1.17.0，防「倒字 / 空心笔画」）**：Makemeahanzi 的 `strokes`/`medians` 是 **y 向上**，画进 SVG 必须包 `<g transform="scale(1,-1) translate(0,-900)">`（`viewBox="0 0 1024 1024"`），否则整字上下颠倒；每笔必须是**实心轮廓**（`fill:#0c2725; stroke:none`），禁止 `fill:none` + 粗 `stroke` 描轮廓（空心字）。逐笔书写直接用 `templates/stroke-writer/` 组件（强制翻转 + 实心轮廓 + median 粗线遮罩 + `stroke-dashoffset`，写完移除 mask，`writer.setTime(t)` 返回 `{done,total}`）。全量渲染前跑 `node "<S>/scripts/check_stroke_glyph.mjs" --html "<汉字>/video/stage/index.html" --data "<汉字>/video/stage/assets/<x>_strokes.js" --time <笔顺写完后的秒> --out "<汉字>/logs/stroke_glyph_check.json"`，必须 `ok:true`（IoU ≥ 0.80、无 `glyph-flipped` / `hollow-fill-none` / `glyph-hollow-suspect`）；`make_stroke_sheet.py` 主图与单笔卡片都已做 y 翻转。复盘与实测基准见 `references/17-stroke-glyph-gate.md`。
- **背景音乐默认是柔声古筝主奏、清雅有韵味、绝不盖旁白（v1.6.1）**：古筝担纲好听的五声旋律与滚奏/刮奏/按音滑音/句尾泛音；可在一个留白段落可选嵌入来源合规的公版传统名曲动机（如《渔舟唱晚》慢板主题、《高山流水》式流水刮奏），不整段照搬，不碰版权未明的现代创作或任何现成录音。箫、笛只作少量气声点缀；默认不用鼓点、钟琴、沙锤、噪声 riser 或重 pad 抢戏。**v1.8.0 二次按试听反馈平衡**：配乐先压到 RMS 约 **0.020** 再在旁白时 **ducking −9 dB**（有效 RMS 约 **0.0113**，比旁白活跃 RMS 0.13 低约 21 dB，仍偏大就降 premix 0.016 / duck −10 dB）；**SFX 总线 ×2.8（旧 ×0.95，约 +9.4 dB）**，有效 RMS 约 **0.0074**，提示音/翻纸/盖章清楚但不抢旁白。至少试听对比两个 15–30 s 古筝小样与最终混音，觉得硬就减 `bright`/音符密度/拨片 Attack/增益。
- **可选 MiniMax 默认关闭**：仅当用户明确要求片头/额外声线且已有有效凭据时按 **国际版（US）** 或 **中国版（CN）** 处理；端点、变量与脚本区域不同，不能混用。严禁在聊天/日志写明文密钥；用户只需自行写入本机 `.env`/环境变量。该可选分支不影响默认的 DeepSeek Stella 女声主旁白。
- 已沉淀三条可直接套用的生产线：
  1. **3 分钟正片**：七场结构、脚本/时间轴/分镜模板、字幕、HTML 动效启动台、QA 清单。
  2. **国风皮影开场**：MiniMax-H3 / H3-Image 提示词与脚本、逐字对齐、严格笔画 VFX worked example（箭袋→「医」）。
  3. **配音与声音**：默认 DeepSeek Stella 女声主旁白、**多音字审听/自动纠错表**、可选 MiniMax 声线、逐句实测对齐（可选逐字时间戳路径）、**古筝主奏的清雅国风原创配乐**/音效工具、响度母带。
- 不包含任何 API key、个人照片、儿童影像或带签名的临时 URL。

---

## 快速安装

### Claude Code
```powershell
# 项目级（推荐，可随仓库提交）
New-Item -ItemType Directory -Force .claude\skills\汉字视频制作 | Out-Null
Copy-Item -Recurse -Force 汉字视频制作\* .claude\skills\汉字视频制作\
```
然后把整个技能装好，在对话里直接发一个字（或附上技能后只发一个字）：`信`。无需补 Brief、Key 或“给我看分镜”等说明；它会自动考据并在 `信/` 文件夹内完成 180 秒成片。  
Claude Code 会从 `.claude/skills/<name>/SKILL.md` 自动发现；说明见 https://code.claude.com/docs/en/skills 。

### GitHub Copilot（VS Code / Visual Studio / coding agent）
支持 Agent Skills 的版本：把整个 `汉字视频制作/` 放进仓库的 `.github/skills/`（`.claude/skills/`、`.agents/skills/` 也会被 VS Code 识别）：
```powershell
New-Item -ItemType Directory -Force .github\skills\汉字视频制作 | Out-Null
Copy-Item -Recurse -Force 汉字视频制作\* .github\skills\汉字视频制作\
```
旧版 Copilot 或不支持 Skills 的入口：把 `adapters/github-copilot/copilot-instructions.md` 内容追加到 `.github/copilot-instructions.md`，并按 README 说明引用该 Skill 目录。也可以把 `adapters/github-copilot/prompt.example.md` 作为 prompt 使用。

### 通用 coding agent（Codex / Cursor / Cline / Windsurf / 其他）
1. 把 `汉字视频制作/` 复制到项目（如 `skills/汉字视频制作/`）。
2. 在 agent 的项目规则文件（`AGENTS.md`、`.cursor/rules/`、`.clinerules` 等）里加入一句：
   > 涉及汉字教育视频/配音/国风片头/3 分钟成片时，先阅读并遵循 `skills/汉字视频制作/SKILL.md`，再按其读取地图加载对应参考与脚本。
3. 或在首次对话中直接说：“请读取 `skills/汉字视频制作/SKILL.md` 并严格按它执行。”

**Skill 格式**：`SKILL.md` 顶部为 YAML frontmatter（`name`、`description`），其余为按需加载的 Markdown 指令、`references/`、`templates/`、`scripts/` 与 `assets/`；遵循 [agentskills.io](https://agentskills.io) 约定。不同 agent 的自动发现机制略有不同，但只要能读取文件，本包都可直接加载。

---

## 目录

```
汉字视频制作/
├─ SKILL.md                         # 主技能入口（先读这个）
├─ README.md                        # 安装、依赖、兼容性、快速开始
├─ manifest.json                    # 版本、文件数、依赖
├─ VERSION / CHANGELOG.md / THIRD_PARTY_NOTICES.md
├─ references/
│  ├─ 00-single-input-and-parallel.md # 单字入口、考据交接、分目录、KFW 并行/恢复
│  ├─ 01-workflow.md                # 七阶段、Gate、角色分工
│  ├─ 02-hanzi-research.md          # 汉字研究/事实核查/证据分级
│  ├─ 03-script-and-storyboard.md   # 180s 结构、脚本、分镜、字幕
│  ├─ 04-openings-guofeng-shadow.md # 国风皮影片头完整方法论
│  ├─ 05-minimax-api-cookbook.md    # H3 / H3-Image / TTS API 实测
│  ├─ 06-voice-and-audio.md         # 选角、TTS、对齐、配乐、混音
│  ├─ 07-visual-motion-system.md    # HTML 画面系统与逐帧渲染
│  ├─ 08-vfx-stroke-morph.md        # 严格笔画变形 VFX
│  ├─ 09-assembly-chapters-qa.md    # 拼接、章节、SRT、QA
│  ├─ 10-cost-privacy-compliance.md # 费用、授权、隐私、AIGC
│  ├─ 11-troubleshooting.md         # 同步/风格/费用/接口故障排查
│  ├─ 12-rich-visuals-audience.md   # 真实素材、多角色、互动、三连
│  ├─ 13-natural-bridges-and-timeline.md # 自然过渡、全片新 logo、朝代时间轴
│  ├─ 14-timeline-glyph-visibility.md # 时间轴字形可见性（140–160px；未见确证占位卡，禁借字/借形）
│  ├─ 15-cover-glyph-orbit.md       # v1.15.0 古字环绕版封面（替换旧封面）
│  ├─ 16-polyphone-pronunciation-gate.md # v1.16.0 多音字读音门禁（防「盛」类漏检）
│  └─ 17-stroke-glyph-gate.md       # v1.17.0 笔顺字形门禁（防倒字/空心笔画）
├─ templates/
│  ├─ research/                     # 事实卡、来源表、研究报告模板
│  ├─ full-180s/                    # script/timeline/storyboard/字幕/起跑 stage/QA
│  ├─ voice/                        # 声线表、lines.json、混音/音乐 starter
│  ├─ stroke-writer/                # v1.17.0 实心笔顺书写组件：stroke-writer.js/css、demo.html、README
│  ├─ cover/glyph-orbit/            # v1.15.0 封面模板：cover.template.html、prompt_bg.txt、nodes.example.json
│  └─ openings/
│     ├─ guofeng-shadow/            # 国风皮影开头模板＋提示词＋timeline＋worked VFX
│     └─ midnight-archive/          # 字侦探·午夜档案钩子模板
├─ scripts/                         # 可运行工具（hanzi_project.py 项目初始化、make_cover.py 封面生成）
├─ assets/sfx/                      # 自研音效（原创合成，约 1.7 MB）
├─ adapters/                        # Claude Code / GitHub Copilot / 通用接入说明
└─ examples/yi-case-study/          # 真实案例「医」：脚本、时间轴、复盘、验收数字
```

---

## 依赖与配置

| 依赖 | 用途 | 备注 |
|---|---|---|
| Python ≥3.10 | 大部分脚本 | `pip install requests numpy scipy pillow` |
| Node.js ≥22 | 逐帧渲染（`render_html_frames.mjs`） | 需要 Chrome/Chromium；用 `CHROME_PATH` 指定路径；v1.18.0 默认 4 worker、优先 NVIDIA、失败自动回退默认适配器 |
| `ffmpeg` / `ffprobe` ≥6 | 编码、响度、拼接、QA | 必须在 PATH（或设置 `FFMPEG_PATH`/`FFPROBE_PATH`） |
| **DeepSeek TTS（默认主旁白）** | 用 `voice_id: "stella"` 女声生成全片主要旁白 | KFW 直接调用内置 `text_to_speech`（用已配置的 DeepSeek 凭据）；独立环境需 `DEEPSEEK_API_KEY` 调 DeepSeek `/v1/tools/tts`。只读环境变量，不回显 key |
| MiniMax API Key（可选；v1.15.0 起用于封面背景） | ① 用户明确要求的 H3 国风片头、H3-Image、额外 MiniMax 声线；② **v1.15.0 封面背景**：有 key 时 `make_cover.py --minimax-ref <本片甲骨照片>` 默认调用一次 `MiniMax-H3-Image` edits（2720×1536，n=1，约 US$0.03）生成“黑底暖光甲骨”背景；**不是主旁白必需** | 单字入口**不询问、不启用**；无 key 时封面自动改用本片已有开放授权甲骨照片（`--bg`），不阻塞。仅用户明确要求片头时，才由其自行填本机 `.env`/环境变量：国际版 `MINIMAX_API_KEY_US`；中国版 `MINIMAX_API_KEY_CN`。不要把 key 发聊天/提交，版本不明确不启用。 |
| 中文字体 | 版式质感 | 推荐 Noto Serif SC + Noto Sans SC（Google Fonts，OFL）；也可用系统宋体/黑体。`templates/full-180s/stage/film.css` 有回退字体栈。 |

**默认主旁白：DeepSeek TTS `stella` 女声（不是 MiniMax 男声）：**

- KFW：用内置 `text_to_speech`，每句单独合成并指定本字路径，例如 `text="…"`, `voice_id="stella"`, `format="wav"` 或 `"mp3"`, `output="<汉字>/audio/lines/c01.wav"`。`stella` 是女声（全片主旁白）；`tide` 是男声，仅在用户明确要引文/男声时用。
- 独立环境：用 `DEEPSEEK_API_KEY` 调 DeepSeek `POST /v1/tools/tts`，`voice_id` 填小写 `stella`。凭据放 `.env`/环境变量，不在聊天或日志里输出。
- DeepSeek TTS **不支持** `speed`、`pitch`、`emotion` 参数，也**不返回逐字时间戳**；用标点和拆句控制节奏，按 cue 独立合成后读取实测 `duration` 排时间轴。关键词要精确同帧时用 ASR（KFW `speech_to_text` 等）或 forced alignment 实测；无法实测就只做句级对齐并如实说明，不虚称逐字同步。
- **读音审核（强制，v1.16.0 门禁）**：按 `templates/voice/pronunciation-audit.template.csv` 逐句标出多音字、此处正确读音、依据与 `f0_evidence`；`scripts/check_polyphone_audit.py` 用内置 189 字多音字表全量扫 `text`+`tts_text`（未裁决即阻断）；逐句听审 + `scripts/check_tone.py` F0 声调对照，不能只看 ASR 转写（同字异读会被归一；ASR 转写出不同字＝疑似错读，禁止「音近判为读对」）。读错立即自动改写 `tts_text`（无歧义同义表达/补上下文/拆句/单音同音字提示，不造默认读另一音的常用词）并只重录该句，最多 3 次，再复核到 `ok/corrected`；字幕保持原字原意并加「（拼音）」，引文卡/面板加注音行，不能把错读交付。
- 以下是**可选**的 MiniMax（仅用于国风片头与需要额外声线时）：

**可选 MiniMax API 有两个版本（仅用户明确启用时；版本/区域不明就不启用）：**

| 版本 | API base | `.env`/环境变量 | 脚本参数 |
|---|---|---|---|
| 国际版（US） | `https://api.minimax.io` | `MINIMAX_API_KEY_US` | `--region us` |
| 中国版（CN） | `https://api.minimaxi.com` | `MINIMAX_API_KEY_CN` | `--region cn` |

本 Skill 的接口实测以国际版为主；中国版目前仅 TTS 经本包实测，H3/H3-Image 的模型与参数以中国版官方文档/控制台为准。Key 与版本必须匹配，混用会返回 `2049 invalid api key`（实测）。

单字模式**不要发送这段询问**。只有用户主动说“加 MiniMax 国风片头/用额外 MiniMax 声线”时，才让其在本机 `.env`/环境变量配置并说明区域；若未配置就跳过可选分支，继续默认正片。

**单字默认路径**：不调用任何 `minimax_*.py` 付费接口；跳过 H3/H3-Image 国风动漫片头和 15 s 偏移，直接做 180.0 s 正片（7 章节、5400 帧；QA 用 `--expected-duration 180 --frames 5400 --expected-chapters 7`）。**主旁白仍用 DeepSeek TTS `stella` 女声（KFW `text_to_speech`）**；只有 DeepSeek TTS 也不可用时，才改用用户提供的旁白或其他可用 TTS。

> `.env` 只由脚本在内存中读取，不打印、不写日志。**不要把 `.env` 或密钥放进 Skill 包、提示词或聊天记录。**

---

## 常用脚本

| 脚本 | 说明 |
|---|---|
| `scripts/hanzi_project.py` | **单字项目入口**：`init --char 医 --workspace <W>` 创建/恢复 `W/医/` 标准目录、表头与 `.hanzi/project.json`（幂等、不覆盖）；`stage` 记录阶段，`status` 查考据交接缺项 |
| `scripts/env.py` | 读取 `.env` 的轻量函数（不覆盖已存在环境变量，不打印值） |
| `scripts/hanzi_strokes.py` | 下载/缓存 Makemeahanzi 数据，按汉字输出笔画轮廓+中线 JSON（及 JS 数据） |
| `scripts/make_stroke_sheet.py` | 生成某汉字的分笔编号/中线 SVG 研究页（事实核查 & VFX 对应表用；主图与单笔卡片均已 y 翻转） |
| `scripts/check_stroke_glyph.mjs` | **v1.17.0 笔顺字形门禁**：真实渲染截图 vs 正确翻转+实心参考掩码的 IoU（另算未翻转参考 IoU 抓倒字、覆盖率抓空心）+ DOM `fill` 检查；`glyph-flipped`/`hollow-fill-none`/`glyph-hollow-suspect` 即退出 1 阻断全量渲染 |
| `scripts/minimax_tts.py` | 可选 MiniMax TTS：逐行合成 mp3 + `.subtitles.json` + manifest；主旁白默认不用它，而用 DeepSeek `text_to_speech` 的 `stella` |
| `scripts/minimax_image.py` | MiniMax-H3-Image：文生图 / 参考图编辑，自动下载输出 |
| `scripts/minimax_h3_video.py` | MiniMax-H3 视频：text/reference/first_frame/first_last，轮询下载，无密钥/base64 日志 |
| `scripts/render_html_frames.mjs` + `scripts/cdp.mjs` | **v1.18.0 默认并行**：每任务 4 个独立 Node+Chrome worker、优先 NVIDIA RTX 5080，失败自动补缺失帧/降并发/换 flags/回退默认适配器（本机 Intel）；全局 16 worker 跨进程自动排队；`--report` 记录每次尝试（adapter、worker、错误、fallbackUsed），成功帧校验后统一提交。保留 `setTime`/`renderAt`、PNG/JPEG/透明；`--port`/`--profile-dir` 手动项仅限 `--workers 1` |
| `scripts/build_srt.py` | SRT 解析/位移/前置开场条目/校验 |
| `scripts/loudnorm_master.py` | 两遍 loudnorm 响度母带（默认 −14.5 LUFS / −1.0 dBFS） |
| `scripts/assemble_final.py` | 片头+正片静音视频流复制拼接、音轨拼接、章节/metadata/faststart |
| `scripts/qa_video.py` | 帧数/时长/流规格/章节/解码/LUFS/TP 报告 |
| `scripts/synth_instruments.py` | 原创合成乐器库（pluck/glock/bass/pad/kick/shaker/woodblock/rim/whoosh/sub boom） |
| `scripts/get_fonts.py` | 可选：从 Google Fonts 仓库下载 Noto Serif/Sans SC 可变字体（需联网） |

每个脚本都有 `--help`，请先看帮助再调用。API 脚本默认不会自动重试扣费。

---

## 模板怎么用

### A. 3 分钟正片（任何汉字）
1. 收到单字先 `python -B "<S>/scripts/hanzi_project.py" init --char <汉字> --workspace "<W>"`；再自动 `load_skill(name="考据型资料页制作")`，在 `<汉字>/research/` 完成证据分级、HTML 资料页、台账、`claims.csv`/`sources.csv`、验证；
2. 同一 `<汉字>/` 内复制/填写 `templates/full-180s/` 与 `script/script.json`；每条硬事实引用台账 claim id；按 `timeline.template.json` 建七场 180 s；生成 `storyboard.md`；
3. 主旁白用 DeepSeek `text_to_speech` `stella`，逐句输出 `<汉字>/audio/lines/`；逐句审听多音字并自动纠错；按实测时长对齐；**混音前必须过 v1.20.0 严格人工听审门禁**：`python -B "<S>/scripts/make_listening_workbook.py" --project "<汉字>"` 生成离线工作台与 `audio/listening-audit.csv` 骨架 → 真人逐句完整试听并导出 CSV → `python -B "<S>/scripts/check_listening_audit.py" --project "<汉字>"` 必须 PASS（无真人听审条件时阻塞并如实告知，不得伪造）；
4. 用 `templates/full-180s/stage/` 起跑，`render_html_frames.mjs` 逐帧渲到 `<汉字>/video/frames/`（默认 4 worker、优先 5080、失败自动回退；所有任务全局 16 上限自动排队；传 `--report` 并检查 `status:"ok"`）；按 `references/07` 做视觉；
5. 默认跳过 H3 片头；在 `<汉字>/` 内做古筝主奏的原创国风配乐（箫/笛少量点缀）、混音、loudnorm；按 `references/09` QA 与交付到 `<汉字>/deliverables/`。

### B. 国风皮影开头（10–15 s，H3 + 后期 VFX；默认关闭的可选分支，仅用户明确要求时）
`templates/openings/guofeng-shadow/README.md` 给出完整流程：
- H3-Image 把孩子/角色参考卡通化（真实儿童须有授权）；
- H3-Image 生成空戏台背景；
- H3 reference-to-video 生成 9 s 2K 国风卡通镜头（只取前 5.6 s 等）；
- 用 VFX（worked example：皮囊→匚、五箭→矢）做严格字变；
- 15 s 时间轴、旁白对齐、混音、片名与拼接。
`quiver_to_yi/` 里是完整可运行的「箭袋→医」VFX 源码（模板/案例）；要换汉字，先读 `references/08` 并按新字重写笔画映射，不要照抄语义。

### C. 配音与音乐
`templates/voice/README.md`：
- `voice-casting.template.json`：默认主旁白固定 DeepSeek `stella` 女声；可选 MiniMax 角色才记录试音/额外声线；
- `lines.template.json`：逐句台词与 provider/voice_id，主旁白 `provider: deepseek`, `voice_id: stella`；DeepSeek 用标点/拆句控节奏，`speed/pitch/emotion` 仅属于可选 MiniMax；
- `pronunciation-audit.template.csv`：多音字逐句审核/自动重录记录（必须全部 `ok/corrected`）；
- `listening-audit.template.csv`：**逐句人工听审表（v1.20.0）**——真人逐句完整试听留痕（真实姓名 / `listened_at` / `listened_full` / `heard_text` / `polyphone_heard` / `verdict` / `human_attestation`；`corrected` 行含 `issue/action/retake_file/re_listened_at`），由离线工作台 `audio/listening-workbook.html` 导出，`scripts/check_listening_audit.py` 门禁必须 PASS；
- 默认路径用实测时长做整句对齐（可选 MiniMax 才有逐字时间戳）；关键词精确对齐需 ASR/forced alignment 实测。另有可运行的 `mix_template.py` 混音结构和 `music_starter.py` 古筝主奏原创配乐起手式（15 s，好听的五声旋律，箫/笛少量点缀，不用鼓点/钟琴/沙锤）；
- `assets/sfx/` 已含 13 个自研短音效（thump、ding、whoosh、gavel、stamp…）。

### D. 旧版重做（“不太好，重做”）
读 `references/11-troubleshooting.md` 与 `examples/yi-case-study/`：
- 每次只改用户点名的核心问题；保留旧文件、另起新版本；
- 先量后改：历史 V6 上一版鹿角发光与旁白差 3 秒 → 新版拆句、按逐字时间戳对齐（差值 23 ms），而不是凭感觉调；这是旧版案例，当前 DeepSeek Stella 主路径按实测时长/ASR 对齐；
- 用户要“更专业/更严谨”时，用真实数据（如 Makemeahanzi 笔画）与可解释的映射表，不用“随机粒子成字”。

---

## 已验证的实战结果（可作为质量基线）

- 项目：《一个字，两份档案：汉字「医」》v1→v6，最终定稿为 **国风皮影版 V6**（用户确认“非常好”）。
- 独立开场 15.000 s / 450 帧；完整版 195.000 s / 5850 帧；1920×1080、30 fps、H.264 High、yuv420p；AAC 48 kHz stereo 256 kbps。
- 完整版实测 −14.6 LUFS / TP −0.8 dBFS / LRA 2.6 LU；独立开场 −14.5 LUFS / TP −0.9 dBFS；解码 0 错误。
- 51 条 SRT（6 条开场＋45 条正片），8 个内嵌章节，faststart。
- 关键对齐实测：「匚」7.150 s＝皮囊展平；「矢」9.720 s＝最后一笔完成；「医」11.200 s＝3D 金医爆点；「两」12.523 s ≈ 片名二行入场 12.53 s。
- 样例 H3 任务：`476385181630685`（9 s、2K、reference-to-video，一次成功、381.8 s）；更早的 H3 任务与用量、每轮成本都在 `examples/yi-case-study/case-study.md` 与制作说明里。
- 费用量级：国风皮影版新增约 **$1.27**（H3 视频 $1.17＋H3-Image 2 次约 $0.05＋TTS 约 $0.05）；此前各轮约 $1–$2。价格以官方实时价目为准。

---

## 兼容性与安全

- **Agent 兼容**：不使用任何 Claude/Copilot 专有语法；纯 Markdown 指令＋通用脚本。Claude Code/Copilot 支持 Agent Skill 时自动加载 SKILL.md；其他 agent 用 README 的规则文件片段指路即可。
- **无密钥**：包内不含 `.env` 与任何真实密钥；脚本只从环境/`.env` 读取。
- **无个人素材**：不包含任何用户上传照片、儿童影像或家庭插图。`templates/openings/guofeng-shadow/quiver_to_yi/assets/stage_closeup.jpg` 是为本文档另行生成的无人物 AI 戏台背景；VFX 代码与 prompt 中的人物均为占位符或由使用者自己授权提供的参考。
- **第三方数据**：汉字笔画数据来自 [Makemeahanzi](https://github.com/skishore/makemeahanzi)（`graphics.txt` / `dictionary.txt`）；下载前请阅读其仓库 `COPYING`/`LGPL`/`APL` 条款，Skill 不随包分发这些数据本体。`THIRD_PARTY_NOTICES.md` 有说明。
- **AIGC**：用 H3/H3-Image 的画面是 AI 合成；成片 metadata/说明要披露 AIGC、任务号和授权情况，不冒充实拍或官方作品。

---

## 快速自检

```powershell
python -B scripts/hanzi_project.py --help
python -B scripts/hanzi_strokes.py --char 医 --out-dir 医/research/stroke-study/cache  # 首次会下载 ~30MB
python -B scripts/make_stroke_sheet.py --char 医 --out-dir 医/research/stroke-study/cache --out 医/research/stroke-study/医_strokes.html
node --check scripts/render_html_frames.mjs
node --check scripts/check_stroke_glyph.mjs
node --check templates/stroke-writer/stroke-writer.js
python -B scripts/minimax_h3_video.py --help
python -B scripts/qa_video.py --help
```
首次使用前请把示例命令中的相对路径换到你的项目目录。

*Version 1.23.1（本地技能版） · v1.23 交付命名 + 重修只留最终版：主片 `汉字【X】（总结）.mp4`、附属 `…_字幕.srt / …_封面.jpg / …_考据资料页.html / …_脚本与事实核查.md / …_制作说明.md`（`总结` = `script.json` 的 `summary`，10–25 字吸引人且有趣）；`deliverables/` 只留最终版，重修后删除旧成片/旧封面/旧 SRT/旧文档；`scripts/finalize_deliverables.py` 统一重命名+清理+sha256；`make_cover.py` 默认输出新格式名。· v1.22 字幕拼音 + AI 逐句听审（`build_srt.py --pinyin`、`make_listening_workbook.py`、`check_listening_audit.py --mode ai`）。· v1.21 字形严谨性：**未见确证就写「未见确证」，禁止借字/借形/拼合摹写**——时间轴每站主视觉只能是该时期本字真摹写/文字字形，或 `.era-placeholder` 占位卡（未见确证 / 已见·无开放摹写），卡内不得放任何字形图片；`scripts/check_timeline_glyphs.mjs` 接受占位卡并对 `borrowed-glyph-forbidden` / `placeholder-with-image` / `placeholder-and-glyph-conflict` / `placeholder-missing-text` 阻断；`scripts/make_cover.py` 遇 `borrow` 直接报错，封面未见确证的阶段直接省略节点；全片/文档不得出现「借字」「借形」；模板 `templates/glyph_timeline.template.json`、参考 14/15 同步重写**。· v1.20 新增 **严格人工听审门禁：每条口播 cue 混音/渲染前必须由真人逐句完整试听并在 `audio/listening-audit.csv` 留痕（真实姓名、`listened_at` 不早于音频修改时间、`listened_full=yes`、`heard_text`、多音字 `polyphone_heard`、`verdict` 仅 `ok/corrected`、`human_attestation`；`corrected` 行含 `issue/action/retake_file/re_listened_at`），`scripts/check_listening_audit.py` 不 PASS 不得混音/渲染/交付；`scripts/make_listening_workbook.py` 生成离线听审工作台（内嵌每句音频）与 CSV 骨架；ASR/F0 只是机器预检，AI/脚本不得代填；无真人听审条件必须阻塞并如实告知，不得伪造或宣称通过**。· v1.19 新增 **KFW 模型硬规则：全程 DeepSeek Flash（`deepseek-flash`）+ 推理强度 `max`，禁用 DeepSeek V4 Pro、任何 Pro 阶段和 Auto 路由；KFW 默认即 Flash Max，本 skill 直接沿用默认，仅在会话被切到 Pro/Auto 时提醒切回**。继承 v1.18 的**默认 4 worker 进程级并行渲染 + RTX 5080 优先/失败自愈/Intel 回退 + 全局 16 worker 跨调用排队 + `--report` 审计**（`scripts/render_html_frames.mjs`）。固定10s品牌片头、全片统一官方动态logo、更多开放实图/动效、3–4角色声线、自然预录互动与三连梗；默认3.5–4.5分钟（210–270s）；时间轴大号字形（v1.14）；古字环绕版封面（v1.15，替换旧封面）；多音字读音门禁（v1.16）；**笔顺字形门禁（v1.17：`templates/stroke-writer/` 实心笔顺组件 + `scripts/check_stroke_glyph.mjs`，防倒字/空心笔画）**。实图素材须有授权/署名，历史字源视频须有朝代时间轴，封面背景 AI 编辑须披露。保留单字入口、自动考据、并行隔离、柔声古筝、清楚SFX、自动布局门禁。详细复盘见 `examples/yi-case-study/case-study.md`。*
