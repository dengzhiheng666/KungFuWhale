# -*- coding: utf-8 -*-
"""Language registry for multi-language notebook cells (standard library only).

A code cell picks its language with a Jupyter cell magic on its first line, exactly like IPython,
so notebooks written by the app also run in VS Code / JupyterLab:

    %%html                 rendered HTML (sandboxed in the app)
    %%javascript           browser JavaScript
    %%bash / %%cmd         shell
    %%script node          any interpreter that reads the program from stdin

Languages that have no Jupyter magic (compiled ones) use app-only magics such as %%c or %%go.
This module is shared by the server (to list the languages) and the kernel driver (to run them);
it must stay importable on Python 3.8 with no third-party packages.
"""
import os
import shutil
import subprocess
import sys
import time

IS_WIN = os.name == "nt"

# kind:
#   python   the kernel's own language (no magic)
#   render   MIME output built in the kernel and rendered by the front end (html, js, markdown...)
#   sql      SQLite through the standard-library sqlite3 module
#   session  persistent interpreter session: variables survive between cells (node, shells)
#   script   fresh process per run, the cell is piped to stdin (IPython %%script semantics)
#   compile  written to a temp file, compiled and run (app-only magic)
# compat: True when Jupyter / VS Code (ipykernel) understands the magic as written.
LANGUAGES = [
    {"id": "python", "label": "Python", "magic": "", "kind": "python", "hl": "python", "ext": "py", "compat": True},
    {"id": "html", "label": "HTML", "magic": "%%html", "kind": "render", "hl": "xml", "ext": "html", "compat": True},
    {"id": "javascript", "label": "JavaScript (browser)", "magic": "%%javascript", "kind": "render",
     "hl": "javascript", "ext": "js", "compat": True},
    {"id": "markdown", "label": "Markdown (rendered)", "magic": "%%markdown", "kind": "render", "hl": "markdown",
     "ext": "md", "compat": True},
    {"id": "latex", "label": "LaTeX", "magic": "%%latex", "kind": "render", "hl": "latex", "ext": "tex", "compat": True},
    {"id": "svg", "label": "SVG", "magic": "%%svg", "kind": "render", "hl": "xml", "ext": "svg", "compat": True},
    {"id": "sql", "label": "SQL (SQLite)", "magic": "%%sql", "kind": "sql", "hl": "sql", "ext": "sql", "compat": True,
     "note": "needs the jupysql extension in Jupyter"},
    {"id": "node", "label": "Node.js", "magic": "%%script node", "kind": "session", "hl": "javascript", "ext": "js",
     "programs": ["node"], "compat": True},
    {"id": "bun", "label": "TypeScript (Bun)", "magic": "%%script bun run -", "kind": "script", "hl": "typescript",
     "ext": "ts", "programs": ["bun"], "compat": True},
    {"id": "deno", "label": "TypeScript (Deno)", "magic": "%%script deno run -A -", "kind": "script",
     "hl": "typescript", "ext": "ts", "programs": ["deno"], "compat": True},
    {"id": "bash", "label": "Bash", "magic": "%%bash", "kind": "session", "hl": "bash", "ext": "sh",
     "programs": ["bash"], "compat": True},
    {"id": "sh", "label": "sh", "magic": "%%sh", "kind": "session", "hl": "bash", "ext": "sh", "programs": ["sh"],
     "compat": True, "hidden": True},
    {"id": "powershell", "label": "PowerShell", "magic": "%%script powershell -NoProfile -Command -",
     "kind": "session", "hl": "powershell", "ext": "ps1", "programs": ["powershell", "pwsh"], "compat": True},
    {"id": "cmd", "label": "Command Prompt (cmd)", "magic": "%%cmd", "kind": "session", "hl": "dos", "ext": "bat",
     "programs": ["cmd"], "compat": True},
    {"id": "ruby", "label": "Ruby", "magic": "%%ruby", "kind": "script", "hl": "ruby", "ext": "rb",
     "programs": ["ruby"], "compat": True},
    {"id": "perl", "label": "Perl", "magic": "%%perl", "kind": "script", "hl": "perl", "ext": "pl",
     "programs": ["perl"], "compat": True},
    {"id": "php", "label": "PHP", "magic": "%%script php", "kind": "script", "hl": "php", "ext": "php",
     "programs": ["php"], "compat": True},
    {"id": "r", "label": "R", "magic": "%%script Rscript -", "kind": "script", "hl": "r", "ext": "r",
     "programs": ["Rscript"], "compat": True},
    {"id": "julia", "label": "Julia", "magic": "%%script julia", "kind": "script", "hl": "julia", "ext": "jl",
     "programs": ["julia"], "compat": True},
    {"id": "lua", "label": "Lua", "magic": "%%script lua -", "kind": "script", "hl": "lua", "ext": "lua",
     "programs": ["lua", "luajit", "lua54", "lua5.4"], "compat": True},
    {"id": "c", "label": "C", "magic": "%%c", "kind": "compile", "hl": "c", "ext": "c",
     "programs": ["gcc", "clang", "cc"], "compat": False},
    {"id": "cpp", "label": "C++", "magic": "%%cpp", "kind": "compile", "hl": "cpp", "ext": "cpp",
     "programs": ["g++", "clang++", "c++"], "compat": False},
    {"id": "go", "label": "Go", "magic": "%%go", "kind": "compile", "hl": "go", "ext": "go", "programs": ["go"],
     "compat": False},
    {"id": "rust", "label": "Rust", "magic": "%%rust", "kind": "compile", "hl": "rust", "ext": "rs",
     "programs": ["rustc"], "compat": False},
    {"id": "java", "label": "Java", "magic": "%%java", "kind": "compile", "hl": "java", "ext": "java",
     "programs": ["java"], "compat": False},
]
LANG_BY_ID = {lang["id"]: lang for lang in LANGUAGES}

# Cell-magic name -> language id (several IPython aliases map to the same language).
MAGIC_ALIASES = {
    "html": "html", "javascript": "javascript", "js": "javascript", "markdown": "markdown", "latex": "latex",
    "svg": "svg", "sql": "sql", "bash": "bash", "sh": "sh", "cmd": "cmd", "powershell": "powershell",
    "pwsh": "powershell", "ruby": "ruby", "perl": "perl", "node": "node", "bun": "bun", "deno": "deno",
    "php": "php", "c": "c", "cpp": "cpp", "go": "go", "rust": "rust", "java": "java", "lua": "lua",
    "r": "r", "julia": "julia",
}


def split_cell_magic(source):
    """Return (magic_name, arg_string, body) for a cell starting with %%name, else (None, "", source)."""
    if not source.startswith("%%"):
        return None, "", source
    first, _, body = source.partition("\n")
    head = first[2:].strip()
    name, _, args = head.partition(" ")
    return name.strip(), args.strip(), body


def program_language(program):
    """Map an interpreter name/path used by %%script (e.g. 'node', 'C:/x/ruby.exe') to a language id."""
    base = os.path.basename(str(program or "")).lower()
    for suffix in (".exe", ".cmd", ".bat", ".ps1"):
        if base.endswith(suffix):
            base = base[: -len(suffix)]
    for lang in LANGUAGES:
        if base in [p.lower() for p in lang.get("programs", [])]:
            return lang["id"]
    return None


def cell_language(source):
    """Language id of a code cell (python when it has no language magic)."""
    name, args, _ = split_cell_magic(source or "")
    if not name:
        return "python"
    if name == "script":
        return program_language((args.split() or [""])[0]) or "script"
    return MAGIC_ALIASES.get(name, "python")


# ------------------------------ runtime detection ------------------------------
_CACHE = {"at": 0.0, "value": None}
_CACHE_SECONDS = 60.0


def _which(name):
    try:
        return shutil.which(name)
    except Exception:
        return None


def _run_quiet(argv, timeout=6):
    try:
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if IS_WIN else 0
        return subprocess.run(argv, capture_output=True, timeout=timeout, creationflags=flags)
    except Exception:
        return None


def _wsl_has_distro():
    wsl = _which("wsl")
    if not wsl:
        return None
    res = _run_quiet([wsl, "-l", "-q"])
    if res is None or res.returncode != 0:
        return None
    raw = res.stdout or b""
    text = raw.decode("utf-16-le", "ignore") if b"\x00" in raw else raw.decode("utf-8", "ignore")
    return wsl if any(line.strip() for line in text.replace("\x00", "").splitlines()) else None


def _git_unix_tool(name):
    """Find bash/sh shipped with Git for Windows (not on PATH by default)."""
    roots = []
    git = _which("git")
    if git:
        roots.append(os.path.dirname(os.path.dirname(os.path.realpath(git))))
    for env in ("ProgramFiles", "ProgramW6432", "ProgramFiles(x86)", "LOCALAPPDATA"):
        base = os.environ.get(env)
        if base:
            roots.append(os.path.join(base, "Git"))
            roots.append(os.path.join(base, "Programs", "Git"))
    for root in roots:
        for sub in ("bin", os.path.join("usr", "bin")):
            path = os.path.join(root, sub, name + ".exe")
            if os.path.isfile(path):
                return path
    return None


def _resolve_unix_shell(name):
    """bash/sh on Windows: Git Bash, MSYS/Cygwin on PATH, or WSL with an installed distro."""
    found = _which(name)
    if found and not (IS_WIN and os.path.normcase(os.path.dirname(found)).endswith(os.path.normcase("system32"))):
        return {"argv": [found], "wsl": False}
    if IS_WIN:
        git_tool = _git_unix_tool(name) or (_git_unix_tool("bash") if name == "sh" else None)
        if git_tool:
            return {"argv": [git_tool], "wsl": False}
        wsl = _wsl_has_distro()
        if wsl:
            return {"argv": [wsl, "-e", name], "wsl": True}
    return None


def resolve_language(lang_id):
    """Return {"argv": [...], "wsl": bool} to start the language's runtime, or None if missing."""
    lang = LANG_BY_ID.get(lang_id)
    if lang is None:
        return None
    if lang["kind"] in ("python", "render", "sql"):
        return {"argv": [sys.executable], "wsl": False}
    if lang_id in ("bash", "sh"):
        return _resolve_unix_shell(lang_id)
    if lang_id == "cmd":
        return {"argv": [os.environ.get("COMSPEC") or "cmd.exe"], "wsl": False} if IS_WIN else None
    if lang_id == "powershell":
        exe = _which("pwsh") or _which("powershell")
        return {"argv": [exe], "wsl": False} if exe else None
    for program in lang.get("programs", []):
        exe = _which(program)
        if exe:
            return {"argv": [exe], "wsl": False}
    return None


def detect_languages(force=False):
    """List every language with its availability on this machine (cached for a minute)."""
    now = time.monotonic()
    if not force and _CACHE["value"] is not None and now - _CACHE["at"] < _CACHE_SECONDS:
        return _CACHE["value"]
    result = []
    for lang in LANGUAGES:
        resolved = resolve_language(lang["id"])
        entry = {k: lang[k] for k in ("id", "label", "magic", "kind", "hl", "ext", "compat")}
        entry["programs"] = list(lang.get("programs", []))
        entry["hidden"] = bool(lang.get("hidden"))
        entry["available"] = resolved is not None
        entry["note"] = lang.get("note", "")
        if resolved is not None and resolved.get("wsl"):
            entry["note"] = "via WSL"
        result.append(entry)
    _CACHE["value"], _CACHE["at"] = result, now
    return result
