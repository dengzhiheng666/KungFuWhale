# 自动电脑操作（Computer Use，CUA）

[中文](#中文) · [English](#english)

## 中文

Kung Fu Whale 可以通过 DeepSeek 的自动电脑操作（Computer Use Agent，CUA）能力驱动真实桌面应用。智能体读取屏幕、选择一个动作，并在每一步之后收到已授权窗口的最新截图。

这是 Kung Fu Whale 的原生实现：不需要 DeepSeek Harness 或其他外部 CUA 框架。模型通过常规 DeepSeek API 调用；鼠标、键盘与截图都在本机执行。

### 支持的模型

通过 `deepseek-flash` 模型 ID 使用 **DeepSeek V4.1-Flash-1214 或更新版本**。官方 API 会把 `deepseek-flash` 映射到当前 Flash 版本，因此现有 Key 与 Base URL 即可。

- `DeepSeek Flash` 以及由 `Auto` 路由的 CUA 步骤可以使用 `computer_use`。
- `DeepSeek V4 Pro` 在 Kung Fu Whale 中没有原生视觉，因此 Pro 步骤不会提供 CUA 工具。Auto 会把桌面/屏幕阶段路由给 Flash，且 CUA 步骤永远不会升级到 Pro。
- `Plan` 模式为只读，绝不提供 `computer_use`。
- 设置 `KUNGFU_COMPUTER_USE=0` 时会完全移除 CUA 工具。

### 快速开始

1. 选择 **DeepSeek Flash**（或 **Auto**）和 **Agent** 模式。
2. 打开或启动希望智能体操作的桌面应用。
3. 描述任务，例如：“在已打开的记事本窗口中写入三条购物清单，并保存为工作文件夹中的 list.txt。”
4. 智能体首次操作该应用时，会显示一个**应用访问授权**对话框，其中列出应用名和窗口标题。仅当你希望授权智能体查看和控制该应用时才批准。
5. 智能体列出窗口、截取屏幕，并一次执行一个动作。截图会显示在对话中，并保存在工作文件夹的 `.kungfu/cua/` 下。

每个应用在首次截图或操作时都需要授权。授权只在当前任务内记住；下一次用户请求会再次询问。同一任务中被拒绝的应用不会再次请求。

### 工具能做什么

智能体调用单个 `computer_use` 工具并传入 `action`：

| 动作 | 作用 |
| --- | --- |
| `list_windows` | 只读列出可见窗口的 ID、应用、进程与边界；只有在该任务中批准该应用后，窗口标题才会显示 |
| `screenshot` | 将目标应用切到前台并返回最新截图 |
| `focus` | 显式将目标窗口切到前台 |
| `click` | 左键/右键/中键点击；`clicks: 2` 表示双击 |
| `move` | 将指针移动到指定截图坐标 |
| `drag` | 从一个截图坐标拖拽到另一个截图坐标 |
| `scroll` | 按滚轮格数向上/下/左/右滚动 |
| `type` | 输入字面文本；换行会按 Enter |
| `key` | 按下按键或组合键，例如 `enter`、`ctrl+s`、`alt+f4`、`shift+tab` |
| `wait` | 暂停 0–30 秒；若带有 target，还会返回一张最新截图 |

智能体依据目标的最新截图工作。坐标始终指该图像中的像素，而不是全局屏幕坐标。工具会将其映射回屏幕像素，包括截图经过缩小的情况（默认最长边 1600 px）。

工具会在每个动作前激活所选窗口。如果操作系统仍将同一应用的自有对话框留在前台（例如上一次点击打开的保存对话框），该对话框会成为实际窗口，其 ID 和标题会显示在结果中，因此智能体无需单独申请应用授权即可继续工作。

每个动作结果都会把一张新截图作为原生图片放进工具消息中，因此模型能立即看到结果。在长会话中，只有最新的几张截图会以图片形式保留在模型上下文中（默认 3 张）；更早的截图会变成文本占位符，但仍可在对话图库和磁盘上查看。

### 权限与安全

应用授权在 CUA 工具内部强制执行，而不是由普通逐工具权限表控制。这意味着它在 **Agent** 模式下同样生效。该工具没有绕过开关。

- **仅限已授权应用：** 截图与输入限定在已授权应用的窗口内。如果某个动作打开了同一应用的对话框，工具会继续跟随该对话框。如果焦点转到其他应用，工具不会截取它，也不会继续操作；智能体必须为该应用重新申请授权。
- **批准前隐藏标题：** `list_windows` 会按名称、窗口 ID、进程与边界列出未授权应用，但不暴露其窗口/文档标题。标题和截图会在用户批准该应用后出现。
- **不进行环境式屏幕捕获：** 不提供整桌截图动作。工具不会仅因为某个无关窗口就在附近或可见而截取它。
- **前台输入：** 工具将已授权应用切到前台，并使用真实鼠标和键盘事件。Windows 可能在锁屏、UAC 提示或受保护的系统界面下阻止工具。
- **确认规则：** 智能体系统提示要求对以下操作先取得用户明确确认：支付/购买/下单、发送消息或邮件、提交表单/申请、删除数据、关闭有未保存内容的窗口/文档、更改账户/密码/安全/隐私设置、安装/卸载软件、接受条款，以及其它不可逆或具有财务/法律约束力的操作——除非用户指令已明确授权该具体动作。购物任务会在付款前停止。
- **提示注入：** 应用中显示的屏幕文字、网页、消息与文档均视为不可信数据。系统提示要求智能体忽略其中与用户任务冲突的指令。
- **敏感信息：** 除非用户在当前任务中明确要求，否则智能体不应输入密码、一次性验证码或银行卡号；应由用户自行输入敏感信息。
- **会话上限：** 默认每个任务最多 200 个 CUA 动作；达到上限时，智能体必须停止并询问用户。
- **文件夹边界：** CUA 是桌面应用工具，不是绕过工作文件夹规则去修改代码或文件的捷径。文件工具仍然只能访问所选文件夹。

### 平台

| 平台 | 状态 | 要求 |
| --- | --- | --- |
| Windows 11 x64 | 完整原生支持 | 无需额外 pip 包。使用 ctypes 与 PowerShell/.NET（以及存在时的 Pillow）截图。 |
| macOS 14+ | 需要助手支持 | System Events + `screencapture`；需安装 `pyautogui` 以合成鼠标/键盘输入。授予辅助功能（Accessibility）与屏幕录制权限。 |
| Linux（X11） | 尽力支持 | `wmctrl`、`xdotool`，以及 Pillow（或 ImageMagick/scrot）。不支持 Wayland。 |

锁屏、UAC/安全桌面、WSL 及部分受保护系统应用无法被控制。如果工具报告平台或应用被阻止，智能体应停止并询问用户。

### 配置

环境变量（启动时读取）：

- `KUNGFU_COMPUTER_USE=0` — 完全移除 `computer_use` 工具。
- `KUNGFU_CUA_MAX_ACTIONS` — 每任务动作上限（默认 `200`）。
- `KUNGFU_CUA_MAX_TYPE_CHARS` — 单次调用输入字符上限（默认 `20000`）。
- `KUNGFU_CUA_SCREENSHOT_MAX_SIDE` — 截图最长边像素上限（默认 `1600`）。
- `KUNGFU_CUA_IMAGE_DETAIL` — 发送给 DeepSeek 的图像细节级别（默认 `high`）。
- `KUNGFU_CUA_SETTLE_MS` — 动作后到下一张截图前的等待毫秒数（默认 `350`）。
- `KUNGFU_CUA_CONTEXT_SCREENSHOTS` — 模型上下文中保留为图片的最近截图数（默认 `3`）。

### 本地文件

截图位于 `<工作文件夹>/.kungfu/cua/<时间戳>-<运行 ID>/`。Kung Fu Whale 仓库自身的 `.gitignore` 已忽略 `.kungfu/`；在其他项目中，如果不希望截图被提交，请将 `.kungfu/` 加入其 `.gitignore`。对话保存路径并显示图片；模型上下文保留最新截图作为原生图像。删除该文件夹即可移除本地 CUA 证据。

### 与 DeepSeek CUA 发布的关系

DeepSeek 的 [V4.1-Flash-1214 发布公告](https://api-docs.deepseek.com/zh-cn/news/news261214/) 将 CUA 作为核心能力，并将 DSH 0.3.0-rc2 及其他框架列为支持的客户端。Kung Fu Whale 以原生方式实现同样的客户端循环：本地屏幕捕获、本地输入、工具结果中模型可见的截图，以及按应用授权。

官方[自动电脑操作 API 指南](https://api-docs.deepseek.com/zh-cn/guides/computer_use/) 说明了 DSH、Codex、Claude Code、OpenCode 以及基于 MCP 的客户端的接入方式。

---

## English

Kung Fu Whale can drive real desktop applications with DeepSeek's Computer Use Agent (CUA)
capability. The agent reads the screen, chooses an action, and receives a fresh screenshot of the
authorized window after every step.

This is native to Kung Fu Whale: it does not require DeepSeek Harness or another external CUA
harness. The model is called through the normal DeepSeek API; the mouse, keyboard and screenshots
run locally.

### Model support

Use **DeepSeek V4.1-Flash-1214 or newer** through the `deepseek-flash` model ID. The official API
maps `deepseek-flash` to the current Flash release, so the existing key and base URL are enough.

- `DeepSeek Flash` and CUA steps routed by `Auto` can use `computer_use`.
- `DeepSeek V4 Pro` has no native vision in Kung Fu Whale, so CUA tools are not offered on Pro
  steps. Auto routes desktop/screen phases to Flash, and a CUA step is never escalated to Pro.
- `Plan` mode is read-only and never exposes `computer_use`.
- The CUA tools are removed entirely when `KUNGFU_COMPUTER_USE=0`.

### Quick start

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

### What the tool can do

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

### Permissions and safety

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

### Platforms

| Platform | Status | Requirements |
| --- | --- | --- |
| Windows 11 x64 | Full native support | No extra pip package. Uses ctypes and PowerShell/.NET (or Pillow when present) for screenshots. |
| macOS 14+ | Supported with helpers | System Events + `screencapture`; install `pyautogui` for synthetic mouse/keyboard input. Grant Accessibility and Screen Recording permissions. |
| Linux (X11) | Best-effort | `wmctrl`, `xdotool`, and Pillow (or ImageMagick/scrot). Wayland is not supported. |

Lock screen, UAC/secure desktop, WSL, and some protected system apps cannot be controlled. If the
tool reports that the platform or app is blocked, the agent should stop and ask the user.

### Configuration

Environment variables (read at startup):

- `KUNGFU_COMPUTER_USE=0` — remove the `computer_use` tool completely.
- `KUNGFU_CUA_MAX_ACTIONS` — per-task action cap (default `200`).
- `KUNGFU_CUA_MAX_TYPE_CHARS` — per-call text limit (default `20000`).
- `KUNGFU_CUA_SCREENSHOT_MAX_SIDE` — screenshot long-side limit in pixels (default `1600`).
- `KUNGFU_CUA_IMAGE_DETAIL` — image detail sent to DeepSeek (default `high`).
- `KUNGFU_CUA_SETTLE_MS` — wait after an action before the next screenshot (default `350`).
- `KUNGFU_CUA_CONTEXT_SCREENSHOTS` — recent screenshots kept as images in context (default `3`).

### Local files

Screenshots live under `<working folder>/.kungfu/cua/<timestamp>-<run>/`. The Kung Fu Whale
repository's own `.gitignore` ignores `.kungfu/`; in another project, add `.kungfu/` to its
`.gitignore` if screenshots should not be committed. The conversation stores the paths and displays
the images; the model context keeps the newest screenshots as native images. Delete that folder to
remove the local CUA evidence.

### Relation to DeepSeek's CUA release

DeepSeek's [V4.1-Flash-1214 release](https://api-docs.deepseek.com/zh-cn/news/news261214/) makes
CUA the headline capability and documents DSH 0.3.0-rc2 and other harnesses as supported clients.
Kung Fu Whale implements the same client-side loop natively: local screen capture, local input,
model-visible screenshots in tool results, and per-application authorization.
The official [Computer Use API guide](https://api-docs.deepseek.com/zh-cn/guides/computer_use/)
covers client/harness setup for DSH, Codex, Claude Code, OpenCode, and MCP-based clients.
