# -*- coding: utf-8 -*-
"""Shared runtime state and cross-cutting helpers.

Holds module-level singletons (concurrency semaphore, backend clients, current interpreter,
read limit, agent max iters), token estimation, context compression, and the SSE streaming
helpers, so `agent.py` and `server.py` can both use them without circular imports.
"""
import json
import os
import random
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

from openai import APIConnectionError, APITimeoutError, APIStatusError, OpenAI

import config
import deepseek_tokens
from generation_gate import GenerationGate
import read_limit
import system_prompts

if getattr(sys, "frozen", False):
    # When bundled with PyInstaller, keep mutable state next to the executable and prefer a
    # user-supplied index.html there, falling back to the copy embedded in the archive.
    BASE_DIR = Path(sys.executable).resolve().parent
    _BUNDLE_DIR = Path(getattr(sys, "_MEIPASS", BASE_DIR))
    INDEX_FILE = BASE_DIR / "index.html" if (BASE_DIR / "index.html").is_file() else _BUNDLE_DIR / "index.html"
else:
    BASE_DIR = Path(__file__).resolve().parent
    INDEX_FILE = BASE_DIR / "index.html"

# Request body limit / concurrency slots
MAX_BODY_BYTES = 2 * 1024 * 1024
# All generations pass this gate, including unlimited mode, so active work can
# be inspected and same-folder conflicts reported. LLM_MAX_CONCURRENT=4 is the
# default; 0 disables the limit while keeping tracking.
_GENERATION_GATE = GenerationGate(config.MAX_CONCURRENT)
_GEN_LOCAL = threading.local()


def acquire_generation_slot(*, run_id=None, folder=None, label="", on_wait=None, should_cancel=None):
    """Reserve a generation slot, waiting in FIFO order when all are busy.

    Returns True for the calling thread once admitted; False for timeout or
    cancellation while queued. Existing no-argument callers keep working.
    """
    lease = _GENERATION_GATE.acquire(
        run_id=run_id, folder=folder, label=label, on_wait=on_wait,
        should_cancel=should_cancel,
        timeout=config.MAX_WAIT if config.MAX_WAIT > 0 else None,
    )
    _GEN_LOCAL.lease = lease
    return lease is not None


def current_generation_lease():
    """The current thread's admission lease, when one is held."""
    return getattr(_GEN_LOCAL, "lease", None)


def release_generation_slot():
    """Release this thread's generation slot, if any."""
    lease = getattr(_GEN_LOCAL, "lease", None)
    if lease is not None:
        _GENERATION_GATE.release(lease["token"])
        _GEN_LOCAL.lease = None


def generation_snapshot():
    """Active/waiting generation counts and metadata (read-only snapshot)."""
    return _GENERATION_GATE.snapshot()


def generation_conflicts(folder, exclude_run_id=None):
    """Other active generations editing the same working folder."""
    return _GENERATION_GATE.conflicts_for(folder, exclude_run_id)


def set_generation_limit(value):
    """Adjust the live generation concurrency limit (0 means unlimited)."""
    value = int(value)
    if value < 0:
        raise ValueError("max_concurrent must be non-negative")
    _GENERATION_GATE.set_limit(value)

# Per-read file size limit (bytes): prevents the frontend/Agent from blowing up memory
# when opening extremely large files. It is enabled by default, starts at the
# hardware/context-aware recommendation unless LLM_MAX_READ_BYTES is explicitly set,
# and can be toggled or adjusted at runtime via /api/settings.
_READ_LIMIT_LOCK = threading.Lock()
_read_limit = (
    int(config.MAX_READ_BYTES)
    if "LLM_MAX_READ_BYTES" in os.environ
    else read_limit.recommended_read_limit_bytes()
)
_read_limit_enabled = bool(config.READ_LIMIT_ENABLED)


def get_read_limit():
    with _READ_LIMIT_LOCK:
        return _read_limit


def set_read_limit(value):
    global _read_limit
    with _READ_LIMIT_LOCK:
        _read_limit = int(value)


def get_read_limit_enabled():
    with _READ_LIMIT_LOCK:
        return _read_limit_enabled


def set_read_limit_enabled(value, apply_recommended=False):
    """Switch the limit on/off; enabling from off can immediately apply the recommendation."""
    global _read_limit_enabled, _read_limit
    enabled = bool(value)
    recommended = read_limit.recommended_read_limit_bytes() if (enabled and apply_recommended) else None
    with _READ_LIMIT_LOCK:
        _read_limit_enabled = enabled
        if recommended is not None:
            _read_limit = int(recommended)
    return enabled


def _truncate_for_model(text: str, limit: int, keep: str = "head") -> str:
    """Truncate `text` to at most `limit` bytes before it reaches the model.

    Keeps the head (default) or the tail when keep="tail", then appends a byte-counted
    truncation note. The input is str; multi-byte characters split at the byte boundary are
    replaced rather than raising.
    """
    if not isinstance(text, str):
        text = str(text)
    data = text.encode("utf-8", errors="replace")
    if len(data) <= limit:
        return text
    if keep == "tail":
        kept = data[-limit:]
    else:
        kept = data[:limit]
    snippet = kept.decode("utf-8", errors="replace")
    return snippet + "\n... [truncated %d bytes]" % (len(data) - limit)


# Maximum attempts in Agent mode (adjustable at runtime; initial value from config.AGENT_MAX_ITERS).
_AGENT_MAX_ITERS_LOCK = threading.Lock()
_agent_max_iters = config.AGENT_MAX_ITERS


def get_agent_max_iters():
    with _AGENT_MAX_ITERS_LOCK:
        return _agent_max_iters


def set_agent_max_iters(value):
    global _agent_max_iters
    with _AGENT_MAX_ITERS_LOCK:
        _agent_max_iters = int(value)


# ------------------------- Output cut-off continuation -------------------------
# When a reply is cut off by the output token limit (finish_reason="length"), the partial answer
# is kept and the model is asked to continue in smaller pieces. Both values are adjustable at
# runtime via /api/settings.
_CONTINUE_LOCK = threading.Lock()
_continue_enabled = config.CONTINUE_ENABLED
_continue_max_rounds = config.CONTINUE_MAX_ROUNDS


def get_continue_enabled():
    with _CONTINUE_LOCK:
        return _continue_enabled


def set_continue_enabled(value):
    global _continue_enabled
    with _CONTINUE_LOCK:
        _continue_enabled = bool(value)


def get_continue_max_rounds():
    with _CONTINUE_LOCK:
        return _continue_max_rounds


def set_continue_max_rounds(value):
    global _continue_max_rounds
    with _CONTINUE_LOCK:
        _continue_max_rounds = int(value)


# ------------------------- Piecewise file editing (chunk size) -------------------------
# Global size of a single write/edit piece (in characters). The Agent is told to never emit more
# than this per tool call, so a small model is not cut off by its output token limit. Whenever a
# piece fails, the size is shrunk automatically (halved, floored at config.EDIT_CHUNK_CHARS_MIN).
_EDIT_CHUNK_LOCK = threading.Lock()
_edit_chunk_chars = config.EDIT_CHUNK_CHARS


def get_edit_chunk_chars():
    with _EDIT_CHUNK_LOCK:
        return _edit_chunk_chars


def set_edit_chunk_chars(value):
    global _edit_chunk_chars
    try:
        value = int(value)
    except (TypeError, ValueError):
        return get_edit_chunk_chars()
    value = max(config.EDIT_CHUNK_CHARS_MIN, min(config.EDIT_CHUNK_CHARS_MAX, value))
    with _EDIT_CHUNK_LOCK:
        _edit_chunk_chars = value
    return value


def shrink_edit_chunk_chars():
    """Halve the current piece size (floored) and return the new value.

    Called automatically when a write/edit piece fails; returns the current value when the floor
    has already been reached so callers can always report a usable limit.
    """
    global _edit_chunk_chars
    with _EDIT_CHUNK_LOCK:
        shrunk = int(_edit_chunk_chars * config.EDIT_CHUNK_SHRINK_FACTOR)
        _edit_chunk_chars = max(config.EDIT_CHUNK_CHARS_MIN, shrunk)
        return _edit_chunk_chars


# ------------------------- Memory file (remember the last selected working folder) -------------------------
MEMORY_FILE = BASE_DIR / ".memory.json"
_MEMORY_LOCK = threading.RLock()


def _load_memory():
    """Read the memory file and return a dict; return an empty dict if the file is missing or corrupted."""
    with _MEMORY_LOCK:
        try:
            if MEMORY_FILE.exists():
                data = json.loads(MEMORY_FILE.read_text(encoding="utf-8") or "{}")
                if isinstance(data, dict):
                    return data
        except Exception:
            pass
        return {}


def _save_memory(data):
    """Atomically write the memory to disk (write a temp file first, then replace, to avoid corruption from partial writes)."""
    with _MEMORY_LOCK:
        try:
            tmp = MEMORY_FILE.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(MEMORY_FILE)
        except Exception:
            pass


def get_remembered_folder():
    """Return the last remembered working folder path; return an empty string if none or invalid."""
    folder = _load_memory().get("folder")
    return folder if isinstance(folder, str) else ""


def set_remembered_folder(folder):
    """Save the working folder path to the memory file."""
    with _MEMORY_LOCK:
        data = _load_memory()
        data["folder"] = folder or ""
        _save_memory(data)


# ------------------------- Automatic checkpoints -------------------------
# Enabled by default. The checkpoint-panel switch changes this at runtime and persists the
# choice next to the remembered folder, so turning auto-save off survives an app restart.
_AUTO_CHECKPOINT_LOCK = threading.Lock()
_auto_checkpoint_enabled = None  # None until the first read (or set) resolves the saved/default value


def get_auto_checkpoint_enabled():
    global _auto_checkpoint_enabled
    with _AUTO_CHECKPOINT_LOCK:
        if _auto_checkpoint_enabled is None:
            saved = _load_memory().get("auto_checkpoint_enabled")
            _auto_checkpoint_enabled = (
                saved if isinstance(saved, bool) else bool(config.AUTO_CHECKPOINT_ENABLED)
            )
        return _auto_checkpoint_enabled


def set_auto_checkpoint_enabled(value, persist=True):
    """Update the auto-checkpoint switch and (by default) remember it across restarts."""
    global _auto_checkpoint_enabled
    enabled = bool(value)
    with _AUTO_CHECKPOINT_LOCK:
        _auto_checkpoint_enabled = enabled
    if persist:
        with _MEMORY_LOCK:
            data = _load_memory()
            data["auto_checkpoint_enabled"] = enabled
            _save_memory(data)
    return enabled


# Multi-backend clients: DeepSeek models share one base URL and one API key.
# The OpenAI SDK requires a non-empty api_key at construction time, so a placeholder keeps the
# client constructible before the user enters their key. A DeepSeek request with no real key is
# rejected in server.py with a clear error before the client is used.
def build_client(cfg):
    return OpenAI(
        base_url=cfg["base_url"],
        api_key=cfg["api_key"] or "placeholder",
        timeout=config.REQUEST_TIMEOUT,
    )


clients = {name: build_client(cfg) for name, cfg in config.BACKENDS.items()}


def set_backend_api_key(name, key):
    """Set (or clear) the API key for a backend at runtime and rebuild its client(s).

    DeepSeek uses a single shared API key across all of its models, so setting the key for one
    model applies it to every model sharing the same base URL. Empty strings clear the key.
    Returns True when the backend ends up with a non-empty key.
    """
    if name not in config.BACKENDS:
        raise ValueError("Unknown backend: " + str(name))
    value = (key or "").strip()
    base_url = config.BACKENDS[name].get("base_url")
    targets = [n for n, c in config.BACKENDS.items() if c.get("base_url") == base_url] or [name]
    for n in targets:
        config.BACKENDS[n]["api_key"] = value
        clients[n] = build_client(config.BACKENDS[n])
    return bool(value)

# ------------------------- Python run support -------------------------
IS_WIN = os.name == "nt"
CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if IS_WIN else 0
CREATE_NEW_PROCESS_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0) if IS_WIN else 0

# Windows Mandatory Integrity Control (MIC) RIDs. A process launched at "Low" integrity
# (Mandatory Label\Low, e.g. from a sandboxed host) can read but not write/delete files or
# folders labelled Medium or higher — so build tools that write into the working directory
# (PyInstaller, git commit, ...) fail with access denied.
_WINDOWS_INTEGRITY_RIDS = {
    0x00000000: "Untrusted",
    0x00001000: "Low",
    0x00002000: "Medium",
    0x00002100: "Medium Plus",
    0x00003000: "High",
    0x00004000: "System",
    0x00005000: "Protected Process",
}


def get_windows_integrity_level():
    """Return (name, rid) of the current process's Windows mandatory integrity level.

    Returns None on non-Windows platforms or when the process token cannot be queried.
    """
    if not IS_WIN:
        return None
    try:
        import ctypes
        from ctypes import wintypes

        kernel32 = ctypes.windll.kernel32
        advapi32 = ctypes.windll.advapi32
        kernel32.GetCurrentProcess.restype = wintypes.HANDLE
        advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                              ctypes.POINTER(wintypes.HANDLE)]
        advapi32.OpenProcessToken.restype = wintypes.BOOL
        advapi32.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int,
                                                 wintypes.LPVOID, wintypes.DWORD,
                                                 ctypes.POINTER(wintypes.DWORD)]
        advapi32.GetTokenInformation.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL

        TOKEN_QUERY = 0x0008
        TokenIntegrityLevel = 25

        token = wintypes.HANDLE()
        if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), TOKEN_QUERY,
                                         ctypes.byref(token)):
            return None
        try:
            size = wintypes.DWORD()
            advapi32.GetTokenInformation(token, TokenIntegrityLevel, None, 0, ctypes.byref(size))
            buf = ctypes.create_string_buffer(size.value)
            if not advapi32.GetTokenInformation(token, TokenIntegrityLevel, buf, size,
                                                ctypes.byref(size)):
                return None
            # TOKEN_MANDATORY_LABEL starts with SID_AND_ATTRIBUTES.Label -> PSID (pointer-sized).
            sid = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
            if not sid:
                return None
            # SID layout: [0]=revision, [1]=sub-authority count, [2..7]=authority, then DWORDs.
            sub_count = ctypes.cast(sid, ctypes.POINTER(ctypes.c_ubyte))[1]
            last_rid = ctypes.cast(sid + 8 + (sub_count - 1) * 4,
                                   ctypes.POINTER(wintypes.DWORD))[0]
            return _WINDOWS_INTEGRITY_RIDS.get(last_rid, "Unknown"), last_rid
        finally:
            kernel32.CloseHandle(token)
    except Exception:
        return None

# Current interpreter: default = the interpreter running this service (i.e., the one the user selected in the IDE).
_CURRENT_PY_LOCK = threading.Lock()
_current_python = sys.executable


def get_current_python():
    with _CURRENT_PY_LOCK:
        return _current_python


def set_current_python(path):
    global _current_python
    with _CURRENT_PY_LOCK:
        _current_python = path


# ------------------------- Token estimation (local fallback) -------------------------
_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")


def _estimate_tokens_heuristic(text):
    """Legacy fallback: ~1 token per CJK character, 4 non-CJK characters per token."""
    if not text:
        return 0
    cjk = len(_CJK_RE.findall(text))
    non_cjk = _CJK_RE.sub(" ", text)
    non_cjk_chars = len(re.sub(r"\s+", "", non_cjk))
    return cjk + int(round(non_cjk_chars / 4.0)) + 1


def estimate_tokens(text):
    """Count text with DeepSeek's official tokenizer; use the old heuristic only if unavailable."""
    if not text:
        return 0
    try:
        return deepseek_tokens.count_text(text)
    except deepseek_tokens.DeepSeekTokenizerUnavailable:
        return _estimate_tokens_heuristic(text)


# A multimodal message's `content` is either a plain string or an OpenAI-style list of parts
# ({"type": "text"}, {"type": "image_url"}, {"type": "file"}). Token estimation, language
# detection and history summarization work on the text projection; images are counted separately.
_IMAGE_PART_TYPES = ("image_url", "input_image")
_IMAGE_TOKEN_ESTIMATE = deepseek_tokens.IMAGE_TOKEN_CAP  # documented per-image cap


def content_text(content):
    """Return the plain-text projection of a message content string or multimodal part list."""
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, (list, tuple)):
        parts = []
        for part in content:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                ptype = part.get("type") or ""
                if ptype in ("text", "input_text"):
                    parts.append(part.get("text") or "")
                elif ptype in _IMAGE_PART_TYPES:
                    parts.append("[image]")
                elif ptype in ("file", "document"):
                    parts.append("[document]")
        return "\n".join(p for p in parts if p)
    return str(content)


def content_image_count(content):
    """Count image parts in a multimodal message content."""
    if not isinstance(content, (list, tuple)):
        return 0
    return sum(1 for part in content
               if isinstance(part, dict) and (part.get("type") or "") in _IMAGE_PART_TYPES)


def content_tokens(content):
    """Estimate tokens for a message content string or multimodal part list."""
    return estimate_tokens(content_text(content)) + content_image_count(content) * _IMAGE_TOKEN_ESTIMATE


def message_tokens(message):
    """Estimate tokens for a single message: content, tool-call payloads, and role/format overhead."""
    n = content_tokens(message.get("content"))
    # KFW echoes thinking back on assistant tool-call messages. The provider
    # tokenizes that text as part of the prompt, so context accounting must too.
    n += content_tokens(message.get("reasoning_content"))
    for tc in message.get("tool_calls") or []:
        fn = tc.get("function") or {}
        n += estimate_tokens(fn.get("name") or "")
        n += estimate_tokens(fn.get("arguments") or "")
    return n + 4


def _heuristic_prompt_tokens(messages, tools=None):
    prompt = sum(message_tokens(m) for m in messages)
    if tools:
        try:
            prompt += estimate_tokens(json.dumps(tools, ensure_ascii=False))
        except Exception:
            pass
    return prompt


def build_usage(messages, tools=None, enable_thinking=True, reasoning_effort=None):
    """Count the full request prompt locally (official tokenizer, heuristic fallback)."""
    try:
        prompt = deepseek_tokens.count_prompt_tokens(
            messages, tools,
            enable_thinking=enable_thinking,
            reasoning_effort=reasoning_effort,
        )
    except Exception:
        prompt = _heuristic_prompt_tokens(messages, tools)
    return {"prompt_tokens": prompt, "completion_tokens": 0, "total_tokens": prompt}


def build_usage_breakdown(messages, tools=None, enable_thinking=True, reasoning_effort=None):
    """Estimate the context usage broken down by category.

    Returns {system, definitions, tool_calls, conversation, total} in estimated tokens.
    - system: the injected system prompt(s)
    - definitions: the JSON size of the tool/function schemas
    - tool_calls: tool-call arguments plus tool-result contents
    - conversation: user + assistant message text
    """
    try:
        exact = deepseek_tokens.count_prompt_breakdown(
            messages, tools,
            enable_thinking=enable_thinking,
            reasoning_effort=reasoning_effort,
        )
        exact["source"] = "deepseek_tokenizer"
        return exact
    except Exception:
        pass

    system = 0
    tool_calls = 0
    conversation = 0
    for m in messages:
        role = m.get("role")
        if role == "system":
            system += message_tokens(m)
        elif role == "user":
            conversation += content_tokens(m.get("content")) + 4
        elif role == "assistant":
            conversation += content_tokens(m.get("content"))
            conversation += content_tokens(m.get("reasoning_content"))
            for tc in m.get("tool_calls") or []:
                fn = tc.get("function") or {}
                tool_calls += estimate_tokens(fn.get("name") or "") + estimate_tokens(fn.get("arguments") or "")
        elif role == "tool":
            tool_calls += content_tokens(m.get("content")) + 4
    definitions = 0
    if tools:
        try:
            definitions = estimate_tokens(json.dumps(tools, ensure_ascii=False))
        except Exception:
            definitions = 0
    total = system + definitions + tool_calls + conversation
    return {
        "system": system,
        "definitions": definitions,
        "tool_calls": tool_calls,
        "conversation": conversation,
        "total": total,
        "source": "heuristic_fallback",
    }


# ------------------------- Context compression (history summary) -------------------------
def _context_window(cfg):
    """Return the maximum context window (in tokens) of the backend model."""
    return int(cfg.get("context_window") or config.DEFAULT_CONTEXT_WINDOW)


def _summarize_history(client, cfg, messages, zh=False):
    """Call the same backend to compress-summarize historical messages; returns None on failure (in which case old messages are simply dropped)."""
    text = "\n".join(
        "%s: %s" % (m.get("role"), content_text(m.get("content")).strip())
        for m in messages
        if content_text(m.get("content")).strip()
    )
    if not text.strip():
        return None
    # When the summary input is too long, keep the head and tail to avoid exceeding the summarization model's own limit
    limit = 24000
    if len(text) > limit:
        head = int(limit * 0.6)
        tail = int(limit * 0.4)
        text = text[:head] + "\n...(middle content omitted)...\n" + text[-tail:]
    try:
        resp = client.chat.completions.create(
            model=cfg["model"],
            messages=[
                {"role": "system", "content": system_prompts.get_prompt("summary", "zh" if zh else "en")},
                {"role": "user", "content": text},
            ],
            temperature=config.SUMMARY_TEMPERATURE,
            max_tokens=config.SUMMARY_MAX_TOKENS,
            stream=False,
        )
        summary = (resp.choices[0].message.content or "").strip()
        return summary or None
    except Exception:
        return None


def _split_turns(messages):
    """Split the conversation into turns at user boundaries; system messages are kept separately at the front."""
    system, rest = [], []
    for m in messages:
        (system if m.get("role") == "system" else rest).append(m)
    turns, cur = [], []
    for m in rest:
        if m.get("role") == "user" and cur:
            turns.append(cur)
            cur = []
        cur.append(m)
    if cur:
        turns.append(cur)
    return system, turns


def _compress_history(client, cfg, messages, zh=False):
    """Compress history: keep the most recent turns intact and summarize earlier history into a single message."""
    system, turns = _split_turns(messages)
    keep_turns = max(1, config.CONTEXT_KEEP_TURNS)
    if len(turns) <= keep_turns:
        return messages
    dropped = [m for t in turns[:-keep_turns] for m in t]
    kept = [m for t in turns[-keep_turns:] for m in t]
    summary = _summarize_history(client, cfg, dropped, zh=zh)
    out = list(system)
    if summary:
        prefix = "[早前的对话摘要]\n" if zh else "[Earlier conversation summary]\n"
        out.append({"role": "system", "content": prefix + summary})
    out.extend(kept)
    return out


def _repair_tool_call_order(messages):
    """Move any messages interleaved between an assistant tool_calls message and its tool
    responses to after those responses (in place).

    OpenAI-compatible APIs reject a request when an assistant message carrying `tool_calls`
    is not immediately followed by the `tool` messages answering each call id. Shift such
    interleaved messages (e.g. an injected system reminder) past the tool results while
    preserving the list identity and everything else verbatim. When the list ends before a
    tool call was answered (e.g. a session persisted mid-tool-execution), a placeholder tool
    response is synthesized so the message sequence stays valid for the next request.
    """
    out = []
    i, n = 0, len(messages)
    while i < n:
        m = messages[i]
        out.append(m)
        i += 1
        if m.get("role") == "assistant" and m.get("tool_calls"):
            pending = {tc.get("id") for tc in m["tool_calls"] if tc.get("id")}
            buffered = []
            while i < n and pending:
                cur = messages[i]
                if cur.get("role") == "tool" and cur.get("tool_call_id") in pending:
                    pending.discard(cur["tool_call_id"])
                    out.append(cur)
                else:
                    buffered.append(cur)
                i += 1
            for missing in sorted(pending):
                out.append({
                    "role": "tool",
                    "tool_call_id": missing,
                    "content": ("Error: tool result unavailable (the session was interrupted "
                                "before this tool call completed)."),
                })
            out.extend(buffered)
    messages[:] = out
    return messages


_TOOL_RESULT_OMITTED = (
    "[Earlier tool result omitted to free context. Re-run the tool if you still need this information.]"
)


def _allowed_completion_tokens(prompt_tokens, context_window, requested_max_tokens):
    """Output allowance that leaves room for provider-side completion accounting."""
    room = (
        context_window - prompt_tokens
        - config.CONTEXT_SAFETY_TOKENS - config.CONTEXT_OUTPUT_OVERHEAD_TOKENS
    )
    return max(0, min(requested_max_tokens, room))


def _prune_old_tool_results(messages, tools, enable_thinking, reasoning_effort, target_tokens):
    """Replace the oldest large tool results with a short notice until under target.

    Tool-call/result pairing is preserved: every tool message stays in place with
    its original ``tool_call_id``. Only old tool output text is released.
    """
    work = list(messages)
    prompt = build_usage(work, tools, enable_thinking, reasoning_effort)["prompt_tokens"]
    if prompt <= target_tokens:
        return work
    marker_cost = estimate_tokens(_TOOL_RESULT_OMITTED)
    projected = prompt
    candidates = [
        i for i, m in enumerate(work)
        if isinstance(m, dict) and m.get("role") == "tool"
        and content_text(m.get("content")).strip() != _TOOL_RESULT_OMITTED
    ]
    for i in candidates:
        original = work[i]
        current_cost = content_tokens(original.get("content"))
        if current_cost <= marker_cost + 32:
            continue
        replacement = dict(original)
        replacement["content"] = _TOOL_RESULT_OMITTED
        work[i] = replacement
        projected -= max(0, current_cost - marker_cost)
        if projected <= target_tokens:
            prompt = build_usage(work, tools, enable_thinking, reasoning_effort)["prompt_tokens"]
            if prompt <= target_tokens:
                return work
            projected = prompt
    return work


def _drop_old_tool_exchanges(messages, tools, enable_thinking, reasoning_effort, target_tokens):
    """Emergency fallback: drop oldest complete assistant-tool groups until below target.

    A group starts with an assistant message carrying ``tool_calls`` and includes
    every immediately following tool result. Never splits a call/result pair.
    """
    work = list(messages)
    prompt = build_usage(work, tools, enable_thinking, reasoning_effort)["prompt_tokens"]
    while prompt > target_tokens:
        removed = False
        for i, msg in enumerate(work):
            if not isinstance(msg, dict) or msg.get("role") != "assistant" or not msg.get("tool_calls"):
                continue
            end = i + 1
            while end < len(work) and isinstance(work[end], dict) and work[end].get("role") == "tool":
                end += 1
            if end == i + 1:
                continue
            del work[i:end]
            removed = True
            break
        if not removed:
            break
        prompt = build_usage(work, tools, enable_thinking, reasoning_effort)["prompt_tokens"]
    return work


def _fit_context(client, cfg, messages, max_tokens, zh=False, *,
                 tools=None, enable_thinking=True, reasoning_effort=None,
                 prompt_tokens=None):
    """Enforce the exact DeepSeek prompt + completion budget before every request.

    Uses the official tokenizer, the effective thinking effort, top-level tool
    schemas and KFW's full context (including reasoning_content). If the prompt
    alone gets too close to the window, older history is summarized/released
    first. Returns ``(messages, effective_max_tokens)``.
    """
    context_window = _context_window(cfg)
    requested = max(1, int(max_tokens))
    prompt = (int(prompt_tokens) if prompt_tokens is not None
              else build_usage(messages, tools, enable_thinking, reasoning_effort)["prompt_tokens"])
    threshold = int(context_window * config.CONTEXT_USAGE_THRESHOLD)

    def allowed(p):
        return _allowed_completion_tokens(p, context_window, requested)

    def needs_release(p):
        return p >= threshold or allowed(p) < min(requested, config.CONTEXT_MIN_OUTPUT_TOKENS)

    if needs_release(prompt):
        # Preserve existing multi-turn behaviour: summarize earlier dialogue
        # turns while keeping the most recent turns verbatim.
        if client is not None:
            compressed = _compress_history(client, cfg, messages, zh=zh)
            if compressed is not messages:
                messages = compressed
                prompt = build_usage(messages, tools, enable_thinking, reasoning_effort)["prompt_tokens"]
        if needs_release(prompt):
            target = min(
                int(context_window * config.CONTEXT_RECOVERY_TARGET_RATIO),
                context_window - config.CONTEXT_SAFETY_TOKENS
                - config.CONTEXT_OUTPUT_OVERHEAD_TOKENS - config.CONTEXT_MIN_OUTPUT_TOKENS,
            )
            target = max(1, target)
            messages = _prune_old_tool_results(
                messages, tools, enable_thinking, reasoning_effort, target)
            prompt = build_usage(messages, tools, enable_thinking, reasoning_effort)["prompt_tokens"]
        if needs_release(prompt):
            target = max(1, min(
                int(context_window * config.CONTEXT_RECOVERY_TARGET_RATIO),
                context_window - config.CONTEXT_SAFETY_TOKENS
                - config.CONTEXT_OUTPUT_OVERHEAD_TOKENS - config.CONTEXT_MIN_OUTPUT_TOKENS,
            ))
            messages = _drop_old_tool_exchanges(
                messages, tools, enable_thinking, reasoning_effort, target)
            prompt = build_usage(messages, tools, enable_thinking, reasoning_effort)["prompt_tokens"]

    effective = allowed(prompt)
    if effective < 1:
        raise RuntimeError(
            "Context window is full even after releasing older tool results; "
            "start a new chat or increase the configured context window."
        )
    return messages, effective


_CONTEXT_OVERFLOW_RE = re.compile(
    r"maximum context length|context (?:length|window)|context[_ -](?:length|window)"
    r"|prompt is too long|input is too long|request too large",
    re.IGNORECASE,
)


def is_context_overflow_error(error_or_message):
    """Detect the provider's prompt+completion window rejection."""
    text = str(error_or_message or "")
    return bool(_CONTEXT_OVERFLOW_RE.search(text))


def reduce_context_now(messages, cfg, tools=None, enable_thinking=True, reasoning_effort=None):
    """Emergency reduction after the provider rejects a request for length.

    Returns ``(messages, changed)``. Deterministic: releases old tool output
    first, then drops oldest complete tool exchanges when still necessary.
    Does not call the model, so it is safe while unwinding a failed request.
    """
    window = _context_window(cfg)
    target = max(1, int(window * min(0.6, max(0.2, config.CONTEXT_RECOVERY_TARGET_RATIO - 0.12))))
    before = build_usage(messages, tools, enable_thinking, reasoning_effort)["prompt_tokens"]
    work = _prune_old_tool_results(messages, tools, enable_thinking, reasoning_effort, target)
    after = build_usage(work, tools, enable_thinking, reasoning_effort)["prompt_tokens"]
    if after > target:
        work = _drop_old_tool_exchanges(work, tools, enable_thinking, reasoning_effort, target)
        after = build_usage(work, tools, enable_thinking, reasoning_effort)["prompt_tokens"]
    changed = after < before or len(work) != len(messages)
    return work, changed


def _num(payload, key, default, cast):
    """Safely read a numeric parameter: fall back to the default when missing/empty, while preserving legal values such as 0.

    Note that `payload.get(key) or default` must not be used, otherwise 0 / 0.0 would be mistaken for missing.
    """
    v = payload.get(key)
    if v is None or v == "":
        return default
    try:
        return cast(v)
    except (TypeError, ValueError):
        return default


# ------------------------- SSE helpers -------------------------
def _create_with_retry(client, kwargs, max_attempts=4):
    """Call client.chat.completions.create with retry and exponential backoff.

    Retries only APIStatusError with status_code in (429, 500, 502, 503, 504) and
    APITimeoutError / APIConnectionError; any other error (including other 4xx) is re-raised
    immediately. Backoff is 2**attempt seconds plus uniform(0, 0.5) jitter, and the final
    attempt re-raises the original error.
    """
    last_error = None
    for attempt in range(1, max_attempts + 1):
        try:
            return client.chat.completions.create(**kwargs)
        except (APIStatusError, APITimeoutError, APIConnectionError) as e:
            if isinstance(e, APIStatusError) and e.status_code not in (429, 500, 502, 503, 504):
                raise
            last_error = e
        if attempt < max_attempts:
            time.sleep((2 ** attempt) + random.uniform(0, 0.5))
    raise last_error


# Parameters dropped (in order) when a backend rejects the request as unsupported, so the same
# code path works even if the endpoint rejects optional parameters.
_COMPAT_DROP_STEPS = (
    ("extra_body",),
    ("top_p", "temperature"),
    ("stream_options",),
)


def _create_compatible(client, kwargs, max_attempts=4):
    """Create a completion, degrading the request when a backend rejects optional parameters.

    Many OpenAI-compatible servers answer 400 for parameters they do not implement (extra_body
    vendor knobs, top_p/temperature on some推理 endpoints, stream_options, ...). On such a 400 the
    request is retried with those parameters removed, from the most vendor-specific to the most
    basic one, so a plain (model, messages, max_tokens, stream) request is always attempted
    before giving up. Non-400 errors keep the retry/backoff behaviour of `_create_with_retry`.
    """
    try:
        return _create_with_retry(client, kwargs, max_attempts=max_attempts)
    except APIStatusError as e:
        if getattr(e, "status_code", None) != 400:
            raise
        fallback = dict(kwargs)
        for drop in _COMPAT_DROP_STEPS:
            if not any(k in fallback for k in drop):
                continue
            for k in drop:
                fallback.pop(k, None)
            try:
                return client.chat.completions.create(**fallback)
            except APIStatusError:
                continue  # Try the next, even weaker request before reporting failure.
        raise


def _raw_sse(wfile, obj):
    data = json.dumps(obj, ensure_ascii=False)
    wfile.write(f"data: {data}\n\n".encode("utf-8"))
    wfile.flush()


def sse(wfile, obj):
    """Emit an SSE event.

    Delegates to `app.sse` when that has been monkeypatched (e.g. by the acceptance tests),
    otherwise writes directly. Keeping the indirection lets the modularized code stay patchable
    through `app.sse` exactly as before.
    """
    import sys
    app = sys.modules.get("app") or sys.modules.get("__main__")
    fn = getattr(app, "sse", None) if app is not None else None
    if fn is not None and fn is not sse:
        fn(wfile, obj)
        return
    _raw_sse(wfile, obj)


def _consume_stream(stream, wfile, start_time, tool_base=0, usage_acc=None):
    """Consume a streaming response: write SSE in real time and aggregate incremental content.

    Returns (completion_text, reasoning_text, tool_acc, usage, first_token_time, finish_reason).
    - Provider usage may arrive on ANY chunk. DeepSeek attaches it to the final chunk that
      also carries the finish_reason (not only to an extra empty-choices chunk), so every
      chunk is inspected. The last official sample replaces earlier samples for this call.
      When usage_acc is passed, its counters are replaced by that final sample as well.
    - tool_acc is {local index: {"id","name","arguments"}}, where the index does not include the tool_base offset.
    - finish_reason is taken from the last chunk that carries one (None when the backend reports none).
    """
    completion_text = ""
    reasoning_text = ""
    tool_acc = {}
    usage = None
    first_token_time = None
    finish_reason = None

    for chunk in stream:
        # OpenAI-style providers normally send usage on an extra choices=[] chunk, but
        # DeepSeek sends it on the final finish_reason chunk when tools are enabled.
        # Inspect every chunk and keep the last provider sample (samples are cumulative,
        # so summing them would double-count the call).
        u = getattr(chunk, "usage", None)
        if u is not None:
            piece = {
                "prompt_tokens": int(getattr(u, "prompt_tokens", 0) or 0),
                "completion_tokens": int(getattr(u, "completion_tokens", 0) or 0),
                "total_tokens": int(getattr(u, "total_tokens", 0) or 0),
                "prompt_cache_hit_tokens": int(getattr(u, "prompt_cache_hit_tokens", 0) or 0),
                "prompt_cache_miss_tokens": int(getattr(u, "prompt_cache_miss_tokens", 0) or 0),
            }
            if not piece["total_tokens"]:
                piece["total_tokens"] = piece["prompt_tokens"] + piece["completion_tokens"]
            usage = piece
            if usage_acc is not None:
                for k in usage_acc:
                    usage_acc[k] = piece.get(k, 0)

        if not chunk.choices:
            continue

        # Finish reason is only present on the final chunk of a turn.
        choice = chunk.choices[0]
        fr = getattr(choice, "finish_reason", None)
        if fr:
            finish_reason = fr
        delta = getattr(choice, "delta", None)
        if delta is None:
            continue

        # Reasoning process (Chain of Thought) real-time streaming output
        reasoning = getattr(delta, "reasoning_content", None) or getattr(delta, "reasoning", None)
        if reasoning:
            if first_token_time is None:
                first_token_time = time.monotonic()
            reasoning_text += reasoning
            sse(wfile, {"type": "reasoning", "content": reasoning})

        # Tool calls (e.g. python / terminal): aggregate incremental arguments by index
        for tc in getattr(delta, "tool_calls", None) or []:
            idx = getattr(tc, "index", 0) or 0
            item = tool_acc.setdefault(idx, {"id": "", "name": "", "arguments": ""})
            if getattr(tc, "id", None):
                item["id"] = tc.id
            fn = getattr(tc, "function", None)
            name = getattr(fn, "name", None) if fn is not None else None
            arguments = getattr(fn, "arguments", None) if fn is not None else None
            # Match DSH's first-token rule: an empty protocol-only delta does not start
            # decode timing; a name-bearing or arguments-bearing tool delta does.
            if first_token_time is None and (name or arguments):
                first_token_time = time.monotonic()
            if fn:
                if name:
                    item["name"] = name
                if arguments:
                    item["arguments"] += arguments
            sse(wfile, {"type": "tool_call", "index": tool_base + idx,
                        "name": item["name"], "arguments": item["arguments"]})

        content = getattr(delta, "content", None)
        if content:
            if first_token_time is None:
                first_token_time = time.monotonic()
            completion_text += content
            sse(wfile, {"type": "delta", "content": content})

    return completion_text, reasoning_text, tool_acc, usage, first_token_time, finish_reason


def _emit_usage(wfile, usage, start_time, first_token_time, model=None, model_usages=None,
                completion_time=None, estimated=False):
    """Emit one usage event for a completed model call (or one planning aggregate).

    All timestamps must be monotonic. `elapsed_ms` is model wall time (start → completion),
    `first_token_ms` is TTFT (start → first token), and `decode_ms` is first token →
    completion. Speed follows DSH's decode-throughput definition:
        completion_tokens / (decode_ms / 1000)
    so first-token latency, tool execution and queue waits do not depress tok/s.

    `model` is the API model id that produced this usage (used by the frontend to price
    multi-model runs such as the Auto model); it is omitted when unknown. `model_usages`
    optionally maps each model id to its own token counts so a multi-model run can be
    priced per model. `estimated=True` marks locally estimated fallbacks; the KFW UI
    ignores those so displayed metrics remain provider-reported only.
    """
    if completion_time is None:
        completion_time = time.monotonic()
    prompt_tokens = int(usage.get("prompt_tokens", 0) or 0)
    completion_tokens = int(usage.get("completion_tokens", 0) or 0)
    total_tokens = int(usage.get("total_tokens", 0) or 0) or (prompt_tokens + completion_tokens)
    elapsed_ms = max(0, int(round((completion_time - start_time) * 1000)))
    first_token_ms = (
        max(0, int(round((first_token_time - start_time) * 1000)))
        if first_token_time is not None else None
    )
    decode_ms = (
        max(0, int(round((completion_time - first_token_time) * 1000)))
        if first_token_time is not None else None
    )
    decode_s = decode_ms / 1000.0 if decode_ms is not None else 0.0
    tokens_per_second = round(completion_tokens / decode_s, 1) if decode_s > 0 else 0.0
    event = {
        "type": "usage",
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "prompt_cache_hit_tokens": usage.get("prompt_cache_hit_tokens", 0),
        "prompt_cache_miss_tokens": usage.get("prompt_cache_miss_tokens", 0),
        "elapsed_ms": elapsed_ms,
        "first_token_ms": first_token_ms,
        "decode_ms": decode_ms,
        "tokens_per_second": tokens_per_second,
        "usage_source": "estimated" if estimated else "provider",
        # Wall-clock settlement time lets the UI price a call in the Beijing-time period in
        # which it actually completed, rather than when a restored tab happens to render it.
        "completed_at_ms": int(time.time() * 1000),
    }
    if model:
        event["model"] = model
    if model_usages:
        event["model_usages"] = model_usages
    sse(wfile, event)
