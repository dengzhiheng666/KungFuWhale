"""Static wiring checks for the Coding Studio explorer right-click menu."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _main_script():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
    return html, scripts[-1]


def test_context_menu_markup_and_name_dialog_exist_once():
    html, _script = _main_script()
    for element_id in ("explorerContextMenu", "nameModal", "nameForm", "nameTitle", "nameMessage",
                       "nameInput", "nameError", "nameCancel", "nameOk"):
        assert html.count('id="%s"' % element_id) == 1, element_id
    assert 'role="menu"' in html and "explorer-menu-item" in html
    assert 'role="dialog"' in html and 'id="nameForm"' in html


def test_explorer_context_menu_has_all_agreed_actions():
    _html, script = _main_script()
    for token in (
        'explorerListEl.addEventListener("contextmenu"',
        "function openExplorerContextMenu(",
        'explorerContextMenu.addEventListener("keydown"',
        'document.addEventListener("pointerdown"',
        "explorerOperation(\"rename\"",
        "explorerOperation(\"create\"",
        "explorerOperation(\"delete\"",
        "explorerOperation(\"reveal\"",
        "function copyExplorerText(",
        't("explorer.copyPath")',
        't("explorer.copyRelativePath")',
        't("explorer.rename")',
        't("explorer.newFile")',
        't("explorer.newFolder")',
        't("explorer.delete")',
        't("explorer.refresh")',
        't(entry.isDir ? "explorer.revealFolder" : "explorer.revealFile")',
    ):
        assert token in script, token
    # Required actions are guarded by server mode and keep destructive actions red.
    assert "fsMode === \"server\" && !!serverPath" in script
    assert "{ danger: true }" in script
    assert 'askConfirm({\n      title: t("explorer.deleteTitle")' in script


def test_menu_uses_safe_text_rendering_and_server_boundary():
    _html, script = _main_script()
    # Entry names are inserted as text / attributes, never concatenated into HTML.
    assert "label.textContent = item.label;" in script
    assert "explorerContextMenu.setAttribute(\"aria-label\"" in script
    assert 'fetch("/api/files/op"' in script
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    assert 'self.path == "/api/files/op"' in server
    assert "def handle_file_operation(self)" in server
    assert "workspace_ops.perform_action(payload)" in server
    assert '"workspace_ops"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")


def test_explorer_i18n_keys_exist_in_both_languages():
    html, script = _main_script()
    base = set(re.findall(r'"(explorer\.[A-Za-z0-9_.]+)"\s*:\s*\{\s*en:', html))
    zh_block = html.split("const I18N_ZH = {", 1)[1].split("};", 1)[0]
    zh = set(re.findall(r'"(explorer\.[A-Za-z0-9_.]+)"\s*:', zh_block))
    assert base == zh
    used = set(re.findall(r'(?:t|replace)\(\s*"(explorer\.[A-Za-z0-9_.]+)"', script))
    assert not (used - base)
