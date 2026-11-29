# -*- coding: utf-8 -*-
"""JSON-lines REPL driver for the app's .ipynb notebook editor.

The parent process writes one JSON object per line to stdin and reads one JSON object per line
from stdout. Variables/imports persist between requests (a small Jupyter-like kernel).

Requests:
  {"code": "..."}      run a cell
  {"interrupt": true}  raise KeyboardInterrupt in the running cell (ignored when idle)

Responses while a cell runs:
  {"type": "stream", "name": "stdout"|"stderr", "text": "..."}   incremental output
  {"type": "display", "data": {mime: value}}                     display()/plt.show()/figures
  {"type": "execute_result", "data": {mime: value}}              value of the last expression
and exactly one final message per cell:
  {"type": "result", "ok", "stdout", "stderr", "result", "result_html", "result_data",
   "images", "displays", "ename", "evalue", "traceback"}

Rich output follows Jupyter: objects with _repr_png_/_repr_svg_/_repr_html_/... (PIL images,
IPython.display objects, pandas) render richly, display() is available, and matplotlib figures
are shown inline (plt.show() or at the end of the cell). Cell/line magics and other languages
(%%html, %%bash, %%script node, %%sql, !cmd, %pip ...) are implemented in notebook_magics.py.
"""
import ast
import base64
import importlib.abc
import io
import json
import os
import queue
import signal
import sys
import threading
import traceback

# Plots must render off-screen: a GUI backend (e.g. TkAgg) would block plt.show() forever.
os.environ["MPLBACKEND"] = "Agg"

_OUT_LOCK = threading.Lock()
_STATE_LOCK = threading.Lock()
_executing = False
_PROTOCOL_OUT = sys.stdout
# Per-cell state: the stdout/stderr writers and the display bundles emitted so far.
_CELL = {"writers": (), "displays": None}
_MAGICS = None  # notebook_magics.Magics, created in main()

_MIME_METHODS = (
    ("image/png", "_repr_png_"),
    ("image/jpeg", "_repr_jpeg_"),
    ("image/svg+xml", "_repr_svg_"),
    ("text/html", "_repr_html_"),
    ("text/markdown", "_repr_markdown_"),
    ("text/latex", "_repr_latex_"),
    ("application/json", "_repr_json_"),
)


def _matplotlib_figure(obj):
    mod = sys.modules.get("matplotlib.figure")
    return obj if (mod is not None and isinstance(obj, mod.Figure)) else None


def _figure_png(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", bbox_inches="tight")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def _close_figure(fig):
    plt = sys.modules.get("matplotlib.pyplot")
    if plt is not None:
        try:
            plt.close(fig)
        except Exception:
            pass


def _mime_value(mime, value):
    if isinstance(value, tuple):  # (data, metadata) form of _repr_*_
        value = value[0] if value else None
    if value is None:
        return None
    if mime in ("image/png", "image/jpeg"):
        if isinstance(value, (bytes, bytearray)):
            return base64.b64encode(bytes(value)).decode("ascii")
        return str(value)
    if mime == "application/json":
        try:
            json.dumps(value)
            return value
        except Exception:
            return None
    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    return str(value)


def _mimebundle(obj):
    """Build a Jupyter-style MIME bundle {mime: data} for an object (always has text/plain)."""
    data = {}
    if isinstance(obj, type):  # classes expose _repr_*_ as unbound functions
        obj_methods = None
    else:
        obj_methods = obj
    fig = _matplotlib_figure(obj)
    if fig is not None:
        try:
            data["image/png"] = _figure_png(fig)
        except Exception:
            pass
        # Shown now, so the end-of-cell figure capture must not show it a second time.
        _close_figure(fig)
    if obj_methods is not None:
        method = getattr(obj_methods, "_repr_mimebundle_", None)
        if callable(method):
            try:
                bundle = method()
                if isinstance(bundle, tuple):
                    bundle = bundle[0] if bundle else None
                if isinstance(bundle, dict):
                    for mime, value in bundle.items():
                        value = _mime_value(mime, value)
                        if value is not None:
                            data.setdefault(mime, value)
            except Exception:
                pass
        for mime, name in _MIME_METHODS:
            if mime in data or (mime == "image/jpeg" and "image/png" in data):
                continue
            method = getattr(obj_methods, name, None)
            if not callable(method):
                continue
            try:
                value = _mime_value(mime, method())
            except Exception:
                value = None
            if value is not None:
                data[mime] = value
    try:
        data["text/plain"] = repr(obj)
    except Exception:
        data["text/plain"] = "<unrepresentable value>"
    return data


def _flush_writers():
    for writer in _CELL["writers"]:
        try:
            writer.flush()
        except Exception:
            pass


def _emit(kind, bundle):
    """Send a display / execute_result bundle, after any pending text so the order is kept."""
    _flush_writers()
    if kind == "display" and _CELL["displays"] is not None:
        _CELL["displays"].append(bundle)
    _send({"type": kind, "data": bundle})


def display(*objs, **kwargs):
    """Jupyter's display(): render each object below the cell (also replaces IPython's)."""
    raw = kwargs.get("raw")
    for obj in objs:
        if raw and isinstance(obj, dict):
            bundle = {k: v for k, v in ((m, _mime_value(m, v)) for m, v in obj.items()) if v is not None}
            bundle.setdefault("text/plain", "")
        else:
            bundle = _mimebundle(obj)
        _emit("display", bundle)


def _show_figures(*_args, **_kwargs):
    """Inline replacement for plt.show(): emit every open figure as an image, then close it."""
    plt = sys.modules.get("matplotlib.pyplot")
    if plt is None:
        return
    for num in list(plt.get_fignums()):
        try:
            fig = plt.figure(num)
            _emit("display", {"image/png": _figure_png(fig), "text/plain": repr(fig)})
        except Exception:
            pass
        try:
            plt.close(num)
        except Exception:
            pass


def _patch_pyplot(module):
    module.show = _show_figures


def _patch_ipython_display(module):
    if hasattr(module, "display"):
        module.display = display


_POST_IMPORT_HOOKS = {
    "matplotlib.pyplot": _patch_pyplot,
    "IPython.core.display_functions": _patch_ipython_display,  # IPython >= 7.23
    "IPython.core.display": _patch_ipython_display,            # older IPython
}


class _HookedLoader(importlib.abc.Loader):
    def __init__(self, loader, hook):
        self._loader = loader
        self._hook = hook

    def create_module(self, spec):
        return self._loader.create_module(spec)

    def exec_module(self, module):
        self._loader.exec_module(module)
        try:
            self._hook(module)
        except Exception:
            pass

    def __getattr__(self, name):
        return getattr(self._loader, name)


class _PostImportFinder(importlib.abc.MetaPathFinder):
    """Patch selected modules right after they are imported (plt.show, IPython display)."""

    def find_spec(self, name, path=None, target=None):
        hook = _POST_IMPORT_HOOKS.get(name)
        if hook is None:
            return None
        for finder in sys.meta_path:
            if finder is self or not hasattr(finder, "find_spec"):
                continue
            spec = finder.find_spec(name, path, target)
            if spec is not None:
                if spec.loader is not None and hasattr(spec.loader, "exec_module"):
                    spec.loader = _HookedLoader(spec.loader, hook)
                return spec
        return None


def _send(payload):
    try:
        line = json.dumps(payload, ensure_ascii=False)
    except Exception:
        if payload.get("type") == "result":
            line = json.dumps({"type": "result", "ok": False, "stdout": "", "stderr": "Unserializable output",
                               "result": None, "result_html": None, "images": [], "displays": [],
                               "ename": "Error", "evalue": "Unserializable output", "traceback": ""})
        else:
            line = json.dumps({"type": "stream", "name": "stderr", "text": "[unserializable output dropped]\n"})
    with _OUT_LOCK:
        _PROTOCOL_OUT.write(line + "\n")
        _PROTOCOL_OUT.flush()


class _StreamWriter(io.TextIOBase):
    """File-like object that keeps the full text and forwards it to the parent incrementally."""

    def __init__(self, name):
        super().__init__()
        self.name = name
        self._full = []
        self._pending = []
        self._pending_len = 0
        self._lock = threading.Lock()

    @property
    def encoding(self):
        return "utf-8"

    def writable(self):
        return True

    def isatty(self):
        return False

    def write(self, s):
        if not isinstance(s, str):
            s = str(s)
        if not s:
            return 0
        with self._lock:
            self._full.append(s)
            self._pending.append(s)
            self._pending_len += len(s)
            urgent = "\n" in s or "\r" in s or self._pending_len >= 4096
        if urgent:
            self.flush()
        return len(s)

    def flush(self):
        with self._lock:
            if not self._pending:
                return
            text = "".join(self._pending)
            self._pending = []
            self._pending_len = 0
        _send({"type": "stream", "name": self.name, "text": text})

    def getvalue(self):
        with self._lock:
            return "".join(self._full)


def _periodic_flush(writers, stop_event):
    """Forward partial lines (e.g. print(..., end="")) without waiting for a newline."""
    while not stop_event.wait(0.15):
        for w in writers:
            try:
                w.flush()
            except Exception:
                pass


def _peek_stdin_win():
    """Return a function giving the bytes waiting on the stdin pipe (-1 at EOF), or None.

    On Windows a thread blocked in ReadFile on a synchronous pipe serializes other I/O on the
    process's std handles: e.g. `import numpy` (and so matplotlib/pandas) hangs until the next
    line arrives. Polling with PeekNamedPipe means a read is only issued when data is ready.
    """
    if sys.platform != "win32":
        return None
    try:
        import ctypes
        import msvcrt
        from ctypes import wintypes

        handle = msvcrt.get_osfhandle(sys.stdin.fileno())
        peek = ctypes.windll.kernel32.PeekNamedPipe
        peek.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p,
                         ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
        peek.restype = wintypes.BOOL
        avail = wintypes.DWORD()
        if not peek(handle, None, 0, None, ctypes.byref(avail), None):
            return None  # not a pipe (e.g. an interactive console): fall back to blocking reads

        def available():
            if not peek(handle, None, 0, None, ctypes.byref(avail), None):
                return -1  # broken pipe: the parent went away
            return avail.value
        return available
    except Exception:
        return None


def _stdin_lines():
    """Yield protocol lines from stdin without leaving a read pending on Windows pipes."""
    available = _peek_stdin_win()
    if available is None:
        for line in sys.stdin:
            yield line
        return
    import os
    import time

    fd = sys.stdin.fileno()
    buf = b""
    while True:
        n = available()
        if n < 0:
            break
        if n == 0:
            time.sleep(0.03)
            continue
        chunk = os.read(fd, n)
        if not chunk:
            break
        buf += chunk
        while b"\n" in buf:
            line, buf = buf.split(b"\n", 1)
            yield line.decode("utf-8", "replace")
    if buf:
        yield buf.decode("utf-8", "replace")


def _reader(requests):
    """Read protocol requests; interrupts are handled immediately, everything else is queued."""
    global _executing
    for line in _stdin_lines():
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except Exception:
            continue
        if isinstance(request, dict) and request.get("interrupt"):
            with _STATE_LOCK:
                running = _executing
            if running:
                try:
                    # raise_signal (unlike _thread.interrupt_main) also wakes blocking calls such
                    # as time.sleep on Windows.
                    signal.raise_signal(signal.SIGINT)
                except Exception:
                    pass
            continue
        requests.put(request)
    requests.put(None)


_OWN_FILES = {os.path.normcase(os.path.join(os.path.dirname(os.path.abspath(__file__)), name))
              for name in ("notebook_driver.py", "notebook_magics.py", "notebook_langs.py")}
try:
    import sysconfig
    _STDLIB = os.path.normcase(os.path.abspath(sysconfig.get_paths()["stdlib"]))
except Exception:
    _STDLIB = None


def _visible_frames(stack):
    """Drop the kernel's frames and the stdlib frames it called (queue waits, subprocess...)."""
    kept, inside_kernel = [], False
    for frame in stack:
        path = os.path.normcase(os.path.abspath(frame.filename))
        if path in _OWN_FILES:
            inside_kernel = True
            continue
        is_stdlib = bool(_STDLIB) and path.startswith(_STDLIB) and "site-packages" not in path
        if inside_kernel and is_stdlib:
            continue
        inside_kernel = False
        kept.append(frame)
    return kept


def _format_traceback(exc):
    """Format an exception like Jupyter: hide the kernel's own frames, keep the user's."""
    te = traceback.TracebackException(type(exc), exc, exc.__traceback__)
    pending, seen = [te], set()
    while pending:
        item = pending.pop()
        if id(item) in seen:
            continue
        seen.add(id(item))
        item.stack = traceback.StackSummary.from_list(_visible_frames(item.stack))
        pending.extend(x for x in (item.__cause__, item.__context__) if x is not None)
    return "".join(te.format())


def _exec_python(code, namespace):
    """Run Python source; return the value of a trailing expression (like a REPL), else None."""
    tree = ast.parse(code, filename="<cell>", mode="exec")
    last = None
    if tree.body and isinstance(tree.body[-1], ast.Expr):
        last = tree.body.pop()
    module = ast.Module(body=tree.body, type_ignores=[])
    exec(compile(module, "<cell>", "exec"), namespace)
    if last is not None:
        return eval(compile(ast.Expression(last.value), "<cell>", "eval"), namespace)
    return None


def _run_cell(code, namespace):
    global _executing
    out, err = _StreamWriter("stdout"), _StreamWriter("stderr")
    result = None
    result_html = None
    result_data = None
    ok = True
    ename = None
    evalue = None
    tb_text = ""
    displays = []
    _CELL["writers"] = (out, err)
    _CELL["displays"] = displays
    real = (sys.stdin, sys.stdout, sys.stderr)
    stop_flush = threading.Event()
    flusher = threading.Thread(target=_periodic_flush, args=((out, err), stop_flush), daemon=True)
    try:
        # User code must not consume the protocol stream (input() would block/read JSON).
        sys.stdin = io.StringIO("")
        sys.stdout, sys.stderr = out, err
        flusher.start()
        with _STATE_LOCK:
            _executing = True
        try:
            value = _MAGICS.run_cell(code) if _MAGICS is not None else _exec_python(code, namespace)
            if value is not None:
                result_data = _mimebundle(value)
                result = result_data.get("text/plain")
                result_html = result_data.get("text/html")
                _emit("execute_result", result_data)
        finally:
            with _STATE_LOCK:
                _executing = False
    except BaseException as exc:
        ok = False
        ename = type(exc).__name__
        evalue = str(exc)
        tb_text = _format_traceback(exc)
    finally:
        sys.stdin, sys.stdout, sys.stderr = real
        stop_flush.set()
    # Like Jupyter's inline backend: figures still open at the end of the cell are shown too.
    try:
        _show_figures()
    except BaseException:
        pass
    _flush_writers()
    _CELL["writers"] = ()
    _CELL["displays"] = None
    stderr_text = err.getvalue()
    return {
        "type": "result",
        "ok": ok,
        "stdout": out.getvalue(),
        "stderr": stderr_text + tb_text,
        "result": result,
        "result_html": result_html,
        "result_data": result_data,
        "images": [d["image/png"] for d in displays if d.get("image/png")],
        "displays": displays,
        "ename": ename,
        "evalue": evalue,
        "traceback": tb_text,
    }


def main():
    global _MAGICS
    sys.meta_path.insert(0, _PostImportFinder())
    namespace = {"__name__": "__main__", "display": display}
    try:
        import notebook_magics
        _MAGICS = notebook_magics.Magics(namespace, lambda bundle: _emit("display", bundle),
                                         lambda source: _exec_python(source, namespace))
    except Exception:
        _MAGICS = None  # magics unavailable: plain Python cells still work
    requests = queue.Queue()
    threading.Thread(target=_reader, args=(requests,), daemon=True).start()
    while True:
        try:
            request = requests.get()
        except KeyboardInterrupt:
            # A late interrupt that arrived just after a cell finished; nothing to stop.
            continue
        if request is None:
            break
        if not isinstance(request, dict):
            continue
        try:
            payload = _run_cell(request.get("code") or "", namespace)
        except KeyboardInterrupt:
            payload = {"type": "result", "ok": False, "stdout": "", "stderr": "KeyboardInterrupt\n",
                       "result": None, "result_html": None, "result_data": None, "images": [], "displays": [],
                       "ename": "KeyboardInterrupt", "evalue": "", "traceback": "KeyboardInterrupt\n"}
        for _attempt in range(3):
            try:
                _send(payload)
                break
            except KeyboardInterrupt:
                continue
    if _MAGICS is not None:
        _MAGICS.close()


if __name__ == "__main__":
    main()
