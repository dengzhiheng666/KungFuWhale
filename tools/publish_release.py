#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Publish a Kung Fu Whale release to Gitee.

This script assumes the release commit and annotated tag already exist (push them with git).
It creates/updates the Gitee release, uploads the installer + checksum, then builds and uploads
``latest.json`` — the manifest the in-app updater reads.

Unsigned builds require ``--allow-unsigned``. Code signing is optional and requires a certificate;
see CODE_SIGNING.md for the current signing status.

Requirements:
    GITEE_TOKEN  A Gitee personal access token with repository/release permissions.
                 Do not pass it on the command line in shared environments.

Usage:
    python tools/publish_release.py --version 0.7.0 --allow-unsigned   # unsigned build
    python tools/publish_release.py --version 0.7.0                    # signed build
    python tools/publish_release.py --version 0.7.0 --dry-run
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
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

for _stream in (sys.stdout, sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def _redact(text, token):
    text = str(text or "")
    if token:
        text = text.replace(token, "***")
    return text


def _api(method, path, token, payload=None, query=None, timeout=90):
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
    request = urllib.request.Request(url, data=data, method=method, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read()
            return json.loads(body.decode("utf-8")) if body else {}
    except urllib.error.HTTPError as exc:
        detail = _redact(exc.read().decode("utf-8", "replace"), token)
        raise RuntimeError("Gitee API %s %s failed (%s): %s" % (method, path, exc.code, detail[:800]))
    except Exception as exc:
        raise RuntimeError("Gitee API %s %s failed: %s" % (method, path, _redact(exc, token)))


def _multipart(field_name, file_path, filename, content_type):
    boundary = "----KungFuWhale" + hashlib.sha256(os.urandom(16)).hexdigest()[:24]
    body = bytearray()
    body.extend(("--%s\r\n" % boundary).encode("utf-8"))
    body.extend(('Content-Disposition: form-data; name="%s"; filename="%s"\r\n' % (field_name, filename)).encode("utf-8"))
    body.extend(("Content-Type: %s\r\n\r\n" % content_type).encode("utf-8"))
    body.extend(Path(file_path).read_bytes())
    body.extend(("\r\n--%s--\r\n" % boundary).encode("utf-8"))
    return bytes(body), "multipart/form-data; boundary=%s" % boundary


def _upload(release_id, file_path, filename, token, content_type="application/octet-stream"):
    body, boundary = _multipart("file", file_path, filename, content_type)
    url = API + "/releases/%s/attach_files?access_token=%s" % (release_id, urllib.parse.quote(token))
    request = urllib.request.Request(url, data=body, method="POST", headers={
        "User-Agent": USER_AGENT,
        "Content-Type": boundary,
        "Accept": "application/json",
        "Authorization": "token " + token,
    })
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = _redact(exc.read().decode("utf-8", "replace"), token)
        raise RuntimeError("Gitee asset upload %s failed (%s): %s" % (filename, exc.code, detail[:800]))
    except Exception as exc:
        raise RuntimeError("Gitee asset upload %s failed: %s" % (filename, _redact(exc, token)))
    if isinstance(data, list) and data:
        data = data[0]
    return data or {}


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
        try:
            _api("PATCH", "/releases/%s" % release_id, token, payload={
                "tag_name": tag,
                "name": release_name,
                "body": notes,
                "prerelease": False,
            })
        except Exception as exc:
            print("  warning: could not update release notes: %s" % exc)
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

    assets, _ = _refresh_assets(release_id, token)
    for name in (installer.name, sha_file.name, "latest.json"):
        existing_assets = [a for a in assets if str(a.get("name") or "").lower() == name.lower()]
        for existing in existing_assets:
            if existing.get("id"):
                _delete_asset(release_id, existing["id"], token)

    uploaded = _upload(release_id, str(installer), installer.name, token)
    installer_url = _asset_url(uploaded)
    if not installer_url:
        assets, _ = _refresh_assets(release_id, token)
        installer_url = _asset_url(_find_asset(assets, installer.name) or {})
    if not installer_url:
        raise SystemExit("Gitee did not return a download URL for the installer.")
    print("Installer URL: %s" % installer_url)
    manifest["installer"]["url"] = installer_url

    _upload(release_id, str(sha_file), sha_file.name, token, "text/plain")
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False, encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)
        manifest_path = Path(fh.name)
    try:
        _upload(release_id, str(manifest_path), "latest.json", token, "application/json")
    finally:
        try:
            manifest_path.unlink()
        except OSError:
            pass

    print("Published: %s/releases/tag/%s" % (WEB, tag))
    print("Latest manifest uploaded as latest.json (%d bytes)" % len(json.dumps(manifest)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
