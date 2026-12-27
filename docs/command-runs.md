# Embedded command-run terminal windows (Coding Studio)

## What changed
- Every tracked command tool call is shown as its own **embedded terminal card** inside the current Agent step (not instead of the normal tool row): `run_command`, `run_tests`, `lint`, `create_venv`, `install_packages`, and `visual_test` app-server commands.
- The card shows tool name, exact command, working directory, timeout, live stdout/stderr (stderr is merged into the stream in chronological order), status dot, elapsed timer, exit code, duration and output size.
- **While running**: the card is open by default, streams chunks live, has a `Stop command` button and Copy all. The Agent's main Stop button also kills active command process trees for that run.
- **When finished**: the card always auto-collapses to a one-line summary. Success is green, failure/timeout/error red, intentionally stopped amber. Click its summary to expand the complete output again; the output is not discarded.
- The Agent model still receives its historical tail-truncated `COMMAND_OUTPUT_MAX_BYTES` result plus a compact `command_run_id` note. The browser history stores only metadata + `commandRunId` (not megabytes of output) and fetches the full transcript from the local record API when a card is expanded after reload.

## Full persistence
- Directory: `BASE_DIR/.command_runs/` (for this checkout `C:\Users\zhihe\KFW\.command_runs`).
- `<cmd_id>.json`: tool, command, cwd, description, timeout, status (`running|succeeded|failed|timed_out|stopped|error`), started/finished timestamps, duration_ms, returncode, output_bytes, run_id.
- `<cmd_id>.log`: complete UTF-8 stdout/stderr transcript, never truncated. Timeout/stop still retains all output received before termination.
- Default per-command timeout still comes from the tool (run_command 180s; model can pass a longer timeout). On timeout the process tree is killed, status is `timed_out`, partial log is retained, and the model is told the limit so it can retry with a larger timeout.

## APIs (main Coding Studio server)
- `GET /api/command-run?id=<cmd_id>&offset=0&limit=400000` → metadata + a transcript slice (`total_chars`, `has_more`, `next_offset`). Limit is capped at 2,000,000 chars/request; the UI has Load more output for bigger logs.
- `POST /api/command-run/stop` `{ "id": "<cmd_id>" }` → stops just that running command's process tree; 409 when already finished, 404 for unknown id.
- `POST /api/agent/stop` continues to stop the Agent run and now also stops its active commands (`stopped_commands` count in response).

## Agent context reference tool
New read-only `read_command_run` tool (available in Ask/Agent/Plan; listed in `AGENT_TOOLS`, `PLAN_READ_ONLY_TOOLS`, `_PLANNER_TOOL_NAMES`):
- `id`: the `command_run_id` from a command result (or omit / `latest` for the newest record in this conversation).
- `offset` + `limit`: character paging through the full transcript (default 12,000, max 30,000 chars).
- `query` (+ `max_matches`): case-insensitive line search with line numbers; `max_matches` default 30.
- Invalid/path-like ids are rejected (`cmd_<alnum>` only); the record file has no code execution path.

## Implementation map
- `command_runs.py`: streaming subprocess runner, timeout/stop kill-tree, persistent metadata/log, API record/slice, read/search tool, external record helpers for visual_test.
- `tools/shell_tools.py`: `_run_shell_command` delegates to command_runs; model result includes command_run_id; internal probes use `track=False`.
- `tools/lint_tools.py`: linter availability probes are untracked; actual ruff/flake8/pyflakes commands are tracked as tool `lint`.
- `tools/visual_tools.py`: when an app server command is started by `visual_test`, begin/finish a command run record for it (window is created with the visual test; its app log is populated when the run finishes).
- `server.py`: SSE sink bound around `_run_agent` / `_run_auto_agent`; new command-run GET/stop handlers.
- `agent.py`: `read_command_run` tool definition/dispatch/plan allowlists; run_command description mentions retained transcripts.
- `index.html`: terminal card CSS/JS (`createCommandWindow`, `addStepCommand`, `handleCommandRunEvent`, `loadCommandRunOutput`), `command_run` SSE handling, step serialization of metadata + commandRunId, history restore via API fetch, timer, stop/copy/load-more controls.

## Verification
- `tests/test_command_runs.py`: live SSE ordering (start → chunks → end), merged stdout/stderr, UTF-8, full record tail-vs-log semantics, slice API, query search, latest lookup, timeout + partial log, manual stop kills process, external visual_test record, tool schema/plan allowlist, frontend markers.
- Playwright against the running Coding Studio with a mocked SSE `/chat` stream: observed running card open with live stdout chunk and elapsed timer, then auto-collapsed to `成功 · 2.2s · exit 0` with output retained on manual reopen; no duplicated truncated tool-result row. Restored a saved session message with a commandRunId, opened the card, and verified the transcript fetched from `/api/command-run` through the browser. No real messages were persisted during these tests.
- Full pytest suite: **526 passed**.
