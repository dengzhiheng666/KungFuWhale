# -*- coding: utf-8 -*-
"""Visual-test tool tests: capture a local HTML file when a browser is available."""
from pathlib import Path

from tools import visual_tools


def test_visual_test_web_screenshot(tmp_path):
    browser = visual_tools._find_browser()
    if not browser:
        return  # no Chrome/Edge in this environment: nothing to assert
    page = tmp_path / "index.html"
    page.write_text("<!doctype html><html><body><h1>Hello visual test</h1></body></html>",
                    encoding="utf-8")
    url = "file:///" + str(page).replace("\\", "/")
    events = []
    summary = visual_tools.run_visual_test(
        {"title": "Local HTML", "urls": [url], "wait_seconds": 1},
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
