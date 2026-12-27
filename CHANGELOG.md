# Changelog

All notable changes to **Kung Fu Whale (武鲸)** are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.8.0] - 2026-12-27

### Added

- **DeepSeek 一致的上下文计量与多会话并发调度** — 上下文条改为使用 DeepSeek 官方离线 tokenizer 与 V4 prompt 编码器（`deepseek_tokenizer/`，含 `deepseek_tokens.py` 适配层），本地预检计入 `reasoning_content`、工具调用/结果、工具定义与图片上限；每次成功响应后用 API 返回的 `usage.prompt_tokens` 校准显示。Agent 每步按真实提示词 + 完整 `max_tokens` 预留 + 安全余量预算，超限前自动释放较早的工具输出并保留工具调用/结果配对，仍保留按轮摘要；服务端确认 context overflow 时可自动缩减并重试。默认最多 4 个独立会话并行生成（`LLM_MAX_CONCURRENT`，设置中可实时调整，0 为不限），其余按 FIFO 排队并显示位置，可取消；同目录并行允许但会提示冲突。新增 `generation_gate.py`、`tests/test_context_accounting.py`、`tests/test_generation_gate.py`；安装脚本与依赖（`tokenizers`）已同步。
- **Checkpoints — 自动保存开关** — 检查点面板新增「自动保存 / Auto-save」开关（`POST /api/settings` 的 `auto_checkpoint_enabled` 字段，持久化到 `.memory.json`，默认开启；`LLM_AUTO_CHECKPOINT_ENABLED=0` 可改变初始默认）。关闭后，Agent 会话首次修改文件前不再自动创建快照，也不会写入 `.checkpoints`；手动 `+` 创建、恢复/删除与批量管理保持可用，重新开启后下一次 Agent 运行即生效。API 只接受布尔值并先校验后应用；回归测试见 `tests/test_auto_checkpoint.py`，覆盖持久化与重启恢复、Agent 在有/无开关下的实际快照行为、双语界面、刷新持久化、切换失败回滚和手动创建；全量 **702 项测试通过**。
- **进程步骤增强：用时、中文简述、步骤折叠与滚动修复** — 每个步骤与进程右侧显示用时：运行中每秒更新，结束/停止时定格并持久化，旧历史缺少时间戳显示“—”（并区分“尚未开始”与“用时未记录”的提示），格式化在分钟/小时进位处不再出现 `60s`。中文界面下，步骤缺少描述时按工具名、路径、查询/命令即时生成中文简述（如“写入 医/scripts/x.py”“搜索 医 甲骨文”“思考并生成答复”），不产生额外模型调用。当前进程只显示当前步骤，其余步骤统一收进“展开 N 个已折叠步骤”的可展开汇总行（展开后切换为“收起这 N 个步骤”）；新步骤到来时自动重新折叠，已完成/历史进程打开后也先显示汇总行。修复大量步骤导致向下按钮/滚动条不同步：按钮随滚动、DOM 变化、折叠状态和聊天尺寸更新，采用严格的到底阈值，滚轮与按钮均能滚到真实底部。回归覆盖见 `tests/test_process_groups.py`，说明见 `docs/process-groups.md`。
- **按进程分组的步骤与自动折叠** — 主聊天的步骤嵌套到对应进程下面：每个用户提问立即拥有自己的进程列表（无阶段计划时用默认的“处理本次请求”进程，首次正式计划接管已有步骤）；运行中只展开当前进程的最新步骤，同进程之前的步骤自动折叠；进程完成或阻塞时自动折叠其全部步骤。阶段重写锚定稳定 `id` 并容错合并；被移除但已有步骤的进程保留为“历史”分组，空阶段及空/畸形进度更新不报错、不丢历史。步骤保存 `phaseId`，分组随本地/服务端历史与实时快照恢复；旧历史无归属步骤迁移到折叠的“历史步骤”分组。回归测试见 `tests/test_process_groups.py`，说明见 `docs/process-groups.md`。
- **左上角 logo 放大镜定时动效（`汉字视频制作` v1.10.0）** — 官方透明 logo 拆为 `logo_zhizhen_base.png`（修补移除旧放大镜）与 `logo_zhizhen_lens.png`（放大镜透明层），新增 `templates/full-180s/stage/logo-motion.js`，`setTime(t)` 确定性驱动：每 7 秒轻摆一次、每次 1.8 秒（2.0s 起，0→+8°→−6°→+2.5°→0，镜片亮度微脉冲），无 CSS animation/timer/rAF。模板 `#brand-lockup` 用两层图，`film.js` 调 `applyBrandLogoMotion(t)`，静态 `logo_zhizhen.png` 保留后备。文档/时间线/测试同步；本次仅更新 Skill 模板，未重渲染《陈》。
- **视频左上角品牌 logo 替换（`汉字视频制作` v1.9.0）** — 将用户附件「字侦探事务所」红章+金色字标抠成透明 PNG（1200×261，去除深蓝底与“AI生成”水印），存 `assets/brand/logo_zhizhen.png` 并随起跑台 `templates/full-180s/stage/assets/brand/logo_zhizhen.png` 分发；模板 `#brand` 旧 CSS 红章+文字换成 `<img id="brand-logo">`，左上 `left:58px;top:12px`、高 76px，深色半透明品牌胶囊在亮/暗场都可读。SKILL/README/refs 07 更新；新增 PNG 透明度/哈希/模板引用测试。
- **配乐再压低、音效抬高（`汉字视频制作` v1.8.0）** — 反馈“配乐还是太大、效果音太小”：配乐预混 RMS 0.034→**0.020**，旁白 ducking −7→**−9 dB**，有效配乐 RMS 0.0211→**0.0113**（约再降 5.4 dB，较 v2 降约 12 dB，比旁白活跃 RMS 0.13 低约 21 dB）；SFX 总线 0.95→**2.8**（约 +9.4 dB），新增 `sfx_gain`，模板/文档/测试更新。`D:\汉字\陈` v4 只重混音频并重封装（保留 v3.1 布局修复后的 5400 帧与布局门禁 PASS）：SFX 有效 RMS 0.0074，QA 180.000 s / 5400 帧 / 7 章 / −14.5 LUFS / TP −0.9 dBFS（容差内）/ LRA 2.2 / 0 解码错误；旧混音版归档 `archive/20261222_v3.1_layoutfix_oldmix/`。
- **渲染前自动布局硬门禁（`汉字视频制作` v1.7.0）** — 新增 `scripts/check_stage_layout.mjs`：在真实 headless Chrome 中用 computed style + 文字 Range 矩形检测 `.abs` 被 CSS 覆盖、static 元素忽略 inline `left/top`、正文叠字、声明式 `box`/`align`/`visible` 失败，并保存每个采样点截图 + JSON；有 error 退出码 1 **阻断全量渲染**。同步更新 SKILL 阶段 4、硬规则 14、§6.1 执行顺序、QA 清单、refs 07/11、stage_checks 模板与 `tests/test_hanzi_parallel.py` 故障夹具回归。已修复 `D:\汉字\陈` 的 `.quote{position:relative}` 覆盖 `.abs`（引文卡跑位叠字）与金框缺 `abs`（不套激活卡）两处缺陷：`stage_checks.json` 锁定 c35 引文/提问坐标与 v3/v4/v5 金框对齐，门禁 59 个稳定状态 PASS；全量重渲染 5400 帧、重编、封装、重跑 QA（尺寸/数值见陈项目报告），旧版归档。
- **配乐更柔更轻，名曲入曲（`汉字视频制作` v1.6.1）** — 按听感反馈处理“古筝不够柔和、偏大盖过主旁白”：古筝默认 `bright` 降至 0.48、拨片 Attack 瞬态降约 4–5 dB，`music_starter.py` 降低力度并用 6000 Hz 低通，`mix_template.py` 默认改为 `rms=.034` / `duck_db=7.0`（旧 0.058/3.4 废弃），文档与 QA 规则同步（有效配乐 RMS 约 0.016–0.026，远低于旁白 0.13）。可选名曲限定为公版传统短动机（如《渔舟唱晚》慢板主题、《高山流水》式刮奏），须重配器慢弹、标注来源，不整段照搬、不用版权未明现代改编/现成录音。`D:\汉字\陈` 已成 v3：新增 `make_music_guzheng_soft.py` 在 simplify 段 131.1–146.0 s 嵌入《渔舟唱晚》移调 F 宫动机；混音有效配乐 RMS 从 0.0445 降至 0.0211（约 −6.5 dB），`qa_video.py`：180.000 s / 5400 帧 / −14.5 LUFS / TP −1.0 / LRA 2.2 / 7 章 / 0 解码错误；画面流与 v1/v2 逐字节一致；v2 完整归档于 `archive/20261221_v2_guzheng_lead/`。
- **默认配乐升级为古筝主奏（`汉字视频制作` v1.6.0）** — 按用户确认，背景音乐改为“好听有韵味的古筝，箫/笛只少量点缀”，继续用原创合成。`scripts/synth_instruments.py` 新增 `guzheng()`（模态拨弦、拨片噪声、按音滑音、吟揉颤音、泛音）与 `xiao()` / `dizi()`；`templates/voice/music_starter.py` 重写为 15 s 古筝主奏起手式（F 宫五声，无鼓点/钟琴/沙锤/噪声 riser），SKILL、参考、模板、README、清单和测试同步更新。已为最新 `D:\汉字\陈` 项目重做 180 s 古筝配乐《三重身份·弦上》：复用原 `video/body_silent.mp4`（视频流 SHA-256 与旧版一致），重混旁白/音效，`qa_video.py` 复验 180.000 s / 5400 帧 / −14.5 LUFS / TP −1.0 / LRA 2.0 / 7 章 / 解码 0 错误；旧版保留在项目 `archive/20261221_v1_warm_guofeng/`，新成片及独立古筝配乐 MP3 在 `D:\汉字\陈\deliverables\`。
- **单字自动考据 + 多汉字并行制作（`汉字视频制作` v1.5.0）** — 该内置技能现在以「用户只输入一个汉字」为完整入口：自动 `load_skill("考据型资料页制作")`，全部考据资料/离线单文件 HTML/台账/验证落在 `W/<汉字>/research/`，随后在同一 `W/<汉字>/` 继续 180 秒剧本、DeepSeek Stella 配音、国风配乐、渲染与交付；默认不再询问 MiniMax Key/Brief/人工确认。新增 `scripts/hanzi_project.py` 幂等创建/恢复项目并记录阶段，`references/00-single-input-and-parallel.md` 固定目录/交接/并行协议。并行安全修复：逐帧渲染器与 VFX 模板改为自动空闲 CDP 端口和独立 Chrome profile；笔画缓存默认按字目录；`tools/file_tools.py` 的文件变更捕获改为 `ContextVar`（多会话 diff 不串台）；`tools/visual_tools.py` 每次使用唯一截图目录并新增 `output_dir`（可将证据收进本字 `logs/`）；`tools/media_tools.py` 的默认音频/视频文件名加随机后缀，避免同秒冲突。回归覆盖见 `tests/test_hanzi_parallel.py`、`tests/test_skills.py`。
- **Clickable folder paths in chat** — folder references in assistant answers, such as `video/deliverables/`, now render as clickable chips with a folder icon and a localized tooltip instead of inert inline code. Backticked relative, explicit (`./`, `../`), Windows/UNC absolute, backslash and space-containing folder paths work in paragraphs and tables; bare trailing-slash paths such as video/script/ are recognized too. Clicking or pressing Enter/Space resolves the path against the current working folder and opens it in the system file manager through the existing working-folder-validated `/api/files/op` reveal endpoint; missing, out-of-workspace or failed opens show localized error toasts instead of navigating the page. Long paths keep their folder icon attached to the first path segment, file links still open in the editor, and URLs, dates, fractions and references with file extensions are not misclassified. Regression coverage was added in `tests/test_folder_links.py`; the full suite passes (**640 tests**) and an isolated headless-browser replay of the actual 汉字“中” delivery conversation verified the click reaches `D:\汉字\中\video\deliverables`.
- **Collapsible screenshot galleries in chat** — answers with three or more visual-test or computer-use screenshots now collapse their existing title (`视觉测试截图 · 116 · …`) into a single Expand/Collapse row instead of filling the chat with every thumbnail. The control works with mouse and keyboard, exposes `aria-expanded`/`aria-controls`, caps the expanded grid at 420px with its own scroll so the toggle stays in reach, and builds thumbnail cards only on first expand so a collapsed gallery makes no image requests. The fold choice survives live additions to the same answer; live CUA screenshots stay visible while the run is in progress and fold once the answer settles. One or two screenshots and lightbox viewing are unchanged, English/Chinese labels are included, and regression tests were added in `tests/test_visual_shots_fold.py`; full suite **636 passed**.
- **Collapsible narration batches in chat** — assistant replies that generated three or more narration clips now show a single `N 条旁白` toggle instead of stacking every native audio player. The row works with mouse or keyboard, exposes `aria-expanded`/`aria-controls`, caps the expanded tray at 420px with its own scroll so the toggle stays in reach, and pauses any hidden clip when collapsed. Audio elements are created only on first expand, so a collapsed batch does not prefetch every clip. One or two narration clips and generated videos stay inline, a user's fold choice is kept while more narration artifacts stream into the same answer, and both English and Chinese labels are included. Regression tests were added in `tests/test_media_narration_fold.py`; full suite **632 passed**.
- **Built-in `汉字视频制作` skill with bundled resources** — promoted the project skill `汉字视频制作` into KFW's twenty-first built-in skill. Built-ins previously could only ship inline `SKILL.md` text, so package built-ins now keep a complete read-only bundle under `builtin_skill_bundles/<name>/`: the registry loads its `SKILL.md`, `load_skill(file=...)` serves its references/templates/scripts/assets, and copying or exporting the built-in includes all 94 manifest-tracked files. The installer stages the bundle folder; the project copy was removed so the built-in is enabled by default for every workspace. Skill v1.1.0 asks at the start whether the user has a MiniMax API key and which edition it is (international `api.minimax.io` vs China `api.minimaxi.com`), without soliciting plaintext keys in chat; with no key it skips the optional guofeng H3 animation opening and continues with the 180 s film. Skill v1.2.0 makes **DeepSeek TTS `stella` (female, `voice_id: "stella"` via KFW `text_to_speech`)** the default primary narrator instead of MiniMax's male `Radio_Host`; `tide` is male and reserved for explicitly requested quote/secondary roles, while MiniMax TTS is optional for extra voices. Templates and guidance reflect that DeepSeek TTS has no speed/pitch/emotion controls or word timestamps: per-cue measured durations drive sentence-level alignment and keyword claims require ASR/forced alignment; historical V6 Radio_Host material is marked as archive only. Skill v1.3.0 adds a mandatory **line-by-line polyphone audit and auto-correction loop** (expected reading evidence, real listening review rather than ASR text alone, automatic TTS-text rewrite/re-synthesis of wrong lines, up to 3 retries, `pronunciation-audit.csv` all `ok/corrected` before delivery) and changes the default music to **warm, comfortable, non-harsh guofeng instrumentation** with softer plucks/pads, sparse low-volume bells, reduced heavy hits and a gentle high-frequency roll-off in `music_starter.py`. Skill v1.4.0 sets the overall style to **mysterious, interesting and rigorous**: a “character-detective / midnight-archive” mystery tone with dark teal/ink, paper-white, amber-gold and cinnabar cues; visual puzzles, contrasts, curious follow-up questions and a light playful rhythm every 20–30 s; and traceable evidence with citation/edition notes, explicit historical-vs-modern glyph labels, hedged uncertainty and no invented etymology or fake mystery. The default palette, voice performance, warm guofeng score, script/storyboard/timeline templates, QA checklist and prompt guidance were aligned accordingly. Added regression coverage in `tests/test_skills.py`.
- **Browser preview for Coding Studio HTML files** — HTML still opens in the editor, but the Run button and Ctrl+Enter now auto-save pending edits and open the page in the system default browser instead of the inline iframe. The preview runs on an isolated loopback origin so relative CSS, images, ES modules and `fetch()` work without exposing the KFW app's API; the HTML's parent folder or current working folder is the path boundary. Markdown keeps its inline preview. Chinese/English button labels and error toasts included; tests added in `tests/test_html_preview.py`.
- **Smooth Agent-boundary resizing in Coding Studio and Data Studio** — both Agent splitters now use pointer capture, coalesce high-frequency pointer moves into one width paint per animation frame, cache bounds at drag start, and defer persistence/chart redraw until release. During drags, Coding Studio also disables the sidebar width transition, and Data Studio uses a wider invisible desktop hit area (13px total) around its 5px visual gap. Keyboard, double-click reset, mobile fixed-handle tracking and reload persistence are preserved; regression coverage added to `tests/test_studio_ai_resizer.py`; **618 tests pass**.
- **Resizable Data Agent panel boundary** — added a draggable splitter (`#studioAiResizer`, ARIA separator) between the Data Studio main views and the right-side Data Agent. Dragging left widens the agent and right narrows it; the width is clamped to 260–760 px on desktop while reserving at least 320 px for the workspace, and works on the narrow fixed-overlay layout too (12 px hit target at the panel edge). Supports pointer/touch capture, keyboard ArrowLeft/ArrowRight (16 px; Shift 48 px), Home/End, double-click to reset, persistence under `kf-studio-ai-width`, and preserves the chosen width across collapse/reopen and reload while re-clamping on viewport resize. Labels are localized; tests added in `tests/test_studio_ai_resizer.py`; browser-verified at 1440×900 and 427×900 with no console errors.
- **DSH-aligned token usage and tok/s metrics (strict accounting)** — fixed a critical streaming bug where DeepSeek attaches provider usage to the final `finish_reason` chunk with non-empty choices (especially tool calls); KFW previously read usage only from `choices=[]` chunks, recorded 0, and fell back to a tiny local estimate. `_consume_stream` now reads every chunk and keeps the last provider sample per call. Agent and plain `/chat` streams emit one exact settled `usage` event per completed model call (before tool execution) with `decode_ms`, TTFT, model wall time, cache hit/miss and `usage_source`. The frontend now follows DSH semantics: **total tokens = Σ provider input (uncached + cache hit) + output across all completed calls**; **tok/s = Σ output tokens ÷ Σ decode time (first token → call finish)**, excluding tool execution, waits and TTFT. In-flight token/speed estimates were removed, the popover explains both formulas, and decode counters persist across reloads/history restore. Also fixed Beijing peak/off-peak cost-schedule calculation, which previously used the browser's local timezone offset and could select the wrong price period. Expanded `tests/test_usage_metrics.py` with raw DeepSeek chunk-shape, multi-call Agent, continuation, formula, persistence and timezone tests; real DeepSeek probes confirmed 2 calls = 24,476 prompt + 95 completion = 24,571 total tokens with no missing usage.
- **Defaults: DeepSeek Flash + Max thinking effort** — `DEFAULT_BACKEND` stays `deepseek` (`deepseek-flash`), and `DEEPSEEK_REASONING_EFFORT` plus every frontend `MODEL_DEFAULTS` entry now default to `max`. New/cleared settings therefore start on DeepSeek Flash with thinking enabled at 最高 / Max; users can still select `low` or `high`, and existing explicit saved choices are preserved. Missing/unknown effort values now normalize to Max, while legacy aliases (`minimal`, `medium`, `xhigh`, `ultra`) keep their documented mappings. Updated `.env.example`, README copy, and `tests/test_model_defaults.py`.
- **File read limit switch + machine/context-aware recommendation** — **Settings → Agent → File read limit** now has an on/off switch. Turning it on automatically selects the recommended value for this computer. The new stdlib-only `read_limit.py` computes the recommendation from total/available physical memory and DeepSeek's 1M-token context (reserving 25% of the window for prompts, tools, history and the reply), clamped to 1–256 MB. The limit starts enabled at that recommendation unless `LLM_MAX_READ_BYTES` explicitly overrides it; custom values and the inline **Use recommended** action are supported. Turning the limit off lifts the size gate for both editor reads and the Agent's whole-file `read_file` calls. `GET/POST /api/settings` expose and validate `read_limit_enabled`, `recommended_read_bytes`/`recommended_read_mb`, and `max_read_bytes`. Tests added in `tests/test_read_limit.py`; browser-verified switch, auto-fill, custom value, reload persistence, keyboard activation, validation, and EN/ZH copy; **589 tests pass**.
- **Conversation file-change badges + live-folder auto refresh** — the Coding Studio tree now badges files changed in the active conversation (`New`, `Modified`, `Renamed`), highlights their names, and shows a changed-item count on ancestor folders. Marks are stored per conversation (`session.fileChanges`), persist across reload, follow history switches, and backfill from older AI diff records. A token-based server polling watcher (`workspace_watch.py`; `POST /api/files/watch/start`, `GET /api/files/watch?token=…`, `POST /api/files/watch/stop`) detects real changes in the working folder (AI tools, editor saves, terminal/scripts and external programs), returning modified/renamed/added/deleted deltas. The explorer refreshes silently about once a second while preserving expanded folders, scroll position, open editor tabs, dialogs and right-click menus (refresh is deferred while a menu or file operation is active), with heavy internal folders (`.git`, `node_modules`, `.venv`, caches, `.kungfu`) ignored. Tests added in `tests/test_workspace_watch.py` and `tests/test_explorer_change_marks.py`.
- **Coding Studio explorer right-click menu + safe file operations** — right-click a file or folder (or blank tree space for the working folder) for Open / Expand·Collapse, Open/Show in Explorer, Copy path, Copy relative path, Rename, New file, New folder, Move to Recycle Bin and Refresh. Rename/new use a themed modal with inline validation errors; deleting asks for confirmation, warns about dirty editor tabs (which are closed), maps to the Windows Recycle Bin with an app-trash fallback, and updates open-tab paths/expanded folders after rename. Backend `POST /api/files/op` is sandboxed to the current working folder with name/conflict/symlink checks, recoverable delete and code-mapped errors. Full keyboard support (Shift+F10 / Context Menu key, arrows, Home/End, Enter, Esc); server-only actions are hidden in folder-handle mode. New module `workspace_ops.py`, tests `test_workspace_ops.py` + `test_explorer_context_menu.py`.
- **Cleaner Coding Studio & Data Studio headers** — removed the duplicated working-folder name subtitle under both studio titles; the selected path remains available in the Coding Studio path field and Data Studio footer, and folder bookkeeping is unchanged.
- **Context-aware main-chat follow-ups + “Ask all” (推荐追问)** — replaced the keyword-based inline chips with DeepSeek Flash selection from the latest completed turn (final answer, user message, compact tool/file activity and brief earlier-turn continuity). It returns up to three ranked, distinct, actionable follow-ups, caches them on the assistant message (persisted with chat history and lazily backfilled for old replies), and adds an **Ask all / 全都问** button that sends every suggestion as one numbered message. Loading, retryable error and disabled-on-abort states are covered; endpoint is `POST /api/chat/followups`; implementation in `chat_followups.py`; tests added in `tests/test_chat_followups.py`.
- **Built-in `考据型资料页制作` skill** — promoted the user's 考据型资料页制作 skill from a global skill to the twentieth built-in skill. It turns contested or popular-science topics into evidence-graded, uncertainty-aware, verifiable, offline single-file HTML dossiers with citation tracking, image-rights checks, structural validation and final risk reporting. The built-in skill catalog budget is raised from 8,000 to 9,000 characters so all 20 defaults fit without truncation.
- **Built-in `cua-live-verification` skill — verify UI changes in the real running window** — added a new built-in skill (19 total) that teaches the agent to use native `computer_use` for stateful end-to-end UI verification. It defines a two-gate hand-off: `visual_test` is the mandatory broad automated baseline in an isolated sandbox on a separate port/data directory; only after that baseline is clean does CUA run as a targeted second gate for 1–3 critical live/stateful journeys (reload persistence, multi-step async flow, bulk actions, focus/native dialogs, error/retry), while static copy/layout/theme tweaks skip CUA. The skill also covers backed-up data, scratch tabs/sessions, one action + fresh screenshot, evidence matrix reporting, unavailable-tool fallback and cleanup. Cross-linked from `web-feature-delivery`, `web-ui-testing`, the Agent CUA system prompt and tool descriptions so live CUA verification complements — never replaces — the required `visual_test` pass.
- **Coding Studio turn 46 — embedded live command-run windows + full retained transcripts** — every tracked command tool (`run_command`/`run_tests`/`lint`/`create_venv`/`install_packages`, plus visual_test app-server command records) gets a dedicated embedded terminal card: live streaming stdout/stderr, elapsed timer, cwd/timeout, Stop button, Copy all, Load more. While running it is open; on end it always auto-collapses to a summary (green success, red failure/timeout, amber stopped) and can be reopened. Full transcripts are persisted under `.command_runs/<id>.json|.log` (never truncated on disk), model output keeps old tail cap plus command_run_id; new read-only `read_command_run` tool pages/searches saved logs by ID (latest default), allowed in ask/agent/plan. Added GET `/api/command-run` and POST `/api/command-run/stop`; main Agent Stop also kills active command trees. History serialization stores only commandRunId/summary and restores full output on expand via local API. Browser verified live open → auto-collapse → reopen and history restore with mocked SSE. Tests added; **526 passed**. See `docs/command-runs.md`.
- **Main Studio chat layout — user questions now left-aligned like Agent answers** — `.msg.user` uses normal row order instead of right-aligned reverse layout; user avatars share the same left x as assistant avatars (margin-right 10px), user bubbles start at the same x as assistant bubbles with left-side notch radius. `.msg.assistant .bubble` can grow to `calc(100% - 44px)` instead of the previous 78% cap, giving long answers more reading width; user bubbles cap at 85% similarly. Browser-verified both avatars at x=1041 and both bubbles at x=1085; no JS errors.
- **Debug turn 44 — Manim quote beat unknown-kind fix** — added first-class Manim `quote` kind (text+source) with renderer, normalization, validation and planner schema guidance; prevented HTML-only kinds being used in Manim; `_normalize_plan` now validates Manim beats at save time. Repaired actual project scenes 3/7 quotations from narration/citations; all 10 scenes validate; real scene-3 render succeeded (6.3s) and frame inspected. Added tests; **519 tests pass**.
- **Video Studio turn 43 — H3 full reference package flexibility + Reference Hub + Agent coach + linked workflow stepper** — extra reference images/videos/audio per scene with purposes, uploads/Media choices, purpose prompts, limits (≤9 images, ≤3 videos/audio, ≤15s totals, sizes/formats), auto switch first_frame→reference_image when mixed refs exist; individual/batch H3 payload support for reference_image/reference_video/reference_audio with data URIs, correct primary image numbering; Agent coach prompt + contextual advice UI with “Ask Agent to plan reference package”; 4-step stepper and Reference Hub in right Lookbook. Tests + browser verified; **517 tests pass**.
- **Video Studio turn 42 — professional inline redline diff** — replaced whole-paragraph old-red/new-green boxes with token-level LCS inline diff: unchanged text plain/unmarked; only deleted spans red strikethrough and inserted spans green highlight/underline; accept/reject controls below changed block only. Live-verified 3 red spans / 21 green spans, plain unchanged paragraph, semantic reject behavior, zero errors; **514 tests pass**.
- **Video Studio turn 41 — per-block red/green Prompt diff, left-only Prompt review, 3 complete plan options, guided per-scene confirmation** — added selectable “Other · write my own answer” to every revision section; added paragraph-level red/green diff with Accept/Reject per block and bulk actions; left Prompt textarea editable + Save recomputes diff & review; removed duplicate final Prompt controls from right Agent panel and moved all review/optimize/model/approval UI left. After final Prompt approval new/full-replan flows generate 3 complete distinct plans, pause auto production, let user choose one, then confirm scenes sequentially with Agent-help choices/notes before plan approval; auto production resumes only after all confirmations + approval. Added backend tests; browser-verified new UI; **514 tests pass**.
- **Video Studio turn 40 — Prompt revision workbench with full current Prompt and section choices/inputs** — replan consultation now replaces the left project view with the full current final Prompt plus four section cards (audience/tone, content/structure, visual style, characters/performance), each with 5 selectable choices and a custom note textarea, plus a must-keep field. Submit composes a structured revision request for DeepSeek; right panel continues multiple-choice clarification/final Prompt review. Updated replan welcome/system guidance; live-verified 820-char prompt preview, choice/custom/keep inputs, submission and clarifying questions; **512 tests pass**.
- **Video Studio turn 39 — key picture OR key short video H3 references + confirmable, consistent characters** — right Lookbook reference-kind switch and explicit confirmation of 2–15s MP4/MOV video references (`reference_video` content via data URI, individual+batch payload builders). Cast & Voices “Add character” modal + backend add_cast_member with appearance/voice/scene assignment; prompt/cast gate invalidates on any cast/prompt change. Whole-video cast consistency prompts for single/multiple characters in H3/still prompts, with explicit per-scene `cast_consistency_exception`. Planner/agent rules require character confirmation before H3 and never choose references for user. Added tests; **511 tests pass**.
- **Video Studio turn 38 — right-panel Still Lookbook workbench + final Prompt/cast confirmation gate** — moved picture confirmation, still generation/refine, anchor choice and H3 video buttons from left modal into a right Agent Lookbook tab/workbench. Added persistent production gate showing editable final Prompt + cast, with explicit “Confirm setting & continue”; any prompt or character change invalidates confirmation; paid approvals and still/video actions are locked until confirmed. Added “Revise with this Prompt” (seeded unified Prompt consultation) and “Chat to change Prompt / characters” entry points; replan approval persists approved brief prompt. Actual project shows gate + right-only workbench; added backend gate tests; **508 tests pass**.
- **Video Studio turn 37 — three continue-optimizing Prompt choices + DeepSeek Flash/Pro plan model selector** — final prompt now arrives with exactly 3 contextual optional refinement cards (label/description/instruction); clicking one sends a revision request, preserves unsaved editor draft, and rerenders revised prompt with fresh choices. Added pre-approval selector for planning LLM: DeepSeek Flash or V4 Pro, passed through prompt-consult approve to generate_plan (new/full) or chat (partial); default Flash and approved_model recorded. Live-verified 3 options, Pro selection, revision round-trip and no console errors; added backend tests; **506 tests pass**.
- **Video Studio turn 36 — prompt co-creation multiple-choice clarifications** — DeepSeek now returns 1–3 structured questions with 2–4 labeled choices when confirming prompt details (validated + one corrective retry; never a prose numbered list). New pick-one cards with descriptions, progress, submit-all-answers button, and persistent selected state; every question always ends with a UI-added “其他 · 自己输入” choice that opens an inline text input and displays the typed answer. Verified live with the “汉字医历史3分钟教育视频” scenario; added backend retry/sanitization tests; **504 tests pass**.
- **Video Studio turn 35 — raise modification threshold for Video Agent** — `update_plan_draft` now only creates a pending `plan_revision` card with complete diff/warnings; approving it applies merely a DRAFT plan requiring separate approval before rendering/export. Removed automatic approval/loop from one-click finish: button is now “生成修改建议 · 需批准”, one read-only proposal turn only, all free/paid cards stay pending. Added MODIFICATION THRESHOLD guardrails to agent prompts (default no change, smallest scope, no renderer switching/multi-scene rewrites/retry variations without explicit approval, stop after no measurable gain). Approved-final-prompt flow remains authorized via prompt-consult release helper. Updated/added tests; browser-verified new label/card/single call; **502 tests pass**.
- **Video Studio turn 34 — mandatory auto subtitles before export + plan-time subtitle clarification** — `export_project` now ensures generated, enabled, burned-in subtitles from final narration + actual Voice timing, refreshes stale auto cues, preserves manual edits, supports subtitle_plan language/style/burn-in preferences and strips delivery symbols like ⏸; planner prompt/schema now includes mandatory subtitle_plan and may ask concise subtitle questions in unresolved_questions when material ambiguity exists. Added an answer-the-planner modal to submit answers and refine the plan. Added auto-subtitle tests and updated caption pixel test; fixed fast-failed-Edge auto-advance race. Actual project has 35 clean cues burned into new export `ast_8516d2705b6a`; frame visually verified; **501 tests pass**.
- **Video Studio turn 33 — voice-track sync fix + deterministic audio/timing QA** — TTS workers previously appended new narration without removing prior takes (13 clips for 7 lines, overlaps/repeats). Added `_sync_scene_voice_clips` used by Edge/MiniMax TTS workers: one clip per line, stale speech takes removed, line IDs stored, sequential in-scene placement, shared atempo fitting for overlong multi-line scenes. Added `video_review._audio_timing_audit` (missing audio, stale/duplicate clips, duplicate assets, overlap, misalignment, scene overflow, duration/speed mismatch, duplicate script lines) and free `sync_voice_timeline` auto-repair. Actual project: 13→7 clips, new 110s export `ast_de0dad687945`, review round 5 passed (118 frames, 0 issues). Added regression test; **497 tests pass**.
- **Video Studio turn 32 — Video Agent prompt co-creation before implementation** — moved new-project/re-plan initiation into a dedicated Video Agent consultation. Users iterate with DeepSeek Flash, then get an editable final prompt review card with partial/full re-plan scope controls; nothing changes until explicit approval. Approval creates/plans a new project, runs a full re-plan, or sends a scoped partial-replan instruction to Video Agent and releases only free local work; paid actions stay behind cards. Added `video_prompt_consult.py`, `/api/video/prompt-consult`, panel UI/styles, input bindings; browser-verified real prompt dialogue + live editing + mocked scoped approval + cancel restore; added tests; **496 tests pass**.
- **Video Studio turn 30 — fix one-click completion leaving stale review after rerenders** — successful content-changing jobs (Manim/HTML/video/voice/music) and revised plan approval now mark `_needs_auto_reexport`; auto-advance re-exports the current cut and starts a fresh quality review instead of showing the old needs_attention report. Added regression test for stale marking; actual project re-exported a new 110s MP4 and began round-3 review on 118 fresh frames (open findings 14→4). Also fixed polling signature to include quality_review/auto markers so live progress and completion update in-place, and made one-click finish auto-continue up to 3 rounds (wait for jobs/export/review, stop on paid approval/no progress), with busy guards; browser-tested two-round mocked completion and added busy-guard test. Also treats info-only findings as `passed_with_notes` (green “passed · notes”, no longer falsely pending), and real end-to-end verification ran 3 automatic rounds on the actual project: all blocking warnings resolved, export #5 and 119-frame review round 4 produced; only 3 informational fade advisories remain shown as notes; all six task rows now completed, zero pending cards; **493 tests pass**.
- **Video Studio turn 29 — three best Flash follow-up prompts after every Video Agent reply** — added context-aware DeepSeek Flash generation (strict three-prompt JSON, project state + latest exchange, fallback if unavailable), stored on each assistant message, lazy backfill for historical replies, and a UI card under the latest reply with three numbered buttons; clicking sends immediately. Added follow-up tests and updated scripted agent tests; browser-verified actual generated prompts and click-to-send; **490 tests pass**.
- **Video Studio turn 28 — drag-resizable preview window** — wrapped the Edit preview in a resizable shell with right-edge, bottom-edge and bottom-right corner drag handles; height follows project aspect ratio, clamped to available preview pane, persisted in localStorage, with keyboard Arrow/Shift/Home and double-click reset plus hover/active affordances. Browser-verified grow/shrink/corner/keyboard/reset/aspect ratio and zero console errors; **487 tests pass**.
- **Video Studio turn 27 — one-click finish unfinished/pending work** — added a prominent “一键完成未完成项 / Complete unfinished items” task-board button (busy/disabled state, opens Video Agent chat, toast result). New `POST /api/video/finish-pending` + `video_director.finish_pending` sends one structured completion turn to Video Agent with all open review findings/evidence and strict paid-approval boundaries, then `release_pending_free_work` approves a clean draft plan and only zero-cost local proposals before normal auto-advance. Added backend tests for free-only release, paid pending preservation, and no-agent fast path; browser-verified button/busy/agent-open/result flow; **487 tests pass**.
- **Video Studio turn 26 — unify approval cards into the Video Agent conversation** — removed the separate Approvals block above chat; approval/running/retry/take cards now render inline in the Video Agent chat stream with existing actions, and pending-card scrolling targets that stream. Removed the duplicate approval list from Activity monitor (summary counts stay), simplifying to one place for chat, actions and progress. Browser-verified inline pending card render + dismiss; no separate pane; temporary fixture removed; zero console errors.
- **Video Studio turn 25 — draggable panel boundaries + rename workspace to Coding Studio** — added accessible, persisted, keyboard-capable draggable splitters between the Video Studio project library/work area and work area/Video Agent, with dynamic minimums keeping the work area usable (drag, arrow keys, Shift, Home/double-click reset, hover emerald feedback, localStorage persistence). Renamed the coding workspace heading and rail tooltip to Coding Studio in EN/ZH. Browser-verified drag/persist/reset/collapse-integration and extreme clamp limits with zero console errors; **485 tests pass**.
- **Data Studio turn 24 — remove top-right X close button** — removed `#studioClose` from the Data Studio top-bar actions and cleaned up its click handler. Demo, save status, refresh, Data Agent toggle and the Agent collapse controls remain; browser-verified with zero console errors.
- **Agent collapse UX turn 23 — consistent, discoverable right-edge toggles for Coding/Data/Video** — unified all three Agent panels to a neutral 30×30 top-right chevron collapse button; when collapsed, an identical slim 30×42 right-edge tab appears at the same top position (76px) to expand the panel again. Replaced the bottom-left Coding reopen tab, Data toolbar-only restore and Video header inline reopen with this shared pattern; removed stale CSS. Visually inspected expanded/collapsed screenshots and functionally browser-tested all three flows; zero console errors; **485 tests pass**.
- **Video Studio turn 22 — cleaner header & consistent icon-only Agent toggle** — removed the duplicate worded Agent/智能体 header button and the header × close button from Video Studio; added a single icon-only chevron reopen control that appears only when the Video Agent panel is collapsed. Removed the text from Coding Agent's collapsed-agent reopen tab so all three Agent collapse/reopen controls are consistent icon-only chevrons. **485 tests pass**.
- **Coding Agent turn 21 — editor collapse button at top-left, monochrome + wider Agent** — moved the editor toggle from the Explorer footer to the editor header's left top corner using a `‹` chevron, removed the duplicate top-right × and old footer control group, and styled controls theme-aware black (light) / white (dark) with neutral borders instead of green. Collapsing the editor now lets the Agent panel flex to fill the released width (verified 560px → 1368px) via editor-collapsed CSS, while Explorer keeps its width; a `›` reopen button appears at the Agent header top-left when editor is collapsed and restores the original layout.
- **Video Studio turn 20 — consistent Agent panel collapse controls & collapsible project sidebar** — clicking the Video Studio activity-rail icon while the studio is open now toggles the left project panel instead of closing the studio; added an independent × close button in the Video Studio header. Added a top-right chevron collapse button to Coding Agent's main header, moved the old footer Agent toggle out and added a slim left-side reopen tab; converted Data Agent's top-right close button into the same collapse chevron with localized labels; added a top-right collapse button to the Video Agent header (existing header Agent button restores it). Browser-verified all flows; **485 tests pass**.
- **Video Studio turn 19 — free Edge TTS first pass, dense Flash Vision/script review, automatic local repair, and live task board** — installed and integrated `edge-tts` as the free first-pass narrator for auto-produce: automatic plan approval now starts a free Edge TTS batch immediately, superseding old pending paid narration cards; paid MiniMax narration is only a fallback approval card if Edge cannot finish. Added dense uncapped meaningful screenshot sampling and native DeepSeek Flash vision batches plus a full script/subtitle check, persisted `quality_review` progress/report, saved review screenshots served through `/api/video/review-frame`, constrained automatic local repairs (line/subtitle text, safe subtitle readability style, caption band) that trigger free Edge re-voice and automatic re-export/re-check, max two repair rounds, and paid rerun cards only for blocker generated-scene visual issues. Simplified Produce page now shows a six-row live task board with review filmstrip, findings and repair log, keeping approvals/chat on the right Video Agent. Added tests for Edge auto-first, fallback gating, frame density, local repairs, and review status; **485 tests pass**.
- **Video Studio turn 18 — auto-producer pipeline + clean Produce page** — added opt-in-by-default `auto_produce` (true for new brief-only projects, legacy test projects unaffected): brief-only projects automatically start DeepSeek planning; generated plans auto-approve when no unresolved questions; valid free Manim/HTML batches auto-run; missing narration automatically creates one costed `batch_tts` pending card (never charged or auto-approved); once all visuals/voice/cut are ready with no pending work, the final MP4 is exported automatically. Added idempotent `auto_advance_project` hooks on approve-plan, plan generation, job success and `/api/video/meta` auto toggle. Simplified Produce: removed the four large phase cards from the default view and collapsed visual workflows, storyboard, brief and quote into one "Manual tools & detailed settings" drawer; added a compact AUTO-PRODUCE status strip with progress counts and pause/enable, auto-aware next CTA and a finished-video modal with download link. Tests cover auto card creation, idempotence, approval gating, partial failure and auto export readiness; **481 tests pass**.
- **Video Studio turn 17 — remove templates, simplify new projects, add one-click narration and silent-video safeguards** — removed all template presets from the product UI and bootstrap (sidebar Templates button, welcome blueprint strip, template selector, template title badges); new projects now start directly from a plain-language brief with a neutral 3-scene editable outline + narrator (no `template_ref`; legacy backend template helpers remain dormant for old data/tests). Rebuilt the new-project dialog around "What do you want to make?" with only optional supporting fields and a collapsed save-location section. Diagnosed the silent video on the current user project as six Manim video clips with zero Voice/Music/SFX audio: Manim renders have no audio; the UI now shows a prominent **🔇 no sound in timeline** banner with missing-line count and a one-click narration button, and a **🔊 audio ready** indicator when sound exists. Added a **batch narration** card (`batch_tts` proposal + sequential worker) that aggregates all missing lines into one approval-gated MiniMax TTS estimate, creates/records each voice as it completes, keeps already-paid audio on partial failure, and never charges before explicit Approve. Exporting a silent timeline now requires an explicit confirmation warning; scene preview videos were unmuted and preview honors clip/track mute and volume. Added docs and `tests/test_video_template_free_batch_tts.py`; **479 tests pass**.
- **Video Studio turn 16 — Video Agent Conversation and project Log tabs** — added a two-tab bar inside the Video Agent chat view per project. **Conversation** shows only actual dialogue (user prompts + direct assistant replies carrying `meta.run_id`), with composer, prompt editing/rewind, welcome and the question-count bubble; **Log** is a read-only chronological feed of all automatic agent step/event messages across every chat in the current project (renders, TTS/revoice, exports, deliveries, undo/redo, failures, etc.), with live counts, timestamps, deduplication and no composer/dock. Existing logs stay stored unchanged; classification is UI-side. Added tab styling and switch action, reset to Conversation when creating/selecting a chat. Browser-verified actual project (对话 0 / 日志 24) and a two-session scratch fixture (2 user prompts + 2 replies vs 2 project-wide logs), zero console errors. **476 tests pass**.
- **Agent navigation polish — unified count-bubble question history; Whale Copilot → Data Agent** — replaced Coding Agent's wide right-hand question sidebar with a compact circular bubble showing the current conversation's total user-question count, expanding a clean numbered panel with two-line headers, active highlighting (scroll-spy), click-to-jump/message flash, outside-click/Escape close and keyboard labels. Added the same count-bubble/expandable question list to Data Studio's assistant panel and Video Agent's active chat (Video Agent keeps its separate session history tab; only actual user prompts are counted). Renamed user-visible **Whale Copilot** to **Data Agent** across Data Studio (panel title, message labels, insight/generated footers, helper copy, tooltips and Chinese translations = 数据智能体), updated Chinese localization keys and ensured dynamic message headers localize. Added CSS/JS, i18n strings, and browser verification for all three surfaces with zero console errors; Data Studio tests used mocked AI responses and made no paid calls. **476 tests pass**.
- **Video Studio turn 12 — scene-wide linked time sync with free-first / paid-request gate** — dragging a scene video's edge now runs the atomic `time_scale_scene` op: the video time-scales as before, same-scene Voice clips get the same speed ratio (start/duration remapped around the scene, source span preserved), subtitle cue timings are affine-scaled inside the scene and shifted for later cues, the scene's plan `start_sec`/`duration_sec`/`end_sec` update, and later scenes/clips ripple by the end delta so the film stays contiguous. All of this is free local/FFmpeg work and is versioned/undoable; locked linked tracks block atomically. If a linked Voice clip would require speed outside 0.25×–4×, it is left intact (not silently clamped or auto-charged) and a localized **Paid re-sync request** modal lists it; the user can keep the free result or create a costed MiniMax TTS `revoice` approval card (never auto-approved). Timeline header explains auto-sync; added `tests/test_video_scene_sync.py` and docs; **476 tests pass**.
- **Video Studio turn 11 — edge resize now fast-forwards / slow-motions instead of trimming** — dragging audio/video clip left/right handles now performs atomically versioned time scaling: the retained source span stays constant (`duration × speed`), right-edge inward speeds up (fast-forward) and outward slows down (slow-motion); left-edge drag pins the right end, shifting start/duration/speed without advancing `source_start`. Speed range 0.25×–4× with live badge/toast feedback, snap/frame quantization, updated header/handle hints explicitly saying “快进 / 慢放，不是裁剪”; toolbar trim buttons remain separately labelled true cropping. Added `scale_clip` edit op, speed-aware preview playbackRate/seek mapping for video/audio (including frozen-frame hold), speed-aware split/trim source mapping, two regression tests and docs; **474 tests pass**.
- **Video Studio turn 9 — click-to-preview media asset editor** — every media-library tile is now clickable (and keyboard accessible) to open a rich preview/editor: native `<video>`/`<audio>` playback, contained image preview, full metadata and provenance, editable name + notes saved as versions, and a complete active-usage map (`project.asset_usage`: timeline clips, scene keyframes/takes/renders, narration lines and cast references). Added **Replace file…** for image/video/audio assets, replacing the file in place while keeping asset id/name/all references, re-probing metadata, warning on shorter sources, invalidating still approval (and marking H3 video for remake) when a key picture image changes, and protecting final exports. Added **Delete unused asset** guarded against active usage, History snapshots and pending/running jobs. New `/api/video/asset` actions (`update`, `replace_file`, `delete`), backend helpers and tests; **472 tests pass**.
- **Video Studio turn 8 — timeline playhead alignment & per-project storage folders** — unified the ruler, track-label gutter, track lanes and red playhead rail on one `--vs-track-head: 118px` offset, fixing the red line sitting 42px left of the first clip at 00:00. Added optional user-chosen project folders: New project accepts an empty folder (native Browse + editable path); the visible **Project folder** control in the project header lets existing projects migrate their entire working directory (`project.json`, assets, exports, deliveries, variants, history) to another empty folder and move back to the app default. A small app-data registry maps project IDs to custom roots; non-empty/other-project/self-subtree/app-data targets are rejected without changes, running jobs block migration, and Trash records/restores custom roots with safe fallback if the original folder is occupied. Added `/api/video/project-folder`, optional `folder` on project creation, folder info in project state/summaries, three storage tests and docs; **469 tests pass**. Project-library right-click menus now include **Open containing folder** (native file manager) and **Move folder location…**, and the folder dialog has an **Open current folder** action.
- **Video Studio turn 6 — Still Lookbook & structured H3 prompt planning** — planning now authors a static hero-still prompt (`image_prompt`) plus a structured `h3_shot` motion script (subject, opening state, timed action beats, one camera move, lens, lighting, ambient motion, performance, style, palette, continuity, avoid list and per-shot `h3_anchor_mode`). A new `video_prompting` layer normalizes those fields and deterministically composes the final paid H3 prompt; DeepSeek planner and Video Agent system prompts include a detailed H3 still-first quality/economy guide, and Edit storyboard exposes the fields. Paid H3 cards now have a **strict Still Lookbook gate**: no video/rerun/batch card can be created until that scene's key picture is explicitly confirmed. Default first-frame anchor sends only the confirmed still as `first_frame` (respecting H3's frame-role/reference-role exclusivity); per-shot reference mode sends it as the numbered reference image alongside continuity/cast refs where enabled. The Produce **Still Lookbook** modal shows per-scene progress, current still, selectable candidates, editable static prompt, prompt-new generation, image-edit refinement of the current still, anchor switch, explicit confirmation and an exact optimized H3 prompt preview. One itemised batch card covers missing hero stills, default one per scene; new candidates and refinements are generated on demand as paid cards. New results await confirmation, and confirming/replacing a picture invalidates the old confirmation and marks existing H3 clips for remake — never auto-charging or deleting them. Free Manim/HTML scenes are excluded from paid still batches. Added `propose_keyframes`/`confirm_keyframe` agent tools, `/api/video/lookbook`, History versions for lookbook actions, docs and Turn-6 regression tests; **466 tests pass**.
- **Video Studio turn 5 — HTML/GSAP motion, 20% black caption band, direct NLE editing & Voice studio** — added a second free local visual engine (structured HTML/CSS/GSAP library: kinetic, cards, stats, steps, compare, bars, timeline, quote, bullets, title, plus optional sandboxed custom HTML, Playwright Chromium renderer, shared design system with Manim, `propose_html`/`propose_html_batch` tools and Produce cards). All new projects reserve 20% of the standard frame as a pure-black caption band (1920×1080 → 1920×864 + 216px; 1080×1920 → 1080×1536 + 384px) with captions centred in the strip and title/PiP/transform-aware export. Added right-click clip and track context menus, pointer drag/trim/snap, multi-select, clip clipboard, ripple delete, close gaps, track rename/reorder/lock/hide/mute, replace media, visible recent-edit stack and redo; audio volume/mute/fades/speed/pitch, auto-ducking under Voice and loudness normalization; video brightness/contrast/saturation, zoom/pan, freeze frame, fade/slide transitions and picture-in-picture; and a discoverable **Voice studio** with free local tuning or a costed MiniMax TTS change-voice approval card for one line or all narration. The 医 demo was reworked to H3 hook + 3 native Manim + 1 HTML/GSAP closing scene with the Paper & Ink design system; final 120s film and all eight platform packages were regenerated in native band layout (latest batch `dlv_99235e1d0f26`), and the obsolete pre-band batch retired. Added turn-5 regression coverage; **462 tests pass**.
- **Video Studio — free local Manim vector animation tool** — DeepSeek planning and Video Agent proactively use Manim for formula/physics derivations, graphs, Chinese character history, English word history, timelines, process diagrams and comparisons. The new `video_manim.py` renderer validates an audited declarative scoreboard (now 12 block types, 4 themes, responsive landscape/portrait layouts), renders real Manim Community MP4s locally at the exact project canvas/fps/duration, and never executes model-written Python. Zero-cost `manim` / `batch_manim` proposals have a review card, job progress, timeline placement, history versions and one-click batch rendering; Math template beats are Manim-native. Quotes and paid keyframe/preview/upgrade batches exclude Manim scenes, so suitable lessons cost only narration TTS and optional music. Video Agent tools `propose_manim` / `propose_manim_batch`, Produce-tab controls, Edit storyboard scoreboard fields and setup docs/tests are included.
- **Video Agent workspace** — Video Director is renamed and rebuilt as **Video Agent** with project-scoped multi-session chats (New chat, searchable history, rename/delete), editable previous prompts with automatic plan/timeline rewind, saved restore points, branch restore and rerun. Every turn now records model/tool steps, durations and prompt/completion/reasoning token usage; the new Chat / Chat history / Activity monitor views show live agent activity and production readiness side by side. The Agent keeps the approval-only rule for paid actions and reports limitations honestly.
- **Simplified Video Studio navigation** — seven overlapping tabs were reorganised into four task tabs: **Produce** (single Next-best-step hero, four progress phases, Manim/live-action visual production, storyboard, brief and costed quote), **Timeline**, **Cast & Audio** (with Cast & Voices and Music & Sound sub-tabs), and **History**. Templates and Trash now live in the library sidebar; onboarding and editor/dialog copy is updated throughout.
- **Project management with local Trash** — projects can be moved to Trash from the header after confirmation, viewed with size/date metadata, restored with all media, versions, chats and cards, permanently deleted entry-by-entry, or removed with Empty Trash. Running jobs block move/restore until finished. The legacy 90-second 医 project was preserved in local Trash.
- **Curated 120-second 医 demo and historical glyph evolution** — added `glyph_evolution` (the 12th Manim block), bundled/licensed oracle-bone, seal and slip-script 医 glyph assets, and a five-stage 120s character-history project (`0–15s` H3 hook, `15–60s` 矢+匚 anatomy, `60–90s` 醫+酉 comparison, `90–110s` authentic staged glyph evolution, `110–120s` ending). After approval, the seven narration TTS clips and H3 atmosphere opening were completed. Final QA locally silence-trimmed/tempo-fitted two overlong narration clips (pitch preserved), eliminating a Scene 4 overlap and making the timeline exactly 120s; the new final 1080p/30 export includes narration and burned bilingual subtitles.
- **Project right-click management** — library project rows expose a context menu with Open, New chat in project, Rename… and Move to Trash. Rename is persisted through `/api/video/projects/rename` while preserving id/media/versions; deleting from the context menu uses the same recoverable Trash confirmation as the title-bar trash button.
- **Synchronised Timeline audio preview** — fixed the silent-demo issue: preview playback now syncs Voice/Music/SFX `<audio>` elements with the playhead and clip volumes in addition to the video element, pauses on scrubbing and respects clip boundaries; the old silent export was labelled and replaced by the new final master.
- **Automatic subtitles** — Timeline toolbar opens a subtitle studio with free script-based generation or explicit ASR transcription, Chinese/English/bilingual modes, DeepSeek translation with per-fragment cache, 33 readable bilingual cues for the demo, manual cue text/timing editing, live preview, five presets and full font/size/colour/outline/box/position/alignment/safe-margin/max-width styling. Subtitles render live on the stage, burn into normal and platform exports via local Pillow PNG overlays, and export as SRT/VTT; snapshots now include subtitle state.
- **Platform-ready delivery** — added eight presets (Bilibili, YouTube, TikTok, YouTube Shorts, Instagram Reels, Douyin, Xiaohongshu, WeChat Channels), one-click packages with MP4, multilingual SRT/VTT, cover, metadata/chapters/description and validation reports. Vertical masters are genuinely native 1080×1920: Manim scenes are re-laid-out in portrait and locally re-rendered (with a dedicated caption safe band), while H3 uses a blurred cinematic frame without cropping the full picture. Delivery masters use H.264 High/AAC 48kHz stereo, yuv420p, fast-start and ≈-14 LUFS; all eight 医 packages validated READY.

### Changed

- **Clearer welcome and a shorter, optional product tour** — the welcome card now leads with one plain sentence, three Plan / Ask / Agent mode pills and a one-line note instead of a dense paragraph. The quick tour is split into 7 core steps (including the Video Studio entry in the rail walkthrough) followed by an optional 9-step Data Studio demo, with per-part step counters and dots, a clear “Get started / Show me Data Studio” choice at the bridge step, and rewritten English and Chinese copy for every step.
- **更清爽的欢迎页与导览** — 欢迎页改为一句定位 + Plan / Ask / Agent 三个模式胶囊 + 一句说明；快速导览拆为 7 步基础（含 Video Studio 入口）与可选的 9 步 Data Studio 演示，分阶段显示步数与圆点，在第 7 步给出「开始使用 / 看看 Data Studio」选择，全部中英文文案重写。
- **`汉字视频制作` is now a local skill, not a built-in (v1.23.1)** — the full package moved from `builtin_skill_bundles/` to `local_skills/汉字视频制作/`, the built-in bundle registry and installer staging for it were removed, and the Windows installer now seeds it into `%USERPROFILE%\.kungfu\skills\汉字视频制作` on first install. The seeded copy is user-owned (Global scope in Settings → Skills), visible and editable as a local skill; an existing copy is never overwritten, and upgrades, repairs and uninstalls preserve it. Upgrades remove the obsolete `<install>\builtin_skill_bundles` folder. The bundled skill is synced from the user's latest local v1.23.0 package, with path wording corrected and bumped to v1.23.1; READMEs, the skills guide, installer guide, smoke test and regression tests were updated.
- **“汉字视频制作”改为本地技能，不再作为内置技能（v1.23.1）** — 完整技能包由 `builtin_skill_bundles/` 迁至 `local_skills/汉字视频制作/`，移除内置 bundle 注册与安装器内置目录分发；Windows 安装器首装时写入 `%USERPROFILE%\.kungfu\skills\汉字视频制作`。写入后的副本归用户所有（设置中显示为「全局」本地技能，可查看、编辑、导出、启用/禁用），已存在的副本绝不覆盖，升级、修复、卸载均保留；升级会清理旧版 `<install>\builtin_skill_bundles`。随包技能由本机最新本地 v1.23.0 同步，修正“内置只读路径”等文案并升为 v1.23.1；README、技能指南、安装器指南、冒烟测试与回归测试同步更新。
- **v0.8.0 installer rebuilt in place** — the original v0.8.0 release assets were replaced on 2026-12-27 UTC by a fresh unsigned build containing the local-skill change, the runtime-dependency fix and the release-publishing hardening. The version stays 0.8.0, so clients still running the earlier v0.8.0 build will not see a newer in-app update; re-download and run the installer to upgrade/repair.
- **v0.8.0 安装包已原地重建** — 2026-12-27 UTC 用包含本地技能改动、运行依赖修复与发布脚本加固的新未签名构建覆盖原 v0.8.0 发布资产。版本号仍为 0.8.0，已安装旧 v0.8.0 的客户端不会收到更高版本的应用内更新提示；请重新下载并运行安装器完成升级/修复。
- **Checkpoints now live inside the working folder** — each workspace owns its snapshots at `<working folder>\.checkpoints\<32-hex checkpoint id>\` with a per-folder `index.json` (previously `<KFW>\.checkpoints\<hash>\` on the application drive). Failed copies clean up their partial snapshot, and the workspace watcher ignores `.checkpoints`; docs and regression tests updated. The checkpoint panel also has a new folder button that opens the current workspace's checkpoint directory (`POST /api/checkpoint/open`).
- **Generation concurrency now defaults to four chats** — KFW's previous cap of 2 simultaneous generations and 60-second slot wait is replaced by four concurrent independent chats with FIFO queueing. Set `LLM_MAX_CONCURRENT` to a positive integer to tune the cap (0 is unlimited); `LLM_MAX_WAIT` (seconds, > 0) bounds the slot wait, while 0 waits indefinitely. Chat, Agent runs and parallel 汉字 projects no longer fail with 「服务器繁忙，请稍后再试」 after two active runs.
- **Agent max attempts now defaults to 500** — raised the default and configurable ceiling from 200 to 500 across backend validation, the Settings number input, and its save clamp. `LLM_AGENT_MAX_ITERS` and `LLM_AGENT_MAX_ITERS_CAP` still override the defaults. Regression coverage added in `tests/test_agent_max_iters.py`.
- **Release packaging** — the Windows installer now ships every v0.8.0 runtime module, Manim assets, the DeepSeek tokenizer and the HTML renderer dependencies (GSAP and playwright-core); keep-data uninstall preserves the API key, chats, prompts, Data Studio workspace, command-run transcripts, visual evidence and local skills. READMEs, the installer guide, privacy policy and bilingual release notes are updated to v0.8.0, and the all-platform build workflow installs the renderer dependencies before packaging.

### Fixed

- **Installed app no longer crashes on startup with `ModuleNotFoundError: No module named 'requests'`** — `requirements.txt` and `pyproject.toml` now declare `requests` (imported by Video Studio at startup), `Pillow` (title cards, subtitles and covers), and `numpy`, `scipy`, `pypinyin` for the bundled local 汉字视频制作 skill, and pins `tokenizers` below 1.0 because v1.x removed `Tokenizer.encode` used by `deepseek_tokens.py`. The installer's verification step now imports every declared runtime package and runs the bundled DeepSeek tokenizer before reporting success, so a missing or incompatible environment fails during installation instead of at first launch or first chat. Existing installs can re-run the repaired installer (Upgrade / repair) or run `pip install -r requirements.txt`. Regression coverage: `tests/test_installer_dependencies.py`.
- **修复安装版启动报 `ModuleNotFoundError: No module named 'requests'`** — `requirements.txt` 与 `pyproject.toml` 补齐 `requests`（Video Studio 启动时导入）、`Pillow`（字幕、标题卡与封面渲染），以及随包“汉字视频制作”本地技能需要的 `numpy`、`scipy`、`pypinyin`，并把 `tokenizers` 锁定在 `<1.0.0`（1.x 移除了 `deepseek_tokens.py` 依赖的 `Tokenizer.encode`）。安装器验证步骤现在会导入全部声明的运行时包并实际运行随包 DeepSeek tokenizer，缺依赖或版本不兼容会在安装阶段明确失败，而不是首次启动或首次对话才崩溃。已安装旧 0.8.0 的用户可重新运行修复后的安装器选择“升级 / 修复”，或执行 `pip install -r requirements.txt`。新增回归测试 `tests/test_installer_dependencies.py`。

- **Update checks no longer fail with `HTTP 403 Forbidden`** — Gitee's unauthenticated v5 API answers `403 Rate Limit Exceeded` from shared networks even for a single check. Checks now prefer Gitee's public release feed (the JSON the release page itself uses), then fall back to API v5 and the release page HTML; they prefer `attach_files` download URLs, race both attachment URLs, retry a stalled TLS handshake, and use the system `curl` when available so slow OpenSSL handshakes no longer break checks or installer downloads. Up-to-date clients skip the release manifest, failed checks return a localised rate-limit / timeout / network / server reason instead of a raw HTTP error, and an installer removed by a security scanner is reported clearly. Tests cover the feed normaliser, both fallbacks, error codes, the manifest skip and security-scanner removal.
- **更新检查不再报 403** — Gitee 未鉴权的 v5 API 在共享网络下连一次检查都会返回 `403 Rate Limit Exceeded`。现在优先读取 Gitee 公开发布页同款 release feed（无需 token、不受 v5 限流），依次降级到 API v5 与发布页 HTML；优先使用 `attach_files` 直链、并发拉取两个附件地址、对偶发的 TLS 握手超时重试，并在系统有 `curl` 时改用它，避免 OpenSSL 握手卡住导致检查或下载失败。已是最新版本时跳过发布清单；失败时按限流/超时/网络/服务器给出本地化提示，安装包被安全软件拦截也会给出明确说明并清理残留文件。
- **检查点“全选删除/批量删除”不再卡住** — 删除大快照原先在请求线程中同步递归 `rmtree` 后才更新索引；测试工作区 11 个检查点合计约 400 GB、百万级文件，界面看似无反应。现在在同一磁盘内把快照目录原子重命名到隐藏 `.checkpoints-trash` 后立即更新索引并响应，后台线程再清理并在下次加载列表时自动续清遗留暂存；删除仍严格按当前工作区索引校验 id，失败时回滚已移动目录，保留原有“最后一个快照删除后移除 `.checkpoints`”行为。`.checkpoints-trash` 已从快照、工作区文件列表/watcher/搜索/Studio 等排除并加入 `.gitignore`。删除期间所有检查点选择/取消/新增/单删/批量按钮均锁定并显示“正在删除…”，成功后提示“已移除 N 个检查点，文件在后台继续清理”，失败有错误 toast；回归测试覆盖后台清理被阻塞时接口仍即时返回、隐藏暂存目录不被快照复制、失败回滚、遗留清理、工作区列表隐藏以及浏览器中“全选→删除→确认→空列表”的忙碌状态。
- **Concurrent chats now keep separate Context / Output monitors** — switching between questions showed the same values because `context` events from every background stream overwrote one page-global breakdown, and the Output gauge was never refreshed from the session being opened. Each session now owns its latest context breakdown and output-token snapshot; background streams only update their own session, switching tabs redraws both rows (and the context popover) from that session, and the live/finalize paths preserve the gauge across finishes. Regression coverage added in `tests/test_session_monitor.py` (two concurrent mocked streams, background-event isolation, switch-back and finalize checks).
- **Session cost breakdown now includes TTS, ASR, OCR, web tools and auxiliary vision — with a hover/focus ledger** — the previous total only summed main model tokens, omitting paid tools entirely (the saved Chen run alone had 55 TTS calls / 1,386 billed chars, 55 ASR calls / 200 billed seconds, 10 billable searches and 2 fetches). `text_to_speech`, `compose_media` narration, `speech_to_text`, `ocr`, `vision_read`, `web_search` and `web_fetch` now return structured usage records that the Agent emits as `tool_usage` SSE events; read-aloud TTS, microphone/attachment ASR, attachment OCR, prompt polishing and follow-up suggestions are recorded from their existing API responses with exact headers/usage. A persisted `usageCostBreakdown` ledger tracks model tokens by model plus TTS, ASR, OCR, web search/fetch, and unpriced historical vision calls. Hovering, focusing, or tapping the status-bar cost, the Account session cost, or any reply's cost badge opens a detailed popup showing total CNY/USD, model-by-model token counts and cost, tool call/character/second/page counts, list unit prices, and exclusions. Legacy sessions migrate to version 3 once, including parsing already-saved TTS/ASR/OCR/web tool results (the Chen session becomes ¥4.73 / ≈$0.657 for its persisted first turn; 32 pre-ledger `vision_read` calls are explicitly flagged as unpriced). See `tests/test_tool_cost_ledger.py`, `tests/test_chat_media_links.py` and `tests/test_usage_metrics.py`.
- **Session cost estimates now price cache hits and cache misses separately** — the previous estimator charged every prompt token at the cache-miss list price, ignoring `prompt_cache_hit_tokens`. A cache-heavy long run (for example 98.9% cache hits) could therefore be overstated by more than 20×. The pricing table now carries separate Beijing-time peak/off-peak cache-hit rates (Flash ¥0.04/¥0.02, V4 Pro ¥0.30/¥0.15 per 1M tokens), each settled usage event includes its completion timestamp, and Auto/multi-model events are priced per model from provider-reported hit/miss/output buckets. Existing saved sessions are migrated on load: session totals and per-message cost badges are rebased from the old total once, with `usageCostVersion` preventing repeat migration; legacy entries without cache-hit data keep their conservative fallback. Regression coverage in `tests/test_usage_metrics.py` includes the real Chen session totals (¥88.73 → ¥4.21 / $0.5845 for its persisted first turn), schedule boundaries, missing hit data and Auto/model rates.
- **Chat file links now respect the deliverables folder heading** — clicking a filename such as `汉字陈_一个字三重身份_180秒教育视频.mp4` in a summary table resolved it against the workspace root instead of the nearby `陈/deliverables/` context, producing a 404 JSON response that `<video>` reported as “浏览器不支持此媒体格式。” (the MP4 itself is valid H.264/AAC with faststart). The renderer now binds bare filename links to the nearest preceding folder link, and the new `/api/file/stat` preflight verifies the resolved path (with an exact-name workspace search fallback for bare names) before opening the editor. Missing files now show a localized “File not found” toast rather than a fake codec error; the viewer also distinguishes a moved file from an unsupported format. Regression coverage in `tests/test_chat_media_links.py` includes a real headless-browser link click and the missing-file toast.
- **Restored chat history kept the whole Agent process and final answer** — a long run's persisted transcript could be only the user prompt plus an empty assistant placeholder with a cost number. Work steps and the phase plan were attached only at stream finalization, prompt previews made the saved history exceed the browser quota before the server mirror was even scheduled, and background sessions stopped collecting steps while another tab was open. Live snapshots now include content, steps, phases and artifacts; the server mirror is scheduled independently of localStorage (with a lighter local fallback); background streams keep collecting their process; and `/api/chat-history` enriches stale entries from the newer `.sessions/<runId>.json` snapshot (steps/answers/phase plan, including turns the browser never received). Interrupted replies are labelled, can be expanded to inspect all restored work steps, and offer a one-click **Continue this run** action; future Agent snapshots also persist the final assistant answer.
- **Release publishing is now safe on weak networks** — `tools/publish_release.py` prefers the system `curl` (with a `urllib` fallback), retries transient API and upload failures with exponential backoff, detects uploads that Gitee accepted before a dropped connection so they are not duplicated, and always sends the logical attachment filename for curl multipart uploads (`latest.json` included). Replacement installer, checksum and manifest are uploaded **before** superseded assets are deleted, followed by a final asset check, so a dropped connection can no longer leave a release without its installer or manifest. Offline regression tests are in `tests/test_publish_release.py`.
- **弱网下发布 Release 不再误删资产** — `tools/publish_release.py` 优先使用系统 `curl`（`urllib` 作为回退），对 API 与上传的瞬时失败做指数退避重试；如果 Gitee 已接收上传但连接中断，会先查询服务端新增附件并复用，避免重复上传；curl 上传始终显式传入附件名（包括 `latest.json`）。新的安装包、校验和与清单会**全部上传成功后才删除**旧资产，并在最后核对资产齐全；新增离线回归测试见 `tests/test_publish_release.py`。

## [0.7.0] - 2026-12-15

### Added

- **Workspace panel layout toggles** — a pinned footer in the Workspace sidebar now has separate
  **Editor** and **Agent** icon buttons that collapse or expand the middle editor and the right-hand
  agent panel. Collapsing frees the panel's width for the workspace file list, opening a file
  re-expands the editor, and both panel states persist across reloads.
- **System prompt manager (Settings → System prompts)** — a full split-view editor for all seven
  built-in prompt families: chat assistant, Agent, Plan (chat only), Plan with project tools,
  history summarization, dictation polish and skill drafting. Every prompt has independent
  English and Chinese variants, a pause switch that keeps a custom edit without using it, and a
  confirmed **Restore original** action for each language plus **Reset all**. The built-in text in
  `config.py` remains untouched as the canonical original.
- **Safe prompt workflow** — the editor shows a live side-by-side diff against the original,
  character/estimated-token/line counts, clickable runtime variables with their current values
  and warnings when variables are missing; named profiles can be saved, updated, applied,
  re-applied or deleted; the newest 12 saved revisions per variant can be previewed and restored;
  and the whole store can be exported/imported as JSON. Edits apply to the next model request and
  persist locally in `.system-prompts.json` (no migration needed). The prompt store is included
  in installer upgrades and keep-data uninstalls.

### Changed

- The CUA guide (`docs/computer-use.md`) now includes a complete Chinese translation alongside
  the English guide.
- READMEs, the installer guide, the privacy policy and release notes now describe the system
  prompt manager and the workspace layout toggles; README badges, hero version badges, build
  examples and tooling examples point at v0.7.0. A new Settings → System prompts screenshot is
  included in both READMEs.
- **Release packaging** — the Windows installer ships `system_prompts.py`, preserves
  `.system-prompts.json` on upgrades and keep-data uninstalls, and is rebuilt from this release.
  Existing sessions, settings and saved folders need no migration.

## [0.6.1] - 2026-12-14

### Added

- **Native Computer Use Agent (CUA)** — the new `computer_use` tool lets DeepSeek V4.1-Flash
  operate real desktop applications through `deepseek-flash`: list windows, capture an app window,
  focus it, click/double-click, move, drag, scroll, type and press key combinations. Every action
  returns a fresh screenshot as a native image inside the tool result, so the model continues from
  the current screen instead of a text-only proxy. The conversation shows a screenshot gallery and
  keeps the files under `.kungfu/cua/`. See `docs/computer-use.md`.
- **Per-application consent** — the first screenshot or action on an app opens a dedicated
  "Application access" dialog naming the app and window. Approval lasts for that task only, denials
  are remembered for the task, and the gate applies in Agent mode as well. Switching foreground to
  a different app stops the step without capturing it. `list_windows` stays read-only, hides window
  titles until that app is approved, and Plan mode has no CUA tools.
- **Windows, macOS and X11 backends** — Windows 11 uses ctypes + PowerShell/.NET with no extra pip
  dependency (Pillow is used when present); macOS combines System Events/`screencapture` with
  optional `pyautogui`; Linux uses `wmctrl`/`xdotool` and Pillow or ImageMagick/scrot. Unsupported
  platforms fail closed with installation guidance instead of claiming success.
- **CUA-aware routing** — Auto routes screens and desktop phases to Flash; computer-use steps are
  removed from Pro tool lists and are never escalated from Flash to Pro. The planner and executor
  prompts now understand that CUA requires native vision.
- **Safety rails and tests** — confirmation rules for payments, messages, submissions, deletions,
  security changes and other irreversible actions; prompt-injection and secret-handling guidance;
  an action cap; geometry-change detection that refuses stale coordinates; bounded screenshot
  history in the model context. New tests cover consent, denials, coordinate mapping, stale
  geometry, image tool messages, Pro filtering and Auto non-escalation.

### Changed

- Agent system prompts (English and Chinese) document the CUA workflow, target/coordinate rules,
  approval limits, sensitive-action confirmations and untrusted screen content.
- READMEs, the privacy policy, and the model/permission tables describe CUA, the per-app approval
  flow and platform requirements. Added the [CUA guide](docs/computer-use.md).
- The command approval modal now renders app-access requests with an "Allow app" action instead of
  an editable shell command; CUA screenshots are labelled in their own gallery.
- **Installer payload** — setup now also installs the Computer Use, Data Studio and Skills guides
  under `<install>\docs`, and its smoke test checks `tools\computer_tools.py` plus
  `docs\computer-use.md`.
- **Release packaging** — README badges, hero version badges, the installer guide and release notes
  now point at v0.6.1, and the Windows installer is rebuilt from this release.

## [0.6.0] - 2026-12-08

### Added

- **`csdn-release-article` built-in skill** — drafts or rewrites Chinese CSDN release articles
  in Markdown, blending past coverage with new release demos, runnable examples, verified media
  and light humor when requested.
- **Relationship cardinality in the Data Manager map** — every table link now reports how its two
  ends relate: one-to-one, one-to-many, many-to-one or many-to-many. The map draws crow's-foot
  caps (a bar for one, a three-pronged foot for many), places fixed-size `1:1` / `1→N` / `N→1` /
  `N:M` pills beside each curve, adds a cardinality legend with live counts and a reading-direction
  switch, and keeps the pills legible while the map is zoomed. The details panel explains each
  edge, the unique-key evidence behind a one-to-one link, and the junction table behind an `N:M`
  bridge. Junction detection derives a many-to-many relationship when a composite-key table links
  two or more tables.

### Changed

- **Insurance demo** — the distribution database gains a `product_channels` junction table
  (24 product × channel rows), taking the demo to 12 tables, 18 key links and one many-to-many
  bridge. Demo databases regenerate automatically on the next launch.
- **Installer and docs** — the installer now ships all 18 built-in skills, including
  `csdn-release-article`; README badges, the relationship-map screenshots and the installer guide
  point at v0.6.0.

## [0.5.1] - 2026-12-07

### Added

- **Six new built-in skills** (17 in total; the ten newest carry a short Chinese gist),
  distilled from real release and documentation work: `clarify-before-acting` (when and how to
  ask with `ask_user`), `release-preparation` (single-source version bump, changelog and notes,
  annotated tag, installer build and checksum, no push without approval), `readme-docs-polish`
  (overview-first structure, bilingual parity, monochrome SVG icons instead of emoji, link and
  anchor checks), `app-demo-recording` (GIF/MP4 tours and screenshots through headless Chrome),
  `hero-image-composition` (covers and banners from real screenshots) and
  `windows-powershell-pitfalls` (quoting, array flattening, encodings and execution policy).

### Changed

- The agent skill catalog budget grows from 6,000 to 8,000 characters so all 17 built-in skills
  fit without truncation.
- The README banner shows v0.5.1 and the "new in" line and Skills row mention the larger
  built-in skill set. `docs/skills.md` lists all 17 skills.

## [0.5.0] - 2026-12-07

Highlights: the new **Data Studio** analytics workspace, local **skills**, interactive **visual
tests**, checkpoint management and a redesigned README and cover.

### Added

- **Checkpoint management** — the checkpoint panel gains a selection mode: tick rows (or **All**),
  see the selected count, and delete the whole selection in one confirmed request. The new batch
  `POST /api/checkpoint/delete` accepts `ids` (the legacy `id` shape still works), updates the
  index once, rejects forged/foreign ids and cleans up a folder's snapshot storage when its last
  checkpoint is deleted. The list itself is easier to scan: a header count with total snapshot
  size, relative times with the exact timestamp and size in tooltips, an **Auto** badge, and
  compact restore/delete icon buttons. Single delete and restore are unchanged.
- **Data Studio chart engine and visual refresh** — a new dependency-free SVG engine
  (`studio_charts.js`) now draws every chart in the SQL Visual, Pivot Chart, Dashboard, Analysis
  exhibits and exports. Twenty chart types: column, bar, stacked, 100% stacked, combo (dual axis),
  line, area, **waterfall**, pie, donut, treemap, funnel, histogram, box plot, heatmap, scatter,
  bubble, radar, gauge and Sankey. Charts gain crosshair tooltips with per-series values,
  hover highlighting, drag-to-zoom (with *Reset zoom*), click-to-hide legends, number formats,
  sorting, smooth lines, nine palettes, conditional formatting (threshold / gradient), PNG and SVG
  export, and one consistent empty / loading / error state. The SQL Visual gains series split,
  palette, labels and export controls, numeric result headers align with their cells, and a shared
  "modern BI" style layer (radius, elevation, focus rings, card surfaces) unifies every tab in
  light and dark themes. AI chart and insight prompts know the new types.
- **Four new built-in skills** — `data-visualization-design`, `svg-chart-engine`,
  `frontend-module-extraction` and `llm-structured-output` (with short Chinese summaries in their
  descriptions), distilled from the Data Studio chart work. `web-ui-testing` gains matrix
  verification of visual components (jsdom smoke tests, system-browser screenshots, contact
  sheets), and `ui-ux-polish` gains guidance for analytics and dashboard screens.
- **Interactive visual tests** — `visual_test` now drives web pages in a real headless browser
  instead of taking one static screenshot: it scrolls each page segment by segment (the window or
  the app's main scroll container), auto-explores menus, tabs and dialog triggers (only controls
  with an opening intent are clicked; destructive-looking controls are skipped), and runs optional
  agent `steps` (click/hover/type/select/press/scroll/
  wait/goto/screenshot). The report adds load timing, UI response times, controls with no visible
  change, console errors/uncaught exceptions and failed requests; screenshots are reviewed by the
  vision model in parallel with per-shot context. Uses Playwright when installed, otherwise a
  built-in, dependency-free Chrome DevTools client (`tools/browser_driver.py`); falls back to the
  previous static capture if neither can start. New parameters: `steps`, `explore`,
  `explore_limit`, `max_scroll_shots`.

- **Skills** — reusable local `SKILL.md` instruction packs for the agent. Project
  (`.kungfu/skills`, `.claude/skills`) and global (`~/.kungfu/skills`, `~/.claude/skills`) skills are
  discovered automatically; the agent receives a compact catalog and loads full instructions or
  bundled text resources on demand through the new read-only `load_skill` tool. Settings → Skills
  lists, enables/disables and creates a starter `code-review` skill. State is stored in
  `~/.kungfu/skills.json`. Built-in skills are available by default (lowest precedence; each can
  be disabled or shadowed by a user skill of the same name): `skill-creator` (first), plus the
  web/app programming set `web-feature-delivery`, `ui-ux-polish`, `web-ui-testing`,
  `code-review`, `safe-file-operations` and `app-troubleshooting`. Their texts live in the new
  `builtin_skills.py` module. **Import skill
  folder…** (Settings → Skills, and **Import folder** in the composer picker) copies an existing
  skill folder — or a folder of skills — with its bundled files into the project/global skills
  root.
- **Skill management** — Settings → Skills adds search and scope/status filters, an in-app
  SKILL.md editor (conflict-safe saves), per-skill Open folder / Copy / Move between project and
  global / Export .zip / Delete (to the Recycle Bin), bulk enable/disable/delete, **Import .zip…**,
  and an "Overridden" tag for skills shadowed by a same-named higher-priority skill.
- **Composer skills** — a Skills button in the chat composer (badge = enabled skills) opens a
  searchable picker to enable/disable skills and attach them to the next message; attached skills
  become removable chips and add an explicit `load_skill` directive to the prompt. Typing `/` in
  the composer opens the same picker, and the composer's keyboard hint advertises `/` for skills
  next to `#` for file references. **From this chat** drafts a new skill from the current
  conversation with the configured model, shows it as an editable form (name, description, when
  to use, instructions, project/global scope) and saves the reviewed `SKILL.md`; nothing is
  written until Save, and an existing skill prompts before overwrite.
- **Data Studio** — a VS Code-style activity rail now opens an integrated analytics workspace with
  seven linked surfaces: Data Manager, SQL editor, pivot tables, pivot charts, dashboards,
  AI-written analyses and automations. Includes schema-aware SQL editing, query history, automatic
  visuals, drag-and-resize dashboards, analysis templates, CSV/HTML/print exports and workspace
  autosave under `.kungfu-studio/`.
- **Data Manager** — a database-tool style browser for every source: expandable database/table/
  column tree, read-only row grid with sort, paging, CSV export and schema/key details; a
  cross-database relationship map (declared keys solid, inferred keys dashed, with confidence and
  evidence); type-aware per-column filters with contains/equals/comparisons/between/empty
  operators, match all/any, removable filter chips and searchable distinct-value dropdowns; and
  one-click conversion of the filtered view to a new SQL query (preview, copy, optional paging and
  explicit columns).
- Unified sources for SQLite, CSV/TSV/TXT, JSON/JSONL and XLSX, plus optional SQL Server, Oracle,
  Access, Trino, PostgreSQL and MySQL drivers detected with in-app install guidance.
- Whale Copilot for SQL generation/fixes/explanations, pivot and chart configuration, dashboard
  planning, section-by-section report drafting and natural-language automation runbooks.
- **Insurance demo** — a one-click, temporary Data Studio workspace for a monthly insurance sales
  review. It generates four linked SQLite databases (sales, customer 360, distribution master and
  service operations) with 11 tables and 16 key links (13 across databases), and ships seven
  queries, three pivots, five charts, an executive dashboard, a six-section AI-assisted report
  and a monthly automation. The demo workspace is held in memory (autosave disabled) and never
  overwrites the user's workspace; its generated databases live under `.kungfu-studio/demo/`.
- Server-enforced read-only SQL guard, memory-only database credentials and bounded AI context
  (schema plus small samples only).

### Changed

- **Language in the rail + theme modes** — the language toggle now sits directly above Settings in
  the activity rail and still applies to the whole application, including Data Studio. Data Studio
  gains a complete English → Simplified Chinese layer (`studio_i18n.js` + `studio_zh.js`) with live
  switching; user data (asset, dataset and field names) is deliberately left untranslated.
- **Help lives on the rail logo** — the generic "?" button is gone from the activity rail. The
  Kung Fu Whale logo at the top-left is now a real button (hover, active and focus-visible states,
  localized "Help" tooltip/aria-label) and opens the same welcome guide, so the brand mark is the
  single help entry point.
- **Follow-system theme** — System / Light / Dark are available in **Settings → General** and in a
  three-option menu on the rail theme button; System reacts to OS theme changes.
- **Dashboard canvas** — the Data Studio dashboard is now a fully customisable canvas. Snap to 12,
  16 or 24 columns or switch to freeform; drag cards from the header and resize them from all eight
  edges; collisions push cards down and can be tidied or auto-arranged; undo/redo covers every
  layout change; and the toolbar previews 1440 / 1200 / 1024 / 768 / 420 px widths or presents the
  dashboard full screen. Dashboard settings add density presets, row height, gap, padding,
  background, accent, corner radius, shadows, headers and fixed/fluid width. Each widget gains its
  own settings — KPI format, decimals, prefix/suffix, comparison delta and sparkline; chart type,
  palette, legend, labels and stacking; pivot row limit; note Markdown, text size and alignment —
  plus accent, fill, alignment, padding, radius, header visibility and exact size fields. HTML and
  print exports now reproduce the saved geometry and widget styling.
- **Guided tour** — the tour now covers the rail controls, language and theme placement, and walks
  through the full Data Studio demo: the cross-database relationship map, SQL, pivot, chart,
  dashboard, AI report, automation and the copilot. Opening the demo during the tour is cleaned up
  when the tour ends.

### Fixed

- **Data Studio reliability** — workspace saves are serialised and cannot overwrite a workspace
  before it has loaded or while the demo is being restored. Imports handle Windows-encoded CSVs,
  blank cells and leading-zero IDs correctly, and warn when the 200,000-row import cap is hit.
  Generated Browse/export SQL and CSV exports follow the connector dialect instead of hard-coding
  `LIMIT` and double-quoted identifiers.
- **Skills safety** — replacing a skill is recoverable, the SKILL.md editor's conflict check works
  through the browser, and hostile ZIP names, symlinked resources and junctioned skill folders are
  refused or removed without touching their targets.
- **Visual tests** — only controls with an opening intent are auto-clicked, local `file:` URLs are
  restricted to the working folder, and the browser process and temporary profile are cleaned up
  when the app exits or the run is interrupted.
- **SQL editor background** — the editor, gutter, header and status bar now follow the app theme
  (light editor on the light theme, dark editor on the dark theme) instead of staying dark in a
  light workspace. Syntax colours are tuned for both surfaces.

### Removed

- Duplicate chrome: the theme, settings and help buttons exist only in the activity rail, the
  redundant "AI Chat" rail item is gone, the Explorer header no longer repeats the app logo, and
  the floating editor folder button was removed in favour of the rail Explorer toggle.

### Documentation

- **Redesigned cover and introduction** — new English and Chinese covers (`docs/assets/hero-*.jpg`)
  show the coding assistant and Data Studio side by side, and both READMEs now open with an
  overview of the two halves of the app. The READMEs are reorganised (Overview, Demo, Quick start,
  Capabilities, Data Studio, Models, Architecture, Development, Privacy, Troubleshooting) and use a
  small monochrome SVG icon set (`docs/assets/icons/`) instead of emoji.
- **Data Studio tour** — a 90-second recorded tour of all seven tabs on the insurance demo
  (`docs/assets/studio-tour-{en,zh}.gif` / `.mp4`) and a per-tab screenshot gallery in the READMEs
  and the Data Studio guide; the installer guide points new users to the demo.
- The architecture diagram, privacy notes and troubleshooting table now cover Data Studio.
- Tighten the Chinese and English READMEs, installer guide, policies and release notes.
- Replace the slideshow GIFs with real, captioned game-building recordings in both languages.
- Refresh the hero banners and screenshot gallery, including dark-theme voice input,
  follow-up suggestions and illustrative update dialogs.
- Move Quick start right after the demo, split source setup into Windows and macOS/Linux
  commands, and add a Chinese/English cover image (`docs/assets/cover-zh.jpg`).

## [0.4.6] - 2026-11-29

### Added

- **Inline follow-up suggestions** — after each completed answer, up to four contextual
  follow-up questions appear directly below the conversation as clickable chips.
- Clicking a chip sends that question immediately; the suggestion card can be dismissed without
  opening any modal or separate window.
- Suggestions adapt to the latest result (images, errors, tests, code/files) and the UI language,
  and are hidden while a response is streaming.

## [0.4.5] - 2026-11-29

### Added

- **Persistent follow-up context** — every history session stores a compact context digest
  containing the conversation, phase plan, tool calls/results and final outcome. The server
  injects it into follow-up requests, so reopening a chat works even when the working folder or
  permission mode has changed or the temporary `.sessions` run state is gone.
- Context is rebuilt after every completed assistant response and when older sessions are loaded.

### Note

- This build is **unsigned**. Windows Smart App Control / SmartScreen may block the installer.

## [0.4.4] - 2026-11-29

### Changed

- Added Windows `ProductName` / `ProductVersion` metadata to the launcher and setup binaries.
- Added the privacy policy, code-signing documentation, and GitHub Actions installer build documentation.
- No data migration is required; `.chat-history.json` and existing sessions are preserved.

### Note

- This build is **unsigned**. Windows Smart App Control / SmartScreen may block it; a signed build
  requires a trusted code-signing certificate.

## [0.4.3] - 2026-11-29

### Fixed

- **Recovered history merge** — server and browser histories are merged by session ID, preferring
  the newer `updatedAt`. This restores a full conversation over a local 2-message stub instead of
  ignoring the backup when any local history exists.
- **Null message rendering** — assistant/tool messages with `null` content no longer break the
  chat renderer.

### Changed

- The history backup now includes a readable recovered transcript from the installation's
  `.sessions` run state when available.

## [0.4.2] - 2026-11-29

### Fixed

- **In-app restart after upgrade** — the version poll now handles `/api/version` correctly
  (the query-string request previously returned 404, leaving the update dialog stuck until timeout).
- **Chat history loss** — browser sessions are mirrored to `.chat-history.json` in the install
  folder and restored automatically when a browser origin/profile has no local history. The file
  is preserved by upgrades and by keep-data uninstalls.

### Changed

- The update reconnect poll uses a no-store `/api/version` request and recovers the server-side
  history backup after the new process starts.

## [0.4.1] - 2026-11-29

### Added

- **Working-folder refresh** — a header refresh button reloads the current folder,
  preserves expanded subfolders and scroll position, shows a spinner/disabled state
  while loading, and reports success or failure with a toast.

## [0.4.0] - 2026-11-29

### Added

- **Windows installer** — administrator (UAC) setup for Python 3.12+ machines with a bilingual wizard,
  monochrome black/white theme, any-drive `KungFuWhale` parent-folder picker, tray launcher, same-exe
  maintenance/uninstall, and writable-data ACL.
- **Guided product tour** — a five-step bilingual spotlight tour after onboarding on every start,
  with Back/Next/Skip, keyboard navigation, a “Don’t show on next start” opt-out in `localStorage`,
  and replay from the reference guide.
- **In-app updates** — Gitee Release checks at startup and every 6 hours, a status-bar update badge,
  release-notes dialog, download progress, SHA-256 verification (plus Authenticode verification when
  the manifest carries a signer thumbprint), silent install and automatic page reconnect.
- **Upgrade / repair and uninstall maintenance screen** when the setup executable is run again on an
  installed machine; uninstall keeps user data by default.
- **Release tooling** — installer builds with optional code-signing support and metadata,
  `latest.json` manifest generation, Gitee release/asset publishing and checksum assets.
- **Installer validation** — end-to-end smoke test, Unicode shortcut support for redirected desktops,
  uninstall-target safety checks and engine-level venv/cleanup probes.

### Changed

- Version reporting is now sourced from `pyproject.toml` and exposed through `/api/version`.
- The web app adds Settings → About with update checks and links to Gitee release notes.
- Silent installer mode supports `/launch /noopen` for in-app updates that reconnect the current tab.

### Security

- Update installers are downloaded only over HTTPS from `gitee.com`, checked against the manifest
  SHA-256, and verified against the release certificate thumbprint when the manifest provides one
  before execution.
- Update POST endpoints enforce same-origin requests; shutdown remains token-protected.

### Notes

- The v0.4.0 release is unsigned; Windows 11 Smart App Control / SmartScreen may block it. A trusted
  code-signing certificate is required for signed builds; see
  [installer/README.md](installer/README.md).

## [0.3.0] - 2026-11-24

### Added

- **Voice input with DeepSeek ASR** — record from the composer, transcribe automatically, correct
  recognition errors and structure the transcript into a coding prompt. The polished prompt is
  inserted for review; the original transcript can be restored in one click.
- **Audio attachment transcription** — attached audio files are transcribed automatically and the
  transcript is included as conversation context.
- **TTS read-aloud** — a Read aloud control under every assistant answer, with Stella / Tide
  voices, prose-only extraction, per-answer audio caching and cost confirmation for long answers.
- **Agent voice and media tools** — `speech_to_text` for timestamped workspace audio/video
  transcription (automatic splitting, up to 30 minutes), `text_to_speech` for narration, and
  `compose_media` for MP4 composition from storyboard images or a video with narration and music.
- **Files API integration** — server-side upload, list, retrieve and delete operations with
  duplicate detection, configurable expiry and a Settings → Files manager.
- **Clickable file paths** — paths in answers open the editor's text, code, Office, PDF, image,
  audio/video and binary viewers; inline code, tables and plain prose are supported.
- **Media previews in chat** — generated audio and video artifacts render with native controls and
  an Open file link.
- **Notebook language expansion** — additional cell runtimes and magics, including HTML, Markdown,
  SQL, Node.js, shells, Bun/Deno TypeScript, Ruby, Perl, PHP, R, Julia, Lua and compiled languages.
- **Release documentation** — rebuilt bilingual READMEs, a refreshed hero animation, current-UI
  gallery images and this changelog.

### Changed

- Refreshed the monochrome application shell and animated whale logo while keeping the editor
  syntax colors, green success states and red destructive states.
- Expanded the voice settings section with read-aloud preferences and automatic prompt polishing.
- Updated runtime documentation: **Python 3.12.x** is the recommended baseline and
  **Node.js 22.x LTS** is recommended for JavaScript / TypeScript notebook cells (optional for the
  rest of the app).

### Fixed

- Markdown tables now render inline code, bold and links correctly.
- File names are no longer split inside table cells; long tables scroll horizontally.
- File links cover media, Office, PDF, image, notebook and archive extensions with a consistent
  editor-opening flow.
- Improved light-theme contrast for process cards, send controls and file-link chips.

### Security

- DeepSeek keys remain server-side; audio and TTS requests use the server proxy.
- Uploaded audio used for transcription is written to temporary files and deleted after the request.
- Visual-test screenshots and uploaded Files API assets are subject to the documented local and
  provider boundaries.

## [0.2.0] - 2026-11-22

### Added

- Auto model routing with a Pro planner and Pro/Flash phase execution.
- Real browser visual verification with screenshots kept in the conversation.
- Notebook run/fix flow, image viewer, `#` workspace references and HTML code-block preview.
- Live per-second time, cost, token and balance tracking with per-answer accounting.

[Unreleased]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.8.0...HEAD
[0.8.0]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.7.0...v0.8.0
[0.7.0]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.6.1...v0.7.0
[0.6.1]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.6.0...v0.6.1
[0.6.0]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.5.1...v0.6.0
[0.5.1]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.5.0...v0.5.1
[0.5.0]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.6...v0.5.0
[0.4.6]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.5...v0.4.6
[0.4.5]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.4...v0.4.5
[0.4.4]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.3...v0.4.4
[0.4.3]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.2...v0.4.3
[0.4.2]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.1...v0.4.2
[0.4.1]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.0...v0.4.1
[0.4.0]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.3.0...v0.4.0
[0.3.0]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.2.0...v0.3.0
[0.2.0]: https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v0.2.0
