"""
Standard Ebooks catalog scraper.

parse_listing_page(html) — extract book stubs from an SE listings page.
seed_one_book(client, db) — fetch first listing page, scrape first non-honeypot
    book's detail page, upsert book + subjects into DB.  Proves the full
    scrape→DB pipeline for the walking skeleton.  Full sync loop is Plan 02.
"""
import asyncio
import warnings
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

# SE pages are served as HTML5; lxml's HTML parser handles them correctly.
# Suppress the false-positive XMLParsedAsHTMLWarning.
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

from scraper.detail import parse_detail_page

SE_BASE = "https://standardebooks.org"
HEADERS = {
    "User-Agent": (
        "pubEbook/1.0 (personal local tool; contact: athj.work@gmail.com)"
    )
}


def parse_listing_page(html: str) -> list[dict]:
    """Extract per-book stubs from an SE listing page.

    Skips any href containing /honeypot (RESEARCH Pitfall 1 — IP ban for
    following them).

    Returns a list of dicts with keys: slug, title, author, cover_url.
    """
    soup = BeautifulSoup(html, "lxml")
    books: list[dict] = []

    for book_el in soup.find_all(attrs={"typeof": "schema:Book"}):
        href = book_el.get("about")
        # CRITICAL: skip honeypot links — following them bans the requester IP.
        if not href or "/honeypot" in href:
            continue

        slug = href

        title_tag = book_el.find(attrs={"property": "schema:name"})
        title = title_tag.get_text(strip=True) if title_tag else None

        author_el = book_el.find(attrs={"typeof": "schema:Person"})
        author = None
        if author_el:
            name_tag = author_el.find(attrs={"property": "schema:name"})
            author = name_tag.get_text(strip=True) if name_tag else None

        cover_img = book_el.find("img", attrs={"property": "schema:image"})
        src = cover_img.get("src") if cover_img else None
        cover_url = f"{SE_BASE}{src}" if src and src.startswith("/") else src

        books.append(
            {"slug": slug, "title": title, "author": author, "cover_url": cover_url}
        )

    return books


async def seed_one_book(client: httpx.AsyncClient, db) -> dict | None:
    """Fetch the first listing page, take the first real book, scrape its detail
    page, and upsert book + subjects into the DB.

    Returns the upserted book dict, or None if no book was found.

    Rate-limit: 1 s pause between the two HTTP requests (RESEARCH Pitfall 2).
    """
    listing_url = f"{SE_BASE}/ebooks?sort=popularity&per-page=48&page=1"
    resp = await client.get(listing_url, headers=HEADERS)
    resp.raise_for_status()

    stubs = parse_listing_page(resp.text)
    if not stubs:
        return None

    stub = stubs[0]
    slug = stub["slug"]  # e.g. "/ebooks/p-g-wodehouse/something-fresh"

    # Polite delay between requests (async — does not block event loop).
    await asyncio.sleep(1.0)

    detail_url = f"{SE_BASE}{slug}"
    detail_resp = await client.get(detail_url, headers=HEADERS)
    detail_resp.raise_for_status()

    detail = parse_detail_page(detail_resp.text, slug)

    # Merge stub + detail metadata.
    book_row = {
        "slug": slug,
        "title": stub.get("title"),
        "author": stub.get("author"),
        "cover_url": stub.get("cover_url"),
        "description": detail.get("description"),
        "long_description": detail.get("long_description"),
        "word_count": detail.get("word_count"),
        "reading_ease": detail.get("reading_ease"),
        "language": detail.get("language"),
        "pub_date": detail.get("pub_date"),
        "fetched_at": datetime.now(timezone.utc).isoformat(),
    }

    db["books"].upsert(book_row, pk="slug")

    # Upsert subjects.
    for subject in detail.get("subjects", []):
        db["subjects"].upsert(
            {"book_slug": slug, "subject": subject},
            pk=("book_slug", "subject"),
        )

    return book_row
