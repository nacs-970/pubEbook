"""
Reader route — GET /read/{slug:path} and POST /reader/settings.

Serves the reader shell for a Standard Ebooks single-page HTML book.
On first access: proxy fetches SE HTML, strips site chrome, caches locally.
On subsequent accesses: serves from local cache (data/book-cache/).

Security:
  - Path traversal (T-02-01): slug is validated via db["books"].get() before
    the proxy is called. Non-existent slugs return 404 before any filesystem
    path is constructed.
  - SSRF (T-02-03): SE_BASE is hardcoded in proxy.py; no user-supplied URL
    component. The slug parameter comes from DB lookup.
  - XSS (T-02-02): book_html is injected via | safe filter. SE is a trusted
    static source (public domain books, no user-generated content, no scripts
    in <main> — SEH-05 verified). Documented as trusted-source in template.
  - Settings tampering (T-02-15, T-02-16): key validated against allowlist;
    value validated against per-key allowset. 400 on any unknown key/value.
"""
import httpx
from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates
from sqlite_utils.db import NotFoundError

from db.queries import get_rating, get_reading_history_for_book, get_setting
from reader.proxy import get_reader_content

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/read/{slug:path}", response_class=HTMLResponse)
async def reader_page(request: Request, slug: str) -> HTMLResponse:
    """Render the reader shell with SE book content.

    The slug in the URL does NOT include the leading slash that the DB uses
    as primary key (mirrors the pattern in routes/books.py).
    Prepend "/" before the DB lookup.

    On proxy error (ValueError / httpx.HTTPError): returns an error state
    template (renders "Couldn't load this book" message) rather than a 500.

    Returns 404 when the slug is not found in the books table.
    """
    db = request.app.state.db
    full_slug = f"/{slug}"

    try:
        book = dict(db["books"].get(full_slug))
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Book not found")

    # Ensure cover URL is absolute (mirrors books.py cover_url handling)
    url = book.get("cover_url")
    if url and not url.startswith("http"):
        book["cover_url"] = f"https://standardebooks.org{url}"

    # Fetch (or load from cache) SE HTML and TOC.
    # Errors here are soft — render error state rather than raising 500.
    try:
        content = await get_reader_content(full_slug)
    except (ValueError, httpx.HTTPError):
        return templates.TemplateResponse(
            request,
            "reader/reader.html",
            {"error": True, "book": book, "slug": slug},
        )

    # Load saved progress for resume behavior (D-10).
    history = get_reading_history_for_book(db, full_slug)
    resume_anchor = history.get("anchor_id") if history else None
    resume_pct = history.get("progress_pct", 0) if history else 0

    # Load reader preferences from settings table (D-06).
    prefs = {
        "dark_mode": get_setting(db, "reader.dark_mode", "false"),
        "font_family": get_setting(db, "reader.font_family", "serif"),
        "font_size": get_setting(db, "reader.font_size", "medium"),
        "column_width": get_setting(db, "reader.column_width", "medium"),
        "line_height": get_setting(db, "reader.line_height", "comfortable"),
    }

    # Load current rating (D-11).
    rating = get_rating(db, full_slug)

    return templates.TemplateResponse(
        request,
        "reader/reader.html",
        {
            "book": book,
            "slug": slug,
            "book_html": content["html"],
            "toc": content["toc"],
            "resume_anchor": resume_anchor,
            "resume_pct": resume_pct,
            "prefs": prefs,
            "rating": rating["value"] if rating else None,
        },
    )


@router.post("/reader/settings", response_class=HTMLResponse)
async def save_reader_setting(
    request: Request,
    key: str = Form(...),
    value: str = Form(...),
) -> Response:
    """Persist a single reader preference to the settings table (D-05, D-06).

    Security: key must be in allowlist; value validated per key.
    T-02-15: unknown key → 400.
    T-02-16: invalid value for key → 400.
    """
    ALLOWED_KEYS: dict[str, set[str]] = {
        "reader.dark_mode": {"true", "false"},
        "reader.font_family": {"serif", "sans"},
        "reader.font_size": {"small", "medium", "large"},
        "reader.column_width": {"narrow", "medium", "wide"},
        "reader.line_height": {"compact", "comfortable", "spacious"},
    }
    if key not in ALLOWED_KEYS:
        raise HTTPException(status_code=400, detail="Invalid settings key")
    if value not in ALLOWED_KEYS[key]:
        raise HTTPException(status_code=400, detail="Invalid settings value")

    db = request.app.state.db
    db["settings"].upsert({"key": key, "value": value}, pk="key")
    return Response(status_code=204)
