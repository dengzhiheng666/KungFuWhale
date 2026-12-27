# -*- coding: utf-8 -*-
"""Near-real-time polling watcher for a Coding Studio working folder.

The browser starts a watcher to capture a baseline snapshot, then polls it. Each
poll scans the folder, returns only differences since the previous poll, and
stores the new snapshot. No third-party dependency is required; common heavy
internal folders are skipped so polling stays cheap.
"""
import os
import threading
import time
import uuid
from collections import defaultdict
from pathlib import Path

# Internal / dependency trees which would make per-second polling noisy and slow.
IGNORED_DIRS = frozenset({
    ".git", "node_modules", ".venv", "venv", "__pycache__",
    ".pytest_cache", ".mypy_cache", ".ruff_cache", ".kungfu", ".checkpoints", ".checkpoints-trash",
})
WATCH_IDLE_SECONDS = 90
MAX_WATCHERS = 64

_states = {}
_lock = threading.RLock()


class WatchError(Exception):
    def __init__(self, message, code="invalid_request", status=400):
        super().__init__(message)
        self.message = str(message)
        self.code = code
        self.status = status


def snapshot_tree(root):
    """Return {posix relative path: {kind, mtime_ns, size}} for *root*."""
    root = Path(root).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise NotADirectoryError(str(root))
    snapshot = {}
    stack = [(root, "")]
    while stack:
        directory, prefix = stack.pop()
        try:
            entries = list(os.scandir(directory))
        except OSError:
            continue
        for entry in entries:
            try:
                name = entry.name
                rel = (prefix + "/" + name) if prefix else name
                if entry.is_dir(follow_symlinks=False):
                    if name in IGNORED_DIRS:
                        continue
                    snapshot[rel] = {"kind": "dir", "mtime_ns": None, "size": None}
                    stack.append((Path(entry.path), rel))
                elif entry.is_file(follow_symlinks=False):
                    stat = entry.stat(follow_symlinks=False)
                    snapshot[rel] = {
                        "kind": "file", "mtime_ns": int(stat.st_mtime_ns), "size": int(stat.st_size),
                    }
            except OSError:
                continue
    return snapshot


def diff_snapshots(previous, current):
    """Describe changes between two snapshots as rel-path events.

    Event kinds: modified, renamed (rel + old_rel), added, deleted. A file
    deleted and re-added with identical size + mtime_ns in the same poll is
    reported as a rename, which also covers Explorer-style rename operations.
    """
    prev_keys = set(previous)
    next_keys = set(current)
    modified = sorted(
        key for key in (prev_keys & next_keys)
        if previous[key].get("kind") == "file" and current[key].get("kind") == "file"
        and (previous[key].get("mtime_ns") != current[key].get("mtime_ns")
             or previous[key].get("size") != current[key].get("size"))
    )
    added_keys = next_keys - prev_keys
    deleted_keys = prev_keys - next_keys
    added_files = sorted(key for key in added_keys if current[key].get("kind") == "file")
    deleted_files = sorted(key for key in deleted_keys if previous[key].get("kind") == "file")
    deleted_by_signature = defaultdict(list)
    for key in deleted_files:
        info = previous[key]
        deleted_by_signature[(info.get("mtime_ns"), info.get("size"))].append(key)
    used_deleted = set()
    renamed = []
    for new_key in added_files:
        info = current[new_key]
        candidates = [old for old in deleted_by_signature.get((info.get("mtime_ns"), info.get("size")), [])
                      if old not in used_deleted]
        if candidates:
            old_key = candidates[0]
            used_deleted.add(old_key)
            renamed.append((new_key, old_key))
    events = [{"kind": "modified", "rel": key} for key in modified]
    events.extend({"kind": "renamed", "rel": new_key, "old_rel": old_key} for new_key, old_key in renamed)
    renamed_set = {new_key for new_key, _old_key in renamed}
    events.extend({"kind": "added", "rel": key} for key in sorted(added_keys - renamed_set))
    # Deleted folders collapse to their top-most path: removed files have no tree
    # row to badge, and the tree is about to be refreshed anyway.
    deleted_remaining = sorted(
        (key for key in deleted_keys if key not in used_deleted),
        key=lambda key: (key.count("/"), key),
    )
    top_deleted = []
    for key in deleted_remaining:
        if any(key.startswith(parent + "/") for parent in top_deleted):
            continue
        top_deleted.append(key)
    events.extend({"kind": "deleted", "rel": key} for key in sorted(top_deleted))
    return events


def _absolute_event(root, event):
    result = dict(event)
    result["path"] = str(root.joinpath(*event["rel"].split("/")))
    if event.get("old_rel"):
        result["old_path"] = str(root.joinpath(*event["old_rel"].split("/")))
    return result


def _cleanup_locked(now):
    stale = [token for token, state in _states.items() if now - state["last"] > WATCH_IDLE_SECONDS]
    for token in stale:
        _states.pop(token, None)


def start_watch(root):
    if not isinstance(root, str) or not root.strip():
        raise WatchError("The working folder path is missing.", "missing_path")
    try:
        resolved = Path(root).expanduser().resolve(strict=True)
    except FileNotFoundError:
        raise WatchError("The working folder no longer exists.", "not_found", 404)
    except OSError as exc:
        raise WatchError("Cannot access the working folder: %s" % exc, "permission_denied", 403)
    if not resolved.is_dir():
        raise WatchError("The working folder is not a directory.", "not_folder")
    try:
        snapshot = snapshot_tree(resolved)
    except OSError as exc:
        raise WatchError("Cannot read the working folder: %s" % exc, "permission_denied", 403)
    token = uuid.uuid4().hex
    now = time.monotonic()
    with _lock:
        _cleanup_locked(now)
        if len(_states) >= MAX_WATCHERS:
            oldest = min(_states, key=lambda key: _states[key]["last"])
            _states.pop(oldest, None)
        _states[token] = {"root": resolved, "snapshot": snapshot, "last": now}
    return {"ok": True, "token": token, "count": len(snapshot)}


def poll_watch(token):
    if not isinstance(token, str) or not token.strip():
        raise WatchError("The watcher token is missing.", "missing_token")
    with _lock:
        state = _states.get(token)
        if state is None:
            raise WatchError("The folder watcher has expired. Start it again.", "watch_expired", 404)
        root = state["root"]
        try:
            current = snapshot_tree(root)
        except OSError:
            _states.pop(token, None)
            raise WatchError("The working folder no longer exists.", "not_found", 404)
        changes = [_absolute_event(root, event) for event in diff_snapshots(state["snapshot"], current)]
        state["snapshot"] = current
        state["last"] = time.monotonic()
        count = len(current)
    return {"ok": True, "changes": changes, "count": count}


def stop_watch(token):
    with _lock:
        stopped = bool(token and _states.pop(token, None) is not None)
    return {"ok": True, "stopped": stopped}


def reset_for_tests():
    with _lock:
        _states.clear()
