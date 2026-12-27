# -*- coding: utf-8 -*-
"""Recover display chat history from KFW's persisted Agent run snapshots.

The browser owns the display history (assistant answers, work steps, phase plans).  The
Agent loop separately snapshots its raw model context to ``.sessions/<runId>.json``.
When the browser history is stale or a persistence write was lost (page closed, storage
quota, background tab), the raw session file still contains the work the Agent performed.

This module projects that raw state into the assistant-message shape the chat UI already
renders (``steps`` / ``phases`` / ``content``), without touching the raw session file.
It is deliberately defensive: a malformed or unrelated session returns the history entry
unchanged instead of breaking the history endpoint.
"""
from __future__ import annotations

import copy
import json
import re

def _text(value):
    """Best-effort plain text for a history/session message content value."""
    if isinstance(value, str):
        return value
    if value is None:
        return ""
    if isinstance(value, list):
        parts = []
        for part in value:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                kind = part.get("type")
                if kind in ("text", "input_text", "output_text"):
                    parts.append(str(part.get("text") or ""))
                elif kind in ("image_url", "input_image", "image"):
                    parts.append("[image]")
                elif kind in ("file", "document"):
                    parts.append("[document]")
                elif "text" in part:
                    parts.append(str(part.get("text") or ""))
        return "\n".join(p for p in parts if p)
    if isinstance(value, dict):
        if "text" in value:
            return str(value.get("text") or "")
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _norm(value):
    return re.sub(r"\s+", " ", _text(value)).strip()


def _split_turns(raw_messages):
    """Split raw session messages into user turns.

    Each turn is ``{"user": raw_user_message, "messages": [assistant/tool messages]}``.
    System messages (the system prompt and the re-injected plan progress block) are not
    part of the visible work process, so they are skipped here.
    """
    turns = []
    current = None
    if not isinstance(raw_messages, list):
        return turns
    for message in raw_messages:
        if not isinstance(message, dict):
            continue
        role = message.get("role")
        if role == "user":
            current = {"user": message, "messages": []}
            turns.append(current)
        elif current is not None and role in ("assistant", "tool"):
            current["messages"].append(message)
    return turns


def _last_final_answer(raw_messages):
    """Return the last plain assistant answer in one turn, if the session recorded it.

    Continuation chunks (the output-limit "keep going" path) are consecutive text-only
    assistant messages separated only by system nudges; join them back together.
    """
    messages = raw_messages or []
    last = None
    for index in range(len(messages) - 1, -1, -1):
        message = messages[index]
        if isinstance(message, dict) and message.get("role") == "assistant":
            last = index
            break
    if last is None or messages[last].get("tool_calls"):
        return ""
    chunks = []
    for index in range(last, -1, -1):
        message = messages[index]
        if not isinstance(message, dict):
            break
        role = message.get("role")
        if role == "system":
            continue
        if role != "assistant" or message.get("tool_calls"):
            break
        text = _text(message.get("content"))
        if text:
            chunks.append(text)
    return "".join(reversed(chunks))


def build_steps(raw_messages, zh=False):
    """Project one turn's raw messages into the UI's persisted ``steps`` structure.

    One step corresponds to one model call (an assistant message).  It carries the
    reasoning text and every tool call / result of that call.  Prompt previews are not
    stored here: they can be many megabytes for long runs and are not recoverable from
    the session snapshot anyway.
    """
    results = {}
    for message in raw_messages or []:
        if isinstance(message, dict) and message.get("role") == "tool":
            call_id = message.get("tool_call_id")
            if call_id:
                results[call_id] = _text(message.get("content"))

    steps = []
    tool_index = 0
    step_number = 0
    for message in raw_messages or []:
        if not isinstance(message, dict) or message.get("role") != "assistant":
            continue
        step_number += 1
        items = []
        names = []
        for call in message.get("tool_calls") or []:
            if not isinstance(call, dict):
                continue
            fn = call.get("function") or {}
            name = str(fn.get("name") or call.get("name") or "tool")
            arguments = fn.get("arguments")
            if not isinstance(arguments, str):
                arguments = json.dumps(arguments if arguments is not None else {}, ensure_ascii=False)
            call_id = call.get("id")
            has_result = bool(call_id) and call_id in results
            items.append({
                "kind": "tool",
                "name": name,
                "text": arguments,
                "result": results.get(call_id, ""),
                "status": "done" if has_result else "pending",
                "index": tool_index,
            })
            tool_index += 1
            if name and name not in names:
                names.append(name)
        reasoning = message.get("reasoning_content")
        if reasoning is None:
            reasoning = message.get("reasoning")
        steps.append({
            "label": (("步骤 %d" if zh else "Step %d") % step_number),
            "model": "",
            "reason": str(reasoning or ""),
            "meta": " · ".join(names),
            "prompt": None,
            "promptTruncated": False,
            "items": items,
        })
    return steps


def _is_zh(entry):
    messages = entry.get("messages") if isinstance(entry.get("messages"), list) else []
    first = messages[0].get("content") if messages and isinstance(messages[0], dict) else ""
    sample = _text(entry.get("title")) + " " + _text(first)
    return bool(re.search(r"[\u3400-\u9fff]", sample))


def _session_ms(raw):
    try:
        value = float(raw or 0)
    except (TypeError, ValueError):
        return 0
    # KFW writes seconds today; tolerate milliseconds from future/older variants.
    if value > 1e11:
        return int(value)
    return int(value * 1000)


def _canonical_and_aligned(messages, turns):
    """True when history pairs alternate and its user prompts prefix-match raw turns."""
    if len(messages) % 2 != 0:
        return False
    for i, message in enumerate(messages):
        if not isinstance(message, dict):
            return False
        if message.get("role") != ("user" if i % 2 == 0 else "assistant"):
            return False
    history_users = [messages[i] for i in range(0, len(messages), 2)]
    if not history_users:
        return False
    if len(turns) < len(history_users):
        return False
    for i, message in enumerate(history_users):
        if _norm(message.get("content")) != _norm(turns[i]["user"].get("content")):
            return False
    return True


def _fill_assistant(target, turn, *, is_last, phases, elapsed_ms, zh, changed):
    """Fill missing display data on one assistant message (never discard richer saved data)."""
    raw_messages = turn["messages"]

    final_text = _last_final_answer(raw_messages)
    if final_text and (not _text(target.get("content")).strip()
                       or len(final_text) > len(_text(target.get("content")).strip())):
        target["content"] = final_text
        changed[0] = True

    steps = build_steps(raw_messages, zh=zh)
    if steps and not target.get("steps"):
        target["steps"] = steps
        changed[0] = True

    if is_last:
        if phases and not target.get("phases"):
            target["phases"] = copy.deepcopy(phases)
            changed[0] = True
        if elapsed_ms and not target.get("elapsedMs"):
            target["elapsedMs"] = elapsed_ms
            changed[0] = True

    # No final reply text survived.  The work process may still be fully intact, so mark
    # the reply as interrupted instead of rendering it as a finished empty answer.
    if not _text(target.get("content")).strip():
        if not target.get("interrupted"):
            target["interrupted"] = True
            changed[0] = True
    elif target.pop("interrupted", None) is not None:
        changed[0] = True


def recover_history_entry(entry, session_state):
    """Return ``(entry, changed)`` enriched from a raw ``.sessions`` snapshot.

    The projection is additive: existing answers, steps, phases, costs and file-change
    badges always win; only missing fields are filled.  If the raw session has extra
    user turns that the browser history never received, they are appended as well.
    """
    if not isinstance(entry, dict) or not isinstance(session_state, dict):
        return entry, False
    messages = entry.get("messages")
    if not isinstance(messages, list) or not messages:
        return entry, False
    raw_messages = session_state.get("messages")
    if not isinstance(raw_messages, list) or not raw_messages:
        return entry, False

    turns = _split_turns(raw_messages)
    if not turns:
        return entry, False

    out = copy.deepcopy(entry)
    out_messages = out["messages"]
    changed = [False]
    zh = _is_zh(out)
    session_updated = _session_ms(session_state.get("updated_at"))
    elapsed_ms = None
    try:
        started = float(session_state.get("started_at") or 0)
        updated = float(session_state.get("updated_at") or 0)
        if started > 0 and updated > started:
            # Session timestamps are seconds (milliseconds only in defensive variants).
            factor = 1000.0 if started < 1e11 else 1.0
            elapsed_ms = int(max(0.0, (updated - started) * factor))
    except (TypeError, ValueError):
        elapsed_ms = None
    phases = session_state.get("progress") if isinstance(session_state.get("progress"), list) else []

    aligned = _canonical_and_aligned(out_messages, turns)
    if aligned:
        pair_count = len(out_messages) // 2
        for i, turn in enumerate(turns):
            is_last = (i == len(turns) - 1)
            if i < pair_count:
                assistant = out_messages[2 * i + 1]
            else:
                # The raw session has work the display history never received.  Append it
                # as a normal user/assistant pair so the whole conversation is recoverable.
                out_messages.append({"role": "user", "content": _text(turn["user"].get("content"))})
                assistant = {"role": "assistant", "content": ""}
                out_messages.append(assistant)
                changed[0] = True
            _fill_assistant(assistant, turn, is_last=is_last, phases=phases,
                            elapsed_ms=elapsed_ms, zh=zh, changed=changed)
    else:
        # Unusual/compacted histories are not rebuilt wholesale.  Recover only the last
        # assistant reply when its user prompt can be matched to a raw turn.
        last_assistant = None
        last_user = None
        for message in reversed(out_messages):
            if last_assistant is None and isinstance(message, dict) and message.get("role") == "assistant":
                last_assistant = message
            elif last_assistant is not None and isinstance(message, dict) and message.get("role") == "user":
                last_user = message
                break
        if last_assistant is not None and last_user is not None:
            wanted = _norm(last_user.get("content"))
            for i in range(len(turns) - 1, -1, -1):
                if _norm(turns[i]["user"].get("content")) == wanted:
                    _fill_assistant(last_assistant, turns[i], is_last=True, phases=phases,
                                    elapsed_ms=elapsed_ms, zh=zh, changed=changed)
                    break

    if not changed[0]:
        return entry, False

    # The browser rebuilds this digest from messages + steps on load.  Drop the old digest,
    # which was computed from the stub and would not mention the recovered work.
    out["context"] = ""
    out["updatedAt"] = max(int(out.get("updatedAt") or 0), session_updated or 0)
    if not out.get("generationMs"):
        total = 0
        for message in out_messages:
            if isinstance(message, dict) and message.get("role") == "assistant":
                try:
                    total += int(message.get("elapsedMs") or 0)
                except (TypeError, ValueError):
                    pass
        if total:
            out["generationMs"] = total
    return out, True


def recover_history(history, load_session):
    """Enrich every recoverable entry of a ``/api/chat-history`` dict.

    ``load_session(run_id)`` is injected by the server so this module stays independent of
    the session storage directory (and easy to unit-test).
    """
    if not isinstance(history, dict) or not isinstance(history.get("list"), list):
        return history
    out = dict(history)
    entries = []
    for entry in history["list"]:
        try:
            run_id = entry.get("runId") if isinstance(entry, dict) else None
            state = load_session(run_id) if run_id else None
            enriched, _changed = recover_history_entry(entry, state)
            entries.append(enriched)
        except Exception:
            # Recovery is best-effort and must never break the history endpoint.
            entries.append(entry)
    out["list"] = entries
    return out
