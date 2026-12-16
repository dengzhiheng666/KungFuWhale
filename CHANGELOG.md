# Changelog

All notable changes to **Kung Fu Whale (武鲸)** are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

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

[Unreleased]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.7.0...HEAD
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
