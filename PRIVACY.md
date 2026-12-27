# Privacy Policy — Kung Fu Whale

**Effective date:** 2026-12-27

Kung Fu Whale (武鲸) is a local-first desktop AI coding assistant. This policy describes how the
application handles data. It is provided by the Kung Fu Whale project maintainers.

## 1. Local-first operation

- The application starts a local HTTP service on `127.0.0.1`; it is not a public server.
- Settings, sessions, chat history and logs are stored on the user's computer — in the
  installation folder, or in the source checkout when run with `python app.py`. Checkpoint
  snapshots are stored inside each working folder's own `.checkpoints/` directory.
- The application does not include analytics, advertising, telemetry, or background uploads of
  project files.

## 2. Data you provide

- **DeepSeek API key** — stored in the local `.env` file or for the current process only, depending
  on how it is entered. It is never written to the source repository.
- **Prompts, code, attachments and workspace files** — processed locally and sent to the configured
  AI provider only when you invoke an AI feature.
- **Optional API keys or provider settings** — stored locally.

## 3. Third-party services

When you use the corresponding features, relevant content may be transmitted to:

- **DeepSeek API** — chat, reasoning, vision/OCR (including `visual_test` and Computer Use
  screenshots), file, speech-to-text and text-to-speech requests. Computer Use also sends the
  action context (such as a clicked coordinate or text typed) needed to continue the task. Data
  Studio's copilot sends the selected source schema, a small sample of rows and the prompt — not
  the full result set.
- **Search, media, voice or file services configured by the user** — only when those tools are used.

Those services process data under their own privacy policies. Do not submit confidential data to a
third-party service unless you are permitted to do so. Users are responsible for their API accounts
and provider terms.

## 4. Update checks

The application checks the public Gitee Releases API for new versions at startup and periodically.
Those requests include ordinary network metadata such as your IP address and user agent, but no
project contents or chat history.

## 5. Local data and retention

Depending on the features used, the installation folder may contain:

- `.env` — optional API keys and local settings
- `.sessions/` — agent run state
- `.memory.json` — remembered working folder and the auto-checkpoint switch
- `.chat-history.json` — local chat-history backup
- `.system-prompts.json` — custom system prompts, revision history and saved prompt profiles
- `.command_runs/` — saved command, test, lint and package-install transcripts for the command-run cards
- `.kungfu-studio/` — Data Studio workspace (`studio.json`), exports, uploads and demo databases
- `.kungfu/skills/`, `~/.kungfu/skills/` and `~/.kungfu/skills.json` — local skills and their
  enable/disable state
- `.visual_tests/` — screenshots and logs produced by visual tests
- `<working folder>/.kungfu/cua/` — screenshots captured by Computer Use sessions
- `<working folder>/.checkpoints/` — that workspace's checkpoint snapshots and index
- `logs/` — launcher and server logs
- `.app.pid`, `shutdown.token` — local process control files

The browser's local storage for `http://127.0.0.1:<port>` also holds UI preferences (language,
theme, layout, voice settings) and a copy of the chat history. Clearing site data removes the
browser copy, not the local server's `.chat-history.json` backup; the app can restore history
from that backup.

Data remains until you delete it. The uninstaller offers to keep or remove user data, and the
interactive uninstall keeps it by default. Chat history and session data can also be deleted from
the application.

## 6. System changes

The Windows installer creates the installation folder, desktop/Start Menu shortcuts, an uninstall
registry entry and an ACL granting the installing user write access to the app's data files. It
does not install services, drivers or browser extensions.

## 7. Security

The local service binds to loopback only and uses a per-process shutdown token. State-changing
requests from a different origin are rejected, and JSON endpoints require a JSON content type.
Computer Use requires approval for each application in every task before the application can be
screenshotted or driven. It stops without capturing when focus moves to a different application,
and it brings the approved app to the foreground before sending input. No security measure is
absolute; keep your API keys private, use a trusted network, and review commands and application
access before running them in Agent mode.

## 8. Children

The application is a developer tool and is not directed to children under 13.

## 9. Changes

This policy may be updated with the application. The current version is kept in the repository and
linked from the project README.

## 10. Contact

Privacy questions can be raised through the project's GitHub or Gitee issue tracker:

- https://github.com/dengzhiheng666/KungFuWhale/issues
- https://gitee.com/zhihengdeng/kungfu-whale/issues
