# Process-grouped work steps

The main chat shows work steps inside the process they belong to instead of a separate
`N 步骤` box.

## Behaviour

- Every user prompt starts its own process box immediately. Until the Agent reports a phase
  plan (or when a plain Ask reply never reports one), one implicit **处理本次请求 / Responding to
  this request** process owns that reply's work steps.
- `progress_write` phases are the processes. Each process row is an expandable group containing
  only its own model steps (reasoning, tool calls/results, command terminal cards and prompts).
- While running, the current process is expanded and only its newest step row is visible and
  expanded. All other steps of that process live behind one **展开 N 个已折叠步骤 / Show N folded
  steps** summary row (the label switches to **收起这 N 个步骤 / Hide these N steps** when open).
  Expanding the summary lets the user inspect earlier steps; when the next step
  starts the summary closes again and only the new current step stays visible.
- Finishing a process (`completed`/`blocked`) collapses the process and all its steps. Opening
  a completed or historical process shows its steps behind the same folded summary row; clicking
  that row reveals the steps (each still individually collapsible).
- Clicking a process or step header reopens it at any time. When the run finishes the whole
  process box folds; reopening the box keeps individual processes folded until clicked.
- A fresh +New prompt never shares a process box with the previous reply.

## Durations and Chinese step summaries

- Each step row shows its elapsed time on the right (`—` when an old record has no timestamp);
  each process row shows its accumulated in-progress time alongside its step count. Running steps
  and running processes tick once a second in the page; the values freeze when the step/process
  ends or the run stops. Step time runs from its `step_start` to the next step (or run end) and
  includes thinking and tool execution. Process time is the sum of intervals spent in
  `in_progress`, so a phase that is reopened keeps its earlier time. The dash is state-labelled
  for assistive tech/hover: pending process = `尚未开始 / Not started yet`, legacy history without
  timestamps = `用时未记录 / Duration not recorded`. Duration formatting rounds once and carries
  seconds/minutes (no invalid `60s` rollover labels).
- Durations are persisted (`startedAtMs`/`durationMs` on steps; `startedAtMs`/`durationMs` on
  phases) and restored from local/server history; legacy data without timestamps stays `—`.
- When the UI language is Chinese, each step row shows a compact deterministic Chinese summary
  generated locally from its tool calls and arguments (for example `写入 医/scripts/a.py`,
  `读取 README.md`, `搜索 医 甲骨文`, `运行脚本 foo.py`, `更新进程计划`). Steps with no tools
  show `思考并生成答复`. English UI keeps the original tool-name meta. This uses no extra model
  calls and updates immediately as each tool call arrives.

## Long phases and scrolling

- The floating down-arrow visibility is now synchronized from the scroll position, content
  mutations, process-box open/close changes and chat size changes (coalesced to an animation
  frame) instead of only from `scroll` events. Button visibility uses a strict few-pixel bottom
  threshold (separate from the 80px auto-follow threshold). Long phases therefore keep the button
  visible whenever meaningful content remains below, wheel scrolling over the button still
  forwards to the chat, and clicking it reaches the real scroll maximum. `.chat`/`.chat-column`
  also have explicit `min-height: 0` bounds.
- Regression coverage in `tests/test_process_groups.py` includes a 45-step running phase: folded
  steps, live ticking timers, Chinese summaries, wheel/button scrolling to the bottom, manual
  fold expansion and automatic refold when step 46 arrives.

## Updating and history

- `agent._set_progress()` keeps stable `id`s for phases across full-plan rewrites: explicit ids
  first, then the same normalized title, then the same position. Removed phases leave the active
  run plan but their browser-side groups are never discarded if they already own steps.
- The browser reconciles `progress` updates against existing groups by id, falling back to
  title/position for older streams without ids. Removed groups with steps become **历史 / History**
  groups at the end of the list. Empty ephemeral phases may disappear; no step is deleted.
- Empty or malformed `progress` payloads are ignored without throwing. Updating a group's title,
  detail, model or status never re-parents or drops its steps.
- Steps persist `phaseId`; assistant messages persist their process groups (including historical
  ones) through local history, the server chat-history backup and live snapshots.
- Older saved messages that only have parallel `phases` and `steps` arrays are migrated on load:
  those ungrouped steps are kept, collapsed under an implicit **历史步骤 / Earlier steps** history
  group rather than guessed into a phase.

## Implementation map

- `agent.py`: stable phase ids in `_set_progress`, returned to callers that emit `progress`/plan
  events.
- `index.html`: process data helpers (`normalizeProcessData`, `applyProgressUpdate`,
  `phaseForStep`, `finalizeProcessStatuses`, `syncPhaseTimers`, `syncPhaseStepLayout`), grouped
  process DOM, nested step rendering/folding, deterministic Chinese summaries, live durations
  and synced scroll controls; `phaseId`/timing fields in step serialization and history
  normalization.
- `tests/test_process_groups.py`: backend id stability plus an isolated headless-browser flow
  covering default-process adoption, auto-fold on new step/completed process, removed process
  history, live background updates, a second user prompt, reload persistence and legacy history,
  plus the long-phase scroll/fold regression.
