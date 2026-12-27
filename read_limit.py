# -*- coding: utf-8 -*-
"""Recommended file-read limit based on system memory and DeepSeek's context window.

The editor and Agent refuse whole-file reads above the configured limit.  A useful
recommended value balances two independent resources:

* Memory — opening a file creates several copies (Python, HTTP payload and browser
  text), so the read should consume only a small slice of total and currently
  available physical memory.
* DeepSeek's 1M-token context — even a very large context cannot hold an arbitrarily
  large file.  Assuming four UTF-8 bytes per token and reserving a quarter of the
  window for instructions, history and the reply leaves a context-safe file budget.

The smaller of the memory and context budgets is recommended.  Detection uses only
the standard library and degrades gracefully to the context budget when memory
cannot be read (or is unknown).
"""
import ctypes
import os
import sys
from pathlib import Path

import config

MIB = 1024 * 1024
GIB = 1024 * MIB

READ_LIMIT_MIN_BYTES = 1 * MIB
READ_LIMIT_MAX_BYTES = 256 * MIB
# ~0.05 % of all physical RAM: opening one file must never dominate the machine.
READ_LIMIT_TOTAL_RAM_DIVISOR = 2048
# ~0.4 % of currently available RAM: stays safe on a busy or small machine.
READ_LIMIT_AVAILABLE_RAM_DIVISOR = 256
# A single file should fit comfortably inside DeepSeek's 1M-token context.
READ_LIMIT_CONTEXT_BYTES_PER_TOKEN = 4
# Keep 25 % of the window for system instructions, tools, history and the reply.
READ_LIMIT_CONTEXT_SHARE = 0.75


def _detect_windows_memory():
    class MEMORYSTATUSEX(ctypes.Structure):
        _fields_ = [
            ("dwLength", ctypes.c_ulong),
            ("dwMemoryLoad", ctypes.c_ulong),
            ("ullTotalPhys", ctypes.c_ulonglong),
            ("ullAvailPhys", ctypes.c_ulonglong),
            ("ullTotalPageFile", ctypes.c_ulonglong),
            ("ullAvailPageFile", ctypes.c_ulonglong),
            ("ullTotalVirtual", ctypes.c_ulonglong),
            ("ullAvailVirtual", ctypes.c_ulonglong),
            ("ullAvailExtendedVirtual", ctypes.c_ulonglong),
        ]

    stat = MEMORYSTATUSEX()
    stat.dwLength = ctypes.sizeof(MEMORYSTATUSEX)
    try:
        if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(stat)):
            return 0, 0
        return int(stat.ullTotalPhys), int(stat.ullAvailPhys)
    except Exception:
        return 0, 0


def _detect_proc_memory():
    try:
        values = {}
        for line in Path("/proc/meminfo").read_text(encoding="utf-8", errors="replace").splitlines():
            if ":" not in line:
                continue
            key, raw = line.split(":", 1)
            parts = raw.strip().split()
            if parts and parts[0].isdigit():
                values[key] = int(parts[0]) * 1024
        total = values.get("MemTotal", 0)
        available = values.get("MemAvailable", values.get("MemFree", 0))
        if total:
            return int(total), int(available)
    except Exception:
        pass
    return 0, 0


def _detect_sysconf_memory():
    try:
        page_size = int(os.sysconf("SC_PAGE_SIZE"))
        total = int(os.sysconf("SC_PHYS_PAGES")) * page_size
        available = 0
        try:
            available = int(os.sysconf("SC_AVPHYS_PAGES")) * page_size
        except (ValueError, OSError, AttributeError):
            available = 0
        return max(0, total), max(0, available)
    except (ValueError, OSError, AttributeError):
        return 0, 0


def detect_system_memory():
    """Return ``(total_bytes, available_bytes)`` for physical memory; 0 means unknown."""
    if sys.platform == "win32":
        total, available = _detect_windows_memory()
        if total:
            return total, available
    elif Path("/proc/meminfo").is_file():
        total, available = _detect_proc_memory()
        if total:
            return total, available
    return _detect_sysconf_memory()


def recommend_read_limit(context_window=None, total_memory_bytes=None, available_memory_bytes=None):
    """Return the recommended read limit and the factors used to derive it.

    ``bytes`` and ``mb`` are always a whole number of MiB and stay within
    ``READ_LIMIT_MIN_BYTES``..``READ_LIMIT_MAX_BYTES``.  Passing any of the three
    inputs skips live detection for that input; passing 0 for memory means unknown.
    """
    context_tokens = max(
        0,
        int(context_window if context_window is not None else config.DEFAULT_CONTEXT_WINDOW),
    )
    if total_memory_bytes is None or available_memory_bytes is None:
        detected_total, detected_available = detect_system_memory()
        if total_memory_bytes is None:
            total_memory_bytes = detected_total
        if available_memory_bytes is None:
            available_memory_bytes = detected_available
    total_memory = max(0, int(total_memory_bytes or 0))
    available_memory = max(0, int(available_memory_bytes or 0))

    min_mb = READ_LIMIT_MIN_BYTES // MIB
    max_mb = READ_LIMIT_MAX_BYTES // MIB

    # Context budget (in bytes before rounding to a usable whole-MB value).
    context_budget_bytes = int(round(
        context_tokens * READ_LIMIT_CONTEXT_BYTES_PER_TOKEN * READ_LIMIT_CONTEXT_SHARE
    ))
    if context_tokens > 0:
        context_budget_mb = max(min_mb, int(round(context_budget_bytes / MIB)))
    else:
        context_budget_mb = max_mb
    context_budget_mb = min(context_budget_mb, max_mb)

    # Memory budget: the total-RAM share is the base; the currently available share
    # lowers it further when memory is tight.
    memory_budget_mb = None
    if total_memory > 0:
        memory_budget_bytes = max(
            READ_LIMIT_MIN_BYTES,
            total_memory // READ_LIMIT_TOTAL_RAM_DIVISOR,
        )
        if available_memory > 0:
            memory_budget_bytes = min(
                memory_budget_bytes,
                max(READ_LIMIT_MIN_BYTES, available_memory // READ_LIMIT_AVAILABLE_RAM_DIVISOR),
            )
        memory_budget_mb = max(min_mb, min(max_mb, memory_budget_bytes // MIB))

    if memory_budget_mb is None:
        chosen_mb = context_budget_mb
        limited_by = "context"
    elif memory_budget_mb < context_budget_mb:
        chosen_mb = memory_budget_mb
        limited_by = "memory"
    elif context_budget_mb < memory_budget_mb:
        chosen_mb = context_budget_mb
        limited_by = "context"
    else:
        chosen_mb = context_budget_mb
        limited_by = "both"
    chosen_mb = max(min_mb, min(max_mb, chosen_mb))

    return {
        "bytes": chosen_mb * MIB,
        "mb": chosen_mb,
        "min_mb": min_mb,
        "max_mb": max_mb,
        "limited_by": limited_by,
        "context_window_tokens": context_tokens,
        "context_budget_bytes": context_budget_bytes,
        "context_budget_mb": context_budget_mb,
        "memory_budget_mb": memory_budget_mb,
        "total_memory_bytes": total_memory,
        "available_memory_bytes": available_memory,
        "total_memory_gb": round(total_memory / GIB, 1) if total_memory else 0,
        "available_memory_gb": round(available_memory / GIB, 1) if available_memory else 0,
        "logical_cpus": os.cpu_count() or 0,
    }


def recommended_read_limit_bytes():
    return recommend_read_limit()["bytes"]
