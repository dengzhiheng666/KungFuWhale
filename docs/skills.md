# Skills

Skills are reusable instruction packs the agent can load on demand. They are plain local
files — no build step, no package, and no remote service.

## Locations

Skills are discovered from these folders, in precedence order:

| Scope | Folder |
| --- | --- |
| Project | `<working folder>/.kungfu/skills` |
| Project (Claude-compatible) | `<working folder>/.claude/skills` |
| Global | `~/.kungfu/skills` |
| Global (Claude-compatible) | `~/.claude/skills` |
| Built-in | Shipped with the app inline in `builtin_skills.py` (instruction text only; packaged skills are never built-ins) |

Each skill is a **folder** containing `SKILL.md` (or `skill.md`). Project skills take
precedence over global skills with the same name, and any of your skills shadows a built-in
skill with the same name. Claude-compatible folders are read as
well, so existing `.claude/skills` packs work without moving them.

Twenty built-in skills are enabled by default, in this order:

| Skill | Use it for |
| --- | --- |
| `skill-creator` | Creating or improving a skill: requirements, triggers, name/description, folder layout, template, saving and validation. Example request: "create a skill for our release notes". |
| `web-feature-delivery` | Shipping a full-stack feature end to end: explore → clarify → plan → backend API → frontend → i18n → tests → docs → verify → report. |
| `ui-ux-polish` | A UI quality checklist: design-system reuse, empty/loading/error states, safe destructive actions, keyboard/a11y, complete i18n, search/filters/bulk actions, plus consistent cards, tables and tokens for analytics and dashboard screens. |
| `web-ui-testing` | Verifying UI without touching user data: an isolated sandbox inside the working folder (`.kungfu/sandbox`, redirected home folder, other port, demo data), the required `visual_test` screenshot review, optional Playwright flows through `run_command`, matrix verification of visual components (jsdom smoke test, system-browser screenshots, contact sheets), console/a11y checks and cleanup. |
| `cua-live-verification` | The second, targeted gate after `visual_test`: verifying 1–3 critical stateful/live-window journeys with native CUA (`computer_use`) — observe → one action → inspect the fresh screenshot, check reload persistence, multi-step async flow, bulk actions, errors/retry and focus; protect user data with backups and scratch sessions, never share the sandbox port/data concurrently, clean up tabs/servers/test data, and report an evidence matrix. Static visual-only tweaks skip CUA; `visual_test` always remains mandatory. |
| `code-review` | Reviewing a diff, branch, commit or files for correctness, security, compatibility and tests. Findings are grouped as **Must fix / Should fix / Suggestions** with `file:line`. |
| `safe-file-operations` | Writing file, folder and zip features that can't lose data: containment, atomic/staged writes, recoverable deletes, mtime conflicts, keeping line endings, size limits, zip-slip protection. |
| `app-troubleshooting` | Diagnosing "I don't see it / it doesn't work" layer by layer: running process vs code, API, browser cache, state files, name vs folder, environment. |
| `data-visualization-design` | Choosing and designing charts: chart type by question, honest axes, accessible colours, labels and number formats, tooltips, legends, zoom, themes and consistent empty/loading/error states. |
| `svg-chart-engine` | Building a dependency-free SVG chart renderer: one draw entry point, concrete colours for exports, crosshair/zoom/legend overlays, SVG/PNG export and a Node + browser test plan. |
| `frontend-module-extraction` | Splitting or replacing code in a very large frontend file and wiring a new static asset end to end (load order, server allowlist, installer, tests, i18n, docs). |
| `llm-structured-output` | Reliable AI JSON features: one source of truth for allowed values, prompt/validator parity, normalisation, fail-closed guards, fallbacks and tests. |
| `clarify-before-acting` | Knowing when to ask instead of guess: look in the repo first, then one focused `ask_user` question with 2-4 options and a recommended default; always ask before push, publish, delete or surprising version jumps. |
| `release-preparation` | Cutting a release: single-source version bump, finding every version reference, tests that hard-code versions, changelog and bilingual notes, annotated tag, installer build with checksum, and never pushing without approval. |
| `readme-docs-polish` | Restructuring READMEs and docs: overview first, consistent sections, verified numbers, bilingual parity, no emoji (a small monochrome SVG icon set instead) and link/anchor checks. |
| `app-demo-recording` | Recording a GIF/MP4 tour and per-screen screenshots of a web app with headless Chrome: clean isolated copy, cursor and caption overlays, timestamped frames, ffmpeg encoding and size budgets. |
| `hero-image-composition` | Building a cover or banner from real screenshots with HTML and headless Chrome: layered windows, bilingual variants, exact size and text-fit checks. |
| `windows-powershell-pitfalls` | Avoiding Windows PowerShell 5.1 traps: here-strings, array flattening, .NET working directory, literal vs regex replace, execution policy, encodings and line endings. |
| `csdn-release-article` | Drafting or rewriting a Chinese CSDN release post in Markdown: weave earlier coverage into a new story, run the examples, and verify release claims and media. Use light humor when requested. Example: “用 `csdn-release-article` 把旧版的打砖块演示和新版的 Data Studio 实战写成一篇有点幽默的长文。” |
| `考据型资料页制作` | Building an evidence-graded dossier for a contested or popular-science topic: separate graphemes, meanings and historical facts; grade evidence A–D with locatable citations; mark uncertainty and unverified secondary sources; audit image rights and relevance; inline CSS; validate anchors, images, external links, `visual_test` and `cua-live-verification`; package a true offline single-file HTML version and document risks. |

The newer skills include a short Chinese summary in their description.
All built-ins are inline Markdown. `汉字视频制作` is intentionally **not** a built-in skill: it is
not in `BUILTIN_SKILLS` and is not registered as a package built-in, so it never appears as a
"Built-in" entry in Settings or in the agent catalog. Its complete v1.23.1 package lives under
`local_skills/汉字视频制作/` in this repository, and the Windows installer seeds it as a
user-owned **local skill** at `%USERPROFILE%\.kungfu\skills\汉字视频制作` on first install. If that
folder already exists (for example after the user edited it), setup leaves the user copy untouched;
upgrades, repairs and uninstalls do not overwrite or remove it. In KFW it appears with **Global**
scope and can be edited, exported, copied, enabled or disabled like any other local skill. Put a
copy under `<working folder>/.kungfu/skills/汉字视频制作` for a project-local version; project
skills shadow global ones. Its single-character workflow uses `scripts/hanzi_project.py` to
create or resume `W/<汉字>/`, automatically loads the inline `考据型资料页制作` built-in skill, and
keeps every project file in that character folder. Different characters can run concurrently in
separate KFW chats; see `references/00-single-input-and-parallel.md` in the skill package.
Disable any of them in Settings → Skills, or copy one to the project or global scope (⋯ →
**Copy to…**, or **Make editable copy** in the viewer) to customize it. Your copy then overrides
the built-in version.

Each built-in skill has a **Tools in this app** line that maps its steps to the agent's real
tools. For example, plans use `progress_write`, questions use `ask_user` (one question with
click options), verification uses `run_tests`/`lint`, UI work ends with `visual_test`, and local
servers and APIs are checked with `run_command`, because `web_fetch` uses a remote service and
can't reach `localhost`. A test keeps these names in sync with the agent's tool list.

Enable/disable state is stored in `~/.kungfu/skills.json`. Project state is scoped to the
project path, so disabling a skill in one project does not affect another project.

## Format

```markdown
---
name: code-review
description: Review code changes for correctness, security, edge cases and test coverage.
when_to_use: The user asks for a review or before finalizing a risky change.
---

# Instructions

Read the requested diff and report concrete findings.

- Correctness
- Security
- Missing tests
- Exact verification command
```

- `name` is optional (the folder name is used as a fallback).
- `description` is shown in the agent's compact catalog. If omitted, the first paragraph
  of the body is used.
- `when_to_use` is optional extra guidance for the model.
- The rest of `SKILL.md` is the full instruction body. It is loaded only when the model
  calls `load_skill`.
- Other files in the skill folder (references, checklists, scripts) are listed by
  `load_skill` and can be read with
  `load_skill(name="...", file="references/checklist.md")`.

UTF-8 with or without a BOM is supported. `SKILL.md` is read up to 128 KB, and a bundled
resource up to 256 KB is accepted — only the first 64 KB of a resource is read, and the
instructions sent to the model are capped at 48 KB (a truncation marker is shown).

## How the agent uses skills

For every run the agent receives only a compact catalog of enabled skill names,
descriptions and scopes. The `load_skill` tool is added to the toolset:

1. The model sees a skill description that matches the task.
2. It calls `load_skill(name="...")`.
3. The `SKILL.md` body (or the readable part of a bundled resource) is returned as tool output.
4. Loaded instructions apply to the current task.

This keeps the prompt small even with many skills, and the catalog is refreshed on every
run so adding/removing/disabling a skill takes effect on the next message. The model can
use `load_skill` in Plan mode as well; it is read-only.

## Composer skills button

The **Skills** button in the composer toolbar (next to the paperclip, with a badge showing how
many skills are enabled) opens the skill picker for the current working folder:

- search by name, description or "when to use";
- enable or disable a skill with its checkbox;
- click a skill to attach it to the next message;
- **From this chat** drafts a new skill from the current conversation;
- **New skill** opens the same form without a draft;
- **Import folder** copies an existing skill folder into the skills root (see
  [Import a skill folder](#import-a-skill-folder));
- **Settings** jumps to Settings → Skills for paths and full details.

Attached skills appear as chips above the input. When the message is sent, a short directive is
appended to the prompt, for example:

```text
Use the "code-review" skill for this request (read it with load_skill first).
```

The catalog and `load_skill` still do the actual loading, so the prompt only gains one line, not
a copy of the skill. A disabled skill is enabled automatically when you attach it, because
disabled skills are not in the agent catalog.

Typing `/` at the start of a word also opens the picker, filtered as you type: `↑`/`↓` move,
`Enter` attaches the selected skill, and `Esc` closes the picker.

### Create a skill from a conversation

**From this chat** sends the last messages to the configured model with a skill-authoring
prompt. The reply becomes an editable draft:

| Field | Purpose |
| --- | --- |
| Name | Skill name; the folder is derived from it (`release-checklist` → `release-checklist/`). |
| Description | One sentence used in the agent catalog. |
| When to use | Optional trigger hint shown after the description. |
| Instructions | The `SKILL.md` body (Markdown). |

Choose **Project** (saved under `<working folder>/.kungfu/skills`) or **Global**
(`~/.kungfu/skills`; also used when no working folder is selected), then **Save skill**.
Saving is explicit: nothing is written until you press it. If a skill with the same name
already exists, the app asks before overwriting. Leave **Insert into the prompt** checked to
attach the new skill right away.

Drafting needs an API key, like the rest of the assistant; a failed or empty draft leaves the
form editable so the skill can still be written by hand.

## Settings UI

Open **Settings → Skills** to manage every discovered skill (project, global,
Claude-compatible and built-in):

- **Folders** — see the global and project skill folders; **Open** shows one in File Explorer.
- **Search and filter** — by name/description/path, scope (Project / Global / Built-in) and
  status (Enabled / Disabled). An **Overridden** tag marks a skill hidden by a higher-priority
  skill with the same name.
- **Per-skill actions** — the pencil opens the built-in **SKILL.md editor** (`Ctrl+S` saves;
  if the file changed on disk since you opened it, the app asks before overwriting; the file's
  line-ending style is kept). The **⋯** menu has:
  - **Open folder** in File Explorer;
  - **Copy to Project / Global** and **Move to Project / Global** (a move keeps the whole
    folder, `.git` included);
  - **Export .zip** (downloads `<skill>.zip`);
  - **Delete…** — after confirmation the folder goes to the **Recycle Bin** on Windows (or
    `~/.kungfu/trash/skills` elsewhere), so it can be restored.
- **Bulk actions** — tick rows (or **Select all** visible rows) to enable, disable or delete
  them together.
- **Enable/disable** a single skill with the checkbox on the right.
- **Import** — **Import skill folder…** or **Import .zip…** (see below).
- **Create example skill** — an editable copy of the built-in `code-review` skill.

Built-in skills are read-only: they can be viewed, disabled, exported or copied (**Make editable
copy** in the editor copies it to the project, or global when no working folder is selected),
but not edited in place, moved or deleted.

## Import a skill folder or .zip

**Import skill folder…** (Settings → Skills) and **Import folder** (composer skill picker) open
the system folder picker. Choose either:

- a skill folder that contains `SKILL.md`, or
- a folder of skills whose immediate subfolders each contain `SKILL.md` (all are imported).

**Import .zip…** accepts an archive with the same layouts (for example one exported with
**Export .zip**). Archives are extracted to a private temp folder first; entries with absolute
paths or `..` are rejected.

Each skill is copied with its bundled files into `<working folder>/.kungfu/skills`, or
`~/.kungfu/skills` when no working folder is selected. The destination folder is named after
the skill's `name` (not the source folder name), so what you see in the list matches the folder.
Symlinks, `.git`, `__pycache__`, `node_modules` and virtual-env folders are skipped; an import
is capped at 2,000 files / 100 MB. Archives with absolute paths, `..`, Windows-reserved names or
symlink entries are rejected. If a skill with the same name already exists, the app asks before
replacing it and the replaced folder is moved to the Recycle Bin / trash. A folder that holds a
differently named skill is never overwritten. The copy is staged first, so a failed import never
leaves a half-written skill.

## Safety

Skills are local instruction text. They do not bypass the normal agent permission model:
any command or script a skill asks the model to run still goes through command approval,
and Agent mode's auto-approval warning still applies. Treat skills from untrusted sources
the same way you would treat untrusted project instructions.

Project skills live in the repository, so cloning a repository also brings its `.kungfu/skills`
and `.claude/skills` with it. The agent catalog labels these as untrusted instruction text;
read them before following them, especially when Agent mode is active.

## Troubleshooting

- **Skill does not appear**: confirm the folder is directly under a skills root and
  contains `SKILL.md`; click **Reload**.
- **Frontmatter is ignored**: make sure the file starts with `---` and the closing `---`
  is on its own line.
- **Wrong skill wins with a duplicate name**: project skills shadow global ones; the
  project path has priority.
- **Resource cannot be loaded**: `load_skill` only reads text files inside the skill
  folder; binary files and paths outside the folder are refused.
