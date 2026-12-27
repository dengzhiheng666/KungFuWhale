#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Initialise and track one isolated Hanzi video project.

The single-input workflow maps one Chinese character to one folder:

    <workspace>/<汉字>/

Everything created for that character lives below this folder.  ``init`` is
idempotent: it creates the standard layout and the two research CSV headers
when missing, then preserves existing files and project state on every later
call.  It never creates a sibling project or writes outside ``<汉字>/``.

Usage (run from the KFW working folder, or pass --workspace):

    python -B hanzi_project.py init --char 医
    python -B hanzi_project.py stage --char 医 --set script
    python -B hanzi_project.py status --char 医

The command prints UTF-8 JSON.  Only the Python standard library is required.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import sys
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

SKILL_NAME = "汉字视频制作"
SKILL_VERSION = "1.5.0"
STATE_SCHEMA = 1

STAGES = ("research", "script", "voice", "visual", "assembly", "qa", "delivered")

# Every directory below is relative to the character folder.
PROJECT_DIRS = (
    "research/evidence-page",
    "research/evidence-page/assets",
    "research/stroke-study",
    "script",
    "audio/lines",
    "audio/music",
    "audio/sfx",
    "audio/mix",
    "video/stage",
    "video/frames",
    "video/reviewed",
    "opening",
    "build",
    "logs",
    "deliverables",
)

# Canonical hand-off files from 考据型资料页制作 → 汉字视频制作.
RESEARCH_FILES = (
    "research/evidence-page/index.html",
    "research/evidence-dossier.html",
    "research/fact-ledger.json",
    "research/claims.csv",
    "research/sources.csv",
    "research/character-dossier.md",
    "research/validation.md",
)

CSV_HEADERS = {
    "research/claims.csv": (
        "id,claim,type,evidence,source_id,confidence,on_screen,notes\n"
    ),
    "research/sources.csv": (
        "id,type,title,author_org,publisher_or_version,locator,url,"
        "date_accessed,excerpt,claims_supported\n"
    ),
}

# Unicode 15.1 Han ideograph blocks (base, extension A–I, compatibility).
_HANZI_RANGES = (
    (0x3400, 0x4DBF),
    (0x4E00, 0x9FFF),
    (0xF900, 0xFAFF),
    (0x20000, 0x2A6DF),
    (0x2A700, 0x2B73F),
    (0x2B740, 0x2B81F),
    (0x2B820, 0x2CEAF),
    (0x2CEB0, 0x2EBEF),
    (0x2EBF0, 0x2EE5F),
    (0x2F800, 0x2FA1F),
    (0x30000, 0x3134F),
    (0x31350, 0x323AF),
)


class ProjectError(ValueError):
    """A user-correctable validation or project-state error."""


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def is_single_hanzi(value) -> bool:
    """Return True only for exactly one Unicode Han ideograph code point."""
    text = str(value if value is not None else "").strip()
    if len(text) != 1:
        return False
    cp = ord(text)
    return any(start <= cp <= end for start, end in _HANZI_RANGES)


def _require_char(value) -> str:
    char = str(value if value is not None else "").strip()
    if not is_single_hanzi(char):
        raise ProjectError(
            "需要且只需要一个汉字（例如：医）。收到的是 %r；不要传词组、拼音或标点。"
            % char
        )
    return char


def _workspace(value=None) -> Path:
    root = Path(value or ".").expanduser().resolve()
    if not root.is_dir():
        raise ProjectError("工作文件夹不存在：" + str(root))
    return root


def _project_dir(workspace, char) -> Path:
    root = _workspace(workspace)
    char = _require_char(char)
    project = root / char
    if project.is_symlink():
        raise ProjectError("汉字目录不能是符号链接：" + str(project))
    if project.exists() and not project.is_dir():
        raise ProjectError("同名文件已存在，无法创建汉字目录：" + str(project))
    try:
        project.resolve().relative_to(root)
    except ValueError as exc:  # defensive: a single Hanzi cannot contain separators
        raise ProjectError("汉字目录必须位于工作文件夹内：" + str(project)) from exc
    return project


def _load_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ProjectError("项目状态损坏或无法读取：%s (%s)" % (path, exc)) from exc


def _write_json_atomic(path: Path, data) -> None:
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    try:
        tmp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        os.replace(tmp, path)
    finally:
        try:
            tmp.unlink()
        except FileNotFoundError:
            pass


_THREAD_LOCKS: dict[str, threading.Lock] = {}
_THREAD_LOCKS_GUARD = threading.Lock()


@contextlib.contextmanager
def _state_lock(state_dir: Path):
    """Short cross-process lock for state reads/writes on Windows and POSIX."""
    # Also serialise threads in one process (KFW can serve several sessions at once).
    key = str(state_dir.resolve())
    with _THREAD_LOCKS_GUARD:
        thread_lock = _THREAD_LOCKS.setdefault(key, threading.Lock())
    thread_lock.acquire()
    lock_path = state_dir / "project.lock"
    fh = None
    try:
        fh = open(lock_path, "a+b")
        if os.name == "nt":
            import msvcrt

            fh.seek(0, os.SEEK_END)
            if fh.tell() == 0:
                fh.write(b" ")
                fh.flush()
            fh.seek(0)
            msvcrt.locking(fh.fileno(), msvcrt.LK_LOCK, 1)
            try:
                yield
            finally:
                fh.seek(0)
                msvcrt.locking(fh.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl

            fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
            try:
                yield
            finally:
                fcntl.flock(fh.fileno(), fcntl.LOCK_UN)
    finally:
        if fh is not None:
            fh.close()
        thread_lock.release()


def _state_path(project: Path) -> Path:
    return project / ".hanzi" / "project.json"


def _new_state(root: Path, project: Path, char: str, now: str) -> dict:
    return {
        "schema": STATE_SCHEMA,
        "skill": SKILL_NAME,
        "skill_version": SKILL_VERSION,
        "char": char,
        "codepoint": "U+%04X" % ord(char),
        "workspace": str(root),
        "project_root": str(project),
        "run_id": "hanzi-" + uuid.uuid4().hex,
        "stage": "research",
        "status": "active",
        "created_at": now,
        "updated_at": now,
        "stage_history": [{"stage": "research", "at": now}],
        "research": {
            "skill": "考据型资料页制作",
            "page_source": "research/evidence-page/index.html",
            "assets_dir": "research/evidence-page/assets",
            "single_file": "research/evidence-dossier.html",
            "fact_ledger": "research/fact-ledger.json",
            "claims": "research/claims.csv",
            "sources": "research/sources.csv",
            "dossier": "research/character-dossier.md",
            "validation": "research/validation.md",
        },
        "defaults": {
            "duration_seconds": 180,
            "resolution": "1920x1080",
            "fps": 30,
            "style": "神秘 · 有趣 · 严谨",
            "narrator": {"provider": "deepseek", "voice_id": "stella"},
            "minimax_opening": False,
        },
    }


def init_project(workspace=".", char=None) -> dict:
    """Create or reopen ``<workspace>/<char>/`` without overwriting user files."""
    root = _workspace(workspace)
    char = _require_char(char)
    project = _project_dir(root, char)
    state_dir = project / ".hanzi"
    state_dir.mkdir(parents=True, exist_ok=True)
    with _state_lock(state_dir):
        for rel in PROJECT_DIRS:
            (project / rel).mkdir(parents=True, exist_ok=True)
        for rel, header in CSV_HEADERS.items():
            target = project / rel
            if not target.exists():
                target.write_text(header, encoding="utf-8", newline="")
        state_path = _state_path(project)
        now = _now_iso()
        created = not state_path.exists()
        if created:
            state = _new_state(root, project, char, now)
        else:
            state = _load_json(state_path)
            if not isinstance(state, dict) or state.get("char") != char:
                raise ProjectError(
                    "已有项目状态与汉字不符，拒绝覆盖：%s" % state_path
                )
            state["skill_version"] = SKILL_VERSION
            state["updated_at"] = now
            state.setdefault("stage", "research")
            state.setdefault("status", "delivered" if state["stage"] == "delivered" else "active")
            state.setdefault("stage_history", [])
        _write_json_atomic(state_path, state)
    return {
        "ok": True,
        "created": created,
        "reopened": not created,
        "char": char,
        "project_root": str(project),
        "state_file": str(state_path),
        "stage": state["stage"],
        "status": state["status"],
        "run_id": state["run_id"],
        "next": "加载内置技能「考据型资料页制作」，仅在 project_root/research/ 内完成考据与资料页。",
    }


def set_stage(workspace=".", char=None, stage=None, note="") -> dict:
    """Record the current automatic workflow stage in ``.hanzi/project.json``."""
    root = _workspace(workspace)
    char = _require_char(char)
    stage = str(stage or "").strip()
    if stage not in STAGES:
        raise ProjectError("未知阶段 %r；可选：%s" % (stage, ", ".join(STAGES)))
    project = _project_dir(root, char)
    state_path = _state_path(project)
    if not state_path.is_file():
        raise ProjectError("项目尚未初始化，请先运行 init --char %s" % char)
    with _state_lock(project / ".hanzi"):
        state = _load_json(state_path)
        if not isinstance(state, dict) or state.get("char") != char:
            raise ProjectError("项目状态与汉字不符：" + state_path)
        now = _now_iso()
        state["stage"] = stage
        state["status"] = "delivered" if stage == "delivered" else "active"
        state["updated_at"] = now
        history = state.setdefault("stage_history", [])
        entry = {"stage": stage, "at": now}
        if str(note or "").strip():
            entry["note"] = str(note).strip()
        history.append(entry)
        _write_json_atomic(state_path, state)
    return {
        "ok": True,
        "char": char,
        "stage": stage,
        "status": state["status"],
        "project_root": str(project),
        "state_file": str(state_path),
    }


def project_status(workspace=".", char=None) -> dict:
    """Return state plus a read-only checklist of the research hand-off files."""
    root = _workspace(workspace)
    char = _require_char(char)
    project = _project_dir(root, char)
    state_path = _state_path(project)
    if not state_path.is_file():
        raise ProjectError("项目尚未初始化：" + str(state_path))
    state = _load_json(state_path)
    if not isinstance(state, dict) or state.get("char") != char:
        raise ProjectError("项目状态与汉字不符：" + state_path)
    missing_research = [rel for rel in RESEARCH_FILES if not (project / rel).is_file()]
    return {
        "ok": True,
        "char": char,
        "project_root": str(project),
        "stage": state.get("stage"),
        "status": state.get("status"),
        "run_id": state.get("run_id"),
        "research_missing": missing_research,
        "deliverables": sorted(
            p.name for p in (project / "deliverables").glob("*") if p.is_file()
        ),
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="为单个汉字初始化与追踪独立的视频项目文件夹。"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    init = sub.add_parser("init", help="创建或复用 <工作目录>/<汉字>/，不覆盖已有文件")
    init.add_argument("--char", required=True, help="恰好一个汉字，例如：医")
    init.add_argument("--workspace", default=".", help="工作目录（默认当前目录）")

    stage = sub.add_parser("stage", help="更新 .hanzi/project.json 中的当前阶段")
    stage.add_argument("--char", required=True)
    stage.add_argument("--workspace", default=".")
    stage.add_argument("--set", dest="stage", required=True, choices=STAGES)
    stage.add_argument("--note", default="")

    status = sub.add_parser("status", help="查看项目状态与考据交接文件清单")
    status.add_argument("--char", required=True)
    status.add_argument("--workspace", default=".")
    return parser


def main(argv=None) -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    args = _build_parser().parse_args(argv)
    try:
        if args.command == "init":
            result = init_project(args.workspace, args.char)
        elif args.command == "stage":
            result = set_stage(args.workspace, args.char, args.stage, args.note)
        else:
            result = project_status(args.workspace, args.char)
    except ProjectError as exc:
        print(json.dumps({"ok": False, "error": str(exc)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
