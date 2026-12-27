# -*- coding: utf-8 -*-
"""Isolated local HTTP previews for Coding Studio HTML files.

The preview runs on its own loopback-only, ephemeral port. Keeping workspace HTML and
JavaScript off the KFW application origin means a preview cannot read or write the app's API,
while real HTTP URLs still let relative CSS, images, ES modules and ``fetch()`` work. Unguessable
tokens expose only files inside the HTML file's preview root (the working folder when known).
"""
import mimetypes
import os
import secrets
import threading
import urllib.parse
import webbrowser
from collections import OrderedDict
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HTML_SUFFIXES = {".html", ".htm"}
MAX_PREVIEW_TOKENS = 128
LOOPBACK = "127.0.0.1"

_MIME_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".mjs": "text/javascript; charset=utf-8",
    ".cjs": "text/javascript; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".map": "application/json; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".jfif": "image/jpeg",
    ".gif": "image/gif",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".ico": "image/x-icon",
    ".bmp": "image/bmp",
    ".woff": "font/woff",
    ".woff2": "font/woff2",
    ".ttf": "font/ttf",
    ".otf": "font/otf",
    ".wasm": "application/wasm",
    ".xml": "application/xml; charset=utf-8",
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/plain; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mp3": "audio/mpeg",
    ".wav": "audio/wav",
    ".ogg": "audio/ogg",
}


class PreviewError(Exception):
    def __init__(self, status, message, code="preview_error"):
        super().__init__(message)
        self.status = status
        self.message = message
        self.code = code


def _inside(root, target):
    """True when resolved *target* is *root* or one of its descendants."""
    try:
        root_key = os.path.normcase(str(root))
        target_key = os.path.normcase(str(target))
        return os.path.commonpath([root_key, target_key]) == root_key
    except (OSError, ValueError):
        return False


def _locate_entry(path_value, root_value=""):
    raw_path = str(path_value or "").strip()
    if not raw_path:
        raise PreviewError(400, "Missing HTML file path", "missing_path")
    try:
        entry = Path(raw_path).expanduser().resolve(strict=True)
    except FileNotFoundError:
        raise PreviewError(404, "HTML file does not exist", "file_not_found")
    except (OSError, RuntimeError) as exc:
        raise PreviewError(400, "Cannot access HTML file: %s" % exc, "invalid_path")
    if not entry.is_file():
        raise PreviewError(400, "HTML preview path is not a file", "not_a_file")
    if entry.suffix.lower() not in HTML_SUFFIXES:
        raise PreviewError(400, "Only HTML files can be previewed in the browser", "not_html")

    raw_root = str(root_value or "").strip()
    if raw_root:
        try:
            root = Path(raw_root).expanduser().resolve(strict=True)
        except (OSError, RuntimeError):
            raise PreviewError(400, "The preview root folder does not exist", "invalid_root")
        if not root.is_dir():
            raise PreviewError(400, "The preview root is not a directory", "invalid_root")
        if not _inside(root, entry):
            raise PreviewError(403, "The HTML file is outside the preview root", "outside_root")
    else:
        root = entry.parent
    try:
        relative = os.path.relpath(str(entry), str(root))
    except ValueError:
        raise PreviewError(403, "The HTML file is outside the preview root", "outside_root")
    if relative.startswith("..") or os.path.isabs(relative):
        raise PreviewError(403, "The HTML file is outside the preview root", "outside_root")
    return entry, root, relative


class PreviewStore:
    """Unpredictable preview capability tokens -> allowed root directories."""

    def __init__(self, limit=MAX_PREVIEW_TOKENS):
        self.limit = max(1, int(limit))
        self._items = OrderedDict()
        self._targets = {}
        self._lock = threading.Lock()

    def register(self, root, relative):
        root = Path(root).resolve()
        relative = str(relative).replace("\\", "/").strip("/")
        key = (os.path.normcase(str(root)), relative)
        with self._lock:
            existing = self._targets.get(key)
            if existing and existing in self._items:
                self._items.move_to_end(existing)
                return existing
            token = secrets.token_urlsafe(18)
            while token in self._items:
                token = secrets.token_urlsafe(18)
            self._items[token] = (root, relative)
            self._targets[key] = token
            while len(self._items) > self.limit:
                old_token, _old_value = self._items.popitem(last=False)
                for target_key, target_token in list(self._targets.items()):
                    if target_token == old_token:
                        del self._targets[target_key]
            return token

    def lookup(self, token):
        with self._lock:
            item = self._items.get(str(token or ""))
            return item[0] if item else None

    def clear(self):
        with self._lock:
            self._items.clear()
            self._targets.clear()


_STORE = PreviewStore()
_SERVER = None
_SERVER_BASE = ""
_SERVER_LOCK = threading.Lock()


def preview_mime(path):
    path = Path(path)
    mime = _MIME_TYPES.get(path.suffix.lower())
    if not mime:
        mime = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
    if mime.startswith("text/") and "charset=" not in mime:
        mime += "; charset=utf-8"
    return mime


def resolve_asset(token, raw_relative):
    """Resolve one URL path below a token root, rejecting traversal and escaping symlinks."""
    root = _STORE.lookup(token)
    if root is None:
        return None
    try:
        relative = urllib.parse.unquote(str(raw_relative), errors="strict")
    except (UnicodeDecodeError, ValueError):
        return None
    if (not relative or "\x00" in relative or "\\" in relative or relative.startswith("/")):
        return None
    parts = relative.split("/")
    if any((not part) or part in (".", "..") or ":" in part for part in parts):
        return None
    try:
        target = root.joinpath(*parts).resolve(strict=True)
    except (OSError, RuntimeError):
        return None
    if not _inside(root, target):
        return None
    if target.is_dir():
        try:
            target = (target / "index.html").resolve(strict=True)
        except (OSError, RuntimeError):
            return None
        if not _inside(root, target):
            return None
    return target if target.is_file() else None


class PreviewHandler(BaseHTTPRequestHandler):
    server_version = "KFWPreview/1.0"
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        return

    def do_GET(self):
        self._serve(False)

    def do_HEAD(self):
        self._serve(True)

    def _plain(self, status, message, head_only=False):
        body = message.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/plain; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        if not head_only:
            self.wfile.write(body)

    def _serve(self, head_only):
        parsed = urllib.parse.urlsplit(self.path)
        url_path = parsed.path
        if url_path == "/favicon.ico":
            self.send_response(204)
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if not url_path.startswith("/p/"):
            self._plain(404, "Preview not found", head_only)
            return
        token, sep, relative = url_path[len("/p/"):].partition("/")
        if not token or not sep or not relative:
            self._plain(404, "Preview not found or expired", head_only)
            return
        target = resolve_asset(token, relative)
        if target is None:
            self._plain(404, "Preview not found or expired", head_only)
            return
        self._send_file(target, head_only)

    def _send_file(self, target, head_only):
        try:
            size = target.stat().st_size
        except OSError:
            self._plain(404, "Preview file not found", head_only)
            return
        start, end, status = 0, size - 1, 200
        range_header = (self.headers.get("Range") or "").strip()
        if range_header.startswith("bytes=") and "," not in range_header and size > 0:
            first, _, last = range_header[6:].partition("-")
            try:
                if first:
                    start = int(first)
                    end = int(last) if last else size - 1
                else:
                    start = max(0, size - int(last))
                    end = size - 1
                end = min(end, size - 1)
                if start < 0 or start > end:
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
            fh = target.open("rb")
        except OSError:
            self._plain(404, "Preview file not found", head_only)
            return
        try:
            self.send_response(status)
            self.send_header("Content-Type", preview_mime(target))
            self.send_header("Content-Length", str(length))
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Referrer-Policy", "no-referrer")
            self.send_header("Cross-Origin-Resource-Policy", "same-origin")
            if status == 206:
                self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, size))
            self.end_headers()
            if head_only:
                return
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


def ensure_preview_server():
    """Start the isolated preview origin on demand and return its base URL."""
    global _SERVER, _SERVER_BASE
    with _SERVER_LOCK:
        if _SERVER is None:
            httpd = ThreadingHTTPServer((LOOPBACK, 0), PreviewHandler)
            httpd.daemon_threads = True
            thread = threading.Thread(
                target=httpd.serve_forever,
                name="kfw-html-preview",
                daemon=True,
            )
            thread.start()
            _SERVER = httpd
            _SERVER_BASE = "http://%s:%d" % (LOOPBACK, httpd.server_address[1])
        return _SERVER_BASE


def stop_preview_server():
    """Stop the preview origin (used on app shutdown and by tests)."""
    global _SERVER, _SERVER_BASE
    with _SERVER_LOCK:
        server = _SERVER
        _SERVER = None
        _SERVER_BASE = ""
    if server is not None:
        try:
            server.shutdown()
        finally:
            server.server_close()


def create_preview_url(path_value, root_value=""):
    """Register an HTML entry and return its unguessable preview URL."""
    _entry, root, relative = _locate_entry(path_value, root_value)
    parts = [part for part in relative.replace("\\", "/").split("/") if part]
    if not parts:
        raise PreviewError(400, "HTML entry path is empty", "invalid_path")
    encoded = "/".join(urllib.parse.quote(part, safe="") for part in parts)
    token = _STORE.register(root, "/".join(parts))
    return "%s/p/%s/%s" % (ensure_preview_server(), token, encoded)


def open_preview(path_value, root_value=""):
    """Open *path_value* in the operating system's default browser."""
    url = create_preview_url(path_value, root_value)
    try:
        opened = webbrowser.open(url, new=2)
    except Exception as exc:
        raise PreviewError(502, "Could not open the default browser: %s" % exc, "browser_open_failed")
    if opened is False:
        raise PreviewError(502, "Could not open the default browser", "browser_open_failed")
    return {"ok": True, "url": url}


def clear_previews():
    """Forget registered preview tokens (test helper)."""
    _STORE.clear()
