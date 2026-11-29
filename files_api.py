"""DeepSeek Files API client.

Implements the documented lifecycle (upload / list / retrieve / delete), validates files
against the per-purpose limits, and reuses identical uploads so repeated attachments do not
burn the account's file quota.

The module is deliberately independent of the HTTP server so it can be unit-tested with the
network mocked. `api_key` / `base_url` default to the running configuration.
"""
from __future__ import annotations

import hashlib
import json
import mimetypes
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from pathlib import Path

MIB = 1024 * 1024
GIB = 1024 * MIB

PURPOSES = ("user_data", "text_recognition", "rich_layout_recognition")
MAX_FILENAME_BYTES = 512
MIN_EXPIRY_SECONDS = 3600
MAX_EXPIRY_SECONDS = 2592000  # 30 days
MAX_LIST_LIMIT = 1000
MAX_STORED_FILES = 10000
MAX_STORAGE_BYTES = 25 * GIB

# Limits from the Files API guide.
KIND_LIMITS = {
    "image": 64 * MIB,
    "document": 100 * MIB,
    "text": 32 * MIB,
    "sheet": 32 * MIB,
    "ebook": 32 * MIB,
}

# purpose -> file kinds the API accepts for it.
PURPOSE_KINDS = {
    "user_data": {"image", "text", "sheet", "ebook"},
    "text_recognition": {"document", "image"},
    "rich_layout_recognition": {"document", "image"},
}

DOCUMENT_EXTS = {"pdf", "doc", "docx", "ppt", "pptx"}
SHEET_EXTS = {"xls", "xlsx", "ods", "csv", "tsv"}
EBOOK_EXTS = {"epub", "mobi", "azw", "azw3"}
TEXT_EXTS = {
    "txt", "md", "markdown", "rst", "log", "json", "jsonl", "yaml", "yml", "toml", "ini",
    "cfg", "conf", "env", "py", "pyi", "js", "mjs", "cjs", "jsx", "ts", "tsx", "css",
    "scss", "less", "html", "htm", "xhtml", "xml", "svg", "sh", "bash", "zsh", "ps1",
    "bat", "cmd", "java", "kt", "kts", "c", "h", "cc", "cpp", "hpp", "cs", "go", "rs",
    "rb", "php", "swift", "dart", "lua", "pl", "r", "jl", "scala", "sql", "graphql",
    "proto", "tex", "diff", "patch", "vue", "svelte", "astro",
}

_IMAGE_MAGIC = (
    (b"\x89PNG\r\n\x1a\n", "png"),
    (b"\xff\xd8\xff", "jpeg"),
    (b"GIF87a", "gif"),
    (b"GIF89a", "gif"),
    (b"BM", "bmp"),
    (b"II*\x00", "tiff"),
    (b"MM\x00*", "tiff"),
)

_CACHE_LOCK = threading.Lock()
_UPLOAD_CACHE = {}  # (purpose, sha256) -> file object
_CACHE_LIMIT = 1000


class FilesApiError(Exception):
    """An error from the Files API or a client-side validation failure."""

    def __init__(self, status, message):
        super().__init__(message)
        self.status = int(status or 400)
        self.message = message


def _ext(filename):
    return Path(str(filename or "")).suffix.lower().lstrip(".")


def detect_kind(filename, data):
    """Detect the Files API category from content first, then the extension."""
    head = bytes(data[:32]) if data else b""
    if head[:4] == b"RIFF" and len(data) >= 12 and bytes(data[8:12]) == b"WEBP":
        return "image"
    for magic, _name in _IMAGE_MAGIC:
        if head.startswith(magic):
            return "image"
    if head.startswith(b"%PDF-"):
        return "document"
    ext = _ext(filename)
    if head.startswith(b"PK\x03\x04"):
        if ext in ("docx", "pptx"):
            return "document"
        if ext in ("xlsx", "ods"):
            return "sheet"
        if ext in ("epub",):
            return "ebook"
        return "unknown"
    if head.startswith(b"\xd0\xcf\x11\xe0"):
        if ext in ("doc", "ppt"):
            return "document"
        if ext in ("xls",):
            return "sheet"
        return "unknown"
    if ext in DOCUMENT_EXTS:
        return "document"
    if ext in SHEET_EXTS:
        return "sheet"
    if ext in EBOOK_EXTS:
        return "ebook"
    # Plain text / source code: no NUL bytes and valid UTF-8 in the head.
    if b"\x00" not in head:
        try:
            data[:4096].decode("utf-8")
            if ext in TEXT_EXTS or not head:
                return "text"
            return "text"
        except UnicodeDecodeError:
            return "unknown"
    return "unknown"


def size_limit(kind):
    return KIND_LIMITS.get(kind, 0)


def validate_upload(purpose, filename, data, size=None):
    """Return the detected kind or raise FilesApiError with a user-facing message."""
    purpose = (purpose or "").strip()
    if purpose not in PURPOSES:
        raise FilesApiError(400, "Unsupported purpose: %s" % (purpose or "(missing)"))
    name = str(filename or "").strip()
    if not name:
        raise FilesApiError(400, "Missing filename")
    if len(name.encode("utf-8")) > MAX_FILENAME_BYTES:
        raise FilesApiError(400, "Filename is too long (max %d bytes)" % MAX_FILENAME_BYTES)
    if not data:
        raise FilesApiError(400, "Empty file")
    kind = detect_kind(name, data)
    if kind not in KIND_LIMITS:
        raise FilesApiError(400, "Unsupported file type: %s" % (name or "file"))
    if kind not in PURPOSE_KINDS[purpose]:
        allowed = ", ".join(sorted(PURPOSE_KINDS[purpose]))
        raise FilesApiError(
            400,
            "%s files cannot be uploaded with purpose %s (accepted: %s)"
            % (kind, purpose, allowed),
        )
    total = len(data) if size is None else size
    limit = KIND_LIMITS[kind]
    if total > limit:
        raise FilesApiError(
            400,
            "File is too large: %s files are limited to %d MiB (got %.1f MiB)"
            % (kind, limit // MIB, total / MIB),
        )
    return kind


def validate_expiry(expires_seconds):
    """Return a normalized int, or None for a permanent file."""
    if expires_seconds in (None, "", 0, "0"):
        return None
    try:
        value = int(expires_seconds)
    except (TypeError, ValueError):
        raise FilesApiError(400, "expires_seconds must be an integer")
    if value < MIN_EXPIRY_SECONDS or value > MAX_EXPIRY_SECONDS:
        raise FilesApiError(
            400,
            "expires_seconds must be between %d and %d"
            % (MIN_EXPIRY_SECONDS, MAX_EXPIRY_SECONDS),
        )
    return value


def multipart_body(fields, file_field, filename, data, content_type="application/octet-stream"):
    """Build a multipart/form-data body with the fields in the order given."""
    boundary = "----dsh" + uuid.uuid4().hex
    chunks = []
    for name, value in fields:
        chunks.append(("--%s\r\n" % boundary).encode("utf-8"))
        chunks.append(('Content-Disposition: form-data; name="%s"\r\n\r\n' % name).encode("utf-8"))
        chunks.append(str(value).encode("utf-8"))
        chunks.append(b"\r\n")
    safe_name = str(filename or file_field).replace('"', "_").replace("\r", "").replace("\n", "")
    chunks.append(("--%s\r\n" % boundary).encode("utf-8"))
    chunks.append(('Content-Disposition: form-data; name="%s"; filename="%s"\r\n'
                   % (file_field, safe_name)).encode("utf-8"))
    chunks.append(("Content-Type: %s\r\n\r\n" % content_type).encode("utf-8"))
    chunks.append(data)
    chunks.append(b"\r\n")
    chunks.append(("--%s--\r\n" % boundary).encode("utf-8"))
    return b"".join(chunks), "multipart/form-data; boundary=" + boundary


def _credentials(api_key=None, base_url=None):
    key = (api_key or "").strip()
    base = (base_url or "").strip()
    if not key or not base:
        try:
            import config
        except Exception:  # pragma: no cover - config is always importable in the app
            config = None
        if config is not None:
            cfg = config.BACKENDS.get("deepseek") or {}
            key = key or (cfg.get("api_key") or "").strip() or getattr(config, "DEEPSEEK_API_KEY", "").strip()
            base = base or (cfg.get("base_url") or getattr(config, "DEEPSEEK_BASE_URL", "")).strip()
    if not key:
        raise FilesApiError(400, "DeepSeek API key is not set")
    return key, (base or "https://api.deepseek.com").rstrip("/")


def _error_message(raw):
    text = (raw or "").strip()
    try:
        obj = json.loads(text)
    except Exception:
        return text[:500] or "Request failed"
    err = obj.get("error") if isinstance(obj, dict) else None
    if isinstance(err, dict) and err.get("message"):
        return str(err["message"])
    if isinstance(err, str):
        return err
    if isinstance(obj, dict) and obj.get("message"):
        return str(obj["message"])
    return text[:500] or "Request failed"


def request(method, path, *, body=None, headers=None, api_key=None, base_url=None, timeout=30):
    """Perform one API call and return decoded JSON; raises FilesApiError."""
    key, base = _credentials(api_key, base_url)
    hdrs = {"Authorization": "Bearer " + key, "Accept": "application/json"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(base + path, data=body, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", "replace")
            return json.loads(raw) if raw else {}
    except urllib.error.HTTPError as e:
        try:
            raw = e.read().decode("utf-8", "replace")
        except Exception:
            raw = ""
        raise FilesApiError(e.code, "DeepSeek Files API: " + _error_message(raw))
    except urllib.error.URLError as e:
        raise FilesApiError(502, "Cannot reach the DeepSeek Files API: %s" % (e.reason or e))
    except ValueError as e:
        raise FilesApiError(502, "Invalid response from the DeepSeek Files API: %s" % e)


def _is_expired(file_obj, now=None):
    if not isinstance(file_obj, dict):
        return True
    exp = file_obj.get("expires_at")
    if not exp:
        return False
    try:
        return int(exp) <= int(now if now is not None else time.time()) + 60
    except (TypeError, ValueError):
        return False


def _reusable(file_obj, expires_seconds, now=None):
    """Whether a cached upload satisfies the requested lifetime.

    A permanent request never reuses an expiring file; a longer request does not reuse a file
    that is about to expire (90% of the requested window).
    """
    if _is_expired(file_obj, now):
        return False
    current = int(now if now is not None else time.time())
    cached_expiry = file_obj.get("expires_at")
    if not expires_seconds:
        return not cached_expiry
    if not cached_expiry:
        return True
    try:
        return int(cached_expiry) >= current + int(expires_seconds * 0.9)
    except (TypeError, ValueError):
        return False


def _cache_prune():
    if len(_UPLOAD_CACHE) <= _CACHE_LIMIT:
        return
    now = time.time()
    for key in [k for k, v in _UPLOAD_CACHE.items() if _is_expired(v, now)]:
        _UPLOAD_CACHE.pop(key, None)
    while len(_UPLOAD_CACHE) > _CACHE_LIMIT:
        _UPLOAD_CACHE.pop(next(iter(_UPLOAD_CACHE)))


def reset_cache():
    with _CACHE_LOCK:
        _UPLOAD_CACHE.clear()


def upload_file(filename, data, purpose="user_data", expires_seconds=None, *, reuse=True,
                api_key=None, base_url=None, timeout=150):
    """Upload a file, reusing an identical upload when possible.

    Returns {"file": file object, "reused": bool, "kind": str}.
    """
    kind = validate_upload(purpose, filename, data)
    expiry = validate_expiry(expires_seconds)
    digest = hashlib.sha256(data).hexdigest()
    cache_key = (purpose, digest)
    if reuse:
        with _CACHE_LOCK:
            cached = _UPLOAD_CACHE.get(cache_key)
            if cached and _reusable(cached, expiry):
                return {"file": cached, "reused": True, "kind": kind}
            if cached and _is_expired(cached):
                _UPLOAD_CACHE.pop(cache_key, None)

    fields = [("purpose", purpose)]
    if expiry:
        # The API requires anchor + seconds together, and purpose before the file part.
        fields.append(("expires_after[anchor]", "created_at"))
        fields.append(("expires_after[seconds]", str(expiry)))
    content_type = mimetypes.guess_type(str(filename))[0] or "application/octet-stream"
    body, ctype = multipart_body(fields, "file", filename, data, content_type)
    obj = request(
        "POST", "/files", body=body,
        headers={"Content-Type": ctype},
        api_key=api_key, base_url=base_url, timeout=timeout,
    )
    if not isinstance(obj, dict) or not obj.get("id"):
        raise FilesApiError(502, "The Files API did not return a file id")
    with _CACHE_LOCK:
        _UPLOAD_CACHE[cache_key] = obj
        _cache_prune()
    return {"file": obj, "reused": False, "kind": kind}


def list_files(limit=100, after=None, order=None, purpose=None, *, api_key=None, base_url=None, timeout=30):
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        raise FilesApiError(400, "limit must be an integer")
    if limit < 1 or limit > MAX_LIST_LIMIT:
        raise FilesApiError(400, "limit must be between 1 and %d" % MAX_LIST_LIMIT)
    if order and order not in ("asc", "desc"):
        raise FilesApiError(400, "order must be asc or desc")
    if purpose and purpose not in PURPOSES:
        raise FilesApiError(400, "Unsupported purpose: %s" % purpose)
    query = {"limit": str(limit)}
    if after:
        query["after"] = str(after)
    if order:
        query["order"] = order
    if purpose:
        query["purpose"] = purpose
    obj = request("GET", "/files?" + urllib.parse.urlencode(query), api_key=api_key, base_url=base_url, timeout=timeout)
    if not isinstance(obj, dict) or not isinstance(obj.get("data"), list):
        raise FilesApiError(502, "Unexpected response from the Files API")
    return obj


def retrieve_file(file_id, *, api_key=None, base_url=None, timeout=30):
    file_id = (file_id or "").strip()
    if not file_id or "/" in file_id:
        raise FilesApiError(400, "Invalid file id")
    return request("GET", "/files/" + urllib.parse.quote(file_id, safe=""),
                   api_key=api_key, base_url=base_url, timeout=timeout)


def delete_file(file_id, *, api_key=None, base_url=None, timeout=30):
    file_id = (file_id or "").strip()
    if not file_id or "/" in file_id:
        raise FilesApiError(400, "Invalid file id")
    obj = request("DELETE", "/files/" + urllib.parse.quote(file_id, safe=""),
                  api_key=api_key, base_url=base_url, timeout=timeout)
    with _CACHE_LOCK:
        for key in [k for k, v in _UPLOAD_CACHE.items() if isinstance(v, dict) and v.get("id") == file_id]:
            _UPLOAD_CACHE.pop(key, None)
    return obj
