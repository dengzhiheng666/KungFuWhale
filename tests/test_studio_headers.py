"""Studio sidebar headers show their titles without repeating the workspace folder name."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_studio_headers_do_not_render_workspace_subtitles():
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    studio = (ROOT / "studio.js").read_text(encoding="utf-8")
    studio_css = (ROOT / "studio.css").read_text(encoding="utf-8")

    assert 'id="explorerPath"' not in index
    assert "workspace-subtitle" not in index
    assert "explorerPathEl" not in index
    assert "explorerFolderLabel" not in index
    assert 'id="studioWorkspaceLabel"' not in studio
    assert ".studio-brand-copy span" not in studio_css

    # Only the headline presentation changes: path fields, footer and state tracking remain.
    assert 'id="folderPath"' in index
    assert "function setExplorerPath(text)" in index
    assert 'lastExplorerPath = text || "";' in index
    assert "setExplorerPath(data.path);" in index
    assert 'id="studioFolderText"' in studio
    assert "folderText.textContent = runtime.folder" in studio
    assert 'data-i18n="rail.explorer">Coding Studio</b>' in index
    assert '<b>Data Studio</b></div>' in studio
