# -*- coding: utf-8 -*-
"""DeepSeek context accounting: official tokenizer, reserves, and automatic release."""
from __future__ import annotations

import copy

import common
import config
import deepseek_tokens


def _sample_tools():
    return [{
        "type": "function",
        "function": {
            "name": "lookup",
            "description": "Look up a record by id.",
            "parameters": {
                "type": "object",
                "properties": {"id": {"type": "string", "description": "Record identifier"}},
                "required": ["id"],
            },
        },
    }]


def _conversation(pairs=8, body_size=180):
    body = ("tool output: alpha beta gamma delta; 中文内容。 " * body_size)
    messages = [
        {"role": "system", "content": "You are a careful coding assistant."},
        {"role": "user", "content": "Inspect the project and report the result."},
    ]
    for i in range(pairs):
        messages.append({
            "role": "assistant",
            "content": None,
            "reasoning_content": "I need to inspect step %d. " % i + "reasoning " * 80,
            "tool_calls": [{
                "id": "call_%d" % i,
                "type": "function",
                "function": {"name": "lookup", "arguments": '{"id":"item_%d"}' % i},
            }],
        })
        messages.append({"role": "tool", "tool_call_id": "call_%d" % i, "content": body})
    return messages


def test_official_tokenizer_is_bundled_and_loads():
    assert deepseek_tokens.is_available()
    assert deepseek_tokens.count_text("Hello! 你好，世界") > 0
    assert deepseek_tokens.TOKENIZER_PATH.is_file()


def test_reasoning_and_tool_schemas_are_in_the_exact_prompt_count():
    tools = _sample_tools()
    messages = _conversation(pairs=2, body_size=10)
    with_tools = deepseek_tokens.count_prompt_tokens(
        messages, tools, enable_thinking=True, reasoning_effort="max")
    without_tools = deepseek_tokens.count_prompt_tokens(
        messages, None, enable_thinking=True, reasoning_effort="max")
    assert with_tools > without_tools

    no_reasoning = copy.deepcopy(messages)
    for message in no_reasoning:
        message.pop("reasoning_content", None)
    without_reasoning = deepseek_tokens.count_prompt_tokens(
        no_reasoning, tools, enable_thinking=True, reasoning_effort="max")
    assert with_tools > without_reasoning
    assert common.build_usage(messages, tools, True, "max")["prompt_tokens"] == with_tools


def test_breakdown_total_matches_official_encoder_and_includes_reasoning():
    messages = _conversation(pairs=2, body_size=10)
    tools = _sample_tools()
    breakdown = common.build_usage_breakdown(messages, tools, True, "max")
    assert breakdown["source"] == "deepseek_tokenizer"
    assert breakdown["total"] == deepseek_tokens.count_prompt_tokens(
        messages, tools, enable_thinking=True, reasoning_effort="max")
    assert sum(breakdown[key] for key in ("system", "definitions", "tool_calls", "conversation")) == breakdown["total"]
    assert breakdown["definitions"] > 0

    no_reasoning = copy.deepcopy(messages)
    for message in no_reasoning:
        message.pop("reasoning_content", None)
    bare = common.build_usage_breakdown(no_reasoning, tools, True, "max")
    assert breakdown["conversation"] > bare["conversation"]


def test_fit_context_clamps_the_full_output_allowance_before_sending():
    messages = _conversation(pairs=2, body_size=10)
    tools = _sample_tools()
    prompt = deepseek_tokens.count_prompt_tokens(messages, tools, enable_thinking=True, reasoning_effort="max")
    cfg = {"context_window": prompt + 12_000}
    requested = 8_000
    fitted, allowed = common._fit_context(
        None, cfg, messages, requested, tools=tools,
        enable_thinking=True, reasoning_effort="max",
    )
    assert fitted is messages  # room was sufficient: no history was touched
    room = 12_000 - config.CONTEXT_SAFETY_TOKENS - config.CONTEXT_OUTPUT_OVERHEAD_TOKENS
    assert allowed == min(requested, room)
    assert allowed < requested  # the old implementation kept 393216 here and overflowed
    assert prompt + allowed + config.CONTEXT_OUTPUT_OVERHEAD_TOKENS + config.CONTEXT_SAFETY_TOKENS <= cfg["context_window"]


def test_fit_context_releases_old_tool_output_and_preserves_tool_pairing():
    messages = _conversation(pairs=8, body_size=160)
    tools = _sample_tools()
    prompt = deepseek_tokens.count_prompt_tokens(messages, tools, enable_thinking=True, reasoning_effort="max")
    cfg = {"context_window": int(prompt / 0.92)}
    assert prompt >= int(cfg["context_window"] * config.CONTEXT_USAGE_THRESHOLD)
    before_calls = sum(1 for m in messages if m.get("tool_calls"))
    before_results = sum(1 for m in messages if m.get("role") == "tool")
    fitted, allowed = common._fit_context(
        None, cfg, messages, 8_000, tools=tools,
        enable_thinking=True, reasoning_effort="max",
    )
    after_prompt = deepseek_tokens.count_prompt_tokens(fitted, tools, enable_thinking=True, reasoning_effort="max")
    assert after_prompt < prompt
    assert after_prompt < int(cfg["context_window"] * config.CONTEXT_USAGE_THRESHOLD)
    assert allowed >= 1
    assert after_prompt + allowed + config.CONTEXT_OUTPUT_OVERHEAD_TOKENS + config.CONTEXT_SAFETY_TOKENS <= cfg["context_window"]
    # Tool messages are still present with matching call ids; only old large output was replaced.
    call_ids = [m["tool_calls"][0]["id"] for m in fitted if m.get("tool_calls")]
    result_ids = [m["tool_call_id"] for m in fitted if m.get("role") == "tool"]
    assert call_ids == result_ids
    assert sum(1 for m in fitted if m.get("role") == "tool") == before_results
    assert sum(1 for m in fitted if m.get("tool_calls")) == before_calls
    assert any(m.get("role") == "tool" and m.get("content") == common._TOOL_RESULT_OMITTED for m in fitted)
    assert any(m.get("role") == "tool" and m.get("content") != common._TOOL_RESULT_OMITTED for m in fitted)


def test_provider_overflow_detection_and_emergency_reduction():
    provider = (
        "Error code: 400 - {'error': {'message': \"This model's maximum context length is 1048576 tokens. "
        "However, you requested 1049417 tokens (655801 in the messages, 393616 in the completion).\"}}"
    )
    assert common.is_context_overflow_error(provider)
    assert not common.is_context_overflow_error("invalid api key")

    messages = _conversation(pairs=6, body_size=80)
    tools = _sample_tools()
    prompt = deepseek_tokens.count_prompt_tokens(messages, tools, enable_thinking=True, reasoning_effort="max")
    cfg = {"context_window": prompt}  # no output room: every normal request would overflow
    reduced, changed = common.reduce_context_now(messages, cfg, tools, True, "max")
    assert changed
    new_prompt = deepseek_tokens.count_prompt_tokens(reduced, tools, enable_thinking=True, reasoning_effort="max")
    assert new_prompt < prompt
    assert new_prompt <= int(cfg["context_window"] * 0.6)
