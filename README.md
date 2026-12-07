<div align="center">

<img src="docs/assets/hero-zh.jpg" alt="武鲸 · Kung Fu Whale — DeepSeek AI 编程助手" width="100%" />

<h1>武鲸 · Kung Fu Whale</h1>

<p><b>会写代码，也会亲眼看结果。</b><br/>
本地自托管、DeepSeek 驱动的开源 AI 编程助手：写完自动截图验收，Auto 路由兼顾质量与成本。</p>

<p>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v0.4.6"><img src="https://img.shields.io/badge/Release-v0.4.6-0F766E" alt="Release v0.4.6"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12"></a>
  <a href="https://platform.deepseek.com/"><img src="https://img.shields.io/badge/DeepSeek-Flash%20%2F%20V4%20Pro-0B7A75" alt="DeepSeek"></a>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale"><img src="https://img.shields.io/badge/Gitee-kungfu--whale-C71D23?logo=gitee&logoColor=white" alt="Gitee"></a>
</p>

<p>
  <a href="#-演示">演示</a>&nbsp;·&nbsp;
  <a href="#-快速开始">快速开始</a>&nbsp;·&nbsp;
  <a href="#-核心能力">能力</a>&nbsp;·&nbsp;
  <a href="#-界面">界面</a>&nbsp;·&nbsp;
  <a href="#-模型与权限模式">模型与模式</a>&nbsp;·&nbsp;
  <a href="#-架构">架构</a>&nbsp;·&nbsp;
  <a href="CHANGELOG.md">更新日志</a>&nbsp;·&nbsp;
  <a href="README_en.md">English</a>
</p>

<sub>🆕 <b>v0.4.6</b>：回答结束后推荐追问 · 历史会话保留完整上下文 · Windows 一键安装与应用内更新 — <a href="CHANGELOG.md">更新日志</a></sub>

</div>

---

## ✨ 为什么是武鲸

> 大多数 AI 编程工具在“代码生成完”就结束了。武鲸会**启动应用、截图、自己看一遍**；发现问题就继续修，再验证一次。

- 👀 **视觉验证**：UI 任务结束前调用 `visual_test`，真实浏览器截图交给视觉模型审查，截图留在对话里。
- 🧭 **Auto 路由**：Pro 只读探索并拆分阶段，每个阶段交给 Pro 或 Flash 执行；图像与文档交给原生视觉的 Flash。
- 🎙️ **语音与媒体**：听写、转写、朗读，以及旁白 + 分镜合成 MP4，都在对话里完成。
- 🛡️ **你说了算**：文件读写限制在所选目录；Plan / Ask / Agent 三档权限，修改前自动创建检查点。
- 📊 **账目透明**：每条回答显示用时与费用，余额、速度与 Token 用量实时更新。
- 🪶 **轻到可以改**：后端只依赖标准库、`openai` 与内置 FFmpeg；前端无构建（主界面单文件 + Data Studio 静态资源）；Windows 可一键安装。

---

## 🎬 演示

<div align="center">
  <img src="docs/assets/hero-zh.gif" alt="武鲸真实录屏：一句话生成网页游戏、视觉验证并推荐追问" width="900" />
  <br/>
  <sub>真实录屏（等待部分已加速）：一句话 → Auto 规划 → 生成网页小游戏 → <code>visual_test</code> 截图自检 → 推荐追问。全程约 4 分钟，花费约 ¥0.2。</sub>
</div>

---

## 🚀 快速开始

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
4. **打开 Data Studio**：点击最左侧活动栏中的数据库图标，添加 CSV / SQLite 或连接数据库，在**数据管理**中浏览表结构、数据与跨库关系图，或使用 SQL、Pivot、Dashboard、AI 分析与自动化。

> 💡 复制 `.env.example` 为 `.env` 并填入 `DEEPSEEK_API_KEY`，启动时自动加载；端口被占用时运行 `python app.py --port 8080`。
>
> FFmpeg 由 `imageio-ffmpeg` 随依赖提供，无需单独安装；**Node.js 22.x LTS** 仅 JavaScript / TypeScript Notebook 单元需要。

---

## 🛠 核心能力

| 领域 | 能力 |
| --- | --- |
| **对话与 Agent** | 流式回答与思考链、多会话历史、编辑问题后重新生成。历史会话保存完整上下文，换目录或模式后仍能接着问；回答结束后推荐最多 4 个追问，点击即发送。 |
| **工程闭环** | 读写/编辑/删除文件、grep、glob、lint、pytest、冒烟测试、后台命令与终端；修改前自动创建检查点，一键恢复。 |
| **技能（Skills）** | 在设置中管理可复用的 `SKILL.md` 指令包：支持项目 `.kungfu/skills`、全局 `~/.kungfu/skills` 与 Claude 兼容目录；Agent 先读取紧凑目录，按需通过 `load_skill` 加载完整指令与资源，可逐个启用/禁用。详见 [技能指南](docs/skills.md)。 |
| **视觉验证** | `visual_test` 启动应用，在真实浏览器中滚动整页、点开菜单/标签页/对话框（仅打开型控件；销毁类会跳过）并执行指定交互步骤，报告加载与响应耗时、控制台与网络错误，截图交给视觉模型审查；测试窗口实时显示、结束后自动关闭，截图存入对话。 |
| **语音输入与 ASR** | 输入框麦克风录音（单次约 2 分钟），自动识别语言、纠错并整理成提示词，**不会自动发送**，可一键恢复原文；音频附件自动转写。 |
| **TTS 与媒体成片** | 回答可朗读（Stella / Tide），长文先确认费用、音频缓存不重复计费。Agent 用 `speech_to_text` 转写音视频（自动切分、最长 30 分钟、带时间戳），`text_to_speech` 生成旁白，`compose_media` 合成 MP4。 |
| **文件与上下文** | Files API 管理（上传、检索、删除、去重、过期）；拖拽附件、`#` 引用工作区文件；回答中的路径可点击，直接查看代码、Office、PDF、图片、音视频。 |
| **Notebook** | VS Code 风格 `.ipynb`：持久内核、流式输出、中断/重启、失败单元一键 AI 修复；支持 Python、HTML、Markdown、SQL、Node.js、Bash、PowerShell、TypeScript、R、Julia、C/C++、Go、Rust、Java 等。 |
| **数据与预览** | 60+ 语言高亮；CSV/TSV 表格；SVG、PDF、Excel、Word 预览；SQLite 表结构、数据与关系图；文件差异。 |
| **Data Studio** | VS Code 风格活动栏中的一体化数据工作室：数据库工具风格的**数据管理**（表浏览、按字段类型筛选并支持 AND/OR、字段与键、跨库关系图，可将筛选视图转为 SQL）、SQL 编辑器、Pivot 表、Pivot 图、可拖拽 Dashboard、AI 分章节分析报告与自动化；支持 SQLite、CSV/TSV/TXT、JSON、XLSX，以及可选 SQL Server / Oracle / Access / Trino / PostgreSQL / MySQL 连接器。内置可一键加载的保险销售月度分析演示，含 4 个相互关联的 SQLite 数据库。工作区产物保存在 `.kungfu-studio/`。详见 [Data Studio 指南](docs/data-studio.md)。 |
| **安装与更新** | Windows 安装程序 + 托盘启动器；启动时及每 6 小时检查 Gitee Releases，校验 SHA-256 与签名后一键更新并自动重连。 |
| **界面** | 中英双语（含 Data Studio）、跟随系统/浅色/深色主题、15 步新手引导（含保险演示与跨库关系图）、模型快速切换；状态栏实时显示 API 状态、余额与费用。 |

---

## 🖼 界面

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
</table>

<sub>语音输入截图为示例状态；其余截图来自真实运行或本地产物预览。</sub>

---

## 🧠 模型与权限模式

| 模型 | 适合 | 视觉 / 文档 | 上下文 |
| --- | --- | --- | --- |
| `DeepSeek Flash` | 日常编码、快速迭代、文件/搜索工具 | 原生读图与文档 | 1M |
| `DeepSeek V4 Pro` | 复杂推理、架构设计、疑难问题 | 经 OCR | 1M |
| `Auto` | 兼顾质量、成本与速度 | Pro 规划，媒体交给 Flash | 1M |

| 模式 | 行为 |
| --- | --- |
| `Plan` | 只读探索与规划，不写文件、不运行命令 |
| `Ask` | 写文件、修改、删除和执行命令前询问你（默认） |
| `Agent` | 全部自动批准；请只在你信任的目录中使用 |

默认开启**思考模式**（`low / high / max`）。ASR、TTS、Files API 与 OCR 使用 DeepSeek 工具 API，费用与模型调用分别计入预估。

---

## 🏗 架构

```mermaid
flowchart LR
  UI["浏览器 UI<br/>单页应用 · 流式对话"] -- "HTTP + SSE" --> SRV["Python 后端<br/>http.server"]
  SRV --> AG["Agent 循环<br/>规划 · 工具 · 权限"]
  AG --> DS["DeepSeek 模型<br/>Flash / V4 Pro / Auto"]
  AG --> TOOLS["本地工具<br/>文件 · 命令 · 测试 · 网页<br/>OCR · 视觉测试 · 数据库"]
  SRV --> SPEECH["语音与媒体<br/>ASR · TTS · FFmpeg"]
  SRV --> FILES["Files API<br/>上传 · 去重 · 过期"]
  SRV --> NB["Notebook 内核<br/>多语言子进程"]
  SRV --> SESS["会话 / 检查点<br/>本地持久化"]
  TOOLS --> WS[("你的工作文件夹")]
  SPEECH --> WS
  FILES --> DS
  SPEECH --> DSAPI["DeepSeek 工具 API<br/>ASR / TTS / Files / OCR"]
```

- **Agent 循环**：模型 → 工具 → 结果 → 模型；SSE 实时推送思考、工具调用、阶段进度、截图与媒体产物。
- **工具在本地执行**：文件、shell、lint、测试、SQLite、OCR、视觉测试，命令只在工作目录中运行。
- **单文件前端**：`index.html` 承载聊天、编辑器、终端、Notebook、数据库、语音与设置，无构建步骤；Data Studio 以无构建的 `studio.js` / `studio.css` 加载，并用 `studio_i18n.js` / `studio_zh.js` 提供中英双语。

<details>
<summary><b>📁 项目结构</b></summary>

```text
kungfu-whale/
├── app.py                  # 启动入口、端口管理
├── server.py               # HTTP 路由、SSE、文件/终端/Notebook/语音/媒体服务
├── agent.py                # Agent 循环、工具调度、权限、Auto 路由
├── skills.py               # 本地技能发现、目录注入、load_skill 与启用状态
├── builtin_skills.py       # 内置默认技能（skill-creator 与 Web/App 编程技能）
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
├── studio_catalog.py       # 数据管理目录、行数统计与跨库关联推断
├── studio_ai.py            # Data Studio AI 提示词、结构化输出与校验
├── studio_demo.py          # 保险演示数据库与预置工作区生成
├── studio.css / studio.js  # Data Studio 无构建前端
├── studio_charts.js        # Data Studio SVG 图表引擎（20 种图表、缩放、导出）
├── studio_i18n.js / studio_zh.js  # Data Studio 中文本地化运行时与词典
├── index.html              # 单页前端
├── tools/                  # 文件、shell、db、lint、测试、网页、OCR、视觉、ASR、TTS、媒体工具
├── installer/              # Windows 安装程序与托盘启动器（C#）
├── tests/                  # 测试套件（无需联网）
└── docs/                   # README 素材、Data Studio / 技能指南与版本说明
```

</details>

---

## 🧪 测试与开发

```bash
python -m pip install pytest
python -m pytest            # 369 项测试，无需 API Key 或网络
```

测试覆盖 Agent 安全边界、Auto 路由、连接检测、会话上下文、Notebook、本地技能、TTS、ASR、Files API、媒体合成、视觉测试、Data Studio 数据引擎与数据目录、更新逻辑。项目保持“零框架”：后端标准库 + `openai` + 内置 FFmpeg，前端无构建步骤。

**Data Studio 可选连接器**（SQL Server / Oracle / Access / Trino / PostgreSQL / MySQL / Parquet）默认不安装，按需运行 `pip install -r requirements-data.txt`；应用会检测缺失驱动并显示安装指引。

---

## 🔐 隐私与安全

- **API Key**：应用内填写的密钥只保存在内存中；也可放在本机 `.env`（已被 `.gitignore` 忽略）。
- **工作目录边界**：文件工具只接受工作目录内的路径；`Plan` 模式完全只读，`Ask` 模式在重要操作前确认。
- **检查点**：修改前自动快照，可在左下角恢复；使用 `Agent` 模式前请备份重要文件。
- **发送到 DeepSeek 的内容**：提示词与附件、录音和 TTS 文本、视觉测试截图、通过 Files API 上传的文件；临时音频在请求完成后删除。

无遥测、无分析。完整说明见 [PRIVACY.md](PRIVACY.md)。

---

## 🧯 常见问题

| 问题 | 解决 |
| --- | --- |
| Python 版本不对 | `py -3.12 -m venv .venv`（Windows）或 `python3.12 -m venv .venv`，激活后再安装依赖。 |
| 安装包被 Windows 拦截 | 未签名构建会被智能应用控制拦截，请从源码运行，详见 [installer/README.md](installer/README.md#troubleshooting)。 |
| 端口冲突 | `python app.py --port 8080`，或在 `.env` 中设置 `LLM_CHAT_PORT`。 |
| 麦克风无法录音 | 允许浏览器访问麦克风，并通过 `http://127.0.0.1` 或 HTTPS 打开应用。 |
| 视觉测试失败 | 确认已安装 Chrome 或 Edge。 |
| 媒体合成失败 | 重新执行 `pip install -r requirements.txt`（`imageio-ffmpeg` 提供 FFmpeg）。 |
| JS / TS Notebook 单元不可用 | 安装 **Node.js 22.x LTS**，确认 `node --version` 可执行。 |

---

## 🤝 参与贡献

1. Fork 仓库并创建分支：`Feat_xxx` / `Fix_xxx` / `Docs_xxx`。
2. 确认没有密钥、个人信息或真实账号数据进入版本控制。
3. 运行 `python -m pytest`，保持现有代码风格。
4. 提交 Pull Request，说明改动内容、动机与验证方式。

**代码签名**：Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org)。角色、构建来源与发布审批见 [CODE_SIGNING.md](CODE_SIGNING.md)。

## 📄 许可证

[Apache License 2.0](LICENSE)。版权归 **Zhiheng Deng（邓之恒）** 所有，详见 [NOTICE](NOTICE)。

> ⚠️ **免责声明**：本应用需要你自行提供 DeepSeek API Key，所有 API 调用都会产生费用。请妥善保管密钥，切勿提交到公开仓库；使用 Agent 全自动模式前，请确认工作目录内容安全并备份重要文件。
