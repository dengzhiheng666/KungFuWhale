# -*- coding: utf-8 -*-
"""Regression guards for clickable folder paths in chat answers."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _html_and_script():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
    return html, scripts[-1]


def _between(text, start, end):
    i = text.index(start)
    j = text.index(end, i)
    return text[i:j]


def test_folder_link_styles_and_bilingual_labels_exist():
    html, _script = _html_and_script()
    for token in (
        ".md .md-folder-link {",
        ".md .md-folder-link:focus-visible",
        ".md .md-folder-icon {",
        ".md .md-folder-lead { white-space: nowrap; }",
        'id="icon-folder"',
        '"file.openFolder": { en: "Open folder in Explorer" }',
        '"file.openFolder": "在资源管理器中打开文件夹"',
        '"file.openFolderNoRoot": { en: "Choose a working folder before opening relative folder paths." }',
        '"file.openFolderNoRoot": "请先选择工作文件夹，再打开相对文件夹路径。"',
    ):
        assert token in html, token


def test_folder_path_detection_distinguishes_directories_from_files_and_prose():
    _html, script = _html_and_script()
    source = _between(script, "  const FILE_EXT_RE = ", "  function resolveAgentPath(rel) {")
    node = shutil.which("node")
    if not node:
        pytest.skip("node is not available")
    cases = [
        ["video/deliverables/", None, True],
        ["./video/deliverables/", None, True],
        ["../shared/", None, True],
        ["D:/汉字/中/video/deliverables/", None, True],
        ["D:/汉字/中/video/deliverables", None, True],
        ["D:\\汉字\\中\\video\\deliverables\\", None, True],
        ["\\\\server\\share\\deliverables\\", None, True],
        ["视频/成片/", None, True],
        ["build\\release\\", None, True],
        ["folder with spaces/", {"allowSpaces": True}, True],
        ["folder with spaces/", None, False],
        ["video/research/claims.csv", {"allowSpaces": True}, False],
        ["C:\\Users\\zhihe\\KFW\\index.html", {"allowSpaces": True}, False],
        ["README.md", {"allowSpaces": True}, False],
        ["C:\\work\\Makefile", {"allowSpaces": True}, False],
        ["https://example.com/", {"allowSpaces": True}, False],
        ["www.example.com/docs/", {"allowSpaces": True}, False],
        ["and/or", {"allowSpaces": True}, False],
        ["1/2", {"allowSpaces": True}, False],
        ["2026/12/21", {"allowSpaces": True}, False],
        ["/", {"allowSpaces": True}, False],
        ["./", {"allowSpaces": True}, False],
        ["../", {"allowSpaces": True}, False],
        ["bad:name/folder/", {"allowSpaces": True}, False],
        ["bad?name/folder/", {"allowSpaces": True}, False],
        ["", {"allowSpaces": True}, False],
    ]
    program = "\n".join((
        "const source = " + json.dumps(source) + ";",
        "const api = new Function(source + '; return { looksLikeFolderPath, looksLikeFilePath, folderLinkLead };')();",
        "const cases = " + json.dumps(cases) + ";",
        "const out = cases.map(c => api.looksLikeFolderPath(c[0], c[1] || undefined));",
        "const leads = Object.fromEntries(['video/deliverables/', 'C:/Users/zhihe/KFW/docs/', './video/script/', 'folder with spaces/'].map(s => [s, api.folderLinkLead(s)]));",
        "if (!api.looksLikeFilePath('video/research/claims.csv', { allowSpaces: true })) throw new Error('file detection regressed');",
        "process.stdout.write(JSON.stringify({ results: out, leads }));",
    ))
    result = subprocess.run([node, "-e", program], capture_output=True, text=True, check=True, timeout=20)
    payload = json.loads(result.stdout)
    assert payload["results"] == [case[2] for case in cases]
    assert payload["leads"] == {
        "video/deliverables/": "video/",
        "C:/Users/zhihe/KFW/docs/": "C:/Users/",
        "./video/script/": "./video/",
        "folder with spaces/": "folder with spaces/",
    }


def test_chat_renderer_wires_folder_links_to_the_safe_reveal_endpoint():
    _html, script = _html_and_script()
    linkify = _between(script, "  function linkifyFilePaths(root) {", "  // CDN scripts may load")
    assert "linkifyCodeFilePaths(root);" in linkify
    assert "linkifyCodeFolderPaths(root);" in linkify
    assert "linkifyPlainFilePaths(root);" in linkify
    assert "linkifyPlainFolderPaths(root);" in linkify
    # Files win when a text token could be mistaken for a folder (e.g. an extensionless file
    # followed by a slash inside a longer sentence); folder passes only look at what remains.
    assert linkify.index("linkifyCodeFilePaths(root)") < linkify.index("linkifyCodeFolderPaths(root)")
    assert linkify.index("linkifyPlainFilePaths(root)") < linkify.index("linkifyPlainFolderPaths(root)")

    code_folder = _between(script, "  function linkifyCodeFolderPaths(root) {", "  // Link bare paths in prose/table cells.")
    assert "looksLikeFolderPath(text, { allowSpaces: true })" in code_folder
    assert "code.replaceWith(makeFolderLink(text));" in code_folder

    plain_folder = _between(script, "  function linkifyPlainFolderPaths(root) {", "  function linkifyFilePaths(root) {")
    assert 'parent.closest("a, code, pre, .code-block, .math, .media-card, .msg-tts-row")' in plain_folder
    assert "looksLikeFolderPath(raw)" in plain_folder
    assert "frag.appendChild(makeFolderLink(raw));" in plain_folder

    maker = _between(script, "  function makeFolderLink(text) {", "  function linkifyCodeFilePaths(root) {")
    assert 'a.className = "md-file-link md-folder-link";' in maker
    assert "a.dataset.folderPath = text;" in maker
    assert 'a.setAttribute("role", "button");' in maker
    assert 't("file.openFolder") + ": " + text' in maker
    assert 'use.setAttribute("href", "#icon-folder");' in maker
    assert 'lead.className = "md-folder-lead";' in maker
    assert "const leadText = folderLinkLead(text);" in maker
    assert 'a.dataset.opening = "1";' in maker
    assert "openFolderInExplorer(a.dataset.folderPath)" in maker
    assert 'ev.key === " "' in maker

    opener = _between(script, "  async function openFolderInExplorer(rel) {", "  function makeFolderLink(text) {")
    assert "const root = currentAgentFolder();" in opener
    assert 't("file.openFolderNoRoot")' in opener
    assert "const full = resolveAgentPath(clean);" in opener
    assert 'explorerOperation("reveal", { path: full }, root)' in opener
    assert "showToast(explorerErrorMessage(err), \"error\", 6000);" in opener

    request = _between(script, "  async function explorerOperation(action, fields, root) {", "  async function reloadExplorerAfterOperation() {")
    assert 'fetch("/api/files/op"' in request
    assert "root: root == null ? serverPath : root" in request


def test_existing_file_links_keep_opening_in_the_editor():
    _html, script = _html_and_script()
    assert 'a.className = "md-file-link";' in script
    assert 'a.title = t("file.openInEditor") + ": " + text;' in script
    assert "openFilePathInEditor(a.dataset.filePath);" in script
