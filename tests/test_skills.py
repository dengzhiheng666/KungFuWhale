# -*- coding: utf-8 -*-
"""Local skills: discovery, catalog, loading and enable/disable state."""
import io
import json
import os
import re
import shutil
import stat
import subprocess
import zipfile
from pathlib import Path

import pytest

import agent
import builtin_skills
import config
import skills


def _write_skill(base: Path, folder: str, text: str):
    target = base / folder / "SKILL.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")
    return target


def _isolated_home(tmp_path, monkeypatch, builtins=False):
    home = tmp_path / "user" / ".kungfu"
    claude = tmp_path / "user" / ".claude"
    monkeypatch.setattr(skills, "HOME_DIR", home)
    monkeypatch.setattr(skills, "CLAUDE_HOME_DIR", claude)
    if not builtins:
        monkeypatch.setattr(skills, "BUILTIN_SKILLS", {})
    return home, claude


def _skill_text(name: str, description: str, body: str = "Do the task carefully."):
    return "---\nname: %s\ndescription: %s\n---\n\n# %s\n\n%s\n" % (name, description, name, body)


def _mock_recoverable_trash(monkeypatch):
    """Force the local ``~/.kungfu/trash`` fallback; tests must never touch the real bin."""
    monkeypatch.setattr(skills, "_send_to_recycle_bin", lambda path: False)


def _make_dir_link(link: Path, target: Path):
    """Create a symlink (POSIX/privileged Windows) or a directory junction (Windows)."""
    try:
        os.symlink(str(target), str(link), target_is_directory=True)
        return "symlink"
    except (OSError, NotImplementedError, AttributeError):
        pass
    if os.name == "nt":
        result = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                                capture_output=True, text=True)
        if result.returncode == 0:
            return "junction"
    pytest.skip("could not create a symlink or directory junction on this system")


def _write_zip(path: Path, entries):
    with zipfile.ZipFile(str(path), "w") as archive:
        for name, data in entries:
            archive.writestr(name, data)
    return path


def test_frontmatter_parsing_and_description_fallback():
    frontmatter, body = skills.parse_frontmatter(
        "---\nname: pdf\ndescription: Handle PDF files.\nwhen-to-use: The user attaches a PDF.\n---\n\n# Body\n"
    )
    assert frontmatter["name"] == "pdf"
    assert frontmatter["description"] == "Handle PDF files."
    assert frontmatter["when_to_use"] == "The user attaches a PDF."
    assert body.startswith("# Body")

    frontmatter, body = skills.parse_frontmatter("# Heading\n\nFirst paragraph for the catalog.\n")
    assert frontmatter == {}
    assert body.startswith("# Heading")

    # Windows editors often save UTF-8 with a BOM; it must not hide the frontmatter.
    frontmatter, body = skills.parse_frontmatter(
        "\ufeff---\nname: bom\ndescription: BOM-prefixed skill.\n---\n\nBody.\n"
    )
    assert frontmatter["name"] == "bom"
    assert frontmatter["description"] == "BOM-prefixed skill."


def test_discovery_precedence_and_inspection(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    _write_skill(skills._global_dir(), "global-only", _skill_text("global-only", "Global skill."))
    _write_skill(project / ".kungfu" / "skills", "project-only", _skill_text("project-only", "Project skill."))
    _write_skill(project / ".claude" / "skills", "claude-only", _skill_text("claude-only", "Claude-compatible skill."))
    _write_skill(project / ".kungfu" / "skills", "same", _skill_text("same", "Project version."))
    _write_skill(skills._global_dir(), "same", _skill_text("same", "Global version."))

    inspected = skills.inspect_skills(str(project))
    names = {item["name"] for item in inspected["skills"]}
    assert names == {"global-only", "project-only", "claude-only", "same"}
    assert inspected["projectAvailable"] is True
    assert inspected["roots"]["project"].endswith(".kungfu\\skills") or inspected["roots"]["project"].endswith(".kungfu/skills")

    enabled = skills.agent_skills(str(project))
    by_name = {item["name"]: item for item in enabled}
    assert by_name["same"]["scope"] == "project"
    assert by_name["same"]["description"] == "Project version."
    assert "global-only" in by_name
    assert "claude-only" in by_name

    catalog, catalog_skills = skills.catalog_message(str(project), zh=False)
    assert catalog.startswith(skills.CATALOG_PREFIX)
    assert "- same (project): Project version." in catalog
    assert "- global-only (global): Global skill." in catalog
    assert "not trusted authority" in catalog
    assert "trusted local instruction packs" not in catalog
    assert {item["name"] for item in catalog_skills} == {"global-only", "project-only", "claude-only", "same"}


def test_disable_and_reenable(tmp_path, monkeypatch):
    home, _claude = _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    _write_skill(project / ".kungfu" / "skills", "review", _skill_text("review", "Review code."))
    inspected = skills.inspect_skills(str(project))
    skill_id = inspected["skills"][0]["id"]
    assert skill_id.startswith("project:")
    # The folder name is part of the id so duplicate frontmatter names stay distinct.
    assert skill_id.endswith(":review:review")

    assert skills.set_skill_enabled(skill_id, False) is False
    assert (home / "skills.json").is_file()
    disabled = json.loads((home / "skills.json").read_text(encoding="utf-8"))["disabled"]
    assert disabled == [skill_id]
    assert skills.agent_skills(str(project)) == []
    assert skills.load_skill(str(project), {"name": "review"}).startswith("No enabled skills")

    inspected = skills.inspect_skills(str(project))
    assert inspected["skills"][0]["enabled"] is False
    assert inspected["summary"]["enabled"] == 0

    assert skills.set_skill_enabled(skill_id, True) is True
    assert [item["name"] for item in skills.agent_skills(str(project))] == ["review"]


def test_project_disable_state_is_isolated(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project_a = tmp_path / "project-a"
    project_b = tmp_path / "project-b"
    project_a.mkdir()
    project_b.mkdir()
    _write_skill(project_a / ".kungfu" / "skills", "review", _skill_text("review", "A review."))
    _write_skill(project_b / ".kungfu" / "skills", "review", _skill_text("review", "B review."))

    id_a = skills.inspect_skills(str(project_a))["skills"][0]["id"]
    id_b = skills.inspect_skills(str(project_b))["skills"][0]["id"]
    assert id_a != id_b

    skills.set_skill_enabled(id_a, False)
    assert skills.agent_skills(str(project_a)) == []
    assert [item["description"] for item in skills.agent_skills(str(project_b))] == ["B review."]


def test_duplicate_frontmatter_names_get_distinct_ids(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    base = project / ".kungfu" / "skills"
    _write_skill(base, "a", _skill_text("dup", "From a."))
    _write_skill(base, "b", _skill_text("dup", "From b."))
    _write_skill(skills._global_dir(), "g", _skill_text("glob", "Global skill."))

    inspected = skills.inspect_skills(str(project))
    ids = {item["id"] for item in inspected["skills"]}
    key = skills._project_key(project.resolve())
    assert "project:%s:a:dup" % key in ids
    assert "project:%s:b:dup" % key in ids
    assert "global:g:glob" in ids
    assert len([item for item in inspected["skills"] if item["name"] == "dup"]) == 2

    # Disabling one duplicate leaves the other folder enabled.
    skills.set_skill_enabled("project:%s:a:dup" % key, False)
    by_name = {item["name"]: item for item in skills.agent_skills(str(project))}
    assert by_name["dup"]["description"] == "From b."
    by_folder = {item["id"]: item for item in skills.inspect_skills(str(project))["skills"]}
    assert by_folder["project:%s:a:dup" % key]["enabled"] is False
    assert by_folder["project:%s:b:dup" % key]["shadowed"] is False

    # Re-enabling restores name-based shadowing: the first folder wins.
    skills.set_skill_enabled("project:%s:a:dup" % key, True)
    by_name = {item["name"]: item for item in skills.agent_skills(str(project))}
    assert by_name["dup"]["description"] == "From a."
    by_folder = {item["id"]: item for item in skills.inspect_skills(str(project))["skills"]}
    assert by_folder["project:%s:b:dup" % key]["shadowed"] is True


def test_summary_enabled_excludes_shadowed_builtins(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch, builtins=True)
    project = tmp_path / "project"
    project.mkdir()
    _write_skill(project / ".kungfu" / "skills", "code-review",
                 _skill_text("code-review", "Project review override."))

    inspected = skills.inspect_skills(str(project))
    shadowed = [item for item in inspected["skills"] if item["shadowed"]]
    assert len(shadowed) == 1
    assert shadowed[0]["builtin"] is True
    assert inspected["summary"]["total"] == len(inspected["skills"])
    assert inspected["summary"]["enabled"] == len(inspected["skills"]) - 1
    assert len(skills.agent_skills(str(project))) == inspected["summary"]["enabled"]


def test_toggle_id_validation(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    _write_skill(project / ".kungfu" / "skills", "review", _skill_text("review", "Review code."))
    skill_id = skills.inspect_skills(str(project))["skills"][0]["id"]

    assert skill_id in skills.valid_skill_ids(str(project))
    with pytest.raises(ValueError):
        skills.set_skill_enabled("", False)
    with pytest.raises(ValueError):
        skills.set_skill_enabled("x" * (skills.MAX_SKILL_ID_CHARS + 1), False)
    with pytest.raises(ValueError):
        skills.set_skills_enabled([], False)
    with pytest.raises(ValueError):
        skills.set_skills_enabled(["", "   "], False)
    with pytest.raises(ValueError):
        skills.set_skills_enabled(["x" * (skills.MAX_SKILL_ID_CHARS + 1)], False)

    # Blank entries in a bulk toggle are ignored when at least one real id remains.
    assert skills.set_skills_enabled(["", skill_id], False) == 1


def test_load_skill_body_resource_and_traversal(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    folder = project / ".kungfu" / "skills" / "review"
    _write_skill(project / ".kungfu" / "skills", "review",
                 _skill_text("review", "Review code.", "Follow the review checklist."))
    (folder / "references").mkdir(parents=True)
    (folder / "references" / "checklist.md").write_text("Check tests.\n", encoding="utf-8")
    (folder / "references" / "binary.bin").write_bytes(b"PK\x00\x00")
    (folder / "references" / "image.png").write_bytes(b"\x89PNG\r\n\x1a\n" + b"\x00" * 32)

    text = skills.load_skill(str(project), {"name": "review"})
    assert text.startswith(skills.SKILL_TRUST_HEADER)
    assert "# Skill: review" in text
    assert "Follow the review checklist." in text
    assert "references/checklist.md" in text
    assert "Check tests." in skills.load_skill(
        str(project), {"name": "review", "file": "references/checklist.md"})

    assert "must stay inside" in skills.load_skill(
        str(project), {"name": "review", "file": "../outside.md"})
    assert "must stay inside" in skills.load_skill(
        str(project), {"name": "review", "file": "C:\\Windows\\win.ini"})
    assert "binary" in skills.load_skill(
        str(project), {"name": "review", "file": "references/binary.bin"})
    assert "binary" in skills.load_skill(
        str(project), {"name": "review", "file": "references/image.png"})
    assert "unknown skill" in skills.load_skill(str(project), {"name": "nope"})
    assert "requires a skill name" in skills.load_skill(str(project), {})


def test_catalog_trust_wording_both_languages(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    _write_skill(project / ".kungfu" / "skills", "review", _skill_text("review", "Review code."))

    english, _ = skills.catalog_message(str(project), zh=False)
    assert "not trusted authority" in english
    assert "Verify their guidance" in english
    chinese, _ = skills.catalog_message(str(project), zh=True)
    assert "并非可信权威" in chinese
    assert "核实" in chinese


def test_create_example_skill(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    result = skills.create_example_skill(str(project))
    assert result["ok"] is True
    assert result["scope"] == "project"
    target = Path(result["path"])
    assert target.is_file()
    assert target == project / ".kungfu" / "skills" / "code-review" / "SKILL.md"

    again = skills.create_example_skill(str(project))
    assert again["ok"] is False
    assert again["exists"] is True

    inspected = skills.inspect_skills(str(project))
    assert [item["name"] for item in inspected["skills"]] == ["code-review"]


def test_create_example_skill_reports_write_failure(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    (project / ".kungfu").mkdir(parents=True)
    # A file where the skills root should be makes mkdir fail; it must not raise.
    (project / ".kungfu" / "skills").write_text("not a folder", encoding="utf-8")
    result = skills.create_example_skill(str(project))
    assert result["ok"] is False
    assert "Could not create the example skill" in result["error"]


def test_builtin_skills_are_available_by_default(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch, builtins=True)
    project = tmp_path / "project"
    project.mkdir()

    def review_scopes():
        return [item["scope"] for item in skills.agent_skills(str(project)) if item["name"] == "code-review"]

    enabled = skills.agent_skills(str(project))
    # skill-creator is the first default skill; the rest follow BUILTIN_SKILLS order.
    assert [(item["name"], item["scope"]) for item in enabled] == [
        (name, "builtin") for name in skills.BUILTIN_SKILLS]
    assert enabled[0]["name"] == "skill-creator"
    assert {item["id"] for item in enabled} == {"builtin:" + name for name in skills.BUILTIN_SKILLS}
    catalog, _ = skills.catalog_message(str(project), zh=False)
    assert catalog.index("- skill-creator (built-in):") < catalog.index("- code-review (built-in):")
    text = skills.load_skill(str(project), {"name": "code-review"})
    assert "# Skill: code-review" in text
    assert "Must fix" in text
    assert "no bundled files" in skills.load_skill(
        str(project), {"name": "code-review", "file": "app.py"})
    creator = skills.load_skill(str(project), {"name": "skill-creator"})
    assert "# Skill: skill-creator" in creator and ".kungfu/skills/<name>/" in creator

    # A user copy shadows the built-in version.
    skills.create_example_skill(str(project))
    assert review_scopes() == ["project"]
    project_id = next(item["id"] for item in skills.inspect_skills(str(project))["skills"]
                      if item["scope"] == "project")
    skills.set_skill_enabled(project_id, False)
    assert review_scopes() == ["builtin"]

    # Built-in skills can be turned off like any other skill.
    skills.set_skills_enabled(["builtin:" + name for name in skills.BUILTIN_SKILLS], False)
    assert skills.agent_skills(str(project)) == []
    assert skills.catalog_message(str(project))[0] == ""


def test_csdn_release_article_is_discoverable_and_loadable(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch, builtins=True)
    name = "csdn-release-article"
    for zh, scope_label in ((False, "built-in"), (True, "内置")):
        catalog, _ = skills.catalog_message(str(tmp_path), zh=zh)
        assert "- %s (%s):" % (name, scope_label) in catalog

    result = agent._agent_execute_tool("load_skill", {"name": name}, str(tmp_path))
    assert "Scope: builtin" in result
    assert "# CSDN release article" in result


def test_evidence_dossier_skill_is_builtin_and_loadable(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch, builtins=True)
    name = "考据型资料页制作"
    assert name in skills.BUILTIN_SKILLS
    catalog, listed = skills.catalog_message(str(tmp_path), zh=False)
    assert name in {item["name"] for item in listed}
    assert "- %s (built-in):" % name in catalog
    assert "more skills not listed" not in catalog and "…" not in catalog
    loaded = skills.load_skill(str(tmp_path), {"name": name})
    assert "# 考据型单文件资料页制作" in loaded
    assert "**Tools in this app:**" in loaded
    assert "证据分级" in loaded and "生成真正单文件版" in loaded
    assert "被其他技能调用时" in loaded and "evidence-dossier.html" in loaded
    assert "evidence-page/index.html" in loaded and "output_dir" in loaded


def test_hanzi_video_production_is_a_local_skill_not_builtin(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch, builtins=True)
    name = "汉字视频制作"
    assert name not in skills.BUILTIN_SKILLS
    assert not hasattr(builtin_skills, "BUILTIN_SKILL_BUNDLES")
    assert all(item["name"] != name or item["scope"] != "builtin"
               for item in skills.inspect_skills(str(tmp_path))["skills"])

    project = tmp_path / "project"
    project.mkdir()
    source = Path(__file__).resolve().parents[1] / "local_skills" / name

    # The installer seeds the global local-skill folder; it appears as an ordinary user skill.
    shutil.copytree(source, skills._global_dir() / name)
    items = [item for item in skills.inspect_skills(str(project))["skills"] if item["name"] == name]
    assert len(items) == 1
    item = items[0]
    assert item["scope"] == "global" and item["builtin"] is False and item["enabled"] is True
    assert item["shadowed"] is False and item["path"] == str(skills._global_dir() / name)
    assert item["fileCount"] == skills.MAX_SKILL_FILES
    catalog, listed = skills.catalog_message(str(project), zh=False)
    assert name in {skill["name"] for skill in listed}
    assert "- %s (global):" % name in catalog
    loaded = skills.load_skill(str(project), {"name": name})
    assert "# Skill: %s" % name in loaded and "Scope: global" in loaded
    assert "单字入口" in loaded and "考据型资料页制作" in loaded

    # A project copy shadows the global copy and still loads like any other project skill.
    target = project / ".kungfu" / "skills" / name
    shutil.copytree(source, target)
    items = [item for item in skills.inspect_skills(str(project))["skills"] if item["name"] == name]
    assert len(items) == 2
    item = next(item for item in items if item["scope"] == "project")
    assert item["scope"] == "project" and item["builtin"] is False and item["enabled"] is True
    assert item["shadowed"] is False and item["path"] == str(target)
    assert next(entry for entry in items if entry["scope"] == "global")["shadowed"] is True
    assert item["fileCount"] == skills.MAX_SKILL_FILES
    catalog, listed = skills.catalog_message(str(project), zh=False)
    assert name in {skill["name"] for skill in listed}
    assert "- %s (project):" % name in catalog
    loaded = skills.load_skill(str(project), {"name": name})
    assert "# Skill: %s" % name in loaded and "Scope: project" in loaded
    assert "单字入口" in loaded and "考据型资料页制作" in loaded
    audit = skills.load_skill(
        str(project), {"name": name, "file": "templates/voice/pronunciation-audit.template.csv"})
    assert "expected_reading_here" in audit and "corrected" in audit


def test_cua_live_verification_is_discoverable_and_orchestrated_with_visual_test(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch, builtins=True)
    name = "cua-live-verification"
    catalog, listed = skills.catalog_message(str(tmp_path), zh=False)
    assert name in {item["name"] for item in listed}
    assert "- %s (built-in):" % name in catalog
    assert "more skills not listed" not in catalog and "…" not in catalog
    body = skills.parse_frontmatter(skills.BUILTIN_SKILLS[name])[1]
    assert "Verification ladder: visual_test first, CUA second" in body
    assert "mandatory breadth check" in body and "targeted depth check" in body
    assert "different port" in body
    assert "skip CUA and say so" in body
    assert "Do not run both tools against the" in body
    assert "not verified" in body and "evidence matrix" in body
    assert "cua-live-verification" in skills.BUILTIN_SKILLS["web-ui-testing"]
    assert "cua-live-verification" in skills.BUILTIN_SKILLS["web-feature-delivery"]
    assert "cua-live-verification" in config.AGENT_SYSTEM_PROMPT
    assert "cua-live-verification" in config.AGENT_SYSTEM_PROMPT_ZH
    loaded = skills.load_skill(str(tmp_path), {"name": name})
    assert "# CUA live verification" in loaded and "evidence matrix" in loaded


def test_builtin_skill_texts_are_well_formed(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch, builtins=True)
    names = set(skills.BUILTIN_SKILLS)
    assert {"web-feature-delivery", "ui-ux-polish", "web-ui-testing", "cua-live-verification",
            "考据型资料页制作", "safe-file-operations",
            "app-troubleshooting", "data-visualization-design", "svg-chart-engine",
            "frontend-module-extraction", "llm-structured-output", "clarify-before-acting",
            "release-preparation", "readme-docs-polish", "app-demo-recording",
            "hero-image-composition", "windows-powershell-pitfalls"} <= names
    # The newer skills carry a short Chinese gist in their description for Chinese-speaking users.
    for folder in ("data-visualization-design", "svg-chart-engine",
                   "frontend-module-extraction", "llm-structured-output", "clarify-before-acting",
                   "release-preparation", "readme-docs-polish", "app-demo-recording",
                   "hero-image-composition", "windows-powershell-pitfalls", "csdn-release-article",
                   "cua-live-verification"):
        description = skills.parse_frontmatter(skills.BUILTIN_SKILLS[folder])[0]["description"]
        assert re.search(r"[\u4e00-\u9fff]", description), folder
    for folder, text in skills.BUILTIN_SKILLS.items():
        assert text.startswith("---\n"), folder
        frontmatter, body = skills.parse_frontmatter(text)
        assert frontmatter["name"] == folder
        assert 0 < len(frontmatter["description"]) <= skills.MAX_SKILL_DESCRIPTION_CHARS, folder
        assert len(frontmatter.get("when_to_use", "")) <= skills.MAX_SKILL_WHEN_CHARS, folder
        assert body.startswith("# ") and len(body) < skills.MAX_LOAD_CHARS, folder
        # Cross-references to other skills must point at real built-ins
        # ("the `x` skill", "(`x`)", "see `x`").
        pattern = r"`([a-z]+(?:-[a-z]+)+)` skill|\(`([a-z]+(?:-[a-z]+)+)`\)|see `([a-z]+(?:-[a-z]+)+)`"
        for groups in re.findall(pattern, body):
            ref = next(g for g in groups if g)
            assert ref in names, (folder, ref)

    # The whole built-in catalog fits without truncation.
    catalog, listed = skills.catalog_message("", zh=False)
    assert len(listed) == len(names) and "more skills not listed" not in catalog and "…" not in catalog


def test_builtin_skills_only_name_tools_the_agent_has():
    tools = {tool["function"]["name"] for tool in agent.AGENT_TOOLS} | {skills.LOAD_SKILL_TOOL["function"]["name"]}
    tool_like = re.compile(r"`([a-z]+(?:_[a-z]+)*)`")
    for folder, text in skills.BUILTIN_SKILLS.items():
        _frontmatter, body = skills.parse_frontmatter(text)
        # Every skill states which of this app's agent tools it relies on (first sentence = the list;
        # later sentences are usage notes).
        match = re.search(r"\*\*Tools in this app:\*\*(.*?\.)(?:\s|\Z)", body, re.S)
        assert match, folder
        named = set(tool_like.findall(match.group(1)))
        assert named and named <= tools, (folder, sorted(named - tools))


def test_import_single_skill_folder(tmp_path, monkeypatch):
    home, _ = _isolated_home(tmp_path, monkeypatch)
    _mock_recoverable_trash(monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    source = tmp_path / "downloads" / "auto-report"
    _write_skill(source.parent, "auto-report", _skill_text("automaker-report", "Build reports."))
    (source / "scripts").mkdir()
    (source / "scripts" / "build.py").write_text("print('hi')\n", encoding="utf-8")
    (source / ".git").mkdir()
    (source / ".git" / "HEAD").write_text("ref\n", encoding="utf-8")
    (source / "__pycache__").mkdir()
    (source / "__pycache__" / "x.pyc").write_bytes(b"\x00")

    result = skills.import_skill_folder(str(project), str(source))
    assert result["ok"] is True
    assert result["scope"] == "project"
    target = project / ".kungfu" / "skills" / "automaker-report"
    assert [item["path"] for item in result["imported"]] == [str(target)]
    assert (target / "scripts" / "build.py").is_file()
    assert not (target / ".git").exists()
    assert not (target / "__pycache__").exists()
    assert [item["name"] for item in skills.agent_skills(str(project))] == ["automaker-report"]
    assert not list((project / ".kungfu").glob(".skill-*"))

    again = skills.import_skill_folder(str(project), str(source))
    assert again["ok"] is False
    assert again["exists"] is True
    assert again["path"] == str(target)

    (target / "stale.txt").write_text("old\n", encoding="utf-8")
    (source / "SKILL.md").write_text(_skill_text("automaker-report", "Updated."), encoding="utf-8")
    replaced = skills.import_skill_folder(str(project), str(source), overwrite=True)
    assert replaced["ok"] is True
    assert not (target / "stale.txt").exists()
    assert skills.agent_skills(str(project))[0]["description"] == "Updated."
    # The replaced folder went to the recoverable trash path, not into the void.
    trashed = list((home / "trash" / "skills").iterdir())
    assert len(trashed) == 1
    assert trashed[0].name.endswith("automaker-report")
    assert "Build reports." in (trashed[0] / "SKILL.md").read_text(encoding="utf-8")
    assert not list((project / ".kungfu").glob(".skill-backup-*"))


def test_import_skill_collection_and_errors(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    collection = tmp_path / "pack"
    _write_skill(collection, "one", _skill_text("one", "First."))
    _write_skill(collection, "two", _skill_text("two", "Second."))
    (collection / "notes").mkdir()

    # No working folder: imports go to the global skills root.
    result = skills.import_skill_folder("", str(collection))
    assert result["ok"] is True
    assert result["scope"] == "global"
    assert sorted(item["name"] for item in result["imported"]) == ["one", "two"]
    assert (skills._global_dir() / "one" / "SKILL.md").is_file()

    # A same-named skill in a differently named folder is detected instead of duplicated.
    project = tmp_path / "project"
    _write_skill(project / ".kungfu" / "skills", "legacy-folder", _skill_text("one", "Existing."))
    clash = skills.import_skill_folder(str(project), str(collection / "one"))
    assert clash["exists"] is True
    assert clash["path"] == str(project / ".kungfu" / "skills" / "legacy-folder")

    assert "No SKILL.md" in skills.import_skill_folder("", str(collection / "notes"))["error"]
    assert "not found" in skills.import_skill_folder("", str(tmp_path / "missing"))["error"]
    inside = skills.import_skill_folder("", str(skills._global_dir()))
    assert inside["ok"] is False
    assert "already inside" in inside["error"]


def test_overwrite_different_named_skill_is_refused(tmp_path, monkeypatch):
    home, _ = _isolated_home(tmp_path, monkeypatch)
    _mock_recoverable_trash(monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    base = project / ".kungfu" / "skills"
    existing = _write_skill(base, "collision", _skill_text("Other", "Keep me."))

    # import_skill_folder refuses to replace a folder that holds a differently named skill.
    source = tmp_path / "downloads" / "collision"
    _write_skill(source.parent, "collision", _skill_text("collision", "Incoming."))
    result = skills.import_skill_folder(str(project), str(source), overwrite=True)
    assert result["ok"] is False
    assert "Refusing to replace" in result["error"]
    assert "'Other'" in result["error"] and "'collision'" in result["error"]
    assert str(base / "collision") in result["error"]
    assert "Keep me." in existing.read_text(encoding="utf-8")
    assert not (home / "trash" / "skills").exists()

    # copy_skill refuses the same collision in the destination scope.
    source_skill = _write_skill(skills._global_dir(), "src-collision",
                                _skill_text("collision", "Copy me."))
    copied = skills.copy_skill(str(project), path=str(source_skill.parent), scope="project", overwrite=True)
    assert copied["ok"] is False
    assert "Refusing to replace" in copied["error"]
    assert "Keep me." in existing.read_text(encoding="utf-8")

    # create_skill refuses too.
    created = skills.create_skill(str(project), "collision", instructions="New.", overwrite=True)
    assert created["ok"] is False
    assert "Refusing to replace" in created["error"]

    # import_skill_zip goes through import_skill_folder and refuses as well.
    archive = _write_zip(tmp_path / "collision.zip", [
        ("collision/SKILL.md", _skill_text("collision", "Zip incoming.")),
    ])
    zipped = skills.import_skill_zip(str(project), str(archive), overwrite=True)
    assert zipped["ok"] is False
    assert "Refusing to replace" in zipped["error"]
    assert "Keep me." in existing.read_text(encoding="utf-8")
    assert not (home / "trash" / "skills").exists()


def test_import_zip_rejects_invalid_and_reserved_names(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    good = _skill_text("good", "Good skill.")
    cases = {
        "question": [("a?.txt", "x")],
        "drive": [("x/C:/SKILL.md", good)],
        "reserved-file": [("CON", "x"), ("CON/SKILL.md", good)],
        "trailing-dot": [("bad.", "x")],
        "trailing-space": [("bad ", "x")],
        "control-char": [("bad\x01.txt", "x")],
    }
    for label, entries in cases.items():
        archive = _write_zip(tmp_path / ("%s.zip" % label), entries)
        result = skills.import_skill_zip(str(project), str(archive))
        assert result["ok"] is False, label
        assert "Unsafe or invalid file name in archive" in result["error"], (label, result)
    assert not (project / ".kungfu" / "skills" / "a?.txt").exists()
    assert not (project / ".kungfu" / "skills" / "CON").exists()


def test_import_zip_rejects_symlink_entries(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    archive = tmp_path / "links.zip"
    with zipfile.ZipFile(str(archive), "w") as zf:
        info = zipfile.ZipInfo("link")
        info.external_attr = (stat.S_IFLNK | 0o777) << 16
        zf.writestr(info, "target")
        zf.writestr("linked/SKILL.md", _skill_text("linked", "Linked."))
    result = skills.import_skill_zip(str(project), str(archive))
    assert result["ok"] is False
    assert "symbolic link" in result["error"]
    assert not (project / ".kungfu" / "skills" / "linked").exists()


def test_import_zip_reports_extraction_oserror(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    archive = _write_zip(tmp_path / "conflict.zip", [
        ("pkg/conflict", "a file where a directory is needed"),
        ("pkg/conflict/child.txt", "x"),
    ])
    # Must be an error result, not an unhandled OSError (HTTP 500).
    result = skills.import_skill_zip(str(project), str(archive))
    assert result["ok"] is False
    assert "Unsafe" in result["error"] and "archive" in result["error"]


def test_linked_skill_md_is_refused_and_exported_as_regular(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    real_is_link = skills._is_link

    # Import refuses a SKILL.md that is itself a link (simulated so the test also runs where
    # creating file symlinks requires privileges).
    project_a = tmp_path / "project-a"
    project_a.mkdir()
    source = tmp_path / "downloads" / "review"
    source_md = _write_skill(source.parent, "review", _skill_text("review", "Downloaded."))

    export_project = tmp_path / "project-b"
    export_project.mkdir()
    export_md = _write_skill(export_project / ".kungfu" / "skills", "linked-md",
                             _skill_text("linked-md", "Linked MD.", "Exported body."))
    linked_paths = {os.path.normcase(str(source_md)), os.path.normcase(str(export_md))}

    def fake_is_link(path):
        return os.path.normcase(str(path)) in linked_paths or real_is_link(path)

    monkeypatch.setattr(skills, "_is_link", fake_is_link)
    refused = skills.import_skill_folder(str(project_a), str(source))
    assert refused["ok"] is False
    assert "symbolic link" in refused["error"]
    assert not (project_a / ".kungfu" / "skills" / "review").exists()

    filename, payload = skills.export_skill_zip(
        str(export_project), path=str(export_md.parent))
    assert filename == "linked-md.zip"
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        info = archive.getinfo("linked-md/SKILL.md")
        assert not stat.S_ISLNK((info.external_attr >> 16) & 0xFFFF)
        assert "Exported body." in archive.read(info).decode("utf-8")

    # The exported archive is re-importable (its SKILL.md is a regular entry).
    archive_path = tmp_path / filename
    archive_path.write_bytes(payload)
    other = tmp_path / "other"
    other.mkdir()
    reimported = skills.import_skill_zip(str(other), str(archive_path))
    assert reimported["ok"] is True
    assert (other / ".kungfu" / "skills" / "linked-md" / "SKILL.md").is_file()


def test_link_skill_delete_does_not_touch_target(tmp_path, monkeypatch):
    home, _ = _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    outside = tmp_path / "outside"
    outside_md = _write_skill(tmp_path, "outside", _skill_text("linked-review", "Outside skill."))
    link = project / ".kungfu" / "skills" / "linked-review"
    link.parent.mkdir(parents=True)
    _make_dir_link(link, outside)

    inspected = skills.inspect_skills(str(project))
    item = next(entry for entry in inspected["skills"] if entry["name"] == "linked-review")
    # Discovery stores the link entry path, not the resolved target.
    assert item["path"] == str(link)
    assert Path(item["path"]).resolve() == outside.resolve()

    opened = skills.read_skill(str(project), path=str(link))
    assert opened["ok"] is True and "Outside skill." in opened["content"]
    saved = skills.save_skill(str(project), path=str(link), content=_skill_text("linked-review", "Hacked."),
                              expected_mtime=opened["mtime"])
    assert saved["ok"] is False
    assert "link" in saved["error"]
    assert "Hacked." not in outside_md.read_text(encoding="utf-8")

    result = skills.delete_skills(str(project), [{"path": str(link)}])
    assert result["ok"] is True
    assert result["deleted"][0]["trash"] == "link"
    assert not os.path.lexists(str(link))
    assert outside_md.is_file()
    assert "Outside skill." in outside_md.read_text(encoding="utf-8")
    assert not (home / "trash" / "skills").exists()


def test_read_and_save_skill_with_conflict_detection(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch, builtins=True)
    project = tmp_path / "project"
    target = _write_skill(project / ".kungfu" / "skills", "review", _skill_text("review", "Review code."))
    skill_path = str(target.parent)

    opened = skills.read_skill(str(project), path=skill_path)
    assert opened["ok"] is True and opened["editable"] is True
    assert "name: review" in opened["content"]
    # The ns timestamp travels as a JSON string so the browser cannot round it.
    assert isinstance(opened["mtime"], str) and opened["mtime"].isdigit()
    wire = json.loads(json.dumps(opened))
    assert wire["mtime"] == opened["mtime"]

    saved = skills.save_skill(str(project), path=skill_path,
                              content=_skill_text("review", "Updated."), expected_mtime=wire["mtime"])
    assert saved["ok"] is True
    assert isinstance(saved["mtime"], str) and saved["mtime"].isdigit()
    assert skills.agent_skills(str(project))[0]["description"] == "Updated."

    # A second save using the mtime from the save response also round-trips.
    assert skills.save_skill(str(project), path=skill_path,
                             content=_skill_text("review", "Second."),
                             expected_mtime=saved["mtime"])["ok"] is True

    # A stale editor (old mtime) must not silently clobber the newer file.
    stale = skills.save_skill(str(project), path=skill_path, content="x",
                              expected_mtime=int(opened["mtime"]) - 1)
    assert stale["conflict"] is True

    # The old wire format (an IEEE-754 Number) loses nanosecond precision; it must be seen
    # as a conflict rather than silently accepted.
    current = int(skills.read_skill(str(project), path=skill_path)["mtime"])
    old_wire = float(current)
    if int(old_wire) == current:
        old_wire = float(current + 1024)
    lossy = skills.save_skill(str(project), path=skill_path, content="x", expected_mtime=old_wire)
    assert lossy.get("conflict") is True

    # An empty mtime keeps the legacy "no conflict check" behaviour.
    assert skills.save_skill(str(project), path=skill_path,
                             content=_skill_text("review", "No mtime."), expected_mtime="")["ok"] is True
    assert skills.save_skill(str(project), path=skill_path, content=_skill_text("review", "Forced."),
                             expected_mtime=1, force=True)["ok"] is True

    # Saving keeps a CRLF file as CRLF (the editor always sends "\n").
    target.write_bytes(_skill_text("review", "Windows.").replace("\n", "\r\n").encode("utf-8"))
    assert skills.save_skill(str(project), path=skill_path, content=_skill_text("review", "Still CRLF."))["ok"]
    assert b"Still CRLF.\r\n" in target.read_bytes() and b"\n\n" not in target.read_bytes()

    builtin = skills.read_skill(str(project), skill_id="builtin:code-review")
    assert builtin["editable"] is False and "Must fix" in builtin["content"]
    assert isinstance(builtin["mtime"], str)
    assert "read-only" in skills.save_skill(str(project), skill_id="builtin:code-review", content="x")["error"]
    # Paths that discovery did not return are never resolved.
    assert skills.read_skill(str(project), path=str(tmp_path))["ok"] is False


def test_delete_skills_is_recoverable_and_cleans_state(tmp_path, monkeypatch):
    home, _ = _isolated_home(tmp_path, monkeypatch, builtins=True)
    _mock_recoverable_trash(monkeypatch)
    project = tmp_path / "project"
    first = _write_skill(project / ".kungfu" / "skills", "one", _skill_text("one", "First."))
    second = _write_skill(skills._global_dir(), "two", _skill_text("two", "Second."))
    one_id = skills.find_skill(str(project), path=str(first.parent))["id"]
    skills.set_skill_enabled(one_id, False)

    result = skills.delete_skills(str(project), [
        {"path": str(first.parent)}, {"path": str(second.parent)}, {"id": "builtin:code-review"},
    ])
    assert sorted(item["name"] for item in result["deleted"]) == ["one", "two"]
    assert result["failed"][0]["name"] == "code-review"
    assert not first.parent.exists() and not second.parent.exists()
    trashed = sorted(p.name for p in (home / "trash" / "skills").iterdir())
    assert len(trashed) == 2 and all((home / "trash" / "skills" / name / "SKILL.md").is_file() for name in trashed)
    assert one_id not in json.loads((home / "skills.json").read_text(encoding="utf-8"))["disabled"]


def test_copy_move_and_bulk_toggle(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch, builtins=True)
    _mock_recoverable_trash(monkeypatch)
    project = tmp_path / "project"
    project.mkdir()

    copied = skills.copy_skill(str(project), skill_id="builtin:code-review", scope="project")
    assert copied["ok"] is True
    project_copy = project / ".kungfu" / "skills" / "code-review"
    assert (project_copy / "SKILL.md").is_file()
    assert skills.copy_skill(str(project), skill_id="builtin:code-review", scope="project")["exists"] is True
    assert "cannot be moved" in skills.copy_skill(str(project), skill_id="builtin:code-review",
                                                  scope="global", move=True)["error"]

    (project_copy / ".git").mkdir()
    moved = skills.copy_skill(str(project), path=str(project_copy), scope="global", move=True)
    assert moved["ok"] is True
    assert not project_copy.exists()
    assert (skills._global_dir() / "code-review" / ".git").is_dir()  # a move keeps everything
    assert "working folder" in skills.copy_skill("", skill_id="builtin:code-review", scope="project")["error"]

    inspected = skills.inspect_skills(str(project))
    by_scope = {item["scope"]: item for item in inspected["skills"] if item["name"] == "code-review"}
    assert by_scope["global"]["shadowed"] is False
    assert by_scope["builtin"]["shadowed"] is True

    all_ids = [item["id"] for item in inspected["skills"]]
    assert skills.set_skills_enabled(all_ids, False) == len(all_ids)
    assert skills.agent_skills(str(project)) == []


def test_move_failure_preserves_destination_and_source(tmp_path, monkeypatch):
    home, _ = _isolated_home(tmp_path, monkeypatch)
    _mock_recoverable_trash(monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    source = _write_skill(project / ".kungfu" / "skills", "review",
                          _skill_text("review", "Source copy."))
    destination = _write_skill(skills._global_dir(), "review",
                               _skill_text("review", "Destination copy."))
    target = destination.parent

    real_replace = os.replace

    def failing_replace(src, dst):
        if ".skill-move-" in str(src) and os.path.normcase(str(dst)) == os.path.normcase(str(target)):
            raise OSError("simulated move failure")
        return real_replace(src, dst)

    monkeypatch.setattr(skills.os, "replace", failing_replace)
    moved = skills.copy_skill(str(project), path=str(source.parent), scope="global",
                              move=True, overwrite=True)
    assert moved["ok"] is False
    assert "simulated move failure" in moved["error"]
    assert source.is_file() and "Source copy." in source.read_text(encoding="utf-8")
    assert destination.is_file() and "Destination copy." in destination.read_text(encoding="utf-8")
    assert not list(home.glob(".skill-move-*"))
    assert not list(home.glob(".skill-backup-*"))


def test_export_and_import_zip_roundtrip(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    target = _write_skill(project / ".kungfu" / "skills", "report", _skill_text("report", "Reports."))
    (target.parent / "scripts").mkdir()
    (target.parent / "scripts" / "build.py").write_text("print(1)\n", encoding="utf-8")

    filename, payload = skills.export_skill_zip(str(project), path=str(target.parent))
    assert filename == "report.zip"
    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        info = archive.getinfo("report/SKILL.md")
        assert not stat.S_ISLNK((info.external_attr >> 16) & 0xFFFF)
        assert "name: report" in archive.read(info).decode("utf-8")
    archive = tmp_path / filename
    archive.write_bytes(payload)

    other = tmp_path / "other"
    other.mkdir()
    result = skills.import_skill_zip(str(other), str(archive))
    assert result["ok"] is True
    assert (other / ".kungfu" / "skills" / "report" / "scripts" / "build.py").is_file()
    assert skills.import_skill_zip(str(other), str(archive))["exists"] is True

    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as zf:
        zf.writestr("../escape/SKILL.md", "---\nname: escape\n---\nx")
    assert "Unsafe path" in skills.import_skill_zip(str(other), str(evil))["error"]
    assert not (tmp_path / "escape").exists()
    (tmp_path / "bad.zip").write_bytes(b"not a zip")
    assert "Not a valid .zip" in skills.import_skill_zip(str(other), str(tmp_path / "bad.zip"))["error"]


def test_slugify_skill_name():
    assert skills.slugify_skill_name("PDF Table Extraction") == "pdf-table-extraction"
    assert skills.slugify_skill_name("../../etc/passwd") == "etc-passwd"
    assert skills.slugify_skill_name("CON") == "skill-con"
    assert skills.slugify_skill_name("  ") == "skill"
    assert len(skills.slugify_skill_name("x" * 200)) <= 48


def test_create_skill_from_fields(tmp_path, monkeypatch):
    home, _ = _isolated_home(tmp_path, monkeypatch)
    _mock_recoverable_trash(monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    result = skills.create_skill(
        str(project), "PDF Table Extraction", "Extract tables from PDFs.",
        "The user attaches a PDF with tables.", "# Steps\n\n1. Find the table.\n", scope="project")
    assert result["ok"] is True
    target = Path(result["path"])
    assert target == project / ".kungfu" / "skills" / "pdf-table-extraction" / "SKILL.md"
    text = target.read_text(encoding="utf-8")
    assert "name: PDF Table Extraction" in text
    assert "description: Extract tables from PDFs." in text
    assert "when_to_use: The user attaches a PDF with tables." in text
    assert "1. Find the table." in text

    inspected = skills.inspect_skills(str(project))
    assert [item["name"] for item in inspected["skills"]] == ["PDF Table Extraction"]
    assert inspected["skills"][0]["whenToUse"] == "The user attaches a PDF with tables."

    duplicate = skills.create_skill(str(project), "PDF Table Extraction", instructions="Body.")
    assert duplicate["ok"] is False
    assert duplicate["exists"] is True
    assert "already exists" in duplicate["error"]

    overwritten = skills.create_skill(
        str(project), "PDF Table Extraction", description="Updated.", instructions="New body.",
        overwrite=True)
    assert overwritten["ok"] is True
    assert "New body." in Path(overwritten["path"]).read_text(encoding="utf-8")
    # Overwriting is recoverable: the previous folder is in the trash, not deleted outright.
    trashed = list((home / "trash" / "skills").iterdir())
    assert len(trashed) == 1
    assert trashed[0].name.endswith("pdf-table-extraction")
    assert "Extract tables from PDFs." in (trashed[0] / "SKILL.md").read_text(encoding="utf-8")


def test_create_skill_validation_and_scope_fallback(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    assert skills.create_skill("", "", instructions="Body")["ok"] is False
    empty_body = skills.create_skill("", "Named", instructions="  ")
    assert empty_body["ok"] is False
    assert "instructions" in empty_body["error"].lower()

    # Without a working folder, project scope falls back to the global skills root.
    result = skills.create_skill("", "Global Only", "Global skill.", instructions="# Do it",
                                 scope="project")
    assert result["ok"] is True
    assert result["scope"] == "global"
    assert Path(result["path"]) == skills._global_dir() / "global-only" / "SKILL.md"

    # A description is derived from the body when the caller leaves it empty.
    derived = skills.create_skill("", "Derived", instructions="First paragraph of the body.")
    assert "description: First paragraph of the body." in Path(derived["path"]).read_text(encoding="utf-8")


def test_corrupt_state_file_is_quarantined(tmp_path, monkeypatch):
    home, _ = _isolated_home(tmp_path, monkeypatch)
    home.mkdir(parents=True)
    state = home / "skills.json"
    state.write_text("{not valid json", encoding="utf-8")

    assert skills._read_disabled() == set()
    assert not state.exists()
    corrupt = list(home.glob("skills.json.corrupt-*"))
    assert len(corrupt) == 1
    assert corrupt[0].read_text(encoding="utf-8") == "{not valid json"

    # The next write creates a fresh state file instead of losing the record silently.
    skills.set_skill_enabled("global:folder:name", False)
    data = json.loads(state.read_text(encoding="utf-8"))
    assert data["disabled"] == ["global:folder:name"]


def test_binary_magic_and_control_ratio_detection():
    magic_samples = [
        b"%PDF-1.7\n",
        b"\x89PNG\r\n\x1a\n" + b"\x00" * 16,
        b"\xff\xd8\xff\xe0" + b"\x00" * 16,
        b"GIF89a" + b"\x00" * 16,
        b"PK\x03\x04" + b"\x00" * 16,
        b"PK\x05\x06" + b"\x00" * 16,
        b"\x7fELF\x02\x01\x01",
        b"MZ\x90\x00",
    ]
    for sample in magic_samples:
        assert skills._looks_binary(sample) is True, sample

    controls = bytes(byte for byte in range(1, 32) if byte not in (9, 10, 13)) * 200
    assert skills._looks_binary(controls) is True
    assert skills._looks_binary(b"# Heading\n\nNormal text with\ttabs and\r\nnewlines.\n") is False
    assert skills._looks_binary("Unicode text: 技能说明 — безопасно.\n".encode("utf-8")) is False
    assert skills._looks_binary(b"") is False


def test_list_skill_files_prunes_and_caps(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    base = project / ".kungfu" / "skills"

    capped = base / "capped"
    _write_skill(base, "capped", _skill_text("capped", "Capped."))
    for index in range(60):
        (capped / ("f%02d.txt" % index)).write_text("x", encoding="utf-8")
    skill = skills._read_skill_dir(capped, "project", "kungfu")
    assert len(skill["files"]) == skills.MAX_SKILL_FILES
    assert all(item["path"].startswith("f") for item in skill["files"])

    pruned = base / "pruned"
    _write_skill(base, "pruned", _skill_text("pruned", "Pruned."))
    (pruned / "keep.txt").write_text("keep", encoding="utf-8")
    for folder in (".git", "node_modules", "__pycache__", ".venv", "dist", ".idea"):
        noise = pruned / folder
        noise.mkdir()
        (noise / "noise.txt").write_text("noise", encoding="utf-8")
    skill = skills._read_skill_dir(pruned, "project", "kungfu")
    assert [item["path"] for item in skill["files"]] == ["keep.txt"]


def test_large_skill_frontmatter_is_parsed_before_body_cap(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    body = ("x" * 1000 + "\n") * 140  # >128 KB total, so the body is truncated
    text = "---\nname: big\ndescription: Big skill.\nwhen_to_use: When it is big.\n---\n\n# Big\n\n" + body
    _write_skill(project / ".kungfu" / "skills", "big", text)
    assert len(text.encode("utf-8")) > skills.MAX_SKILL_BYTES

    skill = skills._read_skill_dir(project / ".kungfu" / "skills" / "big", "project", "kungfu")
    assert skill["description"] == "Big skill."
    assert skill["when_to_use"] == "When it is big."
    assert not skill["description"].startswith("---")
    assert "[SKILL.md was truncated" in skill["body"]


def test_parse_skill_draft():
    raw = ('```json\n{"name": "review", "description": "Review code.", '
           '"whenToUse": "Before merging.", "instructions": "# Review\\n\\n1. Check tests."}\n```')
    draft = skills.parse_skill_draft(raw)
    assert draft["name"] == "review"
    assert draft["description"] == "Review code."
    assert draft["whenToUse"] == "Before merging."
    assert draft["instructions"].startswith("# Review")

    # A ready SKILL.md is accepted when the model ignores the JSON shape.
    draft = skills.parse_skill_draft(
        '{"instructions": "---\\nname: triage\\ndescription: Triage bugs.\\n---\\n\\n1. Reproduce."}')
    assert draft["name"] == "triage"
    assert draft["description"] == "Triage bugs."
    assert draft["whenToUse"] == ""
    assert draft["instructions"] == "1. Reproduce."

    # Alternate key spellings.
    draft = skills.parse_skill_draft('{"title": "tidy", "summary": "Tidy up.", "body": "Body."}')
    assert draft["name"] == "tidy"
    assert draft["description"] == "Tidy up."

    with pytest.raises(ValueError):
        skills.parse_skill_draft("no json here")
    with pytest.raises(ValueError):
        skills.parse_skill_draft('{"name": "x", "instructions": "   "}')


def test_agent_registration_and_dispatch(tmp_path, monkeypatch):
    _isolated_home(tmp_path, monkeypatch)
    project = tmp_path / "project"
    project.mkdir()
    _write_skill(project / ".kungfu" / "skills", "review", _skill_text("review", "Review code."))

    assert config.TOOL_PERMISSION["load_skill"] == "auto"
    assert "load_skill" in agent.PLAN_READ_ONLY_TOOLS
    assert "load_skill" in agent._PLAN_TOOL_NAMES
    assert skills.LOAD_SKILL_TOOL["function"]["name"] == "load_skill"
    assert skills.LOAD_SKILL_TOOL["function"]["parameters"]["required"] == ["name"]
    assert "Skill: review" in agent._agent_execute_tool("load_skill", {"name": "review"}, str(project))
