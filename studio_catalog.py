# -*- coding: utf-8 -*-
"""Data catalogue for the Data Studio **Data Manager**.

The Data Manager needs more than the per-source schema endpoint: it shows every
database side by side, counts rows, and draws table relationships that cross
database boundaries.  SQLite cannot enforce (or often even declare) foreign
keys between separate files, so this module combines these signals:

* declared ``FOREIGN KEY`` constraints inside one database,
* primary-key matches across (and inside) databases, reported as *inferred*
  links with a confidence score and the evidence that produced them, and
* single-column ``UNIQUE`` indexes (or a single-column primary key) on either
  end, which decide whether a link is one-to-one, one-to-many, many-to-one or
  many-to-many.  A composite-key table whose key columns reference two
  different tables becomes a many-to-many bridge.

Everything is read-only.  Local SQLite files are opened with ``mode=ro`` and
row counts are interrupted after a short budget so a huge table cannot block
the workspace.  Remote sources are never dialled from here; the client can
pass its cached schema so they still appear in the map.
"""
from __future__ import annotations

import hashlib
import re
import sqlite3
import time
from pathlib import Path

import studio_data

MAX_CATALOG_SOURCES = 60
MAX_CATALOG_TABLES = 240
MAX_CATALOG_RELATIONSHIPS = 400
COUNT_TABLE_BUDGET = 2.0
COUNT_TABLE_LIMIT = 80

# Column names such as "id", "status" or "date" say nothing about a foreign
# key; only names that identify a specific entity are used for inference.
_GENERIC_KEYS = {
    "id", "key", "code", "name", "title", "type", "kind", "status", "state",
    "category", "class", "group", "level", "value", "label", "slug", "date",
    "time", "timestamp", "created", "created_at", "updated", "updated_at",
    "deleted_at", "start_date", "end_date", "month", "year", "quarter",
    "amount", "total", "count", "number", "index", "position", "order",
    "is_active", "active", "enabled", "description", "notes", "note",
}


def _norm(value):
    return re.sub(r"[^a-z0-9]+", "_", str(value or "").strip().lower()).strip("_")


def _source_id(source, index):
    raw = source.get("id")
    if raw:
        return str(raw)
    return "catalog_source_%d" % (index + 1)


def _quote(name):
    return '"' + str(name or "").replace('"', '""') + '"'


def _table_key(source_id, table):
    schema = table.get("schema") or "main"
    return "%s|%s.%s" % (source_id, schema, table.get("name") or "")


def _normalize_table(table, row_count=None):
    """Return a JSON-safe table descriptor with a stable key and PK list."""
    if not isinstance(table, dict):
        return None
    name = str(table.get("name") or "").strip()
    if not name:
        return None
    columns = []
    for col in table.get("columns") or []:
        if not isinstance(col, dict) or not col.get("name"):
            continue
        item = {
            "name": str(col.get("name")),
            "type": str(col.get("type") or ""),
            "nullable": col.get("nullable"),
            "pk": bool(col.get("pk")),
        }
        if col.get("unique"):
            item["unique"] = True
        fk = col.get("fk")
        if isinstance(fk, dict) and fk.get("ref_table"):
            item["fk"] = {
                "ref_table": str(fk.get("ref_table")),
                "ref_column": str(fk.get("ref_column") or ""),
            }
        columns.append(item)
    count = row_count
    if count is None and table.get("rowCount") is not None:
        try:
            count = int(table.get("rowCount"))
        except (TypeError, ValueError):
            count = None
    return {
        "schema": str(table.get("schema") or ""),
        "name": name,
        "type": "view" if str(table.get("type") or "").lower() == "view" else "table",
        "columnCount": len(columns),
        "rowCount": count,
        "columns": columns,
        "primaryKey": [c["name"] for c in columns if c["pk"]],
    }


def _sort_tables(tables):
    """Stable topological order: referenced tables come before their children."""
    if len(tables) < 2:
        return tables
    names = [table["name"] for table in tables]
    lookup = {name.lower(): name for name in names}
    deps = {name: set() for name in names}
    for table in tables:
        for col in table.get("columns") or []:
            fk = col.get("fk")
            if not isinstance(fk, dict):
                continue
            target = lookup.get(str(fk.get("ref_table") or "").lower())
            if target and target != table["name"]:
                deps[table["name"]].add(target)
    by_name = {table["name"]: table for table in tables}
    ordered = []
    remaining = list(names)
    while remaining:
        ready = [name for name in remaining if not (deps.get(name, set()) & set(remaining))]
        if not ready:
            ordered.extend(by_name[name] for name in remaining)
            break
        for name in ready:
            ordered.append(by_name[name])
            remaining.remove(name)
    return ordered


def _sqlite_row_counts(path, tables):
    """Count rows for a bounded set of tables, aborting slow scans."""
    counts = {}
    work = [t for t in tables if t.get("name")][:COUNT_TABLE_LIMIT]
    if not work:
        return counts
    conn = None
    try:
        conn = sqlite3.connect(Path(path).as_uri() + "?mode=ro", uri=True, timeout=5)
        deadline = time.monotonic() + COUNT_TABLE_BUDGET
        for table in work:
            key = table.get("name")
            if time.monotonic() >= deadline:
                counts[key] = None
                continue
            qualified = _quote(table.get("name"))
            if table.get("schema") and table.get("schema") != "main":
                qualified = _quote(table.get("schema")) + "." + qualified
            try:
                conn.set_progress_handler(
                    lambda: 1 if time.monotonic() >= deadline else 0, 20000
                )
                row = conn.execute("SELECT COUNT(*) FROM " + qualified).fetchone()
                counts[key] = int(row[0]) if row and row[0] is not None else 0
            except (sqlite3.Error, TypeError, ValueError):
                counts[key] = None
            finally:
                try:
                    conn.set_progress_handler(None, 20000)
                except Exception:
                    pass
    except (sqlite3.Error, OSError):
        return counts
    finally:
        if conn is not None:
            try:
                conn.close()
            except Exception:
                pass
    return counts


def _database_descriptor(source, index):
    source = source if isinstance(source, dict) else {}
    kind = str(source.get("kind") or "").lower()
    source_id = _source_id(source, index)
    path = str(source.get("path") or "")
    name = str(source.get("name") or "").strip()
    if not name:
        name = Path(path).name if path else "Database %d" % (index + 1)
    db = {
        "sourceId": source_id,
        "name": name,
        "kind": kind,
        "kindLabel": (studio_data.SOURCE_KINDS.get(kind) or {}).get("label", "Data source"),
        "dialect": str(source.get("dialect") or ""),
        "path": path,
        "fileName": Path(path).name if path else "",
        "size": None,
        "status": "ready",
        "error": "",
        "tables": [],
        "tableCount": 0,
        "rowCount": 0,
    }
    if path:
        try:
            stat = Path(path).stat()
            if stat.st_size:
                db["size"] = stat.st_size
        except OSError:
            pass

    if kind in ("sqlite", "file"):
        try:
            described = studio_data.describe_source(source)
        except studio_data.StudioError as exc:
            db["status"] = "error"
            db["error"] = exc.message
            return db
        except Exception as exc:  # pragma: no cover - defensive
            db["status"] = "error"
            db["error"] = str(exc)
            return db
        raw_tables = described.get("tables") or []
        counts = {}
        if kind == "sqlite" and path:
            counts = _sqlite_row_counts(path, raw_tables)
        tables = []
        for table in raw_tables[:MAX_CATALOG_TABLES]:
            normalized = _normalize_table(table, counts.get(table.get("name")) if counts else None)
            if normalized:
                tables.append(normalized)
        db["dialect"] = described.get("dialect") or db["dialect"]
        db["tables"] = _sort_tables(tables)
        db["tableCount"] = len(tables)
        db["rowCount"] = sum(t.get("rowCount") or 0 for t in tables)
        if described.get("truncated"):
            db["truncated"] = True
        return db

    # Remote / cached sources: never dial a server from the catalogue.  Use the
    # schema the client already loaded, if any.
    cached = source.get("cachedTables") or source.get("tables") or []
    tables = []
    for table in cached[:MAX_CATALOG_TABLES]:
        normalized = _normalize_table(table)
        if normalized:
            tables.append(normalized)
    if tables:
        db["status"] = "cached"
        db["tables"] = _sort_tables(tables)
        db["tableCount"] = len(tables)
        db["rowCount"] = sum(t.get("rowCount") or 0 for t in tables)
        db["dialect"] = db["dialect"] or (studio_data.SOURCE_KINDS.get(kind) or {}).get("dialect", "")
    else:
        db["status"] = "offline"
        db["error"] = "Open this source in the SQL editor once so its schema can be cached."
    return db


def _table_lookup(db):
    """Return {(schema, table): table} plus a name-only fallback."""
    exact = {}
    by_name = {}
    for table in db.get("tables") or []:
        schema = _norm(table.get("schema") or "main")
        name = _norm(table.get("name"))
        exact[(schema, name)] = table
        by_name.setdefault(name, table)
    return exact, by_name


def _find_table(db, ref_table, schema):
    exact, by_name = _table_lookup(db)
    name = _norm(ref_table)
    target_schema = _norm(schema or "main")
    return exact.get((target_schema, name)) or exact.get(("main", name)) or by_name.get(name)


def _find_column(table, column):
    wanted = str(column or "").lower()
    for col in table.get("columns") or []:
        if str(col.get("name") or "").lower() == wanted:
            return col
    return None


def _relationship_id(from_info, to_info):
    raw = "%s|%s.%s|%s.%s" % (
        from_info.get("databaseId"), from_info.get("table"), from_info.get("column"),
        to_info.get("databaseId"), to_info.get("table"),
    )
    return "rel_" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12]


def _unique_columns(table):
    """Columns that are unique on their own (single PK or a UNIQUE index)."""
    columns = table.get("columns") or []
    primary = [col.get("name") for col in columns if col.get("pk")]
    unique = set(primary) if len(primary) == 1 else set()
    for col in columns:
        if col.get("unique"):
            unique.add(col.get("name"))
    return unique


def _end_multiplicity(table, column):
    """Return ``one`` or ``many`` for one side of a relationship."""
    return "one" if column in _unique_columns(table) else "many"


def _cardinality(from_end, to_end):
    if from_end == "one" and to_end == "one":
        return "one-to-one"
    if from_end == "one":
        return "one-to-many"
    if to_end == "one":
        return "many-to-one"
    return "many-to-many"


def _relation(source_db, source_table, source_column, target_db, target_table, target_column,
              kind, confidence, cross_database):
    from_info = {
        "databaseId": source_db.get("sourceId"),
        "databaseName": source_db.get("name"),
        "schema": source_table.get("schema") or "",
        "table": source_table.get("name"),
        "tableKey": _table_key(source_db.get("sourceId"), source_table),
        "column": source_column,
    }
    to_info = {
        "databaseId": target_db.get("sourceId"),
        "databaseName": target_db.get("name"),
        "schema": target_table.get("schema") or "",
        "table": target_table.get("name"),
        "tableKey": _table_key(target_db.get("sourceId"), target_table),
        "column": target_column,
    }
    from_end = _end_multiplicity(source_table, source_column)
    to_end = _end_multiplicity(target_table, target_column)
    return {
        "id": _relationship_id(from_info, to_info),
        "kind": kind,
        "confidence": round(float(confidence), 2),
        "crossDatabase": bool(cross_database),
        "cardinality": _cardinality(from_end, to_end),
        "fromEnd": from_end,
        "toEnd": to_end,
        "from": from_info,
        "to": to_info,
    }


def _plausible_key(name):
    norm = _norm(name)
    if not norm or norm in _GENERIC_KEYS or len(norm) < 4:
        return False
    return not norm.startswith("column_")


def _anchor_score(anchor, source_db, source_table, key):
    score = 0.0
    if anchor["db"].get("sourceId") != source_db.get("sourceId"):
        score += 10.0
    table_name = _norm(anchor["table"].get("name"))
    stem = key[:-3] if key.endswith("_id") else key
    if stem and (table_name.startswith(stem) or table_name.rstrip("s").startswith(stem)):
        score += 3.0
    if anchor["table"].get("name") == source_table.get("name"):
        score -= 4.0
    return score


def _infer_relationships(databases):
    relationships = []
    seen = set()

    def add(rel):
        if len(relationships) >= MAX_CATALOG_RELATIONSHIPS:
            return
        key = rel["id"]
        if key in seen:
            return
        seen.add(key)
        relationships.append(rel)

    # Declared foreign keys are authoritative.
    for db in databases:
        for table in db.get("tables") or []:
            for col in table.get("columns") or []:
                fk = col.get("fk")
                if not isinstance(fk, dict) or not fk.get("ref_table"):
                    continue
                target = _find_table(db, fk.get("ref_table"), table.get("schema"))
                if not target:
                    continue
                target_col = _find_column(target, fk.get("ref_column"))
                if not target_col:
                    continue
                add(_relation(db, table, col["name"], db, target, target_col["name"],
                              "foreign_key", 1.0, False))

    # Unique keys index powers both inferred links and shared dimensions.  A
    # column that is only one part of a composite primary key is not unique on
    # its own, so it must not become a one-to-one shared key.
    key_index = {}
    for db in databases:
        for table in db.get("tables") or []:
            unique = _unique_columns(table)
            for col in table.get("columns") or []:
                if col.get("name") not in unique:
                    continue
                key = _norm(col.get("name"))
                if not _plausible_key(key):
                    continue
                key_index.setdefault(key, []).append({
                    "db": db, "table": table, "column": col, "key": key,
                })

    explicit_pairs = {
        (r["from"]["databaseId"], r["from"]["tableKey"], r["from"]["column"],
         r["to"]["databaseId"], r["to"]["tableKey"], r["to"]["column"])
        for r in relationships
    }

    # 1) Non-key columns — or columns that are only one part of a composite
    #    primary key — that match a unique key in another (or the same) DB.
    #    The composite-PK allowance is what lets a bridge table without
    #    declared foreign keys become a many-to-many link.
    for db in databases:
        for table in db.get("tables") or []:
            unique = _unique_columns(table)
            for col in table.get("columns") or []:
                if col.get("fk") or (col.get("pk") and col.get("name") in unique):
                    continue
                key = _norm(col.get("name"))
                if not _plausible_key(key):
                    continue
                anchors = [a for a in key_index.get(key, []) if a["table"].get("name") != table.get("name")]
                if not anchors:
                    continue
                anchors.sort(key=lambda a: (-_anchor_score(a, db, table, key), a["db"].get("sourceId")))
                anchor = anchors[0]
                target_db = anchor["db"]
                target_table = anchor["table"]
                target_column = anchor["column"]
                cross = target_db.get("sourceId") != db.get("sourceId")
                if (db.get("sourceId"), _table_key(db.get("sourceId"), table), col["name"],
                        target_db.get("sourceId"), _table_key(target_db.get("sourceId"), target_table),
                        target_column["name"]) in explicit_pairs:
                    continue
                confidence = 0.92 if cross and key.endswith("_id") else (0.88 if cross else 0.8)
                add(_relation(db, table, col["name"], target_db, target_table,
                              target_column["name"], "inferred", confidence, cross))

    # 2) The same natural key is unique in two databases.  This links shared
    #    dimensions such as a product catalogue and a target table.
    for key, anchors in key_index.items():
        if len(anchors) < 2:
            continue
        ordered = sorted(anchors, key=lambda a: (a["db"].get("sourceId"), a["table"].get("name")))
        origin = ordered[0]
        for anchor in ordered[1:]:
            if anchor["db"].get("sourceId") == origin["db"].get("sourceId"):
                continue
            if (anchor["db"].get("sourceId"), _table_key(anchor["db"].get("sourceId"), anchor["table"])) == (
                    origin["db"].get("sourceId"), _table_key(origin["db"].get("sourceId"), origin["table"])):
                continue
            add(_relation(origin["db"], origin["table"], origin["column"]["name"],
                          anchor["db"], anchor["table"], anchor["column"]["name"],
                          "shared_key", 0.7, True))
    return relationships


def _junction_relationships(databases, relationships):
    """Derive many-to-many links from classic junction tables.

    A junction table is recognised when at least two columns of its composite
    primary key are also relationship sources and those links point at two or
    more different tables.  Extra partition or audit columns in the key are
    allowed.  This keeps fact tables (which have their own surrogate key) out
    of the result while still surfacing a product x channel or student x course
    bridge as ``N:M``.
    """
    outgoing = {}
    for rel in relationships:
        outgoing.setdefault(rel["from"]["tableKey"], []).append(rel)
    derived = []
    for db in databases:
        for table in db.get("tables") or []:
            primary = list(table.get("primaryKey") or [])
            if len(primary) < 2:
                continue
            table_key = _table_key(db.get("sourceId"), table)
            by_column = {}
            for rel in outgoing.get(table_key, []):
                if rel["from"]["column"] in primary:
                    by_column.setdefault(rel["from"]["column"], rel)
            if len(by_column) < 2:
                continue
            targets = {}
            for rel in by_column.values():
                if rel["to"]["tableKey"] == table_key:
                    continue
                targets.setdefault(rel["to"]["tableKey"], rel)
            if len(targets) < 2:
                continue
            ordered = sorted(
                targets.values(),
                key=lambda rel: (rel["to"].get("databaseId") or "", rel["to"].get("tableKey") or ""),
            )
            for index, first in enumerate(ordered):
                for second in ordered[index + 1:]:
                    via = {
                        "databaseId": db.get("sourceId"),
                        "databaseName": db.get("name"),
                        "schema": table.get("schema") or "",
                        "table": table.get("name"),
                        "tableKey": table_key,
                        "columns": [first["from"]["column"], second["from"]["column"]],
                        "primaryKey": primary,
                    }
                    raw = "junction|%s|%s.%s|%s.%s" % (
                        table_key,
                        first["to"]["tableKey"], first["from"]["column"],
                        second["to"]["tableKey"], second["from"]["column"],
                    )
                    derived.append({
                        "id": "rel_" + hashlib.sha1(raw.encode("utf-8")).hexdigest()[:12],
                        "kind": "junction",
                        "confidence": round(min(first["confidence"], second["confidence"]), 2),
                        "crossDatabase": first["to"].get("databaseId") != second["to"].get("databaseId"),
                        "cardinality": "many-to-many",
                        "fromEnd": "many",
                        "toEnd": "many",
                        "from": first["to"],
                        "to": second["to"],
                        "via": via,
                    })
                    if len(relationships) + len(derived) >= MAX_CATALOG_RELATIONSHIPS:
                        return derived
    return derived


def build_catalog(sources):
    """Build the Data Manager catalogue for a list of source descriptors."""
    if not isinstance(sources, list):
        raise studio_data.StudioError("A list of data sources is required.", kind="validation")
    databases = []
    warnings = []
    for index, source in enumerate(sources[:MAX_CATALOG_SOURCES]):
        if not isinstance(source, dict):
            continue
        db = _database_descriptor(source, index)
        if db.get("status") == "error":
            warnings.append("%s: %s" % (db.get("name"), db.get("error")))
        databases.append(db)

    relationships = _infer_relationships(databases)
    relationships.extend(_junction_relationships(databases, relationships))
    explicit = [r for r in relationships if r["kind"] == "foreign_key"]
    inferred = [r for r in relationships if r["kind"] == "inferred"]
    shared = [r for r in relationships if r["kind"] == "shared_key"]
    junctions = [r for r in relationships if r["kind"] == "junction"]
    cardinality = {
        "oneToOne": len([r for r in relationships if r.get("cardinality") == "one-to-one"]),
        "oneToMany": len([r for r in relationships if r.get("cardinality") == "one-to-many"]),
        "manyToOne": len([r for r in relationships if r.get("cardinality") == "many-to-one"]),
        "manyToMany": len([r for r in relationships if r.get("cardinality") == "many-to-many"]),
    }
    return {
        "ok": True,
        "databases": databases,
        "relationships": relationships,
        "summary": {
            "databaseCount": len(databases),
            "tableCount": sum(len(d.get("tables") or []) for d in databases),
            "rowCount": sum(d.get("rowCount") or 0 for d in databases),
            "relationshipCount": len(relationships),
            "explicitCount": len(explicit),
            "inferredCount": len(inferred),
            "sharedKeyCount": len(shared),
            "junctionCount": len(junctions),
            "crossDatabaseCount": len([r for r in relationships if r.get("crossDatabase")]),
            "cardinality": cardinality,
        },
        "warnings": warnings,
        "truncated": len(sources) > MAX_CATALOG_SOURCES,
    }
