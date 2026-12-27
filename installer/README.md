# Kung Fu Whale · Windows installer

A Windows installer and tray launcher for **武鲸 · Kung Fu Whale**. It turns this source checkout
into a normal Windows app: one `Setup.exe`, a Start Menu/desktop shortcut, a tray icon, an
Add/Remove Programs entry and a working uninstaller.

Setup requests **administrator rights (UAC)**, installs to `C:\Program Files\KungFuWhale` by default,
and lets the user choose a parent folder on any drive (for example `D:\` → `D:\KungFuWhale`). After
installation it grants the current Windows account Modify rights on the install folder so the
non-elevated tray/server can keep writing `.env`, sessions, checkpoints and logs.

The installer is intentionally **slim**: the target machine must have **Python 3.12 or newer**
installed. Setup creates an isolated virtual environment for the app, so the system Python is never
modified. This keeps the download small instead of bundling a 200 MB Python runtime.

## What gets installed

| Item | Location |
| --- | --- |
| Application files | `C:\Program Files\KungFuWhale` (default; any parent folder/drive can be chosen) |
| Isolated Python environment | `<install>\runtime` |
| Tray launcher | `<install>\KungFuWhale.exe` |
| Uninstaller | `<install>\uninstall.exe` |
| Shortcuts | Desktop and Start Menu |
| Add/Remove Programs entry | `HKCU\Software\Microsoft\Windows\CurrentVersion\Uninstall\KungFuWhale` |
| API key (optional) | `<install>\.env` |
| Sessions / memory | `<install>\.sessions`, `<install>\.memory.json` |
| Checkpoints | `<working folder>\.checkpoints` (each workspace owns its snapshots) |
| System prompt customizations | `<install>\.system-prompts.json` (custom prompts, revision history and saved profiles) |
| Command-run transcripts | `<install>\.command_runs` (stdout/stderr and metadata for retained command cards) |
| Data Studio workspace | `<install>\.kungfu-studio` (saved workspace, exports, uploads and demo databases) |
| Video Studio runtime | `<install>\node_modules` (bundled GSAP and playwright-core); optional Manim installs into `<install>\runtime` |
| Bundled local skill seed | `<install>\local_skills\汉字视频制作` (full v1.23.1 package; copied into the user's skills folder on install — never registered as a built-in) |
| Local skills | User-owned global skills live in `%USERPROFILE%\.kungfu\skills` (seeded with `汉字视频制作` when that folder is missing; editable in Settings and never overwritten by setup) and enable state is in `%USERPROFILE%\.kungfu\skills.json`; project skills live under `<working folder>\.kungfu\skills` |
| Visual-test evidence | `<install>\.visual_tests` (screenshots, logs and reports produced by `visual_test`) |
| Documentation | `<install>\docs` (Computer Use, Data Studio, Skills, Command runs, Process groups and Video Studio guides) |
| Launcher and server logs | `<install>\logs` (last 10 app logs) |

The install folder is writable by the installing Windows account (ACL applied by setup); the local
service continues to listen on `127.0.0.1` only.

Data Studio's SQLite, CSV/TSV/TXT, JSON/JSONL and XLSX sources work out of the box. The optional
SQL Server, Oracle, Access, Trino, PostgreSQL, MySQL and Parquet connectors are **not** installed by
default — the base install stays dependency-light. Install the connector pack that ships in the
install folder into the app's private runtime:

```powershell
& "$env:ProgramFiles\KungFuWhale\runtime\Scripts\pip.exe" install -r "$env:ProgramFiles\KungFuWhale\requirements-data.txt"
```

SQL Server and Access additionally need the matching 64-bit ODBC driver on the target machine;
Oracle connects in Thin mode without an Oracle Client. The app detects a missing driver and shows
the same command under **Data Studio → Add source**, so the dialog is the easiest route.

**Take a first look.** After the first launch, open **Data Studio** (database icon in the activity
rail) and click **Demo** to load a four-database insurance workspace — no API key required. A
90-second tour of all seven tabs is in the [Data Studio guide](../docs/data-studio.md).

## Requirements

**End-user machine**

- Windows 10 or Windows 11 (x64 or ARM64).
- Administrator rights to install, upgrade or uninstall (UAC prompt). The installer requires
  `requireAdministrator`; the tray launcher does not.
- Python 3.12 or newer, installed for the current user (the official python.org installer with the
  default options is ideal). The wizard detects `py.exe`, the registry, `PATH` and common install
  folders, or lets the user browse for `python.exe`.
- Internet access for the one-time `pip install` (PyPI, or the Tsinghua/Aliyun mirror selectable in
  the wizard). It installs `requirements.txt` — `openai`, `tokenizers`, `imageio-ffmpeg`,
  `edge-tts`, `requests`, `Pillow`, `numpy`, `scipy` and `pypinyin` — and setup imports every one of
  these packages in the new runtime and runs the bundled DeepSeek tokenizer before reporting
  success. `tokenizers` is pinned below 1.0 because v1.x removed the `Tokenizer.encode` API used by
  `deepseek_tokens.py`.
- **Node.js 22.x LTS** for JavaScript/TypeScript notebook cells and Video Studio's HTML/CSS/GSAP
  scenes. The installer ships GSAP and playwright-core; an installed Chromium, Chrome or Edge
  provides the rendering engine.
- Manim scenes are optional: install `requirements-manim.txt` into the app runtime, plus LaTeX and
  dvisvgm for formula typesetting. Video Studio shows missing requirements and the install hint.

**Computer Use (CUA)**

The installed app includes the native `computer_use` tool for DeepSeek Flash / Auto. It adds no
extra installer dependency, but its supported Windows path is **Windows 11 x64**:

- every desktop application must be approved separately for each task, including in Agent mode;
- CUA screenshots are sent to the model, displayed in the chat gallery and saved under
  `<working folder>\.kungfu\cua\` — not in the installation folder;
- Windows lock screen, UAC prompts and protected system UI can block operations;
- macOS 14+ and Linux/X11 are supported by the source app with optional helpers
  (`pyautogui`, `wmctrl`, `xdotool`); the Windows installer covers Windows only.

See the [CUA guide](../docs/computer-use.md) for the full action list, approval model, safety rules
and platform requirements.

**Build machine**

- Windows, PowerShell 5.1+, and the .NET Framework 4.x C# compiler
  (`%WINDIR%\Microsoft.NET\Framework64\v4.0.30319\csc.exe`, present on every supported Windows).
- Node.js 22.x LTS with npm; run `npm ci --omit=dev` in the repository root once so the payload can
  include `node_modules\gsap` and `node_modules\playwright-core`.
- Python + Pillow only when regenerating the icon (`-RebuildIcon`) or when
  `installer\assets\app.ico` is missing.
- `signtool.exe` (Windows SDK) only when signing a release.

## Build

```powershell
# Install the bundled HTML/GSAP renderer dependencies (once per checkout)
npm ci --omit=dev

# Default build (uses pyproject.toml version, reusable icon, unsigned)
.\installer\build.ps1

# Optional variants
.\installer\build.ps1 -Version 0.3.1 -RebuildIcon
.\installer\build.ps1 -OutputDir D:\release
```

Output:

```text
dist\KungFuWhale-Setup-0.8.0.exe
dist\KungFuWhale-Setup-0.8.0.exe.sha256
```

The script stages the payload, compiles the tray launcher, compresses the payload into the setup
executable as an embedded resource, embeds the icon and `LICENSE`, and writes a SHA-256 checksum.
Once `node_modules` is present, no network access is needed for an unsigned build.

### Code signing (required for Smart App Control)

The current code-signing status is documented in [CODE_SIGNING.md](../CODE_SIGNING.md); published
builds are unsigned. This section covers signing a build locally with `build.ps1`.

**Windows Smart App Control blocks unsigned installers and launchers.** Smart App Control is enabled
by default on many new Windows 11 installations and cannot be bypassed with "Run anyway"; Microsoft
SmartScreen also warns on unsigned downloads. To produce a build that runs on SAC-enabled machines,
sign it with a certificate:

```powershell
# Certificate in a PFX file
.\installer\build.ps1 -PfxPath .\kungfu-whale.pfx -PfxPassword '<password>'

# Or a certificate already installed in the user's certificate store
.\installer\build.ps1 -CertificateThumbprint 0123456789ABCDEF0123456789ABCDEF01234567

# Offline build machine without a timestamp server (not recommended for releases)
.\installer\build.ps1 -PfxPath .\kungfu-whale.pfx -PfxPassword '<password>' -NoTimestamp
```

`signtool` needs a reachable timestamp server for release builds; use `-NoTimestamp` only when
building offline. For a local self-signed smoke test (signature not trusted by other machines), add
`-AllowUntrustedSignature` so the build does not fail its own verification step.

The script signs **both** `KungFuWhale.exe` (before it is packed into the payload) and the setup
executable (before the checksum is computed), then verifies the signature with
`Get-AuthenticodeSignature`. Use an EV code-signing certificate for immediate SmartScreen/App
Control reputation; an OV certificate accumulates reputation over time. Without a certificate, the
installer works on machines where Smart App Control is off, but will be blocked where it is on.

> The repository's default build is unsigned. Sign it before distributing to users whose machines have
> Smart App Control enabled.

`-AllowUntrustedSignature` exists only so a local self-signed test build does not fail its own
verification step. It does **not** make the package trusted: Smart App Control rejects self-signed
packages on machines where it is enforcing, so use a CA-issued certificate for anything that leaves
the build machine.

## Installing

<table>
  <tr>
    <td align="center"><img src="../docs/assets/installer-welcome-en.png" width="420" alt="English setup welcome page" /><br/><sub>English</sub></td>
    <td align="center"><img src="../docs/assets/installer-welcome-zh.png" width="420" alt="简体中文安装向导" /><br/><sub>简体中文</sub></td>
  </tr>
</table>

Double-click `KungFuWhale-Setup-0.8.0.exe` and accept the Windows UAC prompt. Setup requests
administrator rights so it can write to Program Files or any drive (for example `D:\KungFuWhale`).

1. Welcome and Apache-2.0 license.
2. Python detection (browse, re-detect, or download Python).
3. Installation folder: default `C:\Program Files\KungFuWhale`. **Browse** chooses a parent folder and
   creates `KungFuWhale` inside it (`D:\` → `D:\KungFuWhale`); typing a bare drive works too.
4. Shortcuts, optional DeepSeek API key (saved to `.env` as plain text), and pip mirror.
5. Progress with an expandable detail log and retry on failure.
6. Finish page with an optional launch.

After the files are installed, setup grants the current Windows account Modify rights on the install
folder, so the non-elevated app can continue writing `.env`, sessions, checkpoints and logs. Browser
links and the “Open installation folder” action are handed to the normal Explorer shell instead of
being launched elevated, which avoids Edge’s “existing instance is running with elevated privileges”
error.

On install, setup also seeds **`汉字视频制作`** into
`%USERPROFILE%\.kungfu\skills\汉字视频制作` from `<install>\local_skills`. It is a user-owned **local
skill** (shown with Global scope in **Settings → Skills**), not a built-in: it can be edited,
exported, copied or disabled like any other local skill. If that folder already exists, setup keeps
your copy untouched; it also does not overwrite it on upgrade or repair, and uninstall leaves it in
place. A project copy under `<working folder>\.kungfu\skills\汉字视频制作` shadows the global copy.
To refresh the bundled local skill after an app update, delete or rename the user copy and re-run
setup, or import the updated folder from `local_skills` in **Settings → Skills**. Upgrades remove the
obsolete `<install>\builtin_skill_bundles` folder left by v0.8.0.

The wizard follows the Windows UI language: Simplified Chinese for `zh-*`, English otherwise. The
UI is DPI-aware, uses a monochrome black/white theme, and ships a matching black tile/white whale icon.

After installation the app runs in the notification area. Right-click the whale icon for:

- **Open Kung Fu Whale** (opens `http://127.0.0.1:8888`)
- **Start service / Restart**
- **Open installation folder**
- **View log**
- **Quit** (graceful, token-authenticated server shutdown)

The launcher is single-instance: starting it again just opens the running app.

<img src="../docs/assets/installer-options-zh.png" width="700" alt="安装选项页面" />

### Uninstalling with the same setup executable

Run the downloaded setup again. If Kung Fu Whale is installed, setup shows a maintenance screen
instead of reinstalling:

<img src="../docs/assets/installer-maintenance-zh.png" width="520" alt="同一安装程序的维护界面：升级/修复或卸载" />

- **Upgrade / repair** continues into the normal wizard and keeps `.env`, sessions, checkpoints and
  your settings and local data.
- **Uninstall Kung Fu Whale** opens the uninstall confirmation, where you can keep your API key and
  local data or remove everything.

The same commands work from a terminal:

```powershell
KungFuWhale-Setup-0.8.0.exe /uninstall                     # interactive
KungFuWhale-Setup-0.8.0.exe /uninstall /silent             # silent, removes user data
KungFuWhale-Setup-0.8.0.exe /uninstall /silent /keepdata   # keeps .env and local user data

uninstall.exe /uninstall                                   # equivalent, from <install>
```

The Add/Remove Programs entry runs `<install>\uninstall.exe` (the same binary, copied during
installation) directly in uninstall mode, so all three routes use the same uninstaller. The
uninstall confirmation keeps the API key, chats, prompts, projects and local settings by default:

<img src="../docs/assets/installer-uninstall-zh.png" width="560" alt="卸载确认页面" />

## Silent installation and deployment

```powershell
KungFuWhale-Setup-0.8.0.exe /silent /dir="D:\KungFuWhale" `
    /python="C:\Users\me\AppData\Local\Programs\Python\Python312\python.exe" `
    /mirror=tsinghua /desktop=1 /startmenu=1 /log="C:\Temp\kfw-install.log"
```

| Option | Meaning |
| --- | --- |
| `/silent` | No UI; exits `0` on success, `1` on failure. |
| `/dir=<folder>` | Installation folder (default `C:\Program Files\KungFuWhale`). Run the command from an elevated PowerShell; setup itself requests UAC. |
| `/skillsdir=<folder>` | Where seeded local skills are written (default `%USERPROFILE%\.kungfu\skills`). Useful for a managed/test profile; existing skill folders are still preserved. |
| `/python=<exe>` | Explicit Python 3.12+ interpreter; otherwise auto-detection. |
| `/key=<api key>` | Writes `DEEPSEEK_API_KEY` to `.env`. Keep in mind it appears in process command lines. |
| `/mirror=pypi\|tsinghua\|aliyun` | pip index to use. |
| `/desktop=0\|1`, `/startmenu=0\|1` | Shortcut creation (default `1`). |
| `/launch` | Start the tray app after a silent install (default: no). |
| `/noopen` | With `/launch`, start the tray app without opening a browser (used by in-app updates). |
| `/skipdeps` | Skip venv/pip (offline testing only; the app will not run). |
| `/uninstall` | Open the uninstall flow (the same setup binary). Combine with `/silent`. |
| `/keepdata` | During uninstall, keep `.env` and local user data (chats, prompts, Data Studio workspace, command transcripts, evidence and local skills). |
| `/log=<file>` | Setup log path (default `%TEMP%\KungFuWhale-Setup-<timestamp>.log`). |
| `/lang=zh\|en` | Override UI language. |
| `/help` | Show the option summary. |

The interactive uninstaller defaults to **keeping** the API key and local data and shows the folder
where they remain. `/silent` without `/keepdata` removes everything.

## Upgrading

Run the setup again and choose **Upgrade / repair** (or use `/silent` for an unattended upgrade).
Setup stops the tray app and server, replaces the application files, reuses the Python environment,
refreshes dependencies and shortcuts, and keeps local user data (`.env`, sessions, memory, prompts,
Data Studio workspace, command logs, visual evidence and local skills). The user-owned
`%USERPROFILE%\.kungfu\skills\汉字视频制作` folder is left untouched, and the stale
`<install>\builtin_skill_bundles` folder from v0.8.0 is removed. The Python interpreter is not
re-detected unless the existing `runtime` is missing or broken.

## In-app updates

Installed builds check the public Gitee release feed at startup and every 6 hours. The check is
server-side and cached, so the UI never talks to Gitee directly. When a newer version exists:

- a badge appears in the bottom status bar (and Settings → About shows the state);
- clicking it opens a release-notes dialog with size, publication date, signature state and notes;
- **Download & install** downloads the installer, verifies its SHA-256, verifies the Authenticode
  signature when the manifest carries a signer thumbprint, and starts
  `KungFuWhale-Setup-<version>.exe /silent /dir=<current install> /launch /noopen` through
  `ShellExecute` with the `runas` verb. Windows shows the UAC prompt (the setup requires
  administrator); after approval it installs and polls `/api/version`;
- once the new server answers with the target version, the current tab reloads. The installer
  restarts the tray app with `--no-open` through Explorer, so no duplicate browser tab is opened.

The source-checkout mode cannot auto-install (there is no registered installation); it shows the
release page instead. Download/install POSTs are same-origin checked.

<img src="../docs/assets/update-dialog-zh.png" width="600" alt="应用内更新对话框" />

### Update endpoints

| Endpoint | Purpose |
| --- | --- |
| `GET /api/version` | Current version, installed state and platform. |
| `GET /api/update/check[?force=1]` | Latest Gitee release + manifest; cached for 6 hours. |
| `POST /api/update/download` | Start a verified background download. |
| `GET /api/update/status` | Download progress and phase (`downloading`, `ready`, `installing`, `error`). |
| `POST /api/update/install` | Start the silent installer and release the local port. |

### Release manifest (`latest.json`)

Upload the installer, its `.sha256` and `latest.json` as Gitee release attachments. The app validates
that every URL is on `gitee.com` and that the manifest version matches the release tag.

```json
{
  "version": "0.8.0",
  "tag": "v0.8.0",
  "channel": "stable",
  "published_at": "2026-12-15T22:00:00+00:00",
  "release_url": "https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v0.8.0",
  "notes": "Release notes markdown…",
  "installer": {
    "filename": "KungFuWhale-Setup-0.8.0.exe",
    "url": "https://gitee.com/zhihengdeng/kungfu-whale/attach_files/…/download/KungFuWhale-Setup-0.8.0.exe",
    "sha256": "…64 hex characters…",
    "size": 901234
  },
  "signer_thumbprint": "…40 hex characters…"
}
```

For a signed release, `signer_thumbprint` must be set to the signing certificate's thumbprint; the
updater checks `Get-AuthenticodeSignature` status **and** the publisher thumbprint before running the
installer. If it is absent, the UI marks the build as unsigned and warns that Smart App Control may
block it.

## Publishing a release

1. Bump `version` in `pyproject.toml`; update `CHANGELOG.md`, `docs/releases/v<version>.md` and the
   README release badges.
2. Run the Python test suite: `python -m pytest`.
3. Run `npm ci --omit=dev`, then build the installer. Current releases are unsigned; with a
   certificate, sign the build:
   ```powershell
   .\installer\build.ps1 -PfxPath .\kungfu-whale.pfx -PfxPassword '<password>'
   ```
   Both forms write the installer, `.sha256` and `.build.json` (SHA-256, size, signer thumbprint);
   the signed form also verifies the signature with `Get-AuthenticodeSignature`.
4. Run `installer\test_install.ps1` (see [Validation](#validation)); run the setup a second time and
   confirm the maintenance screen offers **Upgrade / repair** and **Uninstall**.
5. Commit the release changes, create the annotated tag, and push `master` + `develop` + the tag.
6. Set `GITEE_TOKEN` (a Gitee token with repo/release permissions) and publish:
   ```powershell
   python tools/publish_release.py --version 0.8.0 --allow-unsigned   # unsigned build
   # omit --allow-unsigned when publishing a signed build
   ```
   The script creates/updates the Gitee release, uploads the installer and checksum, builds
   `latest.json` with the returned attachment URL, and uploads it. Use `--dry-run` to validate paths
   without calling Gitee. `--allow-unsigned` is required for an unsigned installer.
7. Verify `GET /api/update/check?force=1` on an installed build and test the full in-app update.
   If the build is signed, also install once on a clean Windows 11 machine with Smart App Control
   enabled before announcing.

## Security model

- Setup and the uninstaller require administrator rights (`requireAdministrator`); the tray launcher
  runs with `asInvoker` at normal user integrity.
- Setup grants the current Windows account Modify rights on the install folder so `.env`, sessions
  and logs remain writable by the non-elevated app. App data stays local to that folder.
- `pip` installs into the private `runtime` folder; no user or system site-packages are modified.
- The app listens on `127.0.0.1` only. `/api/shutdown` is refused unless the caller presents the
  random `X-KFW-Token` that the tray launcher generated for that server process (sent through the
  `KFW_SHUTDOWN_TOKEN` environment variable). `/api/ping` is a read-only liveness probe.
- The DeepSeek API key is optional and stored in plain text in `<install>\.env`. The wizard warns
  about this; users can also leave it blank and enter the key in the app.
- The agent's file access remains limited to the working folder the user selects in the app.
- Computer Use requires per-application approval in every task and brings the approved app to the
  foreground before sending mouse or keyboard input. It stops without capturing when focus moves
  to a different application.

## Source layout

```text
installer/
├── build.ps1              # one-command build (payload, launcher, signing, checksum)
├── make_icon.py           # renders whale-logo.svg / fallback into a multi-size .ico
├── test_install.ps1       # end-to-end smoke test
├── src/
│   ├── Shared.cs          # branding, bilingual strings, HTTP/process/shortcut helpers
│   ├── Launcher.cs        # tray launcher (starts server, opens browser, shutdown token)
│   ├── Setup.cs           # options, Python discovery, install/uninstall engines
│   └── Wizard.cs          # bilingual setup and uninstall UI
└── assets/
    ├── app.manifest       # per-monitor DPI, asInvoker (tray launcher)
    ├── setup.manifest     # per-monitor DPI, requireAdministrator (setup/uninstaller)
    ├── app.ico            # monochrome icon (committed)
    └── app-256.png
```

The setup executable embeds `payload.zip` (application source + `KungFuWhale.exe` + docs), the
icon (ICO and PNG for the banner), and `LICENSE`. The tray launcher and setup are compiled with the
.NET Framework C# 5 compiler from the same shared strings and branding.

### Shutdown handshake

1. The launcher generates a 192-bit token and writes it to `<install>\logs\shutdown.token`.
2. It starts `runtime\Scripts\python.exe -u app.py --no-browser` with
   `KFW_SHUTDOWN_TOKEN=<token>` and redirects stdout/stderr into `logs\app-*.log`.
3. It polls `GET /api/ping` until the service is ready, then opens the browser.
4. **Quit** sends `POST /api/shutdown` with `X-KFW-Token`, waits for exit, and forcefully terminates
   the process tree only if the graceful stop times out.

`--no-browser` exists so the launcher, not the server, decides when to open a browser.

## Validation

Run the smoke test from an **elevated PowerShell** against the latest build:

```powershell
powershell -ExecutionPolicy Bypass -File .\installer\test_install.ps1 -SkipDeps -PrepareVenv
```

It installs silently into `%TEMP%`, checks the payload and Add/Remove Programs values, verifies that
the legacy `builtin_skill_bundles` folder is gone and that `汉字视频制作` was seeded into a disposable
`-SkillsDir` (a TEMP folder by default, so the real user profile is untouched), checks the
desktop/Start Menu shortcuts, prepares a temporary venv, starts the tray app, checks `/api/ping` and
token-protected shutdown, quits the tray, uninstalls silently, and verifies that the install folder,
registry entry and shortcuts are gone while the user-owned local skill remains. Use `-KeepInstall`
to inspect the result.

The script stages the setup executable in `%TEMP%`, because sandboxed agent workspaces run commands
at low integrity and deny HKCU/desktop writes for executables inside the workspace.

<details>
<summary><b>Validation history and known limits (2026-11-29)</b></summary>

Engine-level checks against the compiled assembly additionally verified isolated venv creation with
Python 3.12.10, the keep-data uninstall path, and both deferred cleanup paths (full removal and
keep-data). The maintenance screen (same setup → Upgrade / Uninstall), registry-based install
detection, and the uninstall target guard were also verified with an assembly-level probe. The
wizard was reviewed page-by-page in English and Chinese by loading the compiled UI assembly.

**Known validation limits on this build machine (2026-11-29)**

- The one-time `pip install` was not exercised end to end on this machine. Isolated venv creation
  was validated separately with Python 3.12.10, and the installer's dependency failure path was
  reviewed.
- The admin setup manifest was verified with `mt.exe` (`requireAdministrator`), and the tray launcher
  remains `asInvoker`. Parent-folder normalization (`D:\` → `D:\KungFuWhale`) and the `icacls` grant
  were tested; the end-to-end smoke test now requires an elevated PowerShell window.
- The installer smoke test passed on an earlier build before Smart App Control switched from
  evaluation to enforcement. The current unsigned build cannot be executed on this machine because
  SAC blocks it. Signed self-test builds were also blocked once SAC enforced, confirming that only
  a CA-issued trusted certificate is a reliable release path here.
- The update backend has 11 unit tests (manifest parsing, URL safety, hash verification, download
  state, runas command construction and UAC cancellation); `/api/version` and `/api/update/*` were
  exercised against a running server, and the status badge, Settings → About and update dialog were
  rendered in headless Edge with no console errors.

</details>

## Troubleshooting

| Symptom | Fix |
| --- | --- |
| “No compatible Python found” | Install Python 3.12+ from python.org with the default options, then click **Detect again**. The Microsoft Store alias may not expose pip to a venv; use the python.org build. |
| Dependency install fails | Check the network/proxy, choose the Tsinghua or Aliyun mirror, or retry. The wizard keeps a detailed log; **Open log** shows pip output. |
| App log shows `ModuleNotFoundError` (for example `requests`) or a tokenizer API error | An older build left the runtime incomplete or with an incompatible `tokenizers` major. Re-run the newest installer and choose **Upgrade / repair**, or run `<install>\runtime\Scripts\pip.exe install -r <install>\requirements.txt`. Setup now imports every runtime package and exercises the bundled tokenizer before reporting success. |
| “Application Control policy blocked this file” | Smart App Control blocked an unsigned build. Sign the setup and launcher (see **Code signing**), or disable Smart App Control (not recommended, and one-way). |
| SmartScreen warning | Expected for unsigned/low-reputation publishers; signing with an EV certificate removes it. |
| Port 8888 already in use | The app reuses 8888 by design and closes a stale instance. Set `LLM_CHAT_PORT` in `.env` before launching if another service needs that port. |
| Uninstall left a folder | The interactive uninstaller keeps `.env` and local data (sessions, memory, prompts, Data Studio workspace, command logs, evidence and local skills) by default. Uncheck “Keep my API key and local data” in the confirmation, run `/uninstall /silent` (without `/keepdata`), or delete the folder manually. |
| `汉字视频制作` is missing or old | Setup seeds it only when `%USERPROFILE%\.kungfu\skills\汉字视频制作` does not exist, so your edited copy is preserved. Delete/rename the old copy and re-run setup (Repair), or import `local_skills\汉字视频制作` in **Settings → Skills**. It is a local skill, not a built-in. |
| Shortcut missing on a redirected desktop | Setup uses the Unicode `IShellLinkW` API; if a policy still blocks it, the Start Menu shortcut is created independently. |

---

## 中文速览

- 构建：`powershell -ExecutionPolicy Bypass -File installer\build.ps1`，产物在 `dist\`。
- 安装条件：目标电脑需要 **Python 3.12+**；安装程序会创建独立虚拟环境，不改动系统 Python。HTML/CSS/GSAP 分镜还需要 **Node.js 22.x LTS** 与可用的 Chromium / Chrome / Edge（安装包已内置 GSAP 与 playwright-core）；Manim 分镜为可选组件，按 [Video Studio 指南](../docs/video-studio.md) 安装。
- 默认安装到 `C:\Program Files\KungFuWhale`，安装时请求管理员权限；可在位置页选择任意磁盘的父文件夹（例如 `D:\` 会自动创建 `D:\KungFuWhale`）。
- 安装程序会为当前 Windows 账户授予安装目录写入权限（用于 `.env`、会话、检查点与日志）。
- Data Studio 的 SQLite / CSV / JSON / XLSX 数据源开箱即用；SQL Server / Oracle / Access / Trino / PostgreSQL / MySQL / Parquet 为可选连接器，安装后在安装目录中执行 `& "$env:ProgramFiles\KungFuWhale\runtime\Scripts\pip.exe" install -r "$env:ProgramFiles\KungFuWhale\requirements-data.txt"` 即可（SQL Server / Access 还需匹配的 64 位 ODBC 驱动）。
- 初次体验：安装后打开 Data Studio（活动栏数据库图标），点击**演示**即可载入四库保险销售工作区，无需 API Key；七个标签页的 90 秒导览见 [Data Studio 指南](../docs/data-studio.md)。
- `汉字视频制作` 是**本地技能**，不是内置技能：首装时由 `<install>\local_skills` 写入 `%USERPROFILE%\.kungfu\skills\汉字视频制作`，已有副本不覆盖，升级/修复/卸载都不会删除；要更新随包版本，可先删除或改名旧副本再运行安装器（或从安装目录 `local_skills` 导入）。升级会清理 v0.8.0 遗留的 `<install>\builtin_skill_bundles`。
- 本版内置原生电脑操作（CUA）：在 DeepSeek Flash 或 Auto 下操作真实桌面应用，每个应用按任务单独授权；CUA 截图保存在工作目录的 `.kungfu\cua\` 下。Windows 原生支持路径为 Windows 11 x64，详见 [CUA 指南](../docs/computer-use.md)。
- 再次运行同一个安装包可选择“升级 / 修复”或“卸载”；也可 `KungFuWhale-Setup-0.8.0.exe /uninstall`。
- 静默安装（需在管理员 PowerShell 中运行）：`KungFuWhale-Setup-0.8.0.exe /silent /dir="D:\KungFuWhale" /mirror=tsinghua`。
- 静默卸载：`KungFuWhale-Setup-0.8.0.exe /uninstall /silent`；加 `/keepdata` 可保留 API Key、对话、提示词、Data Studio 工作区、命令记录、测试证据与本地技能。
- **代码签名**：当前发布的安装包未签名，开启 Windows 11 Smart App Control 的设备会拦截，详见 [CODE_SIGNING.md](../CODE_SIGNING.md)。获得证书后可使用 `-PfxPath`/`-PfxPassword` 或 `-CertificateThumbprint` 参数签名，建议使用 EV 代码签名证书。
- 自检：在**管理员 PowerShell** 中运行 `installer\test_install.ps1 -SkipDeps -PrepareVenv`。
- 发布流程见上文 [Publishing a release](#publishing-a-release)；当前签名状态见 [CODE_SIGNING.md](../CODE_SIGNING.md)。
