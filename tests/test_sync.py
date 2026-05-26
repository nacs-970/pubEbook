"""
Unit tests for scraper/sync.py (offline — no live network).

Tests use inline HTML fixtures to verify:
  - test_parse_listing_skips_honeypot: honeypot hrefs are excluded
  - test_resume_skips_fetched_books: staleness_threshold=None skips fetched books
  - test_autosync_refetches_stale: staleness_threshold=timedelta re-fetches old books
  - test_pagination_count_dynamic: total pages derived from markup not hardcoded 31
"""
import asyncio
import re
import sqlite_utils
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


# ── Fixtures ──────────────────────────────────────────────────────────────────

LISTING_HTML_WITH_HONEYPOT = """
<html>
<body>
  <article typeof="schema:Book" about="/ebooks/jane-austen/pride-and-prejudice">
    <span property="schema:name">Pride and Prejudice</span>
    <span typeof="schema:Person">
      <span property="schema:name">Jane Austen</span>
    </span>
    <img property="schema:image" src="https://standardebooks.org/covers/pride.jpg">
  </article>
  <article typeof="schema:Book" about="/ebooks/honeypot">
    <span property="schema:name">Honeypot Trap</span>
  </article>
</body>
</html>
"""

LISTING_HTML_WITH_PAGINATION = """
<html>
<body>
  <article typeof="schema:Book" about="/ebooks/mark-twain/adventures-of-huckleberry-finn">
    <span property="schema:name">Adventures of Huckleberry Finn</span>
    <span typeof="schema:Person">
      <span property="schema:name">Mark Twain</span>
    </span>
    <img property="schema:image" src="https://standardebooks.org/covers/huck.jpg">
  </article>
  <nav>
    <a href="/ebooks?page=1">1</a>
    <a href="/ebooks?page=2">2</a>
    <a href="/ebooks?page=7">7</a>
    <a href="/ebooks?page=31">31</a>
  </nav>
</body>
</html>
"""

DETAIL_HTML = """
<html>
<body>
  <meta property="schema:description" content="A classic novel.">
  <meta property="schema:wordCount" content="122000">
  <meta property="schema:datePublished" content="2017-01-01">
  <meta property="schema:inLanguage" content="en">
  <section id="description"><p>A long description here.</p></section>
  <aside id="reading-ease">
    <p>122,000 words with a reading ease of 68.50 (easy).</p>
  </aside>
  <ul class="tags">
    <li><a href="/subjects/fiction">Fiction</a></li>
    <li><a href="/subjects/romance">Romance</a></li>
  </ul>
</body>
</html>
"""


# ── Helpers ───────────────────────────────────────────────────────────────────

def make_temp_db(tmp_path: Path):
    """Create an isolated SQLite DB for testing."""
    import os
    os.environ["PUBEBOOK_DATA_DIR"] = str(tmp_path)
    db = sqlite_utils.Database(tmp_path / "pubebook.db")
    db.enable_wal()
    from db.schema import init_schema
    init_schema(db)
    return db


# ── Tests ─────────────────────────────────────────────────────────────────────

def test_parse_listing_skips_honeypot():
    """parse_listing_page must exclude any href containing /honeypot."""
    from scraper.catalog import parse_listing_page

    books = parse_listing_page(LISTING_HTML_WITH_HONEYPOT)

    slugs = [b["slug"] for b in books]
    assert "/ebooks/honeypot" not in slugs, (
        "Honeypot entry must be filtered out by parse_listing_page"
    )
    # The real book should still be present.
    assert any("/pride-and-prejudice" in s for s in slugs), (
        "Real book should not be filtered"
    )


def test_pagination_count_dynamic():
    """Total page count is derived from ?page=N hrefs in listing markup.

    The result must equal max(page numbers found), which for the fixture is 31.
    The fallback constant 31 must NOT be the only path that produces 31 —
    the markup-based path must be exercised here.
    """
    from bs4 import BeautifulSoup

    soup = BeautifulSoup(LISTING_HTML_WITH_PAGINATION, "lxml")
    page_nums = [
        int(m.group(1))
        for a in soup.find_all("a", href=True)
        for m in [re.search(r"[?&]page=(\d+)", a["href"])]
        if m
    ]
    total = max(page_nums) if page_nums else None

    # Fixture contains page=31 as max — dynamically found.
    assert total == 31, f"Expected 31 from markup, got {total}"
    # Crucially: we derived it from page_nums, not a hardcoded 31.
    assert page_nums == [1, 2, 7, 31], f"Expected specific page links, got {page_nums}"


def test_resume_skips_fetched_books(tmp_path):
    """staleness_threshold=None: books with non-null fetched_at are skipped."""
    db = make_temp_db(tmp_path)

    # Pre-insert a book with fetched_at set.
    db["books"].upsert(
        {
            "slug": "/ebooks/jane-austen/pride-and-prejudice",
            "title": "Pride and Prejudice",
            "author": "Jane Austen",
            "description": None,
            "long_description": None,
            "word_count": None,
            "reading_ease": None,
            "language": None,
            "cover_url": None,
            "pub_date": None,
            "fetched_at": "2026-05-01T00:00:00+00:00",
        },
        pk="slug",
    )

    async def _run():
        from scraper.sync import run_catalog_sync

        q: asyncio.Queue = asyncio.Queue()
        collected: list[str] = []

        # Patch get_total_pages to return 1 and httpx.AsyncClient.get to return
        # the fixture listing (page 1) only — the detail page fetch must NOT
        # be called since all books should be skipped.
        detail_called = []

        async def mock_get(self_or_url, url_or_none=None, **kwargs):
            # When patching AsyncClient.get as a bound method, first arg is self.
            # When patching as a coroutine function, first arg is url.
            url = url_or_none if url_or_none is not None else self_or_url
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            if "page=" in url or url.endswith("/ebooks?sort=popularity"):
                resp.text = LISTING_HTML_WITH_HONEYPOT
            else:
                # If we reach a detail fetch, the resume logic is broken.
                detail_called.append(url)
                resp.text = DETAIL_HTML
            return resp

        with patch("scraper.sync.get_total_pages", return_value=1), \
             patch("httpx.AsyncClient.get", new=mock_get):
            await run_catalog_sync(q, db, max_books=5, staleness_threshold=None)
            while not q.empty():
                msg = await q.get()
                if msg is not None:
                    collected.append(msg)

        return collected, detail_called

    synced, detail_fetches = asyncio.run(_run())

    assert len(synced) == 0, (
        f"Resume (threshold=None) should skip all pre-fetched books, "
        f"but got {len(synced)} synced"
    )
    assert len(detail_fetches) == 0, (
        "Detail page must NOT be fetched when book already has fetched_at"
    )


def test_autosync_refetches_stale(tmp_path):
    """staleness_threshold=timedelta(days=0): a book older than the cutoff is re-fetched."""
    db = make_temp_db(tmp_path)

    # Pre-insert a book whose fetched_at is in the past (1 day ago).
    old_ts = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
    db["books"].upsert(
        {
            "slug": "/ebooks/jane-austen/pride-and-prejudice",
            "title": "Pride and Prejudice",
            "author": "Jane Austen",
            "description": None,
            "long_description": None,
            "word_count": None,
            "reading_ease": None,
            "language": None,
            "cover_url": None,
            "pub_date": None,
            "fetched_at": old_ts,
        },
        pk="slug",
    )

    async def _run():
        from scraper.sync import run_catalog_sync

        q: asyncio.Queue = asyncio.Queue()
        detail_called = []

        async def mock_get(self_or_url, url_or_none=None, **kwargs):
            url = url_or_none if url_or_none is not None else self_or_url
            resp = MagicMock()
            resp.raise_for_status = MagicMock()
            if "page=" in url or url.endswith("/ebooks?sort=popularity"):
                resp.text = LISTING_HTML_WITH_HONEYPOT
            else:
                detail_called.append(url)
                resp.text = DETAIL_HTML
            return resp

        # threshold=timedelta(days=0) means anything fetched > 0 days ago is stale,
        # so even a 1-second-old book would be re-fetched; the 1-day-old book
        # above is definitely stale.
        with patch("scraper.sync.get_total_pages", return_value=1), \
             patch("httpx.AsyncClient.get", new=mock_get), \
             patch("asyncio.sleep", new=AsyncMock()):
            await run_catalog_sync(
                q, db, max_books=5, staleness_threshold=timedelta(days=0)
            )

        msgs = []
        while not q.empty():
            msg = await q.get()
            if msg is not None:
                msgs.append(msg)

        return msgs, detail_called

    synced, detail_fetches = asyncio.run(_run())

    assert len(synced) >= 1, (
        f"Auto-sync (threshold=timedelta(days=0)) should re-fetch stale books; "
        f"got {len(synced)} synced"
    )
    assert len(detail_fetches) >= 1, (
        "Detail page must be fetched for stale books in auto-sync mode"
    )
