"""
Book catalog routes.

GET /books        — full catalog listing with filter/sort/pagination (Plan 03)
GET /books/{slug} — book detail stub (full hero is Plan 04)

HTMX integration:
  - HX-Request header present → return list_partial.html (grid + pagination only)
  - HX-Request absent → return list.html (full page with chip row + sort)
  - hx-push-url="true" on all chip/sort/pagination triggers keeps the URL in sync

Security:
  - sort validated against VALID_SORT_VALUES before reaching get_books()
  - tags[] and page are FastAPI-typed; values are bound parameters in queries.py
"""
from typing import Annotated

from fastapi import APIRouter, Header, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from config import PER_PAGE, SE_SUBJECT_LABELS, SE_SUBJECTS, VALID_SORT_VALUES
from db.queries import get_books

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
async def book_detail(request: Request, slug: str):
    """Book detail stub — full hero layout comes in Plan 04."""
    db = request.app.state.db
    try:
        book = db["books"].get(f"/{slug}")
    except Exception:
        book = None
    return templates.TemplateResponse(
        request,
        "books/detail_stub.html",
        {"book": book},
    )
