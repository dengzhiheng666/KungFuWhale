# -*- coding: utf-8 -*-
"""Prompt co-creation inside Video Agent for new projects and scoped re-planning.

Conversations stay separate from project data and never modify/create a project until the user
reviews and approves the final prompt. Approval is the execution authorization: new projects are
created and planned, full re-plans call the planner, and partial re-plans ask Video Agent to apply
only the approved scope. Paid MiniMax actions still need their own approval cards.
"""
from __future__ import annotations

import copy
import json
import re
import threading
from typing import Any

import video_director as vd
import video_studio as vs

_LOCK = threading.RLock()


def _now() -> str:
    return vs._now()


def _uid() -> str:
    return vs._uid("pcs_", 12)


def _store_path():
    return vs.data_dir() / "prompt_consults.json"


def _load() -> dict[str, Any]:
    path = _store_path()
    if not path.exists():
        return {"consults": []}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"consults": []}
    if not isinstance(data, dict) or not isinstance(data.get("consults"), list):
        return {"consults": []}
    return data


def _save(data: dict[str, Any]) -> None:
    path = _store_path()
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    tmp.replace(path)


def _find(data: dict[str, Any], cid: str) -> dict[str, Any]:
    for c in data.get("consults") or []:
        if c.get("id") == cid:
            return c
    raise vs.VideoStudioError("Prompt consultation not found.", kind="not_found", status=404)


def _public(c: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(c)


def get_consult(cid: str) -> dict[str, Any]:
    with _LOCK:
        return _public(_find(_load(), cid))


def list_active() -> list[dict[str, Any]]:
    with _LOCK:
        rows = [c for c in _load().get("consults") or [] if c.get("status") in ("chatting", "ready")]
        rows.sort(key=lambda c: str(c.get("updated_at") or ""), reverse=True)
        return [_public(c) for c in rows]


def _initial_message(mode: str, lang: str = "zh") -> str:
    zh = not str(lang or "").lower().startswith("en")
    if mode == "new":
        if zh:
            return ("我们一起把想法整理成一份可执行的最终 Prompt。请告诉我：想做什么主题、给谁看、大约多长、最想讲清哪几件事、喜欢的风格，以及必须包含的内容。"
                    "信息不够我会继续追问；整理好后会先把最终 Prompt 给你审阅，你可以直接编辑。只有你批准后，我才会创建项目并开始制作。")
        return ("Let's shape your idea into a final, executable prompt together. Tell me the topic, audience, target duration, key points, style and anything that must be included. "
                "I may ask a few focused questions. Once ready I will show the final prompt for you to edit and review; nothing is created or produced until you approve it.")
    if zh:
        return ("我们来一起把这份 Prompt 改得更好。左侧已显示当前完整最终 Prompt；你可以在右侧上方按「受众与语气 / 内容与结构 / 视觉风格 / 人物角色」选择想改的方向，并在每个分区的输入框里补充自己的想法，然后点「把我的选择交给 DeepSeek」。也可以像平时一样直接告诉我你想怎么改。"
                "我会先用简短的选择题确认还不清楚的细节，然后给出一份完整、可编辑的修订 Prompt 和修改范围。没有选择的分区保持原样；只有你批准后才会真正修改项目，付费动作仍需单独批准。")
    return ("Let's make this Prompt better together. The current full final Prompt is shown on the left. On the right you can pick a direction for Audience & tone, Content & structure, Visual style & imagery, and Characters & performance, then add your own notes in each section's input box and click “Send my choices to DeepSeek”. You can also simply tell me in the chat what to change. "
            "I will confirm unclear details with short multiple-choice questions, then return a complete editable revised Prompt and change scope. Sections you do not choose stay unchanged; nothing changes until you approve it, and paid actions still need separate approval.")


def start(mode: str, project_id: str | None = None, lang: str = "zh") -> dict[str, Any]:
    mode = str(mode or "new").strip().lower()
    if mode not in ("new", "replan"):
        raise vs.VideoStudioError("Unknown prompt consultation mode.")
    if mode == "replan":
        project_id = str(project_id or "").strip()
        if not project_id:
            raise vs.VideoStudioError("Choose a project to re-plan first.")
        vs.get_project(project_id)
    else:
        project_id = None
    with _LOCK:
        data = _load()
        # Starting a fresh conversation supersedes older idle conversations for the same target.
        for old in data.get("consults") or []:
            if old.get("status") in ("chatting", "ready") and old.get("mode") == mode and old.get("project_id") == project_id:
                old["status"] = "cancelled"
                old["updated_at"] = _now()
        cid = _uid()
        now = _now()
        consult = {
            "id": cid, "mode": mode, "project_id": project_id, "lang": "en" if str(lang).lower().startswith("en") else "zh",
            "status": "chatting", "messages": [{"id": vs._uid("pcm_"), "role": "assistant", "content": _initial_message(mode, lang), "created_at": now, "meta": {"kind": "consult_welcome"}}],
            "final_prompt": None, "created_at": now, "updated_at": now,
        }
        data.setdefault("consults", []).append(consult)
        _save(data)
        return _public(consult)


def _project_context(project_id: str) -> dict[str, Any]:
    p = vs.get_project(project_id)
    plan = p.get("plan") or {}
    scenes = []
    for sc in plan.get("scenes") or []:
        scenes.append({
            "id": sc.get("id"), "title": str(sc.get("title") or "")[:160],
            "duration_sec": sc.get("duration_sec") or sc.get("duration"),
            "visual_mode": sc.get("visual_mode") or "h3",
            "summary": str(sc.get("summary") or sc.get("goal") or "")[:240],
            "lines": [str(ln.get("text") or "")[:180] for ln in (sc.get("lines") or [])][:5],
        })
    return {
        "title": plan.get("title") or p.get("name") or "",
        "logline": str(plan.get("logline") or "")[:600],
        "plan_status": p.get("plan_status"),
        "language": plan.get("language") or (p.get("brief") or {}).get("language") or "zh-CN",
        "duration_sec": plan.get("duration_sec") or (p.get("brief") or {}).get("duration_sec"),
        "scenes": scenes[:20],
        "cast": [{"id": c.get("id"), "name": c.get("name"), "role": c.get("role"),
                  "description": str(c.get("description") or "")[:500]} for c in (plan.get("cast") or [])][:12],
        "final_prompt": str((p.get("brief") or {}).get("prompt") or "")[:6000],
        "brief": {k: (p.get("brief") or {}).get(k) for k in ("topic", "grade", "style", "objectives", "must_include") if (p.get("brief") or {}).get(k)},
    }


def _system_prompt(mode: str) -> str:
    target = ("create a brand-new video project from scratch" if mode == "new"
              else "modify an existing video project via the user's requested scope (partial changes or a full re-plan)")
    return (
        "You are the Video Agent inside Kung Fu Whale Video Studio, helping the user co-create a FINAL prompt in conversation. "
        "The goal is to " + target + ". No project changes happen during this conversation; the user will review and edit the final prompt and must explicitly approve it before implementation. "
        "Use an interactive, thoughtful, concise style in the user's language (Simplified Chinese unless the user clearly writes another language). "
        "When anything material is unclear, ask clarifying questions in a user-friendly MULTIPLE-CHOICE form instead of an open-ended list. "
        "If the request is vague or has material gaps, ask 1–3 focused questions; offer sensible suggestions and make the first option the recommended one when appropriate. "
        "If the user says the prompt is not good, wants something changed, or adds requirements, refine it with them and produce a revised final prompt. "
        "Do not ask endless questions: when you have enough information (or the user asks you to decide / proceed), create the best concrete final prompt with reasonable assumptions. "
        "A prompt is ready when it is self-contained, specific and directly executable: include the topic/goal, audience, target length, structure or key scenes, must-include content, style/visual direction, narration/audio needs, and any constraints or acceptance criteria. "
        "Return ONLY one strict JSON object with exactly this shape:\n"
        "{\"reply\":\"short natural message to the user\",\"ready\":true|false,"
        "\"questions\":[{\"question\":\"one focused question\",\"options\":[{\"label\":\"short choice label\",\"description\":\"one short helpful explanation\"}]}],"
        "\"optimizations\":[{\"label\":\"short option title\",\"description\":\"one-line benefit/what will be improved\",\"instruction\":\"specific, self-contained instruction to revise the prompt in this direction\"}],"
        "\"final_prompt\":{\"title\":\"short project title\",\"prompt\":\"the polished self-contained final prompt\",\"scope\":\"full\"|\"partial\",\"scope_detail\":\"for partial: exactly which scenes/aspects to change and what to keep unchanged; for full: brief explanation\",\"language\":\"zh-CN\"|\"en\",\"duration_sec\":number,\"topic\":\"topic\",\"audience\":\"target audience\",\"style\":\"style\",\"objectives\":\"desired outcome\",\"must_include\":\"must-include details\"}}\n"
        "STRICT RULES:\n"
        "1. When ready=false: final_prompt MUST be null, and questions MUST be a non-empty array of 1–3 focused questions. Every question MUST have 2–4 concise, concrete options, each with a label and a one-line helpful description. Make selections easy: prefer specific choices over asking the user to write an open-ended answer. Give the choices directly in JSON; never write them as a numbered prose list in reply.\n"
        "2. Do NOT add an 'other / 自己输入' option yourself. The app automatically appends a final 'Other · write my own answer' choice with a text input to every question. The user may choose one option or type their own answer.\n"
        "3. When asking questions, reply should only be a brief friendly sentence (what you are confirming and why); the selectable choices live in questions. Never put a long list of questions or options inside reply.\n"
        "4. When ready=true: final_prompt is required and well formed; questions should be []. You MUST also return exactly 3 distinct, concrete optional next-step prompt improvements in optimizations: each has a short label, a one-line description, and a specific instruction. These appear as three selectable buttons to continue refining the Prompt; make them tailored to this video's remaining improvement opportunities, not generic filler. They are optional — the user can still approve the current prompt as-is. When ready=false, set optimizations to []. For a new project scope MUST be 'full'. "
        "For an existing project, use scope='partial' when the user asks to change only specific scenes/aspects while retaining the rest; make scope_detail explicit about what changes and what must remain untouched. Use scope='full' when the user wants a complete re-plan/replacement.\n"
        "5. Revision requests may arrive as structured section notes (Audience & tone / Content & structure / Visual style & imagery / Characters & performance, plus optional must-keep items). Treat each selected direction and custom note as the user's requested change; only alter those sections and keep everything else unchanged. Ask concise multiple-choice follow-ups only if a material choice is ambiguous, then return a complete revised final Prompt for review. When the user is replying to your multiple-choice questions (for example '1. B, 2. A' or free text), incorporate their answers, do not repeat the same questions, and move toward ready=true. "
        "Never claim the prompt has been approved or implemented; never auto-approve paid actions. The final prompt is a proposal for the user's review."
    )


def _clean_questions(raw: Any) -> list[dict[str, Any]]:
    """Validate structured clarification questions: 1–3 questions, each with 2–4 concrete choices (UI appends Other)."""
    if not isinstance(raw, list):
        return []
    out: list[dict[str, Any]] = []
    for q in raw[:3]:
        if isinstance(q, str):
            q = {"question": q, "options": []}
        if not isinstance(q, dict):
            continue
        question = str(q.get("question") or q.get("prompt") or q.get("text") or "").strip()[:500]
        if not question:
            continue
        options: list[dict[str, str]] = []
        seen: set[str] = set()
        for opt in q.get("options") or []:
            if isinstance(opt, str):
                label, desc = opt.strip(), ""
            elif isinstance(opt, dict):
                label = str(opt.get("label") or opt.get("value") or opt.get("text") or "").strip()
                desc = str(opt.get("description") or opt.get("desc") or opt.get("hint") or "").strip()
            else:
                continue
            label = re.sub(r"\s+", " ", label)[:140]
            desc = re.sub(r"\s+", " ", desc)[:280]
            if not label or label in seen:
                continue
            if re.match(r"^(other|其他|自己输入|自定义|write my own|自己的答案)", label, re.I):
                continue  # the app always adds this final free-text option
            seen.add(label)
            options.append({"label": label, "description": desc})
            if len(options) == 4:
                break
        if len(options) >= 2:
            out.append({"id": "q%d" % (len(out) + 1), "question": question, "options": options})
    return out


def _fallback_optimizations(final: dict[str, Any] | None, mode: str) -> list[dict[str, str]]:
    title = str((final or {}).get("title") or "这份视频").strip()[:60]
    audience = str((final or {}).get("audience") or "目标受众").strip()[:60]
    return [
        {"label": "更简洁有力", "description": "压缩重复表述，让结构和节奏更紧凑、更容易一次读懂。",
         "instruction": "请在保留主题与必含内容的前提下，把最终 Prompt 改得更简洁、重点更突出；删去重复与冗词，强化结构节奏，并返回更新后的完整 Prompt。"},
        {"label": "强化画面与风格", "description": "补充更具体的画面语言、色彩、构图和关键场景的视觉提示。",
         "instruction": "请保留现有主题和内容，进一步强化视觉风格与画面执行描述：补充具体的画面语言、色彩、构图、关键场景的视觉提示与节奏，并返回更新后的完整 Prompt。"},
        {"label": "更贴合受众", "description": "按目标受众重新校准讲解深度、术语与表达方式。",
         "instruction": "请围绕目标受众（" + audience + "）重新校准讲解深度、术语和表达方式，让内容更容易理解；保留主题与必含内容，并返回更新后的完整 Prompt。"},
    ]


def _clean_optimizations(raw: Any, final: dict[str, Any] | None, mode: str) -> list[dict[str, str]]:
    """Return exactly three optional next-step prompt refinements; fallback guarantees three choices."""
    fallback = _fallback_optimizations(final, mode)
    out: list[dict[str, str]] = []
    seen: set[str] = set()
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, str):
                item = {"label": item, "description": "", "instruction": item}
            if not isinstance(item, dict):
                continue
            label = re.sub(r"\s+", " ", str(item.get("label") or item.get("title") or "")).strip()[:36]
            desc = re.sub(r"\s+", " ", str(item.get("description") or item.get("desc") or "")).strip()[:220]
            instr = str(item.get("instruction") or item.get("prompt") or item.get("request") or "").strip()[:1800]
            if not label or not instr:
                continue
            if not desc:
                desc = "按这个方向继续优化最终 Prompt，仍会先给你审阅。"
            if label in seen:
                continue
            seen.add(label); out.append({"label": label, "description": desc, "instruction": instr})
            if len(out) == 3:
                break
    for fb in fallback:
        if len(out) >= 3:
            break
        if fb["label"] in seen:
            continue
        seen.add(fb["label"]); out.append(fb)
    return out[:3]


def _clean_final(obj: Any, mode: str, base: dict[str, Any] | None = None) -> dict[str, Any] | None:
    if not isinstance(obj, dict):
        return None
    base = base if isinstance(base, dict) else {}
    title = str(obj.get("title") or base.get("title") or "").strip()[:140]
    prompt = str(obj.get("prompt") or base.get("prompt") or "").strip()
    if not title or len(prompt) < 12:
        return None
    prompt = prompt[:12000]
    scope = str(obj.get("scope") or base.get("scope") or "full").strip().lower()
    if mode == "new" or scope not in ("partial", "full"):
        scope = "full"
    detail = str(obj.get("scope_detail") if obj.get("scope_detail") is not None else base.get("scope_detail") or "").strip()[:2000]
    def num(v: Any, fallback: int) -> int:
        try:
            n = int(float(v))
            return max(4, min(600, n))
        except Exception:
            return fallback
    lang = str(obj.get("language") or base.get("language") or "zh-CN").strip()
    if not (lang.lower().startswith("zh") or lang.lower().startswith("en")):
        lang = "zh-CN"
    def txt(key: str, limit: int) -> str:
        return str(obj.get(key) if obj.get(key) is not None else base.get(key) or "").strip()[:limit]
    return {"title": title, "prompt": prompt, "scope": scope, "scope_detail": detail, "language": "zh-CN" if lang.lower().startswith("zh") else "en",
            "duration_sec": num(obj.get("duration_sec") if obj.get("duration_sec") is not None else base.get("duration_sec"), 60),
            "topic": txt("topic", 400), "audience": txt("audience", 300), "style": txt("style", 400),
            "objectives": txt("objectives", 800), "must_include": txt("must_include", 1000)}


def message(cid: str, text: str, draft: dict[str, Any] | None = None) -> dict[str, Any]:
    text = str(text or "").strip()
    if not text:
        raise vs.VideoStudioError("Write a message for Video Agent first.")
    if len(text) > 12000:
        raise vs.VideoStudioError("That message is too long. Keep it under 12,000 characters.")
    with _LOCK:
        data = _load()
        c = _find(data, cid)
        if c.get("status") not in ("chatting", "ready"):
            raise vs.VideoStudioError("This prompt consultation is not open for messages any more.")
        mode = c.get("mode") or "new"
        project_id = c.get("project_id")
        now = _now()
        c["messages"].append({"id": vs._uid("pcm_"), "role": "user", "content": text, "created_at": now, "meta": {}})
        c["updated_at"] = now
        history = copy.deepcopy(c.get("messages") or [])
        existing_final = copy.deepcopy(c.get("final_prompt") or {})
        # Preserve unsaved edits in the user's review editor when they choose an optimization option or send another message.
        if isinstance(draft, dict) and existing_final:
            try:
                merged_draft = _clean_final({**existing_final, **draft}, mode, existing_final)
                if merged_draft:
                    existing_final = merged_draft
            except Exception:
                pass
        _save(data)
    context: dict[str, Any] = {"mode": mode, "existing_final_prompt": existing_final or None}
    if mode == "replan" and project_id:
        try:
            context["project"] = _project_context(project_id)
        except Exception as exc:
            context["project_error"] = str(exc)[:300]
    messages = [{"role": "system", "content": _system_prompt(mode) + "\n\nContext:\n" + json.dumps(context, ensure_ascii=False)[:14000]}]
    for m in history[-20:]:
        role = "user" if m.get("role") == "user" else "assistant"
        content = str(m.get("content") or "")[:5000]
        if content:
            messages.append({"role": role, "content": content})
    def _ask(msgs: list[dict[str, Any]]) -> tuple[str, Any]:
        response = vd._complete_checked(msgs, max_tokens=2200, temperature=0.4, which="flash", thinking=False)
        raw_text = response.choices[0].message.content or ""
        try:
            return raw_text, vd._extract_json(raw_text)
        except Exception:
            return raw_text, None
    raw, parsed = _ask(messages)
    if not isinstance(parsed, dict):
        # One corrective retry for malformed JSON.
        raw, parsed = _ask(messages + [
            {"role": "user", "content": "Return ONLY one strict JSON object now in the required schema (reply, ready, questions, final_prompt). No markdown or commentary. If you need clarification, include 1–3 questions each with 2–4 options in questions."},
        ])
    if not isinstance(parsed, dict):
        raise vs.VideoStudioError("DeepSeek Flash returned an unexpected prompt-consultation response. Please try again.", kind="consult")
    def _interpret(p: dict[str, Any]) -> tuple[str, dict[str, Any] | None, list[dict[str, Any]]]:
        text = str(p.get("reply") or "").strip()[:6000]
        prompt_obj = _clean_final(p.get("final_prompt"), mode, existing_final) if p.get("ready") else None
        qs = [] if prompt_obj else _clean_questions(p.get("questions"))
        return text, prompt_obj, qs
    reply, final, questions = _interpret(parsed)
    if final is None and not questions:
        # The model asked something in prose without structured multiple choice. Retry once and force selectable choices.
        correction = "Your previous reply did not provide selectable multiple-choice questions (questions was empty/invalid). "                      "Return ONLY strict JSON for the same clarification: ready=false, final_prompt=null, questions with 1–3 focused questions, each having 2–4 concise options {label, description}. "                      "Put only a short intro in reply — do not list all questions/options in prose. Do not add an 'Other' option; the app adds it."
        raw2, parsed2 = _ask(messages + [{"role": "assistant", "content": raw[:4000]}, {"role": "user", "content": correction}])
        if isinstance(parsed2, dict):
            reply2, final2, questions2 = _interpret(parsed2)
            if final2 is not None or questions2:
                reply, final, questions = reply2, final2, questions2
    optimizations = _clean_optimizations(parsed.get("optimizations"), final, mode) if final else []
    if not reply:
        reply = "我已整理你的想法。请从下面的选项中选择，或直接输入你自己的答案。" if questions else ("我还需要再确认一点信息。" if not final else "我已更新你的想法，请继续告诉我需要调整什么。")
    with _LOCK:
        data = _load()
        c = _find(data, cid)
        if c.get("status") not in ("chatting", "ready"):
            raise vs.VideoStudioError("This prompt consultation was closed while Video Agent was thinking.")
        now = _now()
        c["messages"].append({"id": vs._uid("pcm_"), "role": "assistant", "content": reply, "created_at": now, "meta": {"kind": "consult_reply", "ready": bool(final), "questions": questions if not final else [], "optimizations": optimizations}})
        c["final_prompt"] = final
        c["status"] = "ready" if final else "chatting"
        c["updated_at"] = now
        c.pop("error", None)
        _save(data)
        return _public(c)


def cancel(cid: str) -> dict[str, Any]:
    with _LOCK:
        data = _load()
        c = _find(data, cid)
        if c.get("status") == "approving":
            raise vs.VideoStudioError("The approved prompt is already being implemented; please wait.")
        if c.get("status") in ("chatting", "ready"):
            c["status"] = "cancelled"
            c["updated_at"] = _now()
            _save(data)
        return _public(c)


def _approved_implementation_note(title: str, prompt: str) -> str:
    return "用户已审阅并批准最终 Prompt：%s\n\n%s\n\n系统将按这份已批准的 Prompt 开始实施；付费 MiniMax 动作仍然只创建待批准卡片。" % (title[:140], prompt[:5000])


def approve(cid: str, final_prompt: dict[str, Any] | None = None, model: str = "flash") -> tuple[dict[str, Any], str, dict[str, Any]]:
    """Apply the user's current edited final prompt after explicit approval.

    Returns (consult, project_id, project).
    ``model`` selects the LLM used for the planning/implementation step after approval: "pro" (DeepSeek V4 Pro)
    or "flash" (DeepSeek Flash). The prompt co-creation conversation itself always uses Flash.
    """
    which = "pro" if str(model or "").strip().lower() in ("pro", "deepseek pro", "deepseek-pro", "deepseek_v4_pro", "deepseek-v4-pro") else "flash"
    with _LOCK:
        data = _load()
        c = _find(data, cid)
        if c.get("status") == "approving":
            raise vs.VideoStudioError("This final prompt is already being implemented.")
        if c.get("status") != "ready" or not isinstance(c.get("final_prompt"), dict):
            raise vs.VideoStudioError("Review and finalize the prompt with Video Agent before approving it.")
        merged = _clean_final({**(c.get("final_prompt") or {}), **(final_prompt or {})}, str(c.get("mode") or "new"), c.get("final_prompt") or {})
        if merged is None:
            raise vs.VideoStudioError("The final prompt text and project title cannot be empty.")
        mode = str(c.get("mode") or "new")
        pid = str(c.get("project_id") or "")
        if mode == "replan":
            if not pid:
                raise vs.VideoStudioError("This re-plan consultation has no project.")
            cur = vs.get_project(pid)
            q = cur.get("quality_review") or {}
            if cur.get("_auto_advance_running") or any(j.get("status") in ("queued", "running") for j in cur.get("jobs") or []) or q.get("status") in ("running", "repairing"):
                raise vs.VideoStudioError("This project is still rendering/exporting/reviewing. Wait for it to become idle, then approve the prompt again.")
        c["status"] = "approving"
        c["final_prompt"] = merged
        c["updated_at"] = _now()
        c["error"] = None
        _save(data)
    try:
        if mode == "replan" and pid:
            # The user approved this revised final Prompt. Persist it on the project brief so the
            # production gate shows the latest text and any prior confirmation becomes stale.
            def apply_approved_brief(pr: dict[str, Any]) -> None:
                b = pr.setdefault("brief", {})
                b["prompt"] = merged["prompt"]
                b["topic"] = merged.get("topic") or b.get("topic") or merged["title"]
                b["grade"] = merged.get("audience") or b.get("grade") or ""
                b["style"] = merged.get("style") or b.get("style") or ""
                b["objectives"] = merged.get("objectives") or b.get("objectives") or ""
                b["must_include"] = merged.get("must_include") or b.get("must_include") or ""
                if str(merged.get("language") or "").lower().startswith("zh"):
                    b["language"] = "zh-CN"
                elif str(merged.get("language") or "").lower().startswith("en"):
                    b["language"] = "en"
                try:
                    if merged.get("duration_sec"): b["duration_sec"] = int(merged["duration_sec"])
                except Exception:
                    pass
            vs._mutate_project(pid, apply_approved_brief)
        if mode == "new":
            brief = {
                "topic": merged.get("topic") or merged["title"], "grade": merged.get("audience") or "",
                "language": merged.get("language") or "zh-CN", "duration_sec": int(merged.get("duration_sec") or 60),
                "objectives": merged.get("objectives") or "", "style": merged.get("style") or "",
                "must_include": merged.get("must_include") or "", "prompt": merged["prompt"],
            }
            created = vs.create_project(name=merged["title"], template_id="", brief=brief, region="cn", lang="zh" if str(brief["language"]).lower().startswith("zh") else "en")
            pid = str(created["id"])
            def approved_note(pr: dict[str, Any]) -> None:
                vs._append_chat_in(pr, "assistant", _approved_implementation_note(merged["title"], merged["prompt"]), {"kind": "approved_final_prompt", "title": merged["title"], "prompt": merged["prompt"]})
            vs._mutate_project(pid, approved_note)
            project = vd.generate_plan_options(pid, merged["prompt"], which=which)
        else:
            if not pid:
                raise vs.VideoStudioError("This re-plan consultation has no project.")
            if merged.get("scope") == "partial":
                instruction = (
                    "用户已经审阅并批准了下面这份最终修改 Prompt，授权你立即按它实施。\n"
                    "修改范围：仅局部修改。\n局部范围说明：" + (merged.get("scope_detail") or "按最终 Prompt 中指定的镜头/方面修改") + "\n"
                    "最终 Prompt（已批准）：\n" + merged["prompt"] + "\n\n"
                    "执行要求：先读取当前项目状态；只修改上述范围内的镜头/内容/风格，范围外的镜头、台词、配音、音乐、时间线保持不变；"
                    "如果需要改方案，用 update_plan_draft 保存完整方案，但仅改动范围内的字段，不要重新设计整个项目；"
                    "优先使用免费本地工具（本地编辑、Manim/HTML、免费 Edge TTS）；付费 MiniMax 动作只能创建带报价的待批准卡片，不能自行批准或扣费。"
                    "完成后简要说明实际改了什么，以及还有什么仍待批准。"
                )
                project = vd.chat(pid, instruction, [], which=which)
                project = vs.release_pending_free_work(pid)
            else:
                def approved_note2(pr: dict[str, Any]) -> None:
                    vs._append_chat_in(pr, "assistant", _approved_implementation_note(merged["title"], merged["prompt"]), {"kind": "approved_final_prompt", "title": merged["title"], "prompt": merged["prompt"]})
                vs._mutate_project(pid, approved_note2)
                project = vd.generate_plan_options(pid, merged["prompt"], which=which)
    except Exception as exc:
        with _LOCK:
            data = _load()
            try:
                c = _find(data, cid)
                c["status"] = "ready"
                c["error"] = str(getattr(exc, "message", None) or exc)[:1000]
                c["updated_at"] = _now()
                _save(data)
            except Exception:
                pass
        raise
    with _LOCK:
        data = _load()
        c = _find(data, cid)
        c["status"] = "approved"
        c["project_id"] = pid
        c["approved_prompt"] = copy.deepcopy(merged)
        c["final_prompt"] = copy.deepcopy(merged)
        c["approved_at"] = _now()
        c["approved_model"] = which
        c["updated_at"] = c["approved_at"]
        c["error"] = None
        _save(data)
        return _public(c), pid, project
