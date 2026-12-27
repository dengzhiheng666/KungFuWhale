# -*- coding: utf-8 -*-
"""Working-folder checkpoints: snapshot, list, restore, and delete.

Snapshots live inside the working folder itself, under
``<working folder>/.checkpoints/<checkpoint id>/...`` with a per-folder
``.checkpoints/index.json``. Keeping them next to the project puts the copies on
the same drive as the project; the directory is excluded from snapshot walks,
file listings and the workspace watcher.

Batch deletion is non-blocking: checkpoint directories are atomically renamed
into a hidden, excluded ``.checkpoints-trash`` folder, the index is updated
immediately, and the physical tree is removed by a background cleanup thread.
"""
import json
import os
import re
import shutil
import threading
import time
import uuid
from pathlib import Path

from tools.db_tools import _db_statement_is_read

CHECKPOINT_DIR_NAME = ".checkpoints"
CHECKPOINT_TRASH_DIR_NAME = ".checkpoints-trash"
CHECKPOINT_EXCLUDE_DIRS = {
    ".git", ".venv", "venv", "env", "node_modules", "__pycache__",
    ".idea", ".vscode", CHECKPOINT_DIR_NAME, CHECKPOINT_TRASH_DIR_NAME,
}
# In Agent mode, the following tools add/delete/modify files in the working folder;
# an auto checkpoint is created before the first execution of these tools, so the user can restore with one click.
AUTO_CHECKPOINT_MODIFY_TOOLS = {"write_file", "edit_file", "delete_file", "create_directory",
                              "text_to_speech", "compose_media"}


def _tool_call_modifies(name, arguments):
    """Determine whether a tool call will modify the working folder contents (used to decide whether to auto-create a checkpoint).

    db_query is judged by whether the SQL is a read or a write; other tools are judged by tool name.
    """
    if name in AUTO_CHECKPOINT_MODIFY_TOOLS:
        return True
    if name == "db_query":
        try:
            args = json.loads(arguments or "{}")
        except Exception:
            args = {}
        return not _db_statement_is_read(args.get("sql") or "")
    return False


_CHECKPOINT_LOCK = threading.Lock()
_CHECKPOINT_ID_RE = re.compile(r"^[0-9a-f]{32}$")
_TRASH_THREADS = set()
_ACTIVE_TRASH_BATCHES = set()
_TRASH_THREADS_LOCK = threading.Lock()


def _valid_checkpoint_id(cid):
    """Checkpoint ids are uuid4 hex strings; nothing else may address the snapshot folders."""
    return bool(_CHECKPOINT_ID_RE.fullmatch(str(cid or "").strip()))


def _checkpoint_id_list(ids):
    """Normalise one id / an iterable of ids into an ordered, de-duplicated list."""
    if isinstance(ids, str):
        ids = [ids]
    ordered = []
    for raw in ids or []:
        cid = str(raw or "").strip()
        if cid and cid not in ordered:
            ordered.append(cid)
    return ordered


def checkpoint_folder(folder, create=False):
    """Return this working folder's own checkpoint store: ``<folder>/.checkpoints``.

    With create=True the store directory is created when missing (used by the UI's
    "open checkpoint folder" button before the first snapshot exists).
    """
    target = Path(folder).expanduser().resolve() / CHECKPOINT_DIR_NAME
    if create:
        target.mkdir(parents=True, exist_ok=True)
    return target


def _checkpoint_trash_root(folder):
    """Hidden staging area on the same drive for snapshots awaiting background deletion."""
    return Path(folder).expanduser().resolve() / CHECKPOINT_TRASH_DIR_NAME


def _remove_tree_with_retries(path, attempts=6, delay=0.15):
    """Best-effort removal for a staged snapshot; retry transient Windows sharing locks."""
    path = Path(path)
    for attempt in range(max(1, attempts)):
        if not path.exists():
            return True
        try:
            shutil.rmtree(path)
        except FileNotFoundError:
            return True
        except OSError:
            pass
        if not path.exists():
            return True
        if attempt + 1 < attempts:
            time.sleep(delay * (2 ** attempt))
    shutil.rmtree(path, ignore_errors=True)
    return not path.exists()


def _cleanup_trash_batch(batch, trash_root):
    """Delete one staged batch and prune the hidden trash root when it becomes empty."""
    _remove_tree_with_retries(batch)
    try:
        Path(trash_root).rmdir()
    except OSError:
        pass


def _schedule_trash_cleanup(folder, batch):
    """Start (and track) one daemon cleanup thread per staged batch without blocking the API."""
    trash_root = _checkpoint_trash_root(folder)
    batch = Path(batch)
    key = os.path.normcase(os.path.abspath(str(batch)))
    holder = {}
    with _TRASH_THREADS_LOCK:
        if key in _ACTIVE_TRASH_BATCHES:
            return
        _ACTIVE_TRASH_BATCHES.add(key)

        def run():
            try:
                _cleanup_trash_batch(batch, trash_root)
            finally:
                with _TRASH_THREADS_LOCK:
                    _ACTIVE_TRASH_BATCHES.discard(key)
                    _TRASH_THREADS.discard(holder.get("thread"))

        thread = threading.Thread(target=run, name="kfw-checkpoint-trash", daemon=True)
        holder["thread"] = thread
        _TRASH_THREADS.add(thread)
    thread.start()


def _sweep_checkpoint_trash(folder):
    """Resume cleanup only for committed/orphaned staged batches, never for live or recovery data.

    The live index is inspected under the same lock used by delete/rollback. A batch holding any
    snapshot id still referenced by the index may be an in-flight delete, a failed rollback kept
    for recovery, or another uncommitted state; leave it untouched. Only valid 32-hex batch names
    created by this module are considered, so unrelated folders inside the hidden area survive.
    """
    trash_root = _checkpoint_trash_root(folder)
    if not trash_root.is_dir():
        return
    safe_batches = []
    with _CHECKPOINT_LOCK:
        live_ids = _live_checkpoint_ids_for_sweep(folder)
        if live_ids is None:
            return
        try:
            children = list(trash_root.iterdir())
        except OSError:
            return
        for child in children:
            try:
                if not child.is_dir() or not _valid_checkpoint_id(child.name):
                    continue
                staged_ids = [entry.name for entry in child.iterdir() if entry.is_dir()]
            except OSError:
                continue
            # An empty batch is safe to remove. A non-empty batch is committed only when none
            # of its staged snapshot ids remain in the live index.
            if not staged_ids or not any(cid in live_ids for cid in staged_ids):
                safe_batches.append(child)
    for child in safe_batches:
        _schedule_trash_cleanup(folder, child)
    try:
        trash_root.rmdir()
    except OSError:
        pass


def _live_checkpoint_ids_for_sweep(folder):
    """Return ids from a strictly parsed index, or None on an index error (fail closed)."""
    path = checkpoint_folder(folder) / "index.json"
    try:
        if not path.exists():
            return set()
        data = json.loads(path.read_text(encoding="utf-8") or "[]")
        if not isinstance(data, list):
            return None
        return {str(entry.get("id") or "") for entry in data if isinstance(entry, dict)}
    except Exception:
        return None


def _wait_for_trash_cleanup(timeout=10.0):
    """Wait for background checkpoint trash cleanup (used by tests and orderly shutdowns)."""
    deadline = time.monotonic() + max(0.0, float(timeout))
    while True:
        with _TRASH_THREADS_LOCK:
            pending = list(_TRASH_THREADS)
        if not pending:
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        pending[0].join(timeout=min(0.2, remaining))


def _load_checkpoint_index(folder):
    """Read one working folder's checkpoint entries from its own store."""
    try:
        path = checkpoint_folder(folder) / "index.json"
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8") or "[]")
            if isinstance(data, list):
                return [entry for entry in data if isinstance(entry, dict)]
    except Exception:
        pass
    return []


def _save_checkpoint_index(folder, entries):
    root = checkpoint_folder(folder, create=True)
    tmp = root / "index.json.tmp"
    tmp.write_text(json.dumps(entries, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(root / "index.json")


def _snapshot_folder(folder, dest):
    """Recursively copy folder to dest, skipping excluded directories, returning the number of copied files."""
    folder = Path(folder)
    dest = Path(dest)
    count = 0
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in CHECKPOINT_EXCLUDE_DIRS)
        rel_root = Path(root).relative_to(folder)
        for name in files:
            src = Path(root) / name
            dst = dest / rel_root / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
            count += 1
    return count


def _prune_empty_dirs(folder):
    """Delete empty directories left after snapshot restore (does not touch excluded directories, and does not delete the root)."""
    folder = Path(folder)
    for root, dirs, files in os.walk(folder):
        for name in dirs:
            if name in CHECKPOINT_EXCLUDE_DIRS:
                continue
            p = Path(root) / name
            try:
                p.rmdir()  # Only empty directories can be removed
            except OSError:
                pass


def _restore_snapshot(folder, src):
    """Restore the working folder to the state of snapshot src: delete added files, overwrite modified files, and recreate deleted files."""
    folder = Path(folder)
    src = Path(src)

    # Set of relative file paths in the snapshot (POSIX style)
    snapshot_files = set()
    for root, dirs, files in os.walk(src):
        rel_root = Path(root).relative_to(src)
        for name in files:
            snapshot_files.add((rel_root / name).as_posix())

    # 1) Delete files in the current folder that do not exist in the snapshot (skip excluded directories)
    for root, dirs, files in os.walk(folder):
        dirs[:] = sorted(d for d in dirs if d not in CHECKPOINT_EXCLUDE_DIRS)
        rel_root = Path(root).relative_to(folder)
        for name in files:
            if (rel_root / name).as_posix() not in snapshot_files:
                try:
                    (Path(root) / name).unlink()
                except OSError:
                    pass

    # 2) Overwrite / recreate files from the snapshot
    for root, dirs, files in os.walk(src):
        rel_root = Path(root).relative_to(src)
        for name in files:
            src_file = Path(root) / name
            dst_file = folder / rel_root / name
            dst_file.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src_file, dst_file)

    # 3) Clean up empty directories that do not exist in the snapshot
    _prune_empty_dirs(folder)


def _create_checkpoint(folder, label, auto=False):
    folder = Path(folder).expanduser().resolve()
    if not folder.is_dir():
        raise FileNotFoundError("Folder does not exist: " + str(folder))
    cid = uuid.uuid4().hex
    root = checkpoint_folder(folder, create=True)
    dest = root / cid
    with _CHECKPOINT_LOCK:
        try:
            file_count = _snapshot_folder(folder, dest)
            size_bytes = sum(p.stat().st_size for p in dest.rglob("*") if p.is_file())
            cp = {
                "id": cid,
                "label": (label or "").strip() or None,
                "auto": bool(auto),
                "created": time.time(),
                "file_count": file_count,
                "size_bytes": size_bytes,
            }
            entries = _load_checkpoint_index(folder)
            entries.insert(0, cp)
            _save_checkpoint_index(folder, entries)
        except Exception:
            # Never leave a partial snapshot (or a store created only for it) after a failed copy.
            shutil.rmtree(dest, ignore_errors=True)
            try:
                if root.is_dir() and not any(root.iterdir()):
                    root.rmdir()
            except OSError:
                pass
            raise
    return cp


def _list_checkpoints(folder):
    # Hidden trash is not part of the live index; opportunistically finish any interrupted cleanup.
    _sweep_checkpoint_trash(folder)
    return _load_checkpoint_index(folder)


def _restore_checkpoint(folder, cid):
    folder = Path(folder).expanduser().resolve()
    cid = str(cid or "").strip()
    if not _valid_checkpoint_id(cid):
        raise FileNotFoundError("Checkpoint does not exist: " + cid)
    src = checkpoint_folder(folder) / cid
    if not src.is_dir():
        raise FileNotFoundError("Checkpoint does not exist: " + cid)
    with _CHECKPOINT_LOCK:
        _restore_snapshot(folder, src)


def _delete_checkpoints(folder, ids):
    """Delete one or more checkpoint snapshots and update this folder's index once.

    Ids are matched against the folder's own index (after normalising away duplicates
    and invalid values), so a stale or forged id can never address a snapshot folder
    outside this store. Returns ``{"deleted": [...], "missing": [...]}`` in request order.

    Huge snapshots are not recursively deleted before responding. On the same drive an
    atomic rename to the hidden ``.checkpoints-trash`` folder is immediate; the index is
    updated and the API returns right away, while a daemon thread removes the staged trees.
    """
    requested = _checkpoint_id_list(ids)
    deleted, missing = [], []
    trash_batch = None
    moved_any = False
    trash_root = None
    resolved_folder = Path(folder).expanduser().resolve()
    with _CHECKPOINT_LOCK:
        root = checkpoint_folder(folder)
        entries = _load_checkpoint_index(folder)
        known = {str(c.get("id") or "") for c in entries}
        targets = []
        for cid in requested:
            if _valid_checkpoint_id(cid) and cid in known:
                targets.append(cid)
                deleted.append(cid)
            else:
                missing.append(cid)
        if targets:
            existing = [cid for cid in targets if (root / cid).exists()]
            moved_pairs = []
            trash_root = _checkpoint_trash_root(folder)
            trash_batch = trash_root / uuid.uuid4().hex
            try:
                if existing:
                    trash_batch.mkdir(parents=True, exist_ok=False)
                    for cid in existing:
                        src = root / cid
                        dst = trash_batch / cid
                        if not src.exists():
                            continue
                        os.replace(str(src), str(dst))
                        moved_pairs.append((src, dst))
                    moved_any = bool(moved_pairs)
                drop = set(targets)
                remaining = [c for c in entries if str(c.get("id") or "") not in drop]
                if remaining:
                    _save_checkpoint_index(folder, remaining)
                else:
                    try:
                        (root / "index.json").unlink()
                    except OSError:
                        pass
                    # Remove the per-folder store once its last snapshot is gone.
                    try:
                        if root.is_dir() and not any(root.iterdir()):
                            root.rmdir()
                    except OSError:
                        pass
            except Exception:
                # Roll moved snapshots back before reporting any failure, so a transient
                # rename/index error never discards a checkpoint or leaves the index
                # inconsistent. If rollback itself fails, keep the staged directory intact
                # for recovery instead of recursively deleting it.
                rollback_ok = True
                for src, dst in reversed(moved_pairs):
                    try:
                        os.replace(str(dst), str(src))
                    except OSError:
                        rollback_ok = False
                if rollback_ok:
                    try:
                        if trash_batch.exists():
                            trash_batch.rmdir()
                        if trash_root.exists():
                            trash_root.rmdir()
                    except OSError:
                        pass
                raise
    if trash_batch is not None:
        if moved_any:
            _schedule_trash_cleanup(resolved_folder, trash_batch)
        else:
            try:
                shutil.rmtree(trash_batch, ignore_errors=True)
                if trash_root is not None:
                    trash_root.rmdir()
            except OSError:
                pass
    return {"deleted": deleted, "missing": missing}


def _delete_checkpoint(folder, cid):
    """Delete a single checkpoint (kept for callers of the pre-batch API)."""
    return _delete_checkpoints(folder, [cid])
