# -*- coding: utf-8 -*-
"""MiniMax regional client for Video Studio.

Two independent platforms are supported and must never share credentials:

* ``us`` -> https://api.minimax.io (USD)
* ``cn`` -> https://api.minimax.cn (CNY)

Keys may come from environment / .env (``MINIMAX_API_KEY_US``, ``MINIMAX_API_KEY_CN``
and optional ``MINIMAX_ADMIN_KEY_US`` / ``MINIMAX_ADMIN_KEY_CN``) or from runtime
overrides entered in Settings. Runtime values live in memory only.
"""
from __future__ import annotations

import os
import re
import time
from pathlib import Path
from typing import Any

import requests

try:
    import config  # noqa: F401  (loads .env into os.environ as a side effect)
except Exception:  # pragma: no cover - makes the module importable in isolation
    pass


class MinimaxError(Exception):
    """A user-presentable MiniMax error."""

    def __init__(self, message: str, *, kind: str = "provider", status: int | None = None,
                 code: str | None = None, detail: Any = None):
        super().__init__(message)
        self.message = message
        self.kind = kind
        self.status = status
        self.code = code
        self.detail = detail


REGIONS: dict[str, dict[str, Any]] = {
    "us": {
        "id": "us",
        "label": "US / Global",
        "short": "US",
        "currency": "USD",
        "symbol": "$",
        "base_url": "https://api.minimax.io",
        "env_key": "MINIMAX_API_KEY_US",
        "env_admin": "MINIMAX_ADMIN_KEY_US",
        "docs_url": "https://platform.minimax.io/docs/api-reference/api-overview",
        "video_docs_url": "https://platform.minimax.io/docs/api-reference/video-generation-v2-create",
        "keys_url": "https://platform.minimax.io/console/keys",
        "recharge_url": "https://platform.minimax.io/console/recharge-records",
        "audio_console_url": "https://www.minimax.io/audio",
    },
    "cn": {
        "id": "cn",
        "label": "China / 中文",
        "short": "CN",
        "currency": "CNY",
        "symbol": "¥",
        "base_url": "https://api.minimax.cn",
        "env_key": "MINIMAX_API_KEY_CN",
        "env_admin": "MINIMAX_ADMIN_KEY_CN",
        "docs_url": "https://platform.minimax.cn/docs/api-reference/api-overview",
        "video_docs_url": "https://platform.minimax.cn/docs/guides/video-generation",
        "keys_url": "https://platform.minimax.cn/console/keys",
        "recharge_url": "https://platform.minimax.cn/console/recharge-records",
        "audio_console_url": "https://www.minimaxi.com/audio",
    },
}


SPEECH_MODELS: dict[str, dict[str, Any]] = {
    "speech-2.8-turbo": {"label": "Speech 2.8 Turbo", "tier": "Fast & economical", "languages": "40 languages"},
    "speech-2.8-hd": {"label": "Speech 2.8 HD", "tier": "Natural, expressive", "languages": "40 languages"},
    "speech-2.6-turbo": {"label": "Speech 2.6 Turbo", "tier": "Previous generation", "languages": "40 languages"},
    "speech-2.6-hd": {"label": "Speech 2.6 HD", "tier": "Previous generation", "languages": "40 languages"},
    "speech-02-turbo": {"label": "Speech 02 Turbo", "tier": "Legacy", "languages": "Multilingual"},
    "speech-02-hd": {"label": "Speech 02 HD", "tier": "Legacy", "languages": "Multilingual"},
}

IMAGE_MODELS: dict[str, dict[str, Any]] = {
    "MiniMax-H3-Image": {"label": "H3 Image", "tier": "Quality"},
    "MiniMax-H3-Image-Highspeed": {"label": "H3 Image Highspeed", "tier": "Faster"},
}

# Curated from MiniMax's published system voice list. More voices are available
# in the console; these cover the bilingual K-12 cast and narration defaults.
SYSTEM_VOICES: list[dict[str, str]] = [
    {"id": "Chinese (Mandarin)_Warm_Girl", "name": "Warm Girl · 温暖女孩", "lang": "zh"},
    {"id": "Chinese (Mandarin)_Crisp_Girl", "name": "Crisp Girl · 清脆女孩", "lang": "zh"},
    {"id": "Chinese (Mandarin)_Pure-hearted_Boy", "name": "Pure-hearted Boy · 纯真男孩", "lang": "zh"},
    {"id": "Chinese (Mandarin)_Cute_Spirit", "name": "Cute Spirit · 萌趣童声", "lang": "zh"},
    {"id": "Chinese (Mandarin)_Gentleman", "name": "Gentleman · 温润男声", "lang": "zh"},
    {"id": "Chinese (Mandarin)_Sincere_Adult", "name": "Sincere Adult · 真挚成年", "lang": "zh"},
    {"id": "Chinese (Mandarin)_Warm_Bestie", "name": "Warm Bestie · 温暖闺蜜", "lang": "zh"},
    {"id": "Chinese (Mandarin)_Gentle_Youth", "name": "Gentle Youth · 温柔青年", "lang": "zh"},
    {"id": "Chinese (Mandarin)_Lyrical_Voice", "name": "Lyrical Voice · 抒情旁白", "lang": "zh"},
    {"id": "Chinese (Mandarin)_IntellectualGirl", "name": "Intellectual Girl · 知性女声", "lang": "zh"},
    {"id": "Chinese (Mandarin)_Kind-hearted_Elder", "name": "Kind-hearted Elder · 慈祥长者", "lang": "zh"},
    {"id": "Chinese (Mandarin)_News_Anchor", "name": "News Anchor · 新闻主播", "lang": "zh"},
    {"id": "English_expressive_narrator", "name": "Expressive Narrator", "lang": "en"},
    {"id": "English_Graceful_Lady", "name": "Graceful Lady", "lang": "en"},
    {"id": "English_Trustworth_Man", "name": "Trustworthy Man", "lang": "en"},
    {"id": "English_WiseScholar", "name": "Wise Scholar", "lang": "en"},
    {"id": "English_Kind-heartedGirl", "name": "Kind-hearted Girl", "lang": "en"},
    {"id": "English_PlayfulGirl", "name": "Playful Girl", "lang": "en"},
    {"id": "English_Wiselady", "name": "Wise Lady", "lang": "en"},
    {"id": "English_WhimsicalGirl", "name": "Whimsical Girl", "lang": "en"},
]

_RATIOS = ("adaptive", "21:9", "16:9", "4:3", "1:1", "3:4", "9:16")


def _video_models(region: str) -> dict[str, dict[str, Any]]:
    """Capability + estimated price table by region.

    Verified against the public docs on 2026-12-17. Prices are estimates in the
    account currency; the actual bill comes from the provider's usage data.
    """
    if region == "cn":
        return {
            "MiniMax-H3": {
                "label": "H3 · Quality", "description": "Flagship multimodal video generation.",
                "resolutions": {"768P": 0.50, "2K": 0.80},
                "min_duration": 4, "max_duration": 15, "prompt_expansion": False,
                "best_for": "Final hero shots, rich motion and reference-guided scenes.",
            },
            "MiniMax-H3-Highspeed": {
                "label": "H3 Highspeed", "description": "Balanced quality and speed.",
                "resolutions": {"480P": 0.26, "768P": 0.40},
                "min_duration": 4, "max_duration": 15, "prompt_expansion": False,
                "best_for": "Everyday B-roll and approved previews.",
            },
            "MiniMax-H3-Lite": {
                "label": "H3 Lite", "description": "Lowest-cost exploration model.",
                "resolutions": {"480P": 0.16, "768P": 0.26},
                "min_duration": 4, "max_duration": 15, "prompt_expansion": False,
                "best_for": "Animatics, drafts and rapid iteration.",
            },
            "MiniMax-H3-Max": {
                "label": "H3 Max", "description": "Extended model for reference-heavy scenes.",
                "resolutions": {"480P": 0.33, "768P": 0.50},
                "min_duration": 5, "max_duration": 15, "prompt_expansion": True,
                "best_for": "Longer prompt control and multi-reference scenes.",
            },
        }
    return {
        "MiniMax-H3": {
            "label": "H3 · Quality", "description": "Flagship multimodal video generation.",
            "resolutions": {"480P": 0.038, "768P": 0.08, "2K": 0.13},
            "min_duration": 4, "max_duration": 15, "prompt_expansion": False,
            "best_for": "Final hero shots, rich motion and reference-guided scenes.",
        },
        "MiniMax-H3-Highspeed": {
            "label": "H3 Highspeed", "description": "Balanced quality and speed.",
            "resolutions": {"480P": 0.04, "768P": 0.06},
            "min_duration": 4, "max_duration": 15, "prompt_expansion": False,
            "best_for": "Everyday B-roll and approved previews.",
        },
        "MiniMax-H3-Lite": {
            "label": "H3 Lite", "description": "Lowest-cost exploration model.",
            "resolutions": {"480P": 0.025, "768P": 0.04},
            "min_duration": 4, "max_duration": 15, "prompt_expansion": False,
            "best_for": "Animatics, drafts and rapid iteration.",
        },
        "MiniMax-H3-Max": {
            "label": "H3 Max", "description": "Extended model with 1080P and prompt expansion.",
            "resolutions": {"480P": 0.05, "768P": 0.08, "1080P": 0.16},
            "min_duration": 5, "max_duration": 15, "prompt_expansion": True,
            "best_for": "1080P delivery and longer prompt control.",
        },
        "MiniMax-H3-Max-Turbo": {
            "label": "H3 Max Turbo", "description": "Faster, lower-cost extended model.",
            "resolutions": {"480P": 0.025, "768P": 0.04, "1080P": 0.08},
            "min_duration": 5, "max_duration": 15, "prompt_expansion": True,
            "best_for": "Budget 1080P shots.",
        },
        "MiniMax-H3-MG": {
            "label": "H3 MG", "description": "Third-party hosted H3 with 2K output.",
            "resolutions": {"768P": 0.04, "2K": 0.10},
            "min_duration": 4, "max_duration": 15, "prompt_expansion": False,
            "best_for": "Cross-provider comparison and 2K drafts.",
        },
        "MiniMax-H3-NC": {
            "label": "H3 NC", "description": "Third-party hosted fast H3 for previews.",
            "resolutions": {"480P": 0.022, "768P": 0.03},
            "min_duration": 4, "max_duration": 15, "prompt_expansion": False,
            "best_for": "Very low-cost previews.",
        },
    }


_SPEECH_PRICES: dict[str, dict[str, float]] = {
    "us": {m: (100.0 if m.endswith("-hd") or m.startswith("speech-02-hd") else 60.0) for m in SPEECH_MODELS},
    "cn": {m: (350.0 if m.endswith("-hd") or m.startswith("speech-02-hd") else 200.0) for m in SPEECH_MODELS},
}
_SPEECH_PRICES["us"]["speech-2.8-hd"] = 100.0
_SPEECH_PRICES["us"]["speech-2.8-turbo"] = 60.0
_SPEECH_PRICES["cn"]["speech-2.8-hd"] = 350.0
_SPEECH_PRICES["cn"]["speech-2.8-turbo"] = 200.0

_VOICE_FEES = {"us": {"clone": 1.50, "design": 3.00}, "cn": {"clone": 9.90, "design": 9.90}}
_IMAGE_TYPICAL = {
    "us": {"MiniMax-H3-Image": 0.025, "MiniMax-H3-Image-Highspeed": 0.04},
    "cn": {"MiniMax-H3-Image": 0.18, "MiniMax-H3-Image-Highspeed": 0.30},
}

_RUNTIME: dict[str, dict[str, str]] = {"us": {}, "cn": {}}
_RUNTIME_SET: dict[str, set[str]] = {"us": set(), "cn": set()}


def _need_region(region: str) -> str:
    key = str(region or "").strip().lower()
    if key not in REGIONS:
        raise MinimaxError("Unknown MiniMax region.", kind="validation")
    return key


def currency(region: str) -> str:
    return REGIONS[_need_region(region)]["currency"]


def symbol(region: str) -> str:
    return REGIONS[_need_region(region)]["symbol"]


def _env_value(region: str, kind: str) -> str:
    name = REGIONS[region]["env_admin" if kind == "admin" else "env_key"]
    return str(os.environ.get(name) or "").strip()


def get_credential(region: str, kind: str = "api") -> str:
    region = _need_region(region)
    if kind in _RUNTIME_SET[region]:
        return _RUNTIME[region].get(kind, "")
    return _env_value(region, kind)


def set_credential(region: str, kind: str, value: str | None = None, *,
                   use_env: bool = False) -> None:
    """Set a runtime credential override, or pass use_env=True to fall back to .env."""
    region = _need_region(region)
    if kind not in ("api", "admin"):
        raise MinimaxError("Unknown credential kind.", kind="validation")
    if use_env:
        _RUNTIME_SET[region].discard(kind)
        _RUNTIME[region].pop(kind, None)
        return
    _RUNTIME[region][kind] = str(value or "").strip()
    _RUNTIME_SET[region].add(kind)


def _credential_info(region: str, kind: str) -> dict[str, Any]:
    value = get_credential(region, kind)
    if not value:
        return {"configured": False, "source": "none"}
    return {
        "configured": True,
        "source": "runtime" if kind in _RUNTIME_SET[region] else "env",
        "hint": ("••••" + value[-4:]) if len(value) >= 4 else "••••",
    }


def region_status(region: str) -> dict[str, Any]:
    region = _need_region(region)
    info = REGIONS[region]
    return {
        "id": region, "label": info["label"], "short": info["short"],
        "currency": info["currency"], "symbol": info["symbol"], "base_url": info["base_url"],
        "docs_url": info["docs_url"], "video_docs_url": info["video_docs_url"],
        "keys_url": info["keys_url"], "recharge_url": info["recharge_url"],
        "audio_console_url": info["audio_console_url"],
        "api_key": _credential_info(region, "api"),
        "admin_key": _credential_info(region, "admin"),
    }


def all_region_statuses() -> dict[str, Any]:
    return {"regions": [region_status("us"), region_status("cn")]}


def get_capabilities(region: str) -> dict[str, Any]:
    region = _need_region(region)
    info = REGIONS[region]
    video = _video_models(region)
    for model, spec in video.items():
        spec["id"] = model
        spec["currency"] = info["currency"]
        spec["symbol"] = info["symbol"]
        spec["pricing_unit"] = "per output second"
    speech = {k: {**v, "id": k, "currency": info["currency"],
                  "price_per_million_chars": _SPEECH_PRICES[region][k]} for k, v in SPEECH_MODELS.items()}
    images = {k: {**v, "id": k, "currency": info["currency"],
                  "typical_image_price": _IMAGE_TYPICAL[region][k]} for k, v in IMAGE_MODELS.items()}
    return {
        "region": region, "label": info["label"], "currency": info["currency"],
        "symbol": info["symbol"], "video": video, "speech": speech, "image": images,
        "music": {
            "available_to": "legacy_paying_accounts_only",
            "models": ["music-3.0", "music-2.6", "music-cover"],
            "note": "MiniMax's current docs limit paid music generation to existing paying users.",
            "audio_console_url": info["audio_console_url"],
        },
        "ratios": list(_RATIOS),
        "voice_fees": dict(_VOICE_FEES[region]),
        "verified_at": "2026-12-17",
        "pricing_note": "Estimates in account currency; actual charges come from provider usage. Input media may add charges.",
    }


def billable_chars(text: str) -> int:
    """Approximate MiniMax's character billing count (CJK counts as two)."""
    total = 0
    for ch in str(text or ""):
        total += 2 if "\u3400" <= ch <= "\u9fff" or "\uf900" <= ch <= "\ufaff" else 1
    return total


def _money(region: str, amount: float | None) -> dict[str, Any]:
    return {"amount": round(amount, 4) if amount is not None else None,
            "currency": currency(region), "symbol": symbol(region), "approximate": True}


def estimate_video_cost(region: str, model: str, resolution: str, duration: float) -> dict[str, Any]:
    region = _need_region(region)
    spec = _video_models(region).get(model)
    if not spec or resolution not in spec["resolutions"]:
        return _money(region, None)
    return _money(region, float(spec["resolutions"][resolution]) * max(0.0, float(duration or 0)))


def estimate_speech_cost(region: str, model: str, text: str) -> dict[str, Any]:
    region = _need_region(region)
    rate = _SPEECH_PRICES[region].get(model)
    if rate is None:
        return _money(region, None)
    return _money(region, billable_chars(text) / 1_000_000.0 * rate)


def estimate_music_cost(region: str) -> dict[str, Any]:
    region = _need_region(region)
    return _money(region, 0.15 if region == "us" else 1.05)


def validate_video_request(region: str, model: str, resolution: str, duration: Any,
                           ratio: str = "16:9") -> None:
    region = _need_region(region)
    spec = _video_models(region).get(model)
    if not spec:
        raise MinimaxError("Model %s is not available in the %s region." % (model, REGIONS[region]["label"]),
                           kind="validation")
    if resolution not in spec["resolutions"]:
        allowed = " / ".join(spec["resolutions"])
        raise MinimaxError("%s in %s supports %s, not %s." %
                           (model, REGIONS[region]["label"], allowed, resolution), kind="validation")
    try:
        value = int(duration)
    except Exception:
        raise MinimaxError("Duration must be a whole number of seconds.", kind="validation")
    if value != float(duration):
        raise MinimaxError("Duration must be a whole number of seconds.", kind="validation")
    if not (spec["min_duration"] <= value <= spec["max_duration"]):
        raise MinimaxError("%s supports %d–%d second clips." %
                           (model, spec["min_duration"], spec["max_duration"]), kind="validation")
    if ratio not in _RATIOS:
        raise MinimaxError("Unsupported aspect ratio.", kind="validation")


def _err_message(body: Any, status: int, text: str = "") -> tuple[str, str | None]:
    if isinstance(body, dict):
        err = body.get("error")
        if isinstance(err, dict):
            msg = str(err.get("message") or err.get("type") or "Request failed")
            code = None
            m = re.search(r"\((\d+)\)\s*$", msg)
            if m:
                code = m.group(1)
            return msg, code
        base = body.get("base_resp")
        if isinstance(base, dict) and base.get("status_code") not in (0, None):
            return str(base.get("status_msg") or "Request failed"), str(base.get("status_code"))
    return (text or "Request failed")[:500], None


def _friendly_http_error(region: str, status: int, msg: str, code: str | None) -> MinimaxError:
    label = REGIONS[region]["label"]
    if status == 401 or code in ("1004", "2049"):
        return MinimaxError("MiniMax %s rejected the API key. Check it in Video Studio settings." % label,
                            kind="auth", status=status, code=code)
    if status == 403 and code == "token_type_mismatch" or "not an admin key" in msg.lower():
        return MinimaxError("That is not an Admin Key. Balance needs a separate Admin Key; inference keys cannot read it.",
                            kind="admin_key_mismatch", status=status, code=code)
    if status == 402 or code in ("1008", "2053", "2067", "2068"):
        return MinimaxError("MiniMax %s reports insufficient balance, credits or plan access for this model." % label,
                            kind="billing", status=status, code=code)
    if status == 429:
        return MinimaxError("MiniMax %s is rate-limiting requests. Wait a moment before retrying." % label,
                            kind="rate_limit", status=status, code=code)
    if status == 422:
        return MinimaxError("MiniMax %s blocked this content (safety check). Try a clearer, safer prompt or reference." % label,
                            kind="content", status=status, code=code)
    return MinimaxError("MiniMax %s: %s" % (label, msg), kind="provider", status=status, code=code)


def _request_json(method: str, url: str, *, headers: dict[str, str],
                  payload: dict[str, Any] | None = None, timeout: tuple[int, int] = (10, 90)) -> Any:
    """Single HTTP attempt. No automatic retries: paid requests are non-idempotent."""
    try:
        response = requests.request(method, url, headers=headers, json=payload, timeout=timeout)
    except requests.RequestException as exc:
        raise MinimaxError("Could not reach the MiniMax API (%s). No automatic retry was attempted." %
                           type(exc).__name__, kind="network")
    try:
        body = response.json()
    except ValueError:
        body = None
    if response.status_code >= 400:
        msg, code = _err_message(body, response.status_code, response.text[:500])
        raise _friendly_http_error(_region_from_url(url), response.status_code, msg, code)
    if body is None:
        raise MinimaxError("MiniMax returned a non-JSON response.", kind="provider", status=response.status_code)
    return body


def _region_from_url(url: str) -> str:
    return "cn" if "minimax.cn" in url else "us"


def _api_headers(region: str) -> dict[str, str]:
    key = get_credential(region, "api")
    if not key:
        raise MinimaxError("No MiniMax API key is configured for %s. Add one in Settings." %
                           REGIONS[region]["label"], kind="no_key")
    return {"Authorization": "Bearer " + key, "Content-Type": "application/json", "Accept": "application/json"}


def _admin_headers(region: str) -> dict[str, str]:
    key = get_credential(region, "admin")
    if not key:
        raise MinimaxError("No Admin Key is configured for %s. Balance monitoring needs a separate Admin Key." %
                           REGIONS[region]["label"], kind="no_admin_key")
    return {"Authorization": "Bearer " + key, "Accept": "application/json"}


def _base_check(body: Any, region: str) -> None:
    base = body.get("base_resp") if isinstance(body, dict) else None
    if isinstance(base, dict) and base.get("status_code") not in (0, None):
        msg = str(base.get("status_msg") or "Request failed")
        code = str(base.get("status_code"))
        status = 401 if code in ("1004", "2049") else 400
        raise _friendly_http_error(region, status, msg, code)


def synthesize_speech(region: str, *, text: str, voice_id: str, model: str = "speech-2.8-turbo",
                      speed: float = 1.0, pitch: int = 0, volume: float = 1.0,
                      language_boost: str | None = None, sample_rate: int = 32000,
                      bitrate: int = 128000) -> dict[str, Any]:
    region = _need_region(region)
    if not str(text or "").strip():
        raise MinimaxError("Nothing to synthesize.", kind="validation")
    if len(text) > 10000:
        raise MinimaxError("Synchronous TTS accepts fewer than 10,000 characters per request.", kind="validation")
    if model not in SPEECH_MODELS:
        raise MinimaxError("Unsupported speech model for this build.", kind="validation")
    voice_id = str(voice_id or "").strip()
    if not voice_id:
        raise MinimaxError("Choose a voice first.", kind="validation")
    voice_setting: dict[str, Any] = {
        "voice_id": voice_id, "speed": max(0.5, min(2.0, float(speed))),
        "pitch": max(-12, min(12, int(pitch))), "vol": max(0.1, min(10.0, float(volume))),
    }
    payload: dict[str, Any] = {
        "model": model, "text": text, "stream": False, "output_format": "hex",
        "voice_setting": voice_setting,
        "audio_setting": {"sample_rate": sample_rate, "bitrate": bitrate, "format": "mp3",
                          "channel": 1},
    }
    if language_boost:
        payload["language_boost"] = language_boost
    body = _request_json("POST", REGIONS[region]["base_url"] + "/v1/t2a_v2",
                         headers=_api_headers(region), payload=payload, timeout=(10, 120))
    _base_check(body, region)
    data = body.get("data") if isinstance(body, dict) else None
    audio_hex = data.get("audio") if isinstance(data, dict) else None
    if not isinstance(audio_hex, str) or not audio_hex:
        raise MinimaxError("MiniMax returned no audio data.", kind="provider")
    try:
        audio = bytes.fromhex(audio_hex)
    except ValueError:
        raise MinimaxError("MiniMax returned invalid audio data.", kind="provider")
    info = body.get("extra_info") or {}
    return {
        "audio": audio, "format": info.get("audio_format") or "mp3",
        "duration_ms": info.get("audio_length") or 0, "usage_characters": info.get("usage_characters"),
        "audio_size": info.get("audio_size") or len(audio), "trace_id": body.get("trace_id"),
        "model": model, "voice_id": voice_id, "region": region,
    }


def create_video_task(region: str, payload: dict[str, Any]) -> str:
    """Submit one V2 video task and return task_id. Caller is responsible for approval."""
    region = _need_region(region)
    if not isinstance(payload, dict):
        raise MinimaxError("Invalid video request.", kind="validation")
    content = payload.get("content")
    if not isinstance(content, list) or not any(
        isinstance(item, dict) and item.get("type") == "text" and str(item.get("text", "")).strip()
        for item in content
    ):
        raise MinimaxError("Every MiniMax video request needs a non-empty text prompt.", kind="validation")
    model = str(payload.get("model") or "")
    resolution = str(payload.get("resolution") or "")
    ratio = str(payload.get("ratio") or "16:9")
    validate_video_request(region, model, resolution, payload.get("duration"), ratio)
    if len(content) > 1 + 12:
        raise MinimaxError("MiniMax accepts at most 12 reference files alongside the prompt.", kind="validation")
    roles = [str(i.get("role") or "") for i in content if isinstance(i, dict) and i.get("type") != "text"]
    if any(r.startswith("reference_") for r in roles) and any(r in ("first_frame", "last_frame") for r in roles):
        raise MinimaxError("Image-to-video frames cannot be mixed with reference media in one MiniMax request.",
                           kind="validation")
    if not any(r.startswith("reference_") for r in roles) and ratio == "adaptive" and len(content) == 1:
        raise MinimaxError("Text-to-video needs an explicit aspect ratio (not adaptive).", kind="validation")
    body = _request_json("POST", REGIONS[region]["base_url"] + "/v2/video_generation",
                         headers=_api_headers(region), payload=payload, timeout=(10, 90))
    task_id = body.get("task_id") if isinstance(body, dict) else None
    if not isinstance(task_id, str) or not task_id:
        raise MinimaxError("MiniMax accepted the request but returned no task id.", kind="provider")
    return task_id


def query_video_task(region: str, task_id: str) -> dict[str, Any]:
    region = _need_region(region)
    url = REGIONS[region]["base_url"] + "/v2/query/video_generation/" + str(task_id)
    body = _request_json("GET", url, headers=_api_headers(region), timeout=(10, 45))
    task = body.get("task") if isinstance(body, dict) else None
    if not isinstance(task, dict):
        task = body if isinstance(body, dict) and "status" in body else None
    if not isinstance(task, dict):
        raise MinimaxError("MiniMax returned an unexpected task response.", kind="provider")
    return task


def cancel_video_task(region: str, task_id: str) -> dict[str, Any]:
    """Cancel a queued task, or delete a succeeded/failed task record (per docs)."""
    region = _need_region(region)
    url = REGIONS[region]["base_url"] + "/v2/video_generation/" + str(task_id)
    body = _request_json("DELETE", url, headers=_api_headers(region), timeout=(10, 45))
    return body if isinstance(body, dict) else {}


def generate_image(region: str, *, prompt: str, model: str = "MiniMax-H3-Image",
                   size: str = "auto", aspect_ratio: str | None = None,
                   area: str | None = None, output_format: str = "png") -> dict[str, Any]:
    region = _need_region(region)
    if model not in IMAGE_MODELS:
        raise MinimaxError("Unsupported image model for this build.", kind="validation")
    if not str(prompt or "").strip():
        raise MinimaxError("Describe the image to generate.", kind="validation")
    payload: dict[str, Any] = {
        "model": model, "prompt": prompt, "n": 1, "size": size or "auto",
        "output_format": output_format, "response_format": "url",
    }
    if payload["size"] == "auto":
        if aspect_ratio:
            payload["aspect_ratio"] = aspect_ratio
        if area:
            payload["area"] = area
    body = _request_json("POST", REGIONS[region]["base_url"] + "/v1/images/generations",
                         headers=_api_headers(region), payload=payload, timeout=(10, 600))
    data = body.get("data") if isinstance(body, dict) else None
    first = data[0] if isinstance(data, list) and data else None
    if not isinstance(first, dict) or not first.get("url"):
        detail = (first or {}).get("error") if isinstance(first, dict) else None
        raise MinimaxError("Image generation failed: %s" % ((detail or {}).get("message") or "no image returned"),
                           kind="provider")
    return {"url": first["url"], "size": first.get("size"), "revised_prompt": first.get("revised_prompt"),
            "usage": body.get("usage"), "request_id": body.get("request_id"), "model": model, "region": region}


def edit_image(region: str, *, prompt: str, images: list[str],
               model: str = "MiniMax-H3-Image", size: str = "auto",
               aspect_ratio: str | None = None, area: str | None = None,
               output_format: str = "jpeg") -> dict[str, Any]:
    """Generate a new keyframe from 1–16 reference images via MiniMax H3 Image Edits.

    ``images`` contains data URLs or public provider URLs. This synchronous POST
    is non-idempotent and is deliberately never retried automatically.
    """
    region = _need_region(region)
    if model not in IMAGE_MODELS:
        raise MinimaxError("Unsupported image model for this build.", kind="validation")
    if not str(prompt or "").strip():
        raise MinimaxError("Describe the image to generate.", kind="validation")
    refs = [str(x) for x in (images or []) if str(x or "").strip()]
    if not (1 <= len(refs) <= 16):
        raise MinimaxError("MiniMax image edits need 1–16 reference images.", kind="validation")
    payload: dict[str, Any] = {
        "model": model, "prompt": prompt, "images": [{"image_url": x} for x in refs],
        "n": 1, "size": size or "auto", "output_format": output_format, "response_format": "url",
    }
    if payload["size"] == "auto":
        if aspect_ratio:
            payload["aspect_ratio"] = aspect_ratio
        if area:
            payload["area"] = area
    body = _request_json("POST", REGIONS[region]["base_url"] + "/v1/images/edits",
                         headers=_api_headers(region), payload=payload, timeout=(10, 600))
    _base_check(body, region)
    data = body.get("data") if isinstance(body, dict) else None
    first = data[0] if isinstance(data, list) and data else None
    if not isinstance(first, dict) or not first.get("url"):
        detail = (first or {}).get("error") if isinstance(first, dict) else None
        raise MinimaxError("Image edit failed: %s" % ((detail or {}).get("message") or "no image returned"),
                           kind="provider")
    return {"url": first["url"], "size": first.get("size"), "revised_prompt": first.get("revised_prompt"),
            "usage": body.get("usage"), "request_id": body.get("request_id"), "model": model, "region": region}


def download_url(url: str, dest: Path, *, timeout: tuple[int, int] = (15, 180),
                 attempts: int = 4, backoff_seconds: float = 1.5) -> int:
    """Download a time-limited provider URL. Never sends the MiniMax API key.

    This is a safe idempotent GET after a paid task has already completed, so
    transient CDN 5xx responses (for example an HTTP 504 gateway timeout) are
    retried with backoff. GET retries do not create or re-bill a generation.
    """
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tries = max(1, int(attempts))
    last: MinimaxError | None = None
    for attempt in range(1, tries + 1):
        try:
            dest.unlink(missing_ok=True)
        except OSError:
            pass
        response = None
        try:
            response = requests.get(url, stream=True, timeout=timeout)
            status = response.status_code
            if status >= 400:
                retryable = status in (408, 425, 429) or status >= 500
                last = MinimaxError("Generated file download failed (HTTP %d)." % status,
                                    kind="provider", status=status)
                if retryable and attempt < tries:
                    response.close()
                    time.sleep(max(0.0, float(backoff_seconds)) * (2 ** (attempt - 1)))
                    continue
                raise last
            size = 0
            with dest.open("wb") as handle:
                for chunk in response.iter_content(chunk_size=256 * 1024):
                    if chunk:
                        handle.write(chunk)
                        size += len(chunk)
            if size == 0:
                last = MinimaxError("The provider returned an empty file.", kind="provider")
                if attempt < tries:
                    time.sleep(max(0.0, float(backoff_seconds)) * (2 ** (attempt - 1)))
                    continue
                raise last
            return size
        except MinimaxError as exc:
            last = exc
            if attempt >= tries or not (exc.kind == "provider" and exc.status is None):
                raise
            time.sleep(max(0.0, float(backoff_seconds)) * (2 ** (attempt - 1)))
        except requests.RequestException as exc:
            last = MinimaxError("Could not download the generated file (%s)." % type(exc).__name__, kind="network")
            if attempt >= tries:
                raise last
            time.sleep(max(0.0, float(backoff_seconds)) * (2 ** (attempt - 1)))
        except Exception:
            try:
                dest.unlink(missing_ok=True)
            except OSError:
                pass
            if attempt >= tries:
                raise
            time.sleep(max(0.0, float(backoff_seconds)) * (2 ** (attempt - 1)))
        finally:
            if response is not None:
                try:
                    response.close()
                except Exception:
                    pass
    raise last or MinimaxError("Generated file download failed.", kind="provider")


def get_balance(region: str) -> dict[str, Any]:
    """Read pay-as-you-go balance using a separate Admin Key (Admin API beta)."""
    region = _need_region(region)
    body = _request_json("GET", REGIONS[region]["base_url"] + "/v1/admin/balance",
                         headers=_admin_headers(region), timeout=(10, 30))
    if not isinstance(body, dict):
        raise MinimaxError("Unexpected balance response.", kind="provider")
    return body


def upload_file(region: str, path: str | Path, *, purpose: str = "voice_clone",
                filename: str | None = None) -> dict[str, Any]:
    """Upload a file for voice cloning / prompt audio (multipart, one attempt)."""
    region = _need_region(region)
    file_path = Path(path)
    if not file_path.is_file():
        raise MinimaxError("The file to upload does not exist.", kind="validation")
    if purpose not in ("voice_clone", "prompt_audio"):
        raise MinimaxError("Unsupported upload purpose in this build.", kind="validation")
    if file_path.stat().st_size > 20 * 1024 * 1024:
        raise MinimaxError("Voice cloning audio must be 20 MB or smaller.", kind="validation")
    if file_path.suffix.lower() not in (".mp3", ".m4a", ".wav"):
        raise MinimaxError("Voice cloning accepts mp3, m4a or wav audio.", kind="validation")
    key = get_credential(region, "api")
    if not key:
        raise MinimaxError("No MiniMax API key is configured for %s." % REGIONS[region]["label"], kind="no_key")
    try:
        with file_path.open("rb") as handle:
            response = requests.post(
                REGIONS[region]["base_url"] + "/v1/files/upload",
                headers={"Authorization": "Bearer " + key, "Accept": "application/json"},
                data={"purpose": purpose},
                files={"file": (filename or file_path.name, handle,
                                "audio/mpeg" if file_path.suffix.lower() == ".mp3" else "application/octet-stream")},
                timeout=(10, 120),
            )
    except requests.RequestException as exc:
        raise MinimaxError("Could not upload audio (%s)." % type(exc).__name__, kind="network")
    try:
        body = response.json()
    except ValueError:
        body = None
    if response.status_code >= 400:
        msg, code = _err_message(body, response.status_code, response.text[:500])
        raise _friendly_http_error(region, response.status_code, msg, code)
    _base_check(body, region)
    file_info = body.get("file") if isinstance(body, dict) else None
    if not isinstance(file_info, dict) or not file_info.get("file_id"):
        raise MinimaxError("Upload succeeded without a file id.", kind="provider")
    return file_info


def clone_voice(region: str, *, file_id: int | str, voice_id: str,
                preview_text: str | None = None, model: str = "speech-2.8-turbo",
                language_boost: str | None = "Chinese",
                need_noise_reduction: bool = True, need_volume_normalization: bool = True) -> dict[str, Any]:
    region = _need_region(region)
    if not re.match(r"^[A-Za-z][A-Za-z0-9_-]{7,255}$", voice_id or "") or voice_id.endswith(("-", "_")):
        raise MinimaxError("Voice ID must be 8–256 characters, start with a letter, and use only letters, digits, - or _.",
                           kind="validation")
    payload: dict[str, Any] = {
        "file_id": file_id, "voice_id": voice_id,
        "need_noise_reduction": bool(need_noise_reduction),
        "need_volume_normalization": bool(need_volume_normalization),
        "aigc_watermark": False,
    }
    if language_boost:
        payload["language_boost"] = language_boost
    if preview_text:
        payload.update({"text": preview_text[:1000], "model": model})
    body = _request_json("POST", REGIONS[region]["base_url"] + "/v1/voice_clone",
                         headers=_api_headers(region), payload=payload, timeout=(10, 180))
    _base_check(body, region)
    return {"demo_audio": body.get("demo_audio"), "extra_info": body.get("extra_info") or {},
            "voice_id": voice_id, "model": model, "region": region}


def generate_music(region: str, *, prompt: str, lyrics: str = "", instrumental: bool = True,
                   model: str = "music-3.0") -> dict[str, Any]:
    """Legacy-account-only music generation. We never silently fall back to another provider."""
    region = _need_region(region)
    if model not in ("music-3.0", "music-2.6", "music-cover"):
        raise MinimaxError("Unsupported music model.", kind="validation")
    payload: dict[str, Any] = {
        "model": model, "prompt": prompt, "stream": False, "output_format": "hex",
        "is_instrumental": bool(instrumental),
        "audio_setting": {"sample_rate": 44100, "bitrate": 256000, "format": "mp3"},
    }
    if lyrics and not instrumental:
        payload["lyrics"] = lyrics[:3500]
    body = _request_json("POST", REGIONS[region]["base_url"] + "/v1/music_generation",
                         headers=_api_headers(region), payload=payload, timeout=(10, 300))
    _base_check(body, region)
    data = body.get("data") if isinstance(body, dict) else None
    audio_hex = data.get("audio") if isinstance(data, dict) else None
    if not isinstance(audio_hex, str) or not audio_hex:
        raise MinimaxError("MiniMax Music returned no audio. The paid music API is limited to legacy paying accounts.",
                           kind="provider")
    info = body.get("extra_info") or {}
    return {"audio": bytes.fromhex(audio_hex), "format": "mp3",
            "duration_ms": info.get("music_duration") or 0, "usage": info, "trace_id": body.get("trace_id"),
            "model": model, "region": region}


def format_money(region: str, amount: float | None) -> str:
    if amount is None:
        return "—"
    sym = symbol(region)
    if sym == "¥":
        return "¥%.2f" % amount
    return "$%.2f" % amount if amount >= 0.10 else "$%.3f" % amount
