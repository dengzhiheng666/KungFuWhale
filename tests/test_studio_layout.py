# -*- coding: utf-8 -*-
"""Unit tests for the Data Studio dashboard layout engine (studio_layout.js).

The layout engine is intentionally DOM-free so the same code that positions
dashboard cards in the browser can be exercised from Node here: clamping,
collision handling, compaction, freeform mode, auto arrangement and the
percentage/pixel placement used by both the canvas and HTML export.
"""
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
LAYOUT = ROOT / "studio_layout.js"
NODE = shutil.which("node")

pytestmark = pytest.mark.skipif(
    not NODE or not LAYOUT.is_file(),
    reason="Node.js and studio_layout.js are required for layout engine tests",
)


def run_layout(script):
    env = dict(os.environ)
    env["STUDIO_LAYOUT"] = str(LAYOUT)
    proc = subprocess.run(
        [NODE, "-e", script],
        capture_output=True,
        text=True,
        env=env,
        timeout=60,
    )
    assert proc.returncode == 0, proc.stderr or proc.stdout
    assert "layout ok" in proc.stdout


def test_canvas_and_tile_normalization():
    run_layout(r"""
const assert = require("assert");
const L = require(process.env.STUDIO_LAYOUT);

const canvas = L.normalizeCanvas({ cols: 99, rowHeight: 10, gap: 99, pad: -5, mode: "wat", compact: 0 });
assert.strictEqual(canvas.cols, 12);
assert.strictEqual(canvas.rowHeight, 40);
assert.strictEqual(canvas.gap, 28);
assert.strictEqual(canvas.pad, 0);
assert.strictEqual(canvas.mode, "grid");
assert.strictEqual(canvas.compact, true);
assert.strictEqual(L.normalizeCanvas({ cols: 24 }).cols, 24);

let tile = L.normalizeTile({ x: -3, y: -1, w: 99, h: 99 }, canvas, "chart");
assert.deepStrictEqual([tile.x, tile.y, tile.w, tile.h], [0, 0, 12, 60]);

// Width is clamped first, then x so a 6-column card at x=11 moves left instead of shrinking.
tile = L.normalizeTile({ x: 11, w: 6 }, canvas, "chart");
assert.deepStrictEqual([tile.x, tile.w], [6, 6]);

const free = L.normalizeCanvas({ mode: "free" });
tile = L.normalizeTile({ x: 2.13, y: 1.26, w: 3.31, h: 2.22 }, free, "chart");
assert.deepStrictEqual([tile.x, tile.y, tile.w, tile.h], [2.15, 1.25, 3.3, 2.2]);

assert.deepStrictEqual(L.defaultSize("kpi", 12), { w: 3, h: 2 });
assert.deepStrictEqual(L.defaultSize("chart", 24), { w: 12, h: 4 });
assert.deepStrictEqual(L.defaultSize("pivot", 12), { w: 12, h: 4 });
console.log("layout ok");
""")


def test_compaction_push_down_and_freeform():
    run_layout(r"""
const assert = require("assert");
const L = require(process.env.STUDIO_LAYOUT);
const canvas = L.normalizeCanvas({});

const overlap = [
  { id: "a", x: 0, y: 0, w: 6, h: 4 },
  { id: "b", x: 3, y: 2, w: 6, h: 4 },
];

// Compaction pulls cards up and never leaves overlaps.
const compacted = L.compact(overlap, 12);
assert.strictEqual(L.collides(compacted.filter((tile) => tile.id !== "b"), compacted.find((tile) => tile.id === "b")), false);
assert.strictEqual(compacted.find((tile) => tile.id === "b").y, 4);

// Non-compacting canvases keep the dragged card and push the others down.
const pushed = L.pushDown(overlap, "b", 12);
assert.deepStrictEqual(
  [pushed.find((tile) => tile.id === "b").y, pushed.find((tile) => tile.id === "a").y],
  [2, 6]
);
assert.strictEqual(pushed.find((tile) => tile.id === "a").x, 0);

const settled = L.settle(overlap, "b", canvas);
assert.strictEqual(settled.find((tile) => tile.id === "b").y, 4);
assert.strictEqual(L.collides(settled.filter((tile) => tile.id !== "a"), settled.find((tile) => tile.id === "a")), false);

const loose = L.normalizeCanvas({ compact: false });
const pushed2 = L.settle(overlap, "b", loose);
assert.strictEqual(pushed2.find((tile) => tile.id === "b").y, 2);
assert.ok(pushed2.find((tile) => tile.id === "a").y >= 6);

// Freeform keeps both positions and allows overlap.
const free = L.normalizeCanvas({ mode: "free" });
const freeTiles = L.settle([
  { id: "a", x: 0, y: 0, w: 4, h: 3 },
  { id: "b", x: 2, y: 1, w: 4, h: 3 },
], "b", free);
assert.deepStrictEqual([freeTiles[0].y, freeTiles[1].y], [0, 1]);
console.log("layout ok");
""")


def test_arrangement_slots_scaling_and_rows():
    run_layout(r"""
const assert = require("assert");
const L = require(process.env.STUDIO_LAYOUT);

const arranged = L.autoArrange([
  { id: "a", x: 0, y: 0, w: 6, h: 3 },
  { id: "b", x: 0, y: 0, w: 6, h: 5 },
  { id: "c", x: 0, y: 0, w: 4, h: 2 },
], 12);
assert.deepStrictEqual(arranged.map((tile) => [tile.x, tile.y]), [[0, 0], [6, 0], [0, 5]]);

const slot = L.findFreeSlot([{ id: "a", x: 0, y: 0, w: 12, h: 4 }], 3, 2, 12);
assert.deepStrictEqual(slot, { x: 0, y: 4, w: 3, h: 2 });

const scaled = L.scaleTile({ id: "a", x: 3, y: 1, w: 6, h: 4 }, 12, 24, "grid");
assert.deepStrictEqual([scaled.x, scaled.w], [6, 12]);

// A 16-column canvas rows are integral and the canvas grows with content.
assert.strictEqual(L.canvasRows([{ x: 0, y: 2, w: 3, h: 2 }]), 6);
assert.strictEqual(L.canvasRows([{ x: 0, y: 10, w: 3, h: 2 }]), 12);
assert.strictEqual(L.canvasHeight([{ x: 0, y: 0, w: 12, h: 8 }], L.normalizeCanvas({})), 630);
console.log("layout ok");
""")


def test_css_and_pixel_placement():
    run_layout(r"""
const assert = require("assert");
const L = require(process.env.STUDIO_LAYOUT);
const canvas = L.normalizeCanvas({});

const parts = L.placementParts({ x: 1, y: 2, w: 4, h: 3 }, canvas);
assert.strictEqual(parts.left, "calc(8.3333% + 0.833px)");
assert.strictEqual(parts.width, "calc(33.3333% - 6.667px)");
assert.strictEqual(parts.top, "160px");
assert.strictEqual(parts.height, "230px");

const rect = L.toPixels({ x: 1, y: 2, w: 4, h: 3 }, canvas, 1000);
assert.ok(Math.abs(rect.left - 84.1667) < 0.01, String(rect.left));
assert.ok(Math.abs(rect.width - 326.6667) < 0.01, String(rect.width));
assert.strictEqual(rect.top, 160);
assert.strictEqual(rect.height, 230);

const free = L.normalizeCanvas({ mode: "free", rowHeight: 64, gap: 8, cols: 16 });
const freeParts = L.placementParts({ x: 1.5, y: 0.5, w: 3.25, h: 1.5 }, free);
assert.ok(freeParts.left.startsWith("calc(9.375%"), freeParts.left);
assert.strictEqual(freeParts.top, "36px");
assert.strictEqual(freeParts.height, "100px");
console.log("layout ok");
""")
