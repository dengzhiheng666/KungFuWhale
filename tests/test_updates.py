# -*- coding: utf-8 -*-
"""Tests for the Gitee-backed in-app updater (no real network access)."""
import hashlib
import sys

import pytest

import config
import updates


SHA = "a" * 64
SIGNER = "0123456789ABCDEF0123456789ABCDEF01234567"


def _release(tag, assets=None, body="Release notes"):
    return {
        "tag_name": tag,
        "name": tag,
        "body": body,
        "html_url": "https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/" + tag,
        "created_at": "2026-11-29T12:00:00+08:00",
        "assets": assets or [],
    }


def _manifest(version="9.0.0"):
    return {
        "version": version,
        "tag": "v" + version,
        "notes": "## Changes\n\n- New updater\n- Installer",
        "release_url": "https://gitee.com/zhihengdeng/kungfu-whale/releases/tag/v" + version,
        "installer": {
            "url": "https://gitee.com/zhihengdeng/kungfu-whale/attach_files/1/download/KungFuWhale-Setup-%s.exe" % version,
            "sha256": SHA,
            "size": 12345,
            "filename": "KungFuWhale-Setup-%s.exe" % version,
        },
        "signer_thumbprint": SIGNER,
    }


def test_version_parsing():
    assert updates.parse_version("v0.4.0") == (0, 4, 0)
    assert updates.parse_version("0.4.1-beta.1") == (0, 4, 1)
    assert updates.parse_version("not-a-version") is None
    assert updates.is_newer("9.0.0", "0.4.0")
    assert not updates.is_newer("0.4.0", "0.4.0")
    assert not updates.is_newer("0.3.9", "0.4.0")


def test_url_whitelist():
    assert updates._allowed_url("https://gitee.com/zhihengdeng/kungfu-whale/releases")
    assert updates._allowed_url("https://file.gitee.com/objects/x")
    assert not updates._allowed_url("http://gitee.com/x")
    assert not updates._allowed_url("https://evil.example/x")


def test_release_info_with_manifest(monkeypatch):
    manifest = _manifest()
    release = _release("v9.0.0", [
        {"name": "latest.json", "browser_download_url": "https://gitee.com/zhihengdeng/kungfu-whale/attach_files/2/download/latest.json"},
    ])
    monkeypatch.setattr(updates, "_fetch_json", lambda url: manifest)
    monkeypatch.setattr(updates, "is_installed", lambda: True)
    info = updates._release_info(release)
    assert info["ok"] is True
    assert info["current"] == config.APP_VERSION
    assert info["latest"] == "9.0.0"
    assert info["available"] is True
    assert info["can_install"] is True
    assert info["signed"] is True
    assert info["signer_thumbprint"] == SIGNER
    assert info["installer"]["sha256"] == SHA
    assert "- New updater" in info["notes"]


def test_release_info_up_to_date(monkeypatch):
    monkeypatch.setattr(updates, "is_installed", lambda: True)
    info = updates._release_info(_release("v" + config.APP_VERSION))
    assert info["ok"] is True
    assert info["available"] is False
    assert info["can_install"] is False


def test_release_info_rejects_foreign_installer_url(monkeypatch):
    manifest = _manifest()
    manifest["installer"]["url"] = "https://evil.example/KungFuWhale-Setup-9.0.0.exe"
    monkeypatch.setattr(updates, "_fetch_json", lambda url: manifest)
    monkeypatch.setattr(updates, "is_installed", lambda: True)
    release = _release("v9.0.0", [
        {"name": "latest.json", "browser_download_url": "https://gitee.com/zhihengdeng/kungfu-whale/attach_files/2/download/latest.json"},
    ])
    info = updates._release_info(release)
    assert info["available"] is True
    assert info["can_install"] is False
    assert "gitee.com" in info["reason"]


def test_release_info_without_installer(monkeypatch):
    monkeypatch.setattr(updates, "is_installed", lambda: True)
    info = updates._release_info(_release("v9.0.0"))
    assert info["available"] is True
    assert info["can_install"] is False


class _FakeResponse:
    def __init__(self, body, url):
        self._body = body
        self._offset = 0
        self._url = url
        self.headers = {"Content-Length": str(len(body))}

    def geturl(self):
        return self._url

    def read(self, size=-1):
        if self._offset >= len(self._body):
            return b""
        chunk = self._body[self._offset:self._offset + size] if size is not None and size >= 0 else self._body[self._offset:]
        self._offset += len(chunk)
        return chunk

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


def _installer_info(payload):
    return {
        "latest": "9.0.0",
        "installer": {
            "url": "https://gitee.com/zhihengdeng/kungfu-whale/attach_files/1/download/KungFuWhale-Setup-9.0.0.exe",
            "sha256": hashlib.sha256(payload).hexdigest(),
            "size": len(payload),
            "filename": "KungFuWhale-Setup-9.0.0.exe",
        },
        "signer_thumbprint": "",
    }


def test_download_verifies_hash(monkeypatch, tmp_path):
    payload = b"installer payload for tests"
    url = _installer_info(payload)["installer"]["url"]
    monkeypatch.setattr(updates, "DOWNLOAD_DIR", tmp_path)
    monkeypatch.setattr(updates.shutil, "which", lambda name: "")
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda request, timeout=30: _FakeResponse(payload, url))
    updates._reset_state()
    updates._download_worker(_installer_info(payload))
    state = updates.status()
    assert state["phase"] == "ready", state
    assert state["progress"] == 100
    assert (tmp_path / "KungFuWhale-Setup-9.0.0.exe").read_bytes() == payload


def test_download_rejects_bad_hash(monkeypatch, tmp_path):
    payload = b"installer payload for tests"
    info = _installer_info(payload)
    info["installer"]["sha256"] = "0" * 64
    url = info["installer"]["url"]
    monkeypatch.setattr(updates, "DOWNLOAD_DIR", tmp_path)
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda request, timeout=30: _FakeResponse(payload, url))
    updates._reset_state()
    updates._download_worker(info)
    state = updates.status()
    assert state["phase"] == "error"
    assert "SHA-256" in state["error"]
    assert not (tmp_path / "KungFuWhale-Setup-9.0.0.exe").exists()


def test_install_requires_ready_state(monkeypatch):
    updates._reset_state()
    result = updates.install()
    assert result["ok"] is False


@pytest.mark.skipif(sys.platform != "win32", reason="Windows installer flow")
def test_install_uses_runas_and_current_directory(monkeypatch, tmp_path):
    payload = b"installer payload for tests"
    filename = "KungFuWhale-Setup-9.0.0.exe"
    (tmp_path / filename).write_bytes(payload)
    install_dir = tmp_path / "Program Files" / "KungFuWhale"
    captured = {}

    def fake_shell(path, arguments, work_dir):
        captured.update(path=path, arguments=arguments, work_dir=work_dir)
        return True, 42

    monkeypatch.setattr(updates, "DOWNLOAD_DIR", tmp_path)
    monkeypatch.setattr(updates, "BASE_DIR", install_dir)
    monkeypatch.setattr(updates, "is_installed", lambda: True)
    monkeypatch.setattr(updates, "_shell_execute_runas", fake_shell)
    updates._reset_state()
    updates._set_state(phase="ready", progress=100, filename=filename,
                       sha256=hashlib.sha256(payload).hexdigest())
    result = updates.install()
    assert result["ok"] is True
    assert captured["path"] == tmp_path / filename
    assert "/silent" in captured["arguments"]
    assert "/dir=" in captured["arguments"]
    assert "/launch" in captured["arguments"]
    assert "/noopen" in captured["arguments"]
    assert str(install_dir) in captured["arguments"]
    assert captured["work_dir"] == tmp_path
    assert updates.status()["phase"] == "installing"


@pytest.mark.skipif(sys.platform != "win32", reason="Windows installer flow")
def test_install_reports_cancelled_uac(monkeypatch, tmp_path):
    payload = b"installer payload for tests"
    filename = "KungFuWhale-Setup-9.0.0.exe"
    (tmp_path / filename).write_bytes(payload)
    monkeypatch.setattr(updates, "DOWNLOAD_DIR", tmp_path)
    monkeypatch.setattr(updates, "BASE_DIR", tmp_path / "install")
    monkeypatch.setattr(updates, "is_installed", lambda: True)
    monkeypatch.setattr(updates, "_shell_execute_runas", lambda *args: (False, 1223))
    updates._reset_state()
    updates._set_state(phase="ready", progress=100, filename=filename,
                       sha256=hashlib.sha256(payload).hexdigest())
    result = updates.install()
    assert result["ok"] is False
    assert "cancelled" in result["error"]
    assert updates.status()["phase"] == "error"
