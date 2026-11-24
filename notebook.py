# -*- coding: utf-8 -*-
"""Persistent Python kernels backing the .ipynb notebook editor.

Each kernel is a small JSON-lines REPL subprocess (see notebook_driver.py): the parent writes
{"code": ...} and reads back incremental {"type": "stream"} events followed by one final
{"ok", "stdout", "stderr", "result", "result_html", "images", ...} message. A running cell can be
interrupted with {"interrupt": true}. Variables/imports persist between cells, like a Jupyter
kernel, until restart or timeout.
"""
import atexit
import json
import os
import queue
import subprocess
import sys
import threading
import time
from pathlib import Path

CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0) if os.name == "nt" else 0
DEFAULT_TIMEOUT = float(os.environ.get("LLM_NOTEBOOK_TIMEOUT", "120"))
# After an interrupt request, how long to wait for the cell to stop before killing the kernel.
INTERRUPT_GRACE = 3.0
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


def _error(message, ename="KernelError"):
    return {"ok": False, "error": message, "stdout": "", "stderr": "", "result": None,
            "result_html": None, "images": [], "ename": ename, "evalue": message}


class NotebookKernel:
    """One persistent Python process for a working folder."""

    def __init__(self, folder, interpreter=None):
        self.folder = str(Path(folder).resolve())
        self.interpreter = _resolve_interpreter(interpreter)
        self.proc = None
        self.lock = threading.Lock()
        self._write_lock = threading.Lock()
        self._queue = queue.Queue()
        self._reader = None
        self._executing = False
        self._exec_id = 0
        self._killed_by_interrupt = False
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
            env=env,
            creationflags=CREATE_NO_WINDOW,
        )
        self._queue = queue.Queue()
        # Bind the reader to this process/queue so a stale reader from a killed process can never
        # post its EOF marker into the queue of the restarted kernel.
        self._reader = threading.Thread(target=self._read_loop, args=(self.proc, self._queue), daemon=True)
        self._reader.start()

    @staticmethod
    def _read_loop(proc, q):
        try:
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    q.put(json.loads(line))
                except ValueError:
                    continue
        finally:
            try:
                q.put(None)
            except Exception:
                pass

    @property
    def alive(self):
        return self.proc is not None and self.proc.poll() is None

    def _write(self, payload):
        with self._write_lock:
            proc = self.proc
            if proc is None or proc.stdin is None:
                raise OSError("kernel is not running")
            proc.stdin.write(json.dumps(payload, ensure_ascii=False) + "\n")
            proc.stdin.flush()

    def execute(self, code, timeout=None, on_event=None):
        """Run one cell and return the driver's final response (never raises for user-code errors).

        `on_event(event)` is called for every incremental {"type": "stream" | "display" |
        "execute_result", ...} event.
        """
        timeout = timeout or DEFAULT_TIMEOUT
        with self.lock:
            if not self.alive:
                self._start()
            self._killed_by_interrupt = False
            try:
                self._write({"code": code})
            except (OSError, ValueError) as e:
                self.stop()
                self._start()
                return _error("The Python kernel restarted after a communication error: %s" % e)
            self._exec_id += 1
            self._executing = True
            deadline = time.monotonic() + timeout
            try:
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        self.stop()
                        return _error("Execution timed out after %ds; the kernel was restarted." % int(timeout))
                    try:
                        resp = self._queue.get(timeout=remaining)
                    except queue.Empty:
                        continue
                    if resp is None:
                        self.stop()
                        if self._killed_by_interrupt:
                            return _error("The cell did not respond to the interrupt, so the kernel was "
                                          "restarted (variables were cleared).", ename="KeyboardInterrupt")
                        return _error("The Python kernel stopped unexpectedly (the cell may have called "
                                      "os._exit or crashed).")
                    if not isinstance(resp, dict):
                        return _error("The Python kernel returned an invalid response.")
                    if resp.get("type") in ("stream", "display", "execute_result"):
                        if on_event is not None:
                            try:
                                on_event(resp)
                            except Exception:
                                pass
                        continue
                    return resp
            finally:
                self._executing = False

    @property
    def executing(self):
        return self._executing

    def interrupt(self, grace=None):
        """Ask the running cell to stop (KeyboardInterrupt). Returns False when nothing is running.

        If the cell ignores the interrupt for `grace` seconds the kernel process is killed; the
        pending execute() then returns a KeyboardInterrupt error and the next run starts fresh.
        """
        if not self._executing:
            return False
        exec_id = self._exec_id
        try:
            self._write({"interrupt": True})
        except (OSError, ValueError):
            pass
        grace = INTERRUPT_GRACE if grace is None else grace

        def _force():
            if self._executing and self._exec_id == exec_id:
                self._killed_by_interrupt = True
                self.stop()

        timer = threading.Timer(grace, _force)
        timer.daemon = True
        timer.start()
        return True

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


def run_code(folder, code, interpreter=None, timeout=None, on_event=None):
    return get_kernel(folder, interpreter).execute(code, timeout=timeout, on_event=on_event)


def interrupt_kernel(folder):
    """Interrupt the running cell of a folder's kernel. Returns True when a cell was running."""
    folder = str(Path(folder).resolve())
    with _KERNELS_LOCK:
        kernel = _KERNELS.get(folder)
    if kernel is None:
        return False
    return kernel.interrupt()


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
