"""
Standard Ebooks full catalog sync worker.

run_catalog_sync(queue, db, max_books=None, staleness_threshold=None)
    Async function callable from both the FastAPI background task (Plan 02
    routes/sync.py) and the CLI entrypoint below.

    Freshness logic:
      staleness_threshold=None (default, D-07 resume after interruption):
        Skip any book whose fetched_at is already non-null.  Only missing/
        never-fetched books are scraped.
      staleness_threshold=timedelta (D-09 periodic auto-sync):
        Re-fetch any book whose fetched_at is older than now - threshold.
        Skip books fetched more recently.  Always fetch books that have no
        fetched_at at all.

CLI usage:
    python -m scraper.sync            # full resume sync (staleness_threshold=None)
    python -m scraper.sync --max 20   # bounded run for data-quality validation
"""
import asyncio
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
from bs4 import BeautifulSoup

from scraper.catalog import SE_BASE, HEADERS, parse_listing_page
from scraper.detail import parse_detail_page

# ── Pagination ────────────────────────────────────────────────────────────────

# Fallback page count when dynamic discovery fails.  31 pages × 48 books ≈
# 1,488 as of 2026-05-26.  This constant must NOT be the sole source used in
# production — see get_total_pages().
_FALLBACK_PAGES = 31


async def get_total_pages(client: httpx.AsyncClient) -> int:
    """Fetch the first listing page and derive the total page count from markup.

    Scans all anchor hrefs on the page for ?page=N links and returns the
    maximum found.  Falls back to _FALLBACK_PAGES if no page-link hrefs exist.

    Dynamic discovery (not hardcoded 31) per RESEARCH lines 506–512 and plan
    acceptance criteria.
    """
    url = f"{SE_BASE}/ebooks?sort=popularity&per-page=48&page=1"
    resp = await client.get(url, headers=HEADERS)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "lxml")

    page_nums = [
        int(m.group(1))
        for a in soup.find_all("a", href=True)
        for m in [re.search(r"[?&]page=(\d+)", a["href"])]
        if m
    ]
    return max(page_nums) if page_nums else _FALLBACK_PAGES


# ── Cover caching ────────────────────────────────────────────────────────────

_COVERS_DIR = Path("static/covers")


async def cache_cover_image(
    client: httpx.AsyncClient, cover_url: str | None, slug: str
) -> str | None:
    """Fetch cover from SE and write to static/covers/. Returns local path.

    Falls back to the original URL on any network/IO error so sync never
    aborts over a missing thumbnail.
    """
    if not cover_url:
        return None
    _COVERS_DIR.mkdir(parents=True, exist_ok=True)
    filename = slug.lstrip("/").replace("/", "_") + ".jpg"
    local_path = _COVERS_DIR / filename
    if local_path.exists():
        return f"/static/covers/{filename}"
    try:
        resp = await client.get(cover_url, timeout=10.0)
        resp.raise_for_status()
        local_path.write_bytes(resp.content)
        return f"/static/covers/{filename}"
    except Exception:
        return cover_url


# ── Main sync worker ──────────────────────────────────────────────────────────


async def run_catalog_sync(
    queue: asyncio.Queue,
    db,
    *,
    max_books: int | None = None,
    staleness_threshold: timedelta | None = None,
) -> None:
    """Paginate the SE catalog and upsert each book into the SQLite DB.

    Args:
        queue: asyncio.Queue used to stream progress messages.  Caller drains
            this queue and sends each message to the browser (SSE) or stdout
            (CLI).  A ``None`` sentinel is put when sync finishes.
        db: sqlite-utils Database handle (from app.state.db or CLI get_db()).
        max_books: If given, stop after syncing this many books.  Used by the
            mid-sync checkpoint to validate data quality on ~20 books before
            the full ~25-minute run.
        staleness_threshold: Controls freshness logic:
            - None  → D-07 resume: skip books with non-null fetched_at.
            - timedelta → D-09 auto-sync: re-fetch books older than the cutoff.
    """
    now = datetime.now(timezone.utc)
    cutoff_dt = now - staleness_threshold if staleness_threshold is not None else None

    async with httpx.AsyncClient(headers=HEADERS, timeout=30.0) as client:
        total_pages = await get_total_pages(client)
        # total_books is a running estimate; refined once we know actual counts.
        total_synced = 0
        book_number = 0  # 1-based position across all pages

        # Count total books we INTEND to fetch for the progress denominator.
        # We don't know this ahead of time without scanning all pages first.
        # Use an estimate: total_pages * 48 (the per-page we request).
        total_estimate = total_pages * 48

        for page_num in range(1, total_pages + 1):
            page_url = (
                f"{SE_BASE}/ebooks?sort=popularity&per-page=48&page={page_num}"
            )
            resp = await client.get(page_url, headers=HEADERS)
            resp.raise_for_status()
            stubs = parse_listing_page(resp.text)

            for stub in stubs:
                book_number += 1
                slug = stub["slug"]
                title = stub.get("title") or slug

                # ── Freshness check ──────────────────────────────────────────
                skip = False
                existing_rows = list(
                    db["books"].rows_where("slug = ?", [slug])
                )
                if existing_rows:
                    fetched_at_str = existing_rows[0].get("fetched_at")
                    if staleness_threshold is None:
                        # D-07 resume: skip any book already fetched.
                        if fetched_at_str:
                            skip = True
                    else:
                        # D-09 auto-sync: skip only if fetched recently.
                        if fetched_at_str:
                            try:
                                fetched_dt = datetime.fromisoformat(
                                    fetched_at_str
                                )
                                # Make offset-aware if naive.
                                if fetched_dt.tzinfo is None:
                                    fetched_dt = fetched_dt.replace(
                                        tzinfo=timezone.utc
                                    )
                                if fetched_dt > cutoff_dt:
                                    skip = True
                            except ValueError:
                                pass  # Malformed fetched_at — re-fetch.

                if skip:
                    continue

                # ── Fetch detail page ────────────────────────────────────────
                detail_url = f"{SE_BASE}{slug}"
                detail_resp = await client.get(detail_url, headers=HEADERS)
                detail_resp.raise_for_status()

                detail = parse_detail_page(detail_resp.text, slug)

                book_row = {
                    "slug": slug,
                    "title": title,
                    "author": stub.get("author"),
                    "cover_url": await cache_cover_image(client, stub.get("cover_url"), slug),
                    "description": detail.get("description"),
                    "long_description": detail.get("long_description"),
                    "word_count": detail.get("word_count"),
                    "reading_ease": detail.get("reading_ease"),
                    "language": detail.get("language"),
                    "pub_date": detail.get("pub_date"),
                    "fetched_at": now.isoformat(),
                }
                db["books"].upsert(book_row, pk="slug")

                subjects = detail.get("subjects", [])
                if subjects:
                    db["subjects"].upsert_all(
                        [{"book_slug": slug, "subject": s} for s in subjects],
                        pk=("book_slug", "subject"),
                    )

                total_synced += 1
                await queue.put(
                    f"Syncing: {title} ({total_synced}/{total_estimate})"
                )
                # Polite rate limit — NEVER time.sleep (RESEARCH Pitfall 2).
                await asyncio.sleep(1.0)

                if max_books is not None and total_synced >= max_books:
                    await queue.put(None)
                    return

    await queue.put(None)


# ── CLI entrypoint ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(
        description="Sync the Standard Ebooks catalog into the local SQLite DB."
    )
    parser.add_argument(
        "--max",
        type=int,
        default=None,
        metavar="N",
        help="Stop after syncing N books (useful for data-quality validation).",
    )
    args = parser.parse_args()

    async def _cli_run() -> None:
        # Import here so the module can be imported in tests without triggering
        # the lifespan / DB setup.
        import sqlite_utils
        from config import DATA_DIR, DB_PATH

        DATA_DIR.mkdir(exist_ok=True)
        db = sqlite_utils.Database(DB_PATH)
        db.enable_wal()

        from db.schema import init_schema

        init_schema(db)

        q: asyncio.Queue = asyncio.Queue()

        async def drain():
            while True:
                msg = await q.get()
                if msg is None:
                    print("[sync] Sync complete.")
                    break
                ts = datetime.now().strftime("%H:%M:%S")
                print(f"[{ts}] {msg}")
                sys.stdout.flush()

        await asyncio.gather(
            run_catalog_sync(q, db, max_books=args.max),
            drain(),
        )

    asyncio.run(_cli_run())
