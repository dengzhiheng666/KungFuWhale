# -*- coding: utf-8 -*-
"""Turn-8: user-chosen project folders, safe migration and lifecycle coverage."""
from __future__ import annotations

from io import BytesIO
from pathlib import Path

import pytest

import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "appdata"))


def _jpg() -> bytes:
    from PIL import Image
    buf = BytesIO(); Image.new("RGB", (160, 90), (96, 140, 172)).save(buf, format="JPEG"); return buf.getvalue()


def _empty(tmp_path: Path, name: str) -> Path:
    p = tmp_path / name; p.mkdir(); return p


def test_new_project_can_use_custom_empty_folder_and_list_it(tmp_path):
    root = _empty(tmp_path, "my video project")
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh", folder=str(root))
    pid = p["id"]
    assert p["folder"]["custom"] is True and Path(p["folder"]["path"]) == root.resolve()
    assert (root / "project.json").is_file() and (root / "assets").is_dir() and (root / "exports").is_dir()
    assert not (tmp_path / "appdata" / "projects" / pid).exists()
    up = vs.add_uploaded_asset(pid, kind="image", name="hero.jpg", data=_jpg(), mime="image/jpeg")
    assert vs.resolve_asset_path(pid, up["asset"]["id"]).is_relative_to(root.resolve())
    assert pid in [x["id"] for x in vs.list_projects()]
    assert next(x for x in vs.list_projects() if x["id"] == pid)["folder"]["custom"] is True
    # New projects with a non-empty folder are rejected without touching its files.
    bad = _empty(tmp_path, "occupied"); (bad / "notes.txt").write_text("keep me", encoding="utf-8")
    with pytest.raises(vs.VideoStudioError) as err:
        vs.create_project(template_id="builtin-edu-chinese", folder=str(bad))
    assert err.value.kind == "conflict" and (bad / "notes.txt").read_text(encoding="utf-8") == "keep me"
    # App data directory and its descendants are not valid project roots.
    with pytest.raises(vs.VideoStudioError): vs.create_project(template_id="builtin-edu-chinese", folder=str(tmp_path / "appdata"))


def test_move_project_migrates_everything_and_blocks_unsafe_targets(tmp_path):
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh"); pid = p["id"]
    up = vs.add_uploaded_asset(pid, kind="image", name="hero.jpg", data=_jpg(), mime="image/jpeg"); aid = up["asset"]["id"]
    p = vs.edit_project(pid, [{"op": "add_title", "start": 0, "duration": 1.0, "text": "migration check"}], label="title before move")
    before_versions = len(p["versions"]); old_dir = vs._project_dir(pid); old_bytes = vs.resolve_asset_path(pid, aid).read_bytes()
    target = _empty(tmp_path, "chosen project root")
    moved = vs.move_project_folder(pid, str(target)); pid = moved["id"]
    assert moved["folder"]["custom"] is True and Path(moved["folder"]["path"]) == target.resolve()
    assert (target / "project.json").is_file() and not old_dir.exists()
    assert vs.resolve_asset_path(pid, aid).is_relative_to(target.resolve()) and vs.resolve_asset_path(pid, aid).read_bytes() == old_bytes
    assert len(moved["versions"]) == before_versions + 1 and moved["versions"][-1]["label"] == "Moved project folder"
    assert any(c.get("text") == "migration check" for t in moved["timeline"]["tracks"] for c in t.get("clips") or [])
    # Selecting the current project folder is a harmless no-op.
    assert Path(vs.move_project_folder(pid, str(target))["folder"]["path"]) == target.resolve()
    # Non-empty target is rejected and project stays in place.
    bad = _empty(tmp_path, "occupied target"); (bad / "other.txt").write_text("do not touch", encoding="utf-8")
    with pytest.raises(vs.VideoStudioError) as err: vs.move_project_folder(pid, str(bad))
    assert err.value.kind == "conflict" and (target / "project.json").is_file() and (bad / "other.txt").read_text(encoding="utf-8") == "do not touch"
    # Folder inside the current project is rejected (cannot move into itself).
    inside = target / "nested"; inside.mkdir()
    with pytest.raises(vs.VideoStudioError): vs.move_project_folder(pid, str(inside))
    inside.rmdir()
    # A queued/running job blocks migration.
    def add_job(pr): pr.setdefault("jobs", []).append({"id": "job_block", "status": "running", "kind": "video"})
    vs._mutate_project(pid, add_job)
    second = _empty(tmp_path, "second destination")
    with pytest.raises(vs.VideoStudioError) as err2: vs.move_project_folder(pid, str(second))
    assert "jobs" in err2.value.message.lower() and (target / "project.json").is_file() and not second.exists() or (second.exists() and not any(second.iterdir()))
    # Second move after the job ends moves the complete root again.
    def clear_job(pr): pr["jobs"] = [j for j in pr.get("jobs") or [] if j.get("id") != "job_block"]
    vs._mutate_project(pid, clear_job)
    if second.exists(): second.rmdir()
    second.mkdir()
    moved2 = vs.move_project_folder(pid, str(second))
    assert Path(moved2["folder"]["path"]) == second.resolve() and not target.exists()
    assert vs.resolve_asset_path(pid, aid).is_file()
    # Move back to the app library removes the custom mapping.
    back = vs.move_project_folder(pid, use_default=True)
    assert back["folder"]["custom"] is False and Path(back["folder"]["path"]) == (tmp_path / "appdata" / "projects" / pid).resolve()
    assert pid not in vs._read_project_folders()


def test_custom_folder_trash_restore_and_fallback_when_original_is_occupied(tmp_path):
    root = _empty(tmp_path, "trash custom root")
    p = vs.create_project(template_id="builtin-edu-chinese", region="cn", lang="zh", folder=str(root)); pid = p["id"]
    up = vs.add_uploaded_asset(pid, kind="image", name="hero.jpg", data=_jpg(), mime="image/jpeg"); aid = up["asset"]["id"]
    t = vs.trash_project(pid)
    assert t.get("was_custom") is True and Path(t.get("original_dir")) == root.resolve()
    assert not root.exists() and pid not in vs._read_project_folders()
    assert any(x["trash_id"] == t["trash_id"] for x in vs.list_trash())
    restored = vs.restore_trash_entry(t["trash_id"])
    assert Path(restored["folder"]["path"]) == root.resolve() and restored["folder"]["custom"] is True
    assert vs.resolve_asset_path(pid, aid).is_file() and (root / "project.json").is_file()
    # If the original folder is now occupied by unrelated files, restore falls back safely to the default library.
    t2 = vs.trash_project(pid); root.mkdir(); (root / "stranger.txt").write_text("mine", encoding="utf-8")
    restored2 = vs.restore_trash_entry(t2["trash_id"])
    assert restored2["folder"]["custom"] is False
    assert Path(restored2["folder"]["path"]) == (tmp_path / "appdata" / "projects" / pid).resolve()
    assert vs.resolve_asset_path(pid, aid).is_file()
    assert (root / "stranger.txt").read_text(encoding="utf-8") == "mine"
