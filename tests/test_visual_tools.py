# -*- coding: utf-8 -*-
"""Visual-test tool tests: URL policy, key parsing, discovery and (browser-gated) captures.

Tests that need a real Chrome/Edge call ``pytest.skip("no Chrome/Edge")`` when none is installed
instead of silently passing.
"""
import os
import time
from pathlib import Path

import pytest

from tools import browser_driver, visual_tools


def _browser_or_skip():
    browser = visual_tools._find_browser()
    if not browser:
        pytest.skip("no Chrome/Edge")
    return browser


# ----------------------------- capture / interact -----------------------------

def test_visual_test_web_screenshot(tmp_path):
    _browser_or_skip()
    page = tmp_path / "index.html"
    page.write_text("<!doctype html><html><body><h1>Hello visual test</h1></body></html>",
                    encoding="utf-8")
    events = []
    summary = visual_tools.run_visual_test(
        {"title": "Local HTML", "urls": [page.as_uri()], "wait_seconds": 1},
        str(tmp_path), events.append)
    shots = [e for e in events if e.get("type") == "visual_test_screenshot"]
    ends = [e for e in events if e.get("type") == "visual_test_end"]
    assert shots, summary
    assert shots[0]["width"] > 0 and shots[0]["height"] > 0
    assert Path(shots[0]["path"]).is_file()
    assert ends and "Visual test" in ends[0]["summary"]


def test_visual_test_finds_browser_soft():
    # Not every machine has a browser; the function must at least return a path or "".
    browser = visual_tools._find_browser()
    assert isinstance(browser, str)


_INTERACTIVE_PAGE = """<!doctype html><html><head><title>Demo</title><style>
body{margin:0;font-family:sans-serif} section{height:800px;padding:20px;background:#eef;border:1px solid #99a}
.menu{display:none} .menu.open{display:block}</style></head><body>
<nav><button id="m" aria-expanded="false" onclick="const x=document.querySelector('.menu');
x.classList.toggle('open');this.setAttribute('aria-expanded',x.classList.contains('open'))">Products</button>
<div class="menu">Item A</div>
<button onclick="document.getElementById('d').showModal()">Add item</button>
<button>Open settings</button>
<button onclick="document.title='deleted'">Delete all</button></nav>
<section>One</section><section>Two</section><section>Three</section>
<dialog id="d"><input id="name"><button onclick="this.closest('dialog').close()">Close</button></dialog>
<script>console.error("boom on load")</script></body></html>"""


def _run_interactive(tmp_path, monkeypatch, **extra):
    monkeypatch.setattr(visual_tools, "_describe", lambda folder, rel, context="": "")
    page = tmp_path / "index.html"
    page.write_text(_INTERACTIVE_PAGE, encoding="utf-8")
    events = []
    args = {"title": "Interactive", "url": page.as_uri(), "wait_seconds": 1}
    args.update(extra)
    summary = visual_tools.run_visual_test(args, str(tmp_path), events.append)
    end = [e for e in events if e.get("type") == "visual_test_end"][0]
    return summary, end


_SHADOW_PAGE = """<!doctype html><html><head><title>Shadow</title></head><body>
<div id="host"></div>
<script>
const root = document.getElementById('host').attachShadow({mode: 'open'});
root.innerHTML = '<button id="inner" onclick="document.title=\\'shadow-clicked\\'">Shadow action</button>';
</script></body></html>"""


def test_visual_test_finds_element_inside_open_shadow_root(tmp_path, monkeypatch):
    _browser_or_skip()
    monkeypatch.setattr(visual_tools, "_describe", lambda folder, rel, context="": "")
    page = tmp_path / "shadow.html"
    page.write_text(_SHADOW_PAGE, encoding="utf-8")
    events = []
    summary = visual_tools.run_visual_test({
        "title": "Shadow", "url": page.as_uri(), "wait_seconds": 1, "explore": False,
        "steps": [{"action": "click", "text": "Shadow action"}],
    }, str(tmp_path), events.append)
    assert "step 1: click 'Shadow action'" in summary
    assert "title changed to 'shadow-clicked'" in summary


def test_visual_test_scrolls_and_explores_menus_and_dialogs(tmp_path, monkeypatch):
    _browser_or_skip()
    summary, end = _run_interactive(tmp_path, monkeypatch)
    captions = [s["caption"] for s in end["screenshots"]]
    assert sum("scroll" in c for c in captions) >= 3, captions
    assert "click 'Products' → expanded 1 menu/section" in summary
    assert "click 'Add item' → opened 1 dialog/popup" in summary
    assert "Delete all" not in summary  # destructive controls are never auto-clicked
    assert any("Open settings" in w and "No visible change" in w for w in end["warnings"])
    assert any("boom on load" in e for e in end["errors"])
    assert "Performance:" in summary
    # shot.url is used by the UI as the <img> source; the tested page URL must not land there.
    assert all("url" not in s and s["page_url"] for s in end["screenshots"])


def test_visual_test_runs_agent_steps(tmp_path, monkeypatch):
    _browser_or_skip()
    summary, end = _run_interactive(tmp_path, monkeypatch, steps=[
        {"action": "click", "text": "Add item"},
        {"action": "type", "selector": "#name", "value": "Widget"},
        {"action": "press", "key": "Escape"},
        {"action": "click", "text": "Missing button"},
        {"action": "goto", "url": "javascript:alert(1)"},
    ])
    assert "step 1: click 'Add item' → opened 1 dialog/popup" in summary
    assert "step 2: type #name = 'Widget' → form values changed" in summary
    assert "step 3: press Escape → closed 1 dialog/popup" in summary
    assert any("step 4" in e and "Missing button" in e for e in end["errors"])
    assert any("step 5" in e and "Unsupported URL scheme" in e for e in end["errors"])
    assert not any("click 'Products'" in s["caption"] for s in end["screenshots"])  # explore off with steps


def test_run_visual_test_closes_driver_and_keeps_evidence_on_loop_error(tmp_path, monkeypatch):
    """A raising run_page must still close the driver and keep shots/errors/warnings."""
    _browser_or_skip()
    page = tmp_path / "index.html"
    page.write_text("<!doctype html><title>Loop</title><h1>loop</h1>", encoding="utf-8")
    real_open = browser_driver.open_driver
    driver_holder = {}

    def wrapped_open(*args, **kwargs):
        driver, notes = real_open(*args, **kwargs)
        driver_holder["driver"] = driver
        real_close = driver.close

        def failing_close():
            real_close()
            raise RuntimeError("close failed")

        driver.close = failing_close
        return driver, notes

    def fake_run_page(self, idx, url, steps, explore):
        self.errors.append("loop evidence error")
        self.warnings.append("loop evidence warning")
        self.pages.append({"url": url, "label": "loop", "base": "loop", "timing": {},
                           "scroll": [], "interactions": [], "issues": [], "notes": [],
                           "live": False, "shots": 0})
        raise RuntimeError("loop exploded")

    monkeypatch.setattr(visual_tools.browser_driver, "open_driver", wrapped_open)
    monkeypatch.setattr(visual_tools._WebRun, "run_page", fake_run_page)
    events = []
    visual_tools.run_visual_test({"title": "Loop", "url": page.as_uri()},
                                 str(tmp_path), events.append)
    end = [e for e in events if e.get("type") == "visual_test_end"][0]
    assert "driver" in driver_holder
    assert any("loop evidence error" in e for e in end["errors"])
    assert any("Visual test error: loop exploded" in e for e in end["errors"])
    assert "loop evidence warning" in end["warnings"]
    assert any("Closing the browser session failed" in w for w in end["warnings"])
    assert browser_driver.live_driver_count() == 0


# ----------------------------- A: discovery safety -----------------------------

_DISCOVERY_PAGE = """<!doctype html><html><head><title>Controls</title></head><body>
<button aria-expanded="false" onclick="void 0">Products</button>
<button onclick="void 0">Add item</button>
<button>Publish</button>
<button>Next</button>
<button>Continue</button>
<button>L\u00f6schen</button>
<button>Delete all</button>
<button aria-expanded="false">Delete settings</button>
<button disabled>Settings</button>
<form onsubmit="return false"><button aria-haspopup="true">Form menu</button>
<button>Open menu</button></form>
</body></html>"""


def test_discovery_only_opening_controls(tmp_path):
    """Only disclosure widgets and hint-labelled controls are auto-explorable, never Publish etc."""
    browser = _browser_or_skip()
    page = tmp_path / "controls.html"
    page.write_text(_DISCOVERY_PAGE, encoding="utf-8")
    driver, notes = browser_driver.open_driver(browser)
    if driver is None:
        pytest.skip("no Chrome/Edge")
    try:
        driver.goto(page.as_uri())
        found = driver.evaluate(visual_tools._DISCOVER_JS % 20) or []
    finally:
        driver.close()
    labels = [c["label"] for c in found]
    assert labels == ["Products", "Add item"], (labels, notes)
    for forbidden in ("Publish", "Next", "Continue", "L\u00f6schen", "Delete all",
                      "Delete settings", "Settings", "Form menu", "Open menu"):
        assert forbidden not in labels


@pytest.mark.parametrize("label", ["Menu", "More", "Settings", "Open settings", "Add item",
                                   "View details", "Profile", "Tabs", "\u2630", "\u22ee",
                                   "+ New", "\u65b0\u5efa", "\u66f4\u591a"])
def test_is_opening_label_true(label):
    assert visual_tools._is_opening_label(label)


@pytest.mark.parametrize("label", ["Publish", "Next", "Continue", "L\u00f6schen", "Delete all",
                                   "Address", "Run migration", "Products", ""])
def test_is_opening_label_false(label):
    assert not visual_tools._is_opening_label(label)


@pytest.mark.parametrize("label", ["Delete all", "Publish", "Run migration", "Deploy now",
                                   "Migrate", "Upgrade", "Install", "Archive", "Approve",
                                   "Reject", "Confirm", "Apply", "Checkout", "Order", "Book",
                                   "Reserve", "Execute", "L\u00f6schen"])
def test_is_danger_label_true(label):
    assert visual_tools._is_danger_label(label)


@pytest.mark.parametrize("label", ["Products", "Add item", "Open settings", "Settings", "Menu"])
def test_is_danger_label_false(label):
    assert not visual_tools._is_danger_label(label)


# ----------------------------- B: URL policy -----------------------------

@pytest.mark.parametrize("url", ["http://example.com/x", "https://staging.example.test/a?b=1",
                                 "http://127.0.0.1:8000/", "https://localhost:3000"])
def test_validate_url_allows_http_and_https(tmp_path, url):
    normalised, error = visual_tools._validate_url(url, str(tmp_path))
    assert error == "" and normalised == url


def test_validate_url_allows_about_blank(tmp_path):
    normalised, error = visual_tools._validate_url("about:blank", str(tmp_path))
    assert error == "" and normalised == "about:blank"


@pytest.mark.parametrize("url", [
    "javascript:alert(1)",
    "data:text/html,<h1>secret</h1>",
    "chrome://settings",
    "edge://settings",
    "about:config",
    "view-source:http://example.com/",
    "ftp://example.com/file",
    "mailto:someone@example.com",
    "blob:https://example.com/uuid",
])
def test_validate_url_rejects_unsafe_schemes(tmp_path, url):
    normalised, error = visual_tools._validate_url(url, str(tmp_path))
    assert normalised == ""
    assert "Unsupported URL scheme" in error


def test_validate_url_file_inside_and_outside_folder(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    inside = work / "index.html"
    inside.write_text("<!doctype html>", encoding="utf-8")
    outside = tmp_path / "id_rsa"
    outside.write_text("secret", encoding="utf-8")

    normalised, error = visual_tools._validate_url(inside.as_uri(), str(work))
    assert error == "" and normalised == inside.resolve().as_uri()

    normalised, error = visual_tools._validate_url(outside.as_uri(), str(work))
    assert normalised == ""
    assert "Local file URLs are limited to the working folder" in error


def test_validate_url_bare_local_path(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    page = work / "index.html"
    page.write_text("<!doctype html>", encoding="utf-8")

    normalised, error = visual_tools._validate_url(str(page), str(work))
    assert error == "" and normalised == page.resolve().as_uri()

    # An existing file without a scheme is a local file, not "http://C:\...".
    normalised, error = visual_tools._validate_url("index.html", str(work))
    assert error == "" and normalised == page.resolve().as_uri()


@pytest.mark.skipif(os.name != "nt", reason="Windows drive paths only")
def test_validate_url_bare_windows_path_outside_folder(tmp_path):
    normalised, error = visual_tools._validate_url(r"C:\proj\index.html", str(tmp_path))
    assert normalised == ""
    assert "working folder" in error


def test_validate_url_relative_goto_step(tmp_path):
    work = tmp_path / "work"
    (work / "sub").mkdir(parents=True)
    base = (work / "sub" / "index.html")
    base.write_text("<!doctype html>", encoding="utf-8")
    inside = (work / "sub" / "other.html").as_uri()

    normalised, error = visual_tools._validate_url("other.html", str(work), base_url=base.as_uri())
    assert error == "" and normalised == inside

    normalised, error = visual_tools._validate_url("../x", str(work),
                                                  base_url="http://example.com/a/b")
    assert error == "" and normalised == "http://example.com/x"

    outside = tmp_path / "secret.html"
    outside.write_text("secret", encoding="utf-8")
    normalised, error = visual_tools._validate_url("../../secret.html", str(work),
                                                  base_url=base.as_uri())
    assert normalised == ""
    assert "Local file URLs are limited to the working folder" in error


def test_validate_url_host_port_without_scheme(tmp_path):
    normalised, error = visual_tools._validate_url("localhost:8000/app", str(tmp_path))
    assert error == "" and normalised == "http://localhost:8000/app"


def test_run_visual_test_rejects_file_outside_folder(tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    outside = tmp_path / "secret.html"
    outside.write_text("<h1>do not capture</h1>", encoding="utf-8")
    events = []
    summary = visual_tools.run_visual_test(
        {"title": "Outside", "urls": [outside.as_uri()]}, str(work), events.append)
    end = [e for e in events if e.get("type") == "visual_test_end"][0]
    assert any("Local file URLs are limited to the working folder" in e for e in end["errors"])
    assert not [e for e in events if e.get("type") == "visual_test_screenshot"]
    assert "Problems to fix" in summary


def test_steps_without_url_reports_error(tmp_path):
    events = []
    visual_tools.run_visual_test(
        {"title": "No URL", "steps": [{"action": "press", "key": "Escape"}]},
        str(tmp_path), events.append)
    end = [e for e in events if e.get("type") == "visual_test_end"][0]
    assert any("Steps were provided but no URL" in e for e in end["errors"])


# ----------------------------- E: change signals -----------------------------

_STATE = {"href": "http://x/", "dialogs": 0, "expanded": 0, "open": 0, "title": "t",
          "text": 100, "form": 0, "scrollY": 0}


def test_describe_change_live_mode_ignores_text_and_mutations():
    before = dict(_STATE)
    after = dict(_STATE, text=140)
    assert visual_tools._describe_change(before, after, 25) != ""
    assert visual_tools._describe_change(before, after, 25, structural_only=True) == ""

    after_dialog = dict(_STATE, dialogs=1, text=140)
    described = visual_tools._describe_change(before, after_dialog, 25, structural_only=True)
    assert "opened 1 dialog/popup" in described


_LIVE_PAGE = """<!doctype html><html><head><title>Live</title></head><body>
<span id="t"></span>
<button>Open settings</button>
<script>let i = 0; setInterval(() => {
  // Constant-length text: only a content fingerprint can detect that the page is live.
  document.getElementById('t').textContent = ('tick-' + (i++ % 50)).padEnd(10, '-');
}, 50);</script></body></html>"""


def test_live_page_reports_no_reliable_change_signal(tmp_path, monkeypatch):
    """A ticking clock must not make a no-op click look successful (or trigger false warnings)."""
    _browser_or_skip()
    monkeypatch.setattr(visual_tools, "_describe", lambda folder, rel, context="": "")
    page = tmp_path / "live.html"
    page.write_text(_LIVE_PAGE, encoding="utf-8")
    events = []
    visual_tools.run_visual_test(
        {"title": "Live", "url": page.as_uri(), "wait_seconds": 1,
         "steps": [{"action": "click", "text": "Open settings"}]},
        str(tmp_path), events.append)
    end = [e for e in events if e.get("type") == "visual_test_end"][0]
    assert "no reliable change signal (page updates continuously)" in end["summary"]
    assert not any("Slow UI response" in w for w in end["warnings"])
    assert not any("No visible change after" in w for w in end["warnings"])


def test_page_reports_without_timing_does_not_claim_no_errors(tmp_path):
    class _Driver:
        def drain_issues(self):
            return []

    run = visual_tools._WebRun(_Driver(), str(tmp_path), tmp_path, lambda event: None, 1, 5, 5)
    run.pages.append({"url": "http://x/", "label": "x", "timing": {}, "scroll": [],
                      "interactions": [], "issues": [], "notes": [], "shots": 0})
    lines = run.page_reports()
    text = "\n".join(lines)
    assert "Page did not finish loading" in text
    assert "No console errors or failed requests." not in text


# ----------------------------- F: key combinations -----------------------------

def test_parse_key_combinations():
    modifiers, names, spec = browser_driver._parse_key("Ctrl+Enter")
    assert modifiers == 2 and names == ["Control"] and spec[4] == "Enter"

    modifiers, names, spec = browser_driver._parse_key("Control+Enter")
    assert modifiers == 2 and names == ["Control"] and spec[4] == "Enter"

    modifiers, names, spec = browser_driver._parse_key("Shift+Tab")
    assert modifiers == 8 and names == ["Shift"] and spec[4] == "Tab"

    modifiers, names, spec = browser_driver._parse_key("Ctrl+Shift+K")
    assert modifiers == 10 and names == ["Control", "Shift"] and spec[4] == "K"

    modifiers, names, spec = browser_driver._parse_key("Meta+K")
    assert modifiers == 4 and names == ["Meta"] and spec[4] == "K"

    modifiers, names, spec = browser_driver._parse_key("Escape")
    assert modifiers == 0 and names == [] and spec[4] == "Escape"

    modifiers, names, spec = browser_driver._parse_key("k")
    assert modifiers == 0 and names == [] and spec[4] == "k"

    for bad in ("", "Control", "Hyper+K"):
        with pytest.raises(ValueError):
            browser_driver._parse_key(bad)


def test_cdp_press_sets_modifier_bitmask(monkeypatch):
    driver = browser_driver.CdpDriver.__new__(browser_driver.CdpDriver)
    calls = []

    def fake_call(method, params=None, timeout=30):
        calls.append((method, params))
        return {}

    monkeypatch.setattr(driver, "call", fake_call)
    driver.press("Ctrl+Enter")
    assert calls[0][0] == "Input.dispatchKeyEvent"
    assert calls[0][1]["modifiers"] == 2
    assert calls[0][1]["type"] == "rawKeyDown"
    assert calls[1][1]["modifiers"] == 2


# ----------------------------- D: clamps / cleanup / vision cap -----------------------------

def test_clamp_wait():
    assert visual_tools._clamp_wait(0.1) == 0.5
    assert visual_tools._clamp_wait(1000) == 60.0
    assert visual_tools._clamp_wait("2.5") == 2.5
    assert visual_tools._clamp_wait(None) == visual_tools.DEFAULT_WAIT
    assert visual_tools._clamp_wait("nonsense") == visual_tools.DEFAULT_WAIT


def test_clamp_max_scroll():
    assert visual_tools._clamp_max_scroll(0) == (visual_tools.MAX_SCROLL_SHOTS_CAP, True)
    assert visual_tools._clamp_max_scroll(7) == (7, False)
    assert visual_tools._clamp_max_scroll(None) == (
        visual_tools.DEFAULT_MAX_SCROLL_SHOTS, False)
    assert visual_tools._clamp_max_scroll("bad") == (
        visual_tools.DEFAULT_MAX_SCROLL_SHOTS, False)


def test_run_reports_unlimited_scroll_cap(tmp_path):
    events = []
    visual_tools.run_visual_test({"title": "Cap", "max_scroll_shots": 0},
                                 str(tmp_path), events.append)
    end = [e for e in events if e.get("type") == "visual_test_end"][0]
    assert any("absolute cap" in w for w in end["warnings"])


def test_select_vision_shots_keeps_changed_states():
    shots = [{"rel": "s%02d" % i} for i in range(25)]
    shots[22]["interaction"] = True
    selected, skipped = visual_tools._select_vision_shots(shots, 20)
    assert len(selected) == 20 and skipped == 5
    assert shots[22] in selected
    assert shots[0] in selected
    assert shots[24] not in selected


def test_live_driver_registry_cleanup():
    class _FakeDriver:
        def __init__(self):
            self.closed = 0

        def close(self):
            self.closed += 1

    driver = _FakeDriver()
    browser_driver._register_driver(driver)
    assert browser_driver.live_driver_count() >= 1
    browser_driver._cleanup_live_drivers()
    assert driver.closed == 1
    assert browser_driver.live_driver_count() == 0


def test_cleanup_stale_profiles(tmp_path):
    old = tmp_path / "kfw-visual-old"
    fresh = tmp_path / "kfw-visual-fresh"
    unrelated = tmp_path / "unrelated"
    for path in (old, fresh, unrelated):
        path.mkdir()
    old_time = time.time() - 25 * 3600
    os.utime(old, (old_time, old_time))
    removed = browser_driver._cleanup_stale_profiles(max_age_hours=24, temp_root=tmp_path)
    assert str(old) in removed
    assert not old.exists()
    assert fresh.exists() and unrelated.exists()
