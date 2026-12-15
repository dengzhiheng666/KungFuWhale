# -*- coding: utf-8 -*-
"""Unit tests for the Data Studio source engine and workspace persistence."""
import base64
import codecs
import json
import sqlite3
import sys
import threading
import types
import zipfile
from pathlib import Path

import pytest

import studio_data as studio


def write_csv(path, rows="Region,Revenue\nEast,100\nWest,250\nEast,50\n"):
    path.write_text(rows, encoding="utf-8")
    return {"name": "Sales", "kind": "file", "path": str(path), "options": {"delimiter": "auto", "header": True}}


def test_csv_schema_and_query(tmp_path):
    source = write_csv(tmp_path / "sales.csv")
    schema = studio.describe_source(source)
    assert schema["ok"] is True
    assert schema["tableCount"] == 1
    table = schema["tables"][0]
    assert table["name"] == "sales"
    assert [c["name"] for c in table["columns"]] == ["Region", "Revenue"]
    assert table["rowCount"] == 3

    result = studio.run_query(
        source,
        'SELECT "Region", SUM("Revenue") AS total FROM "sales" GROUP BY "Region" ORDER BY total DESC',
    )
    assert result["ok"] is True
    assert result["columns"] == ["Region", "total"]
    assert result["rows"] == [["West", 250], ["East", 150]]
    assert result["elapsedMs"] >= 0


def test_json_file_import(tmp_path):
    path = tmp_path / "events.json"
    path.write_text(json.dumps([{"kind": "view", "count": 3}, {"kind": "buy", "count": 8}]), encoding="utf-8")
    source = {"name": "Events", "kind": "file", "path": str(path)}
    result = studio.run_query(source, 'SELECT SUM("count") AS total FROM "events"')
    assert result["rows"] == [[11]]


def test_jsonl_file_import(tmp_path):
    path = tmp_path / "events.jsonl"
    path.write_text('{"kind":"view","count":3}\n{"kind":"buy","count":9}\n', encoding="utf-8")
    source = {"name": "Events", "kind": "file", "path": str(path)}
    result = studio.run_query(source, 'SELECT "kind", "count" FROM "events" ORDER BY "count"')
    assert result["rows"] == [["view", 3], ["buy", 9]]


def test_xlsx_import_without_optional_libraries(tmp_path):
    path = tmp_path / "book.xlsx"
    sheet = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
    <worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
      <sheetData>
        <row r="1"><c r="A1" t="inlineStr"><is><t>Region</t></is></c><c r="B1" t="inlineStr"><is><t>Revenue</t></is></c></row>
        <row r="2"><c r="A2" t="inlineStr"><is><t>East</t></is></c><c r="B2"><v>120</v></c></row>
        <row r="3"><c r="A3" t="inlineStr"><is><t>West</t></is></c><c r="B3"><v>80</v></c></row>
      </sheetData>
    </worksheet>"""
    workbook = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
    <workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
      xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
      <sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets>
    </workbook>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
    <Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
      <Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/worksheet" Target="worksheets/sheet1.xml"/>
    </Relationships>"""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", rels)
        archive.writestr("xl/worksheets/sheet1.xml", sheet)
    source = {"name": "Book", "kind": "file", "path": str(path)}
    result = studio.run_query(source, 'SELECT SUM("Revenue") AS total FROM "book"')
    assert result["rows"] == [[200]]


def test_sqlite_schema_and_read_only(tmp_path):
    path = tmp_path / "test.db"
    con = sqlite3.connect(path)
    con.executescript("CREATE TABLE items(id INTEGER PRIMARY KEY, name TEXT); INSERT INTO items VALUES (1,'a');")
    con.commit()
    con.close()
    source = {"name": "DB", "kind": "sqlite", "path": str(path)}
    schema = studio.describe_source(source)
    assert schema["tables"][0]["name"] == "items"
    assert schema["tables"][0]["columns"][0]["pk"] is True
    result = studio.run_query(source, "SELECT * FROM items")
    assert result["rows"] == [[1, "a"]]
    with pytest.raises(studio.StudioError, match="read-only"):
        studio.run_query(source, "DELETE FROM items")


@pytest.mark.parametrize("sql", [
    "DELETE FROM t",
    "SELECT 1; DROP TABLE t",
    "SELECT * INTO backup FROM t",
    "UPDATE t SET x=1",
    "WITH x AS (SELECT 1) INSERT INTO t VALUES (1)",
    "/* harmless */ DROP TABLE t",
])
def test_read_only_guard_rejects_writes(sql):
    with pytest.raises(studio.StudioError):
        studio.validate_read_sql(sql)


@pytest.mark.parametrize("sql", [
    "SELECT 'drop table x' AS note",
    "WITH x AS (SELECT 1 AS n) SELECT * FROM x;",
    "SELECT 1 -- comment with DELETE",
    "SHOW TABLES",
    "EXPLAIN SELECT 1",
    "PRAGMA table_info('items')",
])
def test_read_only_guard_allows_reads(sql):
    assert studio.validate_read_sql(sql)


def test_state_roundtrip_redacts_passwords(tmp_path):
    state = {
        "sources": [{
            "id": "s1", "name": "Prod", "kind": "sqlserver", "host": "db", "password": "super-secret",
            "tables": [{"name": "t", "columns": []}],
        }],
        "pivots": [{"id": "p1", "name": "Pivot", "rows": ["Region"], "values": [{"field": "Revenue", "agg": "sum"}]}],
        "settings": {"aiModel": "deepseek"},
    }
    saved = studio.save_state(str(tmp_path), state)
    assert saved["ok"] is True
    raw = (tmp_path / studio.STUDIO_DIR / studio.STATE_FILE).read_text(encoding="utf-8")
    assert "super-secret" not in raw
    assert "password" not in raw
    loaded = studio.load_state(str(tmp_path))
    assert loaded["state"]["pivots"][0]["rows"] == ["Region"]


def test_scan_skips_hidden_and_docs(tmp_path):
    write_csv(tmp_path / "sales.csv")
    (tmp_path / "requirements.txt").write_text("pytest\n", encoding="utf-8")
    (tmp_path / ".secret.json").write_text("{}", encoding="utf-8")
    (tmp_path / "notes.txt").write_text("data file\n", encoding="utf-8")
    scan = studio.scan_data_files(str(tmp_path))
    names = {item["name"] for item in scan["files"]}
    assert "sales.csv" in names
    assert "notes.txt" in names
    assert "requirements.txt" not in names
    assert ".secret.json" not in names


def test_upload_and_export_are_confined_to_studio_folder(tmp_path):
    uploaded = studio.save_upload(str(tmp_path), "../../escape.csv", base64.b64encode(b"a,b\n1,2\n").decode("ascii"))
    assert Path(uploaded["path"]).parent == tmp_path / studio.STUDIO_DIR / studio.UPLOAD_DIR
    assert Path(uploaded["path"]).name == "escape.csv"
    exported = studio.save_export(str(tmp_path), "../report.md", "# Report")
    assert Path(exported["path"]).parent == tmp_path / studio.STUDIO_DIR / studio.EXPORT_DIR
    assert Path(exported["path"]).name == "report.md"
    assert Path(exported["path"]).read_text(encoding="utf-8") == "# Report"


def test_missing_source_is_a_clean_error(tmp_path):
    with pytest.raises(studio.StudioError, match="File not found"):
        studio.describe_source({"name": "Missing", "kind": "file", "path": str(tmp_path / "absent.csv")})


# ---------------------------------------------------------------------------
# Read-only guard: scanner-based validation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("sql,dialect", [
    ("SELECT '--'; DELETE FROM users --'", "sqlite"),
    ("SELECT '/*'; DROP TABLE t; /*'", "sqlite"),
    ("SELECT 1 /*!50000 INTO OUTFILE '/tmp/x' */", "mysql"),
    ("SELECT 'a''--b'; DELETE FROM t --'", "sqlite"),
    ("SELECT 'a\\'; DELETE FROM t; --'", "postgres"),
    ("SELECT 'a\\'; DELETE FROM t; --'", "sqlite"),
    ("SELECT * FROM t FOR UPDATE", "postgres"),
    ("PRAGMA user_version = 7", "sqlite"),
    ("SELECT $$; DELETE FROM t; $$; DELETE FROM x", "postgres"),
    ("SELECT $tag$; DROP TABLE t; $tag$; DELETE FROM x", "postgres"),
])
def test_read_only_guard_rejects_scanner_bypasses(sql, dialect):
    with pytest.raises(studio.StudioError):
        studio.validate_read_sql(sql, dialect=dialect)


@pytest.mark.parametrize("sql", [
    "PRAGMA journal_mode = wal",
    "PRAGMA wal_checkpoint(TRUNCATE)",
    "PRAGMA optimize",
    "PRAGMA writable_schema",
])
def test_read_only_guard_rejects_write_pragmas(sql):
    with pytest.raises(studio.StudioError):
        studio.validate_read_sql(sql, dialect="sqlite")


def test_read_only_guard_rejects_mysql_executable_comment_with_message():
    with pytest.raises(studio.StudioError, match="executable comments"):
        studio.validate_read_sql("SELECT 1 /*!50000 INTO OUTFILE '/tmp/x' */", dialect="mysql")


def test_read_only_guard_for_update_has_locking_message():
    with pytest.raises(studio.StudioError, match="locking reads are disabled"):
        studio.validate_read_sql("SELECT * FROM t FOR UPDATE", dialect="postgres")


def test_read_only_guard_rejects_replace_into_but_keeps_replace_function():
    assert studio.validate_read_sql("SELECT REPLACE(name,'a','b') FROM t")
    with pytest.raises(studio.StudioError, match="REPLACE INTO"):
        studio.validate_read_sql("WITH x AS (SELECT 1) REPLACE INTO t SELECT * FROM x")


@pytest.mark.parametrize("sql,dialect", [
    ("PRAGMA table_info(t)", "sqlite"),
    ("PRAGMA main.table_info('t')", "sqlite"),
    ("SELECT REPLACE(name,'a','b') FROM t", "sqlite"),
    ("SELECT 'a;b' AS semi, '--not a comment' AS dash", "sqlite"),
    ("""SELECT 'a;b' AS semi, 'it''s fine' AS quoted  -- comment with ; and DROP
        FROM t;  /* trailing ; note */""", "sqlite"),
    ("SELECT $tag$; DROP TABLE t; $tag$ AS payload", "postgres"),
    ("SELECT $$; DELETE FROM t; $$ AS payload", "postgres"),
    ("SELECT 1 /* comment ; DELETE */ ;", "sqlite"),
    ("SELECT 1 # MySQL comment hiding ; DROP\nFROM t", "mysql"),
])
def test_read_only_guard_allows_scanner_safe_reads(sql, dialect):
    assert studio.validate_read_sql(sql, dialect=dialect)


def test_read_only_guard_returns_original_statement_text():
    sql = "SELECT '--' AS x, REPLACE('a','a','b') AS y\n-- trailing comment\nFROM t;"
    assert studio.validate_read_sql(sql) == sql


def test_validate_read_sql_requires_sqlite_for_pragma():
    with pytest.raises(studio.StudioError, match="SQLite"):
        studio.validate_read_sql("PRAGMA table_info(t)", dialect="postgres")


def test_scan_sql_reports_unterminated_literals_and_comments():
    for sql in ("SELECT 'unterminated", "SELECT /* unterminated", "SELECT `unterminated"):
        with pytest.raises(studio.StudioError, match="unterminated"):
            studio.validate_read_sql(sql)


# ---------------------------------------------------------------------------
# Encoding, coercion and row-cap correctness
# ---------------------------------------------------------------------------
def test_cp1252_csv_is_detected_and_imported(tmp_path):
    path = tmp_path / "cities.csv"
    path.write_bytes("Region,City\nEast,Café\nWest,Zürich\n".encode("cp1252"))
    assert studio._detect_encoding(path) == "cp1252"
    result = studio.run_query(
        {"name": "Cities", "kind": "file", "path": str(path)},
        'SELECT "City" FROM "cities" ORDER BY "City"',
    )
    assert result["rows"] == [["Café"], ["Zürich"]]


def test_encoding_detection_uses_only_real_boms(tmp_path):
    utf16 = tmp_path / "utf16.csv"
    utf16.write_bytes(codecs.BOM_UTF16_LE + "Name\nCafé\n".encode("utf-16-le"))
    assert studio._detect_encoding(utf16) == "utf-16"
    utf8 = tmp_path / "utf8.csv"
    utf8.write_bytes(codecs.BOM_UTF8 + b"Name\nCafe\n")
    assert studio._detect_encoding(utf8) == "utf-8-sig"
    ascii_file = tmp_path / "ascii.csv"
    ascii_file.write_bytes(b"Name\nCafe\n")
    assert studio._detect_encoding(ascii_file) == "utf-8"


def test_blank_csv_cells_are_null_for_aggregates(tmp_path):
    path = tmp_path / "blank.csv"
    path.write_text("Amount\n1\n\n3\n", encoding="utf-8")
    source = {"name": "Blank", "kind": "file", "path": str(path)}
    result = studio.run_query(
        source,
        'SELECT AVG("Amount") AS average, COUNT("Amount") AS present, COUNT(*) AS total FROM "blank"',
    )
    assert result["rows"] == [[2.0, 2, 3]]


def test_leading_zero_codes_stay_text(tmp_path):
    path = tmp_path / "codes.csv"
    path.write_text("Code\n01234\n00501\n-007\n", encoding="utf-8")
    source = {"name": "Codes", "kind": "file", "path": str(path)}
    schema = studio.describe_source(source)
    assert schema["tables"][0]["columns"][0]["type"] == "TEXT"
    result = studio.run_query(source, 'SELECT "Code" FROM "codes" ORDER BY "Code"')
    assert [row[0] for row in result["rows"]] == ["-007", "00501", "01234"]


def test_mixed_numeric_column_downgrades_to_text_after_sampling(tmp_path):
    path = tmp_path / "values.csv"
    lines = "Value\n" + "\n".join(str(number) for number in range(1, 401)) + "\nN/A\n"
    path.write_text(lines, encoding="utf-8")
    source = {"name": "Values", "kind": "file", "path": str(path)}
    schema = studio.describe_source(source)
    assert schema["tables"][0]["columns"][0]["type"] == "TEXT"
    result = studio.run_query(source, 'SELECT DISTINCT typeof("Value") AS kind FROM "values"')
    assert result["rows"] == [["text"]]


def test_csv_row_cap_sets_truncated_and_warns(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "MAX_FILE_ROWS", 4)
    path = tmp_path / "many.csv"
    path.write_text("id\n1\n2\n3\n4\n5\n6\n", encoding="utf-8")
    source = {"name": "Many", "kind": "file", "path": str(path)}
    schema = studio.describe_source(source)
    assert schema["truncated"] is True
    assert any("Only the first 4 rows" in warning for warning in schema["warnings"])
    result = studio.run_query(source, 'SELECT COUNT(*) AS n FROM "many"')
    assert result["sourceTruncated"] is True
    assert "Only the first 4 rows" in result["warning"]


def test_csv_exactly_at_row_cap_is_not_truncated(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "MAX_FILE_ROWS", 4)
    path = tmp_path / "exact.csv"
    path.write_text("id\n1\n2\n3\n4\n", encoding="utf-8")
    schema = studio.describe_source({"name": "Exact", "kind": "file", "path": str(path)})
    assert schema["truncated"] is False
    assert schema["tables"][0]["rowCount"] == 4
    assert not any("Only the first" in warning for warning in schema["warnings"])


def test_json_row_cap_sets_truncated(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "MAX_FILE_ROWS", 4)
    path = tmp_path / "events.json"
    path.write_text(json.dumps([{"n": number} for number in range(6)]), encoding="utf-8")
    schema = studio.describe_source({"name": "Events", "kind": "file", "path": str(path)})
    assert schema["tables"][0]["rowCount"] == 4
    assert schema["truncated"] is True


def test_json_size_cap_is_a_validation_error(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "MAX_JSON_BYTES", 8)
    path = tmp_path / "big.json"
    path.write_text(json.dumps([{"n": 1}]), encoding="utf-8")
    with pytest.raises(studio.StudioError) as excinfo:
        studio.run_query({"name": "Big", "kind": "file", "path": str(path)}, "SELECT 1")
    assert excinfo.value.kind == "validation"
    assert "JSON files larger" in excinfo.value.message


def test_parquet_uses_streaming_batches_and_reports_truncation(tmp_path, monkeypatch):
    class FakeSchema:
        names = ["a", "b"]

    class FakeBatch:
        def __init__(self, rows):
            self._rows = rows

        def to_pylist(self):
            return self._rows

    class FakeParquetFile:
        def __init__(self, path):
            self.schema_arrow = FakeSchema()

        def iter_batches(self, batch_size):
            for start in range(0, 12, 5):
                yield FakeBatch([{"a": number, "b": "x"} for number in range(start, min(start + 5, 12))])

    fake_parquet = types.ModuleType("pyarrow.parquet")
    fake_parquet.ParquetFile = FakeParquetFile
    fake_pyarrow = types.ModuleType("pyarrow")
    fake_pyarrow.parquet = fake_parquet
    monkeypatch.setitem(sys.modules, "pyarrow", fake_pyarrow)
    monkeypatch.setitem(sys.modules, "pyarrow.parquet", fake_parquet)
    monkeypatch.setattr(studio, "MAX_FILE_ROWS", 5)

    path = tmp_path / "data.parquet"
    path.write_bytes(b"PAR1fake")
    schema = studio.describe_source({"name": "Parquet", "kind": "file", "path": str(path)})
    assert schema["tables"][0]["rowCount"] == 5
    assert schema["truncated"] is True


def test_txt_without_delimiter_keeps_the_first_line(tmp_path):
    path = tmp_path / "notes.txt"
    path.write_text("hello\nworld\n", encoding="utf-8")
    result = studio.run_query({"name": "Notes", "kind": "file", "path": str(path)}, 'SELECT * FROM "notes"')
    assert result["rows"] == [["hello"], ["world"]]

    header_source = {
        "name": "Notes", "kind": "file", "path": str(path),
        "options": {"header": True},
    }
    headed = studio.run_query(header_source, 'SELECT * FROM "notes"')
    assert headed["rows"] == [["world"]]


# ---------------------------------------------------------------------------
# XLSX safety and importer errors
# ---------------------------------------------------------------------------
def _write_minimal_xlsx(path, sheet_xml):
    workbook = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
    <workbook xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"
      xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships">
      <sheets><sheet name="Sheet1" sheetId="1" r:id="rId1"/></sheets>
    </workbook>"""
    rels = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
    <Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
      <Relationship Id="rId1" Type="x" Target="worksheets/sheet1.xml"/>
    </Relationships>"""
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("xl/workbook.xml", workbook)
        archive.writestr("xl/_rels/workbook.xml.rels", rels)
        archive.writestr("xl/worksheets/sheet1.xml", sheet_xml)


def test_xlsx_rejects_dtd_and_entities(tmp_path):
    sheet = """<?xml version="1.0"?>
    <!DOCTYPE worksheet [<!ENTITY payload "boom">]>
    <worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"><sheetData/></worksheet>"""
    path = tmp_path / "unsafe.xlsx"
    _write_minimal_xlsx(path, sheet)
    with pytest.raises(studio.StudioError, match="not a safe workbook"):
        studio.run_query({"name": "Unsafe", "kind": "file", "path": str(path)}, "SELECT 1")


def test_xlsx_rejects_oversized_xml_parts(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "MAX_XLSX_PART_BYTES", 16)
    sheet = """<?xml version="1.0"?>
    <worksheet xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main">
      <sheetData><row r="1"><c r="A1" t="inlineStr"><is><t>x</t></is></c></row></sheetData>
    </worksheet>"""
    path = tmp_path / "large-part.xlsx"
    _write_minimal_xlsx(path, sheet)
    with pytest.raises(studio.StudioError, match="not safe to open"):
        studio.run_query({"name": "Large", "kind": "file", "path": str(path)}, "SELECT 1")


def test_invalid_json_is_reported_as_validation_error(tmp_path):
    path = tmp_path / "broken.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(studio.StudioError) as excinfo:
        studio.run_query({"name": "Broken", "kind": "file", "path": str(path)}, "SELECT 1")
    assert excinfo.value.kind == "validation"
    assert "not valid JSON" in excinfo.value.message


def test_too_many_columns_is_rejected_cleanly(tmp_path):
    path = tmp_path / "wide.csv"
    path.write_text(
        ",".join("c%d" % index for index in range(studio.MAX_FILE_COLUMNS + 1)) + "\n"
        + ",".join("1" for _ in range(studio.MAX_FILE_COLUMNS + 1)) + "\n",
        encoding="utf-8",
    )
    with pytest.raises(studio.StudioError, match="supports up to %d columns" % studio.MAX_FILE_COLUMNS):
        studio.run_query({"name": "Wide", "kind": "file", "path": str(path)}, "SELECT 1")


# ---------------------------------------------------------------------------
# Workspace persistence hardening
# ---------------------------------------------------------------------------
def test_concurrent_state_saves_do_not_fail_or_corrupt(tmp_path):
    errors = []

    def worker(worker_id):
        try:
            for index in range(20):
                studio.save_state(str(tmp_path), {"sources": [{"id": "s%d" % worker_id, "n": index}]})
        except Exception as exc:  # pragma: no cover - failure path
            errors.append(exc)

    threads = [threading.Thread(target=worker, args=(worker_id,)) for worker_id in range(3)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    loaded = studio.load_state(str(tmp_path))
    assert isinstance(loaded["state"]["sources"], list)
    assert loaded["state"]["sources"]
    assert (tmp_path / studio.STUDIO_DIR / (studio.STATE_FILE + ".bak")).is_file()


def test_load_state_preserves_corrupt_file(tmp_path):
    directory = tmp_path / studio.STUDIO_DIR
    directory.mkdir()
    state_path = directory / studio.STATE_FILE
    state_path.write_text("{definitely not json", encoding="utf-8")
    loaded = studio.load_state(str(tmp_path))
    assert loaded["warning"]
    assert not state_path.exists()
    preserved = list(directory.glob(studio.STATE_FILE + ".corrupt-*"))
    assert len(preserved) == 1
    assert preserved[0].read_text(encoding="utf-8") == "{definitely not json"
    assert loaded["state"]["sources"] == []


def test_load_state_coerces_invalid_array_fields(tmp_path):
    directory = tmp_path / studio.STUDIO_DIR
    directory.mkdir()
    (directory / studio.STATE_FILE).write_text(json.dumps({
        "sources": {"bad": True},
        "queries": None,
        "pivots": ["keep"],
        "charts": "nope",
        "dashboards": 7,
        "analyses": {},
        "automations": [{"id": "a"}],
    }), encoding="utf-8")
    state = studio.load_state(str(tmp_path))["state"]
    assert state["sources"] == []
    assert state["queries"] == []
    assert state["pivots"] == ["keep"]
    assert state["charts"] == []
    assert state["dashboards"] == []
    assert state["analyses"] == []
    assert state["automations"] == [{"id": "a"}]


# ---------------------------------------------------------------------------
# Credential stripping and redaction
# ---------------------------------------------------------------------------
def test_strip_secrets_masks_dsn_and_connection_string_passwords():
    payload = {
        "sources": [{
            "dsn": "scott/tiger@dbhost:1521/orcl",
            "password": "topsecret",
            "connectionString": "Server=db;PWD=abc123;User=sa",
        }],
        "connection_string": "postgresql://user:pa55@host/db",
    }
    cleaned = studio._strip_secrets(payload)
    text = json.dumps(cleaned)
    for secret in ("tiger", "topsecret", "abc123", "pa55"):
        assert secret not in text
    assert cleaned["sources"][0]["dsn"] == "scott/••••@dbhost:1521/orcl"
    assert "PWD=••••" in cleaned["sources"][0]["connectionString"]
    assert cleaned["connection_string"] == "postgresql://user:••••@host/db"


def test_redact_masks_password_values_and_dsn_passwords():
    source = {"password": "secretpw", "dsn": "scott/tiger@dbhost:1521/orcl"}
    message = "failed: scott/tiger@dbhost:1521/orcl password=secretpw PWD=hunter2"
    redacted = studio._redact(message, source)
    for secret in ("tiger", "secretpw", "hunter2"):
        assert secret not in redacted
    # Short passwords must not mangle unrelated message text.
    assert "ab" in studio._redact("value ab", {"password": "ab"})


def test_saved_state_masks_connection_strings(tmp_path):
    studio.save_state(str(tmp_path), {
        "sources": [{"dsn": "scott/tiger@dbhost:1521/orcl", "connectionString": "Server=db;PWD=abc123"}],
    })
    raw = (tmp_path / studio.STUDIO_DIR / studio.STATE_FILE).read_text(encoding="utf-8")
    assert "tiger" not in raw
    assert "abc123" not in raw
    assert "••••" in raw


# ---------------------------------------------------------------------------
# File cache and filenames
# ---------------------------------------------------------------------------
def test_file_cache_key_includes_table_name(tmp_path):
    path = tmp_path / "data.csv"
    path.write_text("a\n1\n", encoding="utf-8")
    first = studio._file_cache_key({"table": "first"}, path, "csv")
    second = studio._file_cache_key({"table": "second"}, path, "csv")
    assert first != second


def test_file_cache_eviction_closes_old_connections(tmp_path, monkeypatch):
    monkeypatch.setattr(studio, "_FILE_CACHE_LIMIT", 1)
    studio._FILE_CACHE.clear()
    first_source = write_csv(tmp_path / "one.csv", "a\n1\n")
    second_source = write_csv(tmp_path / "two.csv", "a\n2\n")
    try:
        first_entry = studio._get_file_database(first_source)
        studio._get_file_database(second_source)
        with pytest.raises(sqlite3.ProgrammingError):
            first_entry["conn"].execute("SELECT 1")
    finally:
        for entry in studio._FILE_CACHE.values():
            try:
                entry["conn"].close()
            except Exception:
                pass
        studio._FILE_CACHE.clear()


@pytest.mark.parametrize("name,expected", [
    ("CON.csv", "_CON.csv"),
    ("nul", "_nul"),
    ("com1.txt", "_com1.txt"),
    ("lpt9.csv", "_lpt9.csv"),
    ("console.csv", "console.csv"),
    ("report.csv", "report.csv"),
])
def test_sanitize_filename_avoids_windows_device_names(name, expected):
    assert studio._sanitize_filename(name) == expected
