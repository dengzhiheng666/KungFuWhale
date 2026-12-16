# -*- coding: utf-8 -*-
"""User-managed overrides for the built-in system prompts.

The prompts in :mod:`config` always remain the source of truth for the built-in text.  This
module keeps a separate, local JSON store with optional custom text, a paused flag, revision
snapshots and named profiles.  Runtime call sites resolve a prompt through :func:`get_prompt`
instead of reading ``config`` directly, so edits take effect on the next model request while a
one-click reset always restores the untouched built-in original.
"""
import copy
import json
import os
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
import sys

import config


if getattr(sys, "frozen", False):
    BASE_DIR = Path(sys.executable).resolve().parent
else:
    BASE_DIR = Path(__file__).resolve().parent

# Lives next to the other runtime state (``.memory.json``, ``.chat-history.json``).  The file is
# deliberately ignored by Git and can be backed up/restored through the Settings export/import.
# ``LLM_SYSTEM_PROMPTS_FILE`` lets a portable install or a sandbox point at a different store.
STORE_FILE = Path(os.environ.get("LLM_SYSTEM_PROMPTS_FILE")
                  or (BASE_DIR / ".system-prompts.json")).expanduser()

SCHEMA_VERSION = 1
LANGS = ("en", "zh")
MAX_PROMPT_CHARS = 100000
MAX_REVISIONS_PER_VARIANT = 12
MAX_PRESETS = 50
MAX_PRESET_NAME = 60
MAX_PRESET_DESCRIPTION = 500
REVISION_SOURCES = ("save", "restore", "preset", "import")


class PromptError(ValueError):
    """A validation error that can be shown directly to the user."""

    def __init__(self, message, status=400):
        super().__init__(message)
        self.message = message
        self.status = status


GROUPS = {
    "core": {"order": 10, "name": {"en": "Core behavior", "zh": "核心行为"}},
    "utility": {"order": 20, "name": {"en": "Utility tasks", "zh": "辅助任务"}},
}


# Each prompt type exposes two independently editable language variants (English and Chinese).
# ``attrs`` follows config.py's (English, Chinese) naming convention.
PROMPT_DEFINITIONS = (
    {
        "id": "assistant",
        "group": "core",
        "attrs": ("ASSISTANT_SYSTEM_PROMPT", "ASSISTANT_SYSTEM_PROMPT_ZH"),
        "name": {"en": "Chat assistant", "zh": "聊天助手"},
        "description": {
            "en": "The base instruction for normal chat and Ask mode when agent tools are not in use.",
            "zh": "普通对话与 Ask 模式（未使用 Agent 工具时）的基础指令。",
        },
        "use": {
            "en": "Injected into standard chat replies when Agent mode is off.",
            "zh": "在未启用 Agent 模式的普通对话中注入。",
        },
        "placeholders": (),
    },
    {
        "id": "agent",
        "group": "core",
        "attrs": ("AGENT_SYSTEM_PROMPT", "AGENT_SYSTEM_PROMPT_ZH"),
        "name": {"en": "Agent mode", "zh": "Agent 模式"},
        "description": {
            "en": "The operating manual for the file-editing Agent: safety, tools, workflow, verification and reporting.",
            "zh": "文件编辑 Agent 的工作手册：安全边界、工具、流程、验证与总结。",
        },
        "use": {
            "en": "Injected in Ask and Agent modes when a working folder is selected.",
            "zh": "在选择了工作文件夹的 Ask 与 Agent 模式中注入。",
        },
        "placeholders": (
            {
                "token": "{AGENT_MAX_ATTEMPTS}",
                "description": {
                    "en": "Replaced at runtime with the current Agent max attempts setting.",
                    "zh": "运行时替换为当前的 Agent 最大尝试次数设置。",
                },
            },
            {
                "token": "{EDIT_CHUNK_CHARS}",
                "description": {
                    "en": "Replaced at runtime with the current large-file piece size (characters per tool call).",
                    "zh": "运行时替换为当前大文件分段编辑的片段大小（每次工具调用的字符数）。",
                },
            },
        ),
    },
    {
        "id": "plan",
        "group": "core",
        "attrs": ("PLAN_SYSTEM_PROMPT", "PLAN_SYSTEM_PROMPT_ZH"),
        "name": {"en": "Plan (chat only)", "zh": "计划（纯对话）"},
        "description": {
            "en": "A planning-only instruction used when no working folder is selected and the model cannot read files.",
            "zh": "未选择工作文件夹、模型无法读取文件时使用的纯规划指令。",
        },
        "use": {
            "en": "Injected in Plan mode when no working folder is selected.",
            "zh": "在未选择工作文件夹的 Plan 模式中注入。",
        },
        "placeholders": (),
    },
    {
        "id": "plan_agent",
        "group": "core",
        "attrs": ("PLAN_AGENT_SYSTEM_PROMPT", "PLAN_AGENT_SYSTEM_PROMPT_ZH"),
        "name": {"en": "Plan with project tools", "zh": "计划（可读取项目）"},
        "description": {
            "en": "A read-only planner that may inspect the project before writing an implementation plan.",
            "zh": "只读规划器，可先检查项目，再给出实施计划。",
        },
        "use": {
            "en": "Injected in Plan mode when a working folder is selected.",
            "zh": "在选择了工作文件夹的 Plan 模式中注入。",
        },
        "placeholders": (),
    },
    {
        "id": "summary",
        "group": "utility",
        "attrs": ("SUMMARY_SYSTEM_PROMPT", "SUMMARY_SYSTEM_PROMPT_ZH"),
        "name": {"en": "History summarization", "zh": "历史对话压缩"},
        "description": {
            "en": "Instructions for compressing older conversation turns into a continuation summary.",
            "zh": "将较早的对话压缩为可继续对话的摘要时使用的指令。",
        },
        "use": {
            "en": "Called automatically when the context window is nearly full.",
            "zh": "上下文窗口接近上限时自动调用。",
        },
        "placeholders": (),
    },
    {
        "id": "enhance",
        "group": "utility",
        "attrs": ("PROMPT_ENHANCE_SYSTEM_PROMPT", "PROMPT_ENHANCE_SYSTEM_PROMPT_ZH"),
        "name": {"en": "Dictation polish", "zh": "语音转写润色"},
        "description": {
            "en": "Rewrites a spoken transcript into a clear coding prompt without adding requirements.",
            "zh": "把语音转写改写成清晰的编程提示词，不添加未说出的需求。",
        },
        "use": {
            "en": "Called by the microphone polish action.",
            "zh": "点击麦克风输入并自动润色时调用。",
        },
        "placeholders": (),
    },
    {
        "id": "skill_draft",
        "group": "utility",
        "attrs": ("PROMPT_SKILL_DRAFT_SYSTEM", "PROMPT_SKILL_DRAFT_SYSTEM_ZH"),
        "name": {"en": "Skill drafting", "zh": "技能起草"},
        "description": {
            "en": "Turns a finished conversation into a reusable skill draft.",
            "zh": "把已完成的对话整理成可复用的技能草稿。",
        },
        "use": {
            "en": "Called when drafting a skill from the current chat.",
            "zh": "从当前对话起草技能时调用。",
        },
        "placeholders": (),
    },
)

_BY_ID = {item["id"]: item for item in PROMPT_DEFINITIONS}
_LOCK = threading.RLock()
_STATE = None
_STATE_PATH = None


# ------------------------- Small helpers -------------------------
def _now():
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _normalize_text(text):
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _clean_timestamp(value):
    if isinstance(value, str) and value.strip():
        candidate = value.strip()
        try:
            datetime.fromisoformat(candidate.replace("Z", "+00:00"))
            return candidate
        except ValueError:
            pass
    return _now()


def _reject(strict, message, status=400):
    if strict:
        raise PromptError(message, status)


def _path():
    return Path(STORE_FILE)


def _empty_state():
    return {
        "version": SCHEMA_VERSION,
        "overrides": {},
        "revisions": {},
        "presets": [],
        "active_preset_id": None,
        "updated_at": None,
    }


def _definition(prompt_id):
    definition = _BY_ID.get(str(prompt_id or ""))
    if definition is None:
        raise PromptError("Unknown system prompt: %s" % prompt_id, 404)
    return definition


def _language(lang):
    value = str(lang or "").strip().lower()
    if value not in LANGS:
        raise PromptError("Unknown language variant: %s" % lang)
    return value


def _default_text(definition, lang):
    attr = definition["attrs"][0 if lang == "en" else 1]
    return getattr(config, attr, "") or ""


def _variant_key(prompt_id, lang):
    return "%s:%s" % (prompt_id, lang)


def _add_revision(state, prompt_id, lang, text, source, note=""):
    """Append a snapshot unless it duplicates the newest saved text for this variant."""
    key = _variant_key(prompt_id, lang)
    items = state["revisions"].setdefault(key, [])
    if items and items[-1].get("text") == text:
        return False
    items.append({
        "id": uuid.uuid4().hex,
        "text": text,
        "saved_at": _now(),
        "source": source if source in REVISION_SOURCES else "save",
        "note": str(note or "")[:200],
    })
    if len(items) > MAX_REVISIONS_PER_VARIANT:
        del items[:-MAX_REVISIONS_PER_VARIANT]
    return True


def _maybe_clear_active(state):
    if not state["overrides"]:
        state["active_preset_id"] = None


def _canonical_entries(entries):
    """Strip timestamps so saved profiles can be compared with current customizations."""
    out = {}
    if not isinstance(entries, dict):
        return out
    for prompt_id, langs in entries.items():
        if prompt_id not in _BY_ID or not isinstance(langs, dict):
            continue
        for lang, entry in langs.items():
            if lang not in LANGS or not isinstance(entry, dict):
                continue
            text = entry.get("text")
            if not isinstance(text, str):
                continue
            out.setdefault(prompt_id, {})[lang] = {
                "text": text,
                "enabled": bool(entry.get("enabled", True)),
            }
    return out


def _entry_count(entries):
    return sum(len(langs) for langs in _canonical_entries(entries).values())


# ------------------------- Store cleaning / loading -------------------------
def _clean_overrides(raw, strict=False):
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        _reject(strict, "system prompt overrides must be an object")
        if strict:
            return {}
        return {}
    result = {}
    for prompt_id, langs in raw.items():
        if prompt_id not in _BY_ID:
            _reject(strict, "Unknown system prompt: %s" % prompt_id)
            continue
        if not isinstance(langs, dict):
            _reject(strict, "Overrides for %s must be an object" % prompt_id)
            continue
        for lang, entry in langs.items():
            if lang not in LANGS:
                _reject(strict, "Unknown language variant %s for %s" % (lang, prompt_id))
                continue
            if not isinstance(entry, dict):
                _reject(strict, "Override %s:%s must be an object" % (prompt_id, lang))
                continue
            text = entry.get("text")
            if not isinstance(text, str):
                _reject(strict, "Override %s:%s needs text" % (prompt_id, lang))
                continue
            text = _normalize_text(text)
            if not text.strip():
                _reject(strict, "Override %s:%s cannot be empty" % (prompt_id, lang))
                continue
            if len(text) > MAX_PROMPT_CHARS:
                _reject(strict, "Override %s:%s is longer than %d characters" % (
                    prompt_id, lang, MAX_PROMPT_CHARS))
                continue
            definition = _BY_ID[prompt_id]
            if text == _default_text(definition, lang):
                continue
            enabled = entry.get("enabled", True)
            if not isinstance(enabled, bool):
                _reject(strict, "Override %s:%s has an invalid enabled flag" % (prompt_id, lang))
                enabled = bool(enabled)
            result.setdefault(prompt_id, {})[lang] = {
                "text": text,
                "enabled": enabled,
                "updated_at": _clean_timestamp(entry.get("updated_at")),
            }
    return result


def _clean_revisions(raw, strict=False):
    if raw is None:
        return {}
    if not isinstance(raw, dict):
        _reject(strict, "system prompt revisions must be an object")
        return {}
    result = {}
    for key, raw_items in raw.items():
        if not isinstance(key, str) or ":" not in key:
            _reject(strict, "Invalid revision key: %s" % key)
            continue
        prompt_id, lang = key.split(":", 1)
        if prompt_id not in _BY_ID or lang not in LANGS:
            _reject(strict, "Unknown revision target: %s" % key)
            continue
        if not isinstance(raw_items, list):
            _reject(strict, "Revisions for %s must be a list" % key)
            continue
        items = []
        for item in raw_items:
            if not isinstance(item, dict):
                _reject(strict, "Each revision must be an object")
                continue
            text = item.get("text")
            if not isinstance(text, str):
                _reject(strict, "Each revision needs text")
                continue
            text = _normalize_text(text)
            if not text.strip():
                _reject(strict, "Each revision must contain text")
                continue
            if len(text) > MAX_PROMPT_CHARS:
                _reject(strict, "A revision is longer than %d characters" % MAX_PROMPT_CHARS)
                continue
            source = str(item.get("source") or "save")
            if source not in REVISION_SOURCES:
                _reject(strict, "Unknown revision source: %s" % source)
                source = "save"
            items.append({
                "id": str(item.get("id") or uuid.uuid4().hex),
                "text": text,
                "saved_at": _clean_timestamp(item.get("saved_at")),
                "source": source,
                "note": str(item.get("note") or "")[:200],
            })
        if items:
            result[key] = items[-MAX_REVISIONS_PER_VARIANT:]
    return result


def _clean_presets(raw, strict=False):
    if raw is None:
        return []
    if not isinstance(raw, list):
        _reject(strict, "system prompt profiles must be a list")
        return []
    result = []
    seen_names = set()
    for item in raw:
        if not isinstance(item, dict):
            _reject(strict, "Each profile must be an object")
            continue
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            _reject(strict, "Each profile needs a name")
            continue
        name = name.strip()
        if len(name) > MAX_PRESET_NAME:
            _reject(strict, "Profile names can be at most %d characters long" % MAX_PRESET_NAME)
            name = name[:MAX_PRESET_NAME]
        folded = name.casefold()
        if folded in seen_names:
            _reject(strict, "Duplicate profile name: %s" % name)
            continue
        if len(result) >= MAX_PRESETS:
            _reject(strict, "Too many profiles (limit %d)" % MAX_PRESETS)
            break
        entries = _clean_overrides(item.get("entries") or {}, strict=strict)
        seen_names.add(folded)
        result.append({
            "id": str(item.get("id") or uuid.uuid4().hex),
            "name": name,
            "description": str(item.get("description") or "")[:MAX_PRESET_DESCRIPTION],
            "entries": entries,
            "created_at": _clean_timestamp(item.get("created_at")),
            "updated_at": _clean_timestamp(item.get("updated_at")),
        })
    return result


def _clean_state(raw):
    state = _empty_state()
    if not isinstance(raw, dict):
        return state
    state["overrides"] = _clean_overrides(raw.get("overrides"))
    state["revisions"] = _clean_revisions(raw.get("revisions"))
    state["presets"] = _clean_presets(raw.get("presets"))
    active = raw.get("active_preset_id")
    if isinstance(active, str) and any(preset["id"] == active for preset in state["presets"]):
        state["active_preset_id"] = active
    state["updated_at"] = raw.get("updated_at") if isinstance(raw.get("updated_at"), str) else None
    if not state["overrides"]:
        state["active_preset_id"] = None
    return state


def _read_state_file(path):
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        return _clean_state(raw)
    except (OSError, ValueError, TypeError):
        return _empty_state()


def reset_cache():
    """Drop the in-memory cache (used by tests after changing ``STORE_FILE``)."""
    global _STATE, _STATE_PATH
    with _LOCK:
        _STATE = None
        _STATE_PATH = None


def _load_state_locked():
    global _STATE, _STATE_PATH
    path = _path()
    if _STATE is None or _STATE_PATH != path:
        _STATE = _read_state_file(path)
        _STATE_PATH = path
    return _STATE


def _write_state(state):
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8")
        os.replace(str(tmp), str(path))
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise
    global _STATE, _STATE_PATH
    _STATE = state
    _STATE_PATH = path


def _mutate(mutator):
    with _LOCK:
        state = copy.deepcopy(_load_state_locked())
        result = mutator(state)
        state["version"] = SCHEMA_VERSION
        state["updated_at"] = _now()
        _write_state(state)
        return result


# ------------------------- Runtime resolution -------------------------
def get_prompt(prompt_id, lang="en"):
    """Return the effective text (custom when enabled, otherwise the built-in original)."""
    definition = _definition(prompt_id)
    code = _language(lang)
    with _LOCK:
        state = _load_state_locked()
        entry = state["overrides"].get(definition["id"], {}).get(code)
        if entry and entry.get("enabled", True) and isinstance(entry.get("text"), str):
            return entry["text"]
        return _default_text(definition, code)


def render_prompt(prompt_id, lang="en", values=None):
    """Resolve a prompt and substitute ``{TOKEN}`` variables (Agent limits, etc.)."""
    text = get_prompt(prompt_id, lang)
    for key, value in (values or {}).items():
        token = str(key)
        if not (token.startswith("{") and token.endswith("}")):
            token = "{" + token + "}"
        text = text.replace(token, str(value))
    return text


# ------------------------- Read API -------------------------
def _build_state(state):
    prompts = []
    customized_variants = 0
    active_variants = 0
    for definition in PROMPT_DEFINITIONS:
        variants = {}
        for lang in LANGS:
            entry = state["overrides"].get(definition["id"], {}).get(lang)
            key = _variant_key(definition["id"], lang)
            has_custom = bool(entry and isinstance(entry.get("text"), str))
            enabled = bool(entry.get("enabled", True)) if has_custom else True
            if has_custom:
                customized_variants += 1
                if enabled:
                    active_variants += 1
            variants[lang] = {
                "default": _default_text(definition, lang),
                "custom": entry["text"] if has_custom else None,
                "enabled": enabled,
                "has_custom": has_custom,
                "is_custom_active": bool(has_custom and enabled),
                "revision_count": len(state["revisions"].get(key, [])),
                "updated_at": entry.get("updated_at") if has_custom else None,
            }
        prompts.append({
            "id": definition["id"],
            "group": definition["group"],
            "name": definition["name"],
            "description": definition["description"],
            "use": definition["use"],
            "placeholders": list(definition["placeholders"]),
            "variants": variants,
        })

    current = _canonical_entries(state["overrides"])
    active_id = state.get("active_preset_id")
    presets = []
    for preset in state["presets"]:
        entries = preset.get("entries") or {}
        presets.append({
            "id": preset["id"],
            "name": preset["name"],
            "description": preset.get("description") or "",
            "variant_count": _entry_count(entries),
            "created_at": preset.get("created_at"),
            "updated_at": preset.get("updated_at"),
            "active": preset["id"] == active_id,
            "matches_current": _canonical_entries(entries) == current,
        })

    return {
        "version": SCHEMA_VERSION,
        "prompts": prompts,
        "groups": {
            key: {"name": meta["name"], "order": meta["order"]}
            for key, meta in GROUPS.items()
        },
        "presets": presets,
        "active_preset_id": active_id,
        "customized_variants": customized_variants,
        "active_variants": active_variants,
        "total_variants": len(PROMPT_DEFINITIONS) * len(LANGS),
        "revision_limit": MAX_REVISIONS_PER_VARIANT,
        "preset_limit": MAX_PRESETS,
        "max_prompt_chars": MAX_PROMPT_CHARS,
        "updated_at": state.get("updated_at"),
    }


def describe_state():
    with _LOCK:
        return _build_state(_load_state_locked())


def get_revisions(prompt_id, lang):
    definition = _definition(prompt_id)
    code = _language(lang)
    with _LOCK:
        state = _load_state_locked()
        items = copy.deepcopy(state["revisions"].get(
            _variant_key(definition["id"], code), []))
    items.reverse()  # newest first for the UI
    return items


def export_state():
    """Return a complete, self-describing backup of the prompt customization store."""
    with _LOCK:
        state = copy.deepcopy(_load_state_locked())
    return {
        "app": "kungfu-whale",
        "kind": "system-prompts",
        "version": SCHEMA_VERSION,
        "exported_at": _now(),
        "overrides": state["overrides"],
        "revisions": state["revisions"],
        "presets": state["presets"],
        "active_preset_id": state["active_preset_id"],
    }


# ------------------------- Mutations -------------------------
def save_custom(prompt_id, lang, text, enabled=None):
    """Save custom text for one language variant. Saving the exact original removes the override."""
    definition = _definition(prompt_id)
    code = _language(lang)
    if not isinstance(text, str):
        raise PromptError("The prompt text must be a string.")
    text = _normalize_text(text)
    if not text.strip():
        raise PromptError("The prompt cannot be empty. Restore the original or add text before saving.")
    if len(text) > MAX_PROMPT_CHARS:
        raise PromptError("The prompt is longer than %d characters." % MAX_PROMPT_CHARS)
    original = _default_text(definition, code)

    def mutate(state):
        group = state["overrides"].setdefault(definition["id"], {})
        if text == original:
            group.pop(code, None)
            if not group:
                state["overrides"].pop(definition["id"], None)
            _maybe_clear_active(state)
            return {"matched_default": True}
        previous = group.get(code)
        new_enabled = previous["enabled"] if (previous and enabled is None) else (
            True if enabled is None else bool(enabled))
        group[code] = {"text": text, "enabled": new_enabled, "updated_at": _now()}
        if not previous or previous.get("text") != text:
            _add_revision(state, definition["id"], code, text, "save")
        return {"matched_default": False}

    return _mutate(mutate)


def set_custom_enabled(prompt_id, lang, enabled):
    """Pause or re-enable an existing custom prompt without deleting its text."""
    definition = _definition(prompt_id)
    code = _language(lang)

    def mutate(state):
        entry = state["overrides"].get(definition["id"], {}).get(code)
        if not entry:
            raise PromptError("There is no custom prompt to toggle for this language.", 404)
        entry["enabled"] = bool(enabled)
        entry["updated_at"] = _now()
        return {"enabled": entry["enabled"]}

    return _mutate(mutate)


def reset_prompt(prompt_id, lang=None):
    """Remove custom text for one prompt (or one language); revision snapshots are kept."""
    definition = _definition(prompt_id)
    code = _language(lang) if lang is not None else None

    def mutate(state):
        group = state["overrides"].get(definition["id"])
        if group is not None:
            if code is not None:
                group.pop(code, None)
            else:
                group.clear()
            if not group:
                state["overrides"].pop(definition["id"], None)
        _maybe_clear_active(state)
        return {"removed": True}

    return _mutate(mutate)


def reset_all():
    """Stop using every custom prompt; profiles and revision snapshots are preserved."""
    def mutate(state):
        state["overrides"] = {}
        state["active_preset_id"] = None
        return {"removed": True}

    return _mutate(mutate)


def restore_revision(prompt_id, lang, revision_id):
    """Make a saved revision the active custom text, appending a fresh snapshot."""
    definition = _definition(prompt_id)
    code = _language(lang)
    with _LOCK:
        state = _load_state_locked()
        items = state["revisions"].get(_variant_key(definition["id"], code), [])
        match = next((item for item in items if item.get("id") == str(revision_id)), None)
        if match is None:
            raise PromptError("That revision no longer exists.", 404)
        text = match["text"]

    def mutate(next_state):
        original = _default_text(definition, code)
        group = next_state["overrides"].setdefault(definition["id"], {})
        if text == original:
            group.pop(code, None)
            if not group:
                next_state["overrides"].pop(definition["id"], None)
            _maybe_clear_active(next_state)
        else:
            group[code] = {"text": text, "enabled": True, "updated_at": _now()}
            _add_revision(next_state, definition["id"], code, text, "restore")
        return {"restored": True}

    return _mutate(mutate)


def save_preset(name, description="", preset_id=None):
    """Create or update a named profile from the current custom prompts."""
    clean_name = str(name or "").strip()
    if not clean_name:
        raise PromptError("Enter a profile name.")
    if len(clean_name) > MAX_PRESET_NAME:
        raise PromptError("Profile names can be at most %d characters long." % MAX_PRESET_NAME)
    clean_description = str(description or "").strip()[:MAX_PRESET_DESCRIPTION]

    def mutate(state):
        folded = clean_name.casefold()
        existing = None
        for item in state["presets"]:
            if preset_id and item["id"] == str(preset_id):
                existing = item
            elif item["name"].casefold() == folded:
                raise PromptError("A profile named \"%s\" already exists." % clean_name)
        if not state["overrides"]:
            raise PromptError("Customize at least one prompt before saving a profile.")
        entries = copy.deepcopy(state["overrides"])
        timestamp = _now()
        if existing is not None:
            existing["name"] = clean_name
            if description:
                existing["description"] = clean_description
            existing["entries"] = entries
            existing["updated_at"] = timestamp
            state["active_preset_id"] = existing["id"]
            return {"preset_id": existing["id"], "created": False}
        if preset_id:
            raise PromptError("That profile no longer exists.", 404)
        if len(state["presets"]) >= MAX_PRESETS:
            raise PromptError("You can keep at most %d profiles." % MAX_PRESETS)
        item = {
            "id": uuid.uuid4().hex,
            "name": clean_name,
            "description": clean_description,
            "entries": entries,
            "created_at": timestamp,
            "updated_at": timestamp,
        }
        state["presets"].append(item)
        state["active_preset_id"] = item["id"]
        return {"preset_id": item["id"], "created": True}

    return _mutate(mutate)


def _find_preset(state, preset_id):
    for item in state["presets"]:
        if item["id"] == str(preset_id):
            return item
    raise PromptError("That profile no longer exists.", 404)


def apply_preset(preset_id):
    """Replace all current customizations with a saved profile."""
    def mutate(state):
        preset = _find_preset(state, preset_id)
        previous = state["overrides"]
        timestamp = _now()
        applied = {}
        for prompt_id, langs in copy.deepcopy(preset.get("entries") or {}).items():
            for lang, entry in langs.items():
                if not isinstance(entry, dict) or not isinstance(entry.get("text"), str):
                    continue
                applied.setdefault(prompt_id, {})[lang] = {
                    "text": entry["text"],
                    "enabled": bool(entry.get("enabled", True)),
                    "updated_at": timestamp,
                }
                before = previous.get(prompt_id, {}).get(lang, {}).get("text")
                if before != entry["text"]:
                    _add_revision(state, prompt_id, lang, entry["text"], "preset",
                                  "Applied profile: " + preset["name"])
        state["overrides"] = applied
        state["active_preset_id"] = preset["id"]
        return {"preset_id": preset["id"]}

    return _mutate(mutate)


def delete_preset(preset_id):
    def mutate(state):
        preset = _find_preset(state, preset_id)
        state["presets"].remove(preset)
        if state.get("active_preset_id") == preset["id"]:
            state["active_preset_id"] = None
        return {"deleted": True}

    return _mutate(mutate)


def clear_active_preset():
    """Detach the active profile while keeping the current custom prompts untouched."""
    def mutate(state):
        state["active_preset_id"] = None
        return {"cleared": True}

    return _mutate(mutate)


def import_state(data):
    """Restore a full export. Invalid identifiers or malformed fields are rejected."""
    if not isinstance(data, dict):
        raise PromptError("This file does not contain system-prompt data.")
    if data.get("kind") not in (None, "system-prompts"):
        raise PromptError("This file is not a system-prompt export.")
    if data.get("app") not in (None, "kungfu-whale"):
        raise PromptError("This file was not exported by Kung Fu Whale.")
    version = data.get("version")
    if version not in (None, SCHEMA_VERSION, str(SCHEMA_VERSION)):
        raise PromptError("Unsupported system-prompt export version: %s" % version)
    if not any(key in data for key in ("overrides", "revisions", "presets")):
        raise PromptError("This file does not contain system-prompt data.")
    overrides = _clean_overrides(data.get("overrides"), strict=True)
    revisions = _clean_revisions(data.get("revisions"), strict=True)
    presets = _clean_presets(data.get("presets"), strict=True)
    active_id = data.get("active_preset_id")
    if not isinstance(active_id, str) or not any(p["id"] == active_id for p in presets):
        active_id = None
    if not overrides:
        active_id = None

    def mutate(state):
        state["overrides"] = overrides
        state["revisions"] = revisions
        state["presets"] = presets
        state["active_preset_id"] = active_id
        for prompt_id, langs in overrides.items():
            for lang, entry in langs.items():
                _add_revision(state, prompt_id, lang, entry["text"], "import")
        return {"imported": True}

    return _mutate(mutate)
