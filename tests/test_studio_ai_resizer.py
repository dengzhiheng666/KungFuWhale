# -*- coding: utf-8 -*-
"""Data Agent panel width resizer: markup, clamping policy, persistence hooks."""
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def _studio():
    return (ROOT / "studio.js").read_text(encoding="utf-8")


def test_ai_resizer_markup_sits_between_views_and_agent_panel():
    js = _studio()
    assert 'class="studio-resizer studio-ai-resizer" id="studioAiResizer"' in js
    assert 'role="separator"' in js and 'aria-orientation="vertical"' in js
    assert 'aria-controls="studioAiPanel"' in js
    assert 'title="Resize Data Agent"' in js
    views = js.index('class="studio-views"')
    resizer = js.index('id="studioAiResizer"')
    agent = js.index("${aiPanelMarkup()}")
    assert views < resizer < agent
    assert "setupAIResizer();" in js


def test_ai_resizer_css_has_desktop_hit_area_mobile_boundary_and_presentation_hide():
    css = (ROOT / "studio.css").read_text(encoding="utf-8")
    assert ".studio-ai-resizer { z-index: 5; }" in css
    assert ".studio-ai-resizer:focus-visible" in css
    assert ".studio-main-body.ai-collapsed .studio-ai-resizer { display: none; }" in css
    assert "body.studio-ai-resizing" in css
    mobile = css[css.index("@media (max-width: 920px)"):]
    assert ".studio-ai-resizer {" in mobile
    assert "position: fixed" in mobile and "right: calc(var(--studio-ai-current-w, var(--studio-ai-w)) - 6px)" in mobile
    assert ".studio-shell.studio-presenting .studio-resizer" in css  # shared .studio-resizer class
    # Inline JS sizing must not be blocked by the old fixed min-width.
    ai_rule = css[css.index(".studio-ai {") : css.index(".studio-ai {") + 250]
    assert "min-width: 0" in ai_rule
    assert "min-width: 290px" not in ai_rule


def test_ai_width_clamping_matches_desktop_and_mobile_policy():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node.js is needed to execute the pure width-limit helper")
    js = _studio()
    match = re.search(r"  function aiPanelWidthLimits\(totalWidth, resizerWidth, viewportWidth\) \{.*?\n  \}", js, re.S)
    assert match
    script = "\n".join([
        match.group(0),
        "const out = {",
        "  desktop: aiPanelWidthLimits(988, 5, 1440),",
        "  wide: aiPanelWidthLimits(1800, 5, 1920),",
        "  tightDesktop: aiPanelWidthLimits(641, 5, 921),",
        "  mobile: aiPanelWidthLimits(383, 12, 427),",
        "  tinyMobile: aiPanelWidthLimits(250, 12, 320),",
        "  floor: aiPanelWidthLimits(150, 12, 300),",
        "};",
        "console.log(JSON.stringify(out));",
    ])
    import json
    raw = subprocess.run([node, "-e", script], capture_output=True, text=True, check=True,
                         encoding="utf-8").stdout
    got = json.loads(raw)
    assert got["desktop"] == {"min": 260, "max": 663}
    assert got["wide"] == {"min": 260, "max": 760}
    assert got["tightDesktop"] == {"min": 260, "max": 316}
    assert got["mobile"] == {"min": 260, "max": 367}
    assert got["tinyMobile"] == {"min": 234, "max": 234}
    assert got["floor"] == {"min": 200, "max": 200}


def test_ai_resizer_is_persistent_keyboard_accessible_and_double_click_resettable():
    js = _studio()
    assert 'const AI_WIDTH_KEY = "kf-studio-ai-width";' in js
    assert 'resizer.addEventListener("pointerdown"' in js
    assert 'resizer.setPointerCapture(e.pointerId)' in js
    assert 'resizer.addEventListener("keydown"' in js
    for key in ('e.key === "ArrowLeft"', 'e.key === "ArrowRight"', 'e.key === "Home"', 'e.key === "End"'):
        assert key in js
    assert 'resizer.addEventListener("dblclick"' in js
    assert "localStorage.removeItem(AI_WIDTH_KEY)" in js
    assert "localStorage.setItem(AI_WIDTH_KEY" in js
    assert 'resizer.setAttribute("aria-valuenow"' in js
    assert 'window.addEventListener("resize"' in js
    assert "startWidth + (startX - ev.clientX)" in js  # dragging left widens the right panel


def test_ai_resizer_label_is_translated_for_chinese():
    zh = (ROOT / "studio_zh.js").read_text(encoding="utf-8")
    assert '"Resize Data Agent": "调整数据智能体面板宽度"' in zh


def test_ai_drag_coalesces_pointer_moves_and_avoids_layout_reads_per_event():
    js = _studio()
    start = js.index("  function setupAIResizer() {")
    end = js.index("\n  function activateTab(", start)
    block = js[start:end]
    move_start = block.index("      const move = (ev) => {")
    move_end = block.index("\n      };", move_start)
    move = block[move_start:move_end]
    assert 'if (drag !== current || ev.pointerId !== current.pointerId) return;' in move
    assert "requestAnimationFrame(() => {" in move
    assert "const bounds = aiPanelBounds();" in block
    assert '.setProperty("--studio-ai-current-w"' in move
    assert "getBoundingClientRect" not in move
    assert "clampAIWidth" not in move
    assert "syncAIResizerUI" not in move
    assert "localStorage" not in move
    assert "const next = clamp(Math.round(startWidth + (startX - ev.clientX)), bounds.min, bounds.max);" in move
    finish_start = block.index("    const finishDrag = (ev) => {")
    finish_end = block.index("\n    };", finish_start)
    finish = block[finish_start:finish_end]
    assert "if (current.pendingWidth != null)" in finish
    assert "if (current.raf) { cancelAnimationFrame(current.raf); current.raf = 0; }" in finish
    assert "localStorage.setItem(AI_WIDTH_KEY" in finish
    assert "syncAIResizerUI();" in finish


def test_desktop_resizer_hit_area_is_wider_than_the_visual_gap():
    css = (ROOT / "studio.css").read_text(encoding="utf-8")
    assert ".studio-resizer::before {" in css
    block = css[css.index(".studio-resizer::before {") : css.index(".studio-resizer::before {") + 180]
    assert "left: -4px; right: -4px;" in block
    mobile = css[css.index("@media (max-width: 920px)"):]
    assert ".studio-resizer::before { display: none; }" in mobile


def test_coding_agent_boundary_drag_is_pointer_captured_and_frame_coalesced():
    html = (ROOT / "index.html").read_text(encoding="utf-8")
    start = html.index("  function setupResizer(resizerEl, paneEl, growSign, storageKey) {")
    end = html.index('  setupResizer($("resizerLeft")', start)
    block = html[start:end]
    assert 'resizerEl.addEventListener("pointerdown"' in block
    assert "resizerEl.setPointerCapture(e.pointerId)" in block
    assert "const bounds = measureBounds();" in block
    assert "requestAnimationFrame(paintPending)" in block
    assert 'document.body.classList.add("layout-resizing")' in block
    assert 'resizerEl.addEventListener("lostpointercapture", finishDrag)' in block
    move_start = block.index("      function onMove(ev) {")
    move_end = block.index("\n      }\n      function finishDrag(ev) {", move_start)
    move = block[move_start:move_end]
    assert "getBoundingClientRect" not in move
    assert "saveLayoutWidths" not in move
    assert "requestAnimationFrame(paintPending)" in move
    assert "startWidth + growSign * (ev.clientX - startX)" in move
    finish = block[block.index("      function finishDrag(ev) {"):]
    assert "if (current.moved) saveLayoutWidths();" in finish
    assert 'document.body.classList.remove("layout-resizing")' in finish
    css = (ROOT / "index.html").read_text(encoding="utf-8")
    assert "body.layout-resizing #fileExplorer," in css
    assert "body.layout-resizing main { transition: none !important; pointer-events: none; }" in css
