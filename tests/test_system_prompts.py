# -*- coding: utf-8 -*-
"""Tests for the editable, revertible system-prompt store and its HTTP API."""
import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import config
import server
import system_prompts


@pytest.fixture(autouse=True)
def isolated_prompt_store(tmp_path, monkeypatch):
    monkeypatch.setattr(system_prompts, "STORE_FILE", tmp_path / "system-prompts.json")
    system_prompts.reset_cache()
    yield tmp_path / "system-prompts.json"
    system_prompts.reset_cache()


def _serve(monkeypatch, tmp_path):
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    return httpd, "http://127.0.0.1:%d" % httpd.server_address[1]


def _request(url, payload=None):
    data = None
    headers = {}
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(url, data=data, headers=headers,
                                     method="POST" if payload is not None else "GET")
    try:
        with urllib.request.urlopen(request, timeout=8) as response:
            return response.status, response.headers, response.read()
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers, exc.read()


def _json_request(url, payload=None):
    status, _headers, body = _request(url, payload)
    return status, json.loads(body.decode("utf-8"))


def test_all_seven_prompt_types_use_the_built_in_originals():
    pairs = {
        "assistant": ("ASSISTANT_SYSTEM_PROMPT", "ASSISTANT_SYSTEM_PROMPT_ZH"),
        "agent": ("AGENT_SYSTEM_PROMPT", "AGENT_SYSTEM_PROMPT_ZH"),
        "plan": ("PLAN_SYSTEM_PROMPT", "PLAN_SYSTEM_PROMPT_ZH"),
        "plan_agent": ("PLAN_AGENT_SYSTEM_PROMPT", "PLAN_AGENT_SYSTEM_PROMPT_ZH"),
        "summary": ("SUMMARY_SYSTEM_PROMPT", "SUMMARY_SYSTEM_PROMPT_ZH"),
        "enhance": ("PROMPT_ENHANCE_SYSTEM_PROMPT", "PROMPT_ENHANCE_SYSTEM_PROMPT_ZH"),
        "skill_draft": ("PROMPT_SKILL_DRAFT_SYSTEM", "PROMPT_SKILL_DRAFT_SYSTEM_ZH"),
    }
    assert len(system_prompts.PROMPT_DEFINITIONS) == 7
    for prompt_id, (en_attr, zh_attr) in pairs.items():
        assert system_prompts.get_prompt(prompt_id, "en") == getattr(config, en_attr)
        assert system_prompts.get_prompt(prompt_id, "zh") == getattr(config, zh_attr)
    state = system_prompts.describe_state()
    assert state["total_variants"] == 14
    assert state["customized_variants"] == 0
    assert len(state["prompts"]) == 7


def test_custom_save_disable_reset_and_revision_restore(isolated_prompt_store):
    store_file = isolated_prompt_store
    original = system_prompts.get_prompt("assistant", "en")
    first = original + "\nAlways show a short summary first."
    system_prompts.save_custom("assistant", "en", first)
    assert system_prompts.get_prompt("assistant", "en") == first
    assert store_file.is_file()

    # The override survives a cold cache (i.e. an app restart).
    system_prompts.reset_cache()
    assert system_prompts.get_prompt("assistant", "en") == first

    system_prompts.set_custom_enabled("assistant", "en", False)
    assert system_prompts.get_prompt("assistant", "en") == original
    variant = system_prompts.describe_state()["prompts"][0]["variants"]["en"]
    assert variant["has_custom"] is True
    assert variant["enabled"] is False
    assert variant["is_custom_active"] is False

    system_prompts.set_custom_enabled("assistant", "en", True)
    assert system_prompts.get_prompt("assistant", "en") == first

    second = original + "\nSecond revision."
    system_prompts.save_custom("assistant", "en", second)
    revisions = system_prompts.get_revisions("assistant", "en")
    assert len(revisions) == 2
    assert revisions[0]["text"] == second  # newest first

    system_prompts.reset_prompt("assistant", "en")
    assert system_prompts.get_prompt("assistant", "en") == original
    # Resetting removes the override but keeps its history for a safe restore.
    assert len(system_prompts.get_revisions("assistant", "en")) == 2

    older = [item for item in system_prompts.get_revisions("assistant", "en") if item["text"] == first][0]
    system_prompts.restore_revision("assistant", "en", older["id"])
    assert system_prompts.get_prompt("assistant", "en") == first
    assert system_prompts.get_revisions("assistant", "en")[0]["source"] == "restore"


def test_saving_original_clears_override_and_empty_text_is_rejected():
    original = system_prompts.get_prompt("plan", "zh")
    system_prompts.save_custom("plan", "zh", "临时自定义")
    assert system_prompts.get_prompt("plan", "zh") == "临时自定义"
    system_prompts.save_custom("plan", "zh", original)
    assert system_prompts.get_prompt("plan", "zh") == original
    variant = [p for p in system_prompts.describe_state()["prompts"] if p["id"] == "plan"][0]["variants"]["zh"]
    assert variant["has_custom"] is False

    with pytest.raises(system_prompts.PromptError):
        system_prompts.save_custom("plan", "zh", "   \n ")
    with pytest.raises(system_prompts.PromptError):
        system_prompts.save_custom("plan", "zh", "x" * (system_prompts.MAX_PROMPT_CHARS + 1))
    with pytest.raises(system_prompts.PromptError):
        system_prompts.get_prompt("plan", "fr")


def test_agent_custom_prompt_receives_runtime_placeholders(monkeypatch):
    custom = "Agent limits: attempts={AGENT_MAX_ATTEMPTS}, piece={EDIT_CHUNK_CHARS}."
    system_prompts.save_custom("agent", "en", custom)
    monkeypatch.setattr(server, "get_agent_max_iters", lambda: 7)
    monkeypatch.setattr(server, "get_edit_chunk_chars", lambda: 1234)

    assert server._resolve_chat_system_prompt(True, True, False, False) == (
        "Agent limits: attempts=7, piece=1234.")
    # The same customization does not leak into other modes or the Chinese variant.
    assert server._resolve_chat_system_prompt(True, True, True, False) == config.PLAN_AGENT_SYSTEM_PROMPT
    assert server._resolve_chat_system_prompt(False, False, False, False) == config.ASSISTANT_SYSTEM_PROMPT
    assert server._resolve_chat_system_prompt(True, True, False, True) == (
        config.AGENT_SYSTEM_PROMPT_ZH.replace("{AGENT_MAX_ATTEMPTS}", "7").replace(
            "{EDIT_CHUNK_CHARS}", "1234"))
    assert system_prompts.render_prompt("agent", "en", {"AGENT_MAX_ATTEMPTS": 3}) == (
        "Agent limits: attempts=3, piece={EDIT_CHUNK_CHARS}.")


def test_profiles_save_detect_changes_and_apply():
    original = system_prompts.get_prompt("assistant", "en")
    system_prompts.save_custom("assistant", "en", original + "\nProfile v1")
    created = system_prompts.save_preset("Concise reviewer")
    preset_id = created["preset_id"]
    state = system_prompts.describe_state()
    assert state["active_preset_id"] == preset_id
    assert state["presets"][0]["name"] == "Concise reviewer"
    assert state["presets"][0]["active"] is True
    assert state["presets"][0]["matches_current"] is True

    system_prompts.save_custom("assistant", "en", original + "\nProfile v2")
    state = system_prompts.describe_state()
    assert state["presets"][0]["matches_current"] is False

    updated = system_prompts.save_preset("Concise reviewer", preset_id=preset_id)
    assert updated["preset_id"] == preset_id
    assert system_prompts.describe_state()["presets"][0]["matches_current"] is True

    with pytest.raises(system_prompts.PromptError):
        system_prompts.save_preset("concise reviewer")

    # Diverge from the profile, then apply it: the change is snapshotted.
    system_prompts.save_custom("assistant", "en", original + "\nUnrelated draft")
    system_prompts.apply_preset(preset_id)
    assert system_prompts.get_prompt("assistant", "en") == original + "\nProfile v2"
    # Applying a profile also records a revision snapshot.
    assert system_prompts.get_revisions("assistant", "en")[0]["source"] == "preset"

    system_prompts.clear_active_preset()
    state = system_prompts.describe_state()
    assert state["active_preset_id"] is None
    assert state["presets"][0]["active"] is False
    # Detaching keeps the current custom prompt.
    assert system_prompts.get_prompt("assistant", "en") == original + "\nProfile v2"

    system_prompts.delete_preset(preset_id)
    assert system_prompts.describe_state()["presets"] == []


def test_profile_requires_custom_prompt_and_survives_reset_all():
    with pytest.raises(system_prompts.PromptError):
        system_prompts.save_preset("Empty")
    original = system_prompts.get_prompt("summary", "en")
    system_prompts.save_custom("summary", "en", original + "\nKeep decisions.")
    preset_id = system_prompts.save_preset("Summary style")["preset_id"]
    system_prompts.reset_all()
    state = system_prompts.describe_state()
    assert state["customized_variants"] == 0
    assert len(state["presets"]) == 1
    assert state["active_preset_id"] is None
    assert len(system_prompts.get_revisions("summary", "en")) == 1

    system_prompts.apply_preset(preset_id)
    assert system_prompts.get_prompt("summary", "en") == original + "\nKeep decisions."


def test_export_import_roundtrip_and_validation():
    original = system_prompts.get_prompt("agent", "zh")
    system_prompts.save_custom("agent", "zh", original + "\n额外要求。")
    system_prompts.save_preset("中文风格")
    exported = system_prompts.export_state()
    assert exported["kind"] == "system-prompts"
    assert exported["version"] == 1
    assert "overrides" in exported and "revisions" in exported and "presets" in exported

    system_prompts.reset_all()
    assert system_prompts.get_prompt("agent", "zh") == original
    system_prompts.import_state(exported)
    assert system_prompts.get_prompt("agent", "zh") == original + "\n额外要求。"
    state = system_prompts.describe_state()
    assert state["active_preset_id"] == state["presets"][0]["id"]
    assert state["presets"][0]["matches_current"] is True
    assert system_prompts.get_revisions("agent", "zh")[0]["text"] == original + "\n额外要求。"

    with pytest.raises(system_prompts.PromptError):
        system_prompts.import_state({"kind": "something-else"})
    with pytest.raises(system_prompts.PromptError):
        system_prompts.import_state({
            "kind": "system-prompts", "version": 1,
            "overrides": {"not-a-prompt": {"en": {"text": "x", "enabled": True}}},
        })
    with pytest.raises(system_prompts.PromptError):
        system_prompts.import_state({"kind": "system-prompts", "version": 99, "overrides": {}})


def test_http_api_roundtrip_export_and_revisions(monkeypatch, tmp_path):
    httpd, base = _serve(monkeypatch, tmp_path)
    try:
        status, data = _json_request(base + "/api/prompts")
        assert status == 200 and data["ok"] is True
        assert len(data["prompts"]) == 7
        assert data["variables"]["AGENT_MAX_ATTEMPTS"] >= 1
        assert data["variables"]["EDIT_CHUNK_CHARS"] >= 1
        plan = [item for item in data["prompts"] if item["id"] == "plan"][0]
        original = plan["variants"]["en"]["default"]

        status, data = _json_request(base + "/api/prompts", {
            "action": "save", "id": "plan", "lang": "en", "text": "Custom plan prompt.",
        })
        assert status == 200 and data["ok"] is True
        assert data["result"]["matched_default"] is False
        assert [p for p in data["prompts"] if p["id"] == "plan"][0]["variants"]["en"]["custom"] == "Custom plan prompt."
        assert system_prompts.get_prompt("plan", "en") == "Custom plan prompt."

        status, data = _json_request(base + "/api/prompts/revisions?id=plan&lang=en")
        assert status == 200 and len(data["items"]) == 1
        revision_id = data["items"][0]["id"]

        status, data = _json_request(base + "/api/prompts", {
            "action": "toggle", "id": "plan", "lang": "en", "enabled": False,
        })
        assert status == 200
        assert system_prompts.get_prompt("plan", "en") == original

        status, data = _json_request(base + "/api/prompts", {
            "action": "reset", "id": "plan", "lang": "en",
        })
        assert status == 200
        assert system_prompts.get_prompt("plan", "en") == original

        status, data = _json_request(base + "/api/prompts", {
            "action": "restore-revision", "id": "plan", "lang": "en", "revision_id": revision_id,
        })
        assert status == 200
        assert system_prompts.get_prompt("plan", "en") == "Custom plan prompt."

        status, data = _json_request(base + "/api/prompts", {"action": "save-preset", "name": "API profile"})
        assert status == 200 and data["presets"][0]["name"] == "API profile"
        preset_id = data["presets"][0]["id"]

        status, headers, body = _request(base + "/api/prompts/export")
        assert status == 200
        assert "attachment" in (headers.get("Content-Disposition") or "")
        exported = json.loads(body.decode("utf-8"))
        assert exported["kind"] == "system-prompts"
        assert exported["overrides"]["plan"]["en"]["text"] == "Custom plan prompt."

        _json_request(base + "/api/prompts", {"action": "reset-all"})
        assert system_prompts.get_prompt("plan", "en") == original
        status, data = _json_request(base + "/api/prompts", {"action": "import", "data": exported})
        assert status == 200
        assert system_prompts.get_prompt("plan", "en") == "Custom plan prompt."
        assert data["presets"][0]["active"] is True

        status, data = _json_request(base + "/api/prompts", {"action": "delete-preset", "preset_id": preset_id})
        assert status == 200 and data["presets"] == []

        status, data = _json_request(base + "/api/prompts", {"action": "nope"})
        assert status == 400 and data["ok"] is False
    finally:
        httpd.shutdown()
        httpd.server_close()


def test_http_api_reports_missing_and_invalid_actions(monkeypatch, tmp_path):
    httpd, base = _serve(monkeypatch, tmp_path)
    try:
        status, data = _json_request(base + "/api/prompts", {"action": "save", "id": "plan", "lang": "en", "text": " "})
        assert status == 400 and "empty" in data["error"].lower()
        status, data = _json_request(base + "/api/prompts", {"action": "toggle", "id": "plan", "lang": "en", "enabled": True})
        assert status == 404 and data["ok"] is False
        status, data = _json_request(base + "/api/prompts", {"action": "apply-preset", "preset_id": "missing"})
        assert status == 404 and data["ok"] is False
        status, data = _json_request(base + "/api/prompts/revisions?id=plan")
        assert status == 400
    finally:
        httpd.shutdown()
        httpd.server_close()
