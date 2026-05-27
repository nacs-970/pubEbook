"""
Tests for Plan 02-01: SE proxy reader route, schema extensions, and detail CTA.
Tests for Plan 02-02: Progress/complete endpoints and CTA conditional states.

Organised in seven test classes:
  TestSchemaExtension      — init_schema gains ratings table + anchor_id column (idempotent)
  TestProxyCache           — get_reader_content returns from cache, no network on hit
  TestReaderRoute          — GET /read/{slug} returns 200; 404 on missing slug
  TestDetailCTA            — detail page shows active Read link, not "Coming soon"
  TestReaderTemplate       — reader template renders .reader-content div, error state
  TestProgressEndpoints    — POST /books/{slug}/progress returns 204, upserts history row
  TestCompleteEndpoint     — POST /books/{slug}/complete sets completed=1, returns 204
  TestDetailCTAConditional — detail page CTA reflects reading state (Read/Continue/Read again)

DB seeding happens BEFORE TestClient opens (before lifespan runs).
The proxy is always mocked — no live SE fetches in tests.
"""
import importlib
import json
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock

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
    db["subjects"].upsert_all(
        [
            {"book_slug": "/ebooks/jane-austen/pride-and-prejudice", "subject": "fiction"},
            {"book_slug": "/ebooks/jane-austen/pride-and-prejudice", "subject": "romance"},
        ],
        pk=("book_slug", "subject"),
    )


def _seed_reading_history(
    db: Database,
    book_slug: str,
    progress_pct: float = 0.5,
    anchor_id: str | None = None,
    completed: int = 0,
) -> None:
    """Insert a reading_history row for the given book slug."""
    db["reading_history"].upsert(
        {
            "book_slug": book_slug,
            "started_at": "2026-05-01T00:00:00+00:00",
            "last_read_at": "2026-05-10T00:00:00+00:00",
            "progress_pct": progress_pct,
            "anchor_id": anchor_id,
            "completed": completed,
        },
        pk="book_slug",
    )


def _seed_rating(db: Database, book_slug: str, value: str = "up") -> None:
    """Insert a ratings row for the given book slug."""
    db["ratings"].upsert(
        {
            "book_slug": book_slug,
            "value": value,
            "rated_at": "2026-05-10T00:00:00+00:00",
        },
        pk="book_slug",
    )


def _make_client(tmp_path, monkeypatch):
    """Create a reloaded app client backed by a tmp_path DB."""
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
# Task 1a: Schema extension — ratings table + anchor_id column
# ---------------------------------------------------------------------------


class TestSchemaExtension:
    """Tests for init_schema additions: ratings table and anchor_id column."""

    def test_ratings_table_exists_on_fresh_db(self, tmp_path):
        """init_schema on a fresh DB must create the ratings table."""
        db = Database(tmp_path / "test.db")
        from db.schema import init_schema
        init_schema(db)
        assert "ratings" in db.table_names()

    def test_ratings_table_has_correct_columns(self, tmp_path):
        """ratings table must have book_slug, value, rated_at columns."""
        db = Database(tmp_path / "test.db")
        from db.schema import init_schema
        init_schema(db)
        col_names = set(db["ratings"].columns_dict.keys())
        assert {"book_slug", "value", "rated_at"} <= col_names

    def test_anchor_id_added_to_reading_history_on_fresh_db(self, tmp_path):
        """init_schema must add anchor_id column to reading_history on fresh DB."""
        db = Database(tmp_path / "test.db")
        from db.schema import init_schema
        init_schema(db)
        assert "anchor_id" in db["reading_history"].columns_dict

    def test_init_schema_idempotent_anchor_id(self, tmp_path):
        """Calling init_schema twice on same DB must not error (idempotent)."""
        db = Database(tmp_path / "test.db")
        from db.schema import init_schema
        init_schema(db)
        init_schema(db)  # second call must not raise
        assert "anchor_id" in db["reading_history"].columns_dict

    def test_anchor_id_added_to_existing_db_without_it(self, tmp_path):
        """init_schema on DB where reading_history exists WITHOUT anchor_id must add it."""
        db = Database(tmp_path / "test.db")
        # Create reading_history WITHOUT anchor_id (simulates Phase 1 DB)
        db["reading_history"].create(
            {
                "book_slug": str,
                "started_at": str,
                "last_read_at": str,
                "progress_pct": float,
                "completed": int,
            },
            pk="book_slug",
            if_not_exists=True,
        )
        # Verify anchor_id is absent before migration
        assert "anchor_id" not in db["reading_history"].columns_dict
        # Now run init_schema — should add anchor_id
        from db.schema import init_schema
        init_schema(db)
        assert "anchor_id" in db["reading_history"].columns_dict


# ---------------------------------------------------------------------------
# Task 1b: Proxy cache
# ---------------------------------------------------------------------------


class TestProxyCache:
    """Tests for get_reader_content cache hit / no-network behavior."""

    def test_cache_hit_returns_without_network(self, tmp_path, monkeypatch):
        """When cache files exist, get_reader_content must not call httpx."""
        import reader.proxy as proxy_mod
        monkeypatch.setattr(proxy_mod, "CACHE_DIR", tmp_path / "book-cache")

        slug = "/ebooks/jane-austen/pride-and-prejudice"
        cache_dir = tmp_path / "book-cache"
        cache_dir.mkdir(parents=True, exist_ok=True)

        filename_base = slug.lstrip("/").replace("/", "_")
        html_path = cache_dir / (filename_base + ".html")
        toc_path = cache_dir / (filename_base + ".toc.json")

        html_path.write_text("<main><p>Cached content</p></main>", encoding="utf-8")
        toc_path.write_text(json.dumps([{"href": "#chapter-1", "text": "I"}]), encoding="utf-8")

        # Patch httpx.AsyncClient to fail if called
        import httpx

        async def _fail_get(*args, **kwargs):
            raise AssertionError("httpx should not be called on cache hit")

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(side_effect=_fail_get)
        monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: mock_client)

        import asyncio
        result = asyncio.run(proxy_mod.get_reader_content(slug))

        assert "html" in result
        assert "toc" in result
        assert "Cached content" in result["html"]
        assert result["toc"] == [{"href": "#chapter-1", "text": "I"}]

    def test_cache_miss_fetches_and_caches(self, tmp_path, monkeypatch):
        """On cache miss, get_reader_content fetches SE and writes cache files."""
        import reader.proxy as proxy_mod
        monkeypatch.setattr(proxy_mod, "CACHE_DIR", tmp_path / "book-cache")

        slug = "/ebooks/test-author/test-book"

        fake_html = """<!DOCTYPE html>
<html><body>
<header><nav>SE Chrome</nav></header>
<main>
  <style>body > header { display: none; }</style>
  <nav id="toc"><ol><li><a href="#chapter-1">I</a></li></ol></nav>
  <section id="chapter-1"><h2>I</h2><p>Book content here.</p></section>
</main>
</body></html>"""

        import httpx
        mock_response = MagicMock()
        mock_response.text = fake_html
        mock_response.raise_for_status = MagicMock()

        mock_client = AsyncMock()
        mock_client.__aenter__ = AsyncMock(return_value=mock_client)
        mock_client.__aexit__ = AsyncMock(return_value=False)
        mock_client.get = AsyncMock(return_value=mock_response)
        monkeypatch.setattr(httpx, "AsyncClient", lambda **kwargs: mock_client)

        import asyncio
        result = asyncio.run(proxy_mod.get_reader_content(slug))

        assert "html" in result
        assert "toc" in result
        # SE chrome style tag should be stripped
        assert "<style>" not in result["html"]
        # TOC should be extracted
        assert len(result["toc"]) == 1
        assert result["toc"][0]["href"] == "#chapter-1"
        # Cache files should exist
        cache_dir = tmp_path / "book-cache"
        filename_base = slug.lstrip("/").replace("/", "_")
        assert (cache_dir / (filename_base + ".html")).exists()
        assert (cache_dir / (filename_base + ".toc.json")).exists()


# ---------------------------------------------------------------------------
# Task 1c: Reader route
# ---------------------------------------------------------------------------


class TestReaderRoute:
    """Tests for GET /read/{slug:path} route."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)

        # Patch get_reader_content at the route binding point
        import routes.reader as reader_route_mod

        async def fake_get_reader_content(slug: str) -> dict:
            return {
                "html": "<main><p>Mocked book content</p></main>",
                "toc": [{"href": "#chapter-1", "text": "I"}],
            }

        monkeypatch.setattr(reader_route_mod, "get_reader_content", fake_get_reader_content)

        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    def test_reader_returns_200_for_known_slug(self, client):
        resp = client.get("/read/ebooks/jane-austen/pride-and-prejudice")
        assert resp.status_code == 200

    def test_reader_returns_404_for_unknown_slug(self, client):
        resp = client.get("/read/ebooks/nobody/nonexistent")
        assert resp.status_code == 404

    def test_reader_response_contains_book_html(self, client):
        resp = client.get("/read/ebooks/jane-austen/pride-and-prejudice")
        assert "Mocked book content" in resp.text

    def test_reader_response_contains_book_title(self, client):
        resp = client.get("/read/ebooks/jane-austen/pride-and-prejudice")
        assert "Pride and Prejudice" in resp.text


# ---------------------------------------------------------------------------
# Task 2a: Detail page — active Read CTA
# ---------------------------------------------------------------------------


class TestDetailCTA:
    """Tests for the active Read CTA on the book detail page (D-16)."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    def test_detail_no_longer_shows_coming_soon(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert "Coming soon" not in resp.text

    def test_detail_has_active_read_link(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert 'href="/read/ebooks/jane-austen/pride-and-prejudice"' in resp.text

    def test_detail_read_link_is_not_disabled(self, client):
        resp = client.get("/books/ebooks/jane-austen/pride-and-prejudice")
        # Active link must not have aria-disabled
        assert 'aria-disabled="true"' not in resp.text


# ---------------------------------------------------------------------------
# Task 2b: Reader template structure
# ---------------------------------------------------------------------------


class TestReaderTemplate:
    """Tests for reader.html template structure and CSS classes."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)

        import routes.reader as reader_route_mod

        async def fake_get_reader_content(slug: str) -> dict:
            return {
                "html": "<main><p>Book content paragraph</p></main>",
                "toc": [],
            }

        monkeypatch.setattr(reader_route_mod, "get_reader_content", fake_get_reader_content)

        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    def test_reader_has_reader_content_class(self, client):
        resp = client.get("/read/ebooks/jane-austen/pride-and-prejudice")
        assert 'class="reader-content"' in resp.text

    def test_reader_has_back_link_to_detail(self, client):
        resp = client.get("/read/ebooks/jane-austen/pride-and-prejudice")
        assert 'href="/books/ebooks/jane-austen/pride-and-prejudice"' in resp.text

    def test_reader_has_book_title_in_chrome_bar(self, client):
        resp = client.get("/read/ebooks/jane-austen/pride-and-prejudice")
        assert "Pride and Prejudice" in resp.text

    def test_reader_error_state_renders_message(self, tmp_path, monkeypatch):
        """When proxy raises ValueError, reader renders error message."""
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)

        import routes.reader as reader_route_mod

        async def fake_get_reader_content_error(slug: str) -> dict:
            raise ValueError("No <main> found")

        monkeypatch.setattr(
            reader_route_mod, "get_reader_content", fake_get_reader_content_error
        )

        with TestClient(app, raise_server_exceptions=True) as c:
            resp = c.get("/read/ebooks/jane-austen/pride-and-prejudice")
            assert resp.status_code == 200
            assert "Couldn't load this book" in resp.text


# ---------------------------------------------------------------------------
# Plan 02-02 Task 1: Progress endpoints (POST /books/{slug}/progress)
# ---------------------------------------------------------------------------


class TestProgressEndpoints:
    """Tests for POST /books/{slug}/progress endpoint (D-08)."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    def test_progress_returns_204(self, client):
        """POST /books/{slug}/progress with valid data returns 204."""
        resp = client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/progress",
            data={"progress_pct": "0.45", "anchor_id": "chapter-5"},
        )
        assert resp.status_code == 204

    def test_progress_upserts_reading_history(self, client, tmp_path):
        """POST /books/{slug}/progress creates a reading_history row."""
        from sqlite_utils import Database
        client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/progress",
            data={"progress_pct": "0.45", "anchor_id": "chapter-5"},
        )
        db = Database(tmp_path / "pubebook.db")
        row = db["reading_history"].get("/ebooks/jane-austen/pride-and-prejudice")
        assert abs(row["progress_pct"] - 0.45) < 0.0001
        assert row["anchor_id"] == "chapter-5"

    def test_progress_clamps_over_100_pct(self, client, tmp_path):
        """POST /books/{slug}/progress with progress_pct=1.5 clamps to 1.0."""
        from sqlite_utils import Database
        client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/progress",
            data={"progress_pct": "1.5"},
        )
        db = Database(tmp_path / "pubebook.db")
        row = db["reading_history"].get("/ebooks/jane-austen/pride-and-prejudice")
        assert row["progress_pct"] == 1.0

    def test_progress_returns_404_for_unknown_slug(self, client):
        """POST /books/{slug}/progress returns 404 for a non-existent book."""
        resp = client.post(
            "/books/ebooks/nobody/nonexistent/progress",
            data={"progress_pct": "0.5"},
        )
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Plan 02-02 Task 1: Complete endpoint (POST /books/{slug}/complete)
# ---------------------------------------------------------------------------


class TestCompleteEndpoint:
    """Tests for POST /books/{slug}/complete endpoint (D-09)."""

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    def test_complete_returns_204(self, client):
        """POST /books/{slug}/complete returns 204."""
        resp = client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/complete"
        )
        assert resp.status_code == 204

    def test_complete_sets_completed_flag(self, client, tmp_path):
        """POST /books/{slug}/complete sets reading_history.completed=1."""
        from sqlite_utils import Database
        client.post(
            "/books/ebooks/jane-austen/pride-and-prejudice/complete"
        )
        db = Database(tmp_path / "pubebook.db")
        row = db["reading_history"].get("/ebooks/jane-austen/pride-and-prejudice")
        assert row["completed"] == 1

    def test_complete_returns_404_for_unknown_slug(self, client):
        """POST /books/{slug}/complete returns 404 for a non-existent book."""
        resp = client.post("/books/ebooks/nobody/nonexistent/complete")
        assert resp.status_code == 404


# ---------------------------------------------------------------------------
# Plan 02-02 Task 1: Detail CTA conditional states
# ---------------------------------------------------------------------------


class TestDetailCTAConditional:
    """Tests for the three-state Read CTA on book detail page (D-16)."""

    @pytest.fixture()
    def client_no_history(self, tmp_path, monkeypatch):
        """Client with no reading_history row — unstarted state."""
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    @pytest.fixture()
    def client_in_progress(self, tmp_path, monkeypatch):
        """Client with in-progress reading_history row (progress_pct=0.5, completed=0)."""
        from fastapi.testclient import TestClient
        from sqlite_utils import Database

        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))
        import importlib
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
            anchor_id="chapter-5",
            completed=0,
        )
        db.close()

        import main as main_mod
        importlib.reload(main_mod)
        with TestClient(main_mod.app, raise_server_exceptions=True) as c:
            yield c

    @pytest.fixture()
    def client_completed(self, tmp_path, monkeypatch):
        """Client with completed reading_history row (completed=1)."""
        from fastapi.testclient import TestClient
        from sqlite_utils import Database

        monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))
        import importlib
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
            anchor_id=None,
            completed=1,
        )
        db.close()

        import main as main_mod
        importlib.reload(main_mod)
        with TestClient(main_mod.app, raise_server_exceptions=True) as c:
            yield c

    def test_cta_shows_read_when_unstarted(self, client_no_history):
        """Detail page shows 'Read' CTA when no reading_history row exists."""
        resp = client_no_history.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert resp.status_code == 200
        assert ">Read<" in resp.text

    def test_cta_shows_continue_reading_when_in_progress(self, client_in_progress):
        """Detail page shows 'Continue reading' CTA when progress > 0 and not completed."""
        resp = client_in_progress.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert resp.status_code == 200
        assert "Continue reading" in resp.text

    def test_cta_continue_reading_has_anchor_fragment(self, client_in_progress):
        """'Continue reading' link includes the saved anchor fragment."""
        resp = client_in_progress.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert "#chapter-5" in resp.text

    def test_cta_shows_read_again_when_completed(self, client_completed):
        """Detail page shows 'Read again' CTA when reading_history.completed=1."""
        resp = client_completed.get("/books/ebooks/jane-austen/pride-and-prejudice")
        assert resp.status_code == 200
        assert "Read again" in resp.text


# ---------------------------------------------------------------------------
# Plan 02-05 Task 1: POST /reader/settings endpoint
# ---------------------------------------------------------------------------


class TestReaderSettings:
    """Tests for POST /reader/settings endpoint (D-05, D-06).

    T-02-15: key validated against allowlist — 400 on unknown key.
    T-02-16: value validated against per-key allowset — 400 on invalid value.
    Valid request returns 204 and persists to settings table.
    """

    @pytest.fixture()
    def client(self, tmp_path, monkeypatch):
        from fastapi.testclient import TestClient

        app = _make_client(tmp_path, monkeypatch)
        with TestClient(app, raise_server_exceptions=True) as c:
            yield c

    def test_settings_valid(self, client):
        """POST /reader/settings with valid key/value returns 204."""
        resp = client.post(
            "/reader/settings",
            data={"key": "reader.font_size", "value": "large"},
        )
        assert resp.status_code == 204

    def test_settings_valid_persists(self, client, tmp_path):
        """POST /reader/settings persists value to settings table."""
        from sqlite_utils import Database

        client.post(
            "/reader/settings",
            data={"key": "reader.font_size", "value": "large"},
        )
        db = Database(tmp_path / "pubebook.db")
        row = db["settings"].get("reader.font_size")
        assert row["value"] == "large"

    def test_settings_invalid_key(self, client):
        """POST /reader/settings with unknown key returns 400 (T-02-15)."""
        resp = client.post(
            "/reader/settings",
            data={"key": "reader.unknown", "value": "large"},
        )
        assert resp.status_code == 400

    def test_settings_invalid_value(self, client):
        """POST /reader/settings with out-of-allowlist value returns 400 (T-02-16)."""
        resp = client.post(
            "/reader/settings",
            data={"key": "reader.font_size", "value": "huge"},
        )
        assert resp.status_code == 400

    def test_settings_all_valid_keys(self, client):
        """POST /reader/settings accepts all 5 allowlisted keys."""
        cases = [
            ("reader.dark_mode", "true"),
            ("reader.font_family", "sans"),
            ("reader.font_size", "small"),
            ("reader.column_width", "wide"),
            ("reader.line_height", "spacious"),
        ]
        for key, value in cases:
            resp = client.post("/reader/settings", data={"key": key, "value": value})
            assert resp.status_code == 204, f"Expected 204 for key={key} value={value}"
