<div align="center">

<img src="docs/assets/hero-en.jpg" alt="Kung Fu Whale — AI coding, data and video workspace powered by DeepSeek" width="100%" />

<h1>Kung Fu Whale</h1>

<p><b>It writes the code, checks its work, and analyzes your data.</b><br/>
An open-source, self-hosted workspace powered by DeepSeek: an AI coding assistant that screenshots and reviews its own output, a built-in Data Studio for SQL, pivots, dashboards and AI-written reports, and a Video Studio that takes ideas from script and voice to subtitles, timeline editing and eight-platform delivery. Auto routing balances quality and cost.</p>

<p>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v0.8.0"><img src="https://img.shields.io/badge/Release-v0.8.0-0F766E" alt="Release v0.8.0"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache%202.0-blue.svg" alt="License"></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.12-3776AB?logo=python&logoColor=white" alt="Python 3.12"></a>
  <a href="https://platform.deepseek.com/"><img src="https://img.shields.io/badge/DeepSeek-Flash%20%2F%20V4%20Pro-0B7A75" alt="DeepSeek"></a>
  <a href="https://gitee.com/zhihengdeng/kungfu-whale"><img src="https://img.shields.io/badge/Gitee-kungfu--whale-C71D23?logo=gitee&logoColor=white" alt="Gitee"></a>
</p>

<p>
  <a href="#-overview">Overview</a>&nbsp;·&nbsp;
  <a href="#-demo">Demo</a>&nbsp;·&nbsp;
  <a href="#-quick-start">Quick start</a>&nbsp;·&nbsp;
  <a href="#-capabilities">Capabilities</a>&nbsp;·&nbsp;
  <a href="#-data-studio">Data Studio</a>&nbsp;·&nbsp;
  <a href="#-models--permissions">Models &amp; permissions</a>&nbsp;·&nbsp;
  <a href="#-architecture">Architecture</a>&nbsp;·&nbsp;
  <a href="CHANGELOG.md">Changelog</a>&nbsp;·&nbsp;
  <a href="README.md">中文</a>
</p>

<sub><b>New in v0.8.0</b>: Video Studio (Manim / HTML rendering, timeline, subtitles and eight-platform delivery) · DeepSeek-aligned context accounting and concurrent chats · command-run windows, safe file operations and auto-save checkpoints — <a href="CHANGELOG.md">changelog</a></sub>

</div>

---

## <img src="docs/assets/icons/compass.svg" width="24" height="24" alt=""> Overview

Kung Fu Whale is a local, self-hosted workspace with two halves that share one window, one DeepSeek key and one working folder.

| | AI coding assistant | Data Studio |
| --- | --- | --- |
| **For** | Building, fixing and verifying software | Exploring, visualizing and reporting on data |
| **What it does** | An agent reads, writes, tests and runs code inside your folder, launches the result in a real browser and reviews its own screenshots. Pro plans, Flash executes. | Query, pivot, chart, build dashboards, draft reports and schedule automations over SQLite, CSV / JSON / XLSX files and optional warehouses, with an AI copilot. |
| **Start with** | Pick a folder and describe a task | Click the database icon, then **Demo** |

Highlights:

- <img src="docs/assets/icons/eye.svg" width="18" height="18" alt=""> **Visual verification**: UI tasks end with `visual_test` — a real browser screenshot reviewed by a vision model and kept in the chat.
- <img src="docs/assets/icons/eye.svg" width="18" height="18" alt=""> **Computer Use (CUA)**: native control of real desktop apps on DeepSeek Flash, with separate app approval per task and screenshots kept in the conversation ([guide](docs/computer-use.md)).
- <img src="docs/assets/icons/route.svg" width="18" height="18" alt=""> **Auto routing**: Pro explores read-only and plans phases; each phase runs on Pro or Flash, with images and documents going to Flash's native vision.
- <img src="docs/assets/icons/chart.svg" width="18" height="18" alt=""> **Built-in Data Studio**: SQL editor, Data Manager, pivot tables, 20 chart types, dashboards, AI-drafted analyses and automations — with a one-click insurance demo ([take the tour](#-data-studio)).
- <img src="docs/assets/icons/mic.svg" width="18" height="18" alt=""> **Voice and media**: dictation, transcription, read-aloud, and narration + storyboard → MP4, all inside the conversation.
- <img src="docs/assets/icons/shield.svg" width="18" height="18" alt=""> **You stay in control**: file access stays inside the folder you choose; Plan / Ask / Agent modes, with a checkpoint before every edit.
- <img src="docs/assets/icons/receipt.svg" width="18" height="18" alt=""> **Transparent costs**: time and cost under every answer; balance, speed and token usage update live.
- <img src="docs/assets/icons/code.svg" width="18" height="18" alt=""> **Small enough to hack on**: the backend is mostly standard library, with only a few packages from `requirements.txt` (`openai`, `requests`, `Pillow`, etc.) plus bundled FFmpeg; the frontend is build-free; Windows gets a one-click installer.

---

## <img src="docs/assets/icons/play.svg" width="24" height="24" alt=""> Demo

<div align="center">
  <img src="docs/assets/hero-en.gif" alt="Kung Fu Whale screen recording: build a web game from one prompt, verify it visually, then get follow-up suggestions" width="900" />
  <br/>
  <sub>Real screen recording (waits sped up): one prompt → Auto plan → a small web game → <code>visual_test</code> screenshot check → follow-up suggestions. About 4 minutes and ¥0.2 end to end. The <a href="#-data-studio">Data Studio tour</a> is further down.</sub>
</div>

---

## <img src="docs/assets/icons/bolt.svg" width="24" height="24" alt=""> Quick start

First, create a DeepSeek API key at <https://platform.deepseek.com/api_keys>.

### Option 1: Windows installer (recommended)

Download `KungFuWhale-Setup-x.y.z.exe` from [Releases](https://gitee.com/zhihengdeng/kungfu-whale/releases) and run it (approve the UAC prompt):

- detects **Python 3.12+** and creates an isolated environment in the install folder — system Python is untouched;
- installs to `C:\Program Files\KungFuWhale` by default, or any drive you choose (`D:\` → `D:\KungFuWhale`);
- adds desktop/Start Menu shortcuts, a tray launcher and an Apps & features entry;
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
4. **Open Data Studio** — click the database icon in the activity rail and press **Demo** to explore a ready-made four-database insurance workspace (no API key needed), or add your own CSV / SQLite source or warehouse. See the [tour below](#-data-studio).

> **Tip:** copy `.env.example` to `.env` and set `DEEPSEEK_API_KEY` to load it at startup. If the port is busy, run `python app.py --port 8080`.
>
> FFmpeg ships with `imageio-ffmpeg`, so there is nothing extra to install. **Node.js 22.x LTS** powers JavaScript / TypeScript notebook cells and Video Studio's HTML/CSS/GSAP scenes. For a source checkout, run `npm ci` before rendering HTML scenes and use an installed Chrome / Edge or `npx playwright install chromium`; Manim scenes are optional and covered in the [Video Studio guide](docs/video-studio.md).

---

## <img src="docs/assets/icons/grid.svg" width="24" height="24" alt=""> Capabilities

| Area | What you get |
| --- | --- |
| **Chat & agent** | Streaming answers with reasoning, multi-session history, edit a question and regenerate. History chats keep their full context, so follow-ups work after changing folder or mode; after each answer DeepSeek Flash picks up to three follow-ups from the latest conversation, artifacts and tool activity — click one to send, or use **Ask all** to send every suggestion together. |
| **Engineering loop** | Read/write/edit/delete files, grep, glob, lint, pytest, smoke tests, background commands and a terminal; automatic checkpoints before edits (switchable off in the Checkpoints panel) with one-click restore and multi-select deletion. |
| **Skills** | Manage reusable `SKILL.md` instruction packs in Settings: project `.kungfu/skills`, global `~/.kungfu/skills` and Claude-compatible folders. The agent gets a compact catalog and loads full instructions/resources on demand via `load_skill`, with per-skill enable/disable. Twenty built-in skills cover code review, release preparation, docs polish, demo recording, cover composition, clarifying questions, live CUA verification, evidence-graded dossier pages, Windows PowerShell pitfalls and more; `csdn-release-article` drafts Chinese CSDN release posts, `cua-live-verification` guides real-window end-to-end checks, and `考据型资料页制作` guides evidence grading, verifiable citations and offline single-file HTML dossiers. `汉字视频制作` (v1.23.1) is not a built-in: on first install the Windows installer seeds it as a user-owned local skill under `%USERPROFILE%\.kungfu\skills\汉字视频制作` (existing copies are kept and stay editable; a project copy under `.kungfu/skills/汉字视频制作` still takes precedence). See the [skills guide](docs/skills.md). |
| **System prompts** | Tune the instructions behind every AI mode in **Settings → System prompts**: chat, Agent, both Plan variants, history summarization, dictation polish and skill drafting, each with separate English and Chinese text. Compare a draft with the built-in original, pause a custom version without deleting it, restore the original, recover earlier saves from revision history, save named profiles, and back up or share everything with JSON export/import. Custom text lives in `.system-prompts.json` and applies from the next model request. |
| **Visual verification** | `visual_test` launches the app and drives it in a real browser — scrolling whole pages, opening menu/tab/dialog triggers (opening controls only; destructive-looking ones are skipped) and running scripted steps — reports load and response timings plus console/network errors, and has a vision model review every screenshot; the test window is shown live, closes automatically, and screenshots stay in the chat. |
| **Computer Use (CUA)** | Native `computer_use` lets DeepSeek Flash operate real desktop apps: list windows, screenshot, focus, click, drag, scroll, type and press keys, receiving a fresh screenshot after every action. Each app is approved separately per task and Plan mode has no CUA; screenshots stay in the conversation. See the [CUA guide](docs/computer-use.md). |
| **Voice input & ASR** | Record from the composer (~2 min per take); language detection, correction and polishing into a prompt that is **never sent automatically**, with one-click restore of the raw transcript; audio attachments are transcribed automatically. |
| **TTS & media** | Read any answer aloud (Stella / Tide) with cost confirmation for long text and per-answer caching. Agents use `speech_to_text` for audio/video (auto-split, up to 30 min, timestamped), `text_to_speech` for narration and `compose_media` for MP4s. |
| **Files & context** | Files API manager (upload, retrieve, delete, dedupe, expiry); right-click the Coding Studio tree to open or expand folders, reveal in Explorer, copy paths, rename, create files/folders, move to the Recycle Bin and refresh; the tree auto-refreshes on real workspace changes and badges files changed in the active conversation (New / Modified / Renamed, with ancestor folder counts and independent marks per conversation); drag-and-drop attachments and `#` workspace references; file paths in answers open code, Office, PDF, image and media viewers. |
| **Notebooks** | VS Code-style `.ipynb`: persistent kernel, streaming output, interrupt/restart and one-click AI fix for failed cells; Python, HTML, Markdown, SQL, Node.js, Bash, PowerShell, TypeScript, R, Julia, C/C++, Go, Rust, Java and more. |
| **Data & preview** | Highlighting for 60+ languages; CSV/TSV grids; SVG, PDF, Excel and Word preview; SQLite schema, data and relationship diagrams; file diffs. |
| **Data Studio** | A local analytics workspace behind the activity rail: SQL Editor, Data Manager, Pivot Table, Pivot Chart, Dashboard, Analysis and Automation, with a one-click insurance demo. See [Data Studio](#-data-studio). |
| **Video Studio** | The third activity-rail workspace is led by **Video Agent**: project-scoped multi-chat history, restore points, editable previous prompts with rewind/rerun, tool-step/token/readiness monitoring. **Right-click a project** to open, start a new chat, rename or move it to the recoverable local **Trash**. Four tabs — **Produce / Timeline / Cast & Audio / History** — plus a **synchronised audio preview** for Voice/Music/SFX, **one-click Chinese/English/bilingual subtitles** with cue-text/timing editing and a full style/safe-area editor, and **platform-ready delivery** for Bilibili, YouTube, TikTok, YouTube Shorts, Instagram Reels, Douyin, Xiaohongshu and WeChat Channels: 16:9 1080p plus genuine 1080×1920 native portrait Manim with framed H3, H.264/AAC, ≈-14 LUFS, covers, metadata, SRT/VTT and validation reports. The 120s 医 demo is complete with narration, H3 hook, bilingual captions, a new final export and eight delivery packages. See [Video Studio](docs/video-studio.md). |
| **Install & update** | Windows installer + tray launcher; checks Gitee Releases at startup and every 6 hours, then downloads, verifies SHA-256 and, when the manifest carries a signer thumbprint, the Authenticode signature, installs and reconnects in one click. |
| **Interface** | Chinese/English UI (including Data Studio), follow-system / light / dark themes, a 15-step guided tour with the full insurance demo and cross-database map, quick model switching, and a status bar with live API state, balance and cost. |

### Screens

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/assets/feature-auto-en.jpg" alt="Auto planning and phase execution"><br/><sub><b>Auto routing</b> — Pro plans phases; Flash / Pro execute them</sub></td>
    <td width="50%" align="center"><img src="docs/assets/feature-followup-en.jpg" alt="Follow-up suggestions after an answer"><br/><sub><b>Follow-up suggestions</b> — next questions based on the latest result; click to send</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-voice-en.jpg" alt="Voice input and prompt polishing"><br/><sub><b>Voice input</b> — record, transcribe and polish a prompt; review before sending</sub></td>
    <td align="center"><img src="docs/assets/feature-media-en.jpg" alt="TTS narration and audio preview"><br/><sub><b>Voice & media</b> — narration, music and MP4 output previewed in chat</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-notebook-en.jpg" alt="Notebook running an HTML game"><br/><sub><b>Notebooks</b> — persistent kernel, live output, HTML/Markdown rendering</sub></td>
    <td align="center"><img src="docs/assets/feature-asr-en.jpg" alt="Agent transcribing an audio file"><br/><sub><b>Agent transcription</b> — <code>speech_to_text</code> extracts audio content with timestamps</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/feature-pdf.jpg" alt="PDF and Office preview"><br/><sub><b>Deliverable preview</b> — PDF, Office, images and media open in the editor</sub></td>
    <td align="center"><img src="docs/assets/tour-en.png" alt="Guided tour with spotlight and progress"><br/><sub><b>Guided tour</b> — spotlight steps, including the demo relationship map; opt out or replay from Help</sub></td>
  </tr>
  <tr>
    <td colspan="2" align="center"><img src="docs/assets/system-prompts-en.png" alt="System prompts manager in Settings"><br/><sub><b>System prompts</b> — edit, compare, pause and restore prompts in English or Chinese, with profiles and revision history</sub></td>
  </tr>
</table>

<sub>The voice input capture shows an illustrative state; the others come from real runs or local artifact previews.</sub>

---

## <img src="docs/assets/icons/chart.svg" width="24" height="24" alt=""> Data Studio

> Click the database icon in the activity rail for a **local analytics workspace**: query, pivot, chart, build dashboards, write reports and schedule automations over SQLite, CSV / JSON / XLSX files or an optional warehouse connector. Your data stays on your machine — the AI copilot only sees the schema, a small row sample and aggregates.

<div align="center">
  <img src="docs/assets/studio-tour-en.gif" alt="Data Studio screen recording: a tour of SQL Editor, Data Manager, Pivot Table, Pivot Chart, Dashboard, Analysis and Automation on the insurance demo" width="900" />
  <br/>
  <sub>Real screen recording of the built-in insurance demo — all seven tabs in about 90 seconds. <a href="docs/assets/studio-tour-en.mp4">Download the MP4 (5 MB)</a>.</sub>
</div>

### Seven tabs, one workspace

| Tab | What you do | Highlights |
| --- | --- | --- |
| **SQL Editor** | Write and run read-only queries | Schema-aware autocomplete, run a statement or selection, history, CSV export, automatic visual, AI generate / fix / explain |
| **Data Manager** | Browse every source like a database tool | Table tree, type-aware per-column filters (AND / OR), schema and keys, cross-database relationship map with crow's-foot cardinality (1:1, 1:N, N:1, N:M), filtered view → SQL |
| **Pivot Table** | Slice data the Excel way | Rows, columns, measures and filters; sum / average / count / distinct / min / max; heatmap, totals, AI build |
| **Pivot Chart** | Turn a pivot into a picture | 20 chart types, linked to a pivot or driven by their own query; crosshair tooltips, drag-to-zoom, PNG / SVG export |
| **Dashboard** | Compose KPIs, charts, pivots and notes | 12 / 16 / 24-column or freeform canvas, drag and resize, undo / redo, presentation mode, HTML / PDF export |
| **Analysis** | Write the report | Goal → section plan → AI drafting, Markdown editing, reusable templates, attached exhibits, export |
| **Automation** | Schedule recurring work | Natural-language runbooks: refresh, create assets, export and notify, with run history |

<table>
  <tr>
    <td width="50%" align="center"><img src="docs/assets/studio-sql-en.jpg" alt="SQL Editor with results"><br/><sub><b>SQL Editor</b> — schema-aware, read-only queries with results, visuals and AI help</sub></td>
    <td width="50%" align="center"><img src="docs/assets/studio-data-en.jpg" alt="Data Manager table browser"><br/><sub><b>Data Manager</b> — browse any table, filter by column, inspect schema and keys</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/studio-relations-en.jpg" alt="Cross-database relationship map with cardinality"><br/><sub><b>Relationship map</b> — declared and inferred links with crow's-foot cardinality across four databases</sub></td>
    <td align="center"><img src="docs/assets/studio-pivot-en.jpg" alt="Pivot table with heatmap"><br/><sub><b>Pivot Table</b> — drag fields into rows, columns and measures, with heatmap and totals</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/studio-chart-en.jpg" alt="Pivot chart as a treemap"><br/><sub><b>Pivot Chart</b> — 20 chart types, here a treemap of premium by product</sub></td>
    <td align="center"><img src="docs/assets/studio-dashboard-en.jpg" alt="Executive dashboard with KPIs and charts"><br/><sub><b>Dashboard</b> — KPI cards, charts and pivots on a resizable canvas</sub></td>
  </tr>
  <tr>
    <td align="center"><img src="docs/assets/studio-analysis-en.jpg" alt="AI-assisted analysis report"><br/><sub><b>Analysis</b> — section-by-section report with an outline you can edit and export</sub></td>
    <td align="center"><img src="docs/assets/studio-automation-en.jpg" alt="Automation runbook"><br/><sub><b>Automation</b> — a monthly runbook that refreshes, exports and notifies</sub></td>
  </tr>
</table>

### Try it in 30 seconds

1. Open Data Studio and click **Demo** — it loads four linked SQLite databases (12 tables, 18 key links plus a product × channel many-to-many bridge), seven queries, three pivots, five charts, an executive dashboard, a six-section report and a monthly automation. No API key is needed to explore; only the AI actions use your DeepSeek key.
2. Walk through the tabs left to right, or open **Data Manager → Relationships** and use the cardinality bar to read links as one-to-one, one-to-many, many-to-one or many-to-many; the swap control flips the reading direction, and selecting the `N:M` pill opens its junction-table details.
3. Press **Exit demo** to return to your real workspace — the demo workspace is held in memory and never saved.

To use your own data, choose **Add data source** and pick a file or connector. Optional connectors (SQL Server, Oracle, Access, Trino, PostgreSQL, MySQL, Parquet) install with `pip install -r requirements-data.txt`. Full details — connectors, filters, the dashboard canvas, chart types, privacy and shortcuts — are in the [Data Studio guide](docs/data-studio.md).

---

## <img src="docs/assets/icons/cpu.svg" width="24" height="24" alt=""> Models & permissions

| Model | Best for | Vision / documents | Context |
| --- | --- | --- | --- |
| `DeepSeek Flash` | Everyday coding, fast iteration, file/search tools, Computer Use (CUA) | Native images, documents & CUA | 1M |
| `DeepSeek V4 Pro` | Complex reasoning, architecture, hard bugs | Via OCR | 1M |
| `Auto` | Balancing quality, cost and speed | Pro plans; media and CUA go to Flash | 1M |

| Mode | Behavior |
| --- | --- |
| `Plan` | Read-only exploration and planning; no writes or commands |
| `Ask` | Asks before writing, editing, deleting or running commands (default) |
| `Agent` | File and command tools approve automatically; desktop app access still asks per task — use only in folders you trust |

**DeepSeek Flash** is the default model, with **thinking mode** on and the thinking level at **Max** by default (`low / high / max` are selectable in Settings). Token usage sums every completed model call's provider-reported input (uncached + cache hit) plus output. Cost estimates price cache-hit input, cache-miss input and output separately at the Beijing-time period in which each call completed, and the session ledger also includes TTS, ASR, OCR and web search/fetch usage; hover over the cost to see the detailed breakdown. Output speed is **Σ output tokens ÷ Σ decode time (first token → call finish)**, excluding tool execution and waits — the same accounted definitions DSH uses. ASR, TTS, Files API and OCR use DeepSeek tool APIs and are estimated separately from model calls. Data Studio's copilot uses the same key and model settings.

**Computer Use (CUA)** uses DeepSeek V4.1-Flash-1214 or newer through the `deepseek-flash` model ID. Desktop phases run only on vision-capable Flash; Pro has no native vision, and Auto never escalates a CUA step to Pro. Windows 11 x64 works natively; macOS 14+ needs `pyautogui` plus Accessibility/Screen Recording permissions; Linux needs X11 with `wmctrl` / `xdotool`. Review the app name and approve it in the dialog before use; see the [CUA guide](docs/computer-use.md).

---

## <img src="docs/assets/icons/blocks.svg" width="24" height="24" alt=""> Architecture

<p align="center">
  <img src="docs/assets/architecture-en.svg" width="100%" alt="Kung Fu Whale architecture: browser UI, local Python backend, local data and the DeepSeek cloud" />
  <br/>
  <sub>The browser connects to the local backend over HTTP + SSE; model and tool APIs are called over HTTPS on demand.</sub>
</p>

- **Agent loop**: model → tools → results → model; SSE streams reasoning, tool calls, phase progress, screenshots and media artifacts.
- **Tools run locally**: files, shell, lint, tests, SQLite, OCR, visual tests and Computer Use (CUA); commands run only inside the working folder, and CUA only touches desktop apps the user has approved.
- **Data Studio engine**: sources, read-only SQL (server-enforced), the cross-database catalogue and structured AI output live in `studio_*.py`; the AI receives only schema, small samples and aggregates.
- **Build-free frontend**: `index.html` hosts chat, editor, terminal, notebooks, database, voice and settings. Data Studio loads as `studio.js` / `studio.css` assets, with `studio_i18n.js` / `studio_zh.js` providing its Chinese UI layer.

<details>
<summary><b>Project layout</b></summary>

```text
kungfu-whale/
├── app.py                  # entry point, port management
├── server.py               # HTTP routes, SSE, files/terminal/notebook/voice/media services
├── agent.py                # agent loop, tool dispatch, permissions, Auto routing
├── skills.py               # local skill discovery, catalog, load_skill and enable state
├── builtin_skills.py       # built-in default skills (skill-creator + web/app programming set)
├── local_skills/           # installer-seeded local skill sources (汉字视频制作 → ~/.kungfu/skills)
├── system_prompts.py       # editable prompt overrides, revision snapshots and named profiles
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
├── studio_catalog.py       # data catalogue, row counts, cardinality and cross-database inference
├── studio_ai.py            # Data Studio prompts, structured AI output and validation
├── studio_demo.py          # insurance demo datasets + seeded workspace generator
├── studio.css / studio.js  # build-free Data Studio frontend
├── studio_charts.js        # Data Studio SVG chart engine (20 chart types, zoom, export)
├── studio_i18n.js / studio_zh.js  # Data Studio Chinese i18n runtime + dictionary
├── index.html              # single-page frontend
├── tools/                  # file, shell, db, lint, test, web, OCR, vision, CUA, ASR, TTS, media tools
├── installer/              # Windows installer and tray launcher (C#)
├── tests/                  # test suite (offline)
└── docs/                   # README assets, Data Studio / skills guides and release notes
```

</details>

---

## <img src="docs/assets/icons/check.svg" width="24" height="24" alt=""> Testing & development

```bash
python -m pip install pytest
python -m pytest            # 413 tests, no API key or network needed
```

Tests cover agent safety boundaries, Auto routing, Computer Use (CUA) and per-app consent, connection checks, session context, notebooks, local skills, editable system prompts, TTS, ASR, Files API, media composition, visual tests, the Data Studio source engine and catalogue, and updates. The project stays framework-free: mostly standard library plus a few packages from `requirements.txt` and bundled FFmpeg on the backend, with no build step on the frontend.

**Optional Data Studio connectors** (SQL Server / Oracle / Access / Trino / PostgreSQL / MySQL / Parquet) are not installed by default. Install them with `pip install -r requirements-data.txt`; the app detects missing drivers and shows the relevant setup guidance.

---

## <img src="docs/assets/icons/lock.svg" width="24" height="24" alt=""> Privacy & security

- **API key**: keys entered in the app stay in memory; you can also keep one in the local `.env` (ignored by `.gitignore`).
- **Folder boundary**: file tools accept only paths inside the working folder; `Plan` is fully read-only and `Ask` confirms important steps.
- **Checkpoints**: automatic snapshots before edits are on by default and stored in the working folder's own `.checkpoints/` directory. The **Auto-save** switch in the Checkpoints panel turns automatic snapshots off (the choice persists in `.memory.json`), while **+** still creates manual snapshots; restore them from the bottom-left. Back up important files before using `Agent` mode.
- **System prompts**: customizations, revision history and saved profiles stay in the local `.system-prompts.json` file and are included only in JSON exports you make yourself.
- **Data Studio**: source data stays local; SQL is read-only and re-validated on the server; database passwords live in browser memory for the session; the AI sees only the schema, a small row sample and aggregates.
- **What goes to DeepSeek**: prompts and attachments, recordings and TTS text, visual-test and Computer Use screenshots, and files uploaded via the Files API; temporary audio is deleted after each request.
- **Computer Use (CUA)**: each desktop app needs approval per task and denials are remembered. CUA screenshots are sent to the model in tool results and saved locally under `.kungfu/cua/`. Check the app name and window before approving, and follow the confirmation and secret-handling rules in the [CUA guide](docs/computer-use.md).

No telemetry, no analytics. Full details in [PRIVACY.md](PRIVACY.md).

---

## <img src="docs/assets/icons/help.svg" width="24" height="24" alt=""> Troubleshooting

| Problem | Fix |
| --- | --- |
| Wrong Python version | `py -3.12 -m venv .venv` (Windows) or `python3.12 -m venv .venv`, activate it, then install dependencies. |
| Startup or runtime dependency errors (for example `ModuleNotFoundError: requests` or `'tokenizers.Tokenizer' object has no attribute 'encode'`) | Python packages are incomplete, incompatible, or from an older installer. Re-run the newest installer and choose **Upgrade / repair**, or run `pip install -r requirements.txt` (`tokenizers<1.0` is pinned). |
| Windows blocks the installer | Smart App Control blocks unsigned builds — run from source instead; see [installer/README.md](installer/README.md#troubleshooting). |
| Port conflict | `python app.py --port 8080`, or set `LLM_CHAT_PORT` in `.env`. |
| Microphone won't record | Allow microphone access and open the app via `http://127.0.0.1` or HTTPS. |
| Visual test fails | Make sure Chrome or Edge is installed. |
| Media composition fails | Re-run `pip install -r requirements.txt` (`imageio-ffmpeg` provides FFmpeg). |
| JS / TS notebook cells unavailable | Install **Node.js 22.x LTS** and make sure `node --version` works. |
| HTML/CSS/GSAP scenes unavailable | Install Node.js 22.x LTS; run `npm ci` in a source checkout; install Chrome / Edge or run `npx playwright install chromium`. The installer bundles GSAP and playwright-core. |
| Manim scenes unavailable | Run `pip install -r requirements-manim.txt` in the Python environment that runs KFW; formula-heavy scenes also need LaTeX and dvisvgm. See the [Video Studio guide](docs/video-studio.md). |
| Data Studio connector says a driver is missing | Run `pip install -r requirements-data.txt`; SQL Server and Access also need the matching 64-bit ODBC driver. |

---

## <img src="docs/assets/icons/branch.svg" width="24" height="24" alt=""> Contributing

1. Fork the repo and create a branch: `Feat_xxx` / `Fix_xxx` / `Docs_xxx`.
2. Make sure no keys, personal data or real account data enter version control.
3. Run `python -m pytest` and follow the existing code style.
4. Open a pull request explaining what changed, why, and how you verified it.

**Code signing**: Published builds are not code-signed; the installer and tray launcher are **unsigned**. Current status, build provenance and the release process are described in [CODE_SIGNING.md](CODE_SIGNING.md).

## <img src="docs/assets/icons/file.svg" width="24" height="24" alt=""> License

[Apache License 2.0](LICENSE). Copyright **Zhiheng Deng (邓之恒)**; see [NOTICE](NOTICE).

> **Disclaimer:** you supply your own DeepSeek API key, and every API call is billed. Keep your key private and never commit it to a public repository. Before using full-auto Agent mode, make sure the working folder is safe to modify and back up important files.
