# -*- coding: utf-8 -*-
"""Persistent Python kernels backing the .ipynb notebook editor.

Each kernel is a small JSON-lines REPL subprocess (see notebook_driver.py): the parent writes
{"code": ...} and reads back {"ok", "stdout", "stderr", "result", "result_html", "images"}.
Variables/imports persist between cells, like a Jupyter kernel, until restart or timeout.
"""
import atexit
import json
import os
import queue
import subprocess
import sys
import threading
from pathlib import Path

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
DEFAULT_TIMEOUT = float(os.environ.get("LLM_NOTEBOOK_TIMEOUT", "120"))
_DRIVER = Path(__file__).with_name("notebook_driver.py")
_KERNELS = {}
_KERNELS_LOCK = threading.Lock()


def _resolve_interpreter(interpreter):
    """Return a usable Python executable path (fall back to the interpreter running the app)."""
    if interpreter:
        try:
            path = Path(interpreter).expanduser()
            if path.is_file():
                return str(path)
        except OSError:
            pass
    return sys.executable


def _error(message):
    return {"ok": False, "error": message, "stdout": "", "stderr": "", "result": None,
            "result_html": None, "images": [], "ename": "KernelError", "evalue": message}


class NotebookKernel:
    """One persistent Python process for a working folder."""

    def __init__(self, folder, interpreter=None):
        self.folder = str(Path(folder).resolve())
        self.interpreter = _resolve_interpreter(interpreter)
        self.proc = None
        self.lock = threading.Lock()
        self._queue = queue.Queue()
        self._reader = None
        self._start()

    def _start(self):
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        env["PYTHONUNBUFFERED"] = "1"
        env["MPLBACKEND"] = "Agg"
        self.proc = subprocess.Popen(
            [self.interpreter, "-u", str(_DRIVER)],
            cwd=self.folder,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            errors="replace",
            creationflags=CREATE_NO_WINDOW,
        )
        self._queue = queue.Queue()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    def _read_loop(self):
        try:
            for line in self.proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    self._queue.put(json.loads(line))
                except ValueError:
                    continue
        finally:
            try:
                self._queue.put(None)
            except Exception:
                pass

    @property
    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def execute(self, code, timeout=None):
        """Run one cell and return the driver's response (never raises for user-code errors)."""
        timeout = timeout or DEFAULT_TIMEOUT
        with self.lock:
            if not self.alive:
                self._start()
            try:
                self.proc.stdin.write(json.dumps({"code": code}, ensure_ascii=False) + "\n")
                self.proc.stdin.flush()
            except (OSError, ValueError) as e:
                self.stop()
                self._start()
                return _error("The Python kernel restarted after a communication error: %s" % e)
            try:
                resp = self._queue.get(timeout=timeout)
            except queue.Empty:
                self.stop()
                return _error("Execution timed out after %ds; the kernel was restarted." % int(timeout))
            if resp is None:
                self.stop()
                return _error("The Python kernel stopped unexpectedly (the cell may have called "
                              "os._exit or crashed).")
            if not isinstance(resp, dict):
                return _error("The Python kernel returned an invalid response.")
            return resp

    def restart(self):
        with self.lock:
            self.stop()
            self._start()

    def stop(self):
        proc = self.proc
        self.proc = None
        if proc is not None:
            try:
                proc.kill()
            except OSError:
                pass
            try:
                proc.wait(timeout=3)
            except Exception:
                pass


def get_kernel(folder, interpreter=None):
    """Return (creating if needed) the kernel for a working folder."""
    folder = str(Path(folder).resolve())
    with _KERNELS_LOCK:
        kernel = _KERNELS.get(folder)
        if kernel is None:
            kernel = NotebookKernel(folder, interpreter)
            _KERNELS[folder] = kernel
        return kernel


def run_code(folder, code, interpreter=None, timeout=None):
    return get_kernel(folder, interpreter).execute(code, timeout=timeout)


def restart_kernel(folder):
    folder = str(Path(folder).resolve())
    with _KERNELS_LOCK:
        kernel = _KERNELS.pop(folder, None)
    if kernel is not None:
        kernel.stop()
    return True


def shutdown_all():
    with _KERNELS_LOCK:
        kernels = list(_KERNELS.values())
        _KERNELS.clear()
    for kernel in kernels:
        kernel.stop()


atexit.register(shutdown_all)
