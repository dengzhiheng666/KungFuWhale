"""Regression guards for folding large visual-test screenshot galleries in chat."""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _html_and_script():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
    return html, scripts[-1]


def _between(text, start, end):
    i = text.index(start)
    j = text.index(end, i)
    return text[i:j]


def test_screenshot_fold_styles_and_bilingual_labels_exist():
    html, _script = _html_and_script()
    for token in (
        ".msg-test-shots-toggle {",
        ".msg-test-shots-toggle:hover .msg-test-shots-title",
        ".msg-test-shots-toggle:focus-visible",
        '.msg-test-shots-toggle[aria-expanded="true"] .msg-test-shots-chevron',
        ".msg-test-shots-toggle .msg-test-shots-title {",
        ".msg-test-shots-hint {",
        ".msg-test-shots-row[hidden] { display: none; }",
        "max-height: 420px; overflow-y: auto; overscroll-behavior: contain;",
        ".msg-test-shots.open .msg-test-shots-row { padding-right: 2px; }",
    ):
        assert token in html, token
    zh = html.split("const I18N_ZH = {", 1)[1]
    for key in ("shots.expand", "shots.collapse"):
        assert ('"%s": { en:' % key) in html, key
        assert ('"%s":' % key) in zh, key
    assert '"shots.expand": "展开查看"' in html
    assert '"shots.collapse": "收起"' in html


def test_galleries_of_three_or_more_fold_and_build_thumbnails_lazily():
    _html, script = _html_and_script()
    assert "const TEST_SHOTS_FOLD_AT = 3;" in script
    render = _between(script, "  function renderTestShots(container, shots, opts) {",
                      "  function openVisualTestWindow(data) {")
    assert "const fold = shots.length >= TEST_SHOTS_FOLD_AT && !(opts && opts.live);" in render
    assert "const titleText = label + \" · \" + shots.length" in render
    assert "const shotsOpen = wrap._shotsOpen === true;" in render
    assert "wrap._shotsOpen = open;" in render
    assert 'title.className = "msg-test-shots-toggle";' in render
    assert 'title.type = "button";' in render
    assert 'title.setAttribute("aria-controls", rowId);' in render
    assert 'rowId = "msg-test-shots-row-" + (++testShotsSeq);' in render
    assert 'title.querySelector(".msg-test-shots-title").textContent = titleText;' in render
    # Below the threshold (and during a live CUA run) the title and row stay a regular block.
    assert "if (!fold) {" in render
    assert "fillTestShotRow(row, shots);" in render
    # Folded galleries start lazy: no <img> exists in the DOM until the first expansion.
    assert "if (shotsOpen) fillTestShotRow(row, shots);" in render
    assert "if (open && !row.childElementCount) fillTestShotRow(row, shots);" in render
    assert "setTestShotsOpen(wrap, shotsOpen);" in render
    assert "setTestShotsOpen(wrap, open);" in render


def test_screenshot_fold_control_is_accessible_and_rebuilds_thumbnail_cards():
    _html, script = _html_and_script()
    set_open = _between(script, "  function setTestShotsOpen(group, open) {",
                        "  function fillTestShotRow(row, shots) {")
    assert "group.classList.toggle(\"open\", open);" in set_open
    assert "toggle.setAttribute(\"aria-expanded\", open ? \"true\" : \"false\");" in set_open
    assert "row.hidden = !open;" in set_open
    assert 'hint.textContent = t(open ? "shots.collapse" : "shots.expand");' in set_open
    fill = _between(script, "  function fillTestShotRow(row, shots) {",
                    "  function renderTestShots(container, shots, opts) {")
    assert "row.innerHTML = \"\";" in fill
    assert "img.src = testShotUrl(shot);" in fill
    assert 'img.alt = shot.caption || shot.name || "screenshot";' in fill
    assert "img.addEventListener(\"click\", () => openNbLightbox(img.src));" in fill
    assert "row.appendChild(card);" in fill


def test_live_cua_stays_expanded_until_settled_then_folds():
    _html, script = _html_and_script()
    live = _between(script, '      } else if (data.type === "cua_screenshot") {',
                    '      } else if (data.type === "visual_test_start") {')
    assert "renderTestShots(st.bubble, st.testShots, { title: st.testTitle, live: true });" in live
    assert script.count("{ title: st.testTitle, live: true }") == 1
    settled = _between(script, "    appendTtsButton(st.bubble, st.assistantMsg);",
                       "    collapseAllSteps(st);")
    assert "if (st.bubble && st.testShots && st.testShots.length) {" in settled
    assert "renderTestShots(st.bubble, st.testShots, { title: st.testTitle });" in settled
    # Static history re-renders with folding available, so reloads stay tidy.
    assert "renderTestShots(bubble, m.testShots, { title: m.testTitle });" in script
    # Images opened from the visual-test window are unaffected by the chat strip fold.
    assert "function visualTestScreenshot(data) {" in script
