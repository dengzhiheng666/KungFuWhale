# -*- coding: utf-8 -*-
"""Persistent command-run records for the Coding Studio Agent.

Every tracked shell command gets a compact ID, a live SSE transcript, and a full
local log on disk.  The Agent sees the usual truncated tool result plus the record
ID; it can call ``read_command_run`` later to page through or search the complete
stdout/stderr transcript.  The chat UI renders each record as an embedded terminal
card that is open while running and auto-collapses to a summary when finished.

Records live in ``BASE_DIR/.command_runs`` as:
  <id>.json  — metadata and status
  <id>.log   — raw UTF-8 stdout/stderr transcript (full, never truncated)
"""
from __future__ import annotations

import codecs
import contextlib
import contextvars
import json
import os
import re
import signal
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import common
import config

try:
    from common import CREATE_NO_WINDOW, IS_WIN
except Exception:  # pragma: no cover - test stubs
    CREATE_NO_WINDOW = 0
    IS_WIN = os.name == "nt"


def _num(value, default=0, cast=int):
    try:
        if value is None or value == "":
            return default
        return cast(value)
    except Exception:
        return default

RUN_ROOT = common.BASE_DIR / ".command_runs"
_ID_RE = re.compile(r"^cmd_[A-Za-z0-9]+$")

# Context-local sink bound by the HTTP Agent entry point. The dict carries the SSE
# writer and the Agent run id. Reader threads receive a copied callable, so they
# can emit live chunks without relying on context propagation.
_SINK: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar("kfw_command_sink", default=None)
_LAST: contextvars.ContextVar[dict[str, Any] | None] = contextvars.ContextVar("kfw_last_command_record", default=None)

_ACTIVE: dict[str, dict[str, Any]] = {}
_ACTIVE_LOCK = threading.Lock()
_DISK_LOCK = threading.RLock()


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _new_id() -> str:
    return "cmd_" + uuid.uuid4().hex[:14]


def _paths(rid: str) -> tuple[Path, Path] | None:
    if not _ID_RE.match(str(rid or "")):
        return None
    root = Path(RUN_ROOT)
    return root / (rid + ".json"), root / (rid + ".log")


def _save_meta(meta: dict[str, Any]) -> None:
    pair = _paths(meta.get("id", ""))
    if not pair:
        return
    jpath, _ = pair
    try:
        with _DISK_LOCK:
            jpath.parent.mkdir(parents=True, exist_ok=True)
            tmp = jpath.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, jpath)
    except OSError:
        pass


def _read_meta(rid: str) -> dict[str, Any] | None:
    pair = _paths(rid)
    if not pair:
        return None
    try:
        return json.loads(pair[0].read_text(encoding="utf-8") or "{}")
    except Exception:
        return None


def _read_log(rid: str) -> str:
    pair = _paths(rid)
    if not pair:
        return ""
    try:
        return pair[1].read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def latest_record_id(run_id: str | None = None) -> str | None:
    """Return the newest record id, preferring the current Agent run if one is bound."""
    try:
        root = Path(RUN_ROOT)
        if not root.is_dir():
            return None
        if run_id is None:
            sink = _SINK.get()
            run_id = (sink or {}).get("run_id") or None
        best: tuple[float, str] | None = None
        for p in root.glob("cmd_*.json"):
            rid = p.stem
            if not _ID_RE.match(rid):
                continue
            try:
                meta = json.loads(p.read_text(encoding="utf-8") or "{}")
            except Exception:
                continue
            if run_id and str(meta.get("run_id") or "") != str(run_id):
                continue
            score = float(meta.get("started_epoch") or p.stat().st_mtime)
            if best is None or score > best[0]:
                best = (score, rid)
        return best[1] if best else None
    except Exception:
        return None


@contextlib.contextmanager
def bind_stream(wfile: Any, run_id: str | None = None) -> Iterator[None]:
    """Bind the current Agent thread to an SSE writer and run id."""
    def emit(event: dict[str, Any]) -> None:
        try:
            common.sse(wfile, event)
        except Exception:
            # The command must finish and be recorded even if the browser went away.
            pass

    token = _SINK.set({"run_id": str(run_id or ""), "emit": emit})
    try:
        yield
    finally:
        _SINK.reset(token)


def _emit(ev: dict[str, Any], sink: dict[str, Any] | None = None) -> None:
    try:
        target = sink or _SINK.get()
        if target:
            target["emit"](ev)
    except Exception:
        pass


def last_record() -> dict[str, Any] | None:
    return _LAST.get()


def _active_remove(rid: str) -> None:
    with _ACTIVE_LOCK:
        _ACTIVE.pop(rid, None)


def _kill_tree(proc: subprocess.Popen[Any]) -> None:
    try:
        pid = int(proc.pid)
    except Exception:
        return
    try:
        if IS_WIN:
            subprocess.run(
                ["taskkill", "/F", "/T", "/PID", str(pid)],
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=8, creationflags=CREATE_NO_WINDOW,
            )
        else:
            try:
                os.killpg(os.getpgid(pid), signal.SIGTERM)
            except Exception:
                proc.terminate()
            try:
                proc.wait(timeout=2)
            except Exception:
                try:
                    os.killpg(os.getpgid(pid), signal.SIGKILL)
                except Exception:
                    proc.kill()
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def stop(record_id: str) -> bool:
    """Ask a running command to stop (kills the process tree). False if not running."""
    rid = str(record_id or "").strip()
    if not _ID_RE.match(rid):
        return False
    with _ACTIVE_LOCK:
        active = _ACTIVE.get(rid)
    if not active:
        return False
    active["stop_event"].set()
    proc = active.get("proc")
    if proc is not None:
        threading.Thread(target=_kill_tree, args=(proc,), daemon=True).start()
    return True


def stop_for_run(run_id: str) -> int:
    """Stop all active commands that belong to a given Agent run (main Stop button)."""
    run_id = str(run_id or "")
    if not run_id:
        return 0
    with _ACTIVE_LOCK:
        items = [a for a in _ACTIVE.values() if str(a.get("run_id") or "") == run_id]
    for active in items:
        active["stop_event"].set()
        proc = active.get("proc")
        if proc is not None:
            threading.Thread(target=_kill_tree, args=(proc,), daemon=True).start()
    return len(items)


def _truncate_tail(text: str, max_bytes: int) -> str:
    try:
        return common._truncate_for_model(text, max_bytes, keep="tail")
    except Exception:
        raw = text.encode("utf-8", errors="replace")
        if len(raw) <= max_bytes:
            return text
        return raw[-max_bytes:].decode("utf-8", errors="replace")


def run_shell_command(
    command: str,
    cwd: str | Path,
    *,
    timeout: int | float = 180,
    env: dict[str, str] | None = None,
    tool_name: str = "run_command",
    description: str = "",
    track: bool = True,
):
    """Run a shell command, streaming and recording the full transcript.

    Returns the legacy ``(returncode, output_for_model)`` tuple.  The model output
    keeps the familiar tail truncation; the record/log preserves everything.
    """
    timeout = max(1, int(_num(timeout, 180, int)))
    if not track:
        try:
            proc = subprocess.run(
                command, cwd=str(cwd), shell=True,
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=timeout, env=env or os.environ.copy(),
                creationflags=CREATE_NO_WINDOW if IS_WIN else 0,
            )
            out = (proc.stdout or "").rstrip()
            err = (proc.stderr or "").rstrip()
            merged = out
            if err:
                merged = (merged + "\n" if merged else "") + err
            merged = _truncate_tail(merged, config.COMMAND_OUTPUT_MAX_BYTES)
            return proc.returncode, merged
        except subprocess.TimeoutExpired:
            return -1, "Command timed out (exceeded %d seconds)" % timeout
        except Exception as e:
            return -1, "Command execution failed: " + str(e)

    sink = _SINK.get()
    run_id = (sink or {}).get("run_id") or ""
    rid = _new_id()
    started_epoch = time.time()
    started_mono = time.monotonic()
    jpath, lpath = _paths(rid)  # type: ignore[misc]
    try:
        lpath.parent.mkdir(parents=True, exist_ok=True)
        log_fh = lpath.open("wb")
    except Exception as e:
        return -1, "Command execution failed: " + str(e)

    meta: dict[str, Any] = {
        "id": rid, "tool": tool_name or "run_command", "command": command,
        "cwd": str(cwd), "description": description or "",
        "timeout_sec": timeout, "status": "running",
        "started_at": _now_iso(), "started_epoch": started_epoch,
        "finished_at": None, "duration_ms": None, "returncode": None,
        "output_bytes": 0, "run_id": run_id,
    }
    _save_meta(meta)
    _emit({"type": "command_run", "phase": "start", "id": rid,
           "tool": meta["tool"], "command": command, "cwd": str(cwd),
           "description": description or "", "timeout_sec": timeout,
           "started_at": meta["started_at"], "run_id": run_id}, sink)

    proc: subprocess.Popen[Any] | None = None
    done = threading.Event()
    full_parts: list[str] = []
    reader_error: list[str] = []
    active: dict[str, Any] = {"stop_event": threading.Event(), "proc": None, "rid": rid, "run_id": run_id}
    try:
        proc = subprocess.Popen(
            command, cwd=str(cwd), shell=True, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            env=env or os.environ.copy(), bufsize=0,
            creationflags=CREATE_NO_WINDOW if IS_WIN else 0,
            start_new_session=(not IS_WIN),
        )
        active["proc"] = proc
        with _ACTIVE_LOCK:
            _ACTIVE[rid] = active

        fd = proc.stdout.fileno() if proc.stdout is not None else None

        def reader() -> None:
            dec = codecs.getincrementaldecoder("utf-8")("replace")
            try:
                while True:
                    if fd is None:
                        break
                    b = os.read(fd, 8192)
                    if not b:
                        break
                    try:
                        log_fh.write(b)
                        log_fh.flush()
                    except Exception:
                        pass
                    text = dec.decode(b)
                    if text:
                        full_parts.append(text)
                        _emit({"type": "command_run", "phase": "chunk", "id": rid,
                               "text": text, "stream": "stdout"}, sink)
                rest = dec.decode(b"", final=True)
                if rest:
                    full_parts.append(rest)
                    _emit({"type": "command_run", "phase": "chunk", "id": rid,
                           "text": rest, "stream": "stdout"}, sink)
            except Exception as exc:  # reader failure should not kill command
                reader_error.append(str(exc))
            finally:
                done.set()

        rt = threading.Thread(target=reader, name="kfw-command-reader-" + rid, daemon=True)
        rt.start()

        stop_reason: str | None = None
        while not done.is_set():
            if active["stop_event"].is_set():
                stop_reason = "stopped"
                break
            if time.monotonic() - started_mono > timeout:
                stop_reason = "timed_out"
                break
            done.wait(0.05)

        if stop_reason:
            _kill_tree(proc)
            # Wait for the reader to drain EOF; if a descendant inherited the pipe and
            # keeps it open, do not hang the Agent indefinitely on the log reader.
            done.wait(timeout=3.0)
            try:
                proc.wait(timeout=3.0)
            except Exception:
                pass
        else:
            # The pipe reached EOF. Ensure the shell process is reaped.
            try:
                proc.wait(timeout=3.0)
            except Exception:
                _kill_tree(proc)
                try:
                    proc.wait(timeout=2.0)
                except Exception:
                    pass

        try:
            rt.join(timeout=2.0)
        except Exception:
            pass
    except Exception as exc:
        # Popen/spawn failure: still finish the record with an actionable error.
        if proc is not None:
            _kill_tree(proc)
        try:
            done.wait(timeout=1.0)
        except Exception:
            pass
        full_parts.append("")
        reader_error.append(str(exc))
        stop_reason = "spawn_error"
    finally:
        try:
            log_fh.close()
        except Exception:
            pass

    full_text = "".join(full_parts)
    duration_ms = int(max(0.0, time.monotonic() - started_mono) * 1000)
    returncode: int | None = proc.returncode if proc is not None else None
    status = "succeeded"
    if stop_reason == "timed_out":
        status = "timed_out"; returncode = -1
        model_source = "Command timed out (exceeded %d seconds)" % timeout
    elif stop_reason == "stopped":
        status = "stopped"; returncode = proc.returncode if proc is not None and proc.returncode is not None else -1
        model_source = "Command stopped by user"
    elif stop_reason == "spawn_error" or proc is None:
        status = "error"; returncode = -1
        model_source = "Command execution failed: " + (reader_error[-1] if reader_error else "could not start process")
    elif returncode == 0:
        status = "succeeded"; model_source = full_text.rstrip()
    else:
        status = "failed"; model_source = full_text.rstrip()
    # Keep the historical tail-truncated tool result; full content stays in <id>.log.
    model_output = _truncate_tail(model_source, config.COMMAND_OUTPUT_MAX_BYTES)

    meta.update({
        "status": status, "finished_at": _now_iso(), "duration_ms": duration_ms,
        "returncode": returncode, "output_bytes": int(lpath.stat().st_size) if lpath.exists() else len(full_text.encode("utf-8")),
    })
    _save_meta(meta)
    _active_remove(rid)
    _emit({"type": "command_run", "phase": "end", "id": rid,
           "tool": meta["tool"], "status": status, "returncode": returncode,
           "duration_ms": duration_ms, "output_bytes": meta["output_bytes"],
           "started_at": meta["started_at"], "finished_at": meta["finished_at"]}, sink)
    _LAST.set(meta)
    return (returncode if returncode is not None else -1), model_output


def has_sink() -> bool:
    return _SINK.get() is not None


def begin_external_command(command: str, cwd: str | Path, *, tool_name: str = "visual_test",
                           description: str = "", timeout_sec: int | None = None) -> str | None:
    """Start a command *record* for a process managed by another tool (visual_test app server).

    The caller is responsible for running the process and calling ``finish_external_command``.
    Live chunks are delivered at finish time from the captured log.
    """
    if _SINK.get() is None:
        return None
    rid = _new_id()
    jpath, lpath = _paths(rid)  # type: ignore[misc]
    try:
        lpath.parent.mkdir(parents=True, exist_ok=True)
        lpath.write_bytes(b"")
    except Exception:
        return None
    sink = _SINK.get()
    meta: dict[str, Any] = {
        "id": rid, "tool": tool_name or "visual_test", "command": command,
        "cwd": str(cwd), "description": description or "",
        "timeout_sec": int(timeout_sec) if timeout_sec is not None else None,
        "status": "running", "started_at": _now_iso(), "started_epoch": time.time(),
        "finished_at": None, "duration_ms": None, "returncode": None,
        "output_bytes": 0, "run_id": (sink or {}).get("run_id") or "",
    }
    _save_meta(meta)
    _emit({"type": "command_run", "phase": "start", "id": rid, "tool": meta["tool"],
           "command": command, "cwd": str(cwd), "description": description or "",
           "timeout_sec": timeout_sec, "started_at": meta["started_at"],
           "run_id": meta["run_id"]}, sink)
    return rid


def finish_external_command(rid: str | None, output: str, *, status: str = "succeeded",
                            returncode: int = 0) -> None:
    """Finish a record created by begin_external_command, writing its full transcript and end event."""
    if not rid:
        return
    meta = _read_meta(rid)
    if not meta:
        return
    jpath, lpath = _paths(rid)  # type: ignore[misc]
    output = str(output or "")
    try:
        with _DISK_LOCK:
            lpath.write_text(output, encoding="utf-8", errors="replace")
    except Exception:
        pass
    duration_ms = int(max(0.0, time.time() - float(meta.get("started_epoch") or time.time())) * 1000)
    meta.update({"status": status, "finished_at": _now_iso(), "duration_ms": duration_ms,
                 "returncode": returncode, "output_bytes": len(output.encode("utf-8", errors="replace"))})
    _save_meta(meta)
    sink = _SINK.get()
    # Chunk big logs so a single SSE line is not huge.
    for i in range(0, len(output), 16000):
        _emit({"type": "command_run", "phase": "chunk", "id": rid, "text": output[i:i + 16000], "stream": "stdout"}, sink)
    _emit({"type": "command_run", "phase": "end", "id": rid, "tool": meta.get("tool"),
           "status": status, "returncode": returncode, "duration_ms": duration_ms,
           "output_bytes": meta["output_bytes"], "started_at": meta.get("started_at"),
           "finished_at": meta.get("finished_at")}, sink)
    _LAST.set(meta)


def result_note(meta: dict[str, Any] | None) -> str:
    """Compact record reference appended to the model-facing tool result."""
    if not meta or not meta.get("id"):
        return ""
    return ("\n\n[command_run_id: %s | status: %s | exit: %s | %.1fs | "
            "full transcript retained locally; call read_command_run(id=\"%s\", ...) to inspect or search it later]") % (
        meta.get("id"), meta.get("status") or "unknown", meta.get("returncode"),
        (float(meta.get("duration_ms") or 0) / 1000.0), meta.get("id"))


def fit_result_with_note(text: str, meta: dict[str, Any] | None, limit_bytes: int | None = None) -> str:
    """Append the record note while keeping the legacy model-output byte ceiling."""
    if not meta:
        return text
    note = result_note(meta)
    limit = int(limit_bytes or config.COMMAND_OUTPUT_MAX_BYTES)
    reserve = len(note.encode("utf-8")) + 8
    if limit > reserve + 64:
        # Truncate the already-truncated text only if adding the note would exceed the cap.
        if len(text.encode("utf-8")) + reserve > limit:
            text = _truncate_tail(text, max(64, limit - reserve))
    return text + note


def get_record(record_id: str) -> dict[str, Any] | None:
    rid = str(record_id or "").strip()
    if rid == "latest":
        rid = latest_record_id() or ""
    meta = _read_meta(rid)
    return meta


def api_record(record_id: str, *, offset: int = 0, limit: int = 400000) -> dict[str, Any] | None:
    rid = str(record_id or "").strip()
    meta = _read_meta(rid)
    if not meta:
        return None
    offset = max(0, int(_num(offset, 0, int)))
    limit = max(1, min(2000000, int(_num(limit, 400000, int))))
    text = _read_log(rid)
    total = len(text)
    part = text[offset:offset + limit]
    nxt = offset + len(part)
    return {"ok": True, "record": meta, "output": part, "total_chars": total,
            "offset": offset, "limit": limit, "next_offset": nxt,
            "has_more": nxt < total}


def tool_read_command_run(args: dict[str, Any] | None) -> str:
    """Read-only Agent tool: page through or search a saved command transcript."""
    args = args or {}
    rid = str(args.get("id") or "latest").strip()
    if rid == "latest":
        rid = latest_record_id() or ""
    meta = _read_meta(rid)
    if not meta:
        return ("Error: command run record not found. "
                "Use the command_run_id shown after a previous command result, or id=\"latest\".")
    text = _read_log(rid)
    query = str(args.get("query") or "").strip()
    header = "\n".join([
        "Command run %s" % rid,
        "Tool: %s" % meta.get("tool", ""),
        "Status: %s | exit: %s | duration: %sms | output: %s bytes" % (
            meta.get("status"), meta.get("returncode"), meta.get("duration_ms"), meta.get("output_bytes")),
        "Started: %s" % meta.get("started_at", ""),
        "Working directory: %s" % meta.get("cwd", ""),
        "Command: %s" % meta.get("command", ""),
    ])
    if query:
        lines = text.splitlines()
        hits = [i for i, line in enumerate(lines) if query.casefold() in line.casefold()]
        cap = max(1, min(60, int(_num(args.get("max_matches", 30), 30, int))))
        if not hits:
            return header + "\n\nNo lines matched %r in the saved transcript (%d chars)." % (query, len(text))
        body = "\n".join("%5d: %s" % (i + 1, lines[i][:1000]) for i in hits[:cap])
        more = ("\n... %d more matching line(s); narrow the query or use offset/limit." % (len(hits) - cap)) if len(hits) > cap else ""
        return header + "\n\nSearch %r — %d matching line(s), showing %d:\n%s%s" % (query, len(hits), min(cap, len(hits)), body, more)
    total = len(text)
    offset = max(0, min(total, int(_num(args.get("offset", 0), 0, int))))
    limit = max(200, min(30000, int(_num(args.get("limit", 12000), 12000, int))))
    part = text[offset:offset + limit]
    end = offset + len(part)
    more = ""
    if end < total:
        more = "\n... [%d more chars; call read_command_run(id=\"%s\", offset=%d, limit=%d) to continue]" % (
            total - end, rid, end, limit)
    else:
        more = "\n... [end of transcript — %d chars total]" % total
    return header + "\n\n--- output [chars %d–%d] ---\n%s%s" % (offset, end, part, more)
