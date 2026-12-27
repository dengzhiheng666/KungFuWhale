"""Minimal .env loader for Hanzi Video Production scripts.

Never prints values. Existing environment variables win over .env values.
Usage:
    from env import env, load_env
    key = env("MINIMAX_API_KEY_US")
"""
from __future__ import annotations


import sys as _sys
for _stream in (_sys.stdout, _sys.stderr):
    try:
        _stream.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
import os
from pathlib import Path


def _parse_env_file(path: Path) -> dict[str, str]:
    out: dict[str, str] = {}
    if not path.exists():
        return out
    for raw in path.read_text(encoding="utf-8-sig", errors="replace").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[7:].strip()
        key, value = line.split("=", 1)
        value = value.strip().strip('"').strip("'")
        out[key.strip()] = value
    return out


def load_env(*extra_files: str | os.PathLike) -> dict[str, str]:
    """Find .env in cwd and its parents; also accept explicit files. Returns loaded mapping."""
    candidates: list[Path] = []
    here = Path.cwd().resolve()
    for p in (here, *here.parents):
        candidates.append(p / ".env")
        if (p / ".git").exists():
            break
    candidates += [Path(x) for x in extra_files]
    loaded: dict[str, str] = {}
    for path in candidates:
        if not path.is_file():
            continue
        for key, value in _parse_env_file(path).items():
            loaded.setdefault(key, value)
            os.environ.setdefault(key, value)
    return loaded


def env(name: str, default: str | None = None) -> str | None:
    """Get a variable from environment, loading .env on first miss."""
    if name not in os.environ:
        load_env()
    return os.environ.get(name, default)


def minimax_settings(region: str = "us") -> tuple[str, str, str]:
    """Return (base_url, api_key, key_name). Raises a clear error if missing."""
    region = region.lower()
    if region == "us":
        key_name, base = "MINIMAX_API_KEY_US", "https://api.minimax.io"
    elif region == "cn":
        key_name, base = "MINIMAX_API_KEY_CN", "https://api.minimaxi.com"
    else:
        raise ValueError("region must be 'us' or 'cn'")
    value = env(key_name)
    if not value:
        raise SystemExit(f"Missing {key_name}. Add it to the project .env or environment (never paste keys into prompts).")
    return base, value, key_name


def safe_error_text(text: str, limit: int = 1200) -> str:
    """Trim and redact anything that looks like a bearer token before printing."""
    import re
    s = re.sub(r"Bearer\s+[A-Za-z0-9._\-]+", "Bearer ***", text)
    s = re.sub(r"(api[_-]?key[\"']?\s*[:=]\s*[\"']?)[A-Za-z0-9._\-]+", r"\1***", s, flags=re.I)
    return s[:limit]
