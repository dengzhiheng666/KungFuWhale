# -*- coding: utf-8 -*-
"""Installed builds must declare and verify every dependency the app imports at startup."""
from __future__ import annotations

import ast
import json
import re
import sys
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _normalise(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _declared_requirements() -> set[str]:
    names = set()
    for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if not line:
            continue
        name = re.split(r"[<>=!~;\[\s]", line, maxsplit=1)[0]
        names.add(_normalise(name))
    return names


def _root_third_party_imports() -> set[str]:
    local = {path.stem for path in ROOT.glob("*.py")} | {"tools", "deepseek_tokenizer"}
    found = set()
    for path in sorted(ROOT.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for node in tree.body:
            if isinstance(node, ast.Import):
                names = [alias.name.split(".")[0] for alias in node.names]
            elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
                names = [node.module.split(".")[0]]
            else:
                continue
            for name in names:
                if name not in sys.stdlib_module_names and name not in local:
                    found.add(name)
    return found


def test_requirements_cover_startup_video_and_local_skill_dependencies():
    declared = _declared_requirements()
    required = {
        "openai", "tokenizers", "imageio-ffmpeg", "edge-tts",
        "requests", "pillow", "numpy", "scipy", "pypinyin",
    }
    assert required <= declared, sorted(required - declared)

    # In particular, v0.8.0's server import chain reaches video_minimax -> requests.
    imports = {"PIL": "pillow", "imageio_ffmpeg": "imageio-ffmpeg", "edge_tts": "edge-tts"}
    missing = {
        name for name in _root_third_party_imports()
        if _normalise(imports.get(name, name)) not in declared
    }
    assert not missing, "runtime imports missing from requirements.txt: %s" % sorted(missing)

    skill = json.loads((ROOT / "local_skills" / "汉字视频制作" / "manifest.json").read_text(encoding="utf-8-sig"))
    skill_packages = {_normalise(name) for name in skill["requires"]["packages"]} | {"pypinyin"}
    assert skill_packages <= declared, sorted(skill_packages - declared)


def test_pyproject_dependencies_match_runtime_requirements():
    project = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]
    pyproject_names = {
        _normalise(re.split(r"[<>=!~;\[\s]", dep, maxsplit=1)[0])
        for dep in project["dependencies"]
    }
    assert _declared_requirements() <= pyproject_names


def test_tokenizers_is_pinned_below_the_breaking_1_0_api():
    requirements = (ROOT / "requirements.txt").read_text(encoding="utf-8")
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "tokenizers>=0.20.0,<1.0.0" in requirements
    assert '"tokenizers>=0.20.0,<1.0.0"' in pyproject


def test_installer_verifies_runtime_imports_before_completing():
    setup = (ROOT / "installer" / "src" / "Setup.cs").read_text(encoding="utf-8")
    verify = setup[setup.index("private void VerifyInstall()"):setup.index("private static string MirrorUrl")]
    assert "import openai, tokenizers, imageio_ffmpeg, edge_tts, requests, PIL, numpy, scipy, pypinyin, deepseek_tokens;" in verify
    assert "assert hasattr(tokenizers.Tokenizer, 'encode')" in verify
    assert "assert deepseek_tokens.count_text('ok') > 0" in verify
    assert "throw new InvalidOperationException(I18n.T(\"error.verify\")" in verify
    # The verification runs in the installed runtime after pip installs requirements.txt.
    assert "Path.Combine(Path.Combine(Path.Combine(_target, \"runtime\"), \"Scripts\"), \"python.exe\")" in verify
