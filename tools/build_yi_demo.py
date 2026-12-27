# -*- coding: utf-8 -*-
"""Build the curated 120-second 医 demo in one Video Studio data directory.

Examples (run from the project root):
  python tools/build_yi_demo.py --no-render
  python tools/build_yi_demo.py --video-dir C:\\path\\to\\video-data

Paid cards (TTS + optional H3 atmosphere) are only CREATED, never approved.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

KFW = Path(__file__).resolve().parents[1]


def _scene_common(index, title, duration, start, purpose, visual_prompt, lines, on_screen, note, manim, video_prompt=""):
    sid = "sce_%02d" % index
    return {
        "id": sid, "index": index, "title": title, "purpose": purpose, "duration_sec": float(duration), "start_sec": float(start),
        "lines": [{"id": "s%d_l%d" % (index, j + 1), "cast_id": "narrator", "cast_name": "讲述者", "text": text}
                  for j, text in enumerate(lines)],
        "on_screen_text": on_screen, "visual_mode": "manim", "manim": manim,
        "visual_prompt": visual_prompt, "video_prompt": video_prompt, "image_prompt": "",
        "audio_cue": "", "teaching_note": note, "cast_ids": ["narrator"], "status": "planned",
        "generation": None, "keyframe_asset_id": None, "video_asset_ids": [],
    }


def build_plan():
    s1_manim = {
        "title": "医 · 一个字里的古人生活", "theme": "paper", "beats": [
            {"kind": "title", "kicker": "汉字溯源 · 120 秒字形叙事", "text": "一枚箭，为什么要住进容器？",
             "subtitle": "从「医」的字形说起", "weight": 0.72},
            {"kind": "glyph_evolution", "heading": "先看这个字", "stages": [
                {"image": "oracle-yi", "label": "甲骨文 · 医", "note": "一种常见的解释：箭与容器的会意"},
                {"glyph": "医", "label": "今天的「医」", "note": "矢在匚中，写作「医」"},
            ], "note": "一种常见的解释是：医，原指装弓箭的袋子。", "weight": 1.45},
        ],
    }
    s2_manim = {
        "title": "医 · 拆开一个字", "theme": "paper", "beats": [
            {"kind": "title", "kicker": "字形拆解", "text": "先把这个字，轻轻拆开", "subtitle": "外面的「匚」，里面的「矢」", "weight": 0.65},
            {"kind": "character", "heading": "「医」里面有什么？", "glyph": "医", "parts": [
                {"glyph": "匚", "label": "开口的容器", "note": "像一只可以盛放东西的匣子"},
                {"glyph": "矢", "label": "一支箭", "note": "箭尖、箭杆、箭羽"},
            ], "note": "一种常见的解释：医，原指装弓箭的袋子。", "weight": 1.4},
            {"kind": "glyph_evolution", "heading": "把箭收进容器", "stages": [
                {"glyph": "矢", "label": "一支箭", "note": "先看「矢」"},
                {"glyph": "医", "label": "矢在匚中", "note": "收进容器，成为一个字"},
            ], "note": "先有箭袋的画面，后来才有「医治」的含义。", "weight": 1.05},
            {"kind": "bullets", "heading": "记住两个部件", "items": [
                {"text": "匚 · 开口的容器", "note": "甲骨文「医」里的外框"},
                {"text": "矢 · 箭", "note": "箭尖、箭杆、箭羽"},
                {"text": "合起来：装弓箭的袋子", "note": "一种常见的解释"},
            ], "note": "字形是线索：先有画面，再有词义。", "weight": 1.0},
        ],
    }
    s3_manim = {
        "title": "醫 · 酒坛里的疗伤线索", "theme": "paper", "beats": [
            {"kind": "title", "kicker": "繁体 · 醫", "text": "一只酒坛，也走进了这个字", "subtitle": "醫 = 殹 + 酉", "weight": 0.7},
            {"kind": "character", "heading": "拆开繁体的「醫」", "glyph": "醫", "parts": [
                {"glyph": "酉", "label": "酒坛", "note": "一种常见的解释：酒辅助清洁伤口"},
                {"glyph": "殹", "label": "上面的部件", "note": "兼作声旁"},
            ], "note": "看字形：下面藏着一只酒坛。", "weight": 1.25},
            {"kind": "compare", "heading": "一个装箭，一个藏酒",
             "left": {"title": "简体 · 医", "text": "匚 + 矢 → 装弓箭的袋子", "tone": "accent"},
             "right": {"title": "繁体 · 醫", "text": "殹 + 酉 → 酒坛与疗伤", "tone": "accent"},
             "note": "一种常见的解释：酉（酒坛）与酒辅助清洁伤口有关。", "weight": 1.05},
        ],
    }
    s4_manim = {
        "title": "医 · 字形演变", "theme": "paper", "beats": [
            {"kind": "glyph_evolution", "heading": "字形怎样一路走来", "stages": [
                {"image": "oracle-yi", "label": "甲骨文 · 医", "note": "箭与容器的会意"},
                {"image": "seal-yi", "label": "小篆 · 医", "note": "线条圆转匀称"},
                {"image": "slip-yi", "label": "简帛 · 醫", "note": "下方出现「酉」"},
                {"glyph": "医", "label": "今 · 医", "note": "笔画简洁清晰"},
            ], "note": "每个字形独立写出，不把结构差异很大的字形硬做形状变形。", "weight": 1.2},
            {"kind": "glyph_evolution", "heading": "留住那条线索", "stages": [
                {"image": "oracle-yi", "label": "甲骨文 · 医", "note": "一支箭，收在容器里"},
                {"glyph": "医", "label": "今天的「医」", "note": "矢在匚中"},
            ], "note": "一种常见的解释：医，原指装弓箭的袋子。", "weight": 1.0},
        ],
    }
    s5_manim = {
        "title": "医 · 从箭袋到医治", "theme": "paper", "beats": [
            {"kind": "title", "kicker": "故事的开头", "text": "醫", "subtitle": "一只酒坛，藏着疗伤的线索", "weight": 0.85},
            {"kind": "title", "kicker": "回到今天", "text": "医", "subtitle": "从装箭的袋子，到今天的“医治”", "weight": 1.0},
        ],
    }
    scenes = [
        _scene_common(1, "钩子 · 一枚箭，住进一只容器", 15, 0,
                      "用“箭入容器”的字形画面抛出悬念，引出「医」的造字理据与“装箭的袋子”这一本义线索。",
                      "Manim 纸墨风字形叙事：从真实甲骨文「医」轮廓过渡到今天的「医」，展示箭与容器合成的画面。",
                      ["一枚箭，为什么要住进一只容器？古人把「矢」和「匚」放在一起，造出了「医」。一种常见的解释是：它原本指装弓箭的袋子。"],
                      "一枚箭，一只容器 → 医", "开场先给画面与悬念，不急着讲全部结论；可用 H3 氛围备选替换，但 Manim 钩子是默认主画面。", s1_manim,
                      "竹简、木案与一只古朴素面箭袋，一支木箭静置其间，晨光斜照，微尘浮动。固定镜头极缓推近，写实电影质感，无人物、无文字、无字幕、无水印。"),
        _scene_common(2, "字源拆解 · 匚是一只匣子，矢是一支箭", 45, 15,
                      "拆解「医」的两个部件，说明矢在匚中像装弓箭的袋子，并解释其本义与“医治”的区别。",
                      "Manim 纸墨风矢量字形拆解：大字「医」居中，外框「匚」与「矢」分别高亮，配甲骨文「医」字形与小标签。",
                      ["先别急着把它当成“医生”的“医”。让我们把这个字，轻轻拆开。外面这一笔弯弯的「匚」，像不像一只开口的匣子？里面站着一支「矢」，箭尖、箭杆、箭羽，清清楚楚。",
                       "一支箭，收在一只匣子里。一种常见的解释是：这正是古人说的“医”——装弓箭的袋子。所以，这个字最初的画面，和疗伤、治病并没有直接关系。它先记住了古人怎样收纳自己的武器。"],
                      "医 = 匚（容器） + 矢（箭）", "强调这是常见字源解释；不把「医」的本义直接等同于「医治」。", s2_manim),
        _scene_common(3, "繁体「醫」· 酒坛里的疗伤线索", 30, 60,
                      "引入繁体「醫」（殹 + 酉），解释「酉」像酒坛及酒辅助疗伤的常见解释，并与简体「医」对比。",
                      "Manim 纸墨风：大字「醫」与部件「酉」「殹」；酒坛形「酉」被强调；左右对比「医」与「醫」。",
                      ["后来，“医”常写作繁体的「醫」。上面是「殹」，下面是「酉」。「酉」在古文字里，像一只酒坛。一种常见的解释是：古人发现酒可以帮助清洁伤口，于是把酒坛放进了这个字里。",
                       "你看，今天的「医」和繁体的「醫」，一个装着箭，一个藏着酒坛。它们都在讲古人怎样对待伤痛。"],
                      "醫 = 殹 + 酉（酒坛）", "「酉」与酒辅助清洁伤口是常见解释；表述留有余地，不宣称唯一答案。", s3_manim),
        _scene_common(4, "字形演变 · 从甲骨文到今天", 20, 90,
                      "用分阶段独立书写的字形演变，看到「医」从甲骨文、小篆、简帛到今文字的形态线索；不使用结构差异大的字形硬做形状变形。",
                      "Manim 纸墨风四栏字形演变：甲骨文「医」→ 小篆「医」→ 简帛「醫」→ 今「医」，每个字形在独立卡片上逐形写出，以短停顿/叠化完成阶段转换。",
                      ["从甲骨文到小篆，再到简帛和今天的写法，字形在变，但“箭在容器里”的线索一直留着。今天，我们把它写作「医」。"],
                      "甲骨文 → 小篆 → 简帛 → 今「医」", "每个字形独立显现，中间用停顿/叠化；公开字形素材来源已写入项目说明。", s4_manim),
        _scene_common(5, "收束 · 一个字，两种目光", 10, 110,
                      "总结「医」的字义演变与两种字形线索，屏幕定格在「医」字上。",
                      "Manim 干净的定格字卡：先出现繁体「醫」的酒坛线索，再定格在大字「医」，柔和纸墨色收束。",
                      ["从装箭的袋子，到酒坛，再到今天的“医治”。一个字，藏着古人的生活。下次看到「医」，你会想起什么？"],
                      "医 · 从箭袋到医治", "最后定格在「医」字上，给观众留一秒钟回味。", s5_manim),
    ]
    return {
        "title": "医 · 从箭袋到医治",
        "logline": "一枚箭，收进容器，成了「医」；一只酒坛，走进繁体「醫」。用 120 秒，看懂一个字里藏着的古人生活。",
        "language": "zh-CN", "duration_sec": 120.0, "source": "curated", "status": "draft",
        "assumptions": [
            "本片以 120 秒、16:9、1920×1080、30fps 为目标；五段时长 15 / 45 / 30 / 20 / 10 秒，对应截图中的字形叙事流程。",
            "视觉主体全部由 Manim 在本地免费渲染：甲骨文、小篆、简帛使用内置公开字形素材，今文字用清晰矢量字；字形按阶段独立写出，不做结构差异大的形状硬变。",
            "旁白采用单一沉静的中文纪录片旁白；TTS 与可选 H3 氛围镜头为付费项目，已分别创建待批准卡片，未获批准不会调用任何 MiniMax 模型。",
            "H3 仅作为第一段“竹简与箭袋”的可选氛围备选，批准会替换第一段 Manim 钩子；默认先看五段 Manim 成片，需要写实氛围时再单独批准。",
            "字源采用谨慎的常见解释，统一使用“一种常见的解释是……”，不虚构具体年份或唯一发明者。",
        ],
        "unresolved_questions": [],
        "fact_check_notes": [
            "「医」的本义采用《说文解字》「盛弓弩矢器也。从匸从矢」的常见解释；片中统一用「匚」作开口容器示意，并保留“常见解释”的限定。",
            "繁体「醫」结构为「殹」+「酉」；「酉」像酒坛、酒辅助清洁伤口属于常见字源解释，避免说成唯一结论。",
            "甲骨文「医」轮廓取自 Li Qing-sheng & Bian Yu-lin《Oracle Bone Glyphs: Parametric Vector Dataset（v0.3）》（CC BY 4.0，经 hanzi-glyphs-svg 镜像，汉语宝典甲骨文频道）；小篆「医」、简帛「醫」来自 Wikimedia Commons 公共领域古文字形。",
            "如要补充具体年代、甲骨著录或“最早”等表述，请先核对权威字源词典；本片不使用绝对化说法。",
        ],
        "accuracy_checklist": [
            "Retain the hedge “一种常见的解释是……” for the arrow-bag origin and the wine-jar healing explanation.",
            "Verify 匚/匸 and 殹 component descriptions against a reputable dictionary before publishing.",
            "Keep attribution for the CC BY 4.0 oracle-bone glyph and Public Domain Wikimedia glyphs in the export credits.",
            "Do not add dates, “earliest”, or “only correct explanation” claims without checking a primary source.",
        ],
        "cast": [{
            "id": "narrator", "name": "讲述者", "role": "字形叙事旁白",
            "description": "沉静、清晰、有故事温度的纪录片式旁白；不扮演具体人物。",
            "voice_id": "Chinese (Mandarin)_Lyrical_Voice", "voice_label": "Lyrical Voice · 抒情旁白",
            "voice_style": "语速从容，字音清晰，在字形拆解的停顿处留白；有 storytelling 的温度，不夸张煽情。",
            "photo_suggested": False, "reference_asset_id": None, "reference_photo_note": "",
        }],
        "scenes": scenes,
        "music": {"direction": "安静、克制的古琴泛音与纸页感氛围，低速脉冲；留白多，不抢旁白与字形。", "volume": 0.08},
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--video-dir", default=os.environ.get("KFW_VIDEO_DIR") or str(Path.home() / ".kungfu" / "video"))
    ap.add_argument("--no-render", action="store_true", help="Create plan/cards only (for fast tests)")
    ap.add_argument("--name", default="医 · 从箭袋到医治（120秒 · Manim 字形叙事）")
    args = ap.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    os.environ["KFW_VIDEO_DIR"] = str(Path(args.video_dir).expanduser().resolve())
    sys.path.insert(0, str(KFW))
    import video_manim as vm
    import video_studio as vs

    before = {p["id"] for p in vs.list_projects()}
    brief = {
        "topic": "医 · 从箭袋到医治", "grade": "小学高年级及以上（亲子共看）", "language": "zh-CN", "duration_sec": 120,
        "objectives": "沿着「医」的字形线索，理解一种常见的字源解释：简体「医」由「匚」（容器）与「矢」（箭）组成，原指装弓箭的袋子；繁体「醫」下方有「酉」（酒坛），一种常见解释与酒辅助清洁伤口有关。能辨认字形部件与大致演变，并知道字源解释需要留有余地。",
        "style": "Manim 主导的“字形叙事”微纪录片：清晰的矢量字形、逐形书写与分阶段演变；可选 H3 只作竹简、箭袋与酒坛的氛围镜头，不承载字形信息。",
        "must_include": "五段式 120 秒：0–15s 箭入容器的钩子；15–60s 拆解「医」（矢+匚）与“装箭的容器”；60–90s 繁体「醫」（殹+酉）与酒坛解释、繁简对比；90–110s 从甲骨文、小篆、简帛到今文字的字形演变（逐字独立显现，不做形状硬变）；110–120s 收束定格在「医」。所有承载字形信息的主体画面由 Manim 本地渲染；事实表述使用“一种常见的解释是……”，不虚构年份。",
        "source_notes": "《说文解字》「医，盛弓弩矢器也。从匸从矢」；「醫」从酉，殹声，常见解释与酒辅助疗伤有关。古文字形素材：甲骨文「医」轮廓取自 Li Qing-sheng & Bian Yu-lin《Oracle Bone Glyphs: Parametric Vector Dataset (v0.3)》（CC BY 4.0，经 hanzi-glyphs-svg 镜像）；小篆「医」、简帛「醫」来自 Wikimedia Commons（Public Domain 古文字形）。成片前请由人复核。",
    }
    project = vs.create_project(name=args.name, template_id="builtin-edu-chinese", brief=brief, region="cn", lang="zh")
    pid = project["id"]
    print("created project", pid, flush=True)
    plan = build_plan()
    for s in plan["scenes"]:
        errs = vm.validate_spec(s["manim"], s["duration_sec"])
        if errs:
            raise SystemExit("invalid Manim scoreboard in scene %s: %s" % (s["index"], errs))
    saved = vs.save_plan(pid, plan, "Curated 120s 医 storyboard (Manim-led)")
    saved = vs.approve_plan(pid)
    print("approved plan:", saved["plan"]["title"], "| scenes", len(saved["plan"]["scenes"]), "| Manim count", saved["quote"]["manim_scene_count"], flush=True)
    if not args.no_render:
        prop = vs.create_proposal(pid, "batch_manim", {"quality": "standard", "source": "ui"})
        print("batch_manim card:", prop["title"], "|", prop["summary"], flush=True)
        vs.approve_proposal(pid, prop["id"])
        started = time.time()
        while time.time() - started < 420:
            time.sleep(2.0)
            cur = vs.get_project(pid)
            target = next(x for x in cur["proposals"] if x["id"] == prop["id"])
            job = next((j for j in cur["jobs"] if j["proposal_id"] == prop["id"]), {})
            if target["status"] in ("succeeded", "failed"):
                break
            done = sum(1 for i in job.get("items", []) if i["status"] == "succeeded")
            print("  rendering Manim:", done, "/", len(prop["params"]["items"]), flush=True)
        print("Manim batch:", target["status"], target.get("result"), "elapsed", round(time.time() - started, 1), flush=True)
        if target["status"] != "succeeded":
            raise SystemExit("Manim batch did not finish: %s" % target.get("result"))
    cur = vs.get_project(pid)
    tts = []
    for s in cur["plan"]["scenes"]:
        for line in s.get("lines") or []:
            if not line.get("id"):
                raise SystemExit("missing line id in %s" % s["id"])
            tts.append(vs.create_proposal(pid, "tts", {"scene_id": s["id"], "line_id": line["id"], "source": "ui"}))
    print("TTS cards created:", [(x["title"], x["cost"]["amount"]) for x in tts], flush=True)
    # Optional H3 atmosphere alternate for the hook only. It is a pending card, never auto-approved.
    hook = cur["plan"]["scenes"][0]
    h3 = vs.create_proposal(pid, "video", {
        "scene_id": hook["id"], "model": "MiniMax-H3", "resolution": "768P", "duration": 15, "ratio": "16:9",
        "prompt": hook["video_prompt"], "include_cast_refs": False, "generate_audio": False,
        "use_continuity": False, "source": "ui",
    })
    print("H3 atmosphere card:", h3["title"], "|", h3["cost"], "|", h3.get("warnings"), flush=True)
    final = vs.get_project(pid)
    print("FINAL", json.dumps({
        "id": pid, "name": final["name"], "plan_status": final["plan_status"], "duration": final["plan"]["duration_sec"],
        "scenes": [{"index": s["index"], "title": s["title"], "start": s["start_sec"], "duration": s["duration_sec"],
                    "mode": s.get("visual_mode"), "manim_rendered": bool(s.get("manim_render"))} for s in final["plan"]["scenes"]],
        "manim_rendered": sum(1 for s in final["plan"]["scenes"] if s.get("manim_render")),
        "pending": [{"kind": x["kind"], "title": x["title"], "cost": x["cost"]} for x in final["proposals"] if x["status"] == "pending"],
        "accounting": final.get("accounting") or [], "quote": {"total": final["quote"]["total_amount"], "currency": final["quote"]["currency"],
        "manim_savings": final["quote"]["manim_savings"], "pending_paid": round(sum(x["cost"]["amount"] for x in final["proposals"] if x["status"] == "pending"), 2)},
        "new": sorted({p["id"] for p in vs.list_projects()} - before),
    }, ensure_ascii=False, indent=2), flush=True)


if __name__ == "__main__":
    main()
