"""
Tests for Plan 02-03: Rating endpoint (POST /books/{slug}/rate).

Tests toggle behavior, switch-on-different-value, remove-on-active, 400 on invalid
value, and rating state rendered in detail page.

DB seeding happens BEFORE TestClient opens so data is on disk when
the app's lifespan opens the same SQLite file.
"""
import importlib

import pytest
from sqlite_utils import Database


# ---------------------------------------------------------------------------
# Shared seed helpers
# ---------------------------------------------------------------------------


def _seed_book(db: Database) -> None:
    """Upsert one book into the given DB."""
    db["books"].upsert(
        {
            "slug": "/ebooks/jane-austen/pride-and-prejudice",
            "title": "Pride and Prejudice",
            "author": "Jane Austen",
            "description": "A short description.",
            "long_description": "A long description of the book covering many themes.",
            "word_count": 122189,
            "reading_ease": 73.6,
            "language": "en",
            "cover_url": "https://standardebooks.org/images/covers/pride.jpg",
            "pub_date": "1813",
            "fetched_at": "2026-05-27T00:00:00+00:00",
        },
        pk="slug",
    )


def _seed_rating(db: Database, slug: str, value: str) -> None:
    """Upsert a rating for the given book slug (full path with leading /)."""
    db["ratings"].upsert(
        {
            "book_slug": slug,
            "value": value,
            "rated_at": "2026-05-27T00:00:00+00:00",
        },
        pk="book_slug",
    )


def _make_client(tmp_path, monkeypatch):
    """Create a reloaded app client backed by a tmp_path DB.

    Seeds the DB on disk BEFORE the TestClient context opens the lifespan
    so the app's WAL-mode DB handle sees the pre-seeded rows.
    """
    monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))

    import config as config_mod
    importlib.reload(config_mod)

    from db.schema import init_schema

    db = Database(tmp_path / "pubebook.db")
    init_schema(db)
    _seed_book(db)
    db.close()

    import main as main_mod
    importlib.reload(main_mod)

    return main_mod.app


# ---------------------------------------------------------------------------
# Rating endpoint tests
# ---------------------------------------------------------------------------


class TestRatingEndpoint:
    """Tests for POST /books/{slug:path}/rate."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    def test_rate_up_returns_active_thumbs_up(self, client):
        """POST value=up returns HTML with rating-btn--active on the up button."""
        resp = client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/rate",
            data={"value": "up"},
        )
        assert resp.status_code == 200
        assert "rating-btn--active" in resp.text
        # The active class should be associated with the up button (hx-vals value=up)
        assert '"value": "up"' in resp.text

    def test_rate_down_after_up_switches_to_down(self, client):
        """POST value=down after value=up → down active, up inactive."""
        # First rate up
        client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/rate",
            data={"value": "up"},
        )
        # Then rate down — should switch
        resp = client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/rate",
            data={"value": "down"},
        )
        assert resp.status_code == 200
        # Check response HTML for active class and aria-label for down
        assert "rating-btn--active" in resp.text
        assert "(active)" in resp.text
        assert "Thumbs down (active)" in resp.text
        # Up should NOT be active
        assert "Thumbs up (active)" not in resp.text

    def test_rate_up_twice_removes_rating(self, client):
        """POST value=up when already up removes rating (toggle-to-remove D-13)."""
        # Rate up
        client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/rate",
            data={"value": "up"},
        )
        # Rate up again — should remove
        resp = client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/rate",
            data={"value": "up"},
        )
        assert resp.status_code == 200
        # Neither button should have active class
        assert "rating-btn--active" not in resp.text

    def test_rate_invalid_value_returns_400(self, client):
        """POST value=invalid must return 400 (T-02-09 input validation)."""
        resp = client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/rate",
            data={"value": "meh"},
        )
        assert resp.status_code == 400

    def test_rate_unknown_slug_returns_404(self, client):
        """POST to nonexistent book slug must return 404 (T-02-10)."""
        resp = client.post(
            "/books/ebooks/nobody/nonexistent/rate",
            data={"value": "up"},
        )
        assert resp.status_code == 404


class TestDetailPageRatingWidget:
    """Tests for rating widget rendered in GET /books/{slug} detail page."""

    def test_detail_shows_rating_active_when_rated_up(self, tmp_path, monkeypatch):
        """When book is rated up, detail page should show rating-btn--active."""
        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))

        import config as config_mod
        importlib.reload(config_mod)

        from db.schema import init_schema

        db = Database(tmp_path / "pubebook.db")
        init_schema(db)
        _seed_book(db)
        _seed_rating(db, "/ebooks/jane-austen/pride-and-prejudice", "up")
        db.close()

        import main as main_mod
        importlib.reload(main_mod)

        from fastapi.testclient import TestClient

        with TestClient(main_mod.app, raise_server_exceptions=True) as c:
            resp = c.get("/books/ebooks/jane-austen/pride-and-prejudice")
            assert resp.status_code == 200
            assert "rating-btn--active" in resp.text
            assert "Thumbs up (active)" in resp.text

    def test_detail_shows_no_active_when_unrated(self, tmp_path, monkeypatch):
        """When book is not rated, detail page should show no active rating."""
        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))

        import config as config_mod
        importlib.reload(config_mod)

        from db.schema import init_schema

        db = Database(tmp_path / "pubebook.db")
        init_schema(db)
        _seed_book(db)
        db.close()

        import main as main_mod
        importlib.reload(main_mod)

        from fastapi.testclient import TestClient

        with TestClient(main_mod.app, raise_server_exceptions=True) as c:
            resp = c.get("/books/ebooks/jane-austen/pride-and-prejudice")
            assert resp.status_code == 200
            assert "rating-btn--active" not in resp.text
