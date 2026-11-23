# -*- coding: utf-8 -*-
"""JSON-lines REPL driver for the app's .ipynb notebook editor.

The parent process writes one JSON object per line to stdin ({"code": "..."}) and reads one JSON
object per line from stdout. Variables/imports persist between requests (a small Jupyter-like
kernel); stdout/stderr from the cell are captured and returned instead of being printed.
"""
import ast
import base64
import contextlib
import io
import json
import sys
import traceback


def _repr(value):
    """Return (text, html) for the value of the cell's last expression."""
    html = None
    try:
        if hasattr(value, "_repr_html_"):
            html = value._repr_html_()
    except Exception:
        html = None
    try:
        text = repr(value)
    except Exception:
        text = "<unrepresentable value>"
    return text, html


def _capture_images():
    """Capture any open matplotlib figures as base64 PNGs (matplotlib optional)."""
    images = []
    try:
        import matplotlib.pyplot as plt
        for num in list(plt.get_fignums()):
            fig = plt.figure(num)
            buf = io.BytesIO()
            fig.savefig(buf, format="png", bbox_inches="tight")
            images.append(base64.b64encode(buf.getvalue()).decode("ascii"))
            plt.close(fig)
    except Exception:
        pass
    return images


def _send(payload):
    try:
        line = json.dumps(payload, ensure_ascii=False)
    except Exception:
        line = json.dumps({"ok": False, "stdout": "", "stderr": "Unserializable output",
                           "result": None, "result_html": None, "images": []})
    sys.stdout.write(line + "\n")
    sys.stdout.flush()


def main():
    namespace = {"__name__": "__main__"}
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            request = json.loads(line)
        except Exception:
            continue
        code = request.get("code") or ""
        out, err = io.StringIO(), io.StringIO()
        result = None
        result_html = None
        ok = True
        ename = None
        evalue = None
        real_stdin = sys.stdin
        try:
            # User code must not consume the protocol stream (input() would block/read JSON).
            sys.stdin = io.StringIO("")
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                tree = ast.parse(code, filename="<cell>", mode="exec")
                last = None
                if tree.body and isinstance(tree.body[-1], ast.Expr):
                    last = tree.body.pop()
                module = ast.Module(body=tree.body, type_ignores=[])
                exec(compile(module, "<cell>", "exec"), namespace)
                if last is not None:
                    value = eval(compile(ast.Expression(last.value), "<cell>", "eval"), namespace)
                    if value is not None:
                        result, result_html = _repr(value)
        except BaseException as exc:
            ok = False
            ename = type(exc).__name__
            evalue = str(exc)
            err.write(traceback.format_exc())
        finally:
            sys.stdin = real_stdin
        _send({
            "ok": ok,
            "stdout": out.getvalue(),
            "stderr": err.getvalue(),
            "result": result,
            "result_html": result_html,
            "images": _capture_images(),
            "ename": ename,
            "evalue": evalue,
        })


if __name__ == "__main__":
    main()
