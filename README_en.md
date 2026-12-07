<div align="center">

<img src="docs/assets/hero-en.jpg" alt="Kung Fu Whale — DeepSeek AI coding assistant" width="100%" />

<h1>Kung Fu Whale</h1>

<p><b>It writes the code. Then it checks its work.</b><br/>
An open-source, self-hosted AI coding assistant powered by DeepSeek: it screenshots and reviews its own output, and Auto routing balances quality and cost.</p>

<p>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v0.4.6"><img src="https://img.shields.io/badge/Release-v0.4.6-0F766E" alt="Release v0.4.6"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12"></a>
  <a href="https://platform.deepseek.com/"><img src="https://img.shields.io/badge/DeepSeek-Flash%20%2F%20V4%20Pro-0B7A75" alt="DeepSeek"></a>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale"><img src="https://img.shields.io/badge/Gitee-kungfu--whale-C71D23?logo=gitee&logoColor=white" alt="Gitee"></a>
</p>

<p>
  <a href="#-demo">Demo</a>&nbsp;·&nbsp;
  <a href="#-quick-start">Quick start</a>&nbsp;·&nbsp;
  <a href="#-capabilities">Capabilities</a>&nbsp;·&nbsp;
  <a href="#-screens">Screens</a>&nbsp;·&nbsp;
  <a href="#-models--permissions">Models &amp; permissions</a>&nbsp;·&nbsp;
  <a href="#-architecture">Architecture</a>&nbsp;·&nbsp;
  <a href="CHANGELOG.md">Changelog</a>&nbsp;·&nbsp;
  <a href="README.md">中文</a>
</p>

<sub>🆕 <b>v0.4.6</b>: follow-up suggestions after each answer · full context kept for history chats · Windows installer with in-app updates — <a href="CHANGELOG.md">changelog</a></sub>

</div>

---

## ✨ Why Kung Fu Whale

> Most AI coding tools stop at “the code is generated.” Kung Fu Whale **launches the app, takes a screenshot and looks at it**, then fixes what it sees and verifies again.

- 👀 **Visual verification**: UI tasks end with `visual_test` — a real browser screenshot reviewed by a vision model and kept in the chat.
- 🧭 **Auto routing**: Pro explores read-only and plans phases; each phase runs on Pro or Flash, with images and documents going to Flash's native vision.
- 🎙️ **Voice and media**: dictation, transcription, read-aloud, and narration + storyboard → MP4, all inside the conversation.
- 🛡️ **You stay in control**: file access stays inside the folder you choose; Plan / Ask / Agent modes, with a checkpoint before every edit.
- 📊 **Transparent costs**: time and cost under every answer; balance, speed and token usage update live.
- 🪶 **Small enough to hack on**: the backend needs only the standard library, `openai` and bundled FFmpeg; the frontend is build-free (one main HTML file plus Data Studio static assets); Windows gets a one-click installer.

---

## 🎬 Demo

<div align="center">
  <img src="docs/assets/hero-en.gif" alt="Kung Fu Whale screen recording: build a web game from one prompt, verify it visually, then get follow-up suggestions" width="900" />
  <br/>
  <sub>Real screen recording (waits sped up): one prompt → Auto plan → a small web game → <code>visual_test</code> screenshot check → follow-up suggestions. About 4 minutes and ¥0.2 end to end.</sub>
</div>

---

## 🚀 Quick start

First, create a DeepSeek API key at <https://platform.deepseek.com/api_keys>.

### Option 1: Windows installer (recommended)

Download `KungFuWhale-Setup-x.y.z.exe` from [Releases](https://gitee.com/zhihengdeng/kungfu-whale/releases) and run it (approve the UAC prompt):

- detects **Python 3.12+** and creates an isolated environment in the install folder — system Python is untouched;
- installs to `C:\Program Files\KungFuWhale` by default, or any drive you choose (`D:\` → `D:\KungFuWhale`);
- adds desktop/Start Menu shortcuts, a tray launcher and an Apps &amp; features entry;
- optionally saves your API key to the local `.env`, or you can enter it in the app later;
- running the same setup again offers **Upgrade / repair** or **Uninstall** (your API key and sessions are kept by default).

The app runs in the notification area; right-click the whale to open, restart or quit. When a new version ships, a status-bar badge downloads, verifies and installs it in one click:

<p align="center"><img src="docs/assets/update-dialog-en.png" width="480" alt="In-app update dialog example"><br/><sub>Example update state (v0.4.5 → v0.4.6); no update was installed for this capture.</sub></p>

> Current release builds are **unsigned**, so Windows 11 **Smart App Control** blocks them — use Option 2 instead. See [installer/README.md](installer/README.md) for building, signing and silent deployment.

### Option 2: Run from source (Windows / macOS / Linux)

You need **Python 3.12** and a current **Chrome / Edge**.

**Windows (PowerShell)**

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

Your browser opens **http://127.0.0.1:8888**:

1. **Connect DeepSeek** — paste your API key and test the connection (keys entered in the app stay in memory only).
2. **Pick a working folder** — the agent reads and writes only inside it.
3. **Start chatting** — choose a model and permission mode, then type or speak your request; a short onboarding flow and the guided tour get you started.
4. **Open Data Studio** — click the database icon in the new activity rail, add a CSV / SQLite source or connect a warehouse, then browse tables and cross-database relationships in **Data Manager** or work in SQL, pivots, dashboards, AI analysis and automations.

> 💡 Copy `.env.example` to `.env` and set `DEEPSEEK_API_KEY` to load it at startup. If the port is busy, run `python app.py --port 8080`.
>
> FFmpeg ships with `imageio-ffmpeg`, so there is nothing extra to install. **Node.js 22.x LTS** is only needed for JavaScript / TypeScript notebook cells.

---

## 🛠 Capabilities

| Area | What you get |
| --- | --- |
| **Chat &amp; agent** | Streaming answers with reasoning, multi-session history, edit a question and regenerate. History chats keep their full context, so follow-ups work after changing folder or mode; up to four follow-up suggestions appear after each answer — click to send. |
| **Engineering loop** | Read/write/edit/delete files, grep, glob, lint, pytest, smoke tests, background commands and a terminal; automatic checkpoints before edits with one-click restore. |
| **Skills** | Manage reusable `SKILL.md` instruction packs in Settings: project `.kungfu/skills`, global `~/.kungfu/skills` and Claude-compatible folders. The agent gets a compact catalog and loads full instructions/resources on demand via `load_skill`, with per-skill enable/disable. See the [skills guide](docs/skills.md). |
| **Visual verification** | `visual_test` launches the app and drives it in a real browser — scrolling whole pages, opening menu/tab/dialog triggers (opening controls only; destructive-looking ones are skipped) and running scripted steps — reports load and response timings plus console/network errors, and has a vision model review every screenshot; the test window is shown live, closes automatically, and screenshots stay in the chat. |
| **Voice input &amp; ASR** | Record from the composer (~2 min per take); language detection, correction and polishing into a prompt that is **never sent automatically**, with one-click restore of the raw transcript; audio attachments are transcribed automatically. |
| **TTS &amp; media** | Read any answer aloud (Stella / Tide) with cost confirmation for long text and per-answer caching. Agents use `speech_to_text` for audio/video (auto-split, up to 30 min, timestamped), `text_to_speech` for narration and `compose_media` for MP4s. |
| **Files &amp; context** | Files API manager (upload, retrieve, delete, dedupe, expiry); drag-and-drop attachments and `#` workspace references; file paths in answers open code, Office, PDF, image and media viewers. |
| **Notebooks** | VS Code-style `.ipynb`: persistent kernel, streaming output, interrupt/restart and one-click AI fix for failed cells; Python, HTML, Markdown, SQL, Node.js, Bash, PowerShell, TypeScript, R, Julia, C/C++, Go, Rust, Java and more. |
| **Data &amp; preview** | Highlighting for 60+ languages; CSV/TSV grids; SVG, PDF, Excel and Word preview; SQLite schema, data and relationship diagrams; file diffs. |
| **Data Studio** | A VS Code-style activity rail opens an integrated analytics studio: a database-tool style **Data Manager** (table browser, type-aware per-column filters with AND/OR, schema and keys, cross-database relationship map, and a filtered view that converts to SQL), SQL editor, pivot tables, linked pivot charts, a drag-and-resize dashboard, AI-written section-by-section analyses and automations. Works with SQLite, CSV/TSV/TXT, JSON and XLSX; optional SQL Server / Oracle / Access / Trino / PostgreSQL / MySQL connectors. Includes a one-click insurance-sales demo with four linked SQLite databases. Workspace artifacts live in `.kungfu-studio/`. See the [Data Studio guide](docs/data-studio.md). |
| **Install &amp; update** | Windows installer + tray launcher; checks Gitee Releases at startup and every 6 hours, then downloads, verifies SHA-256 and signature, installs and reconnects in one click. |
| **Interface** | Chinese/English UI (including Data Studio), follow-system / light / dark themes, a 15-step guided tour with the full insurance demo and cross-database map, quick model switching, and a status bar with live API state, balance and cost. |

---

## 🖼 Screens

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/assets/feature-auto-en.jpg" alt="Auto planning and phase execution"><br/><sub><b>Auto routing</b> — Pro plans phases; Flash / Pro execute them</sub></td>
    <td width="50%" align="center"><img src="docs/assets/feature-followup-en.jpg" alt="Follow-up suggestions after an answer"><br/><sub><b>Follow-up suggestions</b> — next questions based on the latest result; click to send</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-voice-en.jpg" alt="Voice input and prompt polishing"><br/><sub><b>Voice input</b> — record, transcribe and polish a prompt; review before sending</sub></td>
    <td align="center"><img src="docs/assets/feature-media-en.jpg" alt="TTS narration and audio preview"><br/><sub><b>Voice &amp; media</b> — narration, music and MP4 output previewed in chat</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-notebook-en.jpg" alt="Notebook running an HTML game"><br/><sub><b>Notebooks</b> — persistent kernel, live output, HTML/Markdown rendering</sub></td>
    <td align="center"><img src="docs/assets/feature-asr-en.jpg" alt="Agent transcribing an audio file"><br/><sub><b>Agent transcription</b> — <code>speech_to_text</code> extracts audio content with timestamps</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-pdf.jpg" alt="PDF and Office preview"><br/><sub><b>Deliverable preview</b> — PDF, Office, images and media open in the editor</sub></td>
    <td align="center"><img src="docs/assets/tour-en.png" alt="Guided tour with spotlight and progress"><br/><sub><b>Guided tour</b> — spotlight steps, including the demo relationship map; opt out or replay from Help</sub></td>
  </tr>
</table>

<sub>The voice input capture shows an illustrative state; the others come from real runs or local artifact previews.</sub>

---

## 🧠 Models &amp; permissions

| Model | Best for | Vision / documents | Context |
| --- | --- | --- | --- |
| `DeepSeek Flash` | Everyday coding, fast iteration, file/search tools | Native images &amp; documents | 1M |
| `DeepSeek V4 Pro` | Complex reasoning, architecture, hard bugs | Via OCR | 1M |
| `Auto` | Balancing quality, cost and speed | Pro plans; media goes to Flash | 1M |

| Mode | Behavior |
| --- | --- |
| `Plan` | Read-only exploration and planning; no writes or commands |
| `Ask` | Asks before writing, editing, deleting or running commands (default) |
| `Agent` | Approves everything automatically — use only in folders you trust |

**Thinking mode** is on by default (`low / high / max`). ASR, TTS, Files API and OCR use DeepSeek tool APIs and are estimated separately from model calls.

---

## 🏗 Architecture

```mermaid
flowchart LR
  UI["Browser UI<br/>single-page app · streaming chat"] -- "HTTP + SSE" --> SRV["Python backend<br/>http.server"]
  SRV --> AG["Agent loop<br/>planning · tools · permissions"]
  AG --> DS["DeepSeek models<br/>Flash / V4 Pro / Auto"]
  AG --> TOOLS["Local tools<br/>files · shell · tests · web<br/>OCR · visual test · database"]
  SRV --> SPEECH["Voice &amp; media<br/>ASR · TTS · FFmpeg"]
  SRV --> FILES["Files API<br/>upload · dedupe · expiry"]
  SRV --> NB["Notebook kernels<br/>multi-language subprocesses"]
  SRV --> SESS["Sessions / checkpoints<br/>local persistence"]
  TOOLS --> WS[("Your working folder")]
  SPEECH --> WS
  FILES --> DS
  SPEECH --> DSAPI["DeepSeek tool APIs<br/>ASR / TTS / Files / OCR"]
```

- **Agent loop**: model → tools → results → model; SSE streams reasoning, tool calls, phase progress, screenshots and media artifacts.
- **Tools run locally**: files, shell, lint, tests, SQLite, OCR and visual tests; commands run only inside the working folder.
- **Single-file frontend**: `index.html` hosts chat, editor, terminal, notebooks, database, voice and settings — no build step. Data Studio loads as build-free `studio.js` / `studio.css` assets, with `studio_i18n.js` / `studio_zh.js` providing its Chinese UI layer.

<details>
<summary><b>📁 Project layout</b></summary>

```text
kungfu-whale/
├── app.py                  # entry point, port management
├── server.py               # HTTP routes, SSE, files/terminal/notebook/voice/media services
├── agent.py                # agent loop, tool dispatch, permissions, Auto routing
├── skills.py               # local skill discovery, catalog, load_skill and enable state
├── builtin_skills.py       # built-in default skills (skill-creator + web/app programming set)
├── common.py               # shared state, token estimates, context compaction
├── config.py               # models, pricing, prompts, permissions and tool config
├── files_api.py            # DeepSeek Files API client and dedupe cache
├── tts_api.py / asr_api.py # DeepSeek TTS / ASR clients
├── updates.py              # Gitee Releases check and in-app updates
├── checkpoints.py          # working-folder snapshots / restore
├── session.py              # agent session persistence
├── notebook*.py            # notebook kernel, driver, magics and language registry
├── python_env.py           # Python environment detection
├── studio_data.py          # Data Studio sources, file import, read-only SQL, persistence
├── studio_catalog.py       # Data Manager catalogue, row counts, cross-database link inference
├── studio_ai.py            # Data Studio prompts, structured AI output and validation
├── studio_demo.py          # insurance demo datasets + seeded workspace generator
├── studio.css / studio.js  # build-free Data Studio frontend
├── studio_charts.js        # Data Studio SVG chart engine (20 chart types, zoom, export)
├── studio_i18n.js / studio_zh.js  # Data Studio Chinese i18n runtime + dictionary
├── index.html              # single-page frontend
├── tools/                  # file, shell, db, lint, test, web, OCR, vision, ASR, TTS, media tools
├── installer/              # Windows installer and tray launcher (C#)
├── tests/                  # test suite (offline)
└── docs/                   # README assets, Data Studio / skills guides and release notes
```

</details>

---

## 🧪 Testing &amp; development

```bash
python -m pip install pytest
python -m pytest            # 369 tests, no API key or network needed
```

Tests cover agent safety boundaries, Auto routing, connection checks, session context, notebooks, local skills, TTS, ASR, Files API, media composition, visual tests, the Data Studio source engine and catalogue, and updates. The project stays framework-free: standard library + `openai` + bundled FFmpeg on the backend, no build step on the frontend.

**Optional Data Studio connectors** (SQL Server / Oracle / Access / Trino / PostgreSQL / MySQL / Parquet) are not installed by default. Install them with `pip install -r requirements-data.txt`; the app detects missing drivers and shows the relevant setup guidance.

---

## 🔐 Privacy &amp; security

- **API key**: keys entered in the app stay in memory; you can also keep one in the local `.env` (ignored by `.gitignore`).
- **Folder boundary**: file tools accept only paths inside the working folder; `Plan` is fully read-only and `Ask` confirms important steps.
- **Checkpoints**: automatic snapshots before edits, restorable from the bottom-left; back up important files before using `Agent` mode.
- **What goes to DeepSeek**: prompts and attachments, recordings and TTS text, visual-test screenshots and files uploaded via the Files API; temporary audio is deleted after each request.

No telemetry, no analytics. Full details in [PRIVACY.md](PRIVACY.md).

---

## 🧯 Troubleshooting

| Problem | Fix |
| --- | --- |
| Wrong Python version | `py -3.12 -m venv .venv` (Windows) or `python3.12 -m venv .venv`, activate it, then install dependencies. |
| Windows blocks the installer | Smart App Control blocks unsigned builds — run from source instead; see [installer/README.md](installer/README.md#troubleshooting). |
| Port conflict | `python app.py --port 8080`, or set `LLM_CHAT_PORT` in `.env`. |
| Microphone won't record | Allow microphone access and open the app via `http://127.0.0.1` or HTTPS. |
| Visual test fails | Make sure Chrome or Edge is installed. |
| Media composition fails | Re-run `pip install -r requirements.txt` (`imageio-ffmpeg` provides FFmpeg). |
| JS / TS notebook cells unavailable | Install **Node.js 22.x LTS** and make sure `node --version` works. |

---

## 🤝 Contributing

1. Fork the repo and create a branch: `Feat_xxx` / `Fix_xxx` / `Docs_xxx`.
2. Make sure no keys, personal data or real account data enter version control.
3. Run `python -m pytest` and follow the existing code style.
4. Open a pull request explaining what changed, why, and how you verified it.

**Code signing**: Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org). Roles, build provenance and release approval are described in [CODE_SIGNING.md](CODE_SIGNING.md).

## 📄 License

[Apache License 2.0](LICENSE). Copyright **Zhiheng Deng (邓之恒)**; see [NOTICE](NOTICE).

> ⚠️ **Disclaimer**: you supply your own DeepSeek API key, and every API call is billed. Keep your key private and never commit it to a public repository. Before using full-auto Agent mode, make sure the working folder is safe to modify and back up important files.
