# -*- coding: utf-8 -*-
"""Structured MiniMax H3 shot planning and prompt composition.

The planner authors structured, editable fields; the renderer-facing prompt is
composed deterministically here so every paid H3 request is complete, safe for
the selected anchor mode, and consistent from planning through approval.
"""
from __future__ import annotations

import re
from typing import Any

MAX_TEXT = 900
MAX_BEATS = 8


def _text(value: Any, limit: int = MAX_TEXT) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple)):
        value = "、".join(str(x).strip() for x in value if str(x).strip())
    value = str(value).replace("\x00", " ").strip()
    value = re.sub(r"[ \t]+", " ", value)
    return value[:limit]


def normalize_h3_shot(raw: Any) -> dict[str, Any] | None:
    """Normalize the planner's structured H3 shot direction without inventing content."""
    if isinstance(raw, str):
        raw = {"action_beats": [{"at_sec": 0.0, "action": raw}]}
    if not isinstance(raw, dict):
        return None
    out: dict[str, Any] = {}
    for key in ("subject", "opening_state", "lighting", "environment_motion", "performance",
                "style", "color_palette", "continuity", "audio", "production_design"):
        value = _text(raw.get(key))
        if value:
            out[key] = value
    camera = raw.get("camera")
    if isinstance(camera, dict):
        cam = {}
        for key in ("shot_size", "movement", "direction", "lens", "focus", "height", "speed"):
            value = _text(camera.get(key), 180)
            if value:
                cam[key] = value
        if cam:
            out["camera"] = cam
    elif isinstance(camera, str) and camera.strip():
        out["camera"] = _text(camera, 360)
    beats = []
    for i, beat in enumerate(raw.get("action_beats") or raw.get("beats") or []):
        if i >= MAX_BEATS:
            break
        if isinstance(beat, dict):
            action = _text(beat.get("action") or beat.get("description") or beat.get("text"), 360)
            if not action:
                continue
            try:
                at = max(0.0, min(15.0, float(beat.get("at_sec", beat.get("at", beat.get("time", i * 1.0))))))
            except Exception:
                at = float(i)
            beats.append({"at_sec": round(at, 2), "action": action})
        elif isinstance(beat, str) and beat.strip():
            beats.append({"at_sec": float(i), "action": _text(beat, 360)})
    beats.sort(key=lambda b: b["at_sec"])
    if beats:
        out["action_beats"] = beats
    avoid = raw.get("avoid") or raw.get("negative") or raw.get("negative_constraints")
    if isinstance(avoid, (list, tuple)):
        avoid_list = []
        for item in avoid[:10]:
            value = _text(item, 120)
            if value and value not in avoid_list:
                avoid_list.append(value)
        if avoid_list:
            out["avoid"] = avoid_list
    elif isinstance(avoid, str) and avoid.strip():
        out["avoid"] = _text(avoid, 500)
    return out or None


PLANNER_GUIDE = r"""
## H3 STILL-FIRST SHOT PLANNING — make every paid second count

MiniMax H3 is billed per generated second and is hard to control when the prompt is vague. For every paid H3 scene (`visual_mode: "generated"`), plan **a confirmed static picture first, then motion**. The backend enforces a strict Still Lookbook gate: no H3 video card can be created until that scene has an explicitly confirmed key picture. The confirmed picture is used as the first-frame anchor by default, or as a reference image (per-shot switch) when the shot must open from another angle. Never plan a direct paid text-to-video request.

For every generated scene, author BOTH:
1. `image_prompt` — the static hero key-picture prompt (one frame, to be reviewed by the user before any video is generated).
2. `h3_shot` — a compact structured motion script that the backend composes into the final H3 prompt using the confirmed picture.

### `image_prompt` rules (still picture)
- One single photographic frame, not a storyboard/collage/grid/multi-panel. No text, subtitles, captions, labels, logos, watermarks, UI, borders or split screens.
- Name every visible cast member using their plan name/role and repeat the stable identity anchors: age, face shape, hair, build, wardrobe, accessories. Follow the cast description exactly.
- Specify the precise setting and props, one clear subject action/pose and eyeline, shot size/lens/composition (e.g. 50mm medium shot, eye level, rule of thirds), lighting direction and quality, time of day/weather, palette/material/texture, photographic style. Describe the *opening state*, not the whole motion. Keep faces/anatomy natural and unobstructed.
- Keep the project aspect ratio; no letterboxing. Leave composition room where the planned motion or camera move needs it. Prefer a stable pose with readable hands/limbs. In a continuity-driven sequence, mention the same wardrobe, room, lighting and prop placement as the approved earlier picture; a reference image may also be attached by the image tool.
- Use the output language of the project unless the user asks for another prompt language.

### `h3_shot` rules (motion script)
Return an object with these fields (omit only clearly irrelevant ones):
{
  "subject": "who/what the shot follows, with identity anchors",
  "opening_state": "exact state at t=0 that matches the confirmed still; do not contradict the image",
  "action_beats": [
    {"at_sec": 0.0, "action": "first tiny motion from the confirmed opening state"},
    {"at_sec": 2.0, "action": "next visible action beat"},
    {"at_sec": 5.0, "action": "settling/end beat"}
  ],
  "camera": {"shot_size": "wide|medium|close-up|detail", "movement": "locked-off OR one slow push-in/pull-out/pan/track/orbit", "direction": "left-to-right etc.", "lens": "e.g. 50mm", "focus": "what stays in focus", "speed": "gentle|steady"},
  "lighting": "direction, quality, time of day, warmth",
  "environment_motion": "small physical ambient motion only: dust motes, steam, leaf sway, fire flicker...",
  "performance": "expression, breath, small gestures, timing of emotion",
  "style": "photorealistic cinematic / illustration / etc.; lens and film texture",
  "color_palette": "dominant colours and contrast",
  "continuity": "what must stay identical to the confirmed picture / previous look",
  "audio": "optional only if generate_audio is requested; otherwise omit",
  "avoid": ["text overlays", "watermark", "extra people", "distortion"]
}

Quality rules for one-shot H3 prompts:
- Write **one continuous shot**, no cuts, montage, flashbacks, split screen or multiple scenes. H3 clips are 4–15 seconds; if a teaching beat needs longer than 15 seconds, split it into separate scenes/shots during planning instead of asking for one impossible clip.
- Give **1–1.5 primary actions per beat** (normally 2–4 beats) with real-time `at_sec` values inside the clip duration. Start with a very small motion from the opening still, build to the main action, then settle or hand off for the next shot. Never overload a short clip with a whole story or ask characters to speak long sentences. Keep hands and facial motion easy for the model.
- Use **one dominant camera move** at most (often a gentle locked-off or slow push-in is more reliable and cinematic). Do not combine orbit + zoom + whip pan in one short clip. Describe only the motions that matter; excessive adjectives make H3 erratic.
- Explicitly match the confirmed opening frame at t=0 and preserve identity, wardrobe, props, background layout, lighting direction, palette and physical scale. Motion should be causally natural (weight, breath, material inertia, light change).
- Add a short avoid list only for real risks (text/watermarks/subtitles/extra fingers/extra people/warping identity/sudden cuts). The backend appends a safe baseline automatically. Do not include negative constraints as if they were actions.
- Keep prompts concise and concrete. Do not repeat the entire still prompt verbatim inside every beat. Do not mention “first frame” as a picture to generate inside the action text; the backend adds the anchor instructions for the selected mode.
- For `h3_anchor_mode`, use `"first_frame"` when the confirmed still is exactly how the shot opens (most faithful and preferred). Use `"reference"` only when the shot must open from a different angle/framing while keeping the approved subject, wardrobe, set and style.
- The user may choose either a confirmed key picture (first_frame or reference image) OR a confirmed key short video (2–15s MP4/MOV ≤50MB, role reference_video; not a locked opening frame). Never choose or confirm the reference for them. Design prompts that work with either source.
- Character consistency is mandatory across the whole video: all on-camera characters (one or many) keep the same id, name, face, age, hair, body type, wardrobe and accessories in every shot unless the user explicitly specifies a per-shot `cast_consistency_exception`. List every visible character in `cast_ids` and name them exactly in `h3_shot.subject` / `performance`; do not add unlisted people or redesign anyone. The backend appends the canonical cast block to still and H3 prompts.
- Reference package planning: one key picture may not be enough. In each scene's `image_prompt`/`h3_shot`, make it easy for the user to know what extra references would help (character other angles/full body/wardrobe, props/layout, motion/camera references using 2–15s short videos, tone/pacing using short audio). The user chooses and confirms these in the right-panel Reference Hub after the plan; never choose or generate them automatically. MiniMax H3 reference limits: ≤9 images, ≤3 videos, ≤3 audio clips; video/audio totals ≤15s; audio is never the sole reference; first_frame cannot mix with reference roles.

Planning workflow: confirm the characters (name, role, canonical appearance; add via Cast & Voices if needed) → draft the complete plan including `image_prompt` + `h3_shot` for each H3 scene → update plan → after approval open the right-panel Still Lookbook → user chooses a key picture OR a key short video reference per scene; for pictures generate still cards (one itemised paid card for missing scenes) and confirm each hero still, or upload/select a 2–15s clip and confirm it as reference_video → only then create one H3 video card, whose prompt and confirmed reference are shown on the card for final approval. Regenerate only a rejected still, not the whole batch. Never call a paid video proposal before the user confirms its key picture.
"""


def shot_description(scene: dict[str, Any], *, language: str = "en", base_override: str | None = None) -> str:
    """Describe motion and look without the anchor-mode instruction."""
    if base_override and str(base_override).strip():
        return str(base_override).strip()
    shot = normalize_h3_shot(scene.get("h3_shot"))
    if not shot:
        return str(scene.get("video_prompt") or scene.get("visual_prompt") or "").strip()
    zh = str(language or "").lower().startswith("zh")
    try:
        dur = min(15.0, max(4.0, float(scene.get("duration_sec") or 5.0)))
    except Exception:
        dur = 5.0
    lines: list[str] = []
    if zh:
        lines.append("单镜头连续拍摄，约 %.0f 秒；只有一个场景、一个连续时空，不剪切。" % dur)
        if shot.get("subject"):
            lines.append("主体：%s" % shot["subject"])
        if shot.get("opening_state"):
            lines.append("开场状态（0 秒）：%s" % shot["opening_state"])
        if shot.get("action_beats"):
            lines.append("动作节拍（按片内秒数，动作要连贯自然）：")
            for beat in shot["action_beats"]:
                lines.append("%.1f 秒：%s" % (min(dur, beat["at_sec"]), beat["action"]))
        cam = shot.get("camera")
        if isinstance(cam, dict):
            labels = (("shot_size", "景别"), ("lens", "镜头"), ("height", "机位高度"), ("movement", "运镜（只做这一个主要运动）"),
                      ("direction", "运动方向"), ("speed", "运动速度"), ("focus", "焦点"))
            cam_text = "，".join("%s %s" % (label, cam[k]) for k, label in labels if cam.get(k))
            if cam_text:
                lines.append("摄影机：%s" % cam_text)
        elif isinstance(cam, str) and cam:
            lines.append("摄影机：%s" % cam)
        for key, label in (("lighting", "光线"), ("production_design", "场景与道具"), ("environment_motion", "环境微动"),
                           ("performance", "表演与表情"), ("style", "影像风格"), ("color_palette", "色彩"), ("continuity", "连贯性"),
                           ("audio", "声音方向")):
            if shot.get(key):
                lines.append("%s：%s" % (label, shot[key]))
    else:
        lines.append("One continuous cinematic shot, %.0f seconds, single location and continuous time; no cuts." % dur)
        if shot.get("subject"):
            lines.append("SUBJECT: %s" % shot["subject"])
        if shot.get("opening_state"):
            lines.append("OPENING STATE at 0s: %s" % shot["opening_state"])
        if shot.get("action_beats"):
            lines.append("ACTION BEATS (real time inside the clip, natural continuous motion):")
            for beat in shot["action_beats"]:
                lines.append("%.1fs — %s" % (min(dur, beat["at_sec"]), beat["action"]))
        cam = shot.get("camera")
        if isinstance(cam, dict):
            cam_text = ", ".join("%s: %s" % (k.replace("_", " "), cam[k]) for k in ("shot_size", "lens", "height", "movement", "direction", "speed", "focus") if cam.get(k))
            if cam_text:
                lines.append("CAMERA: %s. Use only this primary camera move; keep it smooth and physically plausible." % cam_text)
        elif isinstance(cam, str) and cam:
            lines.append("CAMERA: %s" % cam)
        for key, label in (("lighting", "LIGHTING"), ("production_design", "SET & PROPS"), ("environment_motion", "AMBIENT MOTION"),
                           ("performance", "PERFORMANCE"), ("style", "VISUAL STYLE"), ("color_palette", "COLOR PALETTE"),
                           ("continuity", "CONTINUITY"), ("audio", "AUDIO DIRECTION")):
            if shot.get(key):
                lines.append("%s: %s" % (label, shot[key]))
    avoid = shot.get("avoid")
    if avoid:
        if isinstance(avoid, list):
            avoid_text = "; ".join(str(x) for x in avoid)
        else:
            avoid_text = str(avoid)
        lines.append(("需要避免：" if zh else "AVOID: ") + avoid_text)
    return "\n".join(lines).strip()


def anchor_instruction(mode: str, *, language: str = "en", reference_index: int = 1) -> str:
    zh = str(language or "").lower().startswith("zh")
    if str(mode or "").lower() in ("video", "reference_video"):
        if zh:
            return ("【已确认关键短视频参考 · 必须遵守】所附参考视频是用户明确为本镜头选择的关键短视频参考（reference_video）。"
                    "请以它作为人物身份、脸型、发型、年龄、服装、配饰、人数、动作风格与整体美术方向的参考，"
                    "但不要把它当作锁定的首帧，也不要照搬它的镜头切换或背景布局；其声音仅作节奏参考，最终对白由本镜头提示词与后期配音决定。"
                    "严格按上面的分镜描述构建本镜头的开场、连续动作与镜头运动；保持同一角色在多镜头中的外观一致，"
                    "不要重新设计人物、增加或减少人物、改变画风，不要生成文字、字幕、水印、标志或界面。")
        return ("CONFIRMED KEY SHORT VIDEO REFERENCE — REQUIRED: The attached video is the user-confirmed key short video reference for this shot (reference_video). "
                "Use it to preserve the characters' identities, faces, hairstyles, ages, wardrobe, accessories, character count, motion style and overall art direction. "
                "It is a visual/motion reference, not a locked opening frame: do not simply copy its cuts or background layout; follow the shot description above for the opening, continuous action and camera. "
                "Its audio is only a pacing reference — dialogue is governed by the narration and this shot's prompt. Keep the same character designs consistent across the whole video; do not redesign, add or remove people. "
                "Avoid on-screen text, subtitles, logos, watermarks and UI elements. Keep motion continuous and physically plausible.")
    if str(mode or "").lower() == "reference":
        if zh:
            return ("【已确认参考图 · 必须遵守】所附的第 %d 张参考图是用户已确认的本镜关键画面，用于保持人物身份、脸型、发型、年龄、服装、配饰、"
                    "场景布置、道具、光线方向、配色与整体美术风格。它不是锁定首帧：请按上面的分镜构建自然开场与连续运动，镜头可以运动或合理重新取景，"
                    "但不要改变人物身份、世界观或核心美术方向。除已确认画面之外若还有其他角色参考图，它们只用于匹配角色外观，不复制其背景。"
                    "画面中不要生成文字、字幕、水印、标志、界面、多余人物或肢体、突然硬切、闪回、分屏；保持动作连贯、物理合理，不要重新设计场景。" % max(1, int(reference_index)))
        return ("CONFIRMED REFERENCE PICTURE — REQUIRED: The attached reference image %d is the user-confirmed key picture for this shot. Use it to preserve "
                "the characters' identities, faces, hairstyles, ages, wardrobe, accessories, set layout, props, lighting direction, palette and overall art direction. "
                "It is a visual reference, not a locked opening frame: build a natural opening and continuous motion from the shot description above; the camera may move "
                "or reframe coherently, but do not change who the characters are or the core art direction. Any additional cast reference photos after it are likeness "
                "references only; do not copy their backgrounds. Avoid on-screen text, captions, subtitles, logos, watermarks, UI, extra people or limbs, sudden hard cuts, "
                "flashbacks and split screens. Keep motion continuous and physically plausible; do not redesign the scene." % max(1, int(reference_index)))
    if zh:
        return ("【已确认首帧 · 必须遵守】所附图片是用户已确认的本镜首帧（0 秒起始画面）。请从这一帧自然开始动画：严格保持人物的身份、脸型、发型、年龄、服装、配饰、人数、"
                "构图、机位、背景布局、道具、光线方向、色温、配色与整体美术风格；开场不要重新设计人物、改换场景、改变画幅或突然切换视角。只让上面描述的动作节拍与镜头运动自然发生。"
                "避免文字、字幕、水印、标志、界面元素、多余人物或肢体、突然硬切、闪回、分屏和画中画；保持动作连贯、物理合理，人物和物体不要突然变形或消失。")
    return ("CONFIRMED FIRST-FRAME ANCHOR — REQUIRED: The attached image is the user-confirmed opening frame of this shot at t=0. Begin naturally from this frame and "
            "strictly preserve the characters' identities, faces, hairstyles, ages, clothing, accessories, number of people, composition, camera position, background layout, "
            "props, lighting direction, colour temperature, palette and overall art direction. Do not redesign the characters, replace the setting, change the aspect ratio "
            "or jump to another viewpoint at the start. Only the described action beats and camera move should happen naturally over time. Avoid on-screen text, captions, "
            "subtitles, logos, watermarks, UI elements, extra people or limbs, sudden hard cuts, flashbacks, split screens and picture-in-picture; keep motion continuous "
            "and physically plausible, and do not morph or vanish people or objects.")


def compose_h3_prompt(scene: dict[str, Any], *, mode: str = "first_frame", language: str = "en",
                      base_override: str | None = None, reference_index: int = 1,
                      continuity_addendum: str = "", cast_addendum: str = "", reference_addendum: str = "") -> str:
    base = shot_description(scene, language=language, base_override=base_override)
    if cast_addendum.strip():
        base = base + "\n\n" + cast_addendum.strip()
    if continuity_addendum.strip():
        base = base + "\n\n" + continuity_addendum.strip()
    if reference_addendum.strip():
        base = base + "\n\n" + reference_addendum.strip()
    if not base:
        return ""
    return base + "\n\n" + anchor_instruction(mode, language=language, reference_index=reference_index)


def normalize_refine_prompt(scene: dict[str, Any], instruction: str) -> str:
    """Prompt for an image-edit refinement of the currently selected still."""
    base = str(scene.get("image_prompt") or scene.get("visual_prompt") or "").strip()
    change = str(instruction or "").strip()
    return (
        "Refine the attached picture into a new keyframe candidate for this shot.\n"
        "Keep the same subject identities, faces, hairstyles, ages, wardrobe, accessories, room layout, props, lighting direction, palette, lens, framing and overall art direction unless the requested change explicitly says otherwise. "
        "Do not add, remove or redesign characters; no text, captions, logos, watermarks, UI, collage, split screen or borders. Return one clean photographic frame.\n\n"
        + (("Original planned still: " + base + "\n\n") if base else "")
        + "Requested refinement: " + change
    )


def still_prompt(scene: dict[str, Any], prompt: str | None = None) -> str:
    return str(prompt or scene.get("image_prompt") or scene.get("visual_prompt") or "").strip()
