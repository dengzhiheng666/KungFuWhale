<div align="center">

<img src="docs/assets/hero-zh.jpg" alt="武鲸 · Kung Fu Whale — DeepSeek AI 编程助手" width="100%" />

<h1>武鲸 · Kung Fu Whale</h1>

<p><b>会写代码，也会亲眼看结果。</b><br/>
一个本地自托管、DeepSeek 驱动的 AI 编程助手：Auto 路由、真实视觉验证、每秒费用与 Token 统计。</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python"></a>
  <a href="https://platform.deepseek.com/"><img src="https://img.shields.io/badge/DeepSeek-Flash%20%2F%20V4%20Pro-0B7A75" alt="DeepSeek"></a>
  <img src="https://img.shields.io/badge/Agent-Auto%20routing-0F766E" alt="Auto routing">
  <img src="https://img.shields.io/badge/Visual-testing%20built--in-0F766E" alt="Visual testing">
</p>

<p>
  <a href="#-演示">演示</a>&nbsp;·&nbsp;
  <a href="#-界面">界面</a>&nbsp;·&nbsp;
  <a href="#-快速开始">快速开始</a>&nbsp;·&nbsp;
  <a href="#-模型与权限模式">模型与模式</a>&nbsp;·&nbsp;
  <a href="#-架构">架构</a>&nbsp;·&nbsp;
  <a href="#-项目结构">项目结构</a>&nbsp;·&nbsp;
  <a href="README_en.md">English</a>
</p>

</div>

---

## ✨ 为什么是武鲸

> 大多数 AI 编程工具在“生成完”就结束了。武鲸会在结束前**启动应用、截图、自己看一遍**；如果布局、对比度或可用性有问题，它会修改并再次验证。

- **视觉验证，而不是“应该可以”** — 每个 Web / 桌面 UI 任务结束前，Agent 会运行 `visual_test`，用真实浏览器截图并交给视觉模型审查，截图保留在对话中。
- **Auto：让合适的模型做合适的事** — Pro 先以只读方式探索、拆解阶段；执行时按阶段路由到 Pro 或 Flash，把图像/文档交给有原生视觉的 Flash。
- **工作目录就是边界** — 文件读写限制在你选择的文件夹内；Plan / Ask / Agent 三种权限模式，重要操作由你决定。
- **账目透明** — 每条回答的生成用时、预估费用，以及底部的余额、费用、平均速度、Token 用量**每秒刷新**；模型调用完成后自动校准为精确值。
- **本地、轻量、可掌控** — 一个 API Key、一个 `python app.py`；后端仅依赖 Python 标准库与 `openai` SDK，前端是单文件应用。

---

## 🎬 演示

<div align="center">
  <img src="docs/assets/hero-zh.gif" alt="武鲸：从一句话到可验证的咖啡店官网" width="800" />
  <br/>
  <sub>一句话 → Auto 规划 → 实现与检查 → 视觉验证 → 完成，所有证据留在对话里。</sub>
</div>

**演示中的页面与视觉测试截图来自真实运行**：Agent 在一个咖啡店项目中工作，启动本地服务，调用 `visual_test` 启动真实浏览器截图，并用视觉模型检查首屏、菜单和预约表单。

---

## 🖼 界面

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/assets/feature-auto-zh.jpg" alt="Auto 规划与阶段路由"><br/><sub><b>Auto 路由</b> — Pro 规划阶段，Flash 执行；过程可展开查看</sub></td>
    <td width="50%" align="center"><img src="docs/assets/feature-visual-zh.jpg" alt="视觉测试窗口"><br/><sub><b>视觉验证</b> — 真实截图 + 视觉审查；测试结束自动关闭</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-usage-zh.jpg" alt="实时费用与 Token 统计"><br/><sub><b>实时统计</b> — 用时、费用、余额、速度与 Token 每秒更新</sub></td>
    <td align="center"><img src="docs/assets/feature-refs-zh.jpg" alt="文件引用与附件"><br/><sub><b>文件引用</b> — 拖拽文件，或输入 <code>#</code> 引用工作区文件作为上下文</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-notebook-zh.jpg" alt="Notebook 运行与图片输出"><br/><sub><b>Notebook</b> — 持久内核、图片输出可放大、失败单元可一键 AI 修复</sub></td>
    <td align="center"><img src="docs/assets/feature-db-zh.jpg" alt="SQLite 数据库与关系图"><br/><sub><b>数据库</b> — 表 / 字段 / 数据浏览，一键生成关系图</sub></td>
  </tr>
</table>

---

## 🚀 快速开始

### 环境要求

- **Python 3.8+**
- **Chrome 或 Edge**（推荐：本地文件夹访问与视觉测试需要）
- 一个 **DeepSeek API Key**：<https://platform.deepseek.com/api_keys>

### 安装与启动

```bash
git clone https://gitee.com/zhihengdeng/kungfu-whale.git
cd kungfu-whale

# 推荐使用虚拟环境
python -m venv .venv
# Windows
.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

浏览器会自动打开 **http://127.0.0.1:8888**。首次打开：

1. **连接 DeepSeek** — 粘贴 API Key，立即测试连接；密钥只保存在服务端内存中，不写入磁盘。
2. **选择工作文件夹** — 选择要处理的项目目录；Agent 只在该目录内读写文件。
3. **开始对话** — 在底部选择模型与权限模式，描述你的需求即可。

> 可选：复制 `.env.example` 为 `.env` 并填入 `DEEPSEEK_API_KEY`，启动时自动加载。
>
> 端口被占用时，应用会尝试关闭冲突进程并重新使用 8888；也可用 `python app.py --port 8080` 指定端口。

---

## 🧠 模型与权限模式

### 模型

| 模型 | 适合 | 视觉 | 上下文 |
| --- | --- | --- | --- |
| `DeepSeek Flash` | 日常编码、快速迭代、文件/搜索工具 | 原生读图 | 1M |
| `DeepSeek V4 Pro` | 复杂推理、架构设计与疑难问题 | 图片经 OCR | 1M |
| `Auto` | 希望兼顾质量、成本和速度的任务 | Pro 规划，媒体交给 Flash | 1M |

- 默认开启**思考模式**；思考强度支持 `low / high / max`。
- `Auto` 先由 Pro 只读探索并制定阶段计划，执行时逐阶段路由；规划过程可在进程框中展开。

### 权限模式

| 模式 | 行为 |
| --- | --- |
| `Plan` | 只读探索与规划，不写文件、不运行命令 |
| `Ask` | 写文件 / 修改 / 删除 / 命令前询问你（默认） |
| `Agent` | 全部自动批准并执行；请只在你信任的目录中使用 |

---

## 🏗 架构

```mermaid
flowchart LR
  UI["浏览器 UI<br/>单页应用 · 流式对话"] -- "HTTP + SSE" --> SRV["Python 后端<br/>http.server"]
  SRV --> AG["Agent 循环<br/>规划 · 工具 · 权限"]
  AG --> DS["DeepSeek API<br/>Flash / V4 Pro / Auto"]
  AG --> TOOLS["工具集<br/>文件 · 命令 · 测试 · 网页<br/>OCR · 视觉测试 · 数据库"]
  SRV --> NB["Notebook 内核<br/>子进程 REPL"]
  SRV --> SESS["会话 / 检查点<br/>本地持久化"]
  TOOLS --> WS[("你的工作文件夹")]
```

- **单文件前端**：`index.html` 承载聊天、编辑器、终端、Notebook、数据库与所有设置。
- **Agent 循环**：模型 → 工具 → 结果 → 模型；SSE 实时推送思考、工具调用、阶段进度和截图。
- **工具全部在本地执行**：文件、shell、lint、测试、SQLite、OCR、视觉测试；命令只在工作目录中执行。
- **Auto 路由**：独立的规划器（Pro）产出阶段计划与媒体标记，执行器（Flash/Pro）按阶段运行；每一步都可在 UI 中追踪。

---

## 🛠 核心能力

- **对话与代码**：流式回答、思考链、停止生成、多会话历史、问题导航、编辑历史问题并重新生成。
- **真正的工程闭环**：读写/编辑/删除文件、grep、glob、lint、pytest、冒烟测试、后台命令与终端。
- **视觉验证**：`visual_test` 启动应用、截图、视觉模型审查；测试窗口实时显示，结束后自动关闭；截图存入对话。
- **文件上下文**：拖拽文件到输入框作为附件；输入 `#` 搜索并引用工作区文件；支持图片、PDF、Word、PowerPoint 与文本。回答中的文件路径可直接点击，用编辑器内置查看器打开文本、代码、Office、PDF、图片、音视频等文件。
- **语音与媒体**：每条回答下方的「朗读」按钮（Stella/Tide 音色，设置中配置；默认跳过代码、表格与链接；超过 5,000 计费字符先确认费用）；输入框麦克风支持语音输入（单次 2 分钟，自动纠错并整理成提示词供检查，可一键恢复原文；音频附件自动转写）；Agent 可用 `text_to_speech` 生成旁白、`speech_to_text` 转写工作区音频/视频（自动切分，最长 30 分钟，带时间戳），再用 `compose_media` 把图片分镜或现有视频与旁白/背景音乐合成为 MP4，成品保存在 `media/` 并直接在对话中预览。
- **Notebook**：对齐 VS Code Jupyter 的 `.ipynb` 编辑器——按类型着色的单元（代码/Markdown/原始）、与编辑器一致的语法高亮、行号、命令/编辑模式快捷键（A/B/DD/M/Y/Shift+Enter…）、实时流式输出、中断/重启内核、运行上方/下方、折叠输入输出、执行耗时与状态、大纲目录、ANSI 彩色输出；错误一键交给 Agent 修复。单元可切换语言（写入标准 Jupyter 魔法命令，VS Code 兼容）：`%%html` / `%%javascript`（沙箱 iframe）、`%%markdown` / `%%latex` / `%%svg`、`%%sql`（SQLite，支持 `:变量` 绑定）、`%%bash` / `%%cmd` / PowerShell / Node.js（会话保持变量）、Bun / Deno TypeScript、Ruby / Perl / PHP / R / Julia / Lua，以及 C / C++ / Go / Rust / Java（仅本应用）；自动检测本机已安装的运行时，无需额外依赖。Python 单元支持 `!命令`、`%pip`、`%cd`、`%env`、`%time` / `%timeit`、`%%writefile`，并可用 `{{变量}}` 把 Python 值插入其他语言单元。
- **数据与预览**：可点击打开几乎任意文件并按类型着色图标——60+ 种语言统一配色高亮；CSV/TSV 表格（彩虹列）；SVG 预览/源码切换；PDF、音视频、Excel、Word 只读查看；二进制文件信息与下载；SQLite 表/字段/数据浏览与关系图；HTML 代码块预览；图片查看器；文件差异附录。
- **安全与可恢复**：每次修改前自动创建检查点；一键恢复；密钥仅存内存；工作目录边界明确。
- **界面**：中英双语、明暗主题、实时 API 连接状态、余额监控（点击即可充值）。

---

## 📁 项目结构

```text
kungfu-whale/
├── app.py                  # 启动入口、端口管理
├── server.py               # HTTP 路由、SSE、文件/终端/Notebook/图片服务
├── agent.py                # Agent 循环、工具调度、权限、Auto 路由
├── common.py               # 共享状态、Token 估算、上下文压缩
├── config.py               # 集中配置（模型、定价、提示词、权限）
├── checkpoints.py          # 工作目录快照 / 恢复
├── session.py              # 智能体会话持久化
├── notebook.py             # Notebook 内核管理
├── notebook_driver.py      # 内核子进程（JSON-lines REPL）
├── notebook_magics.py      # 单元/行魔法命令、多语言会话与 SQL
├── notebook_langs.py       # 单元语言注册表与运行时检测
├── python_env.py           # Python 环境探测
├── api_template.py         # DeepSeek 调用模板
├── index.html              # 单页前端（聊天 / 编辑器 / 终端 / i18n / 视觉测试 UI）
├── tools/                  # 工具实现（文件、shell、db、lint、测试、网页、OCR、视觉测试）
├── tests/                  # 测试套件（无需联网）
├── docs/assets/            # README 视觉素材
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
pip install pytest

# 运行测试（不需要 API Key / 网络）
python -m pytest
```

- 测试覆盖 Agent 安全边界、Auto 路由、连接检测、Notebook 与视觉测试工具。
- 项目保持“零框架”：后端标准库 + `openai`；前端无构建步骤。

---

## 🔐 隐私与安全

- **API Key 只保存在服务端内存中**，不写入磁盘；重启应用后需要重新输入（或通过 `.env` 提供）。
- **工作目录即边界**：Agent 的文件工具只接受工作目录内的路径；`Plan` 模式完全只读。
- **重要操作可控**：`Ask` 模式会在写文件、修改、删除和运行命令前请求确认；`Agent` 模式会自动执行，请先备份重要文件。
- **检查点**：修改前自动创建快照，可在左下角恢复。
- **视觉测试截图**：保存在 `.visual_tests/` 与对话中；不会上传到第三方，只有图片会发送给 DeepSeek 视觉接口用于审查。

---

## 🤝 参与贡献

1. Fork 仓库并创建分支：`Feat_xxx` / `Fix_xxx` / `Docs_xxx`。
2. 提交前确认没有密钥或个人信息进入版本控制。
3. 运行 `python -m pytest`，保持现有代码风格。
4. 提交 Pull Request，说明改动内容与动机。

---

## 📄 许可证

本项目使用 [Apache License 2.0](LICENSE)。版权归 **Zhiheng Deng（邓之恒）** 所有，详见 [NOTICE](NOTICE)。

---

## ⚠️ 免责声明

本应用需要你自行提供 DeepSeek API Key，所有 API 调用会产生费用。请妥善保管密钥，切勿提交到公开仓库。使用 Agent 全自动模式前，请确认工作目录内容安全，并对重要文件做好备份。
