# -*- coding: utf-8 -*-
"""Coding Studio HTML preview: isolated browser origin, safe paths, save-first wiring."""
import json
import threading
import urllib.error
import urllib.parse
import urllib.request
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

import html_preview
import server

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(autouse=True)
def _clean_preview_origin():
    html_preview.clear_previews()
    html_preview.stop_preview_server()
    yield
    html_preview.stop_preview_server()
    html_preview.clear_previews()


def _serve_main():
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


def _request_json(url, body=None, headers=None):
    data = None
    request_headers = dict(headers or {})
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=request_headers)
    with urllib.request.urlopen(req, timeout=10) as resp:
        return resp.status, json.loads(resp.read().decode("utf-8"))


def test_preview_origin_serves_html_and_relative_assets_without_exposing_traversal(tmp_path):
    workspace = tmp_path / "workspace"
    site = workspace / "site with space"
    (site / "styles").mkdir(parents=True)
    (site / "data").mkdir()
    (workspace / "secret.txt").write_text("TOP SECRET", encoding="utf-8")
    page = site / "页面.html"
    page.write_text(
        '<!doctype html><html><head><link rel="stylesheet" href="styles/site.css"></head>'
        '<body><h1>Hello preview</h1><script type="module" src="app.js"></script></body></html>',
        encoding="utf-8",
    )
    (site / "styles" / "site.css").write_text("h1 { color: rgb(1, 2, 3); }", encoding="utf-8")
    (site / "app.js").write_text("window.__previewLoaded = true;", encoding="utf-8")
    (site / "data" / "payload.json").write_text('{"ok": true}', encoding="utf-8")

    url = html_preview.create_preview_url(str(page), str(workspace))
    parts = urllib.parse.urlsplit(url)
    assert parts.hostname == "127.0.0.1"
    assert parts.port and parts.port != 1
    assert urllib.parse.unquote(parts.path).endswith("/site with space/页面.html")
    token = parts.path.split("/")[2]

    with urllib.request.urlopen(url, timeout=10) as resp:
        assert resp.status == 200
        assert resp.headers.get("Content-Type") == "text/html; charset=utf-8"
        assert resp.headers.get("Cache-Control") == "no-store"
        assert resp.headers.get("X-Content-Type-Options") == "nosniff"
        assert "Hello preview" in resp.read().decode("utf-8")

    css_url = urllib.parse.urljoin(url, "styles/site.css")
    with urllib.request.urlopen(css_url, timeout=10) as resp:
        assert resp.headers.get("Content-Type") == "text/css; charset=utf-8"
        assert "rgb(1, 2, 3)" in resp.read().decode("utf-8")

    js_url = urllib.parse.urljoin(url, "app.js")
    with urllib.request.urlopen(js_url, timeout=10) as resp:
        assert resp.headers.get("Content-Type") == "text/javascript; charset=utf-8"
        assert "__previewLoaded" in resp.read().decode("utf-8")

    json_url = urllib.parse.urljoin(url, "data/payload.json")
    with urllib.request.urlopen(json_url, timeout=10) as resp:
        assert resp.headers.get("Content-Type") == "application/json; charset=utf-8"
        assert json.loads(resp.read().decode("utf-8"))["ok"] is True

    # The preview origin has no KFW API routes, and traversal attempts cannot leave the root.
    preview_base = "%s://%s" % (parts.scheme, parts.netloc)
    with pytest.raises(urllib.error.HTTPError) as err:
        urllib.request.urlopen(preview_base + "/api/settings", timeout=10)
    assert err.value.code == 404
    for raw in ("../secret.txt", "%2e%2e/secret.txt", "..%2Fsecret.txt", "..%5Csecret.txt"):
        assert html_preview.resolve_asset(token, raw) is None
    for raw_path in (
        "/p/%s/..%%2Fsecret.txt" % token,
        "/p/%s/%%2e%%2e/secret.txt" % token,
        "/p/%s/..%%5Csecret.txt" % token,
    ):
        conn = HTTPConnection(parts.hostname, parts.port, timeout=10)
        try:
            conn.request("GET", raw_path)
            response = conn.getresponse()
            response.read()
            assert response.status == 404
        finally:
            conn.close()


def test_open_endpoint_registers_preview_and_uses_default_browser(tmp_path, monkeypatch):
    page = tmp_path / "index.html"
    page.write_text("<!doctype html><h1>Fresh saved content</h1>", encoding="utf-8")
    calls = []

    def fake_browser_open(url, new=0):
        calls.append((url, new))
        return True

    monkeypatch.setattr(html_preview.webbrowser, "open", fake_browser_open)
    httpd = _serve_main()
    try:
        app_port = httpd.server_address[1]
        base = "http://127.0.0.1:%d" % app_port
        status, data = _request_json(
            base + "/api/html-preview/open",
            {"path": str(page), "root": str(tmp_path)},
        )
        assert status == 200 and data["ok"] is True
        preview = urllib.parse.urlsplit(data["url"])
        assert preview.hostname == "127.0.0.1"
        assert preview.port != app_port
        assert calls == [(data["url"], 2)]
        with urllib.request.urlopen(data["url"], timeout=10) as resp:
            assert "Fresh saved content" in resp.read().decode("utf-8")
        # The isolated preview port exposes preview files only, never the application API.
        with pytest.raises(urllib.error.HTTPError) as err:
            urllib.request.urlopen(
                "http://127.0.0.1:%d/api/settings" % preview.port, timeout=10
            )
        assert err.value.code == 404
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_preview_rejects_non_html_missing_files_and_roots_outside_the_workspace(tmp_path):
    workspace = tmp_path / "workspace"
    outside = tmp_path / "outside"
    workspace.mkdir()
    outside.mkdir()
    page = outside / "page.html"
    page.write_text("<h1>outside</h1>", encoding="utf-8")
    text_file = workspace / "notes.txt"
    text_file.write_text("not html", encoding="utf-8")

    for path_value, root_value, status, code in (
        ("", "", 400, "missing_path"),
        (str(workspace / "missing.html"), "", 404, "file_not_found"),
        (str(text_file), "", 400, "not_html"),
        (str(page), str(workspace), 403, "outside_root"),
        (str(page), str(tmp_path / "missing-root"), 400, "invalid_root"),
    ):
        with pytest.raises(html_preview.PreviewError) as err:
            html_preview.create_preview_url(path_value, root_value)
        assert err.value.status == status
        assert err.value.code == code

    # Without a workspace root the HTML file's own directory is the bounded preview root.
    url = html_preview.create_preview_url(str(page), "")
    assert "/p/" in urllib.parse.urlsplit(url).path


def test_open_preview_reports_a_browser_launch_failure(tmp_path, monkeypatch):
    page = tmp_path / "index.html"
    page.write_text("<h1>Hello</h1>", encoding="utf-8")
    monkeypatch.setattr(html_preview.webbrowser, "open", lambda *args, **kwargs: False)
    with pytest.raises(html_preview.PreviewError) as err:
        html_preview.open_preview(str(page), str(tmp_path))
    assert err.value.status == 502
    assert err.value.code == "browser_open_failed"


def test_preview_token_store_is_bounded_and_reuses_an_entry():
    store = html_preview.PreviewStore(limit=2)
    root = Path.cwd()
    first = store.register(root, "first.html")
    second = store.register(root, "second.html")
    assert store.register(root, "first.html") == first
    third = store.register(root, "third.html")
    assert third not in (first, second)
    assert store.lookup(first) == root.resolve()
    assert store.lookup(second) is None
    assert store.lookup(third) == root.resolve()


def test_installer_payload_includes_the_preview_module():
    build = (ROOT / "installer" / "build.ps1").read_text(encoding="utf-8")
    assert "'html_preview.py'" in build


def test_coding_studio_frontend_saves_before_opening_html_in_default_browser():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    assert 'id="previewFrame"' not in html
    assert 'class="preview-iframe"' not in html
    assert "previewFrame" not in html
    assert "function isHtmlFile(name)" in html
    assert 'if (isMarkdownFile(f.name)) { showPreview(); return; }' in html
    assert 'if (isHtmlFile(f.name)) { await openHtmlInBrowser(); return; }' in html
    assert 'runBtn.title = (f && isHtmlFile(f.name)) ? t("editor.htmlPreviewTitle")' in html
    assert 'previewBody.innerHTML = renderMarkdown(f.content);' in html

    start = html.index("  async function openHtmlInBrowser() {")
    end = html.index("  async function runCurrentFile() {", start)
    handler = html[start:end]
    assert "await saveEditorFile()" in handler
    assert handler.index("await saveEditorFile()") < handler.index('fetch("/api/html-preview/open"')
    assert 'root: inWorkspace ? root : ""' in handler
    assert "htmlPreviewOpening" in handler

    for key, en, zh in (
        ("editor.htmlPreviewTitle", "Open in browser (Ctrl+Enter)", "在浏览器中打开 (Ctrl+Enter)"),
        ("editor.htmlPreviewOpened", "Opened in the default browser", "已在默认浏览器中打开"),
        (
            "editor.htmlPreviewSaveFailed",
            "Could not save the HTML file before opening the browser",
            "在浏览器中打开前保存 HTML 文件失败",
        ),
        (
            "editor.htmlPreviewFailed",
            "Could not open the HTML preview: {error}",
            "无法在浏览器中打开 HTML 预览：{error}",
        ),
    ):
        assert '"%s": { en: "%s" }' % (key, en) in html
        assert '"%s": "%s"' % (key, zh) in html
