# -*- coding: utf-8 -*-
"""HTTP-level tests for the DeepSeek Files API endpoints (upstream mocked)."""
import base64
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import server


def _serve():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    return httpd


def _call(base, path, method="GET", body=None):
    data = None
    headers = {}
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(base + path, data=data, headers=headers, method=method)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_files_list_endpoint(monkeypatch):
    seen = {}

    def fake_list(**kw):
        seen.update(kw)
        return {"object": "list", "data": [{"id": "file-api-a", "filename": "a.png"}],
                "first_id": "file-api-a", "last_id": "file-api-a", "has_more": False}

    monkeypatch.setattr(server.files_api, "list_files", fake_list)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        status, data = _call(base, "/api/deepseek/files/list?limit=25&order=desc")
        assert status == 200
        assert data["ok"] is True
        assert data["data"][0]["id"] == "file-api-a"
        assert seen["limit"] == "25"
        assert seen["order"] == "desc"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_upload_endpoint_forwards_purpose_and_expiry(monkeypatch):
    seen = {}

    def fake_upload(filename, data, purpose, expires_seconds=None, **kw):
        seen.update(filename=filename, size=len(data), purpose=purpose, expires=expires_seconds)
        return {"file": {"id": "file-api-up", "filename": filename}, "reused": True, "kind": "image"}

    monkeypatch.setattr(server.files_api, "upload_file", fake_upload)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        payload = {
            "filename": "a.png",
            "purpose": "user_data",
            "expires_seconds": 86400,
            "data_b64": base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"0" * 20).decode(),
        }
        status, data = _call(base, "/api/deepseek/files/upload", "POST", payload)
        assert status == 200
        assert data["ok"] is True
        assert data["reused"] is True
        assert seen["purpose"] == "user_data"
        assert seen["expires"] == 86400
        assert seen["filename"] == "a.png"
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_delete_endpoint_both_shapes(monkeypatch):
    deleted = []

    def fake_delete(file_id, **kw):
        deleted.append(file_id)
        return {"id": file_id, "deleted": True}

    monkeypatch.setattr(server.files_api, "delete_file", fake_delete)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        status, data = _call(base, "/api/deepseek/files/delete", "POST", {"id": "file-api-del"})
        assert status == 200 and data["ok"] is True
        status, data = _call(base, "/api/deepseek/files/file-api-del", "DELETE")
        assert status == 200 and data["ok"] is True
        assert deleted == ["file-api-del", "file-api-del"]
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_files_error_status(monkeypatch):
    def fake_list(**kw):
        raise server.files_api.FilesApiError(401, "bad key")

    monkeypatch.setattr(server.files_api, "list_files", fake_list)
    httpd = _serve()
    try:
        base = "http://127.0.0.1:%d" % httpd.server_address[1]
        try:
            _call(base, "/api/deepseek/files/list")
            assert False, "expected an error"
        except urllib.error.HTTPError as e:
            assert e.code == 401
            body = json.loads(e.read().decode("utf-8"))
            assert body["ok"] is False
            assert "bad key" in body["error"]
    finally:
        httpd.shutdown()
        httpd.server_close()
