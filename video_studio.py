# -*- coding: utf-8 -*-
"""Video Studio domain layer: projects, plans, templates, versions and jobs.

The store is local-first. Each project lives in its own folder under
``~/.kungfu/video/projects/<id>/`` (override with ``KFW_VIDEO_DIR`` for tests),
with an atomic JSON document plus immutable media files. Templates and cloned
voice profiles are library-wide.
"""
from __future__ import annotations

import base64
import copy
import hashlib
import json
import math
import mimetypes
import os
import re
import shutil
import threading
import time
import uuid
import wave
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Callable

import video_minimax as mm
import video_html
import video_manim
import video_prompting
import video_templates as vt


SCHEMA = 1
DEFAULT_FORMAT = {"width": 1920, "height": 1080, "fps": 30, "audio_sample_rate": 48000, "audio_channels": 2}
TRACK_DEFS = [
    ("video", "Video", "video"),
    ("titles", "Titles", "title"),
    ("voice", "Voice", "audio"),
    ("music", "Music", "audio"),
    ("sfx", "SFX", "audio"),
]
VIDEO_POLL_SECONDS = max(0.02, float(os.environ.get("KFW_VIDEO_POLL_SEC", "5") or 5))
VIDEO_POLL_TIMEOUT_SECONDS = max(1.0, float(os.environ.get("KFW_VIDEO_POLL_TIMEOUT", str(20 * 60)) or 20 * 60))


def caption_band_pct(project: dict[str, Any]) -> float:
    """Reserved black subtitle band as a percentage of the final frame height (0–40)."""
    raw = project.get("layout") if isinstance(project.get("layout"), dict) else {}
    try:
        return max(0.0, min(40.0, float(raw.get("caption_band_pct", 0.0) or 0.0)))
    except Exception:
        return 0.0


def content_canvas(project: dict[str, Any], *, width: int | None = None, height: int | None = None) -> tuple[int, int, int]:
    """Return (W, content-height, band-pixels) for the project's final frame."""
    fmt = project.get("format") or {}
    W = int(width if width is not None else (fmt.get("width") or 1920))
    H = int(height if height is not None else (fmt.get("height") or 1080))
    band = int(round(H * caption_band_pct(project) / 100.0))
    if band % 2:
        band += 1
    band = max(0, min(H - 64, band))
    ch = max(64, H - band)
    if ch % 2:
        ch -= 1
    return W, ch, band


class VideoStudioError(Exception):
    def __init__(self, message: str, *, kind: str = "validation", status: int = 400):
        super().__init__(message)
        self.message = message
        self.kind = kind
        self.status = status


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _future(days: int) -> str:
    return (datetime.now(timezone.utc) + timedelta(days=days)).isoformat(timespec="seconds")


def _uid(prefix: str, n: int = 10) -> str:
    return prefix + uuid.uuid4().hex[:n]


def _safe_name(value: Any, fallback: str = "Untitled") -> str:
    text = re.sub(r"[\x00-\x1f\x7f]", "", str(value or "")).strip()
    return text[:140] or fallback


def _slug(value: str, fallback: str = "voice") -> str:
    text = re.sub(r"[^A-Za-z0-9]+", "_", str(value or "")).strip("_")
    return text[:32] or fallback


def data_dir() -> Path:
    override = os.environ.get("KFW_VIDEO_DIR")
    base = Path(override).expanduser() if override else (Path.home() / ".kungfu" / "video")
    base.mkdir(parents=True, exist_ok=True)
    return base.resolve()


def projects_dir() -> Path:
    path = data_dir() / "projects"
    path.mkdir(parents=True, exist_ok=True)
    return path


def exports_dir() -> Path:
    path = data_dir() / "exports"
    path.mkdir(parents=True, exist_ok=True)
    return path


_LOCKS_GUARD = threading.Lock()
_LOCKS: dict[str, threading.RLock] = {}


def _lock_for(name: str) -> threading.RLock:
    with _LOCKS_GUARD:
        return _LOCKS.setdefault(name, threading.RLock())


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp-" + uuid.uuid4().hex[:6])
    tmp.write_text(text, encoding="utf-8")
    os.replace(tmp, path)


def _write_json(path: Path, data: Any) -> None:
    _atomic_write(path, json.dumps(data, ensure_ascii=False, indent=2))


def _read_json(path: Path, default: Any = None) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return copy.deepcopy(default)


# ---------------------------------------------------------------------------
# Templates (built-ins are read-only; custom edits append immutable revisions)
# ---------------------------------------------------------------------------

def _builtin_records() -> dict[str, dict[str, Any]]:
    records: dict[str, dict[str, Any]] = {}
    for entry in vt.builtin_template_defs():
        record = {k: copy.deepcopy(v) for k, v in entry.items() if k != "spec"}
        record.update({
            "builtin": True, "created_at": "2026-12-17T00:00:00+00:00",
            "updated_at": "2026-12-17T00:00:00+00:00",
            "versions": [{
                "version": 1, "created_at": "2026-12-17T00:00:00+00:00",
                "note": "Initial built-in blueprint", "spec": copy.deepcopy(entry["spec"]),
            }],
        })
        records[entry["id"]] = record
    return records


def _custom_templates() -> dict[str, dict[str, Any]]:
    doc = _read_json(data_dir() / "templates.json", {})
    if isinstance(doc, dict) and isinstance(doc.get("templates"), dict):
        return doc["templates"]
    return {}


def _save_custom_templates(templates: dict[str, dict[str, Any]]) -> None:
    _write_json(data_dir() / "templates.json", {"schema": SCHEMA, "templates": templates})


def _all_template_records() -> dict[str, dict[str, Any]]:
    records = _builtin_records()
    records.update(_custom_templates())
    return records


def _template_summary(record: dict[str, Any]) -> dict[str, Any]:
    latest = record["versions"][-1]
    spec = latest["spec"]
    return {
        "id": record["id"], "title": record["title"], "subtitle": record.get("subtitle", ""),
        "description": record.get("description", ""), "subject": record.get("subject", "general"),
        "category": record.get("category", "education"), "tags": record.get("tags", []),
        "icon": record.get("icon", "▶"), "builtin": bool(record.get("builtin")),
        "version_count": len(record["versions"]), "latest_version": latest["version"],
        "updated_at": record.get("updated_at") or latest["created_at"],
        "versions": [{"version": v["version"], "created_at": v["created_at"], "note": v.get("note", "")}
                     for v in reversed(record["versions"])],
        "scene_count": len(spec.get("outline") or []),
        "default_duration_sec": (spec.get("defaults") or {}).get("duration_sec", 60),
        "defaults": copy.deepcopy(spec.get("defaults") or {}),
        "kind": spec.get("kind", "course"),
    }


def list_templates(subject: str | None = None) -> list[dict[str, Any]]:
    records = _all_template_records()
    items = [_template_summary(r) for r in records.values()]
    if subject:
        items = [i for i in items if i.get("subject") == subject]
    items.sort(key=lambda i: (not i["builtin"], i.get("subject", ""), i["title"].get("en", "") if isinstance(i["title"], dict) else str(i["title"])))
    return items


def get_template(template_id: str, version: int | None = None) -> dict[str, Any]:
    record = _all_template_records().get(str(template_id or ""))
    if not record:
        raise VideoStudioError("Template not found.", kind="not_found", status=404)
    versions = record["versions"]
    if version is None:
        chosen = versions[-1]
    else:
        chosen = next((v for v in versions if int(v["version"]) == int(version)), None)
        if not chosen:
            raise VideoStudioError("Template version not found.", kind="not_found", status=404)
    return {
        **_template_summary(record), "spec": copy.deepcopy(chosen["spec"]),
        "selected_version": chosen["version"], "version_note": chosen.get("note", ""),
        "all_versions": copy.deepcopy(list(reversed(versions))),
    }


def create_template(payload: dict[str, Any]) -> dict[str, Any]:
    """Create a new custom template, optionally by copying an existing one."""
    if not isinstance(payload, dict):
        raise VideoStudioError("Template payload must be an object.")
    source_id = str(payload.get("from_template") or "").strip()
    if source_id:
        source = get_template(source_id)
        spec = copy.deepcopy(source["spec"])
        base = {k: source.get(k) for k in ("subject", "category", "icon", "tags")}
        title = copy.deepcopy(source["title"])
        description = source.get("description", "")
        subtitle = source.get("subtitle", "")
    else:
        spec = copy.deepcopy(payload.get("spec") or {})
        base = {k: payload.get(k) for k in ("subject", "category", "icon", "tags")}
        title = payload.get("title") or {"en": "Custom blueprint", "zh": "自定义模板"}
        description = payload.get("description", "")
        subtitle = payload.get("subtitle", "")
    if isinstance(payload.get("spec"), dict):
        spec = copy.deepcopy(payload["spec"])
    if "title" in payload:
        title = copy.deepcopy(payload["title"])
    if "description" in payload:
        description = payload["description"]
    if "subtitle" in payload:
        subtitle = payload["subtitle"]
    if "subject" in payload:
        base["subject"] = payload["subject"]
    if "category" in payload:
        base["category"] = payload["category"]
    if "icon" in payload:
        base["icon"] = payload["icon"]
    if "tags" in payload:
        base["tags"] = copy.deepcopy(payload["tags"] or [])
    if not isinstance(spec, dict) or not (spec.get("outline") or []):
        raise VideoStudioError("A template needs a name and at least one outline scene.")
    spec.setdefault("defaults", {}); spec.setdefault("default_cast", [])
    template_id = _uid("tpl_", 10)
    now = _now()
    record = {
        "id": template_id, "builtin": False, "title": title, "subtitle": subtitle,
        "description": description, "subject": base.get("subject") or "general",
        "category": base.get("category") or "education", "icon": base.get("icon") or "▶",
        "tags": list(base.get("tags") or []), "created_at": now, "updated_at": now,
        "versions": [{"version": 1, "created_at": now,
                      "note": str(payload.get("note") or "Initial custom template"), "spec": spec}],
    }
    with _lock_for("templates"):
        templates = _custom_templates()
        templates[template_id] = record
        _save_custom_templates(templates)
    return get_template(template_id)


def update_template(template_id: str, changes: dict[str, Any] | None = None, *,
                    spec: dict[str, Any] | None = None, note: str = "", title: dict | None = None,
                    description: str | None = None, tags: list[str] | None = None) -> dict[str, Any]:
    with _lock_for("templates"):
        templates = _custom_templates()
        record = templates.get(template_id)
        if not record:
            full = _all_template_records().get(template_id)
            if full and full.get("builtin"):
                raise VideoStudioError("Built-in templates are read-only. Duplicate this template to customize it.", kind="readonly")
            raise VideoStudioError("Template not found.", kind="not_found", status=404)
        changes = changes or {}
        if title is not None:
            record["title"] = copy.deepcopy(title)
        if description is not None:
            record["description"] = description
        if tags is not None:
            record["tags"] = list(tags)
        for key in ("subtitle", "subject", "category", "icon"):
            if key in changes:
                record[key] = changes[key]
        next_spec = copy.deepcopy(spec if spec is not None else record["versions"][-1]["spec"])
        if spec is None and isinstance(changes.get("spec"), dict):
            next_spec = copy.deepcopy(changes["spec"])
        if not isinstance(next_spec, dict) or not (next_spec.get("outline") or []):
            raise VideoStudioError("A template revision needs at least one outline scene.")
        nxt = int(record["versions"][-1]["version"]) + 1
        now = _now()
        record["versions"].append({"version": nxt, "created_at": now,
                                   "note": str(note or "Template updated"), "spec": next_spec})
        record["updated_at"] = now
        templates[template_id] = record
        _save_custom_templates(templates)
    return get_template(template_id)


def restore_template(template_id: str, version: int, note: str = "") -> dict[str, Any]:
    with _lock_for("templates"):
        templates = _custom_templates()
        record = templates.get(template_id)
        if not record:
            full = _all_template_records().get(template_id)
            if full and full.get("builtin"):
                raise VideoStudioError("Built-in templates are read-only.", kind="readonly")
            raise VideoStudioError("Template not found.", kind="not_found", status=404)
        target = next((v for v in record["versions"] if int(v["version"]) == int(version)), None)
        if not target:
            raise VideoStudioError("Template version not found.", kind="not_found", status=404)
        nxt = int(record["versions"][-1]["version"]) + 1
        now = _now()
        record["versions"].append({
            "version": nxt, "created_at": now,
            "note": note or ("Restored from v%d" % int(version)),
            "spec": copy.deepcopy(target["spec"]), "restored_from": int(version),
        })
        record["updated_at"] = now
        templates[template_id] = record
        _save_custom_templates(templates)
    return get_template(template_id)


def delete_template(template_id: str) -> None:
    with _lock_for("templates"):
        templates = _custom_templates()
        if template_id not in templates:
            if _all_template_records().get(template_id, {}).get("builtin"):
                raise VideoStudioError("Built-in templates cannot be deleted.", kind="readonly")
            raise VideoStudioError("Template not found.", kind="not_found", status=404)
        templates.pop(template_id, None)
        _save_custom_templates(templates)


# ---------------------------------------------------------------------------
# Global cloned-voice library
# ---------------------------------------------------------------------------

def _voices_path() -> Path:
    return data_dir() / "voices.json"


def _load_voice_records() -> list[dict[str, Any]]:
    doc = _read_json(_voices_path(), {"voices": []})
    items = doc.get("voices") if isinstance(doc, dict) else None
    return items if isinstance(items, list) else []


def _save_voice_records(items: list[dict[str, Any]]) -> None:
    _write_json(_voices_path(), {"schema": SCHEMA, "voices": items})


def list_voices(region: str | None = None) -> dict[str, Any]:
    now = _now()
    custom = []
    for voice in _load_voice_records():
        item = dict(voice)
        expires = str(item.get("expires_at") or "")
        item["expired"] = bool(expires and expires < now)
        item["status"] = "expired" if item["expired"] else str(item.get("status") or "ready")
        if region and item.get("region") != region:
            continue
        custom.append(item)
    return {"system": copy.deepcopy(mm.SYSTEM_VOICES), "cloned": custom}


def voice_by_provider_id(voice_id: str, region: str | None = None) -> dict[str, Any] | None:
    for item in _load_voice_records():
        if item.get("provider_voice_id") == voice_id and (not region or item.get("region") == region):
            return item
    return None


def _touch_voice_after_tts(provider_voice_id: str, region: str) -> None:
    with _lock_for("voices"):
        items = _load_voice_records()
        changed = False
        for item in items:
            if item.get("provider_voice_id") == provider_voice_id and item.get("region") == region:
                item["last_used_at"] = _now()
                item["expires_at"] = _future(7)
                item["status"] = "ready"
                changed = True
        if changed:
            _save_voice_records(items)


# ---------------------------------------------------------------------------
# Project persistence and starter plan
# ---------------------------------------------------------------------------

PROJECT_FOLDERS_FILE = "project_folders.json"


def _project_folders_file() -> Path:
    return data_dir() / PROJECT_FOLDERS_FILE


def _read_project_folders() -> dict[str, str]:
    raw = _read_json(_project_folders_file(), {})
    projects = raw.get("projects") if isinstance(raw, dict) else {}
    if not isinstance(projects, dict):
        return {}
    return {str(k): str(v) for k, v in projects.items()
            if re.match(r"^prj_[a-f0-9]{6,}$", str(k)) and isinstance(v, str) and v.strip()}


def _write_project_folders(projects: dict[str, str]) -> None:
    clean = {str(k): str(Path(v).expanduser().resolve()) for k, v in projects.items()
             if re.match(r"^prj_[a-f0-9]{6,}$", str(k)) and str(v).strip()}
    _write_json(_project_folders_file(), {"schema": 1, "projects": clean})


def _same_path(a: Path | str, b: Path | str) -> bool:
    return os.path.normcase(os.path.normpath(str(Path(a).resolve()))) == os.path.normcase(os.path.normpath(str(Path(b).resolve())))


def _default_project_dir(project_id: str) -> Path:
    if not re.match(r"^prj_[a-f0-9]{6,}$", str(project_id or "")):
        raise VideoStudioError("Project not found.", kind="not_found", status=404)
    return projects_dir() / project_id


def _project_dir(project_id: str) -> Path:
    """Resolve a project root: a user-chosen folder (registry) or the default library folder."""
    if not re.match(r"^prj_[a-f0-9]{6,}$", str(project_id or "")):
        raise VideoStudioError("Project not found.", kind="not_found", status=404)
    chosen = _read_project_folders().get(project_id)
    if chosen:
        return Path(chosen).expanduser().resolve()
    return projects_dir() / project_id


def project_folder_info(project_id: str) -> dict[str, Any]:
    path = _project_dir(project_id).resolve()
    custom = project_id in _read_project_folders()
    return {"path": str(path), "custom": bool(custom), "default_path": str(_default_project_dir(project_id).resolve())}


def _validate_explicit_project_folder(folder: Any) -> Path:
    """Validate a project root chosen by the user. It must be a dedicated empty folder outside app data."""
    raw = str(folder or "").strip().strip('"')
    if not raw:
        raise VideoStudioError("Choose a folder first.", kind="validation")
    try:
        path = Path(raw).expanduser()
    except Exception:
        raise VideoStudioError("That project folder path is not valid.", kind="validation")
    if not path.is_absolute():
        raise VideoStudioError("Please choose an absolute folder path (use Browse) rather than a relative path.", kind="validation")
    try:
        path = path.resolve()
    except Exception:
        raise VideoStudioError("That project folder path is not valid.", kind="validation")
    base = data_dir().resolve()
    if _same_path(path, base) or any(_same_path(parent, base) for parent in [path] + list(path.parents)):
        raise VideoStudioError("Please choose a project folder outside the app's own data folder (%s). That keeps app data and your working folders separate." % str(base), kind="validation")
    if path.exists():
        if not path.is_dir():
            raise VideoStudioError("That path is a file, not a folder. Choose a folder.", kind="validation")
        try:
            if next(path.iterdir(), None) is not None:
                raise VideoStudioError("That folder is not empty. For safety the project will not share a folder with other files. Choose an empty folder, or keep using this project's current folder.", kind="conflict")
        except VideoStudioError:
            raise
        except OSError as exc:
            raise VideoStudioError("Could not inspect that folder: %s" % str(exc)[:300], kind="storage")
    else:
        if not path.parent.exists():
            raise VideoStudioError("The parent of that folder does not exist. Choose an existing empty folder with Browse.", kind="validation")
    return path


def move_project_folder(project_id: str, folder: str | None = None, *, use_default: bool = False) -> dict[str, Any]:
    """Move an entire project working directory to a chosen empty folder (or back to the app default).

    Every relative asset reference stays valid because the whole root moves together. History is kept;
    queued/running jobs block the move so a worker cannot write to the old path mid-operation.
    """
    with _TRASH_LOCK, _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        running = [j for j in project.get("jobs") or [] if j.get("status") in ("queued", "running")]
        if running:
            raise VideoStudioError("Wait for queued/running generation jobs to finish before moving this project folder. No paid request was cancelled or charged by this check.", kind="conflict")
        src = _project_dir(project_id).resolve()
        if not src.is_dir() or not (src / "project.json").is_file():
            raise VideoStudioError("Project not found.", kind="not_found", status=404)
        if not use_default and folder:
            try:
                same = Path(str(folder).strip().strip('"')).expanduser()
                if same.is_absolute() and _same_path(same, src):
                    return get_project(project_id)
            except Exception:
                pass
        target = _default_project_dir(project_id).resolve() if use_default else _validate_explicit_project_folder(folder)
        if _same_path(src, target):
            return get_project(project_id)
        if _same_path(target, src) or any(_same_path(parent, src) for parent in target.parents):
            raise VideoStudioError("Choose a folder outside this project's current folder; a project cannot be moved into itself.", kind="validation")
        if not use_default:
            for other, chosen in _read_project_folders().items():
                if other != project_id and _same_path(chosen, target):
                    raise VideoStudioError("That folder belongs to another project. Choose a different empty folder.", kind="conflict")
        if target.exists():
            if not target.is_dir():
                raise VideoStudioError("That path is a file, not a folder.", kind="validation")
            try:
                if next(target.iterdir(), None) is not None:
                    raise VideoStudioError("That folder is not empty. For safety the project will not share a folder with other files. Choose an empty folder.", kind="conflict")
                target.rmdir()
            except VideoStudioError:
                raise
            except OSError as exc:
                raise VideoStudioError("Could not prepare that folder: %s" % str(exc)[:300], kind="storage")
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
        try:
            shutil.move(str(src), str(target))
        except Exception as exc:
            if src.is_dir() and target.exists():
                shutil.rmtree(target, ignore_errors=True)
            raise VideoStudioError("Could not move the project folder. Nothing was changed in the project library: %s" % str(exc)[:500], kind="storage")
        mapping = _read_project_folders()
        if use_default:
            mapping.pop(project_id, None)
        else:
            mapping[project_id] = str(target)
        _write_project_folders(mapping)
        moved = _read_project_unlocked(project_id)
        _create_version_in(moved, "Moved project folder", "Project root moved from %s to %s; all assets, exports, deliveries, variants and history moved together." % (str(src), str(target)), "meta")
        _write_project_unlocked(moved)
        return get_project(project_id)


def _project_file(project_id: str) -> Path:
    return _project_dir(project_id) / "project.json"


def _read_project_unlocked(project_id: str) -> dict[str, Any]:
    path = _project_file(project_id)
    if not path.is_file():
        raise VideoStudioError("Project not found.", kind="not_found", status=404)
    project = _read_json(path)
    if not isinstance(project, dict):
        raise VideoStudioError("This project file is unreadable.", kind="storage")
    _ensure_agent_state(project)
    return project


def _write_project_unlocked(project: dict[str, Any]) -> None:
    _ensure_agent_state(project)
    project["updated_at"] = _now()
    _write_json(_project_file(project["id"]), project)


def _mutate_project(project_id: str, fn: Callable[[dict[str, Any]], Any]) -> Any:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        result = fn(project)
        _write_project_unlocked(project)
        return result


def _choose_voice_for_language(cast_def: dict[str, Any], language: str) -> str:
    voice = str(cast_def.get("voice_id") or "Chinese (Mandarin)_Warm_Girl")
    if str(language or "").lower().startswith("en") and not voice.startswith("English_"):
        cid = str(cast_def.get("id") or "")
        if cid in ("daughter", "student"):
            return "English_PlayfulGirl"
        if cid == "son":
            return "English_WhimsicalGirl"
        if cid == "father":
            return "English_Trustworth_Man"
        return "English_Graceful_Lady"
    return voice


def _localized(value: Any, zh: bool) -> str:
    if isinstance(value, dict) and ("en" in value or "zh" in value):
        return str(value.get("zh" if zh else "en") or value.get("en") or value.get("zh") or "")
    return str(value or "")


def _normal_text(value: Any) -> str:
    return re.sub(r"\s+", " ", str(value or "")).strip().casefold()


def _starter_cast(spec: dict[str, Any], brief: dict[str, Any], zh: bool) -> list[dict[str, Any]]:
    cast = []
    for i, raw in enumerate(spec.get("default_cast") or []):
        cid = str(raw.get("id") or "cast_%d" % i)
        voice_id = _choose_voice_for_language(raw, str(brief.get("language") or ""))
        voice_label = next((v["name"] for v in mm.SYSTEM_VOICES if v["id"] == voice_id), voice_id)
        cast.append({
            "id": cid, "name": _localized(raw.get("name"), zh) or cid,
            "role": _localized(raw.get("role"), zh), "description": _localized(raw.get("description"), zh),
            "voice_id": voice_id, "voice_label": voice_label,
            "voice_style": _localized(raw.get("voice_style"), zh),
            "photo_suggested": bool(raw.get("photo_suggested")), "reference_asset_id": None,
            "reference_photo_note": "",
        })
    return cast


def _generic_scenes(template_spec: dict[str, Any], brief: dict[str, Any], cast: list[dict[str, Any]],
                    zh: bool) -> list[dict[str, Any]]:
    topic = str(brief.get("topic") or "Untitled topic")
    objectives = str(brief.get("objectives") or "")
    style = str(brief.get("style") or "Clean, warm, professional educational video.")
    outline = template_spec.get("outline") or []
    if not outline:
        outline = [{"title": {"en": "Opening", "zh": "开场"}, "purpose": {"en": "Introduce the topic.", "zh": "引入主题。"}, "duration": 60, "cast": []}]
    raw_total = sum(max(0.1, float(o.get("duration") or 10)) for o in outline) or 1.0
    target = max(4.0, float(brief.get("duration_sec") or 60))
    scenes: list[dict[str, Any]] = []
    cast_by_id = {c["id"]: c for c in cast}
    speaker = cast[0]["id"] if cast else None
    for idx, block in enumerate(outline):
        raw_start = sum(max(0.1, float(o.get("duration") or 10)) for o in outline[:idx])
        raw_end = raw_start + max(0.1, float(block.get("duration") or 10))
        start = round(raw_start / raw_total * target, 3)
        end = target if idx == len(outline) - 1 else round(raw_end / raw_total * target, 3)
        title = _localized(block.get("title"), zh) or ("Scene %d" % (idx + 1))
        purpose = _localized(block.get("purpose"), zh)
        visual = _localized(block.get("visual"), zh)
        if not visual:
            visual = ("A clear, polished visual explanation of %s. %s" % (topic, style)) if not zh else (
                "用清晰、精致的画面讲解「%s」。%s" % (topic, style))
        # Only reuse sample dialogue when the user kept the blueprint's sample topic.
        same_topic = _normal_text(topic) == _normal_text((template_spec.get("defaults") or {}).get("topic"))
        raw_lines = (block.get("lines_zh") if zh else block.get("lines_en")) if same_topic else []
        if not same_topic or not raw_lines:
            line_text = ("Let's look at %s. %s" % (topic, objectives)).strip() if not zh else (
                "我们一起来看看「%s」。%s" % (topic, objectives)).strip()
            raw_lines = [{"cast": speaker, "text": line_text}] if speaker else []
        lines = []
        for li, line in enumerate(raw_lines or []):
            cid = line.get("cast") if line.get("cast") in cast_by_id else speaker
            if not cid:
                continue
            lines.append({"id": "s%d_l%d" % (idx + 1, li + 1), "cast_id": cid,
                          "cast_name": cast_by_id[cid]["name"], "text": str(line.get("text") or "").strip()})
        lines = [ln for ln in lines if ln["text"]]
        cast_ids = [c["id"] for c in cast if c["id"] in (block.get("cast") or [])]
        if not cast_ids:
            cast_ids = [speaker] if speaker else []
        # Visual consistency block for MiniMax prompt.
        cast_desc = " ".join("%s: %s" % (c["name"], c["description"]) for c in cast if c["id"] in cast_ids)
        prompt = visual
        if cast_desc:
            prompt += ("\nCharacters — %s" if not zh else "\n人物设定 — %s") % cast_desc
        prompt += ("\nStyle: " + style)
        prompt += ("\nContinuity: natural motion, coherent lighting, consistent faces and clothing. Do not render subtitles, logos or watermarks; Chinese characters/graphics are composited later." if not zh else
                   "\n连贯性要求：自然运动、光线统一、人物脸部与服装一致。不要生成字幕、标志或水印；汉字与图形在后期以矢量图层叠加。")
        on_screen = _localized(block.get("on_screen"), zh)
        if on_screen == "医" or (not same_topic and on_screen and topic not in on_screen):
            on_screen = topic if not same_topic and idx == 0 else on_screen
        raw_manim = block.get("manim") if isinstance(block.get("manim"), dict) else None
        visual_mode = str(block.get("visual_mode") or ("manim" if raw_manim else "generated")).strip().lower()
        if visual_mode not in ("manim", "generated"):
            visual_mode = "generated"
        manim_spec = None
        if raw_manim:
            try:
                manim_spec = video_manim.normalize_spec(raw_manim)
            except video_manim.ManimError:
                manim_spec = copy.deepcopy(raw_manim)
        scenes.append({
            "id": "sce_%02d" % (idx + 1), "index": idx + 1, "title": title, "purpose": purpose,
            "start_sec": start, "end_sec": end, "duration_sec": round(end - start, 3),
            "summary": purpose, "lines": lines, "narration": " ".join(l["text"] for l in lines),
            "on_screen_text": on_screen, "visual_prompt": visual, "video_prompt": prompt,
            "image_prompt": visual + ("\nStyle: " + style),
            "audio_cue": str(block.get("sfx") or ""),
            "teaching_note": _localized(block.get("teaching_note"), zh),
            "cast_ids": cast_ids,
            "visual_mode": visual_mode,
            **({"manim": manim_spec} if manim_spec is not None else {}),
            "status": "planned", "generation": None, "keyframe_asset_id": None,
            "video_asset_ids": [],
        })
    return scenes


def _blank_timeline() -> dict[str, Any]:
    return {
        "version": 0, "tracks": [
            {"id": tid, "name": name, "type": ttype, "locked": False, "clips": []}
            for tid, name, ttype in TRACK_DEFS
        ],
    }


def _selected_settings(region: str, template_id: str = "") -> dict[str, Any]:
    if region == "cn":
        return {"video_model": "MiniMax-H3", "video_resolution": "768P",
                "preview_model": "MiniMax-H3-Lite", "preview_resolution": "480P",
                "tts_model": "speech-2.8-turbo", "image_model": "MiniMax-H3-Image",
                "image_area": "1K", "prompt_expansion": "balanced", "preview_language": "zh-CN"}
    return {"video_model": "MiniMax-H3", "video_resolution": "768P",
            "preview_model": "MiniMax-H3-Lite", "preview_resolution": "480P",
            "tts_model": "speech-2.8-turbo", "image_model": "MiniMax-H3-Image",
            "image_area": "1K", "prompt_expansion": "balanced", "preview_language": "en"}


def _free_starter_template(brief: dict[str, Any], zh: bool) -> dict[str, Any]:
    """An in-memory neutral brief template for template-free projects. Never listed in the template library."""
    topic = str((brief or {}).get("topic") or "").strip() or ("新的视频" if zh else "New video")
    language = str((brief or {}).get("language") or ("zh-CN" if zh else "en"))
    duration = max(4.0, min(600.0, float((brief or {}).get("duration_sec") or 60)))
    intro_zh = "我们先从一个问题出发，来看看「%s」。" % topic
    body_zh = "接下来，用最直观的方式讲清「%s」的关键。" % topic
    end_zh = "最后，用一句话带走今天的重点。"
    intro_en = "Let us start with a question about %s." % topic
    body_en = "Next, let us make the key idea of %s clear and visual." % topic
    end_en = "Finally, take away the one idea that matters."
    outline = [
        {"title": {"en": "Opening", "zh": "开场"}, "purpose": {"en": "Raise the question your video answers.", "zh": "提出问题，引入主题"},
         "duration": 15, "cast": ["narrator"], "visual_mode": "generated",
         "lines_zh": [{"cast": "narrator", "text": intro_zh}], "lines_en": [{"cast": "narrator", "text": intro_en}],
         "visual": {"en": "A clear, engaging opening visual for %s." % topic, "zh": "为「%s」设计一个清晰、有吸引力的开场画面。" % topic}},
        {"title": {"en": "Main idea", "zh": "核心内容"}, "purpose": {"en": "Explain the main idea in a simple, visual way.", "zh": "用简单直观的方式讲清核心"},
         "duration": 30, "cast": ["narrator"], "visual_mode": "generated",
         "lines_zh": [{"cast": "narrator", "text": body_zh}], "lines_en": [{"cast": "narrator", "text": body_en}],
         "visual": {"en": "A focused visual explanation of the main idea in %s." % topic, "zh": "围绕「%s」的核心概念设计直观的讲解画面。" % topic}},
        {"title": {"en": "Takeaway", "zh": "总结"}, "purpose": {"en": "Summarize the takeaway.", "zh": "总结重点，收束视频"},
         "duration": 15, "cast": ["narrator"], "visual_mode": "generated",
         "lines_zh": [{"cast": "narrator", "text": end_zh}], "lines_en": [{"cast": "narrator", "text": end_en}],
         "visual": {"en": "A concise closing recap card for %s." % topic, "zh": "为「%s」设计简洁的收束与重点回顾画面。" % topic}},
    ]
    return {"id": "__free__", "title": {"en": "Free-form video project", "zh": "自由创作项目"},
            "subtitle": {"en": "A project built around your own idea, without a template.", "zh": "不套模板，直接从你的想法开始。"},
            "subject": "general", "category": "general", "builtin": False, "selected_version": 0,
            "spec": {"defaults": {"topic": topic, "language": language, "grade": "", "objectives": "", "style": "", "must_include": "", "duration_sec": duration},
                     "default_cast": [{"id": "narrator", "name": {"en": "Narrator", "zh": "旁白"},
                                       "role": {"en": "Narrator", "zh": "旁白"}, "description": {"en": "Clear, natural narration.", "zh": "清晰自然的旁白。"},
                                       "voice_style": {"en": "Calm, clear, conversational", "zh": "沉稳、清楚、自然"},
                                       "photo_suggested": False}],
                     "outline": outline, "music": {"direction": "Subtle, warm instrumental underscore", "volume": 0.10},
                     "accuracy_checklist": []}}


def _new_project(name: str, template_id: str, brief: dict[str, Any], region: str, ui_lang: str,
                 *, template_override: dict[str, Any] | None = None) -> dict[str, Any]:
    free_project = template_override is not None
    template = template_override if free_project else get_template(template_id)
    spec = template["spec"]
    defaults = copy.deepcopy(spec.get("defaults") or {})
    merged = {**defaults, **(brief or {})}
    merged["language"] = str(merged.get("language") or ("en" if region == "us" else "zh-CN"))
    try:
        merged["duration_sec"] = max(4.0, min(600.0, float(merged.get("duration_sec") or defaults.get("duration_sec") or 90)))
    except Exception:
        merged["duration_sec"] = 90.0
    if merged["duration_sec"].is_integer():
        merged["duration_sec"] = int(merged["duration_sec"])
    zh = str(merged.get("language") or "").lower().startswith("zh")
    cast = _starter_cast(spec, merged, zh)
    scenes = _generic_scenes(spec, merged, cast, zh)
    fmt = _selected_format(spec, region)
    settings = _selected_settings(region)
    settings["preview_language"] = "zh-CN" if zh else "en"
    title = _safe_name(merged.get("topic") or template["title"].get("zh" if zh else "en") or name, "Untitled project")
    project_id = _uid("prj_", 12)
    now = _now()
    project: dict[str, Any] = {
        "schema": SCHEMA, "id": project_id, "name": _safe_name(name or title),
        "subject": template.get("subject", "general"), "category": template.get("category", "education"),
        "template_ref": (None if free_project else {"id": template_id, "version": template.get("selected_version", 0)}),
        "region": region, "created_at": now, "updated_at": now,
        "format": fmt, "brief": merged, "plan_status": "draft", "auto_produce": bool(free_project),
        "layout": {"caption_band_pct": 20.0, "band_background": "#000000"},
        "mix": {"auto_duck": False, "normalize_loudness": False, "target_lufs": -14.0, "duck_gain": 0.2},
        "plan": {
            "title": title, "logline": _localized(template.get("subtitle"), zh) or title,
            "language": merged["language"], "duration_sec": merged["duration_sec"],
            "status": "draft", "source": "seed", "assumptions": [], "unresolved_questions": [],
            "subtitle_plan": {"language": "auto", "burn_in": True, "style_preset": "clean", "notes": "Captions are generated from the final narration and burned in before export."},
            "cast": cast, "scenes": scenes,
            "music": copy.deepcopy(spec.get("music") or {"direction": "Warm, unobtrusive instrumental underscore", "volume": 0.10}),
            "accuracy_checklist": copy.deepcopy(spec.get("accuracy_checklist") or []),
            "updated_at": now, "approved_at": None,
        },
        "settings": settings, "timeline": _blank_timeline(),
        "assets": [], "proposals": [], "jobs": [], "chat": [], "versions": [],
        "active_version_id": None, "accounting": [], "plan_history": [],
    }
    zh_ui = ui_lang == "zh"
    project["chat"].append({
        "id": _uid("msg_"), "role": "assistant", "created_at": now,
        "content": (("项目已按你的主题创建了一份简单的起步方案（不使用模板）。你可以直接编辑分镜，或点击“让视频智能体重新策划”生成更完整的分镜、画面与配音方案。提醒：画面渲染完成不等于视频有声音，还需生成旁白或添加音乐；付费配音需要你在卡片上批准。"
                    if free_project else
                    "项目已按模板生成可编辑的起步方案。请先检查课题、角色、分镜和预算；确认后我再调用工具制作。你也可以把镜头或角色拖进来，让我只改指定的部分。")
                    if zh_ui else
                    ("I created a simple editable starter plan from your brief (no template). Edit it directly, or click Re-plan with Video Agent for a richer storyboard, visuals and narration. Rendering visuals alone produces a silent video: narration or music still needs to be generated; paid TTS always waits for your approval."
                     if free_project else
                     "I seeded an editable starting plan from the template. Review the brief, cast, shots and budget first. Drag a shot or character in here when you want me to change only that part.")),
        "chips": [], "meta": {"kind": "welcome"},
    })
    _create_version_in(project, "Initial plan", "Project created from your brief (no template)" if free_project else "Project created from %s" % template.get("title", template_id), "initial")
    return project


def _selected_format(spec: dict[str, Any], region: str) -> dict[str, Any]:
    fmt = copy.deepcopy(DEFAULT_FORMAT)
    raw = spec.get("format_defaults") if isinstance(spec, dict) else None
    if isinstance(raw, dict):
        for k in ("width", "height", "fps"):
            if isinstance(raw.get(k), (int, float)):
                fmt[k] = int(raw[k])
    # Keep the target canvas explicit and conventional. Source tiers are conformed later.
    return fmt


def create_project(*, name: str = "", template_id: str | None = None,
                   brief: dict[str, Any] | None = None, region: str = "cn", lang: str = "en",
                   folder: str | None = None) -> dict[str, Any]:
    region = str(region or "cn").lower()
    if region not in mm.REGIONS:
        raise VideoStudioError("Unknown region. Choose US or CN.")
    tid = str(template_id or "").strip()
    free = tid.lower() in ("", "free", "blank", "none", "free-form")
    if free:
        zh = str(lang or "").lower().startswith("zh") or (not lang and region == "cn")
        template = _free_starter_template(brief or {}, zh)
        project = _new_project(name, "", brief or {}, region, lang, template_override=template)
    else:
        get_template(tid)  # validate before creating files
        project = _new_project(name, tid, brief or {}, region, lang)
    chosen = _validate_explicit_project_folder(folder) if folder else None
    with _TRASH_LOCK:
        if chosen is not None:
            if chosen.exists():
                if next(chosen.iterdir(), None) is not None:
                    raise VideoStudioError("That folder is not empty. For safety the project will not share a folder with other files. Choose an empty folder.", kind="conflict")
            else:
                chosen.mkdir(parents=True, exist_ok=True)
            mapping = _read_project_folders(); mapping[project["id"]] = str(chosen); _write_project_folders(mapping)
            project_dir = chosen
        else:
            project_dir = _project_dir(project["id"])
        (project_dir / "assets").mkdir(parents=True, exist_ok=True)
        (project_dir / "exports").mkdir(parents=True, exist_ok=True)
        with _lock_for("project:" + project["id"]):
            try:
                _write_project_unlocked(project)
            except Exception:
                if chosen is not None:
                    mapping = _read_project_folders(); mapping.pop(project["id"], None); _write_project_folders(mapping)
                    shutil.rmtree(project_dir / "assets", ignore_errors=True); shutil.rmtree(project_dir / "exports", ignore_errors=True)
                    try: (project_dir / "project.json").unlink(missing_ok=True)
                    except OSError: pass
                raise
    return _public_project(project)


def _project_summary(p: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": p["id"], "name": p.get("name"), "subject": p.get("subject"),
        "region": p.get("region"), "created_at": p.get("created_at"), "updated_at": p.get("updated_at"),
        "plan_status": p.get("plan_status", "draft"), "template_ref": p.get("template_ref"),
        "format": p.get("format"), "scene_count": len((p.get("plan") or {}).get("scenes") or []),
        "asset_count": len(p.get("assets") or []), "version_count": len(p.get("versions") or []),
        "pending_proposals": sum(1 for x in (p.get("proposals") or []) if x.get("status") == "pending"),
        "session_count": len((p.get("agent") or {}).get("sessions") or []),
        "topic": (p.get("brief") or {}).get("topic", ""),
        "quote": p.get("quote") or {},
        "folder": project_folder_info(p["id"]),
    }


def list_projects() -> list[dict[str, Any]]:
    items = []
    seen: set[str] = set()
    candidates: list[tuple[str, Path]] = []
    for child in projects_dir().iterdir():
        if child.is_dir() and re.match(r"^prj_[a-f0-9]{6,}$", child.name):
            candidates.append((child.name, child))
    for pid, path in _read_project_folders().items():
        candidates.append((pid, Path(path).expanduser()))
    for pid, child in candidates:
        if pid in seen:
            continue
        seen.add(pid)
        try:
            p = _read_project_unlocked(pid)
            items.append(_project_summary(p))
        except Exception:
            continue
    items.sort(key=lambda p: p.get("updated_at") or "", reverse=True)
    return items


def rename_project(project_id: str, name: str) -> dict[str, Any]:
    """Rename a project without touching its plan, media, chats or timeline."""
    new_name = _safe_name(name, "Untitled project")
    if len(new_name) > 140:
        raise VideoStudioError("Project names must be 140 characters or fewer.")
    def apply(project: dict[str, Any]) -> None:
        old_name = project.get("name") or ""
        if old_name == new_name:
            return
        project["name"] = new_name
        project["updated_at"] = _now()
        _create_version_in(project, "Renamed project", "Project name changed from “%s” to “%s”" % (old_name[:80], new_name[:80]), "meta")
    _mutate_project(project_id, apply)
    return get_project(project_id)


_TRASH_LOCK = threading.RLock()
TRASH_META_NAME = "trash_meta.json"


def trash_dir() -> Path:
    path = data_dir() / "trash"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _trash_entry_dir(trash_id: str) -> Path:
    tid = str(trash_id or "")
    if not re.fullmatch(r"(?:prj_[a-f0-9]{6,}(?:_[a-f0-9]{4,10})?|trp_[A-Za-z0-9_\-]{4,64})", tid):
        raise VideoStudioError("Trash entry not found.", kind="not_found", status=404)
    root = trash_dir().resolve()
    path = (root / tid).resolve()
    if path.parent != root:
        raise VideoStudioError("Trash entry not found.", kind="not_found", status=404)
    return path


def _dir_size(path: Path) -> int:
    total = 0
    try:
        for f in path.rglob("*"):
            if f.is_file():
                try:
                    total += f.stat().st_size
                except OSError:
                    pass
    except OSError:
        pass
    return total


def list_trash() -> list[dict[str, Any]]:
    """List projects in local Trash (available for restore or permanent removal)."""
    items: list[dict[str, Any]] = []
    with _TRASH_LOCK:
        root = trash_dir()
        for child in root.iterdir():
            if not child.is_dir():
                continue
            try:
                meta = _read_json(child / TRASH_META_NAME, {})
                project = _read_json(child / "project.json", {})
            except Exception:
                continue
            if not isinstance(meta, dict) or not isinstance(project, dict) or not project.get("id"):
                continue
            plan = project.get("plan") or {}
            items.append({
                "trash_id": child.name, "project_id": str(meta.get("project_id") or project.get("id")),
                "name": str(meta.get("name") or project.get("name") or "Untitled project"),
                "topic": str(meta.get("topic") or (project.get("brief") or {}).get("topic") or ""),
                "deleted_at": meta.get("deleted_at") or project.get("updated_at") or "",
                "scene_count": int(meta.get("scene_count") or len(plan.get("scenes") or [])),
                "asset_count": int(meta.get("asset_count") or len(project.get("assets") or [])),
                "duration_sec": float(meta.get("duration_sec") or plan.get("duration_sec") or 0),
                "plan_status": meta.get("plan_status") or project.get("plan_status") or "draft",
                "region": project.get("region") or "cn", "bytes": _dir_size(child),
            })
    items.sort(key=lambda x: x.get("deleted_at") or "", reverse=True)
    return items


def trash_project(project_id: str) -> dict[str, Any]:
    """Safely move a project folder to local Trash; it disappears from the library but can be restored."""
    with _TRASH_LOCK, _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        running = [j for j in project.get("jobs") or [] if j.get("status") in ("queued", "running")]
        if running:
            raise VideoStudioError("Wait for running generation jobs to finish before moving this project to Trash. No paid request was cancelled or charged by this check.")
        src = _project_dir(project_id).resolve()
        root = projects_dir().resolve()
        mapping = _read_project_folders()
        is_custom = project_id in mapping
        if (not is_custom and src.parent != root) or not src.is_dir() or not (src / "project.json").is_file():
            raise VideoStudioError("Project not found.", kind="not_found", status=404)
        dest = trash_dir() / project_id
        if dest.exists():
            dest = trash_dir() / (project_id + "_" + uuid.uuid4().hex[:6])
        meta = {
            "trash_id": dest.name, "project_id": project_id, "name": project.get("name") or project_id,
            "topic": (project.get("brief") or {}).get("topic") or "",
            "deleted_at": _now(), "scene_count": len((project.get("plan") or {}).get("scenes") or []),
            "asset_count": len(project.get("assets") or []),
            "duration_sec": float((project.get("plan") or {}).get("duration_sec") or 0),
            "plan_status": project.get("plan_status") or "draft",
            "original_dir": str(src), "was_custom": is_custom,
            "note": "Moved to local Trash. Restore from Video Studio to recover all media, versions, chats and cards.",
        }
        shutil.move(str(src), str(dest))
        _write_json(dest / TRASH_META_NAME, meta)
        mapping.pop(project_id, None)
        _write_project_folders(mapping)
        return {**meta, "bytes": _dir_size(dest)}


def restore_trash_entry(trash_id: str) -> dict[str, Any]:
    """Restore a Trash entry to the active project library (all files, versions, chats and cards)."""
    with _TRASH_LOCK:
        src = _trash_entry_dir(trash_id)
        if not src.is_dir():
            raise VideoStudioError("Trash entry not found.", kind="not_found", status=404)
        try:
            meta = _read_json(src / TRASH_META_NAME, {})
            project = _read_json(src / "project.json", {})
        except Exception:
            raise VideoStudioError("This Trash entry is unreadable.", kind="storage")
        if not isinstance(project, dict) or not project.get("id"):
            raise VideoStudioError("This Trash entry has no project document.", kind="storage")
        pid = str(project.get("id"))
        if pid in _read_project_folders() or _project_dir(pid).exists():
            raise VideoStudioError("A project with the same id already exists in the library. Rename or remove one before restoring.", kind="conflict")
        default_target = _default_project_dir(pid).resolve()
        target = default_target
        restore_custom = False
        original = str(meta.get("original_dir") or "").strip()
        if meta.get("was_custom") and original:
            try:
                candidate = Path(original).expanduser().resolve()
                # Original folder is available when missing or empty; never overwrite unrelated files.
                if candidate != default_target and not any(_same_path(parent, data_dir().resolve()) for parent in [candidate] + list(candidate.parents)):
                    if candidate.exists():
                        if candidate.is_dir() and next(candidate.iterdir(), None) is None:
                            candidate.rmdir(); target = candidate; restore_custom = True
                    else:
                        candidate.parent.mkdir(parents=True, exist_ok=True); target = candidate; restore_custom = True
            except Exception:
                target = default_target; restore_custom = False
        if target.exists():
            raise VideoStudioError("A project with the same id already exists in the library. Rename or remove one before restoring.", kind="conflict")
        project["updated_at"] = _now()
        _ensure_agent_state(project)
        _write_json(src / "project.json", project)
        shutil.move(str(src), str(target))
        mapping = _read_project_folders()
        if restore_custom:
            mapping[pid] = str(target)
        else:
            mapping.pop(pid, None)
        _write_project_folders(mapping)
        try:
            (target / TRASH_META_NAME).unlink()
        except OSError:
            pass
        return get_project(pid)


def delete_trash_entry(trash_id: str) -> None:
    with _TRASH_LOCK:
        dest = _trash_entry_dir(trash_id)
        if not dest.is_dir():
            raise VideoStudioError("Trash entry not found.", kind="not_found", status=404)
        if not (dest / TRASH_META_NAME).is_file():
            raise VideoStudioError("Refusing to permanently delete an unrecognised folder in Trash.", kind="security")
        shutil.rmtree(dest)


def empty_trash() -> int:
    removed = 0
    with _TRASH_LOCK:
        for child in list(trash_dir().iterdir()):
            if child.is_dir() and (child / TRASH_META_NAME).is_file():
                shutil.rmtree(child)
                removed += 1
    return removed


def _ensure_job_threads(project: dict[str, Any]) -> None:
    """Resume safe poll-only jobs after a page refresh / server restart.

    We never re-submit a billable POST. A non-video job left in "running" without a
    persisted provider task is marked failed instead of risking a double charge.
    """
    failures: list[tuple[str, str]] = []
    for job in project.get("jobs") or []:
        status = str(job.get("status") or "")
        if status not in ("queued", "running"):
            continue
        key = project["id"] + ":" + job["id"]
        with _RUNNING_JOBS_LOCK:
            alive_in_this_process = key in _RUNNING_JOBS
        if alive_in_this_process:
            continue
        if job.get("kind") in ("html", "batch_html"):
            fn = _run_html_batch_job if job.get("kind") == "batch_html" else _run_html_job
            _spawn_job_thread(project["id"], job["id"], fn, resume=True)
        elif job.get("kind") in ("manim", "batch_manim"):
            fn = _run_manim_batch_job if job.get("kind") == "batch_manim" else _run_manim_job
            _spawn_job_thread(project["id"], job["id"], fn, resume=True)
        elif job.get("kind") in ("batch_keyframes", "batch_video_preview", "batch_video_upgrade"):
            fn = _run_batch_keyframes_job if job.get("kind") == "batch_keyframes" else _run_batch_video_job
            _spawn_job_thread(project["id"], job["id"], fn, resume=True)
        elif job.get("kind") in ("video", "rerun") and job.get("task_id"):
            _spawn_job_thread(project["id"], job["id"], _run_video_job, resume=True)
        elif job.get("kind") in ("video", "rerun"):
            failures.append((job["id"], "The worker restarted before a MiniMax task id was saved. It was not retried automatically to avoid a duplicate charge; check the provider console before submitting a new request."))
        else:
            # TTS / image / clone / music are synchronous billable calls. Retrying after
            # a crash could charge twice, so fail visibly and let the user decide.
            failures.append((job["id"], "The local worker restarted during this request. It was not retried automatically to avoid a duplicate charge; check the provider console before trying again."))
    for job_id, message in failures:
        _fail_job(project["id"], job_id, message)


def get_project(project_id: str, *, touch_jobs: bool = True) -> dict[str, Any]:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
    if touch_jobs:
        try:
            _ensure_job_threads(project)
        except Exception:
            pass
    return _public_project(project)


def _production_signature(project: dict[str, Any]) -> str:
    import hashlib
    plan = project.get("plan") or {}
    brief = project.get("brief") or {}
    cast = [{"id": c.get("id"), "name": c.get("name"), "role": c.get("role"), "description": c.get("description")}
            for c in plan.get("cast") or [] if isinstance(c, dict)]
    payload = {"final_prompt": str(brief.get("prompt") or "").strip(),
               "title": str(project.get("name") or plan.get("title") or ""),
               "cast": cast, "subtitle_plan": plan.get("subtitle_plan") or {}}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:32]


def production_review(project: dict[str, Any]) -> dict[str, Any]:
    """Final Prompt + character cast confirmation shown before production actions (side panel gate)."""
    plan = project.get("plan") or {}
    brief = project.get("brief") or {}
    sig = _production_signature(project)
    conf = project.get("production_confirmation") if isinstance(project.get("production_confirmation"), dict) else {}
    confirmed = bool(conf.get("prompt_hash") and conf.get("prompt_hash") == sig)
    return {"confirmed": confirmed, "stale": bool(conf.get("prompt_hash") and not confirmed),
            "confirmed_at": conf.get("confirmed_at") if confirmed else None,
            "final_prompt": str(brief.get("prompt") or ""),
            "title": str(project.get("name") or plan.get("title") or ""),
            "cast": [{"id": c.get("id"), "name": c.get("name"), "role": c.get("role"), "description": str(c.get("description") or "")[:500]}
                     for c in plan.get("cast") or [] if isinstance(c, dict)],
            "signature": sig}


def confirm_production_prompt(project_id: str) -> dict[str, Any]:
    """User explicitly confirms the current final Prompt + cast before lookbook/paid production actions."""
    def apply(project: dict[str, Any]) -> None:
        project["production_confirmation"] = {"confirmed_at": _now(), "prompt_hash": _production_signature(project)}
        project["updated_at"] = _now()
    _mutate_project(project_id, apply)
    return get_project(project_id)


def _public_project(project: dict[str, Any]) -> dict[str, Any]:
    p = copy.deepcopy(project)
    p["production_review"] = production_review(project)
    p["quote"] = _project_quote(project)
    for asset in p.get("assets") or []:
        asset["url"] = "/api/video/asset/%s/%s" % (project["id"], asset["id"])
    p["pending_proposals"] = sum(1 for x in p.get("proposals") or [] if x.get("status") == "pending")
    p["running_jobs"] = sum(1 for x in p.get("jobs") or [] if x.get("status") in ("queued", "running"))
    p["asset_usage"] = {a["id"]: asset_usage(project, a["id"]) for a in project.get("assets") or []}
    try:
        p["folder"] = project_folder_info(project["id"])
    except Exception:
        p["folder"] = {"path": str(_project_dir(project["id"])), "custom": False, "default_path": str(_default_project_dir(project["id"]))}
    return p


def _create_version_in(project: dict[str, Any], label: str, summary: str = "", kind: str = "edit") -> dict[str, Any]:
    now = _now()
    if kind not in ("undo",):
        project.pop("_redo", None)
    versions = project.setdefault("versions", [])
    # If this state exactly matches the active snapshot (e.g. plan approval only touched
    # metadata), update that version's label instead of creating a duplicate.
    snapshot = _snapshot(project)
    active = next((v for v in versions if v.get("id") == project.get("active_version_id")), None)
    if active and _snapshot_matches(active.get("snapshot"), snapshot) and kind == "meta":
        active["label"] = label or active.get("label", "")
        active["summary"] = summary or active.get("summary", "")
        project["timeline"]["version"] = int(active.get("number", len(versions)))
        return active
    version = {
        "id": _uid("ver_", 10), "number": len(versions) + 1, "label": _safe_name(label, "Version"),
        "summary": str(summary or "")[:500], "kind": kind, "created_at": now,
        "snapshot": snapshot,
    }
    versions.append(version)
    # Keep history bounded but generous; snapshots share immutable media files by asset id.
    if len(versions) > 200:
        for old in versions[:-200]:
            if old.get("id") == project.get("active_version_id"):
                continue
        versions[:] = versions[-200:]
        for i, v in enumerate(versions, 1):
            v["number"] = i
    project["active_version_id"] = version["id"]
    project["timeline"]["version"] = version["number"]
    return version


def _snapshot(project: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": project.get("name"), "region": project.get("region"),
        "brief": copy.deepcopy(project.get("brief") or {}),
        "format": copy.deepcopy(project.get("format") or {}),
        "settings": copy.deepcopy(project.get("settings") or {}),
        "plan": copy.deepcopy(project.get("plan") or {}),
        "plan_status": project.get("plan_status", "draft"),
        "timeline": copy.deepcopy(project.get("timeline") or {}),
        "subtitles": copy.deepcopy(project.get("subtitles") or {}),
        "layout": copy.deepcopy(project.get("layout") or {}),
        "mix": copy.deepcopy(project.get("mix") or {}),
    }


def _snapshot_matches(a: Any, b: Any) -> bool:
    return json.dumps(a, sort_keys=True, ensure_ascii=False) == json.dumps(b, sort_keys=True, ensure_ascii=False)


def _restore_snapshot(project: dict[str, Any], snapshot: dict[str, Any]) -> None:
    for key in ("brief", "format", "settings", "plan", "timeline", "subtitles", "layout", "mix"):
        if key in snapshot:
            project[key] = copy.deepcopy(snapshot[key])
    project["plan_status"] = snapshot.get("plan_status", "draft")
    project["name"] = snapshot.get("name") or project.get("name")
    project["region"] = snapshot.get("region") or project.get("region", "cn")


def _snapshot_diff(old: dict[str, Any], new: dict[str, Any]) -> list[str]:
    diffs: list[str] = []
    if old.get("plan", {}).get("title") != new.get("plan", {}).get("title"):
        diffs.append("Project plan title")
    if old.get("brief") != new.get("brief"):
        diffs.append("Brief")
    if old.get("format") != new.get("format"):
        diffs.append("Format lock")
    if old.get("settings") != new.get("settings"):
        diffs.append("Generation settings")
    ot, nt = old.get("timeline") or {}, new.get("timeline") or {}
    old_clips = {c["id"]: c for t in ot.get("tracks") or [] for c in t.get("clips") or []}
    new_clips = {c["id"]: c for t in nt.get("tracks") or [] for c in t.get("clips") or []}
    added = len(set(new_clips) - set(old_clips)); removed = len(set(old_clips) - set(new_clips))
    changed = sum(1 for k in new_clips.keys() & old_clips.keys() if new_clips[k] != old_clips[k])
    if added or removed or changed:
        bits = []
        if added: bits.append("%d added" % added)
        if removed: bits.append("%d removed" % removed)
        if changed: bits.append("%d changed" % changed)
        diffs.append("Timeline: " + ", ".join(bits))
    if old.get("plan", {}).get("scenes") != new.get("plan", {}).get("scenes"):
        diffs.append("Plan / storyboard")
    return diffs or ["No visible changes"]


def restore_version(project_id: str, version_id: str) -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        target = next((v for v in project.get("versions") or [] if v.get("id") == version_id), None)
        if not target:
            raise VideoStudioError("Version not found.", kind="not_found", status=404)
        if target.get("id") == project.get("active_version_id"):
            raise VideoStudioError("That version is already active.")
        current = next((v for v in project.get("versions") or [] if v.get("id") == project.get("active_version_id")), {})
        diffs = _snapshot_diff(current.get("snapshot") or {}, target.get("snapshot") or {})
        _restore_snapshot(project, target.get("snapshot") or {})
        # Preserve the pending-proposal queue; invalidate stale proposals tied to changed state.
        for proposal in project.get("proposals") or []:
            if proposal.get("status") == "pending":
                proposal["status"] = "stale"
                proposal["result"] = {"message": "Project restored to another version before this proposal was approved."}
        _create_version_in(project, "Restored v%d" % int(target.get("number", 0)),
                           "Restored from %s · %s" % (version_id, "; ".join(diffs)), "restore")
        _append_chat_in(project, "assistant",
                        "已恢复到版本 v%d。后续版本仍保留在历史中，可随时切回。已花费的 API 费用不会因恢复而退还。" % int(target.get("number", 0)),
                        {"kind": "restore"})
    _mutate_project(project_id, apply)
    return get_project(project_id)


def undo_last(project_id: str) -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        versions = project.get("versions") or []
        idx = next((i for i, v in enumerate(versions) if v.get("id") == project.get("active_version_id")), -1)
        if idx <= 0:
            raise VideoStudioError("Nothing to undo.")
        target = versions[idx - 1]
        project["_redo"] = {"version_id": project.get("active_version_id"), "number": int((versions[idx] or {}).get("number") or 0)}
        _restore_snapshot(project, target.get("snapshot") or {})
        for proposal in project.get("proposals") or []:
            if proposal.get("status") == "pending":
                proposal["status"] = "stale"
        _create_version_in(project, "Undo → v%d" % int(target.get("number", 0)),
                           "Reverted the last project change", "undo")
        _append_chat_in(project, "assistant", "已撤销上一步，恢复到 v%d。" % int(target.get("number", 0)),
                        {"kind": "undo"})
    _mutate_project(project_id, apply)
    return get_project(project_id)


def redo_last(project_id: str) -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        redo = project.get("_redo") if isinstance(project.get("_redo"), dict) else {}
        target = next((v for v in project.get("versions") or [] if v.get("id") == redo.get("version_id")), None)
        if not target:
            raise VideoStudioError("Nothing to redo.")
        _restore_snapshot(project, target.get("snapshot") or {})
        project.pop("_redo", None)
        _create_version_in(project, "Redo → v%d" % int(target.get("number", 0)), "Reapplied the undone project change", "redo")
        _append_chat_in(project, "assistant", "已重做上一步，恢复到 v%d。" % int(target.get("number", 0)), {"kind": "redo"})
    _mutate_project(project_id, apply)
    return get_project(project_id)


# ---------------------------------------------------------------------------
# Project metadata, plan editing and budget quotes
# ---------------------------------------------------------------------------

def update_project_meta(project_id: str, fields: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(fields, dict):
        raise VideoStudioError("Expected an object.")
    allowed = {"name", "brief", "settings", "region", "auto_produce"}
    fields = {k: v for k, v in fields.items() if k in allowed}
    if not fields:
        raise VideoStudioError("Nothing to update.")

    def apply(project: dict[str, Any]) -> None:
        if "region" in fields:
            new_region = str(fields["region"] or "").lower()
            if new_region not in mm.REGIONS:
                raise VideoStudioError("Unknown region.")
            if new_region != project.get("region"):
                if any(j.get("status") in ("queued", "running") for j in project.get("jobs") or []):
                    raise VideoStudioError("Wait for running generation jobs to finish before changing region.")
                project["region"] = new_region
                pending = [p for p in project.get("proposals") or [] if p.get("status") == "pending"]
                for prop in pending:
                    prop["status"] = "stale"
                    prop["result"] = {"message": "Region changed. Recreate this proposal for the new account."}
                settings = project.setdefault("settings", {})
                caps = mm.get_capabilities(new_region)
                if settings.get("video_model") not in caps["video"]:
                    defaults = _selected_settings(new_region)
                    settings.update({k: defaults[k] for k in ("video_model", "video_resolution", "preview_model", "preview_resolution")})
                _append_chat_in(project, "assistant",
                                "项目已切换为 %s。后续计费与生成将使用这个地区的密钥；已有素材保留原来的地区标记。" % mm.REGIONS[new_region]["label"],
                                {"kind": "region"})
        if "name" in fields:
            project["name"] = _safe_name(fields["name"], project.get("name") or "Untitled project")
        if "auto_produce" in fields:
            project["auto_produce"] = bool(fields["auto_produce"])
        if "brief" in fields and isinstance(fields["brief"], dict):
            brief = project.setdefault("brief", {})
            for key, value in fields["brief"].items():
                if key in ("topic", "grade", "language", "objectives", "style", "must_include", "source_notes"):
                    brief[key] = value
                elif key == "duration_sec":
                    try:
                        brief[key] = max(4.0, min(600.0, float(value)))
                    except Exception:
                        raise VideoStudioError("Duration must be a number between 4 and 600 seconds.")
        if "settings" in fields and isinstance(fields["settings"], dict):
            settings = project.setdefault("settings", {})
            for key in ("video_model", "video_resolution", "preview_model", "preview_resolution",
                        "tts_model", "image_model", "image_area", "prompt_expansion", "preview_language"):
                if key in fields["settings"]:
                    settings[key] = fields["settings"][key]
        # Validate settings against region capabilities.
        caps = mm.get_capabilities(project["region"])
        settings = project.get("settings") or {}
        vm = settings.get("video_model")
        if vm not in caps["video"]:
            raise VideoStudioError("%s is not available in this region." % vm)
        if settings.get("video_resolution") not in caps["video"][vm]["resolutions"]:
            settings["video_resolution"] = next(iter(caps["video"][vm]["resolutions"]))
        if settings.get("tts_model") not in caps["speech"]:
            raise VideoStudioError("Unsupported TTS model.")
        if settings.get("image_model") not in caps["image"]:
            raise VideoStudioError("Unsupported image model.")
        _create_version_in(project, "Updated project settings", "Project metadata / settings changed", "meta")

    _mutate_project(project_id, apply)
    result = get_project(project_id)
    if fields.get("auto_produce"):
        try:
            result = auto_advance_project(project_id)
        except Exception:
            result = get_project(project_id)
    return result


AGENT_DEFAULT_TITLE = "New chat"
AGENT_MAX_SESSIONS = 20
AGENT_MAX_MESSAGES = 240
AGENT_MAX_RUNS = 120
AGENT_MAX_RESTORE_POINTS = 20
AGENT_MAX_STEPS = 60


def _agent_title_from_message(text: Any) -> str:
    clean = re.sub(r"[#*`>_~]+", "", str(text or ""))
    clean = re.sub(r"\s+", " ", clean).strip()
    if not clean:
        return ""
    return clean[:42] + ("…" if len(clean) > 42 else "")


def _blank_agent_session(title: str = AGENT_DEFAULT_TITLE, messages: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    now = _now()
    return {"id": _uid("agt_", 10), "title": _safe_name(title, AGENT_DEFAULT_TITLE)[:80] or AGENT_DEFAULT_TITLE,
            "created_at": now, "updated_at": now, "pinned": False,
            "messages": messages or [], "runs": [], "restore_points": []}


def _normalise_agent_message(raw: Any) -> dict[str, Any] | None:
    if not isinstance(raw, dict):
        return None
    raw.setdefault("id", _uid("msg_"))
    raw["role"] = str(raw.get("role") or "assistant")
    raw["content"] = str(raw.get("content") or "")[:20000]
    raw.setdefault("created_at", _now())
    if not isinstance(raw.get("chips"), list):
        raw["chips"] = []
    raw["meta"] = copy.deepcopy(raw.get("meta") or {}) if isinstance(raw.get("meta"), dict) else {}
    return raw


def _ensure_agent_state(project: dict[str, Any]) -> dict[str, Any]:
    """Return the project-owned multi-session agent state, migrating legacy ``chat`` once.

    ``project["chat"]`` remains an alias of the active session's messages so older
    code paths, exports and API consumers keep working unchanged.
    """
    agent = project.get("agent") if isinstance(project.get("agent"), dict) else {}
    raw_sessions = agent.get("sessions") if isinstance(agent.get("sessions"), list) else []
    sessions: list[dict[str, Any]] = []
    seen: set[str] = set()
    for raw in raw_sessions:
        if not isinstance(raw, dict):
            continue
        sid = str(raw.get("id") or _uid("agt_", 10))
        if sid in seen:
            continue
        seen.add(sid)
        msgs = [m for m in (_normalise_agent_message(x) for x in (raw.get("messages") or [])) if m is not None]
        if len(msgs) > AGENT_MAX_MESSAGES:
            msgs = msgs[-AGENT_MAX_MESSAGES:]
        runs = [r for r in (raw.get("runs") or []) if isinstance(r, dict)]
        if len(runs) > AGENT_MAX_RUNS:
            runs = runs[-AGENT_MAX_RUNS:]
        points = [r for r in (raw.get("restore_points") or []) if isinstance(r, dict)]
        if len(points) > AGENT_MAX_RESTORE_POINTS:
            points = points[-AGENT_MAX_RESTORE_POINTS:]
        now = _now()
        sessions.append({
            "id": sid, "title": _safe_name(raw.get("title"), AGENT_DEFAULT_TITLE)[:80] or AGENT_DEFAULT_TITLE,
            "created_at": raw.get("created_at") or now, "updated_at": raw.get("updated_at") or raw.get("created_at") or now,
            "pinned": bool(raw.get("pinned")), "messages": msgs, "runs": runs, "restore_points": points,
        })
    if not sessions:
        legacy = [m for m in (_normalise_agent_message(x) for x in (project.get("chat") or [])) if m is not None]
        first_user = next((m.get("content") for m in legacy if m.get("role") == "user" and str(m.get("content") or "").strip()), "")
        title = _agent_title_from_message(first_user) or "Project chat"
        sessions = [_blank_agent_session(title, legacy[-AGENT_MAX_MESSAGES:])]
    sessions.sort(key=lambda s: (bool(s.get("pinned")), str(s.get("updated_at") or "")), reverse=True)
    active_id = str(agent.get("active_session_id") or "")
    if not any(s["id"] == active_id for s in sessions):
        active_id = sessions[0]["id"]
    if len(sessions) > AGENT_MAX_SESSIONS:
        active = next((s for s in sessions if s["id"] == active_id), sessions[0])
        sessions = [s for s in sessions if s["id"] != active_id][:AGENT_MAX_SESSIONS - 1] + [active]
        sessions.sort(key=lambda s: (bool(s.get("pinned")), str(s.get("updated_at") or "")), reverse=True)
    agent["active_session_id"] = active_id
    agent["sessions"] = sessions
    project["agent"] = agent
    active = next(s for s in sessions if s["id"] == active_id)
    project["chat"] = active["messages"]
    return agent


def _agent_active_session(project: dict[str, Any]) -> dict[str, Any]:
    agent = _ensure_agent_state(project)
    return next(s for s in agent["sessions"] if s["id"] == agent["active_session_id"])


def _agent_session_by_id(project: dict[str, Any], session_id: Any) -> dict[str, Any]:
    agent = _ensure_agent_state(project)
    sid = str(session_id or "")
    for session in agent["sessions"]:
        if session["id"] == sid:
            return session
    raise VideoStudioError("Agent chat session not found.", kind="not_found", status=404)


def _agent_find_run(project: dict[str, Any], run_id: Any) -> tuple[dict[str, Any], dict[str, Any]]:
    rid = str(run_id or "")
    for session in _ensure_agent_state(project)["sessions"]:
        for run in session.get("runs") or []:
            if run.get("id") == rid:
                return session, run
    raise VideoStudioError("Agent run not found.", kind="not_found", status=404)


def _agent_elapsed_ms(started_at: Any) -> int:
    try:
        start = datetime.fromisoformat(str(started_at))
        if start.tzinfo is None:
            start = start.replace(tzinfo=timezone.utc)
        return max(0, int((datetime.now(timezone.utc) - start).total_seconds() * 1000))
    except Exception:
        return 0


def _append_chat_in(project: dict[str, Any], role: str, content: str,
                    meta: dict[str, Any] | None = None, chips: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    session = _agent_active_session(project)
    message = {
        "id": _uid("msg_"), "role": role, "created_at": _now(), "content": str(content or "")[:20000],
        "chips": copy.deepcopy(chips or []), "meta": copy.deepcopy(meta or {}),
    }
    session["messages"].append(message)
    if len(session["messages"]) > AGENT_MAX_MESSAGES:
        session["messages"] = session["messages"][-AGENT_MAX_MESSAGES:]
    session["updated_at"] = message["created_at"]
    project["chat"] = session["messages"]
    return message


def _agent_begin_turn_in(project: dict[str, Any], session: dict[str, Any], message: str,
                         chips: list[dict[str, Any]] | None, *, trigger: str = "chat",
                         edited_from: str | None = None, model: str | None = None) -> dict[str, Any]:
    """Persist a new user prompt + running run inside a project already under lock."""
    now = _now()
    run_id = _uid("run_", 12)
    msg_id = _uid("msg_", 12)
    history = copy.deepcopy(session.get("messages") or [])
    state_before = copy.deepcopy(_snapshot(project))
    proposal_ids_before = [str(p.get("id")) for p in project.get("proposals") or [] if p.get("id")]
    had_user = any(m.get("role") == "user" for m in history)
    if not had_user or str(session.get("title") or "").strip().lower() in ("", "new chat", "新对话", "project chat"):
        session["title"] = _agent_title_from_message(message) or session.get("title") or AGENT_DEFAULT_TITLE
    user_meta: dict[str, Any] = {"chips": copy.deepcopy(chips or []), "run_id": run_id}
    if edited_from:
        user_meta["edited_from"] = edited_from
        user_meta["kind"] = "prompt_edit"
    user_message = {"id": msg_id, "role": "user", "created_at": now, "content": message,
                    "chips": copy.deepcopy(chips or []), "meta": user_meta}
    session["messages"].append(user_message)
    if len(session["messages"]) > AGENT_MAX_MESSAGES:
        session["messages"] = session["messages"][-AGENT_MAX_MESSAGES:]
    run = {
        "id": run_id, "user_message_id": msg_id, "session_id": session["id"], "trigger": trigger,
        "status": "running", "model": str(model or "DeepSeek"), "started_at": now, "updated_at": now,
        "finished_at": None, "duration_ms": None, "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reasoning_tokens": 0},
        "steps": [], "state_before": state_before, "proposal_ids_before": proposal_ids_before,
        "error": None, "assistant_message_id": None, "summary": "",
    }
    session.setdefault("runs", []).append(run)
    if len(session["runs"]) > AGENT_MAX_RUNS:
        session["runs"] = session["runs"][-AGENT_MAX_RUNS:]
    session["updated_at"] = now
    project["chat"] = session["messages"]
    return {"run_id": run_id, "session_id": session["id"], "message_id": msg_id, "history": history}


def agent_begin_turn(project_id: str, message: str, chips: list[dict[str, Any]] | None = None, *,
                     session_id: str | None = None, trigger: str = "chat", model: str | None = None,
                     edited_from: str | None = None) -> dict[str, Any]:
    message = str(message or "").strip()
    if not message:
        raise VideoStudioError("Write a message for the Video Agent first.")
    if len(message) > 12000:
        raise VideoStudioError("That message is too long. Keep it under 12,000 characters.")
    chips = [c for c in (chips or []) if isinstance(c, dict)][:20]
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        agent = _ensure_agent_state(project)
        session = _agent_session_by_id(project, session_id) if session_id else _agent_active_session(project)
        agent["active_session_id"] = session["id"]
        turn = _agent_begin_turn_in(project, session, message, chips, trigger=trigger,
                                    edited_from=edited_from, model=model)
        _write_project_unlocked(project)
        return turn


def agent_new_session(project_id: str, title: str = "") -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        agent = _ensure_agent_state(project)
        active = _agent_active_session(project)
        if not active.get("messages") and not active.get("runs") and not active.get("restore_points") and not title:
            return
        session = _blank_agent_session(_safe_name(title, AGENT_DEFAULT_TITLE) or AGENT_DEFAULT_TITLE)
        agent["sessions"].insert(0, session)
        agent["active_session_id"] = session["id"]
        if len(agent["sessions"]) > AGENT_MAX_SESSIONS:
            active_id = session["id"]
            agent["sessions"] = [session] + [s for s in agent["sessions"] if s["id"] != active_id][:AGENT_MAX_SESSIONS - 1]
        project["chat"] = session["messages"]
    _mutate_project(project_id, apply)
    return get_project(project_id)


def agent_select_session(project_id: str, session_id: str) -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        agent = _ensure_agent_state(project)
        session = _agent_session_by_id(project, session_id)
        agent["active_session_id"] = session["id"]
        session["updated_at"] = _now()
        project["chat"] = session["messages"]
        agent["sessions"].sort(key=lambda s: (bool(s.get("pinned")), str(s.get("updated_at") or "")), reverse=True)
    _mutate_project(project_id, apply)
    return get_project(project_id)


def agent_rename_session(project_id: str, session_id: str, title: str) -> dict[str, Any]:
    title = re.sub(r"\s+", " ", str(title or "")).strip()[:80]
    if not title:
        raise VideoStudioError("Give the chat a title first.")

    def apply(project: dict[str, Any]) -> None:
        session = _agent_session_by_id(project, session_id)
        session["title"] = _safe_name(title, AGENT_DEFAULT_TITLE)[:80]
        session["updated_at"] = _now()
        _ensure_agent_state(project)
    _mutate_project(project_id, apply)
    return get_project(project_id)


def agent_delete_session(project_id: str, session_id: str) -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        agent = _ensure_agent_state(project)
        session = _agent_session_by_id(project, session_id)
        if any(str(r.get("status") or "") == "running" for r in session.get("runs") or []):
            raise VideoStudioError("This chat has a running agent turn. Wait for it to finish before deleting it.")
        agent["sessions"] = [s for s in agent["sessions"] if s["id"] != session["id"]]
        if not agent["sessions"]:
            fresh = _blank_agent_session()
            agent["sessions"] = [fresh]
            agent["active_session_id"] = fresh["id"]
        elif agent.get("active_session_id") == session["id"]:
            agent["active_session_id"] = agent["sessions"][0]["id"]
        project["chat"] = _agent_active_session(project)["messages"]
    _mutate_project(project_id, apply)
    return get_project(project_id)


def agent_add_run_step(project_id: str, run_id: str, step: dict[str, Any]) -> dict[str, Any]:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        session, run = _agent_find_run(project, run_id)
        item = copy.deepcopy(step)
        item.setdefault("id", _uid("stp_", 10))
        item.setdefault("started_at", _now())
        item.setdefault("status", "running")
        run.setdefault("steps", []).append(item)
        if len(run["steps"]) > AGENT_MAX_STEPS:
            run["steps"] = run["steps"][-AGENT_MAX_STEPS:]
        now = _now()
        run["updated_at"] = now
        session["updated_at"] = now
        _write_project_unlocked(project)
        return copy.deepcopy(item)


def agent_update_run_step(project_id: str, run_id: str, step_id: str, patch: dict[str, Any]) -> None:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        session, run = _agent_find_run(project, run_id)
        item = next((s for s in run.get("steps") or [] if str(s.get("id")) == str(step_id)), None)
        if item is None:
            return
        item.update(copy.deepcopy(patch or {}))
        item["updated_at"] = _now()
        run["updated_at"] = item["updated_at"]
        session["updated_at"] = item["updated_at"]
        _write_project_unlocked(project)


def agent_add_run_usage(project_id: str, run_id: str, delta: dict[str, Any]) -> None:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        session, run = _agent_find_run(project, run_id)
        usage = run.setdefault("usage", {})
        for key in ("prompt_tokens", "completion_tokens", "total_tokens", "reasoning_tokens"):
            try:
                usage[key] = int(usage.get(key) or 0) + int(delta.get(key) or 0)
            except Exception:
                pass
        run["updated_at"] = _now()
        session["updated_at"] = run["updated_at"]
        _write_project_unlocked(project)


def agent_finish_turn(project_id: str, run_id: str, *, content: str = "", meta: dict[str, Any] | None = None,
                      status: str = "completed", error: str | None = None) -> dict[str, Any] | None:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        session, run = _agent_find_run(project, run_id)
        now = _now()
        run["status"] = status
        run["error"] = str(error)[:1000] if error else None
        run["finished_at"] = now
        run["updated_at"] = now
        run["duration_ms"] = _agent_elapsed_ms(run.get("started_at"))
        message = None
        if content:
            merged = {**(meta or {}), "run_id": run_id}
            message = _append_chat_in(project, "assistant", content, merged)
            run["assistant_message_id"] = message["id"]
            run["summary"] = re.sub(r"\s+", " ", str(content))[:500]
        session["updated_at"] = now
        _write_project_unlocked(project)
        return copy.deepcopy(message) if message else None


def agent_fail_turn(project_id: str, run_id: str, error_message: str, visible_text: str | None = None) -> None:
    agent_finish_turn(project_id, run_id, content=visible_text or "视频智能体没能完成这次回复：%s" % str(error_message)[:700],
                      meta={"kind": "director_error"}, status="failed", error=error_message)


def agent_log_plan_run(project_id: str, *, summary: str, usage: dict[str, Any] | None = None,
                       duration_ms: int = 0, attempts: int = 1, model: str = "DeepSeek") -> None:
    def apply(project: dict[str, Any]) -> None:
        agent = _ensure_agent_state(project)
        session = _agent_active_session(project)
        now = _now()
        run = {
            "id": _uid("run_", 12), "user_message_id": None, "session_id": session["id"], "trigger": "plan",
            "status": "completed", "model": str(model), "started_at": _iso_before(now, duration_ms),
            "updated_at": now, "finished_at": now, "duration_ms": max(0, int(duration_ms)),
            "usage": {"prompt_tokens": 0, "completion_tokens": 0, "total_tokens": 0, "reasoning_tokens": 0, **{
                k: int((usage or {}).get(k) or 0) for k in ("prompt_tokens", "completion_tokens", "total_tokens", "reasoning_tokens")}},
            "steps": [{"id": _uid("stp_", 10), "type": "plan", "name": "plan", "title": "Draft production plan",
                       "status": "completed", "started_at": _iso_before(now, duration_ms), "finished_at": now,
                       "elapsed_ms": max(0, int(duration_ms)), "summary": ("%d attempt(s) · %s" % (max(1, attempts), summary))[:500]}],
            "error": None, "assistant_message_id": None, "summary": str(summary)[:500],
        }
        session.setdefault("runs", []).append(run)
        if len(session["runs"]) > AGENT_MAX_RUNS:
            session["runs"] = session["runs"][-AGENT_MAX_RUNS:]
        session["updated_at"] = now
    _mutate_project(project_id, apply)


def _iso_before(now_iso: str, duration_ms: int) -> str:
    try:
        dt = datetime.fromisoformat(now_iso) - timedelta(milliseconds=max(0, int(duration_ms)))
        return dt.isoformat(timespec="seconds")
    except Exception:
        return now_iso


def agent_rewind_begin(project_id: str, message_id: str, new_message: str, chips: list[dict[str, Any]] | None = None, *,
                       session_id: str | None = None, model: str | None = None) -> dict[str, Any]:
    """Rewind plan/timeline + chat to before ``message_id``, archive a restore point, and start a new run."""
    new_message = str(new_message or "").strip()
    if not new_message:
        raise VideoStudioError("Write the edited prompt first.")
    if len(new_message) > 12000:
        raise VideoStudioError("That message is too long. Keep it under 12,000 characters.")
    chips = [c for c in (chips or []) if isinstance(c, dict)][:20]
    result: dict[str, Any] = {}
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        agent = _ensure_agent_state(project)
        session = _agent_session_by_id(project, session_id) if session_id else _agent_active_session(project)
        messages = session.get("messages") or []
        idx = next((i for i, m in enumerate(messages) if m.get("id") == str(message_id)), -1)
        if idx < 0:
            raise VideoStudioError("That previous prompt was not found in this chat.", kind="not_found", status=404)
        target = messages[idx]
        if target.get("role") != "user":
            raise VideoStudioError("Only previous user prompts can be edited and rerun.")
        run = next((r for r in session.get("runs") or [] if r.get("user_message_id") == message_id), None)
        if not run or not isinstance(run.get("state_before"), dict):
            raise VideoStudioError("This earlier prompt has no safe restore point (it predates agent branching). Start a new chat to edit prompts.", kind="rewind_unavailable")
        if any(j.get("status") in ("queued", "running") for j in project.get("jobs") or []):
            raise VideoStudioError("Wait for running generation jobs to finish before rewinding a prompt. This avoids a completed paid job changing the restored project.")
        now = _now()
        point = {
            "id": _uid("rsp_", 10), "created_at": now, "label": "Before prompt edit",
            "prompt_preview": re.sub(r"\s+", " ", str(target.get("content") or ""))[:160],
            "edited_prompt_preview": re.sub(r"\s+", " ", new_message)[:160],
            "session_title": session.get("title"), "snapshot": copy.deepcopy(_snapshot(project)),
            "messages": copy.deepcopy(session.get("messages") or []),
            "runs": copy.deepcopy(session.get("runs") or []),
        }
        session.setdefault("restore_points", []).append(point)
        if len(session["restore_points"]) > AGENT_MAX_RESTORE_POINTS:
            session["restore_points"] = session["restore_points"][-AGENT_MAX_RESTORE_POINTS:]
        # Invalidate pending cards created in the discarded turns (completed media/charges stay as history).
        before_ids = {str(x) for x in (run.get("proposal_ids_before") or [])}
        for prop in project.get("proposals") or []:
            if prop.get("status") == "pending" and str(prop.get("id")) not in before_ids:
                prop["status"] = "stale"
                prop["result"] = {"message": "This prompt was edited and the turn was rewound. Create a fresh card if it is still needed."}
        _restore_snapshot(project, run.get("state_before") or {})
        removed = messages[idx:]
        removed_user_ids = {str(m.get("id")) for m in removed if m.get("role") == "user"}
        session["messages"] = messages[:idx]
        session["runs"] = [r for r in (session.get("runs") or [])
                           if r.get("id") != run.get("id") and str(r.get("user_message_id") or "") not in removed_user_ids]
        _create_version_in(project, "Rewind before prompt", "Video Agent rewound plan/timeline to just before the edited prompt; restore point saved.", "agent_rewind")
        agent["active_session_id"] = session["id"]
        turn = _agent_begin_turn_in(project, session, new_message, chips, trigger="rewind",
                                    edited_from=str(message_id), model=model)
        project["chat"] = session["messages"]
        _write_project_unlocked(project)
        result = {**turn, "restore_point_id": point["id"]}
    return result


def agent_restore_point(project_id: str, session_id: str, restore_point_id: str) -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        agent = _ensure_agent_state(project)
        session = _agent_session_by_id(project, session_id)
        point = next((p for p in session.get("restore_points") or [] if p.get("id") == str(restore_point_id)), None)
        if not point or not isinstance(point.get("snapshot"), dict):
            raise VideoStudioError("Restore point not found.", kind="not_found", status=404)
        if any(j.get("status") in ("queued", "running") for j in project.get("jobs") or []):
            raise VideoStudioError("Wait for running generation jobs to finish before restoring an agent branch.")
        now = _now()
        inverse = {
            "id": _uid("rsp_", 10), "created_at": now, "label": "Branch before restore",
            "prompt_preview": "Current branch", "edited_prompt_preview": str(point.get("prompt_preview") or "")[:160],
            "session_title": session.get("title"), "snapshot": copy.deepcopy(_snapshot(project)),
            "messages": copy.deepcopy(session.get("messages") or []),
            "runs": copy.deepcopy(session.get("runs") or []),
        }
        session.setdefault("restore_points", []).append(inverse)
        if len(session["restore_points"]) > AGENT_MAX_RESTORE_POINTS:
            session["restore_points"] = session["restore_points"][-AGENT_MAX_RESTORE_POINTS:]
        for prop in project.get("proposals") or []:
            if prop.get("status") == "pending":
                prop["status"] = "stale"
                prop["result"] = {"message": "Project restored to an earlier agent branch before this card was approved."}
        _restore_snapshot(project, point["snapshot"])
        session["messages"] = copy.deepcopy(point.get("messages") or [])
        session["runs"] = copy.deepcopy(point.get("runs") or [])
        if point.get("session_title"):
            session["title"] = _safe_name(point.get("session_title"), session.get("title") or AGENT_DEFAULT_TITLE)[:80]
        session["updated_at"] = now
        agent["active_session_id"] = session["id"]
        project["chat"] = session["messages"]
        _create_version_in(project, "Restored agent branch", "Restored the branch and project snapshot; the branch you left is saved as a new restore point.", "agent_restore")
        _append_chat_in(project, "assistant", "已恢复到这个智能体分支。离开的分支已自动保存为新的恢复点，可随时切回。已完成的付费生成仍留在素材库，费用不会退还。",
                        {"kind": "branch_restored", "restore_point_id": restore_point_id})
    _mutate_project(project_id, apply)
    return get_project(project_id)


def _normalize_plan(project: dict[str, Any], plan: dict[str, Any]) -> dict[str, Any]:
    """Validate and canonicalise a plan without overwriting user-authored content."""
    base = copy.deepcopy(project.get("plan") or {})
    if not isinstance(plan, dict):
        raise VideoStudioError("Plan must be an object.")
    merged = copy.deepcopy(base)
    for key in ("title", "logline", "language", "duration_sec", "source", "assumptions",
                "unresolved_questions", "music", "accuracy_checklist", "cast", "scenes",
                "fact_check_notes", "design_system", "subtitle_plan"):
        if key in plan:
            merged[key] = copy.deepcopy(plan[key])
    merged["title"] = _safe_name(merged.get("title"), project.get("name") or "Untitled plan")
    try:
        merged["duration_sec"] = max(4.0, min(1800.0, float(merged.get("duration_sec") or 60)))
    except Exception:
        raise VideoStudioError("Plan duration must be numeric.")
    cast = [c for c in (merged.get("cast") or []) if isinstance(c, dict)]
    for i, member in enumerate(cast):
        member.setdefault("id", "cast_%d" % (i + 1))
        member["name"] = _safe_name(member.get("name"), member["id"])
        member["voice_id"] = str(member.get("voice_id") or "Chinese (Mandarin)_Warm_Girl")
        member["voice_label"] = _voice_name(member["voice_id"], project.get("region") or "cn")
        member.setdefault("role", ""); member.setdefault("description", "")
        member.setdefault("voice_style", ""); member.setdefault("reference_asset_id", None)
        member.setdefault("photo_suggested", False); member.setdefault("reference_photo_note", "")
    cast_by_id = {c["id"]: c for c in cast}
    scenes = [s for s in (merged.get("scenes") or []) if isinstance(s, dict)]
    if not scenes:
        raise VideoStudioError("A plan needs at least one scene.")
    cursor = 0.0
    for i, scene in enumerate(scenes):
        scene["id"] = str(scene.get("id") or "sce_%02d" % (i + 1))
        scene["index"] = i + 1
        scene["title"] = _safe_name(scene.get("title"), "Scene %d" % (i + 1))
        try:
            dur = max(0.2, min(1800.0, float(scene.get("duration_sec") or 10)))
        except Exception:
            dur = 10.0
        scene["duration_sec"] = round(dur, 3)
        scene["start_sec"] = round(cursor, 3); cursor += dur
        scene["end_sec"] = round(cursor, 3)
        lines = []
        for li, raw_line in enumerate(scene.get("lines") or []):
            if not isinstance(raw_line, dict):
                continue
            cid = raw_line.get("cast_id")
            if cid not in cast_by_id and cast:
                cid = cast[0]["id"]
            member = cast_by_id.get(cid) or {}
            text = str(raw_line.get("text") or "").strip()
            if not text:
                continue
            lines.append({
                "id": str(raw_line.get("id") or "s%d_l%d" % (i + 1, li + 1)),
                "cast_id": cid, "cast_name": member.get("name") or raw_line.get("cast_name") or "Voice",
                "text": text,
                **({"audio_asset_id": raw_line["audio_asset_id"]} if raw_line.get("audio_asset_id") else {}),
            })
        scene["lines"] = lines
        if not scene.get("narration"):
            scene["narration"] = " ".join(l["text"] for l in lines)
        cast_ids = scene.get("cast_ids") or ([l["cast_id"] for l in lines if l.get("cast_id")])
        scene["cast_ids"] = [cid for cid in cast_ids if cid in cast_by_id]
        scene.setdefault("visual_prompt", ""); scene.setdefault("video_prompt", scene.get("visual_prompt") or "")
        scene.setdefault("cast_consistency_exception", "")
        scene.setdefault("h3_extra_refs", {"images": [], "videos": [], "audios": []})
        scene.setdefault("image_prompt", scene.get("visual_prompt") or "")
        scene.setdefault("on_screen_text", ""); scene.setdefault("audio_cue", "")
        scene.setdefault("teaching_note", ""); scene.setdefault("status", "planned")
        scene.setdefault("generation", None); scene.setdefault("keyframe_asset_id", None)
        scene.setdefault("keyframe_approved_asset_id", None); scene.setdefault("keyframe_candidates", [])
        scene.setdefault("video_needs_remake", False); scene.setdefault("h3_anchor_mode", "first_frame")
        if _h3_anchor_mode(scene) not in ("first_frame", "reference"):
            scene["h3_anchor_mode"] = "first_frame"
        if scene.get("keyframe_approved_asset_id") and scene.get("keyframe_approved_asset_id") != scene.get("keyframe_asset_id"):
            scene["keyframe_status"] = "awaiting_review"
        elif scene.get("keyframe_approved_asset_id") and scene.get("keyframe_approved_asset_id") == scene.get("keyframe_asset_id"):
            scene["keyframe_status"] = "approved"
        elif scene.get("keyframe_asset_id"):
            scene["keyframe_status"] = "awaiting_review"
        else:
            scene["keyframe_status"] = "none"
        if isinstance(scene.get("h3_shot"), dict):
            scene["h3_shot"] = video_prompting.normalize_h3_shot(scene.get("h3_shot"))
        scene.setdefault("video_asset_ids", [])
        raw_manim = scene.get("manim") if isinstance(scene.get("manim"), dict) else None
        raw_html = scene.get("html") if isinstance(scene.get("html"), dict) else None
        visual_mode = str(scene.get("visual_mode") or "").strip().lower()
        if visual_mode not in ("manim", "html", "generated"):
            visual_mode = "manim" if raw_manim and raw_manim.get("beats") else ("html" if raw_html and raw_html.get("beats") else "generated")
        scene["visual_mode"] = visual_mode
        if raw_manim is not None:
            try:
                scene["manim"] = video_manim.normalize_spec(raw_manim)
            except video_manim.ManimError:
                scene["manim"] = copy.deepcopy(raw_manim)
            _manim_errors = video_manim.validate_spec(scene["manim"], dur)
            if _manim_errors:
                raise VideoStudioError("Scene %d (%s) has an invalid Manim scoreboard: %s" % (i + 1, scene.get("title") or "", " ".join(_manim_errors[:3])))
        if raw_html is not None:
            try:
                scene["html"] = video_html.normalize_spec(raw_html, scene_title=str(scene.get("title") or ""))
            except video_html.HtmlSceneError:
                scene["html"] = copy.deepcopy(raw_html)
    merged["duration_sec"] = round(cursor, 3)
    # Project-wide visual consistency: one palette/type/motion system shared by Manim and HTML.
    raw_ds = merged.get("design_system") if isinstance(merged.get("design_system"), dict) else None
    has_html = any(str(s.get("visual_mode")) == "html" for s in scenes)
    if raw_ds is not None or has_html:
        ds = video_html.normalize_design(raw_ds or {"preset": "paper"})
        merged["design_system"] = ds
        for scene in scenes:
            if scene.get("visual_mode") == "manim" and isinstance(scene.get("manim"), dict):
                if ds["preset"] in video_manim.THEMES:
                    scene["manim"]["theme"] = ds["preset"]
    elif isinstance(base.get("design_system"), dict):
        merged["design_system"] = video_html.normalize_design(base.get("design_system"))
    merged["cast"] = cast; merged["scenes"] = scenes
    merged["language"] = str(merged.get("language") or project.get("brief", {}).get("language") or "zh-CN")
    merged["status"] = "draft"; merged["approved_at"] = None
    merged["updated_at"] = _now()
    merged.setdefault("assumptions", []); merged.setdefault("unresolved_questions", [])
    raw_sp = merged.get("subtitle_plan") if isinstance(merged.get("subtitle_plan"), dict) else {}
    sp_lang = str(raw_sp.get("language") or "auto").strip().lower()
    if sp_lang not in ("auto", "zh", "en", "bilingual"):
        sp_lang = "auto"
    try:
        from video_subtitles import presets as _sub_presets
        allowed_presets = set(_sub_presets().keys()) | {"clean"}
    except Exception:
        allowed_presets = {"clean", "boxed", "bold", "serif", "kai"}
    sp_style = str(raw_sp.get("style_preset") or "clean").strip().lower()
    if sp_style not in allowed_presets:
        sp_style = "clean"
    merged["subtitle_plan"] = {"language": sp_lang, "burn_in": bool(raw_sp.get("burn_in", True)),
                               "style_preset": sp_style, "notes": str(raw_sp.get("notes") or "")[:1000]}
    return merged


def save_plan(project_id: str, plan: dict[str, Any], label: str = "Updated plan") -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        normalized = _normalize_plan(project, plan)
        project["plan"] = normalized
        project["plan_status"] = "draft"
        project.setdefault("brief", {})["duration_sec"] = normalized["duration_sec"]
        project["plan_history"].append({"at": _now(), "label": label, "source": normalized.get("source") or "edit"})
        project["plan_history"] = project["plan_history"][-30:]
        _create_version_in(project, label, "Plan / storyboard changed", "edit")
    _mutate_project(project_id, apply)
    return get_project(project_id)


def reset_starter_plan(project_id: str) -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        ref = project.get("template_ref") or {}
        brief = project.get("brief") or {}
        zh = str(brief.get("language") or "zh-CN").lower().startswith("zh")
        template = None
        if ref.get("id"):
            try:
                template = get_template(ref.get("id"), ref.get("version"))
            except VideoStudioError:
                template = None
        if template is None:
            template = _free_starter_template(brief, zh)
        spec = template["spec"]
        cast = _starter_cast(spec, brief, zh)
        scenes = _generic_scenes(spec, brief, cast, zh)
        plan = {
            "title": _safe_name(brief.get("topic") or project.get("name")), "logline": _localized(template.get("subtitle"), zh),
            "language": brief.get("language"), "duration_sec": float(brief.get("duration_sec") or 90),
            "status": "draft", "source": "seed", "assumptions": [], "unresolved_questions": [],
            "cast": cast, "scenes": scenes, "music": copy.deepcopy(spec.get("music") or {}),
            "accuracy_checklist": copy.deepcopy(spec.get("accuracy_checklist") or []),
            "updated_at": _now(), "approved_at": None,
        }
        project["plan"] = _normalize_plan(project, plan)
        project["plan_status"] = "draft"
        _create_version_in(project, "Rebuilt starter plan", "Starter outline refreshed from the template and brief", "edit")
    _mutate_project(project_id, apply)
    return get_project(project_id)


_AUTO_ADVANCING: set[str] = set()
_AUTO_ADVANCE_LOCK = threading.Lock()


def _auto_scene_visual_ready(project: dict[str, Any], scene: dict[str, Any]) -> bool:
    if _scene_uses_manim(scene):
        return _scene_manim_ready(scene)
    if _scene_uses_html(scene):
        return bool((scene.get("html_render") or {}).get("asset_id"))
    return bool(scene.get("video_asset_ids") or scene.get("active_video_asset_id") or _scene_has_video(project, scene))


_FINISH_FREE_APPROVAL_LIMIT = 12
_FINISH_NEVER_AUTO_KINDS = {"video", "rerun", "tts", "batch_tts", "image", "clone_voice", "music", "batch_keyframes",
                            "batch_video_preview", "batch_video_upgrade", "revoice"}


def release_pending_free_work(project_id: str) -> dict[str, Any]:
    """Release only zero-cost work that the user explicitly authorized via an approved final Prompt.

    NOT used by the agent chat / generative-change button any more. This is only for the prompt
    co-creation flow where the user approved a final prompt and its partial/full scope. It may approve
    zero-cost proposals created under that authorization (including a plan-revision card -> draft plan)
    and then approve a clean draft plan so normal auto mode can implement the approved prompt. Paid
    proposals are never approved here; paid generation still needs its own approval card.
    """
    for _ in range(_FINISH_FREE_APPROVAL_LIMIT):
        p = get_project(project_id)
        if p.get("plan_status") != "approved" and not (p.get("plan") or {}).get("unresolved_questions"):
            try:
                approve_plan(project_id)
                continue
            except Exception:
                pass
        pending_free = []
        for prop in p.get("proposals") or []:
            if prop.get("status") != "pending":
                continue
            kind = str(prop.get("kind") or "")
            amount = float((prop.get("cost") or {}).get("amount") or 0)
            if amount <= 0.00001 and kind not in _FINISH_NEVER_AUTO_KINDS:
                pending_free.append(prop)
        progressed = False
        for prop in pending_free:
            try:
                approve_proposal(project_id, str(prop.get("id") or ""))
                progressed = True
            except Exception:
                pass
        if not progressed:
            break
    p = get_project(project_id)
    if p.get("auto_produce"):
        try:
            p = auto_advance_project(project_id)
        except Exception:
            p = get_project(project_id)
    return p


def auto_advance_project(project_id: str) -> dict[str, Any]:
    """Advance an auto-produce project with free local work and approval-gated paid cards.

    Never approves a paid proposal: only free Manim/HTML batches are auto-approved. Missing narration
    results in exactly one pending batch_tts card; after all visuals/voices are ready and no work is
    pending, the final MP4 is exported locally. Safe to call after plan approval and job completion.
    """
    with _AUTO_ADVANCE_LOCK:
        if project_id in _AUTO_ADVANCING:
            return get_project(project_id)
        _AUTO_ADVANCING.add(project_id)
    _mutate_project(project_id, lambda pr: pr.update({"_auto_advance_running": True}))
    try:
        project = get_project(project_id)
        if not project.get("auto_produce"):
            return project
        p = project
        # 1) First-pass narration uses free Edge TTS automatically; paid MiniMax is only a fallback card.
        lines = [ln for sc in (p.get("plan") or {}).get("scenes") or [] for ln in sc.get("lines") or []]
        assets_by_id = {str(a.get("id")): a for a in p.get("assets") or []}
        missing_lines = [ln for ln in lines if not assets_by_id.get(str(ln.get("audio_asset_id") or ""), {}).get("kind") == "audio"]
        edge_busy = any(x.get("kind") == "edge_tts" and x.get("status") in ("pending", "running") for x in p.get("proposals") or [])
        paid_busy = any(x.get("kind") in ("batch_tts", "tts") and x.get("status") == "running" for x in p.get("proposals") or [])
        paid_available = any(x.get("kind") in ("batch_tts", "tts") and x.get("status") in ("pending", "running") for x in p.get("proposals") or [])
        edge_props = sorted([x for x in p.get("proposals") or [] if x.get("kind") == "edge_tts"], key=lambda x: str(x.get("created_at") or ""))
        edge_failed = bool(edge_props and edge_props[-1].get("status") == "failed")
        if missing_lines and not edge_busy:
            if not edge_failed:
                if paid_busy:
                    pass  # an approved paid fallback is already synthesizing
                else:
                    # Supersede any old paid first-pass card: the first automatic narration is free.
                    def _stale_paid(pr: dict[str, Any]) -> None:
                        for prop in pr.get("proposals") or []:
                            if prop.get("kind") == "batch_tts" and prop.get("status") == "pending":
                                prop["status"] = "stale"
                                prop["result"] = {"message": "Superseded by the free Edge TTS first-pass narration."}
                    _mutate_project(project_id, _stale_paid)
                    try:
                        prop = create_proposal(project_id, "edge_tts", {"source": "auto"})
                        approve_proposal(project_id, prop["id"])
                    except Exception:
                        # Edge unavailable: offer a paid MiniMax narration card for approval only.
                        try:
                            create_proposal(project_id, "batch_tts", {"source": "auto"})
                        except Exception:
                            pass
            elif not paid_available:
                # The free attempt failed and left lines missing; prepare one paid approval card, never auto-approve it.
                try:
                    create_proposal(project_id, "batch_tts", {"source": "auto"})
                except Exception:
                    pass
        # 2) Free local batches run automatically; paid kinds are never approved here.
        p = get_project(project_id)
        scenes = (p.get("plan") or {}).get("scenes") or []
        free_kinds = [
            ("html", "batch_html", lambda sc: _scene_uses_html(sc) and isinstance(sc.get("html"), dict) and bool((sc.get("html") or {}).get("beats"))),
            ("manim", "batch_manim", lambda sc: _scene_uses_manim(sc) and isinstance(sc.get("manim"), dict) and bool((sc.get("manim") or {}).get("beats"))),
        ]
        for _tag, batch_kind, valid_fn in free_kinds:
            valid = [sc for sc in scenes if valid_fn(sc)]
            pending_ids = set()
            busy = False
            for prop in p.get("proposals") or []:
                if prop.get("status") in ("pending", "running") and str(prop.get("kind") or "") in (batch_kind, _tag):
                    busy = True
                    if prop.get("kind") == batch_kind:
                        pending_ids.update(str(x) for x in (prop.get("params") or {}).get("scene_ids") or [])
            for job in p.get("jobs") or []:
                if job.get("status") in ("queued", "running") and str(job.get("kind") or "") in (batch_kind, _tag):
                    busy = True
            if busy:
                continue
            missing = [sc for sc in valid if not _auto_scene_visual_ready(p, sc) and str(sc.get("id")) not in pending_ids]
            if not missing:
                continue
            try:
                prop = create_proposal(project_id, batch_kind, {"scene_ids": [sc.get("id") for sc in missing], "quality": "standard", "source": "auto"})
                approve_proposal(project_id, prop["id"])
            except Exception:
                pass
        # 3) Auto-export only when every visual and narration line is ready, nothing paid is pending, and sound exists.
        p = get_project(project_id)
        jobs = p.get("jobs") or []
        proposals = p.get("proposals") or []
        busy = any(j.get("status") in ("queued", "running") for j in jobs) or any(x.get("status") == "pending" for x in proposals)
        scenes = (p.get("plan") or {}).get("scenes") or []
        assets_by_id = {str(a.get("id")): a for a in p.get("assets") or []}
        lines = [ln for sc in scenes for ln in sc.get("lines") or []]
        voiced = bool(lines) and all((assets_by_id.get(str(ln.get("audio_asset_id") or "")) or {}).get("kind") == "audio" for ln in lines)
        video_track = next((t for t in (p.get("timeline") or {}).get("tracks") or [] if t.get("type") == "video"), {})
        has_cut = bool(video_track.get("clips"))
        exported = any(a.get("kind") == "export" or a.get("role") == "export" for a in p.get("assets") or [])
        need_export = (not exported) or bool(p.get("_needs_auto_reexport"))
        if not busy and voiced and has_cut and scenes and all(_auto_scene_visual_ready(p, sc) for sc in scenes) and need_export:
            try:
                exported_result = export_project(project_id, {})
                _mutate_project(project_id, lambda pr: pr.update({"_needs_auto_reexport": False}))
                exported_asset = (exported_result or {}).get("export") or {}
                if exported_asset.get("id"):
                    try:
                        import video_review
                        video_review.start_review(project_id, str(exported_asset["id"]))
                    except Exception:
                        pass
            except Exception:
                pass
        return get_project(project_id)
    finally:
        try:
            _mutate_project(project_id, lambda pr: pr.update({"_auto_advance_running": False}))
        except Exception:
            pass
        with _AUTO_ADVANCE_LOCK:
            _AUTO_ADVANCING.discard(project_id)


def select_plan_option(project_id: str, option_id: str) -> dict[str, Any]:
    """Apply one of the 3 generated complete plans as a draft and start ordered per-scene confirmation."""
    project = get_project(project_id)
    po = project.get("plan_options") if isinstance(project.get("plan_options"), dict) else {}
    if po.get("status") != "ready":
        raise VideoStudioError("The plan options are not waiting for a choice any more.")
    option = next((x for x in po.get("options") or [] if x.get("id") == option_id), None)
    if not option or not isinstance(option.get("plan"), dict):
        raise VideoStudioError("Choose one of the three generated plan options.")
    def apply(pr: dict[str, Any]) -> None:
        plan = _normalize_plan(pr, copy.deepcopy(option["plan"]))
        plan["status"] = "draft"; plan["approved_at"] = None; plan["source"] = "deepseek_option"
        pr["plan"] = plan
        pr["plan_status"] = "draft"
        order = [str(sc.get("id")) for sc in plan.get("scenes") or [] if sc.get("id")]
        pr["scene_review"] = {"status": "in_progress", "current_index": 0, "order": order, "confirmed": {}, "started_at": _now(), "option_id": option_id}
        if "_auto_produce_before_options" not in pr:
            pr["_auto_produce_before_options"] = bool(pr.get("auto_produce"))
        pr["auto_produce"] = False
        pr["plan_options"] = {**po, "status": "selected", "selected_id": option_id, "selected_at": _now()}
        pr["updated_at"] = _now()
        _create_version_in(pr, "Selected plan option %s · %s" % (option.get("label") or "", plan.get("title") or ""),
                           "Chosen from 3 complete executable plans. Now confirming scenes one by one; production remains paused.", "meta")
    _mutate_project(project_id, apply)
    return get_project(project_id)


def confirm_scene_review(project_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Store a user's confirmation of the current scene, then advance sequentially (never auto-approve the plan)."""
    payload = payload if isinstance(payload, dict) else {}
    scene_id = str(payload.get("scene_id") or "")
    def apply(project: dict[str, Any]) -> None:
        sr = project.get("scene_review") if isinstance(project.get("scene_review"), dict) else {}
        if sr.get("status") != "in_progress":
            raise VideoStudioError("There is no active scene confirmation sequence.")
        order = list(sr.get("order") or [])
        idx = int(sr.get("current_index") or 0)
        if idx >= len(order):
            sr["status"] = "completed"
            return
        if scene_id != order[idx]:
            raise VideoStudioError("Scenes are confirmed in order. Please confirm the current scene first.")
        sc = _scene_for(project, scene_id)
        sr.setdefault("confirmed", {})[scene_id] = {"confirmed_at": _now(), "index": idx + 1,
                                                    "title": sc.get("title") or "",
                                                    "choices": [str(x) for x in (payload.get("choices") or [])][:12],
                                                    "notes": str(payload.get("notes") or "")[:3000]}
        sr["current_index"] = idx + 1
        if sr["current_index"] >= len(order):
            sr["status"] = "completed"; sr["completed_at"] = _now()
        sr["updated_at"] = _now()
        _append_chat_in(project, "assistant",
                        ("已确认第 %d 个镜头，接下来确认第 %d 个镜头。你可以继续告诉我想怎么优化。" % (idx + 1, idx + 2)) if sr["status"] == "in_progress"
                        else "全部 %d 个镜头已按顺序确认。请最后批准方案，批准后才会恢复正常制作流程和（需要时）付费卡片确认。" % len(order),
                        {"kind": "scene_review_progress", "scene_id": scene_id, "next_index": sr["current_index"], "completed": sr["status"] == "completed"})
    _mutate_project(project_id, apply)
    return get_project(project_id)


def approve_plan(project_id: str) -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        plan = project.get("plan") or {}
        issues = [str(q).strip() for q in (plan.get("unresolved_questions") or []) if str(q).strip()]
        if issues:
            raise VideoStudioError("Answer the Video Agent's open questions before approving this plan: " + " · ".join(issues[:3]))
        sr = project.get("scene_review") if isinstance(project.get("scene_review"), dict) else {}
        if sr and sr.get("status") != "completed":
            remaining = max(0, len(sr.get("order") or []) - int(sr.get("current_index") or 0))
            raise VideoStudioError("Confirm every scene in order before approving the plan. %d scene(s) still need your confirmation in the left workspace." % remaining)
        plan["status"] = "approved"; plan["approved_at"] = _now()
        project["plan_status"] = "approved"
        project["_needs_auto_reexport"] = True
        if "_auto_produce_before_options" in project:
            project["auto_produce"] = bool(project.pop("_auto_produce_before_options"))
        _create_version_in(project, "Plan approved", "Approved brief, storyboard, cast and format lock", "meta")
        _append_chat_in(project, "assistant",
                        "方案已获批准。下一步可逐个镜头生成：建议先用低成本模式验证节奏，再对需要动态画面的镜头使用更高画质。所有付费生成都会先给你变化卡片和费用估算。",
                        {"kind": "plan_approved"})
    _mutate_project(project_id, apply)
    result = get_project(project_id)
    if result.get("auto_produce"):
        try:
            return auto_advance_project(project_id)
        except Exception:
            pass
    return get_project(project_id)


def _voice_name(voice_id: str, region: str = "") -> str:
    for v in mm.SYSTEM_VOICES:
        if v["id"] == voice_id:
            return v["name"]
    for v in _load_voice_records():
        if v.get("provider_voice_id") == voice_id:
            return str(v.get("name") or voice_id)
    return str(voice_id or "")


def _aspect_from_format(fmt: dict[str, Any]) -> str:
    try:
        ratio = float(fmt.get("width") or 16) / float(fmt.get("height") or 9)
    except Exception:
        return "16:9"
    options = {"21:9": 21 / 9, "16:9": 16 / 9, "4:3": 4 / 3, "1:1": 1.0, "3:4": 3 / 4, "9:16": 9 / 16}
    return min(options, key=lambda k: abs(options[k] - ratio))


def _tier_height(resolution: str) -> int:
    return {"480P": 480, "768P": 768, "1080P": 1080, "2K": 1440}.get(str(resolution or ""), 0)


def _scene_uses_manim(scene: dict[str, Any]) -> bool:
    """True when the plan assigns this scene to local vector animation."""
    mode = str(scene.get("visual_mode") or "").strip().lower()
    if mode == "manim":
        return True
    if mode == "generated":
        return False
    return bool(isinstance(scene.get("manim"), dict) and (scene.get("manim") or {}).get("beats"))


def _scene_uses_html(scene: dict[str, Any]) -> bool:
    """True when this scene is assigned to the free local HTML/CSS/GSAP renderer."""
    return str(scene.get("visual_mode") or "").strip().lower() == "html" and isinstance(scene.get("html"), dict)


def _scene_uses_free(scene: dict[str, Any]) -> bool:
    return _scene_uses_manim(scene) or _scene_uses_html(scene)


def _scene_manim_ready(scene: dict[str, Any]) -> bool:
    render = scene.get("manim_render") if isinstance(scene.get("manim_render"), dict) else {}
    return bool(render.get("asset_id"))


def _h3_anchor_mode(scene: dict[str, Any]) -> str:
    return "reference" if str(scene.get("h3_anchor_mode") or "").lower() == "reference" else "first_frame"


def _h3_reference_kind(scene: dict[str, Any]) -> str:
    return "video" if str(scene.get("h3_reference_kind") or "").lower() == "video" else "picture"


def _h3_prompt_mode(scene: dict[str, Any]) -> str:
    return "reference_video" if _h3_reference_kind(scene) == "video" else _h3_anchor_mode(scene)


def _video_reference_error(asset: dict[str, Any] | None, project: dict[str, Any]) -> str:
    if not asset:
        return "Choose a video from this project's Media library first."
    if asset.get("kind") != "video":
        return "Key short video references must be video assets."
    ext = Path(str(asset.get("file") or asset.get("name") or "")).suffix.lower()
    if ext not in (".mp4", ".mov", ".m4v"):
        return "Key short video references must be MP4 or MOV (H.264/HEVC preferred)."
    try:
        dur = float(asset.get("duration") or 0)
    except Exception:
        dur = 0.0
    if not (2.0 <= dur <= 15.0):
        return "Key short video reference must be 2–15 seconds long (got %.1fs)." % dur
    try:
        path = resolve_asset_path(project["id"], asset["id"]); size = path.stat().st_size
    except Exception:
        return "The selected video file is not available."
    if size > 50 * 1024 * 1024:
        return "Key short video reference exceeds MiniMax's 50 MB per-file limit."
    if size > 45 * 1024 * 1024:
        return "Key short video is too large for a safe inline MiniMax request (keep it under ~45 MB)."
    return ""


def _audio_reference_error(asset: dict[str, Any] | None, project: dict[str, Any]) -> str:
    if not asset:
        return "Choose an audio asset first."
    if asset.get("kind") != "audio":
        return "Reference audio must be an audio asset."
    ext = Path(str(asset.get("file") or asset.get("name") or "")).suffix.lower()
    if ext not in (".mp3", ".wav"):
        return "Reference audio must be MP3 or WAV."
    try:
        dur = float(asset.get("duration") or 0)
    except Exception:
        dur = 0.0
    if not (2.0 <= dur <= 15.0):
        return "Reference audio must be 2–15 seconds long (got %.1fs)." % dur
    try:
        size = resolve_asset_path(project["id"], asset["id"]).stat().st_size
    except Exception:
        return "The selected audio file is not available."
    if size > 15 * 1024 * 1024:
        return "Reference audio exceeds MiniMax's 15 MB per-file limit."
    return ""


def _image_reference_error(asset: dict[str, Any] | None, project: dict[str, Any]) -> str:
    if not asset:
        return "Choose an image asset first."
    if asset.get("kind") != "image":
        return "Reference image must be an image asset."
    try:
        size = resolve_asset_path(project["id"], asset["id"]).stat().st_size
    except Exception:
        return "The selected image file is not available."
    if size > 30 * 1024 * 1024:
        return "Reference image exceeds MiniMax's 30 MB per-file limit."
    return ""


def _h3_extra_refs(project: dict[str, Any], scene: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    raw = scene.get("h3_extra_refs") if isinstance(scene.get("h3_extra_refs"), dict) else {}
    kinds = {"images": "image", "videos": "video", "audios": "audio"}
    out: dict[str, list[dict[str, Any]]] = {}
    for key, asset_kind in kinds.items():
        arr: list[dict[str, Any]] = []
        seen: set[str] = set()
        for item in raw.get(key) or []:
            if isinstance(item, str):
                item = {"asset_id": item}
            if not isinstance(item, dict):
                continue
            aid = str(item.get("asset_id") or "")
            if not aid or aid in seen:
                continue
            asset = next((a for a in project.get("assets") or [] if a.get("id") == aid and a.get("kind") == asset_kind), None)
            if not asset:
                continue
            seen.add(aid)
            arr.append({"asset_id": aid, "purpose": str(item.get("purpose") or "").strip()[:500]})
        out[key] = arr
    return out


def _validate_h3_reference_package(project: dict[str, Any], scene: dict[str, Any]) -> None:
    """MiniMax H3 known limits: ≤9 images, ≤3 videos, ≤3 audios; video/audio totals ≤15s; audio not sole reference."""
    extra = _h3_extra_refs(project, scene)
    kind = _h3_reference_kind(scene)
    assets = {a.get("id"): a for a in project.get("assets") or []}
    image_count = len(extra["images"]) + (1 if kind == "picture" else 0)
    if image_count > 9:
        raise VideoStudioError("MiniMax H3 accepts at most 9 images. This scene would attach %d." % image_count)
    for item in extra["images"]:
        err = _image_reference_error(assets.get(item["asset_id"]), project)
        if err:
            raise VideoStudioError("Additional reference image: " + err)
    videos: list[dict[str, Any]] = list(extra["videos"])
    if kind == "video":
        primary = _approved_video_reference(project, scene)
        if primary:
            videos.insert(0, {"asset_id": primary.get("id"), "purpose": "confirmed primary key short video"})
    if len(videos) > 3:
        raise VideoStudioError("MiniMax H3 accepts at most 3 reference videos. This scene would attach %d." % len(videos))
    vdur = 0.0
    for item in videos:
        err = _video_reference_error(assets.get(item["asset_id"]), project)
        if err:
            raise VideoStudioError("Reference video: " + err)
        vdur += float(assets[item["asset_id"]].get("duration") or 0)
    if vdur > 15.01:
        raise VideoStudioError("Reference videos total %.1fs; MiniMax H3 allows at most 15 seconds of reference video per request." % vdur)
    audios = list(extra["audios"])
    if len(audios) > 3:
        raise VideoStudioError("MiniMax H3 accepts at most 3 reference audio clips. This scene would attach %d." % len(audios))
    adur = 0.0
    for item in audios:
        err = _audio_reference_error(assets.get(item["asset_id"]), project)
        if err:
            raise VideoStudioError("Reference audio: " + err)
        adur += float(assets[item["asset_id"]].get("duration") or 0)
    if adur > 15.01:
        raise VideoStudioError("Reference audio total %.1fs; MiniMax H3 allows at most 15 seconds of reference audio per request." % adur)
    if audios and not image_count and not videos:
        raise VideoStudioError("Reference audio cannot be the only reference. Add at least one reference image or video.")


def _h3_extra_ref_addendum(project: dict[str, Any], scene: dict[str, Any], language: str = "en") -> str:
    extra = _h3_extra_refs(project, scene)
    if not any(extra.values()):
        return ""
    assets = {a.get("id"): a for a in project.get("assets") or []}
    zh = str(language or "").lower().startswith("zh")
    rows: list[str] = []
    vidx = 2 if _h3_reference_kind(scene) == "video" else 1
    for i, item in enumerate(extra["images"], 1):
        a = assets.get(item["asset_id"]) or {}
        purpose = item.get("purpose") or ("%s — visual reference for identity, wardrobe, prop, setting or style" % a.get("name", "image"))
        rows.append(("参考图 %d（reference image %d）：%s" % (i, i, purpose)) if zh else ("reference image %d: %s" % (i, purpose)))
    for j, item in enumerate(extra["videos"], vidx):
        a = assets.get(item["asset_id"]) or {}
        purpose = item.get("purpose") or ("%s — motion, camera, performance or visual-style reference" % a.get("name", "video"))
        rows.append(("参考视频 %d（reference video %d）：%s" % (j, j, purpose)) if zh else ("reference video %d: %s" % (j, purpose)))
    for j, item in enumerate(extra["audios"], 1):
        a = assets.get(item["asset_id"]) or {}
        purpose = item.get("purpose") or ("%s — voice tone, pacing or rhythm reference only" % a.get("name", "audio"))
        rows.append(("参考音频 %d（reference audio %d）：%s" % (j, j, purpose)) if zh else ("reference audio %d: %s" % (j, purpose)))
    head = ("【额外参考素材 · 按用途使用】用户已为这个镜头确认了额外的参考素材；请只按其标注的用途参考，不要改变全片角色一致性，也不要把音频参考当成新的台词。\n"
            if zh else "ADDITIONAL CONFIRMED REFERENCES — use each only for its stated purpose; keep whole-video character consistency; do not treat an audio reference as new dialogue.\n")
    return head + "\n".join(rows)


def _approved_video_reference(project: dict[str, Any], scene: dict[str, Any]) -> dict[str, Any] | None:
    aid = str(scene.get("h3_reference_video_approved_asset_id") or "")
    if not aid:
        return None
    asset = next((a for a in project.get("assets") or [] if a.get("id") == aid and a.get("kind") == "video"), None)
    return asset if asset and not _video_reference_error(asset, project) else None


def _approved_h3_reference(project: dict[str, Any], scene: dict[str, Any]) -> dict[str, Any] | None:
    """The explicitly confirmed H3 source: a key picture by default, or a user-selected key short video."""
    if _h3_reference_kind(scene) == "video":
        return _approved_video_reference(project, scene)
    return _approved_keyframe(project, scene)


def _is_narrator_cast(member: dict[str, Any]) -> bool:
    label = ("%s %s %s" % (member.get("id") or "", member.get("name") or "", member.get("role") or "")).lower()
    return any(k in label for k in ("narrator", "旁白", "voiceover", "voice-over", "解说"))


def _cast_consistency_addendum(project: dict[str, Any], scene: dict[str, Any], language: str = "en") -> str:
    """Whole-video character continuity block; only per-shot cast is depicted, but designs stay global."""
    plan = project.get("plan") or {}
    by_id = {str(c.get("id")): c for c in plan.get("cast") or [] if isinstance(c, dict)}
    ids = scene.get("cast_ids") or []
    visible = [by_id[str(cid)] for cid in ids if str(cid) in by_id and not _is_narrator_cast(by_id[str(cid)]) and str(by_id[str(cid)].get("description") or "").strip()]
    if not visible:
        return ""
    zh = str(language or "").lower().startswith("zh")
    exception = str(scene.get("cast_consistency_exception") or "").strip()
    lines = []
    for c in visible:
        name = str(c.get("name") or c.get("id") or "").strip()
        role = str(c.get("role") or "").strip()
        desc = str(c.get("description") or "").strip()
        lines.append("- %s%s: %s" % (name, (" (" + role + ")") if role else "", desc))
    if zh:
        text = "【全片人物一致性 · 必须遵守】下列人物在多角色/多镜头中必须保持同一身份与外观：不要重新设计脸型、发型、年龄、体型、服装、配饰、人数，也不要添加未列出的角色。\n" + "\n".join(lines)
        if exception:
            text = "【本镜头唯一例外 · 仅在此处生效】" + exception + " 除此明确例外之外，其余外观和所有其他镜头仍沿用下列标准人物设定。\n" + "\n".join(lines)
        return text
    text = "CAST CONSISTENCY — ENTIRE VIDEO (REQUIRED): Keep the exact same character identities and visual designs across every shot unless explicitly stated otherwise. Do not redesign faces, hairstyles, ages, body types, wardrobe, accessories or character count; do not add unlisted people.\n" + "\n".join(lines)
    if exception:
        text = "CAST CONSISTENCY EXCEPTION — THIS SHOT ONLY: " + exception + " Apart from this explicit exception, keep the canonical designs below and in every other shot.\n" + "\n".join(lines)
    return text


def _approved_keyframe(project: dict[str, Any], scene: dict[str, Any]) -> dict[str, Any] | None:
    """Only an explicitly confirmed still may anchor a paid H3 request."""
    aid = str(scene.get("keyframe_approved_asset_id") or "")
    if not aid:
        return None
    asset = next((a for a in project.get("assets") or [] if a.get("id") == aid and a.get("kind") == "image"), None)
    return asset


def _scene_has_video(project: dict[str, Any], scene: dict[str, Any]) -> bool:
    if scene.get("generation") or scene.get("video_asset_ids") or scene.get("active_video_asset_id"):
        return True
    for tr in (project.get("timeline") or {}).get("tracks") or []:
        if tr.get("type") == "video" and any(c.get("scene_id") == scene.get("id") for c in tr.get("clips") or []):
            return True
    return False


def _apply_keyframe_result(project: dict[str, Any], scene: dict[str, Any], asset: dict[str, Any],
                           params: dict[str, Any]) -> None:
    """Store a newly generated still as an unconfirmed candidate; never auto-approve it."""
    aid = asset["id"]
    candidates = [a for a in (scene.get("keyframe_candidates") or []) if isinstance(a, str)]
    prev_current = str(scene.get("keyframe_asset_id") or "")
    assets = {a.get("id"): a for a in project.get("assets") or [] if a.get("kind") == "image"}
    if prev_current and prev_current != aid and prev_current in assets and prev_current not in candidates:
        candidates.append(prev_current)
    if aid not in candidates:
        candidates.append(aid)
    # Keep a compact candidate strip; old paid files remain in Media.
    if len(candidates) > 12:
        keep = set(candidates[-12:]) | {aid}
        candidates = [c for c in candidates if c in keep]
    if _scene_has_video(project, scene):
        scene["video_needs_remake"] = True
    scene["keyframe_candidates"] = candidates
    scene["keyframe_asset_id"] = aid
    scene["keyframe_approved_asset_id"] = None
    scene["keyframe_status"] = "awaiting_review"
    scene["keyframe_revision"] = int(scene.get("keyframe_revision") or 0) + 1
    mode = str(params.get("regen_mode") or params.get("mode") or "prompt_new")
    source_asset = params.get("source_asset_id")
    scene["keyframe_generation"] = {
        "mode": mode, "proposal_id": params.get("approved_proposal_id"),
        "prompt": params.get("base_prompt") or params.get("prompt"), "region": params.get("region") or "cn",
        "model": params.get("image_model") or params.get("model"), "area": params.get("area"),
        "source_asset_id": source_asset if mode == "refine_current" else None,
        "generated_at": _now(), "h3_anchor_mode": _h3_anchor_mode(scene),
    }
    if mode in ("prompt_new", "extra_candidate", "batch") and params.get("base_prompt") or mode in ("prompt_new", "extra_candidate", "batch") and params.get("prompt"):
        scene["image_prompt"] = str(params.get("base_prompt") or params.get("prompt") or "").strip()
    if mode == "refine_current":
        scene["keyframe_refine_note"] = str(params.get("refine_instruction") or "").strip()


def lookbook_payload(project: dict[str, Any]) -> dict[str, Any]:
    """Derived Still Lookbook used by the UI/API (kept out of stored project data)."""
    assets = {a.get("id"): a for a in project.get("assets") or [] if a.get("kind") == "image"}
    videos = {a.get("id"): a for a in project.get("assets") or [] if a.get("kind") == "video"}
    lang = "zh" if str((project.get("brief") or {}).get("language") or "").lower().startswith("zh") else "en"
    from_url = lambda aid: "/api/video/asset/%s/%s" % (project.get("id"), aid) if aid else None
    video_assets = []
    for a in (project.get("assets") or []):
        if a.get("kind") != "video":
            continue
        err = _video_reference_error(a, project)
        video_assets.append({"asset_id": a.get("id"), "name": a.get("name") or "Video", "url": from_url(a.get("id")),
                             "duration": float(a.get("duration") or 0), "bytes": int(a.get("bytes") or 0),
                             "eligible": not bool(err), "reason": err})
    video_assets = video_assets[:40]
    image_ref_options = []
    audio_ref_options = []
    for a in (project.get("assets") or []):
        if a.get("kind") == "image":
            err = _image_reference_error(a, project)
            image_ref_options.append({"asset_id": a.get("id"), "name": a.get("name") or "Image", "url": from_url(a.get("id")),
                                      "eligible": not bool(err), "reason": err})
        elif a.get("kind") == "audio":
            err = _audio_reference_error(a, project)
            audio_ref_options.append({"asset_id": a.get("id"), "name": a.get("name") or "Audio", "url": from_url(a.get("id")),
                                      "duration": float(a.get("duration") or 0), "bytes": int(a.get("bytes") or 0),
                                      "eligible": not bool(err), "reason": err})
    image_ref_options = image_ref_options[:80]; audio_ref_options = audio_ref_options[:80]
    out = []
    for s in sorted((project.get("plan") or {}).get("scenes") or [], key=lambda x: int(x.get("index") or 0)):
        if _scene_uses_free(s):
            continue
        current_id = s.get("keyframe_asset_id") if s.get("keyframe_asset_id") in assets else None
        approved_id = s.get("keyframe_approved_asset_id") if s.get("keyframe_approved_asset_id") in assets else None
        ref_kind = _h3_reference_kind(s)
        video_id = s.get("h3_reference_video_asset_id") if s.get("h3_reference_video_asset_id") in videos else None
        video_approved_id = s.get("h3_reference_video_approved_asset_id") if s.get("h3_reference_video_approved_asset_id") in videos else None
        video_approved = bool(video_approved_id and not _video_reference_error(videos.get(video_approved_id), project))
        if ref_kind == "video":
            status = "approved" if video_approved else "none"
        elif approved_id and approved_id == current_id:
            status = "approved"
        elif current_id:
            status = "awaiting_review"
        else:
            status = "none"
        picture_status = "approved" if approved_id and approved_id == current_id else ("awaiting_review" if current_id else "none")
        candidates = []
        for aid in (s.get("keyframe_candidates") or []) + ([current_id] if current_id else []) + ([approved_id] if approved_id else []):
            if aid and aid in assets and aid not in candidates:
                candidates.append(aid)
        mode = _h3_anchor_mode(s)
        extra = _h3_extra_refs(project, s)
        has_extra = any(extra.values())
        effective_anchor = "reference" if (mode == "reference" or (ref_kind == "picture" and has_extra)) else "first_frame"
        prompt_mode = "reference_video" if ref_kind == "video" else effective_anchor
        cast_note = _cast_consistency_addendum(project, s, lang)
        extra_note = _h3_extra_ref_addendum(project, s, lang)
        preview = video_prompting.compose_h3_prompt(s, mode=prompt_mode, language=lang, cast_addendum=cast_note, reference_addendum=extra_note,
                                                     reference_index=(len(extra.get("images") or []) + 1 if ref_kind == "picture" and prompt_mode == "reference" else 1))
        base = video_prompting.shot_description(s, language=lang)
        generated = s.get("generation") if isinstance(s.get("generation"), dict) else {}
        has_video = _scene_has_video(project, s)
        shot = video_prompting.normalize_h3_shot(s.get("h3_shot"))
        out.append({
            "scene_id": s.get("id"), "index": int(s.get("index") or 0), "title": s.get("title") or "",
            "duration_sec": float(s.get("duration_sec") or 0), "language": lang,
            "status": status, "needs_remake": bool(s.get("video_needs_remake")),
            "reference_kind": ref_kind, "picture_status": picture_status, "cast_ids": list(s.get("cast_ids") or []),
            "video_asset_id": video_id, "video_approved_asset_id": video_approved_id if video_approved else None,
            "video_approved_at": s.get("h3_reference_video_approved_at") if video_approved else None,
            "video_url": from_url(video_approved_id if video_approved else video_id),
            "video_name": (videos.get(video_id) or videos.get(video_approved_id) or {}).get("name"),
            "video_duration": float((videos.get(video_approved_id) or videos.get(video_id) or {}).get("duration") or 0),
            "video_assets": video_assets,
            "extra_refs": {k: [{"asset_id": item["asset_id"], "purpose": item.get("purpose") or "",
                                  "name": (next((a for a in project.get("assets") or [] if a.get("id") == item["asset_id"]), {}) or {}).get("name") or item["asset_id"],
                                  "url": from_url(item["asset_id"]),
                                  "duration": float((next((a for a in project.get("assets") or [] if a.get("id") == item["asset_id"]), {}) or {}).get("duration") or 0)}
                                 for item in extra.get(k, [])] for k in ("images", "videos", "audios")},
            "extra_ref_options": {"images": image_ref_options, "videos": video_assets, "audios": audio_ref_options},
            "has_extra_refs": has_extra, "effective_anchor_mode": effective_anchor,
            "has_video": has_video, "quality_tier": s.get("quality_tier"),
            "has_final_video": bool(s.get("quality_tier") in ("final", "manim") or _scene_is_final_quality(project, s)),
            "current_asset_id": current_id, "approved_asset_id": approved_id,
            "approved_at": s.get("keyframe_approved_at"), "generated_at": s.get("keyframe_generated_at"),
            "current_url": from_url(current_id), "approved_url": from_url(approved_id),
            "candidates": [{"asset_id": aid, "url": from_url(aid), "name": assets[aid].get("name") or "Still",
                            "selected": aid == current_id, "approved": aid == approved_id} for aid in candidates],
            "image_prompt": str(s.get("image_prompt") or s.get("visual_prompt") or ""),
            "refine_prompt": str(s.get("keyframe_refine_note") or ""),
            "h3_anchor_mode": mode, "h3_prompt_mode": prompt_mode, "h3_prompt_preview": preview, "h3_base_preview": base, "h3_cast_consistency": cast_note,
            "h3_shot_present": bool(shot), "h3_shot": shot or {},
            "keyframe_revision": int(s.get("keyframe_revision") or 0),
            "generation_model": generated.get("model"), "generation_resolution": generated.get("resolution"),
        })
    return {"scenes": out, "total": len(out), "approved": sum(1 for x in out if x["status"] == "approved"),
            "awaiting_review": sum(1 for x in out if x["status"] == "awaiting_review"),
            "missing": sum(1 for x in out if x["status"] == "none"),
            "needs_remake": sum(1 for x in out if x["needs_remake"]),
            "gate": "A paid H3 video card requires an explicitly confirmed key picture OR key short video reference for its scene, plus explicit final Prompt/cast confirmation."}


def lookbook_action(project_id: str, action: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Confirm/select a still candidate or switch H3 anchor mode. Never starts a paid job."""
    payload = copy.deepcopy(payload) if isinstance(payload, dict) else {}
    action = str(action or "").strip().lower()

    def apply(project: dict[str, Any]) -> None:
        scene = _scene_for(project, payload.get("scene_id"))
        if _scene_uses_free(scene):
            raise VideoStudioError("This scene uses a free local renderer (Manim/HTML) and does not need a paid Still Lookbook picture.")
        idx = int(scene.get("index") or 0)
        if action == "select":
            aid = str(payload.get("asset_id") or ""); asset = next((a for a in project.get("assets") or [] if a.get("id") == aid and a.get("kind") == "image"), None)
            if not asset:
                raise VideoStudioError("That still image is not in this project's Media library.", kind="not_found")
            if aid == scene.get("keyframe_asset_id"):
                return
            if _scene_has_video(project, scene):
                scene["video_needs_remake"] = True
            cands = [a for a in (scene.get("keyframe_candidates") or []) if isinstance(a, str)]
            if aid not in cands:
                cands.append(aid)
            prev = scene.get("keyframe_asset_id")
            if prev and prev not in cands and any(a.get("id") == prev and a.get("kind") == "image" for a in project.get("assets") or []):
                cands.insert(0, prev)
            scene["keyframe_candidates"] = cands[-12:]
            scene["keyframe_asset_id"] = aid
            scene["keyframe_approved_asset_id"] = None
            scene["keyframe_status"] = "awaiting_review"
            _create_version_in(project, "Selected key picture candidate · Scene %d" % idx,
                               "Still Lookbook: selected candidate %s; explicit confirmation is still required." % asset.get("name"), "edit")
            _append_chat_in(project, "assistant", "已把 Scene %d 的另一个候选画面设为当前候选。请确认它后才会允许创建新的付费 H3 视频卡片。" % idx,
                            {"kind": "lookbook_select", "scene_id": scene.get("id"), "asset_id": aid})
            return
        if action == "approve":
            aid = str(payload.get("asset_id") or scene.get("keyframe_asset_id") or "")
            asset = next((a for a in project.get("assets") or [] if a.get("id") == aid and a.get("kind") == "image"), None)
            if not asset:
                raise VideoStudioError("Generate or select a key picture first, then confirm it.")
            prev_approved = str(scene.get("keyframe_approved_asset_id") or "")
            if prev_approved and prev_approved != aid and _scene_has_video(project, scene):
                scene["video_needs_remake"] = True
            scene["keyframe_asset_id"] = aid
            scene["keyframe_approved_asset_id"] = aid
            scene["keyframe_status"] = "approved"
            scene["keyframe_approved_at"] = _now()
            cands = [a for a in (scene.get("keyframe_candidates") or []) if isinstance(a, str)]
            if aid not in cands:
                cands.append(aid)
            scene["keyframe_candidates"] = cands[-12:]
            if "h3_anchor_mode" in payload:
                scene["h3_anchor_mode"] = "reference" if str(payload.get("h3_anchor_mode")).lower() == "reference" else "first_frame"
            _create_version_in(project, "Confirmed key picture · Scene %d" % idx,
                               "Still Lookbook: the user explicitly confirmed an approved still for H3 (%s anchor)." % _h3_anchor_mode(scene), "meta")
            _append_chat_in(project, "assistant", "已确认 Scene %d 的关键画面，将作为 H3 的%s依据。%s" % (
                idx, "参考图" if _h3_anchor_mode(scene) == "reference" else "首帧",
                " 原有视频已标记为需重做；不会自动发起付费重生成。" if scene.get("video_needs_remake") else " 现在可以创建付费 H3 视频卡片了。"),
                {"kind": "lookbook_approved", "scene_id": scene.get("id"), "asset_id": aid})
            return
        if action == "set_anchor_mode":
            mode = "reference" if str(payload.get("h3_anchor_mode") or payload.get("mode") or "").lower() == "reference" else "first_frame"
            if mode == _h3_anchor_mode(scene) and not payload.get("force"):
                return
            scene["h3_anchor_mode"] = mode
            _create_version_in(project, "H3 anchor mode · Scene %d" % idx,
                               "Still Lookbook: %s anchor (free planning change; no generation started)." % mode, "edit")
            return
        if action == "set_reference_kind":
            kind = "video" if str(payload.get("kind") or "").lower() == "video" else "picture"
            if kind == _h3_reference_kind(scene):
                return
            scene["h3_reference_kind"] = kind
            if kind == "picture" and any(_h3_extra_refs(project, scene).values()):
                scene["h3_anchor_mode"] = "reference"
            if _scene_has_video(project, scene):
                scene["video_needs_remake"] = True
            _create_version_in(project, "H3 reference source · Scene %d · %s" % (idx, kind),
                               "Still Lookbook: H3 reference source changed to %s (free planning change; no generation started)." % kind, "edit")
            return
        if action == "set_video_reference":
            aid = str(payload.get("asset_id") or payload.get("video_asset_id") or "")
            asset = next((a for a in project.get("assets") or [] if a.get("id") == aid), None)
            err = _video_reference_error(asset, project)
            if err:
                raise VideoStudioError("Key short video reference: " + err)
            prev = str(scene.get("h3_reference_video_approved_asset_id") or "")
            scene["h3_reference_kind"] = "video"
            scene["h3_reference_video_asset_id"] = aid
            scene["h3_reference_video_approved_asset_id"] = aid
            scene["h3_reference_video_approved_at"] = _now()
            if prev and prev != aid and _scene_has_video(project, scene):
                scene["video_needs_remake"] = True
            _create_version_in(project, "Confirmed key short video reference · Scene %d" % idx,
                               "Still Lookbook: the user explicitly confirmed video %s as the H3 reference_video for this scene." % (asset or {}).get("name"), "meta")
            _append_chat_in(project, "assistant", "已确认 Scene %d 使用关键短视频《%s》作为 H3 参考视频（reference_video）。它只作角色/动作/风格参考，不锁定首帧，也不会自动发起付费重生成。" % (idx, (asset or {}).get("name") or aid),
                            {"kind": "lookbook_video_reference_approved", "scene_id": scene.get("id"), "asset_id": aid})
            return
        if action in ("add_extra_reference", "remove_extra_reference"):
            kind_map = {"images": "image", "image": "images", "images": "images", "videos": "video", "video": "videos", "audios": "audio", "audio": "audios"}
            raw_kind = str(payload.get("kind") or "").strip().lower()
            key = {"image": "images", "images": "images", "video": "videos", "videos": "videos", "audio": "audios", "audios": "audios"}.get(raw_kind, "")
            expected = {"images": "image", "videos": "video", "audios": "audio"}.get(key, "")
            aid = str(payload.get("asset_id") or "")
            if not key or not aid:
                raise VideoStudioError("Choose a reference asset to add or remove.")
            refs = scene.get("h3_extra_refs") if isinstance(scene.get("h3_extra_refs"), dict) else {}
            refs = {k: [dict(x) if isinstance(x, dict) else {"asset_id": str(x), "purpose": ""} for x in (refs.get(k) or [])] for k in ("images", "videos", "audios")}
            if action == "remove_extra_reference":
                before = len(refs[key]); refs[key] = [x for x in refs[key] if str(x.get("asset_id")) != aid]
                if len(refs[key]) == before:
                    return
            else:
                asset = _asset_by_id(project, aid) if aid else None
                if not asset or asset.get("kind") != expected:
                    raise VideoStudioError("That asset is not a valid %s reference." % expected)
                err = _image_reference_error(asset, project) if key == "images" else (_video_reference_error(asset, project) if key == "videos" else _audio_reference_error(asset, project))
                if err:
                    raise VideoStudioError("Reference asset: " + err)
                purpose = str(payload.get("purpose") or "").strip()[:500]
                existing = next((x for x in refs[key] if str(x.get("asset_id")) == aid), None)
                if existing is not None:
                    if purpose: existing["purpose"] = purpose
                else:
                    refs[key].append({"asset_id": aid, "purpose": purpose})
            scene["h3_extra_refs"] = refs
            _validate_h3_reference_package(project, scene)
            if refs["images"] or refs["videos"] or refs["audios"]:
                if _h3_reference_kind(scene) == "picture" and _h3_anchor_mode(scene) != "reference":
                    scene["h3_anchor_mode"] = "reference"
                    _append_chat_in(project, "assistant", "已为 Scene %d 加入额外参考素材，并将主图模式切换为「参考图 reference_image」——首帧 first_frame 不能与其它参考图/视频/音频混用。你仍可在此处移除额外参考素材或切回首帧模式。" % idx,
                                    {"kind": "lookbook_reference_package_mode", "scene_id": scene.get("id"), "kind": "reference"})
            if _scene_has_video(project, scene):
                scene["video_needs_remake"] = True
            _create_version_in(project, ("Added" if action == "add_extra_reference" else "Removed") + " H3 extra reference · Scene %d" % idx,
                               "Reference package: %d extra image(s), %d video(s), %d audio(s)." % (len(refs["images"]), len(refs["videos"]), len(refs["audios"])), "edit")
            return
        raise VideoStudioError("Unknown Still Lookbook action.")
    _mutate_project(project_id, apply)
    return get_project(project_id)


def _project_quote(project: dict[str, Any]) -> dict[str, Any]:
    region = project.get("region") or "cn"
    plan = project.get("plan") or {}
    settings = project.get("settings") or {}
    scenes = plan.get("scenes") or []
    duration = float(plan.get("duration_sec") or sum(float(s.get("duration_sec") or 0) for s in scenes) or 0)
    manim_scenes = [s for s in scenes if _scene_uses_manim(s)]
    html_scenes = [s for s in scenes if _scene_uses_html(s)]
    paid_scenes = [s for s in scenes if not _scene_uses_free(s)]
    paid_duration = round(sum(float(s.get("duration_sec") or 0) for s in paid_scenes), 3)
    items: list[dict[str, Any]] = []
    caps = mm.get_capabilities(region)
    final_model = settings.get("video_model") if settings.get("video_model") in caps["video"] else next(iter(caps["video"]))
    final_res = settings.get("video_resolution")
    if final_res not in caps["video"][final_model]["resolutions"]:
        final_res = next(iter(caps["video"][final_model]["resolutions"]))
    all_full = mm.estimate_video_cost(region, final_model, final_res, duration)
    full = mm.estimate_video_cost(region, final_model, final_res, paid_duration)
    items.append({"id": "video-full", "label": "Full motion · %s %s" % (final_model, final_res),
                  "amount": full["amount"], "detail": "%.0f generated output seconds × per-second rate; Manim scenes excluded" % paid_duration})
    preview_model = settings.get("preview_model") if settings.get("preview_model") in caps["video"] else final_model
    preview_res = settings.get("preview_resolution")
    if preview_res not in caps["video"][preview_model]["resolutions"]:
        preview_res = next(iter(caps["video"][preview_model]["resolutions"]))
    preview = mm.estimate_video_cost(region, preview_model, preview_res, paid_duration)
    items.append({"id": "video-preview", "label": "Low-cost preview · %s %s" % (preview_model, preview_res),
                  "amount": preview["amount"], "detail": "Use for generated scenes' rough draft validation; Manim scenes excluded"})
    free_count = len(manim_scenes) + len(html_scenes)
    items.append({"id": "manim-free", "label": "Free local scenes · Manim / HTML motion",
                  "amount": 0.0, "detail": "%d Manim + %d HTML/GSAP scene(s) × 0 · rendered on this computer; no MiniMax video/image charge" % (len(manim_scenes), len(html_scenes))})
    spoken = "\n".join(l.get("text", "") for s in scenes for l in (s.get("lines") or []))
    tts_model = settings.get("tts_model") or "speech-2.8-turbo"
    if tts_model not in caps["speech"]:
        tts_model = next(iter(caps["speech"]))
    tts = mm.estimate_speech_cost(region, tts_model, spoken)
    items.append({"id": "speech", "label": "All dialogue / narration · %s" % tts_model,
                  "amount": tts["amount"], "detail": "%d billable characters (CJK counts as 2)" % mm.billable_chars(spoken)})
    img_model = settings.get("image_model") or "MiniMax-H3-Image"
    img_unit = caps["image"].get(img_model, {}).get("typical_image_price", 0.0)
    items.append({"id": "images", "label": "Keyframes / scene stills · %s" % img_model,
                  "amount": round(img_unit * len(paid_scenes), 4), "detail": "%d images for generated scenes, token-billed; rough estimate only" % len(paid_scenes)})
    clone_fee = caps["voice_fees"]["clone"]
    items.append({"id": "voice-clones", "label": "Optional voice cloning fee", "amount": clone_fee,
                  "detail": "Per cloned voice, only if you clone one; charged on first synthesis use"})
    total = round(sum(float(i["amount"] or 0) for i in items if i["id"] in ("video-full", "speech", "images")), 4)
    preview_total = round(sum(float(i["amount"] or 0) for i in items if i["id"] in ("video-preview", "speech", "images")), 4)
    saved_video = max(0.0, round(float(all_full.get("amount") or 0) - float(full.get("amount") or 0), 4))
    saved_images = round(float(img_unit or 0) * free_count, 4)
    notes = [
        "These are estimates in the project region's currency; actual charges come from provider usage.",
        "Reference images beyond the per-task free allowance and reference videos add charges not included here.",
        "For formula, derivation and etymology beats, local Manim vector animation replaces paid footage and keyframes at zero API cost. Narration TTS still applies.",
        "A legacy-account MiniMax Music generation is optional and not included; music uploads are free.",
    ]
    if free_count:
        notes.insert(2, "%d scene(s) are assigned to free local rendering (%d Manim, %d HTML/CSS/GSAP); their video/keyframe generation is excluded from this quote. Local rendering never submits a MiniMax task." % (free_count, len(manim_scenes), len(html_scenes)))
    if _tier_height(final_res) and _tier_height(final_res) < int((project.get("format") or {}).get("height") or 0):
        notes.insert(1, "The full-motion quote uses %s, which is below the project canvas and will be conformed (upscaled) on export. H3 2K is available for a sharper final at the higher per-second rate." % final_res)
    return {
        "currency": caps["currency"], "symbol": caps["symbol"], "region": region,
        "items": items, "total_amount": total, "preview_total_amount": preview_total,
        "duration_sec": duration, "scene_count": len(scenes),
        "manim_scene_count": len(manim_scenes),
        "html_scene_count": len(html_scenes),
        "free_scene_count": free_count,
        "manim_savings": {"amount": round(saved_video + saved_images, 4), "video": saved_video,
                           "images": saved_images, "currency": caps["currency"]},
        "notes": notes,
    }


# ---------------------------------------------------------------------------
# Timeline editing (shared by manual UI operations and Video Agent's tool proposals)
# ---------------------------------------------------------------------------

def _find_track(project: dict[str, Any], track_id: str) -> dict[str, Any]:
    for track in (project.get("timeline") or {}).get("tracks") or []:
        if track.get("id") == track_id:
            return track
    raise VideoStudioError("Track not found: %s" % track_id)


def _find_clip(project: dict[str, Any], clip_id: str) -> tuple[dict[str, Any], dict[str, Any], int]:
    for track in (project.get("timeline") or {}).get("tracks") or []:
        for i, clip in enumerate(track.get("clips") or []):
            if clip.get("id") == clip_id:
                return track, clip, i
    raise VideoStudioError("Clip not found: %s" % clip_id)


def _frame(project: dict[str, Any]) -> float:
    return 1.0 / max(1, int((project.get("format") or {}).get("fps") or 30))


def _quantize(project: dict[str, Any], seconds: float) -> float:
    fps = max(1, int((project.get("format") or {}).get("fps") or 30))
    return round(round(float(seconds or 0) * fps) / fps, 6)


def _new_clip_id() -> str:
    return _uid("clp_", 10)


def _clip_base(clip_id: str, start: float, duration: float) -> dict[str, Any]:
    return {"id": clip_id, "start": round(start, 6), "duration": round(duration, 6),
            "source_start": 0.0, "source_duration": round(duration, 6),
            "crop": {"x": 0.0, "y": 0.0, "w": 1.0, "h": 1.0},
            "fit": "cover", "opacity": 1.0, "volume": 1.0, "muted": False, "fade_in": 0.0, "fade_out": 0.0,
            "speed": 1.0, "pitch": 0.0, "brightness": 0.0, "contrast": 1.0, "saturation": 1.0,
            "zoom": 1.0, "pan_x": 0.0, "pan_y": 0.0, "transition_in": "none", "transition_out": "none",
            "transition_dur": 0.3, "freeze_at": None, "pip": False, "pip_width_pct": 32.0, "pip_x_pct": 64.0, "pip_y_pct": 6.0}


def _asset_by_id(project: dict[str, Any], asset_id: str) -> dict[str, Any]:
    for asset in project.get("assets") or []:
        if asset.get("id") == asset_id:
            return asset
    raise VideoStudioError("Asset not found: %s" % asset_id)


def _asset_duration(asset: dict[str, Any], fallback: float = 5.0) -> float:
    try:
        d = float(asset.get("duration") or 0)
        return d if d > 0 else float(fallback)
    except Exception:
        return float(fallback)


def _conform_warnings(project: dict[str, Any], asset: dict[str, Any]) -> list[str]:
    warns: list[str] = []
    fmt = project.get("format") or {}
    W, H = int(fmt.get("width") or 1920), int(fmt.get("height") or 1080)
    aw, ah = asset.get("width"), asset.get("height")
    if asset.get("kind") in ("video", "image") and aw and ah:
        try:
            aw, ah = int(aw), int(ah)
        except Exception:
            aw = ah = 0
        if aw and ah:
            if aw < W * 0.9 or ah < H * 0.9:
                warns.append("Source is %d×%d; conforming to the %d×%d canvas will upscale it and may look soft." % (aw, ah, W, H))
            src_ratio, dst_ratio = aw / ah, W / max(1, H)
            if abs(src_ratio - dst_ratio) / max(dst_ratio, 0.01) > 0.02:
                warns.append("Aspect ratio differs (%d:%d source vs project %s); the clip will be fitted/cropped to the project canvas." %
                             (aw, ah, _aspect_from_format(fmt)))
        if asset.get("fps") and abs(float(asset["fps"]) - float(fmt.get("fps") or 30)) > 0.1:
            warns.append("Frame rate differs (%s vs %s fps); export will conform it to the project rate." %
                         (asset["fps"], fmt.get("fps")))
    return warns


def _clip_time_factor(project: dict[str, Any], clip: dict[str, Any]) -> float:
    """Source seconds consumed per timeline second for speed-scaled audio/video clips."""
    kind = clip.get("asset_kind")
    if clip.get("asset_id"):
        try:
            kind = _asset_by_id(project, str(clip.get("asset_id"))).get("kind")
        except Exception:
            pass
    if kind in ("audio", "video") and clip.get("freeze_at") is None:
        return max(0.25, min(4.0, float(clip.get("speed") or 1.0)))
    return 1.0


def _clip_belongs_to_scene(project: dict[str, Any], scene: dict[str, Any], clip: dict[str, Any]) -> bool:
    if str(clip.get("scene_id") or "") == str(scene.get("id") or ""):
        return True
    aid = str(clip.get("asset_id") or "")
    if aid:
        for line in scene.get("lines") or []:
            if str(line.get("audio_asset_id") or "") == aid:
                return True
    return False


def _apply_scene_time_sync(project: dict[str, Any], clip: dict[str, Any], raw: dict[str, Any]) -> list[str]:
    """Scale one scene video clip by playback speed and keep its linked scene content coherent.

    All work is local/free (no provider call): linked Voice/audio clips get the same speed ratio,
    subtitles are re-timed (inside scaled by ratio, following cues shifted by the end delta),
    following scenes/clips ripple to close the gap, and plan scene timing is updated. Clips whose
    required local speed would exceed 0.25×–4× are left intact and reported as needing paid re-sync.
    """
    warnings: list[str] = []
    tracks = (project.get("timeline") or {}).get("tracks") or []
    scene = _scene_for(project, str(clip.get("scene_id") or "")) if clip.get("scene_id") else None
    old_start = float(clip.get("start") or 0); old_dur = float(clip.get("duration") or 0)
    old_end = old_start + old_dur
    new_start = _quantize(project, float(raw.get("start") if raw.get("start") is not None else old_start))
    new_dur = _quantize(project, float(raw.get("duration") if raw.get("duration") is not None else old_dur))
    if new_start < 0:
        raise VideoStudioError("Clip start cannot be negative.")
    if new_dur < _frame(project) or old_dur <= 0:
        raise VideoStudioError("Clip duration cannot be shorter than one frame.")
    new_end = new_start + new_dur
    ratio = new_dur / old_dur
    delta = new_end - old_end
    linked: list[tuple[dict[str, Any], dict[str, Any]]] = []
    linked_ids: set[str] = set()
    if scene is not None:
        for tr in tracks:
            for c in tr.get("clips") or []:
                if c is clip or c.get("id") == clip.get("id"):
                    continue
                if _clip_belongs_to_scene(project, scene, c):
                    linked.append((tr, c)); linked_ids.add(str(c.get("id") or ""))
        for tr, c in linked:
            if tr.get("locked"):
                raise VideoStudioError("Track “%s” is locked, so Scene %s cannot be synced as a whole. Unlock it or turn off linked scene sync." % (tr.get("name") or tr.get("id"), int(scene.get("index") or 0)), kind="conflict")
    # Primary video clip.
    primary_speed = None
    if clip.get("asset_id"):
        kind = _asset_by_id(project, str(clip.get("asset_id"))).get("kind")
        if (kind == "audio" or (kind == "video" and clip.get("freeze_at") is None)):
            old_sp = max(0.25, min(4.0, float(clip.get("speed") or 1.0)))
            req = float(raw.get("speed") if raw.get("speed") is not None else old_sp * old_dur / new_dur)
            primary_speed = round(max(0.25, min(4.0, req)), 3)
            clip["speed"] = primary_speed
    clip["start"] = new_start; clip["duration"] = new_dur
    if clip.get("asset_id"):
        clip["source_duration"] = new_dur
    voice_synced = 0; other_synced = 0; unsynced: list[dict[str, Any]] = []
    for tr, c in linked:
        old_cs = float(c.get("start") or 0); old_cd = float(c.get("duration") or 0)
        rel = old_cs - old_start
        target_start = max(0.0, new_start + rel * ratio)
        target_dur = _quantize(project, old_cd * ratio)
        if target_dur < _frame(project): target_dur = _frame(project)
        kind = None
        if c.get("asset_id"):
            try: kind = _asset_by_id(project, str(c.get("asset_id"))).get("kind")
            except Exception: kind = c.get("asset_kind")
        timed = kind == "audio" or (kind == "video" and c.get("freeze_at") is None)
        if timed:
            old_sp = max(0.25, min(4.0, float(c.get("speed") or 1.0)))
            req_sp = old_sp / ratio
            if req_sp < 0.25 - 1e-6 or req_sp > 4.0 + 1e-6:
                # Local FFmpeg scaling cannot reach the required speed: leave it untouched and report.
                unsynced.append({"clip_id": c.get("id"), "name": c.get("name") or c.get("id"), "required_speed": round(req_sp, 3),
                                 "scene_id": scene.get("id") if scene else None})
                warnings.append("Not auto-scaled %s: needs %.2fx which is outside the free local 0.25x-4x range; a paid re-generation request is needed." % (c.get("name") or c.get("id"), req_sp))
                continue
            c["speed"] = round(req_sp, 3)
        c["start"] = _quantize(project, target_start); c["duration"] = target_dur
        if c.get("asset_id"):
            c["source_duration"] = target_dur
        if tr.get("type") == "audio": voice_synced += 1
        else: other_synced += 1
    # Subtitles: affine time mapping inside the edited scene; shift following cues by the end delta.
    cue_changed = 0
    sub = project.get("subtitles") if isinstance(project.get("subtitles"), dict) else None
    if sub is not None and isinstance(sub.get("cues"), list):
        for cue in sub["cues"]:
            try:
                cs, ce = float(cue.get("start") or 0), float(cue.get("end") or 0)
            except Exception:
                continue
            if old_start - 0.001 <= cs < old_end - 0.001:
                ns = max(0.0, new_start + (cs - old_start) * ratio)
                ne = max(ns + 0.02, new_start + (ce - old_start) * ratio)
                cue["start"] = round(ns, 3); cue["end"] = round(ne, 3); cue_changed += 1
            elif cs >= old_end - 0.001 and abs(delta) > 1e-6:
                cue["start"] = round(max(0.0, cs + delta), 3); cue["end"] = round(max(0.04, ce + delta), 3); cue_changed += 1
        sub["cues"].sort(key=lambda c: (float(c.get("start") or 0), float(c.get("end") or 0)))
        sub["updated_at"] = _now()
    # Ripple following scenes/clips so the whole film stays contiguous after a duration change.
    if scene is not None:
        if abs(delta) > 1e-6:
            scenes = (project.get("plan") or {}).get("scenes") or []
            for s in scenes:
                if s is scene: continue
                try:
                    if int(s.get("index") or 0) > int(scene.get("index") or 0) and float(s.get("start_sec") or 0) >= old_end - 0.001:
                        s["start_sec"] = round(float(s.get("start_sec") or 0) + delta, 3)
                        s["end_sec"] = round(float(s.get("end_sec") or 0) + delta, 3)
                except Exception:
                    continue
            for tr in tracks:
                for c in tr.get("clips") or []:
                    if c is clip or str(c.get("id") or "") in linked_ids:
                        continue
                    try:
                        if float(c.get("start") or 0) >= old_end - 0.001:
                            c["start"] = round(float(c["start"]) + delta, 6)
                    except Exception:
                        continue
        scene["start_sec"] = round(new_start, 3); scene["duration_sec"] = round(new_dur, 3); scene["end_sec"] = round(new_end, 3)
        scenes = (project.get("plan") or {}).get("scenes") or []
        if scenes:
            project["plan"]["duration_sec"] = round(max(float(s.get("end_sec") or 0) for s in scenes), 3)
    return warnings


def _apply_ops_to_timeline(project: dict[str, Any], ops: list[dict[str, Any]]) -> list[str]:
    if not isinstance(ops, list) or not ops:
        raise VideoStudioError("A change must contain at least one editing operation.")
    if len(ops) > 120:
        raise VideoStudioError("Too many operations in one change (max 120).")
    tracks = (project.setdefault("timeline", {})).setdefault("tracks", [])
    if not tracks:
        project["timeline"]["tracks"] = [
            {"id": tid, "name": name, "type": ttype, "locked": False, "clips": []}
            for tid, name, ttype in TRACK_DEFS
        ]
    warnings: list[str] = []
    min_dur = _frame(project)
    for raw in ops:
        if not isinstance(raw, dict):
            raise VideoStudioError("Invalid editing operation.")
        op = str(raw.get("op") or raw.get("type") or "").strip()
        # Locked tracks reject edits until explicitly unlocked. Moving/copying is also a timeline edit.
        mutating_clip_ops = {"split", "trim", "move", "crop", "set_props", "props", "update", "delete", "duplicate", "swap_asset", "freeze_frame", "ripple_delete", "scale_clip", "time_scale_scene"}
        if op in mutating_clip_ops and raw.get("clip_id"):
            try:
                _lock_tr, _lock_clip, _lock_i = _find_clip(project, str(raw.get("clip_id") or ""))
                if _lock_tr.get("locked"):
                    raise VideoStudioError("Track “%s” is locked. Unlock it before editing this clip." % (_lock_tr.get("name") or _lock_tr.get("id")))
            except VideoStudioError:
                raise
        if op == "add_title" and _find_track(project, "titles").get("locked"):
            raise VideoStudioError("The Titles track is locked. Unlock it first.")
        if op in ("add_clip", "paste_clip") and raw.get("track_id") and _find_track(project, str(raw.get("track_id"))).get("locked"):
            raise VideoStudioError("That track is locked. Unlock it first.")
        if op in ("close_gaps", "set_track", "move_track") and raw.get("track_id"):
            _tr_tmp = _find_track(project, str(raw.get("track_id")))
            if _tr_tmp.get("locked") and op == "close_gaps":
                raise VideoStudioError("That track is locked. Unlock it first.")
        if op == "split":
            track, clip, idx = _find_clip(project, str(raw.get("clip_id") or ""))
            at = _quantize(project, float(raw.get("at") or 0))
            old_start, old_dur = float(clip["start"]), float(clip["duration"])
            local = round(at - old_start, 6)
            if local <= 0.001 or local >= old_dur - 0.001:
                raise VideoStudioError("Move the playhead inside the clip before splitting.")
            right = copy.deepcopy(clip)
            right["id"] = _new_clip_id()
            left_dur = _quantize(project, local)
            right_start = _quantize(project, old_start + left_dur)
            right["start"] = right_start
            right["duration"] = _quantize(project, old_dur - left_dur)
            if right.get("asset_id"):
                right["source_start"] = round(float(clip.get("source_start") or 0) + left_dur * _clip_time_factor(project, clip), 6)
                right["source_duration"] = right["duration"]
            clip["duration"] = left_dur
            if clip.get("asset_id"):
                clip["source_duration"] = left_dur
            track["clips"].insert(idx + 1, right)
        elif op == "trim":
            _track, clip, _idx = _find_clip(project, str(raw.get("clip_id") or ""))
            edge = str(raw.get("edge") or "end")
            delta = _quantize(project, float(raw.get("delta") or 0))
            factor = _clip_time_factor(project, clip)
            if edge == "start":
                if clip["duration"] - delta < min_dur:
                    raise VideoStudioError("That trim would remove the whole clip.")
                if delta < 0 and float(clip["start"]) + delta < 0:
                    raise VideoStudioError("The clip cannot start before zero.")
                if clip.get("asset_id") and float(clip.get("source_start") or 0) + delta * factor < 0:
                    raise VideoStudioError("The source does not have enough handle before this clip.")
                clip["start"] = round(float(clip["start"]) + delta, 6)
                clip["duration"] = _quantize(project, float(clip["duration"]) - delta)
                if clip.get("asset_id"):
                    clip["source_start"] = round(float(clip.get("source_start") or 0) + max(0.0, delta) * factor, 6)
                    clip["source_duration"] = clip["duration"]
            elif edge == "end":
                new_dur = _quantize(project, float(clip["duration"]) - delta)
                if new_dur < min_dur:
                    raise VideoStudioError("That trim would make the clip shorter than one frame.")
                clip["duration"] = new_dur
                if clip.get("asset_id"):
                    clip["source_duration"] = new_dur
            else:
                raise VideoStudioError("Trim edge must be start or end.")
        elif op == "move":
            _track, clip, _idx = _find_clip(project, str(raw.get("clip_id") or ""))
            new_start = _quantize(project, float(raw.get("start") or 0))
            if new_start < 0:
                raise VideoStudioError("Clip start cannot be negative.")
            clip["start"] = new_start
        elif op == "scale_clip":
            # Edge/resize gesture: for audio and non-frozen video this is time-scaling
            # (fast-forward / slow-motion), preserving the entire retained source span,
            # NOT trimming. source_start stays fixed so no source content is discarded.
            _track, clip, _idx = _find_clip(project, str(raw.get("clip_id") or ""))
            start = _quantize(project, float(raw.get("start") if raw.get("start") is not None else clip.get("start") or 0))
            dur = _quantize(project, float(raw.get("duration") if raw.get("duration") is not None else clip.get("duration") or 0))
            if start < 0:
                raise VideoStudioError("Clip start cannot be negative.")
            if dur < min_dur:
                raise VideoStudioError("Clip duration cannot be shorter than one frame.")
            asset = _asset_by_id(project, str(clip.get("asset_id") or "")) if clip.get("asset_id") else None
            kind = (asset or {}).get("kind")
            time_scaled = kind == "audio" or (kind == "video" and clip.get("freeze_at") is None)
            if time_scaled:
                speed = max(0.25, min(4.0, float(raw.get("speed") if raw.get("speed") is not None else clip.get("speed") or 1.0)))
                clip["speed"] = round(speed, 3)
            clip["start"] = start
            clip["duration"] = dur
            if clip.get("asset_id"):
                clip["source_duration"] = dur
        elif op == "crop":
            _track, clip, _idx = _find_clip(project, str(raw.get("clip_id") or ""))
            crop = raw.get("crop") if isinstance(raw.get("crop"), dict) else raw
            x = float(crop.get("x") if crop.get("x") is not None else 0.0)
            y = float(crop.get("y") if crop.get("y") is not None else 0.0)
            w = float(crop.get("w") if crop.get("w") is not None else crop.get("width") if crop.get("width") is not None else 1.0)
            h = float(crop.get("h") if crop.get("h") is not None else crop.get("height") if crop.get("height") is not None else 1.0)
            if min(x, y, w, h) < 0 or w < 0.05 or h < 0.05 or x + w > 1.001 or y + h > 1.001:
                raise VideoStudioError("Crop must stay inside the frame and be at least 5% wide/tall.")
            clip["crop"] = {"x": round(x, 5), "y": round(y, 5), "w": round(w, 5), "h": round(h, 5)}
            if raw.get("fit") in ("cover", "contain"):
                clip["fit"] = raw["fit"]
        elif op == "time_scale_scene":
            _track, clip, _idx = _find_clip(project, str(raw.get("clip_id") or ""))
            warnings += _apply_scene_time_sync(project, clip, raw)
        elif op in ("set_props", "props", "update"):
            _track, clip, _idx = _find_clip(project, str(raw.get("clip_id") or ""))
            props = raw.get("props") if isinstance(raw.get("props"), dict) else raw
            if "opacity" in props:
                clip["opacity"] = max(0.0, min(1.0, float(props["opacity"])))
            if "volume" in props:
                clip["volume"] = max(0.0, min(4.0, float(props["volume"])))
            if props.get("fit") in ("cover", "contain", "blur"):
                clip["fit"] = props["fit"]
            if "muted" in props:
                clip["muted"] = bool(props["muted"])
            for key, lo, hi in (("fade_in", 0.0, 30.0), ("fade_out", 0.0, 30.0), ("fade duration", 0.0, 30.0)):
                if key == "fade duration": continue
                if key in props:
                    clip[key] = round(max(lo, min(hi, float(props[key] or 0.0))), 3)
            if "speed" in props:
                clip["speed"] = round(max(0.25, min(4.0, float(props["speed"] or 1.0))), 3)
            if "pitch" in props:
                clip["pitch"] = round(max(-12.0, min(12.0, float(props["pitch"] or 0.0))), 2)
            for key, lo, hi, dflt in (("brightness", -1.0, 1.0, 0.0), ("contrast", 0.2, 2.5, 1.0), ("saturation", 0.0, 3.0, 1.0),
                                      ("zoom", 1.0, 4.0, 1.0), ("pan_x", -1.0, 1.0, 0.0), ("pan_y", -1.0, 1.0, 0.0),
                                      ("transition_dur", 0.05, 2.0, 0.3), ("pip_width_pct", 10.0, 80.0, 32.0),
                                      ("pip_x_pct", 0.0, 90.0, 64.0), ("pip_y_pct", 0.0, 90.0, 6.0)):
                if key in props:
                    clip[key] = round(max(lo, min(hi, float(props[key] if props[key] is not None else dflt))), 3)
            for key in ("transition_in", "transition_out"):
                if key in props:
                    val = str(props[key] or "none").strip().lower()
                    clip[key] = val if val in ("none", "fade", "slide", "wipe") else "none"
            if "freeze_at" in props:
                if props["freeze_at"] in (None, "", False):
                    clip["freeze_at"] = None
                else:
                    clip["freeze_at"] = round(max(0.0, float(props["freeze_at"])), 3)
            if "pip" in props:
                clip["pip"] = bool(props["pip"])
            if "name" in props and str(props["name"]).strip():
                clip["name"] = str(props["name"]).strip()[:160]
            if "text" in props and _track.get("type") == "title":
                clip["text"] = str(props["text"] or "")[:4000]
            if "style" in props and isinstance(props["style"], dict) and _track.get("type") == "title":
                style = {}
                for k in ("position", "font_weight", "color", "background"):
                    if k in props["style"]:
                        style[k] = props["style"][k]
                if "size_ratio" in props["style"]:
                    style["size_ratio"] = max(0.025, min(0.24, float(props["style"]["size_ratio"])))
                clip["style"] = {**(clip.get("style") or {}), **style}
        elif op == "delete":
            track, _clip, idx = _find_clip(project, str(raw.get("clip_id") or ""))
            track["clips"].pop(idx)
        elif op == "duplicate":
            track, clip, idx = _find_clip(project, str(raw.get("clip_id") or ""))
            new = copy.deepcopy(clip); new["id"] = _new_clip_id()
            new["start"] = _quantize(project, float(raw.get("start") if raw.get("start") is not None else float(clip["start"]) + float(clip["duration"])))
            track["clips"].insert(idx + 1, new)
        elif op == "add_title":
            track = _find_track(project, "titles")
            start = _quantize(project, float(raw.get("start") or 0))
            dur = max(min_dur, _quantize(project, float(raw.get("duration") or 3)))
            text = str(raw.get("text") or "").strip()
            if not text:
                raise VideoStudioError("Title text cannot be empty.")
            clip = _clip_base(_new_clip_id(), start, dur)
            clip.update({"name": str(raw.get("name") or text.replace("\n", " ")[:60]), "text": text[:4000],
                         "style": {**{"position": "center", "size_ratio": 0.085, "font_weight": "bold",
                                      "color": "#ffffff", "background": "rgba(12,14,18,0.66)"},
                                   **(raw.get("style") or {})}})
            track["clips"].append(clip)
        elif op == "add_clip":
            track_id = str(raw.get("track_id") or "")
            track = _find_track(project, track_id)
            asset = _asset_by_id(project, str(raw.get("asset_id") or ""))
            if track["type"] == "video" and asset.get("kind") not in ("video", "image", "export"):
                raise VideoStudioError("Only video or image assets can be placed on the video track.")
            if track["type"] == "audio" and asset.get("kind") not in ("audio", "video"):
                raise VideoStudioError("Only audio assets can be placed on an audio track.")
            start = _quantize(project, float(raw.get("start") or 0))
            if start < 0:
                raise VideoStudioError("Clip start cannot be negative.")
            dur = _quantize(project, float(raw.get("duration") or _asset_duration(asset)))
            if dur < min_dur:
                raise VideoStudioError("That clip is shorter than one frame.")
            clip = _clip_base(_new_clip_id(), start, dur)
            clip.update({"asset_id": asset["id"], "asset_kind": asset.get("kind"),
                         "name": str(raw.get("name") or asset.get("name") or "Clip"),
                         "volume": float(raw.get("volume") if raw.get("volume") is not None else (0.18 if track["id"] == "music" else 1.0))})
            if raw.get("scene_id"):
                clip["scene_id"] = str(raw["scene_id"])
            track["clips"].append(clip)
            warnings += _conform_warnings(project, asset)
        elif op == "swap_asset":
            track, clip, _idx = _find_clip(project, str(raw.get("clip_id") or ""))
            asset = _asset_by_id(project, str(raw.get("asset_id") or ""))
            if track["type"] == "video" and asset.get("kind") not in ("video", "image", "export"):
                raise VideoStudioError("Choose a video or image asset for a video clip.")
            if track["type"] == "audio" and asset.get("kind") not in ("audio", "video"):
                raise VideoStudioError("Choose an audio asset for an audio clip.")
            clip["asset_id"] = asset["id"]; clip["asset_kind"] = asset.get("kind")
            clip["source_start"] = 0.0
            adur = _asset_duration(asset, float(clip.get("duration") or 1.0))
            if adur + 0.001 < float(clip["duration"]):
                warnings.append("New media is only %.2fs; the clip was trimmed from %.2fs to %.2fs." %
                                (adur, float(clip["duration"]), adur))
                clip["duration"] = _quantize(project, max(min_dur, adur))
            clip["source_duration"] = clip["duration"]
            clip["name"] = asset.get("name") or clip.get("name") or "Clip"
            clip["freeze_at"] = None
            warnings += _conform_warnings(project, asset)
        elif op == "set_track_lock":
            track = _find_track(project, str(raw.get("track_id") or ""))
            track["locked"] = bool(raw.get("locked"))
        elif op == "set_track":
            track = _find_track(project, str(raw.get("track_id") or ""))
            if "name" in raw and str(raw.get("name") or "").strip():
                track["name"] = str(raw["name"]).strip()[:60]
            for key in ("hidden", "muted", "locked"):
                if key in raw:
                    track[key] = bool(raw[key])
        elif op == "move_track":
            track = _find_track(project, str(raw.get("track_id") or ""))
            idx = tracks.index(track)
            delta = -1 if str(raw.get("direction") or "up") == "up" else 1
            j = max(0, min(len(tracks) - 1, idx + delta))
            if j != idx:
                tracks[idx], tracks[j] = tracks[j], tracks[idx]
        elif op == "paste_clip":
            track = _find_track(project, str(raw.get("track_id") or ""))
            src = raw.get("clip") if isinstance(raw.get("clip"), dict) else {}
            asset = _asset_by_id(project, str(src.get("asset_id") or ""))
            if track["type"] == "video" and asset.get("kind") not in ("video", "image", "export"):
                raise VideoStudioError("Only video or image assets can be pasted on a video track.")
            if track["type"] == "audio" and asset.get("kind") not in ("audio", "video"):
                raise VideoStudioError("Only audio assets can be pasted on an audio track.")
            if track["type"] == "title":
                raise VideoStudioError("Use the Add title action for title overlays.")
            clip = _clip_base(_new_clip_id(), float(raw.get("start") or 0), max(min_dur, _quantize(project, float(src.get("duration") or _asset_duration(asset)))))
            allowed = ("asset_id", "asset_kind", "name", "source_start", "source_duration", "crop", "fit", "opacity", "volume",
                       "muted", "fade_in", "fade_out", "speed", "pitch", "brightness", "contrast", "saturation", "zoom", "pan_x", "pan_y",
                       "transition_in", "transition_out", "transition_dur", "freeze_at", "pip", "pip_width_pct", "pip_x_pct", "pip_y_pct", "scene_id")
            clip.update({k: copy.deepcopy(src[k]) for k in allowed if k in src})
            clip["asset_id"] = asset["id"]; clip["asset_kind"] = asset.get("kind"); clip["start"] = _quantize(project, max(0.0, float(raw.get("start") or 0)))
            clip["duration"] = _quantize(project, max(min_dur, float(src.get("duration") or clip["duration"])))
            clip["name"] = str(src.get("name") or asset.get("name") or "Clip")
            track["clips"].append(clip)
            warnings += _conform_warnings(project, asset)
        elif op == "ripple_delete":
            track, clip, idx = _find_clip(project, str(raw.get("clip_id") or ""))
            start = float(clip.get("start") or 0); dur = float(clip.get("duration") or 0)
            track["clips"].pop(idx)
            for c in track["clips"]:
                if float(c.get("start") or 0) > start + 0.001:
                    c["start"] = round(max(0.0, float(c["start"]) - dur), 6)
        elif op == "close_gaps":
            track = _find_track(project, str(raw.get("track_id") or ""))
            ordered = sorted(track.get("clips") or [], key=lambda c: (float(c.get("start") or 0), float(c.get("duration") or 0)))
            cursor = 0.0
            for c in ordered:
                c["start"] = round(cursor, 6); cursor += float(c.get("duration") or 0)
            track["clips"] = ordered
        elif op == "freeze_frame":
            track, clip, _idx = _find_clip(project, str(raw.get("clip_id") or ""))
            asset = _asset_by_id(project, str(clip.get("asset_id") or ""))
            if asset.get("kind") != "video":
                raise VideoStudioError("Freeze frame applies to video clips only.")
            try:
                at = max(0.0, min(float(clip.get("duration") or 0.1), float(raw.get("at") if raw.get("at") is not None else 0.0)))
            except Exception:
                at = 0.0
            clip["freeze_at"] = round(at, 3)
        elif op == "set_layout":
            layout = project.setdefault("layout", {"caption_band_pct": 20.0, "band_background": "#000000"})
            if "caption_band_pct" in raw:
                layout["caption_band_pct"] = round(max(0.0, min(40.0, float(raw["caption_band_pct"]))), 2)
            layout["band_background"] = "#000000"
            warnings.append("Caption band changed. Re-render free Manim/HTML scenes or use Platform delivery so their content is laid out above the new band height.")
        elif op == "set_mix":
            mix = project.setdefault("mix", {"auto_duck": False, "normalize_loudness": False, "target_lufs": -14.0, "duck_gain": 0.2})
            for key in ("auto_duck", "normalize_loudness"):
                if key in raw: mix[key] = bool(raw[key])
            if "target_lufs" in raw: mix["target_lufs"] = round(max(-24.0, min(-10.0, float(raw["target_lufs"]))), 2)
            if "duck_gain" in raw: mix["duck_gain"] = round(max(0.05, min(0.8, float(raw["duck_gain"]))), 3)
        else:
            raise VideoStudioError("Unknown editing operation: %s" % op)
    return warnings


def edit_project(project_id: str, ops: list[dict[str, Any]], *, label: str = "Edited timeline",
                 source: str = "user") -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        warnings = _apply_ops_to_timeline(project, ops)
        _create_version_in(project, label, "Timeline edit · %d operation%s" %
                           (len(ops), "" if len(ops) == 1 else "s"), "edit")
        if source == "director":
            _append_chat_in(project, "assistant", "已完成本地时间线编辑，未调用任何付费模型。你可以在 Versions 里恢复任意旧版本。",
                            {"kind": "edit_applied"})
        return warnings
    _mutate_project(project_id, lambda p: apply(p))
    return get_project(project_id)


def propose_edit(project_id: str, ops: list[dict[str, Any]], title: str, summary: str = "") -> dict[str, Any]:
    """Create a pending, zero-cost edit proposal from Video Agent."""
    def build(project: dict[str, Any]) -> dict[str, Any]:
        probe = copy.deepcopy(project)
        warnings = _apply_ops_to_timeline(probe, ops)
        return _store_proposal(project, {
            "kind": "edit", "title": title, "summary": summary or "Local timeline edit · no model cost",
            "params": {"operations": copy.deepcopy(ops), "label": title or "Video Agent edit"},
            "cost": {"amount": 0, "currency": mm.currency(project.get("region") or "cn"),
                     "symbol": mm.symbol(project.get("region") or "cn"), "approximate": True,
                     "label": "Local only · no API charge"},
            "warnings": warnings, "region": project.get("region") or "cn", "source": "director",
        })
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        proposal = build(project)
        _write_project_unlocked(project)
        return copy.deepcopy(proposal)


# ---------------------------------------------------------------------------
# Asset storage and uploads
# ---------------------------------------------------------------------------

def resolve_asset_path(project_id: str, asset_id: str) -> Path:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        asset = _asset_by_id(project, asset_id)
        base = _project_dir(project_id).resolve()
        path = (base / str(asset.get("file") or "")).resolve()
        if path != base and base not in path.parents:
            raise VideoStudioError("Asset path is outside the project folder.", kind="security")
        if not path.is_file():
            raise VideoStudioError("Asset file is missing.", kind="not_found", status=404)
        return path


def _mime_to_ext(name: str, mime: str | None) -> str:
    ext = Path(str(name or "")).suffix.lower()
    if ext and re.match(r"^\.[a-z0-9]{1,8}$", ext):
        return ext
    if mime:
        guessed = mimetypes.guess_extension(mime.split(";")[0].strip()) or ""
        if guessed:
            return guessed
    return ".bin"


def _metadata_for_asset(path: Path, kind: str) -> dict[str, Any]:
    try:
        import video_media
        info = video_media.probe_media(path)
        return info
    except Exception:
        return {"duration": None if kind in ("image",) else 0.0, "width": None, "height": None,
                "fps": None, "has_video": kind in ("video", "image"), "has_audio": kind in ("audio", "video"),
                "kind": kind, "bytes": path.stat().st_size if path.exists() else 0}


def _store_asset_path(project: dict[str, Any], src: Path, *, kind: str, name: str, ext: str,
                      provenance: dict[str, Any] | None = None, move: bool = False,
                      persist: bool = True, role: str | None = None) -> dict[str, Any]:
    asset_id = _uid("ast_", 12)
    ext = ext if ext.startswith(".") else "." + ext
    dest_rel = "assets/%s%s" % (asset_id, ext)
    dest = _project_dir(project["id"]) / dest_rel
    dest.parent.mkdir(parents=True, exist_ok=True)
    if move:
        shutil.move(str(src), str(dest))
    else:
        shutil.copyfile(src, dest)
    info = _metadata_for_asset(dest, kind)
    asset = {
        "id": asset_id, "kind": kind, "name": _safe_name(name, kind), "file": dest_rel,
        "bytes": dest.stat().st_size,
        "width": info.get("width"), "height": info.get("height"),
        "duration": info.get("duration"), "fps": info.get("fps"),
        "has_audio": bool(info.get("has_audio")),
        "created_at": _now(), "provenance": provenance or {"source": "local"},
        "role": role or kind,
    }
    if persist:
        project.setdefault("assets", []).append(asset)
    return asset


def _store_asset_bytes(project: dict[str, Any], data: bytes, *, kind: str, name: str, ext: str,
                       provenance: dict[str, Any] | None = None, role: str | None = None) -> dict[str, Any]:
    temp_dir = data_dir() / "tmp"
    temp_dir.mkdir(exist_ok=True)
    tmp = temp_dir / (_uid("blob_", 12) + ext)
    tmp.write_bytes(data)
    try:
        return _store_asset_path(project, tmp, kind=kind, name=name, ext=ext,
                                 provenance=provenance, move=True, role=role)
    finally:
        try:
            tmp.unlink()
        except OSError:
            pass


def add_uploaded_asset(project_id: str, *, kind: str, name: str, data: bytes,
                       mime: str | None = None) -> dict[str, Any]:
    """Store a user file locally. Does not upload it to MiniMax until an approved action."""
    if not isinstance(data, (bytes, bytearray)) or len(data) == 0:
        raise VideoStudioError("The uploaded file is empty.")
    kind = str(kind or "video").lower()
    limits = {"video": 250 * 1024 * 1024, "music": 80 * 1024 * 1024, "audio": 80 * 1024 * 1024,
              "voice_sample": 20 * 1024 * 1024, "image": 30 * 1024 * 1024, "photo": 30 * 1024 * 1024}
    if kind not in limits:
        raise VideoStudioError("Unsupported upload kind.")
    if len(data) > limits[kind]:
        raise VideoStudioError("That file is larger than the %d MB limit for this input." % (limits[kind] // (1024 * 1024)))
    ext = _mime_to_ext(name, mime)
    allowed = {
        "video": (".mp4", ".mov", ".m4v", ".webm", ".mkv"),
        "music": (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg"),
        "audio": (".mp3", ".wav", ".m4a", ".aac", ".flac", ".ogg", ".mp4"),
        "voice_sample": (".mp3", ".m4a", ".wav"),
        "image": (".png", ".jpg", ".jpeg", ".webp", ".gif"),
        "photo": (".png", ".jpg", ".jpeg", ".webp", ".heic", ".heif"),
    }[kind]
    if ext not in allowed:
        raise VideoStudioError("Unsupported %s format (%s). Accepted: %s" % (kind, ext, ", ".join(allowed)))
    hints: list[str] = []
    warnings: list[str] = []

    def apply(project: dict[str, Any]) -> dict[str, Any]:
        store_kind = "audio" if kind in ("music", "audio", "voice_sample") else "image" if kind in ("image", "photo") else "video"
        role = {"voice_sample": "voice_sample", "music": "music", "photo": "reference_photo"}.get(kind, kind)
        if ext in (".heic", ".heif"):
            raise VideoStudioError("HEIC/HEIF needs conversion to JPG or PNG before local preview. Export it as JPG and upload again.")
        asset = _store_asset_bytes(project, bytes(data), kind=store_kind, name=name or ("Clip" + ext),
                                   ext=ext, provenance={"source": "upload"}, role=role)
        dur = float(asset.get("duration") or 0)
        if kind == "voice_sample":
            if dur and not (10.0 <= dur <= 300.0):
                _remove_asset_unlocked(project, asset["id"])
                raise VideoStudioError("Voice cloning audio must be 10 seconds to 5 minutes. This file is %.1f seconds." % dur)
            hints.extend(["Use one clean speaker, no music; 15–30 seconds is usually enough.",
                          "The cloned voice is removed by MiniMax after 7 days without a TTS call. Keep the source and refresh before expiry.",
                          "Only clone your own voice or a voice whose owner has given explicit permission."])
        elif kind in ("music", "audio"):
            hints.extend(["Uploaded audio stays local until you add it to a paid request or publish the project.",
                          "Check that you have the right to use this recording in your video."])
        elif kind in ("image", "photo"):
            W, H = asset.get("width"), asset.get("height")
            if W and H:
                if min(W, H) < 256:
                    warnings.append("Image is %d×%d; MiniMax video references need both sides at least 256 px." % (W, H))
                if max(W, H) / min(W, H) > 2.5:
                    warnings.append("Image aspect ratio is outside MiniMax's 0.4–2.5 range for video references.")
            hints.extend(["Use a well-lit, front-facing photo with one clearly visible person for a character reference.",
                          "Only upload a real person's photo with their consent. Generated or illustrated characters are fine too.",
                          "Aim for at least the project's target resolution; small or heavily cropped faces reduce consistency."])
        elif kind == "video":
            if dur and not (2.0 <= dur <= 15.0):
                warnings.append("MiniMax reference videos must be 2–15 seconds; this file is %.1f s and can still be used as local timeline footage." % dur)
            if int(asset.get("bytes") or 0) > 50 * 1024 * 1024:
                warnings.append("Reference videos over 50 MB cannot be sent inline to MiniMax; it remains usable for local editing.")
            hints.extend(["Reference clips are limited to 2–15 s each and 15 s total in one MiniMax request.",
                          "For local timeline use, any H.264/HEVC clip works; unsupported codecs will be conformed on export."])
        return {"asset": asset, "hints": hints, "warnings": warnings, "conform_warnings": _conform_warnings(project, asset)}

    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        result = apply(project)
        _write_project_unlocked(project)
    return result


def _remove_asset_unlocked(project: dict[str, Any], asset_id: str) -> None:
    project["assets"] = [a for a in project.get("assets") or [] if a.get("id") != asset_id]
    path = _project_dir(project["id"]) / "assets"
    for f in path.glob(asset_id + ".*"):
        try:
            f.unlink()
        except OSError:
            pass


def asset_usage(project: dict[str, Any], asset_id: str) -> list[dict[str, Any]]:
    """Describe every active-plan/timeline/cast reference to an asset."""
    out: list[dict[str, Any]] = []
    seen: set[tuple[str, str]] = set()

    def add(kind: str, label: str, key: str = "") -> None:
        marker = (kind, key or label)
        if marker not in seen:
            seen.add(marker); out.append({"kind": kind, "label": label})

    for tr in (project.get("timeline") or {}).get("tracks") or []:
        for c in tr.get("clips") or []:
            if c.get("asset_id") == asset_id:
                add("timeline", "Timeline · %s · %s (%.1fs)" % (tr.get("name") or tr.get("id"), c.get("name") or c.get("id"), float(c.get("duration") or 0)), str(c.get("id")))
    for s in (project.get("plan") or {}).get("scenes") or []:
        idx = int(s.get("index") or 0); title = s.get("title") or ""
        if s.get("keyframe_asset_id") == asset_id:
            add("keyframe", "Scene %d · hero picture candidate" % idx, "kf:%s" % s.get("id"))
        if s.get("keyframe_approved_asset_id") == asset_id:
            add("keyframe_approved", "Scene %d · confirmed H3 picture" % idx, "kfa:%s" % s.get("id"))
        if asset_id in (s.get("keyframe_candidates") or []):
            add("candidate", "Scene %d · Still Lookbook candidate" % idx, "kfc:%s" % s.get("id"))
        if s.get("active_video_asset_id") == asset_id:
            add("video", "Scene %d · active video take" % idx, "va:%s" % s.get("id"))
        if asset_id in (s.get("video_asset_ids") or []):
            add("video", "Scene %d · saved video take" % idx, "vt:%s:%s" % (s.get("id"), asset_id))
        for key, label in (("manim_render", "Manim render"), ("html_render", "HTML/GSAP render")):
            if isinstance(s.get(key), dict) and (s.get(key) or {}).get("asset_id") == asset_id:
                add("render", "Scene %d · %s" % (idx, label), "%s:%s" % (key, s.get("id")))
        for line in s.get("lines") or []:
            if line.get("audio_asset_id") == asset_id:
                add("voice", "Scene %d · narration line " % idx + str(line.get("id") or ""), "line:%s" % line.get("id"))
    for c in (project.get("plan") or {}).get("cast") or []:
        if c.get("reference_asset_id") == asset_id:
            add("cast", "Cast reference · %s" % (c.get("name") or c.get("id")), "cast:%s" % c.get("id"))
    return out


def update_asset(project_id: str, asset_id: str, changes: dict[str, Any] | None = None) -> dict[str, Any]:
    """Edit only safe presentation metadata (name / notes); media content and all references stay intact."""
    changes = changes if isinstance(changes, dict) else {}

    def apply(project: dict[str, Any]) -> None:
        asset = _asset_by_id(project, asset_id)
        old = asset.get("name") or asset.get("kind") or "Asset"
        if "name" in changes:
            name = str(changes.get("name") or "").strip()
            if not name:
                raise VideoStudioError("Asset name cannot be empty.")
            asset["name"] = _safe_name(name, old)
        if "notes" in changes:
            asset["notes"] = str(changes.get("notes") or "").strip()[:4000]
        if asset.get("name") != old:
            _create_version_in(project, "Edited asset · %s" % (asset.get("name") or old),
                               "Renamed asset from “%s” to “%s”; all references kept." % (old, asset.get("name") or old), "edit")
        else:
            _create_version_in(project, "Edited asset notes · %s" % (asset.get("name") or old),
                               "Updated notes for this asset. Media and references are unchanged.", "edit")
    _mutate_project(project_id, apply)
    return get_project(project_id)


def delete_asset(project_id: str, asset_id: str) -> dict[str, Any]:
    """Delete an unused asset safely; blocked if current usage or any History snapshot references it."""
    def apply(project: dict[str, Any]) -> None:
        asset = _asset_by_id(project, asset_id)
        usage = asset_usage(project, asset_id)
        if usage:
            raise VideoStudioError("This asset is still in use (%s). Remove or replace those references first; nothing was deleted." % "; ".join(x["label"] for x in usage[:4]), kind="conflict")
        hist = []
        for v in project.get("versions") or []:
            try:
                if asset_id in json.dumps(v.get("snapshot") or {}, ensure_ascii=False):
                    hist.append("v%s %s" % (v.get("number"), v.get("label") or ""))
            except Exception:
                continue
        if hist:
            raise VideoStudioError("This asset is referenced by an older History version (%s). It is kept so you can restore that version safely; nothing was deleted." % ", ".join(hist[-3:]), kind="conflict")
        for p in project.get("proposals") or []:
            if p.get("status") in ("pending", "running") and asset_id in json.dumps(p, ensure_ascii=False):
                raise VideoStudioError("A pending/running approval card still references this asset. Dismiss or finish it first; nothing was deleted.", kind="conflict")
        for j in project.get("jobs") or []:
            if j.get("status") in ("queued", "running") and asset_id in json.dumps(j, ensure_ascii=False):
                raise VideoStudioError("A queued/running job still references this asset. Wait for it to finish first; nothing was deleted.", kind="conflict")
        name = asset.get("name") or asset_id
        _remove_asset_unlocked(project, asset_id)
        _create_version_in(project, "Deleted unused asset · %s" % name, "Removed an unused asset from the media library. No scenes or clips used it.", "edit")
    _mutate_project(project_id, apply)
    return get_project(project_id)


def replace_asset_file(project_id: str, asset_id: str, source_asset_id: str) -> dict[str, Any]:
    """Replace an asset's local file in place while preserving its id and all timeline/plan references.

    The replacement is uploaded as a temporary asset first (via the normal local uploader), then moved over
    the target. Key-picture approvals/remake flags are invalidated when image content changes.
    """
    warnings: list[str] = []
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        target = _asset_by_id(project, asset_id)
        source = _asset_by_id(project, source_asset_id)
        if asset_id == source_asset_id:
            raise VideoStudioError("Choose a different file to replace this asset.")
        if target.get("kind") not in ("image", "video", "audio"):
            raise VideoStudioError("Only image, video and audio assets can have their file replaced.")
        if target.get("role") == "export":
            raise VideoStudioError("Finished export files cannot be replaced in place. Export again to create a new version.")
        if source.get("kind") != target.get("kind"):
            raise VideoStudioError("The new file must be the same media type (%s) as the asset being edited." % target.get("kind"))
        for j in project.get("jobs") or []:
            if j.get("status") in ("queued", "running") and (asset_id in json.dumps(j, ensure_ascii=False) or source_asset_id in json.dumps(j, ensure_ascii=False)):
                raise VideoStudioError("A queued/running job uses this asset. Wait for it to finish before editing the file.", kind="conflict")
        old_path = resolve_asset_path(project_id, asset_id)
        new_path_src = resolve_asset_path(project_id, source_asset_id)
        ext = new_path_src.suffix.lower()
        dest = _project_dir(project_id) / "assets" / (asset_id + ext)
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".replace-" + uuid.uuid4().hex[:6] + ".tmp")
        shutil.copyfile(new_path_src, tmp)
        os.replace(tmp, dest)
        info = _metadata_for_asset(dest, target["kind"])
        old_prov = copy.deepcopy(target.get("provenance") or {})
        target.update({"file": "assets/%s%s" % (asset_id, ext), "bytes": dest.stat().st_size,
                       "width": info.get("width"), "height": info.get("height"), "duration": info.get("duration"),
                       "fps": info.get("fps"), "has_audio": bool(info.get("has_audio")),
                       "provenance": {**old_prov, "edited": {"kind": "file_replacement", "at": _now(), "from_asset_id": source_asset_id, "original_provenance": old_prov}}})
        if old_path != dest and old_path.exists():
            try: old_path.unlink()
            except OSError: pass
        _remove_asset_unlocked(project, source_asset_id)
        invalidation = []
        if target.get("kind") == "image":
            for s in (project.get("plan") or {}).get("scenes") or []:
                touched = (s.get("keyframe_asset_id") == asset_id or s.get("keyframe_approved_asset_id") == asset_id or asset_id in (s.get("keyframe_candidates") or []))
                if touched:
                    if s.get("keyframe_approved_asset_id") == asset_id: s["keyframe_approved_asset_id"] = None
                    if s.get("keyframe_asset_id") == asset_id: s["keyframe_status"] = "awaiting_review"
                    if _scene_has_video(project, s): s["video_needs_remake"] = True
                    invalidation.append(int(s.get("index") or 0))
        # Timeline clips keep their slot; warn only when the new source is shorter than a clip that uses it.
        new_dur = float(target.get("duration") or 0)
        if target.get("kind") in ("video", "audio") and new_dur > 0:
            for tr in (project.get("timeline") or {}).get("tracks") or []:
                for c in tr.get("clips") or []:
                    if c.get("asset_id") == asset_id and float(c.get("duration") or 0) > new_dur + 0.05:
                        warnings.append("Clip “%s” is %.1fs but the new source is %.1fs; trim the clip or it will run out early." % (c.get("name") or c.get("id"), float(c.get("duration") or 0), new_dur))
        msg = "Replaced the file for “%s” in place; asset id and all references kept." % (target.get("name") or asset_id)
        if invalidation: msg += " Still Lookbook scene(s) %s now await confirmation / remake." % ", ".join(str(x) for x in invalidation)
        if warnings: msg += " " + " ".join(warnings[:3])
        _create_version_in(project, "Replaced asset file · %s" % (target.get("name") or asset_id), msg, "edit")
        _append_chat_in(project, "assistant", msg, {"kind": "asset_replaced", "asset_id": asset_id, "scene_indexes": invalidation})
        _write_project_unlocked(project)
    return get_project(project_id)


# ---------------------------------------------------------------------------
# Change proposals: everything paid becomes a reviewable card first
# ---------------------------------------------------------------------------

def _money_est(region: str, amount: float | None, label: str | None = None) -> dict[str, Any]:
    return {"amount": round(float(amount), 4) if amount is not None else None,
            "currency": mm.currency(region), "symbol": mm.symbol(region), "approximate": True,
            **({"label": label} if label else {})}


def _region_for(project: dict[str, Any], payload: dict[str, Any]) -> tuple[str, list[str]]:
    region = str(payload.get("region") or project.get("region") or "cn").lower()
    if region not in mm.REGIONS:
        raise VideoStudioError("Unknown MiniMax region.")
    warnings: list[str] = []
    if region != project.get("region"):
        warnings.append("This action uses the %s account instead of the project's %s region; its estimate is in %s." %
                        (mm.REGIONS[region]["label"], mm.REGIONS[project.get("region") or "cn"]["label"],
                         mm.REGIONS[region]["currency"]))
    return region, warnings


def _need_api_key(region: str) -> None:
    if not mm.get_credential(region, "api"):
        raise VideoStudioError("No MiniMax API key is configured for %s. Open Settings → MiniMax to add or load one." %
                               mm.REGIONS[region]["label"], kind="no_key")


def _scene_for(project: dict[str, Any], scene_id: Any) -> dict[str, Any]:
    for scene in (project.get("plan") or {}).get("scenes") or []:
        if scene.get("id") == str(scene_id or ""):
            return scene
    raise VideoStudioError("Scene not found.")


def _cast_for(project: dict[str, Any], cast_id: Any) -> dict[str, Any] | None:
    for member in (project.get("plan") or {}).get("cast") or []:
        if member.get("id") == str(cast_id or ""):
            return member
    return None


def _voice_known(voice_id: str, region: str) -> tuple[bool, dict[str, Any] | None]:
    for v in mm.SYSTEM_VOICES:
        if v["id"] == voice_id:
            return True, {"kind": "system", "region": None, "name": v["name"]}
    for v in _load_voice_records():
        if v.get("provider_voice_id") == voice_id:
            return True, {"kind": "clone", "region": v.get("region"), "name": v.get("name"),
                          "expires_at": v.get("expires_at"), "id": v.get("id")}
    return False, None


def _prepare_video_like(project: dict[str, Any], payload: dict[str, Any], *, rerun: bool) -> dict[str, Any]:
    scene = _scene_for(project, payload.get("scene_id"))
    if _scene_uses_free(scene):
        raise VideoStudioError("Scene %s is assigned to the free local %s renderer. Use the local render card instead of paid H3 video." % (
            int(scene.get("index") or 0), "Manim" if _scene_uses_manim(scene) else "HTML/GSAP"))
    reference_kind = _h3_reference_kind(scene)
    picture_ref = _approved_keyframe(project, scene)
    video_ref = _approved_video_reference(project, scene)
    approved = video_ref if reference_kind == "video" else picture_ref
    if not approved:
        raise VideoStudioError(
            "Still Lookbook gate: confirm a key picture OR a key short video reference for Scene %s before creating a paid H3 video card. Open the right-panel Still Lookbook to generate/confirm a hero still or confirm a 2–15s video reference. No paid video card was created." %
            int(scene.get("index") or 0), kind="lookbook")
    anchor_mode = _h3_anchor_mode(scene)
    extra = _h3_extra_refs(project, scene)
    _validate_h3_reference_package(project, scene)
    has_extra = any(extra.values())
    if reference_kind == "picture" and has_extra and anchor_mode != "reference":
        anchor_mode = "reference"
        warnings.append("This scene has extra reference images/videos/audio, so it uses REFERENCE generation (reference_image) rather than a locked first_frame — MiniMax H3 cannot mix first_frame with reference media.")
    is_reference_generation = reference_kind == "video" or anchor_mode == "reference" or has_extra
    prompt_mode = "reference_video" if reference_kind == "video" else ("reference" if is_reference_generation else "first_frame")
    lang = "zh" if str((project.get("brief") or {}).get("language") or "").lower().startswith("zh") else "en"
    region, warnings = _region_for(project, payload)
    _need_api_key(region)
    settings = project.get("settings") or {}
    prev = scene.get("generation") if isinstance(scene.get("generation"), dict) else {}
    if rerun and prev:
        model = str(payload.get("model") or prev.get("model") or settings.get("preview_model") or settings.get("video_model"))
        resolution = str(payload.get("resolution") or prev.get("resolution") or settings.get("preview_resolution") or settings.get("video_resolution"))
        ratio = str(payload.get("ratio") or prev.get("ratio") or _aspect_from_format(project.get("format") or {}))
        default_dur = prev.get("duration") or min(15, max(4, round(float(scene.get("duration_sec") or 5))))
    else:
        model = str(payload.get("model") or settings.get("video_model") or "MiniMax-H3")
        resolution = str(payload.get("resolution") or settings.get("video_resolution") or "768P")
        ratio = str(payload.get("ratio") or _aspect_from_format(project.get("format") or {}))
        default_dur = min(15, max(4, round(float(scene.get("duration_sec") or 5))))
    try:
        duration = int(payload.get("duration") if payload.get("duration") is not None else default_dur)
    except Exception:
        raise VideoStudioError("Video duration must be a whole number of seconds.")
    mm.validate_video_request(region, model, resolution, duration, ratio)
    override_prompt = str(payload.get("prompt") or payload.get("prompt_override") or "").strip()
    base_prompt = override_prompt
    if not base_prompt:
        base_prompt = video_prompting.shot_description(scene, language=lang).strip()
    if not base_prompt and rerun:
        base_prompt = str(prev.get("base_prompt") or prev.get("prompt") or "").strip()
    if not base_prompt:
        raise VideoStudioError("This shot has no video prompt yet. Add one to the plan or let the Video Agent draft it.")
    continuity = payload.get("_continuity") if (is_reference_generation and isinstance(payload.get("_continuity"), dict)) else {}
    use_continuity = bool(payload.get("use_continuity", True)) and is_reference_generation
    continuity_refs: list[dict[str, Any]] = []
    if use_continuity and continuity:
        for ref in (continuity.get("refs") or [])[:3]:
            if not isinstance(ref, dict):
                continue
            asset = next((a for a in project.get("assets") or [] if a.get("id") == ref.get("asset_id")), None)
            if asset and asset.get("kind") == "image":
                continuity_refs.append({
                    "asset_id": asset["id"], "label": str(ref.get("label") or asset.get("name") or "Continuity reference"),
                    "source_scene_id": ref.get("source_scene_id"), "source_scene_index": ref.get("source_scene_index"),
                    "source_asset_id": ref.get("source_asset_id"), "source_time_sec": ref.get("source_time_sec"),
                    "reason": str(ref.get("reason") or "")[:500], "covers": list(ref.get("covers") or []),
                })
        for w in continuity.get("warnings") or []:
            if str(w).strip():
                warnings.append(str(w))
    addendum = str(continuity.get("prompt_addendum") or "").strip() if continuity_refs else ""
    anchor_ref_number = len(extra["images"]) + len(continuity_refs) + 1 if is_reference_generation else 1
    cast_note = _cast_consistency_addendum(project, scene, lang)
    extra_note = _h3_extra_ref_addendum(project, scene, lang)
    prompt = video_prompting.compose_h3_prompt(scene, mode=prompt_mode, language=lang, base_override=base_prompt,
                                              reference_index=anchor_ref_number, continuity_addendum=addendum, cast_addendum=cast_note, reference_addendum=extra_note)
    notes: list[str] = []
    if has_extra:
        notes.append("Additional confirmed references: %d image(s), %d video(s), %d audio(s) are attached with their stated purposes (reference_image / reference_video / reference_audio). They are used only as references, never as new dialogue or character redesign." % (len(extra["images"]), len(extra["videos"]), len(extra["audios"])))
    if reference_kind == "video":
        notes.append("Confirmed key short video reference: the user-selected clip %s is attached with role reference_video. It guides character identity, motion and style but is not a locked opening frame; H3 follows the shot prompt. Cast definitions stay consistent across the whole video." % (video_ref or {}).get("name"))
    elif anchor_mode == "reference":
        notes.append("Confirmed key picture anchor: REFERENCE image %d%s. The frame is not locked at t=0; motion follows the shot prompt." % (
            anchor_ref_number, " (after %d continuity reference(s))" % len(continuity_refs) if continuity_refs else ""))
    else:
        notes.append("Confirmed key picture anchor: FIRST FRAME at t=0. The still was explicitly confirmed in Still Lookbook; H3 starts from it and preserves identity, layout and lighting. Continuity/cast reference images are not mixed with first_frame because MiniMax H3 accepts frame roles or reference roles, not both.")
    if continuity_refs:
        zh_note = str((project.get("brief") or {}).get("language") or "").lower().startswith("zh")
        labels = ", ".join(r["label"] for r in continuity_refs)
        mode = str(continuity.get("mode") or "flash")
        if zh_note:
            notes.append(("已自动加入 %d 张前序连贯性参考帧（%s）：%s。" %
                          (len(continuity_refs), "DeepSeek Flash 挑选" if mode == "flash" else "Flash 不可用，最近前序帧回退", labels)))
        else:
            notes.append(("Auto-added %d continuity reference frame(s) from earlier generated scene(s) (%s): %s." %
                          (len(continuity_refs), "selected by DeepSeek Flash" if mode == "flash" else "deterministic nearest-scene fallback", labels)))
    caps = mm.get_capabilities(region)
    include_refs = bool(payload.get("include_cast_refs", prev.get("include_cast_refs", True) if rerun else True)) if is_reference_generation else False
    prompt_expansion = payload.get("prompt_expansion", prev.get("prompt_expansion") if rerun else settings.get("prompt_expansion"))
    if not caps["video"][model].get("prompt_expansion"):
        prompt_expansion = None
    elif prompt_expansion not in ("disabled", "balanced", "quality"):
        prompt_expansion = "balanced"
    generate_audio = bool(payload.get("generate_audio", prev.get("generate_audio", False) if rerun else False))
    replace_existing = bool(payload.get("replace_existing", False if rerun else True))
    params = {
        "region": region, "scene_id": scene["id"], "prompt": prompt, "base_prompt": base_prompt, "model": model,
        "resolution": resolution, "duration": duration, "ratio": ratio,
        "generate_audio": generate_audio, "include_cast_refs": include_refs,
        "prompt_expansion": prompt_expansion, "replace_existing": replace_existing,
        "anchor_mode": anchor_mode, "reference_kind": reference_kind, "prompt_mode": prompt_mode,
        "extra_refs": copy.deepcopy(extra),
        "keyframe_asset_id": picture_ref["id"] if reference_kind == "picture" else None,
        "keyframe_approved": reference_kind == "picture",
        "video_reference_asset_id": video_ref["id"] if reference_kind == "video" else None,
        "use_continuity": use_continuity, "continuity_refs": copy.deepcopy(continuity_refs),
        "continuity_review": copy.deepcopy(continuity.get("review")) if continuity_refs else None,
    }
    # Warnings are shown on the change card before approval.
    fmt = project.get("format") or {}
    canvas_h = int(fmt.get("height") or 1080)
    if _tier_height(resolution) and _tier_height(resolution) < canvas_h:
        warnings.append("Resolution warning: %s is lower than the %d×%d project canvas. The output will be conformed (upscaled) and may look softer." %
                        (resolution, int(fmt.get("width") or 1920), canvas_h))
    expected_ratio = _aspect_from_format(fmt)
    if ratio != expected_ratio:
        warnings.append("Aspect-ratio warning: this shot requests %s while the project canvas is %s. It will be fitted/cropped to the canvas on export." %
                        (ratio, expected_ratio))
    sdur = float(scene.get("duration_sec") or 0)
    if duration + 0.1 < sdur:
        warnings.append("This clip covers %ds of the %0.1fs scene. The remaining %0.1fs will need another shot or a held frame." %
                        (duration, sdur, sdur - duration))
    elif duration - 0.1 > sdur:
        warnings.append("The requested %ds clip is longer than the %0.1fs scene; it will be trimmed to the scene on placement." % (duration, sdur))
    if sdur > 15:
        warnings.append("This scene is longer than MiniMax's 15-second single-clip limit; the proposal below generates one clip only.")
    cont_assets: list[dict[str, Any]] = []
    for ref in continuity_refs:
        asset = next((a for a in project.get("assets") or [] if a.get("id") == ref["asset_id"] and a.get("kind") == "image"), None)
        if not asset:
            raise VideoStudioError("A continuity reference frame is missing. Create a fresh review card.")
        cont_assets.append(asset)
    missing: list[str] = []
    ref_assets: list[dict[str, Any]] = []
    if include_refs:
        for cid in scene.get("cast_ids") or []:
            member = _cast_for(project, cid)
            if not member:
                continue
            aid = member.get("reference_asset_id")
            asset = next((a for a in project.get("assets") or [] if a.get("id") == aid and a.get("kind") == "image"), None)
            if asset:
                ref_assets.append(asset)
            elif member.get("photo_suggested"):
                missing.append(member.get("name") or cid)
    all_ref_assets = cont_assets + ref_assets
    if len(all_ref_assets) > 9:
        raise VideoStudioError("MiniMax accepts at most 9 reference images per request; this shot would attach %d." % len(all_ref_assets))
    ref_bytes = sum(int(asset.get("bytes") or 0) for asset in all_ref_assets)
    if ref_bytes * 1.37 + len(prompt.encode("utf-8")) > 50 * 1024 * 1024:
        raise VideoStudioError("Reference images would make the MiniMax request exceed the 64 MB body limit. Use smaller images or fewer references.")
    if missing:
        warnings.append("No reference photo yet for %s. Text descriptions alone still work, but adding a consent-backed photo in Cast & Voices improves visual consistency." %
                        ", ".join(missing))
    existing = [c for c in _find_track(project, "video").get("clips") or [] if c.get("scene_id") == scene["id"]]
    if rerun:
        warnings.insert(0, "Rerun target: Scene %d only. The other scenes, voices, music and titles are not regenerated." % int(scene.get("index") or 0))
        if existing:
            warnings.append("A video clip already exists for this scene. The new take stays as a candidate until you press “Use new take”.")
        if prev:
            warnings.append("Unchanged settings are copied from the previous take; only the prompt or parameters you changed will differ.")
    elif not replace_existing and existing:
        warnings.append("An existing clip for this scene will be kept; the new take will wait as a candidate.")
    cost = mm.estimate_video_cost(region, model, resolution, duration)
    if cost.get("amount") is None:
        raise VideoStudioError("No price estimate is available for that model/resolution combination.")
    title = ("Rerun Scene %d · %s" % (int(scene.get("index") or 0), scene.get("title") or "")) if rerun else (
        "Generate Scene %d · %s" % (int(scene.get("index") or 0), scene.get("title") or ""))
    summary = ("%s · %s %s · %ds · %s" % (
        "New take for this scene only" if rerun else "Generate this scene only",
        model, resolution, duration, mm.format_money(region, cost["amount"])))
    prepared = {
        "kind": "rerun" if rerun else "video", "title": title, "summary": summary,
        "params": params, "cost": _money_est(region, cost["amount"]), "warnings": warnings, "notes": notes,
        "region": region, "source": str(payload.get("source") or "ui"),
        "derived_from": copy.deepcopy(prev) if rerun and prev else None,
    }
    return prepared


def _prepare_tts(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    region, warnings = _region_for(project, payload)
    _need_api_key(region)
    scene = _scene_for(project, payload["scene_id"]) if payload.get("scene_id") else None
    line = None
    if scene and payload.get("line_id"):
        line = next((ln for ln in scene.get("lines") or [] if ln.get("id") == payload.get("line_id")), None)
        if not line:
            raise VideoStudioError("Dialogue line not found in this scene.")
    cast_id = str(payload.get("cast_id") or (line or {}).get("cast_id") or "")
    cast = _cast_for(project, cast_id) if cast_id else None
    text = str(payload.get("text") or (line or {}).get("text") or (scene or {}).get("narration") or "").strip()
    if not text:
        raise VideoStudioError("There is no text to synthesize for this voice line.")
    voice_id = str(payload.get("voice_id") or (cast or {}).get("voice_id") or "").strip()
    if not voice_id:
        raise VideoStudioError("Choose a voice for this line.")
    known, vinfo = _voice_known(voice_id, region)
    if not known:
        raise VideoStudioError("That voice is not in the local voice library. Choose a system voice or add a cloned voice first.")
    if vinfo and vinfo.get("kind") == "clone":
        if vinfo.get("region") != region:
            raise VideoStudioError("That cloned voice belongs to the %s account. Choose a voice in this region or add a clone there." %
                                   mm.REGIONS[vinfo.get("region") or "us"]["label"])
        exp = str(vinfo.get("expires_at") or "")
        if exp and exp < _now():
            raise VideoStudioError("This cloned voice's local expiry has passed (7 days without a TTS call). Refresh it in Cast & Voices before using it.")
        if exp and exp < _future(2):
            warnings.append("This cloned voice expires within 48 hours unless used. The expiry clock resets after a successful TTS call.")
    model = str(payload.get("model") or (project.get("settings") or {}).get("tts_model") or "speech-2.8-turbo")
    caps = mm.get_capabilities(region)
    if model not in caps["speech"]:
        raise VideoStudioError("Unsupported speech model.")
    if len(text) >= 10000:
        raise VideoStudioError("Synchronous TTS accepts fewer than 10,000 characters per request. Split this line.")
    speed = max(0.5, min(2.0, float(payload.get("speed") if payload.get("speed") is not None else 1.0)))
    pitch = max(-12, min(12, int(payload.get("pitch") or 0)))
    volume = max(0.1, min(10.0, float(payload.get("volume") if payload.get("volume") is not None else 1.0)))
    lang = str((project.get("brief") or {}).get("language") or "zh-CN")
    language_boost = payload.get("language_boost") or ("Chinese" if lang.lower().startswith("zh") else "English")
    params = {
        "region": region, "scene_id": scene["id"] if scene else None, "line_id": (line or {}).get("id"),
        "cast_id": cast_id or None, "text": text, "voice_id": voice_id, "model": model,
        "speed": speed, "pitch": pitch, "volume": volume, "language_boost": language_boost,
        "start": payload.get("start"),
    }
    cost = mm.estimate_speech_cost(region, model, text)
    who = (cast or {}).get("name") or _voice_name(voice_id, region) or "Voice"
    title = ("Voice · %s · Scene %d" % (who, int((scene or {}).get("index") or 0))) if scene else ("Voice · %s" % who)
    summary = "%s · %d characters · %s" % (model, len(text), mm.format_money(region, cost.get("amount")))
    return {
        "kind": "tts", "title": title, "summary": summary, "params": params,
        "cost": _money_est(region, cost.get("amount")), "warnings": warnings,
        "region": region, "source": str(payload.get("source") or "ui"),
    }


def _prepare_batch_tts(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """One approval card that synthesizes every missing narration line sequentially (free review, paid on Approve)."""
    region, warnings = _region_for(project, payload)
    _need_api_key(region)
    scene_ids = {str(x) for x in (payload.get("scene_ids") or []) if str(x)}
    items: list[dict[str, Any]] = []
    total_amount = 0.0
    model_name = str((project.get("settings") or {}).get("tts_model") or "speech-2.8-turbo")
    for scene in (project.get("plan") or {}).get("scenes") or []:
        if scene_ids and str(scene.get("id")) not in scene_ids:
            continue
        for line in scene.get("lines") or []:
            text = str(line.get("text") or "").strip()
            if not text:
                continue
            aid = str(line.get("audio_asset_id") or "")
            if aid and any(str(a.get("id")) == aid and a.get("kind") == "audio" for a in project.get("assets") or []):
                continue  # already has a valid generated/uploaded voice asset
            prepared = _prepare_tts(project, {"scene_id": scene.get("id"), "line_id": line.get("id"), "source": "batch_tts"})
            params = prepared.get("params") or {}
            amount = float((prepared.get("cost") or {}).get("amount") or 0.0)
            model_name = str(params.get("model") or model_name)
            items.append({
                "id": "%s:%s" % (scene.get("id"), line.get("id")), "scene_id": scene.get("id"), "scene_index": int(scene.get("index") or 0),
                "line_id": line.get("id"), "cast_id": params.get("cast_id"), "text": params.get("text") or text,
                "voice_id": params.get("voice_id"), "model": params.get("model"), "speed": params.get("speed", 1.0),
                "pitch": params.get("pitch", 0), "volume": params.get("volume", 1.0),
                "language_boost": params.get("language_boost"), "amount": round(amount, 4),
            })
            total_amount += amount
            for warning in prepared.get("warnings") or []:
                if warning not in warnings:
                    warnings.append(warning)
            if len(items) >= 120:
                raise VideoStudioError("This batch has more than 120 missing narration lines. Split it into smaller batches by scene.")
    if not items:
        raise VideoStudioError("All narration lines already have voice audio. Use Voice Studio to change or tune an existing voice.")
    warnings.append("Approving this one batch card submits %d sequential MiniMax TTS requests. Nothing is charged until you approve; previous TTS charges are not refunded." % len(items))
    warnings.append("Voice clips are added to the end of each scene's existing Voice clips in line order. Check for overflow past the scene boundary after generation; drag, speed-scale or trim in Edit if needed.")
    chars = sum(len(str(it.get("text") or "")) for it in items)
    # Keep local model field handy for approval/job setup.
    return {
        "kind": "batch_tts", "title": "Voice all missing narration · %d line(s)" % len(items),
        "summary": "%s · %d lines · %d characters · %s" %
                   (model_name, len(items), chars, mm.format_money(region, total_amount)),
        "params": {"region": region, "model": model_name, "items": items, "source": str(payload.get("source") or "ui")},
        "cost": _money_est(region, round(total_amount, 4), "MiniMax TTS estimate for all missing narration"),
        "warnings": warnings[:14], "region": region, "source": str(payload.get("source") or "ui"),
    }


def _edge_voice_for(project: dict[str, Any], voice_id: str, cast_id: str = "") -> str:
    """Map the configured cast voice style to a free Microsoft Edge neural TTS voice."""
    lang = str((project.get("brief") or {}).get("language") or "zh-CN").lower()
    v = str(voice_id or "").lower(); c = str(cast_id or "").lower()
    en = lang.startswith("en") or v.startswith("english_")
    if en:
        if c in ("daughter", "son", "student") or "playful" in v or "whimsical" in v or "kind-heartedgirl" in v:
            return "en-US-AnaNeural" if c in ("daughter", "son", "student") else "en-US-JennyNeural"
        if "man" in v or "scholar" in v or "gentleman" in v or "adult" in v or "anchor" in v or "narrator" in v:
            return "en-US-GuyNeural"
        return "en-US-AriaNeural"
    if "pure-hearted_boy" in v or "cute_spirit" in v:
        return "zh-CN-YunxiaNeural"
    if "crisp_girl" in v or "warm_bestie" in v or "intellectualgirl" in v:
        return "zh-CN-XiaoyiNeural"
    if "gentleman" in v or "sincere_adult" in v or "gentle_youth" in v or "news_anchor" in v or "kind-hearted_elder" in v:
        return "zh-CN-YunyangNeural" if "news" in v else "zh-CN-YunxiNeural"
    return "zh-CN-XiaoxiaoNeural"


def _prepare_edge_tts(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Free first-pass narration using Microsoft Edge neural voices (online, no MiniMax charge)."""
    region, warnings = _region_for(project, payload)
    scene_ids = {str(x) for x in (payload.get("scene_ids") or []) if str(x)}
    items: list[dict[str, Any]] = []
    lang = str((project.get("brief") or {}).get("language") or "zh-CN")
    for scene in (project.get("plan") or {}).get("scenes") or []:
        if scene_ids and str(scene.get("id")) not in scene_ids:
            continue
        for line in scene.get("lines") or []:
            text = str(line.get("text") or "").strip()
            if not text:
                continue
            aid = str(line.get("audio_asset_id") or "")
            if aid and any(str(a.get("id")) == aid and a.get("kind") == "audio" for a in project.get("assets") or []):
                continue
            cast = _cast_for(project, str(line.get("cast_id") or "")) if line.get("cast_id") else None
            voice_id = str((cast or {}).get("voice_id") or "Chinese (Mandarin)_Warm_Girl")
            items.append({
                "id": "%s:%s" % (scene.get("id"), line.get("id")), "scene_id": scene.get("id"), "scene_index": int(scene.get("index") or 0),
                "line_id": line.get("id"), "cast_id": line.get("cast_id"), "text": text,
                "voice_id": voice_id, "edge_voice": _edge_voice_for(project, voice_id, str(line.get("cast_id") or "")),
                "speed": 1.0, "pitch": 0, "volume": 1.0, "model": "edge-tts",
            })
            if len(items) >= 160:
                raise VideoStudioError("This batch has more than 160 missing narration lines. Split it into smaller batches by scene.")
    if not items:
        raise VideoStudioError("All narration lines already have voice audio.")
    warnings = [
        "First automatic narration uses Microsoft Edge neural TTS: free, no MiniMax API key or credit required, but it needs internet and is an unofficial online service with no SLA.",
        "Edge TTS MP3 audio is saved locally in this project. Voice choices follow each speaker's configured style; cloned MiniMax voices are not used in this free first pass.",
    ]
    return {
        "kind": "edge_tts", "title": "Free narration · Edge TTS · %d line(s)" % len(items),
        "summary": "Microsoft Edge neural TTS · %d lines · %d characters · free · no MiniMax charge" % (len(items), sum(len(it["text"]) for it in items)),
        "params": {"region": region, "model": "edge-tts", "items": items, "source": str(payload.get("source") or "auto")},
        "cost": _money_est(region, 0.0, "Edge TTS · free (no MiniMax charge)"),
        "warnings": warnings, "region": region, "source": str(payload.get("source") or "auto"),
    }


def _sync_scene_voice_clips(project: dict[str, Any], scene: dict[str, Any]) -> dict[str, Any]:
    """Rebuild one scene's narration clips from its current line audio, without duplicates/stale takes.

    Each current line gets exactly one Voice clip (reusing an existing clip id when possible), line ids
    are recorded, stale speech clips from older takes are removed, and clips are placed sequentially
    inside the scene. If the lines' combined audio is longer than the scene, all lines are fitted with
    the same modest atempo speed-up so speech stays inside the scene and never bleeds into the next.
    """
    track = _find_track(project, "voice")
    assets = {str(a.get("id")): a for a in project.get("assets") or []}
    scene_id = str(scene.get("id") or "")
    lines = [ln for ln in (scene.get("lines") or []) if assets.get(str(ln.get("audio_asset_id") or ""), {}).get("kind") == "audio"]
    existing = [c for c in track.get("clips") or [] if c.get("scene_id") == scene_id]
    referenced = {str(ln.get("audio_asset_id") or "") for ln in lines}
    replace_ids = set()
    for c in existing:
        a = assets.get(str(c.get("asset_id") or ""), {})
        prov = a.get("provenance") if isinstance(a.get("provenance"), dict) else {}
        if c.get("line_id") or str(c.get("asset_id") or "") in referenced or (a.get("role") == "voice" and (prov.get("kind") == "speech" or prov.get("source") in ("edge-tts", "minimax"))):
            replace_ids.add(str(c.get("id") or ""))
    by_line = {str(c.get("line_id") or ""): c for c in existing if c.get("line_id") and str(c.get("id") or "") in replace_ids}
    by_asset: dict[str, list[dict[str, Any]]] = {}
    for c in existing:
        if str(c.get("id") or "") in replace_ids:
            by_asset.setdefault(str(c.get("asset_id") or ""), []).append(c)
    used: set[str] = set()
    slots = []
    for line in lines:
        aid = str(line.get("audio_asset_id") or "")
        clip = by_line.get(str(line.get("id") or ""))
        if clip is None or str(clip.get("id") or "") in used:
            clip = next((c for c in by_asset.get(aid, []) if str(c.get("id") or "") not in used), None)
        if clip is None:
            clip = _clip_base(_new_clip_id(), 0.0, 1.0)
        used.add(str(clip.get("id") or ""))
        slots.append((line, clip, assets[aid]))
    scene_id = str(scene.get("id") or "")
    scene_start = float(scene.get("start_sec") or 0.0)
    scene_end = float(scene.get("end_sec") or (scene_start + float(scene.get("duration_sec") or 0.0)))
    scene_dur = max(float(_frame(project)), scene_end - scene_start)
    avail = max(float(_frame(project)), scene_dur - min(0.04, scene_dur * 0.02))
    total = sum(max(float(_frame(project)), float(a.get("duration") or 0.0)) for _ln, _c, a in slots)
    speed = min(4.0, total / avail) if total > avail else 1.0
    start = scene_start
    new_clips = []
    for line, clip, asset in slots:
        dur = max(0.02, float(asset.get("duration") or 0.1))
        out_dur = max(float(_frame(project)), dur / speed)
        who = str(line.get("cast_name") or "Voice")
        clip.update({"asset_id": asset["id"], "asset_kind": "audio", "volume": 1.0, "speed": round(speed, 5),
                     "start": round(start, 6), "duration": round(out_dur, 6), "source_start": 0.0,
                     "source_duration": round(out_dur * speed, 6), "line_id": str(line.get("id") or ""),
                     "scene_id": scene_id, "name": "%s · %s" % (who, str(line.get("text") or "")[:34].replace("\n", " "))})
        new_clips.append(clip)
        start += out_dur
    others = [c for c in track.get("clips") or [] if str(c.get("id") or "") not in replace_ids and c.get("scene_id") != scene_id]
    kept_scene = [c for c in existing if str(c.get("id") or "") not in replace_ids]
    track["clips"] = others + kept_scene + new_clips
    track["clips"].sort(key=lambda c: float(c.get("start") or 0))
    return {"scene_id": scene_id, "clips": len(new_clips), "speed": round(speed, 4), "end": round(start, 3)}


def _line_for_voice_clip(project: dict[str, Any], clip: dict[str, Any]) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    """Resolve a Voice-track clip back to its planned line and speaking cast member."""
    for scene in (project.get("plan") or {}).get("scenes") or []:
        for line in scene.get("lines") or []:
            if line.get("audio_asset_id") and line.get("audio_asset_id") == clip.get("asset_id"):
                return scene, {**line, "_scene_id": scene.get("id")}
    if clip.get("scene_id"):
        scene = _scene_for(project, clip.get("scene_id"))
        clips = sorted([c for c in _find_track(project, "voice").get("clips") or [] if c.get("scene_id") == scene.get("id")], key=lambda c: float(c.get("start") or 0))
        idx = next((i for i, c in enumerate(clips) if c.get("id") == clip.get("id")), -1)
        lines = scene.get("lines") or []
        if 0 <= idx < len(lines):
            line = lines[idx]
            return scene, {**line, "_scene_id": scene.get("id")}
    return None, None


def _prepare_revoice(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    """Costed one-click change of narrator voice; replaces existing Voice clips only after approval."""
    region, warnings = _region_for(project, payload)
    _need_api_key(region)
    region = region or project.get("region") or "cn"
    track = _find_track(project, "voice")
    clips = list(track.get("clips") or [])
    scope = str(payload.get("scope") or ("all" if not payload.get("clip_id") and not payload.get("clip_ids") else "clip"))
    ids = [str(x) for x in (payload.get("clip_ids") or [])]
    if payload.get("clip_id"): ids.append(str(payload.get("clip_id")))
    targets = clips if scope == "all" else [c for c in clips if c.get("id") in set(ids)]
    if not targets:
        raise VideoStudioError("No Voice clip matches this voice change.")
    cast_id = str(payload.get("cast_id") or "")
    cast0 = next((c for c in (project.get("plan") or {}).get("cast") or [] if c.get("id") == cast_id), None) if cast_id else None
    if cast0 is None:
        for clip in targets:
            _scene, line = _line_for_voice_clip(project, clip)
            if line and line.get("cast_id"):
                cast0 = next((c for c in (project.get("plan") or {}).get("cast") or [] if c.get("id") == line.get("cast_id")), None)
                if cast0: break
    voice_id = str(payload.get("voice_id") or (cast0 or {}).get("voice_id") or "").strip()
    if not voice_id:
        raise VideoStudioError("Choose a new voice for this narration.")
    known, vinfo = _voice_known(voice_id, region)
    if not known:
        raise VideoStudioError("That voice is not in the local voice library. Choose a listed system voice or add a clone first.")
    if vinfo and vinfo.get("kind") == "clone":
        if vinfo.get("region") != region:
            raise VideoStudioError("That cloned voice belongs to the other billing region.")
        exp = str(vinfo.get("expires_at") or "")
        if exp and exp < _now():
            raise VideoStudioError("This cloned voice has expired. Refresh it in Cast & Audio first.")
    model = str(payload.get("model") or (project.get("settings") or {}).get("tts_model") or "speech-2.8-turbo")
    caps = mm.get_capabilities(region)
    if model not in caps["speech"]:
        raise VideoStudioError("Unsupported speech model.")
    speed = max(0.5, min(2.0, float(payload.get("speed") if payload.get("speed") is not None else 1.0)))
    pitch = max(-12, min(12, int(payload.get("pitch") or 0)))
    volume = max(0.1, min(10.0, float(payload.get("volume") if payload.get("volume") is not None else 1.0)))
    lang = str((project.get("brief") or {}).get("language") or "zh-CN")
    boost = "Chinese" if lang.lower().startswith("zh") else "English"
    items = []; total_cost = 0.0; chars = 0; skipped = 0
    for clip in targets:
        scene, line = _line_for_voice_clip(project, clip)
        if not line or not str(line.get("text") or "").strip():
            skipped += 1; continue
        text = str(line.get("text") or "").strip(); chars += mm.billable_chars(text)
        c = mm.estimate_speech_cost(region, model, text); total_cost += float(c.get("amount") or 0)
        items.append({"clip_id": clip.get("id"), "asset_id": clip.get("asset_id"), "scene_id": (scene or {}).get("id"),
                      "line_id": line.get("id"), "cast_id": line.get("cast_id"), "text": text, "voice_id": voice_id,
                      "model": model, "region": region, "speed": speed, "pitch": pitch, "volume": volume,
                      "language_boost": boost, "start": clip.get("start"), "duration": clip.get("duration")})
    if not items:
        raise VideoStudioError("No narration text is attached to these Voice clips. Add narration lines first.")
    who = _voice_name(voice_id, region) or voice_id
    title = "Change voice · %s · %d line%s" % (who, len(items), "" if len(items) == 1 else "s")
    summary = "%s · %d line(s) · %s · %s" % (model, len(items), ("%d billable characters" % chars), mm.format_money(region, total_cost))
    if skipped: warnings.append("%d Voice clip(s) could not be linked to a narration line and will be left unchanged." % skipped)
    if scope == "all": warnings.append("All narration Voice clips will be re-synthesized with the new voice; original timing slots are kept. If the new voice is longer, the clip is trimmed at its current end — tune speed or trim in Timeline afterwards.")
    else: warnings.append("This Voice clip will be replaced in place; its start time and slot duration are kept. Original audio remains in Media.")
    warnings.append("Approving submits a new paid MiniMax TTS request for every listed line. Previous TTS charges are not refunded.")
    return {"kind": "revoice", "title": title, "summary": summary,
            "params": {"targets": items, "scope": scope, "voice_id": voice_id, "voice_name": who, "model": model, "region": region,
                       "cast_id": (cast0 or {}).get("id"), "speed": speed, "pitch": pitch, "volume": volume, "language_boost": boost},
            "cost": _money_est(region, round(total_cost, 4), "MiniMax TTS estimate for re-voicing"), "warnings": warnings,
            "notes": ["One approval replaces the selected narration with the chosen voice. Nothing is submitted until you approve this card.",
                      "The original Voice clips are kept as assets/history and can be restored from Versions.",
                      "For free adjustments without re-generation use speed, pitch, volume, fades and trim in the Voice Studio."],
            "region": region, "source": str(payload.get("source") or "ui")}


def _prepare_image(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    region, warnings = _region_for(project, payload)
    _need_api_key(region)
    scene = _scene_for(project, payload["scene_id"]) if payload.get("scene_id") else None
    if scene and _scene_uses_free(scene):
        raise VideoStudioError("Scene %s uses a free local renderer (Manim/HTML) and does not need a paid key picture." % scene.get("index"))
    settings = project.get("settings") or {}
    model = str(payload.get("model") or settings.get("image_model") or "MiniMax-H3-Image")
    caps = mm.get_capabilities(region)
    if model not in caps["image"]:
        raise VideoStudioError("Unsupported image model in this region.")
    mode = str(payload.get("regen_mode") or "prompt_new").strip().lower()
    if mode not in ("prompt_new", "refine_current", "extra_candidate"):
        mode = "prompt_new"
    source_asset_id = None; refine_instruction = ""
    base_prompt = str(payload.get("prompt") or (scene or {}).get("image_prompt") or (scene or {}).get("visual_prompt") or "").strip()
    if mode == "refine_current":
        if not scene:
            raise VideoStudioError("Refine-current needs a scene with a selected key picture.")
        source_asset_id = str(payload.get("source_asset_id") or scene.get("keyframe_asset_id") or "")
        src_asset = next((a for a in project.get("assets") or [] if a.get("id") == source_asset_id and a.get("kind") == "image"), None)
        if not src_asset:
            raise VideoStudioError("There is no selected key picture to refine yet. Generate a hero still first.")
        refine_instruction = str(payload.get("refine_instruction") or "").strip()
        if not refine_instruction:
            raise VideoStudioError("Describe what to refine in the current picture (for example: make the window rainy, keep the pose and composition).")
        prompt = video_prompting.normalize_refine_prompt(scene, refine_instruction)
        base_prompt = str(scene.get("image_prompt") or scene.get("visual_prompt") or "").strip()
        warnings.append("Refine-current uses MiniMax image editing with your selected still attached. It is an incremental paid image call; the original still is kept in Media.")
    else:
        prompt = base_prompt
    if not prompt:
        raise VideoStudioError("Describe the image to generate.")
    if scene:
        cast_note = _cast_consistency_addendum(project, scene, "zh" if str((project.get("brief") or {}).get("language") or "").lower().startswith("zh") else "en")
        if cast_note and cast_note not in prompt:
            prompt = prompt + "\n\n" + cast_note
    area = str(payload.get("area") or settings.get("image_area") or "1K")
    if area not in ("1K", "2K", "4K"):
        area = "1K"
    ratio = str(payload.get("aspect_ratio") or _aspect_from_format(project.get("format") or {}))
    cost = _money_est(region, caps["image"][model].get("typical_image_price"),
                      "Rough token-billed estimate")
    warnings.append("Image pricing is token-billed and varies with prompt/reference size; this is a rough estimate.")
    warnings.append("The new picture is only a candidate until you explicitly confirm it in the Still Lookbook. No H3 video card can use it before confirmation.")
    title = (("Refine key picture · Scene %d" if mode == "refine_current" else ("New candidate · Scene %d" if mode == "extra_candidate" else "Key picture · Scene %d")) % int(scene.get("index") or 0)) if scene else "Generate image"
    notes = ["Use the Still Lookbook to compare candidates, confirm the best hero picture and only then create an H3 video card.",
             "A new picture clears the previous confirmation; if this scene already had a video, it is marked as needing a remake (never auto-regenerated)."]
    return {
        "kind": "image", "title": title, "summary": "%s · %s · %s" % (model, area, ratio),
        "params": {"region": region, "scene_id": scene["id"] if scene else None, "prompt": prompt,
                   "base_prompt": base_prompt, "model": model, "area": area, "aspect_ratio": ratio, "image_model": model,
                   "regen_mode": mode, "refine_instruction": refine_instruction, "source_asset_id": source_asset_id},
        "cost": cost, "warnings": warnings, "notes": notes, "region": region, "source": str(payload.get("source") or "ui"),
    }


def _prepare_clone_voice(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    region, warnings = _region_for(project, payload)
    _need_api_key(region)
    sample_id = str(payload.get("sample_asset_id") or "").strip()
    asset = _asset_by_id(project, sample_id) if sample_id else None
    if not asset or asset.get("kind") != "audio" or asset.get("role") != "voice_sample":
        raise VideoStudioError("Upload a voice sample first in Cast & Voices (10 seconds to 5 minutes, mp3/m4a/wav).")
    dur = float(asset.get("duration") or 0)
    if dur and not (10.0 <= dur <= 300.0):
        raise VideoStudioError("Voice cloning audio must be 10 seconds to 5 minutes.")
    if not payload.get("consent"):
        raise VideoStudioError("Confirm that you own the voice or have the speaker's explicit permission to clone it.")
    if int(asset.get("bytes") or 0) > 20 * 1024 * 1024:
        raise VideoStudioError("Voice cloning audio must be 20 MB or smaller.")
    name = _safe_name(payload.get("name"), "My cloned voice")
    provider_voice_id = str(payload.get("provider_voice_id") or "").strip() or ("KFW_" + uuid.uuid4().hex[:14])
    if not re.match(r"^[A-Za-z][A-Za-z0-9_-]{7,255}$", provider_voice_id) or provider_voice_id.endswith(("-", "_")):
        raise VideoStudioError("Voice ID needs 8–256 characters starting with a letter; use letters, digits, - or _.")
    if _voice_known(provider_voice_id, region)[0]:
        raise VideoStudioError("That voice ID already exists. Try another name or reload the page to generate a new ID.")
    cast = _cast_for(project, payload.get("cast_id")) if payload.get("cast_id") else None
    fee = mm.get_capabilities(region)["voice_fees"]["clone"]
    warnings.append("MiniMax may require account identity verification before cloning is allowed.")
    warnings.append("The cloned voice is deleted after 7 days without a TTS call. Keep the source sample and refresh if needed.")
    return {
        "kind": "clone_voice",
        "title": "Clone voice · %s" % name,
        "summary": "Upload sample + clone · fee on first synthesis use · %s" % mm.format_money(region, fee),
        "params": {"region": region, "sample_asset_id": sample_id, "name": name,
                   "description": str(payload.get("description") or "")[:500],
                   "provider_voice_id": provider_voice_id, "cast_id": (cast or {}).get("id"),
                   "consent": True, "language_boost": payload.get("language_boost") or "Chinese"},
        "cost": _money_est(region, fee), "warnings": warnings, "region": region,
        "source": str(payload.get("source") or "ui"),
    }


def _prepare_music(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    region, warnings = _region_for(project, payload)
    _need_api_key(region)
    prompt = str(payload.get("prompt") or "").strip()
    if not prompt:
        raise VideoStudioError("Describe the music style and mood.")
    instrumental = bool(payload.get("instrumental", True))
    model = str(payload.get("model") or "music-3.0")
    if model not in ("music-3.0", "music-2.6"):
        raise VideoStudioError("Only music-3.0 and music-2.6 are supported here; music-cover is not enabled in this release.")
    lyrics = str(payload.get("lyrics") or "")
    if not instrumental and not lyrics.strip():
        raise VideoStudioError("Provide lyrics or choose instrumental music.")
    warnings.append("Music Generation is available only to legacy paying MiniMax accounts. If your account is not entitled, use Music Library + upload or MiniMax Audio instead.")
    warnings.append("A generated track may be up to about five minutes; the final duration is confirmed by the provider.")
    fee = mm.estimate_music_cost(region).get("amount")
    return {
        "kind": "music", "title": "Generate music · %s" % model,
        "summary": "%s music · %s" % ("Instrumental" if instrumental else "With lyrics", mm.format_money(region, fee)),
        "params": {"region": region, "prompt": prompt, "lyrics": lyrics, "instrumental": instrumental, "model": model},
        "cost": _money_est(region, fee), "warnings": warnings, "region": region,
        "source": str(payload.get("source") or "ui"),
    }


def _batch_scene_label(scenes: list[dict[str, Any]]) -> str:
    return ", ".join(str(int(s.get("index") or 0)) for s in scenes)


def _scene_is_final_quality(project: dict[str, Any], scene: dict[str, Any]) -> bool:
    """True when this scene already has a usable final-model clip.

    Old one-off H3 768P clips (created before quality_tier existed) count as
    final when their model/resolution match the project's final settings, so the
    batch workflow can keep them and only work on the remaining scenes.
    """
    if _scene_uses_manim(scene):
        return _scene_manim_ready(scene)
    if _scene_uses_html(scene):
        return bool((scene.get("html_render") or {}).get("asset_id"))
    tier = scene.get("quality_tier")
    if tier == "final":
        return True
    if tier:
        return False
    settings = project.get("settings") or {}
    gen = scene.get("generation") or {}
    return bool((scene.get("video_asset_ids") or []) and gen.get("model") and
                gen.get("model") == settings.get("video_model") and
                gen.get("resolution") == settings.get("video_resolution"))


def _first_frame_instruction(zh: bool) -> str:
    if zh:
        return ("这是本镜的起始画面（首帧）。请从所附首帧关键图自然开始动画，严格保持其中人物的身份、脸型、发型、年龄、服装、配饰、"
                "房间布置、光线方向、配色与道具，连贯完成本镜的动作与镜头运动；不要重新设计人物或改变场景。")
    return ("This is the opening frame of the shot. Start naturally from the attached first-frame key image and preserve the "
            "characters' identities, faces, hairstyles, ages, wardrobe, accessories, room layout, lighting direction, palette "
            "and props. Animate this shot's action and camera move naturally; do not redesign the characters or setting.")


def _prepare_batch_keyframes(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    region, warnings = _region_for(project, payload)
    _need_api_key(region)
    settings = project.get("settings") or {}
    caps = mm.get_capabilities(region)
    scenes = sorted((project.get("plan") or {}).get("scenes") or [], key=lambda s: int(s.get("index") or 0))
    if not scenes:
        raise VideoStudioError("The plan has no scenes. Generate a storyboard first.")
    wanted = payload.get("scene_ids")
    if wanted:
        wanted_set = {str(x) for x in wanted}
        chosen = [s for s in scenes if str(s.get("id")) in wanted_set]
        if len(chosen) != len(wanted_set):
            raise VideoStudioError("One or more selected scenes could not be found.")
        if not chosen:
            raise VideoStudioError("Choose at least one scene for the key-image batch.")
        vector = [s for s in chosen if _scene_uses_free(s)]
        if vector:
            raise VideoStudioError("Scene(s) %s use a free local Manim/HTML renderer and do not need paid MiniMax key pictures. "
                                   "Render them locally instead." % _batch_scene_label(vector))
    else:
        chosen = [s for s in scenes if not _scene_uses_free(s) and not s.get("keyframe_asset_id") and not _scene_is_final_quality(project, s)]
        if not chosen:
            raise VideoStudioError("No paid key images are needed for the remaining scenes. Free Manim/HTML scenes are excluded; open the Still Lookbook to regenerate an existing picture or pass explicit scene ids.")
    model = str(payload.get("model") or settings.get("image_model") or "MiniMax-H3-Image")
    if model not in caps["image"]:
        raise VideoStudioError("Unsupported image model in this region.")
    area = str(payload.get("area") or settings.get("image_area") or "1K")
    if area not in ("1K", "2K", "4K"):
        area = "1K"
    ratio = _aspect_from_format(project.get("format") or {})
    items: list[dict[str, Any]] = []
    existing_indices: list[str] = []
    for s in chosen:
        prompt = str(s.get("image_prompt") or s.get("visual_prompt") or "").strip()
        if not prompt:
            raise VideoStudioError("Scene %s has no image prompt. Add one to the plan first." % s.get("index"))
        cast_note = _cast_consistency_addendum(project, s, "zh" if str((project.get("brief") or {}).get("language") or "").lower().startswith("zh") else "en")
        if cast_note and cast_note not in prompt:
            prompt = prompt + "\n\n" + cast_note
        if s.get("keyframe_asset_id"):
            existing_indices.append(str(s.get("index")))
        items.append({
            "id": "kf_%s" % s.get("id"), "scene_id": s.get("id"), "scene_index": int(s.get("index") or 0),
            "prompt": prompt, "model": model, "area": area, "aspect_ratio": ratio, "region": region, "regen_mode": "batch",
        })
    unit = caps["image"][model].get("typical_image_price") or 0
    total = unit * len(items)
    warnings.append("Image pricing is token-billed and varies with prompt/reference size; this is a rough estimate for %d image(s)." % len(items))
    if existing_indices:
        warnings.append("Existing key images for scene(s) %s will be replaced. The old media stays in the Media library." % ", ".join(existing_indices))
    zh = str((project.get("brief") or {}).get("language") or "").lower().startswith("zh")
    notes = [("关键图会按镜头顺序生成：后面的镜头会自动引用前一镜的新关键图，以及已上传的角色参考照，尽量保持人物、服装、房间和画风一致。生成后全部进入 Still Lookbook 等待你确认，未确认前不会创建付费 H3 视频卡片。"
              if zh else
              "Key images are generated in scene order. Each following scene automatically references the previous scene's new key image, plus any cast photos, to keep characters, wardrobe and setting consistent. Every result waits for your explicit confirmation in the Still Lookbook before any paid H3 video card can use it.")]
    prepared = {
        "kind": "batch_keyframes",
        "title": "Generate key images · %d scene%s" % (len(items), "" if len(items) == 1 else "s"),
        "summary": "Key images · %s · %s %s · %d × approx %s" % (
            model, area, ratio, len(items), mm.format_money(region, total)),
        "params": {"region": region, "model": model, "area": area, "aspect_ratio": ratio, "items": items},
        "cost": _money_est(region, total, "Rough token-billed estimate"),
        "warnings": warnings, "notes": notes, "region": region,
        "source": str(payload.get("source") or "ui"),
    }
    return prepared


def _prepare_batch_video(project: dict[str, Any], payload: dict[str, Any], *, upgrade: bool) -> dict[str, Any]:
    region, warnings = _region_for(project, payload)
    _need_api_key(region)
    settings = project.get("settings") or {}
    all_scenes = sorted((project.get("plan") or {}).get("scenes") or [], key=lambda s: int(s.get("index") or 0))
    if not all_scenes:
        raise VideoStudioError("The plan has no scenes. Generate a storyboard first.")
    generated_scenes = [s for s in all_scenes if not _scene_uses_free(s)]
    scenes = [s for s in generated_scenes if not _scene_is_final_quality(project, s)]
    if not scenes:
        if not generated_scenes:
            raise VideoStudioError("Every scene is assigned to Manim vector animation. Render those scenes locally with Manim; no MiniMax video batch is needed.")
        raise VideoStudioError("Every generated scene already has a final-quality clip (Manim scenes are rendered locally and are excluded). Use a single-scene rerun to replace one of them.")
    assets = {a.get("id"): a for a in project.get("assets") or []}
    missing_key = [s for s in scenes if _approved_h3_reference(project, s) is None]
    if missing_key:
        raise VideoStudioError("Still Lookbook gate: confirm a key picture OR key short video reference for every H3 scene first. Not confirmed: %s. Open the right-panel Still Lookbook to confirm hero stills or short video references. No paid video card was created." % _batch_scene_label(missing_key), kind="lookbook")
    if upgrade:
        missing_prev = [s for s in scenes if not s.get("generation") or not (s.get("video_asset_ids") or [])]
        if missing_prev:
            raise VideoStudioError("Generate the cheap preview clips for every scene first. Missing scene(s): %s." % _batch_scene_label(missing_prev))
    caps = mm.get_capabilities(region)
    if upgrade:
        model = str(payload.get("model") or settings.get("video_model") or "MiniMax-H3")
        resolution = str(payload.get("resolution") or settings.get("video_resolution") or "768P")
        fallback_models = [m for m in caps["video"] if m != "MiniMax-H3-Lite"] or list(caps["video"])
    else:
        model = str(payload.get("model") or settings.get("preview_model") or "MiniMax-H3-Lite")
        resolution = str(payload.get("resolution") or settings.get("preview_resolution") or "480P")
        fallback_models = ["MiniMax-H3-Lite"] + list(caps["video"])
    if model not in caps["video"]:
        model = next((m for m in fallback_models if m in caps["video"]), next(iter(caps["video"]), ""))
        if not model:
            raise VideoStudioError("No video model is available in this region.")
    res_info = caps["video"][model].get("resolutions") or {}
    if resolution not in res_info:
        want = ("480P", "768P") if not upgrade else ("768P", "1080P", "2K", "480P")
        resolution = next((r for r in want if r in res_info), next(iter(res_info), ""))
        if not resolution:
            raise VideoStudioError("No video resolution is available for %s." % model)
    zh = str((project.get("brief") or {}).get("language") or "").lower().startswith("zh")
    instruction = _first_frame_instruction(zh)
    ratio = "adaptive"
    generate_audio = bool(payload.get("generate_audio", False))
    items: list[dict[str, Any]] = []
    total = 0.0
    for s in scenes:
        prev = s.get("generation") if isinstance(s.get("generation"), dict) else {}
        reference_kind = _h3_reference_kind(s)
        approved = _approved_h3_reference(project, s)
        if not approved:
            raise VideoStudioError("Still Lookbook gate: confirm a key picture or key short video reference for Scene %s first. No paid video card was created." % s.get("index"), kind="lookbook")
        anchor_mode = _h3_anchor_mode(s)
        extra = _h3_extra_refs(project, s)
        _validate_h3_reference_package(project, s)
        has_extra = any(extra.values())
        if reference_kind == "picture" and has_extra and anchor_mode != "reference":
            anchor_mode = "reference"
        prompt_mode = "reference_video" if reference_kind == "video" else ("reference" if (anchor_mode == "reference" or has_extra) else "first_frame")
        is_reference_generation = reference_kind == "video" or anchor_mode == "reference" or has_extra
        ratio = "adaptive" if (reference_kind == "picture" and anchor_mode == "first_frame" and not has_extra) else _aspect_from_format(project.get("format") or {})
        if upgrade:
            duration = int(prev.get("duration") or min(15, max(4, round(float(s.get("duration_sec") or 5)))))
            base_prompt = str(prev.get("base_prompt") or video_prompting.shot_description(s, language=("zh" if zh else "en")) or s.get("video_prompt") or "").strip()
        else:
            duration = min(15, max(4, round(float(s.get("duration_sec") or 5))))
            base_prompt = video_prompting.shot_description(s, language=("zh" if zh else "en")).strip()
        if not base_prompt:
            raise VideoStudioError("Scene %s has no video prompt. Add one to the plan first." % s.get("index"))
        try:
            mm.validate_video_request(region, model, resolution, duration, ratio)
        except mm.MinimaxError as exc:
            raise VideoStudioError(exc.message)
        est = mm.estimate_video_cost(region, model, resolution, duration)
        total += float(est.get("amount") or 0)
        prompt = video_prompting.compose_h3_prompt(s, mode=prompt_mode, language=("zh" if zh else "en"), base_override=base_prompt,
                                                     cast_addendum=_cast_consistency_addendum(project, s, "zh" if zh else "en"),
                                                     reference_addendum=_h3_extra_ref_addendum(project, s, "zh" if zh else "en"),
                                                     reference_index=(len(extra.get("images") or []) + 1 if reference_kind == "picture" and is_reference_generation else 1))
        items.append({
            "id": "vi_%s" % s.get("id"), "scene_id": s.get("id"), "scene_index": int(s.get("index") or 0),
            "prompt": prompt, "base_prompt": base_prompt,
            "model": model, "resolution": resolution, "duration": duration, "ratio": ratio, "region": region,
            "anchor_mode": anchor_mode, "reference_kind": reference_kind, "prompt_mode": prompt_mode,
            "extra_refs": copy.deepcopy(extra),
            "keyframe_asset_id": approved["id"] if reference_kind == "picture" else None,
            "video_reference_asset_id": approved["id"] if reference_kind == "video" else None,
            "first_frame_asset_id": approved["id"] if (reference_kind == "picture" and anchor_mode == "first_frame") else None,
            "reference_asset_ids": [approved["id"]] if (reference_kind == "picture" and anchor_mode == "reference") else [],
            "generate_audio": generate_audio,
        })
    title = ("Upgrade all clips" if upgrade else "Generate all clips · cheap preview") + " · %d scene%s" % (
        len(items), "" if len(items) == 1 else "s")
    summary = "%d clip%s · %s %s · %ds–%ds each · total approx %s" % (
        len(items), "" if len(items) == 1 else "s", model, resolution,
        min(i["duration"] for i in items), max(i["duration"] for i in items), mm.format_money(region, total))
    canvas_h = int((project.get("format") or {}).get("height") or 1080)
    if _tier_height(resolution) and _tier_height(resolution) < canvas_h:
        if upgrade:
            warnings.append("Resolution warning: %s is below the %d×%d project canvas. The final output will still be conformed (upscaled) and may look soft." %
                            (resolution, int((project.get("format") or {}).get("width") or 1920), canvas_h))
        else:
            warnings.append("Cheap preview uses %s at %s (below the %d×%d canvas). It is intended for reviewing pacing, composition and continuity, not final delivery." %
                            (model, resolution, int((project.get("format") or {}).get("width") or 1920), canvas_h))
    long_scenes = [s for s in scenes if float(s.get("duration_sec") or 0) > 15.1]
    if long_scenes:
        warnings.append("Scene(s) %s are longer than the 15-second single-clip limit; each batch clip is capped at 15s and the remaining time still needs another shot." %
                        _batch_scene_label(long_scenes))
    video_track = next((t for t in (project.get("timeline") or {}).get("tracks") or [] if t.get("type") == "video"), {})
    scenes_with_clips = {c.get("scene_id") for c in video_track.get("clips") or [] if c.get("scene_id")}
    existing = [s for s in scenes if s.get("id") in scenes_with_clips or (s.get("video_asset_ids") or [])]
    if existing:
        warnings.append("Existing clips for scene(s) %s will be replaced as the new batch finishes. Older takes remain in Media and the previous state remains restorable in Versions." %
                        _batch_scene_label(existing))
    if upgrade:
        warnings.append("Upgrading is a new full-price generation for %d clips, not an upscale of the previews. Each upgraded clip replaces its preview as it succeeds; previews stay in Media." % len(items))
    else:
        warnings.append("The entire preview batch is charged when approved. A later final-quality upgrade is charged separately, only if you choose to run it.")
    if not upgrade and generate_audio:
        warnings.append("Each preview clip will also ask H3 to generate its own audio; this can increase token usage.")
    ref_scenes = [s for s in scenes if _h3_anchor_mode(s) == "reference" and _h3_reference_kind(s) == "picture"]
    if ref_scenes:
        warnings.append("Scene(s) %s use REFERENCE anchor mode: the confirmed picture guides identity/style but H3 is not locked to it as the opening frame. Default first_frame is the most faithful one-shot option." % _batch_scene_label(ref_scenes))
    video_ref_scenes = [s for s in scenes if _h3_reference_kind(s) == "video"]
    if video_ref_scenes:
        warnings.append("Scene(s) %s use a user-confirmed key SHORT VIDEO reference (reference_video). It guides character identity, motion and style but is not a locked opening frame; follow each shot prompt." % _batch_scene_label(video_ref_scenes))
    notes = [("一次批准后，服务器会同时启动全部 %d 个镜头任务（默认最多 8 个并发，MiniMax H3 官方限额 30）。每个镜头都使用你在 Still Lookbook 中已确认的关键画面：默认作为首帧锚定；切换为参考图模式的镜头按各自模式发送。付费提示词已由结构化规划自动合成，保留镜头动作、摄影机、光线与连贯性，并分别遵守 H3 的首帧/参考图互斥规则。"
              if zh else
              "One approval starts all %d clip tasks concurrently (up to 8 at once by default; MiniMax H3 allows up to 30 inflight tasks). Each clip uses its explicitly confirmed Still Lookbook picture in the chosen anchor mode: first-frame by default, or reference mode per shot. The structured H3 prompt is composed from the shot beats, camera, lighting, ambient motion and continuity, respecting the H3 frame-role/reference-role exclusivity.") % len(items)]
    prepared = {
        "kind": "batch_video_upgrade" if upgrade else "batch_video_preview",
        "title": title, "summary": summary,
        "params": {"region": region, "model": model, "resolution": resolution, "generate_audio": generate_audio,
                   "ratio": ratio, "use_keyframes": True, "items": items},
        "cost": _money_est(region, total, "Estimated total for %d clip%s" % (len(items), "" if len(items) == 1 else "s")),
        "warnings": warnings, "notes": notes, "region": region,
        "source": str(payload.get("source") or "ui"),
    }
    return prepared


def _manim_quality(value: Any) -> str:
    return "draft" if str(value or "").strip().lower() == "draft" else "standard"


def _manim_canvas(project: dict[str, Any], quality: str) -> tuple[int, int, int]:
    fmt = project.get("format") or {}
    W, CH, _band = content_canvas(project, width=int(fmt.get("width") or 1920), height=int(fmt.get("height") or 1080))
    fps = int(fmt.get("fps") or 30)
    if quality == "draft":
        scale = min(1.0, float(video_manim.DRAFT_LONG_EDGE) / max(1, W, CH))
        W = max(64, int(round(W * scale / 2.0)) * 2); CH = max(64, int(round(CH * scale / 2.0)) * 2)
    return W, CH, fps


def _need_manim_runtime() -> None:
    info = video_manim.runtime_info()
    if not info.get("available"):
        raise VideoStudioError(
            "Local Manim is not ready (%s missing). %s" % (
                ", ".join(info.get("missing") or ["runtime"]), info.get("install_hint") or video_manim._install_hint()),
            kind="manim_unavailable")


def _manim_scene_plan(project: dict[str, Any], scene: dict[str, Any], raw_spec: Any, quality: str) -> dict[str, Any]:
    if not isinstance(raw_spec, dict) or not raw_spec.get("beats"):
        raise VideoStudioError(
            "Scene %s has no Manim scoreboard yet. Ask the Video Agent to plan it, or use Edit plan to add a formula, "
            "character/word breakdown, timeline, graph, or other Manim beats." % int(scene.get("index") or 0),
            kind="manim_validation")
    duration = float(scene.get("duration_sec") or 0)
    if not (1.0 <= duration <= 180.0):
        raise VideoStudioError("Manim scenes must be between 1 and 180 seconds. Scene %s is %.1fs." %
                               (int(scene.get("index") or 0), duration), kind="manim_validation")
    try:
        spec = video_manim.prepare_spec(raw_spec, duration_sec=duration, scene_title=str(scene.get("title") or ""))
    except video_manim.ManimError as exc:
        raise VideoStudioError("Scene %s: %s" % (int(scene.get("index") or 0), str(exc)), kind="manim_validation")
    w, h, fps = _manim_canvas(project, quality)
    return {"scene_id": scene["id"], "scene_index": int(scene.get("index") or 0), "spec": spec,
            "quality": quality, "width": w, "height": h, "fps": fps, "duration_sec": round(duration, 3)}


def _prepare_manim(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    _need_manim_runtime()
    scene = _scene_for(project, payload.get("scene_id"))
    quality = _manim_quality(payload.get("quality"))
    raw_spec = payload.get("spec") if isinstance(payload.get("spec"), dict) else payload.get("manim")
    if not isinstance(raw_spec, dict):
        raw_spec = scene.get("manim")
    item = _manim_scene_plan(project, scene, raw_spec, quality)
    spec = item["spec"]
    region = project.get("region") or "cn"
    fmt = project.get("format") or {}
    warnings: list[str] = []
    video_track = next((t for t in (project.get("timeline") or {}).get("tracks") or [] if t.get("type") == "video"), {})
    existing = [c for c in video_track.get("clips") or [] if c.get("scene_id") == scene["id"]]
    if existing:
        warnings.append("Scene %s already has a clip on the video track. This free Manim render will replace it at %s; "
                        "the old clip stays in Media and earlier versions remain restorable." % (int(scene.get("index") or 0), _fmt_time(scene.get("start_sec"))))
    if scene.get("keyframe_asset_id") or scene.get("generation"):
        warnings.append("Paid keyframe/video metadata for this scene is kept as history, but the timeline clip will be the new Manim render. This action itself costs nothing.")
    if quality == "draft" and (item["width"], item["height"]) != (int(fmt.get("width") or 1920), int(fmt.get("height") or 1080)):
        warnings.append("Draft quality renders %d×%d for quick review. Choose Standard quality for the project's %s×%s canvas." %
                        (item["width"], item["height"], fmt.get("width"), fmt.get("height")))
    beats = spec.get("beats") or []
    kinds = []
    for b in beats:
        if b.get("kind") not in kinds:
            kinds.append(b.get("kind"))
    summary = ("%d beat%s · %s · %dx%d @%dfps · %.1fs · zero API charge" %
               (len(beats), "" if len(beats) == 1 else "s", ", ".join(str(k) for k in kinds[:4]),
                item["width"], item["height"], item["fps"], item["duration_sec"]))
    return {
        "kind": "manim", "title": "Render Manim · Scene %s · %s" % (item["scene_index"], scene.get("title") or "Vector animation"),
        "summary": summary, "params": item,
        "cost": _money_est(region, 0, "Local Manim render · free"),
        "warnings": warnings,
        "notes": [
            "Rendered on this computer with Manim Community. No MiniMax video/image request is made and no API credit is charged.",
            "Approving replaces this scene's video-track clip with the Manim animation; narration, music and other scenes are untouched.",
            "Only the audited declarative scoreboard is rendered — model-written Python is never executed.",
        ],
        "region": region, "source": str(payload.get("source") or "ui"),
    }


def _prepare_batch_manim(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    _need_manim_runtime()
    scenes = sorted((project.get("plan") or {}).get("scenes") or [], key=lambda s: int(s.get("index") or 0))
    if not scenes:
        raise VideoStudioError("The plan has no scenes. Generate a storyboard first.")
    wanted = payload.get("scene_ids")
    if isinstance(wanted, list) and wanted:
        wanted_set = {str(x) for x in wanted}
        chosen = [s for s in scenes if str(s.get("id")) in wanted_set]
        if len(chosen) != len(wanted_set):
            raise VideoStudioError("One or more selected scenes could not be found.")
    else:
        chosen = [s for s in scenes if _scene_uses_manim(s)]
        if not chosen:
            raise VideoStudioError("No scenes are assigned to Manim yet. Plan formula, graph, character/word-history or timeline beats with visual_mode=\"manim\" first.")
    quality = _manim_quality(payload.get("quality"))
    items = [_manim_scene_plan(project, s, s.get("manim"), quality) for s in chosen]
    for it in items:
        it["id"] = "mn_%s" % it["scene_id"]
    region = project.get("region") or "cn"
    fmt = project.get("format") or {}
    first = items[0]
    warnings: list[str] = []
    video_track = next((t for t in (project.get("timeline") or {}).get("tracks") or [] if t.get("type") == "video"), {})
    with_clips = {c.get("scene_id") for c in video_track.get("clips") or [] if c.get("scene_id")}
    replace = [it for it in items if it["scene_id"] in with_clips]
    if replace:
        warnings.append("Existing video-track clips for scene(s) %s will be replaced as each Manim render finishes. Old clips remain in Media and earlier versions stay restorable." %
                        ", ".join(str(it["scene_index"]) for it in replace))
    if quality == "draft" and (first["width"], first["height"]) != (int(fmt.get("width") or 1920), int(fmt.get("height") or 1080)):
        warnings.append("Draft quality renders %d×%d. Choose Standard for the %s×%s project canvas." %
                        (first["width"], first["height"], fmt.get("width"), fmt.get("height")))
    summary = "%d scene%s · %s quality · %dx%d @%dfps · local Manim · zero API charge" % (
        len(items), "" if len(items) == 1 else "s", quality, first["width"], first["height"], first["fps"])
    return {
        "kind": "batch_manim",
        "title": "Render Manim scenes (free) · %d scene%s" % (len(items), "" if len(items) == 1 else "s"),
        "summary": summary,
        "params": {"items": items, "quality": quality, "region": region},
        "cost": _money_est(region, 0, "Local Manim renders · free"),
        "warnings": warnings,
        "notes": [
            "All clips are rendered locally in scene order with Manim Community — no MiniMax video/image requests and no API charges.",
            "Each successful render replaces that scene's video-track clip; narration, music and other scenes are untouched.",
            "The declarative scoreboard is validated; model-written Python is never executed.",
        ],
        "region": region, "source": str(payload.get("source") or "ui"),
    }


def _html_canvas(project: dict[str, Any], quality: str) -> tuple[int, int, int]:
    return _manim_canvas(project, quality)


def _need_html_runtime() -> dict[str, Any]:
    info = video_html.runtime_info()
    if not info.get("available"):
        raise VideoStudioError("Local HTML/CSS/GSAP renderer is not ready (%s missing). %s" %
                               (", ".join(info.get("missing") or ["runtime"]), info.get("install_hint") or ""), kind="html_unavailable")
    return info


def _html_scene_plan(project: dict[str, Any], scene: dict[str, Any], raw_spec: Any, quality: str) -> dict[str, Any]:
    _need_html_runtime()
    if not isinstance(raw_spec, dict) or not raw_spec.get("beats"):
        raise VideoStudioError("Scene %s has no HTML motion scoreboard yet. Ask the Video Agent to plan HTML/CSS/GSAP beats, or use Edit storyboard." %
                               int(scene.get("index") or 0), kind="html_validation")
    duration = float(scene.get("duration_sec") or 0)
    try:
        spec = video_html.prepare_spec(raw_spec, duration_sec=duration, scene_title=str(scene.get("title") or ""))
    except video_html.HtmlSceneError as exc:
        raise VideoStudioError("Scene %s: %s" % (int(scene.get("index") or 0), str(exc)), kind="html_validation")
    w, h, fps = _html_canvas(project, quality)
    return {"scene_id": scene["id"], "scene_index": int(scene.get("index") or 0), "spec": spec, "quality": quality,
            "width": w, "height": h, "fps": fps, "duration_sec": round(duration, 3),
            "design_system": video_html.design_system(project)}


def _html_summary_kinds(spec: dict[str, Any]) -> list[str]:
    kinds = []
    for b in spec.get("beats") or []:
        if b.get("kind") not in kinds: kinds.append(b.get("kind"))
    return [str(k) for k in kinds[:4]]


def _prepare_html(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    scene = _scene_for(project, payload.get("scene_id"))
    quality = _manim_quality(payload.get("quality"))
    raw_spec = payload.get("spec") if isinstance(payload.get("spec"), dict) else payload.get("html")
    if not isinstance(raw_spec, dict): raw_spec = scene.get("html")
    item = _html_scene_plan(project, scene, raw_spec, quality)
    spec = item["spec"]; region = project.get("region") or "cn"; fmt = project.get("format") or {}
    warnings: list[str] = []
    vtrack = next((t for t in (project.get("timeline") or {}).get("tracks") or [] if t.get("type") == "video"), {})
    existing = [c for c in vtrack.get("clips") or [] if c.get("scene_id") == scene["id"]]
    if existing:
        warnings.append("Scene %s already has a clip on the video track. This free HTML render will replace it at %s; the old clip stays in Media and earlier versions remain restorable." % (int(scene.get("index") or 0), _fmt_time(scene.get("start_sec"))))
    if quality == "draft" and (item["width"], item["height"]) != _manim_canvas(project, "standard")[:2]:
        warnings.append("Draft quality renders %d×%d for quick review. Standard renders at %s×%s." % (item["width"], item["height"], fmt.get("width"), _manim_canvas(project, "standard")[1]))
    summary = "%d beat%s · %s · %dx%d @%dfps · %.1fs · zero API charge" % (
        len(spec.get("beats") or []), "" if len(spec.get("beats") or []) == 1 else "s", ", ".join(_html_summary_kinds(spec)),
        item["width"], item["height"], item["fps"], item["duration_sec"])
    ds = item["design_system"]
    return {"kind": "html", "title": "Render HTML motion · Scene %s · %s" % (item["scene_index"], scene.get("title") or "Motion graphics"),
            "summary": summary, "params": item, "cost": _money_est(region, 0, "Local HTML/CSS/GSAP + Playwright render · free"),
            "warnings": warnings,
            "notes": ["Rendered locally with Chromium + GSAP frame stepping by Playwright. No MiniMax request and no API charge.",
                      "Uses the project design system (%s) so typography, palette and spacing match Manim scenes." % ds.get("name"),
                      "Approving replaces this scene's video-track clip; narration, music and other scenes are untouched.",
                      "Custom HTML runs offline in a sandboxed browser context with no network or local resource access."],
            "region": region, "source": str(payload.get("source") or "ui")}


def _prepare_batch_html(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    _need_html_runtime()
    scenes = sorted((project.get("plan") or {}).get("scenes") or [], key=lambda s: int(s.get("index") or 0))
    wanted = payload.get("scene_ids")
    if isinstance(wanted, list) and wanted:
        wanted_set = {str(x) for x in wanted}
        chosen = [s for s in scenes if str(s.get("id")) in wanted_set]
        if len(chosen) != len(wanted_set):
            raise VideoStudioError("One or more selected scenes could not be found.")
    else:
        chosen = [s for s in scenes if _scene_uses_html(s)]
        if not chosen:
            raise VideoStudioError("No scenes are assigned to HTML/CSS/GSAP yet. Plan kinetic typography, cards, stats, bars, steps or similar beats with visual_mode=\"html\" first.")
    quality = _manim_quality(payload.get("quality"))
    items = [_html_scene_plan(project, s, s.get("html"), quality) for s in chosen]
    for it in items: it["id"] = "ht_%s" % it["scene_id"]
    region = project.get("region") or "cn"; first = items[0]; ds = video_html.design_system(project)
    warnings = []
    vtrack = next((t for t in (project.get("timeline") or {}).get("tracks") or [] if t.get("type") == "video"), {})
    with_clips = {c.get("scene_id") for c in vtrack.get("clips") or [] if c.get("scene_id")}
    replace = [it for it in items if it["scene_id"] in with_clips]
    if replace:
        warnings.append("Existing video-track clips for scene(s) %s will be replaced as each HTML render finishes." % ", ".join(str(it["scene_index"]) for it in replace))
    summary = "%d scene%s · %s quality · %dx%d @%dfps · local HTML/CSS/GSAP + Playwright · zero API charge" % (
        len(items), "" if len(items) == 1 else "s", quality, first["width"], first["height"], first["fps"])
    return {"kind": "batch_html", "title": "Render HTML motion scenes (free) · %d scene%s" % (len(items), "" if len(items) == 1 else "s"),
            "summary": summary, "params": {"items": items, "quality": quality, "region": region}, "cost": _money_est(region, 0, "Local HTML/CSS/GSAP renders · free"),
            "warnings": warnings,
            "notes": ["All clips render locally with Chromium + GSAP and are encoded by FFmpeg — no paid model is called.",
                      "All HTML and Manim scenes share the project design system (%s)." % ds.get("name"),
                      "Each successful render replaces that scene's clip; narration and other scenes stay untouched.",
                      "Custom HTML runs offline in a sandboxed browser context."],
            "region": region, "source": str(payload.get("source") or "ui")}


def _fmt_time(seconds: Any) -> str:
    try:
        total = max(0.0, float(seconds or 0))
    except Exception:
        total = 0.0
    minutes, sec = divmod(total, 60.0)
    return "%02d:%04.1f" % (int(minutes), sec)


def _plan_revision_diff(old: dict[str, Any], new: dict[str, Any]) -> tuple[list[str], list[str], list[str]]:
    """Human-readable change summary for a pending plan-revision approval card."""
    changes: list[str] = []
    warnings: list[str] = []
    changed_ids: list[str] = []
    for key, label in (("title", "Plan title"), ("logline", "Logline"), ("language", "Language"), ("duration_sec", "Total duration")):
        if old.get(key) != new.get(key):
            changes.append("%s: %s → %s" % (label, str(old.get(key) or "")[:80], str(new.get(key) or "")[:80]))
    if json.dumps(old.get("cast") or [], sort_keys=True, ensure_ascii=False) != json.dumps(new.get("cast") or [], sort_keys=True, ensure_ascii=False):
        changes.append("Cast / voices changed")
    old_scenes = {str(sc.get("id")): sc for sc in old.get("scenes") or []}
    new_scenes = {str(sc.get("id")): sc for sc in new.get("scenes") or []}
    for sid in new_scenes:
        if sid not in old_scenes:
            changes.append("Added scene %s · %s" % (sid, str(new_scenes[sid].get("title") or "")[:80])); changed_ids.append(sid)
    for sid in old_scenes:
        if sid not in new_scenes:
            changes.append("Removed scene %s · %s" % (sid, str(old_scenes[sid].get("title") or "")[:80])); changed_ids.append(sid)
    for sid, nsc in new_scenes.items():
        osc = old_scenes.get(sid)
        if osc is None:
            continue
        fields = []
        for key, label in (("title", "title"), ("duration_sec", "duration"), ("visual_mode", "visual mode"), ("on_screen_text", "on-screen text"), ("audio_cue", "audio cue"), ("teaching_note", "teaching note")):
            if osc.get(key) != nsc.get(key):
                fields.append(label)
        if [str(ln.get("text") or "") for ln in osc.get("lines") or []] != [str(ln.get("text") or "") for ln in nsc.get("lines") or []]:
            fields.append("spoken lines")
        if json.dumps(osc.get("manim"), sort_keys=True, ensure_ascii=False) != json.dumps(nsc.get("manim"), sort_keys=True, ensure_ascii=False):
            fields.append("Manim beats")
        if json.dumps(osc.get("html"), sort_keys=True, ensure_ascii=False) != json.dumps(nsc.get("html"), sort_keys=True, ensure_ascii=False):
            fields.append("HTML beats")
        if json.dumps(osc.get("h3_shot"), sort_keys=True, ensure_ascii=False) != json.dumps(nsc.get("h3_shot"), sort_keys=True, ensure_ascii=False) or str(osc.get("image_prompt") or "") != str(nsc.get("image_prompt") or ""):
            fields.append("H3 shot / image prompt")
        if fields:
            changes.append("Scene %s · %s: %s" % (sid, str(nsc.get("title") or "")[:70], ", ".join(fields)))
            changed_ids.append(sid)
        if str(osc.get("visual_mode") or "") != str(nsc.get("visual_mode") or ""):
            warnings.append("Scene %s switches renderer: %s → %s. The new renderer will look different; the old take remains in Media." % (sid, osc.get("visual_mode"), nsc.get("visual_mode")))
    if json.dumps(old.get("subtitle_plan"), sort_keys=True, ensure_ascii=False) != json.dumps(new.get("subtitle_plan"), sort_keys=True, ensure_ascii=False):
        changes.append("Subtitle plan changed")
    if json.dumps(old.get("design_system"), sort_keys=True, ensure_ascii=False) != json.dumps(new.get("design_system"), sort_keys=True, ensure_ascii=False):
        changes.append("Shared design system changed")
    if len(changed_ids) > 1:
        warnings.append("This revision touches %d scenes. Large rewrites require your explicit approval and are applied only as a draft plan." % len(changed_ids))
    return changes[:60], warnings, changed_ids


def _prepare_plan_revision(project: dict[str, Any], payload: dict[str, Any]) -> dict[str, Any]:
    raw = payload.get("plan") if isinstance(payload.get("plan"), dict) else None
    if raw is None:
        raise VideoStudioError("A plan revision needs a complete plan object.")
    if any(x.get("status") == "pending" and x.get("kind") == "plan_revision" for x in project.get("proposals") or []):
        raise VideoStudioError("A plan revision is already waiting for your approval. Review or dismiss that card before creating another one.")
    normalized = _normalize_plan(project, copy.deepcopy(raw))
    changes, warnings, changed_ids = _plan_revision_diff(project.get("plan") or {}, normalized)
    if not changes:
        raise VideoStudioError("The proposed plan has no effective changes; nothing was saved or queued.")
    region = project.get("region") or "cn"
    reason = str(payload.get("reason") or "").strip()[:1000]
    summary = "Proposed plan revision — review the diff before approving. " + (reason or "")
    return {"kind": "plan_revision", "title": "Plan revision · %d scene(s) changed" % len(changed_ids),
            "summary": summary[:1200],
            "params": {"plan": normalized, "reason": reason, "changes": changes[:60], "changed_scene_ids": changed_ids},
            "cost": _money_est(region, 0.0, "Local plan revision · no API charge"),
            "warnings": warnings + ["Nothing is saved by the Agent. Approving this card stores the revision as a DRAFT plan; you must still approve the plan on the Produce page before any rendering/export."],
            "notes": changes[:12] + (["…and %d more change(s)" % (len(changes) - 12)] if len(changes) > 12 else []),
            "region": region, "source": "director"}


def _prepare_action(project: dict[str, Any], kind: str, payload: dict[str, Any]) -> dict[str, Any]:
    kind = str(kind or "").strip().lower()
    if not isinstance(payload, dict):
        raise VideoStudioError("Action parameters must be an object.")
    if kind == "video":
        return _prepare_video_like(project, payload, rerun=False)
    if kind == "rerun":
        return _prepare_video_like(project, payload, rerun=True)
    if kind == "tts":
        return _prepare_tts(project, payload)
    if kind == "batch_tts":
        return _prepare_batch_tts(project, payload)
    if kind == "edge_tts":
        return _prepare_edge_tts(project, payload)
    if kind == "revoice":
        return _prepare_revoice(project, payload)
    if kind == "image":
        return _prepare_image(project, payload)
    if kind == "clone_voice":
        return _prepare_clone_voice(project, payload)
    if kind == "music":
        return _prepare_music(project, payload)
    if kind == "batch_keyframes":
        return _prepare_batch_keyframes(project, payload)
    if kind == "batch_video_preview":
        return _prepare_batch_video(project, payload, upgrade=False)
    if kind == "batch_video_upgrade":
        return _prepare_batch_video(project, payload, upgrade=True)
    if kind == "manim":
        return _prepare_manim(project, payload)
    if kind == "batch_manim":
        return _prepare_batch_manim(project, payload)
    if kind == "html":
        return _prepare_html(project, payload)
    if kind == "batch_html":
        return _prepare_batch_html(project, payload)
    if kind == "plan_revision":
        return _prepare_plan_revision(project, payload)
    if kind == "edit":
        operations = payload.get("operations")
        probe = copy.deepcopy(project)
        warnings = _apply_ops_to_timeline(probe, operations)
        region = project.get("region") or "cn"
        return {
            "kind": "edit", "title": str(payload.get("title") or "Edit timeline"),
            "summary": str(payload.get("summary") or "Local timeline edit · no model cost"),
            "params": {"operations": copy.deepcopy(operations), "label": str(payload.get("label") or payload.get("title") or "Video Agent edit")},
            "cost": _money_est(region, 0, "Local only · no API charge"), "warnings": warnings,
            "region": region, "source": "director",
        }
    raise VideoStudioError("Unsupported proposal type: %s" % kind)


def _store_proposal(project: dict[str, Any], prepared: dict[str, Any]) -> dict[str, Any]:
    prop = {
        "id": _uid("prp_", 12), "status": "pending", "created_at": _now(),
        "payload_hash": hashlib.sha256(json.dumps(
            {"kind": prepared.get("kind"), "params": prepared.get("params"), "region": prepared.get("region")},
            sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:24],
        **copy.deepcopy(prepared),
    }
    proposals = project.setdefault("proposals", [])
    proposals.append(prop)
    # Keep all pending/running cards plus a bounded recent history.
    if len(proposals) > 100:
        keep = [p for p in proposals if p.get("status") in ("pending", "running")]
        done = [p for p in proposals if p.get("status") not in ("pending", "running")][-60:]
        project["proposals"] = sorted(keep + done, key=lambda p: p.get("created_at") or "")
    return prop


def create_proposal(project_id: str, kind: str, payload: dict[str, Any]) -> dict[str, Any]:
    payload = copy.deepcopy(payload) if isinstance(payload, dict) else {}
    normalized_kind = str(kind or "").strip().lower()
    # Continuity references are prepared outside the project lock because Flash
    # vision can take a few seconds. Failed preparation never blocks the card;
    # it is reported as a warning on the proposal instead.
    if normalized_kind in ("video", "rerun") and payload.get("use_continuity", True) and payload.get("scene_id"):
        try:
            _sc = _scene_for(_read_project_unlocked(project_id), str(payload.get("scene_id")))
            if _h3_anchor_mode(_sc) == "reference":
                import video_continuity
                cont = video_continuity.prepare_continuity(project_id, str(payload.get("scene_id")), copy.deepcopy(payload))
                if isinstance(cont, dict):
                    payload["_continuity"] = cont
        except Exception as exc:
            payload["_continuity"] = {
                "applied": False, "refs": [], "prompt_addendum": "", "mode": None, "review": None,
                "warnings": ["Continuity reference preparation failed: %s" % str(exc)[:300]],
            }
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        try:
            prepared = _prepare_action(project, kind, payload or {})
        except mm.MinimaxError as exc:
            raise VideoStudioError(exc.message, kind=exc.kind)
        prop = _store_proposal(project, prepared)
        _write_project_unlocked(project)
        return copy.deepcopy(prop)


def dismiss_proposal(project_id: str, proposal_id: str, reason: str = "") -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        prop = next((p for p in project.get("proposals") or [] if p.get("id") == proposal_id), None)
        if not prop:
            raise VideoStudioError("Proposal not found.", kind="not_found", status=404)
        if prop.get("status") == "running":
            raise VideoStudioError("A running MiniMax task cannot be dismissed here. Wait for it to finish.")
        if prop.get("status") not in ("pending", "failed") and not (prop.get("status") == "succeeded" and (prop.get("result") or {}).get("pending_take")):
            raise VideoStudioError("Only pending or failed cards can be dismissed.")
        if prop.get("status") == "succeeded":
            prop["result"]["pending_take"] = False
            prop["result"]["message"] = "Old take kept. New take remains in Media."
        else:
            prop["status"] = "dismissed"
            prop["result"] = {"message": reason or "Dismissed by user."}
    _mutate_project(project_id, apply)
    return get_project(project_id)


_RUNNING_JOBS: set[str] = set()
_RUNNING_JOBS_LOCK = threading.Lock()


def _spawn_job_thread(project_id: str, job_id: str, fn: Callable[..., None], *, resume: bool = False) -> None:
    key = project_id + ":" + job_id
    with _RUNNING_JOBS_LOCK:
        if key in _RUNNING_JOBS:
            return
        _RUNNING_JOBS.add(key)

    def runner() -> None:
        try:
            fn(project_id, job_id, resume=resume)
            try:
                pv = get_project(project_id)
                job = next((j for j in pv.get("jobs") or [] if str(j.get("id")) == str(job_id)), None)
                if job is not None and pv.get("auto_produce") and job.get("status") == "succeeded":
                    try:
                        _mark_auto_reexport_after_job(project_id, job_id)
                    except Exception:
                        pass
                if job is not None and pv.get("auto_produce") and (job.get("status") == "succeeded" or (job.get("kind") == "edge_tts" and job.get("status") == "failed")):
                    # A very fast job (e.g. an immediately failing Edge TTS call) can finish while
                    # approve_plan's own auto_advance call still holds the project guard. Wait briefly
                    # so our follow-up pass is not dropped without creating the paid fallback card.
                    for _wait in range(200):
                        with _AUTO_ADVANCE_LOCK:
                            busy_auto = project_id in _AUTO_ADVANCING
                        if not busy_auto:
                            break
                        time.sleep(0.05)
                    auto_advance_project(project_id)
            except Exception:
                pass
        except Exception as exc:  # never leave a job silently "running"
            try:
                _fail_job(project_id, job_id, "Unexpected worker error: %s" % str(exc)[:500])
            except Exception:
                pass
        finally:
            with _RUNNING_JOBS_LOCK:
                _RUNNING_JOBS.discard(key)

    threading.Thread(target=runner, daemon=True, name="kfw-video-%s" % job_id[-6:]).start()


_AUTO_REEXPORT_JOB_KINDS = {
    "video", "rerun", "tts", "batch_tts", "edge_tts", "revoice", "music",
    "manim", "batch_manim", "html", "batch_html",
    "batch_video_preview", "batch_video_upgrade",
}


def _mark_auto_reexport_after_job(project_id: str, job_id: str) -> bool:
    """A successful content-changing job makes the previous export/review stale in auto mode.

    The auto-advance hook (or a later one-click finish) will then re-export and start a fresh
    quality review instead of leaving the task list showing the old review forever.
    """
    matched = {"value": False}

    def apply(pr: dict[str, Any]) -> None:
        job = next((j for j in pr.get("jobs") or [] if str(j.get("id")) == str(job_id)), None)
        if not job or job.get("status") != "succeeded":
            return
        if str(job.get("kind") or "") not in _AUTO_REEXPORT_JOB_KINDS:
            return
        pr["_needs_auto_reexport"] = True
        matched["value"] = True

    _mutate_project(project_id, apply)
    return matched["value"]


def approve_proposal(project_id: str, proposal_id: str) -> dict[str, Any]:
    """Approve a pending change. Local edits apply immediately; paid actions run as jobs."""
    launch: tuple[str, str] | None = None
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        prop = next((p for p in project.get("proposals") or [] if p.get("id") == proposal_id), None)
        if not prop:
            raise VideoStudioError("Proposal not found.", kind="not_found", status=404)
        if prop.get("status") != "pending":
            raise VideoStudioError("This proposal is no longer pending. Create a fresh one before approving.")
        # Approval is bound to the reviewed payload hash.
        expected = hashlib.sha256(json.dumps(
            {"kind": prop.get("kind"), "params": prop.get("params"), "region": prop.get("region")},
            sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:24]
        if expected != prop.get("payload_hash"):
            prop["status"] = "stale"
            _write_project_unlocked(project)
            raise VideoStudioError("This proposal changed after review and is now stale. Create it again.")
        kind = prop.get("kind")
        if kind == "edit":
            _apply_ops_to_timeline(project, prop["params"].get("operations") or [])
            prop["status"] = "succeeded"; prop["approved_at"] = _now(); prop["executed_at"] = _now()
            prop["result"] = {"message": "Applied as a local timeline edit. Undo or restore any earlier version if needed."}
            _create_version_in(project, prop["params"].get("label") or prop.get("title") or "Video Agent edit",
                               "Approved zero-cost edit proposal", "edit")
            _append_chat_in(project, "assistant", "已完成这次本地编辑，未调用付费模型。",
                            {"kind": "edit_applied", "proposal_id": prop["id"]})
            _write_project_unlocked(project)
            return get_project(project_id)
        if kind == "plan_revision":
            normalized = _normalize_plan(project, copy.deepcopy((prop.get("params") or {}).get("plan") or {}))
            project["plan"] = normalized
            project["plan_status"] = "draft"
            normalized["status"] = "draft"; normalized["approved_at"] = None
            project.setdefault("plan_history", []).append({"at": _now(), "label": "Approved plan revision (draft)", "source": "revision"})
            project["updated_at"] = _now()
            _create_version_in(project, "Approved plan revision · draft", str(prop.get("summary") or "")[:500], "edit")
            prop["status"] = "succeeded"; prop["approved_at"] = _now(); prop["executed_at"] = _now()
            prop["result"] = {"message": "Revision stored as a DRAFT plan. Review it on the Produce page and approve the plan before anything is re-rendered or exported."}
            _write_project_unlocked(project)
            return get_project(project_id)
        prop["status"] = "running"; prop["approved_at"] = _now(); prop["result"] = None
        job_id = _uid("job_", 12)
        job = {"id": job_id, "proposal_id": prop["id"], "kind": kind, "status": "running",
               "region": prop.get("region"), "created_at": _now(), "updated_at": _now(),
               "attempts": 1, "task_id": None, "error": None}
        if kind in ("batch_keyframes", "batch_video_preview", "batch_video_upgrade", "batch_manim", "batch_html", "batch_tts", "edge_tts"):
            job["items"] = [{"id": str(it.get("id")), "scene_id": it.get("scene_id"), "scene_index": it.get("scene_index"),
                             "status": "queued", "task_id": None, "error": None, "provider_status": None}
                            for it in (prop.get("params") or {}).get("items") or []]
            job["model"] = (prop.get("params") or {}).get("model") or ("manim-local" if kind == "batch_manim" else ("html-local" if kind == "batch_html" else None))
            job["resolution"] = (prop.get("params") or {}).get("resolution")
        project.setdefault("jobs", []).append(job)
        project["jobs"] = project["jobs"][-120:]
        _write_project_unlocked(project)
        launch = (job_id, kind)
    if launch:
        job_id, kind = launch
        fn = {"video": _run_video_job, "rerun": _run_video_job, "tts": _run_tts_job, "batch_tts": _run_tts_batch_job, "edge_tts": _run_edge_tts_batch_job, "revoice": _run_revoice_job,
              "image": _run_image_job, "clone_voice": _run_clone_job, "music": _run_music_job,
              "manim": _run_manim_job, "batch_manim": _run_manim_batch_job,
              "html": _run_html_job, "batch_html": _run_html_batch_job,
              "batch_keyframes": _run_batch_keyframes_job,
              "batch_video_preview": _run_batch_video_job, "batch_video_upgrade": _run_batch_video_job}.get(kind)
        if fn is None:
            _fail_job(project_id, job_id, "No worker exists for this action type.")
        else:
            _spawn_job_thread(project_id, job_id, fn)
    return get_project(project_id)


def _find_job(project: dict[str, Any], job_id: str) -> tuple[dict[str, Any], dict[str, Any]]:
    job = next((j for j in project.get("jobs") or [] if j.get("id") == job_id), None)
    if not job:
        raise VideoStudioError("Job not found.", kind="not_found", status=404)
    prop = next((p for p in project.get("proposals") or [] if p.get("id") == job.get("proposal_id")), None)
    if not prop:
        raise VideoStudioError("Proposal not found.", kind="not_found", status=404)
    return job, prop


def _fail_job(project_id: str, job_id: str, message: str) -> None:
    with _lock_for("project:" + project_id):
        try:
            project = _read_project_unlocked(project_id)
            job, prop = _find_job(project, job_id)
        except VideoStudioError:
            return
        job["status"] = "failed"; job["error"] = str(message)[:1000]; job["updated_at"] = _now()
        prop["status"] = "failed"; prop["result"] = {"error": job["error"]}
        if prop.get("kind") in ("html", "batch_html"):
            _append_chat_in(project, "assistant", "这次本地 HTML/GSAP 渲染没有完成：%s。没有产生任何 MiniMax 费用；修正模板、文案或布局后可重新创建免费卡片。" % job["error"][:300],
                            {"kind": "job_failed", "proposal_id": prop["id"], "job_id": job_id})
        elif prop.get("kind") in ("manim", "batch_manim"):
            _append_chat_in(project, "assistant", "这次本地 Manim 渲染没有完成：%s。没有产生任何 MiniMax 费用；修正公式、分镜或布局后可以重新创建免费卡片。" % job["error"][:300],
                            {"kind": "job_failed", "proposal_id": prop["id"], "job_id": job_id})
        else:
            _append_chat_in(project, "assistant", "这次操作没有完成：%s。没有自动重试，也不会重复提交付费任务；你可以检查设置后重新创建变化卡片。" % job["error"][:300],
                            {"kind": "job_failed", "proposal_id": prop["id"], "job_id": job_id})
        _write_project_unlocked(project)


def _accounting_add(project: dict[str, Any], job: dict[str, Any], prop: dict[str, Any],
                    actual_usage: Any = None, cost_override: dict[str, Any] | None = None) -> None:
    project.setdefault("accounting", []).append({
        "id": _uid("bil_", 10), "at": _now(), "kind": prop.get("kind"), "job_id": job.get("id"),
        "proposal_id": prop.get("id"), "title": prop.get("title"), "region": prop.get("region"),
        "cost": copy.deepcopy(cost_override if cost_override is not None else (prop.get("cost") or {})),
        "task_id": job.get("task_id"),
        "provider_usage": copy.deepcopy(actual_usage) if actual_usage is not None else None,
        "note": "Estimate from review card; actual charge is determined by MiniMax usage.",
    })
    project["accounting"] = project["accounting"][-300:]


def _build_video_payload(project: dict[str, Any], params: dict[str, Any]) -> dict[str, Any]:
    scene = _scene_for(project, params.get("scene_id"))
    anchor_mode = "reference" if str(params.get("anchor_mode") or "first_frame").lower() == "reference" else "first_frame"
    reference_kind = "video" if str(params.get("reference_kind") or "").lower() == "video" else "picture"
    approved_id = str(params.get("keyframe_asset_id") or scene.get("keyframe_approved_asset_id") or "")
    approved = next((a for a in project.get("assets") or [] if a.get("id") == approved_id and a.get("kind") == "image"), None)
    video_ref_id = str(params.get("video_reference_asset_id") or scene.get("h3_reference_video_approved_asset_id") or "")
    video_ref = next((a for a in project.get("assets") or [] if a.get("id") == video_ref_id and a.get("kind") == "video"), None)
    if reference_kind == "video":
        err = _video_reference_error(video_ref, project)
        if err:
            raise VideoStudioError("The confirmed key short video reference for Scene %s is missing or invalid: %s" % (scene.get("index"), err))
    elif not approved:
        raise VideoStudioError("The confirmed key picture for Scene %s is missing. Confirm a still or a key short video in the Still Lookbook first." % scene.get("index"))
    content: list[dict[str, Any]] = [{"type": "text", "text": str(params.get("prompt") or "")}]
    total = len(content[0]["text"].encode("utf-8"))
    image_count = 0
    seen: set[str] = set()

    def add_video(asset: dict[str, Any]) -> None:
        nonlocal total
        if asset.get("id") in seen:
            return
        err = _video_reference_error(asset, project)
        if err:
            raise VideoStudioError("Key short video reference: " + err)
        path = resolve_asset_path(project["id"], asset["id"])
        ext = Path(asset.get("file") or "").suffix.lower()
        mime = {".mov": "video/quicktime", ".m4v": "video/mp4"}.get(ext, "video/mp4")
        raw = path.read_bytes()
        if total + int(len(raw) * 1.37) > 60 * 1024 * 1024:
            raise VideoStudioError("The key short video makes the MiniMax request exceed the 64 MB body limit. Choose a shorter/smaller clip (under ~40 MB) or fewer references.")
        total += int(len(raw) * 1.37)
        content.append({"type": "video_url", "video_url": {"url": "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))},
                        "role": "reference_video"})
        seen.add(asset["id"])

    def add_image(asset: dict[str, Any], role: str = "reference_image") -> None:
        nonlocal total, image_count
        if asset.get("id") in seen:
            return
        if image_count >= 9:
            raise VideoStudioError("MiniMax accepts at most 9 reference images per request.")
        path = resolve_asset_path(project["id"], asset["id"])
        ext = Path(asset.get("file") or "").suffix.lower()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(ext, "image/png")
        raw = path.read_bytes()
        if len(raw) > 30 * 1024 * 1024:
            raise VideoStudioError("Reference image %s exceeds MiniMax's 30 MB per-image limit." % asset.get("name"))
        if total + int(len(raw) * 1.37) > 50 * 1024 * 1024:
            raise VideoStudioError("Reference images are too large for a MiniMax request body (64 MB limit including Base64 inflation).")
        total += int(len(raw) * 1.37)
        content.append({"type": "image_url", "image_url": {"url": "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))},
                        "role": role})
        image_count += 1; seen.add(asset["id"])

    def add_audio(asset: dict[str, Any]) -> None:
        nonlocal total
        if asset.get("id") in seen:
            return
        err = _audio_reference_error(asset, project)
        if err:
            raise VideoStudioError("Reference audio: " + err)
        path = resolve_asset_path(project["id"], asset["id"])
        ext = Path(asset.get("file") or "").suffix.lower()
        mime = {".wav": "audio/wav"}.get(ext, "audio/mpeg")
        raw = path.read_bytes()
        if total + int(len(raw) * 1.37) > 60 * 1024 * 1024:
            raise VideoStudioError("The reference audio makes the MiniMax request exceed the 64 MB body limit. Choose smaller/shorter references.")
        total += int(len(raw) * 1.37)
        content.append({"type": "audio_url", "audio_url": {"url": "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))},
                        "role": "reference_audio"})
        seen.add(asset["id"])

    extra = params.get("extra_refs") if isinstance(params.get("extra_refs"), dict) else _h3_extra_refs(project, scene)

    def _extra_assets(key: str, kind: str) -> list[dict[str, Any]]:
        assets_out: list[dict[str, Any]] = []
        for item in extra.get(key) or []:
            aid = str(item.get("asset_id") if isinstance(item, dict) else item)
            asset = next((a for a in project.get("assets") or [] if a.get("id") == aid and a.get("kind") == kind), None)
            if not asset:
                raise VideoStudioError("An additional reference %s asset is missing. Recreate the review card." % kind)
            assets_out.append(asset)
        return assets_out

    extra_images = _extra_assets("images", "image"); extra_videos = _extra_assets("videos", "video"); extra_audios = _extra_assets("audios", "audio")
    has_extra = bool(extra_images or extra_videos or extra_audios)
    # Extra reference images come first so their prompt numbering starts at reference image 1.
    for asset in extra_images:
        add_image(asset)
    if reference_kind == "video":
        # Reference generation accepts a combination of reference images and reference videos; never mix frames here.
        for ref in params.get("continuity_refs") or []:
            asset = next((a for a in project.get("assets") or [] if a.get("id") == ref.get("asset_id") and a.get("kind") == "image"), None)
            if not asset:
                raise VideoStudioError("A continuity reference image is missing. Create a fresh review card.")
            add_image(asset)
        if params.get("include_cast_refs", True):
            for cid in scene.get("cast_ids") or []:
                member = _cast_for(project, cid)
                aid = (member or {}).get("reference_asset_id")
                asset = next((a for a in project.get("assets") or [] if a.get("id") == aid and a.get("kind") == "image"), None)
                if asset:
                    add_image(asset)
        add_video(video_ref)
        for asset in extra_videos:
            add_video(asset)
        for asset in extra_audios:
            add_audio(asset)
    elif anchor_mode == "first_frame" and not has_extra:
        # MiniMax H3 accepts first_frame/last_frame roles OR reference_image roles, not both.
        # The explicitly confirmed still is therefore the sole first-frame anchor.
        add_image(approved, "first_frame")
    else:
        # Reference mode: additional reference images come first, then continuity frames, the confirmed key picture and cast photos.
        for ref in params.get("continuity_refs") or []:
            asset = next((a for a in project.get("assets") or [] if a.get("id") == ref.get("asset_id") and a.get("kind") == "image"), None)
            if not asset:
                raise VideoStudioError("A continuity reference image is missing. Create a fresh review card.")
            add_image(asset)
        add_image(approved, "reference_image")
        if params.get("include_cast_refs", True):
            for cid in scene.get("cast_ids") or []:
                member = _cast_for(project, cid)
                aid = (member or {}).get("reference_asset_id")
                asset = next((a for a in project.get("assets") or [] if a.get("id") == aid and a.get("kind") == "image"), None)
                if asset:
                    add_image(asset)
        for asset in extra_videos:
            add_video(asset)
        for asset in extra_audios:
            add_audio(asset)
    payload: dict[str, Any] = {
        "model": params["model"], "content": content, "resolution": params["resolution"],
        "duration": int(params["duration"]), "ratio": params["ratio"],
        "generate_audio": bool(params.get("generate_audio", False)),
    }
    model_info = mm.get_capabilities(params["region"])["video"].get(params["model"], {})
    if model_info.get("prompt_expansion") and params.get("prompt_expansion"):
        payload["extra"] = {"prompt_expansion_mode": params["prompt_expansion"]}
    return payload

def _batch_item_update(project_id: str, job_id: str, item_id: str, **fields: Any) -> dict[str, Any] | None:
    with _lock_for("project:" + project_id):
        try:
            project = _read_project_unlocked(project_id)
            job, _prop = _find_job(project, job_id)
        except VideoStudioError:
            return None
        item = next((it for it in job.get("items") or [] if str(it.get("id")) == str(item_id)), None)
        if not item:
            return None
        item.update(fields)
        item["updated_at"] = _now()
        job["updated_at"] = _now()
        _write_project_unlocked(project)
        return copy.deepcopy(item)


def _batch_item(project_id: str, job_id: str, item_id: str) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any], dict[str, Any]] | None:
    with _lock_for("project:" + project_id):
        try:
            project = _read_project_unlocked(project_id)
            job, prop = _find_job(project, job_id)
        except VideoStudioError:
            return None
        item = next((it for it in job.get("items") or [] if str(it.get("id")) == str(item_id)), None)
        if not item:
            return None
        param = next((x for x in (prop.get("params") or {}).get("items") or [] if str(x.get("id")) == str(item_id)), None)
        return copy.deepcopy(job), copy.deepcopy(prop), copy.deepcopy(item), copy.deepcopy(param or {})


def _image_asset_data_url(project_id: str, asset: dict[str, Any]) -> str:
    path = resolve_asset_path(project_id, asset["id"])
    raw = path.read_bytes()
    if len(raw) > 30 * 1024 * 1024:
        raise VideoStudioError("Reference image %s exceeds MiniMax's 30 MB per-image limit." % asset.get("name"))
    ext = Path(asset.get("file") or path).suffix.lower()
    mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(ext, "image/jpeg")
    return "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))


def _batch_keyframe_request(project_id: str, job_id: str, item_id: str) -> dict[str, Any]:
    """Run one synchronous H3 image call for a batch keyframe item.

    The caller persists the returned provider URL before downloading it. This
    function never retries the billable POST.
    """
    loaded = _batch_item(project_id, job_id, item_id)
    if loaded is None:
        raise VideoStudioError("Batch keyframe item not found.")
    job, prop, item, param = loaded
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
    scene = _scene_for(project, param.get("scene_id"))
    region = param.get("region") or job.get("region") or "cn"
    refs: list[tuple[str, str]] = []
    seen_ids: set[str] = set()
    assets = {a.get("id"): a for a in project.get("assets") or []}
    # Sequential scene order lets Scene N use Scene N-1's new key image as its
    # strongest visual reference. Find the nearest earlier scene with a key image.
    for prior in sorted(project.get("plan", {}).get("scenes") or [], key=lambda s: int(s.get("index") or 0), reverse=True):
        if int(prior.get("index") or 0) >= int(scene.get("index") or 0):
            continue
        asset = assets.get(prior.get("keyframe_asset_id"))
        if asset and asset.get("kind") == "image":
            refs.append(("previous scene %d key image" % int(prior.get("index") or 0),
                         _image_asset_data_url(project_id, asset)))
            seen_ids.add(asset.get("id"))
            break
    if not refs:
        # Existing one-off final clips (especially those made before the batch
        # workflow) have no per-scene key image. A still from the previous final
        # clip still anchors the next keyframe to the already-approved look.
        import video_media
        for prior in sorted(project.get("plan", {}).get("scenes") or [], key=lambda s: int(s.get("index") or 0), reverse=True):
            if int(prior.get("index") or 0) >= int(scene.get("index") or 0):
                continue
            vid_id = prior.get("active_video_asset_id") or ((prior.get("video_asset_ids") or [None])[-1])
            asset = assets.get(vid_id)
            if not (asset and asset.get("kind") in ("video", "export")):
                continue
            try:
                path = resolve_asset_path(project_id, asset["id"])
                at = max(0.0, float(asset.get("duration") or 4.0) - 0.25)
                frame = video_media.extract_frame_data_url(path, at, width=768)
            except Exception:
                frame = ""
            if isinstance(frame, str) and "," in frame:
                refs.append(("previous scene %d final clip frame" % int(prior.get("index") or 0), frame))
                seen_ids.add(asset.get("id"))
                break
    for cid in scene.get("cast_ids") or []:
        member = _cast_for(project, cid)
        if not member:
            continue
        asset = assets.get(member.get("reference_asset_id"))
        if asset and asset.get("kind") == "image" and asset.get("id") not in seen_ids:
            refs.append(("cast likeness: %s" % (member.get("name") or cid), _image_asset_data_url(project_id, asset)))
            seen_ids.add(asset.get("id"))
    if len(refs) > 8:
        refs = refs[:8]
    zh = str((project.get("brief") or {}).get("language") or "").lower().startswith("zh")
    parts = [str(param.get("prompt") or "").strip()]
    if zh:
        parts.append("请生成本镜的单帧关键图（动画首帧），构图完整清晰，主体与场景适合作为后续图生视频的起始画面；不要生成任何文字、字幕、水印或界面元素。")
        if refs:
            parts.append("参考图顺序：%s。请优先匹配上一镜关键图的人物身份、脸型、发型、年龄段、服装、房间布置、光线、配色与道具；角色参考照只用于匹配对应角色外观，不要复制其背景。"
                         % "；".join("%d=%s" % (i + 1, label) for i, (label, _url) in enumerate(refs)))
    else:
        parts.append("Create a single clean keyframe image for the opening frame of this animated shot. Keep the composition clear and production-ready; no text, subtitles, watermarks or UI elements.")
        if refs:
            parts.append("Reference images: %s. Match the previous scene key image's character identities, faces, hairstyles, ages, wardrobe, room layout, lighting, palette and props. Cast photos are likeness references only; do not copy their backgrounds. Keep the setting and cast consistent."
                         % "; ".join("%d=%s" % (i + 1, label) for i, (label, _url) in enumerate(refs)))
    prompt = "\n\n".join(x for x in parts if x)
    images = [url for _label, url in refs]
    if images:
        return mm.edit_image(region, prompt=prompt, images=images, model=param.get("model"),
                             size="auto", aspect_ratio=param.get("aspect_ratio"), area=param.get("area"),
                             output_format="jpeg")
    return mm.generate_image(region, prompt=prompt, model=param.get("model"), size="auto",
                             aspect_ratio=param.get("aspect_ratio"), area=param.get("area"),
                             output_format="jpeg")


def _run_batch_keyframes_job(project_id: str, job_id: str, resume: bool = False) -> None:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, _prop = _find_job(project, job_id)
        if job.get("kind") != "batch_keyframes":
            return
        item_ids = [str(it.get("id")) for it in job.get("items") or []]
    for item_id in item_ids:
        state = _batch_item(project_id, job_id, item_id)
        if state is None:
            continue
        _job, _proposal, item, _param = state
        status = str(item.get("status") or "queued")
        if status in ("succeeded", "failed"):
            continue
        if status == "creating":
            _batch_item_update(project_id, job_id, item_id, status="failed",
                               error="The local worker restarted during this synchronous keyframe call; it was not retried automatically to avoid a duplicate charge. Check the provider console before trying again.")
            continue
        provider_result = item.get("provider_result") if isinstance(item.get("provider_result"), dict) else {}
        if status != "downloading" or not provider_result.get("url"):
            _batch_item_update(project_id, job_id, item_id, status="creating", error=None)
            try:
                result = _batch_keyframe_request(project_id, job_id, item_id)
            except mm.MinimaxError as exc:
                _batch_item_update(project_id, job_id, item_id, status="failed", error=exc.message[:800])
                continue
            except Exception as exc:
                _batch_item_update(project_id, job_id, item_id, status="failed",
                                   error="Keyframe generation failed: %s" % str(exc)[:600])
                continue
            if not isinstance(result, dict) or not result.get("url"):
                _batch_item_update(project_id, job_id, item_id, status="failed", error="MiniMax returned no image URL.")
                continue
            provider_result = {"url": result.get("url"), "request_id": result.get("request_id"),
                               "revised_prompt": result.get("revised_prompt"), "usage": result.get("usage"),
                               "size": result.get("size")}
            _batch_item_update(project_id, job_id, item_id, status="downloading", error=None,
                               provider_result=copy.deepcopy(provider_result), provider_url=provider_result.get("url"))
        tmp_dir = data_dir() / "tmp"; tmp_dir.mkdir(exist_ok=True)
        tmp_image = tmp_dir / (_uid("bkdownload_", 12) + ".jpg")
        try:
            mm.download_url(str(provider_result.get("url")), tmp_image)
        except Exception as exc:
            _batch_item_update(project_id, job_id, item_id, status="failed",
                               error="Keyframe was generated but its file download failed: %s" % str(exc)[:400])
            tmp_image.unlink(missing_ok=True)
            continue
        try:
            with _lock_for("project:" + project_id):
                fresh = _read_project_unlocked(project_id)
                fresh_job, fresh_prop = _find_job(fresh, job_id)
                fresh_item = next(it for it in fresh_job.get("items") or [] if str(it.get("id")) == str(item_id))
                if fresh_prop.get("status") != "running":
                    tmp_image.unlink(missing_ok=True)
                    return
                param = next(it for it in (fresh_prop.get("params") or {}).get("items") or [] if str(it.get("id")) == str(item_id))
                scene = _scene_for(fresh, param.get("scene_id"))
                asset = _store_asset_path(
                    fresh, tmp_image, kind="image", name="Keyframe · %s" % (scene.get("title") or "Scene"),
                    ext=".jpg", move=True,
                    provenance={"source": "minimax", "kind": "image", "region": param.get("region") or "cn",
                                "model": param.get("model"), "prompt": param.get("prompt"),
                                "revised_prompt": provider_result.get("revised_prompt"),
                                "usage": provider_result.get("usage"), "request_id": provider_result.get("request_id"),
                                "approved_proposal_id": fresh_prop.get("id"), "batch_proposal_id": fresh_prop.get("id"),
                                "for_scene_id": scene.get("id"), "regen_mode": "batch", "base_prompt": param.get("prompt")},
                )
                params_for_state = {**param, "regen_mode": "batch", "approved_proposal_id": fresh_prop.get("id")}
                _apply_keyframe_result(fresh, scene, asset, params_for_state)
                scene["keyframe_generated_at"] = _now()
                fresh_item.update({"status": "succeeded", "asset_id": asset["id"], "provider_status": "succeeded",
                                   "updated_at": _now(), "error": None})
                fresh_job["updated_at"] = _now()
                _write_project_unlocked(fresh)
        except Exception as exc:
            tmp_image.unlink(missing_ok=True)
            _batch_item_update(project_id, job_id, item_id, status="failed",
                               error="Could not save the generated keyframe: %s" % str(exc)[:400])
    _finalize_batch_keyframes_job(project_id, job_id)


def _finalize_batch_keyframes_job(project_id: str, job_id: str) -> None:
    with _lock_for("project:" + project_id):
        try:
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
        except VideoStudioError:
            return
        if fresh_prop.get("status") != "running":
            return
        items = fresh_job.get("items") or []
        total = len(items)
        succeeded = [it for it in items if it.get("status") == "succeeded"]
        failed = [it for it in items if it.get("status") != "succeeded"]
        fresh_job["updated_at"] = _now()
        fresh_job["progress"] = {"done": total, "succeeded": len(succeeded), "failed": len(failed), "total": total}
        if not failed:
            fresh_job["status"] = "succeeded"; fresh_job["error"] = None
            fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {"succeeded": len(succeeded), "failed": 0, "total": total,
                                    "asset_ids": [it.get("asset_id") for it in succeeded],
                                    "status": "awaiting_review",
                                    "message": "%d hero picture(s) generated and awaiting your confirmation in Still Lookbook. H3 video cards stay locked until confirmed." % len(succeeded)}
        else:
            msg = "%d of %d keyframes failed. %s succeeded and remain available; fix the issue and generate the missing keyframes." % (
                len(failed), total, len(succeeded)) if succeeded else "All %d keyframe generations failed: %s" % (
                total, (failed[0].get("error") or "unknown error")[:300])
            fresh_job["status"] = "failed"; fresh_job["error"] = msg
            fresh_prop["status"] = "failed"
            fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {"error": msg, "succeeded": len(succeeded), "failed": len(failed), "total": total,
                                    "asset_ids": [it.get("asset_id") for it in succeeded if it.get("asset_id")],
                                    "failed_items": [{"scene_id": it.get("scene_id"), "error": it.get("error")} for it in failed]}
        if not fresh_job.get("accounting_recorded") and total and succeeded:
            cost_override = copy.deepcopy(fresh_prop.get("cost") or {})
            if len(succeeded) < total and cost_override.get("amount") is not None:
                cost_override["amount"] = round(float(cost_override["amount"]) * len(succeeded) / total, 4)
                cost_override["label"] = "Prorated estimate for %d of %d keyframe(s)" % (len(succeeded), total)
            _accounting_add(fresh, fresh_job, fresh_prop, {"batch_items": [it.get("id") for it in succeeded]}, cost_override=cost_override)
            fresh_job["accounting_recorded"] = True
        if succeeded:
            _create_version_in(fresh, "Generated %d keyframe(s)" % len(succeeded),
                               "%s · %s" % ((fresh_prop.get("params") or {}).get("model"), (fresh_prop.get("params") or {}).get("area")), "generate")
        _append_chat_in(fresh, "assistant",
                        "已生成 %d / %d 张关键图，已加入 Still Lookbook 等你确认（未确认前不会创建 H3 视频卡片）。可在 Lookbook 中比较候选、确认理想英雄画面、要求新候选或基于当前图微调；全部确认后再创建视频卡片。%s" % (
                            len(succeeded), total, ("还有 %d 张失败，可再次点击生成缺失关键图。" % len(failed)) if failed else ""),
                        {"kind": "batch_keyframes", "proposal_id": fresh_prop.get("id"), "job_id": job_id})
        _write_project_unlocked(fresh)


def _build_batch_video_item_payload(project: dict[str, Any], item: dict[str, Any]) -> dict[str, Any]:
    scene = _scene_for(project, item.get("scene_id"))
    text = str(item.get("prompt") or "")
    reference_kind = "video" if str(item.get("reference_kind") or "").lower() == "video" else "picture"
    anchor_mode = "reference" if str(item.get("anchor_mode") or "first_frame").lower() == "reference" else "first_frame"
    key_id = str(item.get("keyframe_asset_id") or item.get("first_frame_asset_id") or "")
    if anchor_mode == "reference" and not key_id:
        key_id = str((item.get("reference_asset_ids") or [""])[0])
    key_asset = next((a for a in project.get("assets") or [] if a.get("id") == key_id and a.get("kind") == "image"), None)
    video_ref_id = str(item.get("video_reference_asset_id") or "")
    video_ref_asset = next((a for a in project.get("assets") or [] if a.get("id") == video_ref_id and a.get("kind") == "video"), None)
    if reference_kind == "video":
        err = _video_reference_error(video_ref_asset, project)
        if err:
            raise VideoStudioError("Key short video reference for Scene %s is missing or invalid: %s" % (scene.get("index"), err))
    elif not key_asset:
        raise VideoStudioError("The confirmed key picture for Scene %s is missing from Still Lookbook. Recreate the card." % scene.get("index"))
    content: list[dict[str, Any]] = [{"type": "text", "text": text}]
    raw_total = len(text.encode("utf-8")); images: list[dict[str, Any]] = []; seen: set[str] = set()

    def append_video(asset: dict[str, Any]) -> None:
        nonlocal raw_total
        if asset.get("id") in seen:
            return
        err = _video_reference_error(asset, project)
        if err:
            raise VideoStudioError("Key short video reference: " + err)
        path = resolve_asset_path(project["id"], asset["id"])
        ext = Path(asset.get("file") or "").suffix.lower()
        mime = {".mov": "video/quicktime", ".m4v": "video/mp4"}.get(ext, "video/mp4")
        raw = path.read_bytes()
        if raw_total + int(len(raw) * 1.37) > 60 * 1024 * 1024:
            raise VideoStudioError("The key short video makes the MiniMax request exceed the 64 MB body limit. Choose a shorter/smaller clip.")
        raw_total += int(len(raw) * 1.37)
        content.append({"type": "video_url", "video_url": {"url": "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))},
                        "role": "reference_video"})
        seen.add(asset["id"])

    def append_image(asset: dict[str, Any], role: str) -> None:
        nonlocal raw_total
        if asset.get("id") in seen or len(images) >= 9:
            return
        path = resolve_asset_path(project["id"], asset["id"])
        ext = Path(asset.get("file") or "").suffix.lower()
        mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".webp": "image/webp"}.get(ext, "image/jpeg")
        raw = path.read_bytes()
        if len(raw) > 30 * 1024 * 1024:
            raise VideoStudioError("Key image %s exceeds MiniMax's 30 MB per-image limit." % asset.get("name"))
        if raw_total + int(len(raw) * 1.37) > 50 * 1024 * 1024:
            raise VideoStudioError("The confirmed image(s) are too large for a MiniMax request body.")
        raw_total += int(len(raw) * 1.37)
        content.append({"type": "image_url", "image_url": {"url": "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))},
                        "role": role})
        seen.add(asset["id"]); images.append({"asset_id": asset["id"], "role": role})

    def append_audio(asset: dict[str, Any]) -> None:
        nonlocal raw_total
        if asset.get("id") in seen:
            return
        err = _audio_reference_error(asset, project)
        if err:
            raise VideoStudioError("Reference audio: " + err)
        path = resolve_asset_path(project["id"], asset["id"])
        ext = Path(asset.get("file") or "").suffix.lower()
        mime = {".wav": "audio/wav"}.get(ext, "audio/mpeg")
        raw = path.read_bytes()
        if raw_total + int(len(raw) * 1.37) > 60 * 1024 * 1024:
            raise VideoStudioError("The reference audio makes the MiniMax request exceed the 64 MB body limit. Choose smaller/shorter references.")
        raw_total += int(len(raw) * 1.37)
        content.append({"type": "audio_url", "audio_url": {"url": "data:%s;base64,%s" % (mime, base64.b64encode(raw).decode("ascii"))},
                        "role": "reference_audio"})
        seen.add(asset["id"])

    extra = item.get("extra_refs") if isinstance(item.get("extra_refs"), dict) else _h3_extra_refs(project, scene)

    def _extra_assets(key: str, kind: str) -> list[dict[str, Any]]:
        assets_out: list[dict[str, Any]] = []
        for entry in extra.get(key) or []:
            aid = str(entry.get("asset_id") if isinstance(entry, dict) else entry)
            asset = next((a for a in project.get("assets") or [] if a.get("id") == aid and a.get("kind") == kind), None)
            if not asset:
                raise VideoStudioError("An additional reference %s asset is missing. Recreate the card." % kind)
            assets_out.append(asset)
        return assets_out

    extra_images = _extra_assets("images", "image"); extra_videos = _extra_assets("videos", "video"); extra_audios = _extra_assets("audios", "audio")
    for asset in extra_images:
        append_image(asset, "reference_image")
    if reference_kind == "video":
        for cid in scene.get("cast_ids") or []:
            member = _cast_for(project, cid)
            cast_asset = next((a for a in project.get("assets") or [] if a.get("id") == (member or {}).get("reference_asset_id") and a.get("kind") == "image"), None)
            if cast_asset:
                append_image(cast_asset, "reference_image")
        append_video(video_ref_asset)
        for asset in extra_videos:
            append_video(asset)
        for asset in extra_audios:
            append_audio(asset)
    elif anchor_mode == "first_frame" and not (extra_images or extra_videos or extra_audios):
        # MiniMax H3 accepts frame roles OR reference roles, not both: use ONLY the confirmed still.
        append_image(key_asset, "first_frame")
    else:
        # Reference mode: additional images first, the confirmed key picture next, cast photos then video/audio references.
        append_image(key_asset, "reference_image")
        for cid in scene.get("cast_ids") or []:
            member = _cast_for(project, cid)
            cast_asset = next((a for a in project.get("assets") or [] if a.get("id") == (member or {}).get("reference_asset_id") and a.get("kind") == "image"), None)
            if cast_asset:
                append_image(cast_asset, "reference_image")
        for asset in extra_videos:
            append_video(asset)
        for asset in extra_audios:
            append_audio(asset)
    payload: dict[str, Any] = {
        "model": item["model"], "content": content, "resolution": item["resolution"],
        "duration": int(item["duration"]), "ratio": str(item.get("ratio") or ("adaptive" if (reference_kind == "picture" and anchor_mode == "first_frame") else "16:9")),
        "generate_audio": bool(item.get("generate_audio", False)),
    }
    model_info = mm.get_capabilities(item.get("region") or "cn")["video"].get(item["model"], {})
    if model_info.get("prompt_expansion"):
        payload["extra"] = {"prompt_expansion_mode": "balanced"}
    return payload

def _save_batch_video_item(project_id: str, job_id: str, item_id: str, tmp_video: Path,
                           provider_result: dict[str, Any]) -> None:
    with _lock_for("project:" + project_id):
        fresh = _read_project_unlocked(project_id)
        fresh_job, fresh_prop = _find_job(fresh, job_id)
        if fresh_prop.get("status") != "running":
            tmp_video.unlink(missing_ok=True)
            return
        fresh_item = next((it for it in fresh_job.get("items") or [] if str(it.get("id")) == str(item_id)), None)
        param = next((it for it in (fresh_prop.get("params") or {}).get("items") or [] if str(it.get("id")) == str(item_id)), None)
        if not fresh_item or not param:
            tmp_video.unlink(missing_ok=True)
            return
        scene = _scene_for(fresh, param.get("scene_id"))
        is_upgrade = fresh_job.get("kind") == "batch_video_upgrade"
        tier = "final" if is_upgrade else "preview"
        region = param.get("region") or fresh_job.get("region") or "cn"
        asset = _store_asset_path(
            fresh, tmp_video, kind="video",
            name="Scene %d · %s video" % (int(scene.get("index") or 0), "upgraded" if is_upgrade else "preview"),
            ext=".mp4", move=True,
            provenance={"source": "minimax", "kind": "video", "region": region,
                        "model": param.get("model"), "resolution": param.get("resolution"),
                        "duration_requested": param.get("duration"), "ratio": param.get("ratio"),
                        "task_id": fresh_item.get("task_id"),
                        "usage": copy.deepcopy(provider_result.get("usage")),
                        "prompt": param.get("prompt"), "base_prompt": param.get("base_prompt"),
                        "use_continuity": False,
                        "first_frame_asset_id": param.get("first_frame_asset_id"),
                        "anchor_mode": param.get("anchor_mode") or "first_frame",
                        "reference_kind": param.get("reference_kind") or "picture",
                        "video_reference_asset_id": param.get("video_reference_asset_id") or None,
                        "keyframe_asset_id": param.get("keyframe_asset_id") or param.get("first_frame_asset_id"),
                        "reference_asset_ids": list(param.get("reference_asset_ids") or []),
                        "batch_proposal_id": fresh_prop.get("id"), "quality_tier": tier},
        )
        actual_dur = float(asset.get("duration") or param.get("duration") or 4)
        scene_dur = float(scene.get("duration_sec") or actual_dur)
        vtrack = _find_track(fresh, "video")
        existing = [c for c in vtrack.get("clips") or [] if c.get("scene_id") == scene["id"]]
        old = existing[0] if existing else None
        # Batch preview/upgrade replaces the scene's active timeline clip as soon
        # as its improved take is ready. Old media stays in Media and prior states
        # remain restorable in Versions.
        vtrack["clips"] = [c for c in vtrack.get("clips") or [] if c.get("scene_id") != scene["id"]]
        start = _quantize(fresh, float(scene.get("start_sec") or 0))
        dur = _quantize(fresh, max(_frame(fresh), min(actual_dur, scene_dur)))
        clip = _clip_base(_new_clip_id(), start, dur)
        if old:
            for k in ("crop", "fit", "opacity"):
                clip[k] = copy.deepcopy(old.get(k, clip[k]))
        clip.update({"asset_id": asset["id"], "asset_kind": "video", "scene_id": scene["id"],
                     "name": "Scene %d · %s" % (int(scene.get("index") or 0), "upgraded" if is_upgrade else "preview")})
        vtrack["clips"].append(clip)
        scene["video_asset_ids"] = list(scene.get("video_asset_ids") or []) + [asset["id"]]
        scene["active_video_asset_id"] = asset["id"]
        scene["status"] = "video_ready"
        scene["quality_tier"] = tier
        scene["generation"] = {
            "model": param.get("model"), "resolution": param.get("resolution"),
            "duration": int(param.get("duration") or 0), "ratio": param.get("ratio") or "adaptive",
            "region": region, "generate_audio": bool(param.get("generate_audio", False)),
            "prompt": param.get("prompt"), "base_prompt": param.get("base_prompt"),
            "first_frame_asset_id": param.get("first_frame_asset_id"),
            "anchor_mode": param.get("anchor_mode") or "first_frame",
            "reference_kind": param.get("reference_kind") or "picture",
            "video_reference_asset_id": param.get("video_reference_asset_id") or None,
            "keyframe_asset_id": param.get("keyframe_asset_id") or param.get("first_frame_asset_id"),
            "reference_asset_ids": list(param.get("reference_asset_ids") or []),
            "use_continuity": False, "continuity_refs": [], "batch_mode": "upgrade" if is_upgrade else "preview",
            "batch_proposal_id": fresh_prop.get("id"),
        }
        used_key = param.get("keyframe_asset_id") or param.get("first_frame_asset_id")
        if (param.get("reference_kind") == "video" and param.get("video_reference_asset_id") and scene.get("h3_reference_video_approved_asset_id") == param.get("video_reference_asset_id")) or (used_key and scene.get("keyframe_approved_asset_id") == used_key):
            scene["video_needs_remake"] = False
        fresh_item.update({"status": "succeeded", "asset_id": asset["id"], "error": None,
                           "provider_status": "succeeded", "duration": actual_dur, "updated_at": _now(),
                           "provider_result": copy.deepcopy(provider_result)})
        fresh_job["updated_at"] = _now()
        _write_project_unlocked(fresh)


def _run_batch_video_item(project_id: str, job_id: str, item_id: str) -> None:
    state = _batch_item(project_id, job_id, item_id)
    if state is None:
        return
    job, prop, item, param = state
    if prop.get("status") != "running":
        return
    status = str(item.get("status") or "queued")
    if status in ("succeeded", "failed"):
        return
    if status == "creating":
        _batch_item_update(project_id, job_id, item_id, status="failed",
                           error="The local worker restarted before a MiniMax task id was saved. It was not retried automatically to avoid a duplicate charge; check the provider console before trying again.")
        return
    region = param.get("region") or prop.get("region") or "cn"
    task_id = item.get("task_id")
    if not task_id:
        _batch_item_update(project_id, job_id, item_id, status="creating", error=None)
        try:
            with _lock_for("project:" + project_id):
                fresh = _read_project_unlocked(project_id)
                fresh_job, fresh_prop = _find_job(fresh, job_id)
                if fresh_prop.get("status") != "running":
                    return
                payload = _build_batch_video_item_payload(fresh, param)
            task_id = mm.create_video_task(region, payload)
        except mm.MinimaxError as exc:
            _batch_item_update(project_id, job_id, item_id, status="failed", error=exc.message[:800])
            return
        except Exception as exc:
            _batch_item_update(project_id, job_id, item_id, status="failed",
                               error="Could not submit this clip: %s" % str(exc)[:500])
            return
        _batch_item_update(project_id, job_id, item_id, status="submitted", task_id=task_id,
                           provider_status="queued", error=None, submitted_at=_now())
        item["task_id"] = task_id; item["status"] = "submitted"
    deadline = time.monotonic() + VIDEO_POLL_TIMEOUT_SECONDS
    network_errors = 0
    task: dict[str, Any] = {}
    while item.get("status") != "downloading":
        if time.monotonic() > deadline:
            _batch_item_update(project_id, job_id, item_id, status="failed",
                               error="Timed out while polling MiniMax (20 min). The task may still finish; check the provider console rather than resubmitting.")
            return
        time.sleep(VIDEO_POLL_SECONDS)
        try:
            task = mm.query_video_task(region, str(task_id))
        except mm.MinimaxError as exc:
            if exc.kind == "network" and network_errors < 6:
                network_errors += 1
                continue
            _batch_item_update(project_id, job_id, item_id, status="failed", error=exc.message[:800])
            return
        except Exception as exc:
            _batch_item_update(project_id, job_id, item_id, status="failed",
                               error="Could not query MiniMax task: %s" % str(exc)[:300])
            return
        network_errors = 0
        pstatus = str(task.get("status") or "").lower()
        if pstatus in ("queued", "running", "pending"):
            _batch_item_update(project_id, job_id, item_id, status="running", provider_status=pstatus,
                               usage=copy.deepcopy(task.get("usage")) if task.get("usage") else None)
            continue
        if pstatus == "succeeded":
            content = task.get("content") if isinstance(task, dict) else None
            url = content.get("url") if isinstance(content, dict) else None
            if not isinstance(url, str) or not url:
                _batch_item_update(project_id, job_id, item_id, status="failed", provider_status=pstatus,
                                   error="MiniMax reported success but returned no video URL.")
                return
            provider_result = {"url": url, "usage": copy.deepcopy(task.get("usage")), "model_task": task.get("model")}
            _batch_item_update(project_id, job_id, item_id, status="downloading", provider_status=pstatus,
                               provider_result=provider_result, provider_url=url, error=None)
            item["status"] = "downloading"; item["provider_result"] = provider_result
            break
        err = task.get("error") if isinstance(task.get("error"), dict) else {}
        _batch_item_update(project_id, job_id, item_id, status="failed", provider_status=pstatus,
                           error="MiniMax task %s: %s" % (pstatus or "failed", err.get("message") or "no further detail was returned"))
        return
    # Download phase. A resumed item in "downloading" already has the URL saved;
    # never call the billable create endpoint again for it.
    provider_result = item.get("provider_result") if isinstance(item.get("provider_result"), dict) else {}
    url = provider_result.get("url")
    if not url:
        try:
            task = mm.query_video_task(region, str(task_id))
            content = task.get("content") if isinstance(task, dict) else None
            url = content.get("url") if isinstance(content, dict) else None
            if not url:
                _batch_item_update(project_id, job_id, item_id, status="failed",
                                   error="MiniMax reported success but returned no video URL.")
                return
            provider_result = {"url": url, "usage": copy.deepcopy(task.get("usage")), "model_task": task.get("model")}
            _batch_item_update(project_id, job_id, item_id, provider_result=provider_result, provider_url=url)
        except Exception as exc:
            _batch_item_update(project_id, job_id, item_id, status="failed",
                               error="Could not recover the generated video URL: %s" % str(exc)[:300])
            return
    tmp_dir = data_dir() / "tmp"; tmp_dir.mkdir(exist_ok=True)
    tmp_video = tmp_dir / (_uid("bvdownload_", 12) + ".mp4")
    try:
        mm.download_url(str(url), tmp_video)
    except Exception as exc:
        tmp_video.unlink(missing_ok=True)
        _batch_item_update(project_id, job_id, item_id, status="failed",
                           error="The video was generated but its download failed: %s. The task URL is saved in this job; check the provider console before submitting a new request." % str(exc)[:300])
        return
    try:
        _save_batch_video_item(project_id, job_id, item_id, tmp_video, provider_result)
    except Exception as exc:
        tmp_video.unlink(missing_ok=True)
        _batch_item_update(project_id, job_id, item_id, status="failed",
                           error="Could not save the generated video: %s" % str(exc)[:400])


def _run_batch_video_job(project_id: str, job_id: str, resume: bool = False) -> None:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, _prop = _find_job(project, job_id)
        if job.get("kind") not in ("batch_video_preview", "batch_video_upgrade"):
            return
        item_ids = [str(it.get("id")) for it in job.get("items") or []]
    if item_ids:
        try:
            workers = max(1, min(16, int(os.environ.get("KFW_VIDEO_BATCH_CONCURRENCY", "8") or 8)))
        except Exception:
            workers = 8
        workers = min(len(item_ids), workers)
        gate = threading.BoundedSemaphore(workers)
        def run_one(iid: str) -> None:
            with gate:
                try:
                    _run_batch_video_item(project_id, job_id, iid)
                except Exception as exc:
                    _batch_item_update(project_id, job_id, iid, status="failed",
                                       error="Batch item worker error: %s" % str(exc)[:500])
        # Daemon threads let a KFW shutdown happen promptly; persisted per-item
        # task ids / URLs let the next process resume polling and downloads safely.
        threads = []
        for n, iid in enumerate(item_ids):
            t = threading.Thread(target=run_one, args=(iid,), daemon=True,
                                 name="kfw-batch-%s-%02d" % (job_id[-4:], n))
            t.start(); threads.append(t)
        for t in threads:
            t.join()
    _finalize_batch_video_job(project_id, job_id)


def _finalize_batch_video_job(project_id: str, job_id: str) -> None:
    with _lock_for("project:" + project_id):
        try:
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
        except VideoStudioError:
            return
        if fresh_prop.get("status") != "running":
            return
        items = fresh_job.get("items") or []
        for it in items:
            if it.get("status") not in ("succeeded", "failed"):
                it["status"] = "failed"
                it["error"] = "The batch ended before this clip completed. Check the provider console before resubmitting."
        total = len(items)
        succeeded = [it for it in items if it.get("status") == "succeeded"]
        failed = [it for it in items if it.get("status") != "succeeded"]
        is_upgrade = fresh_job.get("kind") == "batch_video_upgrade"
        fresh_job["updated_at"] = _now()
        fresh_job["progress"] = {"done": total, "succeeded": len(succeeded), "failed": len(failed), "total": total}
        if not failed:
            fresh_job["status"] = "succeeded"; fresh_job["error"] = None
            fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
            msg = ("%d clip(s) upgraded with %s and placed on the timeline. Preview takes remain in Media and the previous state is restorable in Versions." %
                   (len(succeeded), (fresh_prop.get("params") or {}).get("model"))) if is_upgrade else (
                   "%d cheap preview clip(s) generated and placed on the timeline. Review them, then use Upgrade all clips if you are satisfied." % len(succeeded))
            fresh_prop["result"] = {"succeeded": len(succeeded), "failed": 0, "total": total,
                                    "asset_ids": [it.get("asset_id") for it in succeeded], "message": msg}
        else:
            if succeeded:
                msg = "%d of %d clips %s; %d failed. %s" % (
                    len(succeeded), total, "upgraded" if is_upgrade else "completed preview",
                    len(failed), "; ".join("Scene %s: %s" % (it.get("scene_index"), str(it.get("error") or "")[:160]) for it in failed[:3]))
            else:
                msg = "All %d batch clips failed: %s" % (total, str((failed[0].get("error") if failed else "unknown error") or "")[:400])
            fresh_job["status"] = "failed"; fresh_job["error"] = msg[:1200]
            fresh_prop["status"] = "failed"; fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {"error": msg[:1200], "succeeded": len(succeeded), "failed": len(failed), "total": total,
                                    "asset_ids": [it.get("asset_id") for it in succeeded if it.get("asset_id")],
                                    "failed_items": [{"scene_id": it.get("scene_id"), "scene_index": it.get("scene_index"), "error": it.get("error")} for it in failed]}
        if not fresh_job.get("accounting_recorded") and total and succeeded:
            cost_override = copy.deepcopy(fresh_prop.get("cost") or {})
            if len(succeeded) < total and cost_override.get("amount") is not None:
                cost_override["amount"] = round(float(cost_override["amount"]) * len(succeeded) / total, 4)
                cost_override["label"] = "Prorated estimate for %d of %d clip(s)" % (len(succeeded), total)
            _accounting_add(fresh, fresh_job, fresh_prop,
                            {"batch_items": [it.get("id") for it in succeeded],
                             "item_usage": [copy.deepcopy(it.get("provider_result", {}).get("usage")) for it in succeeded]},
                            cost_override=cost_override)
            fresh_job["accounting_recorded"] = True
        if succeeded:
            label = ("Upgraded %d clip(s)" if is_upgrade else "Generated %d preview clip(s)") % len(succeeded)
            _create_version_in(fresh, label, "%s %s · %s" % (
                (fresh_prop.get("params") or {}).get("model"), (fresh_prop.get("params") or {}).get("resolution"),
                mm.format_money((fresh_prop.get("params") or {}).get("region") or "cn",
                                (fresh_prop.get("cost") or {}).get("amount"))), "generate")
        _append_chat_in(fresh, "assistant",
                        ((("已完成 %d / %d 个镜头的最终升级，新片段已替换时间线上的预览片段；旧预览仍可在素材库和版本历史中找到。" if is_upgrade else
                           "已完成 %d / %d 个低价预览片段，已放入时间线。满意后可点击“Upgrade all clips”一键用更好模型重做全部镜头。") % (len(succeeded), total))
                         + (" %d 个失败，可重新生成对应镜头。" % len(failed) if failed else "")),
                        {"kind": fresh_job.get("kind"), "proposal_id": fresh_prop.get("id"), "job_id": job_id})
        _write_project_unlocked(fresh)


def _commit_manim_render(project_id: str, job_id: str, item_id: str | None, tmp_path: Path,
                         render_info: dict[str, Any]) -> dict[str, Any] | None:
    """Store a local Manim MP4 and atomically replace that scene's timeline clip."""
    with _lock_for("project:" + project_id):
        fresh = _read_project_unlocked(project_id)
        fresh_job, fresh_prop = _find_job(fresh, job_id)
        if fresh_prop.get("status") != "running":
            return None
        params = fresh_prop.get("params") or {}
        fresh_item = None
        param = params
        if item_id:
            fresh_item = next((it for it in fresh_job.get("items") or [] if str(it.get("id")) == str(item_id)), None)
            param = next((it for it in params.get("items") or [] if str(it.get("id")) == str(item_id)), None)
            if not fresh_item or not param:
                return None
        scene = _scene_for(fresh, param.get("scene_id"))
        try:
            spec = video_manim.normalize_spec(param.get("spec") or scene.get("manim") or {})
        except video_manim.ManimError:
            spec = copy.deepcopy(param.get("spec") or scene.get("manim") or {})
        idx = int(scene.get("index") or 0)
        beats = spec.get("beats") or []
        first_kind = str((beats[0] or {}).get("kind") or "vector") if beats else "vector"
        region = fresh.get("region") or "cn"
        asset = _store_asset_path(
            fresh, tmp_path, kind="video", name="Scene %d · Manim · %s" % (idx, first_kind), ext=".mp4",
            move=True, role="animation",
            provenance={
                "source": "manim-local", "free": True, "engine": "manim",
                "manim_version": render_info.get("manim_version"), "theme": render_info.get("theme"),
                "quality": param.get("quality") or "standard", "width": render_info.get("width") or param.get("width"),
                "height": render_info.get("height") or param.get("height"), "fps": render_info.get("fps") or param.get("fps"),
                "duration_requested": param.get("duration_sec"), "render_seconds": render_info.get("render_seconds"),
                "beats": len(beats), "spec": spec, "approved_proposal_id": fresh_prop.get("id"),
            },
        )
        actual = float(asset.get("duration") or param.get("duration_sec") or 1.0)
        vtrack = _find_track(fresh, "video")
        existing = [c for c in vtrack.get("clips") or [] if c.get("scene_id") == scene["id"]]
        old = existing[0] if existing else None
        vtrack["clips"] = [c for c in vtrack.get("clips") or [] if c.get("scene_id") != scene["id"]]
        start = _quantize(fresh, float(scene.get("start_sec") or 0))
        dur = _quantize(fresh, max(_frame(fresh), min(actual, float(scene.get("duration_sec") or actual))))
        clip = _clip_base(_new_clip_id(), start, dur)
        if old:
            for key in ("crop", "fit", "opacity"):
                clip[key] = copy.deepcopy(old.get(key, clip[key]))
        clip.update({"asset_id": asset["id"], "asset_kind": "video", "scene_id": scene["id"],
                     "name": "Scene %d · Manim · %s" % (idx, first_kind)})
        vtrack["clips"].append(clip)
        scene["video_asset_ids"] = list(scene.get("video_asset_ids") or []) + [asset["id"]]
        scene["active_video_asset_id"] = asset["id"]
        scene["status"] = "video_ready"
        scene["quality_tier"] = "manim"
        scene["visual_mode"] = "manim"
        scene["manim"] = spec
        scene["manim_render"] = {
            "asset_id": asset["id"], "quality": param.get("quality") or "standard",
            "width": render_info.get("width") or param.get("width"), "height": render_info.get("height") or param.get("height"),
            "fps": render_info.get("fps") or param.get("fps"), "duration_sec": round(actual, 3),
            "render_seconds": render_info.get("render_seconds"), "rendered_at": _now(),
            "proposal_id": fresh_prop.get("id"), "engine": "manim", "free": True,
            "manim_version": render_info.get("manim_version"), "theme": render_info.get("theme"),
            "beats": len(beats),
        }
        if fresh_item is not None:
            fresh_item.update({"status": "succeeded", "asset_id": asset["id"], "error": None,
                               "duration": round(actual, 3), "updated_at": _now(),
                               "render_seconds": render_info.get("render_seconds")})
        fresh_job["updated_at"] = _now()
        _write_project_unlocked(fresh)
        return {"asset_id": asset["id"], "scene_id": scene["id"], "scene_index": idx,
                "duration": round(actual, 3), "start": start, "region": region}


def _run_manim_job(project_id: str, job_id: str, resume: bool = False) -> None:
    """Render one local Manim proposal. Safe to resume: it never calls MiniMax and costs nothing."""
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, prop = _find_job(project, job_id)
        if prop.get("status") != "running":
            return
        params = copy.deepcopy(prop.get("params") or {})
        scene = _scene_for(project, params.get("scene_id"))
        scene_index = int(scene.get("index") or 0)
        scene_title = str(scene.get("title") or "")
    tmp_dir = data_dir() / "tmp"; tmp_dir.mkdir(exist_ok=True)
    tmp_path = tmp_dir / (_uid("manim_", 12) + ".mp4")
    try:
        try:
            info = video_manim.render_scene(
                params.get("spec"), tmp_path, duration_sec=float(params.get("duration_sec") or 0),
                width=int(params.get("width") or 0), height=int(params.get("height") or 0),
                fps=int(params.get("fps") or 0), scene_title=scene_title)
        except video_manim.ManimError as exc:
            _fail_job(project_id, job_id, exc.message)
            return
        except Exception as exc:
            _fail_job(project_id, job_id, "Manim rendering failed: %s" % str(exc)[:500])
            return
        committed = _commit_manim_render(project_id, job_id, None, tmp_path, info)
        if not committed:
            return
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
            if fresh_prop.get("status") != "running":
                return
            fresh_job.update({"status": "succeeded", "error": None, "updated_at": _now(),
                              "render_seconds": info.get("render_seconds")})
            fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {
                "asset_id": committed["asset_id"], "scene_id": committed["scene_id"],
                "placed": True, "pending_take": False, "duration": committed["duration"],
                "free": True, "render_seconds": info.get("render_seconds"),
                "message": "Manim animation rendered locally and placed at Scene %d. No MiniMax request or API charge." % scene_index,
            }
            _create_version_in(
                fresh, "Rendered Manim · Scene %d" % scene_index,
                "Manim Community · local/free · %sx%s @ %sfps · %s" % (
                    info.get("width"), info.get("height"), info.get("fps"), mm.format_money(fresh.get("region") or "cn", 0)), "edit")
            _append_chat_in(
                fresh, "assistant",
                "Scene %d 的 Manim 矢量动画已在本地渲染并放入时间线（%s×%s，约 %.1fs）。没有调用 MiniMax 视频/图像模型，也没有产生 API 费用。旧素材仍保留，可随时恢复版本。" %
                (scene_index, info.get("width"), info.get("height"), float(committed["duration"])),
                {"kind": "manim_rendered", "proposal_id": fresh_prop["id"], "asset_id": committed["asset_id"],
                 "scene_id": committed["scene_id"], "free": True})
            _write_project_unlocked(fresh)
    finally:
        tmp_path.unlink(missing_ok=True)


def _run_manim_batch_job(project_id: str, job_id: str, resume: bool = False) -> None:
    """Render each scene in a batch_manim proposal in order and place it when ready."""
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, prop = _find_job(project, job_id)
        if prop.get("status") != "running":
            return
        params = copy.deepcopy(prop.get("params") or {})
        jobs_by_id = {str(it.get("id")): it.get("status") for it in job.get("items") or []}
    for param in params.get("items") or []:
        iid = str(param.get("id") or "")
        if jobs_by_id.get(iid) in ("succeeded", "failed"):
            continue
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
            if fresh_prop.get("status") != "running":
                return
            fresh_item = next((it for it in fresh_job.get("items") or [] if str(it.get("id")) == iid), None)
            if fresh_item is None or fresh_item.get("status") in ("succeeded", "failed"):
                continue
            fresh_item.update({"status": "rendering", "error": None, "updated_at": _now()})
            fresh_job["updated_at"] = _now()
            _write_project_unlocked(fresh)
            scene = _scene_for(fresh, param.get("scene_id"))
            scene_title = str(scene.get("title") or "")
        tmp_dir = data_dir() / "tmp"; tmp_dir.mkdir(exist_ok=True)
        tmp_path = tmp_dir / (_uid("manim_", 12) + ".mp4")
        try:
            try:
                info = video_manim.render_scene(
                    param.get("spec"), tmp_path, duration_sec=float(param.get("duration_sec") or 0),
                    width=int(param.get("width") or 0), height=int(param.get("height") or 0),
                    fps=int(param.get("fps") or 0), scene_title=scene_title)
            except video_manim.ManimError as exc:
                _batch_item_update(project_id, job_id, iid, status="failed", error=exc.message[:1000])
                continue
            except Exception as exc:
                _batch_item_update(project_id, job_id, iid, status="failed",
                                   error="Manim rendering failed: %s" % str(exc)[:500])
                continue
            committed = _commit_manim_render(project_id, job_id, iid, tmp_path, info)
            if not committed:
                return
        finally:
            tmp_path.unlink(missing_ok=True)

    with _lock_for("project:" + project_id):
        fresh = _read_project_unlocked(project_id)
        fresh_job, fresh_prop = _find_job(fresh, job_id)
        if fresh_prop.get("status") != "running":
            return
        items = fresh_job.get("items") or []
        succeeded = [it for it in items if it.get("status") == "succeeded"]
        failed = [it for it in items if it.get("status") == "failed"]
        total = len(items)
        fresh_job.update({"status": "succeeded", "error": None, "updated_at": _now()})
        fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
        fresh_prop["result"] = {
            "message": "Rendered %d / %d Manim scene(s) locally and placed them on the timeline. No MiniMax request or API charge.%s" % (
                len(succeeded), total, (" %d failed; see item errors and retry the affected scene." % len(failed)) if failed else ""),
            "succeeded": len(succeeded), "failed": len(failed), "free": True,
        }
        if succeeded:
            _create_version_in(fresh, "Rendered %d Manim scene(s)" % len(succeeded),
                               "Local Manim Community renders · free · %d failed" % len(failed), "edit")
        _append_chat_in(
            fresh, "assistant",
            "已完成 %d / %d 个镜头的免费 Manim 本地渲染，并放入时间线。没有调用 MiniMax 视频/图像模型，也没有产生 API 费用。%s" % (
                len(succeeded), total, (" 镜头 %s 渲染失败，可修正后重新创建免费卡片。" %
                                        "、".join(str(it.get("scene_index")) for it in failed)) if failed else ""),
            {"kind": "manim_rendered", "proposal_id": fresh_prop["id"], "free": True,
             "succeeded": len(succeeded), "failed": len(failed)})
        _write_project_unlocked(fresh)


def _commit_html_render(project_id: str, job_id: str, item_id: str | None, tmp_path: Path,
                        render_info: dict[str, Any]) -> dict[str, Any] | None:
    """Store a local HTML/GSAP MP4 and atomically replace that scene's timeline clip."""
    with _lock_for("project:" + project_id):
        fresh = _read_project_unlocked(project_id)
        fresh_job, fresh_prop = _find_job(fresh, job_id)
        if fresh_prop.get("status") != "running":
            return None
        params = fresh_prop.get("params") or {}; fresh_item = None; param = params
        if item_id:
            fresh_item = next((it for it in fresh_job.get("items") or [] if str(it.get("id")) == str(item_id)), None)
            param = next((it for it in params.get("items") or [] if str(it.get("id")) == str(item_id)), None)
            if not fresh_item or not param:
                return None
        scene = _scene_for(fresh, param.get("scene_id"))
        try:
            spec = video_html.normalize_spec(param.get("spec") or scene.get("html") or {})
        except video_html.HtmlSceneError:
            spec = copy.deepcopy(param.get("spec") or scene.get("html") or {})
        idx = int(scene.get("index") or 0); beats = spec.get("beats") or []
        first_kind = str((beats[0] or {}).get("kind") or "motion") if beats else "motion"
        region = fresh.get("region") or "cn"
        asset = _store_asset_path(
            fresh, tmp_path, kind="video", name="Scene %d · HTML · %s" % (idx, first_kind), ext=".mp4", move=True, role="animation",
            provenance={"source": "html-local", "free": True, "engine": "html-css-gsap-playwright", "quality": param.get("quality") or "standard",
                        "theme": render_info.get("theme"), "width": render_info.get("width") or param.get("width"),
                        "height": render_info.get("height") or param.get("height"), "fps": render_info.get("fps") or param.get("fps"),
                        "duration_requested": param.get("duration_sec"), "render_seconds": render_info.get("render_seconds"),
                        "beats": len(beats), "spec": spec, "approved_proposal_id": fresh_prop.get("id"),
                        "design_system": param.get("design_system") or video_html.design_system(fresh)})
        actual = float(asset.get("duration") or param.get("duration_sec") or 1.0)
        vtrack = _find_track(fresh, "video")
        existing = [c for c in vtrack.get("clips") or [] if c.get("scene_id") == scene["id"]]
        old = existing[0] if existing else None
        vtrack["clips"] = [c for c in vtrack.get("clips") or [] if c.get("scene_id") != scene["id"]]
        start = _quantize(fresh, float(scene.get("start_sec") or 0)); dur = _quantize(fresh, max(_frame(fresh), min(actual, float(scene.get("duration_sec") or actual))))
        clip = _clip_base(_new_clip_id(), start, dur)
        if old:
            for key in ("crop", "fit", "opacity"):
                clip[key] = copy.deepcopy(old.get(key, clip[key]))
        clip.update({"asset_id": asset["id"], "asset_kind": "video", "scene_id": scene["id"], "name": "Scene %d · HTML · %s" % (idx, first_kind)})
        vtrack["clips"].append(clip)
        scene["video_asset_ids"] = list(scene.get("video_asset_ids") or []) + [asset["id"]]
        scene["active_video_asset_id"] = asset["id"]; scene["status"] = "video_ready"; scene["quality_tier"] = "html"
        scene["visual_mode"] = "html"; scene["html"] = spec
        scene["html_render"] = {"asset_id": asset["id"], "quality": param.get("quality") or "standard", "width": render_info.get("width") or param.get("width"),
                                "height": render_info.get("height") or param.get("height"), "fps": render_info.get("fps") or param.get("fps"),
                                "duration_sec": round(actual, 3), "render_seconds": render_info.get("render_seconds"), "rendered_at": _now(),
                                "proposal_id": fresh_prop.get("id"), "engine": "html-css-gsap-playwright", "free": True,
                                "theme": render_info.get("theme"), "beats": len(beats), "mode": render_info.get("mode")}
        if fresh_item is not None:
            fresh_item.update({"status": "succeeded", "asset_id": asset["id"], "error": None, "duration": round(actual, 3),
                               "updated_at": _now(), "render_seconds": render_info.get("render_seconds")})
        fresh_job["updated_at"] = _now(); _write_project_unlocked(fresh)
        return {"asset_id": asset["id"], "scene_id": scene["id"], "scene_index": idx, "duration": round(actual, 3), "start": start, "region": region}


def _run_html_job(project_id: str, job_id: str, resume: bool = False) -> None:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id); job, prop = _find_job(project, job_id)
        if prop.get("status") != "running": return
        params = copy.deepcopy(prop.get("params") or {}); scene = _scene_for(project, params.get("scene_id"))
        scene_index = int(scene.get("index") or 0); scene_title = str(scene.get("title") or "")
        design = params.get("design_system") or video_html.design_system(project)
    tmp_dir = data_dir() / "tmp"; tmp_dir.mkdir(exist_ok=True); tmp_path = tmp_dir / (_uid("html_", 12) + ".mp4")
    try:
        try:
            info = video_html.render_scene(params.get("spec"), tmp_path, duration_sec=float(params.get("duration_sec") or 0),
                                           width=int(params.get("width") or 0), height=int(params.get("height") or 0), fps=int(params.get("fps") or 0),
                                           scene_title=scene_title, design=design)
        except video_html.HtmlSceneError as exc:
            _fail_job(project_id, job_id, exc.message); return
        except Exception as exc:
            _fail_job(project_id, job_id, "HTML scene rendering failed: %s" % str(exc)[:500]); return
        committed = _commit_html_render(project_id, job_id, None, tmp_path, info)
        if not committed: return
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id); fresh_job, fresh_prop = _find_job(fresh, job_id)
            if fresh_prop.get("status") != "running": return
            fresh_job.update({"status": "succeeded", "error": None, "updated_at": _now(), "render_seconds": info.get("render_seconds")})
            fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {"asset_id": committed["asset_id"], "scene_id": committed["scene_id"], "placed": True, "pending_take": False,
                                    "duration": committed["duration"], "free": True, "engine": "html-css-gsap-playwright", "render_seconds": info.get("render_seconds"),
                                    "message": "HTML/CSS/GSAP motion rendered locally and placed at Scene %d. No MiniMax request or API charge." % scene_index}
            _create_version_in(fresh, "Rendered HTML motion · Scene %d" % scene_index,
                               "HTML/CSS/GSAP + Playwright · local/free · %sx%s @ %sfps · %s" % (info.get("width"), info.get("height"), info.get("fps"), mm.format_money(fresh.get("region") or "cn", 0)), "edit")
            _append_chat_in(fresh, "assistant", "Scene %d 的 HTML/CSS/GSAP 动效已在本地渲染并放入时间线（%s×%s，约 %.1fs），与项目设计系统保持一致。没有调用 MiniMax 或产生 API 费用。" %
                            (scene_index, info.get("width"), info.get("height"), float(committed["duration"])),
                            {"kind": "html_rendered", "proposal_id": fresh_prop["id"], "asset_id": committed["asset_id"], "scene_id": committed["scene_id"], "free": True})
            _write_project_unlocked(fresh)
    finally:
        tmp_path.unlink(missing_ok=True)


def _run_html_batch_job(project_id: str, job_id: str, resume: bool = False) -> None:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id); job, prop = _find_job(project, job_id)
        if prop.get("status") != "running": return
        params = copy.deepcopy(prop.get("params") or {}); jobs_by_id = {str(it.get("id")): it.get("status") for it in job.get("items") or []}
    for param in params.get("items") or []:
        iid = str(param.get("id") or "")
        if jobs_by_id.get(iid) in ("succeeded", "failed"): continue
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id); fresh_job, fresh_prop = _find_job(fresh, job_id)
            if fresh_prop.get("status") != "running": return
            fresh_item = next((it for it in fresh_job.get("items") or [] if str(it.get("id")) == iid), None)
            if fresh_item is None or fresh_item.get("status") in ("succeeded", "failed"): continue
            fresh_item.update({"status": "rendering", "error": None, "updated_at": _now()}); fresh_job["updated_at"] = _now(); _write_project_unlocked(fresh)
            scene = _scene_for(fresh, param.get("scene_id")); scene_title = str(scene.get("title") or "")
            design = param.get("design_system") or video_html.design_system(fresh)
        tmp_dir = data_dir() / "tmp"; tmp_dir.mkdir(exist_ok=True); tmp_path = tmp_dir / (_uid("html_", 12) + ".mp4")
        try:
            try:
                info = video_html.render_scene(param.get("spec"), tmp_path, duration_sec=float(param.get("duration_sec") or 0),
                                               width=int(param.get("width") or 0), height=int(param.get("height") or 0), fps=int(param.get("fps") or 0),
                                               scene_title=scene_title, design=design)
            except video_html.HtmlSceneError as exc:
                _batch_item_update(project_id, job_id, iid, status="failed", error=exc.message[:1000]); continue
            except Exception as exc:
                _batch_item_update(project_id, job_id, iid, status="failed", error="HTML rendering failed: %s" % str(exc)[:500]); continue
            committed = _commit_html_render(project_id, job_id, iid, tmp_path, info)
            if not committed: return
        finally:
            tmp_path.unlink(missing_ok=True)
    with _lock_for("project:" + project_id):
        fresh = _read_project_unlocked(project_id); fresh_job, fresh_prop = _find_job(fresh, job_id)
        if fresh_prop.get("status") != "running": return
        items = fresh_job.get("items") or []; succeeded = [it for it in items if it.get("status") == "succeeded"]; failed = [it for it in items if it.get("status") == "failed"]
        total = len(items); fresh_job.update({"status": "succeeded", "error": None, "updated_at": _now()})
        fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
        fresh_prop["result"] = {"message": "Rendered %d / %d HTML motion scene(s) locally. No MiniMax request or API charge.%s" % (len(succeeded), total, (" %d failed; see item errors." % len(failed)) if failed else ""),
                                "succeeded": len(succeeded), "failed": len(failed), "free": True, "engine": "html-css-gsap-playwright"}
        if succeeded:
            _create_version_in(fresh, "Rendered %d HTML motion scene(s)" % len(succeeded), "Local Chromium + GSAP renders · free · %d failed" % len(failed), "edit")
        _append_chat_in(fresh, "assistant", "已完成 %d / %d 个镜头的免费 HTML/CSS/GSAP 本地渲染并放入时间线。所有镜头共用项目设计系统，没有调用 MiniMax 视频/图像模型。" % (len(succeeded), total),
                        {"kind": "html_rendered", "proposal_id": fresh_prop["id"], "free": True, "succeeded": len(succeeded), "failed": len(failed)})
        _write_project_unlocked(fresh)


def _run_video_job(project_id: str, job_id: str, resume: bool = False) -> None:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, prop = _find_job(project, job_id)
        params = copy.deepcopy(prop.get("params") or {})
        task_id = job.get("task_id")
    region = params.get("region") or "cn"
    if not task_id:
        if resume:
            _fail_job(project_id, job_id,
                      "The local worker restarted before a MiniMax task id was saved. To avoid a duplicate charge, it was not retried automatically. Check the provider console before submitting a new request.")
            return
        try:
            payload = _build_video_payload(project, params)
            task_id = mm.create_video_task(region, payload)
        except mm.MinimaxError as exc:
            _fail_job(project_id, job_id, exc.message)
            return
        except VideoStudioError as exc:
            _fail_job(project_id, job_id, exc.message)
            return
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id)
            fresh_job, _fresh_prop = _find_job(fresh, job_id)
            fresh_job.update({"task_id": task_id, "status": "queued", "updated_at": _now()})
            _write_project_unlocked(fresh)
        print("[VideoStudio] MiniMax video task accepted: %s (%s)" % (task_id, region), flush=True)
    deadline = time.monotonic() + VIDEO_POLL_TIMEOUT_SECONDS
    network_errors = 0
    task: dict[str, Any] | None = None
    while True:
        if time.monotonic() > deadline:
            _fail_job(project_id, job_id, "Timed out while polling MiniMax (20 min). The task may still finish on MiniMax's side; check the task in the console rather than resubmitting.")
            return
        time.sleep(VIDEO_POLL_SECONDS)
        try:
            task = mm.query_video_task(region, str(task_id))
        except mm.MinimaxError as exc:
            if exc.kind == "network" and network_errors < 6:
                network_errors += 1
                continue
            _fail_job(project_id, job_id, exc.message)
            return
        except Exception as exc:
            _fail_job(project_id, job_id, "Could not query MiniMax task: %s" % str(exc)[:300])
            return
        network_errors = 0
        status = str(task.get("status") or "").lower()
        with _lock_for("project:" + project_id):
            try:
                fresh = _read_project_unlocked(project_id)
                fresh_job, _ = _find_job(fresh, job_id)
            except VideoStudioError:
                return
            fresh_job["provider_status"] = status
            fresh_job["status"] = status if status in ("queued", "running") else fresh_job.get("status", "running")
            fresh_job["updated_at"] = _now()
            if task.get("usage"):
                fresh_job["provider_usage"] = copy.deepcopy(task.get("usage"))
            _write_project_unlocked(fresh)
        if status in ("queued", "running"):
            continue
        if status == "succeeded":
            break
        err = task.get("error") if isinstance(task.get("error"), dict) else {}
        _fail_job(project_id, job_id, "MiniMax task %s: %s" %
                  (status or "failed", err.get("message") or "no further detail was returned"))
        return

    content = task.get("content") if isinstance(task, dict) else None
    url = content.get("url") if isinstance(content, dict) else None
    if not isinstance(url, str) or not url:
        _fail_job(project_id, job_id, "MiniMax reported success but returned no video URL.")
        return
    tmp_dir = data_dir() / "tmp"; tmp_dir.mkdir(exist_ok=True)
    tmp_video = tmp_dir / (_uid("vdownload_", 12) + ".mp4")
    try:
        mm.download_url(url, tmp_video)
    except Exception as exc:
        _fail_job(project_id, job_id, "The video was generated but its download failed: %s. Query the task again instead of resubmitting." % str(exc)[:300])
        return
    try:
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
            if fresh_prop.get("status") != "running":
                tmp_video.unlink(missing_ok=True)
                return
            scene = _scene_for(fresh, params.get("scene_id"))
            is_rerun = fresh_prop.get("kind") == "rerun"
            asset_name = "Scene %d · %s video" % (int(scene.get("index") or 0), "rerun" if is_rerun else "generated")
            asset = _store_asset_path(
                fresh, tmp_video, kind="video", name=asset_name, ext=".mp4", move=True,
                provenance={"source": "minimax", "kind": "video", "region": region,
                            "model": params.get("model"), "resolution": params.get("resolution"),
                            "duration_requested": params.get("duration"), "ratio": params.get("ratio"),
                            "task_id": task_id, "model_task": task.get("model"),
                            "usage": copy.deepcopy(task.get("usage")),
                            "prompt": params.get("prompt"), "base_prompt": params.get("base_prompt"),
                            "use_continuity": params.get("use_continuity"),
                            "continuity_refs": copy.deepcopy(params.get("continuity_refs") or []),
                            "continuity_review": copy.deepcopy(params.get("continuity_review")),
                            "anchor_mode": params.get("anchor_mode") or "first_frame",
                            "reference_kind": params.get("reference_kind") or "picture",
                            "video_reference_asset_id": params.get("video_reference_asset_id") or None,
                            "keyframe_asset_id": params.get("keyframe_asset_id"), "keyframe_approved": bool(params.get("keyframe_approved")),
                            "approved_proposal_id": fresh_prop.get("id")},
            )
            actual_dur = float(asset.get("duration") or params.get("duration") or 4)
            scene_dur = float(scene.get("duration_sec") or actual_dur)
            vtrack = _find_track(fresh, "video")
            existing = [c for c in vtrack.get("clips") or [] if c.get("scene_id") == scene["id"]]
            placed = False
            if params.get("replace_existing") or not existing:
                if params.get("replace_existing"):
                    vtrack["clips"] = [c for c in vtrack["clips"] if c.get("scene_id") != scene["id"]]
                start = _quantize(fresh, float(scene.get("start_sec") or 0))
                dur = _quantize(fresh, max(_frame(fresh), min(actual_dur, scene_dur)))
                old = existing[0] if existing else None
                clip = _clip_base(_new_clip_id(), start, dur)
                if old:
                    for k in ("crop", "fit", "opacity"):
                        clip[k] = copy.deepcopy(old.get(k, clip[k]))
                clip.update({"asset_id": asset["id"], "asset_kind": "video", "scene_id": scene["id"],
                             "name": "Scene %d · %s" % (int(scene.get("index") or 0), "new take" if is_rerun else "video")})
                vtrack["clips"].append(clip)
                placed = True
            pending_take = (not placed)
            scene["video_asset_ids"] = list(scene.get("video_asset_ids") or []) + [asset["id"]]
            if placed:
                scene["active_video_asset_id"] = asset["id"]
                scene["status"] = "video_ready"
            scene["generation"] = {k: copy.deepcopy(v) for k, v in params.items() if k != "replace_existing"}
            if placed and ((params.get("reference_kind") == "video" and params.get("video_reference_asset_id") and scene.get("h3_reference_video_approved_asset_id") == params.get("video_reference_asset_id")) or (params.get("keyframe_asset_id") and scene.get("keyframe_approved_asset_id") == params.get("keyframe_asset_id"))):
                scene["video_needs_remake"] = False
            fresh_job.update({"status": "succeeded", "updated_at": _now(), "task_id": task_id,
                              "provider_usage": copy.deepcopy(task.get("usage"))})
            fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {
                "asset_id": asset["id"], "task_id": task_id, "placed": placed,
                "pending_take": pending_take, "scene_id": scene["id"],
                "duration": actual_dur, "usage": task.get("usage"),
                "message": ("New take is ready. The previous clip remains on the timeline until you press Use new take."
                            if pending_take else "Added to the timeline at Scene %d." % int(scene.get("index") or 0)),
                "warnings": _conform_warnings(fresh, asset),
            }
            _accounting_add(fresh, fresh_job, fresh_prop, task.get("usage"))
            _create_version_in(fresh, ("Rerun Scene %d · new take" if is_rerun else "Generated Scene %d video") % int(scene.get("index") or 0),
                               "%s %s · %ds · %s" % (params.get("model"), params.get("resolution"), int(params.get("duration") or 0),
                                                     mm.format_money(region, (fresh_prop.get("cost") or {}).get("amount"))), "generate")
            _append_chat_in(fresh, "assistant",
                            ("新 take 已生成并保存：Scene %d。旧镜头仍在时间线上，点“Use new take”再替换。" % int(scene.get("index") or 0))
                            if pending_take else
                            ("Scene %d 的视频已生成并放入时间线，原镜头设置与文字未被改动。" % int(scene.get("index") or 0)),
                            {"kind": "generated", "proposal_id": fresh_prop.get("id"), "asset_id": asset["id"], "scene_id": scene["id"]})
            _write_project_unlocked(fresh)
    except Exception as exc:
        tmp_video.unlink(missing_ok=True)
        _fail_job(project_id, job_id, "Could not save the generated take: %s" % str(exc)[:400])


def _run_tts_job(project_id: str, job_id: str, resume: bool = False) -> None:
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, prop = _find_job(project, job_id)
        params = copy.deepcopy(prop.get("params") or {})
    region = params.get("region") or "cn"
    if resume:
        _fail_job(project_id, job_id, "The local worker restarted during a synchronous TTS call. It was not retried automatically to avoid a duplicate charge; check the provider console before trying again.")
        return
    try:
        result = mm.synthesize_speech(
            region, text=params["text"], voice_id=params["voice_id"], model=params["model"],
            speed=float(params.get("speed") or 1.0), pitch=int(params.get("pitch") or 0),
            volume=float(params.get("volume") or 1.0), language_boost=params.get("language_boost"),
        )
    except mm.MinimaxError as exc:
        _fail_job(project_id, job_id, exc.message)
        return
    except Exception as exc:
        _fail_job(project_id, job_id, "Speech synthesis failed: %s" % str(exc)[:500])
        return
    audio = result.get("audio") or b""
    if not audio:
        _fail_job(project_id, job_id, "MiniMax returned no audio data.")
        return
    try:
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
            if fresh_prop.get("status") != "running":
                return
            scene = _scene_for(fresh, params["scene_id"]) if params.get("scene_id") else None
            cast = _cast_for(fresh, params.get("cast_id")) if params.get("cast_id") else None
            who = (cast or {}).get("name") or _voice_name(params["voice_id"], region)
            asset_name = "%s · voice" % who
            asset = _store_asset_bytes(
                fresh, audio, kind="audio", name=asset_name, ext=".mp3", role="voice",
                provenance={"source": "minimax", "kind": "speech", "region": region,
                            "model": params["model"], "voice_id": params["voice_id"],
                            "usage_characters": result.get("usage_characters"), "trace_id": result.get("trace_id"),
                            "approved_proposal_id": fresh_prop.get("id"), "text": params["text"]},
            )
            dur = float(asset.get("duration") or (float(result.get("duration_ms") or 0) / 1000.0) or 1.0)
            if cast is not None:
                cast["voice_id"] = params["voice_id"]
                cast["voice_label"] = _voice_name(params["voice_id"], region)
            if scene:
                for ln in scene.get("lines") or []:
                    if ln.get("cast_id") == params.get("cast_id"):
                        ln["cast_name"] = (cast or {}).get("name") or ln.get("cast_name")
                    if params.get("line_id") and ln.get("id") == params.get("line_id"):
                        ln["audio_asset_id"] = asset["id"]
                scene["voice_status"] = "ready"
            track = _find_track(fresh, "voice")
            scene_line = None
            if scene is not None and params.get("line_id"):
                scene_line = next((ln for ln in scene.get("lines") or [] if str(ln.get("id")) == str(params.get("line_id"))), None)
            if scene is not None and scene_line is not None and params.get("start") is None:
                _sync_scene_voice_clips(fresh, scene)
                synced = [c for c in _find_track(fresh, "voice").get("clips") or [] if c.get("line_id") == scene_line.get("id") and c.get("asset_id") == asset["id"]]
                start = float(synced[0].get("start") or 0.0) if synced else float(scene.get("start_sec") or 0.0)
            else:
                if params.get("start") is not None:
                    start = _quantize(fresh, float(params["start"]))
                elif scene:
                    same = [c for c in track.get("clips") or [] if c.get("scene_id") == scene["id"]]
                    start = _quantize(fresh, max((float(c["start"]) + float(c["duration"]) for c in same),
                                                 default=float(scene.get("start_sec") or 0)))
                else:
                    start = 0.0
                clip = _clip_base(_new_clip_id(), start, max(_frame(fresh), _quantize(fresh, dur)))
                clip.update({"asset_id": asset["id"], "asset_kind": "audio", "volume": 1.0, "speed": 1.0,
                             "name": "%s · %s" % (who, params["text"][:34].replace("\n", " ")),
                             **({"scene_id": scene["id"]} if scene else {})})
                track["clips"].append(clip)
            overflow = bool(scene and start + dur > float(scene.get("end_sec") or 0) + 0.1)
            fresh_job.update({"status": "succeeded", "updated_at": _now()})
            fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {"asset_id": asset["id"], "scene_id": (scene or {}).get("id"),
                                    "duration": dur, "overflow": overflow,
                                    "usage_characters": result.get("usage_characters"),
                                    "message": "Voice added to the Voice track." + (" It extends past the scene boundary; drag or trim it in Edit." if overflow else "")}
            _accounting_add(fresh, fresh_job, fresh_prop, {"usage_characters": result.get("usage_characters")})
            _create_version_in(fresh, "Generated voice · %s" % ((scene or {}).get("title") or who),
                               "%s · %d characters · %s" % (params["model"], len(params["text"]),
                                                            mm.format_money(region, (fresh_prop.get("cost") or {}).get("amount"))), "generate")
            _append_chat_in(fresh, "assistant",
                            "已生成一句%s的配音并放到 Voice 轨道（%s）。如需换音色或重读，只需针对这一句创建变化卡片。"
                            % (who, ("Scene %d" % int((scene or {}).get("index") or 0)) if scene else "未绑定镜头"),
                            {"kind": "tts", "proposal_id": fresh_prop.get("id"), "asset_id": asset["id"]})
            _write_project_unlocked(fresh)
        _touch_voice_after_tts(params["voice_id"], region)
    except Exception as exc:
        _fail_job(project_id, job_id, "Could not save voice audio: %s" % str(exc)[:400])


def _run_edge_tts_batch_job(project_id: str, job_id: str, resume: bool = False) -> None:
    """Free first-pass narration via Microsoft Edge neural TTS. Saves every completed line immediately."""
    if resume:
        _fail_job(project_id, job_id, "The local worker restarted during the free Edge TTS batch. Completed lines are kept; remaining lines can be regenerated without MiniMax charges by enabling auto-produce or creating a new batch.")
        return
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, prop = _find_job(project, job_id)
        params = copy.deepcopy(prop.get("params") or {})
    items = params.get("items") or []
    if not items:
        _fail_job(project_id, job_id, "The batch has no narration lines to synthesize.")
        return
    try:
        import asyncio
        import tempfile
        import edge_tts  # type: ignore
    except Exception as exc:
        _fail_job(project_id, job_id, "Free Edge TTS is not installed: %s. Install it with: python -m pip install edge-tts" % str(exc)[:300])
        return
    for it in items:
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
            if fresh_prop.get("status") != "running":
                return
            jitem = next((x for x in fresh_job.get("items") or [] if str(x.get("id")) == str(it.get("id"))), None)
            if jitem is None:
                continue
            if jitem.get("status") == "succeeded":
                continue
            jitem["status"] = "running"; jitem["error"] = None
            fresh_job["updated_at"] = _now()
            _write_project_unlocked(fresh)
        error = ""; audio = b""
        try:
            speed = max(0.5, min(2.0, float(it.get("speed") or 1.0)))
            rate = "%+d%%" % int(round((speed - 1.0) * 100))
            vol = max(0.1, min(2.0, float(it.get("volume") or 1.0)))
            volume = "%+d%%" % int(round((vol - 1.0) * 100))
            pitch = "%+dHz" % int(max(-50, min(50, int(it.get("pitch") or 0) * 10)))
            with tempfile.TemporaryDirectory(prefix="kfw-edge-") as td:
                media = Path(td) / "voice.mp3"
                async def _run() -> None:
                    comm = edge_tts.Communicate(str(it.get("text") or ""), str(it.get("edge_voice") or "zh-CN-XiaoxiaoNeural"),
                                                rate=rate, volume=volume, pitch=pitch)
                    await asyncio.wait_for(comm.save(str(media)), timeout=120)
                asyncio.run(_run())
                audio = media.read_bytes() if media.is_file() else b""
            if not audio:
                error = "Edge TTS returned no audio data."
        except Exception as exc:
            error = "Edge TTS synthesis failed: %s" % str(exc)[:500]
            audio = b""
        if error or not audio:
            with _lock_for("project:" + project_id):
                fresh = _read_project_unlocked(project_id)
                fresh_job, fresh_prop = _find_job(fresh, job_id)
                jitem = next((x for x in fresh_job.get("items") or [] if str(x.get("id")) == str(it.get("id"))), None)
                if jitem is not None:
                    jitem["status"] = "failed"; jitem["error"] = error[:500]
                fresh_job["updated_at"] = _now()
                _write_project_unlocked(fresh)
            continue
        try:
            with _lock_for("project:" + project_id):
                fresh = _read_project_unlocked(project_id)
                fresh_job, fresh_prop = _find_job(fresh, job_id)
                if fresh_prop.get("status") != "running":
                    return
                jitem = next((x for x in fresh_job.get("items") or [] if str(x.get("id")) == str(it.get("id"))), None)
                if jitem is None:
                    continue
                scene = _scene_for(fresh, it.get("scene_id")) if it.get("scene_id") else None
                line = next((ln for ln in (scene or {}).get("lines") or [] if str(ln.get("id")) == str(it.get("line_id"))), None)
                cast = _cast_for(fresh, it.get("cast_id")) if it.get("cast_id") else None
                who = (cast or {}).get("name") or "Voice"
                asset = _store_asset_bytes(
                    fresh, audio, kind="audio", name="%s · voice (free)" % who, ext=".mp3", role="voice",
                    provenance={"source": "edge-tts", "kind": "speech", "provider": "Microsoft Edge neural TTS",
                                "voice": it.get("edge_voice"), "original_voice_id": it.get("voice_id"), "model": "edge-tts",
                                "approved_proposal_id": fresh_prop.get("id"), "text": it.get("text"), "free": True},
                )
                dur = float(asset.get("duration") or 1.0)
                if scene is not None:
                    for ln in scene.get("lines") or []:
                        if line is not None and ln.get("id") == line.get("id"):
                            ln["audio_asset_id"] = asset["id"]
                    scene["voice_status"] = "ready"
                    if line is not None:
                        _sync_scene_voice_clips(fresh, scene)
                else:
                    track = _find_track(fresh, "voice")
                    clip = _clip_base(_new_clip_id(), 0.0, max(_frame(fresh), _quantize(fresh, dur)))
                    clip.update({"asset_id": asset["id"], "asset_kind": "audio", "volume": 1.0, "speed": 1.0,
                                 "name": "%s · %s" % (who, str(it.get("text") or "")[:34].replace("\n", " "))})
                    track["clips"].append(clip)
                jitem.update({"status": "succeeded", "asset_id": asset["id"], "duration": dur, "error": None})
                fresh_job["updated_at"] = _now()
                fresh_prop["result"] = {"generated": sum(1 for x in fresh_job.get("items") or [] if x.get("status") == "succeeded"), "total": len(items)}
                _write_project_unlocked(fresh)
        except Exception as exc:
            try:
                with _lock_for("project:" + project_id):
                    fresh = _read_project_unlocked(project_id)
                    fresh_job, fresh_prop = _find_job(fresh, job_id)
                    jitem = next((x for x in fresh_job.get("items") or [] if str(x.get("id")) == str(it.get("id"))), None)
                    if jitem is not None:
                        jitem["status"] = "failed"; jitem["error"] = ("Could not save Edge TTS audio: %s" % str(exc)[:400])
                    fresh_job["updated_at"] = _now()
                    _write_project_unlocked(fresh)
            except Exception:
                pass
            continue
    with _lock_for("project:" + project_id):
        fresh = _read_project_unlocked(project_id)
        fresh_job, fresh_prop = _find_job(fresh, job_id)
        if fresh_prop.get("status") != "running":
            return
        succeeded = sum(1 for x in fresh_job.get("items") or [] if x.get("status") == "succeeded")
        failed = sum(1 for x in fresh_job.get("items") or [] if x.get("status") == "failed")
        now = _now(); fresh_job["updated_at"] = now
        if failed or not succeeded:
            err = "%d of %d narration line(s) could not be synthesized by free Edge TTS. %d succeeded and are kept; premium MiniMax narration can be requested separately with approval." % (failed + (len(items) - succeeded - failed), len(items), succeeded)
            fresh_job.update({"status": "failed", "error": err})
            fresh_prop.update({"status": "failed", "result": {"error": err, "generated": succeeded, "failed": failed, "total": len(items)}})
            _append_chat_in(fresh, "assistant", "免费 Edge TTS 已生成 %d / %d 句旁白；未完成的句子没有自动产生付费调用。已生成的配音保留在时间线上，后续可重新尝试免费配音或批准一张付费 MiniMax 配音卡片。" % (succeeded, len(items)),
                            {"kind": "edge_tts_partial", "proposal_id": fresh_prop.get("id"), "generated": succeeded, "failed": failed})
        else:
            fresh_job.update({"status": "succeeded", "error": None})
            fresh_prop.update({"status": "succeeded", "executed_at": now,
                               "result": {"generated": succeeded, "failed": 0, "total": len(items),
                                          "message": "All %d narration voice clips were generated free with Edge TTS." % succeeded}})
            _create_version_in(fresh, "Generated %d free narration voice(s)" % succeeded,
                               "Free first-pass narration · Microsoft Edge neural TTS · zero MiniMax charge", "generate")
            _append_chat_in(fresh, "assistant", "已用免费 Edge TTS 生成 %d 句旁白并放入 Voice 轨道，未调用 MiniMax 配音或产生费用。下一步将自动进行成片检查。" % succeeded,
                            {"kind": "edge_tts", "proposal_id": fresh_prop.get("id"), "generated": succeeded})
        _write_project_unlocked(fresh)


def _run_tts_batch_job(project_id: str, job_id: str, resume: bool = False) -> None:
    """Generate every missing narration line sequentially from one approved batch card.

    Each successful line is saved immediately, so a later failure never discards already-paid audio.
    The job finishes as failed with a clear count if any line could not be synthesized; missing lines
    can then be requested again with a fresh card.
    """
    if resume:
        _fail_job(project_id, job_id, "The local worker restarted during a batch TTS call. Completed lines are kept; remaining lines were not retried automatically to avoid duplicate charges. Create a fresh batch card for the missing lines.")
        return
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, prop = _find_job(project, job_id)
        params = copy.deepcopy(prop.get("params") or {})
    region = str(params.get("region") or prop.get("region") or "cn")
    items = params.get("items") or []
    if not items:
        _fail_job(project_id, job_id, "The batch has no narration lines to synthesize.")
        return
    for it in items:
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
            if fresh_prop.get("status") != "running":
                return
            jitem = next((x for x in fresh_job.get("items") or [] if str(x.get("id")) == str(it.get("id"))), None)
            if jitem is None:
                continue
            if jitem.get("status") == "succeeded":
                continue
            jitem["status"] = "running"; jitem["error"] = None
            fresh_job["updated_at"] = _now()
            _write_project_unlocked(fresh)
        error = ""
        result: dict[str, Any] = {}
        try:
            result = mm.synthesize_speech(
                region, text=str(it.get("text") or ""), voice_id=str(it.get("voice_id") or ""),
                model=str(it.get("model") or params.get("model") or "speech-2.8-turbo"),
                speed=float(it.get("speed") or 1.0), pitch=int(it.get("pitch") or 0),
                volume=float(it.get("volume") or 1.0), language_boost=it.get("language_boost"),
            )
        except mm.MinimaxError as exc:
            error = exc.message
            result = {}
        except Exception as exc:
            error = "Speech synthesis failed: %s" % str(exc)[:500]
            result = {}
        audio = result.get("audio") or b""
        if not error and not audio:
            error = "MiniMax returned no audio data."
        if error:
            with _lock_for("project:" + project_id):
                fresh = _read_project_unlocked(project_id)
                fresh_job, fresh_prop = _find_job(fresh, job_id)
                jitem = next((x for x in fresh_job.get("items") or [] if str(x.get("id")) == str(it.get("id"))), None)
                if jitem is not None:
                    jitem["status"] = "failed"; jitem["error"] = str(error)[:500]
                fresh_job["updated_at"] = _now()
                _write_project_unlocked(fresh)
            continue
        try:
            with _lock_for("project:" + project_id):
                fresh = _read_project_unlocked(project_id)
                fresh_job, fresh_prop = _find_job(fresh, job_id)
                if fresh_prop.get("status") != "running":
                    return
                jitem = next((x for x in fresh_job.get("items") or [] if str(x.get("id")) == str(it.get("id"))), None)
                if jitem is None:
                    continue
                scene = _scene_for(fresh, it.get("scene_id")) if it.get("scene_id") else None
                line = next((ln for ln in (scene or {}).get("lines") or [] if str(ln.get("id")) == str(it.get("line_id"))), None)
                cast = _cast_for(fresh, it.get("cast_id")) if it.get("cast_id") else None
                who = (cast or {}).get("name") or _voice_name(it.get("voice_id"), region) or "Voice"
                asset = _store_asset_bytes(
                    fresh, audio, kind="audio", name="%s · voice" % who, ext=".mp3", role="voice",
                    provenance={"source": "minimax", "kind": "speech", "region": region,
                                "model": it.get("model") or params.get("model"), "voice_id": it.get("voice_id"),
                                "usage_characters": result.get("usage_characters"), "trace_id": result.get("trace_id"),
                                "approved_proposal_id": fresh_prop.get("id"), "text": it.get("text")},
                )
                dur = float(asset.get("duration") or (float(result.get("duration_ms") or 0) / 1000.0) or 1.0)
                if cast is not None:
                    cast["voice_id"] = it.get("voice_id")
                    cast["voice_label"] = _voice_name(it.get("voice_id"), region)
                if scene is not None:
                    for ln in scene.get("lines") or []:
                        if ln.get("cast_id") == it.get("cast_id"):
                            ln["cast_name"] = (cast or {}).get("name") or ln.get("cast_name")
                        if line is not None and ln.get("id") == line.get("id"):
                            ln["audio_asset_id"] = asset["id"]
                    scene["voice_status"] = "ready"
                    if line is not None:
                        _sync_scene_voice_clips(fresh, scene)
                else:
                    track = _find_track(fresh, "voice")
                    clip = _clip_base(_new_clip_id(), 0.0, max(_frame(fresh), _quantize(fresh, dur)))
                    clip.update({"asset_id": asset["id"], "asset_kind": "audio", "volume": 1.0, "speed": 1.0,
                                 "name": "%s · %s" % (who, str(it.get("text") or "")[:34].replace("\n", " "))})
                    track["clips"].append(clip)
                jitem.update({"status": "succeeded", "asset_id": asset["id"], "duration": dur, "error": None})
                fresh_job["updated_at"] = _now()
                cost = _money_est(region, float(it.get("amount") or 0), "MiniMax TTS estimate for line · Scene %s" % it.get("scene_index"))
                _accounting_add(fresh, fresh_job, fresh_prop, {"usage_characters": result.get("usage_characters")}, cost_override=cost)
                fresh_prop["result"] = {"generated": sum(1 for x in fresh_job.get("items") or [] if x.get("status") == "succeeded"), "total": len(items)}
                _write_project_unlocked(fresh)
        except Exception as exc:
            try:
                with _lock_for("project:" + project_id):
                    fresh = _read_project_unlocked(project_id)
                    fresh_job, fresh_prop = _find_job(fresh, job_id)
                    jitem = next((x for x in fresh_job.get("items") or [] if str(x.get("id")) == str(it.get("id"))), None)
                    if jitem is not None:
                        jitem["status"] = "failed"; jitem["error"] = ("Could not save voice audio: %s" % str(exc)[:400])
                    fresh_job["updated_at"] = _now()
                    _write_project_unlocked(fresh)
            except Exception:
                pass
            continue
        try:
            _touch_voice_after_tts(str(it.get("voice_id") or ""), region)
        except Exception:
            pass
    with _lock_for("project:" + project_id):
        fresh = _read_project_unlocked(project_id)
        fresh_job, fresh_prop = _find_job(fresh, job_id)
        if fresh_prop.get("status") != "running":
            return
        succeeded = sum(1 for x in fresh_job.get("items") or [] if x.get("status") == "succeeded")
        failed = sum(1 for x in fresh_job.get("items") or [] if x.get("status") == "failed")
        now = _now()
        fresh_job["updated_at"] = now
        if failed or not succeeded:
            err = "%d of %d narration line(s) could not be synthesized. %d succeeded and are kept on the Voice track; create a new batch card for the missing lines." % (failed + (len(items) - succeeded - failed), len(items), succeeded)
            fresh_job.update({"status": "failed", "error": err})
            fresh_prop.update({"status": "failed", "result": {"error": err, "generated": succeeded, "failed": failed, "total": len(items)}})
            _append_chat_in(fresh, "assistant", "批量配音已完成 %d / %d 句；未完成的句子没有自动重试。已生成的配音仍保留在时间线上，请检查错误后为缺失的句子重新创建配音卡片。" % (succeeded, len(items)),
                            {"kind": "batch_tts_partial", "proposal_id": fresh_prop.get("id"), "generated": succeeded, "failed": failed})
        else:
            fresh_job.update({"status": "succeeded", "error": None})
            fresh_prop.update({"status": "succeeded", "executed_at": now,
                               "result": {"generated": succeeded, "failed": 0, "total": len(items),
                                          "message": "All %d narration voice clips were generated and placed on the Voice track." % succeeded}})
            _create_version_in(fresh, "Generated %d narration voice(s)" % succeeded,
                               "Batch narration TTS · %d line(s) · %s" % (succeeded, str((fresh_prop.get("cost") or {}).get("label") or "")), "generate")
            _append_chat_in(fresh, "assistant", "已生成 %d 句旁白并放入 Voice 轨道。现在时间线有声音了；可以回到剪辑页播放并导出有声成片。" % succeeded,
                            {"kind": "batch_tts", "proposal_id": fresh_prop.get("id"), "generated": succeeded})
        _write_project_unlocked(fresh)


def _run_revoice_job(project_id: str, job_id: str, resume: bool = False) -> None:
    """Synchronous paid TTS re-voicing. Replaces existing Voice clip assets only after approval."""
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id); job, prop = _find_job(project, job_id)
        params = copy.deepcopy(prop.get("params") or {})
    region = params.get("region") or "cn"
    if resume:
        _fail_job(project_id, job_id, "The local worker restarted during a synchronous re-voice TTS call. It was not retried automatically to avoid another charge; check the provider console before trying again.")
        return
    outs: list[dict[str, Any]] = []; failed_msg = ""; usage_chars = 0
    for item in params.get("targets") or []:
        try:
            result = mm.synthesize_speech(region, text=item["text"], voice_id=params["voice_id"], model=params["model"],
                                          speed=float(params.get("speed") or 1.0), pitch=int(params.get("pitch") or 0),
                                          volume=float(params.get("volume") or 1.0), language_boost=params.get("language_boost"))
            audio = result.get("audio") or b""
            if not audio:
                failed_msg = "MiniMax returned no audio data."; break
            usage_chars += int(result.get("usage_characters") or 0)
            outs.append({**item, "audio": audio, "usage_characters": result.get("usage_characters"), "trace_id": result.get("trace_id"),
                         "duration_ms": result.get("duration_ms")})
        except mm.MinimaxError as exc:
            failed_msg = exc.message; break
        except Exception as exc:
            failed_msg = "Speech synthesis failed: %s" % str(exc)[:400]; break
    replaced = []; asset_ids = []
    try:
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id); fresh_job, fresh_prop = _find_job(fresh, job_id)
            if fresh_prop.get("status") != "running": return
            who = params.get("voice_name") or _voice_name(params["voice_id"], region) or params["voice_id"]
            voice_track = _find_track(fresh, "voice")
            for it in outs:
                asset = _store_asset_bytes(
                    fresh, it["audio"], kind="audio", name="%s · voice" % who, ext=".mp3", role="voice",
                    provenance={"source": "minimax", "kind": "speech", "region": region, "model": params["model"],
                                "voice_id": params["voice_id"], "usage_characters": it.get("usage_characters"),
                                "trace_id": it.get("trace_id"), "approved_proposal_id": fresh_prop.get("id"),
                                "text": it["text"], "replaces_clip_id": it.get("clip_id"), "replaces_asset_id": it.get("asset_id"),
                                "via": "voice-change"})
                dur = float(asset.get("duration") or (float(it.get("duration_ms") or 0) / 1000.0) or 1.0)
                clip = next((c for c in voice_track.get("clips") or [] if c.get("id") == it.get("clip_id")), None)
                scene = _scene_for(fresh, it["scene_id"]) if it.get("scene_id") else None
                if clip is not None:
                    # Keep the timeline timing slot; the new voice is fitted into the existing start/end.
                    clip["asset_id"] = asset["id"]; clip["asset_kind"] = "audio"; clip["source_start"] = 0.0
                    clip["name"] = "%s · %s" % (who, it["text"][:34].replace("\n", " "))
                    clip["voice_changed_from"] = {"asset_id": it.get("asset_id"), "clip_id": clip.get("id")}
                if scene:
                    for ln in scene.get("lines") or []:
                        if ln.get("id") == it.get("line_id"):
                            ln["audio_asset_id"] = asset["id"]; ln["cast_name"] = who
                replaced.append({"clip_id": it.get("clip_id"), "line_id": it.get("line_id"), "asset_id": asset["id"], "duration": round(dur, 3)})
                asset_ids.append(asset["id"])
            if params.get("scope") == "all" and params.get("cast_id"):
                for c in (fresh.get("plan") or {}).get("cast") or []:
                    if c.get("id") == params.get("cast_id"):
                        c["voice_id"] = params["voice_id"]; c["voice_label"] = _voice_name(params["voice_id"], region)
            if not outs:
                fresh_job.update({"status": "failed", "error": failed_msg or "No narration could be synthesized.", "updated_at": _now()})
                fresh_prop["status"] = "failed"; fresh_prop["result"] = {"error": failed_msg or "No narration could be synthesized."}
                _write_project_unlocked(fresh); return
            failed_count = max(0, len(params.get("targets") or []) - len(outs))
            fresh_job.update({"status": "succeeded", "error": failed_msg or None, "updated_at": _now(),
                              "provider_usage": {"usage_characters": usage_chars}})
            fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {"asset_ids": asset_ids, "replaced": replaced, "voice_id": params["voice_id"], "voice_name": who,
                                    "failed": failed_count, "message": "Changed voice on %d narration clip(s)." % len(outs) + ((" %d failed: %s" % (failed_count, failed_msg)) if failed_msg else "")}
            _accounting_add(fresh, fresh_job, fresh_prop, {"usage_characters": usage_chars})
            _create_version_in(fresh, "Changed voice · %s" % who, "%s · %s · %d clip(s) · %s" % (
                params["model"], who, len(outs), mm.format_money(region, (fresh_prop.get("cost") or {}).get("amount"))), "generate")
            _append_chat_in(fresh, "assistant", "已将 %d 条旁白换成新音色「%s」，并原位替换 Voice 片段（保持开始时间和片段时长）。原音频仍保留在素材库与历史版本中。%s" % (
                len(outs), who, (" 有 %d 条未完成：%s" % (failed_count, failed_msg[:180])) if failed_msg else ""),
                {"kind": "revoice", "proposal_id": fresh_prop["id"], "asset_ids": asset_ids})
            _write_project_unlocked(fresh)
        _touch_voice_after_tts(params["voice_id"], region)
    except Exception as exc:
        _fail_job(project_id, job_id, "Could not save changed voice audio: %s" % str(exc)[:400])


def _run_image_job(project_id: str, job_id: str, resume: bool = False) -> None:
    if resume:
        _fail_job(project_id, job_id, "The local worker restarted during image generation. It was not retried automatically to avoid a duplicate charge.")
        return
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, prop = _find_job(project, job_id)
        params = copy.deepcopy(prop.get("params") or {})
    region = params.get("region") or "cn"
    try:
        if params.get("regen_mode") == "refine_current":
            src = next((a for a in project.get("assets") or [] if a.get("id") == params.get("source_asset_id") and a.get("kind") == "image"), None)
            if not src:
                raise VideoStudioError("The selected picture to refine is missing from Media.")
            result = mm.edit_image(region, prompt=params["prompt"], images=[_image_asset_data_url(project_id, src)],
                                   model=params["image_model"], size="auto", aspect_ratio=params.get("aspect_ratio"),
                                   area=params.get("area"), output_format="jpeg")
        else:
            result = mm.generate_image(region, prompt=params["prompt"], model=params["image_model"],
                                       size="auto", aspect_ratio=params.get("aspect_ratio"), area=params.get("area"))
    except VideoStudioError as exc:
        _fail_job(project_id, job_id, exc.message)
        return
    except mm.MinimaxError as exc:
        _fail_job(project_id, job_id, exc.message)
        return
    # Persist the paid result and its time-limited provider file URL BEFORE any
    # download attempt. A CDN 5xx or local network failure must never lose the
    # generated image's only retrieval handle or require paying to generate again.
    provider_result = {
        "url": result.get("url"), "request_id": result.get("request_id"),
        "revised_prompt": result.get("revised_prompt"), "usage": result.get("usage"),
        "size": result.get("size"),
    }
    with _lock_for("project:" + project_id):
        fresh = _read_project_unlocked(project_id)
        fresh_job, _ = _find_job(fresh, job_id)
        fresh_job["provider_result"] = copy.deepcopy(provider_result)
        fresh_job["provider_url"] = provider_result["url"]
        fresh_job["updated_at"] = _now()
        _write_project_unlocked(fresh)
    tmp_dir = data_dir() / "tmp"; tmp_dir.mkdir(exist_ok=True)
    tmp_image = tmp_dir / (_uid("idownload_", 12) + ".png")
    try:
        mm.download_url(result["url"], tmp_image)
    except Exception as exc:
        _image_download_failed(
            project_id, job_id,
            "Image was generated, but its file could not be downloaded: %s "
            "Retry download is free and does not generate or charge for another image." % str(exc)[:300],
        )
        return
    _save_downloaded_image(project_id, job_id, tmp_image)


def _image_download_failed(project_id: str, job_id: str, message: str) -> None:
    """Keep a paid image retrievable after a transient download/gateway failure."""
    with _lock_for("project:" + project_id):
        try:
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
        except VideoStudioError:
            return
        provider_result = fresh_job.get("provider_result") or {}
        fresh_job["status"] = "failed"
        fresh_job["error"] = str(message)[:1200]
        fresh_job["retryable_download"] = True
        fresh_job["updated_at"] = _now()
        fresh_prop["status"] = "failed"
        fresh_prop["result"] = {
            "error": fresh_job["error"], "retryable_download": True,
            "provider_url": provider_result.get("url") or fresh_job.get("provider_url"),
            "request_id": provider_result.get("request_id"),
            "usage": provider_result.get("usage"), "revised_prompt": provider_result.get("revised_prompt"),
        }
        # The synchronous image call already generated an image and may have been
        # billed. Record the cost once even while the file is waiting to download.
        if not fresh_job.get("accounting_recorded"):
            _accounting_add(fresh, fresh_job, fresh_prop, {"usage": provider_result.get("usage")})
            fresh_job["accounting_recorded"] = True
        _append_chat_in(fresh, "assistant",
                        "关键帧已生成，但下载图片文件时遇到网络/网关错误（%s）。图片的临时下载地址已经保留；请在变化卡片上点击“Retry download（免费重试下载）”，不会重新生成图片、也不会再次扣生成费。" % str(message)[:240],
                        {"kind": "image_download_failed", "proposal_id": fresh_prop.get("id"), "job_id": job_id})
        _write_project_unlocked(fresh)


def _save_downloaded_image(project_id: str, job_id: str, tmp_image: Path) -> None:
    try:
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
            params = copy.deepcopy(fresh_prop.get("params") or {})
            region = params.get("region") or "cn"
            scene = _scene_for(fresh, params.get("scene_id")) if params.get("scene_id") else None
            provider_result = fresh_job.get("provider_result") or {}
            asset = _store_asset_path(
                fresh, tmp_image, kind="image", name="Keyframe · %s" % ((scene or {}).get("title") or "Scene"),
                ext=".png", move=True,
                provenance={"source": "minimax", "kind": "image", "region": region,
                            "model": params.get("image_model"), "prompt": params.get("prompt"),
                            "base_prompt": params.get("base_prompt"), "regen_mode": params.get("regen_mode") or "prompt_new",
                            "refine_instruction": params.get("refine_instruction"), "source_asset_id": params.get("source_asset_id"),
                            "approved_proposal_id": fresh_prop.get("id"),
                            "revised_prompt": provider_result.get("revised_prompt"),
                            "usage": provider_result.get("usage"),
                            "request_id": provider_result.get("request_id")},
            )
            if scene:
                params_for_state = {**params, "approved_proposal_id": fresh_prop.get("id")}
                _apply_keyframe_result(fresh, scene, asset, params_for_state)
                scene["keyframe_generated_at"] = _now()
            fresh_job.update({"status": "succeeded", "updated_at": _now(), "error": None, "retryable_download": False})
            fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {"asset_id": asset["id"], "scene_id": (scene or {}).get("id"),
                                    "status": "awaiting_review", "message": "New key picture saved as a candidate. Confirm it in the Still Lookbook before creating a paid H3 video card."}
            if not fresh_job.get("accounting_recorded"):
                _accounting_add(fresh, fresh_job, fresh_prop, {"usage": provider_result.get("usage")})
                fresh_job["accounting_recorded"] = True
            _create_version_in(fresh, "Generated keyframe · %s" % ((scene or {}).get("title") or "image"),
                               "%s · token-billed" % params.get("image_model"), "generate")
            _append_chat_in(fresh, "assistant", "已生成一张关键帧并保存到素材库。你可以把它作为静帧放到 Video 轨道，用于画风确认或低成本演示。",
                            {"kind": "image", "proposal_id": fresh_prop.get("id"), "asset_id": asset["id"]})
            _write_project_unlocked(fresh)
    except Exception as exc:
        tmp_image.unlink(missing_ok=True)
        _fail_job(project_id, job_id, "Could not save the generated image: %s" % str(exc)[:400])


def _run_retry_image_download(project_id: str, job_id: str, resume: bool = False) -> None:
    """Retry only the safe GET download of an already-generated keyframe.

    This worker never calls MiniMax's billable image-generation endpoint again.
    """
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, prop = _find_job(project, job_id)
        provider_result = copy.deepcopy(job.get("provider_result") or {})
        url = provider_result.get("url") or job.get("provider_url")
        params = copy.deepcopy(prop.get("params") or {})
    if not url:
        _fail_job(project_id, job_id,
                  "This failed card has no saved provider download URL (it was created before download recovery was available). Dismiss it and create a fresh keyframe card; no new generation was submitted by this retry.")
        return
    tmp_dir = data_dir() / "tmp"; tmp_dir.mkdir(exist_ok=True)
    tmp_image = tmp_dir / (_uid("iretry_", 12) + ".png")
    try:
        mm.download_url(str(url), tmp_image)
    except Exception as exc:
        _image_download_failed(
            project_id, job_id,
            "Still could not download the generated image: %s The provider link may have expired. "
            "You can dismiss this card and create a new keyframe if needed; no new image was generated by this retry." % str(exc)[:300],
        )
        return
    _save_downloaded_image(project_id, job_id, tmp_image)


def retry_image_download(project_id: str, proposal_id: str) -> dict[str, Any]:
    """Start a download-only retry for a failed keyframe card; returns fresh project state."""
    job_id = ""
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        prop = next((p for p in project.get("proposals") or [] if p.get("id") == proposal_id), None)
        if not prop:
            raise VideoStudioError("Proposal not found.", kind="not_found", status=404)
        if prop.get("kind") != "image":
            raise VideoStudioError("Only a failed image/keyframe download can be retried here.")
        job = next((j for j in project.get("jobs") or [] if j.get("proposal_id") == proposal_id), None)
        if not job:
            raise VideoStudioError("The image job record was not found.")
        provider_url = job.get("provider_url") or (job.get("provider_result") or {}).get("url")
        if prop.get("status") != "failed" or not provider_url:
            raise VideoStudioError(
                "This failed card has no saved provider download URL (it may have been created before download recovery was available). "
                "Dismiss it and create a fresh keyframe card; retrying does not submit anything until a new card is approved.")
        prop["status"] = "running"; prop["result"] = None
        job["status"] = "running"; job["error"] = None; job["retryable_download"] = False; job["updated_at"] = _now()
        job_id = job["id"]
        _write_project_unlocked(project)
    _spawn_job_thread(project_id, job_id, _run_retry_image_download)
    return get_project(project_id)


def _run_clone_job(project_id: str, job_id: str, resume: bool = False) -> None:
    if resume:
        _fail_job(project_id, job_id, "The local worker restarted during voice cloning. It was not retried automatically.")
        return
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, prop = _find_job(project, job_id)
        params = copy.deepcopy(prop.get("params") or {})
    region = params.get("region") or "cn"
    try:
        sample_path = resolve_asset_path(project_id, params["sample_asset_id"])
        file_info = mm.upload_file(region, sample_path, purpose="voice_clone")
        clone = mm.clone_voice(
            region, file_id=file_info["file_id"], voice_id=params["provider_voice_id"],
            preview_text=None, language_boost=params.get("language_boost") or "Chinese",
            need_noise_reduction=True, need_volume_normalization=True,
        )
    except mm.MinimaxError as exc:
        _fail_job(project_id, job_id, exc.message)
        return
    except Exception as exc:
        _fail_job(project_id, job_id, "Voice cloning failed: %s" % str(exc)[:500])
        return
    try:
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
            sample = _asset_by_id(fresh, params["sample_asset_id"])
            src = resolve_asset_path(project_id, sample["id"])
            voice_dir = data_dir() / "voices"; voice_dir.mkdir(exist_ok=True)
            voice_record_id = _uid("voi_", 10)
            copied = voice_dir / (voice_record_id + src.suffix.lower())
            shutil.copyfile(src, copied)
            now = _now(); expires = _future(7)
            record = {
                "id": voice_record_id, "name": params["name"], "description": params.get("description", ""),
                "region": region, "provider_voice_id": params["provider_voice_id"], "kind": "clone",
                "created_at": now, "last_used_at": None, "expires_at": expires, "status": "ready",
                "source_asset_id": sample["id"], "source_file": str(copied.relative_to(data_dir())),
                "consent_at": now,
                "note": "Temporary MiniMax voice; expires 7 days after creation / last TTS use.",
            }
            with _lock_for("voices"):
                voices = _load_voice_records(); voices.append(record); _save_voice_records(voices)
            cast = _cast_for(fresh, params.get("cast_id")) if params.get("cast_id") else None
            if cast:
                cast["voice_id"] = params["provider_voice_id"]; cast["voice_label"] = params["name"]
            fresh_job.update({"status": "succeeded", "updated_at": _now()})
            fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {"voice_id": voice_record_id, "provider_voice_id": params["provider_voice_id"],
                                    "expires_at": expires, "message": "Voice cloned. The fee is charged on first synthesis use."}
            _accounting_add(fresh, fresh_job, fresh_prop, {"note": "Voice clone fee is charged on first synthesis use."})
            _create_version_in(fresh, "Cloned voice · %s" % params["name"],
                               "Voice cloned for %s; first-use fee estimated" % region.upper(), "generate")
            _append_chat_in(fresh, "assistant",
                            "音色“%s”已复刻成功，并已绑定到选中的角色。MiniMax 会在 7 天未用于合成时删除克隆音色；可在 Cast & Voices 查看到期时间。" % params["name"],
                            {"kind": "voice_cloned", "proposal_id": fresh_prop.get("id"), "voice_id": voice_record_id})
            _write_project_unlocked(fresh)
    except Exception as exc:
        _fail_job(project_id, job_id, "Voice cloned but could not be saved locally: %s" % str(exc)[:400])


def _run_music_job(project_id: str, job_id: str, resume: bool = False) -> None:
    if resume:
        _fail_job(project_id, job_id, "The local worker restarted during music generation. It was not retried automatically to avoid a duplicate charge.")
        return
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        job, prop = _find_job(project, job_id)
        params = copy.deepcopy(prop.get("params") or {})
    region = params.get("region") or "cn"
    try:
        result = mm.generate_music(region, prompt=params["prompt"], lyrics=params.get("lyrics") or "",
                                   instrumental=bool(params.get("instrumental", True)), model=params["model"])
    except mm.MinimaxError as exc:
        _fail_job(project_id, job_id, exc.message)
        return
    except Exception as exc:
        _fail_job(project_id, job_id, "Music generation failed: %s" % str(exc)[:500])
        return
    try:
        with _lock_for("project:" + project_id):
            fresh = _read_project_unlocked(project_id)
            fresh_job, fresh_prop = _find_job(fresh, job_id)
            asset = _store_asset_bytes(
                fresh, result["audio"], kind="audio", name="MiniMax Music · %s" % params["model"], ext=".mp3", role="music",
                provenance={"source": "minimax", "kind": "music", "region": region, "model": params["model"],
                            "prompt": params["prompt"], "usage": result.get("usage"), "trace_id": result.get("trace_id")},
            )
            dur = float(asset.get("duration") or (float(result.get("duration_ms") or 0) / 1000.0) or 5.0)
            track = _find_track(fresh, "music")
            clip = _clip_base(_new_clip_id(), 0.0, max(_frame(fresh), _quantize(fresh, dur)))
            clip.update({"asset_id": asset["id"], "asset_kind": "audio", "name": "Music bed · %s" % params["model"],
                         "volume": float((fresh.get("plan") or {}).get("music", {}).get("volume") or 0.12)})
            track["clips"].append(clip)
            fresh_job.update({"status": "succeeded", "updated_at": _now()})
            fresh_prop["status"] = "succeeded"; fresh_prop["executed_at"] = _now()
            fresh_prop["result"] = {"asset_id": asset["id"], "duration": dur, "message": "Music added to the Music track."}
            _accounting_add(fresh, fresh_job, fresh_prop, {"usage": result.get("usage")})
            _create_version_in(fresh, "Generated music · %s" % params["model"], "MiniMax Music · %s" % region.upper(), "generate")
            _append_chat_in(fresh, "assistant", "已生成音乐并放到 Music 轨道，默认音量较低以保留人声清晰度。请听一遍后自行调整或撤销。",
                            {"kind": "music", "proposal_id": fresh_prop.get("id"), "asset_id": asset["id"]})
            _write_project_unlocked(fresh)
    except Exception as exc:
        _fail_job(project_id, job_id, "Could not save generated music: %s" % str(exc)[:400])


def accept_take(project_id: str, proposal_id: str) -> dict[str, Any]:
    """Replace a scene's video clip with the new take produced by a rerun proposal."""
    def apply(project: dict[str, Any]) -> None:
        prop = next((p for p in project.get("proposals") or [] if p.get("id") == proposal_id), None)
        if not prop:
            raise VideoStudioError("Proposal not found.", kind="not_found", status=404)
        result = prop.get("result") or {}
        if prop.get("status") != "succeeded" or not result.get("asset_id"):
            raise VideoStudioError("That proposal has no completed take to use yet.")
        asset = _asset_by_id(project, result["asset_id"])
        scene = _scene_for(project, result.get("scene_id"))
        vtrack = _find_track(project, "video")
        existing = [c for c in vtrack.get("clips") or [] if c.get("scene_id") == scene["id"]]
        old = existing[0] if existing else None
        vtrack["clips"] = [c for c in vtrack["clips"] if c.get("scene_id") != scene["id"]]
        actual = float(asset.get("duration") or params_dur(prop))
        dur = _quantize(project, max(_frame(project), min(actual, float(scene.get("duration_sec") or actual))))
        clip = _clip_base(_new_clip_id(), _quantize(project, float(scene.get("start_sec") or 0)), dur)
        if old:
            for k in ("crop", "fit", "opacity"):
                clip[k] = copy.deepcopy(old.get(k, clip[k]))
        clip.update({"asset_id": asset["id"], "asset_kind": "video", "scene_id": scene["id"],
                     "name": "Scene %d · new take" % int(scene.get("index") or 0)})
        vtrack["clips"].append(clip)
        scene["active_video_asset_id"] = asset["id"]; scene["status"] = "video_ready"
        result["placed"] = True; result["pending_take"] = False
        result["message"] = "New take accepted into the timeline."
        _create_version_in(project, "Accepted new take · Scene %d" % int(scene.get("index") or 0),
                           "Replaced the scene clip with the completed rerun take", "edit")
        _append_chat_in(project, "assistant", "已采用新 take 并替换 Scene %d 的镜头。若不喜欢，可以在 Versions 里恢复旧版本。" % int(scene.get("index") or 0),
                        {"kind": "take_accepted", "proposal_id": proposal_id, "asset_id": asset["id"]})
    _mutate_project(project_id, apply)
    return get_project(project_id)


def params_dur(prop: dict[str, Any]) -> float:
    return float((prop.get("params") or {}).get("duration") or 4)


def add_cast_member(project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Create an additional user-defined character from Cast & Voices and optionally assign it to scenes."""
    payload = payload if isinstance(payload, dict) else {}
    region = "cn"
    def apply(project: dict[str, Any]) -> None:
        nonlocal region
        region = project.get("region") or "cn"
        plan = project.setdefault("plan", {})
        cast = plan.setdefault("cast", [])
        name = _safe_name(payload.get("name"), "New character")
        desc = str(payload.get("description") or "").strip()[:2000]
        if not desc:
            raise VideoStudioError("Describe the character's consistent appearance and personality so every shot can keep the same design.")
        existing_ids = {str(c.get("id")) for c in cast if isinstance(c, dict)}
        i = 1
        while ("character_%d" % i) in existing_ids:
            i += 1
        cid = "character_%d" % i
        vid = str(payload.get("voice_id") or "").strip()
        if not vid:
            vid = next((str(c.get("voice_id")) for c in cast if c.get("voice_id")), "") or "Chinese (Mandarin)_Warm_Girl"
        known, _info = _voice_known(vid, region)
        if not known:
            raise VideoStudioError("Choose a voice for the new character from the voice library.")
        member = {"id": cid, "name": name, "role": str(payload.get("role") or "Character").strip()[:200],
                  "description": desc, "voice_id": vid, "voice_label": _voice_name(vid, region),
                  "voice_style": str(payload.get("voice_style") or "").strip()[:300],
                  "reference_asset_id": None, "photo_suggested": False, "reference_photo_note": ""}
        cast.append(member)
        wanted = {str(x) for x in (payload.get("scene_ids") or []) if str(x)}
        assigned = []
        for sc in plan.get("scenes") or []:
            if str(sc.get("id")) in wanted:
                ids = [str(x) for x in (sc.get("cast_ids") or []) if x]
                if cid not in ids:
                    ids.append(cid)
                sc["cast_ids"] = ids
                assigned.append(str(sc.get("id")))
        project["updated_at"] = _now()
        _create_version_in(project, "Added character · %s" % name,
                           "New character from Cast & Voices: %s%s. Prompt/cast confirmation and review must be refreshed." %
                           (member["role"] or "Character", (" · assigned to " + ", ".join(assigned)) if assigned else " · not assigned to any scene yet"), "meta")
    _mutate_project(project_id, apply)
    return get_project(project_id)


def update_cast(project_id: str, cast_id: str, changes: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(changes, dict):
        raise VideoStudioError("Invalid cast update.")
    allowed = {"name", "role", "description", "voice_id", "voice_style", "reference_asset_id", "reference_photo_note", "photo_suggested"}
    def apply(project: dict[str, Any]) -> None:
        plan = project.setdefault("plan", {})
        cast = next((c for c in plan.get("cast") or [] if c.get("id") == cast_id), None)
        if not cast:
            raise VideoStudioError("Character not found.", kind="not_found", status=404)
        for key, value in changes.items():
            if key not in allowed:
                continue
            if key == "reference_asset_id":
                if value:
                    asset = _asset_by_id(project, str(value))
                    if asset.get("kind") != "image":
                        raise VideoStudioError("Character references must be image files.")
                    if not changes.get("consent"):
                        raise VideoStudioError("Confirm that this real person's photo may be used, or use a generated/illustrated character.")
                    cast[key] = asset["id"]; cast["reference_consent_at"] = _now()
                else:
                    cast[key] = None; cast.pop("reference_consent_at", None)
            elif key == "voice_id":
                vid = str(value or "").strip()
                known, _info = _voice_known(vid, project.get("region") or "cn")
                if not known:
                    raise VideoStudioError("Choose a voice from the library.")
                cast["voice_id"] = vid; cast["voice_label"] = _voice_name(vid, project.get("region") or "cn")
            elif key == "name":
                cast["name"] = _safe_name(value, cast.get("name") or cast_id)
            else:
                cast[key] = str(value or "")
        for scene in plan.get("scenes") or []:
            for line in scene.get("lines") or []:
                if line.get("cast_id") == cast_id:
                    line["cast_name"] = cast["name"]
        _create_version_in(project, "Updated cast · %s" % cast["name"], "Character voice / look / reference changed", "meta")
    _mutate_project(project_id, apply)
    return get_project(project_id)


def add_local_sfx(project_id: str, payload: dict[str, Any]) -> dict[str, Any]:
    """Create a free locally synthesized sound effect and place it on the SFX track."""
    kind = str(payload.get("kind") or "marker_scribble").strip().lower()
    if kind not in ("marker_scribble", "soft_chime"):
        raise VideoStudioError("Choose marker_scribble or soft_chime.")
    import video_media
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        scene = _scene_for(project, payload["scene_id"]) if payload.get("scene_id") else None
        duration = float(payload.get("duration") or (2.2 if kind == "marker_scribble" else 1.4))
        duration = max(0.4, min(8.0 if kind == "marker_scribble" else 5.0, duration))
        if payload.get("start") is not None:
            start = _quantize(project, float(payload["start"]))
        elif scene:
            offset = payload.get("offset")
            start = _quantize(project, float(scene.get("start_sec") or 0) + float(offset if offset is not None else 1.5))
        else:
            start = 0.0
        tmp_dir = data_dir() / "tmp"; tmp_dir.mkdir(exist_ok=True)
        tmp_wav = tmp_dir / (_uid("sfx_", 12) + ".wav")
        try:
            info = video_media.generate_sfx(kind, tmp_wav, duration)
            name = "Whiteboard marker writing" if kind == "marker_scribble" else "Soft chime"
            asset = _store_asset_path(
                project, tmp_wav, kind="audio", name=name, ext=".wav", move=True, role="sfx",
                provenance={"source": "local-synth", "kind": kind, "free": True},
            )
        finally:
            tmp_wav.unlink(missing_ok=True)
        track = _find_track(project, "sfx")
        clip = _clip_base(_new_clip_id(), max(0.0, start), max(_frame(project), _quantize(project, float(asset.get("duration") or duration))))
        clip.update({"asset_id": asset["id"], "asset_kind": "audio", "volume": 0.85, "name": name,
                     **({"scene_id": scene["id"]} if scene else {})})
        track["clips"].append(clip)
        _create_version_in(project, "Added SFX · %s" % name, "Locally synthesized · no API cost", "edit")
        _append_chat_in(project, "assistant", "已添加免费的本地合成音效「%s」并放入 SFX 轨道%s。可在 Edit 中移动、裁剪或调音量。"
                        % (name, (" · Scene %d" % int((scene or {}).get("index") or 0)) if scene else ""),
                        {"kind": "sfx", "asset_id": asset["id"]})
        _write_project_unlocked(project)
    return get_project(project_id)


def _subtitle_auto_signature(project: dict[str, Any]) -> str:
    import hashlib
    lines = []
    for sc in (project.get("plan") or {}).get("scenes") or []:
        for ln in sc.get("lines") or []:
            lines.append([sc.get("id"), ln.get("id"), str(ln.get("text") or ""), ln.get("audio_asset_id")])
    voice = []
    for t in (project.get("timeline") or {}).get("tracks") or []:
        if t.get("id") == "voice":
            for c in t.get("clips") or []:
                voice.append([c.get("id"), c.get("asset_id"), c.get("scene_id"), c.get("line_id"), c.get("start"), c.get("duration"), c.get("speed")])
    sp = (project.get("plan") or {}).get("subtitle_plan") or {}
    payload = {"lines": lines, "voice": voice, "subtitle_plan": sp, "subtitle_pipeline": 2,
               "original": (project.get("brief") or {}).get("language") or (project.get("plan") or {}).get("language") or ""}
    return hashlib.sha256(json.dumps(payload, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:32]


def ensure_subtitles_for_export(project_id: str) -> dict[str, Any]:
    """Make captions mandatory before every export: generate/refresh from the final script + voice timing.

    Automatic cues are enabled and burned in. Auto-generated cues are refreshed when script/voice timing or
    subtitle_plan changes; manually edited cues / ASR cues are preserved. Translation (bilingual/second
    language) uses the existing cached DeepSeek subtitle translator and never charges MiniMax.
    """
    import video_subtitles as vsub
    project = get_project(project_id)
    sub = vsub.get_subtitles(project)
    signature = _subtitle_auto_signature(project)
    has_cues = bool(sub.get("cues"))
    stale_auto = bool(sub.get("auto_generated") and sub.get("auto_signature") and sub.get("auto_signature") != signature)
    need_generate = (not has_cues) or stale_auto
    if not need_generate:
        if not sub.get("enabled") or not sub.get("burn_in"):
            with _lock_for("project:" + project_id):
                live = _read_project_unlocked(project_id)
                cur = vsub.get_subtitles(live)
                cur["enabled"] = True; cur["burn_in"] = True
                _save_subtitles(live, cur, "Auto subtitles enabled before export", version=False)
                _write_project_unlocked(live)
            return get_project(project_id)
        return project
    plan = project.get("plan") or {}
    sp = plan.get("subtitle_plan") if isinstance(plan.get("subtitle_plan"), dict) else {}
    lang = str(sp.get("language") or "auto").strip().lower()
    orig = vsub.original_language(project)
    if lang not in ("zh", "en", "bilingual"):
        lang = orig
    with _lock_for("project:" + project_id):
        live = _read_project_unlocked(project_id)
        fresh = vsub.get_subtitles(live)
        # Preserve a user's chosen style; apply the planned preset only when no captions existed yet.
        if not fresh.get("cues") and not has_cues:
            preset_name = str(sp.get("style_preset") or "clean").lower()
            preset_style = vsub.presets().get(preset_name)
            if preset_style:
                fresh["style"] = preset_style
        fresh["cues"] = vsub.generate_script_cues(live)
        fresh["source"] = "script"
        fresh["language"] = lang
        fresh["enabled"] = True
        fresh["burn_in"] = True
        fresh["auto_generated"] = True
        fresh["auto_signature"] = signature
        fresh["asr_cost_usd"] = 0.0
        fresh.pop("translation_error", None)
        if lang in ("zh", "en", "bilingual") and lang != orig:
            fresh = _subtitle_translate(live, fresh)
        elif lang == "bilingual":
            fresh = _subtitle_translate(live, fresh)
        _save_subtitles(live, fresh, "Auto-generated subtitles before export")
        _write_project_unlocked(live)
    return get_project(project_id)


def export_project(project_id: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Render the current timeline snapshot to an MP4 and add it to Versions and Media."""
    payload = payload or {}
    import video_media
    ensure_subtitles_for_export(project_id)
    with _lock_for("project:" + project_id):
        project_snapshot = copy.deepcopy(_read_project_unlocked(project_id))
    if not any((t.get("clips") or []) for t in (project_snapshot.get("timeline") or {}).get("tracks") or []):
        raise VideoStudioError("Add at least one clip or title before exporting.")
    temp_dir = _project_dir(project_id) / "exports"; temp_dir.mkdir(exist_ok=True)
    tmp_path = temp_dir / ("export-" + uuid.uuid4().hex[:10] + ".mp4")
    try:
        info = video_media.render_timeline(project_snapshot, _project_dir(project_id), tmp_path)
    except video_media.MediaError as exc:
        raise VideoStudioError(str(exc), kind="media")
    except Exception as exc:
        raise VideoStudioError("Export failed: %s" % str(exc)[:700], kind="media")
    if not tmp_path.is_file() or tmp_path.stat().st_size == 0:
        raise VideoStudioError("Export produced no file.", kind="media")
    name = _safe_name(payload.get("name"), "%s · export" % (project_snapshot.get("name") or "video"))
    version_label = _safe_name(payload.get("label"), "Exported MP4")
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        asset = _store_asset_path(
            project, tmp_path, kind="export", name=name + ".mp4", ext=".mp4", move=True, role="export",
            provenance={"source": "local-render", "format": copy.deepcopy(project.get("format")),
                        "timeline_version": project.get("timeline", {}).get("version"),
                        "render_seconds": info.get("render_seconds"), "width": info.get("width"),
                        "height": info.get("height"), "duration": info.get("duration")},
        )
        _create_version_in(project, version_label, "Rendered %s×%s MP4 locally · %.1fs" %
                           (asset.get("width"), asset.get("height"), float(asset.get("duration") or 0)), "export")
        _append_chat_in(project, "assistant", "MP4 已导出：%s（%s×%s，约 %.1f 秒）。导出文件也存入了 Media 和 Versions，可随时重新下载。"
                        % (name, asset.get("width"), asset.get("height"), float(asset.get("duration") or 0)),
                        {"kind": "export", "asset_id": asset["id"]})
        _write_project_unlocked(project)
        public = _public_project(project)
        export_asset = next((a for a in public.get("assets") or [] if a.get("id") == asset["id"]), None)
    return {"project": public, "export": export_asset}


def _subtitle_translate(project: dict[str, Any], sub: dict[str, Any]) -> dict[str, Any]:
    """Fill missing zh/en translations on subtitle cues, using the persisted translation cache."""
    import video_director
    import video_subtitles as vsub
    orig = vsub.original_language(project)
    target = "en" if orig == "zh" else "zh"
    cache = sub.setdefault("translation_cache", {})
    need: list[str] = []
    for cue in sub.get("cues") or []:
        source = (cue.get("texts") or {}).get(orig)
        other = (cue.get("texts") or {}).get(target)
        if not source or other:
            continue
        if cache.get(source):
            cue["texts"][target] = cache[source]
        elif source not in need:
            need.append(source)
    if need:
        try:
            translated = video_director.translate_subtitles(need, target=target)
            for source, value in zip(need, translated):
                if value:
                    cache[source[:1200]] = value[:1600]
            for cue in sub.get("cues") or []:
                source = (cue.get("texts") or {}).get(orig)
                if source and not (cue.get("texts") or {}).get(target) and cache.get(source):
                    cue["texts"][target] = cache[source]
            sub.pop("translation_error", None)
        except Exception as exc:
            sub["translation_error"] = str(getattr(exc, "message", None) or exc)[:500]
    return sub


def _save_subtitles(project: dict[str, Any], sub: dict[str, Any], label: str, *, version: bool = True) -> None:
    import video_subtitles as vsub
    sub["updated_at"] = _now()
    project["subtitles"] = vsub.get_subtitles({**project, "subtitles": sub})
    project["updated_at"] = _now()
    if version:
        _create_version_in(project, label, "Subtitles · %d cues · %s · %s" % (
            len(project["subtitles"].get("cues") or []), project["subtitles"].get("language"), project["subtitles"].get("source")), "edit")


def subtitles_action(project_id: str, action: str, payload: dict[str, Any] | None = None) -> dict[str, Any]:
    """Generate/edit subtitles. Script generation is free; ASR and translation are explicit actions."""
    payload = payload or {}
    import video_subtitles as vsub
    action = str(action or "").strip().lower()
    with _lock_for("project:" + project_id):
        project = _read_project_unlocked(project_id)
        sub = vsub.get_subtitles(project)
    if action == "generate":
        source = "asr" if str(payload.get("source") or "").lower() == "asr" else "script"
        language = vsub.normalize_language(payload.get("language") or sub.get("language"), project=project)
        try:
            if source == "asr":
                cues, meta = vsub.generate_asr_cues(project, _project_dir(project_id))
            else:
                cues, meta = vsub.generate_script_cues(project), {"source": "script", "asr_cost_usd": 0.0}
        except ValueError as exc:
            raise VideoStudioError(str(exc), kind="asr")
        sub["cues"] = cues
        sub["source"] = source
        sub["language"] = language
        sub["enabled"] = True
        sub["burn_in"] = True
        sub["asr_cost_usd"] = float(meta.get("asr_cost_usd") or 0)
        sub["auto_generated"] = source == "script"
        sub["auto_signature"] = _subtitle_auto_signature(project) if source == "script" else ""
        sub.pop("translation_error", None)
        orig = vsub.original_language(project)
        other = "en" if orig == "zh" else "zh"
        if language in (other, "bilingual"):
            sub = _subtitle_translate(project, sub)
        label = "Subtitles generated · %s" % ("audio transcription" if source == "asr" else "narration script")
        with _lock_for("project:" + project_id):
            live = _read_project_unlocked(project_id)
            _save_subtitles(live, sub, label)
            _write_project_unlocked(live)
        return get_project(project_id)
    if action in ("language", "style", "cues", "toggle"):
        language = vsub.normalize_language(payload.get("language") or sub.get("language"), project=project)
        if action == "language":
            sub["language"] = language
            orig = vsub.original_language(project)
            other = "en" if orig == "zh" else "zh"
            if language in (other, "bilingual") and sub.get("cues"):
                sub = _subtitle_translate(project, sub)
            label = "Subtitle language · %s" % language
        elif action == "style":
            sub["style"] = vsub.normalize_style(payload.get("style"))
            label = "Subtitle style updated"
        elif action == "toggle":
            if "enabled" in payload:
                sub["enabled"] = bool(payload.get("enabled"))
            if "burn_in" in payload:
                sub["burn_in"] = bool(payload.get("burn_in"))
            label = "Subtitle visibility updated"
        else:
            raw = {**sub, "cues": payload.get("cues") or []}
            checked = vsub.get_subtitles({**project, "subtitles": raw})
            if not checked.get("cues") and payload.get("cues"):
                raise VideoStudioError("Add at least one subtitle cue with text.")
            sub = {**sub, "cues": checked.get("cues") or []}
            sub["language"] = language
            sub["auto_generated"] = False
            sub["auto_signature"] = ""
            label = "Subtitle cues edited"
        with _lock_for("project:" + project_id):
            live = _read_project_unlocked(project_id)
            _save_subtitles(live, sub, label)
            _write_project_unlocked(live)
        return get_project(project_id)
    if action == "clear":
        sub["cues"] = []
        sub["enabled"] = False
        sub["auto_generated"] = False
        sub["auto_signature"] = ""
        with _lock_for("project:" + project_id):
            live = _read_project_unlocked(project_id)
            _save_subtitles(live, sub, "Subtitles cleared")
            _write_project_unlocked(live)
        return get_project(project_id)
    raise VideoStudioError("Unknown subtitle action.")


def _clean_format(fmt: dict[str, Any]) -> dict[str, Any]:
    try:
        width = int(fmt.get("width")); height = int(fmt.get("height")); fps = int(fmt.get("fps"))
    except Exception:
        raise VideoStudioError("Width, height and fps must be whole numbers.")
    if width < 256 or height < 256 or width > 7680 or height > 7680:
        raise VideoStudioError("Project dimensions must stay between 256 and 7680 pixels.")
    if width % 2 or height % 2:
        raise VideoStudioError("Width and height must be even numbers for H.264 MP4.")
    if fps < 1 or fps > 60:
        raise VideoStudioError("Frame rate must be between 1 and 60 fps.")
    return {"width": width, "height": height, "fps": fps}


def preview_format_change(project: dict[str, Any], fmt: dict[str, Any]) -> dict[str, Any]:
    new = _clean_format(fmt)
    old = project.get("format") or {}
    warnings: list[str] = []
    if new["width"] == old.get("width") and new["height"] == old.get("height") and new["fps"] == old.get("fps"):
        raise VideoStudioError("That is already the project's Format Lock.")
    old_pixels, new_pixels = int(old.get("width") or 0) * int(old.get("height") or 0), new["width"] * new["height"]
    if new_pixels < old_pixels:
        warnings.append("Canvas shrinks from %d×%d to %d×%d: all clips, images, titles and graphics will be re-rendered smaller; existing high-resolution takes stay stored." %
                        (old.get("width"), old.get("height"), new["width"], new["height"]))
    elif new_pixels > old_pixels:
        warnings.append("Canvas grows to %d×%d: lower-resolution clips will be upscaled and may look softer; vector titles stay crisp." %
                        (new["width"], new["height"]))
    if new["fps"] != int(old.get("fps") or 30):
        warnings.append("Frame rate changes from %s to %s fps: clip boundaries will snap to the new frame grid and motion cadence will change." %
                        (old.get("fps"), new["fps"]))
    assets = project.get("assets") or []
    low = []
    for a in assets:
        if a.get("kind") in ("video", "image") and a.get("width") and a.get("height"):
            if int(a["width"]) < new["width"] * 0.9 or int(a["height"]) < new["height"] * 0.9:
                low.append(a.get("name") or a.get("id"))
    if low:
        warnings.append("%d media asset(s) are below the new canvas size and may soften on export: %s" %
                        (len(low), ", ".join(str(x) for x in low[:5])))
    pending = [p for p in project.get("proposals") or [] if p.get("status") == "pending"]
    if pending:
        warnings.append("%d pending review card(s) were estimated for the old format and will be marked stale; create fresh cards after applying." % len(pending))
    clips = sum(len(t.get("clips") or []) for t in (project.get("timeline") or {}).get("tracks") or [])
    new_aspect = _aspect_from_format(new); old_aspect = _aspect_from_format(old or {})
    if new_aspect != old_aspect:
        warnings.append("Aspect ratio changes from %s to %s. Existing video clips keep their pixels and will be fitted or cropped at export; plan shots that requested the old ratio may need re-generation to fill the new frame." %
                        (old_aspect, new_aspect))
    return {"format": new, "old_format": {k: old.get(k) for k in ("width", "height", "fps")},
            "warnings": warnings, "affected_clips": clips, "affected_assets": len(low),
            "pending_proposals": len(pending)}


def set_project_format(project_id: str, fmt: dict[str, Any]) -> dict[str, Any]:
    def apply(project: dict[str, Any]) -> None:
        preview = preview_format_change(project, fmt)
        old = project.get("format") or {}
        project.setdefault("format", {}).update(preview["format"])
        for prop in project.get("proposals") or []:
            if prop.get("status") == "pending":
                prop["status"] = "stale"
                prop["result"] = {"message": "Project Format Lock changed. Create a fresh review card with the new canvas."}
        _create_version_in(project, "Changed format · %d×%d @ %sfps" %
                           (preview["format"]["width"], preview["format"]["height"], preview["format"]["fps"]),
                           "Format Lock changed from %s×%s @ %sfps" %
                           (old.get("width"), old.get("height"), old.get("fps")), "meta")
        _append_chat_in(project, "assistant",
                        "项目格式已改为 %d×%d · %d fps。已有素材保留，时间线在导出时会自动适配；后续清晰度提醒会按新画布计算。" %
                        (preview["format"]["width"], preview["format"]["height"], preview["format"]["fps"]),
                        {"kind": "format"})
    _mutate_project(project_id, apply)
    return get_project(project_id)
