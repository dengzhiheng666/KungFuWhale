# CHANGELOG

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
