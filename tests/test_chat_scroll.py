"""Regression guards for deterministic chat scrolling (streaming and question jumps)."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _between(text, start, end):
    i = text.index(start)
    j = text.index(end, i)
    return text[i:j]


def test_chat_scroll_is_never_animated_by_programmatic_scrolltop():
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    chat_css = _between(index, "  .chat {\n", "  .chat::-webkit-scrollbar")
    # Long smooth animations are cancelled mid-flight by streaming renders and wheel input,
    # which used to strand the viewport inside the previous answer. All JS positioning must be
    # synchronous now: only explicit UI chrome (tour, notebook refs) may ask for smooth motion.
    assert "scroll-behavior: smooth" not in chat_css
    jump = _between(index, "  function jumpToMessage(index) {", "    row.classList.remove(\"flash\");")
    assert 'behavior: "smooth"' not in jump
    assert "cancelProcessAnchor();" in jump
    assert "chatEl.scrollTop = Math.max(0, target);" in jump


def test_streaming_process_anchor_survives_short_initial_content():
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    scroll_api = _between(index, "  let processAnchor = null;", "  function addMessage(role, text) {")
    assert "function followProcessAnchor()" in scroll_api
    assert "Math.min(target, maxTop)" in scroll_api
    assert "target <= maxTop + 0.5 || !st || st.finished" in scroll_api
    assert "cancelProcessAnchor();" in scroll_api
    # scrollToBottom must stay synchronous; its old deferred stick() overrode a newer Process
    # anchor on the next frame (new question was left showing the previous answer).
    body = _between(index, "  function scrollToBottom(force) {", "  // Bring a message's Process (task list) section into view.")
    assert "requestAnimationFrame" not in body
    assert "chatEl.scrollTop = chatEl.scrollHeight;" in body
    assert "if (processAnchor && processAnchor.sid === st.sessionId) cancelProcessAnchor();" in index


def test_user_scroll_wins_over_process_anchor_and_dock_forwards_wheel():
    index = (ROOT / "index.html").read_text(encoding="utf-8")
    scroll_handler = _between(index, '  chatEl.addEventListener("scroll", () => {', "  scrollDownBtn.addEventListener(\"click\", () => {")
    assert "cancelProcessAnchor()" in scroll_handler
    assert "if (!atBottom) st.follow = false;" in scroll_handler
    assert 'questionNavDock.addEventListener("wheel"' in index
    assert 'if (questionNavOpen && list && list.contains(e.target))' in index
    assert "scrollChatByWheel(e);" in _between(index, 'questionNavDock.addEventListener("wheel"', "document.addEventListener(\"click\"")
