# -*- coding: utf-8 -*-
"""Thread-safe admission control for concurrent model generations.

Independent KFW chats already run in separate server threads. This gate keeps
that behaviour while enforcing a configurable active limit, a fair waiting
queue, cancellation while queued, and same-folder conflict visibility.
"""
from __future__ import annotations

import os
import threading
import time
from collections.abc import Callable
from typing import Any


def normalize_folder(folder: str | None) -> str:
    """Return a stable comparison key for a working folder."""
    if not folder:
        return ""
    return os.path.normcase(os.path.normpath(os.path.abspath(str(folder))))


class GenerationGate:
    """FIFO, bounded (or unlimited when limit is 0) generation admission gate."""

    def __init__(self, limit: int = 0):
        self.limit = max(0, int(limit or 0))
        self._cond = threading.Condition()
        self._active: dict[object, dict[str, Any]] = {}
        self._waiting: list[dict[str, Any]] = []
        self._next_ticket = 0

    def _remove_waiting_locked(self, entry: dict[str, Any]) -> None:
        try:
            self._waiting.remove(entry)
        except ValueError:
            pass
        self._cond.notify_all()

    def acquire(
        self,
        *,
        run_id: str | None = None,
        folder: str | None = None,
        label: str = "",
        on_wait: Callable[[dict[str, Any]], None] | None = None,
        should_cancel: Callable[[], bool] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any] | None:
        """Wait for an active slot.

        Returns a lease dict (token, active, limit, conflicts) or None when
        cancelled/timed out. ``on_wait`` is called with waiting positions as
        they change (and periodically as a connection-liveness heartbeat).
        """
        token = object()
        normalized = normalize_folder(folder)
        entry = {
            "token": token,
            "run_id": run_id or "",
            "folder": normalized,
            "folder_label": str(folder or ""),
            "label": label or "",
            "since": time.monotonic(),
        }
        with self._cond:
            entry["ticket"] = self._next_ticket
            self._next_ticket += 1
            self._waiting.append(entry)
        started = time.monotonic()
        last_wait_key = None
        while True:
            cancelled = bool(should_cancel and should_cancel())
            with self._cond:
                if cancelled:
                    self._remove_waiting_locked(entry)
                    return None
                try:
                    position = self._waiting.index(entry) + 1
                except ValueError:
                    return None
                if position == 1 and (self.limit == 0 or len(self._active) < self.limit):
                    self._waiting.remove(entry)
                    conflicts = [
                        {k: info.get(k) for k in ("run_id", "folder_label", "label", "since")}
                        for info in self._active.values()
                        if (normalized and info.get("folder") == normalized
                            and info.get("run_id") != (run_id or ""))
                    ]
                    self._active[token] = entry
                    self._cond.notify_all()
                    return {
                        "token": token,
                        "active": len(self._active),
                        "limit": self.limit,
                        "conflicts": conflicts,
                        "waited_ms": int((time.monotonic() - started) * 1000),
                    }
                status = {
                    "state": "waiting",
                    "position": position,
                    "ahead": position - 1,
                    "waiting": len(self._waiting),
                    "active": len(self._active),
                    "limit": self.limit,
                    "run_id": run_id or "",
                }
            if timeout is not None and timeout >= 0 and time.monotonic() - started >= timeout:
                with self._cond:
                    self._remove_waiting_locked(entry)
                return None
            wait_key = (status["position"], status["active"], status["waiting"], status["limit"])
            if on_wait is not None and wait_key != last_wait_key:
                last_wait_key = wait_key
                try:
                    on_wait(status)
                except (BrokenPipeError, ConnectionResetError, OSError):
                    with self._cond:
                        self._remove_waiting_locked(entry)
                    return None
            with self._cond:
                # Re-check periodically even without a notification so a
                # disconnected queued client is noticed via the heartbeat.
                self._cond.wait(timeout=min(1.0, timeout if timeout is not None and timeout >= 0 else 1.0))

    def release(self, token: object) -> bool:
        with self._cond:
            existed = self._active.pop(token, None) is not None
            if existed:
                self._cond.notify_all()
            return existed

    def set_limit(self, limit: int) -> None:
        """Change the active allowance at runtime; waiting tasks wake immediately."""
        with self._cond:
            self.limit = max(0, int(limit or 0))
            self._cond.notify_all()

    def snapshot(self) -> dict[str, Any]:
        with self._cond:
            return {
                "limit": self.limit,
                "active": len(self._active),
                "waiting": len(self._waiting),
                "running": [
                    {k: info.get(k) for k in ("run_id", "folder_label", "label", "since")}
                    for info in self._active.values()
                ],
                "queued": [
                    {"run_id": info.get("run_id"), "position": i + 1}
                    for i, info in enumerate(self._waiting)
                ],
            }

    def conflicts_for(self, folder: str | None, exclude_run_id: str | None = None) -> list[dict[str, Any]]:
        normalized = normalize_folder(folder)
        if not normalized:
            return []
        with self._cond:
            return [
                {k: info.get(k) for k in ("run_id", "folder_label", "label", "since")}
                for info in self._active.values()
                if info.get("folder") == normalized and info.get("run_id") != (exclude_run_id or "")
            ]
