# -*- coding: utf-8 -*-
"""Tests for the persistent follow-up context injected into /chat requests."""
from server import CONTEXT_HEADER, _inject_conversation_context


def test_context_is_appended_to_existing_system_prompt():
    messages = [
        {"role": "system", "content": "main system prompt"},
        {"role": "user", "content": "follow-up question"},
    ]
    _inject_conversation_context(messages, "User: remove the watermark\nAssistant: done")
    assert messages[0]["role"] == "system"
    assert messages[0]["content"].startswith("main system prompt")
    assert "Previous conversation context" in messages[0]["content"]
    assert "remove the watermark" in messages[0]["content"]
    assert messages[-1] == {"role": "user", "content": "follow-up question"}


def test_context_is_ignored_when_empty():
    messages = [{"role": "system", "content": "system"}]
    before = [dict(m) for m in messages]
    assert _inject_conversation_context(messages, "   ") == before


def test_context_creates_system_prompt_when_missing():
    messages = [{"role": "user", "content": "question"}]
    _inject_conversation_context(messages, "earlier context")
    assert messages[0]["role"] == "system"
    assert "earlier context" in messages[0]["content"]
    assert messages[-1]["role"] == "user"


def test_context_is_capped():
    messages = [{"role": "system", "content": "system"}]
    _inject_conversation_context(messages, "x" * 130000)
    assert len(messages[0]["content"]) < 121000
    assert CONTEXT_HEADER.strip() in messages[0]["content"]
