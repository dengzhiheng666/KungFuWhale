"""Provider list-price records for the main chat's non-token API calls.

The values mirror DeepSeek's published CNY list prices and are returned in the structured
``usage`` payloads attached to Agent tool results and local API responses. The frontend folds
them into the same session/message cost ledger as model tokens.
"""
from __future__ import annotations

from typing import Any

import config


def _price(key: str, promo: bool = False) -> float:
    row = (getattr(config, "DEEPSEEK_TOOL_PRICING", {}) or {}).get(key) or {}
    return float(row.get("promo_cny" if promo else "list_cny", 0.0) or 0.0)


def _round(value: float) -> float:
    return round(max(0.0, float(value or 0.0)), 8)


def tts_record(billed_chars: int, calls: int = 1) -> dict[str, Any]:
    chars = max(0, int(billed_chars or 0))
    return {
        "category": "tts",
        "calls": max(0, int(calls or 0)),
        "billedChars": chars,
        "cny": _round(chars / 10000.0 * _price("tts")),
        "promoCny": _round(chars / 10000.0 * _price("tts", promo=True)),
    }


def asr_record(billed_seconds: int, calls: int = 1) -> dict[str, Any]:
    seconds = max(0, int(billed_seconds or 0))
    return {
        "category": "asr",
        "calls": max(0, int(calls or 0)),
        "billedSeconds": seconds,
        "cny": _round(seconds / 3600.0 * _price("asr")),
        "promoCny": _round(seconds / 3600.0 * _price("asr", promo=True)),
    }


def ocr_record(pages: int, calls: int = 1) -> dict[str, Any]:
    count = max(0, int(pages or 0))
    return {
        "category": "ocr",
        "calls": max(0, int(calls or 0)),
        "pages": count,
        "cny": _round(count / 1000.0 * _price("ocr")),
        "promoCny": _round(count / 1000.0 * _price("ocr", promo=True)),
    }


def web_record(kind: str, calls: int = 1) -> dict[str, Any]:
    key = "fetch" if str(kind or "").lower() == "fetch" else "search"
    count = max(0, int(calls or 0))
    return {
        "category": "web",
        "kind": key,
        "calls": count,
        "cny": _round(count / 1000.0 * _price(key)),
        "promoCny": _round(count / 1000.0 * _price(key, promo=True)),
    }


def llm_usage_from_response(response: Any) -> dict[str, Any]:
    """Extract provider token usage (including cache-hit fields when present)."""
    if isinstance(response, dict):
        usage = response.get("usage") if "usage" in response else response
    else:
        usage = getattr(response, "usage", None)
    if isinstance(usage, dict):
        get = lambda key: usage.get(key)
    else:
        get = lambda key: getattr(usage, key, None) if usage is not None else None
    prompt = int(get("prompt_tokens") or 0)
    completion = int(get("completion_tokens") or 0)
    total = int(get("total_tokens") or 0) or (prompt + completion)
    return {
        "prompt_tokens": prompt,
        "completion_tokens": completion,
        "total_tokens": total,
        "prompt_cache_hit_tokens": int(get("prompt_cache_hit_tokens") or 0),
        "prompt_cache_miss_tokens": int(get("prompt_cache_miss_tokens") or 0),
    }
