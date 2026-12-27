# -*- coding: utf-8 -*-
"""Hanzi Video Production ships as an installer-seeded local skill, never as a built-in."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import builtin_skills

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / "local_skills" / "汉字视频制作"


def test_hanzi_bundle_is_a_complete_local_skill_package_and_not_builtin():
    assert SKILL.is_dir(), "the local skill package is missing"
    assert not (ROOT / "builtin_skill_bundles").exists(), "the legacy built-in bundle directory must stay removed"
    assert "汉字视频制作" not in builtin_skills.BUILTIN_SKILLS
    assert not hasattr(builtin_skills, "BUILTIN_SKILL_BUNDLES")
    assert len(builtin_skills.BUILTIN_SKILLS) == 20

    manifest = json.loads((SKILL / "manifest.json").read_text(encoding="utf-8-sig"))
    version = (SKILL / "VERSION").read_text(encoding="utf-8").strip()
    assert manifest["name"] == "汉字视频制作"
    assert version == manifest["version"] == "1.23.1"
    assert "本地技能" in manifest["description"]
    assert "内置同名项已停用" not in manifest["description"]

    files = manifest["files"]
    assert manifest["stats"]["files"] == len(files)
    assert manifest["stats"]["total_bytes"] == sum(item["bytes"] for item in files)
    tracked = {item["path"] for item in files}
    actual = {
        path.relative_to(SKILL).as_posix()
        for path in SKILL.rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    assert tracked == actual - {"manifest.json"}
    for item in files:
        data = (SKILL / item["path"]).read_bytes()
        assert len(data) == item["bytes"], item["path"]
        assert hashlib.sha256(data).hexdigest() == item["sha256"], item["path"]

    # The package must describe itself as a local skill and point S at load_skill's Path: field.
    for relative in ("SKILL.md", "README.md", "references/00-single-input-and-parallel.md"):
        text = (SKILL / relative).read_text(encoding="utf-8")
        assert "内置技能只读路径" not in text and "内置只读路径" not in text, relative
    skill_md = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    assert "本地技能（v1.23.1，非内置）" in skill_md
    assert "`Path:` 字段" in skill_md
    assert "本地技能目录路径（`Path:` 字段；生产过程中只读）" in skill_md
    assert (SKILL / "templates" / "full-180s" / "stage" / "index.html").is_file()
    assert (SKILL / "scripts" / "hanzi_project.py").is_file()


def test_installer_build_stages_local_skill_seed_and_not_builtin_bundle():
    build = (ROOT / "installer" / "build.ps1").read_text(encoding="utf-8")
    assert "local_skills" in build
    assert "Installer payload is missing required local skill file:" in build
    assert "$localSkillDirs = @(Get-ChildItem" in build
    assert "builtin_skill_bundles" not in build
    assert "$bundledSkillsDir" not in build
    assert "Filter '__pycache__'" in build


def test_installer_seeds_user_owned_local_skill_and_keeps_existing_copy():
    setup = (ROOT / "installer" / "src" / "Setup.cs").read_text(encoding="utf-8")
    for needle in (
        'case "skillsdir":',
        "public string SkillsDir;",
        'Path.Combine(_target, "local_skills")',
        'Path.Combine(profile, ".kungfu", "skills")',
        'Path.GetFullPath(_options.SkillsDir)',
        "Local skill already exists; keeping user copy: ",
        "Directory.Move(staging, destination)",
        "RemoveLegacyBuiltinSkills();",
        "SeedLocalSkills();",
        'Path.Combine(_target, "builtin_skill_bundles")',
        "/skillsdir=<folder>",
    ):
        assert needle in setup, needle
    # Seeding happens during install, after the app files and uninstaller registration.
    assert setup.index("SeedLocalSkills();") < setup.index("Installation complete.")
    # The uninstaller must not remove the user's global skills folder or local-skill seed.
    assert "SeedLocalSkills" not in setup[setup.index("internal sealed class UninstallEngine"):]


def test_installer_smoke_test_uses_isolated_skills_dir_and_checks_preservation():
    smoke = (ROOT / "installer" / "test_install.ps1").read_text(encoding="utf-8")
    for needle in (
        "[string]$SkillsDir",
        '"/skillsdir=$SkillsDir"',
        "kungfu-whale-smoke-skills-",
        "local_skills",
        "$localSkillName",
        "$seededSkill = Join-Path $SkillsDir $localSkillName",
        "legacy builtin_skill_bundles removed",
        "local skill seeded with SKILL.md",
        "uninstall kept the user-owned local skill",
        "if ($cleanupSkills)",
    ):
        assert needle in smoke, needle
