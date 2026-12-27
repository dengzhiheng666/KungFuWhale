# -*- coding: utf-8 -*-
"""Final Prompt + cast confirmation gate before right-panel production actions."""
from __future__ import annotations

import pytest

import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))


def _project():
    p = vs.create_project(name="", template_id="", brief={"topic": "开拍前确认测试", "language": "zh-CN", "duration_sec": 40,
                                                          "prompt": "原始最终 Prompt：现代青年穿越到商代。"}, region="cn", lang="zh")
    def seed(pr):
        pr["brief"]["prompt"] = "原始最终 Prompt：现代青年穿越到商代。"
        pr["plan"]["cast"] = [
            {"id": "narrator", "name": "旁白", "role": "讲解者", "description": "清晰稳重的旁白", "voice_id": "Chinese (Mandarin)_Warm_Girl"},
            {"id": "traveler", "name": "穿越者", "role": "现代观众视角主角", "description": "二十多岁的现代青年，短发，深色外套", "voice_id": "Chinese (Mandarin)_Warm_Girl"},
        ]
    vs._mutate_project(p["id"], seed)
    return p["id"]


def test_production_gate_requires_explicit_confirmation_and_shows_final_prompt_and_cast():
    pid = _project(); p = vs.get_project(pid)
    gate = p["production_review"]
    assert gate["confirmed"] is False and gate["final_prompt"].startswith("原始最终 Prompt")
    assert [(c["name"], c["role"]) for c in gate["cast"]] == [("旁白", "讲解者"), ("穿越者", "现代观众视角主角")]
    assert any("深色外套" in c["description"] for c in gate["cast"])
    out = vs.confirm_production_prompt(pid)
    assert out["production_review"]["confirmed"] is True and out["production_review"]["confirmed_at"]
    # Reload from disk returns the same confirmation.
    assert vs.get_project(pid)["production_review"]["confirmed"] is True


def test_gate_invalidates_when_final_prompt_or_cast_changes():
    pid = _project(); vs.confirm_production_prompt(pid)
    def change_cast(pr):
        next(c for c in pr["plan"]["cast"] if c["id"] == "traveler")["description"] = "三十岁的女性医学史研究生，穿浅色风衣"
    vs._mutate_project(pid, change_cast)
    p = vs.get_project(pid)
    assert p["production_review"]["confirmed"] is False and p["production_review"]["stale"] is True
    assert any("医学史研究生" in c["description"] for c in p["production_review"]["cast"])
    vs.confirm_production_prompt(pid)
    def change_prompt(pr):
        pr["brief"]["prompt"] = "修订后的最终 Prompt：加入更多互动问题。"
    vs._mutate_project(pid, change_prompt)
    p = vs.get_project(pid)
    assert p["production_review"]["confirmed"] is False and p["production_review"]["stale"] is True
    assert "互动问题" in p["production_review"]["final_prompt"]
    assert vs.confirm_production_prompt(pid)["production_review"]["confirmed"] is True
