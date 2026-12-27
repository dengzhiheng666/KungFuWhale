# -*- coding: utf-8 -*-
"""Automatic continuity references for Video Studio.

Before a later shot is proposed, DeepSeek Flash reviews stills extracted from the
nearest already-generated earlier scene(s). It selects a small set of frames that
best carry forward characters, wardrobe, room layout, lighting and props. Those
frames are attached to the next MiniMax H3 request as reference images and a short
continuity note is appended to the shot prompt.

No MiniMax call is made here. If Flash or the network is unavailable, the nearest
previous-scene frames are used as a deterministic fallback so a video card can
still be prepared.
"""
from __future__ import annotations

import base64
import json
import re
from pathlib import Path
from typing import Any

import config
import video_studio as vs
from common import _create_compatible, clients


MAX_CONTINUITY_REFS = 3


def _is_zh(project: dict[str, Any]) -> bool:
    return str((project.get("brief") or {}).get("language") or "").lower().startswith("zh")


def _parse_json_reply(raw: str) -> dict[str, Any]:
    text = str(raw or "").strip()
    text = re.sub(r"^```(?:json)?\s*", "", text, flags=re.I)
    text = re.sub(r"\s*```$", "", text)
    try:
        parsed = json.loads(text)
    except Exception:
        a, b = text.find("{"), text.rfind("}")
        if a < 0 or b <= a:
            raise ValueError("DeepSeek Flash did not return JSON.")
        parsed = json.loads(text[a:b + 1])
    if not isinstance(parsed, dict):
        raise ValueError("DeepSeek Flash returned a non-object.")
    return parsed


def _previous_sources(project: dict[str, Any], current_scene: dict[str, Any]) -> list[dict[str, Any]]:
    """Pick up to two nearest earlier scenes that have generated video footage."""
    plan = project.get("plan") or {}
    cur_idx = int(current_scene.get("index") or 0)
    prev_scenes = [s for s in (plan.get("scenes") or [])
                   if int(s.get("index") or 0) < cur_idx and (s.get("video_asset_ids") or s.get("active_video_asset_id"))]
    prev_scenes.sort(key=lambda s: int(s.get("index") or 0), reverse=True)
    video_track = next((t for t in (project.get("timeline") or {}).get("tracks") or [] if t.get("type") == "video"), None)
    assets = {a.get("id"): a for a in project.get("assets") or []}
    out: list[dict[str, Any]] = []
    for s in prev_scenes:
        if len(out) >= 2:
            break
        clips = [c for c in (video_track or {}).get("clips") or [] if c.get("scene_id") == s.get("id") and c.get("asset_id") in assets]
        candidates: list[dict[str, Any]] = []
        if clips:
            c = sorted(clips, key=lambda x: float(x.get("start") or 0))[-1]
            a = assets.get(c.get("asset_id"))
            if a and a.get("kind") in ("video", "export"):
                candidates.append({"scene": s, "asset": a, "source_start": float(c.get("source_start") or 0),
                                   "duration": float(c.get("duration") or 0)})
        if not candidates:
            for aid in reversed(s.get("video_asset_ids") or []):
                a = assets.get(aid)
                if a and a.get("kind") in ("video", "export"):
                    candidates.append({"scene": s, "asset": a, "source_start": 0.0,
                                       "duration": float(a.get("duration") or s.get("duration_sec") or 0)})
                    break
        if candidates:
            out.append(candidates[0])
    return out


def _collect_candidates(project_id: str, project: dict[str, Any], current_scene: dict[str, Any]) -> list[dict[str, Any]]:
    """Extract two review frames (mid + ending) from each of the nearest earlier generated clips."""
    import video_media
    sources = _previous_sources(project, current_scene)
    if not sources:
        return []
    zh = _is_zh(project)
    candidates: list[dict[str, Any]] = []
    for source in sources:
        scene = source["scene"]
        asset = source["asset"]
        idx = int(scene.get("index") or 0)
        dur = max(0.0, float(source.get("duration") or 0))
        asset_dur = float(asset.get("duration") or 0)
        if dur <= 0:
            dur = min(asset_dur or 4.0, float(scene.get("duration_sec") or 4.0))
        start = max(0.0, min(float(source.get("source_start") or 0), asset_dur - 0.05 if asset_dur else 0.0))
        try:
            path = vs.resolve_asset_path(project_id, asset["id"])
        except Exception:
            continue
        # Mid frame shows a clear, settled view of faces and wardrobe; the near-end
        # frame carries the latest room/character state into the next shot.
        picks = [
            ("mid", start + max(0.05, dur * 0.5), "中段参考帧" if zh else "mid reference frame"),
            ("late", start + max(0.05, dur - 0.18), "结尾参考帧" if zh else "ending reference frame"),
        ]
        for kind, at, kind_label in picks:
            if asset_dur > 0.05:
                at = max(0.0, min(at, asset_dur - 0.06))
            try:
                data_url = video_media.extract_frame_data_url(path, at, width=768)
            except Exception:
                continue
            if not isinstance(data_url, str) or "," not in data_url:
                continue
            label = (("第%d镜" % idx) if zh else ("Scene %d" % idx)) + " · " + kind_label
            candidates.append({
                "id": "c%d" % len(candidates),
                "scene_index": idx, "scene_id": scene.get("id"), "scene_title": scene.get("title") or "",
                "kind": kind, "label": label, "time_sec": round(at, 3),
                "source_asset_id": asset["id"], "data_url": data_url,
            })
    return candidates


def _cast_ref_count(project: dict[str, Any], scene: dict[str, Any], include_cast_refs: bool) -> int:
    if not include_cast_refs:
        return 0
    assets = {a.get("id"): a for a in project.get("assets") or []}
    count = 0
    for cid in scene.get("cast_ids") or []:
        member = vs._cast_for(project, cid)
        aid = (member or {}).get("reference_asset_id")
        if aid and assets.get(aid, {}).get("kind") == "image":
            count += 1
    return count


def _fallback_addendum(zh: bool) -> str:
    if zh:
        return ("参考图 1 起依次是前序已生成镜头的连贯性参考帧。请严格保持其中人物（同一角色）的身份、脸型、发型、年龄、服装、配饰、房间布置、光线方向、配色与道具一致；"
                "本镜自然延续上一镜的状态与氛围，不要重新设计角色或改变场景。")
    return ("Reference images 1 onward are continuity frames from the previously generated scene(s). "
            "Preserve the characters' identities, faces, hairstyles, ages, wardrobe, accessories, room layout, "
            "lighting direction, palette and props. Continue the same state naturally; do not redesign the characters or setting.")


def _call_flash(project: dict[str, Any], scene: dict[str, Any], base_prompt: str,
                candidates: list[dict[str, Any]], max_refs: int) -> dict[str, Any]:
    """Ask DeepSeek Flash to select useful continuity frames. Raises on unavailability."""
    cfg = config.BACKENDS.get("deepseek") or {}
    if not ((cfg.get("api_key") or "").strip() or (config.DEEPSEEK_API_KEY or "").strip()):
        raise RuntimeError("No DeepSeek API key is configured.")
    client = clients.get("deepseek")
    if client is None:
        raise RuntimeError("DeepSeek Flash is not available.")
    model = cfg.get("model")
    plan = project.get("plan") or {}
    cast_lines = []
    for cid in scene.get("cast_ids") or []:
        member = vs._cast_for(project, cid)
        if member:
            cast_lines.append("- %s: %s" % (member.get("name") or cid, (member.get("description") or "")[:260]))
    lines = [
        "You are the visual continuity supervisor for a video production. You are reviewing candidate still frames from already-generated earlier scenes before the next shot is generated.",
        "Select only frames that will help MiniMax H3 keep the next shot visually consistent with the previous part. Choose 0 to %d frames." % max_refs,
        "Priorities: clear identity/face/clothing of characters who appear in the current shot; the room, lighting, palette and props that should carry over; the closing arrangement/state of the immediately preceding shot.",
        "Do not select blurry, occluded, duplicate, or irrelevant frames. If no frame is useful, return an empty selected array.",
        "Selected frames will be attached as reference images in the same order you return them (reference image 1, 2, ...). The shot prompt will get your prompt_addendum appended after the base shot prompt.",
        "Return STRICT JSON only, exactly this shape: "
        '{"selected":[{"id":"c0","reason":"short reason","covers":["character or prop name"]}],"prompt_addendum":"short continuity instruction mentioning reference image numbers","notes":["optional short note"]}.',
        "",
        "Project: " + str(project.get("name") or "") + " | language: " + str((project.get("brief") or {}).get("language") or ""),
        "Style brief: " + str((project.get("brief") or {}).get("style") or "")[:600],
        "Current shot: Scene %s — %s" % (scene.get("index"), scene.get("title") or ""),
        "Current shot purpose: " + str(scene.get("purpose") or "")[:500],
        "Current shot cast:\n" + ("\n".join(cast_lines) or "- (no cast reference; environment/narration shot)"),
        "Base shot prompt: " + base_prompt[:2600],
        "Candidate frames (newest generated scene first):",
    ]
    content: list[dict[str, Any]] = [{"type": "text", "text": "\n".join(lines)}]
    for c in candidates:
        content.append({"type": "text", "text": "Candidate %s — %s (from Scene %s, asset time %.2fs); attached image follows." %
                        (c["id"], c["label"], c["scene_index"], c["time_sec"])})
        content.append({"type": "image_url", "image_url": {"url": c["data_url"]}})
    response = _create_compatible(client, {
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a careful visual continuity supervisor. Return strict JSON only, no markdown fences."},
            {"role": "user", "content": content},
        ],
        "max_tokens": 1000, "temperature": 0.1,
    }, max_attempts=1)
    raw = response.choices[0].message.content or ""
    parsed = _parse_json_reply(raw)
    valid = {c["id"]: c for c in candidates}
    selected: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in parsed.get("selected") or []:
        if isinstance(item, str):
            cid, reason, covers = item, "", []
        elif isinstance(item, dict):
            cid = str(item.get("id") or "")
            reason = str(item.get("reason") or "")[:500]
            covers = [str(x)[:80] for x in (item.get("covers") or []) if isinstance(x, (str, int, float))][:8]
        else:
            continue
        if cid in valid and cid not in seen and len(selected) < max_refs:
            seen.add(cid)
            selected.append({"candidate": valid[cid], "reason": reason, "covers": covers})
    addendum = str(parsed.get("prompt_addendum") or "").strip()[:900]
    notes = [str(n)[:400] for n in (parsed.get("notes") or []) if isinstance(n, (str, int, float))][:5]
    return {"selected": selected, "addendum": addendum, "notes": notes, "raw_model": model}


def _store_refs(project_id: str, current_scene_id: str, selected: list[dict[str, Any]],
                mode: str) -> list[dict[str, Any]]:
    """Persist selected frames as reused image assets and return compact reference descriptors."""
    def apply(project: dict[str, Any]) -> list[dict[str, Any]]:
        zh = _is_zh(project)
        refs: list[dict[str, Any]] = []
        for sel in selected:
            c = sel["candidate"]
            existing = None
            for a in project.get("assets") or []:
                prov = a.get("provenance") or {}
                if (a.get("role") == "continuity_ref" and prov.get("source_asset_id") == c["source_asset_id"]
                        and prov.get("source_scene_id") == c["scene_id"]
                        and abs(float(prov.get("source_time_sec") or 0) - float(c["time_sec"])) < 0.06):
                    existing = a
                    break
            if existing:
                asset_id = existing["id"]
                label = existing.get("name") or c["label"]
            else:
                try:
                    raw = base64.b64decode(c["data_url"].split(",", 1)[1], validate=True)
                except Exception:
                    continue
                label = ("连贯参考 · " if zh else "Continuity · ") + c["label"]
                asset = vs._store_asset_bytes(
                    project, raw, kind="image", name=label, ext=".jpg", role="continuity_ref",
                    provenance={"source": "continuity-frame", "source_asset_id": c["source_asset_id"],
                                "source_scene_id": c["scene_id"], "source_scene_index": c["scene_index"],
                                "source_time_sec": c["time_sec"], "review_mode": mode,
                                "for_scene_id": current_scene_id, "covers": sel.get("covers") or [],
                                "reason": sel.get("reason") or ""},
                )
                asset_id = asset["id"]
            refs.append({"asset_id": asset_id, "label": label, "source_scene_id": c["scene_id"],
                         "source_scene_index": c["scene_index"], "source_asset_id": c["source_asset_id"],
                         "source_time_sec": c["time_sec"], "covers": sel.get("covers") or [],
                         "reason": sel.get("reason") or ""})
        return refs
    return vs._mutate_project(project_id, apply)


def prepare_continuity(project_id: str, scene_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Review earlier generated scenes and return {refs, prompt_addendum, warnings, notes, ...}.

    This function never raises for soft failures; callers can still create a normal
    video proposal when Flash or frame extraction is unavailable.
    """
    payload = payload or {}
    empty = {"applied": False, "refs": [], "prompt_addendum": "", "warnings": [], "notes": [],
             "mode": None, "review": None}
    try:
        project = vs.get_project(project_id)
        scene = vs._scene_for(project, scene_id)
    except Exception as exc:
        return {**empty, "warnings": ["Continuity preparation skipped: %s" % str(exc)[:200]]}
    if int(scene.get("index") or 0) <= 1:
        return empty
    base_prompt = str(payload.get("prompt") or payload.get("prompt_override") or
                      ((scene.get("generation") or {}).get("base_prompt") if isinstance(scene.get("generation"), dict) else "")
                      or ((scene.get("generation") or {}).get("prompt") if isinstance(scene.get("generation"), dict) else "")
                      or scene.get("video_prompt") or "").strip()
    include_cast = bool(payload.get("include_cast_refs", True))
    cast_count = _cast_ref_count(project, scene, include_cast)
    max_refs = min(MAX_CONTINUITY_REFS, max(0, 9 - cast_count))
    if max_refs <= 0:
        return {**empty, "warnings": ["No continuity frames were added because the cast reference photos already occupy the nine available reference-image slots."]}
    candidates = _collect_candidates(project_id, project, scene)
    if not candidates:
        return empty
    warnings: list[str] = []
    notes_text: list[str] = []
    mode = "flash"
    addendum = ""
    try:
        review = _call_flash(project, scene, base_prompt, candidates, max_refs)
        selected = review.get("selected") or []
        addendum = review.get("addendum") or ""
        notes_text = review.get("notes") or []
        review_model = review.get("raw_model") or "deepseek-flash"
        if not selected:
            return {**empty, "warnings": ["DeepSeek Flash reviewed %d previous-scene frame(s) but found none useful as continuity references for this shot." % len(candidates)],
                    "mode": "flash", "review": {"model": review_model, "selected": [], "notes": notes_text, "mode": "flash"}}
    except Exception as exc:
        # Deterministic fallback: newest previous scene first, its ending frame
        # before its mid frame, then progressively older candidates.
        mode = "fallback"
        review_model = "fallback"
        cand_by_id = {c["id"]: c for c in candidates}
        ordered: list[dict[str, Any]] = []
        for source_scene_index in sorted({c["scene_index"] for c in candidates}, reverse=True):
            pool = [c for c in candidates if c["scene_index"] == source_scene_index]
            ordered.extend(sorted(pool, key=lambda c: 0 if c["kind"] == "late" else 1))
        selected = [{"candidate": c, "reason": "Nearest previous-scene frame (deterministic fallback).", "covers": []}
                    for c in ordered[:max_refs]]
        addendum = _fallback_addendum(_is_zh(project))
        warnings.append("DeepSeek Flash continuity review was unavailable (%s); automatically used %d nearest previous-scene frame(s) as fallback references." %
                        (str(exc)[:180], len(selected)))
    refs = _store_refs(project_id, scene_id, selected, mode)
    if not refs:
        return {**empty, "warnings": warnings + ["Continuity references could not be stored for this shot."]}
    if not addendum:
        addendum = _fallback_addendum(_is_zh(project))
    return {
        "applied": True, "refs": refs, "prompt_addendum": addendum[:900],
        "warnings": warnings, "notes": notes_text, "mode": mode,
        "review": {"model": review_model, "selected": [
            {"candidate_id": s["candidate"]["id"], "label": s["candidate"]["label"],
             "scene_index": s["candidate"]["scene_index"], "kind": s["candidate"]["kind"],
             "reason": s.get("reason") or "", "covers": s.get("covers") or []} for s in selected],
            "notes": notes_text, "mode": mode},
    }
