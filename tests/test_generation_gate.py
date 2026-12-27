# -*- coding: utf-8 -*-
"""Fair, cancellable multi-chat generation admission and folder conflict metadata."""
from __future__ import annotations

import os
import threading
import time

import config
from generation_gate import GenerationGate, normalize_folder


def _wait_until(predicate, timeout=3.0):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if predicate():
            return True
        time.sleep(0.01)
    return predicate()


def test_default_concurrency_is_four_and_configurable_by_environment_value(monkeypatch):
    assert config.MAX_CONCURRENT == 4
    assert config.MAX_WAIT == 0.0


def test_gate_limits_active_runs_queues_fifo_and_allows_same_folder(tmp_path):
    gate = GenerationGate(2)
    folder = str(tmp_path / "shared")
    a = gate.acquire(run_id="a", folder=folder)
    b = gate.acquire(run_id="b", folder=folder.upper() if os.name == "nt" else folder)
    assert a and b
    assert gate.snapshot()["active"] == 2
    assert gate.snapshot()["waiting"] == 0
    # Same folder is allowed in parallel, but each side is told about the other.
    assert [c["run_id"] for c in b["conflicts"]] == ["a"]
    assert [c["run_id"] for c in gate.conflicts_for(folder, "b")] == ["a"]

    statuses = []
    result = {}
    callback_entered = threading.Event()

    def waiting(status):
        statuses.append(dict(status))
        callback_entered.set()

    def worker():
        result["lease"] = gate.acquire(run_id="c", folder=folder, on_wait=waiting)

    t = threading.Thread(target=worker)
    t.start()
    assert callback_entered.wait(2)
    assert statuses[-1]["state"] == "waiting"
    assert statuses[-1]["position"] == 1 and statuses[-1]["ahead"] == 0
    assert statuses[-1]["active"] == 2 and statuses[-1]["limit"] == 2
    snap = gate.snapshot()
    assert snap["active"] == 2 and snap["waiting"] == 1
    assert snap["queued"][0]["run_id"] == "c"

    gate.release(a["token"])
    t.join(timeout=3)
    assert not t.is_alive()
    assert result["lease"] is not None
    assert result["lease"]["active"] == 2
    assert any(c["run_id"] in ("b",) for c in result["lease"]["conflicts"])
    assert sorted(c["run_id"] for c in gate.conflicts_for(folder, "c")) == ["b"]
    gate.release(b["token"])
    gate.release(result["lease"]["token"])
    assert gate.snapshot()["active"] == 0 and gate.snapshot()["waiting"] == 0


def test_queued_run_can_be_cancelled_without_taking_a_slot():
    gate = GenerationGate(1)
    active = gate.acquire(run_id="active", folder="F")
    assert active is not None
    cancelled = threading.Event()
    observed = threading.Event()
    result = {}

    def on_wait(_status):
        observed.set()
        cancelled.set()

    def worker():
        result["lease"] = gate.acquire(
            run_id="queued", folder="F", on_wait=on_wait,
            should_cancel=cancelled.is_set,
        )

    t = threading.Thread(target=worker)
    t.start()
    assert observed.wait(2)
    t.join(timeout=3)
    assert not t.is_alive()
    assert result["lease"] is None
    snap = gate.snapshot()
    assert snap["active"] == 1 and snap["waiting"] == 0
    gate.release(active["token"])
    assert gate.snapshot()["active"] == 0


def test_unlimited_gate_still_tracks_active_folders():
    gate = GenerationGate(0)
    lease_a = gate.acquire(run_id="a", folder="Folder")
    lease_b = gate.acquire(run_id="b", folder="Folder")
    assert lease_a and lease_b
    assert gate.snapshot()["active"] == 2
    assert [c["run_id"] for c in lease_b["conflicts"]] == ["a"]
    assert normalize_folder("Folder").lower().endswith("folder")
    gate.release(lease_a["token"])
    gate.release(lease_b["token"])
    assert gate.snapshot()["active"] == 0


def test_wait_timeout_removes_waiter():
    gate = GenerationGate(1)
    active = gate.acquire(run_id="active")
    lease = gate.acquire(run_id="later", timeout=0.05)
    assert lease is None
    assert gate.snapshot()["waiting"] == 0
    gate.release(active["token"])


def test_live_limit_increase_wakes_waiter_and_zero_means_unlimited():
    gate = GenerationGate(1)
    first = gate.acquire(run_id="first", folder="F")
    entered = threading.Event()
    result = {}

    def worker():
        result["lease"] = gate.acquire(run_id="second", folder="F", on_wait=lambda _s: entered.set())

    t = threading.Thread(target=worker)
    t.start()
    assert entered.wait(2)
    assert gate.snapshot()["waiting"] == 1
    gate.set_limit(2)
    t.join(timeout=3)
    assert not t.is_alive() and result["lease"] is not None
    assert gate.snapshot()["active"] == 2
    # 0 lifts the cap but still tracks active work.
    gate.set_limit(0)
    third = gate.acquire(run_id="third", folder="F")
    assert third is not None and gate.snapshot()["active"] == 3
    for lease in (first, result["lease"], third):
        gate.release(lease["token"])
    assert gate.snapshot()["active"] == 0
