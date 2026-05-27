"""
Standard Ebooks HTML proxy — fetch, strip chrome, cache locally.

get_reader_content(slug) — return {'html': ..., 'toc': [...]} for a book.

On first access: fetches SE single-page XHTML, strips site chrome (<style> block
and <body><header> nav), caches stripped <main> HTML + TOC JSON to
data/book-cache/.  Subsequent calls return from cache without network I/O.

Security:
  - SSRF: SE_BASE is a hardcoded constant; slug comes from DB lookup (caller
    validates existence before calling); URL is {SE_BASE}{slug}/text/single-page.
  - Path traversal: slug.lstrip("/").replace("/", "_") prevents directory
    traversal in the cache filename; DB lookup gates non-existent slugs.
  - XSS: the returned HTML is public-domain text from a trusted static source
    (Standard Ebooks); no user-generated content in <main>. Caller marks
    {{ book_html | safe }} with a trusted-source comment.

See RESEARCH.md Pattern 1, Code Examples, and SEH-01..SEH-07 for full context.
"""
import json
import warnings
from pathlib import Path

import httpx
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

# SE pages are XHTML; suppress the lxml false-positive warning.
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

SE_BASE = "https://standardebooks.org"
HEADERS = {
    "User-Agent": (
        "pubEbook/1.0 (personal local tool; contact: athj.work@gmail.com)"
    )
}
CACHE_DIR = Path("data/book-cache")

# Frontmatter/backmatter section IDs to exclude from the reader TOC panel.
# These are not useful for navigation — skip titlepage, legal notices, colophon.
FRONTMATTER_IDS = {"titlepage", "imprint", "halftitlepage", "colophon", "uncopyright"}


async def get_reader_content(slug: str) -> dict:
    """Return dict with 'html' (stripped <main> HTML) and 'toc' (list of dicts).

    slug: full path slug with leading /, e.g. "/ebooks/jane-austen/pride-and-prejudice"

    On cache hit: returns immediately without any network call.
    On cache miss: fetches SE single-page HTML, strips chrome, caches result.

    Returns:
        {"html": "<main>...</main>", "toc": [{"href": "#chapter-1", "text": "I"}, ...]}

    Raises:
        ValueError:       if no <main> element found in SE HTML (unusual book)
        httpx.HTTPError:  if the SE fetch fails
    """
    cache_path = CACHE_DIR / (slug.lstrip("/").replace("/", "_") + ".html")
    toc_cache_path = cache_path.with_suffix(".toc.json")

    if cache_path.exists() and toc_cache_path.exists():
        return {
            "html": cache_path.read_text("utf-8"),
            "toc": json.loads(toc_cache_path.read_text("utf-8")),
        }

    return await _fetch_and_cache(slug, cache_path, toc_cache_path)


async def _fetch_and_cache(slug: str, cache_path: Path, toc_cache_path: Path) -> dict:
    """Fetch SE single-page HTML, strip chrome, cache stripped content + TOC."""
    url = f"{SE_BASE}{slug}/text/single-page"
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=60) as c:
        resp = await c.get(url)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")

    # Extract the book content element — only <main> is book content.
    # <body> > <header> is SE site chrome (nav with logo + "Back to ebook" link).
    main = soup.find("main")
    if not main:
        raise ValueError(f"No <main> element found in SE HTML for {slug}")

    # Strip the inline <style> block entirely.
    # The block is CDATA-wrapped (SEH-07) and contains SE chrome CSS rules
    # including url(/images/logo-*.svg) references — strip via .decompose()
    # to avoid CDATA parsing issues (RESEARCH Pitfall 3).
    # NOTE: strip from the whole soup, not just main, to ensure removal
    # even if style tags were outside main.
    for style_tag in soup.find_all("style"):
        style_tag.decompose()

    # DO NOT strip <footer> elements inside <main> — those are book content
    # (letter signatures, valedictions, etc.) per SEH-04, RESEARCH Pitfall 8.

    # Build TOC from <nav id="toc"> — already structured in SE HTML (SEH-03).
    # Do this BEFORE serialising main (nav is inside main).
    toc = _extract_toc(soup)

    html = str(main)

    # Ensure cache directory exists before writing (RESEARCH Pitfall 6).
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(html, "utf-8")
    toc_cache_path.write_text(json.dumps(toc), "utf-8")

    return {"html": html, "toc": toc}


def _extract_toc(soup: BeautifulSoup) -> list[dict]:
    """Extract TOC entries from <nav id="toc">, filtering frontmatter/backmatter.

    Returns list of {"href": "#chapter-1", "text": "Chapter I"} dicts.
    Returns [] if no <nav id="toc"> found (some short books may not have one).

    Filters out FRONTMATTER_IDS (titlepage, imprint, etc.) — not useful for
    chapter navigation in the reader panel.
    """
    nav = soup.find("nav", id="toc")
    if not nav:
        return []
    return [
        {"href": a["href"], "text": a.get_text(strip=True)}
        for a in nav.find_all("a", href=True)
        if a["href"].lstrip("#") not in FRONTMATTER_IDS
        and a["href"].startswith("#")
        and a.get_text(strip=True)
    ]
