"""String-compatible Agent tool result carrying optional UI/cost metadata."""
from __future__ import annotations


class ToolResult(str):
    """Tool output that can also carry an artifact, images, or structured usage records."""

    def __new__(cls, text, artifact=None, images=None, usage=None):
        obj = super().__new__(cls, text)
        if artifact is not None:
            obj.artifact = artifact
        obj.images = list(images or [])
        obj.usage = [dict(item) for item in (usage or []) if isinstance(item, dict)]
        return obj
