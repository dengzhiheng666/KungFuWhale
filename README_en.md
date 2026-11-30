<div align="center">

<img src="docs/assets/hero-en.jpg" alt="Kung Fu Whale — DeepSeek AI coding assistant" width="100%" />

<h1>Kung Fu Whale</h1>

<p><b>It writes the code. Then it checks its work.</b><br/>
A local, DeepSeek-powered AI coding assistant with Auto routing, real visual verification, voice &amp; media and live cost tracking.</p>

<p>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.12.x-3776AB?logo=python&logoColor=white" alt="Python 3.12.x"></a>
  <a href="https://nodejs.org/"><img src="https://img.shields.io/badge/Node.js-22.x_LTS-339933?logo=node.js&logoColor=white" alt="Node.js 22.x LTS"></a>
  <a href="https://platform.deepseek.com/"><img src="https://img.shields.io/badge/DeepSeek-Flash%20%2F%20V4%20Pro-0B7A75" alt="DeepSeek"></a>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale"><img src="https://img.shields.io/badge/Gitee-kungfu--whale-C71D23?logo=gitee&logoColor=white" alt="Gitee"></a>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v0.4.4"><img src="https://img.shields.io/badge/Release-v0.4.4-0F766E" alt="Release v0.4.4"></a>
</p>

<p>
  <a href="#-why-kung-fu-whale">Why</a>&nbsp;·&nbsp;
  <a href="#-whats-new">What's new</a>&nbsp;·&nbsp;
  <a href="#-demo">Demo</a>&nbsp;·&nbsp;
  <a href="#-screens">Screens</a>&nbsp;·&nbsp;
  <a href="#-quick-start">Quick start</a>&nbsp;·&nbsp;
  <a href="#-models--permissions">Models &amp; permissions</a>&nbsp;·&nbsp;
  <a href="#-architecture">Architecture</a>&nbsp;·&nbsp;
  <a href="CHANGELOG.md">Changelog</a>&nbsp;·&nbsp;
  <a href="README.md">中文</a>
</p>

</div>

---

## ✨ Why Kung Fu Whale

> Most AI coding tools stop at “the code is generated.” Kung Fu Whale **launches the app, takes a screenshot and looks at it** before calling the task done — then fixes what it sees and verifies again.

- **Visual verification, not “should work”**: every web/desktop UI task ends with `visual_test` — a real browser screenshot, a vision-model review, and screenshots kept in the conversation.
- **Auto: the right model for each job**: Pro explores read-only and plans phases; execution routes each phase to Pro or Flash, delegating images and documents to Flash.
- **Voice and media are first-class**: microphone dictation, ASR transcription, TTS read-aloud, agent narration and MP4 composition — all inside the conversation and your local workspace.
- **Your folder is the boundary**: file access stays inside the working folder you choose. Plan / Ask / Agent modes keep important steps under your control.
- **Transparent books**: generation time and estimated cost under every answer; balance, cost, average speed and tokens in the status bar update continuously, then settle to exact values when each call completes.
- **Local, lightweight, yours**: one API key, `python app.py`. Backend: Python standard library, `openai` and bundled FFmpeg; frontend: a single HTML file with no build step.

---

## 🆕 What's new

| Capability | What it does |
| --- | --- |
| **Voice input + ASR** | Record from the composer microphone (about two minutes), transcribe, fix recognition errors and structure the result into an actionable prompt. Review before sending; restore the raw transcript in one click. |
| **Audio attachment transcription** | Drop an audio file into the chat; the attachment chip shows transcription status and the transcript becomes context automatically. |
| **Agent speech tool** | `speech_to_text` transcribes workspace audio/video, splits long files locally, handles up to 30 minutes and returns timestamped text. |
| **TTS &amp; media composition** | Read aloud any answer (Stella / Tide). The agent can generate narration with `text_to_speech`, then use `compose_media` to mux storyboard images or a video with narration/background music into an MP4 under `media/`, previewed in chat. |
| **Files API &amp; file UX** | Upload, list, retrieve, delete, deduplicate and expire files; file paths in answers are clickable and open the editor's viewers for text, code, Office, PDF, images, audio/video and more. |
| **Multilingual notebooks** | A VS Code-style `.ipynb` editor with HTML, Markdown, SQL, Node.js, Bash, PowerShell, TypeScript (Bun/Deno), C/C++, Go, Rust and more; runtimes are detected automatically. |

See [Capabilities](#-capabilities) for the full list.

---

## 🎬 Demo

<div align="center">
  <img src="docs/assets/hero-en.gif" alt="Kung Fu Whale: from a prompt to a deliverable and a visual check" width="800" />
  <br/>
  <sub>One prompt → Auto plan → a real deliverable → visual verification; the process, tools and screenshots stay in the conversation.</sub>
</div>

The loop uses current-UI captures: a PDF deliverable, Auto phase planning, a running notebook and a composed media scene.

---

## 🖼 Screens

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/assets/feature-auto.jpg" alt="Auto planning and phase execution"><br/><sub><b>Auto routing</b> — Pro plans phases; Flash / Pro execute; the trace expands on demand</sub></td>
    <td width="50%" align="center"><img src="docs/assets/feature-pdf.jpg" alt="PDF and Office preview"><br/><sub><b>Deliverable preview</b> — PDF, Office, images and media open in the editor</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-voice.jpg" alt="Voice input and prompt polishing"><br/><sub><b>Voice input</b> — record, transcribe and polish a prompt; review before sending</sub></td>
    <td align="center"><img src="docs/assets/feature-media.jpg" alt="TTS narration and audio preview"><br/><sub><b>Voice &amp; media</b> — narration, music and MP4 output are previewed in chat</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-notebook.jpg" alt="Notebook running an HTML game"><br/><sub><b>Notebooks</b> — persistent kernel, live output, HTML/Markdown and image rendering</sub></td>
    <td align="center"><img src="docs/assets/feature-asr.jpg" alt="Agent transcribing an audio file"><br/><sub><b>Agent transcription</b> — <code>speech_to_text</code> extracts audio context with timestamps</sub></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><img src="docs/assets/tour-en.png" width="720" alt="Guided product tour with spotlight and progress"><br/><sub><b>Guided tour</b> — five steps after onboarding on every start; opt out or replay from Help</sub></td>
  </tr>
</table>

---

## 🚀 Quick start

### Requirements

| Component | Recommended | Notes |
| --- | --- | --- |
| **Python** | **3.12.x** | Main runtime; use a Python 3.12 virtual environment. The code keeps broad 3.x compatibility, but 3.12.x is the recommended baseline. |
| **Node.js** | **22.x LTS** | **Recommended, not required.** Needed only for JavaScript / TypeScript notebook cells and related runtimes; pure Python use works without it. |
| **Browser** | Latest Chrome / Edge | Required for local folder access, the editor and `visual_test`. |
| **DeepSeek** | API key | Create one at <https://platform.deepseek.com/api_keys>. |
| **FFmpeg** | No manual install | Bundled through `imageio-ffmpeg`; used automatically by TTS / ASR / MP4 composition. |
| **OS** | Windows 10/11; macOS / Linux | Windows is the primary platform; the core app runs on macOS/Linux with Chrome/Edge for browser features. |

> **Node.js 22.x LTS is recommended.** If you only use Python cells, Node.js is optional and does not affect startup or agent features.

### Install &amp; run

#### Option 1: Windows installer (recommended)

Download `KungFuWhale-Setup-x.y.z.exe` from Releases and run it. Setup:

- detects an existing **Python 3.12+** and creates an isolated environment inside the install folder (your system Python is untouched);
- requests **administrator rights (UAC)**; installs to `C:\Program Files\KungFuWhale` by default, or choose a parent folder on any drive (for example `D:\`) and setup creates `D:\KungFuWhale`;
- grants your Windows account write access to the install folder for `.env`, sessions, checkpoints and logs;
- creates desktop/Start Menu shortcuts, a tray launcher, an uninstaller and an Add/Remove Programs entry;
- running the same setup again offers **Upgrade / repair** or **Uninstall**;
- checks Gitee Releases at startup and every 6 hours; a status-bar badge downloads, verifies and installs updates (Windows shows the UAC administrator prompt), then reconnects the current page;
- optionally saves a DeepSeek API key to the local `.env`, or you can add it later in the app.

Start it from the shortcut; the app runs in the notification area. Right-click the whale icon to open, restart or quit.

> The installer needs internet access once for Python dependencies; PyPI, Tsinghua and Aliyun mirrors are selectable in the wizard.
>
> Repository builds are unsigned, and Windows 11 **Smart App Control** blocks unsigned installers. Sign release builds with a code-signing certificate; see [installer/README.md](installer/README.md).

#### Option 2: Run from source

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

The app opens **http://127.0.0.1:8888** automatically. On first launch:

1. **Connect DeepSeek** — paste your API key and test the connection; the key is held in server memory only.
2. **Choose a working folder** — the Agent reads and edits files only inside it.
3. **Start chatting** — pick a model and permission mode, or click the microphone in the composer and speak.

> Optional: copy `.env.example` to `.env` and set `DEEPSEEK_API_KEY` to load it at startup.
>
> If port 8888 is busy, the app tries to release the conflicting process and reuse it; pass `--port 8080` to choose another port.

### Verify Node.js (optional)

```bash
node --version   # v22.x.x
```

JavaScript / TypeScript notebook cells use `node` from `PATH`; Bun, Deno and other runtimes are installed independently. Without Node, Python cells and all other features still work.

---

## 🧠 Models &amp; permissions

### Models

| Model | Best for | Vision / documents | Context |
| --- | --- | --- | --- |
| `DeepSeek Flash` | everyday coding, fast iteration, file/search tools | native images and documents | 1M |
| `DeepSeek V4 Pro` | complex reasoning, architecture, hard bugs | images/documents via OCR | 1M |
| `Auto` | balancing quality, cost and latency | Pro plans; media goes to Flash | 1M |

- Thinking is on by default; levels: `low / high / max`.
- `Auto` has Pro explore read-only and produce a phase plan, then routes each phase to Pro or Flash. Expand the process panel to inspect the planning trace.
- ASR, TTS, Files API and OCR use DeepSeek tool APIs; model and tool usage are reflected in estimates separately.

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
  AG --> DS["DeepSeek models<br/>Flash / V4 Pro / Auto"]
  AG --> TOOLS["Local tools<br/>files · shell · tests · web<br/>OCR · visual test · database"]
  SRV --> SPEECH["Voice &amp; media<br/>ASR · TTS · FFmpeg"]
  SRV --> FILES["Files API<br/>upload · dedupe · expiry"]
  SRV --> NB["Notebook kernel<br/>multi-language subprocess"]
  SRV --> SESS["Sessions / checkpoints<br/>local persistence"]
  TOOLS --> WS[("your working folder")]
  SPEECH --> WS
  FILES --> DS
  SPEECH --> DSAPI["DeepSeek tool APIs<br/>ASR / TTS / Files / OCR"]
```

- **Single-file frontend** for chat, editor, terminal, notebooks, databases, voice and settings.
- **Agent loop**: model → tools → results → model; SSE streams thinking, tool calls, phase progress, screenshots and media artifacts.
- **Tools run locally**: files, shell, lint, tests, SQLite, OCR and visual testing. Commands execute inside the working folder.
- **Voice &amp; media**: browser recording → local conversion/splitting → DeepSeek ASR; TTS text → WAV; `compose_media` uses bundled FFmpeg to produce MP4.
- **Auto routing**: a Pro planner produces phases plus media flags; the executor (Flash/Pro) runs them phase by phase.

---

## 🛠 Capabilities

- **Chat &amp; code**: streaming, thinking chain, stop generation, multi-session history, question navigator, edit and regenerate.
- **Engineering loop**: read/write/edit/delete files, grep, glob, lint, pytest, smoke tests, background commands and an embedded terminal.
- **Visual verification**: `visual_test` launches the app, captures screenshots and has them visually reviewed; the live test window closes at the end and screenshots stay in the conversation.
- **Voice input &amp; ASR**: composer microphone records about two minutes, auto-detects language, fixes recognition errors and structures the transcript into a prompt; the draft is inserted for review with one-click original restore. Audio attachments are transcribed automatically.
- **Read aloud &amp; TTS**: a Read aloud button under every answer; Stella / Tide voices, skip code/tables/links, confirmation above 5,000 billed characters; audio is cached per answer to avoid repeat billing.
- **Agent voice &amp; media**: `speech_to_text` transcribes workspace audio/video (auto-split, up to 30 minutes, timestamped); `text_to_speech` creates narration; `compose_media` muxes storyboard images or video with narration/music into an MP4 under `media/`, previewed in chat.
- **Files &amp; context**: Files API manager (upload, list, retrieve, delete, dedupe, expiry); drag attachments, type `#` to reference workspace files; paths in answers open text, code, Office, PDF, image, audio/video and binary viewers.
- **Notebooks**: a VS Code Jupyter-style `.ipynb` editor with persistent kernel, live streamed output, interrupt/restart, run above/below, collapsible inputs/outputs, execution time, outline, ANSI output and one-click AI fixes. Cell languages include HTML, Markdown, LaTeX, SVG, SQL, Node.js, Bash, PowerShell, Bun/Deno TypeScript, Ruby, Perl, PHP, R, Julia, Lua and app-only C/C++/Go/Rust/Java.
- **Data &amp; preview**: 60+ language highlighting; CSV/TSV tables; SVG preview/source; PDF, audio/video, Excel and Word viewers; SQLite tables/fields/data and relationship graph; file-diff appendix.
- **Safety &amp; recovery**: automatic checkpoint before edits, one-click restore, memory-only key or `.env`, explicit folder boundary.
- **Interface &amp; observability**: English/Chinese, light/dark themes, quick model switch, live API status, balance monitor, per-answer time/cost, and a status bar updated continuously.

---

## 📁 Project layout

```text
kungfu-whale/
├── app.py                  # entry point, port management
├── server.py               # HTTP routes, SSE, file/terminal/notebook/voice/media endpoints
├── agent.py                # agent loop, tool dispatch, permissions, Auto routing
├── common.py               # shared state, token estimation, context compression
├── config.py               # models, pricing, prompts, permissions and tool config
├── files_api.py            # DeepSeek Files API client and dedupe cache
├── tts_api.py              # DeepSeek TTS client (WAV merge, billing)
├── asr_api.py              # DeepSeek ASR client (format/duration validation)
├── checkpoints.py          # working-folder snapshots / restores
├── session.py              # agent session persistence
├── notebook.py             # notebook kernel management
├── notebook_driver.py      # kernel subprocess (JSON-lines REPL)
├── notebook_magics.py      # cell/line magics, language sessions and SQL
├── notebook_langs.py       # cell-language registry and runtime detection
├── python_env.py           # Python environment discovery
├── index.html              # single-page frontend (chat/editor/terminal/voice/i18n)
├── tools/                  # file, shell, db, lint, test, web, OCR, visual, ASR, TTS, media tools
├── tests/                  # test suite (no network required)
├── docs/assets/            # README visual assets
├── CHANGELOG.md            # release history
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
python -m pip install pytest

# Run the tests (no API key or network needed)
python -m pytest
```

- The suite covers agent safety boundaries, Auto routing, connection probing, notebooks, TTS, ASR, Files API, media composition and visual-test utilities — 100+ tests.
- Node.js is not required for tests; it is only needed when actually running JavaScript / TypeScript notebook cells.
- The project stays framework-free: standard library + `openai` + bundled FFmpeg; the frontend has no build step.

---

## 🔐 Privacy &amp; security

- **API key**: held in server memory only and never written to the repository; it can also be provided through `.env` at startup.
- **Working-folder boundary**: file tools accept only paths inside the selected folder; `Plan` mode is fully read-only.
- **Important actions stay under control**: `Ask` mode requests approval before writes, edits, deletes and commands. `Agent` mode runs automatically — back up important files first.
- **Checkpoints** are created automatically before modifications and can be restored from the lower-left panel.
- **Voice &amp; media**: recordings, audio attachments and TTS text are sent to DeepSeek ASR/TTS endpoints; temporary server audio files are deleted after the request. Visual-test screenshots are sent to the DeepSeek vision endpoint for review.
- **Files API**: uploads are subject to size/type limits and expiry; the manager lets you inspect and delete uploaded files.

---

## 🧯 Troubleshooting

- **Wrong Python version**: use `py -3.12 -m venv .venv` (Windows) or `python3.12 -m venv .venv` (macOS/Linux), activate it, then install dependencies.
- **JavaScript / TypeScript notebook cells unavailable**: install **Node.js 22.x LTS** and verify `node --version`. Other features are unaffected.
- **Microphone not recording**: allow microphone access in the browser; use `http://127.0.0.1` or HTTPS.
- **Port conflict**: run `python app.py --port 8080`.
- **Visual test fails**: make sure Chrome or Edge is installed; the app uses the local browser for screenshots.
- **Media composition fails**: install dependencies with `pip install -r requirements.txt`; `imageio-ffmpeg` provides the FFmpeg binary, so no system install is required.

---

## Code signing policy

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by
[SignPath Foundation](https://signpath.org). Roles, build provenance and release approvals are
documented in [CODE_SIGNING.md](CODE_SIGNING.md). Privacy: [PRIVACY.md](PRIVACY.md).

---

## 🤝 Contributing

1. Fork the repository and create a branch: `Feat_xxx` / `Fix_xxx` / `Docs_xxx`.
2. Make sure no keys, personal data or real account data enter version control.
3. Run `python -m pytest` and follow the existing style.
4. Open a pull request describing the change, motivation and verification.

---

## 📄 License

[Apache License 2.0](LICENSE). Copyright **Zhiheng Deng**, see [NOTICE](NOTICE).

---

## ⚠️ Disclaimer

This app requires your own DeepSeek API key; API calls incur costs. Keep your key private and never commit it. Before using full-auto Agent mode, make sure the working folder is safe and back up important files.
