<div align="center">

<img src="docs/assets/hero-en.jpg" alt="Kung Fu Whale — DeepSeek AI coding assistant" width="100%" />

<h1>Kung Fu Whale</h1>

<p><b>It writes the code. Then it checks its work.</b><br/>
A local, DeepSeek-powered AI coding agent with Auto routing, real visual verification and live cost/token tracking.</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.8%2B-3776AB?logo=python&logoColor=white" alt="Python"></a>
  <a href="https://platform.deepseek.com/"><img src="https://img.shields.io/badge/DeepSeek-Flash%20%2F%20V4%20Pro-0B7A75" alt="DeepSeek"></a>
  <img src="https://img.shields.io/badge/Agent-Auto%20routing-0F766E" alt="Auto routing">
  <img src="https://img.shields.io/badge/Visual-testing%20built--in-0F766E" alt="Visual testing">
</p>

<p>
  <a href="#-demo">Demo</a>&nbsp;·&nbsp;
  <a href="#-screens">Screens</a>&nbsp;·&nbsp;
  <a href="#-quick-start">Quick start</a>&nbsp;·&nbsp;
  <a href="#-models--permissions">Models &amp; permissions</a>&nbsp;·&nbsp;
  <a href="#-architecture">Architecture</a>&nbsp;·&nbsp;
  <a href="#-project-layout">Project layout</a>&nbsp;·&nbsp;
  <a href="README.md">中文</a>
</p>

</div>

---

## ✨ Why Kung Fu Whale

> Most AI coding tools stop at “the code is generated.” Kung Fu Whale **launches the app, takes a screenshot and looks at it** before calling the task done — then fixes what it sees and verifies again.

- **Visual verification, not “should work”** — every web/desktop UI task ends with `visual_test`: a real browser screenshot, a vision-model review, and screenshots kept in the conversation.
- **Auto: the right model for each job** — Pro explores read-only and plans phases; execution routes each phase to Pro or Flash, delegating images and documents to Flash.
- **Your folder is the boundary** — file access stays inside the working folder you choose. Plan / Ask / Agent modes keep important steps under your control.
- **Transparent books** — generation time and estimated cost under every answer; balance, cost, average speed and tokens in the status bar update **every second**, then settle to exact values when each model call completes.
- **Local, lightweight, yours** — one API key, `python app.py`. Backend: Python standard library + `openai` SDK. Frontend: a single HTML file.

---

## 🎬 Demo

<div align="center">
  <img src="docs/assets/hero-en.gif" alt="Kung Fu Whale: from a prompt to a visually verified coffee-shop site" width="800" />
  <br/>
  <sub>One prompt → Auto plan → build &amp; inspect → visual verification → done, with every screenshot kept in the conversation.</sub>
</div>

**The page and visual-test screenshots in this demo come from a real run**: the Agent works inside a coffee-shop project, serves the site locally, runs `visual_test` in a real browser, and has the screenshots reviewed for layout, contrast and usability issues.

---

## 🖼 Screens

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/assets/feature-auto-en.jpg" alt="Auto planning and phase routing"><br/><sub><b>Auto routing</b> — Pro plans, Flash builds; expand the trace any time</sub></td>
    <td width="50%" align="center"><img src="docs/assets/feature-visual-en.jpg" alt="Visual test window"><br/><sub><b>Visual verification</b> — real screenshots + vision review; the test window closes itself</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-usage-en.jpg" alt="Live cost and token tracking"><br/><sub><b>Live metrics</b> — time, cost, balance, speed and tokens, updated every second</sub></td>
    <td align="center"><img src="docs/assets/feature-refs-en.jpg" alt="File references and attachments"><br/><sub><b>File context</b> — drop files in, or type <code>#</code> to reference workspace files</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-notebook-en.jpg" alt="Notebook with chart output"><br/><sub><b>Notebooks</b> — persistent kernel, zoomable images, one-click AI fixes</sub></td>
    <td align="center"><img src="docs/assets/feature-db-en.jpg" alt="SQLite viewer and relationship graph"><br/><sub><b>Database</b> — tables, fields, data and a one-click relationship graph</sub></td>
  </tr>
</table>

---

## 🚀 Quick start

### Requirements

- **Python 3.8+**
- **Chrome or Edge** (recommended; needed for local folders and visual testing)
- A **DeepSeek API key**: <https://platform.deepseek.com/api_keys>

### Install &amp; run

```bash
git clone https://gitee.com/zhihengdeng/kungfu-whale.git
cd kungfu-whale

# Recommended: virtual environment
python -m venv .venv
# Windows
.venv\Scripts\Activate.ps1
# macOS / Linux
# source .venv/bin/activate

pip install -r requirements.txt
python app.py
```

The app opens **http://127.0.0.1:8888** automatically. On first launch:

1. **Connect DeepSeek** — paste your API key and test the connection; the key is held in server memory only.
2. **Choose a working folder** — the Agent reads and edits files only inside it.
3. **Start chatting** — pick a model and permission mode, then describe what you want.

> Optional: copy `.env.example` to `.env` and set `DEEPSEEK_API_KEY` to load it at startup.
>
> If port 8888 is busy, the app tries to release the conflicting process and reuse it; pass `--port 8080` to choose another port.

---

## 🧠 Models &amp; permissions

### Models

| Model | Best for | Vision | Context |
| --- | --- | --- | --- |
| `DeepSeek Flash` | everyday coding, fast iteration, file/search tools | native images | 1M |
| `DeepSeek V4 Pro` | complex reasoning, architecture, hard bugs | images via OCR | 1M |
| `Auto` | balancing quality, cost and latency | Pro plans; media goes to Flash | 1M |

- Thinking is on by default; levels: `low / high / max`.
- `Auto` has Pro explore read-only and produce a phase plan, then routes each phase to Pro or Flash. The planning trace can be expanded in the process box.

### Permission modes

| Mode | Behavior |
| --- | --- |
| `Plan` | Read-only exploration and planning; no file writes or command execution |
| `Ask` | Asks before file writes, edits, deletes and commands (default) |
| `Agent` | Fully auto-approved; use only in folders you trust |

---

## 🏗 Architecture

```mermaid
flowchart LR
  UI["Browser UI<br/>single-page app · streaming"] -- "HTTP + SSE" --> SRV["Python backend<br/>http.server"]
  SRV --> AG["Agent loop<br/>planning · tools · permissions"]
  AG --> DS["DeepSeek API<br/>Flash / V4 Pro / Auto"]
  AG --> TOOLS["Tools<br/>files · shell · tests · web<br/>OCR · visual test · database"]
  SRV --> NB["Notebook kernel<br/>subprocess REPL"]
  SRV --> SESS["Sessions / checkpoints<br/>local persistence"]
  TOOLS --> WS[("your working folder")]
```

- **Single-file frontend** for chat, editor, terminal, notebooks, databases and settings.
- **Agent loop**: model → tools → results → model; SSE streams thinking, tool calls, phase progress and screenshots.
- **Tools run locally**: files, shell, lint, tests, SQLite, OCR and visual testing. Commands execute inside the working folder.
- **Auto routing**: a Pro planner produces phases plus media flags; the executor (Flash/Pro) runs them phase by phase.

---

## 🛠 Capabilities

- **Chat & code**: streaming, thinking chain, stop generation, multi-session history, question navigator, edit and regenerate.
- **Real engineering loop**: read/write/edit/delete files, grep, glob, lint, pytest, smoke tests, background commands and an embedded terminal.
- **Visual verification**: `visual_test` launches the app, captures screenshots and has them visually reviewed; the live test window closes at the end and screenshots stay in the conversation.
- **File context**: drag files into the composer as attachments; type `#` to reference workspace files; supports images, PDF, Word, PowerPoint and text. File paths in answers are clickable and open in the editor's built-in viewers for text, code, Office, PDF, images, audio/video and more.
- **Voice & media**: a Read aloud button under every answer (Stella/Tide voices configured in Settings; code, tables and links are skipped by default; answers over 5,000 billed characters ask before synthesis). The composer microphone records up to two minutes, fixes recognition errors and structures the transcript into a prompt for review, with one-click original restore; audio attachments are transcribed automatically. The agent can generate narration with `text_to_speech`, transcribe workspace audio/video with `speech_to_text` (auto-split, up to 30 minutes, timestamped), then use `compose_media` to mux a storyboard of images or an existing video with narration/background music into an MP4 under `media/`, previewed in the conversation.
- **Notebooks**: a VS Code Jupyter-style `.ipynb` editor — color-coded cells per type (code / Markdown / raw), the same syntax colors as the code editor, line numbers, command/edit-mode shortcuts (A/B/DD/M/Y/Shift+Enter…), live streamed output, interrupt/restart kernel, run above/below, collapsible inputs/outputs, execution time and status, an outline, ANSI-colored output, and one-click AI fixes for failing cells. Each cell can switch language (written as standard Jupyter magics, so VS Code runs the file too): `%%html` / `%%javascript` (sandboxed iframe), `%%markdown` / `%%latex` / `%%svg`, `%%sql` (SQLite with `:var` binding), `%%bash` / `%%cmd` / PowerShell / Node.js (persistent sessions), Bun / Deno TypeScript, Ruby / Perl / PHP / R / Julia / Lua, plus app-only C / C++ / Go / Rust / Java — runtimes already on the machine are detected automatically, no extra dependencies. Python cells support `!cmd`, `%pip`, `%cd`, `%env`, `%time` / `%timeit` and `%%writefile`, and `{{var}}` inserts Python values into other-language cells.
- **Data &amp; preview**: open almost any file from the explorer with color-coded file icons — unified highlighting for 60+ languages; CSV/TSV tables with rainbow columns; SVG preview/source toggle; read-only PDF, audio/video, Excel and Word viewers; binary-file info and download; SQLite tables/fields/data and relationship graph; HTML code-block preview; image viewer; file-diff appendix.
- **Safety &amp; recovery**: automatic checkpoint before edits, one-click restore; memory-only key; explicit folder boundary.
- **Interface**: English/Chinese, light/dark themes, live API connection status, balance monitor with top-up link.

---

## 📁 Project layout

```text
kungfu-whale/
├── app.py                  # entry point, port management
├── server.py               # HTTP routes, SSE, file/terminal/notebook/image endpoints
├── agent.py                # agent loop, tool dispatch, permissions, Auto routing
├── common.py               # shared state, token estimation, context compression
├── config.py               # centralized config (models, pricing, prompts, permissions)
├── checkpoints.py          # working-folder snapshots / restores
├── session.py              # agent session persistence
├── notebook.py             # notebook kernel management
├── notebook_driver.py      # kernel subprocess (JSON-lines REPL)
├── notebook_magics.py      # cell/line magics, language sessions and SQL
├── notebook_langs.py       # cell-language registry and runtime detection
├── python_env.py           # Python environment discovery
├── api_template.py         # raw DeepSeek call template
├── index.html              # single-page frontend (chat/editor/terminal/i18n/visual test UI)
├── tools/                  # file, shell, db, lint, test, web, OCR, visual-test tools
├── tests/                  # test suite (no network required)
├── docs/assets/            # README visual assets
├── LICENSE
├── NOTICE
├── pyproject.toml
├── requirements.txt
└── README*.md
```

---

## 🧪 Testing &amp; development

```bash
# Optional developer dependency
pip install pytest

# Run the tests (no API key or network needed)
python -m pytest
```

- Tests cover agent safety boundaries, Auto routing, connection probing, notebooks and visual-test utilities.
- The project stays framework-free: standard library + `openai`; the frontend has no build step.

---

## 🔐 Privacy &amp; security

- **The API key lives in server memory only**, never on disk; it must be entered again after a restart (or provided via `.env`).
- **The working folder is the boundary**: file tools accept only paths inside it; `Plan` mode is fully read-only.
- **Important actions stay under control**: `Ask` mode requests approval before writes, edits, deletes and commands. `Agent` mode runs automatically — back up important files first.
- **Checkpoints** are created automatically before modifications and can be restored from the lower-left panel.
- **Visual-test screenshots** are stored in `.visual_tests/` and in the conversation. They are sent to the DeepSeek vision endpoint for review, nowhere else.

---

## 🤝 Contributing

1. Fork the repository and create a branch: `Feat_xxx` / `Fix_xxx` / `Docs_xxx`.
2. Make sure no keys or personal data enter version control.
3. Run `python -m pytest` and follow the existing style.
4. Open a pull request describing the change and motivation.

---

## 📄 License

[Apache License 2.0](LICENSE). Copyright **Zhiheng Deng**, see [NOTICE](NOTICE).

---

## ⚠️ Disclaimer

This app requires your own DeepSeek API key; API calls incur costs. Keep your key private and never commit it. Before using full-auto Agent mode, make sure the working folder is safe and back up important files.
