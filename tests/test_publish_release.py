# -*- coding: utf-8 -*-
"""Offline tests for tools/publish_release.py: transport fallback, retry and asset safety."""
import hashlib
import json
import sys
import urllib.error
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools import publish_release as publish

TOKEN = "test-token"


def _prepare_release_files(tmp_path):
    installer = tmp_path / "KungFuWhale-Setup-9.0.0.exe"
    payload = b"fake installer payload"
    installer.write_bytes(payload)
    digest = hashlib.sha256(payload).hexdigest()
    sha_file = tmp_path / (installer.name + ".sha256")
    sha_file.write_text("%s  %s\n" % (digest, installer.name), encoding="ascii")
    info_path = tmp_path / (installer.name + ".build.json")
    info_path.write_text(json.dumps({"signed": False, "sha256": digest, "size": len(payload)}), encoding="utf-8")
    notes = tmp_path / "notes.md"
    notes.write_text("# Release notes\n\nFixes.\n", encoding="utf-8")
    return installer, sha_file, info_path, notes


def _set_argv(monkeypatch, installer, sha_file, info_path, notes):
    monkeypatch.setenv("GITEE_TOKEN", TOKEN)
    monkeypatch.setattr(sys, "argv", [
        "publish_release.py", "--version", "9.0.0", "--allow-unsigned",
        "--installer", str(installer), "--sha256-file", str(sha_file),
        "--build-info", str(info_path), "--notes", str(notes),
    ])


def _fake_release_state():
    assets = [
        {"id": 1, "name": "KungFuWhale-Setup-9.0.0.exe", "browser_download_url": "https://gitee.com/old.exe"},
        {"id": 2, "name": "KungFuWhale-Setup-9.0.0.exe.sha256"},
        {"id": 3, "name": "latest.json"},
        {"id": 4, "name": "v9.0.0.zip"},
    ]
    next_id = [100]
    events = []
    captured_manifest = {}

    def fake_api(method, path, token, payload=None, query=None, timeout=None):
        events.append(("api", method, path))
        if method == "GET" and path == "/releases/tags/v9.0.0":
            return {"id": 77, "tag_name": "v9.0.0"}
        if method == "GET" and path == "/releases/77/attach_files":
            return list(assets)
        if method == "GET" and path == "/releases/77":
            return {"id": 77, "assets": list(assets)}
        if method == "DELETE" and path.startswith("/releases/77/attach_files/"):
            asset_id = int(path.rsplit("/", 1)[1])
            events.append(("delete", asset_id))
            assets[:] = [a for a in assets if a.get("id") != asset_id]
            return {}
        if method == "PATCH" and path == "/releases/77":
            return {}
        raise AssertionError("unexpected API call: %s %s" % (method, path))

    def fake_upload(release_id, file_path, filename, token, content_type="application/octet-stream", list_assets=None):
        events.append(("upload", filename))
        if filename == "latest.json":
            captured_manifest.update(json.loads(Path(file_path).read_text(encoding="utf-8")))
        next_id[0] += 1
        asset = {
            "id": next_id[0],
            "name": filename,
            "browser_download_url": "https://gitee.com/zhihengdeng/kungfu-whale/releases/download/v9.0.0/" + filename,
        }
        assets.append(asset)
        return asset

    return assets, events, captured_manifest, fake_api, fake_upload


def test_publish_uploads_replacements_before_deleting_old_assets(monkeypatch, tmp_path):
    installer, sha_file, info_path, notes = _prepare_release_files(tmp_path)
    _set_argv(monkeypatch, installer, sha_file, info_path, notes)
    assets, events, captured_manifest, fake_api, fake_upload = _fake_release_state()
    monkeypatch.setattr(publish, "_api", fake_api)
    monkeypatch.setattr(publish, "_upload", fake_upload)

    assert publish.main() == 0

    uploads = [i for i, event in enumerate(events) if event[0] == "upload"]
    deletes = [i for i, event in enumerate(events) if event[0] == "delete"]
    assert len(uploads) == 3
    assert len(deletes) == 3
    assert max(uploads) < min(deletes), "old assets must not be deleted before every replacement is uploaded"
    assert [events[i][1] for i in uploads] == [
        "KungFuWhale-Setup-9.0.0.exe",
        "KungFuWhale-Setup-9.0.0.exe.sha256",
        "latest.json",
    ]
    assert {events[i][1] for i in deletes} == {1, 2, 3}
    names = {a["name"] for a in assets}
    assert "v9.0.0.zip" in names
    assert {a["name"] for a in assets if a.get("id", 0) > 100} == {
        "KungFuWhale-Setup-9.0.0.exe",
        "KungFuWhale-Setup-9.0.0.exe.sha256",
        "latest.json",
    }
    # The uploaded manifest carries the new installer URL and the local checksum.
    assert captured_manifest["version"] == "9.0.0"
    assert captured_manifest["installer"]["url"].endswith("/v9.0.0/KungFuWhale-Setup-9.0.0.exe")
    assert captured_manifest["installer"]["sha256"] == hashlib.sha256(installer.read_bytes()).hexdigest()
    assert captured_manifest["signer_thumbprint"] == ""
    assert captured_manifest["notes"] == "# Release notes\n\nFixes."


def test_publish_keeps_old_assets_when_upload_fails(monkeypatch, tmp_path):
    installer, sha_file, info_path, notes = _prepare_release_files(tmp_path)
    _set_argv(monkeypatch, installer, sha_file, info_path, notes)
    assets, events, _, fake_api, _ = _fake_release_state()
    monkeypatch.setattr(publish, "_api", fake_api)

    def failing_upload(*args, **kwargs):
        events.append(("upload-failed",))
        raise RuntimeError("Gitee asset upload failed: connection reset")

    monkeypatch.setattr(publish, "_upload", failing_upload)

    with pytest.raises(RuntimeError):
        publish.main()

    assert not any(event[0] == "delete" for event in events), "a failed upload must never delete existing assets"
    assert not any(event[:2] == ("api", "DELETE") for event in events if len(event) >= 2)
    assert [a["id"] for a in assets] == [1, 2, 3, 4]


def test_upload_reuses_server_asset_after_dropped_connection(monkeypatch, tmp_path):
    """If Gitee accepted the upload before the connection dropped, do not upload a duplicate."""
    manifest = tmp_path / "latest.json"
    manifest.write_text("{}", encoding="utf-8")
    calls = {"http": 0, "list": 0}

    def fake_http(*args, **kwargs):
        calls["http"] += 1
        raise urllib.error.URLError("connection reset by peer")

    def fake_list():
        calls["list"] += 1
        if calls["list"] == 1:
            return [{"id": 1, "name": "old.json"}]
        return [
            {"id": 1, "name": "old.json"},
            {"id": 2, "name": "latest.json", "browser_download_url": "https://gitee.com/new/latest.json"},
        ]

    monkeypatch.setattr(publish, "_http_once", fake_http)
    monkeypatch.setattr(publish.time, "sleep", lambda seconds: None)
    uploaded = publish._upload(77, manifest, "latest.json", TOKEN, "application/json", list_assets=fake_list)
    assert uploaded["id"] == 2
    assert uploaded["browser_download_url"] == "https://gitee.com/new/latest.json"
    assert calls["http"] == 1, "must not retry the upload when the server-side asset is already present"


def test_upload_retries_after_transient_transport_error(monkeypatch, tmp_path):
    installer = tmp_path / "KungFuWhale-Setup-9.0.0.exe"
    installer.write_bytes(b"payload")
    calls = {"http": 0}
    sleeps = []

    def fake_http(*args, **kwargs):
        calls["http"] += 1
        if calls["http"] == 1:
            raise OSError("curl: (18) end of response with bytes missing")
        return (200, b'{"id": 8, "name": "KungFuWhale-Setup-9.0.0.exe", "browser_download_url": "https://gitee.com/x.exe"}', "https://gitee.com/x")

    monkeypatch.setattr(publish, "_http_once", fake_http)
    monkeypatch.setattr(publish.time, "sleep", lambda seconds: sleeps.append(seconds))
    monkeypatch.setattr(publish, "_list_assets", lambda release_id, token: [])
    uploaded = publish._upload(
        77, installer, installer.name, TOKEN,
        list_assets=lambda: publish._list_assets(77, TOKEN),
    )
    assert uploaded["id"] == 8
    assert calls["http"] == 2
    assert sleeps, "a transient failure should back off before retrying"


def test_api_retries_transient_statuses(monkeypatch):
    calls = {"http": 0}

    def fake_http(*args, **kwargs):
        calls["http"] += 1
        if calls["http"] == 1:
            return (503, b"Service Unavailable", "https://gitee.com/x")
        if calls["http"] == 2:
            return (403, b"403 Forbidden (Rate Limit Exceeded)", "https://gitee.com/x")
        return (200, b'{"ok": true}', "https://gitee.com/x")

    monkeypatch.setattr(publish, "_http_once", fake_http)
    monkeypatch.setattr(publish.time, "sleep", lambda seconds: None)
    assert publish._api("GET", "/releases/tags/v9.0.0", TOKEN) == {"ok": True}
    assert calls["http"] == 3


def test_api_does_not_retry_non_transient_404(monkeypatch):
    calls = {"http": 0}

    def fake_http(*args, **kwargs):
        calls["http"] += 1
        return (404, b'{"message": "Not Found"}', "https://gitee.com/x")

    monkeypatch.setattr(publish, "_http_once", fake_http)
    monkeypatch.setattr(publish.time, "sleep", lambda seconds: None)
    with pytest.raises(publish._HttpStatusError) as excinfo:
        publish._api("GET", "/releases/tags/v9.9.9", TOKEN)
    assert excinfo.value.status == 404
    assert "404" in str(excinfo.value)
    assert calls["http"] == 1


def test_http_once_falls_back_to_urllib_when_curl_fails(monkeypatch):
    monkeypatch.setattr(publish, "_curl_binary", lambda: "curl.exe")
    monkeypatch.setattr(publish, "_curl_once", lambda *args, **kwargs: (_ for _ in ()).throw(RuntimeError("curl: TLS reset")))
    monkeypatch.setattr(publish, "_urllib_once", lambda *args, **kwargs: (200, b'{"ok": true}', "https://gitee.com/final"))
    status, body, final_url = publish._http_once("GET", "https://gitee.com/x", {})
    assert (status, body, final_url) == (200, b'{"ok": true}', "https://gitee.com/final")


def test_http_once_prefers_curl_when_available(monkeypatch):
    monkeypatch.setattr(publish, "_curl_binary", lambda: "curl.exe")
    monkeypatch.setattr(publish, "_curl_once", lambda *args, **kwargs: (200, b"curl-body", "https://gitee.com/c"))

    def fail_urllib(*args, **kwargs):
        raise AssertionError("urllib must not be used when curl succeeds")

    monkeypatch.setattr(publish, "_urllib_once", fail_urllib)
    assert publish._http_once("GET", "https://gitee.com/x", {}) == (200, b"curl-body", "https://gitee.com/c")


def test_curl_upload_passes_explicit_filename_and_hides_token(monkeypatch, tmp_path):
    installer = tmp_path / "local-temp-name.json"
    installer.write_text('{"ok": true}', encoding="utf-8")
    captured = {}

    def fake_run(args, input=None, capture_output=True, timeout=None, creationflags=None):
        captured["args"] = list(args)
        cfg_path = Path(args[args.index("--config") + 1])
        out_path = args[args.index("--output") + 1]
        captured["config"] = cfg_path.read_text(encoding="utf-8")
        assert cfg_path.is_file()
        Path(out_path).write_bytes(b'{"id": 5, "name": "latest.json", "browser_download_url": "https://gitee.com/latest.json"}')
        return SimpleNamespace(returncode=0, stdout=b"201\thttps://gitee.com/final", stderr=b"")

    monkeypatch.setattr(publish, "_curl_binary", lambda: "curl.exe")
    monkeypatch.setattr(publish.subprocess, "run", fake_run)
    status, body, final_url = publish._curl_once(
        "POST",
        "https://gitee.com/api/v5/repos/zhihengdeng/kungfu-whale/releases/77/attach_files?access_token=" + TOKEN,
        {"Authorization": "token " + TOKEN, "Accept": "application/json"},
        upload=(str(installer), "latest.json", "application/json"),
        timeout=30,
    )
    assert status == 201
    assert json.loads(body.decode("utf-8"))["id"] == 5
    assert final_url == "https://gitee.com/final"
    args = captured["args"]
    assert any("filename=latest.json" in arg for arg in args), "curl must upload under the logical attachment name"
    assert TOKEN not in " ".join(args), "the access token must not appear in curl argv"
    assert TOKEN in captured["config"]
    # Both the config and output temp files are removed after the call.
    cfg_path = Path(args[args.index("--config") + 1])
    out_path = Path(args[args.index("--output") + 1])
    assert not cfg_path.exists()
    assert not out_path.exists()
