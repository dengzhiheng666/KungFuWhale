# -*- coding: utf-8 -*-
"""Data Manager catalogue: row counts, declared keys, cardinality and cross-database links."""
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
    assert catalog["summary"]["tableCount"] == 12
    assert catalog["summary"]["explicitCount"] == 5
    assert catalog["summary"]["junctionCount"] == 1
    assert catalog["summary"]["relationshipCount"] == 19
    assert catalog["summary"]["crossDatabaseCount"] >= 8
    assert catalog["summary"]["rowCount"] > 4000
    assert catalog["summary"]["cardinality"]["oneToOne"] == 1
    assert catalog["summary"]["cardinality"]["manyToMany"] == 1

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
    assert by_pair[("policies", "customer_id", "customers", "customer_id")]["cardinality"] == "many-to-one"

    junction = [rel for rel in catalog["relationships"] if rel["kind"] == "junction"]
    assert len(junction) == 1
    assert junction[0]["cardinality"] == "many-to-many"
    assert junction[0]["via"]["table"] == "product_channels"
    assert junction[0]["from"]["table"] == "channels"
    assert junction[0]["to"]["table"] == "product_catalog"


def _make_keys_db(path):
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE accounts (
            account_id TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );
        CREATE TABLE profiles (
            profile_id TEXT PRIMARY KEY,
            account_id TEXT NOT NULL UNIQUE REFERENCES accounts(account_id),
            bio TEXT NOT NULL
        );
        CREATE TABLE products (
            product_id TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );
        CREATE TABLE channels (
            channel_id TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );
        CREATE TABLE product_channels (
            product_id TEXT NOT NULL REFERENCES products(product_id),
            channel_id TEXT NOT NULL REFERENCES channels(channel_id),
            priority INTEGER NOT NULL,
            PRIMARY KEY (product_id, channel_id)
        );
        INSERT INTO accounts VALUES ('A1', 'Ada');
        INSERT INTO profiles VALUES ('PR1', 'A1', 'Mathematician');
        INSERT INTO products VALUES ('P1', 'Life');
        INSERT INTO channels VALUES ('C1', 'Agency');
        INSERT INTO product_channels VALUES ('P1', 'C1', 1);
        """
    )
    conn.commit()
    conn.close()


def test_catalog_cardinality_unique_key_and_junction(tmp_path):
    path = tmp_path / "keys.db"
    _make_keys_db(path)
    catalog = studio_catalog.build_catalog([
        {"id": "keys", "name": "Keys", "kind": "sqlite", "path": str(path)},
    ])
    relationships = catalog["relationships"]
    by_pair = {
        (rel["from"]["table"], rel["from"]["column"], rel["to"]["table"], rel["to"]["column"]): rel
        for rel in relationships
    }

    # A foreign key on a UNIQUE column is one-to-one.
    one = by_pair[("profiles", "account_id", "accounts", "account_id")]
    assert one["cardinality"] == "one-to-one"
    assert one["fromEnd"] == "one"
    assert one["toEnd"] == "one"
    tables = {table["name"]: table for table in catalog["databases"][0]["tables"]}
    profile_columns = {col["name"]: col for col in tables["profiles"]["columns"]}
    assert profile_columns["account_id"]["unique"] is True
    assert not any(col.get("unique") for col in tables["product_channels"]["columns"])

    # A composite-PK bridge is reported as many-to-many, and its columns are
    # not mistaken for one-to-one shared keys.
    junction = [rel for rel in relationships if rel["kind"] == "junction"]
    assert len(junction) == 1
    assert junction[0]["cardinality"] == "many-to-many"
    assert junction[0]["via"]["table"] == "product_channels"
    assert set(junction[0]["via"]["columns"]) == {"product_id", "channel_id"}
    assert not [rel for rel in relationships if rel["kind"] == "shared_key"]
    assert catalog["summary"]["junctionCount"] == 1


def test_catalog_infers_many_to_many_without_declared_keys(tmp_path):
    path = tmp_path / "inferred_keys.db"
    conn = sqlite3.connect(path)
    conn.executescript(
        """
        CREATE TABLE products (
            product_id TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );
        CREATE TABLE channels (
            channel_id TEXT PRIMARY KEY,
            name TEXT NOT NULL
        );
        CREATE TABLE product_channels (
            tenant_id TEXT NOT NULL,
            product_id TEXT NOT NULL,
            channel_id TEXT NOT NULL,
            PRIMARY KEY (tenant_id, product_id, channel_id)
        );
        INSERT INTO products VALUES ('P1', 'Life');
        INSERT INTO channels VALUES ('C1', 'Agency');
        INSERT INTO product_channels VALUES ('T1', 'P1', 'C1');
        """
    )
    conn.commit()
    conn.close()

    catalog = studio_catalog.build_catalog([
        {"id": "inferred", "name": "Inferred", "kind": "sqlite", "path": str(path)},
    ])
    inferred = [rel for rel in catalog["relationships"] if rel["kind"] == "inferred"]
    assert len(inferred) == 2
    junction = [rel for rel in catalog["relationships"] if rel["kind"] == "junction"]
    assert len(junction) == 1
    assert junction[0]["cardinality"] == "many-to-many"
    assert junction[0]["via"]["table"] == "product_channels"
    assert junction[0]["via"]["primaryKey"] == ["tenant_id", "product_id", "channel_id"]
    assert catalog["summary"]["cardinality"]["manyToMany"] == 1


def test_catalog_rejects_non_list():
    with pytest.raises(studio_data.StudioError):
        studio_catalog.build_catalog("not-a-list")
