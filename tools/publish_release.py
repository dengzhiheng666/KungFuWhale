#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publish a Kung Fu Whale release to Gitee.

This script assumes the release commit and annotated tag already exist (push them with git).
It creates/updates the Gitee release, uploads the installer + checksum, then builds and uploads
``latest.json`` — the manifest the in-app updater reads.

Transport: the system ``curl`` is preferred because Python's OpenSSL handshake to Gitee can stall
or drop large uploads on weak networks; urllib remains as a fallback.  API calls and uploads are
retried with exponential backoff.  Replacement assets are uploaded *before* the superseded ones
are deleted, so a dropped connection can never leave the release without an installer, checksum
or manifest.

Unsigned builds require ``--allow-unsigned``. Code signing is optional and requires a certificate;
see CODE_SIGNING.md for the current signing status.

Requirements:
    GITEE_TOKEN  A Gitee personal access token with repository/release permissions.
                 Do not pass it on the command line in shared environments.

Usage:
    python tools/publish_release.py --version 0.8.0 --allow-unsigned   # unsigned build
    python tools/publish_release.py --version 0.8.0                    # signed build
    python tools/publish_release.py --version 0.8.0 --dry-run
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OWNER = "zhihengdeng"
REPO = "kungfu-whale"
API = "https://gitee.com/api/v5/repos/%s/%s" % (OWNER, REPO)
WEB = "https://gitee.com/%s/%s" % (OWNER, REPO)
USER_AGENT = "KungFuWhale-release/1.0"

API_ATTEMPTS = 4
UPLOAD_ATTEMPTS = 3
RETRY_BASE_DELAY = 2.0
API_TIMEOUT = 90
UPLOAD_TIMEOUT = 900
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


class _HttpStatusError(RuntimeError):
    def __init__(self, message, status=None):
        super().__init__(message)
        self.status = status


def _redact(text, token):
    text = str(text or "")
    if token:
        text = text.replace(token, "***")
    return text


def _curl_binary():
    for name in ("curl.exe", "curl"):
        path = shutil.which(name)
        if path:
            return path
    return ""


def _curl_quote(value):
    return str(value).replace("\\", "\\\\").replace('"', '\\"')


def _is_transient_status(status, text=""):
    try:
        code = int(status)
    except (TypeError, ValueError):
        return False
    if code in (408, 425, 429, 500, 502, 503, 504):
        return True
    if code == 403 and "rate limit" in str(text).lower():
        return True
    return False


def _curl_once(method, url, headers, data=None, upload=None, timeout=API_TIMEOUT):
    """One request through the system curl.

    The URL (which carries ``access_token``) and headers are written to a short-lived
    curl config file rather than argv so the token does not appear in the process list.
    Returns ``(status, body_bytes, final_url)``; transport failures raise.
    """
    curl = _curl_binary()
    if not curl:
        raise RuntimeError("curl is not available")
    cfg_fd, cfg_path = tempfile.mkstemp(prefix="kfw-release-", suffix=".cfg")
    os.close(cfg_fd)
    out_fd, out_path = tempfile.mkstemp(prefix="kfw-release-", suffix=".out")
    os.close(out_fd)
    try:
        with open(cfg_path, "w", encoding="utf-8") as fh:
            fh.write('url = "%s"\n' % _curl_quote(url))
            for key, value in headers.items():
                fh.write('header = "%s: %s"\n' % (_curl_quote(key), _curl_quote(value)))
        args = [
            curl, "--config", cfg_path, "--silent", "--show-error", "--location", "--max-redirs", "5",
            "--max-time", str(max(10, int(timeout))), "--request", method,
            "--output", out_path, "--write-out", "%{http_code}\t%{url_effective}",
        ]
        if upload is not None:
            file_path, filename, content_type = upload
            # Always pass the target filename explicitly: without it curl derives the
            # attachment name from the local path (which broke latest.json uploads).
            args += ["--form", "file=@%s;filename=%s;type=%s" % (file_path, filename, content_type)]
        elif data is not None:
            args += ["--data-binary", "@-"]
        completed = subprocess.run(
            args, input=data, capture_output=True, timeout=max(10, int(timeout)) + 20,
            creationflags=CREATE_NO_WINDOW,
        )
        if completed.returncode != 0:
            detail = completed.stderr.decode("utf-8", "replace").strip().splitlines()
            raise RuntimeError(detail[-1] if detail else "curl exited with %s" % completed.returncode)
        stdout = completed.stdout.decode("utf-8", "replace").strip()
        code_text, _, final_url = stdout.partition("\t")
        status = int(code_text) if code_text.strip().isdigit() else 0
        with open(out_path, "rb") as fh:
            raw = fh.read()
        return status, raw, final_url
    finally:
        for path in (cfg_path, out_path):
            try:
                os.unlink(path)
            except OSError:
                pass


def _urllib_once(method, url, headers, data=None, upload=None, timeout=API_TIMEOUT):
    """One request through urllib. Returns ``(status, body_bytes, final_url)``."""
    request_headers = dict(headers)
    body = data
    if upload is not None:
        file_path, filename, content_type = upload
        body, multipart_type = _multipart("file", file_path, filename, content_type)
        request_headers["Content-Type"] = multipart_type
    request = urllib.request.Request(url, data=body, method=method, headers=request_headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read(), response.geturl()
    except urllib.error.HTTPError as exc:
        try:
            raw = exc.read()
        except Exception:
            raw = b""
        return exc.code, raw, exc.geturl() or url


def _http_once(method, url, headers, data=None, upload=None, timeout=API_TIMEOUT):
    """Prefer curl (reliable schannel transport); fall back to urllib on transport errors."""
    first_error = None
    if _curl_binary():
        try:
            return _curl_once(method, url, headers, data=data, upload=upload, timeout=timeout)
        except Exception as exc:
            first_error = exc
    try:
        return _urllib_once(method, url, headers, data=data, upload=upload, timeout=timeout)
    except Exception:
        if first_error is not None:
            raise first_error
        raise


def _api(method, path, token, payload=None, query=None, timeout=None):
    """Call a Gitee v5 API endpoint with retries for transient failures."""
    url = API + path
    params = dict(query or {})
    params["access_token"] = token
    url += ("&" if "?" in url else "?") + urllib.parse.urlencode(params)
    data = None
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json", "Authorization": "token " + token}
    if payload is not None:
        # Gitee's v5 examples use application/x-www-form-urlencoded bodies for release writes.
        form = dict(payload)
        form.setdefault("access_token", token)
        data = urllib.parse.urlencode(form).encode("utf-8")
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    attempts = max(1, int(API_ATTEMPTS))
    last_error = None
    for attempt in range(attempts):
        try:
            status, raw, _ = _http_once(method, url, headers, data=data, timeout=timeout or API_TIMEOUT)
            text = raw.decode("utf-8", "replace")
            if status >= 400:
                raise _HttpStatusError(
                    "Gitee API %s %s failed (%s): %s" % (method, path, status, _redact(text, token)[:800]),
                    status=status,
                )
            return json.loads(text) if text.strip() else {}
        except _HttpStatusError as exc:
            last_error = exc
            if not _is_transient_status(exc.status, str(exc)):
                raise
        except Exception as exc:
            last_error = exc
        if attempt + 1 < attempts:
            time.sleep(RETRY_BASE_DELAY * (2 ** attempt))
    raise last_error


def _multipart(field_name, file_path, filename, content_type):
    boundary = "----KungFuWhale" + hashlib.sha256(os.urandom(16)).hexdigest()[:24]
    body = bytearray()
    body.extend(("--%s\r\n" % boundary).encode("utf-8"))
    body.extend(('Content-Disposition: form-data; name="%s"; filename="%s"\r\n' % (field_name, filename)).encode("utf-8"))
    body.extend(("Content-Type: %s\r\n\r\n" % content_type).encode("utf-8"))
    body.extend(Path(file_path).read_bytes())
    body.extend(("\r\n--%s--\r\n" % boundary).encode("utf-8"))
    return bytes(body), "multipart/form-data; boundary=%s" % boundary


def _list_assets(release_id, token):
    """Return the current attachment list, using the attach_files endpoint when available."""
    try:
        assets = _api("GET", "/releases/%s/attach_files" % release_id, token)
        if isinstance(assets, list):
            return assets
    except Exception:
        pass
    release = _api("GET", "/releases/%s" % release_id, token)
    return release.get("assets") or []


def _upload(release_id, file_path, filename, token, content_type="application/octet-stream", list_assets=None):
    """Upload one attachment, retrying transient transport/server failures.

    If the connection drops after Gitee accepted the upload, a retry would create a
    duplicate attachment; before retrying we therefore look for a new asset with the
    expected filename and reuse it.
    """
    url = API + "/releases/%s/attach_files?access_token=%s" % (release_id, urllib.parse.quote(token))
    headers = {"User-Agent": USER_AGENT, "Accept": "application/json", "Authorization": "token " + token}
    before_ids = set()
    if list_assets is not None:
        try:
            before_ids = {asset.get("id") for asset in list_assets() if isinstance(asset, dict)}
        except Exception:
            pass
    attempts = max(1, int(UPLOAD_ATTEMPTS))
    last_error = None
    for attempt in range(attempts):
        try:
            status, raw, _ = _http_once(
                "POST", url, headers,
                upload=(str(file_path), filename, content_type),
                timeout=UPLOAD_TIMEOUT,
            )
            text = raw.decode("utf-8", "replace")
            if status >= 400:
                raise _HttpStatusError(
                    "Gitee asset upload %s failed (%s): %s" % (filename, status, _redact(text, token)[:800]),
                    status=status,
                )
            data = json.loads(text) if text.strip() else {}
            if isinstance(data, list) and data:
                data = data[0]
            if isinstance(data, dict) and (data.get("browser_download_url") or data.get("id")):
                return data
            raise RuntimeError("Gitee asset upload %s returned an unexpected response: %s" % (filename, text[:300]))
        except _HttpStatusError as exc:
            last_error = exc
            if not _is_transient_status(exc.status, str(exc)):
                raise
        except Exception as exc:
            last_error = exc
        if attempt + 1 < attempts:
            time.sleep(RETRY_BASE_DELAY * (2 ** attempt))
        if list_assets is not None:
            try:
                fresh = [
                    asset for asset in list_assets()
                    if isinstance(asset, dict)
                    and asset.get("id") not in before_ids
                    and str(asset.get("name") or "").lower() == str(filename).lower()
                ]
                if fresh:
                    return max(fresh, key=lambda asset: int(asset.get("id") or 0))
            except Exception:
                pass
    raise last_error


def _asset_url(asset):
    return asset.get("browser_download_url") or asset.get("browserDownloadUrl") or ""


def _find_asset(assets, name):
    for asset in assets or []:
        if str(asset.get("name") or "").lower() == name.lower():
            return asset
    return None


def _refresh_assets(release_id, token):
    # Gitee's release object often omits attached files; the attach_files endpoint is authoritative.
    try:
        assets = _api("GET", "/releases/%s/attach_files" % release_id, token)
        if isinstance(assets, list):
            release = _api("GET", "/releases/%s" % release_id, token)
            return assets, release
    except Exception:
        pass
    release = _api("GET", "/releases/%s" % release_id, token)
    return release.get("assets") or [], release


def _delete_asset(release_id, asset_id, token):
    try:
        _api("DELETE", "/releases/%s/attach_files/%s" % (release_id, asset_id), token)
        return True
    except Exception as exc:
        print("  warning: could not delete old asset %s: %s" % (asset_id, exc))
        return False


def _release_notes(version, explicit):
    candidates = []
    if explicit:
        candidates.append(Path(explicit))
    candidates.append(ROOT / "docs" / "releases" / ("v%s.md" % version))
    for candidate in candidates:
        if candidate.is_file():
            return candidate.read_text(encoding="utf-8").strip()
    raise SystemExit("Release notes not found; expected docs/releases/v%s.md" % version)


def _installer_paths(version, explicit_installer, explicit_sha, explicit_info):
    installer = Path(explicit_installer) if explicit_installer else ROOT / "dist" / ("KungFuWhale-Setup-%s.exe" % version)
    if not installer.is_file():
        raise SystemExit("Installer not found: %s" % installer)
    sha_file = Path(explicit_sha) if explicit_sha else Path(str(installer) + ".sha256")
    if sha_file.is_file():
        text = sha_file.read_text(encoding="utf-8").strip()
        match = re.search(r"\b([0-9A-Fa-f]{64})\b", text)
        sha = match.group(1).lower() if match else ""
    else:
        sha = ""
    actual = hashlib.sha256(installer.read_bytes()).hexdigest()
    if sha and sha != actual:
        raise SystemExit("SHA-256 file does not match the installer.")
    sha = actual
    if not sha_file.is_file():
        sha_file = installer.with_name(installer.name + ".sha256")
        sha_file.write_text("%s  %s\n" % (sha, installer.name), encoding="ascii")
    info_path = Path(explicit_info) if explicit_info else installer.with_name(installer.name + ".build.json")
    info = {}
    if info_path.is_file():
        try:
            info = json.loads(info_path.read_text(encoding="utf-8-sig"))
        except Exception:
            info = {}
    return installer, sha, sha_file, info_path, info


def main():
    parser = argparse.ArgumentParser(description="Publish a Kung Fu Whale release to Gitee.")
    parser.add_argument("--version", help="Version to publish (default: pyproject.toml)")
    parser.add_argument("--notes", help="Release notes markdown file")
    parser.add_argument("--installer", help="Installer .exe path")
    parser.add_argument("--sha256-file", help="Checksum file path")
    parser.add_argument("--build-info", help="installer .build.json path")
    parser.add_argument("--signer-thumbprint", help="Expected code-signing certificate thumbprint")
    parser.add_argument("--allow-unsigned", action="store_true", help="Allow publishing an unsigned build")
    parser.add_argument("--dry-run", action="store_true", help="Validate files without calling Gitee")
    parser.add_argument("--token", help="Gitee token (default: GITEE_TOKEN)")
    args = parser.parse_args()

    version = args.version
    if not version:
        match = re.search(r'(?m)^version\s*=\s*"([^"]+)"', (ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        if not match:
            raise SystemExit("Could not read version from pyproject.toml")
        version = match.group(1)
    if not re.match(r"^\d+\.\d+\.\d+$", version):
        raise SystemExit("Version must be x.y.z: %s" % version)

    installer, sha, sha_file, info_path, info = _installer_paths(
        version, args.installer, args.sha256_file, args.build_info)
    notes = _release_notes(version, args.notes)
    size = installer.stat().st_size
    thumbprint = re.sub(r"[^0-9A-Fa-f]", "", str(args.signer_thumbprint or info.get("signer_thumbprint") or "")).upper()
    if len(thumbprint) != 40:
        thumbprint = ""
    signed = bool(info.get("signed")) or bool(thumbprint)
    if not signed and not args.allow_unsigned:
        raise SystemExit(
            "Refusing to publish an unsigned installer. Sign the build with -PfxPath/-CertificateThumbprint, "
            "or pass --allow-unsigned to publish an unsigned release.")
    if args.allow_unsigned:
        signed = bool(info.get("signed"))

    token = args.token or os.environ.get("GITEE_TOKEN", "")
    if not token and not args.dry_run:
        raise SystemExit("GITEE_TOKEN is not set. Set it in the environment (do not paste tokens into chat).")

    tag = "v" + version
    release_name = "v%s — Windows installer & in-app updates" % version
    manifest = {
        "version": version,
        "tag": tag,
        "channel": "stable",
        "published_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "release_url": WEB + "/releases/tag/" + tag,
        "notes": notes,
        "installer": {
            "filename": installer.name,
            "sha256": sha,
            "size": size,
        },
        "signer_thumbprint": thumbprint,
        "min_app_version": "0.4.0",
    }

    print("Release : %s" % tag)
    print("Installer: %s (%s bytes, sha256 %s)" % (installer, size, sha))
    print("Signer  : %s" % (thumbprint or "unsigned"))
    print("Notes   : %d characters" % len(notes))
    print("Metadata: %s" % info_path)
    if args.dry_run:
        print("Dry run: no Gitee API calls made.")
        print(json.dumps(manifest, ensure_ascii=False, indent=2)[:2000])
        return 0

    release = None
    try:
        release = _api("GET", "/releases/tags/" + urllib.parse.quote(tag), token)
    except RuntimeError as exc:
        if "404" not in str(exc):
            raise
    if release:
        release_id = release.get("id")
        print("Using existing release id %s" % release_id)
    else:
        release = _api("POST", "/releases", token, payload={
            "tag_name": tag,
            "target_commitish": "master",
            "name": release_name,
            "body": notes,
            "prerelease": False,
        })
        release_id = release.get("id")
        print("Created release id %s" % release_id)
    if not release_id:
        raise SystemExit("Gitee did not return a release id.")

    # Snapshot the current attachments first.  Replacements are uploaded BEFORE any
    # old asset is removed: on a weak network a dropped upload or PATCH must never
    # leave the release without an installer, checksum or latest.json.
    existing_assets, _ = _refresh_assets(release_id, token)
    print("Existing assets: %s" % ", ".join(
        "%s#%s" % (a.get("name"), a.get("id")) for a in existing_assets if a.get("name")))
    list_assets = lambda: _list_assets(release_id, token)
    uploaded_ids = set()

    uploaded_installer = _upload(release_id, installer, installer.name, token, list_assets=list_assets)
    if uploaded_installer.get("id"):
        uploaded_ids.add(uploaded_installer.get("id"))
    installer_url = _asset_url(uploaded_installer)
    if not installer_url:
        installer_url = _asset_url(_find_asset(list_assets(), installer.name) or {})
    if not installer_url:
        raise SystemExit("Gitee did not return a download URL for the installer.")
    print("Installer URL: %s" % installer_url)
    manifest["installer"]["url"] = installer_url

    uploaded_sha = _upload(release_id, sha_file, sha_file.name, token, "text/plain", list_assets=list_assets)
    if uploaded_sha.get("id"):
        uploaded_ids.add(uploaded_sha.get("id"))

    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        manifest_path = Path(fh.name)
    try:
        uploaded_manifest = _upload(release_id, manifest_path, "latest.json", token, "application/json", list_assets=list_assets)
        if uploaded_manifest.get("id"):
            uploaded_ids.add(uploaded_manifest.get("id"))
    finally:
        try:
            manifest_path.unlink()
        except OSError:
            pass

    # Every replacement is now in place; only now remove the superseded attachments.
    wanted_names = {installer.name.lower(), sha_file.name.lower(), "latest.json"}
    for existing in existing_assets:
        name = str(existing.get("name") or "").lower()
        if name in wanted_names and existing.get("id") and existing.get("id") not in uploaded_ids:
            if _delete_asset(release_id, existing["id"], token):
                print("Removed superseded asset %s#%s" % (existing.get("name"), existing.get("id")))

    try:
        _api("PATCH", "/releases/%s" % release_id, token, payload={
            "tag_name": tag,
            "name": release_name,
            "body": notes,
            "prerelease": False,
        })
    except Exception as exc:
        print("  warning: could not update release notes: %s" % exc)

    final_assets = _list_assets(release_id, token)
    final_names = {str(asset.get("name") or "").lower() for asset in final_assets}
    missing = [name for name in (installer.name.lower(), sha_file.name.lower(), "latest.json") if name not in final_names]
    if missing:
        raise SystemExit("Published release is missing expected assets: %s" % ", ".join(missing))
    print("Verified assets: %s" % ", ".join(sorted(final_names & wanted_names)))
    print("Published: %s/releases/tag/%s" % (WEB, tag))
    print("Latest manifest uploaded as latest.json (%d bytes)" % len(json.dumps(manifest)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
