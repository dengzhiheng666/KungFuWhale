# Changelog

All notable changes to **Kung Fu Whale (武鲸)** are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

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

[0.3.0]: https://gitee.com/zhihengdeng/kungfu-whale/compare/v0.2.0...v0.3.0
[0.2.0]: https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v0.2.0
