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
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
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

CHECK_TTL = 6 * 60 * 60          # 6 hours between background checks
ERROR_TTL = 5 * 60               # retry a failed check sooner
HTTP_TIMEOUT = 8
MAX_JSON_BYTES = 2 * 1024 * 1024
MAX_INSTALLER_BYTES = 300 * 1024 * 1024
USER_AGENT = "KungFuWhale/%s" % config.APP_VERSION
DOWNLOAD_DIR = Path(tempfile.gettempdir()) / "KungFuWhale-Update"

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


def _http_get(url, max_bytes=MAX_JSON_BYTES, timeout=HTTP_TIMEOUT):
    if not _allowed_url(url):
        raise ValueError("update URL is not on gitee.com")
    request = urllib.request.Request(url, headers={
        "User-Agent": USER_AGENT,
        "Accept": "application/json, text/plain, */*",
        "Accept-Encoding": "identity",
    })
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


def _fetch_json(url):
    data = _http_get(url)
    return json.loads(data.decode("utf-8"))


def _asset_url(asset):
    return asset.get("browser_download_url") or asset.get("browserDownloadUrl") or ""


def _find_asset(assets, predicate):
    for asset in assets or []:
        if predicate(str(asset.get("name") or "")):
            return asset
    return None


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
            "current": current,
            "installed": installed,
            "release_url": release_url,
            "checked_at": _iso_now(),
        }

    manifest = None
    manifest_asset = _find_asset(assets, lambda name: name.lower() == "latest.json")
    if manifest_asset:
        try:
            manifest = _fetch_json(_asset_url(manifest_asset))
        except Exception:
            manifest = None

    installer = {}
    signer = ""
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

    if not installer:
        exe_asset = _find_asset(assets, lambda name: name.lower().startswith("kungfuwhale-setup-") and name.lower().endswith(".exe"))
        sha_asset = _find_asset(assets, lambda name: name.lower().startswith("kungfuwhale-setup-") and name.lower().endswith(".sha256"))
        if exe_asset:
            installer = {
                "url": _asset_url(exe_asset),
                "filename": exe_asset.get("name") or "",
                "size": exe_asset.get("size") or 0,
            }
            if sha_asset:
                try:
                    installer["sha256"] = _sha_from_text(_http_get(_asset_url(sha_asset), max_bytes=8192).decode("utf-8", "replace"))
                except Exception:
                    pass

    url = str(installer.get("url") or "").strip()
    sha = _sha_from_text(installer.get("sha256") or "")
    filename = _safe_filename(installer.get("filename") or Path(urllib.parse.urlparse(url).path).name, "KungFuWhale-Setup-%s.exe" % latest)
    try:
        size = int(installer.get("size") or 0)
    except (TypeError, ValueError):
        size = 0

    reasons = []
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

    available = is_newer(latest, current)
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
        release = _fetch_json(GITEE_API + "/releases/latest")
        info = _release_info(release)
    except Exception as exc:
        info = {
            "ok": False,
            "error": str(exc) or exc.__class__.__name__,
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
        os.replace(part, target)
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
