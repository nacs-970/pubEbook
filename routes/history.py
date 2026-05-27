"""
Reading history route.

GET /history — renders the reading history page (D-18, D-19, D-20, D-21, D-22).

Displays all books the user has started or completed as a card grid,
ordered by last_read_at DESC (most recently read first).

Security:
  - No user input used in SQL queries — get_reading_history uses hardcoded
    ORDER BY clause (T-02-13: accept).
  - cover_url normalization mirrors books.py: prepend SE base for relative
    URLs (T-02-14: accept).
"""
from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from db.queries import get_reading_history

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/history", response_class=HTMLResponse)
async def history_page(request: Request) -> HTMLResponse:
    """Return the reading history page.

    Fetches all reading_history rows joined with book metadata and ratings,
    normalizes cover URLs, and renders history/list.html.
    """
    db = request.app.state.db
    history = get_reading_history(db)
    for book in history:
        url = book.get("cover_url")
        if url and not url.startswith("http"):
            book["cover_url"] = f"https://standardebooks.org{url}"
    return templates.TemplateResponse(
        request,
        "history/list.html",
        {"history": history},
    )
