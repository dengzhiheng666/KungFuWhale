# -*- coding: utf-8 -*-
"""Gitee-backed update checks and the in-app Windows updater.

The public Gitee release feed is the source of truth. A release carries a ``latest.json`` asset
with the installer URL, SHA-256, size and signer thumbprint; the app verifies the manifest, the
installer hash and (when configured) its Authenticode signature before starting a silent upgrade.
"""
import copy
import hashlib
import json
import os
import queue
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import config
from common import BASE_DIR, CREATE_NO_WINDOW, IS_WIN

GITEE_OWNER = "zhihengdeng"
GITEE_REPO = "kungfu-whale"
GITEE_API = "https://gitee.com/api/v5/repos/%s/%s" % (GITEE_OWNER, GITEE_REPO)
GITEE_RELEASES_PAGE = "https://gitee.com/%s/%s/releases" % (GITEE_OWNER, GITEE_REPO)
# Public release feed used by the Gitee release page itself.  Unlike the v5 API it
# answers without a token, is not subject to the API's unauthenticated rate limit,
# and returns the release tag, notes and uploaded attachments as JSON when asked
# for "application/json".
GITEE_RELEASE_FEED = GITEE_RELEASES_PAGE + "/latest"
RELEASE_TAG_RE = re.compile(r"/releases/tag/([A-Za-z0-9][A-Za-z0-9._+-]*)")

CHECK_TTL = 6 * 60 * 60          # 6 hours between background checks
ERROR_TTL = 5 * 60               # retry a failed check sooner
HTTP_TIMEOUT = 10
MAX_JSON_BYTES = 2 * 1024 * 1024
MAX_INSTALLER_BYTES = 300 * 1024 * 1024
USER_AGENT = "KungFuWhale/%s" % config.APP_VERSION
DOWNLOAD_DIR = Path(tempfile.gettempdir()) / "KungFuWhale-Update"
SECURITY_BLOCKED_ERROR = (
    "The installer disappeared while downloading. A security scanner (for example Windows Defender) "
    "may have blocked the unsigned installer. Allow the installer in your security software and retry."
)

_CACHE_LOCK = threading.Lock()
_CACHE = {"ts": 0.0, "ok": False, "info": None}

_STATE_LOCK = threading.Lock()
_STATE = {
    "phase": "idle",        # idle | downloading | ready | installing | error
    "progress": 0,          # 0-100
    "downloaded": 0,
    "total": 0,
    "error": "",
    "version": "",
    "filename": "",
    "signature": "",
    "sha256": "",
    "updated_at": "",
}
_DOWNLOAD_LOCK = threading.Lock()


def _iso_now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def parse_version(text):
    """Return (major, minor, patch) for semver-ish strings, or None."""
    match = re.match(r"^\s*v?(\d+)\.(\d+)\.(\d+)(?:[-+].*)?\s*$", str(text or ""))
    if not match:
        return None
    return tuple(int(part) for part in match.groups())


def is_newer(latest, current):
    latest_tuple = parse_version(latest)
    current_tuple = parse_version(current)
    if latest_tuple is None:
        return False
    if current_tuple is None:
        return True
    return latest_tuple > current_tuple


def is_installed():
    """True when the running app is an installed copy (not a source checkout)."""
    base = Path(BASE_DIR)
    if (base / "install.json").is_file():
        return True
    has_app = (base / "app.py").is_file()
    return has_app and ((base / "KungFuWhale.exe").is_file() or (base / "uninstall.exe").is_file())


def _allowed_url(url):
    try:
        parsed = urllib.parse.urlparse(str(url))
        if parsed.scheme != "https":
            return False
        host = (parsed.hostname or "").lower()
        return host == "gitee.com" or host.endswith(".gitee.com")
    except Exception:
        return False


def _safe_filename(name, fallback="KungFuWhale-Setup.exe"):
    name = Path(str(name or "")).name.strip()
    if not name.lower().endswith(".exe"):
        name = fallback
    name = re.sub(r"[^A-Za-z0-9._+-]", "_", name)
    return name or fallback


def _curl_binary():
    for name in ("curl.exe", "curl"):
        path = shutil.which(name)
        if path:
            return path
    return ""


def _curl_get(url, max_bytes, timeout, accept):
    """Fetch through the system curl (Windows schannel) instead of Python OpenSSL.

    Python's OpenSSL handshake to Gitee intermittently stalls (no TCP error, just
    a TLS handshake that times out) while Windows' curl completes the same small
    request in a few seconds.  Prefer curl when it is available and keep the
    urllib path below as the fallback.
    """
    curl = _curl_binary()
    if not curl:
        raise OSError("curl is not installed")
    handle, out_name = tempfile.mkstemp(prefix="kfw-update-", suffix=".tmp")
    os.close(handle)
    try:
        completed = subprocess.run(
            [curl, "--silent", "--show-error", "--location", "--max-redirs", "5",
             "--proto", "=https", "--proto-redir", "=https",
             "--max-time", str(max(1, int(timeout))),
             "--user-agent", USER_AGENT,
             "--header", "Accept: %s" % (accept or "*/*"),
             "--header", "Accept-Encoding: identity",
             "--output", out_name,
             "--write-out", "%{http_code}\t%{url_effective}", url],
            capture_output=True, text=True, timeout=int(timeout) + 5,
            creationflags=CREATE_NO_WINDOW,
        )
        if completed.returncode != 0:
            detail = (completed.stderr or "").strip().splitlines()
            raise OSError(detail[-1] if detail else "curl exited with %s" % completed.returncode)
        code_text, _, final_url = (completed.stdout or "").strip().partition("\t")
        try:
            code = int(code_text)
        except ValueError:
            code = 0
        if not _allowed_url(final_url):
            raise ValueError("update redirect left gitee.com")
        if code >= 400:
            reason = {403: "Forbidden", 429: "Too Many Requests"}.get(code, "HTTP %s" % code)
            raise urllib.error.HTTPError(final_url, code, reason, None, None)
        size = os.path.getsize(out_name)
        if size > max_bytes:
            raise ValueError("update response is too large")
        with open(out_name, "rb") as fh:
            data = fh.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise ValueError("update response is too large")
        return data
    finally:
        try:
            os.unlink(out_name)
        except OSError:
            pass


def _http_get(url, max_bytes=MAX_JSON_BYTES, timeout=HTTP_TIMEOUT, accept=None, attempts=2):
    if not _allowed_url(url):
        raise ValueError("update URL is not on gitee.com")
    attempts = max(1, int(attempts))
    last_error = None
    curl_tried = False
    if _curl_binary():
        curl_tried = True
        for attempt in range(attempts):
            try:
                return _curl_get(url, max_bytes, timeout, accept)
            except urllib.error.HTTPError:
                raise  # A definite server answer (e.g. 403 rate limit); retrying will not help.
            except Exception as exc:
                last_error = exc
                if attempt + 1 < attempts:
                    time.sleep(0.3)

    request_headers = {
        "User-Agent": USER_AGENT,
        # Gitee content-negotiates /releases/latest: "*/*" or "application/json"
        # returns JSON, while an Accept list mentioning text/plain or text/html
        # returns the full HTML page instead.
        "Accept": accept or "*/*",
        "Accept-Encoding": "identity",
    }
    # If curl already failed, one urllib attempt is enough; retrying a stalled
    # TLS handshake twice more would only make the UI wait longer.
    urllib_attempts = 1 if curl_tried else attempts
    for attempt in range(urllib_attempts):
        try:
            request = urllib.request.Request(url, headers=request_headers)
            with urllib.request.urlopen(request, timeout=timeout) as response:
                final_url = response.geturl()
                if not _allowed_url(final_url):
                    raise ValueError("update redirect left gitee.com")
                length = response.headers.get("Content-Length")
                if length:
                    try:
                        if int(length) > max_bytes:
                            raise ValueError("update response is too large")
                    except ValueError:
                        raise
                data = response.read(max_bytes + 1)
                if len(data) > max_bytes:
                    raise ValueError("update response is too large")
                return data
        except urllib.error.HTTPError:
            raise
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            last_error = exc
            if attempt + 1 < urllib_attempts:
                time.sleep(0.4)
    raise last_error


def _fetch_json(url, accept=None, attempts=2):
    data = _http_get(url, accept=accept, attempts=attempts)
    return json.loads(data.decode("utf-8"))


def _asset_url(asset):
    return asset.get("browser_download_url") or asset.get("browserDownloadUrl") or ""


def _asset_urls(asset):
    """All known download URLs for a release asset, primary first."""
    urls = []
    # attach_url is the direct attach_files link; it avoids Gitee's release
    # download redirect and is typically the faster of the two.
    for key in ("attach_url", "browser_download_url", "browserDownloadUrl"):
        value = str(asset.get(key) or "").strip()
        if value and value not in urls:
            urls.append(value)
    return urls


def _first_json(urls, timeout=None):
    """Fetch several JSON URLs in parallel and return the first dict that loads.

    Gitee's TLS handshake from some networks is slow or intermittently times
    out, and the release download and attach_files URLs take independent
    routes to the same file.  Racing them keeps an update check responsive
    instead of waiting for one slow URL (or a retry) before trying the other.
    """
    urls = [url for url in urls if url]
    if not urls:
        return None
    if len(urls) == 1:
        try:
            value = _fetch_json(urls[0])
        except Exception:
            return None
        return value if isinstance(value, dict) else None
    results = queue.Queue()

    def worker(url):
        try:
            value = _fetch_json(url)
            if isinstance(value, dict):
                results.put(value)
        except Exception:
            pass

    threads = []
    for url in urls:
        thread = threading.Thread(target=worker, args=(url,), daemon=True, name="KungFuWhaleUpdateFetch")
        thread.start()
        threads.append(thread)
    deadline = time.time() + (timeout or HTTP_TIMEOUT * 2)
    while time.time() < deadline:
        try:
            return results.get(timeout=0.2)
        except queue.Empty:
            if all(not thread.is_alive() for thread in threads):
                break
    return None


def _find_asset(assets, predicate):
    for asset in assets or []:
        if predicate(str(asset.get("name") or "")):
            return asset
    return None


def _absolute_gitee_url(url):
    """Return an absolute https://gitee.com URL for a release attachment path."""
    value = str(url or "").strip()
    if not value:
        return ""
    if value.startswith("/"):
        value = "https://gitee.com" + value
    elif value.startswith("http://"):
        value = "https://" + value[len("http://"):]
    return value


def _web_release_payload(payload):
    """Normalise the public release feed into the v5 API release shape.

    ``GET /<owner>/<repo>/releases/latest`` with ``Accept: application/json``
    answers with ``{"release": {"tag": {...}, "release": {...}}}``.  The outer
    object carries the tag, the inner one the notes and ``attach_files``.  Asset
    download links are exposed as ``cli_download_url`` (preferred, already
    absolute) or ``download_url`` (relative to gitee.com).
    """
    if not isinstance(payload, dict):
        return None
    if payload.get("tag_name"):
        return payload  # Already shaped like a v5 API release.
    outer = payload.get("release")
    if not isinstance(outer, dict):
        return None
    inner = outer.get("release")
    if not isinstance(inner, dict):
        return None
    tag = outer.get("tag") if isinstance(outer.get("tag"), dict) else {}
    tag_name = str(tag.get("name") or inner.get("tag_name") or "").strip()
    if not tag_name:
        return None
    assets = []
    for item in inner.get("attach_files") or []:
        if not isinstance(item, dict):
            continue
        url = _absolute_gitee_url(item.get("cli_download_url") or item.get("download_url"))
        if not url:
            continue
        name = str(item.get("name") or "").strip() or Path(urllib.parse.urlparse(url).path).name
        asset_record = {
            "name": name,
            "browser_download_url": url,
            "size": item.get("size") or 0,
        }
        attach_url = _absolute_gitee_url(item.get("download_url"))
        if attach_url and attach_url != url:
            asset_record["attach_url"] = attach_url
        assets.append(asset_record)
    return {
        "tag_name": tag_name,
        "name": str(inner.get("title") or tag.get("message") or tag_name),
        "body": str(inner.get("description") or tag.get("message") or ""),
        "html_url": GITEE_RELEASES_PAGE + "/tag/" + urllib.parse.quote(tag_name),
        "created_at": str(inner.get("created_at") or ""),
        "assets": assets,
    }


def _tag_from_release_page(html):
    """Extract the release tag from a Gitee release page (HTML fallback)."""
    match = RELEASE_TAG_RE.search(str(html or ""))
    if not match:
        return ""
    tag = urllib.parse.unquote(match.group(1)).strip()
    return tag if parse_version(tag) else ""


def _release_from_tag(tag_name):
    """Build a release record from Gitee's deterministic download URLs.

    Gitee serves every release attachment at
    ``releases/download/<tag>/<asset>`` (the same URL ``cli_download_url``
    points at).  When neither JSON feed is reachable but the public release page
    renders, this keeps the check working without the rate-limited v5 API.
    """
    tag = str(tag_name or "").strip()
    parsed = parse_version(tag)
    if not parsed:
        return None
    version = "%d.%d.%d" % parsed
    base = "%s/download/%s/" % (GITEE_RELEASES_PAGE, urllib.parse.quote(tag))
    exe_name = "KungFuWhale-Setup-%s.exe" % version
    return {
        "tag_name": tag,
        "name": "Kung Fu Whale " + tag,
        "body": "",
        "html_url": GITEE_RELEASES_PAGE + "/tag/" + urllib.parse.quote(tag),
        "created_at": "",
        "assets": [
            {"name": "latest.json", "browser_download_url": base + "latest.json"},
            {"name": exe_name, "browser_download_url": base + exe_name},
            {"name": exe_name + ".sha256", "browser_download_url": base + exe_name + ".sha256"},
        ],
    }


def _describe_exception(exc):
    if isinstance(exc, urllib.error.HTTPError):
        reason = str(getattr(exc, "reason", "") or "").strip()
        return ("HTTP %s %s" % (exc.code, reason)).strip()
    return str(exc) or exc.__class__.__name__


def _classify_update_error(exc):
    """Map a failed check to a short code the UI can localise."""
    if isinstance(exc, urllib.error.HTTPError):
        if exc.code in (403, 429):
            return "rate_limited"
        return "server" if exc.code >= 500 else "network"
    if isinstance(exc, (TimeoutError, socket.timeout)):
        return "timeout"
    if isinstance(exc, urllib.error.URLError) and isinstance(getattr(exc, "reason", None), (TimeoutError, socket.timeout)):
        return "timeout"
    text = str(exc).lower()
    if "timed out" in text or "timeout" in text:
        return "timeout"
    if "http 403" in text or "http 429" in text or "rate limit" in text or "too many requests" in text:
        return "rate_limited"
    if "http 5" in text:
        return "server"
    return "network"


def _fetch_release():
    """Return the latest release (v5 API shape) from the best available feed.

    Order of preference:
      1. Gitee's public release feed used by the release page (unauthenticated,
         no v5 API rate limit; the v5 API answers 403 Rate Limit Exceeded from
         many shared/office networks even for a single check).
      2. Gitee API v5 (works when the rate budget is available).
      3. The public release page HTML plus deterministic attachment URLs.
    """
    errors = []
    try:
        payload = _fetch_json(GITEE_RELEASE_FEED, accept="application/json")
        release = _web_release_payload(payload)
        if release:
            return release
        errors.append("public release feed returned an unexpected response")
    except Exception as exc:
        errors.append("public release feed: %s" % _describe_exception(exc))
    try:
        release = _fetch_json(GITEE_API + "/releases/latest", attempts=1)
        if isinstance(release, dict) and release.get("tag_name"):
            return release
        errors.append("Gitee API returned an unexpected response")
    except Exception as exc:
        errors.append("Gitee API: %s" % _describe_exception(exc))
    try:
        html = _http_get(GITEE_RELEASE_FEED, accept="text/html", attempts=1).decode("utf-8", "replace")
        release = _release_from_tag(_tag_from_release_page(html))
        if release:
            return release
        errors.append("Gitee release page did not name a release")
    except Exception as exc:
        errors.append("Gitee release page: %s" % _describe_exception(exc))
    raise RuntimeError("; ".join(errors) or "no Gitee release feed is available")


def _sha_from_text(text):
    match = re.search(r"\b([0-9A-Fa-f]{64})\b", str(text or ""))
    return match.group(1).lower() if match else ""


def _normalise_thumbprint(value):
    cleaned = re.sub(r"[^0-9A-Fa-f]", "", str(value or ""))
    return cleaned.upper() if len(cleaned) == 40 else ""


def _notes(value, limit=40000):
    text = str(value or "").strip()
    return text[:limit]


def _release_info(release):
    """Turn a Gitee release payload + optional latest.json into the update info object."""
    current = config.APP_VERSION
    installed = is_installed()
    tag = str(release.get("tag_name") or "").strip()
    latest = tag[1:] if tag.lower().startswith("v") else tag
    notes = _notes(release.get("body"))
    release_url = release.get("html_url") or (GITEE_RELEASES_PAGE + "/tag/" + urllib.parse.quote(tag) if tag else GITEE_RELEASES_PAGE)
    published_at = release.get("created_at") or release.get("published_at") or ""
    assets = release.get("assets") or []
    # Some Gitee API responses expose attachments only through the attach_files endpoint.
    if release.get("id") and not _find_asset(assets, lambda name: name.lower() == "latest.json"):
        try:
            extra = _fetch_json(GITEE_API + "/releases/%s/attach_files" % release["id"])
            if isinstance(extra, list):
                assets = list(assets) + extra
        except Exception:
            pass

    if not parse_version(latest):
        return {
            "ok": False,
            "error": "The latest Gitee release has no usable version tag.",
            "error_code": "server",
            "current": current,
            "installed": installed,
            "release_url": release_url,
            "checked_at": _iso_now(),
        }

    available = is_newer(latest, current)
    manifest = None
    installer = {}
    signer = ""
    exe_asset = None
    if available:
        # The manifest is only needed when there is something to install.  For an
        # up-to-date client the release tag from the feed is the whole answer, so
        # skip the extra downloads (and their latency) entirely.
        manifest_asset = _find_asset(assets, lambda name: name.lower() == "latest.json")
        if manifest_asset:
            candidate = _first_json(_asset_urls(manifest_asset))
            if isinstance(candidate, dict):
                manifest = candidate
        if manifest:
            manifest_version = str(manifest.get("version") or "").strip()
            if parse_version(manifest_version) != parse_version(latest):
                manifest = None
            else:
                notes = _notes(manifest.get("notes")) or notes
                release_url = manifest.get("release_url") or release_url
                published_at = manifest.get("published_at") or published_at
                signer = _normalise_thumbprint(manifest.get("signer_thumbprint"))
                installer = manifest.get("installer") or {}
                if not isinstance(installer, dict):
                    installer = {}

        exe_asset = _find_asset(assets, lambda name: name.lower().startswith("kungfuwhale-setup-") and name.lower().endswith(".exe"))
        sha_asset = _find_asset(assets, lambda name: name.lower().startswith("kungfuwhale-setup-") and name.lower().endswith(".sha256"))
        if not installer and exe_asset:
            installer = {
                "url": _asset_url(exe_asset),
                "filename": exe_asset.get("name") or "",
                "size": exe_asset.get("size") or 0,
            }
            if sha_asset:
                for url in _asset_urls(sha_asset):
                    try:
                        digest_text = _http_get(url, max_bytes=8192).decode("utf-8", "replace")
                        installer["sha256"] = _sha_from_text(digest_text)
                        if installer["sha256"]:
                            break
                    except Exception:
                        continue
        if installer and exe_asset:
            # When the manifest and the release feed name the same installer, prefer
            # Gitee's direct attach_files URL over the slower /releases/download
            # redirect.  The manifest's SHA-256 is still verified on the bytes.
            installer_name = Path(urllib.parse.urlparse(str(installer.get("filename") or installer.get("url") or "")).path).name.lower()
            if installer_name and installer_name == str(exe_asset.get("name") or "").lower():
                candidates = [url for url in _asset_urls(exe_asset) if _allowed_url(url)]
                if candidates:
                    installer = dict(installer)
                    installer["url"] = candidates[0]

    url = str(installer.get("url") or "").strip()
    sha = _sha_from_text(installer.get("sha256") or "")
    filename = _safe_filename(installer.get("filename") or Path(urllib.parse.urlparse(url).path).name, "KungFuWhale-Setup-%s.exe" % latest)
    try:
        size = int(installer.get("size") or 0)
    except (TypeError, ValueError):
        size = 0

    reasons = []
    if available:
        if url and not _allowed_url(url):
            reasons.append("The installer URL is not on gitee.com.")
        if not url:
            reasons.append("This release does not include an installer yet.")
        if not sha:
            reasons.append("The installer checksum is missing.")
        if not installed:
            reasons.append("Automatic install is available in the installed Windows app only.")
        if sys.platform != "win32":
            reasons.append("Automatic install is supported on Windows only.")

    can_install = bool(available and url and sha and not reasons)
    return {
        "ok": True,
        "current": current,
        "latest": latest,
        "tag": tag,
        "available": available,
        "installed": installed,
        "can_install": can_install,
        "reason": " ".join(reasons),
        "notes": notes,
        "release_url": release_url,
        "published_at": published_at,
        "checked_at": _iso_now(),
        "channel": "stable",
        "installer": {
            "url": url,
            "sha256": sha,
            "size": size,
            "filename": filename,
        } if url else {},
        "signer_thumbprint": signer,
        "signed": bool(signer),
    }


def check(force=False):
    """Fetch (and cache) the latest Gitee release. Never raises."""
    now = time.time()
    if not force:
        with _CACHE_LOCK:
            cached = _CACHE["info"]
            ttl = CHECK_TTL if _CACHE["ok"] else ERROR_TTL
            if cached and now - _CACHE["ts"] < ttl:
                return copy.deepcopy(cached)
    try:
        release = _fetch_release()
        info = _release_info(release)
    except Exception as exc:
        info = {
            "ok": False,
            "error": str(exc) or exc.__class__.__name__,
            "error_code": _classify_update_error(exc),
            "current": config.APP_VERSION,
            "installed": is_installed(),
            "available": False,
            "can_install": False,
            "release_url": GITEE_RELEASES_PAGE,
            "checked_at": _iso_now(),
        }
    with _CACHE_LOCK:
        _CACHE["ts"] = now
        _CACHE["ok"] = bool(info.get("ok"))
        _CACHE["info"] = copy.deepcopy(info)
    return info


def _sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _set_state(**changes):
    with _STATE_LOCK:
        _STATE.update(changes)
        _STATE["updated_at"] = _iso_now()
        return copy.deepcopy(_STATE)


def status():
    with _STATE_LOCK:
        return copy.deepcopy(_STATE)


def _reset_state():
    with _STATE_LOCK:
        _STATE.update({
            "phase": "idle", "progress": 0, "downloaded": 0, "total": 0,
            "error": "", "version": "", "filename": "", "signature": "", "sha256": "", "updated_at": _iso_now(),
        })


def start_download():
    """Start downloading the verified installer in the background."""
    info = check(force=False)
    if not info.get("ok"):
        return {"ok": False, "error": info.get("error") or "Update check failed.", "state": status()}
    if not info.get("available"):
        return {"ok": False, "error": "Kung Fu Whale is already up to date.", "state": status()}
    if not info.get("can_install"):
        return {"ok": False, "error": info.get("reason") or "This update cannot be installed automatically.", "state": status()}

    with _DOWNLOAD_LOCK:
        current = status()
        if current.get("phase") in ("downloading", "ready", "installing"):
            return {"ok": True, "state": current}
        _set_state(
            phase="downloading", progress=0, downloaded=0, total=int((info.get("installer") or {}).get("size") or 0),
            error="", version=info.get("latest", ""), filename=(info.get("installer") or {}).get("filename", ""),
            signature="", sha256="", updated_at=_iso_now(),
        )
    worker = threading.Thread(target=_download_worker, args=(info,), daemon=True, name="KungFuWhaleUpdate")
    worker.start()
    return {"ok": True, "state": status()}


def _curl_download(url, target, expected_size, timeout=900):
    """Download the installer with the system curl and report progress from disk.

    Same reasoning as ``_curl_get``: OpenSSL's TLS handshake to Gitee can stall
    while the platform curl succeeds, and an update that cannot be downloaded
    is not really fixed.  The partial file is written to ``target`` and its
    growing size drives the progress bar.
    """
    curl = _curl_binary()
    if not curl:
        raise OSError("curl is not installed")
    total = int(expected_size or 0)
    args = [
        curl, "--silent", "--show-error", "--location", "--max-redirs", "5",
        "--proto", "=https", "--proto-redir", "=https",
        "--max-time", str(max(10, int(timeout))),
        "--user-agent", USER_AGENT,
        "--header", "Accept: application/octet-stream",
        "--header", "Accept-Encoding: identity",
        "--output", str(target),
        "--write-out", "%{http_code}\t%{url_effective}\t%{size_download}", url,
    ]
    proc = subprocess.Popen(
        args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        creationflags=CREATE_NO_WINDOW,
    )
    deadline = time.time() + max(10, int(timeout))
    downloaded = 0
    last_update = 0.0
    try:
        while True:
            try:
                proc.wait(timeout=0.15)
                break
            except subprocess.TimeoutExpired:
                pass
            if time.time() > deadline:
                proc.kill()
                raise TimeoutError("The update download timed out.")
            try:
                downloaded = target.stat().st_size
            except OSError:
                downloaded = 0
            if downloaded > MAX_INSTALLER_BYTES:
                proc.kill()
                raise ValueError("The installer is unexpectedly large.")
            now = time.time()
            if now - last_update >= 0.15:
                last_update = now
                progress = int(downloaded * 100 / total) if total else 0
                _set_state(downloaded=downloaded, total=total, progress=max(0, min(99, progress)))
        stdout, stderr = proc.communicate()
    finally:
        if proc.poll() is None:
            proc.kill()
    if proc.returncode != 0:
        detail = (stderr or "").strip().splitlines()
        raise OSError(detail[-1] if detail else "curl exited with %s" % proc.returncode)
    parts = (stdout or "").strip().split("\t")
    try:
        code = int(parts[0])
    except (ValueError, IndexError):
        code = 0
    final_url = parts[1] if len(parts) > 1 else ""
    if not _allowed_url(final_url):
        raise ValueError("The update redirect left gitee.com.")
    if code >= 400:
        reason = {403: "Forbidden", 429: "Too Many Requests"}.get(code, "HTTP %s" % code)
        raise urllib.error.HTTPError(final_url or url, code, reason, None, None)
    try:
        if not target.is_file():
            raise FileNotFoundError(str(target))
        downloaded = target.stat().st_size
    except OSError:
        raise RuntimeError(SECURITY_BLOCKED_ERROR)
    if downloaded > MAX_INSTALLER_BYTES:
        raise ValueError("The installer is unexpectedly large.")
    if expected_size and downloaded != int(expected_size):
        raise ValueError("The installer size does not match the release manifest.")
    return downloaded


def _download_worker(info):
    target = None
    part = None
    try:
        installer = info.get("installer") or {}
        url = installer.get("url") or ""
        expected_sha = str(installer.get("sha256") or "").lower()
        expected_size = int(installer.get("size") or 0)
        filename = _safe_filename(installer.get("filename"), "KungFuWhale-Setup-%s.exe" % info.get("latest", "update"))
        if not _allowed_url(url):
            raise ValueError("The update URL is not on gitee.com.")
        if not re.fullmatch(r"[0-9a-f]{64}", expected_sha):
            raise ValueError("The update checksum is invalid.")

        DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
        target = DOWNLOAD_DIR / filename
        part = target.with_name(target.name + ".part")
        for old in (part, target):
            try:
                if old.exists():
                    old.unlink()
            except OSError:
                pass

        if _curl_binary():
            total = expected_size
            if total and total > MAX_INSTALLER_BYTES:
                raise ValueError("The installer is unexpectedly large.")
            _set_state(total=total, downloaded=0, progress=0)
            last_error = None
            for attempt in range(2):
                try:
                    if part.exists():
                        part.unlink()
                    downloaded = _curl_download(url, part, expected_size)
                    last_error = None
                    break
                except urllib.error.HTTPError:
                    raise
                except Exception as exc:
                    # One retry covers a single stalled TLS connection.
                    last_error = exc
                    if attempt == 0:
                        _set_state(downloaded=0, progress=0, total=total)
                        time.sleep(0.5)
            if last_error is not None:
                raise last_error
            try:
                actual_sha = _sha256_file(part)
            except OSError:
                raise RuntimeError(SECURITY_BLOCKED_ERROR)
        else:
            request = urllib.request.Request(url, headers={
                "User-Agent": USER_AGENT,
                "Accept": "application/octet-stream",
                "Accept-Encoding": "identity",
            })
            digest = hashlib.sha256()
            downloaded = 0
            last_update = 0.0
            with urllib.request.urlopen(request, timeout=30) as response:
                if not _allowed_url(response.geturl()):
                    raise ValueError("The update redirect left gitee.com.")
                length_header = response.headers.get("Content-Length")
                total = expected_size or (int(length_header) if length_header and str(length_header).isdigit() else 0)
                if total and total > MAX_INSTALLER_BYTES:
                    raise ValueError("The installer is unexpectedly large.")
                _set_state(total=total, downloaded=0, progress=0)
                with open(part, "wb") as fh:
                    while True:
                        chunk = response.read(256 * 1024)
                        if not chunk:
                            break
                        downloaded += len(chunk)
                        if downloaded > MAX_INSTALLER_BYTES:
                            raise ValueError("The installer is unexpectedly large.")
                        fh.write(chunk)
                        digest.update(chunk)
                        now = time.time()
                        if now - last_update >= 0.15:
                            last_update = now
                            progress = int(downloaded * 100 / total) if total else 0
                            _set_state(downloaded=downloaded, total=total, progress=max(0, min(99, progress)))
            actual_sha = digest.hexdigest()
        if actual_sha != expected_sha:
            raise ValueError("The installer SHA-256 does not match the release manifest.")
        if expected_size and downloaded != expected_size:
            raise ValueError("The installer size does not match the release manifest.")

        signature_state = "unsigned"
        signer = _normalise_thumbprint(info.get("signer_thumbprint"))
        if signer:
            ok, detail = _verify_signature(part, signer)
            if not ok:
                raise ValueError("The installer signature check failed: %s" % detail)
            signature_state = "verified"
        try:
            os.replace(part, target)
        except OSError:
            # Some security scanners quarantine the unsigned installer right after it is
            # written, so the rename fails because the file is already gone.
            if not part.exists():
                raise RuntimeError(SECURITY_BLOCKED_ERROR)
            raise
        part = None
        _set_state(phase="ready", progress=100, downloaded=downloaded, total=downloaded or expected_size,
                   signature=signature_state, sha256=expected_sha, filename=target.name)
    except Exception as exc:
        try:
            if part is not None and part.exists():
                part.unlink()
        except OSError:
            pass
        _set_state(phase="error", error=str(exc) or exc.__class__.__name__, progress=0)


def _verify_signature(path, expected_thumbprint):
    """Verify Authenticode status and publisher thumbprint with Windows PowerShell."""
    if not IS_WIN:
        return False, "Windows only"
    powershell = shutil.which("powershell.exe") or os.path.join(
        os.environ.get("WINDIR", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    if not os.path.isfile(powershell):
        return False, "PowerShell not found"
    escaped_path = str(path).replace("'", "''")
    thumb = _normalise_thumbprint(expected_thumbprint)
    if not thumb:
        return False, "no expected publisher"
    script = (
        "$ErrorActionPreference='Stop';"
        "$s=Get-AuthenticodeSignature -LiteralPath '%s';"
        "if($s.Status -ne 'Valid'){Write-Output ('INVALID:'+$s.Status)}"
        "elseif(-not $s.SignerCertificate){Write-Output 'INVALID:NoSigner'}"
        "elseif($s.SignerCertificate.Thumbprint -ne '%s'){Write-Output ('WRONG:'+$s.SignerCertificate.Thumbprint)}"
        "else{Write-Output 'OK'}"
    ) % (escaped_path, thumb)
    try:
        completed = subprocess.run(
            [powershell, "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command", script],
            capture_output=True, text=True, timeout=25,
            creationflags=CREATE_NO_WINDOW,
        )
    except Exception as exc:
        return False, str(exc) or exc.__class__.__name__
    output = (completed.stdout or "").strip().splitlines()
    result = output[-1].strip() if output else ""
    if result == "OK":
        return True, "verified"
    return False, result or (completed.stderr or "").strip() or "unknown signature error"


def _shell_execute_runas(path, arguments, work_dir):
    """Start a requireAdministrator installer and let Windows show the UAC prompt."""
    import ctypes
    from ctypes import wintypes

    shell32 = ctypes.WinDLL("shell32", use_last_error=True)
    shell32.ShellExecuteW.argtypes = [
        wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR,
        wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int,
    ]
    shell32.ShellExecuteW.restype = ctypes.c_void_p
    result = shell32.ShellExecuteW(None, "runas", str(path), arguments, str(work_dir), 1)
    code = int(result or 0)
    if code > 32:
        return True, code
    return False, code


def install():
    """Start the downloaded installer and let it restart the tray app silently."""
    state = status()
    if state.get("phase") != "ready":
        return {"ok": False, "error": "No downloaded update is ready to install.", "state": state}
    if not is_installed():
        return {"ok": False, "error": "Automatic install is available in the installed app only.", "state": state}
    if sys.platform != "win32":
        return {"ok": False, "error": "Automatic install is supported on Windows only.", "state": state}

    filename = _safe_filename(state.get("filename"), "KungFuWhale-Setup.exe")
    target = (DOWNLOAD_DIR / filename).resolve()
    try:
        target.relative_to(DOWNLOAD_DIR.resolve())
    except ValueError:
        return {"ok": False, "error": "Invalid downloaded installer path.", "state": state}
    if not target.is_file():
        return {"ok": False, "error": "The downloaded installer is missing. Download it again.", "state": state}
    try:
        actual_sha = _sha256_file(target)
    except OSError as exc:
        return {"ok": False, "error": "Could not read the downloaded installer: %s" % exc, "state": state}
    if state.get("sha256") and actual_sha != state.get("sha256"):
        _set_state(phase="error", error="The downloaded installer changed on disk. Download it again.")
        return {"ok": False, "error": "The downloaded installer changed on disk. Download it again.", "state": status()}

    install_dir = str(Path(BASE_DIR).resolve())
    # The setup manifest is requireAdministrator; CreateProcess/Popen would fail with
    # ERROR_ELEVATION_REQUIRED, so invoke it through ShellExecute with the runas verb.
    arguments = subprocess.list2cmdline(["/silent", "/dir=" + install_dir, "/launch", "/noopen"])
    try:
        ok, code = _shell_execute_runas(target, arguments, DOWNLOAD_DIR)
    except Exception as exc:
        _set_state(phase="error", error="Could not start the installer: %s" % (str(exc) or exc.__class__.__name__))
        return {"ok": False, "error": _STATE["error"], "state": status()}
    if not ok:
        if code == 1223:
            message = "Administrator approval was cancelled."
        else:
            message = "Could not start the administrator installer (Windows error %s)." % code
        _set_state(phase="error", error=message)
        return {"ok": False, "error": message, "state": status()}

    _set_state(phase="installing", progress=100)
    return {"ok": True, "restarting": True, "state": status()}


def _reset_for_tests():
    global _CACHE
    with _CACHE_LOCK:
        _CACHE = {"ts": 0.0, "ok": False, "info": None}
    _reset_state()
