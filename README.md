<div align="center">

<img src="docs/assets/hero-zh.jpg" alt="武鲸 · Kung Fu Whale — DeepSeek AI 编程助手" width="100%" />

<h1>武鲸 · Kung Fu Whale</h1>

<p><b>会写代码，也会亲眼看结果。</b><br/>
本地自托管、DeepSeek 驱动的 AI 编程助手：Auto 路由、真实视觉验证、语音与媒体、实时成本。</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.12.x-3776AB?logo=python&logoColor=white" alt="Python 3.12.x"></a>
  <a href="https://nodejs.org/"><img src="https://img.shields.io/badge/Node.js-22.x_LTS-339933?logo=node.js&logoColor=white" alt="Node.js 22.x LTS"></a>
  <a href="https://platform.deepseek.com/"><img src="https://img.shields.io/badge/DeepSeek-Flash%20%2F%20V4%20Pro-0B7A75" alt="DeepSeek"></a>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale"><img src="https://img.shields.io/badge/Gitee-kungfu--whale-C71D23?logo=gitee&logoColor=white" alt="Gitee"></a>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v0.4.4"><img src="https://img.shields.io/badge/Release-v0.4.4-0F766E" alt="Release v0.4.4"></a>
</p>

<p>
  <a href="#-为什么是武鲸">为什么</a>&nbsp;·&nbsp;
  <a href="#-最近新增">最近新增</a>&nbsp;·&nbsp;
  <a href="#-演示">演示</a>&nbsp;·&nbsp;
  <a href="#-界面">界面</a>&nbsp;·&nbsp;
  <a href="#-快速开始">快速开始</a>&nbsp;·&nbsp;
  <a href="#-模型与权限模式">模型与模式</a>&nbsp;·&nbsp;
  <a href="#-架构">架构</a>&nbsp;·&nbsp;
  <a href="CHANGELOG.md">更新日志</a>&nbsp;·&nbsp;
  <a href="README_en.md">English</a>
</p>

</div>

---

## ✨ 为什么是武鲸

> 大多数 AI 编程工具在“生成完”就结束了。武鲸会在结束前**启动应用、截图、自己看一遍**；布局、对比度或可用性有问题，就继续修改并再次验证。

- **视觉验证，而不是“应该可以”**：Web / 桌面 UI 任务结束前，Agent 会调用 `visual_test`，用真实浏览器截图、交给视觉模型审查，并把截图留在对话里。
- **Auto：让合适的模型做合适的事**：Pro 先只读探索并拆分阶段，执行时按阶段路由到 Pro 或 Flash；图像和文档交给有原生视觉能力的 Flash。
- **语音与媒体是一等能力**：麦克风听写、ASR 转写、TTS 朗读、Agent 生成旁白并合成为 MP4，全部在对话和本地工作区里完成。
- **工作目录就是边界**：文件读写限制在你选择的目录内；Plan / Ask / Agent 三种权限模式，重要操作由你决定。
- **账目透明**：每条回答的用时、预估费用，以及底部的余额、费用、速度、Token 用量持续更新；调用完成后校准为精确值。
- **本地、轻量、可掌控**：一个 API Key、一个 `python app.py`；后端仅依赖 Python 标准库、`openai` 与内置 FFmpeg，前端是单文件应用，无需构建。

---

## 🆕 最近新增

| 能力 | 说明 |
| --- | --- |
| **语音输入 + ASR** | 输入框麦克风录音（单次约 2 分钟），自动转写、纠错并整理成可执行提示词；发送前可一键恢复原始转写。 |
| **音频附件自动转写** | 把音频拖入对话，附件 chip 显示转写状态，转录文本自动进入上下文。 |
| **Agent 语音工具** | `speech_to_text` 可转写工作区音频/视频，自动切分，最长 30 分钟，返回带时间戳的文本。 |
| **TTS 与媒体成片** | 每条回答可朗读（Stella / Tide）；Agent 可用 `text_to_speech` 生成旁白，`compose_media` 把分镜或视频与旁白/背景音乐合成为 MP4，直接在对话中预览。 |
| **Files API 与文件体验** | 上传、列表、检索、删除、去重与过期管理；回答中的文件路径可直接点击，用编辑器查看文本、代码、Office、PDF、图片、音视频等。 |
| **Notebook 多语言** | VS Code 风格 `.ipynb` 编辑器；支持 HTML、Markdown、SQL、Node.js、Bash、PowerShell、TypeScript（Bun/Deno）、C/C++、Go、Rust 等，运行时自动探测。 |

完整能力见下方[核心能力](#-核心能力)。

---

## 🎬 演示

<div align="center">
  <img src="docs/assets/hero-zh.gif" alt="武鲸：从一句话到可交付文件，再到视觉验证" width="800" />
  <br/>
  <sub>一句话 → Auto 规划 → 生成真实交付物 → 视觉验证；过程、工具与截图都留在对话里。</sub>
</div>

演示画面来自当前版本的真实界面截图：PDF 交付物、Auto 阶段规划、Notebook 运行与媒体成片。

---

## 🖼 界面

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/assets/feature-auto.jpg" alt="Auto 规划与阶段执行"><br/><sub><b>Auto 规划</b> — Pro 拆解阶段，Flash / Pro 按阶段执行，过程可展开</sub></td>
    <td width="50%" align="center"><img src="docs/assets/feature-pdf.jpg" alt="PDF 与 Office 文件预览"><br/><sub><b>交付物预览</b> — PDF、Office、图片和音视频在编辑器内直接查看</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-voice.jpg" alt="语音输入与提示词润色"><br/><sub><b>语音输入</b> — 录音、转写、润色为提示词，确认后再发送</sub></td>
    <td align="center"><img src="docs/assets/feature-media.jpg" alt="TTS 旁白与音频预览"><br/><sub><b>语音与媒体</b> — 旁白音频、背景音乐与 MP4 成片可在对话中预览</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-notebook.jpg" alt="Notebook 运行 HTML 游戏"><br/><sub><b>Notebook</b> — 持久内核、实时输出、HTML/Markdown 与图片渲染</sub></td>
    <td align="center"><img src="docs/assets/feature-asr.jpg" alt="Agent 转写音频文件"><br/><sub><b>Agent 转写</b> — <code>speech_to_text</code> 提取音频中的上下文并保留时间戳</sub></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><img src="docs/assets/tour-zh.png" width="720" alt="新手引导：聚光灯与本步进度"><br/><sub><b>新手引导</b> — 每次启动在引导流程后显示五步导览；可勾选不再显示，或从帮助中重播</sub></td>
  </tr>
</table>

---

## 🚀 快速开始

### 环境要求

| 组件 | 推荐版本 | 说明 |
| --- | --- | --- |
| **Python** | **3.12.x** | 主运行时，推荐使用 3.12 虚拟环境。项目代码保持较宽的 3.x 兼容性，但 3.12.x 是推荐基线。 |
| **Node.js** | **22.x LTS** | **推荐但非必需**。仅 JavaScript / TypeScript Notebook 单元、Node 相关运行时需要；纯 Python 使用可不安装。 |
| **浏览器** | Chrome / Edge 最新版 | 本地文件夹访问、编辑器与 `visual_test` 视觉验证需要。 |
| **DeepSeek** | API Key | 在 <https://platform.deepseek.com/api_keys> 创建。 |
| **FFmpeg** | 无需手动安装 | `imageio-ffmpeg` 随依赖安装，TTS / ASR / MP4 合成自动使用。 |
| **操作系统** | Windows 10/11；macOS / Linux | Windows 为主要支持平台；其他系统可运行核心应用，浏览器相关功能需 Chrome/Edge。 |

> **建议 Node.js 22.x LTS**。如果只使用 Python 单元，不安装 Node.js 也不影响应用启动和 Agent 功能。

### 安装与启动

#### 方式一：Windows 安装程序（推荐）

从 Releases 下载 `KungFuWhale-Setup-x.y.z.exe` 并双击运行。安装程序会：

- 自动检测本机 **Python 3.12+**，并在安装目录中创建独立运行环境（不修改系统 Python）；
- 安装时请求**管理员权限（UAC）**；默认安装到 `C:\Program Files\KungFuWhale`，也可在位置页选择任意磁盘的父文件夹（例如 `D:\`），安装程序会自动创建 `D:\KungFuWhale`；
- 为你的 Windows 账户授予安装目录写入权限（`.env`、会话、检查点与日志）；
- 创建桌面/开始菜单快捷方式、托盘启动器和卸载程序，并注册到 Windows“应用和功能”；
- 已安装时再次运行同一个安装程序，可选择“升级 / 修复”或“卸载”；
- 应用内更新：启动时及每 6 小时检查 Gitee Releases，状态栏徽标可一键下载、校验、安装（Windows 会弹出 UAC 管理员确认）并自动重连当前页面；
- 可选在向导中填写 DeepSeek API Key（保存到本机 `.env`），或稍后在应用内填写。

安装完成后从快捷方式启动，应用会在通知区域（托盘）运行；右键鲸鱼图标可打开、重启或退出。

> 安装过程需要联网完成一次 Python 依赖安装，可在向导中选择 PyPI、清华或阿里云镜像。
>
> 仓库默认构建的安装包未签名；开启 Windows 11 **Smart App Control** 的设备会拦截未签名安装包。正式分发前请使用代码签名证书签名，详见 [installer/README.md](installer/README.md)。

#### 方式二：从源码运行

```bash
git clone https://gitee.com/zhihengdeng/kungfu-whale.git
cd kungfu-whale

# Windows PowerShell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
# macOS / Linux
# python3.12 -m venv .venv
# source .venv/bin/activate

python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

浏览器会自动打开 **http://127.0.0.1:8888**。首次打开：

1. **连接 DeepSeek**：粘贴 API Key 并测试连接；密钥只保存在服务端内存中，不写入磁盘。
2. **选择工作文件夹**：Agent 只在该目录内读写文件。
3. **开始对话**：选择模型与权限模式，描述需求；也可以点击输入框麦克风直接说话。

> 可选：复制 `.env.example` 为 `.env` 并填入 `DEEPSEEK_API_KEY`，启动时自动加载。
>
> 端口被占用时，应用会尝试释放冲突进程并复用 8888；也可运行 `python app.py --port 8080`。

### 可选：确认 Node.js 版本

```bash
node --version   # v22.x.x
```

JavaScript / TypeScript Notebook 单元会使用 PATH 中的 `node`；Bun、Deno 等运行时按需独立安装。未安装 Node 时，Python 单元和其他功能仍可正常使用。

---

## 🧠 模型与权限模式

### 模型

| 模型 | 适合 | 视觉 / 文档 | 上下文 |
| --- | --- | --- | --- |
| `DeepSeek Flash` | 日常编码、快速迭代、文件/搜索工具 | 原生读图与文档 | 1M |
| `DeepSeek V4 Pro` | 复杂推理、架构设计、疑难问题 | 图片/文档经 OCR | 1M |
| `Auto` | 兼顾质量、成本与速度 | Pro 规划，媒体交给 Flash | 1M |

- 默认开启**思考模式**，思考强度支持 `low / high / max`。
- `Auto` 先由 Pro 只读探索并生成阶段计划，再逐阶段路由；规划与工具轨迹可在“进程”面板展开。
- 语音识别、TTS、Files API 与 OCR 使用 DeepSeek 工具 API；模型调用与工具调用的费用分别计入预估。

### 权限模式

| 模式 | 行为 |
| --- | --- |
| `Plan` | 只读探索与规划，不写文件、不运行命令 |
| `Ask` | 写文件、修改、删除和命令执行前询问你（默认） |
| `Agent` | 全部自动批准并执行；请只在你信任的目录中使用 |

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

- **单文件前端**：`index.html` 承载聊天、编辑器、终端、Notebook、数据库、语音与所有设置。
- **Agent 循环**：模型 → 工具 → 结果 → 模型；SSE 实时推送思考、工具调用、阶段进度、截图与媒体产物。
- **工具在本地执行**：文件、shell、lint、测试、SQLite、OCR、视觉测试；命令只在工作目录中执行。
- **语音与媒体**：浏览器录音 → 本地转换/切分 → DeepSeek ASR；TTS 文本 → WAV；`compose_media` 调用内置 FFmpeg 合成 MP4。
- **Auto 路由**：Pro 规划器产出阶段与媒体标记，执行器（Flash/Pro）按阶段运行；每一步都可追踪。

---

## 🛠 核心能力

- **对话与代码**：流式回答、思考链、停止生成、多会话历史、问题导航、编辑历史问题并重新生成。
- **工程闭环**：读写/编辑/删除文件、grep、glob、lint、pytest、冒烟测试、后台命令与终端。
- **视觉验证**：`visual_test` 启动应用、截图、视觉模型审查；测试窗口实时显示，结束后自动关闭；截图存入对话。
- **语音输入与 ASR**：输入框麦克风录音（约 2 分钟），自动识别语言、纠错并整理成提示词；默认插入草稿供确认，可一键恢复原文；音频附件自动转写。
- **朗读与 TTS**：每条回答下方“朗读”按钮；Stella / Tide 音色、跳过代码/表格/链接、超过 5,000 计费字符先确认；音频缓存以免重复计费。
- **Agent 语音与媒体**：`speech_to_text` 转写工作区音频/视频（自动切分、最长 30 分钟、带时间戳）；`text_to_speech` 生成旁白；`compose_media` 将图片分镜或视频与旁白/背景音乐合成为 MP4；成品保存在 `media/` 并在对话中预览。
- **文件与上下文**：Files API 管理器（上传、列表、检索、删除、去重、过期）；拖拽附件、`#` 引用工作区文件；回答中的文件路径可点击打开文本、代码、Office、PDF、图片、音视频与二进制查看器。
- **Notebook**：VS Code Jupyter 风格 `.ipynb` 编辑与执行——持久内核、实时流式输出、中断/重启、运行上方/下方、折叠输入输出、执行耗时、大纲、ANSI 颜色与失败单元一键 AI 修复；支持 HTML、Markdown、LaTeX、SVG、SQL、Node.js、Bash、PowerShell、Bun/Deno TypeScript、Ruby、Perl、PHP、R、Julia、Lua 以及 C/C++/Go/Rust/Java 等单元。
- **数据与预览**：60+ 语言配色高亮；CSV/TSV 表格；SVG 预览/源码；PDF、音视频、Excel、Word 查看；SQLite 表/字段/数据与关系图；文件差异附录。
- **安全与恢复**：修改前自动创建检查点；一键恢复；密钥仅在内存或 `.env`；工作目录边界明确。
- **界面与可观测性**：中英双语、明暗主题、模型快速切换、实时 API 状态、余额监控、每条回答的用时与费用、状态栏每秒更新。

---

## 📁 项目结构

```text
kungfu-whale/
├── app.py                  # 启动入口、端口管理
├── server.py               # HTTP 路由、SSE、文件/终端/Notebook/语音/媒体服务
├── agent.py                # Agent 循环、工具调度、权限、Auto 路由
├── common.py               # 共享状态、Token 估算、上下文压缩
├── config.py               # 模型、定价、提示词、权限与工具配置
├── files_api.py            # DeepSeek Files API 客户端与去重缓存
├── tts_api.py              # DeepSeek TTS 客户端（WAV 合并、计费）
├── asr_api.py              # DeepSeek ASR 客户端（格式/时长校验）
├── checkpoints.py          # 工作目录快照 / 恢复
├── session.py              # 智能体会话持久化
├── notebook.py             # Notebook 内核管理
├── notebook_driver.py      # 内核子进程（JSON-lines REPL）
├── notebook_magics.py      # 单元/行魔法、多语言会话与 SQL
├── notebook_langs.py       # 单元语言注册表与运行时检测
├── python_env.py           # Python 环境探测
├── index.html              # 单页前端（聊天/编辑器/终端/语音/i18n）
├── tools/                  # 文件、shell、db、lint、测试、网页、OCR、视觉、ASR、TTS、媒体工具
├── tests/                  # 测试套件（无需联网）
├── docs/assets/            # README 视觉素材
├── CHANGELOG.md            # 版本变更记录
├── LICENSE
├── NOTICE
├── pyproject.toml
├── requirements.txt
└── README*.md
```

---

## 🧪 测试与开发

```bash
# 可选：安装开发依赖
python -m pip install pytest

# 运行测试（不需要 API Key / 网络）
python -m pytest
```

- 当前测试覆盖 Agent 安全边界、Auto 路由、连接检测、Notebook、TTS、ASR、Files API、媒体合成与视觉测试工具，共 100+ 项。
- 测试不依赖 Node.js；JavaScript / TypeScript Notebook 的运行时仅在真实使用对应单元时需要。
- 项目保持“零框架”：后端标准库 + `openai` + 内置 FFmpeg；前端无构建步骤。

---

## 🔐 隐私与安全

- **API Key**：只保存在服务端内存中，不写入仓库；可通过 `.env` 在启动时提供。请勿提交密钥。
- **工作目录边界**：Agent 文件工具只接受工作目录内的路径；`Plan` 模式完全只读。
- **重要操作可控**：`Ask` 模式在写文件、修改、删除和运行命令前请求确认；`Agent` 模式自动执行，请先备份重要文件。
- **检查点**：修改前自动创建快照，可在左下角恢复。
- **语音与媒体**：录音、音频附件与 TTS 文本会发送到 DeepSeek ASR/TTS 接口；服务器临时音频文件在请求完成后删除。视觉测试截图会发送给 DeepSeek 视觉接口用于审查。
- **Files API**：上传文件受大小、类型与过期策略约束；管理器可查看和删除已上传文件。

---

## 🧯 常见问题

- **Python 版本不对**：用 `py -3.12 -m venv .venv`（Windows）或 `python3.12 -m venv .venv`（macOS/Linux），再激活虚拟环境安装依赖。
- **JavaScript / TypeScript Notebook 单元不可用**：安装 **Node.js 22.x LTS**，确保 `node --version` 可执行；其他功能不受影响。
- **麦克风无法录音**：允许浏览器访问麦克风；建议通过 `http://127.0.0.1` 或 HTTPS 打开应用。
- **端口冲突**：运行 `python app.py --port 8080`。
- **视觉测试失败**：确认安装 Chrome 或 Edge；应用会使用本机浏览器截图。
- **媒体合成失败**：先确认依赖已安装（`pip install -r requirements.txt`）；`imageio-ffmpeg` 会提供 FFmpeg 二进制，无需系统安装。

---

## 代码签名政策 / Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by
[SignPath Foundation](https://signpath.org). 角色、构建来源与发布审批请见
[CODE_SIGNING.md](CODE_SIGNING.md)；隐私政策见 [PRIVACY.md](PRIVACY.md)。

---

## 🤝 参与贡献

1. Fork 仓库并创建分支：`Feat_xxx` / `Fix_xxx` / `Docs_xxx`。
2. 确认没有密钥、个人信息或真实账号数据进入版本控制。
3. 运行 `python -m pytest`，保持现有代码风格。
4. 提交 Pull Request，说明改动内容、动机与验证方式。

---

## 📄 许可证

本项目使用 [Apache License 2.0](LICENSE)。版权归 **Zhiheng Deng（邓之恒）** 所有，详见 [NOTICE](NOTICE)。

---

## ⚠️ 免责声明

本应用需要你自行提供 DeepSeek API Key，所有 API 调用会产生费用。请妥善保管密钥，切勿提交到公开仓库。使用 Agent 全自动模式前，请确认工作目录内容安全，并对重要文件做好备份。
