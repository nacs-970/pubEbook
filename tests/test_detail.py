"""
Tests for Plan 04: book detail hero page, hide-read toggle, settings page,
and auto-sync startup overdue-check.

Organised in four test classes:
  TestBookDetail      — detail render, 404, subject chip links
  TestHideRead        — hide-read query param wires to get_books
  TestSettings        — GET /settings form + POST /settings/autosync persist
  TestAutosyncStartup — empty-DB startup check never enqueues a sync

DB seeding happens BEFORE TestClient opens (before lifespan runs) so data
is already on disk when the app opens the same SQLite file.
TemplateResponse receives (request, name, context) — three-arg form only.
"""
import importlib

import pytest
from sqlite_utils import Database


# ---------------------------------------------------------------------------
# Shared seed helpers
# ---------------------------------------------------------------------------


def _seed_book(db: Database) -> None:
    """Upsert one book + two subjects into the given DB."""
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
    db["subjects"].upsert_all(
        [
            {
                "book_slug": "/ebooks/jane-austen/pride-and-prejudice",
                "subject": "fiction",
            },
            {
                "book_slug": "/ebooks/jane-austen/pride-and-prejudice",
                "subject": "romance",
            },
        ],
        pk=("book_slug", "subject"),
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
# Task 1a: Book detail hero page
# ---------------------------------------------------------------------------


class TestBookDetail:
    """Tests for GET /books/{slug:path} (Plan 04 hero page)."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    def test_detail_returns_200(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert resp.status_code == 200

    def test_detail_contains_long_description(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert "A long description of the book covering many themes." in resp.text

    def test_detail_contains_read_cta_disabled(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        # The disabled Read CTA must contain the exact copy (D-15)
        assert "Coming soon" in resp.text
        # It must NOT be a link (no href="/read...")
        assert 'href="/read' not in resp.text.lower()
        # aria-disabled must be present
        assert 'aria-disabled="true"' in resp.text

    def test_detail_subject_chips_link_to_browse(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        # Each subject must be an anchor whose href includes tags[]=
        assert "tags[]=fiction" in resp.text
        assert "tags[]=romance" in resp.text

    def test_detail_contains_se_link(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert "View on Standard Ebooks" in resp.text
        assert "standardebooks.org" in resp.text

    def test_detail_contains_word_count(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        # 122189 formatted with commas → "122,189"
        assert "122,189" in resp.text

    def test_detail_contains_reading_ease(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert "73.6" in resp.text

    def test_detail_contains_pub_date(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert "1813" in resp.text

    def test_detail_contains_author(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert "Jane Austen" in resp.text

    def test_detail_missing_slug_returns_404(self, client):
        resp = client.get("/books/ebooks/nobody/nonexistent-book")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Task 1b: Hide read books toggle
# ---------------------------------------------------------------------------


class TestHideRead:
    """Tests for ?unread_only=true on GET /books."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    def test_books_unread_only_returns_200(self, client):
        resp = client.get("/books?unread_only=true")
        assert resp.status_code == 200

    def test_books_with_unread_only_excludes_completed(self, tmp_path, monkeypatch):
        """When a book is marked completed, unread_only=true must exclude it."""
        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))
        import config as config_mod
        importlib.reload(config_mod)

        from db.schema import init_schema

        db = Database(tmp_path / "pubebook.db")
        init_schema(db)
        _seed_book(db)
        # Mark Pride and Prejudice as completed
        db["reading_history"].upsert(
            {
                "book_slug": "/ebooks/jane-austen/pride-and-prejudice",
                "started_at": "2026-05-01T00:00:00Z",
                "last_read_at": "2026-05-10T00:00:00Z",
                "progress_pct": 100.0,
                "completed": 1,
            },
            pk="book_slug",
        )
        db.close()

        import main as main_mod
        importlib.reload(main_mod)

        from fastapi.testclient import TestClient

        with TestClient(main_mod.app, raise_server_exceptions=True) as c:
            resp = c.get("/books?unread_only=true")
            assert resp.status_code == 200
            # Book should NOT appear in grid when completed and unread_only=true
            assert "Pride and Prejudice" not in resp.text


# ---------------------------------------------------------------------------
# Task 2: Settings page
# ---------------------------------------------------------------------------


class TestSettings:
    """Tests for GET /settings and POST /settings/autosync."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        """Fresh app with no books (settings tests don't need catalog data)."""
        from fastapi.testclient import TestClient

        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))
        import config as config_mod
        importlib.reload(config_mod)

        from db.schema import init_schema

        db = Database(tmp_path / "pubebook.db")
        init_schema(db)
        db.close()

        import main as main_mod
        importlib.reload(main_mod)

        with TestClient(main_mod.app, raise_server_exceptions=True) as c:
            yield c, main_mod.app.state.db

    def test_settings_get_renders_form(self, client):
        c, _ = client
        resp = c.get("/settings")
        assert resp.status_code == 200
        assert "Save interval" in resp.text

    def test_settings_get_shows_default_value(self, client):
        c, _ = client
        resp = c.get("/settings")
        # Default is 7 when not yet set
        assert "7" in resp.text

    def test_settings_post_persists_value(self, client):
        c, db = client
        resp = c.post(
            "/settings/autosync",
            data={"auto_sync_days": "14"},
            follow_redirects=False,
        )
        # Expect a 2xx or 303 redirect; either is fine
        assert resp.status_code in (200, 303)
        # DB must contain the persisted value
        row = db["settings"].get("auto_sync_days")
        assert row["value"] == "14"

    def test_settings_post_then_get_shows_saved_value(self, client):
        c, _ = client
        c.post(
            "/settings/autosync",
            data={"auto_sync_days": "30"},
            follow_redirects=True,
        )
        resp = c.get("/settings")
        assert "30" in resp.text

    def test_settings_post_rejects_zero(self, client):
        c, _ = client
        resp = c.post(
            "/settings/autosync",
            data={"auto_sync_days": "0"},
            follow_redirects=False,
        )
        # Validation should reject values outside 1-365
        assert resp.status_code in (400, 422)

    def test_settings_post_rejects_over_365(self, client):
        c, _ = client
        resp = c.post(
            "/settings/autosync",
            data={"auto_sync_days": "366"},
            follow_redirects=False,
        )
        assert resp.status_code in (400, 422)


# ---------------------------------------------------------------------------
# Task 2: Auto-sync startup skip on empty DB (D-08)
# ---------------------------------------------------------------------------


class TestAutosyncStartup:
    """Verify that lifespan does NOT schedule a sync when the books table is empty."""

    def test_autosync_skips_empty_db(self, tmp_path, monkeypatch):
        """An empty books table must prevent auto-sync scheduling (D-08)."""
        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))

        # Track whether run_catalog_sync was called
        sync_called = []

        async def fake_sync(*args, **kwargs):
            sync_called.append((args, kwargs))

        # Patch in scraper.sync BEFORE reloading main
        import scraper.sync as scraper_sync_mod

        monkeypatch.setattr(scraper_sync_mod, "run_catalog_sync", fake_sync)

        import config as config_mod

        importlib.reload(config_mod)

        import main as main_mod

        # Also patch main's reference if it imported it at module level
        if hasattr(main_mod, "run_catalog_sync"):
            monkeypatch.setattr(main_mod, "run_catalog_sync", fake_sync)

        importlib.reload(main_mod)

        # After reload, patch again on the reloaded module
        if hasattr(main_mod, "run_catalog_sync"):
            monkeypatch.setattr(main_mod, "run_catalog_sync", fake_sync)

        from fastapi.testclient import TestClient

        with TestClient(main_mod.app, raise_server_exceptions=True):
            pass  # lifespan runs, books table is empty → no sync

        assert sync_called == [], (
            "run_catalog_sync must NOT be called when the books table is empty (D-08). "
            f"Got calls: {sync_called}"
        )
