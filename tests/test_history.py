"""
Tests for Plan 04: reading history page (/history) and mark-read toggle.

Organised in two test classes:
  TestHistoryPage — GET /history route, card grid, empty state, nav link
  TestMarkRead    — POST /books/{slug}/mark-read toggle (D-17)

DB seeding happens BEFORE TestClient opens (before lifespan runs) so data
is already on disk when the app opens the same SQLite file.
"""
import importlib

import pytest
from sqlite_utils import Database


# ---------------------------------------------------------------------------
# Shared seed helpers
# ---------------------------------------------------------------------------


def _seed_book(db: Database) -> None:
    """Upsert one book + one subject into the given DB."""
    db["books"].upsert(
        {
            "slug": "/ebooks/jane-austen/pride-and-prejudice",
            "title": "Pride and Prejudice",
            "author": "Jane Austen",
            "description": "A short description.",
            "long_description": "A long description.",
            "word_count": 122189,
            "reading_ease": 73.6,
            "language": "en",
            "cover_url": "https://standardebooks.org/images/covers/pride.jpg",
            "pub_date": "1813",
            "fetched_at": "2026-05-27T00:00:00+00:00",
        },
        pk="slug",
    )
    db["subjects"].upsert(
        {
            "book_slug": "/ebooks/jane-austen/pride-and-prejudice",
            "subject": "fiction",
        },
        pk=("book_slug", "subject"),
    )


def _seed_reading_history(
    db: Database,
    book_slug: str,
    progress_pct: float = 0.5,
    anchor_id: str | None = None,
    completed: int = 0,
) -> None:
    """Upsert a reading_history row for a book."""
    db["reading_history"].upsert(
        {
            "book_slug": book_slug,
            "started_at": "2026-05-01T00:00:00+00:00",
            "last_read_at": "2026-05-27T12:00:00+00:00",
            "progress_pct": progress_pct,
            "completed": completed,
            "anchor_id": anchor_id,
        },
        pk="book_slug",
    )


def _seed_rating(db: Database, book_slug: str, value: str = "up") -> None:
    """Upsert a ratings row for a book."""
    db["ratings"].upsert(
        {
            "book_slug": book_slug,
            "value": value,
            "rated_at": "2026-05-27T12:00:00+00:00",
        },
        pk="book_slug",
    )


def _make_client(tmp_path, monkeypatch):
    """Create a reloaded app client backed by a tmp_path DB.

    Seeds the DB on disk BEFORE the TestClient context opens the lifespan
    so the app's WAL-mode DB handle sees the pre-seeded rows.
    """
    monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))

    # Reload config so DATA_DIR / DB_PATH pick up the new env var.
    import config as config_mod
    importlib.reload(config_mod)

    # Seed the DB on disk before the app opens its handle.
    from db.schema import init_schema

    db = Database(tmp_path / "pubebook.db")
    init_schema(db)
    _seed_book(db)
    db.close()

    # Reload main so the lifespan opens the seeded file.
    import main as main_mod
    importlib.reload(main_mod)

    return main_mod.app


# ---------------------------------------------------------------------------
# Task 1: GET /history route and card rendering
# ---------------------------------------------------------------------------


class TestHistoryPage:
    """Tests for GET /history (Plan 04 reading history page)."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    @pytest.fixture()
    def client_with_history(self, tmp_path, monkeypatch):
        """Client with a seeded book AND reading history row."""
        from fastapi.testclient import TestClient

        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))
        import config as config_mod
        importlib.reload(config_mod)

        from db.schema import init_schema

        db = Database(tmp_path / "pubebook.db")
        init_schema(db)
        _seed_book(db)
        _seed_reading_history(
            db, "/ebooks/jane-austen/pride-and-prejudice", progress_pct=0.42
        )
        db.close()

        import main as main_mod
        importlib.reload(main_mod)

        with TestClient(main_mod.app, raise_server_exceptions=True) as c:
            yield c

    @pytest.fixture()
    def client_with_completed(self, tmp_path, monkeypatch):
        """Client with a seeded book marked as completed."""
        from fastapi.testclient import TestClient

        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))
        import config as config_mod
        importlib.reload(config_mod)

        from db.schema import init_schema

        db = Database(tmp_path / "pubebook.db")
        init_schema(db)
        _seed_book(db)
        _seed_reading_history(
            db,
            "/ebooks/jane-austen/pride-and-prejudice",
            progress_pct=1.0,
            completed=1,
        )
        db.close()

        import main as main_mod
        importlib.reload(main_mod)

        with TestClient(main_mod.app, raise_server_exceptions=True) as c:
            yield c

    def test_history_returns_200(self, client):
        resp = client.get("/history")
        assert resp.status_code == 200

    def test_history_contains_heading(self, client):
        resp = client.get("/history")
        assert "Reading History" in resp.text

    def test_history_empty_state_no_history(self, client):
        """When no books started, show empty state text."""
        resp = client.get("/history")
        assert "You haven't started any books yet." in resp.text

    def test_history_card_shows_book_title(self, client_with_history):
        resp = client_with_history.get("/history")
        assert "Pride and Prejudice" in resp.text

    def test_history_card_shows_book_author(self, client_with_history):
        resp = client_with_history.get("/history")
        assert "Jane Austen" in resp.text

    def test_history_in_progress_shows_no_completed_badge(self, client_with_history):
        """In-progress book must NOT show 'Completed' badge."""
        resp = client_with_history.get("/history")
        assert "Completed" not in resp.text

    def test_history_completed_shows_badge(self, client_with_completed):
        """Completed book must show 'Completed' badge text."""
        resp = client_with_completed.get("/history")
        assert "Completed" in resp.text

    def test_history_card_has_dual_anchor_links(self, client_with_history):
        """History card must have two sibling <a elements: reader-link + title-link."""
        resp = client_with_history.get("/history")
        # Both link patterns must appear
        assert "book-card__reader-link" in resp.text
        assert "book-card__title-link" in resp.text

    def test_history_card_reader_link_points_to_reader(self, client_with_history):
        resp = client_with_history.get("/history")
        assert "/read/ebooks/jane-austen/pride-and-prejudice" in resp.text

    def test_history_card_title_link_points_to_detail(self, client_with_history):
        resp = client_with_history.get("/history")
        assert "/books/ebooks/jane-austen/pride-and-prejudice" in resp.text

    def test_history_card_shows_last_read_date(self, client_with_history):
        resp = client_with_history.get("/history")
        assert "Last read 2026-05-27" in resp.text

    def test_history_nav_contains_history_link(self, client):
        """Main nav bar must contain a 'History' link."""
        resp = client.get("/history")
        assert 'href="/history"' in resp.text


# ---------------------------------------------------------------------------
# Task 2: POST /books/{slug}/mark-read toggle (D-17)
# ---------------------------------------------------------------------------


class TestMarkRead:
    """Tests for POST /books/{slug}/mark-read endpoint (Plan 04 D-17)."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    @pytest.fixture()
    def client_with_history(self, tmp_path, monkeypatch):
        """Client with seeded book and in-progress history (completed=0)."""
        from fastapi.testclient import TestClient

        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))
        import config as config_mod
        importlib.reload(config_mod)

        from db.schema import init_schema

        db = Database(tmp_path / "pubebook.db")
        init_schema(db)
        _seed_book(db)
        _seed_reading_history(
            db,
            "/ebooks/jane-austen/pride-and-prejudice",
            progress_pct=0.5,
            completed=0,
        )
        db.close()

        import main as main_mod
        importlib.reload(main_mod)

        with TestClient(main_mod.app, raise_server_exceptions=True) as c:
            yield c

    @pytest.fixture()
    def client_with_completed(self, tmp_path, monkeypatch):
        """Client with seeded book marked as completed (completed=1)."""
        from fastapi.testclient import TestClient

        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))
        import config as config_mod
        importlib.reload(config_mod)

        from db.schema import init_schema

        db = Database(tmp_path / "pubebook.db")
        init_schema(db)
        _seed_book(db)
        _seed_reading_history(
            db,
            "/ebooks/jane-austen/pride-and-prejudice",
            progress_pct=1.0,
            completed=1,
        )
        db.close()

        import main as main_mod
        importlib.reload(main_mod)

        with TestClient(main_mod.app, raise_server_exceptions=True) as c:
            yield c

    def test_mark_read_returns_200(self, client):
        """POST mark-read with no history row returns 200 (creates row with completed=1)."""
        resp = client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/mark-read"
        )
        assert resp.status_code == 200

    def test_mark_read_no_history_sets_completed(self, client):
        """When no history row exists, mark-read creates one with completed=1."""
        resp = client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/mark-read"
        )
        assert resp.status_code == 200
        # Response should show "Mark as unread" (now completed)
        assert "Mark as unread" in resp.text

    def test_mark_read_toggles_completed_0_to_1(self, client_with_history):
        """When completed=0, mark-read sets completed=1 and returns 'Mark as unread'."""
        resp = client_with_history.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/mark-read"
        )
        assert resp.status_code == 200
        assert "Mark as unread" in resp.text

    def test_mark_read_toggles_completed_1_to_0(self, client_with_completed):
        """When completed=1, mark-read sets completed=0 and returns 'Mark as read'."""
        resp = client_with_completed.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/mark-read"
        )
        assert resp.status_code == 200
        assert "Mark as read" in resp.text

    def test_mark_read_missing_book_returns_404(self, client):
        """Unknown slug must return 404."""
        resp = client.post("/books/ebooks/nobody/nonexistent-book/mark-read")
        assert resp.status_code == 404

    def test_mark_read_partial_has_hx_post(self, client):
        """Response must include hx-post pointing back at mark-read endpoint."""
        resp = client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/mark-read"
        )
        assert "hx-post" in resp.text
        assert "mark-read" in resp.text

    def test_mark_read_partial_has_outerhtml_swap(self, client):
        """Response partial must use hx-swap='outerHTML' for in-place toggle."""
        resp = client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/mark-read"
        )
        assert 'hx-swap="outerHTML"' in resp.text

    def test_detail_page_shows_mark_read_toggle(self, client):
        """Detail page must render the mark-read toggle button."""
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert "Mark as read" in resp.text
