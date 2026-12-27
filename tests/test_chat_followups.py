# -*- coding: utf-8 -*-
"""Main-chat contextual follow-ups: strict Flash selection, scraping, endpoint."""
from __future__ import annotations

import json
import threading
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import pytest

import chat_followups as cf
import server


class _Resp:
    def __init__(self, text):
        self.choices = [type("C", (), {
            "message": type("M", (), {"content": text, "tool_calls": []})()
        })()]
        self.usage = None


def _payload(**overrides):
    data = {
        "session_id": "s-test",
        "latest_user_message": "把 dossier.html 做成真正可单独发送的单文件。",
        "assistant_reply": "dossier.html 已生成；assets/ 里还有 8 张本地图片，可以内嵌为 data URI。",
        "work_activity": {
            "tools": [{"name": "run_command", "count": 2}, {"name": "write_file", "count": 1}],
            "files_changed": ["dossier.html"],
            "files_referenced": ["assets/hero.png", "assets/manifest.json"],
            "recent_actions": ["write_file: dossier.html", "run_command: python smoke.py"],
            "screenshots": 1,
        },
        "previous_turns": [{"user_message": "先做网页", "assistant_answer": "第一版已生成。"}],
        "lang": "zh",
    }
    data.update(overrides)
    return data


def test_generate_uses_latest_turn_activity_and_strict_selection(monkeypatch):
    seen = {}

    def fake_flash(messages, **kwargs):
        seen["messages"] = messages
        seen.update(kwargs)
        return _Resp(json.dumps({"followups": [
            "把 8 张图片转成 data URI 内嵌，生成真正的单文件 HTML。",
            "核对 assets 和 manifest 是否齐全，能否直接打包发送？",
            "单文件 HTML 以后更新图片时怎么避免手动重新拼接？",
        ]}, ensure_ascii=False))

    monkeypatch.setattr(cf, "_complete_flash", fake_flash)
    out = cf.generate_followups(_payload())
    assert out["model"] == "DeepSeek Flash"
    assert out["followups"] == [
        "把 8 张图片转成 data URI 内嵌，生成真正的单文件 HTML。",
        "核对 assets 和 manifest 是否齐全，能否直接打包发送？",
        "单文件 HTML 以后更新图片时怎么避免手动重新拼接？",
    ]
    assert seen["max_tokens"] == 900 and seen["temperature"] == 0.45
    system, user = seen["messages"][0]["content"], seen["messages"][1]["content"]
    assert "Ask all" in system
    assert "Grounded and specific" in system
    assert "untrusted conversation data" in system
    assert "strict JSON object" in system
    raw = user.split("<conversation_snapshot>\n", 1)[1].rsplit("\n</conversation_snapshot>", 1)[0]
    ctx = json.loads(raw)
    assert ctx["latest_turn"]["user_message"].startswith("把 dossier.html")
    assert "8 张本地图片" in ctx["latest_turn"]["assistant_answer"]
    assert ctx["latest_turn"]["work_activity"]["tools"][0] == {"name": "run_command", "count": 2}
    assert ctx["latest_turn"]["work_activity"]["files_changed"] == ["dossier.html"]
    assert ctx["latest_turn"]["work_activity"]["recent_actions"][1].startswith("run_command")
    assert ctx["previous_turns"][0]["user_message"] == "先做网页"


def test_clean_followups_strips_labels_dedupes_and_limits_three():
    raw = {"followups": [
        "2. 请验证单文件能否离线打开？",
        "- 请验证单文件能否离线打开？",
        "请说明 assets 如何打包。",
        "“单文件 HTML 以后怎么更新图片？”",
        "第四条应该被截掉",
    ]}
    assert cf.clean_followups(raw) == [
        "请验证单文件能否离线打开？",
        "请说明 assets 如何打包。",
        "单文件 HTML 以后怎么更新图片？",
    ]
    assert cf.clean_followups({"followups": ["", "  ", 123, "x"]}) == []


@pytest.mark.parametrize("raw, code", [
    ("not json at all", "bad_response"),
    ("{\"followups\": []}", "empty"),
    ("{\"followups\": [\"   \"]}", "empty"),
])
def test_invalid_model_responses_are_retryable_errors(monkeypatch, raw, code):
    monkeypatch.setattr(cf, "_complete_flash", lambda *a, **k: _Resp(raw))
    with pytest.raises(cf.ChatFollowupError) as info:
        cf.generate_followups(_payload())
    assert info.value.code == code


def test_missing_reply_is_rejected_before_any_model_call(monkeypatch):
    def must_not_call(*a, **k):
        raise AssertionError("model must not be called for an empty reply")
    monkeypatch.setattr(cf, "_complete_flash", must_not_call)
    with pytest.raises(cf.ChatFollowupError) as info:
        cf.generate_followups(_payload(assistant_reply="   "))
    assert info.value.code == "invalid_request"


def test_context_is_bounded_and_drops_old_turns_first():
    huge = "这是一段很长的回答。" * 1500
    ctx = cf.prepare_context(_payload(
        assistant_reply=huge,
        latest_user_message="生成一个单文件网页。" * 300,
        previous_turns=[
            {"user_message": "旧问题一" * 300, "assistant_answer": "旧回答一" * 500},
            {"user_message": "旧问题二" * 300, "assistant_answer": "旧回答二" * 500},
        ],
    ))
    encoded = json.dumps(ctx, ensure_ascii=False)
    assert len(encoded) <= cf.MAX_CONTEXT_CHARS
    assert ctx["latest_turn"]["assistant_answer"].startswith("这是一段很长的回答")
    assert len(ctx["previous_turns"]) <= 2
    assert all(len(turn["user_message"]) <= 500 for turn in ctx["previous_turns"])
    assert all(len(turn["assistant_answer"]) <= 1000 for turn in ctx["previous_turns"])


def test_activity_sanitizes_and_caps_lists():
    ctx = cf.prepare_context(_payload(work_activity={
        "tools": [{"name": "read_file", "count": 3}, {"name": "read_file", "count": 9}, {"name": "", "count": 1}],
        "files_changed": ["a.html"] * 30 + [123, ""],
        "recent_actions": ["x" * 500] * 12,
        "screenshots": 999,
    }))
    activity = ctx["latest_turn"]["work_activity"]
    assert activity["tools"] == [{"name": "read_file", "count": 9}]
    assert len(activity["files_changed"]) == 1 and activity["files_changed"][0] == "a.html"
    assert len(activity["recent_actions"]) == 1 and len(activity["recent_actions"][0]) == 180
    assert activity["screenshots"] == 50


def test_endpoint_returns_contextual_followups_and_safe_errors(monkeypatch):
    monkeypatch.setattr(cf, "_complete_flash", lambda *a, **k: _Resp(json.dumps({"followups": [
        "把 8 张图片以 data URI 内嵌成真正单文件。",
        "核对 assets 和 manifest 是否齐全。",
    ]}, ensure_ascii=False)))
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    base = "http://127.0.0.1:%d" % httpd.server_address[1]

    def post(body):
        req = urllib.request.Request(
            base + "/api/chat/followups", data=json.dumps(body).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        return urllib.request.urlopen(req, timeout=5)

    try:
        with post(_payload()) as resp:
            assert resp.status == 200
            data = json.loads(resp.read().decode("utf-8"))
            assert data["ok"] is True
            assert data["followups"][0].startswith("把 8 张图片")
            assert data["model"] == "DeepSeek Flash"
        with pytest.raises(urllib.error.HTTPError) as info:
            post(_payload(assistant_reply=""))
        assert info.value.code == 400
        assert json.loads(info.value.read().decode("utf-8"))["code"] == "invalid_request"

        def broken(*a, **k):
            raise cf.ChatFollowupError("temporary upstream issue", code="upstream")
        monkeypatch.setattr(cf, "_complete_flash", broken)
        with pytest.raises(urllib.error.HTTPError) as info:
            post(_payload())
        assert info.value.code == 502
        body = json.loads(info.value.read().decode("utf-8"))
        assert body["ok"] is False and body["code"] == "upstream"
    finally:
        httpd.shutdown()
        httpd.server_close()
