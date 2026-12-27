# -*- coding: utf-8 -*-
"""HTTP server: routing, SSE streaming, folder browsing, terminal sessions, and all endpoints."""
import base64
import codecs
import concurrent.futures
import hmac
import json
import mimetypes
import os
import signal
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import agent
import asr_api
import chat_followups
import checkpoints
import config
import command_runs
import files_api
import history_recovery
import html_preview
import notebook
import notebook_langs
import read_limit
import skills
import studio_ai
import studio_catalog
import studio_data
import studio_demo
import system_prompts
import tts_api
import updates
import usage_costs
import video_delivery
import video_director
import video_html
import video_manim
import video_minimax
import video_prompt_consult
import video_studio
import video_subtitles
import workspace_ops
import workspace_watch
from agent import _cancel_run
from checkpoints import _create_checkpoint, _delete_checkpoints, _list_checkpoints, _restore_checkpoint
from session import load_session as _load_session
from tools import asr_tools
from tools.db_tools import _db_query, _db_schema_tables
from tools.interactive_tools import _resolve_approval, _resolve_ask
from common import (
    BASE_DIR,
    CREATE_NEW_PROCESS_GROUP,
    CREATE_NO_WINDOW,
    INDEX_FILE,
    IS_WIN,
    MAX_BODY_BYTES,
    acquire_generation_slot,
    _compress_history,
    _consume_stream,
    _create_compatible,
    _emit_usage,
    _fit_context,
    _context_window,
    _num,
    build_client,
    build_usage,
    build_usage_breakdown,
    clients,
    content_text,
    current_generation_lease,
    estimate_tokens,
    get_agent_max_iters,
    get_auto_checkpoint_enabled,
    get_continue_enabled,
    get_continue_max_rounds,
    generation_snapshot,
    get_current_python,
    get_edit_chunk_chars,
    get_read_limit,
    get_read_limit_enabled,
    get_remembered_folder,
    set_agent_max_iters,
    set_auto_checkpoint_enabled,
    set_backend_api_key,
    set_continue_enabled,
    set_continue_max_rounds,
    set_current_python,
    set_edit_chunk_chars,
    set_read_limit,
    set_read_limit_enabled,
    set_remembered_folder,
    release_generation_slot,
    sse,
    set_generation_limit,
)
from python_env import _py_version, _terminate_process, _venv_activate, _venv_name, discover_python_envs
from tools import db_tools, interactive_tools


def _read_limit_settings_payload():
    """Current file-read limit, its switch and the recommendation for this machine."""
    recommendation = read_limit.recommend_read_limit()
    return {
        "read_limit_enabled": get_read_limit_enabled(),
        "max_read_bytes": get_read_limit(),
        "recommended_read_bytes": recommendation["bytes"],
        "recommended_read_mb": recommendation["mb"],
        "read_limit_recommendation": recommendation,
    }


CONTEXT_HEADER = (
    "\n\n## Previous conversation context (retained for follow-up)\n"
    "The text below records earlier work in this chat. Treat it as background, "
    "do not repeat it verbatim, and use it when answering the latest user message.\n\n"
)


def _inject_conversation_context(messages, context_text):
    """Append a per-session context digest to the system prompt.

    The frontend persists this digest with every history session so a follow-up does not depend on
    the original working folder, permission mode, or a still-present `.sessions` run file.
    """
    text = str(context_text or "").strip()
    if not text or not isinstance(messages, list):
        return messages
    text = text[:120000]
    if messages and messages[0].get("role") == "system":
        messages[0]["content"] = content_text(messages[0].get("content")) + CONTEXT_HEADER + text
    else:
        messages.insert(0, {"role": "system", "content": CONTEXT_HEADER.lstrip() + text})
    return messages


def _resolve_chat_system_prompt(agent_mode, has_folder, plan_mode, zh):
    """Pick the active built-in (or user-customized) prompt for a chat request.

    The prompt id mirrors the four chat modes: normal chat (``assistant``), Agent with a
    working folder (``agent``), read-only planning with project tools (``plan_agent``), and
    planning without a folder (``plan``).  The Agent prompt's runtime limits are substituted
    here so custom prompts still receive the current settings.
    """
    lang = "zh" if zh else "en"
    if agent_mode and has_folder:
        prompt_id = "plan_agent" if plan_mode else "agent"
    elif plan_mode:
        prompt_id = "plan"
    else:
        prompt_id = "assistant"
    prompt = system_prompts.get_prompt(prompt_id, lang)
    if prompt_id == "agent":
        prompt = prompt.replace(
            "{AGENT_MAX_ATTEMPTS}", str(get_agent_max_iters())).replace(
            "{EDIT_CHUNK_CHARS}", str(get_edit_chunk_chars()))
    return prompt


# ------------------------- DeepSeek Files API / OCR helpers -------------------------
# A base64 JSON upload carries ~4/3 of the file size; allow DeepSeek's 100 MiB document limit.
UPLOAD_BODY_MAX_BYTES = 140 * 1024 * 1024

# Browser chat sessions are mirrored here so an upgrade or a different browser origin/profile
# cannot erase the user's history. The file lives in the install folder (ACL-protected) and is
# preserved by upgrades and by the uninstaller's keep-data mode.
CHAT_HISTORY_FILE = BASE_DIR / ".chat-history.json"
# Full work-process steps make a conversation history larger than the old 8 MiB cap.
CHAT_HISTORY_MAX_BYTES = 96 * 1024 * 1024
_CHAT_HISTORY_LOCK = threading.Lock()

# Image types the editor and the chat screenshot strip can display.
_IMAGE_MIME = {
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg",
    ".gif": "image/gif", ".webp": "image/webp", ".svg": "image/svg+xml",
    ".bmp": "image/bmp", ".ico": "image/x-icon",
}

# Explicit types for /api/file/raw where mimetypes' registry (which differs per OS) may be missing.
_RAW_MIME = {
    ".pdf": "application/pdf",
    ".mp3": "audio/mpeg", ".wav": "audio/wav", ".ogg": "audio/ogg", ".oga": "audio/ogg",
    ".m4a": "audio/mp4", ".aac": "audio/aac", ".flac": "audio/flac", ".opus": "audio/ogg",
    ".weba": "audio/webm",
    ".mp4": "video/mp4", ".m4v": "video/mp4", ".webm": "video/webm", ".ogv": "video/ogg",
    ".mov": "video/quicktime",
    ".xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    ".xls": "application/vnd.ms-excel",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    ".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".gif": "image/gif",
    ".webp": "image/webp", ".bmp": "image/bmp", ".ico": "image/x-icon", ".avif": "image/avif",
}
# Never serve these with their real type from /api/file/raw (they could execute in our origin).
_ACTIVE_MIME = {
    "image/svg+xml", "application/xhtml+xml", "application/xml", "application/javascript",
    "application/x-javascript", "application/ecmascript",
}


def _deepseek_api_key():
    """Return the configured DeepSeek API key (runtime setting wins over the environment)."""
    cfg = config.BACKENDS.get("deepseek") or {}
    return (cfg.get("api_key") or "").strip() or (config.DEEPSEEK_API_KEY or "").strip()


def _resolve_api_key_backend(name):
    """Map the virtual Auto model to a real BACKENDS key for API-key storage.

    "auto" is not an entry in BACKENDS, but its key is the shared DeepSeek one, so store it
    against the Flash member; set_backend_api_key applies it to every model sharing the base URL.
    """
    resolved = (name or "").strip()
    if resolved == config.AUTO_BACKEND:
        resolved = config.AUTO_MEMBERS.get("flash") or config.DEFAULT_BACKEND
    return resolved


def _deepseek_base_url():
    cfg = config.BACKENDS.get("deepseek") or {}
    return (cfg.get("base_url") or config.DEEPSEEK_BASE_URL or "https://api.deepseek.com").rstrip("/")


def _multipart_body(fields, file_field, filename, data, content_type="application/octet-stream"):
    """Build a multipart/form-data body.

    `fields` is an ordered list of (name, value) pairs. The DeepSeek Files API requires the
    `purpose` field to come before `file` for documents, so callers pass them in order.
    Returns (body_bytes, content_type_header).
    """
    boundary = "----dsh" + uuid.uuid4().hex
    chunks = []
    for name, value in fields:
        chunks.append(("--%s\r\n" % boundary).encode("utf-8"))
        chunks.append(('Content-Disposition: form-data; name="%s"\r\n\r\n' % name).encode("utf-8"))
        chunks.append(str(value).encode("utf-8"))
        chunks.append(b"\r\n")
    safe_name = (filename or file_field).replace('"', "_").replace("\r", "").replace("\n", "")
    chunks.append(("--%s\r\n" % boundary).encode("utf-8"))
    chunks.append(('Content-Disposition: form-data; name="%s"; filename="%s"\r\n'
                   % (file_field, safe_name)).encode("utf-8"))
    chunks.append(("Content-Type: %s\r\n\r\n" % content_type).encode("utf-8"))
    chunks.append(data)
    chunks.append(b"\r\n")
    chunks.append(("--%s--\r\n" % boundary).encode("utf-8"))
    return b"".join(chunks), "multipart/form-data; boundary=" + boundary


def _deepseek_post_multipart(path, fields, file_field, filename, data, timeout=150):
    """POST a multipart file to the DeepSeek API and return the decoded JSON response."""
    key = _deepseek_api_key()
    if not key:
        raise ValueError("DeepSeek API key is not set")
    body, ctype = _multipart_body(fields, file_field, filename, data)
    req = urllib.request.Request(_deepseek_base_url() + path, data=body, headers={
        "Authorization": "Bearer " + key,
        "Content-Type": ctype,
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _http_error_text(err, prefix):
    """Turn an HTTPError into a concise, user-facing message (bounded detail)."""
    try:
        detail = err.read().decode("utf-8", "replace")
    except Exception:
        detail = ""
    return "%s (HTTP %s): %s" % (prefix, getattr(err, "code", "?"), detail[:800])


def _probe_deepseek_connection(key, base_url, timeout=8):
    """Probe the DeepSeek API with a lightweight /models call.

    Returns a status dict (never raises): connected, key_configured, reason
    (no_key / auth / http / network), detail, latency_ms, checked_at, base_url and, on
    success, the first few model ids. Used by GET /api/health for the UI status pill.
    """
    started = time.monotonic()
    result = {
        "connected": False,
        "key_configured": bool(key),
        "reason": "",
        "detail": "",
        "latency_ms": None,
        "checked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "base_url": base_url,
    }
    if not key:
        result["reason"] = "no_key"
        result["detail"] = "No DeepSeek API key is configured"
        return result
    try:
        req = urllib.request.Request(base_url + "/models", headers={
            "Authorization": "Bearer " + key,
            "Accept": "application/json",
        })
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            body = resp.read(4096)
        result["latency_ms"] = int((time.monotonic() - started) * 1000)
        result["connected"] = True
        result["detail"] = "Reachable"
        try:
            data = json.loads(body or b"{}")
            models = [m.get("id") for m in (data.get("data") or [])
                      if isinstance(m, dict) and m.get("id")]
            if models:
                result["models"] = models[:8]
        except Exception:
            pass
    except urllib.error.HTTPError as e:
        result["latency_ms"] = int((time.monotonic() - started) * 1000)
        result["reason"] = "auth" if e.code in (401, 403) else "http"
        result["detail"] = "HTTP %s" % e.code
        try:
            result["detail"] += ": " + e.read().decode("utf-8", "replace")[:300]
        except Exception:
            pass
    except Exception as e:
        result["latency_ms"] = int((time.monotonic() - started) * 1000)
        result["reason"] = "network"
        result["detail"] = str(e)[:300]
    return result


# ------------------------- Folder browsing -------------------------
def list_folder(path_str):
    """List folder contents, returning (absolute path, parent directory, entry list)."""
    p = Path(path_str).expanduser().resolve()
    if not p.exists():
        raise FileNotFoundError("Path does not exist: " + path_str)
    if not p.is_dir():
        raise NotADirectoryError("Not a folder: " + path_str)
    try:
        children = list(p.iterdir())
    except PermissionError:
        raise PermissionError("No permission to access the folder: " + path_str)
    entries = []
    for child in children:
        if child.name in (checkpoints.CHECKPOINT_DIR_NAME, checkpoints.CHECKPOINT_TRASH_DIR_NAME):
            continue  # internal checkpoint store / staged deletions, not workspace files
        try:
            stat = child.stat()
        except OSError:
            continue  # Skip entries that cannot be read (e.g. broken symlinks)
        is_dir = child.is_dir()
        entries.append({
            "name": child.name,
            "is_dir": is_dir,
            "size": stat.st_size if not is_dir else 0,
            "mtime": stat.st_mtime,
        })
    entries.sort(key=lambda e: (not e["is_dir"], -(e["mtime"] or 0)))
    parent = str(p.parent) if p.parent != p else None
    return str(p), parent, entries


# ------------------------- Windows native folder selection -------------------------
def native_open_file_picker(title, patterns, label):
    """Open a native "Open file" dialog limited to *patterns* (e.g. ``["*.zip"]``).

    Windows only. Returns None when cancelled; raises RuntimeError when no dialog is available.
    """
    if not IS_WIN:
        raise RuntimeError("Native file selection is only supported on Windows")
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except Exception:
            pass
        try:
            path = filedialog.askopenfilename(
                title=title,
                filetypes=[(label, " ".join(patterns)), ("All files", "*.*")],
                parent=root,
            )
        finally:
            try:
                root.destroy()
            except Exception:
                pass
        return str(path) if path else None
    except Exception:
        pass

    ps_filter = "%s (%s)|%s|All files (*.*)|*.*" % (label, ";".join(patterns), ";".join(patterns))
    ps_script = (
        "Add-Type -AssemblyName System.Windows.Forms\n"
        "$owner = New-Object System.Windows.Forms.Form\n"
        "$owner.TopMost = $true\n"
        "$d = New-Object System.Windows.Forms.OpenFileDialog\n"
        "$d.Title = '%s'\n"
        "$d.Filter = '%s'\n"
        "if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) {\n"
        "    [Console]::Out.Write($d.FileName)\n"
        "}\n"
        "$owner.Dispose()\n"
    ) % (str(title).replace("'", "''"), ps_filter.replace("'", "''"))
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True, text=True, timeout=120,
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception:
        raise RuntimeError("Unable to open the file selection dialog")
    return (res.stdout or "").strip() or None


def open_in_file_manager(path):
    """Show a folder in Explorer / Finder / the desktop file manager."""
    target = str(path)
    if IS_WIN:
        os.startfile(target)  # noqa: S606 — local folder chosen from discovered skills
    elif sys.platform == "darwin":
        subprocess.Popen(["open", target])
    else:
        subprocess.Popen(["xdg-open", target])


def native_data_file_picker():
    """Open a native file picker for Data Studio sources and return the selected path.

    Only Windows is supported, matching the existing folder picker. Returns None when the user
    cancels and raises RuntimeError when no dialog is available.
    """
    if not IS_WIN:
        raise RuntimeError("Native file selection is only supported on Windows")

    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except Exception:
            pass
        try:
            path = filedialog.askopenfilename(
                title="Open a data file",
                filetypes=[
                    ("Data files", "*.csv *.tsv *.txt *.json *.jsonl *.xlsx *.xlsm *.parquet *.db *.sqlite *.sqlite3 *.accdb *.mdb"),
                    ("All files", "*.*"),
                ],
                parent=root,
            )
        finally:
            try:
                root.destroy()
            except Exception:
                pass
        return str(path) if path else None
    except Exception:
        pass

    ps_script = (
        "Add-Type -AssemblyName System.Windows.Forms\n"
        "$owner = New-Object System.Windows.Forms.Form\n"
        "$owner.TopMost = $true\n"
        "$d = New-Object System.Windows.Forms.OpenFileDialog\n"
        "$d.Title = 'Open a data file'\n"
        "$d.Filter = 'Data files (*.csv;*.tsv;*.txt;*.json;*.jsonl;*.xlsx;*.xlsm;*.parquet;*.db;*.sqlite;*.sqlite3;*.accdb;*.mdb)|*.csv;*.tsv;*.txt;*.json;*.jsonl;*.xlsx;*.xlsm;*.parquet;*.db;*.sqlite;*.sqlite3;*.accdb;*.mdb|All files (*.*)|*.*'\n"
        "if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) {\n"
        "    [Console]::Out.Write($d.FileName)\n"
        "}\n"
        "$owner.Dispose()\n"
    )
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True, text=True, timeout=120,
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception:
        raise RuntimeError("Unable to open the file selection dialog")
    return (res.stdout or "").strip() or None


def native_folder_picker(title="Select working folder"):
    """Open the Windows default "Select Folder" dialog and return the selected path.

    Returns None when cancelled; raises RuntimeError when no approach is available (non-Windows or no GUI).
    Prefers tkinter (bundled with Python; shows the modern system folder picker),
    falling back to PowerShell's FolderBrowserDialog.
    """
    if not IS_WIN:
        raise RuntimeError("Native folder selection is only supported on Windows")

    # 1) tkinter: system modern "Select Folder" dialog
    try:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        try:
            root.attributes("-topmost", True)
        except Exception:
            pass
        try:
            path = filedialog.askdirectory(title=title, parent=root)
        finally:
            try:
                root.destroy()
            except Exception:
                pass
        if path:
            return str(path)
        return None
    except Exception:
        pass

    # 2) Fallback: PowerShell FolderBrowserDialog (classic system folder browser)
    ps_script = (
        "Add-Type -AssemblyName System.Windows.Forms\n"
        "$owner = New-Object System.Windows.Forms.Form\n"
        "$owner.TopMost = $true\n"
        "$d = New-Object System.Windows.Forms.FolderBrowserDialog\n"
        "$d.Description = '%s'\n"
        "$d.ShowNewFolderButton = $true\n"
        "if ($d.ShowDialog($owner) -eq [System.Windows.Forms.DialogResult]::OK) {\n"
        "    [Console]::Out.Write($d.SelectedPath)\n"
        "}\n"
        "$owner.Dispose()\n"
    ) % str(title).replace("'", "''")
    try:
        res = subprocess.run(
            ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", ps_script],
            capture_output=True, text=True, timeout=120,
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception:
        raise RuntimeError("Unable to open the folder selection dialog")
    path = (res.stdout or "").strip()
    return path or None


# ------------------------- Python run support -------------------------
_RUNNING = {}
_RUNNING_LOCK = threading.Lock()

# Registry of interactive terminal sessions: term_id -> {"proc", "buf", "lock", "exited", "code"}
_TERM = {}
_TERM_LOCK = threading.Lock()


# ------------------------- Interactive terminal support -------------------------
def _term_reader(term_id, term):
    """Background thread: continuously read the terminal process output and write it into the buffer (capturing the prompt in real time, byte by byte)."""
    proc = term["proc"]
    decoder = codecs.getincrementaldecoder("utf-8")("replace")
    try:
        while True:
            chunk = os.read(proc.stdout.fileno(), 4096)
            if not chunk:
                break
            text = decoder.decode(chunk)
            with term["lock"]:
                term["buf"].append(text)
    except Exception:
        pass
    finally:
        try:
            proc.wait()
        except Exception:
            pass
        with term["lock"]:
            term["exited"] = True
            term["code"] = proc.returncode
        try:
            proc.stdout.close()
        except Exception:
            pass


_win_banner_cache = None
_win_banner_lock = threading.Lock()


def _win_banner():
    """Windows cmd.exe startup banner (version + copyright); returns an empty string on failure."""
    global _win_banner_cache
    with _win_banner_lock:
        if _win_banner_cache is None:
            banner = ""
            try:
                res = subprocess.run(
                    ["cmd.exe", "/C", "ver"], capture_output=True, text=True,
                    timeout=5, creationflags=CREATE_NO_WINDOW,
                )
                ver = (res.stdout or "").strip()
                if ver:
                    banner = "%s\r\n(c) Microsoft Corporation. All rights reserved.\r\n\r\n" % ver
            except Exception:
                banner = ""
            _win_banner_cache = banner
        return _win_banner_cache


def _prune_exited_terms():
    """Clean up exited terminal sessions to avoid memory bloat during long runs."""
    with _TERM_LOCK:
        for tid in [t for t, v in _TERM.items() if v.get("exited")]:
            _TERM.pop(tid, None)


def _start_term(interpreter, cwd):
    """Start an interactive command prompt (cmd.exe on Windows, with the virtual environment activated), returning term_id; returns None on failure."""
    env = os.environ.copy()
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    env["TERM"] = "dumb"
    env["PYTHONSTARTUP"] = ""

    workdir = str(BASE_DIR)
    if cwd:
        try:
            workdir = str(Path(cwd).resolve())
        except Exception:
            pass

    banner = ""
    if IS_WIN:
        cmdline = [os.environ.get("COMSPEC", "cmd.exe")]
        activate = _venv_activate(interpreter)
        # Force cmd to output UTF-8 (otherwise, with no console under CREATE_NO_WINDOW, it falls back to OEM 437 and non-ASCII paths become ?)
        command = "chcp 65001 >nul"
        if activate:
            command += " && " + activate
        cmdline += ["/K", command]
        banner = _win_banner()
    else:
        cmdline = [interpreter, "-c", "import code; code.interact(banner='', exitmsg='')"]

    try:
        proc = subprocess.Popen(
            cmdline,
            cwd=workdir,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=0,
            env=env,
            creationflags=(CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP) if IS_WIN else 0,
        )
    except Exception:
        return None

    buf = []
    if banner:
        buf.append(banner)
    term_id = uuid.uuid4().hex
    term = {"proc": proc, "buf": buf, "lock": threading.Lock(), "exited": False, "code": None}
    with _TERM_LOCK:
        _TERM[term_id] = term
    threading.Thread(target=_term_reader, args=(term_id, term), daemon=True).start()
    return term_id


class Handler(BaseHTTPRequestHandler):
    server_version = "LLMChat/1.0"

    def handle(self):
        # Don't print a stack trace when the client disconnects abruptly (e.g. stops generation)
        try:
            super().handle()
        except (ConnectionResetError, BrokenPipeError, TimeoutError):
            pass

    def log_message(self, fmt, *args):  # Concise logging (avoid address_string's reverse DNS lookup)
        print("[%s] %s" % (self.client_address[0], fmt % args))

    # --- Static page / API ---
    def do_GET(self):
        if self.path == "/api/ping":
            # Lightweight liveness probe for the desktop/tray launcher (no API or model call).
            self._send_json(200, {"ok": True, "app": "kungfu-whale", "pid": os.getpid()})
        elif self.path.split("?", 1)[0] == "/api/version":
            self.handle_version_get()
        elif self.path.startswith("/api/update/check"):
            self.handle_update_check_get()
        elif self.path.startswith("/api/update/status"):
            self.handle_update_status_get()
        elif self.path == "/api/chat-history":
            self.handle_chat_history_get()
        elif self.path.split("?", 1)[0] in ("/", "/index.html"):
            if not INDEX_FILE.exists():
                self.send_error(404, "index.html not found")
                return
            body = INDEX_FILE.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        elif self.path == "/app-icon.svg":
            self._serve_static(BASE_DIR / "app-icon.svg", "image/svg+xml")
        elif self.path == "/whale-logo.svg":
            self._serve_static(BASE_DIR / "whale-logo.svg", "image/svg+xml")
        elif urllib.parse.urlparse(self.path).path == "/api/files/watch":
            self.handle_watch_poll()
        elif self.path.startswith("/api/files/search"):
            self.handle_files_search()
        elif self.path.startswith("/api/deepseek/files/list"):
            self.handle_deepseek_files_list()
        elif self.path.startswith("/api/deepseek/files/info"):
            self.handle_deepseek_files_retrieve()
        elif self.path.startswith("/api/files"):
            self.handle_api_files()
        elif self.path.startswith("/api/file/image"):
            self.handle_file_image()
        elif self.path.startswith("/api/file/stat"):
            self.handle_file_stat()
        elif self.path.startswith("/api/file/raw"):
            self.handle_file_raw()
        elif self.path.startswith("/api/file/read"):
            self.handle_file_read()
        elif self.path.startswith("/api/notebook/languages"):
            self.handle_notebook_languages()
        elif self.path.startswith("/api/db/schema"):
            self.handle_db_schema()
        elif self.path.startswith("/api/checkpoints"):
            self.handle_checkpoint_list()
        elif self.path.startswith("/api/python/envs"):
            self.handle_python_envs()
        elif self.path.startswith("/api/python/inspect"):
            self.handle_python_inspect()
        elif self.path.startswith("/api/terminal/output"):
            self.handle_terminal_output()
        elif self.path.startswith("/api/skills"):
            self.handle_skills_get()
        elif self.path.startswith("/api/prompts"):
            self.handle_prompts_get()
        elif self.path.startswith("/api/settings"):
            self.handle_settings_get()
        elif self.path == "/api/health":
            self.handle_health_get()
        elif self.path == "/api/balance":
            self.handle_balance_get()
        elif self.path == "/api/context":
            self.handle_context_get()
        elif self.path.startswith("/api/memory"):
            self.handle_memory_get()
        elif self.path.split("?", 1)[0] == "/api/command-run":
            self.handle_command_run_get()
        elif self.path.startswith("/api/session/"):
            self.handle_session_get()
        elif self.path.startswith("/api/studio/state"):
            self.handle_studio_state_get()
        elif self.path.split("?", 1)[0] in (
                "/video_studio.css", "/video_studio.js", "/video_studio_zh.js"):
            self.handle_video_asset()
        elif self.path.startswith("/api/video/"):
            self.handle_video_get()
        elif self.path.split("?", 1)[0] in ("/studio.css", "/studio.js", "/studio_layout.js", "/studio_charts.js", "/studio_i18n.js", "/studio_zh.js"):
            self.handle_studio_asset()
        else:
            self.send_error(404)

    def _send_json(self, status, obj):
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_bytes(self, status, data, content_type, cache_seconds=3600):
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "public, max-age=%d" % cache_seconds)
        self.end_headers()
        self.wfile.write(data)

    def _serve_static(self, path, content_type):
        """Serve a static file (e.g. the app icon) with a simple 404 on failure."""
        try:
            p = Path(path)
            if not p.is_file():
                self.send_error(404, "Not found")
                return
            body = p.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            self.send_error(404, "Not found")

    def handle_api_files(self):
        """GET /api/files?path=<folder path> — list folder contents."""
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        path_str = (qs.get("path") or [""])[0].strip() or str(BASE_DIR)
        try:
            abs_path, parent, entries = list_folder(path_str)
        except FileNotFoundError as e:
            self._send_json(404, {"ok": False, "error": str(e)})
            return
        except NotADirectoryError as e:
            self._send_json(400, {"ok": False, "error": str(e)})
            return
        except PermissionError as e:
            self._send_json(403, {"ok": False, "error": str(e)})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {
            "ok": True,
            "path": abs_path,
            "parent": parent,
            "entries": entries,
        })

    # --- POST dispatch ---
    def do_POST(self):
        # Reject cross-origin writes: a visited web page must not be able to drive the local
        # API through a "simple" cross-origin POST. Requests without an Origin header (curl,
        # the tray launcher, tests) remain allowed.
        if not self._same_origin():
            self._send_json(403, {"ok": False, "error": "Cross-origin request rejected"})
            return
        if self.path == "/api/update/download":
            self.handle_update_download_post()
        elif self.path == "/api/update/install":
            self.handle_update_install_post()
        elif self.path == "/api/chat-history":
            self.handle_chat_history_post()
        elif self.path == "/api/chat/followups":
            self.handle_chat_followups()
        elif self.path == "/api/shutdown":
            self.handle_shutdown()
        elif self.path == "/chat":
            self._handle_chat()
        elif self.path == "/api/folder/select":
            self.handle_folder_select()
        elif self.path == "/api/file/write":
            self.handle_file_write()
        elif self.path == "/api/html-preview/open":
            self.handle_html_preview_open()
        elif self.path == "/api/files/op":
            self.handle_file_operation()
        elif self.path == "/api/files/watch/start":
            self.handle_watch_start()
        elif self.path == "/api/files/watch/stop":
            self.handle_watch_stop()
        elif self.path == "/api/db/query":
            self.handle_db_query()
        elif self.path == "/api/checkpoint/create":
            self.handle_checkpoint_create()
        elif self.path == "/api/checkpoint/open":
            self.handle_checkpoint_open()
        elif self.path == "/api/checkpoint/restore":
            self.handle_checkpoint_restore()
        elif self.path == "/api/checkpoint/delete":
            self.handle_checkpoint_delete()
        elif self.path == "/api/python/current":
            self.handle_python_set_current()
        elif self.path == "/api/python/run":
            self.handle_python_run()
        elif self.path == "/api/python/stop":
            self.handle_python_stop()
        elif self.path == "/api/notebook/run":
            self.handle_notebook_run()
        elif self.path == "/api/notebook/run_stream":
            self.handle_notebook_run_stream()
        elif self.path == "/api/notebook/interrupt":
            self.handle_notebook_interrupt()
        elif self.path == "/api/notebook/restart":
            self.handle_notebook_restart()
        elif self.path == "/api/terminal/start":
            self.handle_terminal_start()
        elif self.path == "/api/terminal/input":
            self.handle_terminal_input()
        elif self.path == "/api/terminal/stop":
            self.handle_terminal_stop()
        elif self.path == "/api/command/approval":
            self.handle_command_approval()
        elif self.path == "/api/ask/answer":
            self.handle_ask_answer()
        elif self.path == "/api/command-run/stop":
            self.handle_command_run_stop()
        elif self.path == "/api/agent/stop":
            self.handle_agent_stop()
        elif self.path == "/api/skills/draft":
            self.handle_skills_draft()
        elif self.path == "/api/skills":
            self.handle_skills_post()
        elif self.path == "/api/prompts":
            self.handle_prompts_post()
        elif self.path == "/api/settings":
            self.handle_settings_post()
        elif self.path == "/api/memory":
            self.handle_memory_post()
        elif self.path == "/api/compact":
            self.handle_compact()
        elif self.path == "/api/upload_file":
            self.handle_upload_file()
        elif self.path == "/api/deepseek/files/upload":
            self.handle_upload_file()
        elif self.path == "/api/deepseek/files/delete":
            self.handle_deepseek_files_delete()
        elif self.path == "/api/tts":
            self.handle_tts()
        elif self.path == "/api/asr":
            self.handle_asr()
        elif self.path == "/api/enhance_prompt":
            self.handle_enhance_prompt()
        elif self.path == "/api/studio/test":
            self.handle_studio_test()
        elif self.path == "/api/studio/demo":
            self.handle_studio_demo()
        elif self.path == "/api/studio/schema":
            self.handle_studio_schema()
        elif self.path == "/api/studio/catalog":
            self.handle_studio_catalog()
        elif self.path == "/api/studio/query":
            self.handle_studio_query()
        elif self.path == "/api/studio/scan":
            self.handle_studio_scan()
        elif self.path == "/api/studio/pick-file":
            self.handle_studio_pick_file()
        elif self.path == "/api/studio/upload":
            self.handle_studio_upload()
        elif self.path == "/api/studio/export":
            self.handle_studio_export()
        elif self.path == "/api/studio/state":
            self.handle_studio_state_post()
        elif self.path == "/api/studio/ai":
            self.handle_studio_ai()
        elif self.path.startswith("/api/video/"):
            self.handle_video_post()
        elif self.path == "/api/ocr":
            self.handle_ocr()
        else:
            self.send_error(404)

    def do_DELETE(self):
        """DELETE /api/deepseek/files/<file_id> — documented delete shape."""
        if not self._same_origin():
            self._send_json(403, {"ok": False, "error": "Cross-origin request rejected"})
            return
        if not self.path.startswith("/api/deepseek/files/"):
            self.send_error(404)
            return
        file_id = urllib.parse.unquote(self.path.rsplit("/", 1)[-1])
        self.handle_deepseek_files_delete(file_id)

    def handle_shutdown(self):
        """POST /api/shutdown — stop the local service on behalf of the tray launcher.

        The launcher generates a random token, passes it to the server via the
        KFW_SHUTDOWN_TOKEN environment variable, and echoes it in the X-KFW-Token header.
        Without a configured token (the app was started manually) the endpoint refuses, so a
        local web page cannot stop the app by POSTing to localhost.
        """
        token = os.environ.get("KFW_SHUTDOWN_TOKEN", "")
        supplied = self.headers.get("X-KFW-Token", "")
        if not token or not supplied or not hmac.compare_digest(supplied, token):
            self._send_json(403, {"ok": False, "error": "forbidden"})
            return
        self._send_json(200, {"ok": True})
        # Respond first, then shut down on another thread: request_shutdown() blocks until the
        # serve_forever loop exits, which cannot happen while this request is still being handled.
        threading.Timer(0.15, request_shutdown).start()

    def _read_json_body(self, max_bytes=None):
        """Read and parse the JSON request body; returns (None, error message) on error."""
        try:
            ctype = (self.headers.get("Content-Type") or "").split(";", 1)[0].strip().lower()
            if ctype and ctype != "application/json":
                return None, "unsupported content type (expected application/json)"
            limit = MAX_BODY_BYTES if max_bytes is None else max_bytes
            length = int(self.headers.get("Content-Length", 0))
            if length > limit:
                return None, "payload too large"
            return json.loads(self.rfile.read(length) or b"{}"), None
        except Exception as e:
            return None, "bad json: %s" % e

    # --- /chat streaming endpoint ---
    def _handle_chat(self):
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        # Critical: must be close. BaseHTTPRequestHandler sets close_connection to False when send_header("Connection","keep-alive")
        # is called, and an SSE response has no Content-Length, causing the connection to never end, so the browser-side
        # reader.read() never sees done and the whole frontend hangs in the streaming state.
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        try:
            self._stream(payload)
        except (BrokenPipeError, ConnectionResetError):
            pass  # Client already disconnected, nothing more to write
        except Exception as e:  # Fallback error event
            try:
                sse(self.wfile, {"type": "error", "message": str(e)})
            except Exception:
                pass

    def handle_folder_select(self):
        """POST /api/folder/select — open the Windows native folder selection dialog."""
        try:
            path = native_folder_picker()
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        if path:
            self._send_json(200, {"ok": True, "path": path})
        else:
            self._send_json(200, {"ok": False, "cancelled": True})

    # --- File read / save ---
    def handle_files_search(self):
        """GET /api/files/search?path=<folder>&q=<query> — bounded recursive file search.

        Powers the composer's `#` reference picker. Hidden/heavy folders are skipped and the
        result count is capped so it stays fast even in large repositories.
        """
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        folder = (qs.get("path") or [""])[0].strip()
        query = (qs.get("q") or [""])[0].strip()
        if not folder:
            self._send_json(400, {"ok": False, "error": "Missing path parameter"})
            return
        try:
            root = Path(folder).expanduser().resolve()
            if not root.is_dir():
                raise ValueError("not a directory")
        except Exception as e:
            self._send_json(400, {"ok": False, "error": "Invalid folder: %s" % e})
            return
        ql = query.lower()
        entries = []
        visited = [0]
        max_results = 60
        skip = {".git", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache",
                ".checkpoints", ".checkpoints-trash", "dist", "build", ".next", ".turbo", ".idea", "target"}

        def add(p, rel):
            if len(entries) >= max_results:
                return
            if not ql or ql in rel.lower() or ql in p.name.lower():
                entry = {"name": p.name, "path": str(p), "rel": rel, "is_dir": p.is_dir()}
                if p.is_file():
                    try:
                        entry["size"] = p.stat().st_size
                    except OSError:
                        entry["size"] = 0
                entries.append(entry)

        def walk(directory, prefix, depth):
            if depth > 8 or visited[0] > 4000 or len(entries) >= max_results:
                return
            try:
                items = sorted(directory.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower()))
            except OSError:
                return
            for p in items:
                if len(entries) >= max_results or visited[0] > 4000:
                    return
                if p.is_symlink():
                    continue
                name = p.name
                rel = prefix + name
                if p.is_dir():
                    if name in skip or name.startswith(".chrome") or name.startswith("pw-") \
                            or name.startswith(".autotest") or name.startswith(".visual_tests"):
                        continue
                    if name.startswith(".") and name not in (".github",):
                        continue
                    visited[0] += 1
                    add(p, rel)
                    if ql:
                        walk(p, rel + "/", depth + 1)
                else:
                    visited[0] += 1
                    if name.startswith("."):
                        continue
                    add(p, rel)

        walk(root, "", 0)
        if ql:
            entries.sort(key=lambda e: (0 if ql in e["name"].lower() else 1,
                                        len(e["rel"]), e["rel"].lower()))
        self._send_json(200, {"ok": True, "entries": entries[:max_results]})

    def handle_file_image(self):
        """GET /api/file/image?path=<absolute image path> — serve an image for the editor/chat."""
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        path_str = (qs.get("path") or [""])[0].strip()
        if not path_str:
            self._send_json(400, {"ok": False, "error": "Missing path parameter"})
            return
        try:
            p = Path(path_str).expanduser().resolve()
            if not p.is_file():
                self._send_json(404, {"ok": False, "error": "File does not exist"})
                return
            mime = _IMAGE_MIME.get(p.suffix.lower())
            if not mime:
                self._send_json(415, {"ok": False, "error": "Not an image file"})
                return
            if p.stat().st_size > 60 * 1024 * 1024:
                self._send_json(413, {"ok": False, "error": "Image too large"})
                return
            data = p.read_bytes()
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_bytes(200, data, mime)

    def handle_file_stat(self):
        """GET /api/file/stat?path=<absolute path> — lightweight existence/size metadata.

        Chat file links use this before opening a viewer so a moved or misunderstood relative
        path is reported as "not found" instead of reaching an HTML media element, where every
        failed HTTP response would otherwise look like an unsupported video format.
        """
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        path_str = (qs.get("path") or [""])[0].strip()
        if not path_str:
            self._send_json(400, {"ok": False, "error": "Missing path parameter"})
            return
        try:
            p = Path(path_str).expanduser().resolve()
            if not p.exists():
                self._send_json(200, {"ok": True, "exists": False, "path": str(p)})
                return
            stat = p.stat()
            self._send_json(200, {
                "ok": True, "exists": True, "path": str(p), "is_dir": p.is_dir(),
                "size": int(stat.st_size),
            })
        except OSError as e:
            self._send_json(500, {"ok": False, "error": str(e)})

    def handle_file_raw(self):
        """GET /api/file/raw?path=<absolute path>[&download=1] — stream any file's bytes.

        Used by the editor's PDF / audio / video / Office viewers and the binary-file download
        link. Supports single HTTP Range requests so media can seek. Active content types
        (HTML, SVG, XML, JS) are served as plain text so they can never run in the app's origin.
        """
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        path_str = (qs.get("path") or [""])[0].strip()
        download = (qs.get("download") or [""])[0] in ("1", "true")
        if not path_str:
            self._send_json(400, {"ok": False, "error": "Missing path parameter"})
            return
        try:
            p = Path(path_str).expanduser().resolve()
            if not p.is_file():
                self._send_json(404, {"ok": False, "error": "File does not exist"})
                return
            size = p.stat().st_size
        except OSError as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        mime = _RAW_MIME.get(p.suffix.lower()) or mimetypes.guess_type(p.name)[0] or "application/octet-stream"
        if mime in _ACTIVE_MIME or mime.startswith("text/"):
            mime = "text/plain; charset=utf-8"

        start, end = 0, size - 1
        status = 200
        rng = (self.headers.get("Range") or "").strip()
        if rng.startswith("bytes=") and "," not in rng and size > 0:
            first, _, last = rng[6:].partition("-")
            try:
                if first:
                    start = int(first)
                    end = int(last) if last else size - 1
                else:
                    start = max(0, size - int(last))
                end = min(end, size - 1)
                if start > end:
                    raise ValueError
                status = 206
            except ValueError:
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % size)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
        length = max(0, end - start + 1)
        try:
            fh = p.open("rb")
        except PermissionError as e:
            self._send_json(403, {"ok": False, "error": "No permission to read: " + str(e)})
            return
        except OSError as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        try:
            self.send_response(status)
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Cache-Control", "no-cache")
            disposition = "attachment" if download else "inline"
            self.send_header("Content-Disposition", "%s; filename*=UTF-8''%s"
                             % (disposition, urllib.parse.quote(p.name)))
            if status == 206:
                self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
            self.end_headers()
            fh.seek(start)
            remaining = length
            while remaining > 0:
                chunk = fh.read(min(256 * 1024, remaining))
                if not chunk:
                    break
                self.wfile.write(chunk)
                remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass
        finally:
            fh.close()

    def handle_file_read(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        path_str = (qs.get("path") or [""])[0].strip()
        if not path_str:
            self._send_json(400, {"ok": False, "error": "Missing path parameter"})
            return
        p = Path(path_str).expanduser().resolve()
        if not p.exists():
            self._send_json(404, {"ok": False, "error": "File does not exist: " + path_str})
            return
        if not p.is_file():
            self._send_json(400, {"ok": False, "error": "Not a file: " + path_str})
            return
        try:
            if get_read_limit_enabled() and p.stat().st_size > get_read_limit():
                self._send_json(413, {"ok": False, "too_large": True, "size": p.stat().st_size,
                                      "error": "File too large (exceeds %d MB), cannot open in the editor" % (get_read_limit() // (1024 * 1024))})
                return
        except OSError:
            pass
        try:
            raw = p.read_bytes()
        except PermissionError as e:
            self._send_json(403, {"ok": False, "error": "No permission to read: " + str(e)})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        if b"\x00" in raw:
            self._send_json(400, {"ok": False, "binary": True, "size": len(raw),
                                  "error": "Binary file, cannot open in the editor"})
            return
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("utf-8", errors="replace")
        self._send_json(200, {"ok": True, "path": str(p), "name": p.name, "content": text})

    def handle_file_write(self):
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        path_str = (payload.get("path") or "").strip()
        content = payload.get("content") or ""
        if not path_str:
            self._send_json(400, {"ok": False, "error": "Missing path"})
            return
        p = Path(path_str).expanduser().resolve()
        try:
            p.write_text(content, encoding="utf-8")
        except PermissionError as e:
            self._send_json(403, {"ok": False, "error": "No permission to write: " + str(e)})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True, "path": str(p)})

    def handle_html_preview_open(self):
        """POST /api/html-preview/open — the client saves first, then this opens the
        isolated HTTP preview in the operating system's default browser."""
        payload, err = self._read_json_body(max_bytes=64 * 1024)
        if err:
            self._send_json(400, {"ok": False, "error": err, "code": "invalid_request"})
            return
        try:
            result = html_preview.open_preview(
                (payload or {}).get("path"),
                (payload or {}).get("root") or "",
            )
        except html_preview.PreviewError as exc:
            self._send_json(exc.status, {"ok": False, "error": exc.message, "code": exc.code})
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)[:1000], "code": "preview_error"})
            return
        self._send_json(200, result)

    def handle_file_operation(self):
        """POST /api/files/op — Coding Studio explorer actions (reveal/rename/create/delete)."""
        payload, err = self._read_json_body(max_bytes=64 * 1024)
        if err:
            self._send_json(400, {"ok": False, "error": err, "code": "invalid_request"})
            return
        try:
            result = workspace_ops.perform_action(payload)
        except workspace_ops.WorkspaceOpError as exc:
            self._send_json(exc.status, {"ok": False, "error": exc.message, "code": exc.code})
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)[:1000], "code": "io_error"})
            return
        self._send_json(200, result)

    def handle_watch_start(self):
        """POST /api/files/watch/start — capture a baseline for automatic refresh."""
        payload, err = self._read_json_body(max_bytes=64 * 1024)
        if err:
            self._send_json(400, {"ok": False, "error": err, "code": "invalid_request"})
            return
        try:
            result = workspace_watch.start_watch((payload or {}).get("path"))
        except workspace_watch.WatchError as exc:
            self._send_json(exc.status, {"ok": False, "error": exc.message, "code": exc.code})
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)[:1000], "code": "io_error"})
            return
        self._send_json(200, result)

    def handle_watch_poll(self):
        """GET /api/files/watch?token=... — return filesystem changes since the last poll."""
        parsed = urllib.parse.urlparse(self.path)
        params = urllib.parse.parse_qs(parsed.query)
        token = (params.get("token") or [""])[0]
        try:
            result = workspace_watch.poll_watch(token)
        except workspace_watch.WatchError as exc:
            self._send_json(exc.status, {"ok": False, "error": exc.message, "code": exc.code})
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)[:1000], "code": "io_error"})
            return
        self._send_json(200, result)

    def handle_watch_stop(self):
        """POST /api/files/watch/stop — release a watcher when changing folders or closing the tab."""
        payload, err = self._read_json_body(max_bytes=64 * 1024)
        if err:
            self._send_json(400, {"ok": False, "error": err, "code": "invalid_request"})
            return
        self._send_json(200, workspace_watch.stop_watch((payload or {}).get("token")))

    # --- SQLite database viewer ---
    def handle_db_schema(self):
        """GET /api/db/schema?path=<database path> — return tables/views and their column structures."""
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        path_str = (qs.get("path") or [""])[0].strip()
        if not path_str:
            self._send_json(400, {"ok": False, "error": "Missing path parameter"})
            return
        try:
            tables = _db_schema_tables(path_str)
        except FileNotFoundError as e:
            self._send_json(404, {"ok": False, "error": str(e)})
            return
        except sqlite3.DatabaseError as e:
            self._send_json(400, {"ok": False, "error": "Unable to open database: " + str(e)})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True, "tables": tables})

    def handle_db_query(self):
        """POST /api/db/query — execute read-only SQL, returning columns and rows (with a row limit)."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        path_str = (payload.get("path") or "").strip()
        sql = payload.get("sql") or ""
        if not path_str:
            self._send_json(400, {"ok": False, "error": "Missing path"})
            return
        try:
            columns, rows, truncated = _db_query(path_str, sql)
        except FileNotFoundError as e:
            self._send_json(404, {"ok": False, "error": str(e)})
            return
        except ValueError as e:
            self._send_json(400, {"ok": False, "error": str(e)})
            return
        except sqlite3.DatabaseError as e:
            self._send_json(400, {"ok": False, "error": "Query error: " + str(e)})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {
            "ok": True, "columns": columns, "rows": rows, "truncated": bool(truncated),
        })

    # --- Video Studio ---
    def handle_video_asset(self):
        """Serve Video Studio CSS/JS assets without a build step."""
        name = self.path.split("?", 1)[0].lstrip("/")
        if name not in ("video_studio.css", "video_studio.js", "video_studio_zh.js"):
            self.send_error(404)
            return
        path = BASE_DIR / name
        if not path.is_file():
            self.send_error(404)
            return
        data = path.read_bytes()
        ctype = "text/css; charset=utf-8" if name.endswith(".css") else "application/javascript; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def _video_error(self, exc):
        if isinstance(exc, video_studio.VideoStudioError):
            status, kind, message = exc.status, exc.kind, exc.message
            if kind == "not_found": status = 404
        elif isinstance(exc, video_minimax.MinimaxError):
            kind, message = exc.kind, exc.message
            status = 400 if kind in ("validation", "no_key", "no_admin_key", "validation") else 502
            if kind in ("auth", "admin_key_mismatch"): status = 401
            if kind == "rate_limit": status = 429
            if kind == "billing": status = 402
            if kind == "content": status = 422
        else:
            status, kind, message = 500, "internal", str(exc)[:1000]
        self._send_json(status, {"ok": False, "error": message, "kind": kind})

    def _video_state_payload(self, project):
        region = project.get("region") or "cn"
        return {
            "ok": True, "project": project,
            "voices": video_studio.list_voices(region=region),
            "capabilities": video_minimax.get_capabilities(region),
            "regions": video_minimax.all_region_statuses()["regions"],
            "manim": video_manim.runtime_info(),
            "trash": video_studio.list_trash(),
            "subtitle_presets": video_subtitles.presets(),
            "html_runtime": video_html.runtime_info(),
            "lookbook": video_studio.lookbook_payload(project),
        }

    def _serve_video_file(self, project_id, asset_id):
        """Range-capable asset streaming so HTML5 video can seek accurately."""
        path = video_studio.resolve_asset_path(project_id, asset_id)
        self._serve_file_path(path)

    def _serve_file_path(self, path, *, mime=None):
        """Range-capable file streaming for project assets and saved delivery packages."""
        if not path.is_file():
            self.send_error(404)
            return
        size = path.stat().st_size
        mime = mime or mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if path.suffix.lower() == ".wav": mime = "audio/wav"
        if path.suffix.lower() == ".mp3": mime = "audio/mpeg"
        if path.suffix.lower() == ".mp4": mime = "video/mp4"
        start, end, status = 0, size - 1, 200
        rng = (self.headers.get("Range") or "").strip()
        if rng.startswith("bytes="):
            try:
                spec = rng[6:].split(",", 1)[0]
                a, b = spec.split("-", 1)
                if a == "":
                    length = int(b)
                    start = max(0, size - length)
                else:
                    start = int(a)
                    if b:
                        end = min(size - 1, int(b))
                if start > end or start < 0 or start >= size:
                    self.send_response(416)
                    self.send_header("Content-Range", "bytes */%d" % size)
                    self.end_headers()
                    return
                status = 206
            except Exception:
                start, end, status = 0, size - 1, 200
        length = max(0, end - start + 1)
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("Content-Length", str(length))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Disposition", "inline; filename*=UTF-8''%s" % urllib.parse.quote(path.name))
        if status == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
        self.end_headers()
        try:
            with path.open("rb") as fh:
                fh.seek(start)
                remaining = length
                while remaining > 0:
                    chunk = fh.read(min(256 * 1024, remaining))
                    if not chunk:
                        break
                    self.wfile.write(chunk)
                    remaining -= len(chunk)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            pass

    def handle_video_get(self):
        parsed = urllib.parse.urlparse(self.path)
        route = parsed.path.rstrip("/") or parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        try:
            if route == "/api/video/bootstrap":
                deepseek_cfg = config.BACKENDS.get("deepseek") or {}
                deepseek_configured = bool((deepseek_cfg.get("api_key") or "").strip() or (config.DEEPSEEK_API_KEY or "").strip())
                self._send_json(200, {
                    "ok": True,
                    "regions": video_minimax.all_region_statuses()["regions"],
                    "capabilities": {r: video_minimax.get_capabilities(r) for r in ("us", "cn")},
                "templates": [],  # template presets removed from the product; project creation starts from the brief
                    "projects": video_studio.list_projects(),
                    "voices": video_studio.list_voices(),
                    "deepseek": {"configured": deepseek_configured, "model": deepseek_cfg.get("model")},
                    "manim": video_manim.runtime_info(),
                    "trash": video_studio.list_trash(),
                    "subtitle_presets": video_subtitles.presets(),
                    "delivery_platforms": video_delivery.list_platforms(),
                    "html_runtime": video_html.runtime_info(),
                })
                return
            if route == "/api/video/state":
                pid = (qs.get("id") or qs.get("project_id") or [""])[0].strip()
                if not pid:
                    self._send_json(400, {"ok": False, "error": "Missing project id."})
                    return
                self._send_json(200, self._video_state_payload(video_studio.get_project(pid)))
                return
            if route == "/api/video/template":
                tid = (qs.get("id") or [""])[0].strip()
                ver = (qs.get("version") or [None])[0]
                item = video_studio.get_template(tid, int(ver) if ver else None)
                self._send_json(200, {"ok": True, "template": item})
                return
            if route == "/api/video/balance":
                region = (qs.get("region") or ["cn"])[0].strip().lower()
                if region not in video_minimax.REGIONS:
                    self._send_json(400, {"ok": False, "error": "Unknown region."})
                    return
                try:
                    balance = video_minimax.get_balance(region)
                    self._send_json(200, {
                        "ok": True, "available": True, "region": region, "balance": balance,
                        "currency": video_minimax.currency(region), "symbol": video_minimax.symbol(region),
                        "fetched_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                    })
                except video_minimax.MinimaxError as exc:
                    self._send_json(200, {
                        "ok": False, "available": False, "region": region, "kind": exc.kind,
                        "error": exc.message, "currency": video_minimax.currency(region),
                        "symbol": video_minimax.symbol(region),
                    })
                return
            if route.startswith("/api/video/asset/"):
                parts = route.split("/")
                if len(parts) != 6:
                    self._send_json(400, {"ok": False, "error": "Invalid asset URL."})
                    return
                self._serve_video_file(parts[4], parts[5])
                return
            if route == "/api/video/review-frame":
                pid = (qs.get("project_id") or [""])[0]
                name = (qs.get("name") or [""])[0]
                import video_review
                path = video_review.review_frame_path(pid, name)
                self._serve_file_path(path, mime="image/jpeg")
                return
            if route == "/api/video/delivery-file":
                pid = (qs.get("project_id") or [""])[0]
                did = (qs.get("delivery_id") or [""])[0]
                name = (qs.get("name") or [""])[0]
                path, mime = video_delivery.delivery_file_path(pid, did, name)
                self._serve_file_path(path, mime=mime)
                return
            self._send_json(404, {"ok": False, "error": "Unknown Video Studio endpoint."})
        except Exception as exc:
            self._video_error(exc)

    def handle_video_upload(self, parsed, qs):
        project_id = (qs.get("project_id") or [""])[0].strip()
        kind = (qs.get("kind") or ["video"])[0].strip().lower()
        name = urllib.parse.unquote((qs.get("name") or [""])[0] or (self.headers.get("X-Filename") or "upload"))
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            length = 0
        if not project_id:
            self._send_json(400, {"ok": False, "error": "Missing project id."})
            return
        if length <= 0:
            self._send_json(400, {"ok": False, "error": "The uploaded file is empty."})
            return
        if length > 260 * 1024 * 1024:
            self._send_json(413, {"ok": False, "error": "File is larger than this input allows (maximum 260 MB)."})
            return
        data = self.rfile.read(length)
        try:
            result = video_studio.add_uploaded_asset(
                project_id, kind=kind, name=Path(name).name or "upload", data=data,
                mime=(self.headers.get("Content-Type") or "").split(";", 1)[0].strip() or None,
            )
            self._send_json(200, {"ok": True, **result})
        except Exception as exc:
            self._video_error(exc)

    def handle_video_post(self):
        parsed = urllib.parse.urlparse(self.path)
        route = parsed.path.rstrip("/") or parsed.path
        qs = urllib.parse.parse_qs(parsed.query)
        if route == "/api/video/upload":
            self.handle_video_upload(parsed, qs)
            return
        payload, err = self._read_json_body(8 * 1024 * 1024)
        if err:
            self._send_json(400, {"ok": False, "error": err})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"ok": False, "error": "Expected a JSON object."})
            return
        try:
            if route == "/api/video/settings":
                region = str(payload.get("region") or "").lower()
                if region not in video_minimax.REGIONS:
                    raise video_studio.VideoStudioError("Unknown MiniMax region.")
                if payload.get("use_env_api"):
                    video_minimax.set_credential(region, "api", use_env=True)
                elif "api_key" in payload:
                    video_minimax.set_credential(region, "api", str(payload.get("api_key") or ""))
                if payload.get("use_env_admin"):
                    video_minimax.set_credential(region, "admin", use_env=True)
                elif "admin_key" in payload:
                    video_minimax.set_credential(region, "admin", str(payload.get("admin_key") or ""))
                self._send_json(200, {"ok": True, "regions": video_minimax.all_region_statuses()["regions"]})
                return
            if route == "/api/video/templates":
                action = str(payload.get("action") or "create").lower()
                if action == "create":
                    item = video_studio.create_template(payload)
                elif action == "update":
                    item = video_studio.update_template(
                        str(payload.get("id") or ""), payload.get("changes") or {},
                        spec=payload.get("spec"), note=str(payload.get("note") or ""),
                        title=payload.get("title"), description=payload.get("description"),
                        tags=payload.get("tags"),
                    )
                elif action == "restore":
                    item = video_studio.restore_template(str(payload.get("id") or ""),
                                                         int(payload.get("version") or 0),
                                                         str(payload.get("note") or ""))
                elif action == "delete":
                    video_studio.delete_template(str(payload.get("id") or ""))
                    self._send_json(200, {"ok": True, "templates": video_studio.list_templates()})
                    return
                else:
                    raise video_studio.VideoStudioError("Unknown template action.")
                self._send_json(200, {"ok": True, "template": item, "templates": video_studio.list_templates()})
                return
            if route == "/api/video/projects":
                project = video_studio.create_project(
                    name=str(payload.get("name") or ""), template_id=str(payload.get("template_id") or ""),
                    brief=payload.get("brief") if isinstance(payload.get("brief"), dict) else {},
                    region=str(payload.get("region") or "cn"), lang=str(payload.get("lang") or "en"),
                    folder=(str(payload.get("folder") or "").strip() or None),
                )
                self._send_json(200, self._video_state_payload(project))
                return
            if route == "/api/video/project-folder":
                action = str(payload.get("action") or "move").strip().lower()
                project = video_studio.move_project_folder(
                    str(payload.get("project_id") or payload.get("id") or "").strip(),
                    str(payload.get("folder") or "").strip() or None, use_default=(action == "default"))
                self._send_json(200, self._video_state_payload(project))
                return
            if route == "/api/video/project-folder/open":
                target_pid = str(payload.get("project_id") or payload.get("id") or "").strip()
                video_studio.get_project(target_pid, touch_jobs=False)
                folder = video_studio.project_folder_info(target_pid)
                target_path = Path(folder["path"])
                if not target_path.is_dir():
                    raise video_studio.VideoStudioError("Project folder was not found: %s" % target_path, kind="not_found")
                open_in_file_manager(target_path)
                self._send_json(200, {"ok": True, "path": str(target_path)})
                return
            if route == "/api/video/asset":
                action = str(payload.get("action") or "update").strip().lower()
                target_pid = str(payload.get("project_id") or payload.get("id") or "").strip()
                aid = str(payload.get("asset_id") or "").strip()
                if action == "update":
                    changes = payload.get("changes") if isinstance(payload.get("changes"), dict) else {
                        k: payload[k] for k in ("name", "notes") if k in payload}
                    project = video_studio.update_asset(target_pid, aid, changes)
                elif action == "delete":
                    project = video_studio.delete_asset(target_pid, aid)
                elif action == "replace_file":
                    project = video_studio.replace_asset_file(target_pid, aid, str(payload.get("source_asset_id") or ""))
                else:
                    raise video_studio.VideoStudioError("Unknown asset action.")
                self._send_json(200, self._video_state_payload(project))
                return
            if route == "/api/video/projects/delete":
                trashed = video_studio.trash_project(str(payload.get("project_id") or payload.get("id") or ""))
                self._send_json(200, {"ok": True, "trashed": trashed, "projects": video_studio.list_projects(),
                                      "trash": video_studio.list_trash()})
                return
            if route == "/api/video/projects/rename":
                renamed = video_studio.rename_project(str(payload.get("project_id") or payload.get("id") or ""), str(payload.get("name") or ""))
                state = self._video_state_payload(renamed)
                state["projects"] = video_studio.list_projects()
                self._send_json(200, state)
                return
            if route == "/api/video/trash/restore":
                project = video_studio.restore_trash_entry(str(payload.get("trash_id") or ""))
                state = self._video_state_payload(project)
                state["projects"] = video_studio.list_projects()
                self._send_json(200, state)
                return
            if route == "/api/video/trash/delete":
                video_studio.delete_trash_entry(str(payload.get("trash_id") or ""))
                self._send_json(200, {"ok": True, "trash": video_studio.list_trash(), "projects": video_studio.list_projects()})
                return
            if route == "/api/video/trash/empty":
                removed = video_studio.empty_trash()
                self._send_json(200, {"ok": True, "removed": removed, "trash": video_studio.list_trash()})
                return
            if route == "/api/video/prompt-consult":
                action = str(payload.get("action") or "").strip().lower()
                cid = str(payload.get("consult_id") or payload.get("id") or "")
                if action == "start":
                    consult = video_prompt_consult.start(str(payload.get("mode") or "new"), str(payload.get("project_id") or "") or None, str(payload.get("lang") or "zh"))
                    self._send_json(200, {"ok": True, "consult": consult}); return
                if action == "get":
                    self._send_json(200, {"ok": True, "consult": video_prompt_consult.get_consult(cid)}); return
                if action == "message":
                    consult = video_prompt_consult.message(cid, str(payload.get("message") or ""), payload.get("draft") if isinstance(payload.get("draft"), dict) else None)
                    self._send_json(200, {"ok": True, "consult": consult}); return
                if action == "approve":
                    consult, new_pid, project = video_prompt_consult.approve(cid, payload.get("final_prompt") if isinstance(payload.get("final_prompt"), dict) else None,
                                                                            str(payload.get("model") or "flash"))
                    self._send_json(200, {"ok": True, "consult": consult, "project_id": new_pid, "state": self._video_state_payload(project)}); return
                if action == "cancel":
                    self._send_json(200, {"ok": True, "consult": video_prompt_consult.cancel(cid)}); return
                raise video_studio.VideoStudioError("Unknown prompt consultation action.")
            pid = str(payload.get("project_id") or payload.get("id") or "").strip()
            if not pid:
                raise video_studio.VideoStudioError("Missing project id.")
            if route == "/api/video/production-confirm":
                project = video_studio.confirm_production_prompt(pid)
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/meta":
                fields = payload.get("fields") if isinstance(payload.get("fields"), dict) else {
                    k: v for k, v in payload.items() if k in ("name", "brief", "settings", "region")}
                project = video_studio.update_project_meta(pid, fields)
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/plan":
                action = str(payload.get("action") or "save").lower()
                if action == "generate":
                    project = video_director.generate_plan(pid, str(payload.get("instructions") or ""),
                                                           which=str(payload.get("model") or "flash"))
                elif action == "save":
                    project = video_studio.save_plan(pid, payload.get("plan") or {}, str(payload.get("label") or "Updated plan"))
                elif action == "approve":
                    project = video_studio.approve_plan(pid)
                elif action == "reset":
                    project = video_studio.reset_starter_plan(pid)
                else:
                    raise video_studio.VideoStudioError("Unknown plan action.")
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/plan-options":
                action = str(payload.get("action") or "").strip().lower()
                if action != "select":
                    raise video_studio.VideoStudioError("Unknown plan-options action.")
                project = video_studio.select_plan_option(pid, str(payload.get("option_id") or payload.get("id") or ""))
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/scene-review":
                action = str(payload.get("action") or "").strip().lower()
                if action != "confirm":
                    raise video_studio.VideoStudioError("Unknown scene-review action.")
                project = video_studio.confirm_scene_review(pid, payload)
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/edit":
                project = video_studio.edit_project(pid, payload.get("operations") or [],
                                                    label=str(payload.get("label") or "Edited timeline"),
                                                    source=str(payload.get("source") or "user"))
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/format":
                fmt = {"width": payload.get("width"), "height": payload.get("height"), "fps": payload.get("fps")}
                action = str(payload.get("action") or "preview").lower()
                if action == "apply":
                    project = video_studio.set_project_format(pid, fmt)
                    self._send_json(200, self._video_state_payload(project)); return
                project = video_studio._read_project_unlocked(pid)
                preview = video_studio.preview_format_change(project, fmt)
                self._send_json(200, {"ok": True, "preview": preview}); return
            if route == "/api/video/version":
                action = str(payload.get("action") or "restore").lower()
                if action == "undo":
                    project = video_studio.undo_last(pid)
                elif action == "redo":
                    project = video_studio.redo_last(pid)
                else:
                    project = video_studio.restore_version(pid, str(payload.get("version_id") or ""))
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/lookbook":
                project = video_studio.lookbook_action(pid, str(payload.get("action") or ""), payload.get("payload") if isinstance(payload.get("payload"), dict) else payload)
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/proposal":
                prop = video_studio.create_proposal(pid, str(payload.get("kind") or ""),
                                                    payload.get("payload") if isinstance(payload.get("payload"), dict) else {})
                self._send_json(200, {"ok": True, "proposal": prop}); return
            if route == "/api/video/proposal/approve":
                project = video_studio.approve_proposal(pid, str(payload.get("proposal_id") or ""))
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/proposal/retry-download":
                project = video_studio.retry_image_download(pid, str(payload.get("proposal_id") or ""))
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/proposal/dismiss":
                project = video_studio.dismiss_proposal(pid, str(payload.get("proposal_id") or ""),
                                                        str(payload.get("reason") or ""))
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/take/accept":
                project = video_studio.accept_take(pid, str(payload.get("proposal_id") or ""))
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/cast/add":
                project = video_studio.add_cast_member(pid, payload)
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/cast":
                project = video_studio.update_cast(pid, str(payload.get("cast_id") or ""),
                                                   payload.get("changes") if isinstance(payload.get("changes"), dict) else {})
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/sfx":
                project = video_studio.add_local_sfx(pid, payload)
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/chat":
                project = video_director.chat(pid, str(payload.get("message") or ""),
                                              payload.get("chips") if isinstance(payload.get("chips"), list) else [],
                                              session_id=str(payload.get("session_id") or "") or None)
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/agent":
                action = str(payload.get("action") or "").strip().lower()
                sid = str(payload.get("session_id") or "")
                if action == "new_session":
                    project = video_studio.agent_new_session(pid, str(payload.get("title") or ""))
                elif action == "select_session":
                    project = video_studio.agent_select_session(pid, sid)
                elif action == "rename_session":
                    project = video_studio.agent_rename_session(pid, sid, str(payload.get("title") or ""))
                elif action == "delete_session":
                    project = video_studio.agent_delete_session(pid, sid)
                elif action == "restore_point":
                    project = video_studio.agent_restore_point(pid, sid, str(payload.get("restore_point_id") or ""))
                elif action == "rewind":
                    project = video_director.rewind_and_rerun(
                        pid, str(payload.get("message_id") or ""), str(payload.get("new_message") or ""),
                        payload.get("chips") if isinstance(payload.get("chips"), list) else [],
                        session_id=sid or None)
                elif action == "followups":
                    project = video_director.ensure_followups(pid)
                else:
                    raise video_studio.VideoStudioError("Unknown Video Agent action.")
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/review":
                review = video_director.review_asset(pid, str(payload.get("asset_id") or ""),
                                                     str(payload.get("instruction") or ""))
                state = self._video_state_payload(video_studio.get_project(pid))
                state["review"] = review
                self._send_json(200, state); return
            if route == "/api/video/finish-pending":
                project = video_director.finish_pending(pid)
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/export":
                result = video_studio.export_project(pid, payload)
                state = self._video_state_payload(result["project"])
                state["export"] = result["export"]
                self._send_json(200, state); return
            if route == "/api/video/subtitles":
                project = video_studio.subtitles_action(pid, str(payload.get("action") or ""), payload)
                self._send_json(200, self._video_state_payload(project)); return
            if route == "/api/video/deliveries":
                action = str(payload.get("action") or "export").lower()
                if action != "export":
                    raise video_studio.VideoStudioError("Unknown delivery action.")
                project = video_delivery.export_platforms(
                    pid, payload.get("platforms") if isinstance(payload.get("platforms"), list) else None,
                    str(payload.get("language") or "") or None)
                state = self._video_state_payload(project)
                state["delivery_id"] = (project.get("deliveries") or [{}])[0].get("delivery_id")
                self._send_json(200, state); return
            self._send_json(404, {"ok": False, "error": "Unknown Video Studio endpoint."})
        except Exception as exc:
            self._video_error(exc)

    # --- Data Studio ---
    def _studio_error(self, exc):
        kind = getattr(exc, "kind", "error")
        status = 404 if kind == "not_found" else (502 if kind in ("provider", "auth", "rate_limit") else 400)
        payload = {"ok": False, "error": getattr(exc, "message", None) or str(exc), "kind": kind}
        detail = getattr(exc, "detail", None)
        if detail:
            payload["detail"] = str(detail)[:2000]
        self._send_json(status, payload)

    def handle_studio_asset(self):
        """Serve the Data Studio CSS/JS/i18n assets as first-class static files (no build step)."""
        name = self.path.split("?", 1)[0].lstrip("/")
        if name not in ("studio.css", "studio.js", "studio_layout.js", "studio_charts.js", "studio_i18n.js", "studio_zh.js"):
            self.send_error(404)
            return
        path = BASE_DIR / name
        if not path.is_file():
            self.send_error(404)
            return
        data = path.read_bytes()
        content_type = "text/css; charset=utf-8" if name.endswith(".css") else "application/javascript; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def handle_studio_demo(self):
        """POST /api/studio/demo - build or reuse the insurance demo workspace."""
        payload, err = self._read_json_body(1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        folder = str(payload.get("folder") or "").strip() or get_remembered_folder()
        lang = str(payload.get("lang") or "zh")
        try:
            result = studio_demo.ensure_demo(folder, lang)
            self._send_json(200, {"ok": True, **result})
        except Exception as exc:
            self._send_json(400, {"ok": False, "error": str(exc)})

    def handle_studio_state_get(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        folder = (qs.get("folder") or [""])[0].strip() or get_remembered_folder()
        try:
            result = studio_data.load_state(folder)
        except studio_data.StudioError as exc:
            self._studio_error(exc)
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})
            return
        self._send_json(200, result)

    def _studio_source(self, payload):
        source = (payload or {}).get("source")
        if not isinstance(source, dict):
            source = payload if isinstance(payload, dict) else {}
        if not isinstance(source, dict):
            raise studio_data.StudioError("A data source is required.", kind="validation")
        return source

    def handle_studio_test(self):
        payload, err = self._read_json_body(2 * 1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        try:
            result = studio_data.describe_source(self._studio_source(payload))
        except studio_data.StudioError as exc:
            self._studio_error(exc)
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": "Connection failed: %s" % str(exc)[:1000]})
            return
        self._send_json(200, result)

    def handle_studio_schema(self):
        self.handle_studio_test()

    def handle_studio_catalog(self):
        """POST /api/studio/catalog - inspect local databases and infer relationships."""
        payload, err = self._read_json_body(4 * 1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        try:
            result = studio_catalog.build_catalog(payload.get("sources") or [])
        except studio_data.StudioError as exc:
            self._studio_error(exc)
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": "Could not inspect the databases: %s" % str(exc)[:1000]})
            return
        self._send_json(200, result)

    def handle_studio_query(self):
        payload, err = self._read_json_body(4 * 1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        try:
            source = self._studio_source(payload)
            sql = payload.get("sql") or ""
            limit = payload.get("limit", 1000)
            result = studio_data.run_query(source, sql, limit=limit)
        except studio_data.StudioError as exc:
            self._studio_error(exc)
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": "Query failed: %s" % str(exc)[:1000]})
            return
        self._send_json(200, result)

    def handle_studio_scan(self):
        payload, err = self._read_json_body(1 * 1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        folder = str(payload.get("folder") or "").strip() or get_remembered_folder()
        try:
            result = studio_data.scan_data_files(folder)
        except studio_data.StudioError as exc:
            self._studio_error(exc)
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})
            return
        self._send_json(200, result)

    def handle_studio_pick_file(self):
        try:
            path = native_data_file_picker()
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})
            return
        if not path:
            self._send_json(200, {"ok": False, "cancelled": True})
            return
        p = Path(path)
        self._send_json(200, {
            "ok": True, "path": str(p), "name": p.name,
            "ext": p.suffix.lower().lstrip("."), "size": p.stat().st_size if p.is_file() else 0,
        })

    def handle_studio_upload(self):
        payload, err = self._read_json_body(36 * 1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        try:
            result = studio_data.save_upload(
                str(payload.get("folder") or "").strip() or get_remembered_folder(),
                payload.get("filename") or "upload.csv",
                payload.get("data") or "",
            )
        except studio_data.StudioError as exc:
            self._studio_error(exc)
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": "Upload failed: %s" % str(exc)[:1000]})
            return
        self._send_json(200, result)

    def handle_studio_export(self):
        payload, err = self._read_json_body(40 * 1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        try:
            result = studio_data.save_export(
                str(payload.get("folder") or "").strip() or get_remembered_folder(),
                payload.get("filename") or "export.txt",
                payload.get("content") or "",
            )
        except studio_data.StudioError as exc:
            self._studio_error(exc)
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": "Export failed: %s" % str(exc)[:1000]})
            return
        self._send_json(200, result)

    def handle_studio_state_post(self):
        payload, err = self._read_json_body(12 * 1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        try:
            result = studio_data.save_state(
                str(payload.get("folder") or "").strip() or get_remembered_folder(),
                payload.get("state") or {},
            )
        except studio_data.StudioError as exc:
            self._studio_error(exc)
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": "Could not save Data Studio: %s" % str(exc)[:1000]})
            return
        self._send_json(200, result)

    def handle_studio_ai(self):
        payload, err = self._read_json_body(2 * 1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        try:
            result = studio_ai.run_task(payload.get("task") or "", payload)
        except studio_ai.AIError as exc:
            self._studio_error(exc)
            return
        except studio_data.StudioError as exc:
            self._studio_error(exc)
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": "The AI request failed: %s" % str(exc)[:1000]})
            return
        self._send_json(200, result)

    # --- Version and in-app updates ---
    def _same_origin(self):
        """Reject cross-origin update POSTs; local curl/tools without Origin are allowed."""
        origin = (self.headers.get("Origin") or "").strip()
        if not origin:
            return True
        try:
            parsed = urllib.parse.urlparse(origin)
            port = parsed.port or (443 if parsed.scheme == "https" else 80)
            return (parsed.scheme in ("http", "https")
                    and parsed.hostname in ("127.0.0.1", "localhost")
                    and port == self.server.server_port)
        except Exception:
            return False

    def handle_version_get(self):
        self._send_json(200, {
            "ok": True,
            "version": config.APP_VERSION,
            "installed": updates.is_installed(),
            "platform": sys.platform,
        })

    def handle_update_check_get(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        force = (qs.get("force") or ["0"])[0].strip().lower() in ("1", "true", "yes", "on")
        self._send_json(200, updates.check(force=force))

    def handle_update_status_get(self):
        self._send_json(200, {"ok": True, "state": updates.status()})

    def handle_update_download_post(self):
        if not self._same_origin():
            self._send_json(403, {"ok": False, "error": "forbidden"})
            return
        result = updates.start_download()
        self._send_json(200 if result.get("ok") else 409, result)

    def handle_update_install_post(self):
        if not self._same_origin():
            self._send_json(403, {"ok": False, "error": "forbidden"})
            return
        result = updates.install()
        self._send_json(200 if result.get("ok") else 409, result)
        # The installer stops the tray/server before replacing files; do not shut down here on a
        # successful launch, so a failed installer leaves the current app running for a retry.

    def handle_chat_history_get(self):
        """GET /api/chat-history - return the server-side backup of browser chat sessions.

        Browser history and the Agent's raw `.sessions/<runId>.json` snapshot are written by
        different paths.  The browser backup can therefore lag behind (or be a stub) after a
        reload, a storage-quota failure, or a long background run.  Fill any missing answers,
        work steps and phase plans from the newer raw snapshot on every read; the client then
        merges the enriched entries and mirrors them back.
        """
        try:
            if not CHAT_HISTORY_FILE.is_file():
                self._send_json(200, {"ok": True, "history": None})
                return
            with _CHAT_HISTORY_LOCK:
                data = json.loads(CHAT_HISTORY_FILE.read_text(encoding="utf-8"))
            if not isinstance(data, dict) or not isinstance(data.get("list"), list):
                self._send_json(200, {"ok": False, "history": None, "error": "invalid history backup"})
                return
            data = history_recovery.recover_history(data, _load_session)
            self._send_json(200, {"ok": True, "history": data})
        except Exception as exc:
            self._send_json(200, {"ok": False, "history": None, "error": str(exc)})

    def handle_chat_history_post(self):
        """POST /api/chat-history - atomically mirror the current browser session list."""
        if not self._same_origin():
            self._send_json(403, {"ok": False, "error": "forbidden"})
            return
        payload, error = self._read_json_body(max_bytes=CHAT_HISTORY_MAX_BYTES)
        if error:
            self._send_json(400, {"ok": False, "error": error})
            return
        if not isinstance(payload, dict) or not isinstance(payload.get("list"), list):
            self._send_json(400, {"ok": False, "error": "history.list must be an array"})
            return
        current = payload.get("current")
        if current is not None and not isinstance(current, str):
            current = None
        data = {
            "current": current,
            "list": payload["list"],
            "saved_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        try:
            encoded = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
            if len(encoded.encode("utf-8")) > CHAT_HISTORY_MAX_BYTES:
                self._send_json(413, {"ok": False, "error": "history backup too large"})
                return
            with _CHAT_HISTORY_LOCK:
                temp = CHAT_HISTORY_FILE.with_suffix(".json.tmp")
                temp.write_text(encoded, encoding="utf-8")
                os.replace(temp, CHAT_HISTORY_FILE)
            self._send_json(200, {"ok": True, "saved_at": data["saved_at"]})
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": str(exc)})

    def handle_chat_followups(self):
        """POST /api/chat/followups — pick best next questions for the latest reply."""
        if not self._same_origin():
            self._send_json(403, {"ok": False, "error": "forbidden"})
            return
        payload, error = self._read_json_body(max_bytes=512 * 1024)
        if error:
            self._send_json(400, {"ok": False, "error": error, "code": "invalid_request"})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"ok": False, "error": "request body must be a JSON object", "code": "invalid_request"})
            return
        try:
            result = chat_followups.generate_followups(payload)
        except chat_followups.ChatFollowupError as exc:
            if exc.code == "invalid_request":
                status = 400
            elif exc.code in ("no_key", "config"):
                status = 503
            else:
                status = 502
            self._send_json(status, {"ok": False, "error": str(exc), "code": exc.code})
            return
        except Exception as exc:
            self._send_json(500, {"ok": False, "error": "Follow-up generation failed: %s" % str(exc)[:300],
                                  "code": "followup-error"})
            return
        self._send_json(200, {"ok": True, **result})

    # --- Server settings (file read limit / Agent max attempts) ---
    def handle_settings_get(self):
        """GET /api/settings — return the current server-adjustable settings."""
        try:
            import getpass
            username = getpass.getuser() or ""
        except Exception:
            username = ""
        self._send_json(200, {
            "ok": True,
            **_read_limit_settings_payload(),
            "agent_max_iters": get_agent_max_iters(),
            "edit_chunk_chars": get_edit_chunk_chars(),
            "continue_enabled": get_continue_enabled(),
            "continue_max_rounds": get_continue_max_rounds(),
            "max_concurrent": generation_snapshot()["limit"],
            "auto_checkpoint_enabled": get_auto_checkpoint_enabled(),
            "api_keys": {name: bool(cfg.get("api_key")) for name, cfg in config.BACKENDS.items()},
            "models": {
                **{
                    name: {
                        "vision": bool(cfg.get("vision")),
                        "supports_documents": bool(cfg.get("supports_documents")),
                    }
                    for name, cfg in config.BACKENDS.items()
                },
                config.AUTO_BACKEND: {
                    "vision": True,
                    "supports_documents": True,
                    "members": dict(config.AUTO_MEMBERS),
                    "planner": config.AUTO_PLANNER_MODEL,
                },
            },
            "reasoning_effort_options": list(config.REASONING_EFFORT_OPTIONS),
            "pricing": config.DEEPSEEK_PRICING,
            "tool_pricing": config.DEEPSEEK_TOOL_PRICING,
            "username": username,
        })

    def handle_context_get(self):
        """GET /api/context — return the static context breakdown (system prompt + tool
        definitions + context window) so the frontend can show a meaningful breakdown even
        before a conversation starts. Conversation/tool-call parts stream live via `context` SSE."""
        cfg = config.BACKENDS.get("deepseek") or {}
        window = int(cfg.get("context_window") or config.DEFAULT_CONTEXT_WINDOW)
        try:
            system_prompt = system_prompts.render_prompt(
                "agent", "en",
                {"AGENT_MAX_ATTEMPTS": get_agent_max_iters(),
                 "EDIT_CHUNK_CHARS": get_edit_chunk_chars()})
            static = build_usage_breakdown(
                [{"role": "system", "content": system_prompt}],
                agent.AGENT_TOOLS,
                enable_thinking=True,
                reasoning_effort=config.DEEPSEEK_REASONING_EFFORT,
            )
            system_tokens = static["system"]
            definitions_tokens = static["definitions"]
        except Exception:
            system_tokens = 0
            definitions_tokens = 0
        self._send_json(200, {
            "ok": True,
            "system": system_tokens,
            "definitions": definitions_tokens,
            "window": window,
        })

    def handle_health_get(self):
        """GET /api/health — probe the DeepSeek API connection (no tokens consumed).

        Uses the configured API key and base URL and calls `GET /models`, returning
        {ok, connected, key_configured, reason, detail, latency_ms, checked_at, base_url}.
        The frontend polls this for the connection status pill.
        """
        cfg = config.BACKENDS.get("deepseek") or {}
        key = (cfg.get("api_key") or "").strip() or (config.DEEPSEEK_API_KEY or "").strip()
        base_url = (cfg.get("base_url") or config.DEEPSEEK_BASE_URL or "https://api.deepseek.com").rstrip("/")
        self._send_json(200, {"ok": True, **_probe_deepseek_connection(key, base_url)})

    def handle_balance_get(self):
        """GET /api/balance — query the DeepSeek account balance for the configured API key.

        Uses DeepSeek's official `GET /user/balance` endpoint (https://api.deepseek.com/user/balance),
        authenticated with the same API key used for chat. Returns the raw balance payload on success.
        """
        cfg = config.BACKENDS.get("deepseek") or {}
        key = (cfg.get("api_key") or "").strip() or (config.DEEPSEEK_API_KEY or "").strip()
        if not key:
            self._send_json(400, {"ok": False, "error": "API key is not set"})
            return
        base_url = (cfg.get("base_url") or config.DEEPSEEK_BASE_URL or "https://api.deepseek.com").rstrip("/")
        url = base_url + "/user/balance"
        req = urllib.request.Request(url, headers={
            "Authorization": "Bearer " + key,
            "Accept": "application/json",
        })
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                body = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            detail = ""
            try:
                detail = e.read().decode("utf-8", "replace")
            except Exception:
                pass
            self._send_json(400, {"ok": False, "error": "Balance request failed (HTTP %s): %s" % (e.code, detail)})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": "Could not reach DeepSeek: %s" % e})
            return
        try:
            data = json.loads(body or "{}")
        except Exception:
            self._send_json(500, {"ok": False, "error": "Unexpected response from DeepSeek"})
            return
        self._send_json(200, {"ok": True, "balance": data})

    def handle_settings_post(self):
        """POST /api/settings — update server-adjustable settings (e.g. max_read_bytes / agent_max_iters)."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return

        # Support updating multiple fields at once; validate and update only the fields present in the request
        # Validate both read-limit fields before applying either, so a malformed request
        # cannot leave the enabled state and the byte limit out of sync.
        new_max_read_bytes = None
        new_read_limit_enabled = None
        new_auto_checkpoint_enabled = None
        if "max_read_bytes" in payload:
            value = _num(payload, "max_read_bytes", None, int)
            if value is None or value < 1024:
                self._send_json(400, {"ok": False, "error": "max_read_bytes must be an integer no smaller than 1KB"})
                return
            new_max_read_bytes = value
        if "read_limit_enabled" in payload:
            value = payload.get("read_limit_enabled")
            if not isinstance(value, bool):
                self._send_json(400, {"ok": False, "error": "read_limit_enabled must be true or false"})
                return
            new_read_limit_enabled = value
        if "auto_checkpoint_enabled" in payload:
            value = payload.get("auto_checkpoint_enabled")
            if not isinstance(value, bool):
                self._send_json(400, {"ok": False, "error": "auto_checkpoint_enabled must be true or false"})
                return
            new_auto_checkpoint_enabled = value
        if new_max_read_bytes is not None:
            set_read_limit(new_max_read_bytes)
        if new_read_limit_enabled is not None:
            # Switching the limit ON automatically selects this machine's recommendation.
            # An explicit max_read_bytes in the same request is a deliberate custom value.
            apply_recommended = (
                new_read_limit_enabled
                and not get_read_limit_enabled()
                and new_max_read_bytes is None
            )
            set_read_limit_enabled(new_read_limit_enabled, apply_recommended=apply_recommended)
        if new_auto_checkpoint_enabled is not None:
            set_auto_checkpoint_enabled(new_auto_checkpoint_enabled)
        if "agent_max_iters" in payload:
            value = _num(payload, "agent_max_iters", None, int)
            if value is None or value < 1 or value > config.AGENT_MAX_ITERS_CAP:
                self._send_json(400, {
                    "ok": False,
                    "error": "agent_max_iters must be an integer between 1 and %d" % config.AGENT_MAX_ITERS_CAP,
                })
                return
            set_agent_max_iters(value)
        if "edit_chunk_chars" in payload:
            # Size of one write/edit piece (characters) used for piecewise large-file editing.
            value = _num(payload, "edit_chunk_chars", None, int)
            if value is None:
                self._send_json(400, {"ok": False, "error": "edit_chunk_chars must be an integer"})
                return
            set_edit_chunk_chars(value)
        if "continue_enabled" in payload:
            set_continue_enabled(payload.get("continue_enabled"))
        if "continue_max_rounds" in payload:
            value = _num(payload, "continue_max_rounds", None, int)
            if value is None or value < 1 or value > 20:
                self._send_json(400, {"ok": False, "error": "continue_max_rounds must be an integer between 1 and 20"})
                return
            set_continue_max_rounds(value)
        if "max_concurrent" in payload:
            value = _num(payload, "max_concurrent", None, int)
            if value is None or value < 0 or value > config.MAX_CONCURRENT_CAP:
                self._send_json(400, {
                    "ok": False,
                    "error": "max_concurrent must be an integer between 0 and %d (0 = unlimited)" % config.MAX_CONCURRENT_CAP,
                })
                return
            set_generation_limit(value)
        if "api_key" in payload:
            backend_name = _resolve_api_key_backend(payload.get("backend"))
            if backend_name not in config.BACKENDS:
                self._send_json(400, {"ok": False, "error": "Unknown backend: " + backend_name})
                return
            try:
                set_backend_api_key(backend_name, payload.get("api_key") or "")
            except ValueError as e:
                self._send_json(400, {"ok": False, "error": str(e)})
                return

        self._send_json(200, {
            "ok": True,
            **_read_limit_settings_payload(),
            "agent_max_iters": get_agent_max_iters(),
            "edit_chunk_chars": get_edit_chunk_chars(),
            "continue_enabled": get_continue_enabled(),
            "continue_max_rounds": get_continue_max_rounds(),
            "max_concurrent": generation_snapshot()["limit"],
            "auto_checkpoint_enabled": get_auto_checkpoint_enabled(),
            "api_keys": {name: bool(cfg.get("api_key")) for name, cfg in config.BACKENDS.items()},
        })

    # --- System prompt customization (Settings → System prompts) ---
    def _prompt_state_payload(self):
        """Current prompts, customizations, profiles and live variable values for the UI."""
        data = system_prompts.describe_state()
        data["variables"] = {
            "AGENT_MAX_ATTEMPTS": get_agent_max_iters(),
            "EDIT_CHUNK_CHARS": get_edit_chunk_chars(),
        }
        return dict({"ok": True}, **data)

    def handle_prompts_get(self):
        """GET /api/prompts, /api/prompts/revisions and /api/prompts/export."""
        parsed = urllib.parse.urlparse(self.path)
        route = parsed.path.rstrip("/")
        qs = urllib.parse.parse_qs(parsed.query)
        try:
            if route == "/api/prompts/export":
                body = json.dumps(system_prompts.export_state(), ensure_ascii=False, indent=2).encode("utf-8")
                stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
                filename = "kungfu-whale-system-prompts-%s.json" % stamp
                self.send_response(200)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("Content-Disposition", "attachment; filename=\"%s\"" % filename)
                self.end_headers()
                self.wfile.write(body)
                return
            if route == "/api/prompts/revisions":
                prompt_id = (qs.get("id") or [""])[0].strip()
                lang = (qs.get("lang") or [""])[0].strip()
                if not prompt_id or not lang:
                    self._send_json(400, {"ok": False, "error": "Missing prompt id or language."})
                    return
                items = system_prompts.get_revisions(prompt_id, lang)
                self._send_json(200, {
                    "ok": True,
                    "prompt_id": prompt_id,
                    "lang": lang,
                    "items": items,
                    "revision_limit": system_prompts.MAX_REVISIONS_PER_VARIANT,
                })
                return
            if route != "/api/prompts":
                self.send_error(404)
                return
        except system_prompts.PromptError as e:
            self._send_json(e.status, {"ok": False, "error": e.message})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        try:
            self._send_json(200, self._prompt_state_payload())
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})

    def handle_prompts_post(self):
        """POST /api/prompts — save, toggle, reset, restore revisions, manage profiles or import."""
        payload, err = self._read_json_body(max_bytes=8 * 1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"ok": False, "error": "Expected a JSON object."})
            return
        action = str(payload.get("action") or "").strip()
        try:
            if action == "save":
                result = system_prompts.save_custom(
                    payload.get("id"), payload.get("lang"), payload.get("text"),
                    enabled=payload.get("enabled"))
            elif action == "toggle":
                result = system_prompts.set_custom_enabled(
                    payload.get("id"), payload.get("lang"), bool(payload.get("enabled")))
            elif action == "reset":
                result = system_prompts.reset_prompt(payload.get("id"), payload.get("lang"))
            elif action == "reset-all":
                result = system_prompts.reset_all()
            elif action == "restore-revision":
                result = system_prompts.restore_revision(
                    payload.get("id"), payload.get("lang"), payload.get("revision_id"))
            elif action == "save-preset":
                result = system_prompts.save_preset(
                    payload.get("name"), payload.get("description") or "",
                    preset_id=payload.get("preset_id"))
            elif action == "apply-preset":
                result = system_prompts.apply_preset(payload.get("preset_id"))
            elif action == "delete-preset":
                result = system_prompts.delete_preset(payload.get("preset_id"))
            elif action == "clear-active-preset":
                result = system_prompts.clear_active_preset()
            elif action == "import":
                result = system_prompts.import_state(payload.get("data"))
            else:
                self._send_json(400, {"ok": False, "error": "Unknown prompts action."})
                return
        except system_prompts.PromptError as e:
            self._send_json(e.status, {"ok": False, "error": e.message})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        try:
            self._send_json(200, dict({
                "action": action,
                "result": result if isinstance(result, dict) else {},
            }, **self._prompt_state_payload()))
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})

    # --- Local skills (Settings → Skills) ---
    def _known_skill_ids(self, folder):
        """Ids the client could legitimately have seen; rejects forged toggle ids."""
        try:
            return {item.get("id") for item in skills.inspect_skills(folder).get("skills", []) if item.get("id")}
        except Exception:
            return set()

    def handle_skills_get(self):
        """GET /api/skills?folder=... — list project/global skills for the Settings panel.

        Sub-routes: /api/skills/file?id=&path= (SKILL.md for the editor) and
        /api/skills/export?id=&path= (download the skill as a .zip).
        """
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        folder = (qs.get("folder") or [""])[0].strip() or get_remembered_folder()
        skill_id = (qs.get("id") or [""])[0].strip()
        skill_path = (qs.get("path") or [""])[0].strip()
        route = parsed.path.rstrip("/")
        try:
            if route == "/api/skills/file":
                data = skills.read_skill(folder, skill_id, skill_path)
                self._send_json(200 if data.get("ok") else 404, data)
                return
            if route == "/api/skills/export":
                try:
                    filename, payload = skills.export_skill_zip(folder, skill_id, skill_path)
                except ValueError as e:
                    status = 404 if "not found" in str(e).lower() else 400
                    self._send_json(status, {"ok": False, "error": str(e)})
                    return
                except OSError as e:
                    self._send_json(400, {"ok": False, "error": str(e)})
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Length", str(len(payload)))
                self.send_header("Content-Disposition", "attachment; filename=\"%s\"; filename*=UTF-8''%s"
                                 % (filename.encode("ascii", "replace").decode("ascii").replace('"', "_"),
                                    urllib.parse.quote(filename)))
                self.end_headers()
                self.wfile.write(payload)
                return
            data = skills.inspect_skills(folder)
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True, **data})

    def handle_skills_post(self):
        """POST /api/skills — toggle/bulk-toggle, create, import (folder or .zip), save, copy,
        move, delete or reveal skills, or create the starter skill."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"ok": False, "error": "Expected a JSON object."})
            return
        action = str(payload.get("action") or "").strip()
        folder = str(payload.get("folder") or "").strip() or get_remembered_folder()
        try:
            if action == "toggle":
                skill_id = str(payload.get("id") or "").strip()
                if not skill_id:
                    self._send_json(400, {"ok": False, "error": "Missing skill id."})
                    return
                if skill_id not in self._known_skill_ids(folder):
                    self._send_json(400, {"ok": False, "error": "Unknown skill id; reload the list and try again."})
                    return
                skills.set_skill_enabled(skill_id, bool(payload.get("enabled")))
            elif action == "create-example":
                created = skills.create_example_skill(folder)
                if not created.get("ok"):
                    self._send_json(200, {"ok": False, **created})
                    return
                self._send_json(200, {"ok": True, **created, **skills.inspect_skills(folder)})
                return
            elif action == "create":
                created = skills.create_skill(
                    folder,
                    payload.get("name"),
                    payload.get("description") or "",
                    payload.get("whenToUse") or payload.get("when_to_use") or "",
                    payload.get("instructions") or payload.get("body") or "",
                    scope=str(payload.get("scope") or "project"),
                    overwrite=bool(payload.get("overwrite")),
                )
                if not created.get("ok"):
                    # "exists" stays a 200 so the client can offer overwrite instead of an error.
                    status = 200 if created.get("exists") else 400
                    self._send_json(status, {"ok": False, **created})
                    return
                self._send_json(200, {"ok": True, **created, **skills.inspect_skills(folder)})
                return
            elif action == "import":
                # Without an explicit source path, ask for one with the native folder picker.
                source = str(payload.get("source") or "").strip()
                if not source:
                    source = native_folder_picker(
                        title="Select a skill folder (containing SKILL.md) or a folder of skills")
                    if not source:
                        self._send_json(200, {"ok": False, "cancelled": True})
                        return
                result = skills.import_skill_folder(
                    folder, source,
                    scope=str(payload.get("scope") or "project"),
                    overwrite=bool(payload.get("overwrite")),
                )
                if not result.get("ok"):
                    status = 200 if result.get("exists") else 400
                    self._send_json(status, {"ok": False, **result})
                    return
                self._send_json(200, {**result, **skills.inspect_skills(folder)})
                return
            elif action == "import-zip":
                source = str(payload.get("source") or "").strip()
                if not source:
                    source = native_open_file_picker(
                        "Select a skill archive (.zip)", ["*.zip"], "Skill archives")
                    if not source:
                        self._send_json(200, {"ok": False, "cancelled": True})
                        return
                result = skills.import_skill_zip(
                    folder, source,
                    scope=str(payload.get("scope") or "project"),
                    overwrite=bool(payload.get("overwrite")),
                )
                if not result.get("ok"):
                    status = 200 if result.get("exists") else 400
                    self._send_json(status, {"ok": False, **result})
                    return
                self._send_json(200, {**result, **skills.inspect_skills(folder)})
                return
            elif action == "bulk-toggle":
                ids = payload.get("ids")
                if not isinstance(ids, list) or not ids:
                    self._send_json(400, {"ok": False, "error": "Missing skill ids."})
                    return
                known = self._known_skill_ids(folder)
                ids = [str(item) for item in ids if str(item) in known]
                if not ids:
                    self._send_json(400, {"ok": False, "error": "Unknown skill ids; reload the list and try again."})
                    return
                skills.set_skills_enabled(ids, bool(payload.get("enabled")))
            elif action == "delete":
                items = payload.get("items")
                if not isinstance(items, list) or not items:
                    self._send_json(400, {"ok": False, "error": "Nothing to delete."})
                    return
                result = skills.delete_skills(folder, items)
                self._send_json(200 if result["deleted"] else 400, {**result, **skills.inspect_skills(folder)})
                return
            elif action == "save":
                result = skills.save_skill(
                    folder, payload.get("id"), payload.get("path"), payload.get("content"),
                    expected_mtime=payload.get("mtime"), force=bool(payload.get("force")),
                )
                if not result.get("ok"):
                    status = 409 if result.get("conflict") else 400
                    self._send_json(status, result)
                    return
                self._send_json(200, {**result, **skills.inspect_skills(folder)})
                return
            elif action in ("copy", "move"):
                result = skills.copy_skill(
                    folder, payload.get("id"), payload.get("path"),
                    scope=str(payload.get("scope") or "global"),
                    move=action == "move", overwrite=bool(payload.get("overwrite")),
                )
                if not result.get("ok"):
                    status = 200 if result.get("exists") else 400
                    self._send_json(status, result)
                    return
                self._send_json(200, {**result, **skills.inspect_skills(folder)})
                return
            elif action == "reveal":
                # Either a skill (id/path) or one of the roots ("project" / "global").
                root_name = str(payload.get("root") or "").strip().lower()
                if root_name in ("project", "global"):
                    if root_name == "project" and not skills.inspect_skills(folder)["projectAvailable"]:
                        self._send_json(400, {"ok": False, "error": "Select a working folder first."})
                        return
                    target, _scope = skills._skills_base(folder, root_name)
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target = skills.skill_folder(folder, payload.get("id"), payload.get("path"))
                    if target is None:
                        self._send_json(400, {"ok": False, "error": "Built-in skills have no folder."})
                        return
                open_in_file_manager(target)
                self._send_json(200, {"ok": True, "path": str(target)})
                return
            else:
                self._send_json(400, {"ok": False, "error": "Unknown skills action."})
                return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True, "action": action, **skills.inspect_skills(folder)})

    def handle_skills_draft(self):
        """POST /api/skills/draft — draft a new SKILL.md from the current conversation.

        Body: {messages: [{role, content}, ...], lang: "zh"|"en"}. Returns an editable draft
        {name, description, whenToUse, instructions}; saving is a separate /api/skills call so
        the user always reviews the text before anything is written to disk.
        """
        payload, err = self._read_json_body(max_bytes=2 * 1024 * 1024)
        if err:
            self.send_error(400, err)
            return
        raw_messages = payload.get("messages")
        if not isinstance(raw_messages, list) or not raw_messages:
            self._send_json(400, {"ok": False, "error": "There is no conversation to learn from yet."})
            return
        # Walk backwards so the most recent turns always survive the size cap, then restore order.
        transcript = []
        total = 0
        for message in reversed(raw_messages):
            if not isinstance(message, dict):
                continue
            role = str(message.get("role") or "").strip()
            if role not in ("user", "assistant"):
                continue
            text = content_text(message.get("content")).strip()
            if not text:
                continue
            text = text[:6000]
            if total + len(text) > 60000:
                text = text[: max(0, 60000 - total)]
            if not text:
                break
            transcript.append({"role": role, "text": text})
            total += len(text)
            if len(transcript) >= 24 or total >= 60000:
                break
        transcript.reverse()
        if not any(item["role"] == "user" for item in transcript):
            self._send_json(400, {"ok": False, "error": "The conversation needs at least one user message."})
            return
        cfg = config.BACKENDS.get("deepseek") or {}
        if not (cfg.get("api_key") or "").strip():
            self._send_json(400, {"ok": False, "error": "DeepSeek API key is not set"})
            return
        joined = "\n".join(item["text"] for item in transcript)
        lang = str(payload.get("lang") or "").strip()
        zh = lang == "zh" or any("\u4e00" <= ch <= "\u9fff" for ch in joined)
        system = system_prompts.get_prompt("skill_draft", "zh" if zh else "en")
        conversation_parts = []
        for item in transcript:
            if zh:
                label = "用户：" if item["role"] == "user" else "助手："
            else:
                label = "User:" if item["role"] == "user" else "Assistant:"
            conversation_parts.append(label + "\n" + item["text"])
        conversation = "\n\n".join(conversation_parts)
        request_messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": ("对话记录：\n" if zh else "Conversation:\n") + conversation},
        ]
        try:
            resp = _create_compatible(clients["deepseek"], {
                "model": cfg.get("model") or config.DEEPSEEK_MODEL,
                "messages": request_messages,
                "temperature": 0.3,
                "max_tokens": 3000,
            })
            raw = content_text(getattr(resp.choices[0].message, "content", "")) or ""
        except Exception as e:
            self._send_json(502, {"ok": False, "error": "Skill drafting failed: %s" % e})
            return
        try:
            draft = skills.parse_skill_draft(raw)
        except ValueError as e:
            self._send_json(502, {"ok": False, "error": str(e)})
            return
        usage = getattr(resp, "usage", None)
        usage_obj = {
            "prompt_tokens": getattr(usage, "prompt_tokens", 0) or 0,
            "completion_tokens": getattr(usage, "completion_tokens", 0) or 0,
            "total_tokens": getattr(usage, "total_tokens", 0) or 0,
        } if usage is not None else {}
        self._send_json(200, {
            "ok": True,
            "draft": draft,
            "model": cfg.get("model") or "",
            "usage": usage_obj,
        })

    # --- Memory (remember the last selected working folder) ---
    def handle_memory_get(self):
        """GET /api/memory — return the last remembered working folder (empty string if none)."""
        folder = get_remembered_folder()
        if folder:
            try:
                if not Path(folder).expanduser().is_dir():
                    folder = ""  # Folder has been deleted/moved; fall back to default
            except Exception:
                folder = ""
        self._send_json(200, {"ok": True, "folder": folder})

    def handle_session_get(self):
        """GET /api/session/<run_id> — return a persisted Agent session (full messages + progress)."""
        run_id = self.path[len("/api/session/"):].strip()
        if not run_id:
            self._send_json(400, {"ok": False, "error": "Missing run_id"})
            return
        data = _load_session(run_id)
        if data is None:
            self._send_json(404, {"ok": False, "error": "Session not found"})
            return
        self._send_json(200, {"ok": True, "session": data})

    def handle_memory_post(self):
        """POST /api/memory — save the current working folder."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        folder = (payload.get("folder") or "").strip()
        set_remembered_folder(folder)
        self._send_json(200, {"ok": True, "folder": folder})

    def handle_compact(self):
        """POST /api/compact — summarize earlier conversation turns into a single message.

        Body: {messages: [{role, content}, ...], backend: "deepseek", lang: "zh"|"en"}.
        Returns the compacted message list (summary + most recent turns kept intact).
        """
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        raw_messages = payload.get("messages")
        if not isinstance(raw_messages, list) or not raw_messages:
            self._send_json(400, {"ok": False, "error": "No messages to compact"})
            return
        backend = (payload.get("backend") or "").strip() or "deepseek"
        cfg = config.BACKENDS.get(backend) or config.BACKENDS.get("deepseek")
        lang = (payload.get("lang") or "").strip()
        zh = lang == "zh" or any("\u4e00" <= ch <= "\u9fff" for m in raw_messages for ch in content_text(m.get("content")))
        messages = [
            {"role": str(m.get("role") or "user"), "content": m.get("content") or ""}
            for m in raw_messages
            if (m.get("role") in ("user", "assistant", "system"))
        ]
        try:
            client = build_client(cfg)
            compacted = _compress_history(client, cfg, messages, zh=zh)
        except Exception as e:
            self._send_json(500, {"ok": False, "error": "Compaction failed: %s" % e})
            return
        # Only return user/assistant/system entries (drop internal tool messages for the UI).
        out = [{"role": m.get("role"), "content": m.get("content") or ""}
               for m in compacted if m.get("role") in ("user", "assistant", "system")]
        self._send_json(200, {"ok": True, "messages": out})

    # --- DeepSeek Files API / OCR proxies (documents + vision fallback) ---
    def _decode_upload(self, payload):
        """Decode {filename, data_b64} from the request body; returns (bytes, name, error)."""
        fname = (payload.get("filename") or "upload.bin").strip() or "upload.bin"
        b64 = payload.get("data_b64") or ""
        if not isinstance(b64, str) or not b64:
            return None, fname, "Missing file data"
        if b64.startswith("data:") and "," in b64:
            b64 = b64.split(",", 1)[1]
        try:
            data = base64.b64decode(b64)
        except Exception:
            return None, fname, "Invalid base64 data"
        if not data:
            return None, fname, "Empty file"
        if len(data) > 100 * 1024 * 1024:
            return None, fname, "File is too large (max 100 MiB)"
        return data, fname, None

    def _files_api_error(self, e):
        """Send a Files API / validation error with the right HTTP class."""
        status = e.status if 400 <= e.status < 500 else 502
        self._send_json(status, {"ok": False, "error": e.message, "upstream_status": e.status})

    def handle_upload_file(self):
        """POST /api/upload_file and /api/deepseek/files/upload.

        Body: {filename, purpose, data_b64, expires_seconds?}. Uploads through the DeepSeek
        Files API with per-purpose validation and content-based reuse. Returns the stored file
        object plus `reused` so the client knows whether a cached id was returned.
        """
        payload, err = self._read_json_body(max_bytes=UPLOAD_BODY_MAX_BYTES)
        if err:
            self.send_error(400, err)
            return
        purpose = (payload.get("purpose") or "").strip()
        data, fname, derr = self._decode_upload(payload)
        if derr:
            self._send_json(400, {"ok": False, "error": derr})
            return
        try:
            result = files_api.upload_file(
                fname, data, purpose,
                expires_seconds=payload.get("expires_seconds"),
            )
        except files_api.FilesApiError as e:
            self._files_api_error(e)
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": "Upload failed: %s" % e})
            return
        self._send_json(200, {
            "ok": True,
            "file": result["file"],
            "reused": bool(result.get("reused")),
            "kind": result.get("kind") or "",
        })

    def handle_deepseek_files_list(self):
        """GET /api/deepseek/files/list?limit=&after=&order=&purpose= — paginated listing."""
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        try:
            data = files_api.list_files(
                limit=(qs.get("limit") or ["100"])[0],
                after=(qs.get("after") or [""])[0] or None,
                order=(qs.get("order") or [""])[0] or None,
                purpose=(qs.get("purpose") or [""])[0] or None,
            )
        except files_api.FilesApiError as e:
            self._files_api_error(e)
            return
        payload = {"ok": True}
        payload.update(data)
        self._send_json(200, payload)

    def handle_deepseek_files_retrieve(self):
        """GET /api/deepseek/files/info?id=<file_id> — file metadata."""
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        file_id = (qs.get("id") or [""])[0].strip()
        try:
            file_obj = files_api.retrieve_file(file_id)
        except files_api.FilesApiError as e:
            self._files_api_error(e)
            return
        self._send_json(200, {"ok": True, "file": file_obj})

    def handle_deepseek_files_delete(self, file_id=None):
        """Delete a stored file (POST body {id} or DELETE /api/deepseek/files/<id>)."""
        if not file_id:
            payload, err = self._read_json_body()
            if err:
                self.send_error(400, err)
                return
            file_id = (payload.get("id") or "").strip()
        if not file_id:
            self._send_json(400, {"ok": False, "error": "Missing file id"})
            return
        try:
            result = files_api.delete_file(file_id)
        except files_api.FilesApiError as e:
            self._files_api_error(e)
            return
        self._send_json(200, {"ok": True, "result": result})

    def handle_tts(self):
        """POST /api/tts — synthesize speech with DeepSeek TTS and return WAV audio.

        Body: {text, voice_id?, format?, filter_markdown?}. Text is capped at 10,000 billed
        characters; long text is split into sentence-boundary chunks and merged into one WAV.
        """
        payload, err = self._read_json_body(max_bytes=256 * 1024)
        if err:
            self.send_error(400, err)
            return
        text = payload.get("text") or ""
        voice = (payload.get("voice_id") or tts_api.DEFAULT_VOICE).strip()
        fmt = (payload.get("format") or "wav").strip().lower()
        filter_md = payload.get("filter_markdown")
        try:
            result = tts_api.synthesize(
                text,
                voice_id=voice,
                fmt=fmt,
                filter_markdown=True if filter_md is None else bool(filter_md),
            )
        except tts_api.TtsApiError as e:
            status = e.status if 400 <= e.status < 500 else 502
            self._send_json(status, {"ok": False, "error": e.message, "upstream_status": e.status})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": "Speech synthesis failed: %s" % e})
            return
        data = result["audio"]
        self.send_response(200)
        self.send_header("Content-Type", result["mime"])
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-TTS-Billed", str(result["billed"]))
        self.send_header("X-TTS-Chunks", str(result["chunks"]))
        self.send_header("X-TTS-Duration", str(result["duration"]))
        self.send_header("X-TTS-Voice", result["voice_id"])
        tts_cost = usage_costs.tts_record(result["billed"])
        self.send_header("X-TTS-Cost-Cny", "%.8f" % tts_cost["cny"])
        self.send_header("X-TTS-Promo-Cost-Cny", "%.8f" % tts_cost["promoCny"])
        self.end_headers()
        self.wfile.write(data)

    def handle_asr(self):
        """POST /api/asr — transcribe raw audio (any ffmpeg-readable format) locally→DeepSeek.

        The browser sends the recording/attachment body with X-Filename; the service converts it
        to 16 kHz mono WAV, slices long audio into <120 s pieces, calls DeepSeek ASR and returns
        the joined transcript. Microphone recordings are capped client-side at two minutes.
        """
        try:
            length = int(self.headers.get("Content-Length", 0))
        except ValueError:
            self._send_json(400, {"ok": False, "error": "Invalid Content-Length"})
            return
        if length <= 0:
            self._send_json(400, {"ok": False, "error": "Audio body is empty"})
            return
        if length > 64 * 1024 * 1024:
            self._send_json(413, {"ok": False, "error": "Audio upload is larger than 64 MB"})
            return
        data = self.rfile.read(length)
        raw_name = urllib.parse.unquote(self.headers.get("X-Filename") or "audio.webm")
        filename = Path(raw_name).name or "audio.webm"
        suffix = Path(filename).suffix.lower() or ".audio"
        tmp_path = None
        try:
            fd, tmp = tempfile.mkstemp(prefix="dsh-asr-upload-", suffix=suffix)
            tmp_path = Path(tmp)
            with os.fdopen(fd, "wb") as fh:
                fh.write(data)
            result = asr_tools.transcribe_path(tmp_path, max_seconds=asr_tools.MAX_SECONDS)
        except asr_api.AsrApiError as e:
            status = e.status if 400 <= e.status <= 599 else 502
            self._send_json(status, {"ok": False, "error": e.message, "upstream_status": e.status})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": "Transcription failed: %s" % e})
            return
        finally:
            if tmp_path is not None:
                try:
                    tmp_path.unlink()
                except OSError:
                    pass
        self._send_json(200, dict({"ok": True, "cost": usage_costs.asr_record(result["billed_seconds"])}, **result))

    def handle_enhance_prompt(self):
        """POST /api/enhance_prompt — turn an ASR transcript into a polished coding prompt."""
        payload, err = self._read_json_body(max_bytes=64 * 1024)
        if err:
            self.send_error(400, err)
            return
        text = str(payload.get("text") or "").strip()
        if not text:
            self._send_json(400, {"ok": False, "error": "Transcript is empty"})
            return
        if len(text) > 8000:
            self._send_json(400, {"ok": False, "error": "Transcript is too long to enhance"})
            return
        zh = any("\u4e00" <= ch <= "\u9fff" for ch in text)
        cfg = config.BACKENDS.get("deepseek") or {}
        if not (cfg.get("api_key") or "").strip():
            self._send_json(400, {"ok": False, "error": "DeepSeek API key is not set"})
            return
        system = system_prompts.get_prompt("enhance", "zh" if zh else "en")
        messages = [
            {"role": "system", "content": system},
            {"role": "user", "content": "Spoken transcript:\n" + text},
        ]
        try:
            resp = _create_compatible(clients["deepseek"], {
                "model": cfg.get("model") or config.DEEPSEEK_MODEL,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 1000,
            })
            out = (content_text(getattr(resp.choices[0].message, "content", "")) or "").strip()
        except Exception as e:
            self._send_json(502, {"ok": False, "error": "Prompt polishing failed: %s" % e})
            return
        if not out:
            self._send_json(502, {"ok": False, "error": "The model returned an empty prompt"})
            return
        if out.startswith("```"):
            out = out.split("\n", 1)[-1]
            if "```" in out:
                out = out.rsplit("```", 1)[0]
            out = out.strip()
        if len(out) >= 2 and out[0] == out[-1] and out[0] in ('"', "'", "“", "”"):
            out = out[1:-1].strip()
        usage = getattr(resp, "usage", None)
        usage_obj = {
            "prompt_tokens": getattr(usage, "prompt_tokens", 0) or 0,
            "completion_tokens": getattr(usage, "completion_tokens", 0) or 0,
            "total_tokens": getattr(usage, "total_tokens", 0) or 0,
            "prompt_cache_hit_tokens": getattr(usage, "prompt_cache_hit_tokens", 0) or 0,
            "prompt_cache_miss_tokens": getattr(usage, "prompt_cache_miss_tokens", 0) or 0,
        } if usage is not None else {}
        self._send_json(200, {"ok": True, "text": out, "model": cfg.get("model") or "",
                              "usage": usage_obj, "completed_at_ms": int(time.time() * 1000)})

    def handle_ocr(self):
        """POST /api/ocr — extract text with DeepSeek OCR (POST /v1/tools/ocr).

        Body: {filename, purpose, data_b64}. Returns {text, pages, page_count, usage}. Used
        as the vision fallback for models without native images and for documents that the
        model cannot reference through the Files API.
        """
        payload, err = self._read_json_body(max_bytes=UPLOAD_BODY_MAX_BYTES)
        if err:
            self.send_error(400, err)
            return
        purpose = (payload.get("purpose") or "text_recognition").strip()
        if purpose not in ("text_recognition", "rich_layout_recognition"):
            purpose = "text_recognition"
        data, fname, derr = self._decode_upload(payload)
        if derr:
            self._send_json(400, {"ok": False, "error": derr})
            return
        try:
            result = _deepseek_post_multipart(
                "/v1/tools/ocr", [("purpose", purpose)], "file", fname, data, timeout=180)
        except urllib.error.HTTPError as e:
            self._send_json(400, {"ok": False, "error": _http_error_text(e, "OCR failed")})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": "OCR failed: %s" % e})
            return
        pages = result.get("pages") or []
        text = "\n\n".join((p.get("text") or "").strip() for p in pages if isinstance(p, dict))
        page_count = int(result.get("page_count") or len(pages) or 0)
        self._send_json(200, {
            "ok": True,
            "text": text,
            "pages": pages,
            "page_count": page_count,
            "usage": result.get("usage") or {},
            "cost": usage_costs.ocr_record(page_count),
        })

    # --- Checkpoints (snapshot / restore) ---
    def handle_checkpoint_list(self):
        """GET /api/checkpoints?path=<folder path> — list the checkpoints of that working folder."""
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        folder = (qs.get("path") or [""])[0].strip()
        if not folder:
            self._send_json(400, {"ok": False, "error": "Missing path parameter"})
            return
        try:
            checkpoints = _list_checkpoints(folder)
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True, "checkpoints": checkpoints})

    def handle_checkpoint_create(self):
        """POST /api/checkpoint/create — create a checkpoint snapshot for the working folder."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        folder = (payload.get("path") or "").strip()
        if not folder:
            self._send_json(400, {"ok": False, "error": "Missing path"})
            return
        label = (payload.get("label") or "").strip()
        try:
            cp = _create_checkpoint(folder, label)
        except FileNotFoundError as e:
            self._send_json(404, {"ok": False, "error": str(e)})
            return
        except PermissionError as e:
            self._send_json(403, {"ok": False, "error": str(e)})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True, "checkpoint": cp})

    def handle_checkpoint_open(self):
        """POST /api/checkpoint/open — open this working folder's checkpoint storage folder."""
        payload, err = self._read_json_body(max_bytes=64 * 1024)
        if err:
            self._send_json(400, {"ok": False, "error": err})
            return
        folder = (payload.get("path") or "").strip()
        if not folder:
            self._send_json(400, {"ok": False, "error": "Missing path"})
            return
        if not Path(folder).expanduser().is_dir():
            self._send_json(404, {"ok": False, "error": "Folder does not exist: " + folder})
            return
        try:
            target = checkpoints.checkpoint_folder(folder, create=True)
            open_in_file_manager(target)
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True, "path": str(target)})

    def handle_checkpoint_restore(self):
        """POST /api/checkpoint/restore — restore the working folder to the specified checkpoint."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        folder = (payload.get("path") or "").strip()
        cid = (payload.get("id") or "").strip()
        if not folder or not cid:
            self._send_json(400, {"ok": False, "error": "Missing path or id"})
            return
        try:
            _restore_checkpoint(folder, cid)
        except FileNotFoundError as e:
            self._send_json(404, {"ok": False, "error": str(e)})
            return
        except PermissionError as e:
            self._send_json(403, {"ok": False, "error": str(e)})
            return
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True})

    def handle_checkpoint_delete(self):
        """POST /api/checkpoint/delete — delete one checkpoint (`id`) or a selection (`ids`)."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        folder = (payload.get("path") or "").strip()
        raw_ids = payload.get("ids")
        if raw_ids is None:
            raw_ids = [payload.get("id")]
        if not isinstance(raw_ids, list):
            self._send_json(400, {"ok": False, "error": "ids must be a list"})
            return
        if len(raw_ids) > 500:
            self._send_json(400, {"ok": False, "error": "Too many checkpoints selected (max 500)"})
            return
        ids = [str(cid or "").strip() for cid in raw_ids]
        ids = [cid for cid in ids if cid]
        if not folder or not ids:
            self._send_json(400, {"ok": False, "error": "Missing path or id"})
            return
        try:
            result = _delete_checkpoints(folder, ids)
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True, "deleted": result["deleted"], "missing": result["missing"]})

    # --- Python interpreter discovery ---
    def handle_python_envs(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        folder = (qs.get("path") or [""])[0].strip() or str(BASE_DIR)
        candidates = discover_python_envs(folder)

        def enrich(c):
            c = dict(c)
            c["version"] = _py_version(c["path"])
            return c

        if candidates:
            with concurrent.futures.ThreadPoolExecutor(max_workers=min(4, len(candidates))) as ex:
                candidates = list(ex.map(enrich, candidates))

        envs = []
        for c in candidates:
            version = c.get("version") or ""
            if c["kind"] == "current":
                venv = _venv_name(c["path"]) or ""
                if venv and version:
                    label = "Current interpreter · %s · Python %s" % (venv, version)
                elif version:
                    label = "Current interpreter · Python %s" % version
                else:
                    label = "Current interpreter (%s)" % Path(c["path"]).name
            elif c["kind"] == "venv":
                venv = c.get("detail") or ""
                label = ("%s · Python %s" % (venv, version)) if version else ("%s (venv)" % venv)
            elif c["kind"] == "conda":
                venv = c.get("detail") or ""
                label = ("conda: %s · Python %s" % (venv, version)) if version else ("conda: %s" % venv)
            else:
                venv = _venv_name(c["path"]) or ""
                if venv and version:
                    label = "%s · Python %s" % (venv, version)
                elif version:
                    label = "Python %s" % version
                else:
                    label = "Python (%s)" % Path(c["path"]).name
            envs.append({"path": c["path"], "label": label, "kind": c["kind"], "version": version, "venv": venv})
        self._send_json(200, {"ok": True, "envs": envs})

    def handle_python_inspect(self):
        """GET /api/python/inspect?path=<interpreter path> — validate the interpreter path manually specified by the user."""
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        path_str = (qs.get("path") or [""])[0].strip()
        if not path_str:
            self._send_json(400, {"ok": False, "error": "Missing path parameter"})
            return
        p = Path(path_str).expanduser()
        try:
            p = p.resolve()
        except Exception:
            pass
        if not p.is_file():
            self._send_json(400, {"ok": False, "error": "Not a valid interpreter file: " + str(p)})
            return
        version = _py_version(str(p))
        venv = _venv_name(str(p)) or ""
        if venv and version:
            label = "%s · Python %s" % (venv, version)
        elif version:
            label = "Python %s" % version
        else:
            label = "Python (%s)" % p.name
        self._send_json(200, {
            "ok": True,
            "path": str(p),
            "label": label,
            "kind": "custom",
            "version": version or "",
            "venv": venv,
        })

    def handle_python_set_current(self):
        """POST /api/python/current — set the user-selected interpreter as the current interpreter."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        path_str = (payload.get("path") or "").strip()
        if not path_str:
            self._send_json(400, {"ok": False, "error": "Missing path"})
            return
        p = Path(path_str).expanduser()
        try:
            p = p.resolve()
        except Exception:
            pass
        if not p.is_file():
            self._send_json(400, {"ok": False, "error": "Not a valid interpreter file: " + str(p)})
            return
        set_current_python(str(p))
        self._send_json(200, {"ok": True, "path": str(p)})

    # --- Python run (SSE streaming output) ---
    def handle_python_run(self):
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        script = Path((payload.get("path") or "").strip())
        interpreter = (payload.get("interpreter") or "").strip()
        args = payload.get("args") or []

        # Fall back to the current interpreter (following the user's latest selection) when unspecified or invalid
        if not interpreter or not Path(interpreter).is_file():
            interpreter = get_current_python()
        if not script.is_file():
            self.send_error(400, "Script does not exist")
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        run_id = uuid.uuid4().hex
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"

        try:
            proc = subprocess.Popen(
                [interpreter, str(script)] + [str(a) for a in args],
                cwd=str(script.parent) or None,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
                env=env,
                creationflags=(CREATE_NO_WINDOW | CREATE_NEW_PROCESS_GROUP) if IS_WIN else 0,
            )
        except Exception as e:
            sse(self.wfile, {"type": "error", "message": "Unable to start interpreter: " + str(e)})
            return

        with _RUNNING_LOCK:
            _RUNNING[run_id] = proc
        sse(self.wfile, {"type": "start", "run_id": run_id,
                         "command": " ".join([interpreter, str(script)] + [str(a) for a in args])})

        killed = False
        try:
            while True:
                line = proc.stdout.readline()
                if not line:
                    break
                try:
                    sse(self.wfile, {"type": "output", "content": line})
                except (BrokenPipeError, ConnectionResetError):
                    killed = True
                    _terminate_process(proc)
                    break
            if not killed:
                proc.wait()
                sse(self.wfile, {"type": "exit", "code": proc.returncode})
        finally:
            if killed or proc.poll() is None:
                _terminate_process(proc)
            with _RUNNING_LOCK:
                _RUNNING.pop(run_id, None)

    def handle_python_stop(self):
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        run_id = payload.get("run_id") or ""
        with _RUNNING_LOCK:
            proc = _RUNNING.get(run_id)
        if not proc:
            self._send_json(404, {"ok": False, "error": "Process does not exist or has already exited"})
            return
        _terminate_process(proc)
        self._send_json(200, {"ok": True})

    # --- Notebook kernels (/api/notebook/*) ---
    def handle_notebook_languages(self):
        """GET /api/notebook/languages[?refresh=1] — cell languages and whether each is installed."""
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(self.path).query)
        force = (qs.get("refresh") or [""])[0] in ("1", "true")
        try:
            languages = notebook_langs.detect_languages(force=force)
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True, "languages": languages})

    def _notebook_folder(self, payload):
        folder = (payload.get("folder") or "").strip()
        if not folder:
            raise ValueError("Missing working folder")
        path = Path(folder).expanduser().resolve()
        if not path.is_dir():
            raise ValueError("Working folder does not exist")
        return str(path)

    def handle_notebook_run(self):
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        code = payload.get("code")
        if not isinstance(code, str):
            self._send_json(400, {"ok": False, "error": "code is required"})
            return
        if len(code) > 500_000:
            self._send_json(400, {"ok": False, "error": "Cell is too large (limit 500 KB)"})
            return
        try:
            folder = self._notebook_folder(payload)
        except ValueError as e:
            self._send_json(400, {"ok": False, "error": str(e)})
            return
        interpreter = (payload.get("interpreter") or "").strip() or None
        try:
            result = notebook.run_code(folder, code, interpreter=interpreter)
        except Exception as e:
            self._send_json(200, notebook._error("Notebook kernel error: %s" % e))
            return
        self._send_json(200, result)

    def handle_notebook_run_stream(self):
        """POST /api/notebook/run_stream — run a cell, streaming stdout/stderr as SSE events.

        Events: {"type": "stream", "name", "text"}, {"type": "display" | "execute_result", "data"}
        while running, then one {"type": "result", ...} carrying the same fields as /api/notebook/run.
        """
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        code = payload.get("code")
        if not isinstance(code, str):
            self._send_json(400, {"ok": False, "error": "code is required"})
            return
        if len(code) > 500_000:
            self._send_json(400, {"ok": False, "error": "Cell is too large (limit 500 KB)"})
            return
        try:
            folder = self._notebook_folder(payload)
        except ValueError as e:
            self._send_json(400, {"ok": False, "error": str(e)})
            return
        interpreter = (payload.get("interpreter") or "").strip() or None

        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream; charset=utf-8")
        self.send_header("Cache-Control", "no-cache")
        self.send_header("Connection", "close")
        self.send_header("X-Accel-Buffering", "no")
        self.end_headers()

        state = {"gone": False}
        kernel = None

        def on_event(event):
            if state["gone"]:
                return
            try:
                if event.get("type") == "stream":
                    sse(self.wfile, {"type": "stream", "name": event.get("name") or "stdout",
                                     "text": event.get("text") or ""})
                else:
                    sse(self.wfile, {"type": event.get("type"), "data": event.get("data") or {}})
            except (BrokenPipeError, ConnectionResetError, OSError):
                # The page went away: stop the cell instead of letting it run unobserved.
                state["gone"] = True
                if kernel is not None:
                    kernel.interrupt()

        try:
            kernel = notebook.get_kernel(folder, interpreter)
            result = kernel.execute(code, on_event=on_event)
        except Exception as e:
            result = notebook._error("Notebook kernel error: %s" % e)
        if state["gone"]:
            return
        result = dict(result)
        result["type"] = "result"
        try:
            sse(self.wfile, result)
        except (BrokenPipeError, ConnectionResetError, OSError):
            pass

    def handle_notebook_interrupt(self):
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        try:
            folder = self._notebook_folder(payload)
        except ValueError as e:
            self._send_json(400, {"ok": False, "error": str(e)})
            return
        try:
            interrupted = notebook.interrupt_kernel(folder)
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True, "interrupted": bool(interrupted)})

    def handle_notebook_restart(self):
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        try:
            folder = self._notebook_folder(payload)
        except ValueError as e:
            self._send_json(400, {"ok": False, "error": str(e)})
            return
        try:
            notebook.restart_kernel(folder)
        except Exception as e:
            self._send_json(500, {"ok": False, "error": str(e)})
            return
        self._send_json(200, {"ok": True})

    # --- Interactive terminal ---
    def handle_terminal_start(self):
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        interpreter = (payload.get("interpreter") or "").strip()
        cwd = (payload.get("cwd") or "").strip()
        # Fall back to the current interpreter (following the user's latest selection) when unspecified or invalid
        if not interpreter or not Path(interpreter).is_file():
            interpreter = get_current_python()
        if cwd:
            p = Path(cwd).expanduser()
            cwd = str(p) if p.is_dir() else None
        _prune_exited_terms()
        term_id = _start_term(interpreter, cwd)
        if not term_id:
            self._send_json(500, {"ok": False, "error": "Unable to start the terminal process"})
            return
        self._send_json(200, {"ok": True, "term_id": term_id})

    def handle_terminal_input(self):
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        term_id = payload.get("term_id") or ""
        text = payload.get("input") or ""
        with _TERM_LOCK:
            term = _TERM.get(term_id)
        if not term:
            self._send_json(404, {"ok": False, "error": "Terminal session does not exist or has ended"})
            return
        try:
            term["proc"].stdin.write(text.encode("utf-8"))
            term["proc"].stdin.flush()
        except Exception as e:
            self._send_json(500, {"ok": False, "error": "Write failed: " + str(e)})
            return
        self._send_json(200, {"ok": True})

    def handle_terminal_output(self):
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        term_id = (qs.get("term_id") or [""])[0].strip()
        try:
            seq = int((qs.get("seq") or ["0"])[0])
        except (TypeError, ValueError):
            seq = 0
        with _TERM_LOCK:
            term = _TERM.get(term_id)
        if not term:
            self._send_json(404, {"ok": False, "error": "Terminal session does not exist or has ended"})
            return
        with term["lock"]:
            buf = list(term["buf"])
            exited = term["exited"]
            code = term["code"]
        data = "".join(buf[seq:])
        self._send_json(200, {
            "ok": True,
            "data": data,
            "seq": len(buf),
            "exited": exited,
            "code": code,
        })

    def handle_terminal_stop(self):
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        term_id = payload.get("term_id") or ""
        with _TERM_LOCK:
            term = _TERM.get(term_id)
        if not term:
            self._send_json(404, {"ok": False, "error": "Terminal session does not exist or has ended"})
            return
        _terminate_process(term["proc"])
        with _TERM_LOCK:
            _TERM.pop(term_id, None)
        self._send_json(200, {"ok": True})

    def handle_command_approval(self):
        """POST /api/command/approval — relay the user's approve/deny decision for a pending Agent command."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        aid = (payload.get("id") or "").strip()
        action = (payload.get("action") or "").strip()
        command = (payload.get("command") or "").strip()
        if not aid or action not in ("approve", "deny"):
            self._send_json(400, {"ok": False, "error": "Missing id or action parameter"})
            return
        ok = _resolve_approval(aid, action, command or None)
        self._send_json(200 if ok else 404, {"ok": ok})

    def handle_command_run_get(self):
        """GET /api/command-run?id=..&offset=..&limit=.. — metadata + a slice of the full command transcript."""
        parsed = urllib.parse.urlparse(self.path)
        qs = urllib.parse.parse_qs(parsed.query)
        rid = (qs.get("id") or [""])[0].strip()
        if not rid:
            self._send_json(400, {"ok": False, "error": "Missing command run id"})
            return
        try:
            offset = int((qs.get("offset") or ["0"])[0])
            limit = int((qs.get("limit") or ["400000"])[0])
        except Exception:
            self._send_json(400, {"ok": False, "error": "offset/limit must be integers"})
            return
        data = command_runs.api_record(rid, offset=offset, limit=limit)
        if not data:
            self._send_json(404, {"ok": False, "error": "Command run record not found"})
            return
        self._send_json(200, data)

    def handle_command_run_stop(self):
        """POST /api/command-run/stop — stop one running command (not the whole Agent run)."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        rid = str(payload.get("id") or "").strip()
        if not rid:
            self._send_json(400, {"ok": False, "error": "Missing command run id"})
            return
        if command_runs.stop(rid):
            self._send_json(200, {"ok": True, "stopping": True, "id": rid})
            return
        if command_runs.get_record(rid):
            self._send_json(409, {"ok": False, "error": "Command is no longer running"})
            return
        self._send_json(404, {"ok": False, "error": "Command run not found"})

    def handle_agent_stop(self):
        """POST /api/agent/stop — request a running Agent loop to stop cleanly at the next check."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        run_id = (payload.get("run_id") or "").strip()
        if not run_id:
            self._send_json(400, {"ok": False, "error": "Missing run_id"})
            return
        if _cancel_run(run_id):
            stopped_commands = command_runs.stop_for_run(run_id)
            self._send_json(200, {"ok": True, "stopped_commands": stopped_commands})
        else:
            self._send_json(404, {"ok": False, "error": "Unknown run_id"})

    def handle_ask_answer(self):
        """POST /api/ask/answer — relay the user's answer for a pending interactive Agent question."""
        payload, err = self._read_json_body()
        if err:
            self.send_error(400, err)
            return
        aid = (payload.get("id") or "").strip()
        answer = payload.get("answer")
        if not aid:
            self._send_json(400, {"ok": False, "error": "Missing id parameter"})
            return
        ok = _resolve_ask(aid, answer)
        self._send_json(200 if ok else 404, {"ok": ok})

    def _stream(self, payload):
        wfile = self.wfile

        # No longer trim historical messages: the full context is handed to the model (the model has its own context-window handling)
        messages = payload.get("messages") or []

        # Determine whether to use Chinese messages: the UI is in Chinese, or the user's latest
        # message is written in Chinese. Used for both the system prompt and error messages.
        lang = (payload.get("lang") or "").strip()
        last_user = ""
        for _m in reversed(messages):
            if _m.get("role") == "user":
                last_user = content_text(_m.get("content"))
                break
        zh = lang == "zh" or any("\u4e00" <= _ch <= "\u9fff" for _ch in last_user)

        # Select the DeepSeek model (backend field = model id). "auto" is a meta-model: it is
        # resolved to the Pro member for model-agnostic setup, then routed per phase below.
        backend = payload.get("backend") or config.DEFAULT_BACKEND
        auto_mode = (backend == config.AUTO_BACKEND)
        if not auto_mode and backend not in config.BACKENDS:
            backend = config.DEFAULT_BACKEND
        setup_backend = config.AUTO_PLANNER_MODEL if auto_mode else backend
        cfg = config.BACKENDS[setup_backend]
        client = clients[setup_backend]

        # DeepSeek requires a real API key; fail fast with a clear message instead of a
        # confusing 401 from the upstream service when the key was never configured.
        if cfg.get("kind") == "deepseek" and not cfg.get("api_key"):
            sse(wfile, {"type": "error", "message": (
                "DeepSeek API 密钥未设置；请在设置中添加后再聊天。"
                if zh else "DeepSeek API key is not set; add it in Settings before chatting")})
            return

        max_tokens = _num(payload, "max_tokens", config.DEFAULT_MAX_TOKENS, int)
        backend_max = cfg.get("max_tokens")
        if backend_max:
            max_tokens = min(max_tokens, backend_max)  # Backend output cap
        temperature = _num(payload, "temperature", 0.7, float)
        top_p = _num(payload, "top_p", 0.95, float)

        # Agent mode: when enabled and a folder is specified, run the file-tool loop.
        # Plan mode also runs the loop (read-only) when a folder is provided, so the model can
        # explore the project before writing the plan.
        agent_mode = bool(payload.get("agent"))
        # Permission mode: plan (read-only) / ask (default, prompts for approval) / agent (auto-approves
        # tools and commands; CUA still asks for per-app consent inside computer_use).
        # Legacy "auto-edit" / "yolo" values are mapped to "agent"; unknown values fall back to "ask".
        mode = (payload.get("mode") or "").strip() or "ask"
        if mode in ("auto-edit", "yolo"):
            mode = "agent"
        if mode not in ("plan", "ask", "agent"):
            mode = "ask"
        plan_mode = (mode == "plan")
        folder = (payload.get("folder") or "").strip()
        run_id = (payload.get("run_id") or "").strip() or None

        # AI programming assistant: inject the system prompt (skip if a system message already exists)
        if not any(m.get("role") == "system" for m in messages):
            system_prompt = _resolve_chat_system_prompt(agent_mode, bool(folder), plan_mode, zh)
            messages = [{"role": "system", "content": system_prompt}] + messages

        # Retained context from earlier turns in this browser-history session. It is deliberately
        # separate from the display messages: the UI may show a compact transcript while the model
        # still receives the task plan, tool calls/results and final outcome.
        _inject_conversation_context(messages, payload.get("context"))

        # DeepSeek thinking mode + thinking level (reasoning effort). All abilities are on by default.
        thinking = bool(payload.get("enable_thinking", True))
        reasoning_effort = config.normalize_reasoning_effort(
            (payload.get("reasoning_effort") or "").strip()
            or cfg.get("reasoning_effort") or config.DEEPSEEK_REASONING_EFFORT)

        if auto_mode:
            if mode == "plan" or not folder:
                # Auto routing needs Ask/Agent mode and a working folder; Plan mode stays read-only,
                # so it falls back to the Pro single-model path.
                auto_mode = False
                backend = config.AUTO_PLANNER_MODEL
                cfg = config.BACKENDS[backend]
                client = clients[backend]
            else:
                self._run_auto_agent(wfile, messages, max_tokens, temperature, top_p, folder,
                                     enable_thinking=thinking, mode=mode, run_id=run_id,
                                     reasoning_effort=reasoning_effort, zh=zh)
                return

        if agent_mode and folder:
            self._run_agent(wfile, client, cfg, messages, max_tokens, temperature, top_p, folder,
                            enable_thinking=thinking, mode=mode, run_id=run_id,
                            reasoning_effort=reasoning_effort, zh=zh)
            return

        # Request-level parameters: DeepSeek controls thinking via the `thinking` extra_body flag.
        # Send `disabled` explicitly when the toggle is off (thinking is enabled by default);
        # `reasoning_effort` only applies while thinking is enabled.
        create_extra = {
            "extra_body": {"thinking": {"type": "enabled" if thinking else "disabled"}},
        }
        if thinking:
            create_extra["reasoning_effort"] = reasoning_effort

        # Concurrency limit: independent chats run together up to LLM_MAX_CONCURRENT
        # (default 4); excess requests wait in FIFO order with live position updates.
        def _chat_wait(status):
            sse(wfile, {"type": "generation_queue", **status})

        try:
            admitted = acquire_generation_slot(run_id=run_id, label="chat", on_wait=_chat_wait)
        except (BrokenPipeError, ConnectionResetError, OSError):
            return
        if not admitted:
            try:
                sse(wfile, {"type": "error", "message": ("服务器繁忙，请稍后再试" if zh else "Server is busy, please try again later")})
            except (BrokenPipeError, ConnectionResetError, OSError):
                pass
            return
        lease = current_generation_lease() or {}
        try:
            sse(wfile, {"type": "generation_queue", "state": "running",
                        "active": lease.get("active", 1), "limit": lease.get("limit", 0),
                        "waited_ms": lease.get("waited_ms", 0)})
        except (BrokenPipeError, ConnectionResetError, OSError):
            release_generation_slot()
            return

        # Count the request with DeepSeek's official tokenizer and reserve room
        # for the complete output allowance before every call. Near the limit,
        # older history is summarized/pruned first.
        try:
            messages, max_tokens = _fit_context(
                client, cfg, messages, max_tokens, zh=zh,
                enable_thinking=thinking,
                reasoning_effort=reasoning_effort if thinking else None,
            )
        except RuntimeError as exc:
            sse(wfile, {"type": "error", "message": str(exc)})
            release_generation_slot()
            return
        _bd = build_usage_breakdown(
            messages, None,
            enable_thinking=thinking,
            reasoning_effort=reasoning_effort if thinking else None,
        )
        sse(wfile, {"type": "context",
                    "system": _bd["system"],
                    "definitions": _bd["definitions"],
                    "tool_calls": _bd["tool_calls"],
                    "conversation": _bd["conversation"],
                    "total": _bd["total"],
                    "window": _context_window(cfg),
                    "max_output": max_tokens,
                    "source": _bd.get("source", "heuristic_fallback")})

        finish_reason = None
        cont_messages = list(messages)
        max_rounds = get_continue_max_rounds()

        try:
            for _round in range(max_rounds + 1):
                create_kwargs = dict(
                    model=cfg["model"],
                    messages=cont_messages,
                    temperature=temperature,
                    top_p=top_p,
                    max_tokens=max_tokens,
                    stream=True,
                    stream_options={"include_usage": True},
                    **create_extra,
                )
                # Degrades automatically if the backend rejects optional parameters.
                call_start_time = time.monotonic()
                stream = _create_compatible(client, create_kwargs)
                turn_text, turn_reasoning, _tool_acc, turn_usage, turn_first, turn_finish = _consume_stream(
                    stream, wfile, call_start_time)
                call_completion_time = time.monotonic()
                # Emit exact usage for each completed provider call as soon as it settles,
                # matching DSH's whole-log token total and decode-throughput definitions.
                if turn_usage and (turn_usage.get("total_tokens") or turn_usage.get("completion_tokens")):
                    _emit_usage(
                        wfile, turn_usage, call_start_time, turn_first,
                        model=cfg["model"], completion_time=call_completion_time,
                    )
                finish_reason = turn_finish
                # Continue only when the reply was cut off by the output token limit; keep the
                # partial answer and ask the model to continue in smaller pieces (never repeat).
                if (finish_reason != "length" or not get_continue_enabled()
                        or _round >= max_rounds or not turn_text):
                    break
                cont_messages = cont_messages + [
                    {"role": "assistant", "content": turn_text},
                    {"role": "system", "content": config.CONTINUE_SYSTEM_MESSAGE_ZH if zh else config.CONTINUE_SYSTEM_MESSAGE},
                ]
        except (BrokenPipeError, ConnectionResetError):
            return  # Client disconnected; stop generating
        except (APITimeoutError, APIConnectionError):
            sse(wfile, {"type": "error", "message": (("无法连接到模型服务 %s（%s），请检查后端配置" % (cfg["name"], cfg["base_url"])) if zh else "Cannot connect to model service %s (%s), please check the backend configuration" % (cfg["name"], cfg["base_url"]))})
            return
        except APIStatusError as e:
            msg = getattr(e, "message", None) or ""
            sse(wfile, {"type": "error", "message": (("模型服务返回错误 %s：%s" % (e.status_code, msg)) if zh else "Model service returned error %s: %s" % (e.status_code, msg))})
            return
        finally:
            release_generation_slot()

        sse(wfile, {"type": "done"})

    def _run_agent(self, wfile, client, cfg, messages, max_tokens, temperature, top_p, folder,
                   enable_thinking=True, mode="ask", run_id=None, reasoning_effort=None, zh=False):
        """Agent mode entry point (delegates to agent.run_agent)."""
        with command_runs.bind_stream(wfile, run_id=run_id):
            agent.run_agent(wfile, client, cfg, messages, max_tokens, temperature, top_p, folder,
                            enable_thinking=enable_thinking, mode=mode, run_id=run_id,
                            reasoning_effort=reasoning_effort, zh=zh)

    def _run_auto_agent(self, wfile, messages, max_tokens, temperature, top_p, folder,
                        enable_thinking=True, mode="ask", run_id=None, reasoning_effort=None, zh=False):
        """Auto model entry point: Pro plans the route, then the agent loop routes Pro/Flash."""
        with command_runs.bind_stream(wfile, run_id=run_id):
            agent.run_auto_agent(wfile, messages, max_tokens, temperature, top_p, folder,
                                 enable_thinking=enable_thinking, mode=mode, run_id=run_id,
                                 reasoning_effort=reasoning_effort, zh=zh)

# ------------------------- Graceful shutdown -------------------------
# The active HTTP server, so signal/console handlers can request a clean stop. `shutdown()` must
# run on a thread other than the one blocked in `serve_forever()`, so handlers spawn a daemon thread.
_active_server = None
_active_server_lock = threading.Lock()


def _get_active_server():
    with _active_server_lock:
        return _active_server


def _set_active_server(server):
    global _active_server
    with _active_server_lock:
        _active_server = server


def _cleanup_child_processes():
    """Terminate interactive terminals and running Python processes spawned by this app."""
    with _TERM_LOCK:
        terms = list(_TERM.values())
    for term in terms:
        _terminate_process(term["proc"])
    with _RUNNING_LOCK:
        procs = list(_RUNNING.values())
    for proc in procs:
        _terminate_process(proc)


def request_shutdown():
    """Ask the running server to stop cleanly (safe to call from any thread)."""
    def _do():
        server = _get_active_server()
        if server is not None:
            try:
                server.shutdown()
            except Exception:
                pass
    threading.Thread(target=_do, daemon=True).start()


def install_shutdown_handlers():
    """Install SIGINT/SIGTERM and Windows console-close handlers so the port is released cleanly.

    When the user closes the app (Ctrl+C, Ctrl+Break, or the console X button), the server stops
    serving, the listening socket is closed via `server_close()`, and child processes are killed —
    so port 8888 is free for the next launch.
    """
    def _on_signal(signum, frame):
        request_shutdown()

    for sig_name in ("SIGINT", "SIGTERM", "SIGBREAK"):
        sig = getattr(signal, sig_name, None)
        if sig is None:
            continue
        try:
            signal.signal(sig, _on_signal)
        except (ValueError, OSError):
            pass

    if IS_WIN:
        try:
            import ctypes

            _win_console_handler_ref = {}

            @ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_uint)
            def _console_handler(ctrl_type):
                # CTRL_C_EVENT=0, CTRL_BREAK_EVENT=1, CTRL_CLOSE_EVENT=2,
                # CTRL_LOGOFF_EVENT=5, CTRL_SHUTDOWN_EVENT=6
                if ctrl_type in (0, 1, 2, 5, 6):
                    request_shutdown()
                    return 1  # Handled; prevents the default terminate (gives us time to clean up)
                return 0
            _win_console_handler_ref["handler"] = _console_handler  # keep a strong reference alive
            ctypes.windll.kernel32.SetConsoleCtrlHandler(_console_handler, True)
        except Exception:
            pass


def run_server(port=None):
    """Configure and start the threaded HTTP server (blocking).

    `port` overrides config.PORT. Returns True when the server ran and stopped normally, False
    when it could not be bound (e.g. the port is already in use), so the caller can retry.
    """
    try:
        port = int(port) if port else int(config.PORT)
    except (TypeError, ValueError):
        port = int(config.PORT)
    Handler.timeout = 600  # Read timeout (seconds): prevent stuck connections from occupying threads for a long time
    try:
        server = ThreadingHTTPServer((config.HOST, port), Handler)
    except OSError as e:
        # Port already in use / permission denied: report instead of crashing so the caller can retry.
        print("Failed to start on %s:%d -> %s" % (config.HOST, port, e))
        return False
    server.daemon_threads = True
    _set_active_server(server)
    url = f"http://{config.HOST}:{port}"
    print(f"LLM chat service started: {url}")
    for name, cfg in config.BACKENDS.items():
        print(f"Model[{name}]: {cfg['base_url']}  model: {cfg['model']}")
    print(f"Piece size for large-file editing: {get_edit_chunk_chars()} characters per tool call")
    # Auto-open the page in the default browser after startup. The tray launcher passes
    # --no-browser because it opens the browser itself once the service is ready.
    if os.environ.get("KFW_NO_BROWSER", "").strip().lower() not in ("1", "true", "yes", "on"):
        try:
            webbrowser.open(url)
        except Exception as e:
            print(f"Failed to auto-open browser (you can manually visit {url}): {e}")
    try:
        server.serve_forever()
    finally:
        _set_active_server(None)
        try:
            html_preview.stop_preview_server()
        except Exception:
            pass
        try:
            server.server_close()  # Release the listening socket (port 8888 becomes free)
        except Exception:
            pass
        _cleanup_child_processes()
        print("Service stopped; port %d released." % port)
    return True
