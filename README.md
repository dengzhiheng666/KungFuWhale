<div align="center">

<img src="docs/assets/hero-zh.jpg" alt="武鲸 · Kung Fu Whale — DeepSeek 驱动的 AI 编程、数据与视频工作台" width="100%" />

<h1>武鲸 · Kung Fu Whale</h1>

<p><b>会写代码，会亲眼看结果，更会分析数据。</b><br/>
本地自托管、DeepSeek 驱动的开源 AI 工作台：编程助手写完自动截图验收；内置 Data Studio 完成 SQL 查询、数据透视、仪表板与 AI 分析报告；Video Studio 把剧本、配音、字幕、时间线与 8 平台成片交付连成一条工作流；Auto 路由兼顾质量与成本。</p>

<p>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v0.8.0"><img src="https://img.shields.io/badge/Release-v0.8.0-0F766E" alt="Release v0.8.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12"></a>
  <a href="https://platform.deepseek.com/"><img src="https://img.shields.io/badge/DeepSeek-Flash%20%2F%20V4%20Pro-0B7A75" alt="DeepSeek"></a>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale"><img src="https://img.shields.io/badge/Gitee-kungfu--whale-C71D23?logo=gitee&logoColor=white" alt="Gitee"></a>
</p>

<p>
  <a href="#-概览">概览</a>&nbsp;·&nbsp;
  <a href="#-演示">演示</a>&nbsp;·&nbsp;
  <a href="#-快速开始">快速开始</a>&nbsp;·&nbsp;
  <a href="#-核心能力">能力</a>&nbsp;·&nbsp;
  <a href="#-data-studio">Data Studio</a>&nbsp;·&nbsp;
  <a href="#-模型与权限模式">模型与模式</a>&nbsp;·&nbsp;
  <a href="#-架构">架构</a>&nbsp;·&nbsp;
  <a href="CHANGELOG.md">更新日志</a>&nbsp;·&nbsp;
  <a href="README_en.md">English</a>
</p>

<sub><b>v0.8.0 新增</b>：Video Studio 视频工作区（Manim / HTML 渲染、时间线、字幕与 8 平台成片交付） · DeepSeek 一致上下文计量与多会话并发 · 命令运行窗口、文件右键管理与检查点自动保存 — <a href="CHANGELOG.md">更新日志</a></sub>

</div>

---

## <img src="docs/assets/icons/compass.svg" width="24" height="24" alt=""> 概览

武鲸是一个本地自托管的工作台，由两部分组成，共用同一个窗口、同一个 DeepSeek API Key 和同一个工作文件夹。

| | AI 编程助手 | Data Studio |
| --- | --- | --- |
| **适用场景** | 开发、修复并验证软件 | 探索、可视化并汇报数据 |
| **能做什么** | Agent 在你的文件夹内读写、测试并运行代码，在真实浏览器中启动成果并自己审查截图；Pro 规划、Flash 执行。 | 在 SQLite、CSV / JSON / XLSX 文件与可选数据仓库上查询、透视、制图、搭建仪表板、起草报告并设置自动化，配有 AI 副驾。 |
| **从哪里开始** | 选择文件夹并描述任务 | 点击数据库图标，再点**演示** |

亮点：

- <img src="docs/assets/icons/eye.svg" width="18" height="18" alt=""> **视觉验证**：UI 任务结束前调用 `visual_test`，真实浏览器截图交给视觉模型审查，截图留在对话里。
- <img src="docs/assets/icons/eye.svg" width="18" height="18" alt=""> **电脑操作（CUA）**：在 DeepSeek Flash 上原生操作真实桌面应用，每个应用按任务单独授权，操作与截图留在对话里（[指南](docs/computer-use.md)）。
- <img src="docs/assets/icons/route.svg" width="18" height="18" alt=""> **Auto 路由**：Pro 只读探索并拆分阶段，每个阶段交给 Pro 或 Flash 执行；图像与文档交给原生视觉的 Flash。
- <img src="docs/assets/icons/chart.svg" width="18" height="18" alt=""> **内置 Data Studio**：SQL 编辑器、数据管理、透视表、20 种图表、仪表板、AI 分析报告与自动化，附一键加载的保险销售演示（[查看导览](#-data-studio)）。
- <img src="docs/assets/icons/mic.svg" width="18" height="18" alt=""> **语音与媒体**：听写、转写、朗读，以及旁白 + 分镜合成 MP4，都在对话里完成。
- <img src="docs/assets/icons/shield.svg" width="18" height="18" alt=""> **你说了算**：文件读写限制在所选目录；Plan / Ask / Agent 三档权限，修改前自动创建检查点。
- <img src="docs/assets/icons/receipt.svg" width="18" height="18" alt=""> **账目透明**：每条回答显示用时与费用，余额、速度与 Token 用量实时更新。
- <img src="docs/assets/icons/code.svg" width="18" height="18" alt=""> **轻到可以改**：后端以标准库为主，仅依赖 `requirements.txt` 中的少量包（`openai`、`requests`、`Pillow` 等）与内置 FFmpeg；前端无构建；Windows 可一键安装。

---

## <img src="docs/assets/icons/play.svg" width="24" height="24" alt=""> 演示

<div align="center">
  <img src="docs/assets/hero-zh.gif" alt="武鲸真实录屏：一句话生成网页游戏、视觉验证并推荐追问" width="900" />
  <br/>
  <sub>真实录屏（等待部分已加速）：一句话 → Auto 规划 → 生成网页小游戏 → <code>visual_test</code> 截图自检 → 推荐追问。全程约 4 分钟，花费约 ¥0.2。<a href="#-data-studio">Data Studio 导览</a>见下文。</sub>
</div>

---

## <img src="docs/assets/icons/bolt.svg" width="24" height="24" alt=""> 快速开始

先在 <https://platform.deepseek.com/api_keys> 创建一个 DeepSeek API Key。

### 方式一：Windows 安装程序（推荐）

从 [Releases](https://gitee.com/zhihengdeng/kungfu-whale/releases) 下载 `KungFuWhale-Setup-x.y.z.exe` 并运行（需要 UAC 管理员确认）：

- 自动检测 **Python 3.12+**，在安装目录创建独立虚拟环境，不改动系统 Python；
- 默认安装到 `C:\Program Files\KungFuWhale`，也可选择任意磁盘（如 `D:\` → `D:\KungFuWhale`）；
- 创建桌面/开始菜单快捷方式与托盘启动器，注册到“应用和功能”；
- 可在向导中填写 API Key（保存到本机 `.env`），也可稍后在应用内填写；
- 再次运行同一安装包可选择 **升级 / 修复** 或 **卸载**（默认保留 API Key 与会话）。

安装后应用在托盘运行，右键鲸鱼图标可打开、重启或退出。新版本发布后，状态栏出现更新徽标，一键下载、校验并安装：

<p align="center"><img src="docs/assets/update-dialog-zh.png" width="480" alt="应用内更新对话框示例"><br/><sub>更新状态示例（v0.4.5 → v0.4.6）；截图过程未执行安装。</sub></p>

> 当前发布的安装包**未签名**，开启 Windows 11 **智能应用控制（Smart App Control）** 的设备会拦截，请改用方式二。构建、签名与静默部署见 [installer/README.md](installer/README.md)。

### 方式二：从源码运行（Windows / macOS / Linux）

需要 **Python 3.12** 和最新版 **Chrome / Edge**。

**Windows（PowerShell）**

```powershell
git clone https://gitee.com/zhihengdeng/kungfu-whale.git
cd kungfu-whale
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

**macOS / Linux**

```bash
git clone https://gitee.com/zhihengdeng/kungfu-whale.git
cd kungfu-whale
python3.12 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python app.py
```

浏览器会自动打开 **http://127.0.0.1:8888**：

1. **连接 DeepSeek**：粘贴 API Key 并测试连接（应用内填写的密钥只保存在内存中）。
2. **选择工作文件夹**：Agent 只在该目录内读写文件。
3. **开始对话**：选择模型与权限模式，输入或用麦克风说出需求；首次使用会有简短引导与分步导览。
4. **打开 Data Studio**：点击最左侧活动栏中的数据库图标，点**演示**即可体验内置的四库保险销售工作区（无需 API Key），也可添加自己的 CSV / SQLite 或连接数据库。详见[下方导览](#-data-studio)。

> **提示：** 复制 `.env.example` 为 `.env` 并填入 `DEEPSEEK_API_KEY`，启动时自动加载；端口被占用时运行 `python app.py --port 8080`。
>
> FFmpeg 由 `imageio-ffmpeg` 随依赖提供，无需单独安装；**Node.js 22.x LTS** 用于 JavaScript / TypeScript Notebook 与 Video Studio 的 HTML/CSS/GSAP 分镜。源码运行 HTML 分镜前执行 `npm ci`，并使用本机 Chrome / Edge 或 `npx playwright install chromium`；Manim 分镜为可选依赖，安装方法见 [Video Studio 指南](docs/video-studio.md)。

---

## <img src="docs/assets/icons/grid.svg" width="24" height="24" alt=""> 核心能力

| 领域 | 能力 |
| --- | --- |
| **对话与 Agent** | 流式回答与思考链、多会话历史、编辑问题后重新生成。历史会话保存完整上下文，换目录或模式后仍能接着问；回答结束后由 DeepSeek Flash 根据最新一轮的对话、产物与工具活动精选最多 3 个追问，点击单个即可发送，也可「全都问」一次发出全部问题。 |
| **工程闭环** | 读写/编辑/删除文件、grep、glob、lint、pytest、冒烟测试、后台命令与终端；修改前可自动创建检查点（可在检查点面板关闭自动保存），一键恢复，支持多选批量删除。 |
| **技能（Skills）** | 在设置中管理可复用的 `SKILL.md` 指令包：支持项目 `.kungfu/skills`、全局 `~/.kungfu/skills` 与 Claude 兼容目录；Agent 先读取紧凑目录，按需通过 `load_skill` 加载完整指令与资源，可逐个启用/禁用。内置 20 个通用技能，覆盖代码评审、发布准备、文档润色、演示录制、封面制作、提问澄清、CUA 实机验收、考据型资料页制作与 Windows PowerShell 避坑等；其中 `csdn-release-article` 可撰写中文 CSDN 发布稿，`cua-live-verification` 指导智能体用真实窗口做端到端验收并清理测试痕迹，`考据型资料页制作` 指导证据分级、可核验引用和离线单文件 HTML 资料页交付。`汉字视频制作` 不再作为内置技能，而是作为本地技能由安装器首装部署到 `%USERPROFILE%\.kungfu\skills\汉字视频制作`（已有副本不覆盖，可在设置中编辑；项目 `.kungfu/skills/汉字视频制作` 仍优先）。详见 [技能指南](docs/skills.md)。 |
| **系统提示词** | 在**设置 → 系统提示词**中调整每种 AI 模式背后的指令：聊天、Agent、两种计划模式、历史对话压缩、语音转写润色与技能起草，每种均支持英文和中文独立编辑。可将草稿与内置原始版本对比、暂停自定义版本而不删除、随时恢复原始、从历史版本找回旧稿、保存命名配置方案，并通过 JSON 导入/导出备份或分享。自定义内容保存在 `.system-prompts.json`，从下一次模型请求起生效。 |
| **视觉验证** | `visual_test` 启动应用，在真实浏览器中滚动整页、点开菜单/标签页/对话框（仅打开型控件；销毁类会跳过）并执行指定交互步骤，报告加载与响应耗时、控制台与网络错误，截图交给视觉模型审查；测试窗口实时显示、结束后自动关闭，截图存入对话。 |
| **电脑操作（CUA）** | 原生 `computer_use` 让 DeepSeek Flash 自主操作真实桌面应用：列出窗口、截图、聚焦、点击、拖拽、滚动、输入与按键，每次操作后返回最新截图。每个应用按任务单独授权，Plan 模式不可用；可在对话中查看操作截图。详见 [CUA 指南](docs/computer-use.md)。 |
| **语音输入与 ASR** | 输入框麦克风录音（单次约 2 分钟），自动识别语言、纠错并整理成提示词，**不会自动发送**，可一键恢复原文；音频附件自动转写。 |
| **TTS 与媒体成片** | 回答可朗读（Stella / Tide），长文先确认费用、音频缓存不重复计费。Agent 用 `speech_to_text` 转写音视频（自动切分、最长 30 分钟、带时间戳），`text_to_speech` 生成旁白，`compose_media` 合成 MP4。 |
| **文件与上下文** | Files API 管理（上传、检索、删除、去重、过期）；Coding Studio 文件树右键可展开/打开、在资源管理器中显示、复制路径、重命名、新建文件/文件夹、移到回收站、刷新；文件树自动跟随工作目录的真实变化刷新，并按当前对话用「新增 / 已修改 / 已重命名」徽标标出改动（父文件夹显示变更数，切换对话各自独立）；拖拽附件、`#` 引用工作区文件；回答中的路径可点击，直接查看代码、Office、PDF、图片、音视频。 |
| **Notebook** | VS Code 风格 `.ipynb`：持久内核、流式输出、中断/重启、失败单元一键 AI 修复；支持 Python、HTML、Markdown、SQL、Node.js、Bash、PowerShell、TypeScript、R、Julia、C/C++、Go、Rust、Java 等。 |
| **数据与预览** | 60+ 语言高亮；CSV/TSV 表格；SVG、PDF、Excel、Word 预览；SQLite 表结构、数据与关系图；文件差异。 |
| **Data Studio** | 活动栏中的本地数据工作室：SQL 编辑器、数据管理、透视表、透视图、仪表板、分析与自动化，内置一键加载的保险销售演示。详见 [Data Studio](#-data-studio)。 |
| **Video Studio** | 活动栏中的第三个工作区，由 **Video Agent（视频智能体）** 主导：项目内多对话、历史/恢复点、可回退重跑的历史提示词与工具步骤、Token、成片就绪度监控；项目库支持 **右键管理**（打开、新对话、重命名、移入回收站），带可恢复的本地 **Trash 回收站**。界面为 **Produce / Timeline / Cast & Audio / History** 四标签；时间线支持同步试听旁白/音乐/音效、**一键生成中/英/双语字幕**与完整样式/文案/时间编辑，并可一键输出 **Bilibili、YouTube、TikTok、YouTube Shorts、Instagram Reels、抖音、小红书、视频号** 成片包（横屏 1920×1080；原生竖屏 Manim 1080×1920 + H3 虚化适框，H.264/AAC、≈-14 LUFS、封面、元数据、SRT/VTT、验证报告）。DeepSeek 会用 12 种安全声明的 **Manim 分镜**（含真实古文字形 `glyph_evolution`）本地免费渲染并计入节省。120 秒《医》演示已完成旁白、H3 开场、双语字幕、新成片与 8 个平台交付包。详见 [Video Studio](docs/video-studio.md)。 |
| **安装与更新** | Windows 安装程序 + 托盘启动器；启动时及每 6 小时检查 Gitee Releases，校验 SHA-256 后一键更新并自动重连；清单提供签名者指纹时还会校验 Authenticode 签名。 |
| **界面** | 中英双语（含 Data Studio）、跟随系统/浅色/深色主题、15 步新手引导（含保险演示与跨库关系图）、模型快速切换；状态栏实时显示 API 状态、余额与费用。 |

### 界面

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/assets/feature-auto.jpg" alt="Auto 规划与阶段执行"><br/><sub><b>Auto 规划</b> — Pro 拆解阶段，Flash / Pro 按阶段执行</sub></td>
    <td width="50%" align="center"><img src="docs/assets/feature-followup.jpg" alt="回答结束后的推荐追问"><br/><sub><b>推荐追问</b> — 根据最新结果给出追问，点击即发送</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-voice.jpg" alt="语音输入与提示词润色"><br/><sub><b>语音输入</b> — 录音、转写、润色为提示词，确认后再发送</sub></td>
    <td align="center"><img src="docs/assets/feature-media.jpg" alt="TTS 旁白与音频预览"><br/><sub><b>语音与媒体</b> — 旁白、背景音乐与 MP4 成片在对话中预览</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-notebook.jpg" alt="Notebook 运行 HTML 游戏"><br/><sub><b>Notebook</b> — 持久内核、实时输出、HTML/Markdown 渲染</sub></td>
    <td align="center"><img src="docs/assets/feature-asr.jpg" alt="Agent 转写音频文件"><br/><sub><b>Agent 转写</b> — <code>speech_to_text</code> 提取音频内容并保留时间戳</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-pdf.jpg" alt="PDF 与 Office 文件预览"><br/><sub><b>交付物预览</b> — PDF、Office、图片与音视频在编辑器内查看</sub></td>
    <td align="center"><img src="docs/assets/tour-zh.png" alt="新手引导：聚光灯与进度"><br/><sub><b>新手引导</b> — 聚光灯分步导览（含演示关系图），可关闭或从帮助中重播</sub></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><img src="docs/assets/system-prompts-zh.png" alt="设置中的系统提示词管理"><br/><sub><b>系统提示词</b> — 分别编辑中英文提示词，支持对比、暂停、恢复原始、配置方案与历史版本</sub></td>
  </tr>
</table>

<sub>语音输入截图为示例状态；其余截图来自真实运行或本地产物预览。</sub>

---

## <img src="docs/assets/icons/chart.svg" width="24" height="24" alt=""> Data Studio

> 点击活动栏中的数据库图标，即可进入**本地数据工作室**：在 SQLite、CSV / JSON / XLSX 文件或可选的数据库连接器上查询、透视、制图、搭建仪表板、撰写报告并设置自动化。数据始终留在本机——AI 副驾只会看到表结构、少量样本行与聚合结果。

<div align="center">
  <img src="docs/assets/studio-tour-zh.gif" alt="Data Studio 真实录屏：基于保险演示依次浏览 SQL 编辑器、数据管理、透视表、透视图、仪表板、分析与自动化" width="900" />
  <br/>
  <sub>基于内置保险演示的真实录屏——约 90 秒走完全部七个标签页。<a href="docs/assets/studio-tour-zh.mp4">下载 MP4（4 MB）</a>。</sub>
</div>

### 七个标签页，一个工作区

| 标签页 | 做什么 | 亮点 |
| --- | --- | --- |
| **SQL 编辑器** | 编写并运行只读查询 | 感知表结构的补全、运行语句或选区、历史记录、CSV 导出、自动图表、AI 生成 / 修复 / 解释 |
| **数据管理** | 像数据库工具一样浏览所有数据源 | 表树、按字段类型筛选（AND / OR）、字段与键、鸦爪基数标注的跨库关系图（1:1、1:N、N:1、N:M）、筛选视图转 SQL |
| **透视表** | Excel 式的数据切片 | 行、列、度量与筛选；求和 / 平均 / 计数 / 去重 / 最小 / 最大；热力图、合计、AI 构建 |
| **透视图** | 把透视结果变成图 | 20 种图表，可关联透视表或由独立查询驱动；十字准线提示、拖拽缩放、PNG / SVG 导出 |
| **仪表板** | 组合 KPI、图表、透视表与备注 | 12 / 16 / 24 列或自由画布、拖拽缩放、撤销 / 重做、演示模式、HTML / PDF 导出 |
| **分析** | 撰写分析报告 | 目标 → 章节规划 → AI 起草、Markdown 编辑、可复用模板、附带图表、导出 |
| **自动化** | 定时处理重复工作 | 自然语言运行手册：刷新、创建资产、导出与通知，保留运行记录 |

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/assets/studio-sql-zh.jpg" alt="SQL 编辑器与查询结果"><br/><sub><b>SQL 编辑器</b> — 感知表结构的只读查询，含结果、图表与 AI 辅助</sub></td>
    <td width="50%" align="center"><img src="docs/assets/studio-data-zh.jpg" alt="数据管理表浏览器"><br/><sub><b>数据管理</b> — 浏览任意表、按列筛选、查看字段与键</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/studio-relations-zh.jpg" alt="带基数标注的跨库关系图"><br/><sub><b>关系图</b> — 四个数据库之间的声明关联、推断关联与鸦爪基数</sub></td>
    <td align="center"><img src="docs/assets/studio-pivot-zh.jpg" alt="带热力图的透视表"><br/><sub><b>透视表</b> — 拖拽字段到行、列与度量，支持热力图与合计</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/studio-chart-zh.jpg" alt="矩形树图形式的透视图"><br/><sub><b>透视图</b> — 20 种图表，此处为各产品保费的矩形树图</sub></td>
    <td align="center"><img src="docs/assets/studio-dashboard-zh.jpg" alt="含 KPI 与图表的经营仪表板"><br/><sub><b>仪表板</b> — KPI 卡片、图表与透视表，画布可自由缩放</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/studio-analysis-zh.jpg" alt="AI 辅助分析报告"><br/><sub><b>分析</b> — 分章节报告，大纲可编辑、可导出</sub></td>
    <td align="center"><img src="docs/assets/studio-automation-zh.jpg" alt="自动化运行手册"><br/><sub><b>自动化</b> — 每月自动刷新、导出并通知的运行手册</sub></td>
  </tr>
</table>

### 30 秒上手

1. 打开 Data Studio 并点击**演示**——一次载入 4 个相互关联的 SQLite 数据库（12 张表、18 条键关联，外加一张产品 × 渠道多对多桥接表）、7 条查询、3 个透视表、5 张图表、1 个经营仪表板、6 章分析报告与 1 个月度自动化。浏览演示无需 API Key，仅 AI 功能会使用你的 DeepSeek Key。
2. 从左到右逐个浏览标签页，或打开**数据管理 → 关系**，用顶部基数栏按一对一、一对多、多对一、多对多阅读关联；交换方向按钮可切换阅读方向，点选 `N:M` 标签可查看联结表详情。
3. 点击**退出演示**回到真实工作区——演示工作区只保存在内存中，不会被保存。

要使用自己的数据，点击**添加数据源**并选择文件或连接器。可选连接器（SQL Server、Oracle、Access、Trino、PostgreSQL、MySQL、Parquet）通过 `pip install -r requirements-data.txt` 安装。连接器、筛选、仪表板画布、图表类型、隐私与快捷键等详情见 [Data Studio 指南](docs/data-studio.md)。

---

## <img src="docs/assets/icons/cpu.svg" width="24" height="24" alt=""> 模型与权限模式

| 模型 | 适合 | 视觉 / 文档 | 上下文 |
| --- | --- | --- | --- |
| `DeepSeek Flash` | 日常编码、快速迭代、文件/搜索工具、电脑操作（CUA） | 原生读图、文档与 CUA | 1M |
| `DeepSeek V4 Pro` | 复杂推理、架构设计、疑难问题 | 经 OCR | 1M |
| `Auto` | 兼顾质量、成本与速度 | Pro 规划，媒体与 CUA 交给 Flash | 1M |

| 模式 | 行为 |
| --- | --- |
| `Plan` | 只读探索与规划，不写文件、不运行命令 |
| `Ask` | 写文件、修改、删除和执行命令前询问你（默认） |
| `Agent` | 文件与命令自动批准；桌面应用访问仍会逐任务询问。请只在你信任的目录中使用 |

默认模型为 **DeepSeek Flash**，默认开启**思考模式**且思考强度为最高（`max`；可在设置中选择 `low / high / max`）。Token 用量按服务端实际返回的各次模型调用输入（未缓存 + 缓存命中）+ 输出累计；费用估算分别按缓存命中输入、缓存未命中输入与输出计价，并按每次调用完成时的北京时间档位取价；会话估算也计入 TTS、ASR、OCR、网页搜索/抓取等工具用量，将鼠标悬停在费用上即可查看逐项明细；输出速度按 **输出 tokens ÷ 解码用时（首 token → 该次调用结束）** 累计，不含工具执行与等待（与 DSH 口径一致）。ASR、TTS、Files API 与 OCR 使用 DeepSeek 工具 API，费用与模型调用分别计入预估。Data Studio 的 AI 副驾使用同一个 Key 与模型设置。

**电脑操作（CUA）** 使用 DeepSeek V4.1-Flash-1214 及更新版本的 `deepseek-flash` 模型（API 模型 ID 不变）。桌面/CUA 阶段只会交给具备原生视觉的 Flash；Pro 没有原生视觉，Auto 不会把 CUA 步骤升级到 Pro。Windows 11 x64 原生支持；macOS 14+ 需要 `pyautogui` 与辅助功能/屏幕录制权限；Linux 需要 X11 的 `wmctrl` / `xdotool`。操作前请在对话框中核对该应用并点击允许，详见 [CUA 指南](docs/computer-use.md)。

---

## <img src="docs/assets/icons/blocks.svg" width="24" height="24" alt=""> 架构

<p align="center">
  <img src="docs/assets/architecture-zh.svg" width="100%" alt="武鲸架构：浏览器 UI、本机 Python 后端、本地数据与 DeepSeek 云端" />
  <br/>
  <sub>浏览器通过 HTTP + SSE 连接本机后端；模型与工具 API 按需经 HTTPS 调用。</sub>
</p>

- **Agent 循环**：模型 → 工具 → 结果 → 模型；SSE 实时推送思考、工具调用、阶段进度、截图与媒体产物。
- **工具在本地执行**：文件、shell、lint、测试、SQLite、OCR、视觉测试与电脑操作（CUA），命令只在工作目录中运行；CUA 仅操作已获用户授权的桌面应用。
- **Data Studio 引擎**：数据源、只读 SQL（由服务端强制）、跨库数据目录与结构化 AI 输出位于 `studio_*.py`；AI 只会收到表结构、少量样本与聚合结果。
- **无构建前端**：`index.html` 承载聊天、编辑器、终端、Notebook、数据库、语音与设置；Data Studio 以 `studio.js` / `studio.css` 加载，并用 `studio_i18n.js` / `studio_zh.js` 提供中英双语。

<details>
<summary><b>项目结构</b></summary>

```text
kungfu-whale/
├── app.py                  # 启动入口、端口管理
├── server.py               # HTTP 路由、SSE、文件/终端/Notebook/语音/媒体服务
├── agent.py                # Agent 循环、工具调度、权限、Auto 路由
├── skills.py               # 本地技能发现、目录注入、load_skill 与启用状态
├── builtin_skills.py       # 内置默认技能（skill-creator 与 Web/App 编程技能）
├── local_skills/           # 随安装器部署的本地技能源（汉字视频制作 → ~/.kungfu/skills）
├── system_prompts.py       # 可编辑系统提示词的覆盖、修订快照与命名方案
├── common.py               # 共享状态、Token 估算、上下文压缩
├── config.py               # 模型、定价、提示词、权限与工具配置
├── files_api.py            # DeepSeek Files API 客户端与去重缓存
├── tts_api.py / asr_api.py # DeepSeek TTS / ASR 客户端
├── updates.py              # Gitee Releases 检查与应用内更新
├── checkpoints.py          # 工作目录快照 / 恢复
├── session.py              # Agent 会话持久化
├── notebook*.py            # Notebook 内核、驱动、魔法命令与语言注册
├── python_env.py           # Python 环境探测
├── studio_data.py          # Data Studio 数据源、文件导入、只读 SQL、工作区持久化
├── studio_catalog.py       # 数据管理目录、行数统计、基数与跨库关联推断
├── studio_ai.py            # Data Studio AI 提示词、结构化输出与校验
├── studio_demo.py          # 保险演示数据库与预置工作区生成
├── studio.css / studio.js  # Data Studio 无构建前端
├── studio_charts.js        # Data Studio SVG 图表引擎（20 种图表、缩放、导出）
├── studio_i18n.js / studio_zh.js  # Data Studio 中文本地化运行时与词典
├── index.html              # 单页前端
├── tools/                  # 文件、shell、db、lint、测试、网页、OCR、视觉、CUA、ASR、TTS、媒体工具
├── installer/              # Windows 安装程序与托盘启动器（C#）
├── tests/                  # 测试套件（无需联网）
└── docs/                   # README 素材、Data Studio / 技能指南与版本说明
```

</details>

---

## <img src="docs/assets/icons/check.svg" width="24" height="24" alt=""> 测试与开发

```bash
python -m pip install pytest
python -m pytest            # 413 项测试，无需 API Key 或网络
```

测试覆盖 Agent 安全边界、Auto 路由、电脑操作（CUA）与按应用授权、连接检测、会话上下文、Notebook、本地技能、系统提示词管理、TTS、ASR、Files API、媒体合成、视觉测试、Data Studio 数据引擎与数据目录、更新逻辑。项目保持“零框架”：后端以标准库为主 + `requirements.txt` 中的少量 Python 包 + 内置 FFmpeg，前端无构建步骤。

**Data Studio 可选连接器**（SQL Server / Oracle / Access / Trino / PostgreSQL / MySQL / Parquet）默认不安装，按需运行 `pip install -r requirements-data.txt`；应用会检测缺失驱动并显示安装指引。

---

## <img src="docs/assets/icons/lock.svg" width="24" height="24" alt=""> 隐私与安全

- **API Key**：应用内填写的密钥只保存在内存中；也可放在本机 `.env`（已被 `.gitignore` 忽略）。
- **工作目录边界**：文件工具只接受工作目录内的路径；`Plan` 模式完全只读，`Ask` 模式在重要操作前确认。
- **检查点**：默认在修改前自动快照，保存在当前工作文件夹自己的 `.checkpoints/` 目录中；可在左下角检查点面板用「自动保存」开关关闭自动快照（偏好持久保存到 `.memory.json`），需要时仍可点击「+」手动快照并一键恢复。使用 `Agent` 模式前请备份重要文件。
- **系统提示词**：自定义内容、历史版本与配置方案仅保存在本机 `.system-prompts.json`，只有你主动导出的 JSON 文件才会带出这些内容。
- **Data Studio**：源数据保留在本机；SQL 只读且由服务端再次校验；数据库密码仅在浏览器会话内存中；AI 只会看到表结构、少量样本行与聚合结果。
- **发送到 DeepSeek 的内容**：提示词与附件、录音和 TTS 文本、视觉测试与电脑操作截图、通过 Files API 上传的文件；临时音频在请求完成后删除。
- **电脑操作（CUA）**：默认要求逐任务授权每个桌面应用；拒绝会被记住。CUA 截图随工具结果发送给模型，并保存在本地 `.kungfu/cua/`。请在授权前核对应用名称与窗口，并遵循 [CUA 指南](docs/computer-use.md) 中的确认与敏感信息规则。

无遥测、无分析。完整说明见 [PRIVACY.md](PRIVACY.md)。

---

## <img src="docs/assets/icons/help.svg" width="24" height="24" alt=""> 常见问题

| 问题 | 解决 |
| --- | --- |
| Python 版本不对 | `py -3.12 -m venv .venv`（Windows）或 `python3.12 -m venv .venv`，激活后再安装依赖。 |
| 启动或运行时依赖报错（如 `ModuleNotFoundError: requests`、`'tokenizers.Tokenizer' object has no attribute 'encode'`） | 依赖未装全、版本不兼容或使用了旧安装包。重新运行新版安装器选择“升级 / 修复”，或执行 `pip install -r requirements.txt`（已锁定 `tokenizers<1.0`）。 |
| 安装包被 Windows 拦截 | 未签名构建会被智能应用控制拦截，请从源码运行，详见 [installer/README.md](installer/README.md#troubleshooting)。 |
| 端口冲突 | `python app.py --port 8080`，或在 `.env` 中设置 `LLM_CHAT_PORT`。 |
| 麦克风无法录音 | 允许浏览器访问麦克风，并通过 `http://127.0.0.1` 或 HTTPS 打开应用。 |
| 视觉测试失败 | 确认已安装 Chrome 或 Edge。 |
| 媒体合成失败 | 重新执行 `pip install -r requirements.txt`（`imageio-ffmpeg` 提供 FFmpeg）。 |
| JS / TS Notebook 单元不可用 | 安装 **Node.js 22.x LTS**，确认 `node --version` 可执行。 |
| HTML/CSS/GSAP 分镜不可用 | 安装 Node.js 22.x LTS；源码目录执行 `npm ci`；安装 Chrome / Edge 或运行 `npx playwright install chromium`。安装版已内置 GSAP 与 playwright-core。 |
| Manim 分镜不可用 | 在运行 KFW 的 Python 环境执行 `pip install -r requirements-manim.txt`；公式排版还需 LaTeX 与 dvisvgm，详见 [Video Studio 指南](docs/video-studio.md)。 |
| Data Studio 连接器提示缺少驱动 | 运行 `pip install -r requirements-data.txt`；SQL Server 与 Access 还需匹配的 64 位 ODBC 驱动。 |

---

## <img src="docs/assets/icons/branch.svg" width="24" height="24" alt=""> 参与贡献

1. Fork 仓库并创建分支：`Feat_xxx` / `Fix_xxx` / `Docs_xxx`。
2. 确认没有密钥、个人信息或真实账号数据进入版本控制。
3. 运行 `python -m pytest`，保持现有代码风格。
4. 提交 Pull Request，说明改动内容、动机与验证方式。

**代码签名**：当前发布未使用代码签名，安装包与托盘启动器均为**未签名**构建。当前状态、构建来源与发布流程见 [CODE_SIGNING.md](CODE_SIGNING.md)。

## <img src="docs/assets/icons/file.svg" width="24" height="24" alt=""> 许可证

[Apache License 2.0](LICENSE)。版权归 **Zhiheng Deng（邓之恒）** 所有，详见 [NOTICE](NOTICE)。

> **免责声明：** 本应用需要你自行提供 DeepSeek API Key，所有 API 调用都会产生费用。请妥善保管密钥，切勿提交到公开仓库；使用 Agent 全自动模式前，请确认工作目录内容安全并备份重要文件。
