# -*- coding: utf-8 -*-
"""Tests for the Data Studio chart engine (studio_charts.js).

The pure helpers (layout, statistics, formatting) are DOM-free, so they run in Node; drawing itself
is verified in the browser. The asset wiring tests make sure the engine is shipped and loaded
before studio.js, which depends on it.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CHARTS = ROOT / "studio_charts.js"
NODE = shutil.which("node")


def test_chart_engine_asset_is_shipped_and_loaded_before_studio():
    assert CHARTS.is_file()

    html = (ROOT / "index.html").read_text(encoding="utf-8")
    charts_pos = html.find('src="/studio_charts.js"')
    studio_pos = html.find('src="/studio.js"')
    assert charts_pos != -1 and studio_pos != -1
    assert charts_pos < studio_pos

    server = (ROOT / "server.py").read_text(encoding="utf-8")
    assert server.count('"studio_charts.js"') >= 1 and "/studio_charts.js" in server

    installer = (ROOT / "installer" / "build.ps1").read_text(encoding="utf-8")
    assert "'studio_charts.js'" in installer


def test_ai_chart_types_match_engine_types():
    import re

    import studio_ai

    source = CHARTS.read_text(encoding="utf-8")
    block = source[source.index("var TYPES = ["):source.index("var TYPE_MAP")]
    engine_types = re.findall(r'\{ id: "([a-z0-9]+)", label:', block)
    assert set(engine_types) == set(studio_ai.CHART_TYPES)


@pytest.mark.skipif(not NODE or not CHARTS.is_file(), reason="Node.js is required for chart engine tests")
def test_chart_helpers():
    script = r"""
const assert = require("assert");
require(process.env.STUDIO_CHARTS);
const SC = globalThis.StudioCharts;
const I = SC._internals;

// Treemap layout fills the rectangle exactly and never overlaps.
const items = [60, 25, 10, 5].map((v) => ({ value: v, area: v / 100 * 400 * 200 }));
const cells = I.squarify(items, 0, 0, 400, 200);
assert.strictEqual(cells.length, 4);
const area = cells.reduce((a, c) => a + c.w * c.h, 0);
assert(Math.abs(area - 400 * 200) < 1e-6, "treemap area " + area);
cells.forEach((c) => { assert(c.x >= -1e-9 && c.y >= -1e-9 && c.x + c.w <= 400 + 1e-6 && c.y + c.h <= 200 + 1e-6); });

// Quartiles (box plot) use linear interpolation.
assert.strictEqual(I.quantile([1, 2, 3, 4, 5], 0.5), 3);
assert.strictEqual(I.quantile([1, 2, 3, 4], 0.25), 1.75);

// Nice axis ticks include the data range and use round steps.
const t = SC.niceTicks(0, 97, 5);
assert.deepStrictEqual([t.min, t.max], [0, 100]);
assert.deepStrictEqual(t.ticks, [0, 20, 40, 60, 80, 100]);

// Lines break at missing values instead of plotting them as zero.
const d = I.linePath([{ x: 0, y: 0 }, { x: 1, y: 1 }, null, { x: 3, y: 3 }, { x: 4, y: 4 }], false);
assert.strictEqual((d.match(/M/g) || []).length, 2);

// Number formats.
const fmt = I.formatter({ valueFormat: "currency" });
assert.strictEqual(fmt.axis(1500000), "$1.5M");
assert.strictEqual(I.formatter({ valueFormat: "percent" }).axis(42), "42%");
assert.strictEqual(I.formatter({}).axis(null), "");

// Every chart type exposes an icon and a hint.
SC.TYPES.forEach((type) => { assert(type.label && type.hint && type.group, type.id); assert(SC.typeIcon(type.id).includes("<svg")); });
assert.strictEqual(SC.TYPES.length, 20);
console.log("charts ok");
"""
    env = dict(os.environ)
    env["STUDIO_CHARTS"] = str(CHARTS)
    proc = subprocess.run([NODE, "-e", script], capture_output=True, text=True, env=env, timeout=60)
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "charts ok" in proc.stdout
