# 00 · 单字入口、考据交接与并行隔离

> 本文件是 v1.5.0 的执行契约。`SKILL.md` 已给出最高优先级规则；需要核对路径、交接格式、并行操作或恢复方法时读本文件。

## 1. 输入契约：一个汉字就开工

- 用户只发来 **一个汉字**（如 `医`），或把本 Skill 附在只含一个汉字的请求上，即为完整输入。去掉首尾空白和成对引号 `「」『』“”"'` 后应恰好是一个汉字码位。
- 单字模式不再索要 Brief、受众、风格、时长、配音声线或 MiniMax Key，也不把分镜/研究 Gate 变成人工审批：**研究 → 脚本 → 配音 → 画面 → 混音 → QA → 交付连续自动执行**。
- 若用户额外写了明确要求（如“竖屏”“用粤语”“重做配音”），把要求当作覆盖项；只对有歧义或相互冲突的覆盖项提问。若连一个合法汉字都没有（如两个字的词、英文、空输入），只回一句请用户给一个汉字。
- 默认值已写在 `SKILL.md §0.1`：`<汉字>/` 为唯一项目目录；`180.0 s`、1920×1080、30 fps、简体中文、神秘·有趣·严谨；主旁白 DeepSeek `stella`；默认**跳过** MiniMax 国风片头，不调用任何 MiniMax 付费接口。只有用户**明确要求**做片头并已有有效区域凭据时才走可选分支；不能因此停下默认流程。

## 2. 四个符号，一条目录边界

| 符号 | 含义 |
|---|---|
| `W` | KFW 当前选择的工作文件夹；`run_command` 每次从 `W` 启动（`cd` 不跨调用保留） |
| `CHAR` | 唯一输入汉字，也是文件夹名 |
| `P = W/<CHAR>/` | 该汉字的唯一项目根；本次制作的全部项目文件都在这里 |
| `S` | `load_skill(name="汉字视频制作")` 返回的本地技能目录路径（`Path:` 字段）；脚本、参考、模板从这里读取，生产过程中**不要改 `S`、不要把成品写到 `S`** |

**必须保持的边界**

1. 在 KFW 的 `write_file` / `edit_file` / `read_file` 等工具里，路径相对 `W`，一律写 `<CHAR>/research/...`、`<CHAR>/script/...` 等，**不能省略 `<CHAR>/`**。
2. `run_command` 的 cwd 是 `W`，不是 `P`。把每个输出参数显式写成 `<CHAR>/...`；或只在同一条命令里临时 `cd` 到 `P`。Python 建议 `python -B`，避免在本地技能目录里生成 `__pycache__`。
3. 不把 `research/`、`audio/`、`video/`、`frames/`、`.hanzi-cache`、下载的字体等写到 `W` 根部；这些名字只在 `P` 内使用。跨字共用模板/脚本只从 `S` 读；`.env`/凭据只读，不为某个字改写或复制。
4. KFW 自身在应用数据目录保存的会话、命令记录属于应用状态；KFW `visual_test` 的截图请用 `output_dir="<CHAR>/logs/evidence-page-visual"` 显式收进 `P`。不要把系统临时目录或别的字的目录当作素材库。
5. 任务完成后做一次目录清点，最终回复给出 `P` 的绝对链接；不要把 `W` 根部散落文件或未授权内容带入交付。

### 2.1 先初始化：一条命令创建/恢复 `P`

```text
python -B "<S>/scripts/hanzi_project.py" init --char <CHAR> --workspace "<W>"
```

- 输出 UTF-8 JSON：`project_root`、`state_file`、`created`、`reopened`、`run_id`、`stage`。新项目 `stage="research"`。
- 脚本只创建缺少的标准目录、`claims.csv`/`sources.csv` 表头与 `<CHAR>/.hanzi/project.json`，不写 `W` 内其他位置。
- **重复 `init` 是安全恢复**：保留已有文件、阶段与状态，只补齐缺的目录/表头，不覆盖旧版。若状态文件存在但汉字不符或损坏，停止并报告，不要删目录重来。
- 同一汉字已有 `P` 时不要另建 `<CHAR>-v2/` 作为新项目；修订仍在同一个 `P` 内用新版本文件名（例如 `deliverables/..._v2.mp4`）。阶段用
  `python -B "<S>/scripts/hanzi_project.py" stage --char <CHAR> --set <stage>` 记录（`research/script/voice/visual/assembly/qa/delivered`），`status` 可查看考据交接还缺哪些文件。

## 3. 自动调取「考据型资料页制作」：不是可选建议

读取 `汉字视频制作` 后，下一步立即调用：

```text
load_skill(name="考据型资料页制作")
```

读完整内容，并按它执行采集、证据分级、引文/授权核查、HTML 资料页与验证。它允许 `ask_user`，但在本流程里调用方已给定单字和目录，**不再向用户重问主题或 Brief**。所有检索笔记、来源快照、图片、页面源文件、单文件版和验证记录都放在 `P/research/`。

标准落盘（相对于 `P`）：

```text
research/
├─ evidence-page/
│  ├─ index.html                  可维护的 HTML 原版（内联 CSS；图片用本地 assets）
│  └─ assets/                     本地化图片等资源 + credits.csv（来源/作者/许可/访问日/相关性）
├─ evidence-dossier.html          真正离线单文件版（图片内嵌 data URI；无外部 CSS/JS/字体）
├─ fact-ledger.json               可机读事实清单：id、conclusion、evidence_grade、citations、notes
├─ claims.csv                     视频事实表：id 与台账一致；支撑脚本/字幕/画面
├─ sources.csv                    可定位来源：书名/篇名/版本/页码/URL/访问日/短引
├─ character-dossier.md           叙事版研究档案，写明不确定项与禁用表述
├─ validation.md                  结构/锚点/图片/外链/离线检查、视觉测试与风险
└─ stroke-study/                  现代字形笔画数据/研究页（仅现代几何，不作字源）
```

- `fact-ledger.json` 采用 `{"char":"…","generated_at":"…","entries":[…]}`；每项至少有 `id`、`conclusion`、`evidence_grade`（A/B/C/D/U）、`citations`（`sources.csv` 的 `Sxx` 列表）、`notes`。争议和不可用内容单列，不得写进确定语气。
- `claims.csv` 与 `sources.csv` 的表头由 `hanzi_project.py init` 建好；把台账结论转成视频用 claim id（`Hxx`），同一事实只用一套 id，避免台账、HTML、脚本互相矛盾。新加事实必须回写台账/来源并重新验证 HTML。
- 视觉验证：KFW 中调用 `visual_test`，`urls=["<CHAR>/research/evidence-page/index.html"]`，`output_dir="<CHAR>/logs/evidence-page-visual"`，`explore=false`；测试目录锚点、关键图片和单文件离线打开。结果写进 `validation.md`。若浏览器/工具不可用，如实记录限制，用可用的本地检查补足，不假称通过。
- **Research Gate 自动判定**：`evidence-dossier.html`、`evidence-page/index.html`、`fact-ledger.json`、`claims.csv`、`sources.csv`、`character-dossier.md`、`validation.md` 已存在；硬结论有等级和可定位引文；争议/转引/推测写明；单文件无外链渲染依赖；图片有授权清单。通过后设 `stage=script`，继续同一 `P` 做视频。
- 若来源暂时打不开：换用可核验的权威镜像/馆藏/原文，记录访问失败；无法核实的条目只进“不确定/不能用”，不编造引用。若完全无法建立最低证据，停下来报告具体缺口与已保存的文件，不把猜测做成“定论”成片。

## 4. 在同一个 `P` 里做完视频

`research/` 完成后**不换目录、不复制到第二个项目**，就在 `P` 内按 `SKILL.md §1` 的 P3–P7 推进：

| 阶段（`stage`） | 产出（都在 `P` 内） |
|---|---|
| `script` | `script/script.json`、`timeline.json`、`storyboard.md`、`captions.srt`；每条硬事实引用 `claims.csv` 的 id |
| `voice` | `audio/lines/*.wav|mp3`、`audio/lines.json` 或 `audio_lines_final.json`、`audio/pronunciation-audit.csv`、`audio/mix/`、实际时长与对齐记录 |
| `visual` | `video/stage/`、`video/frames/`、`video/reviewed/`（联系表/抽取帧）；字体放 `video/stage/assets/fonts/` |
| `assembly` | `video/body_silent.mp4`、`audio/final_mix.wav`、`build/chapters.ffmeta`、最终 MP4/SRT |
| `qa` | `logs/qa.json`、报告与制作说明；Dossier 的最终单文件也可另存到 `deliverables/` 并列入清单 |
| `delivered` | `deliverables/` 只留最终版（v1.23.0）：`汉字【X】（总结）.mp4`、`…_字幕.srt`、**`…_封面.jpg`（v1.15.0 古字环绕版：中心今字 + 环绕古字前身 + 附件同风格背景）**、`…_考据资料页.html`、`…_脚本与事实核查.md`、`…_制作说明.md`（旧版文件已删除） |

**v1.15.0 封面（古字环绕版）**：成片 QA 通过后、`stage=delivered` 之前，用 `scripts/make_cover.py`（模板 `templates/cover/glyph-orbit/`）生成 `cover/cover.html`、`assets/cover/*`、`deliverables/汉字【X】（总结）_封面.jpg`（v1.23.0 默认名）、`logs/cover_report.json`；`vision_read` 复检 1–3 轮；`制作说明.md` 追加“封面”一节。细则见 `references/15-cover-glyph-orbit.md`。

所有 TTS 的 `output`、`render_html_frames.mjs --out`、ffmpeg 输入输出、日志与报告都在 `P` 内；音频、字体、笔画缓存 (`research/stroke-study/cache`)、Chrome profile (`video/.runtime/`，正常会自动清理) 也按字隔离。步骤与 Gate 详见 `references/01-workflow.md`。

## 5. 并行制作：在 KFW 里同时做多个字

**推荐操作**：在同一个工作文件夹 `W` 打开多个 KFW 对话（各自独立会话），处于 Agent 模式；需要时附上 `汉字视频制作`。每个会话只发一个不同的字：

```text
会话 A：医        会话 B：信        会话 C：茶
```

每个会话自动形成 `W/医/`、`W/信/`、`W/茶/`；各自有独立项目状态、考据资料、脚本、音频、帧、日志与交付。无需复制/重命名 Skill，也不要为每个字改全局设置。KFW 的流式状态按会话分别保存，可切换会话查看进度。

**为什么可以并行（v1.5.0 已落地）**

- `hanzi_project.py init` 用每字独立目录和短时状态锁；不同字的 `P` 无共享写入；同字重复初始化只补齐缺失且原子写入。
- `render_html_frames.mjs`（v1.18.0）/ `cdp.mjs` 每个任务默认 **4 个独立 Node+Chrome worker 进程**，优先 NVIDIA RTX 5080、失败自动补缺失帧/降并发/换 flags/回退默认适配器（本机 Intel）；所有本脚本调用共享**跨进程全局 16 worker 上限**，超出自动排队（每任务 4 是默认，不是全局 4）。每次必须传 `--report "<汉字>/logs/render_report.json"` 并确认 `status:"ok"`；成功帧全部校验后统一提交，失败旧帧保持。自动申请空闲 CDP 端口，并在本次输出上级 `.runtime/` 用独立随机 Chrome profile，结束清理；不再共用 9390 或固定 profile。VFX 模板的 `render_vfx.mjs` 同样自动选端口和独立 profile，但不计入该 16 worker 主渲染器上限。
- KFW 的文件变更收集从进程全局列表改为 `ContextVar`：一个会话不会收到另一个会话的 diff 附件。
- KFW `visual_test` 每次生成带随机后缀的独立输出目录，并支持 `output_dir` 指向本字 `P` 内的 `logs/`；两次同秒启动不会互相覆盖。

**并行纪律（模型必须遵守）**

1. **并行单位是汉字**：不同汉字可同时；同一汉字只保留一个活跃制作会话。若同一字已在另一会话运行，不要通过 `init` 强行重开或覆盖文件；告知用户该字正在制作并等待/改为另一个字。旧会话完成或停止后，`init` 可安全续作。
2. 不把任一字输出写到 `W` 根/共享目录，不读改别的字目录；不共用可变缓存。临时目录、文件前缀、端口/profile 都必须按字隔离或使用脚本的自动唯一机制；不要手动固定 `--port 9390` 或共享 `--profile-dir`。
3. 并行运行期间**不要用 KFW 的全工作目录恢复点回退**（恢复会覆盖整个 `W` 的后续改动）。版本保护用 `P` 内另起文件名/版本；需要恢复工作目录时先等所有并行会话结束。
4. 共用 `.env`/系统环境变量只读；TTS/API 按字写明确路径。若模型服务限流，采用指数退避并保留各自日志，不改写对方结果。
5. 每个字各自跑 Gate、QA 与交付；一个字的失败/缺证不能借用另一个字的事实、模板文案或图片。并行完成情况逐个在回复中列出路径与实测状态。

**最小验收**：两个并行会话结束后，`W/医/deliverables/` 与 `W/信/deliverables/` 均有各自的成片与说明；`W` 根部没有属于这两个项目的产物；两边 `logs/qa.json` 的实测数据独立；同时渲染时没有端口占用错误，帧目录也没有另一个字的内容。
