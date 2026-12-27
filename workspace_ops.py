# -*- coding: utf-8 -*-
"""Safe filesystem operations behind the Coding Studio explorer context menu.

Every mutation is constrained to an entry inside the current working folder.
Deletes are recoverable: the Windows Recycle Bin is used when available, with
an app-owned trash folder as the fallback (for example, on non-Windows hosts).
"""
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

from skills import _send_to_recycle_bin

TRASH_ROOT = Path.home() / ".kungfu" / "trash" / "workspace"


class WorkspaceOpError(Exception):
    """A user-facing explorer operation error with a stable error code."""

    def __init__(self, message, code="invalid_request", status=400):
        super().__init__(message)
        self.message = str(message)
        self.code = code
        self.status = status


def _resolve_root(root):
    if not isinstance(root, str) or not root.strip():
        raise WorkspaceOpError("The working folder path is missing.", "missing_path")
    try:
        resolved = Path(root).expanduser().resolve(strict=True)
    except FileNotFoundError:
        raise WorkspaceOpError("The working folder no longer exists.", "not_found", 404)
    except OSError as exc:
        raise WorkspaceOpError("Cannot access the working folder: %s" % exc, "permission_denied", 403)
    if not resolved.is_dir():
        raise WorkspaceOpError("The working folder is not a directory.", "not_folder")
    return resolved


def _is_inside(root, target):
    try:
        common = os.path.commonpath([str(root), str(target)])
    except ValueError:
        return False  # Different drives on Windows.
    return os.path.normcase(common) == os.path.normcase(str(root))


def _resolve_entry(root, path, allow_root=False, require_dir=False):
    resolved_root = _resolve_root(root)
    if not isinstance(path, str) or not path.strip():
        raise WorkspaceOpError("The item path is missing.", "missing_path")
    raw = Path(path).expanduser()
    if raw.is_symlink():
        raise WorkspaceOpError("Symbolic links cannot be managed from the explorer.", "symlink_unsupported")
    try:
        target = raw.resolve(strict=True)
    except FileNotFoundError:
        raise WorkspaceOpError("The item no longer exists. Refresh the folder and try again.", "not_found", 404)
    except OSError as exc:
        raise WorkspaceOpError("Cannot access the item: %s" % exc, "permission_denied", 403)
    if not _is_inside(resolved_root, target):
        raise WorkspaceOpError("The item is outside the current working folder.", "outside_root", 403)
    if not allow_root and os.path.normcase(str(target)) == os.path.normcase(str(resolved_root)):
        raise WorkspaceOpError("The working folder itself cannot be renamed or deleted.", "root_protected")
    if require_dir and not target.is_dir():
        raise WorkspaceOpError("The selected item is not a folder.", "not_folder")
    return target


def validate_name(name):
    """Validate one path component for a cross-platform-safe rename/create."""
    if not isinstance(name, str):
        raise WorkspaceOpError("Enter a file or folder name.", "invalid_name")
    value = name.strip()
    if not value:
        raise WorkspaceOpError("Enter a file or folder name.", "invalid_name")
    if len(value) > 255:
        raise WorkspaceOpError("The name is too long (maximum 255 characters).", "invalid_name")
    if value in (".", ".."):
        raise WorkspaceOpError("That name is reserved. Choose another name.", "invalid_name")
    if any(ch in '<>:"/\\|?*' or ord(ch) < 32 for ch in value):
        raise WorkspaceOpError('Names cannot contain < > : " / \\ | ? * or control characters.', "invalid_name")
    if value.endswith(".") or value.endswith(" "):
        raise WorkspaceOpError("Names cannot end with a dot or space.", "invalid_name")
    stem = value.split(".", 1)[0].strip().upper()
    if stem in {"CON", "PRN", "AUX", "NUL"} or re.fullmatch(r"(COM|LPT)[1-9]", stem):
        raise WorkspaceOpError("That name is reserved by Windows. Choose another name.", "invalid_name")
    return value


def _raise_os_error(exc, action="change the item"):
    if isinstance(exc, (FileExistsError,)) or getattr(exc, "winerror", None) in (80, 183):
        raise WorkspaceOpError("An item with that name already exists.", "conflict", 409)
    if isinstance(exc, PermissionError):
        raise WorkspaceOpError("No permission to %s." % action, "permission_denied", 403)
    if isinstance(exc, FileNotFoundError):
        raise WorkspaceOpError("The item no longer exists. Refresh the folder and try again.", "not_found", 404)
    raise WorkspaceOpError("Cannot %s: %s" % (action, exc), "io_error", 500)


def declare_action(action):
    """Validate a context-menu action payload and return the normalized action."""
    if not isinstance(action, dict):
        raise WorkspaceOpError("The request body must be a JSON object.", "invalid_request")
    name = str(action.get("action") or "").strip().lower()
    if name not in ("reveal", "rename", "create", "delete"):
        raise WorkspaceOpError("Unknown file action.", "unknown_action")
    return name


def perform_action(payload):
    """Dispatch one context-menu filesystem action from a JSON payload."""
    action = declare_action(payload)
    root = payload.get("root")
    if action == "reveal":
        return reveal_entry(root, payload.get("path"))
    if action == "rename":
        return rename_entry(root, payload.get("path"), payload.get("name"))
    if action == "create":
        return create_entry(root, payload.get("parent"), payload.get("kind"), payload.get("name"))
    return delete_entry(root, payload.get("path"))


def _reveal_in_file_manager(path, is_dir):
    """Open the system file manager, selecting a file or opening a folder."""
    if os.name == "nt":
        if is_dir:
            os.startfile(path)  # noqa: S606 - local path already validated above
        else:
            subprocess.Popen(["explorer.exe", "/select,", path])
        return
    if sys.platform == "darwin":
        subprocess.Popen(["open", "-R", path])
        return
    subprocess.Popen(["xdg-open", path if is_dir else os.path.dirname(path)])


def reveal_entry(root, path):
    target = _resolve_entry(root, path, allow_root=True)
    try:
        _reveal_in_file_manager(str(target), target.is_dir())
    except Exception as exc:
        raise WorkspaceOpError("Could not open the system file manager: %s" % exc, "reveal_failed", 500)
    return {"ok": True, "path": str(target), "is_dir": target.is_dir()}


def rename_entry(root, path, name):
    target = _resolve_entry(root, path)
    new_name = validate_name(name)
    if new_name == target.name:
        return {"ok": True, "old_path": str(target), "path": str(target),
                "name": target.name, "unchanged": True}
    destination = target.with_name(new_name)
    same_file_case_change = os.path.normcase(str(destination)) == os.path.normcase(str(target))
    if not same_file_case_change and (destination.exists() or destination.is_symlink()):
        raise WorkspaceOpError("An item named %s already exists." % new_name, "conflict", 409)
    try:
        target.rename(destination)
    except OSError as exc:
        if same_file_case_change and isinstance(exc, (FileExistsError, PermissionError)):
            # Some Windows filesystems reject a direct case-only rename. Go through a temporary name.
            temporary = target.with_name(target.name + ".kfw-rename-" + str(os.getpid()))
            try:
                target.rename(temporary)
                temporary.rename(destination)
            except OSError as retry_exc:
                try:
                    if temporary.exists() and not target.exists():
                        temporary.rename(target)
                except OSError:
                    pass
                _raise_os_error(retry_exc, "rename the item")
        else:
            _raise_os_error(exc, "rename the item")
    return {"ok": True, "old_path": str(target), "path": str(destination),
            "old_name": target.name, "name": destination.name}


def create_entry(root, parent, kind, name):
    if kind not in ("file", "folder"):
        raise WorkspaceOpError("The new item kind must be file or folder.", "invalid_request")
    value = validate_name(name)
    directory = _resolve_entry(root, parent, allow_root=True, require_dir=True)
    destination = directory / value
    if destination.exists() or destination.is_symlink():
        raise WorkspaceOpError("An item named %s already exists." % value, "conflict", 409)
    try:
        if kind == "folder":
            destination.mkdir()
        else:
            descriptor = os.open(str(destination), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)
            os.close(descriptor)
    except OSError as exc:
        _raise_os_error(exc, "create the item")
    return {"ok": True, "kind": kind, "name": value, "path": str(destination), "parent": str(directory)}


def delete_entry(root, path):
    target = _resolve_entry(root, path)
    if _send_to_recycle_bin(target):
        return {"ok": True, "trash": "recycle-bin", "recovered": True,
                "name": target.name, "path": str(target)}
    try:
        TRASH_ROOT.mkdir(parents=True, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        destination = TRASH_ROOT / ("%s-%s" % (stamp, target.name))
        suffix = 1
        while destination.exists():
            suffix += 1
            destination = TRASH_ROOT / ("%s-%s-%d" % (stamp, target.name, suffix))
        shutil.move(str(target), str(destination))
    except OSError as exc:
        _raise_os_error(exc, "move the item to trash")
    return {"ok": True, "trash": "app-trash", "recovered": True,
            "name": target.name, "path": str(target), "trash_path": str(destination)}
