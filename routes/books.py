"""
Book catalog routes.

GET /books        — full catalog listing (skeleton: no filter/sort yet; Plan 03)
GET /books/{slug} — book detail stub (full hero is Plan 04)
"""
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from config import SE_SUBJECTS

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/books", response_class=HTMLResponse)
async def books_page(request: Request):
    """Return full catalog listing.

    Skeleton: simple SELECT * FROM books.
    Filter, sort, and HTMX partial detection are added in Plan 03.
    """
    db = request.app.state.db
    books = list(db["books"].rows)
    return templates.TemplateResponse(
        "books/list.html",
        {
            "request": request,
            "books": books,
            "all_subjects": SE_SUBJECTS,
        },
    )


@router.get("/books/{slug:path}", response_class=HTMLResponse)
async def book_detail(request: Request, slug: str):
    """Book detail stub — full hero layout comes in Plan 04."""
    db = request.app.state.db
    try:
        book = db["books"].get(f"/{slug}")
    except Exception:
        book = None
    return templates.TemplateResponse(
        "books/detail_stub.html",
        {"request": request, "book": book},
    )
