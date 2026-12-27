# -*- coding: utf-8 -*-
"""Tests for the Gitee-backed in-app updater (no real network access)."""
import hashlib
import sys
import urllib.error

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


def _public_feed_payload(tag="v9.0.0"):
    version = tag[1:] if tag.startswith("v") else tag
    return {
        "release": {
            "tag": {"name": tag, "message": "Kung Fu Whale " + tag},
            "operating": {"download": True},
            "release": {
                "title": "Kung Fu Whale " + tag,
                "created_at": "2026-12-27T22:51:37+08:00",
                "description": "Release notes from the public feed",
                "attach_files": [
                    {
                        "name": "latest.json",
                        "download_url": "/zhihengdeng/kungfu-whale/attach_files/1/download/latest.json",
                        "cli_download_url": "https://gitee.com/zhihengdeng/kungfu-whale/releases/download/%s/latest.json" % tag,
                    },
                    {
                        "name": "KungFuWhale-Setup-%s.exe" % version,
                        "download_url": "/zhihengdeng/kungfu-whale/attach_files/2/download/KungFuWhale-Setup-%s.exe" % version,
                        "cli_download_url": "https://gitee.com/zhihengdeng/kungfu-whale/releases/download/%s/KungFuWhale-Setup-%s.exe" % (tag, version),
                    },
                ],
            },
        }
    }


def test_web_release_payload_normalises_public_feed():
    release = updates._web_release_payload(_public_feed_payload())
    assert release["tag_name"] == "v9.0.0"
    assert release["body"] == "Release notes from the public feed"
    assert release["html_url"].endswith("/releases/tag/v9.0.0")
    names = [asset["name"] for asset in release["assets"]]
    assert names == ["latest.json", "KungFuWhale-Setup-9.0.0.exe"]
    manifest = release["assets"][0]
    assert manifest["browser_download_url"].startswith("https://gitee.com/")
    assert manifest["attach_url"].startswith("https://gitee.com/zhihengdeng/kungfu-whale/attach_files/")
    assert updates._asset_urls(manifest)[0] == manifest["attach_url"]


def test_fetch_release_prefers_public_feed(monkeypatch):
    calls = []

    def fake_fetch(url, accept=None, attempts=2):
        calls.append((url, accept))
        return _public_feed_payload()

    monkeypatch.setattr(updates, "_fetch_json", fake_fetch)
    release = updates._fetch_release()
    assert release["tag_name"] == "v9.0.0"
    assert calls == [(updates.GITEE_RELEASE_FEED, "application/json")]


def test_fetch_release_falls_back_to_api_when_feed_is_rate_limited(monkeypatch):
    calls = []
    api_release = _release("v9.2.0", [{"name": "latest.json", "browser_download_url": "https://gitee.com/x/latest.json"}])

    def fake_fetch(url, accept=None, attempts=2):
        calls.append(url)
        if url == updates.GITEE_RELEASE_FEED:
            raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)
        return api_release

    monkeypatch.setattr(updates, "_fetch_json", fake_fetch)
    release = updates._fetch_release()
    assert release["tag_name"] == "v9.2.0"
    assert len(calls) == 2


def test_fetch_release_falls_back_to_release_page_html(monkeypatch):
    def fake_fetch(url, accept=None, attempts=2):
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    def fake_get(url, accept=None, attempts=2, **kwargs):
        assert accept == "text/html"
        return (b"<html><a href='/zhihengdeng/kungfu-whale/releases/tag/v9.3.0'>v9.3.0</a></html>")

    monkeypatch.setattr(updates, "_fetch_json", fake_fetch)
    monkeypatch.setattr(updates, "_http_get", fake_get)
    release = updates._fetch_release()
    assert release["tag_name"] == "v9.3.0"
    names = [asset["name"] for asset in release["assets"]]
    assert "latest.json" in names
    assert "KungFuWhale-Setup-9.3.0.exe" in names
    assert all(asset["browser_download_url"].startswith("https://gitee.com/") for asset in release["assets"])


def test_check_returns_friendly_error_code_when_all_feeds_fail(monkeypatch):
    def fake_fetch(url, accept=None, attempts=2):
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    def fake_get(url, accept=None, attempts=2, **kwargs):
        raise urllib.error.HTTPError(url, 403, "Forbidden", None, None)

    monkeypatch.setattr(updates, "_fetch_json", fake_fetch)
    monkeypatch.setattr(updates, "_http_get", fake_get)
    monkeypatch.setattr(updates, "is_installed", lambda: True)
    updates._reset_for_tests()
    info = updates.check(force=True)
    assert info["ok"] is False
    assert info["error_code"] == "rate_limited"
    assert info["available"] is False
    assert info["can_install"] is False


def test_check_error_code_timeout(monkeypatch):
    def fake_fetch(url, accept=None, attempts=2):
        raise TimeoutError("The read operation timed out")

    def fake_get(url, accept=None, attempts=2, **kwargs):
        raise TimeoutError("The read operation timed out")

    monkeypatch.setattr(updates, "_fetch_json", fake_fetch)
    monkeypatch.setattr(updates, "_http_get", fake_get)
    monkeypatch.setattr(updates, "is_installed", lambda: True)
    updates._reset_for_tests()
    info = updates.check(force=True)
    assert info["ok"] is False
    assert info["error_code"] == "timeout"


def test_up_to_date_check_skips_release_manifest(monkeypatch):
    """An up-to-date client should not wait for latest.json / installer metadata."""
    monkeypatch.setattr(updates, "is_installed", lambda: True)

    def no_manifest(*args, **kwargs):
        raise AssertionError("manifest must not be fetched when already up to date")

    monkeypatch.setattr(updates, "_fetch_json", no_manifest)
    info = updates._release_info(_release("v" + config.APP_VERSION))
    assert info["ok"] is True
    assert info["available"] is False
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
    monkeypatch.setattr(updates.shutil, "which", lambda name: "")
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda request, timeout=30: _FakeResponse(payload, url))
    updates._reset_state()
    updates._download_worker(info)
    state = updates.status()
    assert state["phase"] == "error"
    assert "SHA-256" in state["error"]
    assert not (tmp_path / "KungFuWhale-Setup-9.0.0.exe").exists()


def test_download_uses_curl_when_available(monkeypatch, tmp_path):
    payload = b"installer payload for curl tests"
    info = _installer_info(payload)
    monkeypatch.setattr(updates, "DOWNLOAD_DIR", tmp_path)
    monkeypatch.setattr(updates, "_curl_binary", lambda: "curl.exe")

    def fake_curl_download(url, target, expected_size, timeout=900):
        assert url == info["installer"]["url"]
        assert expected_size == len(payload)
        target.write_bytes(payload)
        return len(payload)

    monkeypatch.setattr(updates, "_curl_download", fake_curl_download)
    updates._reset_state()
    updates._download_worker(info)
    state = updates.status()
    assert state["phase"] == "ready", state
    assert state["progress"] == 100
    assert (tmp_path / "KungFuWhale-Setup-9.0.0.exe").read_bytes() == payload


class _FakeCurlProcess:
    """A curl process that reports success without writing the output file."""

    def __init__(self, url):
        self.returncode = 0
        self._out = "200\t%s\t0" % url

    def wait(self, timeout=None):
        return 0

    def communicate(self):
        return self._out, ""

    def poll(self):
        return self.returncode

    def kill(self):
        pass


def test_curl_download_reports_scanner_removal(monkeypatch, tmp_path):
    info = _installer_info(b"installer payload for scanner tests")
    url = info["installer"]["url"]
    part = tmp_path / "KungFuWhale-Setup-9.0.0.exe.part"
    monkeypatch.setattr(updates, "_curl_binary", lambda: "curl.exe")
    monkeypatch.setattr(updates.subprocess, "Popen", lambda *args, **kwargs: _FakeCurlProcess(url))
    with pytest.raises(RuntimeError) as excinfo:
        updates._curl_download(url, part, len(b"installer payload for scanner tests"))
    assert "security scanner" in str(excinfo.value).lower()
    assert "unsigned installer" in str(excinfo.value).lower()


def test_download_reports_security_scanner_removal(monkeypatch, tmp_path):
    """A scanner quarantining the .part file must surface a clear error and clean up."""
    payload = b"installer payload for scanner tests"
    info = _installer_info(payload)
    monkeypatch.setattr(updates, "DOWNLOAD_DIR", tmp_path)
    monkeypatch.setattr(updates, "_curl_binary", lambda: "curl.exe")

    def fake_curl_download(url, target, expected_size, timeout=900):
        target.write_bytes(payload)
        target.unlink()  # Windows Defender quarantines the unsigned .part file
        return len(payload)

    monkeypatch.setattr(updates, "_curl_download", fake_curl_download)
    updates._reset_state()
    updates._download_worker(info)
    state = updates.status()
    assert state["phase"] == "error"
    assert state["error"] == updates.SECURITY_BLOCKED_ERROR
    assert state["progress"] == 0
    assert not (tmp_path / "KungFuWhale-Setup-9.0.0.exe.part").exists()
    assert not (tmp_path / "KungFuWhale-Setup-9.0.0.exe").exists()


def test_download_reports_security_scanner_removal_before_replace(monkeypatch, tmp_path):
    """The urllib fallback also gets the clear message if the file vanishes before os.replace."""
    payload = b"installer payload for scanner tests"
    info = _installer_info(payload)
    url = info["installer"]["url"]
    monkeypatch.setattr(updates, "DOWNLOAD_DIR", tmp_path)
    monkeypatch.setattr(updates.shutil, "which", lambda name: "")
    monkeypatch.setattr(updates.urllib.request, "urlopen", lambda request, timeout=30: _FakeResponse(payload, url))

    def fake_replace(src, dst):
        src.unlink()
        raise FileNotFoundError(str(src))

    monkeypatch.setattr(updates.os, "replace", fake_replace)
    updates._reset_state()
    updates._download_worker(info)
    state = updates.status()
    assert state["phase"] == "error"
    assert state["error"] == updates.SECURITY_BLOCKED_ERROR
    assert state["progress"] == 0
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
