"""
Book catalog routes.

GET /books        — full catalog listing with filter/sort/pagination (Plan 03)
GET /books/{slug} — book detail hero page (Plan 04)

HTMX integration:
  - HX-Request header present → return list_partial.html (grid + pagination only)
  - HX-Request absent → return list.html (full page with chip row + sort)
  - hx-push-url="true" on all chip/sort/pagination triggers keeps the URL in sync

Security:
  - sort validated against VALID_SORT_VALUES before reaching get_books()
  - tags[] and page are FastAPI-typed; values are bound parameters in queries.py
  - slug lookup is parameterised (db["books"].get(pk)) — no SQL injection risk
"""
from typing import Annotated

from fastapi import APIRouter, Form, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response
from fastapi.templating import Jinja2Templates
from sqlite_utils.db import NotFoundError

from config import PER_PAGE, SE_SUBJECT_LABELS, SE_SUBJECTS, VALID_SORT_VALUES
from db.queries import (
    delete_rating,
    get_books,
    get_rating,
    get_reading_history_for_book,
    set_completed,
    upsert_progress,
    upsert_rating,
)

router = APIRouter()
templates = Jinja2Templates(directory="templates")

# ---------------------------------------------------------------------------
# Jinja2 globals — registered once at module load, available in all templates.
# ---------------------------------------------------------------------------


def _subject_label(slug: str) -> str:
    """Return the display label for a subject slug.

    Uses SE_SUBJECT_LABELS for special cases (e.g. "science-fiction" →
    "Science Fiction"), otherwise title-cases the slug after replacing hyphens.
    """
    return SE_SUBJECT_LABELS.get(slug, slug.replace("-", " ").title())


def _selected_toggle(subject: str, current: list[str]) -> list[str]:
    """Return a new selection list with subject toggled (added or removed).

    Used in chip hx-get URLs: clicking a selected chip removes it,
    clicking an unselected chip adds it to the AND filter.
    """
    if subject in current:
        return [s for s in current if s != subject]
    return current + [subject]


templates.env.globals["subject_label"] = _subject_label
templates.env.globals["selected_toggle"] = _selected_toggle


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------


@router.get("/books", response_class=HTMLResponse)
async def books_page(
    request: Request,
    tags: list[str] = Query(default=[], alias="tags[]"),
    sort: str = "popularity",
    page: int = 1,
    unread_only: bool = False,
    hx_request: Annotated[str | None, Header()] = None,
) -> HTMLResponse:
    """Return the full catalog listing or an HTMX grid partial.

    Query parameters:
      tags[]     — subject slug(s) to AND-filter on (multi-value)
      sort       — URL sort value; validated against VALID_SORT_VALUES
      page       — 1-based page number
      unread_only — exclude books with reading_history.completed=1

    The HX-Request header is set by HTMX on all non-navigation requests.
    When present the route returns list_partial.html (grid + pagination only),
    allowing chip/sort/page changes to swap only the grid container content.
    """
    # Gate sort against the URL allowlist (never use raw user input in ORDER BY)
    validated_sort = sort if sort in VALID_SORT_VALUES else "popularity"

    db = request.app.state.db
    books, total = get_books(
        db,
        tags=tags,
        sort=validated_sort,
        page=page,
        per_page=PER_PAGE,
        unread_only=unread_only,
    )
    for book in books:
        url = book.get("cover_url")
        if url and url.startswith("/") and not url.startswith("/static/"):
            book["cover_url"] = f"https://standardebooks.org{url}"

    context = {
        "books": books,
        "total": total,
        "page": page,
        "per_page": PER_PAGE,
        "sort": validated_sort,
        "selected_subjects": tags,
        "all_subjects": SE_SUBJECTS,
        "unread_only": unread_only,
    }

    if hx_request:
        # HTMX partial swap — return grid + pagination only (no full page chrome)
        return templates.TemplateResponse(request, "books/list_partial.html", context)
    # Full page — includes chip row, sort dropdown, and grid container
    return templates.TemplateResponse(request, "books/list.html", context)


@router.get("/books/{slug:path}", response_class=HTMLResponse)
async def book_detail(request: Request, slug: str) -> HTMLResponse:
    """Return the book detail hero page.

    The slug in the URL does NOT include the leading slash that the DB uses
    as primary key (e.g., URL is /books/ebooks/jane-austen/... → DB key is
    /ebooks/jane-austen/...).  Prepend "/" before the lookup.

    Security: db["books"].get() is parameterised — slug never reaches raw SQL.
    Returns 404 when the slug is not found (T-01-08 mitigated).
    """
    db = request.app.state.db
    try:
        book = dict(db["books"].get(f"/{slug}"))
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Book not found")

    url = book.get("cover_url")
    if url and not url.startswith("http"):
        book["cover_url"] = f"https://standardebooks.org{url}"

    subjects = list(db["subjects"].rows_where("book_slug = ?", [book["slug"]]))
    history = get_reading_history_for_book(db, book["slug"])
    rating_row = get_rating(db, book["slug"])
    rating = rating_row["value"] if rating_row else None
    return templates.TemplateResponse(
        request,
        "books/detail.html",
        {"book": book, "subjects": subjects, "history": history, "rating": rating},
    )


@router.post("/books/{slug:path}/progress")
async def save_progress(
    request: Request,
    slug: str,
    progress_pct: float = Form(...),
    anchor_id: str = Form(""),
) -> Response:
    """Save reading progress. Called by reader.js via navigator.sendBeacon (D-08).

    Returns 204 — client-side JS discards the response.
    progress_pct is clamped to [0.0, 1.0] server-side in upsert_progress (T-02-05).
    """
    db = request.app.state.db
    full_slug = f"/{slug}"
    try:
        db["books"].get(full_slug)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Book not found")
    upsert_progress(db, full_slug, progress_pct, anchor_id or None)
    return Response(status_code=204)


@router.post("/books/{slug:path}/complete")
async def complete_book(request: Request, slug: str) -> Response:
    """Set reading_history.completed=1. Called by reader.js at 100% progress (D-09)."""
    db = request.app.state.db
    full_slug = f"/{slug}"
    try:
        db["books"].get(full_slug)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Book not found")
    set_completed(db, full_slug, 1)
    return Response(status_code=204)


@router.post("/books/{slug:path}/rate", response_class=HTMLResponse)
async def rate_book(
    request: Request,
    slug: str,
    value: str = Form(...),
) -> HTMLResponse:
    """Toggle rating: up/down switches; clicking active removes (D-13).

    Returns updated _rating.html partial for HTMX outerHTML swap.

    Security:
      - value validated against ("up", "down") before any DB operation (T-02-09)
      - slug validated via db["books"].get() — unknown slug → 404 (T-02-10)
    """
    if value not in ("up", "down"):
        raise HTTPException(status_code=400, detail="value must be 'up' or 'down'")
    db = request.app.state.db
    full_slug = f"/{slug}"
    try:
        db["books"].get(full_slug)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Book not found")

    existing = get_rating(db, full_slug)
    if existing and existing["value"] == value:
        # D-13: clicking active rating removes it (toggle-to-remove)
        delete_rating(db, full_slug)
        new_rating = None
    else:
        # New rating or switch from other value
        upsert_rating(db, full_slug, value)
        new_rating = value

    return templates.TemplateResponse(
        request,
        "books/_rating.html",
        {"slug": slug, "rating": new_rating},
    )


@router.post("/books/{slug:path}/mark-read", response_class=HTMLResponse)
async def mark_read(request: Request, slug: str) -> HTMLResponse:
    """Toggle reading_history.completed (D-17, D-09 manual half).

    Returns updated _mark_read.html partial for HTMX outerHTML swap on the button.

    When no reading_history row exists, creates one with completed=1.

    Security:
      - slug validated via db["books"].get() — unknown slug → 404 (T-02-12)
    """
    db = request.app.state.db
    full_slug = f"/{slug}"
    try:
        db["books"].get(full_slug)
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Book not found")

    history = get_reading_history_for_book(db, full_slug)
    current_completed = history.get("completed", 0) if history else 0
    new_completed = 0 if current_completed else 1  # toggle

    set_completed(db, full_slug, new_completed)

    return templates.TemplateResponse(
        request,
        "books/_mark_read.html",
        {"slug": slug, "completed": new_completed},
    )
