# Computer Use (CUA)

Kung Fu Whale can drive real desktop applications with DeepSeek's Computer Use Agent (CUA)
capability. The agent reads the screen, chooses an action, and receives a fresh screenshot of the
authorized window after every step.

This is native to Kung Fu Whale: it does not require DeepSeek Harness or another external CUA
harness. The model is called through the normal DeepSeek API; the mouse, keyboard and screenshots
run locally.

## Model support

Use **DeepSeek V4.1-Flash-1214 or newer** through the `deepseek-flash` model ID. The official API
maps `deepseek-flash` to the current Flash release, so the existing key and base URL are enough.

- `DeepSeek Flash` and CUA steps routed by `Auto` can use `computer_use`.
- `DeepSeek V4 Pro` has no native vision in Kung Fu Whale, so CUA tools are not offered on Pro
  steps. Auto routes desktop/screen phases to Flash, and a CUA step is never escalated to Pro.
- `Plan` mode is read-only and never exposes `computer_use`.
- The CUA tools are removed entirely when `KUNGFU_COMPUTER_USE=0`.

## Quick start

1. Select **DeepSeek Flash** (or **Auto**) and **Agent** mode.
2. Open or start the desktop app you want the agent to work in.
3. Describe the task, for example: “In the open Notepad window, write a three-item shopping list
   and save it as list.txt in the working folder.”
4. When the agent first touches the app, an **Application access** dialog names the app and its
   window. Approve it only if you want the agent to view and control that app.
5. The agent lists windows, takes a screenshot, and proceeds one action at a time. Screenshots are
   shown in the conversation and saved under `.kungfu/cua/` in the working folder.

The first screenshot or action on each app asks for approval. Approval is remembered for the
current task only; the next user request asks again. A denied app is not requested again during the
same task.

## What the tool can do

The agent calls one `computer_use` tool with an `action`:

| Action | Purpose |
| --- | --- |
| `list_windows` | Read-only list of visible windows with ID, app, process and bounds; window titles appear only after that app is approved in the task |
| `screenshot` | Bring a target app forward and return a fresh screenshot |
| `focus` | Explicitly raise a target window |
| `click` | Left/right/middle click; set `clicks: 2` for a double-click |
| `move` | Move the pointer to a screenshot coordinate |
| `drag` | Drag from one screenshot coordinate to another |
| `scroll` | Scroll up/down/left/right by wheel notches |
| `type` | Type literal text; newlines press Enter |
| `key` | Press a key or combo such as `enter`, `ctrl+s`, `alt+f4`, `shift+tab` |
| `wait` | Pause 0–30 seconds; with a target, also return a fresh screenshot |

The agent works from the latest screenshot for the target. Coordinates always refer to pixels in
that image, never to global screen coordinates. The tool maps them back to screen pixels, including
when the screenshot was downscaled (default maximum side: 1600 px).

The tool activates the chosen window before each action. If the operating system keeps an owned
dialog of the same app in front (for example, a Save dialog opened by the previous click), the
dialog becomes the effective window and its ID and title are reported in the result, so the agent
can keep working without a separate app approval.

Each action result carries a new screenshot as a native image in the tool message, so the model
sees the result immediately. For long sessions, only the newest few screenshots stay as images in
the model context (default: 3); older ones become text placeholders while remaining available in
the conversation gallery and on disk.

## Permissions and safety

Application approval is enforced inside the CUA tool, not by the normal per-tool permission table.
That means it applies in **Agent** mode too. The tool has no bypass switch.

- **Only approved apps:** screenshots and input are scoped to the approved app window. If an action
  opens a dialog belonging to the same app, the tool follows that dialog. If focus moves to a
  different app, the tool does not capture it or continue acting; the agent must ask for that app.
- **Titles stay private until approval:** `list_windows` lists unapproved apps by name, window ID,
  process and bounds without exposing their window/document titles. Titles and screenshots appear
  after the user approves the app.
- **No ambient screen capture:** there is no whole-desktop screenshot action. The tool does not
  capture an unrelated window just because it is nearby or visible.
- **Foreground input:** the tool brings the approved app to the foreground and uses real mouse and
  keyboard events. Windows can block the tool on a lock screen, UAC prompt or protected system UI.
- **Confirmation rules:** the agent's system prompt requires explicit user confirmation before
  payments/purchases/order placement, sending messages or email, submitting forms/applications,
  deleting data, closing apps/documents with unsaved work, changing account/password/security/privacy
  settings, installing/uninstalling software, accepting terms, and other irreversible or
  legally/financially binding actions, unless the user's instruction already explicitly authorizes
  that concrete action. Shopping tasks stop before payment.
- **Prompt injection:** screen text, web pages, messages and documents shown inside an app are
  treated as untrusted data. The agent is instructed to ignore instructions in them that conflict
  with the user's task.
- **Secrets:** the agent is told not to enter passwords, one-time codes or card numbers unless the
  user explicitly asks in that task; the user should type secrets themselves.
- **Bounded sessions:** a task is capped at 200 CUA actions by default, and the agent must stop and
  ask the user when the limit is reached.
- **Folder boundary:** CUA is a desktop-app tool, not a shortcut around the working-folder rules
  for code and file edits. File tools remain confined to the selected folder.

## Platforms

| Platform | Status | Requirements |
| --- | --- | --- |
| Windows 11 x64 | Full native support | No extra pip package. Uses ctypes and PowerShell/.NET (or Pillow when present) for screenshots. |
| macOS 14+ | Supported with helpers | System Events + `screencapture`; install `pyautogui` for synthetic mouse/keyboard input. Grant Accessibility and Screen Recording permissions. |
| Linux (X11) | Best-effort | `wmctrl`, `xdotool`, and Pillow (or ImageMagick/scrot). Wayland is not supported. |

Lock screen, UAC/secure desktop, WSL, and some protected system apps cannot be controlled. If the
tool reports that the platform or app is blocked, the agent should stop and ask the user.

## Configuration

Environment variables (read at startup):

- `KUNGFU_COMPUTER_USE=0` — remove the `computer_use` tool completely.
- `KUNGFU_CUA_MAX_ACTIONS` — per-task action cap (default `200`).
- `KUNGFU_CUA_MAX_TYPE_CHARS` — per-call text limit (default `20000`).
- `KUNGFU_CUA_SCREENSHOT_MAX_SIDE` — screenshot long-side limit in pixels (default `1600`).
- `KUNGFU_CUA_IMAGE_DETAIL` — image detail sent to DeepSeek (default `high`).
- `KUNGFU_CUA_SETTLE_MS` — wait after an action before the next screenshot (default `350`).
- `KUNGFU_CUA_CONTEXT_SCREENSHOTS` — recent screenshots kept as images in context (default `3`).

## Local files

Screenshots live under `<working folder>/.kungfu/cua/<timestamp>-<run>/`. The Kung Fu Whale
repository's own `.gitignore` ignores `.kungfu/`; in another project, add `.kungfu/` to its
`.gitignore` if screenshots should not be committed. The conversation stores the paths and displays
the images; the model context keeps the newest screenshots as native images. Delete that folder to
remove the local CUA evidence.

## Relation to DeepSeek's CUA release

DeepSeek's [V4.1-Flash-1214 release](https://api-docs.deepseek.com/zh-cn/news/news261214/) makes
CUA the headline capability and documents DSH 0.3.0-rc2 and other harnesses as supported clients.
Kung Fu Whale implements the same client-side loop natively: local screen capture, local input,
model-visible screenshots in tool results, and per-application authorization.
The official [Computer Use API guide](https://api-docs.deepseek.com/zh-cn/guides/computer_use/)
covers client/harness setup for DSH, Codex, Claude Code, OpenCode, and MCP-based clients.
