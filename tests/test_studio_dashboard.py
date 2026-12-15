# -*- coding: utf-8 -*-
"""Dashboard model, persistence and packaging tests for Data Studio.

The dashboard canvas itself is rendered by studio.js, but its persisted shape
and the demo workspace are validated here: layouts must be sane for the grid,
new canvas/widget style fields must survive a save/load round trip, and the
new layout asset must be shipped by the server and installer.
"""
import json
import re
from pathlib import Path

import studio_data
import studio_demo

ROOT = Path(__file__).resolve().parents[1]


def _rects(dashboard):
    canvas = dashboard.get("canvas") or {}
    cols = int(canvas.get("cols") or 12)
    rects = []
    for widget in dashboard.get("widgets") or []:
        layout = widget.get("layout") or {}
        rect = {
            "id": widget.get("id"),
            "x": float(layout.get("x", 0)),
            "y": float(layout.get("y", 0)),
            "w": float(layout.get("w", 1)),
            "h": float(layout.get("h", 1)),
            "cols": cols,
        }
        rects.append(rect)
    return rects


def _overlaps(a, b):
    return not (a["x"] + a["w"] <= b["x"] or b["x"] + b["w"] <= a["x"]
                or a["y"] + a["h"] <= b["y"] or b["y"] + b["h"] <= a["y"])


def test_demo_dashboard_layout_is_valid(tmp_path):
    state = studio_demo.ensure_demo(str(tmp_path), "en")["state"]
    dashboard = state["dashboards"][0]
    rects = _rects(dashboard)
    assert len(rects) == 11

    for rect in rects:
        assert rect["w"] >= 1 and rect["h"] >= 1, rect
        assert rect["x"] >= 0 and rect["y"] >= 0, rect
        assert rect["x"] + rect["w"] <= rect["cols"], rect
        assert rect["x"] == int(rect["x"]) and rect["y"] == int(rect["y"]), rect
        assert rect["w"] == int(rect["w"]) and rect["h"] == int(rect["h"]), rect

    for index, first in enumerate(rects):
        for second in rects[index + 1:]:
            assert not _overlaps(first, second), (first, second)


def test_dashboard_canvas_and_widget_style_round_trip(tmp_path):
    dashboard = {
        "id": "dash_custom",
        "name": "Custom dashboard",
        "description": "Board review",
        "canvas": {
            "cols": 16,
            "rowHeight": 64,
            "gap": 8,
            "pad": 12,
            "mode": "free",
            "compact": False,
            "background": "dots",
            "accent": "rose",
            "radius": 16,
            "shadow": True,
            "showHeaders": True,
            "fixedWidth": 1440,
        },
        "widgets": [
            {
                "id": "widget_kpi",
                "type": "kpi",
                "title": "Total premium",
                "queryId": "q1",
                "kpi": {
                    "field": "premium_m",
                    "agg": "sum",
                    "label": "Total premium",
                    "format": "currency",
                    "decimals": 0,
                    "prefix": "¥",
                    "suffix": "M",
                    "compare": {"field": "premium_ly", "agg": "sum", "mode": "percent", "label": "Last year"},
                    "sparkline": True,
                },
                "style": {
                    "accent": "blue",
                    "fill": "tint",
                    "align": "center",
                    "radius": 14,
                    "pad": 10,
                    "valueSize": 44,
                    "hideHeader": False,
                },
                "layout": {"x": 0.5, "y": 0.25, "w": 3.25, "h": 1.5},
            },
            {
                "id": "widget_chart",
                "type": "chart",
                "title": "Trend",
                "refId": "chart_1",
                "style": {"chartType": "line", "palette": "ocean", "showLegend": False, "showLabels": True},
                "layout": {"x": 4, "y": 0.5, "w": 7.5, "h": 5.75},
            },
        ],
    }
    state = {
        "sources": [],
        "queries": [],
        "pivots": [],
        "charts": [],
        "dashboards": [dashboard],
        "analyses": [],
        "automations": [],
        "settings": {},
    }

    studio_data.save_state(str(tmp_path), state)
    loaded = studio_data.load_state(str(tmp_path))["state"]
    stored = loaded["dashboards"][0]

    assert stored["canvas"] == dashboard["canvas"]
    assert stored["widgets"][0]["style"] == dashboard["widgets"][0]["style"]
    assert stored["widgets"][0]["kpi"] == dashboard["widgets"][0]["kpi"]
    assert stored["widgets"][0]["layout"] == dashboard["widgets"][0]["layout"]
    assert stored["widgets"][1]["style"] == dashboard["widgets"][1]["style"]
    assert stored["widgets"][1]["layout"] == dashboard["widgets"][1]["layout"]


def test_layout_asset_is_shipped_and_loaded_before_studio():
    assert (ROOT / "studio_layout.js").is_file()

    html = (ROOT / "index.html").read_text(encoding="utf-8")
    layout_pos = html.find('src="/studio_layout.js"')
    studio_pos = html.find('src="/studio.js"')
    assert layout_pos != -1 and studio_pos != -1
    assert layout_pos < studio_pos

    server = (ROOT / "server.py").read_text(encoding="utf-8")
    assert '"studio_layout.js"' in server

    installer = (ROOT / "installer" / "build.ps1").read_text(encoding="utf-8")
    assert "'studio_layout.js'" in installer


def test_chinese_dictionary_covers_dashboard_and_is_valid():
    text = (ROOT / "studio_zh.js").read_text(encoding="utf-8")
    body = text[text.index("{"):text.rindex("}") + 1]

    pairs = json.loads(body, object_pairs_hook=lambda items: items)
    keys = [key for key, _ in pairs]
    assert len(keys) == len(set(keys)), "duplicate translation keys"

    translations = dict(pairs)
    for key in (
        "Widget settings",
        "Dashboard settings",
        "Preview width",
        "Auto arrange",
        "Tidy",
        "Layout mode",
        "Apply",
        "No change",
        "Freeform — place anywhere",
        "Pull cards up to close vertical gaps",
        "Copy layout JSON",
    ):
        assert translations.get(key), key

    # Dashboard strings in the source should not accumulate obvious untranslated UI labels.
    source = (ROOT / "studio.js").read_text(encoding="utf-8")
    assert re.search(r'"Widget settings"', source)
