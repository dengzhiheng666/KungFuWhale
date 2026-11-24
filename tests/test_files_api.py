# -*- coding: utf-8 -*-
"""Unit tests for the DeepSeek Files API client (no network)."""
import io
import json
import urllib.error

import pytest

import files_api


PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64
PDF = b"%PDF-1.7\n1 0 obj\n" + b"\x00" * 32
DOCX = b"PK\x03\x04" + b"\x00" * 32
XLSX = b"PK\x03\x04" + b"\x00" * 32
TEXT = "# hello\nprint('x')\n".encode("utf-8")


@pytest.fixture(autouse=True)
def _clean_cache():
    files_api.reset_cache()
    yield
    files_api.reset_cache()


def _file_obj(file_id="file-api-test", **kw):
    obj = {
        "id": file_id,
        "object": "file",
        "bytes": 128,
        "created_at": 1700000000,
        "filename": "test.png",
        "purpose": "user_data",
    }
    obj.update(kw)
    return obj


def test_detect_kind_from_content():
    assert files_api.detect_kind("x.bin", PNG) == "image"
    assert files_api.detect_kind("x.bin", PDF) == "document"
    assert files_api.detect_kind("x.docx", DOCX) == "document"
    assert files_api.detect_kind("x.xlsx", XLSX) == "sheet"
    assert files_api.detect_kind("notes.md", TEXT) == "text"
    assert files_api.detect_kind("x.bin", b"\x00\x01\x02\x03") == "unknown"


def test_validate_purpose_matrix():
    assert files_api.validate_upload("user_data", "a.png", PNG) == "image"
    assert files_api.validate_upload("text_recognition", "a.pdf", PDF) == "document"
    with pytest.raises(files_api.FilesApiError) as e:
        files_api.validate_upload("user_data", "a.pdf", PDF)
    assert "cannot be uploaded" in str(e.value)
    with pytest.raises(files_api.FilesApiError):
        files_api.validate_upload("rich_layout_recognition", "a.xlsx", XLSX)


def test_validate_size_limits_by_kind(monkeypatch):
    monkeypatch.setitem(files_api.KIND_LIMITS, "image", 10)
    with pytest.raises(files_api.FilesApiError) as e:
        files_api.validate_upload("user_data", "big.png", PNG)
    assert "too large" in str(e.value)
    monkeypatch.setitem(files_api.KIND_LIMITS, "text", 10)
    with pytest.raises(files_api.FilesApiError):
        files_api.validate_upload("user_data", "big.txt", TEXT * 2)


def test_filename_limit():
    with pytest.raises(files_api.FilesApiError):
        files_api.validate_upload("user_data", "x" * 513 + ".png", PNG)


def test_expiry_validation():
    assert files_api.validate_expiry(None) is None
    assert files_api.validate_expiry(0) is None
    assert files_api.validate_expiry("3600") == 3600
    assert files_api.validate_expiry(2592000) == 2592000
    with pytest.raises(files_api.FilesApiError):
        files_api.validate_expiry(10)
    with pytest.raises(files_api.FilesApiError):
        files_api.validate_expiry(2592001)


def test_upload_multipart_order(monkeypatch):
    captured = {}

    def fake_request(method, path, *, body=None, headers=None, api_key=None, base_url=None, timeout=30):
        captured.update(method=method, path=path, body=body, headers=headers)
        return _file_obj()

    monkeypatch.setattr(files_api, "request", fake_request)
    out = files_api.upload_file("test.png", PNG, "user_data", expires_seconds=86400, api_key="k", base_url="https://x")
    assert out["reused"] is False
    assert out["kind"] == "image"
    body = captured["body"]
    purpose_at = body.index(b'name="purpose"')
    anchor_at = body.index(b'name="expires_after[anchor]"')
    seconds_at = body.index(b'name="expires_after[seconds]"')
    file_at = body.index(b'name="file"')
    assert purpose_at < anchor_at < seconds_at < file_at
    assert b"created_at" in body
    assert b"86400" in body
    assert captured["path"] == "/files"


def test_upload_reuses_identical_content(monkeypatch):
    calls = []

    def fake_request(*a, **kw):
        calls.append(1)
        return _file_obj()

    monkeypatch.setattr(files_api, "request", fake_request)
    first = files_api.upload_file("a.png", PNG, "user_data", api_key="k", base_url="https://x")
    second = files_api.upload_file("b.png", PNG, "user_data", api_key="k", base_url="https://x")
    assert first["reused"] is False
    assert second["reused"] is True
    assert len(calls) == 1
    # a different purpose is a different cache entry
    files_api.upload_file("a.pdf", PDF, "text_recognition", api_key="k", base_url="https://x")
    assert len(calls) == 2


def test_upload_does_not_reuse_expired(monkeypatch):
    calls = []

    def fake_request(*a, **kw):
        calls.append(1)
        return _file_obj(expires_at=1)

    monkeypatch.setattr(files_api, "request", fake_request)
    files_api.upload_file("a.png", PNG, "user_data", api_key="k", base_url="https://x")
    files_api.upload_file("a.png", PNG, "user_data", api_key="k", base_url="https://x")
    assert len(calls) == 2


def test_reusable_respects_requested_lifetime():
    now = 1_000_000
    permanent = {"id": "file-api-p"}
    short = {"id": "file-api-s", "expires_at": now + 100}
    long = {"id": "file-api-l", "expires_at": now + 100000}
    assert files_api._reusable(permanent, 0, now) is True
    assert files_api._reusable(short, 0, now) is False
    assert files_api._reusable(short, 1000, now) is False
    assert files_api._reusable(long, 5000, now) is True
    assert files_api._reusable(short, 10, now) is True


def test_list_files_query(monkeypatch):
    captured = {}

    def fake_request(method, path, **kw):
        captured.update(method=method, path=path)
        return {"object": "list", "data": [_file_obj()], "first_id": "a", "last_id": "a", "has_more": False}

    monkeypatch.setattr(files_api, "request", fake_request)
    out = files_api.list_files(limit=50, after="file-api-a", order="desc", purpose="user_data", api_key="k", base_url="https://x")
    assert captured["method"] == "GET"
    assert "limit=50" in captured["path"]
    assert "after=file-api-a" in captured["path"]
    assert "order=desc" in captured["path"]
    assert "purpose=user_data" in captured["path"]
    assert out["data"][0]["id"] == "file-api-test"


def test_list_files_validates():
    with pytest.raises(files_api.FilesApiError):
        files_api.list_files(limit=0)
    with pytest.raises(files_api.FilesApiError):
        files_api.list_files(limit=1001)
    with pytest.raises(files_api.FilesApiError):
        files_api.list_files(order="sideways")


def test_retrieve_and_delete_paths(monkeypatch):
    seen = []

    def fake_request(method, path, **kw):
        seen.append((method, path))
        return _file_obj()

    monkeypatch.setattr(files_api, "request", fake_request)
    files_api.retrieve_file("file-api-abc", api_key="k", base_url="https://x")
    files_api.delete_file("file-api-abc", api_key="k", base_url="https://x")
    assert seen == [("GET", "/files/file-api-abc"), ("DELETE", "/files/file-api-abc")]
    with pytest.raises(files_api.FilesApiError):
        files_api.delete_file("", api_key="k", base_url="https://x")


def test_http_error_is_user_facing(monkeypatch):
    body = json.dumps({"error": {"message": "file too large", "type": "invalid_request"}}).encode()

    def fake_urlopen(req, timeout=0):
        raise urllib.error.HTTPError(req.full_url, 413, "Payload Too Large", {}, io.BytesIO(body))

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)
    with pytest.raises(files_api.FilesApiError) as e:
        files_api.list_files(api_key="k", base_url="https://x")
    assert e.value.status == 413
    assert "file too large" in str(e.value)


def test_missing_key(monkeypatch):
    # An empty key with no config fallback is a validation error, not a network call.
    import config
    monkeypatch.setattr(config, "DEEPSEEK_API_KEY", "")
    monkeypatch.setattr(config, "BACKENDS", {"deepseek": {"api_key": "", "base_url": "https://x"}})
    with pytest.raises(files_api.FilesApiError) as e:
        files_api._credentials("", "")
    assert "not set" in str(e.value)
