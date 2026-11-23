# -*- coding: utf-8 -*-
"""Tests for the persistent notebook kernel (spawns real Python subprocesses)."""
import notebook


def test_kernel_execution_persists_state(tmp_path):
    kernel = notebook.NotebookKernel(str(tmp_path))
    try:
        r = kernel.execute("x = 41\nprint('hello')")
        assert r["ok"] is True
        assert "hello" in r["stdout"]

        r = kernel.execute("x + 1")
        assert r["ok"] is True
        assert r["result"] == "42"

        r = kernel.execute("1/0")
        assert r["ok"] is False
        assert r["ename"] == "ZeroDivisionError"
        assert "division by zero" in (r.get("evalue") or "")
        assert "ZeroDivisionError" in r["stderr"]

        r = kernel.execute("x")
        assert r["ok"] is True and r["result"] == "41"
    finally:
        kernel.stop()


def test_kernel_restart_clears_state(tmp_path):
    kernel = notebook.NotebookKernel(str(tmp_path))
    try:
        kernel.execute("y = 5")
        kernel.restart()
        r = kernel.execute("y")
        assert r["ok"] is False
        assert "NameError" in r["stderr"]
    finally:
        kernel.stop()


def test_runner_registry_and_restart(tmp_path):
    r = notebook.run_code(str(tmp_path), "print(123)")
    assert r["ok"] is True and "123" in r["stdout"]
    assert notebook.restart_kernel(str(tmp_path)) is True
    r = notebook.run_code(str(tmp_path), "print(456)")
    assert r["ok"] is True and "456" in r["stdout"]
    notebook.shutdown_all()
