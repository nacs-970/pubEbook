"""
Browse query tests — Plan 01-03, Task 1 (TDD).

Tests cover the four behaviours of get_books():
  1. Sort allowlist: all 5 valid URL sort values produce correct ordering;
     an unrecognised value silently falls back to popularity (rowid order).
  2. AND-subject filter: selecting N subjects returns only books tagged
     with ALL N (not just any one).
  3. Pagination: returns at most per_page rows; total reflects full match
     count independent of LIMIT/OFFSET.
  4. unread_only: excludes books with reading_history.completed = 1.

Route-level smoke tests:
  5. GET /books?tags[]=fiction&sort=title returns HTTP 200.
  6. GET /books with HX-Request header returns the partial template.
"""
import math
import os
import pathlib
import tempfile

import pytest
from sqlite_utils import Database

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture
def mem_db():
    """In-memory SQLite with schema initialised, no books pre-loaded."""
    from db.schema import init_schema

    db = Database(memory=True)
    init_schema(db)
    return db


def _insert_book(db: Database, slug: str, title: str, author: str = "Author",
                 word_count: int = 10000, reading_ease: float = 50.0,
                 pub_date: str = "2020-01-01") -> None:
    """Helper: upsert a minimal book row."""
    db["books"].upsert(
        {
            "slug": slug,
            "title": title,
            "author": author,
            "description": "",
            "long_description": "",
            "word_count": word_count,
            "reading_ease": reading_ease,
            "language": "en",
            "cover_url": "",
            "pub_date": pub_date,
            "fetched_at": "2026-01-01T00:00:00Z",
        },
        pk="slug",
    )


def _add_subject(db: Database, slug: str, subject: str) -> None:
    db["subjects"].upsert({"book_slug": slug, "subject": subject},
                          pk=("book_slug", "subject"))


def _mark_completed(db: Database, slug: str) -> None:
    db["reading_history"].upsert(
        {
            "book_slug": slug,
            "started_at": "2026-01-01T00:00:00Z",
            "last_read_at": "2026-01-01T01:00:00Z",
            "progress_pct": 1.0,
            "completed": 1,
        },
        pk="book_slug",
    )


# ---------------------------------------------------------------------------
# Test 1: Sort allowlist — all 5 URL sort values produce correct ordering;
#         injection / unrecognised sort falls back without error.
# ---------------------------------------------------------------------------


class TestSortAllowlist:
    def _seed_sort_data(self, db):
        """Three books with distinct values for every sortable column."""
        _insert_book(db, "/ebooks/a", "Zeta",   word_count=300, reading_ease=90.0, pub_date="2023-06-01")
        _insert_book(db, "/ebooks/b", "Alpha",  word_count=100, reading_ease=10.0, pub_date="2021-01-01")
        _insert_book(db, "/ebooks/c", "Mango",  word_count=200, reading_ease=50.0, pub_date="2022-03-15")

    def test_sort_title(self, mem_db):
        self._seed_sort_data(mem_db)
        from db.queries import get_books
        rows, _ = get_books(mem_db, tags=[], sort="title", page=1, per_page=10)
        titles = [r["title"] for r in rows]
        assert titles == sorted(titles), f"Expected ascending title order, got {titles}"

    def test_sort_reading_ease(self, mem_db):
        self._seed_sort_data(mem_db)
        from db.queries import get_books
        rows, _ = get_books(mem_db, tags=[], sort="reading-ease", page=1, per_page=10)
        scores = [r["reading_ease"] for r in rows]
        # DESC: highest Flesch score first = "Easiest to read" (90.0, 50.0, 10.0)
        assert scores == sorted(scores, reverse=True), f"Expected descending reading_ease order, got {scores}"

    def test_sort_length(self, mem_db):
        self._seed_sort_data(mem_db)
        from db.queries import get_books
        rows, _ = get_books(mem_db, tags=[], sort="length", page=1, per_page=10)
        counts = [r["word_count"] for r in rows]
        assert counts == sorted(counts), f"Expected ascending word_count order, got {counts}"

    def test_sort_pub_date(self, mem_db):
        self._seed_sort_data(mem_db)
        from db.queries import get_books
        rows, _ = get_books(mem_db, tags=[], sort="pub_date", page=1, per_page=10)
        dates = [r["pub_date"] for r in rows]
        # DESC: newest first = "Newest" (2023-06-01, 2022-03-15, 2021-01-01)
        assert dates == sorted(dates, reverse=True), f"Expected descending pub_date order, got {dates}"

    def test_sort_popularity(self, mem_db):
        """Popularity sort = insertion order (rowid ASC)."""
        self._seed_sort_data(mem_db)
        from db.queries import get_books
        rows, _ = get_books(mem_db, tags=[], sort="popularity", page=1, per_page=10)
        slugs = [r["slug"] for r in rows]
        # Inserted as /ebooks/a, /ebooks/b, /ebooks/c — rowid order must match
        assert slugs == ["/ebooks/a", "/ebooks/b", "/ebooks/c"]

    def test_injection_sort_falls_back_to_popularity(self, mem_db):
        """An unrecognised sort value must not raise and must fall back to popularity."""
        self._seed_sort_data(mem_db)
        from db.queries import get_books
        rows, _ = get_books(mem_db, tags=[], sort="1;DROP TABLE books--", page=1, per_page=10)
        # Should not raise; returns the same 3 rows in popularity (rowid) order
        assert len(rows) == 3
        assert rows[0]["slug"] == "/ebooks/a"


# ---------------------------------------------------------------------------
# Test 2: AND-subject filter
# ---------------------------------------------------------------------------


class TestAndFilter:
    def _seed(self, db):
        # Book 1: fiction + adventure (both)
        _insert_book(db, "/ebooks/both", "Both Genres")
        _add_subject(db, "/ebooks/both", "fiction")
        _add_subject(db, "/ebooks/both", "adventure")

        # Book 2: fiction only
        _insert_book(db, "/ebooks/fiction-only", "Fiction Only")
        _add_subject(db, "/ebooks/fiction-only", "fiction")

        # Book 3: adventure only
        _insert_book(db, "/ebooks/adv-only", "Adventure Only")
        _add_subject(db, "/ebooks/adv-only", "adventure")

    def test_and_filter_two_subjects(self, mem_db):
        self._seed(mem_db)
        from db.queries import get_books
        rows, total = get_books(mem_db, tags=["fiction", "adventure"],
                                sort="popularity", page=1, per_page=10)
        slugs = [r["slug"] for r in rows]
        assert slugs == ["/ebooks/both"], (
            f"Expected only the book with BOTH subjects; got {slugs}"
        )
        assert total == 1

    def test_single_subject_filter(self, mem_db):
        self._seed(mem_db)
        from db.queries import get_books
        rows, total = get_books(mem_db, tags=["fiction"],
                                sort="popularity", page=1, per_page=10)
        slugs = sorted(r["slug"] for r in rows)
        assert slugs == ["/ebooks/both", "/ebooks/fiction-only"]
        assert total == 2

    def test_no_filter_returns_all(self, mem_db):
        self._seed(mem_db)
        from db.queries import get_books
        rows, total = get_books(mem_db, tags=[], sort="popularity", page=1, per_page=10)
        assert len(rows) == 3
        assert total == 3


# ---------------------------------------------------------------------------
# Test 3: Pagination
# ---------------------------------------------------------------------------


class TestPagination:
    def _seed_n_books(self, db, n: int):
        for i in range(n):
            _insert_book(db, f"/ebooks/book-{i:03d}", f"Book {i:03d}")

    def test_page_1_returns_per_page_rows(self, mem_db):
        self._seed_n_books(mem_db, 30)
        from db.queries import get_books
        rows, total = get_books(mem_db, tags=[], sort="popularity", page=1, per_page=10)
        assert len(rows) == 10
        assert total == 30

    def test_last_page_partial(self, mem_db):
        self._seed_n_books(mem_db, 25)
        from db.queries import get_books
        rows, total = get_books(mem_db, tags=[], sort="popularity", page=3, per_page=10)
        assert len(rows) == 5
        assert total == 25

    def test_total_independent_of_page(self, mem_db):
        """total must equal the count of ALL matching books, not just current page."""
        self._seed_n_books(mem_db, 30)
        from db.queries import get_books
        _, total_p1 = get_books(mem_db, tags=[], sort="popularity", page=1, per_page=10)
        _, total_p2 = get_books(mem_db, tags=[], sort="popularity", page=2, per_page=10)
        assert total_p1 == total_p2 == 30

    def test_page_count_exact_divisor(self, mem_db):
        """total=48, per_page=24 → 2 pages, not 3 (ceil-division boundary)."""
        self._seed_n_books(mem_db, 48)
        from db.queries import get_books
        _, total = get_books(mem_db, tags=[], sort="popularity", page=1, per_page=24)
        assert math.ceil(total / 24) == 2


# ---------------------------------------------------------------------------
# Test 4: unread_only
# ---------------------------------------------------------------------------


class TestUnreadOnly:
    def _seed(self, db):
        _insert_book(db, "/ebooks/unread", "Unread Book")       # no reading_history row
        _insert_book(db, "/ebooks/in-progress", "In Progress")  # completed=0
        _insert_book(db, "/ebooks/completed", "Finished Book")  # completed=1

        db["reading_history"].upsert(
            {"book_slug": "/ebooks/in-progress", "started_at": "2026-01-01T00:00:00Z",
             "last_read_at": "2026-01-01T00:30:00Z", "progress_pct": 0.5, "completed": 0},
            pk="book_slug",
        )
        _mark_completed(db, "/ebooks/completed")

    def test_unread_only_excludes_completed(self, mem_db):
        self._seed(mem_db)
        from db.queries import get_books
        rows, total = get_books(mem_db, tags=[], sort="popularity", page=1, per_page=10,
                                unread_only=True)
        slugs = sorted(r["slug"] for r in rows)
        assert "/ebooks/completed" not in slugs, "Completed book must be excluded"
        assert "/ebooks/unread" in slugs, "No-history book must be included"
        assert "/ebooks/in-progress" in slugs, "In-progress book must be included"
        assert total == 2

    def test_no_unread_only_returns_all(self, mem_db):
        self._seed(mem_db)
        from db.queries import get_books
        rows, total = get_books(mem_db, tags=[], sort="popularity", page=1, per_page=10,
                                unread_only=False)
        assert total == 3


# ---------------------------------------------------------------------------
# Test 5 & 6: Route-level smoke tests
# ---------------------------------------------------------------------------


@pytest.fixture
def client_with_books(tmp_path, monkeypatch):
    """TestClient with a seeded temp DB.

    Uses monkeypatch.setenv before importing main so DATA_DIR resolves
    to tmp_path.  Reloads config + main to pick up the new env var.
    The reload is scoped to this fixture; monkeypatch restores the env
    var after the test, and the next import of main sees the original value.
    """
    monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))

    import importlib
    import config as config_mod
    importlib.reload(config_mod)

    from sqlite_utils import Database
    db = Database(tmp_path / "pubebook.db")
    from db.schema import init_schema
    init_schema(db)

    # Seed a fiction + adventure book for filter tests
    db["books"].upsert(
        {
            "slug": "/ebooks/test/book",
            "title": "Test Book",
            "author": "Test Author",
            "description": "A test book.",
            "long_description": "Long description.",
            "word_count": 50000,
            "reading_ease": 65.0,
            "language": "en",
            "cover_url": "",
            "pub_date": "2020-01-01",
            "fetched_at": "2026-01-01T00:00:00Z",
        },
        pk="slug",
    )
    db["subjects"].upsert_all(
        [{"book_slug": "/ebooks/test/book", "subject": s} for s in ["fiction", "adventure"]],
        pk=("book_slug", "subject"),
    )
    db.close()

    import main as main_mod
    importlib.reload(main_mod)
    app = main_mod.app

    from fastapi.testclient import TestClient
    with TestClient(app, raise_server_exceptions=True) as client:
        yield client

    # Restore: reload config back to original DATA_DIR after test completes
    # so subsequent test files that import config get the un-patched value.
    monkeypatch.delenv("PUBEBOOK_DATA_DIR", raising=False)
    importlib.reload(config_mod)
    importlib.reload(main_mod)


def test_browse_route_200(client_with_books):
    """GET /books?tags[]=fiction&sort=title returns HTTP 200."""
    resp = client_with_books.get("/books?tags[]=fiction&sort=title")
    assert resp.status_code == 200


def test_browse_route_htmx_returns_partial(client_with_books):
    """GET /books with HX-Request header returns list_partial.html content (not full page)."""
    resp = client_with_books.get("/books", headers={"HX-Request": "true"})
    assert resp.status_code == 200
    # Partial does NOT contain the base.html chrome (no <html> tag)
    assert "<html" not in resp.text
    # Partial DOES contain book grid markup
    assert "book-grid" in resp.text
