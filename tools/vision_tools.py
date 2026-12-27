# -*- coding: utf-8 -*-
"""Agent vision tools: read text out of images / PDF / Word / PowerPoint with DeepSeek OCR.

The OCR API (POST /v1/tools/ocr) recognizes a file page by page and works with every model,
so it is both the agent's "eyes" and the text fallback for models without native vision.
`vision_read` additionally lets a text-only model delegate a visual question to Flash.
"""
import base64
import json
import urllib.error
import urllib.request
import uuid
from pathlib import Path

import config
import usage_costs
from tools.tool_result import ToolResult


def _api_key():
    cfg = config.BACKENDS.get("deepseek") or {}
    return (cfg.get("api_key") or "").strip() or (config.DEEPSEEK_API_KEY or "").strip()


def _base_url():
    cfg = config.BACKENDS.get("deepseek") or {}
    return (cfg.get("base_url") or config.DEEPSEEK_BASE_URL or "https://api.deepseek.com").rstrip("/")


def _resolve_file(root, rel_path):
    """Resolve a working-folder-relative path, refusing escapes and missing/oversized files."""
    raw = str(rel_path or "").strip()
    if not raw:
        raise ValueError("ocr requires a file path")
    root_p = Path(root).resolve()
    target = (root_p / raw).resolve()
    if target != root_p and root_p not in target.parents:
        raise ValueError("Path must stay inside the working folder")
    if not target.is_file():
        raise ValueError("File not found: " + raw)
    if target.stat().st_size > 100 * 1024 * 1024:
        raise ValueError("File is too large for OCR (max 100 MiB)")
    return target


def _multipart_body(purpose, filename, data):
    """Build the OCR multipart body (the `purpose` field precedes `file`)."""
    boundary = "----dshocr" + uuid.uuid4().hex
    chunks = [
        ("--%s\r\n" % boundary).encode("utf-8"),
        b'Content-Disposition: form-data; name="purpose"\r\n\r\n',
        purpose.encode("utf-8"),
        b"\r\n",
        ("--%s\r\n" % boundary).encode("utf-8"),
    ]
    safe = (filename or "file").replace('"', "_").replace("\r", "").replace("\n", "")
    chunks.append(('Content-Disposition: form-data; name="file"; filename="%s"\r\n' % safe).encode("utf-8"))
    chunks.append(b"Content-Type: application/octet-stream\r\n\r\n")
    chunks.append(data)
    chunks.append(b"\r\n")
    chunks.append(("--%s--\r\n" % boundary).encode("utf-8"))
    return b"".join(chunks), "multipart/form-data; boundary=" + boundary


def _ocr_request(filename, data, purpose, timeout=180):
    """Call POST /v1/tools/ocr and return the decoded JSON result."""
    key = _api_key()
    if not key:
        raise ValueError("DeepSeek API key is not set")
    body, ctype = _multipart_body(purpose, filename, data)
    req = urllib.request.Request(_base_url() + "/v1/tools/ocr", data=body, headers={
        "Authorization": "Bearer " + key,
        "Content-Type": ctype,
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


def _truncate(text, limit):
    if len(text) <= limit:
        return text
    return text[:limit] + "\n\n…(truncated; %d characters total)" % len(text)


def tool_ocr(root, args):
    """Agent tool: extract text from an image/PDF/Office document with DeepSeek OCR."""
    try:
        purpose = str(args.get("purpose") or "text_recognition").strip()
        if purpose not in ("text_recognition", "rich_layout_recognition"):
            purpose = "text_recognition"
        target = _resolve_file(root, args.get("path"))
        data = target.read_bytes()
        result = _ocr_request(target.name, data, purpose)
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")
        except Exception:
            detail = ""
        return "OCR failed (HTTP %s): %s" % (getattr(e, "code", "?"), detail[:800])
    except Exception as e:
        return "OCR failed: %s" % e
    pages = result.get("pages") or []
    if not pages:
        return "OCR returned no pages for: " + target.name
    out = ["OCR result for %s (%d page(s), purpose=%s):" % (target.name, len(pages), purpose)]
    for page in pages:
        idx = page.get("index", 0)
        text = (page.get("text") or "").strip()
        finish = page.get("finish_reason") or "stop"
        out.append("\n--- page %d (finish=%s) ---\n%s" % (idx + 1, finish, text or "(no text)"))
    page_count = int(result.get("page_count") or len(pages) or 0)
    return ToolResult(_truncate("\n".join(out), 32 * 1024),
                      usage=[usage_costs.ocr_record(page_count)] if page_count else [])


_IMAGE_MIME = {
    ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png",
    ".gif": "image/gif", ".webp": "image/webp",
}


def _chat_completion(model, messages, max_tokens=512, timeout=120):
    """POST /chat/completions and return (assistant text, served model, token usage)."""
    key = _api_key()
    if not key:
        raise ValueError("DeepSeek API key is not set")
    body = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": 0.2,
        "stream": False,
        "thinking": {"type": "disabled"},
    }
    req = urllib.request.Request(
        _base_url() + "/chat/completions",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + key,
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = json.loads(resp.read().decode("utf-8", "replace"))
    usage = usage_costs.llm_usage_from_response(data)
    served_model = str(data.get("model") or model)
    choices = data.get("choices") or []
    if not choices:
        return "", served_model, usage
    return str((choices[0].get("message") or {}).get("content") or ""), served_model, usage


def tool_vision_read(root, args):
    """Agent tool: ask Flash to describe/read an image (working-folder path or Files API file_id).

    This lets a text-only model (Pro) delegate a visual question to Flash without routing the
    whole step there. Read-only.
    """
    question = str(args.get("question") or "").strip()
    if not question:
        return "Error: vision_read requires a question"
    file_id = str(args.get("file_id") or "").strip()
    path = str(args.get("path") or "").strip()
    parts = [{"type": "text", "text": question}]
    try:
        if file_id:
            parts.append({"type": "file", "file_id": file_id})
            label = file_id
        elif path:
            target = _resolve_file(root, path)
            mime = _IMAGE_MIME.get(target.suffix.lower())
            if not mime:
                return ("Error: vision_read only accepts images (jpg/jpeg/png/gif/webp); "
                        "use ocr for PDF/Word/PowerPoint files.")
            if target.stat().st_size > 32 * 1024 * 1024:
                return "Error: image is too large for vision_read (max 32 MiB); use ocr instead."
            b64 = base64.b64encode(target.read_bytes()).decode("ascii")
            parts.append({"type": "image_url",
                          "image_url": {"url": "data:%s;base64,%s" % (mime, b64), "detail": "low"}})
            label = target.name
        else:
            return "Error: vision_read requires a `path` or a `file_id`"
        flash_key = config.AUTO_MEMBERS.get("flash") or "deepseek"
        flash_model = (config.BACKENDS.get(flash_key) or {}).get("model") or config.DEEPSEEK_MODEL
        answer, served_model, llm_usage = _chat_completion(
            flash_model, [{"role": "user", "content": parts}])
    except urllib.error.HTTPError as e:
        try:
            detail = e.read().decode("utf-8", "replace")
        except Exception:
            detail = ""
        return "vision_read failed (HTTP %s): %s" % (getattr(e, "code", "?"), detail[:800])
    except Exception as e:
        return "vision_read failed: %s" % e
    answer = (answer or "").strip()
    if not answer:
        return "vision_read returned no description for %s" % label
    output = _truncate("Flash's description of %s:\n%s" % (label, answer), 8 * 1024)
    usages = []
    if llm_usage.get("prompt_tokens") or llm_usage.get("completion_tokens"):
        usages.append({
            "category": "llm", "source": "vision_read",
            "model": served_model or flash_model, "usage": llm_usage,
        })
    return ToolResult(output, usage=usages)
