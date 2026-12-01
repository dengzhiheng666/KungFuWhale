# Changelog

All notable changes to **Kung Fu Whale (武鲸)** are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Documentation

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
- Added the privacy policy, code-signing policy, and GitHub Actions installer build documentation.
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
  release-notes dialog, download progress, SHA-256 + Authenticode verification, silent install and
  automatic page reconnect.
- **Upgrade / repair and uninstall maintenance screen** when the setup executable is run again on an
  installed machine; uninstall keeps user data by default.
- **Release tooling** — signed installer builds with metadata, `latest.json` manifest generation,
  Gitee release/asset publishing and checksum assets.
- **Installer validation** — end-to-end smoke test, Unicode shortcut support for redirected desktops,
  uninstall-target safety checks and engine-level venv/cleanup probes.

### Changed

- Version reporting is now sourced from `pyproject.toml` and exposed through `/api/version`.
- The web app adds Settings → About with update checks and links to Gitee release notes.
- Silent installer mode supports `/launch /noopen` for in-app updates that reconnect the current tab.

### Security

- Update installers are downloaded only over HTTPS from `gitee.com`, checked against the manifest
  SHA-256, and verified against the release certificate thumbprint before execution.
- Update POST endpoints enforce same-origin requests; shutdown remains token-protected.

### Notes

- Windows 11 Smart App Control blocks unsigned installers. Production releases must be signed with a
  trusted code-signing certificate; unsigned local builds are for development/testing only.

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

[Unreleased]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.6...HEAD
[0.4.6]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.5...v0.4.6
[0.4.5]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.4...v0.4.5
[0.4.4]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.3...v0.4.4
[0.4.3]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.2...v0.4.3
[0.4.2]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.1...v0.4.2
[0.4.1]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.4.0...v0.4.1
[0.4.0]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.3.0...v0.4.0
[0.3.0]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.2.0...v0.3.0
[0.2.0]: https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v0.2.0
