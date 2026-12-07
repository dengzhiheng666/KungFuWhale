# -*- coding: utf-8 -*-
"""Data Manager catalogue: row counts, declared keys and cross-database links."""
import sqlite3

import pytest

import studio_catalog
import studio_data
import studio_demo


def _make_books_db(path):
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE authors (
            author_id TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );
        CREATE TABLE books (
            book_id TEXT PRIMARY KEY,
            author_id TEXT NOT NULL REFERENCES authors(author_id),
            title TEXT NOT NULL
        );
        INSERT INTO authors VALUES ('A1', 'Ada'), ('A2', 'Grace');
        INSERT INTO books VALUES ('B1', 'A1', 'Notes'), ('B2', 'A2', 'Compilers');
        """
    )
    conn.commit()
    conn.close()


def _make_reviews_db(path):
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE reviews (
            review_id TEXT PRIMARY KEY,
            book_id TEXT NOT NULL,
            rating INTEGER NOT NULL
        );
        INSERT INTO reviews VALUES ('R1', 'B1', 5), ('R2', 'B1', 4), ('R3', 'B2', 5);
        """
    )
    conn.commit()
    conn.close()


def test_catalog_counts_and_relationships(tmp_path):
    books = tmp_path / "books.db"
    reviews = tmp_path / "reviews.db"
    _make_books_db(books)
    _make_reviews_db(reviews)
    catalog = studio_catalog.build_catalog([
        {"id": "books", "name": "Books", "kind": "sqlite", "path": str(books)},
        {"id": "reviews", "name": "Reviews", "kind": "sqlite", "path": str(reviews)},
    ])

    assert catalog["ok"] is True
    assert catalog["summary"]["databaseCount"] == 2
    assert catalog["summary"]["tableCount"] == 3
    books_db = catalog["databases"][0]
    assert books_db["tableCount"] == 2
    tables = {table["name"]: table for table in books_db["tables"]}
    assert tables["authors"]["rowCount"] == 2
    assert tables["books"]["rowCount"] == 2
    assert tables["books"]["primaryKey"] == ["book_id"]
    assert tables["books"]["columns"][1]["fk"] == {"ref_table": "authors", "ref_column": "author_id"}

    kinds = {rel["kind"] for rel in catalog["relationships"]}
    assert "foreign_key" in kinds
    assert "inferred" in kinds
    assert catalog["summary"]["explicitCount"] == 1
    assert catalog["summary"]["inferredCount"] == 1
    assert catalog["summary"]["crossDatabaseCount"] == 1
    inferred = [rel for rel in catalog["relationships"] if rel["kind"] == "inferred"][0]
    assert inferred["from"]["table"] == "reviews"
    assert inferred["to"]["table"] == "books"
    assert inferred["from"]["column"] == "book_id"
    assert inferred["to"]["column"] == "book_id"
    assert inferred["crossDatabase"] is True


def test_catalog_survives_unreadable_source(tmp_path):
    catalog = studio_catalog.build_catalog([
        {"id": "missing", "name": "Missing", "kind": "sqlite", "path": str(tmp_path / "nope.db")},
    ])
    assert catalog["databases"][0]["status"] == "error"
    assert catalog["warnings"]
    assert catalog["relationships"] == []


def test_catalog_uses_cached_remote_schema(tmp_path):
    cached = [{
        "schema": "public", "name": "events", "type": "table", "rowCount": 12,
        "columns": [
            {"name": "event_id", "type": "text", "pk": True, "nullable": False},
            {"name": "name", "type": "text", "pk": False, "nullable": True},
        ],
    }]
    catalog = studio_catalog.build_catalog([
        {"id": "warehouse", "name": "Warehouse", "kind": "postgres", "cachedTables": cached},
    ])
    db = catalog["databases"][0]
    assert db["status"] == "cached"
    assert db["tables"][0]["rowCount"] == 12
    assert db["tables"][0]["primaryKey"] == ["event_id"]


def test_demo_catalog_cross_database_links(tmp_path):
    demo = studio_demo.ensure_demo(str(tmp_path), "en")
    catalog = studio_catalog.build_catalog(demo["state"]["sources"])

    assert catalog["summary"]["databaseCount"] == 4
    assert catalog["summary"]["tableCount"] == 11
    assert catalog["summary"]["explicitCount"] == 3
    assert catalog["summary"]["crossDatabaseCount"] >= 8
    assert catalog["summary"]["rowCount"] > 4000

    customer_db = next(db for db in catalog["databases"] if db["sourceId"] == "demo-customer")
    customer_tables = [table["name"] for table in customer_db["tables"]]
    assert customer_tables.index("policies") > customer_tables.index("customers")
    assert customer_tables.index("policies") > customer_tables.index("agents")
    assert customer_tables.index("claims") > customer_tables.index("policies")

    by_pair = {
        (rel["from"]["table"], rel["from"]["column"], rel["to"]["table"], rel["to"]["column"]): rel
        for rel in catalog["relationships"]
    }
    assert ("policies", "customer_id", "customers", "customer_id") in by_pair
    assert ("tickets", "policy_id", "policies", "policy_id") in by_pair
    assert by_pair[("tickets", "policy_id", "policies", "policy_id")]["crossDatabase"] is True
    assert ("insurance_sales", "product_line", "product_catalog", "product_line") in by_pair


def test_catalog_rejects_non_list():
    with pytest.raises(studio_data.StudioError):
        studio_catalog.build_catalog("not-a-list")
