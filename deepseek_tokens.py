# -*- coding: utf-8 -*-
"""Exact local DeepSeek token accounting.

The context meter must not use a character-count approximation: KFW resends
``reasoning_content`` with tool calls, and code/tool output tokenizes very
differently from prose.  This module adapts the request shapes KFW actually
sends to DeepSeek's official tokenizer and V4 prompt encoder.

The API-reported ``usage.prompt_tokens`` is still the final authority.  This
local count is used before a request to reserve output space and decide when
history must be reduced.
"""
from __future__ import annotations

import threading
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from deepseek_tokenizer import encoding_dsv4

TOKENIZER_PATH = Path(__file__).resolve().parent / "deepseek_tokenizer" / "tokenizer.json"
IMAGE_TOKEN_CAP = 1024  # documented per-image cap for deepseek-flash

_TOKENIZER = None
_TOKENIZER_LOCK = threading.Lock()
_TOKENIZER_ERROR: Exception | None = None


class DeepSeekTokenizerUnavailable(RuntimeError):
    """Raised when the bundled tokenizer or its ``tokenizers`` package is missing."""


def _tokenizer():
    global _TOKENIZER, _TOKENIZER_ERROR
    if _TOKENIZER is not None:
        return _TOKENIZER
    with _TOKENIZER_LOCK:
        if _TOKENIZER is not None:
            return _TOKENIZER
        if _TOKENIZER_ERROR is not None:
            raise DeepSeekTokenizerUnavailable(str(_TOKENIZER_ERROR)) from _TOKENIZER_ERROR
        try:
            from tokenizers import Tokenizer

            _TOKENIZER = Tokenizer.from_file(str(TOKENIZER_PATH))
        except Exception as exc:  # missing package or corrupt asset
            _TOKENIZER_ERROR = exc
            raise DeepSeekTokenizerUnavailable(str(exc)) from exc
    return _TOKENIZER


def is_available() -> bool:
    """Return True when the bundled official tokenizer can be loaded."""
    try:
        _tokenizer()
        return True
    except DeepSeekTokenizerUnavailable:
        return False


def count_text(text: str | None) -> int:
    """Count raw text tokens, excluding tokenizer-added BOS/EOS.

    The V4 encoder renders the structural/special tokens itself, so enabling
    ``add_special_tokens`` here would double count BOS/EOS.
    """
    if not text:
        return 0
    return len(_tokenizer().encode(str(text), add_special_tokens=False).ids)


def _content_for_tokens(content: Any) -> tuple[str, int]:
    """Return text usable by the encoder and the number of image parts.

    DeepSeek documents a cap of 1024 tokens per image.  Image parts cannot be
    tokenized as text; charging the documented cap is conservative until the
    provider's settled prompt usage replaces the estimate.
    """
    if isinstance(content, str):
        return content, 0
    if isinstance(content, (list, tuple)):
        texts: list[str] = []
        images = 0
        for part in content:
            if isinstance(part, str):
                texts.append(part)
            elif isinstance(part, Mapping):
                kind = part.get("type") or ""
                if kind in ("text", "input_text"):
                    texts.append(str(part.get("text") or ""))
                elif kind in ("image_url", "input_image"):
                    images += 1
        return "\n".join(text for text in texts if text), images
    if content is None:
        return "", 0
    return str(content), 0


def _normalize_request(
    messages: list[dict[str, Any]] | tuple[dict[str, Any], ...],
    tools: list[dict[str, Any]] | None,
) -> tuple[list[dict[str, Any]], int]:
    """Copy a request into the string-content shape expected by the V4 encoder.

    Only fields read by the encoder are copied.  The caller's messages are
    never modified.  Top-level OpenAI ``tools`` are attached to the first
    system message exactly where the reference encoder renders tool schemas.
    """
    normalized: list[dict[str, Any]] = []
    image_tokens = 0
    for raw in messages or ():
        if not isinstance(raw, Mapping):
            continue
        msg = dict(raw)
        if "content" in msg:
            content, images = _content_for_tokens(msg.get("content"))
            msg["content"] = content
            image_tokens += images * IMAGE_TOKEN_CAP
        normalized.append(msg)
    if tools:
        tool_list = list(tools)
        for msg in normalized:
            if msg.get("role") == "system":
                msg["tools"] = tool_list
                break
        else:
            normalized.insert(0, {"role": "system", "content": "", "tools": tool_list})
    return normalized, image_tokens


def _thinking_mode(enable_thinking: bool) -> str:
    return "thinking" if enable_thinking else "chat"


def count_prompt_tokens(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    *,
    enable_thinking: bool = True,
    reasoning_effort: str | None = "max",
) -> int:
    """Count prompt tokens for one DeepSeek chat-completions request."""
    normalized, image_tokens = _normalize_request(messages, tools)
    rendered = encoding_dsv4.encode_messages(
        normalized,
        thinking_mode=_thinking_mode(enable_thinking),
        drop_thinking=True,
        reasoning_effort=reasoning_effort or "low",
    )
    return count_text(rendered) + image_tokens


def count_prompt_breakdown(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None = None,
    *,
    enable_thinking: bool = True,
    reasoning_effort: str | None = "max",
) -> dict[str, int]:
    """Return the exact total plus an approximate semantic breakdown.

    ``total`` is the encoder's prompt count (the value budgets must use).
    The four category rows price the visible fields with the same official
    tokenizer; a small residual for role/special-token scaffolding is assigned
    to ``conversation`` so the rows add up to the total.
    """
    normalized, image_tokens = _normalize_request(messages, tools)
    rendered = encoding_dsv4.encode_messages(
        normalized,
        thinking_mode=_thinking_mode(enable_thinking),
        drop_thinking=True,
        reasoning_effort=reasoning_effort or "low",
    )
    total = count_text(rendered) + image_tokens
    parts = {"system": 0, "definitions": 0, "tool_calls": 0, "conversation": 0}

    if tools:
        rendered_tools = encoding_dsv4.render_tools(encoding_dsv4.tools_from_openai_format(list(tools)))
        parts["definitions"] += count_text("\n\n" + rendered_tools)

    for raw, msg in zip(messages or (), normalized):
        if not isinstance(raw, Mapping):
            continue
        role = msg.get("role")
        content = msg.get("content")
        text, images = _content_for_tokens(raw.get("content"))
        content_count = count_text(text) + images * IMAGE_TOKEN_CAP
        if role == "system":
            parts["system"] += count_text(content) + images * IMAGE_TOKEN_CAP
        elif role == "user":
            parts["conversation"] += content_count
        elif role == "assistant":
            parts["conversation"] += count_text(content)
            parts["conversation"] += count_text(raw.get("reasoning_content") or "")
            for tc in raw.get("tool_calls") or []:
                fn = tc.get("function") or {}
                parts["tool_calls"] += count_text(fn.get("name") or "") + count_text(fn.get("arguments") or "")
        elif role == "tool":
            parts["tool_calls"] += content_count
        elif role == "developer":
            parts["system"] += content_count
    residual = max(0, total - sum(parts.values()))
    parts["conversation"] += residual
    parts["total"] = total
    return parts
