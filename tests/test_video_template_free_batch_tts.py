# -*- coding: utf-8 -*-
"""Template-free project creation, batch narration approval flow, and save-even-on-partial-failure."""
from __future__ import annotations

import subprocess
import time
from pathlib import Path

import pytest

import video_media
import video_studio as vs


@pytest.fixture(autouse=True)
def _isolated(tmp_path, monkeypatch):
    monkeypatch.setenv("KFW_VIDEO_DIR", str(tmp_path / "video"))


def _tiny_mp3(tmp_path: Path) -> bytes:
    out = tmp_path / "tiny.mp3"
    subprocess.run([video_media.ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i",
                    "sine=frequency=440:duration=0.6", "-c:a", "libmp3lame", str(out)], check=True, capture_output=True)
    return out.read_bytes()


def _wait_proposal(pid: str, prop_id: str, timeout=12.0):
    end = time.monotonic() + timeout
    while time.monotonic() < end:
        p = vs.get_project(pid)
        pr = next(x for x in p["proposals"] if x["id"] == prop_id)
        if pr.get("status") not in ("pending", "running"):
            return p, pr
        time.sleep(0.05)
    raise AssertionError("batch narration proposal did not finish in time")


def test_template_free_project_uses_brief_not_template():
    p = vs.create_project(name="", template_id="", brief={"topic": "旅行摄影入门", "grade": "摄影初学者", "language": "zh-CN",
                                                              "duration_sec": 60, "style": "轻松明亮", "objectives": "掌握构图和光线",
                                                              "must_include": "三个实用技巧"}, region="cn", lang="zh")
    pid = p["id"]
    assert p.get("template_ref") is None
    assert p["plan"]["title"] == "旅行摄影入门" and p["plan"]["duration_sec"] == 60
    scenes = p["plan"]["scenes"]
    assert len(scenes) == 3 and [s["title"] for s in scenes] == ["开场", "核心内容", "总结"]
    assert scenes[0]["start_sec"] == 0 and scenes[-1]["end_sec"] == 60
    assert all(s["lines"] and s["lines"][0]["text"] for s in scenes)
    assert p["plan"]["cast"] and p["plan"]["cast"][0]["name"] == "旁白" and p["plan"]["cast"][0]["voice_id"]
    welcome = next(m for m in p["agent"]["sessions"][0]["messages"] if m.get("meta", {}).get("kind") == "welcome")
    assert "不使用模板" in welcome["content"] and "声音" in welcome["content"]
    # An explicit legacy template id still validates and works for older code paths/tests; unknown ids fail.
    with pytest.raises(vs.VideoStudioError):
        vs.create_project(template_id="no-longer-a-template", region="cn", lang="zh")


def test_batch_tts_requires_approval_then_generates_all_lines(tmp_path, monkeypatch):
    p = vs.create_project(name="", template_id="", brief={"topic": "批量旁白测试", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")
    pid = p["id"]; audio = _tiny_mp3(tmp_path)
    monkeypatch.setattr(vs, "_need_api_key", lambda region: None)
    calls = []
    def fake_speech(region, **kw):
        calls.append(kw.get("text"))
        return {"audio": audio, "usage_characters": len(kw.get("text") or ""), "trace_id": "fake-trace", "duration_ms": 600}
    monkeypatch.setattr(vs.mm, "synthesize_speech", fake_speech)
    prop = vs.create_proposal(pid, "batch_tts", {})
    assert prop["status"] == "pending" and prop["kind"] == "batch_tts"
    assert len(prop["params"]["items"]) == 3 and prop["cost"]["amount"] > 0 and "MiniMax TTS" in prop["cost"]["label"]
    p0 = vs.get_project(pid)
    assert not p0["assets"] and not p0["timeline"]["tracks"][2]["clips"] and calls == []  # review only: no charge/no voice yet
    p = vs.approve_proposal(pid, prop["id"]); job = next(j for j in p["jobs"] if j["proposal_id"] == prop["id"])
    assert job["kind"] == "batch_tts" and len(job["items"]) == 3
    p, done = _wait_proposal(pid, prop["id"])
    assert done["status"] == "succeeded", done.get("result")
    assert done["result"]["generated"] == 3 and len(calls) == 3
    voice = p["timeline"]["tracks"][2]["clips"]
    assert len(voice) == 3 and all(c["asset_id"] and c["volume"] == 1.0 for c in voice)
    lines = [ln for s in p["plan"]["scenes"] for ln in s["lines"]]
    assert all(ln.get("audio_asset_id") for ln in lines)
    # Each successful line has its own accounting estimate; totals match the approved batch estimate.
    assert len(p["accounting"]) == 3
    assert abs(sum(float(a["cost"]["amount"]) for a in p["accounting"]) - float(prop["cost"]["amount"])) < 0.0002
    assert any(m.get("meta", {}).get("kind") == "batch_tts" for s in p["agent"]["sessions"] for m in s["messages"])
    assert any("Generated 3 narration" in v["label"] for v in p["versions"])
    # A second batch only targets missing lines; when none remain it refuses to create another paid card.
    with pytest.raises(vs.VideoStudioError) as err:
        vs.create_proposal(pid, "batch_tts", {})
    assert "already have voice audio" in err.value.message.lower()


def test_batch_tts_partial_failure_keeps_paid_audio_and_reoffers_only_missing_lines(tmp_path, monkeypatch):
    p = vs.create_project(name="", template_id="", brief={"topic": "配音失败恢复测试", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")
    pid = p["id"]; audio = _tiny_mp3(tmp_path)
    monkeypatch.setattr(vs, "_need_api_key", lambda region: None)
    attempts = []
    def flaky_speech(region, **kw):
        attempts.append(kw.get("text"))
        if len(attempts) == 2:
            raise vs.mm.MinimaxError("provider rejected this line", status=400)
        return {"audio": audio, "usage_characters": len(kw.get("text") or ""), "duration_ms": 600}
    monkeypatch.setattr(vs.mm, "synthesize_speech", flaky_speech)
    prop = vs.create_proposal(pid, "batch_tts", {}); p = vs.approve_proposal(pid, prop["id"])
    p, done = _wait_proposal(pid, prop["id"])
    assert done["status"] == "failed" and done["result"]["generated"] == 2 and done["result"]["failed"] == 1
    voice = p["timeline"]["tracks"][2]["clips"]
    assert len(voice) == 2  # the two paid lines were saved, not discarded when the middle line failed
    lines = [ln for s in p["plan"]["scenes"] for ln in s["lines"]]
    assert bool(lines[0].get("audio_asset_id")) and not lines[1].get("audio_asset_id") and bool(lines[2].get("audio_asset_id"))
    assert len(p["accounting"]) == 2
    # A fresh card for the remaining line only contains one item, so completed narration is not charged again.
    prop2 = vs.create_proposal(pid, "batch_tts", {})
    assert len(prop2["params"]["items"]) == 1
    assert {it["line_id"] for it in prop2["params"]["items"]} == {lines[1]["id"]}


def test_auto_produce_starts_free_edge_tts_after_plan_approval_without_duplicates(tmp_path, monkeypatch):
    import edge_tts
    p = vs.create_project(name="", template_id="", brief={"topic": "自动制作试验", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")
    pid = p["id"]
    assert p.get("auto_produce") is True
    audio = _tiny_mp3(tmp_path)
    calls = []
    class FakeComm:
        def __init__(self, text, voice, **kwargs):
            calls.append((text, voice, kwargs))
        async def save(self, path):
            Path(path).write_bytes(audio)
    monkeypatch.setattr(edge_tts, "Communicate", FakeComm)
    p = vs.approve_plan(pid)  # auto-produce hook starts the free narration batch immediately
    end = time.monotonic() + 10
    while time.monotonic() < end:
        p = vs.get_project(pid)
        jobs = [j for j in p.get("jobs") or [] if j.get("kind") == "edge_tts"]
        if jobs and jobs[-1].get("status") not in ("queued", "running"):
            break
        time.sleep(0.05)
    edge_props = [x for x in p.get("proposals") or [] if x.get("kind") == "edge_tts"]
    assert len(edge_props) == 1 and edge_props[0]["cost"]["amount"] == 0 and edge_props[0]["status"] == "succeeded"
    assert len(calls) == 3 and all(c[1].startswith("zh-CN-") for c in calls)
    assert all(ln.get("audio_asset_id") for sc in p["plan"]["scenes"] for ln in sc.get("lines") or [])
    assert len(p["timeline"]["tracks"][2]["clips"]) == 3
    assert not [a for a in p.get("accounting") or [] if a.get("kind") in ("edge_tts", "batch_tts")]
    assert not [x for x in p.get("proposals") or [] if x.get("status") == "pending" and x.get("kind") in ("edge_tts", "batch_tts")]
    before = len([j for j in p.get("jobs") or [] if j.get("kind") == "edge_tts"])
    p = vs.auto_advance_project(pid)
    assert len([j for j in p.get("jobs") or [] if j.get("kind") == "edge_tts"]) == before  # idempotent
    # An explicit legacy-template project does not silently inherit auto mode.
    legacy = vs.create_project(template_id="builtin-edu-chinese", brief={"topic": "旧模板测试", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")
    assert not legacy.get("auto_produce")


def test_edge_tts_failure_prepares_paid_fallback_card_but_never_approves_it(tmp_path, monkeypatch):
    import edge_tts
    p = vs.create_project(name="", template_id="", brief={"topic": "免费配音失败备用", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")
    pid = p["id"]
    class FailingComm:
        def __init__(self, text, voice, **kwargs):
            pass
        async def save(self, path):
            raise RuntimeError("edge service unavailable in test")
    monkeypatch.setattr(edge_tts, "Communicate", FailingComm)
    monkeypatch.setattr(vs, "_need_api_key", lambda region: None)
    p = vs.approve_plan(pid)
    end = time.monotonic() + 10
    while time.monotonic() < end:
        p = vs.get_project(pid)
        pending_paid = [x for x in p.get("proposals") or [] if x.get("status") == "pending" and x.get("kind") == "batch_tts"]
        if pending_paid:
            break
        time.sleep(0.05)
    assert len(pending_paid) == 1 and pending_paid[0]["cost"]["amount"] > 0
    assert not p["timeline"]["tracks"][2]["clips"]  # paid fallback is only a card, not auto-approved
    assert not p.get("accounting")

def test_auto_advance_exports_only_when_visuals_voice_and_cut_are_ready(tmp_path, monkeypatch):
    wav = tmp_path / "voice.wav"
    import wave
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(16000); w.writeframes(b"\x00\x00" * 16000)
    p = vs.create_project(name="", template_id="", brief={"topic": "自动导出检查", "language": "zh-CN", "duration_sec": 30}, region="cn", lang="zh")
    pid = p["id"]
    audio = vs.add_uploaded_asset(pid, kind="audio", name="voice.wav", data=wav.read_bytes(), mime="audio/wav")["asset"]["id"]
    def make_ready(pr):
        for sc in pr["plan"]["scenes"]:
            sc["video_asset_ids"] = ["ast_fake_visual"]; sc["active_video_asset_id"] = "ast_fake_visual"
            for ln in sc.get("lines") or []: ln["audio_asset_id"] = audio
        vt = next(t for t in pr["timeline"]["tracks"] if t["type"] == "video")
        vt["clips"] = [{"id": "clp_fake", "name": "ready cut", "start": 0.0, "duration": 30.0, "asset_id": "ast_fake_visual"}]
    vs._mutate_project(pid, make_ready)
    calls = []
    monkeypatch.setattr(vs, "export_project", lambda project_id, payload=None: (calls.append(project_id) or vs.get_project(project_id)))
    out = vs.auto_advance_project(pid)
    assert calls == [pid] and out["auto_produce"] is True
    # Turning auto mode off prevents the pipeline from exporting.
    vs._mutate_project(pid, lambda pr: pr.update({"auto_produce": False}))
    vs.auto_advance_project(pid)
    assert calls == [pid]
