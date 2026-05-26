"""
Settings routes.

GET  /settings           — render auto-sync interval form
POST /settings/autosync  — persist auto_sync_days (int, 1–365); return "Saved." fragment

Security:
  - auto_sync_days typed as int and validated 1–365 before persistence (T-01-09)
  - value stored as string in key/value settings table, never executed
"""
from fastapi import APIRouter, Form, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

from db.queries import get_setting

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request) -> HTMLResponse:
    """Render the settings page with the current auto-sync interval."""
    db = request.app.state.db
    auto_sync_days = get_setting(db, "auto_sync_days", "7")
    return templates.TemplateResponse(
        request,
        "settings/index.html",
        {"auto_sync_days": auto_sync_days, "saved": False},
    )


@router.post("/settings/autosync", response_class=HTMLResponse)
async def save_autosync(
    request: Request,
    auto_sync_days: int = Form(...),
) -> HTMLResponse:
    """Persist the auto-sync interval setting.

    Validates 1–365 (T-01-09). Returns an HTMX-friendly fragment with "Saved."
    confirmation so the page can do an inline swap without a full reload.
    """
    if auto_sync_days < 1 or auto_sync_days > 365:
        raise HTTPException(
            status_code=422,
            detail="auto_sync_days must be between 1 and 365",
        )

    db = request.app.state.db
    db["settings"].upsert(
        {"key": "auto_sync_days", "value": str(auto_sync_days)},
        pk="key",
    )

    return templates.TemplateResponse(
        request,
        "settings/index.html",
        {"auto_sync_days": str(auto_sync_days), "saved": True},
    )
