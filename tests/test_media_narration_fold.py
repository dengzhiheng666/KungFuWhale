"""Regression guards for folding batches of generated narration cards in chat."""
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


def test_narration_fold_styles_and_bilingual_labels_exist():
    html, _script = _html_and_script()
    for token in (
        ".media-narrations {",
        ".media-narrations-toggle {",
        '.media-narrations-toggle[aria-expanded="true"] .media-narrations-chevron',
        ".media-narrations-title {",
        ".media-narrations-hint {",
        ".media-narrations-list {",
        ".media-narrations-list[hidden] { display: none; }",
        "max-height: 420px; overflow-y: auto;",
    ):
        assert token in html, token
    zh = html.split("const I18N_ZH = {", 1)[1]
    for key in ("media.narrations", "media.narrationsExpand", "media.narrationsCollapse"):
        assert ('"%s": { en:' % key) in html, key
        assert ('"%s":' % key) in zh, key
    assert '"media.narrations": "{count} 条旁白"' in html
    assert '"media.narrationsExpand": "展开试听"' in html
    assert '"media.narrationsCollapse": "收起"' in html


def test_batches_of_three_or_more_narrations_start_collapsed():
    _html, script = _html_and_script()
    assert "const MEDIA_NARRATION_FOLD_AT = 3;" in script
    render = _between(script, "  function renderMediaArtifacts(container, artifacts) {",
                      "  function showToast(text, kind, ms) {")
    assert 'const audios = items.filter((a) => a.kind === "audio");' in render
    assert "const foldAudios = audios.length >= MEDIA_NARRATION_FOLD_AT;" in render
    # A lone clip or a pair stays immediately playable; only large narration batches fold.
    assert "if (!foldAudios) {" in render
    assert "audios.forEach((audio) => wrap.appendChild(createMediaCard(audio)));" in render
    # Non-audio media cards keep their original inline presentation.
    assert "if (a.kind !== \"audio\") {\n        wrap.appendChild(createMediaCard(a));" in render
    assert 'group.className = "media-narrations" + (narrationsOpen ? " open" : "");' in render
    assert 'listId = "media-narrations-list-" + (++mediaNarrationSeq);' in render
    assert 'toggle.setAttribute("aria-controls", listId);' in render
    assert 't("media.narrations").replace("{count}", String(audios.length))' in render
    # Collapsed batches do not build audio elements, so no clip metadata is prefetched.
    assert "if (narrationsOpen) fillNarrationList(list, audios);" in render
    assert "if (open) fillNarrationList(list, audios);" in render
    fill = _between(script, "  function fillNarrationList(list, audios) {",
                    "  function renderMediaArtifacts(container, artifacts) {")
    assert "if (!list || list.childElementCount) return;" in fill
    assert "audios.forEach((audio) => list.appendChild(createMediaCard(audio)));" in fill


def test_fold_control_is_accessible_and_pauses_hidden_audio():
    _html, script = _html_and_script()
    toggle = _between(script, "  function setMediaNarrationsOpen(group, open) {",
                      "  function renderMediaArtifacts(container, artifacts) {")
    assert "toggle.setAttribute(\"aria-expanded\", open ? \"true\" : \"false\");" in toggle
    assert "list.hidden = !open;" in toggle
    assert 'hint.textContent = t(open ? "media.narrationsCollapse" : "media.narrationsExpand");' in toggle
    assert 'if (!open) list.querySelectorAll("audio").forEach((audio) => {' in toggle
    assert "audio.pause();" in toggle
    assert 'toggle.className = "media-narrations-toggle";' in script
    assert 'toggle.type = "button";' in script
    assert 'toggle.addEventListener("click", () => {' in script


def test_fold_choice_survives_live_media_updates_but_not_full_history_rebuild():
    _html, script = _html_and_script()
    render = _between(script, "  function renderMediaArtifacts(container, artifacts) {",
                      "  function showToast(text, kind, ms) {")
    assert "const narrationsOpen = wrap._narrationsOpen === true;" in render
    assert "wrap._narrationsOpen = open;" in render
    assert "setMediaNarrationsOpen(group, open);" in render
    # renderMessages rebuilds each bubble from history; the default remains collapsed.
    assert "renderMediaArtifacts(bubble, m.mediaArtifacts);" in script
    assert "renderMediaArtifacts(st.bubble, st.mediaArtifacts);" in script
    # Legacy audio enqueue is still preserved in persisted history.
    assert "if (st.mediaArtifacts && st.mediaArtifacts.length) st.assistantMsg.mediaArtifacts = st.mediaArtifacts.slice();" in script
