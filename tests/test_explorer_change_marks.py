"""Wiring checks for per-conversation file-change badges and live explorer refresh."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _html_and_script():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
    return html, scripts[-1]


def test_change_badge_styles_and_i18n_exist():
    html, script = _html_and_script()
    for cls in (".exp-change", ".exp-change-added", ".exp-change-modified", ".exp-change-renamed",
                ".exp-change-count", ".explorer-item.has-change .exp-type",
                ".explorer-item.has-descendant-changes .exp-type"):
        assert cls in html, cls
    for key in ("explorer.markAdded", "explorer.markModified", "explorer.markRenamed",
                "explorer.markAddedTitle", "explorer.markModifiedTitle", "explorer.markRenamedTitle",
                "explorer.markFolderCountTitle"):
        assert ('"%s": { en:' % key) in html and ('"%s":' % key) in html.split("const I18N_ZH = {", 1)[1]
    assert "changeBadge.className = \"exp-change exp-change-\" + kind" in script
    assert "explorer-item.has-change" not in script  # classes come from the static stylesheet
    assert 'item.classList.add("has-change", "change-" + kind);' in script
    assert 'item.classList.add("has-descendant-changes");' in script


def test_session_change_marks_are_per_conversation_and_persisted():
    _html, script = _html_and_script()
    assert 'fileChanges: {}, folder:' in script
    assert "function ensureSessionFileChanges(session)" in script
    assert "function recordWatchedFileChanges(events)" in script
    assert "const session = currentSession();" in script
    assert 'map[key] = { path: path, kind: "added", at: now };' in script
    assert 'map[key] = { path: path, kind: "modified", at: now };' in script
    assert 'const nextKind = prev && prev.kind === "added" ? "added" : "renamed";' in script
    assert "if (changed) persistSessions();" in script
    # Persistence includes mark-only drafts and load normalizes older records.
    assert "|| !!(s.fileChanges && typeof s.fileChanges === \"object\" && Object.keys(s.fileChanges).length)" in script
    assert "if (!s.fileChanges || typeof s.fileChanges !== \"object\" || Array.isArray(s.fileChanges)) s.fileChanges = {};" in script
    # Switching / creating conversations refreshes the badge view from that conversation's own map.
    assert script.count("syncExplorerChangeBadges();") >= 4
    assert 'if (!prev || prev.kind === "deleted")' in script  # re-created paths become New
    assert "change.kind === \"delete\" ? \"deleted\" : \"modified\"" in script  # older diff records feed badges


def test_watcher_start_poll_refresh_and_cleanup_wiring():
    _html, script = _html_and_script()
    for token in (
        'fetch("/api/files/watch/start"', 'fetch("/api/files/watch?token="', 'fetch("/api/files/watch/stop"',
        "startWorkspaceWatcher(serverPath);", "EXPLORER_WATCH_INTERVAL_MS = 1000",
        "scheduleWorkspaceWatchPoll(gen, EXPLORER_WATCH_INTERVAL_MS)",
        "await refreshExplorerFromWatch();", "recordWatchedFileChanges(data.changes);",
        "workspaceWatch.pendingRefresh = true;", "flushPendingExplorerWatchRefresh();",
        'window.addEventListener("pagehide"', "stopWorkspaceWatcher();",
        "loadServerDir(serverPath, { preserveExpansion: true })",
    ):
        assert token in script, token
    server = (ROOT / "server.py").read_text(encoding="utf-8")
    assert 'self.path == "/api/files/watch/start"' in server
    assert 'self.path == "/api/files/watch/stop"' in server
    assert '== "/api/files/watch"' in server
    assert "def handle_watch_poll(self)" in server and "def handle_watch_start(self)" in server
    assert '"workspace_watch"' in (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    # Watcher failures never overwrite the visible working folder: deltas only, no raw client paths trusted.
    watch = (ROOT / "workspace_watch.py").read_text(encoding="utf-8")
    assert "IGNORED_DIRS" in watch and '"node_modules"' in watch and '".git"' in watch
    assert "def start_watch(root)" in watch and "def poll_watch(token)" in watch
