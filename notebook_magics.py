# -*- coding: utf-8 -*-
"""IPython-style magics for the notebook kernel driver (standard library only, Python 3.8+).

Implements what a Jupyter user expects to type in a Python notebook, so notebooks stay portable:

* cell magics: %%html %%javascript %%markdown %%latex %%svg %%writefile %%time %%timeit %%sql
  %%bash %%sh %%cmd %%ruby %%perl %%script <program> ... plus app-only compiled-language
  magics (%%c %%cpp %%go %%rust %%java);
* line magics and shell escapes inside Python cells: !cmd, x = !cmd, %pip, %cd, %env, %time,
  %timeit, %sql, %run, %who, %matplotlib (no-op) ...;
* persistent sessions (variables survive between cells) for Node.js, bash/sh, PowerShell and cmd;
* {{ expr }} placeholders in non-Python cells are replaced with values from the Python namespace
  (and IPython's {expr} / $name in !shell commands).
"""
import codecs
import html as htmllib
import json
import math
import os
import queue
import re
import shlex
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
import timeit

import notebook_langs as langs

IS_WIN = os.name == "nt"
CREATE_NO_WINDOW = 0x08000000 if IS_WIN else 0
SENTINEL = "__KF_DONE__"
SQL_DISPLAY_ROWS = 500
SQL_FETCH_ROWS = 10000


class UsageError(Exception):
    """Wrong magic usage (same name as IPython's error so messages look familiar)."""


UsageError.__module__ = "builtins"  # traceback shows "UsageError: ..." like IPython


class SessionDied(Exception):
    pass


# ------------------------------------------------------------------ helpers
def _kill_tree(proc):
    if proc is None or proc.poll() is not None:
        return
    if IS_WIN:
        try:
            subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True,
                           timeout=10, creationflags=CREATE_NO_WINDOW)
        except Exception:
            pass
    try:
        proc.kill()
    except Exception:
        pass


def _child_env():
    env = dict(os.environ)
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONUNBUFFERED"] = "1"
    env.pop("MPLBACKEND", None)  # the kernel forces Agg; child Python programs choose their own
    return env


def _split_args(text):
    try:
        parts = shlex.split(text, posix=not IS_WIN)
    except ValueError:
        parts = text.split()
    if IS_WIN:
        parts = [p[1:-1] if len(p) >= 2 and p[0] == p[-1] and p[0] in "\"'" else p for p in parts]
    return parts


def _fmt_time(seconds):
    """Format a duration like IPython (e.g. '1.23 ms', '2min 3s')."""
    if seconds >= 60:
        minutes, secs = divmod(seconds, 60)
        return "%dmin %ds" % (minutes, secs)
    units = ["s", "ms", "\u00b5s", "ns"]
    if seconds <= 0:
        order = 3
    else:
        order = min(-int(math.floor(math.log10(seconds)) // 3), 3)
    order = max(order, 0)
    return "%.3g %s" % (seconds * (1000 ** order), units[order])


_BRACES = re.compile(r"\{\{(.+?)\}\}", re.S)


def interpolate(text, namespace):
    """Replace {{ expr }} with the value of expr in the Python namespace (left as-is on error)."""
    def repl(match):
        try:
            return str(eval(match.group(1).strip(), namespace))
        except Exception:
            return match.group(0)
    return _BRACES.sub(repl, text)


def interpolate_shell(cmd, namespace):
    """IPython-style expansion for !commands: {expr}, $name, and $$ for a literal $."""
    def brace(match):
        try:
            return str(eval(match.group(1), namespace))
        except Exception:
            return match.group(0)
    cmd = re.sub(r"(?<![\{\$])\{([^{}\n]+)\}(?!\})", brace, cmd)
    cmd = re.sub(r"(?<!\$)\$([A-Za-z_]\w*)",
                 lambda m: str(namespace[m.group(1)]) if m.group(1) in namespace else m.group(0), cmd)
    return cmd.replace("$$", "$")


# ------------------------------------------------------- Python input transformer
_ASSIGN_SHELL = re.compile(r"^(\s*)([A-Za-z_][\w.]*)\s*=\s*!(.*)$")
_SHELL = re.compile(r"^(\s*)!(.*)$")
_ASSIGN_LINE_MAGIC = re.compile(r"^(\s*)([A-Za-z_][\w.]*)\s*=\s*%([A-Za-z_]\w*)(.*)$")
_LINE_MAGIC = re.compile(r"^(\s*)%([A-Za-z_]\w*)(.*)$")


def _triple_state(line, state):
    i = 0
    while i < len(line):
        if state is None:
            hits = [(line.find(q, i), q) for q in ('"""', "'''")]
            hits = [h for h in hits if h[0] >= 0]
            if not hits:
                return None
            pos, quote = min(hits)
            state, i = quote, pos + 3
        else:
            pos = line.find(state, i)
            if pos < 0:
                return state
            state, i = None, pos + 3
    return state


def transform_python(code):
    """Rewrite IPython syntax (!cmd, %magic) into calls on the `_kf_` helper object."""
    if "!" not in code and "%" not in code:
        return code
    out = []
    in_string = None
    for line in code.split("\n"):
        new = line
        if in_string is None:
            m = _ASSIGN_SHELL.match(line)
            if m:
                new = "%s%s = _kf_.getoutput(%r)" % (m.group(1), m.group(2), m.group(3))
            else:
                m = _SHELL.match(line)
                if m:
                    new = "%s_kf_.system(%r)" % (m.group(1), m.group(2))
                else:
                    m = _ASSIGN_LINE_MAGIC.match(line)
                    if m:
                        new = "%s%s = _kf_.line_magic(%r, %r)" % (m.group(1), m.group(2), m.group(3), m.group(4))
                    else:
                        m = _LINE_MAGIC.match(line)
                        if m:
                            new = "%s_kf_.line_magic(%r, %r)" % (m.group(1), m.group(2), m.group(3))
        out.append(new)
        in_string = _triple_state(line, in_string)
    return "\n".join(out)


class LineList(list):
    """Result of `x = !cmd`: a list of lines with IPython's SList conveniences."""

    @property
    def s(self):
        return " ".join(self)

    @property
    def n(self):
        return "\n".join(self)

    @property
    def l(self):  # noqa: E743 - IPython name
        return list(self)


# ------------------------------------------------------------- SQL results
class SqlResult(list):
    """Rows of a %%sql query (list of tuples) rendered as a table; .DataFrame() needs pandas."""

    def __init__(self, columns, rows, truncated=False):
        super().__init__(rows)
        self.columns = list(columns)
        self.truncated = truncated

    def dicts(self):
        return [dict(zip(self.columns, row)) for row in self]

    def DataFrame(self):  # noqa: N802 - jupysql name
        import pandas
        return pandas.DataFrame(list(self), columns=self.columns)

    def _repr_html_(self):
        def cell(v):
            if v is None:
                return "<td class=\"null\">NULL</td>"
            if isinstance(v, (bytes, bytearray)):
                return "<td>&lt;%d bytes&gt;</td>" % len(v)
            return "<td>%s</td>" % htmllib.escape(str(v))
        head = "".join("<th>%s</th>" % htmllib.escape(str(c)) for c in self.columns)
        body = "".join("<tr>%s</tr>" % "".join(cell(v) for v in row) for row in self[:SQL_DISPLAY_ROWS])
        more = len(self) - SQL_DISPLAY_ROWS
        foot = ""
        if more > 0 or self.truncated:
            foot = "<p class=\"sql-note\">%s rows total, showing the first %d</p>" % (
                ("more than %d" % len(self)) if self.truncated else str(len(self)), SQL_DISPLAY_ROWS)
        return ("<table class=\"dataframe sql-result\"><thead><tr>%s</tr></thead><tbody>%s</tbody></table>%s"
                % (head, body, foot))

    def __repr__(self):
        rows = [[("NULL" if v is None else str(v)) for v in row] for row in self[:50]]
        widths = [len(str(c)) for c in self.columns]
        for row in rows:
            widths = [max(w, len(v)) for w, v in zip(widths, row)]
        line = "+" + "+".join("-" * (w + 2) for w in widths) + "+"
        fmt = lambda vals: "|" + "|".join(" %s " % v.ljust(w) for v, w in zip(vals, widths)) + "|"  # noqa: E731
        text = [line, fmt([str(c) for c in self.columns]), line] + [fmt(r) for r in rows] + [line]
        if len(self) > 50:
            text.append("... %d rows in total" % len(self))
        return "\n".join(text)


# -------------------------------------------------------------- Node.js driver
_NODE_DRIVER = r"""
const vm = require('vm'), util = require('util'), path = require('path'), readline = require('readline');
const { createRequire } = require('module');
const DONE = '__KF_DONE__';
globalThis.require = createRequire(path.join(process.cwd(), '__notebook__.js'));
globalThis.__dirname = process.cwd();
globalThis.__filename = path.join(process.cwd(), '__notebook__.js');
globalThis.module = { exports: {} };
globalThis.exports = globalThis.module.exports;
const report = (e) => process.stderr.write(((e && e.stack) ? String(e.stack) : String(e))
  .split('\n').filter((l) => !l.includes(__filename) && !/\(node:|at node:|Interface\.emit|^\s+at (pump|run) /.test(l))
  .join('\n') + '\n');
process.on('uncaughtException', report);
process.on('unhandledRejection', report);
let n = 0, busy = false;
const pending = [];
const rl = readline.createInterface({ input: process.stdin, terminal: false });
rl.on('line', (line) => { pending.push(line); pump(); });
rl.on('close', () => process.exit(0));
async function pump() {
  if (busy) return;
  busy = true;
  while (pending.length) {
    let req;
    try { req = JSON.parse(pending.shift()); } catch (e) { continue; }
    await run(String(req.code || ''));
  }
  busy = false;
}
async function run(code) {
  let failed = 0;
  const file = 'cell' + (++n) + '.js';
  try {
    let value;
    try {
      value = vm.runInThisContext(code, { filename: file });
    } catch (e) {
      // Top-level await: run as an async function (its declarations stay local to the cell).
      if (e instanceof SyntaxError && /await/.test(e.message)) {
        value = vm.runInThisContext('(async () => {\n' + code + '\n})()', { filename: file });
      } else { throw e; }
    }
    if (value && typeof value.then === 'function') value = await value;
    if (value !== undefined) process.stdout.write(util.inspect(value, { colors: true, depth: 4 }) + '\n');
  } catch (e) {
    failed = 1;
    report(e);
  }
  await new Promise((r) => setImmediate(r));
  process.stdout.write(DONE + ' ' + failed + '\n');
  process.stderr.write(DONE + '\n');
}
"""


# ------------------------------------------------------- persistent sessions
class Session:
    """A long-lived interpreter (node / bash / sh / PowerShell / cmd) fed one cell at a time.

    Each cell is written to a temp file and sourced, then a sentinel is printed on stdout (with the
    exit status) and on stderr, so the kernel knows when the cell finished.
    """

    def __init__(self, lang_id, resolved, cwd):
        self.lang = lang_id
        self.wsl = bool(resolved.get("wsl"))
        self.tmp = tempfile.mkdtemp(prefix="kf_nb_%s_" % lang_id)
        self.counter = 0
        self.q = queue.Queue()
        argv, init = self._command(list(resolved["argv"]))
        self.proc = subprocess.Popen(
            argv, cwd=cwd, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            creationflags=CREATE_NO_WINDOW, env=_child_env(),
        )
        for stream, tag in ((self.proc.stdout, "out"), (self.proc.stderr, "err")):
            threading.Thread(target=self._reader, args=(stream, tag), daemon=True).start()
        if init is not None:
            self._send(init + self._done_command())
            self._collect(None, None, timeout=60)  # swallow banners / prompts

    # -- process plumbing
    def _reader(self, stream, tag):
        decoder = codecs.getincrementaldecoder("utf-8")("replace")
        try:
            for raw in iter(stream.readline, b""):
                self.q.put((tag, decoder.decode(raw)))
        except Exception:
            pass
        finally:
            self.q.put((tag, None))

    def _send(self, text):
        data = text.encode("utf-8")
        self.proc.stdin.write(data)
        self.proc.stdin.flush()

    def _collect(self, out, err, timeout=None):
        done = {"out": False, "err": False}
        status = 0
        deadline = None if timeout is None else time.monotonic() + timeout
        while not (done["out"] and done["err"]):
            if deadline is not None and time.monotonic() > deadline:
                raise SessionDied("the %s session did not respond" % self.lang)
            try:
                tag, text = self.q.get(timeout=0.1)
            except queue.Empty:
                continue
            if text is None:
                raise SessionDied("the %s session exited (code %s)" % (self.lang, self.proc.wait()))
            pos = text.find(SENTINEL)
            if pos >= 0:
                before = text[:pos]
                if before and out is not None:
                    (out if tag == "out" else err).write(before)
                if tag == "out":
                    tail = text[pos + len(SENTINEL):].strip()
                    try:
                        status = int(tail or "0")
                    except ValueError:
                        status = 0
                done[tag] = True
                continue
            if out is not None:
                (out if tag == "out" else err).write(text)
        return status

    def alive(self):
        return self.proc.poll() is None

    def close(self):
        _kill_tree(self.proc)
        shutil.rmtree(self.tmp, ignore_errors=True)

    # -- language specifics
    def _path_for_shell(self, path):
        if self.wsl:
            drive, rest = os.path.splitdrive(os.path.abspath(path))
            return "/mnt/%s%s" % (drive[:1].lower(), rest.replace("\\", "/"))
        return path.replace("\\", "/")

    def _command(self, base):
        """Return (argv, init_commands or None) to start the session."""
        if self.lang == "node":
            driver = os.path.join(self.tmp, "kf_node_driver.js")
            with open(driver, "w", encoding="utf-8") as fh:
                fh.write(_NODE_DRIVER)
            return base + [driver], None
        if self.lang in ("bash", "sh"):
            extra = ["--noprofile", "--norc"] if self.lang == "bash" else []
            return base + extra, ""
        if self.lang == "powershell":
            flags = "-NoLogo -NoProfile -NonInteractive -Command -"
            if IS_WIN:
                comspec = os.environ.get("COMSPEC") or "cmd.exe"
                # Code page 65001 must be active before PowerShell starts, or non-ASCII output is lost.
                return '"%s" /D /S /C "chcp 65001>nul & "%s" %s"' % (comspec, base[0], flags), \
                    "$ProgressPreference = 'SilentlyContinue'\n"
            return base + flags.split(), "$ProgressPreference = 'SilentlyContinue'\n"
        if self.lang == "cmd":
            return base + ["/D", "/Q", "/K", "chcp 65001>nul & prompt $_"], "@echo off\r\n"
        raise UsageError("No session support for %s" % self.lang)

    def _done_command(self):
        if self.lang in ("bash", "sh"):
            return "__kf_rc=$?; echo \"%s $__kf_rc\"; echo %s >&2\n" % (SENTINEL, SENTINEL)
        if self.lang == "powershell":
            return ("[Console]::Out.WriteLine('%s 0'); [Console]::Error.WriteLine('%s')\n" % (SENTINEL, SENTINEL))
        if self.lang == "cmd":
            return "echo %s %%errorlevel%%\r\necho %s 1>&2\r\n" % (SENTINEL, SENTINEL)
        return ""

    def _cell_command(self, body):
        self.counter += 1
        if self.lang == "node":
            return json.dumps({"code": body}) + "\n"
        if self.lang in ("bash", "sh"):
            path = os.path.join(self.tmp, "cell%d.sh" % self.counter)
            with open(path, "w", encoding="utf-8", newline="\n") as fh:
                fh.write(body.replace("\r\n", "\n") + "\n")
            quoted = self._path_for_shell(path).replace("'", "'\\''")
            return ". '%s'\n" % quoted + self._done_command()
        if self.lang == "powershell":
            path = os.path.join(self.tmp, "cell%d.ps1" % self.counter)
            with open(path, "w", encoding="utf-8-sig") as fh:
                fh.write(body)
            quoted = path.replace("'", "''")
            return ("$__kfE = $Error.Count; $__kfF = 0; "
                    "try { . '%s' } catch { $__kfF = 1; [Console]::Error.WriteLine(($_ | Out-String).TrimEnd()) }; "
                    "if ($Error.Count -gt $__kfE) { $__kfF = 1 }; "
                    "[Console]::Out.WriteLine('%s ' + $__kfF); [Console]::Error.WriteLine('%s')\n"
                    % (quoted, SENTINEL, SENTINEL))
        if self.lang == "cmd":
            path = os.path.join(self.tmp, "cell%d.cmd" % self.counter)
            with open(path, "w", encoding="utf-8", newline="\r\n") as fh:
                fh.write("@echo off\n" + body.replace("\r\n", "\n") + "\n")
            return 'call "%s"\r\n' % path + self._done_command()
        raise UsageError("No session support for %s" % self.lang)

    def run(self, body):
        self._send(self._cell_command(body))
        return self._collect(sys.stdout, sys.stderr)


# --------------------------------------------------------------------- magics
class Magics:
    def __init__(self, namespace, emit_display, exec_python):
        self.ns = namespace
        self.emit_display = emit_display
        self.exec_python = exec_python
        self.sessions = {}
        self.sql_connections = {}
        self.sql_current = None
        namespace["_kf_"] = self

    def close(self):
        for session in list(self.sessions.values()):
            session.close()
        self.sessions.clear()

    # ------------------------------------------------------------ entry point
    def run_cell(self, code):
        """Run one cell; returns the value to show as the cell result (or None)."""
        name, args, body = langs.split_cell_magic(code)
        if name is None:
            return self.exec_python(transform_python(code))
        render = {
            "html": ("text/html", "HTML"), "javascript": ("application/javascript", "Javascript"),
            "js": ("application/javascript", "Javascript"), "markdown": ("text/markdown", "Markdown"),
            "latex": ("text/latex", "Latex"), "svg": ("image/svg+xml", "SVG"),
        }
        if name in render:
            mime, cls = render[name]
            self.emit_display({mime: interpolate(body, self.ns),
                               "text/plain": "<IPython.core.display.%s object>" % cls})
            return None
        if name == "writefile":
            return self._writefile(args, body)
        if name == "time":
            return self._time(body, cell=True)
        if name == "timeit":
            return self._timeit(body, setup=args, cell=True)
        if name == "sql":
            return self.sql(args, body)
        if name in ("python", "python3", "python2", "pypy"):
            program = sys.executable if name.startswith("python") else name
            return self._run_script([program] + _split_args(args), interpolate(body, self.ns), name)
        if name == "script":
            tokens = _split_args(args)
            if not tokens:
                raise UsageError("%%script needs a program, e.g. %%script node")
            return self._run_language(langs.program_language(tokens[0]), body, tokens)
        lang_id = langs.MAGIC_ALIASES.get(name)
        if lang_id is None:
            raise UsageError("Cell magic `%%%%%s` not found." % name)
        return self._run_language(lang_id, body, None)

    def _run_language(self, lang_id, body, script_tokens):
        body = interpolate(body, self.ns)
        lang = langs.LANG_BY_ID.get(lang_id) if lang_id else None
        if lang is None:  # %%script with an unknown program: run it as given
            program = shutil.which(script_tokens[0]) or script_tokens[0]
            return self._run_script([program] + script_tokens[1:], body, script_tokens[0])
        resolved = langs.resolve_language(lang_id)
        if resolved is None:
            raise UsageError("%s is not installed (or not on PATH), so this cell cannot run." % lang["label"])
        if lang["kind"] == "session":
            return self._run_session(lang_id, resolved, body)
        if lang["kind"] == "compile":
            return self._run_compiled(lang_id, resolved, body)
        if script_tokens:
            argv = list(resolved["argv"]) + script_tokens[1:]
        else:
            default = _split_args(lang["magic"])
            extra = default[2:] if default[:1] == ["%%script"] else []
            argv = list(resolved["argv"]) + extra
        return self._run_script(argv, body, lang["label"])

    # ------------------------------------------------------------ sessions
    def _run_session(self, lang_id, resolved, body):
        session = self.sessions.get(lang_id)
        if session is not None and not session.alive():
            session.close()
            session = None
        try:
            if session is None:
                session = Session(lang_id, resolved, os.getcwd())
                self.sessions[lang_id] = session
            status = session.run(body)
        except KeyboardInterrupt:
            self._drop_session(lang_id)
            sys.stderr.write("[%s session restarted: its variables were cleared]\n" % lang_id)
            raise
        except SessionDied as exc:
            self._drop_session(lang_id)
            raise RuntimeError("%s; it will be restarted on the next run." % exc) from None
        if status:
            raise subprocess.CalledProcessError(status, lang_id)
        return None

    def _drop_session(self, lang_id):
        session = self.sessions.pop(lang_id, None)
        if session is not None:
            session.close()

    # ------------------------------------------------------- fresh processes
    def _run_script(self, argv, body, label, stdin_data=None):
        """Run a program with the cell on stdin, streaming its output (IPython %%script)."""
        out, err = sys.stdout, sys.stderr
        try:
            proc = subprocess.Popen(
                argv, cwd=os.getcwd(), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, creationflags=CREATE_NO_WINDOW, env=_child_env(),
            )
        except OSError as exc:
            raise UsageError("Couldn't start %s: %s" % (argv[0], exc))
        data = (body if stdin_data is None else stdin_data).encode("utf-8")

        def feed():
            try:
                if data:
                    proc.stdin.write(data)
                proc.stdin.close()
            except Exception:
                pass

        def pump(stream, sink):
            decoder = codecs.getincrementaldecoder("utf-8")("replace")
            try:
                while True:
                    chunk = stream.read1(8192) if hasattr(stream, "read1") else stream.read(8192)
                    if not chunk:
                        break
                    sink.write(decoder.decode(chunk))
                sink.write(decoder.decode(b"", final=True))
            except Exception:
                pass

        threads = [threading.Thread(target=feed, daemon=True),
                   threading.Thread(target=pump, args=(proc.stdout, out), daemon=True),
                   threading.Thread(target=pump, args=(proc.stderr, err), daemon=True)]
        for t in threads:
            t.start()
        try:
            while proc.poll() is None:
                time.sleep(0.05)
        except KeyboardInterrupt:
            _kill_tree(proc)
            raise
        for t in threads[1:]:
            t.join(timeout=5)
        if proc.returncode:
            raise subprocess.CalledProcessError(proc.returncode, label)
        return None

    def _run_compiled(self, lang_id, resolved, body):
        exe = resolved["argv"][0]
        work = tempfile.mkdtemp(prefix="kf_nb_%s_" % lang_id)
        binary = os.path.join(work, "main.exe" if IS_WIN else "main")
        try:
            if lang_id == "java":
                match = re.search(r"public\s+(?:final\s+|abstract\s+)*class\s+(\w+)", body)
                src = os.path.join(work, (match.group(1) if match else "Main") + ".java")
            else:
                src = os.path.join(work, "main." + langs.LANG_BY_ID[lang_id]["ext"])
            with open(src, "w", encoding="utf-8") as fh:
                fh.write(body)
            if lang_id == "c":
                self._run_script([exe, src, "-O2", "-o", binary], "", "compile (C)")
                return self._run_script([binary], "", "C program")
            if lang_id == "cpp":
                self._run_script([exe, src, "-O2", "-std=c++17", "-o", binary], "", "compile (C++)")
                return self._run_script([binary], "", "C++ program")
            if lang_id == "rust":
                self._run_script([exe, "--edition", "2021", "-O", src, "-o", binary], "", "compile (Rust)")
                return self._run_script([binary], "", "Rust program")
            if lang_id == "go":
                return self._run_script([exe, "run", src], "", "go run")
            if lang_id == "java":
                return self._run_script([exe, src], "", "java")
            raise UsageError("Unsupported compiled language: %s" % lang_id)
        finally:
            shutil.rmtree(work, ignore_errors=True)

    # ------------------------------------------------------------ utilities
    def _writefile(self, args, body):
        tokens = _split_args(args)
        append = False
        if tokens and tokens[0] in ("-a", "--append"):
            append, tokens = True, tokens[1:]
        if not tokens:
            raise UsageError("%%writefile needs a file name, e.g. %%writefile hello.py")
        path = os.path.expanduser(tokens[0])
        exists = os.path.exists(path)
        print(("Appending to %s" if append else ("Overwriting %s" if exists else "Writing %s")) % tokens[0])
        with open(path, "a" if append else "w", encoding="utf-8") as fh:
            fh.write(body if body.endswith("\n") or not body else body + "\n")
        return None

    def _compile_python(self, source):
        try:
            return compile(source, "<cell>", "eval"), True
        except SyntaxError:
            return compile(source, "<cell>", "exec"), False

    def _time(self, source, cell=False):
        source = transform_python(source)
        t0, wall0 = os.times(), time.perf_counter()
        try:
            if cell:
                value = self.exec_python(source)
            else:
                code, is_expr = self._compile_python(source)
                value = eval(code, self.ns) if is_expr else exec(code, self.ns)
        finally:
            t1, wall = os.times(), time.perf_counter() - wall0
            user, system = t1.user - t0.user, t1.system - t0.system
            print("CPU times: user %s, sys: %s, total: %s\nWall time: %s" % (
                _fmt_time(user), _fmt_time(system), _fmt_time(user + system), _fmt_time(wall)))
        return value

    @staticmethod
    def _timeit_flags(text):
        """Parse IPython %timeit options (-n N, -r R, -q); returns (repeat, number, quiet, rest)."""
        repeat, number, quiet = 7, 0, False
        rest = text
        while True:
            m = re.match(r"\s*-(n|r)\s*(\d+)\s*|\s*-q(?:\s+|$)", rest)
            if not m:
                break
            if m.group(1) == "n":
                number = int(m.group(2))
            elif m.group(1) == "r":
                repeat = int(m.group(2))
            else:
                quiet = True
            rest = rest[m.end():]
        return max(1, repeat), number, quiet, rest.strip()

    def _timeit(self, stmt, setup="", cell=False):
        if cell:  # %%timeit [options] [setup statement] / body = timed code
            repeat, number, quiet, setup = self._timeit_flags(setup)
        else:  # %timeit [options] statement
            repeat, number, quiet, stmt = self._timeit_flags(stmt)
            setup = ""
        timer = timeit.Timer(transform_python(stmt), transform_python(setup or "pass"), globals=self.ns)
        if number <= 0:
            number, _ = timer.autorange()
        runs = [t / number for t in timer.repeat(repeat=repeat, number=number)]
        mean = sum(runs) / len(runs)
        std = math.sqrt(sum((r - mean) ** 2 for r in runs) / len(runs))
        if not quiet:
            print("%s \u00b1 %s per loop (mean \u00b1 std. dev. of %d run%s, %s loop%s each)" % (
                _fmt_time(mean), _fmt_time(std), repeat, "" if repeat == 1 else "s",
                "{:,}".format(number), "" if number == 1 else "s"))
        return None

    # ----------------------------------------------------------------- SQL
    def _sql_connect(self, target):
        target = target.strip()
        if target.startswith("sqlite:///"):
            path = target[len("sqlite:///"):]
        elif target in ("sqlite://", ":memory:"):
            path = ":memory:"
        else:
            path = target
        key = path if path == ":memory:" else os.path.abspath(os.path.expanduser(path))
        conn = self.sql_connections.get(key)
        if conn is None:
            if key != ":memory:" and not os.path.exists(key):
                print("Creating new database %s" % path)
            conn = sqlite3.connect(key, isolation_level=None, check_same_thread=False)
            self.sql_connections[key] = conn
        self.sql_current = key
        return conn

    def _sql_default(self):
        if self.sql_current is not None:
            return self.sql_connections[self.sql_current]
        dbs = [f for f in sorted(os.listdir(os.getcwd()))
               if f.lower().endswith((".db", ".sqlite", ".sqlite3", ".db3")) and os.path.isfile(f)]
        if len(dbs) == 1:
            print("Using database %s" % dbs[0])
            return self._sql_connect(dbs[0])
        raise UsageError("No database selected. Start the cell with %%sql sqlite:///file.db "
                         "(or keep exactly one .db file in the working folder).")

    @staticmethod
    def _is_connection(token):
        t = token.lower()
        return t.startswith("sqlite:") or t == ":memory:" or t.endswith((".db", ".sqlite", ".sqlite3", ".db3"))

    def sql(self, args, body):
        args = args.strip()
        query = body
        conn = None
        if args:
            first, _, rest = args.partition(" ")
            if self._is_connection(first):
                conn = self._sql_connect(first)
                query = (rest + "\n" + body) if rest.strip() else body
            else:
                query = args + "\n" + body
        if conn is None:
            conn = self._sql_default()
        query = interpolate(query, self.ns)
        statements, buf = [], ""
        for line in query.splitlines(True):
            buf += line
            if sqlite3.complete_statement(buf):
                statements.append(buf.strip())
                buf = ""
        if buf.strip():
            statements.append(buf.strip())
        result = None
        for stmt in statements:
            names = set(re.findall(r"(?<![:\w]):([A-Za-z_]\w*)", stmt))
            params = {n: self.ns[n] for n in names if n in self.ns}
            cur = conn.execute(stmt, params)
            if cur.description:
                rows = cur.fetchmany(SQL_FETCH_ROWS + 1)
                truncated = len(rows) > SQL_FETCH_ROWS
                result = SqlResult([d[0] for d in cur.description], rows[:SQL_FETCH_ROWS], truncated)
            elif cur.rowcount is not None and cur.rowcount >= 0:
                print("%d row%s affected." % (cur.rowcount, "" if cur.rowcount == 1 else "s"))
        if result is not None:
            self.ns["_sql"] = result
        return result

    # -------------------------------------------------- shell escapes (!cmd)
    @staticmethod
    def _shell_command(cmd):
        # Code page 65001 makes cmd's own output (dir, echo, ...) UTF-8, matching child programs.
        return ("chcp 65001>nul & " + cmd) if IS_WIN else cmd

    def system(self, cmd):
        cmd = interpolate_shell(cmd, self.ns)
        out, err = sys.stdout, sys.stderr
        try:
            proc = subprocess.Popen(self._shell_command(cmd), shell=True, cwd=os.getcwd(),
                                    stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                    creationflags=CREATE_NO_WINDOW, env=_child_env())
        except OSError as exc:
            print(str(exc), file=err)
            return None

        def pump(stream, sink):
            decoder = codecs.getincrementaldecoder("utf-8")("replace")
            for chunk in iter(lambda: stream.read1(8192), b""):
                sink.write(decoder.decode(chunk))
            sink.write(decoder.decode(b"", final=True))

        threads = [threading.Thread(target=pump, args=(proc.stdout, out), daemon=True),
                   threading.Thread(target=pump, args=(proc.stderr, err), daemon=True)]
        for t in threads:
            t.start()
        try:
            while proc.poll() is None:
                time.sleep(0.05)
        except KeyboardInterrupt:
            _kill_tree(proc)
            raise
        for t in threads:
            t.join(timeout=5)
        self.ns["_exit_code"] = proc.returncode
        return None

    def getoutput(self, cmd):
        cmd = interpolate_shell(cmd, self.ns)
        res = subprocess.run(self._shell_command(cmd), shell=True, cwd=os.getcwd(), stdin=subprocess.DEVNULL,
                             stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                             creationflags=CREATE_NO_WINDOW, env=_child_env())
        return LineList(res.stdout.decode("utf-8", "replace").splitlines())

    # ---------------------------------------------------------- line magics
    def line_magic(self, name, rest):
        rest = rest.strip()
        if name == "pip":
            print("Note: you may need to restart the kernel to use updated packages.", file=sys.stderr)
            return self._run_script([sys.executable, "-m", "pip"] + _split_args(interpolate_shell(rest, self.ns)),
                                    "", "pip", stdin_data="")
        if name == "conda":
            conda = os.environ.get("CONDA_EXE") or shutil.which("conda")
            if not conda:
                raise UsageError("conda was not found.")
            return self._run_script([conda] + _split_args(interpolate_shell(rest, self.ns)), "", "conda",
                                    stdin_data="")
        if name == "cd":
            target = interpolate_shell(rest, self.ns).strip().strip("\"'") or os.path.expanduser("~")
            os.chdir(os.path.expanduser(target))
            print(os.getcwd())
            return None
        if name == "pwd":
            return os.getcwd()
        if name in ("ls", "dir"):
            return self.system(("dir " if IS_WIN else "ls ") + rest)
        if name == "env":
            if not rest:
                return dict(os.environ)
            m = re.match(r"^([A-Za-z_]\w*)\s*[=\s]\s*(.*)$", rest)
            if m:
                os.environ[m.group(1)] = interpolate_shell(m.group(2), self.ns)
                print("env: %s=%s" % (m.group(1), os.environ[m.group(1)]))
                return None
            return os.environ.get(rest)
        if name == "time":
            return self._time(rest)
        if name == "timeit":
            return self._timeit(rest)
        if name == "sql":
            return self.sql(rest, "")
        if name == "run":
            tokens = _split_args(rest)
            if not tokens:
                raise UsageError("%run needs a file name")
            path = tokens[0]
            with open(path, encoding="utf-8") as fh:
                source = fh.read()
            old_argv = sys.argv
            sys.argv = tokens
            saved = {k: self.ns.get(k) for k in ("__file__", "__name__")}
            self.ns["__file__"], self.ns["__name__"] = os.path.abspath(path), "__main__"
            try:
                exec(compile(source, path, "exec"), self.ns)
            finally:
                sys.argv = old_argv
                for k, v in saved.items():
                    if v is None:
                        self.ns.pop(k, None)
                    else:
                        self.ns[k] = v
            return None
        if name in ("who", "whos"):
            names = sorted(k for k, v in self.ns.items()
                           if not k.startswith("_") and not isinstance(v, type(sys)) and k != "display")
            if name == "who":
                print("  ".join(names) if names else "Interactive namespace is empty.")
            else:
                for k in names:
                    v = self.ns[k]
                    print("%-20s %-16s %s" % (k, type(v).__name__, repr(v)[:60]))
            return None
        if name in ("matplotlib", "config", "load_ext", "reload_ext", "unload_ext", "autoreload", "aimport",
                    "precision", "xmode", "autosave"):
            return None  # harmless IPython settings: inline plotting is already the default here
        raise UsageError("Line magic function `%%%s` not found." % name)
