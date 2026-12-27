# -*- coding: utf-8 -*-
"""Data Studio source engine, file importers, safe SQL execution and workspace persistence.

The studio deliberately keeps the core runtime dependency-free:
  * SQLite, CSV/TSV/TXT, JSON/JSONL and XLSX work out of the box
  * Parquet and enterprise warehouses use optional drivers and return actionable
    installation guidance when the driver is absent
  * every user/AI query is checked by a read-only guard before it reaches a driver

Connections are described by a plain dict supplied by the frontend. Passwords travel in
that dict for the lifetime of a request but are never written to disk by `save_state`.
"""
from __future__ import annotations

import base64
import codecs
import csv
import datetime as _dt
import decimal
import inspect
import json
import os
import re
import sqlite3
import tempfile
import threading
import time
import uuid
import zipfile
from collections import OrderedDict
from pathlib import Path
from xml.etree import ElementTree as ET

MAX_QUERY_ROWS = 2000
MAX_FILE_ROWS = 200_000
MAX_FILE_COLUMNS = 500
MAX_JSON_BYTES = 256 * 1024 * 1024
MAX_XLSX_PART_BYTES = 64 * 1024 * 1024
MAX_STATE_BYTES = 8 * 1024 * 1024
MAX_EXPORT_BYTES = 32 * 1024 * 1024
MAX_UPLOAD_BYTES = 25 * 1024 * 1024
MAX_SCHEMA_TABLES = 240
MAX_SCHEMA_COLUMNS = 2600
MAX_SCAN_FILES = 400

STUDIO_DIR = ".kungfu-studio"
STATE_FILE = "studio.json"
EXPORT_DIR = "exports"
UPLOAD_DIR = "uploads"

DATA_FILE_EXTS = {
    ".csv": "csv", ".tsv": "tsv", ".tab": "tsv", ".txt": "txt",
    ".json": "json", ".jsonl": "jsonl", ".ndjson": "jsonl",
    ".xlsx": "xlsx", ".xlsm": "xlsx", ".parquet": "parquet",
}
DB_FILE_EXTS = {".db": "sqlite", ".sqlite": "sqlite", ".sqlite3": "sqlite", ".db3": "sqlite"}

SOURCE_KINDS = {
    "sqlite": {"label": "SQLite", "category": "file", "dialect": "SQLite"},
    "file": {"label": "Data file", "category": "file", "dialect": "SQLite (virtual)"},
    "sqlserver": {"label": "SQL Server", "category": "server", "dialect": "T-SQL"},
    "oracle": {"label": "Oracle", "category": "server", "dialect": "Oracle SQL"},
    "access": {"label": "Microsoft Access", "category": "file", "dialect": "Access SQL"},
    "trino": {"label": "Trino", "category": "server", "dialect": "Trino SQL"},
    "postgres": {"label": "PostgreSQL", "category": "server", "dialect": "PostgreSQL"},
    "mysql": {"label": "MySQL / MariaDB", "category": "server", "dialect": "MySQL"},
}

DRIVER_GUIDANCE = {
    "sqlserver": {
        "package": "pyodbc",
        "install": "pip install pyodbc",
        "driver": "Microsoft ODBC Driver 18 for SQL Server",
        "detail": "Install the optional connector pack, then install Microsoft ODBC Driver 18 for SQL Server.",
    },
    "access": {
        "package": "pyodbc",
        "install": "pip install pyodbc",
        "driver": "Microsoft Access Driver (*.mdb, *.accdb)",
        "detail": "Install pyodbc and the Microsoft Access Database Engine (64-bit to match Python).",
    },
    "oracle": {
        "package": "oracledb",
        "install": "pip install oracledb",
        "driver": None,
        "detail": "python-oracledb Thin mode connects without an Oracle Client installation.",
    },
    "trino": {
        "package": "trino",
        "install": "pip install trino",
        "driver": None,
        "detail": "Install the official Trino Python client.",
    },
    "postgres": {
        "package": "psycopg",
        "install": "pip install psycopg[binary]",
        "driver": None,
        "detail": "Install psycopg 3 (or psycopg2-binary as a fallback).",
    },
    "mysql": {
        "package": "pymysql",
        "install": "pip install pymysql",
        "driver": None,
        "detail": "Install the pure-Python MySQL client.",
    },
}

_SQL_ALLOWED_FIRST = {
    "SELECT", "WITH", "SHOW", "DESCRIBE", "DESC", "EXPLAIN", "PRAGMA", "VALUES", "TABLE",
}
_SQL_FORBIDDEN = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|UPSERT|DROP|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|"
    r"EXEC|EXECUTE|CALL|ATTACH|DETACH|VACUUM|REINDEX|INTO|COPY|LOAD|UNLOAD)\b",
    re.IGNORECASE,
)


class StudioError(Exception):
    """A concise, user-facing Data Studio error."""

    def __init__(self, message, *, kind="error", detail=None):
        super().__init__(message)
        self.message = str(message or "Data Studio error")
        self.kind = kind
        self.detail = detail


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _clamp_int(value, default, low, high):
    try:
        number = int(value)
    except (TypeError, ValueError):
        number = default
    return max(low, min(high, number))


def _json_value(value):
    """Turn a driver value into a JSON-safe scalar (bounded binary previews)."""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, decimal.Decimal):
        try:
            return float(value)
        except Exception:
            return str(value)
    if isinstance(value, (_dt.datetime, _dt.date, _dt.time)):
        return value.isoformat(sep=" ") if isinstance(value, _dt.datetime) else value.isoformat()
    if isinstance(value, _dt.timedelta):
        return str(value)
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, memoryview):
        value = bytes(value)
    if isinstance(value, (bytes, bytearray)):
        raw = bytes(value)
        return "0x" + raw[:128].hex() + ("…" if len(raw) > 128 else "")
    text = str(value)
    return text[:20_000]


def _sanitize_table_name(value, fallback="data"):
    raw = re.sub(r"[^0-9A-Za-z_]+", "_", str(value or "")).strip("_")
    if not raw:
        raw = fallback
    if raw[0].isdigit():
        raw = "t_" + raw
    return raw[:64]


def _unique_headers(headers):
    result, used = [], set()
    for index, header in enumerate(headers):
        text = str(header or "").strip()
        if not text:
            text = "Column_%d" % (index + 1)
        text = text.replace("\x00", "")[:128]
        candidate, suffix = text, 2
        while candidate.lower() in used:
            candidate = "%s_%d" % (text, suffix)
            suffix += 1
        used.add(candidate.lower())
        result.append(candidate)
    return result


def _quote_ident(name):
    return '"' + str(name).replace('"', '""') + '"'


def _source_path(source):
    raw = (source or {}).get("path") or ""
    if not raw:
        raise StudioError("This data source is missing its file path.", kind="config")
    path = Path(str(raw)).expanduser()
    try:
        path = path.resolve()
    except OSError:
        pass
    if not path.is_file():
        raise StudioError("File not found: %s" % path, kind="not_found")
    return path


def _source_file_kind(source):
    kind = str((source or {}).get("kind") or "").lower()
    if kind in ("sqlite", "access"):
        return kind
    path = _source_path(source)
    ext = path.suffix.lower()
    if ext in DB_FILE_EXTS:
        return "sqlite"
    return DATA_FILE_EXTS.get(ext, "txt")


_SQL_DOLLAR_TAG = re.compile(r"\$[A-Za-z_][A-Za-z0-9_]*\$|\$\$")
_SQL_PRAGMA_WRITES = {
    "journal_mode", "user_version", "schema_version", "application_id", "auto_vacuum",
    "wal_checkpoint", "optimize", "incremental_vacuum", "writable_schema", "foreign_keys",
    "locking_mode", "page_size",
}


def _scan_sql(sql, dialect="sqlite"):
    """Walk raw SQL and return ``(code, error)``.

    ``code`` is the statement with every string literal, quoted identifier and comment
    replaced by a single space, so keyword/structure scanning can never be hidden inside
    them. ``error`` is a user-facing message for unterminated literals/comments or for a
    MySQL executable comment (which the server would execute as code).
    """
    text = str(sql or "")
    dialect_key = str(dialect or "sqlite").strip().lower()
    is_mysql = "mysql" in dialect_key or "maria" in dialect_key
    out = []
    index, length = 0, len(text)

    def unterminated(kind):
        return "".join(out) + " ", "This SQL has an unterminated %s. Check the quoting and try again." % kind

    while index < length:
        char = text[index]
        if char == "'":
            # Single-quoted string: doubled quotes and backslash escapes are both honoured.
            cursor, closed = index + 1, False
            while cursor < length:
                current = text[cursor]
                # Backslash escaping is MySQL-specific; standard SQL (and SQLite/Postgres/
                # SQL Server/Oracle) treats it literally. Honouring it everywhere would let
                # `SELECT 'a\'; DELETE ...` hide the second statement from the scan.
                if current == "\\" and is_mysql and cursor + 1 < length:
                    cursor += 2
                    continue
                if current == "'":
                    if cursor + 1 < length and text[cursor + 1] == "'":
                        cursor += 2
                        continue
                    cursor += 1
                    closed = True
                    break
                cursor += 1
            if not closed:
                return unterminated("string literal")
            out.append(" ")
            index = cursor
            continue
        if char in ('"', "`"):
            quote = char
            cursor, closed = index + 1, False
            while cursor < length:
                if text[cursor] == quote:
                    if cursor + 1 < length and text[cursor + 1] == quote:
                        cursor += 2
                        continue
                    cursor += 1
                    closed = True
                    break
                cursor += 1
            if not closed:
                return unterminated("quoted identifier")
            out.append(" ")
            index = cursor
            continue
        if char == "[":
            cursor = text.find("]", index + 1)
            if cursor < 0:
                return unterminated("bracketed identifier")
            out.append(" ")
            index = cursor + 1
            continue
        if char == "-" and text.startswith("--", index):
            cursor = index + 2
            while cursor < length and text[cursor] not in "\r\n":
                cursor += 1
            out.append(" ")
            index = cursor
            continue
        if char == "#" and is_mysql:
            cursor = index + 1
            while cursor < length and text[cursor] not in "\r\n":
                cursor += 1
            out.append(" ")
            index = cursor
            continue
        if char == "/" and text.startswith("/*", index):
            if is_mysql and text.startswith("/*!", index):
                return "".join(out) + " ", (
                    "MySQL executable comments (/*! ... */) are not allowed in Data Studio. "
                    "Remove the comment and run a plain read-only query."
                )
            end = text.find("*/", index + 2)
            if end < 0:
                return unterminated("block comment")
            out.append(" ")
            index = end + 2
            continue
        if char == "$":
            tag_match = _SQL_DOLLAR_TAG.match(text, index)
            if tag_match:
                tag = tag_match.group(0)
                end = text.find(tag, tag_match.end())
                if end < 0:
                    return unterminated("dollar-quoted string")
                out.append(" ")
                index = end + len(tag)
                continue
        out.append(char)
        index += 1
    return "".join(out), None


def _strip_sql_redundant(sql, *, dialect="sqlite"):
    """Backwards-compatible helper: return SQL with literals/comments blanked."""
    code, _error = _scan_sql(sql, dialect=dialect)
    return code


def validate_read_sql(sql, *, dialect="sqlite"):
    """Validate that SQL is a single read-only statement.

    This is intentionally conservative: the studio is an analysis surface, not a DDL/DML
    administration console. Rejecting a rare read query is safer than allowing a write.
    The scanner runs on the *original* text so comments cannot hide a second statement.
    """
    stmt = str(sql or "").strip()
    if not stmt:
        raise StudioError("Enter a SQL query first.", kind="validation")
    dialect_key = str(dialect or "sqlite").strip().lower()
    code, scan_error = _scan_sql(stmt, dialect=dialect_key)
    if scan_error:
        raise StudioError(scan_error, kind="validation")

    # A statement separator with anything after it means a second statement.
    for position, char in enumerate(code):
        if char == ";" and code[position + 1:].strip():
            raise StudioError(
                "Run one statement at a time. Write operations are disabled in Data Studio.",
                kind="validation",
            )
    cleaned = code.strip()
    while cleaned.endswith(";"):
        cleaned = cleaned[:-1].rstrip()
    if not cleaned:
        raise StudioError("Enter a SQL query first.", kind="validation")

    match = re.match(r"([A-Za-z]+)", cleaned)
    first_keyword = match.group(1).upper() if match else ""
    if first_keyword not in _SQL_ALLOWED_FIRST:
        raise StudioError(
            "Data Studio runs read-only queries only (SELECT / WITH / SHOW / DESCRIBE / EXPLAIN).",
            kind="validation",
        )

    if first_keyword == "PRAGMA":
        if dialect_key != "sqlite":
            raise StudioError("PRAGMA is only available for SQLite sources.", kind="validation")
        if "=" in cleaned:
            raise StudioError(
                "PRAGMA statements that assign with '=' change the database and are disabled in Data Studio.",
                kind="validation",
            )
        pragma_match = re.match(
            r"PRAGMA\s+(?:[A-Za-z_][A-Za-z0-9_]*\s*\.\s*)?([A-Za-z_][A-Za-z0-9_]*)",
            cleaned,
            re.IGNORECASE,
        )
        pragma_name = pragma_match.group(1).lower() if pragma_match else ""
        if pragma_name in _SQL_PRAGMA_WRITES:
            raise StudioError(
                "This PRAGMA (%s) changes the database and is disabled in Data Studio." % pragma_name,
                kind="validation",
            )

    locking = re.search(r"\bFOR\s+(?:NO\s+KEY\s+)?UPDATE\b", cleaned, re.IGNORECASE)
    probe = cleaned
    if locking:
        # Do not report "UPDATE" for a locking read; it is not a write statement.
        probe = cleaned[:locking.start()] + " " * (locking.end() - locking.start()) + cleaned[locking.end():]
    if re.search(r"\bREPLACE\s+INTO\b", probe, re.IGNORECASE):
        raise StudioError(
            "The query contains a write operation (REPLACE INTO). Data Studio is read-only.",
            kind="validation",
        )
    forbidden = _SQL_FORBIDDEN.search(probe)
    if forbidden:
        raise StudioError(
            "The query contains a write operation (%s). Data Studio is read-only." % forbidden.group(1).upper(),
            kind="validation",
        )
    if locking:
        raise StudioError("locking reads are disabled in Data Studio", kind="validation")
    return stmt


# ---------------------------------------------------------------------------
# CSV, JSON and XLSX importers
# ---------------------------------------------------------------------------
def _detect_encoding(path):
    """Pick a text encoding from an explicit BOM, else strict UTF-8, else cp1252."""
    raw = path.open("rb").read(128 * 1024)
    if raw.startswith(codecs.BOM_UTF32_LE) or raw.startswith(codecs.BOM_UTF32_BE):
        return "utf-32"
    if raw.startswith(codecs.BOM_UTF16_LE) or raw.startswith(codecs.BOM_UTF16_BE):
        return "utf-16"
    if raw.startswith(codecs.BOM_UTF8):
        return "utf-8-sig"
    try:
        raw.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "cp1252"


def _sniff_delimiter(sample, ext, explicit):
    if explicit and explicit != "auto":
        return {"comma": ",", "tab": "\t", "semicolon": ";", "pipe": "|"}.get(explicit, explicit)
    if ext == ".tsv":
        return "\t"
    try:
        return csv.Sniffer().sniff(sample[:65536], delimiters=",;\t|").delimiter
    except csv.Error:
        return ","


def _iter_delimited(path, delimiter, encoding, limit=MAX_FILE_ROWS):
    """Yield up to ``limit`` rows; importers pass one row past the cap for truncation."""
    count = 0
    with path.open("r", encoding=encoding, errors="replace", newline="") as handle:
        if not delimiter:
            for line in handle:
                if count >= limit:
                    break
                yield [line.rstrip("\r\n")]
                count += 1
            return
        try:
            csv.field_size_limit(max(131072, min(8 * 1024 * 1024, path.stat().st_size + 1)))
        except Exception:
            pass
        reader = csv.reader(handle, delimiter=delimiter)
        for row in reader:
            if count >= limit:
                break
            yield row
            count += 1


_INT_TEXT = re.compile(r"[+-]?\d+")
_REAL_TEXT = re.compile(r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?")
_LEADING_ZERO_TEXT = re.compile(r"[+-]?0\d+")


def _is_identifier_like(text):
    """Values such as 01234 or 00501 are codes, not numbers; never strip their zeros."""
    return bool(_LEADING_ZERO_TEXT.fullmatch(str(text).strip()))


def _infer_column_type(values):
    seen = []
    for value in values:
        if value is None:
            continue
        text = str(value).strip()
        if text == "":
            continue
        seen.append(text)
        if len(seen) >= 80:
            break
    if not seen:
        return "TEXT"
    if all(_INT_TEXT.fullmatch(v) for v in seen):
        return "TEXT" if any(_is_identifier_like(v) for v in seen) else "INTEGER"
    if all(_REAL_TEXT.fullmatch(v) for v in seen):
        return "REAL"
    return "TEXT"


def _column_supports_type(values, sql_type):
    """True when every non-empty value can be stored as ``sql_type`` without corruption."""
    for value in values:
        if value is None:
            continue
        if isinstance(value, bool):
            continue
        if isinstance(value, int):
            continue
        if isinstance(value, float):
            if sql_type == "INTEGER" and not value.is_integer():
                return False
            continue
        text = str(value).strip()
        if not text:
            continue
        if sql_type == "INTEGER":
            if not _INT_TEXT.fullmatch(text) or _is_identifier_like(text):
                return False
        elif sql_type == "REAL":
            if not _REAL_TEXT.fullmatch(text):
                return False
    return True


def _coerce_value(value, sql_type):
    if value is None:
        return None
    if isinstance(value, (int, float, bool)):
        return value
    text = str(value)
    stripped = text.strip()
    # A blank cell means NULL for every column type (same as JSON/XLSX nulls).
    if not stripped:
        return None
    if sql_type == "INTEGER":
        if _INT_TEXT.fullmatch(stripped) and not _is_identifier_like(stripped):
            try:
                return int(stripped)
            except Exception:
                return text
        return text
    if sql_type == "REAL":
        if _REAL_TEXT.fullmatch(stripped):
            try:
                return float(stripped)
            except Exception:
                return text
        return text
    return text


def _read_json_rows(path, jsonl=False):
    """Read at most MAX_FILE_ROWS + 1 JSON records so truncation is detectable."""
    try:
        size = path.stat().st_size
    except OSError:
        size = 0
    if size > MAX_JSON_BYTES:
        raise StudioError(
            "JSON files larger than 256 MB are not supported. Convert the file to CSV or JSONL and retry.",
            kind="validation",
        )
    wanted = MAX_FILE_ROWS + 1
    if jsonl:
        rows = []
        with path.open("r", encoding="utf-8-sig", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if not line:
                    continue
                rows.append(json.loads(line))
                if len(rows) >= wanted:
                    break
        return rows

    with path.open("r", encoding="utf-8-sig", errors="replace") as handle:
        data = json.load(handle)
    if isinstance(data, dict):
        list_values = [v for v in data.values() if isinstance(v, list)]
        if len(list_values) == 1:
            data = list_values[0]
        else:
            data = [data]
    if not isinstance(data, list):
        data = [data]
    return data[:wanted]


def _rows_from_json(path, jsonl=False):
    """Return ``(headers, rows, truncated)`` for JSON/JSONL inputs."""
    data = _read_json_rows(path, jsonl=jsonl)
    truncated = len(data) > MAX_FILE_ROWS
    data = data[:MAX_FILE_ROWS]
    if not data:
        return [], [], truncated
    objects = [item if isinstance(item, dict) else {"value": item} for item in data]
    headers = []
    seen = set()
    for obj in objects:
        for key in obj.keys():
            if key not in seen:
                seen.add(key)
                headers.append(str(key))
    headers = headers[:MAX_FILE_COLUMNS]
    rows = []
    for obj in objects:
        row = []
        for key in headers:
            value = obj.get(key)
            if isinstance(value, (dict, list)):
                value = json.dumps(value, ensure_ascii=False, separators=(",", ":"))
            row.append(value)
        rows.append(row)
    return headers, rows, truncated


def _xml_local(tag):
    return str(tag).rsplit("}", 1)[-1]


def _xml_children(node, name):
    return [child for child in list(node) if _xml_local(child.tag) == name]


def _read_zip_member(archive, name):
    """Read one workbook XML part defensively (zip-bomb and XXE/entity-bomb guards)."""
    try:
        info = archive.getinfo(name)
    except KeyError:
        raise StudioError("The workbook does not contain a readable first worksheet.", kind="validation")
    if info.file_size > MAX_XLSX_PART_BYTES:
        raise StudioError(
            "This workbook contains an XML part larger than 64 MB and is not safe to open.",
            kind="validation",
        )
    data = archive.read(info)
    if re.search(br"<!\s*(?:DOCTYPE|ENTITY)\b", data, re.IGNORECASE):
        raise StudioError("This is not a safe workbook: DTD/entity declarations are not allowed.", kind="validation")
    return data


def _xlsx_rows(path):
    """Minimal, dependency-free XLSX reader for the first worksheet."""
    if path.stat().st_size > 120 * 1024 * 1024:
        raise StudioError("Excel files larger than 120 MB are not supported by the built-in reader.", kind="validation")
    try:
        archive = zipfile.ZipFile(path)
    except zipfile.BadZipFile:
        raise StudioError("This file is not a valid .xlsx workbook.", kind="validation")
    with archive:
        names = set(archive.namelist())
        shared = []
        if "xl/sharedStrings.xml" in names:
            root = ET.fromstring(_read_zip_member(archive, "xl/sharedStrings.xml"))
            for item in root:
                if _xml_local(item.tag) != "si":
                    continue
                shared.append("".join(t.text or "" for t in item.iter() if _xml_local(t.tag) == "t"))
        sheet_path = "xl/worksheets/sheet1.xml"
        try:
            if "xl/workbook.xml" not in names or "xl/_rels/workbook.xml.rels" not in names:
                raise KeyError("workbook relationships are missing")
            workbook = ET.fromstring(_read_zip_member(archive, "xl/workbook.xml"))
            rels = ET.fromstring(_read_zip_member(archive, "xl/_rels/workbook.xml.rels"))
            rel_map = {rel.attrib.get("Id"): rel.attrib.get("Target") for rel in rels}
            sheets = [node for node in workbook.iter() if _xml_local(node.tag) == "sheet"]
            if sheets:
                rel_id = sheets[0].attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id")
                target = rel_map.get(rel_id)
                if target:
                    target = target.lstrip("/")
                    sheet_path = target if target.startswith("xl/") else "xl/" + target
        except StudioError:
            raise
        except Exception:
            pass
        if sheet_path not in names:
            raise StudioError("The workbook does not contain a readable first worksheet.", kind="validation")
        root = ET.fromstring(_read_zip_member(archive, sheet_path))
        rows = []
        for row_node in root.iter():
            if _xml_local(row_node.tag) != "row":
                continue
            values = {}
            max_col = -1
            for cell in row_node:
                if _xml_local(cell.tag) != "c":
                    continue
                ref = cell.attrib.get("r", "")
                letters = re.match(r"([A-Za-z]+)", ref)
                col = 0
                if letters:
                    for ch in letters.group(1).upper():
                        col = col * 26 + (ord(ch) - 64)
                    col -= 1
                else:
                    col = len(values)
                max_col = max(max_col, col)
                cell_type = cell.attrib.get("t", "")
                value = None
                if cell_type == "inlineStr":
                    value = "".join(t.text or "" for t in cell.iter() if _xml_local(t.tag) == "t")
                else:
                    v_nodes = _xml_children(cell, "v")
                    if v_nodes:
                        value = v_nodes[0].text
                    if cell_type == "s" and value is not None:
                        try:
                            value = shared[int(value)]
                        except (ValueError, IndexError):
                            value = None
                    elif cell_type == "b":
                        value = "TRUE" if str(value) == "1" else "FALSE"
                values[col] = value
            if max_col < 0:
                continue
            rows.append([values.get(i) for i in range(max_col + 1)])
            if len(rows) >= MAX_FILE_ROWS + 2:
                break
        return rows


def _normalize_rows(raw_rows):
    """Split header/payload and pad all rows to a stable width."""
    rows = [list(row) for row in raw_rows if row is not None]
    if not rows:
        return [], []
    width = max((len(row) for row in rows), default=0)
    if width == 0:
        return [], []
    if width > MAX_FILE_COLUMNS:
        raise StudioError(
            "The file has %d columns; Data Studio supports up to %d columns per file." % (width, MAX_FILE_COLUMNS),
            kind="validation",
        )
    header_cells = list(rows[0]) + [None] * (width - len(rows[0]))
    headers = _unique_headers(header_cells)
    payload = []
    for row in rows[1:]:
        row = row + [None] * (width - len(row))
        payload.append(row[:len(headers)])
    return headers, payload


# ---------------------------------------------------------------------------
# Virtual SQLite databases for flat files
# ---------------------------------------------------------------------------
_FILE_CACHE = OrderedDict()
_FILE_CACHE_LOCK = threading.Lock()
_FILE_CACHE_LIMIT = 6


def _file_cache_key(source, path, file_kind):
    try:
        stat = path.stat()
        size, mtime = stat.st_size, stat.st_mtime_ns
    except OSError:
        size, mtime = 0, 0
    options = source.get("options") or {}
    return (
        str(path), size, mtime, file_kind,
        str(source.get("table") or ""),
        options.get("delimiter") or "auto",
        options.get("header", "auto"),
        options.get("encoding") or "",
    )


def _build_file_database(source, path, file_kind):
    """Import a flat file into an in-memory SQLite database, returning (conn, table, meta)."""
    options = source.get("options") or {}
    table = _sanitize_table_name(source.get("table") or path.stem)
    warnings = []
    truncated = False
    raw_rows = []
    header_option = options.get("header") if "header" in options else None
    if file_kind in ("csv", "tsv", "txt"):
        encoding = options.get("encoding") or _detect_encoding(path)
        sample = path.open("r", encoding=encoding, errors="replace").read(128 * 1024)
        delimiter = _sniff_delimiter(sample, path.suffix.lower(), options.get("delimiter"))
        if path.suffix.lower() == ".txt" and not re.search(r"[,;\t|]", sample):
            delimiter = None
        header_enabled = True if header_option is None else bool(header_option)
        # A .txt file with no detectable delimiter is free text: keep the first line.
        if file_kind == "txt" and delimiter is None and header_option is None:
            header_enabled = False
        # Read one row past the cap (plus the header) so an exactly-full file is not
        # reported as truncated; _normalize_rows then trims the payload.
        iterator_limit = MAX_FILE_ROWS + (1 if header_enabled else 0) + 1
        iterator = _iter_delimited(path, delimiter, encoding, limit=iterator_limit)
        raw_rows = list(iterator)
        if not header_enabled:
            width = max((len(r) for r in raw_rows), default=0)
            raw_rows.insert(0, ["Column_%d" % (i + 1) for i in range(width)])
    elif file_kind in ("json", "jsonl"):
        headers, payload, truncated = _rows_from_json(path, jsonl=(file_kind == "jsonl"))
        raw_rows = [headers] + payload if headers else []
    elif file_kind == "xlsx":
        raw_rows = _xlsx_rows(path)
    elif file_kind == "parquet":
        try:
            import pyarrow.parquet as pq  # type: ignore
        except Exception:
            raise StudioError(
                "Parquet support needs the optional connector pack. Install with: pip install pyarrow",
                kind="driver_missing",
            )
        parquet_file = pq.ParquetFile(str(path))
        headers = [str(name) for name in parquet_file.schema_arrow.names]
        payload = []
        for batch in parquet_file.iter_batches(batch_size=16384):
            for item in batch.to_pylist():
                payload.append([item.get(name) for name in parquet_file.schema_arrow.names])
                if len(payload) > MAX_FILE_ROWS:
                    break
            if len(payload) > MAX_FILE_ROWS:
                break
        truncated = len(payload) > MAX_FILE_ROWS
        raw_rows = [headers] + payload[:MAX_FILE_ROWS]
    else:
        raise StudioError("Unsupported data file format: %s" % path.suffix, kind="validation")

    headers, payload = _normalize_rows(raw_rows)
    if len(payload) > MAX_FILE_ROWS:
        truncated = True
        payload = payload[:MAX_FILE_ROWS]
    if not headers:
        headers = ["line"]
        payload = []
        warnings.append("The file appears to be empty.")

    sample = payload[:300]
    types = []
    for index in range(len(headers)):
        types.append(_infer_column_type([row[index] for row in sample]))
    # Sampling can miss a bad value deeper in the file. Validate every imported value so
    # SQLite never stores mixed types (for example "N/A" in a numeric column).
    for index, sql_type in enumerate(types):
        if sql_type in ("INTEGER", "REAL") and not _column_supports_type([row[index] for row in payload], sql_type):
            types[index] = "TEXT"
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.execute("CREATE TABLE %s (%s)" % (
        _quote_ident(table),
        ", ".join("%s %s" % (_quote_ident(name), sql_type) for name, sql_type in zip(headers, types)),
    ))
    placeholders = ", ".join("?" for _ in headers)
    insert_sql = "INSERT INTO %s VALUES (%s)" % (_quote_ident(table), placeholders)
    converted = []
    for row in payload:
        converted.append([_coerce_value(value, sql_type) for value, sql_type in zip(row, types)])
    for start in range(0, len(converted), 1000):
        conn.executemany(insert_sql, converted[start:start + 1000])
    conn.commit()
    conn.row_factory = sqlite3.Row
    if truncated:
        warnings.append("Only the first %s rows were imported for analysis." % format(MAX_FILE_ROWS, ","))
    return conn, table, {"headers": headers, "types": types, "rowCount": len(payload), "truncated": truncated, "warnings": warnings}


_FILE_BUILD_LOCKS = {}
_FILE_BUILD_LOCKS_GUARD = threading.Lock()


def _file_build_lock(key):
    with _FILE_BUILD_LOCKS_GUARD:
        return _FILE_BUILD_LOCKS.setdefault(key, threading.Lock())


def _get_file_database(source):
    path = _source_path(source)
    file_kind = _source_file_kind(source)
    if file_kind == "sqlite":
        raise StudioError("This source is a SQLite database, not a flat file.", kind="validation")
    key = _file_cache_key(source, path, file_kind)
    with _FILE_CACHE_LOCK:
        cached = _FILE_CACHE.get(key)
        if cached:
            _FILE_CACHE.move_to_end(key)
            return cached
    # Build outside the global cache lock; a per-key lock keeps one build per descriptor.
    with _file_build_lock(key):
        with _FILE_CACHE_LOCK:
            cached = _FILE_CACHE.get(key)
            if cached:
                _FILE_CACHE.move_to_end(key)
                return cached
        try:
            conn, table, meta = _build_file_database(source, path, file_kind)
        except StudioError:
            raise
        except LookupError as exc:
            detail = str(exc)
            if "encoding" in detail.lower() or "codec" in detail.lower():
                raise StudioError(
                    "The selected text encoding is not supported (%s). Choose UTF-8 or cp1252." % detail,
                    kind="validation",
                )
            raise StudioError("Could not import the file: %s" % detail, kind="validation")
        except UnicodeDecodeError as exc:
            raise StudioError(
                "The file could not be decoded as text (byte %s). Try a different encoding." % getattr(exc, "start", "?"),
                kind="validation",
            )
        except json.JSONDecodeError as exc:
            raise StudioError("The JSON file is not valid JSON: %s" % exc, kind="validation")
        except csv.Error as exc:
            raise StudioError("The delimited file could not be parsed: %s" % exc, kind="validation")
        except sqlite3.OperationalError as exc:
            if "too many columns" in str(exc).lower():
                raise StudioError(
                    "The file has too many columns for the analysis engine (limit %d)." % MAX_FILE_COLUMNS,
                    kind="validation",
                )
            raise StudioError("Could not build the analysis table: %s" % exc, kind="validation")
        entry = {"conn": conn, "table": table, "meta": meta, "lock": threading.Lock()}
        evicted = []
        with _FILE_CACHE_LOCK:
            existing = _FILE_CACHE.get(key)
            if existing is not None:
                # Another thread finished the same build first; keep its connection.
                _close_quietly(conn)
                _FILE_CACHE.move_to_end(key)
                return existing
            _FILE_CACHE[key] = entry
            _FILE_CACHE.move_to_end(key)
            while len(_FILE_CACHE) > _FILE_CACHE_LIMIT:
                _old_key, old_entry = _FILE_CACHE.popitem(last=False)
                evicted.append(old_entry)
        for old_entry in evicted:
            # Wait for any in-flight query on the evicted entry before closing its handle.
            lock = old_entry.get("lock")
            if lock is not None:
                with lock:
                    _close_quietly(old_entry.get("conn"))
            else:
                _close_quietly(old_entry.get("conn"))
        return entry


# ---------------------------------------------------------------------------
# External drivers
# ---------------------------------------------------------------------------
def _driver_hint(kind):
    info = DRIVER_GUIDANCE.get(kind) or {}
    message = "The %s connector needs the optional %s package." % (SOURCE_KINDS.get(kind, {}).get("label", kind), info.get("package", "driver"))
    extras = []
    if info.get("install"):
        extras.append("Install with: %s." % info["install"])
    if info.get("detail"):
        extras.append(info["detail"])
    if extras:
        message += " " + " ".join(extras)
    return message


def _import_optional(module_name, kind, package_alias=None):
    try:
        return __import__(module_name)
    except Exception as exc:
        if package_alias:
            try:
                return __import__(package_alias)
            except Exception:
                pass
        raise StudioError(_driver_hint(kind) + " (%s)" % exc, kind="driver_missing")


def _server_value(source, key, default=""):
    value = (source or {}).get(key)
    return default if value is None or value == "" else value


def _odbc_driver(source, kind):
    try:
        import pyodbc  # type: ignore
    except Exception:
        raise StudioError(_driver_hint(kind), kind="driver_missing")
    requested = str(source.get("odbcDriver") or "").strip()
    available = list(pyodbc.drivers())
    if requested and requested in available:
        return requested, pyodbc
    if kind == "access":
        for candidate in ("Microsoft Access Driver (*.mdb, *.accdb)", "Microsoft Access Driver (*.mdb)"):
            if candidate in available:
                return candidate, pyodbc
    else:
        for candidate in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server", "SQL Server"):
            if candidate in available:
                return candidate, pyodbc
    found = [d for d in available if ("SQL Server" in d if kind == "sqlserver" else "Access" in d)]
    if found:
        return found[0], pyodbc
    detail = DRIVER_GUIDANCE.get(kind, {}).get("driver")
    raise StudioError(
        "ODBC driver not found%s. Install the ODBC driver, then reconnect." %
        ((" (%s)" % detail) if detail else ""),
        kind="driver_missing",
    )


def _accepts_kwarg(func, name):
    try:
        parameters = inspect.signature(func).parameters
    except (TypeError, ValueError):
        return False
    if name in parameters:
        return True
    return any(param.kind is inspect.Parameter.VAR_KEYWORD for param in parameters.values())


def _execute_best_effort(conn, sql):
    """Run a session-level safety statement, ignoring unsupported statements."""
    try:
        cur = conn.cursor()
        try:
            cur.execute(sql)
        finally:
            try:
                cur.close()
            except Exception:
                pass
    except Exception:
        pass


def _connect_external(source):
    """Open an optional external connection, returning (connection, dialect, server_version)."""
    kind = str(source.get("kind") or "").lower()
    password = str(source.get("password") or "")
    if kind == "sqlserver":
        driver, pyodbc = _odbc_driver(source, kind)
        host = str(_server_value(source, "host", "localhost"))
        port = _server_value(source, "port", 1433)
        database = str(_server_value(source, "database", "master"))
        timeout = _clamp_int(source.get("timeout"), 12, 3, 120)
        parts = [
            "DRIVER={%s}" % driver,
            "SERVER=%s,%s" % (host, port),
            "DATABASE=%s" % database,
            "UID=%s" % _server_value(source, "user"),
            "PWD=%s" % password,
            "Encrypt=%s" % ("yes" if source.get("encrypt", True) else "no"),
            "TrustServerCertificate=%s" % ("yes" if source.get("trustCertificate", True) else "no"),
            "Connection Timeout=%d" % timeout,
        ]
        conn = pyodbc.connect(";".join(parts), timeout=timeout, autocommit=False)
        conn.timeout = 30
        version = _try_scalar(conn, "SELECT @@VERSION")
        return conn, "sqlserver", version

    if kind == "access":
        driver, pyodbc = _odbc_driver(source, kind)
        path = _source_path(source)
        parts = ["DRIVER={%s}" % driver, "DBQ=%s" % path]
        if source.get("user"):
            parts.append("UID=%s" % source.get("user"))
        if password:
            parts.append("PWD=%s" % password)
        conn = pyodbc.connect(";".join(parts), timeout=12, autocommit=False)
        conn.timeout = 30
        return conn, "access", "Microsoft Access"

    if kind == "oracle":
        oracledb = _import_optional("oracledb", kind)
        host = str(_server_value(source, "host", "localhost"))
        port = _server_value(source, "port", 1521)
        service = str(_server_value(source, "service", "") or source.get("database", "") or "")
        dsn = str(source.get("dsn") or "").strip() or ("%s:%s/%s" % (host, port, service) if service else "%s:%s" % (host, port))
        conn = oracledb.connect(user=str(_server_value(source, "user")), password=password, dsn=dsn)
        try:
            conn.call_timeout = 30000
        except Exception:
            pass
        _execute_best_effort(conn, "SET TRANSACTION READ ONLY")
        version = ""
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT banner FROM v$version WHERE ROWNUM = 1")
                row = cur.fetchone()
                version = str(row[0]) if row else ""
        except Exception:
            pass
        return conn, "oracle", version

    if kind == "trino":
        trino = _import_optional("trino", kind)
        kwargs = {
            "host": str(_server_value(source, "host", "localhost")),
            "port": _clamp_int(source.get("port"), 8080, 1, 65535),
            "user": str(_server_value(source, "user", "kungfu-whale")),
            "catalog": str(_server_value(source, "catalog", "hive")),
            "schema": str(_server_value(source, "schema", "default")),
            "http_scheme": str(_server_value(source, "httpScheme", "http")),
        }
        if password:
            try:
                import trino.auth as trino_auth  # type: ignore
                kwargs["auth"] = trino_auth.BasicAuthentication(str(_server_value(source, "user")), password)
            except Exception:
                pass
        conn = None
        if _accepts_kwarg(trino.dbapi.connect, "request_timeout"):
            try:
                conn = trino.dbapi.connect(request_timeout=30, **kwargs)
            except TypeError:
                conn = None
        if conn is None:
            conn = trino.dbapi.connect(**kwargs)
        version = _try_scalar(conn, "SELECT version()")
        return conn, "trino", version

    if kind == "postgres":
        statement_options = "-c statement_timeout=30000"
        try:
            import psycopg  # type: ignore
            conn = psycopg.connect(
                host=str(_server_value(source, "host", "localhost")),
                port=_clamp_int(source.get("port"), 5432, 1, 65535),
                dbname=str(_server_value(source, "database", "postgres")),
                user=str(_server_value(source, "user", "postgres")),
                password=password,
                connect_timeout=12,
                options=statement_options,
            )
            try:
                conn.read_only = True
            except Exception:
                pass
        except ImportError:
            try:
                import psycopg2  # type: ignore
            except Exception:
                raise StudioError(_driver_hint(kind), kind="driver_missing")
            conn = psycopg2.connect(
                host=str(_server_value(source, "host", "localhost")),
                port=_clamp_int(source.get("port"), 5432, 1, 65535),
                dbname=str(_server_value(source, "database", "postgres")),
                user=str(_server_value(source, "user", "postgres")),
                password=password,
                connect_timeout=12,
                options=statement_options,
            )
            try:
                conn.set_session(readonly=True)
            except Exception:
                pass
        version = _try_scalar(conn, "SHOW server_version")
        return conn, "postgres", version

    if kind == "mysql":
        pymysql = _import_optional("pymysql", kind)
        conn = pymysql.connect(
            host=str(_server_value(source, "host", "localhost")),
            port=_clamp_int(source.get("port"), 3306, 1, 65535),
            user=str(_server_value(source, "user", "root")),
            password=password,
            database=str(_server_value(source, "database", "") or None),
            connect_timeout=12,
            read_timeout=30,
            charset="utf8mb4",
        )
        _execute_best_effort(conn, "SET SESSION TRANSACTION READ ONLY")
        # Keep backslash escaping enabled so the read-only scanner and the server agree on
        # string boundaries (NO_BACKSLASH_ESCAPES would otherwise open a scan bypass).
        _execute_best_effort(conn, "SET SESSION sql_mode = REPLACE(@@sql_mode, 'NO_BACKSLASH_ESCAPES', '')")
        _execute_best_effort(conn, "SET SESSION MAX_EXECUTION_TIME=30000")
        version = _try_scalar(conn, "SELECT VERSION()")
        return conn, "mysql", version

    raise StudioError("Unsupported data source type: %s" % (kind or "unknown"), kind="config")


def _try_scalar(conn, sql):
    try:
        cur = conn.cursor()
        try:
            cur.execute(sql)
            row = cur.fetchone()
            return str(row[0])[:500] if row and row[0] is not None else ""
        finally:
            try:
                cur.close()
            except Exception:
                pass
    except Exception:
        return ""


_SECRET_KEYS = {"password", "pwd", "secret", "token", "apikey", "api_key", "credential", "credentials"}
_DSN_KEYS = {"dsn", "connectionstring", "connection_string"}
_DSN_URL_PASSWORD_RE = re.compile(r"(?i)(://[^/\s:@]+:)([^@\s/]+)(@)")
_DSN_SLASH_PASSWORD_RE = re.compile(r"(?<![A-Za-z0-9_:/\\.-])([A-Za-z0-9_.\-]+/)([^@\s/:]+)(@)")
_DSN_KEY_PASSWORD_RE = re.compile(r"(?i)(\b(?:PWD|PASSWORD)\s*=\s*)([^;\s]+)")
_MASK = "••••"


def _mask_dsn(value):
    """Mask the password inside a DSN/connection string, keeping the host/user visible."""
    text = str(value if value is not None else "")
    text = _DSN_KEY_PASSWORD_RE.sub(lambda m: m.group(1) + _MASK, text)
    text = _DSN_URL_PASSWORD_RE.sub(lambda m: m.group(1) + _MASK + m.group(3), text)
    text = _DSN_SLASH_PASSWORD_RE.sub(lambda m: m.group(1) + _MASK + m.group(3), text)
    return text


def _dsn_secrets(value):
    """Extract password fragments from a DSN/connection string."""
    text = str(value if value is not None else "")
    found = []
    for pattern in (_DSN_URL_PASSWORD_RE, _DSN_SLASH_PASSWORD_RE, _DSN_KEY_PASSWORD_RE):
        for match in pattern.finditer(text):
            found.append(match.group(2))
    return found


def _redact(message, source):
    text = str(message or "")
    source = source or {}
    secrets = []
    password = str(source.get("password") or "")
    if len(password) >= 3:
        secrets.append(password)
    for key in ("dsn", "connectionString", "connection_string", "connectionstring"):
        if source.get(key):
            secrets.extend(_dsn_secrets(source.get(key)))
    # Mask DSN-shaped password fragments, then literal secrets from the descriptor.
    text = _mask_dsn(text)
    for secret in secrets:
        if len(secret) >= 3:
            text = text.replace(secret, "••••••")
    return text[:1200]


def _close_quietly(conn):
    try:
        conn.close()
    except Exception:
        pass


# ---------------------------------------------------------------------------
# Schema introspection
# ---------------------------------------------------------------------------
def _table_accumulator():
    return {"tables": OrderedDict(), "columnCount": 0, "truncated": False}


def _add_table(acc, schema_name, table_name, table_type="TABLE"):
    key = (str(schema_name or ""), str(table_name))
    if key not in acc["tables"]:
        if len(acc["tables"]) >= MAX_SCHEMA_TABLES:
            acc["truncated"] = True
            return None
        acc["tables"][key] = {
            "schema": str(schema_name or ""),
            "name": str(table_name),
            "type": "view" if "VIEW" in str(table_type).upper() else "table",
            "columns": [],
        }
    return acc["tables"][key]


def _add_column(acc, table, name, data_type="", nullable=None, pk=False, fk=None, position=None,
                unique=False):
    if table is None or not name:
        return
    if acc["columnCount"] >= MAX_SCHEMA_COLUMNS:
        acc["truncated"] = True
        return
    col = {"name": str(name), "type": str(data_type or ""), "nullable": nullable, "pk": bool(pk)}
    if unique:
        col["unique"] = True
    if fk:
        col["fk"] = fk
    if position is not None:
        col["position"] = position
    table["columns"].append(col)
    acc["columnCount"] += 1


def _finish_schema(acc):
    tables = list(acc["tables"].values())
    for table in tables:
        table["columns"].sort(key=lambda c: c.get("position", 0))
        for col in table["columns"]:
            col.pop("position", None)
    return tables


def _schema_sqlite(path):
    conn = sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True)
    try:
        try:
            conn.execute("PRAGMA query_only=ON")
        except Exception:
            pass
        acc = _table_accumulator()
        cur = conn.cursor()
        cur.execute("SELECT name, type FROM sqlite_master WHERE type IN ('table','view') AND name NOT LIKE 'sqlite_%' ORDER BY name")
        for name, table_type in cur.fetchall():
            table = _add_table(acc, "main", name, table_type)
            fk_map = {}
            unique_columns = set()
            try:
                fk_cur = conn.cursor()
                fk_cur.execute("PRAGMA foreign_key_list(%s)" % _quote_ident(name))
                for row in fk_cur.fetchall():
                    fk_map[row[3]] = {"ref_table": row[2], "ref_column": row[4]}
            except Exception:
                pass
            try:
                # Single-column UNIQUE indexes tell the catalogue whether a
                # foreign-key column is one-to-one with its target.  Composite
                # or partial indexes do not make any one column unique.
                idx_cur = conn.cursor()
                idx_cur.execute("PRAGMA index_list(%s)" % _quote_ident(name))
                for idx in idx_cur.fetchall():
                    if len(idx) < 3 or not idx[2]:
                        continue
                    if len(idx) > 4 and idx[4]:
                        continue
                    info_cur = conn.cursor()
                    info_cur.execute("PRAGMA index_info(%s)" % _quote_ident(idx[1]))
                    indexed = [row[2] for row in info_cur.fetchall() if row[2] is not None]
                    info_cur.close()
                    if len(indexed) == 1:
                        unique_columns.add(indexed[0])
            except Exception:
                pass
            try:
                col_cur = conn.cursor()
                col_cur.execute("PRAGMA table_info(%s)" % _quote_ident(name))
                for row in col_cur.fetchall():
                    _add_column(acc, table, row[1], row[2], not bool(row[3]), bool(row[5]),
                                fk_map.get(row[1]), row[0], row[1] in unique_columns)
            except Exception:
                pass
        return _finish_schema(acc), acc["truncated"]
    finally:
        conn.close()


def _schema_file(source):
    entry = _get_file_database(source)
    headers, types = entry["meta"]["headers"], entry["meta"]["types"]
    table = {
        "schema": "main", "name": entry["table"], "type": "table", "rowCount": entry["meta"]["rowCount"],
        "columns": [{"name": name, "type": sql_type, "nullable": True, "pk": False} for name, sql_type in zip(headers, types)],
    }
    return [table], False


def _schema_external(conn, dialect):
    acc = _table_accumulator()
    cur = conn.cursor()
    try:
        if dialect == "sqlserver":
            cur.execute(
                "SELECT TOP 2600 c.TABLE_SCHEMA, c.TABLE_NAME, t.TABLE_TYPE, c.COLUMN_NAME, c.DATA_TYPE, "
                "c.IS_NULLABLE, c.ORDINAL_POSITION "
                "FROM INFORMATION_SCHEMA.COLUMNS c "
                "JOIN INFORMATION_SCHEMA.TABLES t ON t.TABLE_SCHEMA=c.TABLE_SCHEMA AND t.TABLE_NAME=c.TABLE_NAME "
                "ORDER BY c.TABLE_SCHEMA, c.TABLE_NAME, c.ORDINAL_POSITION"
            )
            for row in cur.fetchall():
                table = _add_table(acc, row[0], row[1], row[2])
                _add_column(acc, table, row[3], row[4], str(row[5]).upper() == "YES", False, None, row[6])
        elif dialect == "access":
            tables = []
            try:
                for row in cur.tables(tableType="TABLE").fetchall():
                    tables.append((row.table_schem, row.table_name, "TABLE"))
            except Exception:
                tables = []
            for schema_name, table_name, table_type in tables[:MAX_SCHEMA_TABLES]:
                table = _add_table(acc, schema_name, table_name, table_type)
                try:
                    cols = cur.columns(table=table_name).fetchall()
                except Exception:
                    cols = []
                for index, col in enumerate(cols):
                    _add_column(acc, table, col.column_name, col.type_name, col.nullable, False, None, index)
        elif dialect == "oracle":
            cur.execute(
                "SELECT c.owner, c.table_name, c.column_name, c.data_type, c.nullable, c.column_id "
                "FROM all_tab_columns c "
                "JOIN all_tables t ON t.owner=c.owner AND t.table_name=c.table_name "
                "WHERE c.owner = SYS_CONTEXT('USERENV','CURRENT_SCHEMA') "
                "ORDER BY c.table_name, c.column_id"
            )
            for row in cur.fetchall():
                table = _add_table(acc, row[0], row[1], "TABLE")
                _add_column(acc, table, row[2], row[3], str(row[4]).upper() == "Y", False, None, row[5])
            try:
                cur.execute(
                    "SELECT owner, view_name FROM all_views WHERE owner = SYS_CONTEXT('USERENV','CURRENT_SCHEMA') ORDER BY view_name"
                )
                for owner, view_name in cur.fetchall():
                    _add_table(acc, owner, view_name, "VIEW")
            except Exception:
                pass
        elif dialect == "trino":
            try:
                cur.execute("SHOW TABLES")
                table_names = [row[0] for row in cur.fetchall()]
                for name in table_names[:MAX_SCHEMA_TABLES]:
                    table = _add_table(acc, "", name, "TABLE")
                    try:
                        desc = conn.cursor()
                        desc.execute("DESCRIBE %s" % _quote_ident(name))
                        for index, row in enumerate(desc.fetchall()):
                            _add_column(acc, table, row[0], row[1], True, False, None, index)
                        desc.close()
                    except Exception:
                        pass
            except Exception:
                pass
        else:
            cur.execute(
                "SELECT c.table_schema, c.table_name, t.table_type, c.column_name, c.data_type, "
                "c.is_nullable, c.ordinal_position "
                "FROM information_schema.columns c "
                "JOIN information_schema.tables t ON t.table_schema=c.table_schema AND t.table_name=c.table_name "
                "WHERE c.table_schema NOT IN ('pg_catalog','information_schema','mysql','performance_schema','sys') "
                "ORDER BY c.table_schema, c.table_name, c.ordinal_position"
            )
            for row in cur.fetchall():
                table = _add_table(acc, row[0], row[1], row[2])
                _add_column(acc, table, row[3], row[4], str(row[5]).upper() == "YES", False, None, row[6])
    finally:
        try:
            cur.close()
        except Exception:
            pass
    return _finish_schema(acc), acc["truncated"]


def describe_source(source):
    """Return a connection test plus schema for a source descriptor."""
    source = source or {}
    kind = str(source.get("kind") or "").lower()
    started = time.perf_counter()
    if kind not in SOURCE_KINDS:
        raise StudioError("Choose a valid data source type.", kind="validation")
    warnings = []
    server_version = ""
    latency_ms = None
    if kind == "sqlite":
        path = _source_path(source)
        tables, truncated = _schema_sqlite(path)
        if truncated:
            warnings.append("The schema is large; only the first %d tables/columns are shown." % MAX_SCHEMA_TABLES)
    elif kind == "file":
        file_kind = _source_file_kind(source)
        path = _source_path(source)
        if path.suffix.lower() in DB_FILE_EXTS:
            raise StudioError("This file is a SQLite database. Open it with the SQLite source type.", kind="validation")
        if file_kind not in ("csv", "tsv", "txt", "json", "jsonl", "xlsx", "parquet"):
            raise StudioError("Unsupported file type. Use CSV, TSV, TXT, JSON, JSONL, XLSX or Parquet.", kind="validation")
        tables, truncated = _schema_file(source)
        entry = _get_file_database(source)
        warnings.extend(entry["meta"].get("warnings") or [])
        truncated = bool(truncated or entry["meta"].get("truncated"))
    else:
        try:
            conn, dialect, server_version = _connect_external(source)
            try:
                tables, truncated = _schema_external(conn, dialect)
            finally:
                _close_quietly(conn)
        except StudioError:
            raise
        except Exception as exc:
            raise StudioError("Connection failed: %s" % _redact(exc, source), kind="connection")
        if truncated:
            warnings.append("The schema is large; only the first %d tables/columns are shown." % MAX_SCHEMA_TABLES)
    latency_ms = int((time.perf_counter() - started) * 1000)
    dialect = SOURCE_KINDS[kind]["dialect"] if kind != "file" else "SQLite (virtual)"
    return {
        "ok": True,
        "source": source.get("name") or kind,
        "kind": kind,
        "dialect": dialect,
        "serverVersion": server_version,
        "latencyMs": latency_ms,
        "tableCount": len(tables),
        "tables": tables,
        "truncated": bool(truncated),
        "warnings": warnings,
    }


# ---------------------------------------------------------------------------
# Query execution
# ---------------------------------------------------------------------------
def _rows_for_description(description, rows, limit):
    columns = []
    column_types = []
    for item in description or []:
        name = getattr(item, "name", None) or (item[0] if isinstance(item, (tuple, list)) else None)
        type_code = getattr(item, "type_code", None) or (item[1] if isinstance(item, (tuple, list)) and len(item) > 1 else None)
        columns.append(str(name or "column"))
        column_types.append(_type_name(type_code))
    truncated = len(rows) > limit
    safe_rows = [[_json_value(v) for v in row] for row in rows[:limit]]
    return columns, column_types, safe_rows, truncated


def _type_name(code):
    text = str(code or "")
    match = re.search(r"\.([A-Za-z_]+)'?$", text)
    return match.group(1) if match else text[:32]


def _run_sqlite(sql, path=None, conn=None, limit=500):
    own = conn is None
    if conn is None:
        conn = sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True, timeout=10)
        try:
            conn.execute("PRAGMA query_only=ON")
        except Exception:
            pass
        # Bound per-value and per-SQL memory so `randomblob(1e9)`-style queries cannot exhaust
        # the server process before the progress handler fires (Python 3.11+).
        try:
            if hasattr(conn, "setlimit"):
                conn.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, 64 * 1024 * 1024)
                conn.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 1024 * 1024)
        except Exception:
            pass
    try:
        counter = {"n": 0}
        deadline = time.time() + 5.0

        def progress():
            counter["n"] += 1
            return 1 if (counter["n"] > 350000 or time.time() > deadline) else 0

        try:
            conn.set_progress_handler(progress, 1000)
        except Exception:
            pass
        cur = conn.cursor()
        cur.execute(sql)
        fetched = cur.fetchmany(limit + 1)
        columns, types, rows, truncated = _rows_for_description(cur.description, fetched, limit)
        return columns, types, rows, truncated
    except sqlite3.DatabaseError as exc:
        raise StudioError("Query error: %s" % exc, kind="query")
    finally:
        try:
            conn.set_progress_handler(None, 1000)
        except Exception:
            pass
        if own:
            try:
                conn.close()
            except Exception:
                pass


def _run_external(source, sql, limit):
    conn = None
    try:
        conn, dialect, _ = _connect_external(source)
        if dialect == "mysql":
            # Session-level execution cap; ignore servers that do not support it.
            _execute_best_effort(conn, "SET SESSION MAX_EXECUTION_TIME=30000")
            _execute_best_effort(conn, "SET SESSION sql_mode = REPLACE(@@sql_mode, 'NO_BACKSLASH_ESCAPES', '')")
        cur = conn.cursor()
        try:
            cur.execute(sql)
            fetched = cur.fetchmany(limit + 1)
            columns, types, rows, truncated = _rows_for_description(cur.description, fetched, limit)
            return columns, types, rows, truncated
        finally:
            try:
                cur.close()
            except Exception:
                pass
    except StudioError:
        raise
    except Exception as exc:
        raise StudioError("Query error: %s" % _redact(exc, source), kind="query")
    finally:
        if conn is not None:
            _close_quietly(conn)


def run_query(source, sql, limit=500):
    source = source or {}
    kind = str(source.get("kind") or "").lower()
    if kind not in SOURCE_KINDS:
        raise StudioError("Choose a data source before running a query.", kind="validation")
    limit = _clamp_int(limit, 500, 1, MAX_QUERY_ROWS)
    dialect = SOURCE_KINDS[kind]["dialect"]
    validated = validate_read_sql(sql, dialect=("sqlite" if kind in ("sqlite", "file") else dialect))
    started = time.perf_counter()
    table_name = ""
    warning = ""
    source_truncated = False
    if kind == "sqlite":
        path = _source_path(source)
        columns, types, rows, truncated = _run_sqlite(validated, path=path, limit=limit)
    elif kind == "file":
        entry = _get_file_database(source)
        table_name = entry["table"]
        with entry["lock"]:
            columns, types, rows, truncated = _run_sqlite(validated, conn=entry["conn"], limit=limit)
        warning = "; ".join(entry["meta"].get("warnings") or [])
        source_truncated = bool(entry["meta"].get("truncated"))
    else:
        columns, types, rows, truncated = _run_external(source, validated, limit)
    elapsed = int((time.perf_counter() - started) * 1000)
    return {
        "ok": True,
        "columns": columns,
        "columnTypes": types,
        "rows": rows,
        "truncated": bool(truncated),
        "sourceTruncated": source_truncated,
        "rowCount": len(rows),
        "limit": limit,
        "elapsedMs": elapsed,
        "table": table_name,
        "warning": warning,
    }


# ---------------------------------------------------------------------------
# Workspace files, uploads and persistence
# ---------------------------------------------------------------------------
def _folder_or_default(folder):
    raw = str(folder or "").strip()
    if raw:
        path = Path(raw).expanduser()
        try:
            path = path.resolve()
        except OSError:
            pass
        if not path.is_dir():
            raise StudioError("Working folder not found: %s" % path, kind="not_found")
        return path, "workspace"
    return Path(__file__).resolve().parent, "app"


def _studio_dir(folder, create=False):
    base, scope = _folder_or_default(folder)
    path = base / STUDIO_DIR
    if create:
        path.mkdir(parents=True, exist_ok=True)
        (path / EXPORT_DIR).mkdir(parents=True, exist_ok=True)
        (path / UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
    return path, scope


def scan_data_files(folder, max_depth=4):
    base, scope = _folder_or_default(folder)
    if not str(folder or "").strip():
        return {"ok": True, "files": [], "scope": scope}
    base_str = str(base)
    items = []
    skip = {".git", "node_modules", "__pycache__", ".venv", "venv", ".kungfu-studio", ".checkpoints", ".checkpoints-trash", ".sessions", "dist"}
    skip_files = {
        "readme.md", "readme.txt", "license", "license.txt", "notice", "changelog.md",
        "requirements.txt", "pyproject.toml", "package.json", "package-lock.json",
        "tsconfig.json", "jsconfig.json", "composer.json", "cargo.toml", "go.mod",
        ".gitignore", ".gitattributes", "privacy.md", "code_signing.md",
    }
    for root, dirs, files in os.walk(base_str):
        try:
            depth = len(Path(root).relative_to(base).parts)
        except ValueError:
            depth = 0
        if depth >= max_depth:
            dirs[:] = []
        dirs[:] = [d for d in dirs if d not in skip and not d.startswith(".")]
        for name in files:
            lower_name = name.lower()
            if name.startswith(".") or lower_name in skip_files:
                continue
            ext = Path(name).suffix.lower()
            if ext not in DATA_FILE_EXTS and ext not in DB_FILE_EXTS:
                continue
            full = Path(root) / name
            try:
                stat = full.stat()
            except OSError:
                continue
            rel = full.relative_to(base).as_posix()
            items.append({
                "name": name,
                "relativePath": rel,
                "path": str(full),
                "ext": ext.lstrip("."),
                "kind": "sqlite" if ext in DB_FILE_EXTS else "file",
                "size": stat.st_size,
                "modified": stat.st_mtime,
            })
            if len(items) >= MAX_SCAN_FILES:
                break
        if len(items) >= MAX_SCAN_FILES:
            break
    items.sort(key=lambda item: (-item["modified"], item["relativePath"].lower()))
    return {"ok": True, "files": items, "scope": scope, "truncated": len(items) >= MAX_SCAN_FILES}


_WINDOWS_RESERVED_NAMES = {"con", "prn", "aux", "nul"} | {
    "%s%d" % (prefix, number) for prefix in ("com", "lpt") for number in range(1, 10)
}


def _sanitize_filename(name, default="export"):
    base = Path(str(name or "")).name
    base = re.sub(r"[^\w\-. ()\[\]]+", "_", base, flags=re.UNICODE).strip(" .")
    stem = base.split(".", 1)[0].strip().lower()
    if base and stem in _WINDOWS_RESERVED_NAMES:
        # Windows reserves CON, PRN, AUX, NUL, COM1-9 and LPT1-9 (including with extensions).
        base = "_" + base
    return base[:180] or default


def save_export(folder, filename, content, encoding="utf-8"):
    if content is None:
        raise StudioError("Nothing to export.", kind="validation")
    if isinstance(content, str):
        data = content.encode(encoding)
    elif isinstance(content, (bytes, bytearray)):
        data = bytes(content)
    else:
        data = str(content).encode(encoding)
    if len(data) > MAX_EXPORT_BYTES:
        raise StudioError("The export is too large (limit 32 MB).", kind="validation")
    directory, scope = _studio_dir(folder, create=True)
    target = directory / EXPORT_DIR / _sanitize_filename(filename, "export.txt")
    suffix, counter = target.suffix, 2
    while target.exists():
        target = target.with_name(target.stem + "-%d%s" % (counter, suffix))
        counter += 1
    target.write_bytes(data)
    return {"ok": True, "path": str(target), "name": target.name, "size": len(data), "scope": scope}


def save_upload(folder, filename, data_base64):
    safe_name = _sanitize_filename(filename, "upload.csv")
    try:
        raw = base64.b64decode(str(data_base64 or ""), validate=True)
    except Exception:
        raise StudioError("The uploaded file is not valid base64 data.", kind="validation")
    if len(raw) > MAX_UPLOAD_BYTES:
        raise StudioError("Files larger than 25 MB must be opened from a local path.", kind="validation")
    if len(raw) == 0:
        raise StudioError("The uploaded file is empty.", kind="validation")
    directory, scope = _studio_dir(folder, create=True)
    target = directory / UPLOAD_DIR / safe_name
    suffix, counter = target.suffix, 2
    while target.exists():
        target = target.with_name(target.stem + "-%d%s" % (counter, suffix))
        counter += 1
    target.write_bytes(raw)
    return {"ok": True, "path": str(target), "name": target.name, "size": len(raw), "scope": scope}


_SECRET_KEYS = {"password", "pwd", "secret", "token", "apikey", "api_key", "credential", "credentials"}


def _strip_secrets(value):
    if isinstance(value, dict):
        cleaned = {}
        for key, item in value.items():
            name = str(key).lower()
            if name in _SECRET_KEYS:
                continue
            if name in _DSN_KEYS and isinstance(item, str):
                cleaned[key] = _mask_dsn(item)
            else:
                cleaned[key] = _strip_secrets(item)
        return cleaned
    if isinstance(value, list):
        return [_strip_secrets(item) for item in value]
    return value


def strip_secrets(value):
    """Public wrapper used by the AI copilot before building its prompt context."""
    return _strip_secrets(value)


_STATE_ARRAY_KEYS = (
    "sources", "queries", "pivots", "charts", "dashboards", "analyses",
    "analysesTemplates", "automations",
)
_STATE_LOCKS = {}
_STATE_LOCKS_GUARD = threading.Lock()


def _state_lock(path):
    key = str(path)
    with _STATE_LOCKS_GUARD:
        return _STATE_LOCKS.setdefault(key, threading.Lock())


def _coerce_state_arrays(state):
    for key in _STATE_ARRAY_KEYS:
        if not isinstance(state.get(key), list):
            state[key] = []
    return state


def _preserve_corrupt_state(path):
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = path.with_name(path.name + ".corrupt-" + stamp)
    counter = 2
    while target.exists():
        target = path.with_name(path.name + ".corrupt-%s-%d" % (stamp, counter))
        counter += 1
    try:
        path.replace(target)
        return str(target)
    except OSError:
        return ""


def load_state(folder):
    directory, scope = _studio_dir(folder, create=False)
    path = directory / STATE_FILE
    state = {"version": 1, "sources": [], "queries": [], "pivots": [], "charts": [], "dashboards": [], "analyses": [], "automations": []}
    warning = ""
    if path.is_file():
        try:
            raw = path.read_text(encoding="utf-8")
            loaded = json.loads(raw)
            if isinstance(loaded, dict):
                state.update(loaded)
            else:
                warning = "Saved studio data had an unexpected shape; defaults were used."
        except Exception as exc:
            warning = "Saved studio data could not be read: %s" % exc
            preserved = _preserve_corrupt_state(path)
            if preserved:
                warning += " The unreadable file was preserved as %s." % Path(preserved).name
    _coerce_state_arrays(state)
    return {
        "ok": True,
        "state": state,
        "scope": scope,
        "folder": str(Path(folder).expanduser().resolve()) if str(folder or "").strip() else "",
        "savedAt": _dt.datetime.fromtimestamp(path.stat().st_mtime).isoformat(timespec="seconds") if path.is_file() else None,
        "warning": warning,
    }


def save_state(folder, state):
    if not isinstance(state, dict):
        raise StudioError("Invalid studio state payload.", kind="validation")
    payload = {
        "version": 1,
        "savedAt": _dt.datetime.now().isoformat(timespec="seconds"),
        "sources": state.get("sources") or [],
        "queries": state.get("queries") or [],
        "pivots": state.get("pivots") or [],
        "charts": state.get("charts") or [],
        "dashboards": state.get("dashboards") or [],
        "analyses": state.get("analyses") or [],
        "analysesTemplates": state.get("analysesTemplates") or [],
        "automations": state.get("automations") or [],
        "settings": state.get("settings") or {},
        "ui": state.get("settingsUi") or {},
    }
    payload = _strip_secrets(payload)
    data = json.dumps(payload, ensure_ascii=False, indent=2)
    encoded = data.encode("utf-8")
    if len(encoded) > MAX_STATE_BYTES:
        raise StudioError("Studio data is too large to save (limit 8 MB). Remove unused saved assets.", kind="validation")
    directory, scope = _studio_dir(folder, create=True)
    path = directory / STATE_FILE
    backup = path.with_name(path.name + ".bak")
    # One writer per resolved state file; concurrent saves must never trip WinError 32.
    with _state_lock(path):
        if path.is_file():
            try:
                backup.write_bytes(path.read_bytes())
            except OSError:
                pass
        fd, temp_name = tempfile.mkstemp(prefix=".studio-", suffix=".json.tmp", dir=str(directory))
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                handle.write(data)
            os.replace(temp_name, path)
        finally:
            if os.path.exists(temp_name):
                try:
                    os.unlink(temp_name)
                except OSError:
                    pass
    return {"ok": True, "path": str(path), "scope": scope, "savedAt": payload["savedAt"], "size": len(encoded)}
