"""
End-to-end skeleton test for pubEbook walking skeleton.

Tests:
  - test_books_page_shows_seeded_book: seeds one book into DB, GET /books returns 200
    with book title in response
  - test_root_redirects_to_books: GET / returns redirect to /books
"""
import sqlite3
import tempfile
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


def test_books_page_shows_seeded_book(tmp_path, monkeypatch):
    """Seeds a known book and asserts it appears on /books."""
    # Point the app at a temp DB so tests don't pollute data/
    monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))

    # Reload config and main so DATA_DIR/DB_PATH pick up the patched env var.
    # This is necessary when other test modules have already imported config.
    import importlib
    import config as config_mod
    importlib.reload(config_mod)
    import main as main_mod
    importlib.reload(main_mod)

    from main import app
    from db.schema import init_schema
    import sqlite_utils

    # Seed the test DB directly
    db = sqlite_utils.Database(tmp_path / "pubebook.db")
    db.enable_wal()
    init_schema(db)
    db["books"].upsert(
        {
            "slug": "/ebooks/jane-austen/pride-and-prejudice",
            "title": "Pride and Prejudice",
            "author": "Jane Austen",
            "description": "A classic novel of manners.",
            "long_description": None,
            "word_count": 122000,
            "reading_ease": 68.5,
            "language": "en",
            "cover_url": "https://standardebooks.org/covers/jane-austen_pride-and-prejudice.jpg",
            "pub_date": "2017-01-01",
            "fetched_at": "2026-05-26T00:00:00Z",
        },
        pk="slug",
    )

    with TestClient(app, raise_server_exceptions=True) as client:
        response = client.get("/books")
    assert response.status_code == 200, f"Expected 200, got {response.status_code}"
    assert "Pride and Prejudice" in response.text, (
        "Expected seeded book title in /books response"
    )


def test_root_redirects_to_books():
    """GET / should redirect to /books (no follow)."""
    from main import app

    with TestClient(app, raise_server_exceptions=True) as client:
        response = client.get("/", follow_redirects=False)
    assert response.status_code in (301, 302, 307, 308), (
        f"Expected a redirect status, got {response.status_code}"
    )
    assert "/books" in response.headers.get("location", ""), (
        f"Expected redirect to /books, got location: {response.headers.get('location')}"
    )
