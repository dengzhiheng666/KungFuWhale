# -*- coding: utf-8 -*-
"""Insurance demo generator tests."""
import sqlite3
from pathlib import Path

import studio_demo


def test_demo_generates_full_workspace(tmp_path):
    data = studio_demo.ensure_demo(str(tmp_path), "zh")
    state = data["state"]

    assert data["rowCount"] == 1440
    assert len(state["sources"]) == 4
    assert [source["tableCount"] for source in state["sources"]] == [2, 4, 4, 2]
    assert all(Path(path).is_file() for path in data["dbPaths"].values())
    assert len(state["queries"]) == 7
    assert len(state["pivots"]) == 3
    assert len(state["charts"]) == 5
    assert len(state["dashboards"]) == 1
    assert len(state["analyses"]) == 1
    assert len(state["automations"]) == 1
    assert state["sources"][0]["kind"] == "sqlite"

    # Every saved query is valid read-only SQL against the generated database.
    conn = sqlite3.connect(data["dbPath"])
    try:
        for query in state["queries"]:
            rows = conn.execute(query["sql"]).fetchall()
            assert rows, query["id"]
    finally:
        conn.close()

    # Dashboard references real assets.
    pivot_ids = {p["id"] for p in state["pivots"]}
    chart_ids = {c["id"] for c in state["charts"]}
    for widget in state["dashboards"][0]["widgets"]:
        if widget["type"] == "pivot":
            assert widget["refId"] in pivot_ids
        if widget["type"] == "chart":
            assert widget["refId"] in chart_ids

    # The distribution database carries the many-to-many product x channel bridge.
    dist = sqlite3.connect(data["dbPaths"]["distribution"])
    try:
        assert dist.execute("SELECT COUNT(*) FROM product_channels").fetchone()[0] == 24
        assert dist.execute("SELECT COUNT(*) FROM product_catalog").fetchone()[0] == 6
        assert dist.execute("SELECT COUNT(*) FROM channels").fetchone()[0] == 4
    finally:
        dist.close()

    analysis = state["analyses"][0]
    assert len(analysis["sections"]) == 6
    assert all(section["content"] for section in analysis["sections"])
    assert "执行摘要" in [section["title"] for section in analysis["sections"]]

    automation = state["automations"][0]
    assert automation["trigger"]["type"] == "monthly"
    assert automation["steps"]
    assert automation["enabled"] is False


def test_demo_english_variant_and_reuse(tmp_path):
    zh = studio_demo.ensure_demo(str(tmp_path), "zh")
    en = studio_demo.ensure_demo(str(tmp_path), "en")

    assert en["lang"] == "en"
    assert en["state"]["sources"][0]["name"] == "Insurance sales 2025 (demo)"
    assert en["state"]["sources"][1]["name"] == "Customer 360 (demo)"
    assert en["state"]["sources"][2]["name"] == "Distribution master (demo)"
    assert en["state"]["sources"][3]["name"] == "Service operations (demo)"
    assert en["state"]["analyses"][0]["sections"][0]["title"] == "Executive summary"
    assert "2025 headline" in en["state"]["analyses"][0]["sections"][0]["content"]
    assert zh["dbPath"] != en["dbPath"]

    # A second call reuses the generated databases.
    again = studio_demo.ensure_demo(str(tmp_path), "zh")
    assert again["dbPath"] == zh["dbPath"]
    assert again["dbPaths"] == zh["dbPaths"]
    assert again["rowCount"] == 1440
