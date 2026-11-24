# -*- coding: utf-8 -*-
"""Tests for the persistent notebook kernel and the editor's notebook / raw-file HTTP endpoints."""
import pytest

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
        assert "notebook_driver" not in r["traceback"]  # driver frames are hidden, like Jupyter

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

def test_kernel_streams_output_incrementally(tmp_path):
    kernel = notebook.NotebookKernel(str(tmp_path))
    events = []
    try:
        r = kernel.execute(
            "import sys, time\nprint('first')\ntime.sleep(0.4)\nprint('oops', file=sys.stderr)\n'done'",
            on_event=events.append,
        )
        assert r["ok"] is True and r["result"] == "'done'"
        streamed = [(e["name"], e["text"]) for e in events if e["type"] == "stream"]
        assert ("stdout", "first\n") in streamed
        assert ("stderr", "oops\n") in streamed
        # The final message still carries the full text for non-streaming callers.
        assert r["stdout"] == "first\n" and r["stderr"] == "oops\n"
        assert r["traceback"] == ""
    finally:
        kernel.stop()


def test_kernel_interrupt_stops_blocking_cell_and_keeps_state(tmp_path):
    import threading
    import time

    kernel = notebook.NotebookKernel(str(tmp_path))
    try:
        kernel.execute("keep = 7")
        assert kernel.interrupt() is False  # nothing running
        threading.Timer(0.5, kernel.interrupt).start()
        started = time.monotonic()
        r = kernel.execute("import time\nprint('start')\ntime.sleep(30)")
        assert time.monotonic() - started < 10
        assert r["ok"] is False and r["ename"] == "KeyboardInterrupt"
        assert "start" in r["stdout"]
        assert kernel.execute("keep")["result"] == "7"  # graceful interrupt keeps variables
    finally:
        kernel.stop()


def _serve():
    import threading
    from http.server import ThreadingHTTPServer

    import server

    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    httpd.daemon_threads = True
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd, "http://127.0.0.1:%d" % httpd.server_address[1]


def _post(base, path, body, timeout=30):
    import json
    import urllib.request

    req = urllib.request.Request(base + path, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"}, method="POST")
    return urllib.request.urlopen(req, timeout=timeout)


def test_notebook_http_stream_interrupt_and_restart(tmp_path):
    import json
    import threading

    httpd, base = _serve()
    folder = str(tmp_path)
    try:
        with _post(base, "/api/notebook/run_stream", {"folder": folder, "code": "x = 5\nprint('hi')\nx * 2"}) as resp:
            events = [json.loads(line[5:]) for line in resp.read().decode("utf-8").splitlines()
                      if line.startswith("data:")]
        assert {"type": "stream", "name": "stdout", "text": "hi\n"} in events
        final = events[-1]
        assert final["type"] == "result" and final["ok"] is True and final["result"] == "10"

        timer = threading.Timer(0.6, lambda: _post(base, "/api/notebook/interrupt", {"folder": folder}).read())
        timer.start()
        with _post(base, "/api/notebook/run_stream", {"folder": folder, "code": "import time\ntime.sleep(30)"}) as resp:
            body = resp.read().decode("utf-8")
        assert '"ename": "KeyboardInterrupt"' in body

        with _post(base, "/api/notebook/restart", {"folder": folder}) as resp:
            assert json.loads(resp.read())["ok"] is True
        with _post(base, "/api/notebook/run", {"folder": folder, "code": "x"}) as resp:
            assert json.loads(resp.read())["ename"] == "NameError"  # restart cleared the namespace
    finally:
        httpd.shutdown()
        notebook.shutdown_all()


def test_file_raw_supports_ranges_and_neutralizes_active_types(tmp_path):
    import json
    import urllib.error
    import urllib.parse
    import urllib.request

    media = tmp_path / "clip.mp4"
    media.write_bytes(bytes(range(200)))
    svg = tmp_path / "x.svg"
    svg.write_text("<svg xmlns='http://www.w3.org/2000/svg'><script>alert(1)</script></svg>", encoding="utf-8")
    blob = tmp_path / "data.bin"
    blob.write_bytes(b"\x00\x01\x02")
    httpd, base = _serve()
    raw = lambda p: base + "/api/file/raw?path=" + urllib.parse.quote(str(p))
    try:
        req = urllib.request.Request(raw(media), headers={"Range": "bytes=10-19"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            assert resp.status == 206
            assert resp.headers["Content-Range"] == "bytes 10-19/200"
            assert resp.headers["Content-Type"] == "video/mp4"
            assert resp.read() == bytes(range(10, 20))
        with urllib.request.urlopen(raw(svg), timeout=10) as resp:
            assert resp.headers["Content-Type"].startswith("text/plain")
            assert resp.headers["X-Content-Type-Options"] == "nosniff"
        try:
            urllib.request.urlopen(base + "/api/file/read?path=" + urllib.parse.quote(str(blob)), timeout=10)
            raise AssertionError("binary file should be rejected")
        except urllib.error.HTTPError as e:
            assert json.loads(e.read())["binary"] is True
    finally:
        httpd.shutdown()


def test_kernel_imports_numpy_without_hanging(tmp_path):
    # Regression: a reader thread blocked on the stdin pipe made `import numpy` hang on Windows.
    pytest.importorskip("numpy")
    kernel = notebook.NotebookKernel(str(tmp_path))
    try:
        r = kernel.execute("import numpy as np\nint(np.arange(4).sum())", timeout=30)
        assert r["ok"] is True and r["result"] == "6"
    finally:
        kernel.stop()


def test_kernel_shows_plots_and_rich_objects_inline(tmp_path):
    pytest.importorskip("matplotlib")
    pytest.importorskip("PIL")
    kernel = notebook.NotebookKernel(str(tmp_path))
    try:
        events = []
        r = kernel.execute("import matplotlib.pyplot as plt\nprint('before')\nplt.plot([1, 3, 2])\n"
                           "plt.show()\nprint('after')", timeout=60, on_event=events.append)
        assert r["ok"] is True
        order = [e["type"] if e["type"] != "stream" else e["text"].strip() for e in events]
        assert order == ["before", "display", "after"]  # the plot appears where plt.show() ran
        assert events[1]["data"]["image/png"] and len(r["images"]) == 1

        # A figure left open is shown at the end of the cell, after the cell's value (like Jupyter).
        events = []
        r = kernel.execute("fig, ax = plt.subplots()\nax.bar(['a', 'b'], [3, 5])", on_event=events.append)
        assert [e["type"] for e in events] == ["execute_result", "display"]

        r = kernel.execute("from PIL import Image\nImage.new('RGB', (4, 4), 'red')")
        assert r["result_data"]["image/png"] and r["result"].startswith("<PIL.Image")

        events = []
        r = kernel.execute("display(Image.new('L', (2, 2)))", on_event=events.append)
        assert events[0]["type"] == "display" and events[0]["data"]["image/png"]
    finally:
        kernel.stop()


def _events(kernel, code, **kw):
    events = []
    result = kernel.execute(code, on_event=events.append, **kw)
    return result, events


def test_render_magics_interpolate_python_values(tmp_path):
    kernel = notebook.NotebookKernel(str(tmp_path))
    try:
        kernel.execute("name = 'World'\nn = 3")
        r, ev = _events(kernel, "%%html\n<b>Hi {{name}}</b> <style>p{color:red}</style>")
        assert r["ok"] and ev[0]["data"]["text/html"].startswith("<b>Hi World</b>")
        r, ev = _events(kernel, "%%javascript\nelement.textContent = {{n}} * 2")
        assert ev[0]["data"]["application/javascript"] == "element.textContent = 3 * 2"
        r, ev = _events(kernel, "%%markdown\n# {{name.upper()}} {{undefined_name}}")
        assert ev[0]["data"]["text/markdown"] == "# WORLD {{undefined_name}}"  # unknown names stay literal
        r, _ = _events(kernel, "%%nosuchmagic\nx")
        assert r["ok"] is False and r["ename"] == "UsageError"
    finally:
        kernel.stop()


def test_sql_magic_binds_python_variables(tmp_path):
    import sqlite3

    con = sqlite3.connect(str(tmp_path / "shop.db"))
    con.execute("create table items(id integer, name text)")
    con.executemany("insert into items values (?, ?)", [(1, "tea"), (2, "cake"), (3, "pie")])
    con.commit()
    con.close()
    kernel = notebook.NotebookKernel(str(tmp_path))
    try:
        kernel.execute("min_id = 2")
        r = kernel.execute("%%sql\nSELECT name FROM items WHERE id >= :min_id ORDER BY id")
        assert r["ok"], r["stderr"]
        assert "<td>cake</td>" in r["result_data"]["text/html"] and "tea" not in r["result_data"]["text/html"]
        r = kernel.execute("rows = %sql SELECT count(*) AS c FROM items\nrows[0][0], rows.columns")
        assert r["result"] == "(3, ['c'])"
        r = kernel.execute("%%sql sqlite://\ncreate table t(a);\ninsert into t values (1), (2);\nselect sum(a) as s from t;")
        assert "<td>3</td>" in r["result_data"]["text/html"] and "2 rows affected." in r["stdout"]
    finally:
        kernel.stop()


def test_shell_escapes_line_magics_and_writefile(tmp_path):
    import os

    kernel = notebook.NotebookKernel(str(tmp_path))
    try:
        kernel.execute("word = 'banana'")
        r = kernel.execute("!echo fruit {word}")
        assert r["ok"] and "fruit banana" in r["stdout"]
        r = kernel.execute("lines = !echo captured\nlines")
        assert r["result"] == "['captured']"
        r = kernel.execute("%env KF_TEST_VAR=7\nimport os\nos.environ['KF_TEST_VAR']")
        assert r["result"] == "'7'"
        r = kernel.execute("%%writefile out.txt\nhello {{word}}")
        assert "Writing out.txt" in r["stdout"]
        assert (tmp_path / "out.txt").read_text(encoding="utf-8") == "hello {{word}}\n"  # written verbatim
        r = kernel.execute("%timeit -n 5 -r 2 sum(range(10))")
        assert "per loop (mean" in r["stdout"] and "2 runs, 5 loops each" in r["stdout"]
        r = kernel.execute("%%time\nsum(range(10))")
        assert "Wall time" in r["stdout"] and r["result"] == "45"
        r = kernel.execute("%matplotlib inline\n%nosuch")
        assert r["ename"] == "UsageError" and "%nosuch" in r["evalue"]
        sub = tmp_path / "sub"
        sub.mkdir()
        kernel.execute("%cd sub")
        assert kernel.execute("%pwd")["result"] == repr(str(sub))
        r = kernel.execute("%%python3\nimport sys\nprint('child', sys.version_info[0])")
        assert "child 3" in r["stdout"]
        assert os.getcwd() != str(sub)  # %cd only affects the kernel process
    finally:
        kernel.stop()


def test_script_magic_failure_is_an_error(tmp_path):
    kernel = notebook.NotebookKernel(str(tmp_path))
    try:
        r = kernel.execute("%%python3\nimport sys\nsys.exit(3)")
        assert r["ok"] is False and r["ename"] == "CalledProcessError"
        r = kernel.execute("%%ruby\nputs 1") if not __import__("shutil").which("ruby") else None
        if r is not None:
            assert r["ename"] == "UsageError" and "not installed" in r["evalue"]
    finally:
        kernel.stop()


def test_persistent_language_sessions_keep_state(tmp_path):
    import shutil
    import sys

    kernel = notebook.NotebookKernel(str(tmp_path))
    cases = []
    if shutil.which("node"):
        cases.append(("%%script node\nlet total = 40", "%%script node\nconsole.log('node', total + 2)", "node 42"))
    if sys.platform == "win32":
        cases.append(("%%cmd\nset KF_GREETING=hey", "%%cmd\necho %KF_GREETING% \u4e2d\u6587", "hey \u4e2d\u6587"))
        cases.append(("%%script powershell -NoProfile -Command -\n$v = 21",
                      "%%script powershell -NoProfile -Command -\n\"ps $($v * 2)\"", "ps 42"))
    elif shutil.which("bash"):
        cases.append(("%%bash\nV=42", "%%bash\necho bash $V", "bash 42"))
    if not cases:
        pytest.skip("no session runtimes available")
    try:
        for first, second, expected in cases:
            r = kernel.execute(first, timeout=60)
            assert r["ok"], r["stderr"]
            r = kernel.execute(second, timeout=60)
            assert r["ok"] and expected in r["stdout"], r
    finally:
        kernel.stop()


def test_language_registry_parses_magics():
    import notebook_langs

    assert notebook_langs.cell_language("x = 1") == "python"
    assert notebook_langs.cell_language("%%html\n<b>") == "html"
    assert notebook_langs.cell_language("%%script node\n1") == "node"
    assert notebook_langs.cell_language("%%script C:/tools/pwsh.exe -Command -\n1") == "powershell"
    langs = {lang["id"]: lang for lang in notebook_langs.detect_languages(force=True)}
    assert langs["python"]["available"] and langs["html"]["available"] and langs["sql"]["available"]
    assert langs["c"]["compat"] is False and langs["bash"]["magic"] == "%%bash"
