# -*- coding: utf-8 -*-
"""Dense DeepSeek Flash vision + script review with constrained automatic local repairs.

This module runs after a Video Studio export in auto-produce mode. Every meaningful sampled frame
is saved as a small JPEG for the left-side task board. All frames are inspected in batches with
DeepSeek Flash's native vision input (no hard screenshot cap); the dialogue/subtitle text is checked
in a separate Flash call. Clear text/readability issues are repaired locally, triggering a free
Edge TTS regeneration when a spoken line changes and an automatic re-export. Paid visual repairs
only ever create a pending approval card; nothing here submits a paid model request.
"""
from __future__ import annotations

import base64
import copy
import json
import re
import threading
import uuid
from pathlib import Path
from typing import Any

import config
import video_studio as vs

MAX_AUTO_REPAIR_ROUNDS = 2


def _now() -> str:
    return vs._now()


def _review_dir(project_id: str) -> Path:
    path = vs._project_dir(project_id) / "exports" / "review"
    path.mkdir(parents=True, exist_ok=True)
    return path


def review_frame_path(project_id: str, name: str) -> Path:
    safe = str(name or "")
    if not re.fullmatch(r"rv_[a-z0-9]+_\d{4}\.jpg", safe):
        raise vs.VideoStudioError("Invalid review frame name.", kind="validation")
    path = (_review_dir(project_id) / safe).resolve()
    base = vs._project_dir(project_id).resolve()
    if path != base and base not in path.parents:
        raise vs.VideoStudioError("Invalid review frame path.", kind="security")
    return path


def _sample_times(project: dict[str, Any], duration: float) -> list[float]:
    """Dense, meaningful sample set derived from scenes, subtitles and transitions; intentionally uncapped."""
    duration = max(0.0, float(duration or 0))
    raw: list[float] = []
    scenes = (project.get("plan") or {}).get("scenes") or []
    if scenes:
        for sc in scenes:
            try:
                start = max(0.0, float(sc.get("start_sec") or 0))
                end = float(sc.get("end_sec") or (start + float(sc.get("duration_sec") or 0)))
            except Exception:
                continue
            if duration:
                start = min(start, max(0.0, duration - 0.05)); end = min(end, max(start + 0.05, duration - 0.05))
            sd = end - start
            if sd <= 0.05:
                continue
            raw.extend([start + 0.10, start + sd * 0.25, start + sd * 0.5, start + sd * 0.75, end - 0.10])
            # Denser in short scenes; slow down only for very long scenes. No max screenshot count.
            step = 1.0 if sd <= 24 else (1.4 if sd <= 60 else 2.0)
            t = start + step
            while t < end - 0.12:
                raw.append(t); t += step
    else:
        step = 1.5; t = 0.1
        while t < duration:
            raw.append(t); t += step
    sub = project.get("subtitles") or {}
    for cue in sub.get("cues") or []:
        try:
            cs, ce = float(cue.get("start") or 0), float(cue.get("end") or 0)
        except Exception:
            continue
        if ce > cs:
            raw.extend([cs + 0.05, (cs + ce) / 2.0, ce - 0.05])
    if duration:
        raw.extend([0.05, max(0.0, duration - 0.1)])
    times: list[float] = []
    for t in sorted(raw):
        t = max(0.0, min(max(0.0, duration - 0.04), round(t, 2)))
        if not times or abs(t - times[-1]) >= 0.12:
            times.append(t)
    return times


def _scene_at(project: dict[str, Any], t: float) -> str:
    for sc in (project.get("plan") or {}).get("scenes") or []:
        try:
            if float(sc.get("start_sec") or 0) <= t < float(sc.get("end_sec") or 0) + 0.001:
                return str(sc.get("id") or "")
        except Exception:
            continue
    return ""


def _context_text(project: dict[str, Any]) -> str:
    scenes = []
    for sc in (project.get("plan") or {}).get("scenes") or []:
        lines = [{"line_id": ln.get("id"), "speaker": ln.get("cast_name"), "text": ln.get("text")} for ln in sc.get("lines") or []]
        scenes.append({"scene_id": sc.get("id"), "index": sc.get("index"), "title": sc.get("title"),
                       "start": sc.get("start_sec"), "duration": sc.get("duration_sec"), "mode": sc.get("visual_mode"),
                       "lines": lines, "on_screen_text": sc.get("on_screen_text"), "narration": sc.get("narration")})
    cues = [{"cue_id": c.get("id"), "start": c.get("start"), "end": c.get("end"), "texts": c.get("texts")} for c in (project.get("subtitles") or {}).get("cues") or []]
    return json.dumps({"title": (project.get("plan") or {}).get("title"), "brief": project.get("brief") or {}, "language": (project.get("brief") or {}).get("language"),
                       "scenes": scenes, "subtitles": cues}, ensure_ascii=False)[:18000]


def _flash_call(messages: list[dict[str, Any]], *, max_tokens: int = 2200) -> dict[str, Any]:
    import video_director as vd
    from common import _create_compatible, clients
    vd._check_deepseek_key()
    client = clients.get("deepseek")
    model = config.BACKENDS["deepseek"].get("model")
    if client is None:
        raise vs.VideoStudioError("DeepSeek Flash is not available for visual quality review.", kind="config")
    response = _create_compatible(client, {
        "model": model, "messages": messages, "max_tokens": max_tokens, "temperature": 0.12,
        "extra_body": {"thinking": {"type": "disabled"}},
    }, max_attempts=1)
    raw = response.choices[0].message.content or ""
    parsed = vd._extract_json(raw)
    if not isinstance(parsed, dict):
        raise vs.VideoStudioError("Vision reviewer returned an unexpected response.", kind="review")
    return parsed


def _update(project_id: str, fn) -> None:
    def apply(p: dict[str, Any]) -> None:
        q = p.setdefault("quality_review", {})
        fn(p, q)
        q["updated_at"] = _now()
    vs._mutate_project(project_id, apply)


def _save_screenshots(project: dict[str, Any], project_id: str, asset_id: str, review_id: str) -> tuple[list[dict[str, Any]], list[str]]:
    import video_media
    path = vs.resolve_asset_path(project_id, asset_id)
    duration = float(vs._asset_by_id(project, asset_id).get("duration") or 0)
    times = _sample_times(project, duration)
    out_dir = _review_dir(project_id)
    frames: list[dict[str, Any]] = []
    data_urls: list[str] = []
    for i, t in enumerate(times):
        try:
            url = video_media.extract_frame_data_url(path, t, 480)
            raw = base64.b64decode(url.split(",", 1)[1])
            name = "%s_%04d.jpg" % (review_id, i)
            (out_dir / name).write_bytes(raw)
            frames.append({"at": t, "scene_id": _scene_at(project, t), "file": name})
            data_urls.append(url)
        except Exception:
            continue
        if i and i % 6 == 0:
            def progress(_p, q):
                q["screenshots"] = copy.deepcopy(frames); q["frames_total"] = len(times); q["frames_checked"] = len(frames)
            try: _update(project_id, progress)
            except Exception: pass
    return frames, data_urls


def _dedupe_issues(issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    seen = set(); out = []
    for issue in issues:
        if not isinstance(issue, dict):
            continue
        problem = str(issue.get("problem") or "").strip()
        if not problem:
            continue
        key = (str(issue.get("category") or ""), str(issue.get("line_id") or issue.get("cue_id") or issue.get("scene_id") or ""), problem[:90])
        if key in seen:
            continue
        seen.add(key); out.append(issue)
    return out


def _audio_timing_audit(project: dict[str, Any]) -> list[dict[str, Any]]:
    """Deterministic Voice-track QA: duplicates, stale takes, overlaps, misalignment, overflow and missing audio."""
    issues: list[dict[str, Any]] = []
    assets = {str(a.get("id")): a for a in project.get("assets") or []}
    scenes = (project.get("plan") or {}).get("scenes") or []
    track = next((t for t in (project.get("timeline") or {}).get("tracks") or [] if t.get("type") == "audio" and t.get("id") == "voice"), None) or {}
    clips = [c for c in track.get("clips") or [] if isinstance(c, dict) and not c.get("muted")]
    def iv(c):
        try:
            st = float(c.get("start") or 0.0); du = max(0.0, float(c.get("duration") or 0.0))
            return st, st + du
        except Exception:
            return 0.0, 0.0
    def nm(c):
        return str(c.get("name") or c.get("asset_id") or c.get("id") or "voice clip")[:70]
    # Repeated script lines are also a common source of repeated narration (even if the track is technically aligned).
    seen_text: dict[str, str] = {}
    for sc in scenes:
        for ln in sc.get("lines") or []:
            txt = re.sub(r"\s+", "", str(ln.get("text") or ""))
            if len(txt) >= 12:
                if txt in seen_text:
                    issues.append({"severity": "warning", "category": "audio", "scene_id": sc.get("id"), "line_id": ln.get("id"),
                                   "timestamp_sec": float(sc.get("start_sec") or 0.0),
                                   "problem": "Two script lines contain identical narration text, so the same speech is repeated.", "evidence": "%s ↔ %s" % (seen_text[txt], ln.get("id")), "fix": {"type": "report_only"}})
                else:
                    seen_text[txt] = str(ln.get("id") or "")
    # Duplicate use of the same audio asset in the Voice track.
    used_assets: dict[str, list[dict[str, Any]]] = {}
    for c in clips:
        used_assets.setdefault(str(c.get("asset_id") or ""), []).append(c)
    for aid, group in used_assets.items():
        if aid and len(group) > 1:
            first = group[0]
            issues.append({"severity": "warning", "category": "audio", "scene_id": first.get("scene_id"), "timestamp_sec": float(first.get("start") or 0.0),
                           "problem": "The same Voice audio asset is placed %d times on the timeline, repeating narration." % len(group),
                           "evidence": "; ".join("%s @ %.2fs" % (nm(c), float(c.get("start") or 0)) for c in group[:4]),
                           "fix": {"type": "sync_voice_timeline", "scene_id": str(first.get("scene_id") or "")}})
    # Per-scene placement: exactly one current clip per spoken line, sequential from scene start, fitting within scene bounds.
    for sc in scenes:
        sid = str(sc.get("id") or "")
        s_start = float(sc.get("start_sec") or 0.0)
        s_end = float(sc.get("end_sec") or (s_start + float(sc.get("duration_sec") or 0.0)))
        s_dur = max(0.04, s_end - s_start)
        lines = [ln for ln in sc.get("lines") or [] if assets.get(str(ln.get("audio_asset_id") or ""), {}).get("kind") == "audio"]
        sc_clips = [c for c in clips if str(c.get("scene_id") or "") == sid]
        referenced = {str(ln.get("audio_asset_id") or "") for ln in lines}
        problems: list[str] = []
        evidence: list[str] = []
        missing = []
        for ln in sc.get("lines") or []:
            if str((ln.get("text") or "")).strip() and not str(ln.get("audio_asset_id") or ""):
                missing.append(str(ln.get("id") or ""))
        if missing:
            issues.append({"severity": "warning", "category": "audio", "scene_id": sid, "timestamp_sec": s_start,
                           "problem": "Scene %s has spoken script line(s) with no voice audio: %s." % (sid, ", ".join(missing[:6])),
                           "evidence": "Line audio_asset_id is missing.", "fix": {"type": "report_only"}})
        stale = []
        for c in sc_clips:
            a = assets.get(str(c.get("asset_id") or ""), {})
            prov = a.get("provenance") if isinstance(a.get("provenance"), dict) else {}
            is_speech = a.get("role") == "voice" and (prov.get("kind") == "speech" or prov.get("source") in ("edge-tts", "minimax"))
            if is_speech and str(c.get("asset_id") or "") not in referenced:
                stale.append(c)
        if stale:
            problems.append("Voice track still contains %d stale/duplicate take(s) from an older narration." % len(stale))
            evidence.append("Stale: " + "; ".join("%s @ %.2fs" % (nm(c), float(c.get("start") or 0)) for c in stale[:4]))
        if len(sc_clips) > len(lines):
            problems.append("Scene %s has %d Voice clip(s) for %d spoken line(s)." % (sid, len(sc_clips), len(lines)))
        total_dur = 0.0
        expected = s_start
        for ln in lines:
            aid = str(ln.get("audio_asset_id") or "")
            a = assets[aid]; adur = max(0.02, float(a.get("duration") or 0.0))
            total_dur += adur
            candidates = [c for c in sc_clips if str(c.get("asset_id") or "") == aid]
            if not candidates:
                problems.append("No Voice clip matches line %s (%s)." % (ln.get("id"), aid)); evidence.append("Missing clip for %s" % ln.get("id")); expected += adur; continue
            primary = next((c for c in candidates if str(c.get("line_id") or "") == str(ln.get("id") or "")), candidates[0])
            pst, pen = iv(primary)
            if pst < s_start - 0.12 or pst > s_end + 0.05:
                problems.append("Voice for line %s starts at %.2fs, outside its scene [%.2fs–%.2fs]." % (ln.get("id"), pst, s_start, s_end))
            elif abs(pst - expected) > 0.18:
                problems.append("Voice for line %s is misaligned: starts at %.2fs instead of expected ~%.2fs." % (ln.get("id"), pst, expected))
            if pen > s_end + 0.12:
                problems.append("Voice for line %s runs %.2fs past the scene end into the next scene." % (ln.get("id"), pen - s_end))
            try:
                sp = max(0.25, min(4.0, float(primary.get("speed") or 1.0)))
            except Exception:
                sp = 1.0
            effective = adur / sp
            if abs(float(primary.get("duration") or 0.0) - effective) > 0.28:
                problems.append("Voice clip for line %s has timeline length %.2fs but its audio/speed needs ~%.2fs (may cut off or stretch oddly)." % (ln.get("id"), float(primary.get("duration") or 0.0), effective))
            evidence.append("%s starts %.2fs, ends %.2fs (asset %.2fs, speed %.2fx)" % (ln.get("id"), pst, pen, adur, sp))
            expected += effective
        if problems:
            issues.append({"severity": "warning", "category": "audio", "scene_id": sid, "timestamp_sec": s_start,
                           "problem": "Audio/timing problem in %s: %s" % (sc.get("title") or sid, " ".join(dict.fromkeys(problems))),
                           "evidence": " | ".join(evidence[:6]), "fix": {"type": "sync_voice_timeline", "scene_id": sid}})
    # Any overlap between Voice clips (including between adjacent scenes) is a concrete defect.
    ordered = sorted([(iv(c), c) for c in clips if iv(c)[1] > 0], key=lambda x: x[0][0])
    for i in range(len(ordered)):
        (s1, e1), c1 = ordered[i]
        for j in range(i + 1, len(ordered)):
            (s2, e2), c2 = ordered[j]
            if s2 >= e1 - 0.08:
                break
            overlap = min(e1, e2) - max(s1, s2)
            if overlap > 0.08:
                sid = str(c1.get("scene_id") or c2.get("scene_id") or "")
                issues.append({"severity": "warning", "category": "audio", "scene_id": sid, "timestamp_sec": round(s2, 3),
                               "problem": "Voice clips overlap by %.2fs at %.2fs, causing duplicated/simultaneous speech." % (overlap, s2),
                               "evidence": "%s (%.2f–%.2fs) overlaps %s (%.2f–%.2fs)" % (nm(c1), s1, e1, nm(c2), s2, e2),
                               "fix": {"type": "sync_voice_timeline", "scene_id": str(c1.get("scene_id") or sid)}})
    return issues


def _script_review(project: dict[str, Any]) -> dict[str, Any]:
    system = (
        "You are a meticulous script editor and factual consistency checker for a short video. "
        "Check the spoken lines and subtitles together: typos, wrong characters, grammar, repeated/contradictory statements, "
        "dialogue that does not match the storyboard or subtitle text, and clearly wrong factual claims. "
        "Be strict but reasonable: do not flag style preferences, harmless synonyms, or uncertain facts. "
        "Only propose a text fix for an obvious error or inconsistency; preserve the original meaning, tone and language. "
        "Never rewrite creatively. Return strict JSON only:\n"
        '{"summary":"...","issues":[{"severity":"warning|blocker","category":"script|subtitle|logic|fact",'
        '"scene_id":"...","line_id":"...","cue_id":"...","problem":"...","evidence":"...",'
        '"fix":{"type":"line_text","line_id":"...","text":"..."} or {"type":"subtitle_text","cue_id":"...","language":"zh|en","text":"..."} or {"type":"report_only"}}]}\n'
        "If everything is reasonable return issues: []."
    )
    content = "Review this project's script and subtitles:\n" + _context_text(project)
    return _flash_call([{"role": "system", "content": system}, {"role": "user", "content": content}], max_tokens=2600)


def _vision_prompt(project: dict[str, Any], frames: list[dict[str, Any]], total: int, batch_no: int, batch_total: int) -> str:
    has_subs = bool((project.get("subtitles") or {}).get("cues"))
    sub_rule = (
        "Subtitles exist in this project; check them for collisions, clipping, contrast and mismatch."
        if has_subs else
        "IMPORTANT: this project has NO subtitle cues at all. Do not mention missing subtitles, subtitle text, caption styling or bottom band emptiness; ignore the reserved caption band unless it covers essential content."
    )
    return (
        "You are the strict visual quality inspector for a finished video. Inspect EVERY attached frame, not just a sample. "
        "This batch is %d/%d; the full film has %d sampled frames, with no screenshot cap. Judge what is actually visible: "
        "blank/black/broken frames, missing or wrong visuals, cropped or overlapping text, tiny/unreadable charts or captions, "
        "subtitle collisions with important visuals, low contrast, duplicated/incorrect on-screen text, inconsistent identity/style, "
        "or visuals that contradict the script. Be strict about real defects but reasonable: do not invent problems or demand premium polish. "
        "Animated scenes can briefly fade/reveal at the very start or end of a cut; a single intentionally blank/faded transition frame is not a defect unless the content remains blank, unreadable or wrong for a meaningful duration. "
        + sub_rule + " "
        "Allowed automatic repairs only: caption_band (increase black band percent 0..30), subtitle_style (safe readability tweaks), "
        "subtitle_text (clear typo/mismatch in subtitle cues), line_text (clear spoken-script error). Use report_only for anything needing new footage or paid generation. "
        "Return strict JSON only:\n"
        '{"verdict":"pass|needs_repair","summary":"...","issues":[{"severity":"warning|blocker|info","category":"visual|subtitle|timing|other",'
        '"scene_id":"...","timestamp_sec":0,"problem":"...","evidence":"...",'
        '"fix":{"type":"caption_band","percent":20} or {"type":"subtitle_style","patch":{"font_size":42,"outline_width":3,"bg_opacity":0.5,"position":"bottom","margin_pct":6}} '
        'or {"type":"report_only"}}]}\n'
        "Only use subtitle_text/line_text here if a visible subtitle/on-screen line clearly differs from the script; script-only issues are handled separately. "
        "Do not suggest paid regeneration unless the visual is genuinely unusable; phrase it report_only.\n"
        "Project/scenes/script context:\n" + _context_text(project)
    ) % (batch_no, batch_total, total)


def _vision_review(project_id: str, project: dict[str, Any], asset_id: str, frames: list[dict[str, Any]], data_urls: list[str]) -> dict[str, Any]:
    issues: list[dict[str, Any]] = []; summaries: list[str] = []; verdicts: list[str] = []
    batch_size = 8; total = len(frames)
    batches = [list(range(i, min(total, i + batch_size))) for i in range(0, total, batch_size)]
    for bno, indexes in enumerate(batches, 1):
        content: list[dict[str, Any]] = [{"type": "text", "text": _vision_prompt(project, frames, total, bno, len(batches))}]
        for idx in indexes:
            fr = frames[idx]
            content.append({"type": "text", "text": "Frame %.2fs (scene %s):" % (float(fr.get("at") or 0), fr.get("scene_id") or "")})
            content.append({"type": "image_url", "image_url": {"url": data_urls[idx]}})
        try:
            parsed = _flash_call([
                {"role": "system", "content": "You are a strict but reasonable final-video quality inspector. Return strict JSON only."},
                {"role": "user", "content": content},
            ], max_tokens=2400)
        except Exception as exc:
            # Retry once for a transient API/parsing failure; do not pretend this batch passed.
            parsed = None
            try:
                parsed = _flash_call([
                    {"role": "system", "content": "You are a strict but reasonable final-video quality inspector. Return strict JSON only."},
                    {"role": "user", "content": content + [{"type": "text", "text": "Retry: return only the required JSON object with valid syntax."}]},
                ], max_tokens=2400)
            except Exception:
                raise vs.VideoStudioError("Vision review failed on screenshot batch %d/%d: %s" % (bno, len(batches), str(exc)[:300]), kind="review")
        for issue in (parsed or {}).get("issues") or []:
            if isinstance(issue, dict):
                issue = dict(issue); issue["source"] = "vision"
                issue["batch"] = bno
                if issue.get("timestamp_sec") is not None:
                    try: issue["timestamp_sec"] = round(float(issue["timestamp_sec"]), 2)
                    except Exception: pass
                issues.append(issue)
        if parsed and parsed.get("verdict"): verdicts.append(str(parsed["verdict"]))
        if parsed and parsed.get("summary"): summaries.append(str(parsed["summary"]))
        def progress(_p, q):
            q["batches_done"] = bno; q["batches_total"] = len(batches)
            q["frames_checked"] = min(total, bno * batch_size)
            q["issues"] = copy.deepcopy(issues)
            q["vision_summary"] = " ".join(summaries)[-1600:]
        _update(project_id, progress)
    return {"issues": _dedupe_issues(issues), "summary": " ".join(summaries)[-2400:], "verdict": "repair" if phases_repair(issues, verdicts) else "pass"}


def phases_repair(issues: list[dict[str, Any]], verdicts: list[str]) -> bool:
    if "needs_repair" in verdicts:
        return True
    return any(str(i.get("severity") or "").lower() in ("warning", "blocker") for i in issues)


def _apply_repairs(project_id: str, issues: list[dict[str, Any]]) -> tuple[int, list[dict[str, Any]], int]:
    """Apply constrained local fixes. Returns (local_fixes, repair log, open issues)."""
    log: list[dict[str, Any]] = []
    local_fix_count = 0
    max_round = MAX_AUTO_REPAIR_ROUNDS
    def apply(p: dict[str, Any]) -> None:
        nonlocal local_fix_count
        q = p.setdefault("quality_review", {})
        round_no = int(q.get("round") or 1)
        allow_auto = round_no <= max_round
        changed = False
        synced_scene_details: dict[str, str] = {}
        for idx, issue in enumerate(issues):
            if not isinstance(issue, dict):
                continue
            fix = issue.get("fix") if isinstance(issue.get("fix"), dict) else {}
            ftype = str(fix.get("type") or "report_only").lower()
            applied = False; detail = ""
            if allow_auto and ftype == "sync_voice_timeline":
                sid = str(fix.get("scene_id") or issue.get("scene_id") or "")
                sc = next((x for x in (p.get("plan") or {}).get("scenes") or [] if str(x.get("id") or "") == sid), None)
                if sid in synced_scene_details:
                    applied = True; detail = synced_scene_details[sid]
                elif sc is not None:
                    try:
                        before_clips = copy.deepcopy(next((t.get("clips") or [] for t in (p.get("timeline") or {}).get("tracks") or [] if t.get("id") == "voice"), []))
                        sync_info = vs._sync_scene_voice_clips(p, sc)
                        after_clips = next((t.get("clips") or [] for t in (p.get("timeline") or {}).get("tracks") or [] if t.get("id") == "voice"), [])
                        if after_clips != before_clips:
                            applied = True; local_fix_count += 1; changed = True; p["_needs_auto_reexport"] = True
                            detail = "Synchronized Voice track for scene %s: one current clip per line, duplicates removed, fitted inside the scene (speed %.2fx)." % (sid, float(sync_info.get("speed") or 1.0))
                            synced_scene_details[sid] = detail
                    except Exception:
                        applied = False
            elif allow_auto and ftype == "line_text":
                text = str(fix.get("text") or "").strip()
                lid = str(fix.get("line_id") or issue.get("line_id") or "")
                if 0 < len(text) <= 800 and lid:
                    for sc in (p.get("plan") or {}).get("scenes") or []:
                        for ln in sc.get("lines") or []:
                            if str(ln.get("id")) == lid and text != str(ln.get("text") or ""):
                                old_aid = str(ln.get("audio_asset_id") or "")
                                old_text = str(ln.get("text") or "").strip()
                                ln["text"] = text
                                sc["narration"] = " ".join(str(x.get("text") or "") for x in sc.get("lines") or [])
                                if old_aid:
                                    ln.pop("audio_asset_id", None)
                                    vt = next((t for t in (p.get("timeline") or {}).get("tracks") or [] if t.get("type") == "audio" and t.get("id") == "voice"), None)
                                    if vt is not None:
                                        vt["clips"] = [c for c in vt.get("clips") or [] if not (str(c.get("asset_id") or "") == old_aid and str(c.get("scene_id") or "") == str(sc.get("id") or ""))]
                                # Keep matching subtitle cues in sync when the cue was an exact copy of the old line.
                                if old_text:
                                    for cue in (p.get("subtitles") or {}).get("cues") or []:
                                        for lang, value in list((cue.get("texts") or {}).items()):
                                            if str(value).strip() == old_text:
                                                cue["texts"][lang] = text
                                if not sc.get("voice_status") == "ready":
                                    sc["voice_status"] = "planned"
                                p["_needs_auto_reexport"] = True
                                applied = True; local_fix_count += 1; changed = True
                                detail = "Updated spoken line %s; free Edge TTS will re-voice it before re-export." % lid
                                break
                        if applied: break
            elif allow_auto and ftype == "subtitle_text":
                text = str(fix.get("text") or "").strip(); cid = str(fix.get("cue_id") or issue.get("cue_id") or "")
                lang = str(fix.get("language") or "").lower()
                sub = p.setdefault("subtitles", {})
                for cue in sub.get("cues") or []:
                    if str(cue.get("id")) == cid and text and 0 < len(text) <= 500:
                        texts = cue.setdefault("texts", {})
                        if not lang or lang not in ("zh", "en"): lang = "zh" if any("\u4e00" <= ch <= "\u9fff" for ch in text) else "en"
                        if texts.get(lang) != text:
                            texts[lang] = text; applied = True; local_fix_count += 1; changed = True
                            detail = "Updated subtitle cue %s text." % cid
                            p["_needs_auto_reexport"] = True
                        break
            elif allow_auto and ftype == "subtitle_style":
                patch = fix.get("patch") if isinstance(fix.get("patch"), dict) else {}
                sub = p.get("subtitles") if isinstance(p.get("subtitles"), dict) else None
                if sub is not None and isinstance(sub.get("cues"), list):
                    style = sub.setdefault("style", {})
                    for k, lo, hi in (("font_size", 28, 76), ("outline_width", 0, 7), ("bg_opacity", 0, 0.9), ("margin_pct", 2, 18)):
                        if k in patch:
                            try:
                                val = max(lo, min(hi, float(patch[k]))); style[k] = round(val, 3); applied = True
                            except Exception: pass
                    if patch.get("position") in ("bottom", "top", "center"):
                        style["position"] = patch["position"]; applied = True
                    if applied:
                        local_fix_count += 1; changed = True; p["_needs_auto_reexport"] = True
                        detail = "Adjusted subtitle style for readability."
            elif allow_auto and ftype == "caption_band":
                try:
                    percent = max(0.0, min(35.0, float(fix.get("percent") or 20)))
                    layout = p.setdefault("layout", {})
                    current_band = float(layout.get("caption_band_pct") or 0)
                    # Only a modest increase can be a clear readability repair; do not oscillate band sizes between review rounds.
                    if 0.0 < percent <= 20.0 and percent > current_band + 0.1:
                        layout["caption_band_pct"] = percent
                        applied = True; local_fix_count += 1; changed = True; p["_needs_auto_reexport"] = True
                        detail = "Set caption band to %.0f%% for clean caption separation." % percent
                except Exception: pass
            if applied:
                issue["status"] = "fixed"; issue["repair"] = detail
                log.append({"at": _now(), "action": ftype, "detail": detail, "issue": str(issue.get("problem") or "")[:300]})
            else:
                issue["status"] = "open"
        if changed:
            try:
                vs._create_version_in(p, "Quality review auto-repair", "Auto-applied free local fixes from DeepSeek Flash vision/script review (%d change(s))" % local_fix_count, "edit")
            except Exception:
                pass
        q["issues"] = copy.deepcopy(issues)
        q["repairs"] = (list(q.get("repairs") or []) + log)[-80:]
    vs._mutate_project(project_id, apply)
    open_issues = [i for i in issues if i.get("status") not in ("fixed", "requested")]
    return local_fix_count, log, len(open_issues)


def _request_paid_repairs(project_id: str, issues: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """For clearly broken generated scenes only, create a costed rerun review card. Never approves it."""
    created: list[dict[str, Any]] = []
    with vs._lock_for("project:" + project_id):
        project = vs._read_project_unlocked(project_id)
    existing = {(str(x.get("kind")), str((x.get("params") or {}).get("scene_id") or "")) for x in project.get("proposals") or [] if x.get("status") in ("pending", "running")}
    for issue in issues:
        if issue.get("status") == "fixed" or str(issue.get("severity") or "").lower() != "blocker" or str(issue.get("category") or "").lower() != "visual":
            continue
        sid = str(issue.get("scene_id") or "")
        scene = next((s for s in (project.get("plan") or {}).get("scenes") or [] if str(s.get("id")) == sid), None)
        if not scene or str(scene.get("visual_mode") or "").lower() == "manim" or str(scene.get("visual_mode") or "").lower() == "html":
            continue
        if not (scene.get("generation") or scene.get("video_asset_ids") or scene.get("active_video_asset_id")):
            continue
        if ("rerun", sid) in existing:
            continue
        try:
            prop = vs.create_proposal(project_id, "rerun", {"scene_id": sid, "source": "quality_review"})
            existing.add(("rerun", sid)); created.append({"at": _now(), "action": "paid_rerun_card", "detail": "Created a paid H3 rerun review card for Scene %s (approval required)." % (scene.get("index") or sid), "issue": str(issue.get("problem") or "")[:300], "proposal_id": prop.get("id")})
            issue["status"] = "requested"
        except Exception:
            continue
    if created:
        def save(p):
            q = p.setdefault("quality_review", {})
            q["repairs"] = (list(q.get("repairs") or []) + created)[-80:]
            q["issues"] = copy.deepcopy(issues)
        vs._mutate_project(project_id, save)
    return created


def _run_review(project_id: str, asset_id: str, review_id: str) -> None:
    try:
        project = vs.get_project(project_id)
        frames, data_urls = _save_screenshots(project, project_id, asset_id, review_id)
        if not frames:
            raise vs.VideoStudioError("Could not extract any review screenshots from the exported video.", kind="review")
        def started(_p, q):
            q.update({"status": "running", "screenshots": copy.deepcopy(frames), "frames_total": len(frames), "frames_checked": 0})
        _update(project_id, started)
        script = _script_review(project)
        script_issues = []
        for issue in (script or {}).get("issues") or []:
            if isinstance(issue, dict):
                i = dict(issue); i["source"] = "script"; script_issues.append(i)
        script_issues = _dedupe_issues(script_issues)
        vision = _vision_review(project_id, project, asset_id, frames, data_urls)
        audio_issues = _audio_timing_audit(project)
        issues = _dedupe_issues(script_issues + vision["issues"] + audio_issues)
        has_subs = bool((project.get("subtitles") or {}).get("cues"))
        if not has_subs:
            # Do not let the reviewer report phantom captions when there are no subtitle cues.
            issues = [i for i in issues if str(i.get("category") or "").lower() != "subtitle"
                      and str((i.get("fix") or {}).get("type") or "").lower() not in ("subtitle_text", "subtitle_style", "caption_band")]
        for i, issue in enumerate(issues):
            issue["id"] = "qi_%s_%02d" % (review_id[-8:], i)
            issue["round"] = int((vs.get_project(project_id).get("quality_review") or {}).get("round") or 1)
        # Apply local text/readability fixes first, then (only for blocker generated-scene visual issues) create pending paid cards.
        local_fixes, repair_log, _ = _apply_repairs(project_id, issues)
        paid = _request_paid_repairs(project_id, issues)
        still_open = [i for i in issues if i.get("status") not in ("fixed", "requested")]
        blocking_open = [i for i in still_open if str(i.get("severity") or "").strip().lower() not in ("info", "advisory", "note")]
        all_verdict = vision.get("verdict") or ("repair" if issues else "pass")
        def finish(_p, q):
            q["issues"] = copy.deepcopy(issues)
            q["summary"] = (str((script or {}).get("summary") or "") + " " + str(vision.get("summary") or "")).strip()[:3000]
            q["script_summary"] = str((script or {}).get("summary") or "")[:1200]
            q["vision_summary"] = str(vision.get("summary") or "")[:1600]
            q["frames_checked"] = len(frames); q["batches_done"] = q.get("batches_total") or 0
            q["reviewer"] = "DeepSeek Flash vision"
            q["verdict"] = "needs_repair" if (blocking_open or any(i.get("status") == "requested" for i in issues)) else ("pass_with_notes" if still_open else "pass")
            q["finished_at"] = _now()
            if local_fixes > 0:
                q["status"] = "repairing"
            elif any(i.get("status") == "requested" for i in issues):
                q["status"] = "needs_attention"
            elif blocking_open:
                q["status"] = "needs_attention"
            elif still_open:
                q["status"] = "passed_with_notes"
            else:
                q["status"] = "passed"
        _update(project_id, finish)
        try:
            qcur = (vs.get_project(project_id).get("quality_review") or {})
            status = qcur.get("status")
            msg = "DeepSeek Flash 质量检查完成（第 %d 轮）：检查 %d 张截图及完整台词，发现 %d 项问题；自动修复 %d 项，待处理 %d 项。%s" % (
                int(qcur.get("round") or 1), len(frames), len(issues), local_fixes,
                len([i for i in issues if i.get("status") not in ("fixed", "requested")]),
                ("检查通过。" if status == "passed" else ("检查通过，仅有非阻塞提示项。" if status == "passed_with_notes" else "需要你关注的问题与修复记录已显示在左侧任务清单；付费修复只创建待批准卡片。")))
            vs._mutate_project(project_id, lambda p: vs._append_chat_in(p, "assistant", msg, {"kind": "quality_review", "round": int(qcur.get("round") or 1), "frames": len(frames), "issues": len(issues), "fixed": local_fixes}))
        except Exception:
            pass
        if local_fixes > 0:
            # Free local repairs: auto pipeline will regenerate any affected narration with Edge TTS and re-export.
            try: vs.auto_advance_project(project_id)
            except Exception: pass
    except Exception as exc:
        def fail(_p, q):
            q["status"] = "failed"; q["error"] = str(getattr(exc, "message", None) or exc)[:600]; q["finished_at"] = _now()
        try: _update(project_id, fail)
        except Exception: pass
        try:
            vs._mutate_project(project_id, lambda p: vs._append_chat_in(p, "assistant", "DeepSeek Flash 视觉/台词检查未完成：%s。未产生 MiniMax 付费调用；可在右侧智能体重新运行检查。" % str(getattr(exc, "message", None) or exc)[:300], {"kind": "quality_review_failed"}))
        except Exception: pass


def start_review(project_id: str, asset_id: str | None = None) -> dict[str, Any]:
    with vs._lock_for("project:" + project_id):
        p = vs._read_project_unlocked(project_id)
        if not asset_id:
            ex = [a for a in p.get("assets") or [] if a.get("kind") == "export" or a.get("role") == "export"]
            if not ex: raise vs.VideoStudioError("No exported video is available to review.", kind="not_found")
            asset_id = str(ex[-1].get("id"))
        q = p.get("quality_review") or {}
        if q.get("status") == "running":
            return q
        prev_round = int(q.get("round") or 0)
        round_no = prev_round + 1
        review_id = "rv_" + uuid.uuid4().hex[:10]
        def apply(pr):
            qq = pr.setdefault("quality_review", {})
            qq.update({"status": "running", "round": round_no, "asset_id": asset_id, "review_id": review_id,
                       "started_at": _now(), "updated_at": _now(), "finished_at": None, "error": None,
                       "frames_total": 0, "frames_checked": 0, "batches_done": 0, "batches_total": 0,
                       "screenshots": [], "issues": [], "summary": "", "verdict": ""})
            qq.setdefault("repairs", [])
        vs._mutate_project(project_id, apply)
    threading.Thread(target=_run_review, args=(project_id, asset_id, review_id), daemon=True, name="kfw-quality-review").start()
    return vs.get_project(project_id).get("quality_review") or {}
