"""
pubEbook — FastAPI application entry point.

Startup sequence (lifespan):
  1. Ensure data/ directory exists.
  2. Open SQLite DB in WAL mode.
  3. Run init_schema (idempotent — if_not_exists=True).
  4. Attach DB to app.state so every route can access it.
  5. Auto-sync overdue-check (D-09):
       - Skip entirely when books table is empty (D-08, T-01-10)
       - If non-empty and overdue, schedule run_catalog_sync as a background task
       - Wrapped in try/except so a failure never blocks app boot

All routes access the DB via ``request.app.state.db``.
"""
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from config import DATA_DIR, DB_PATH
from db.schema import init_schema
from db.queries import book_count, get_setting
from routes.books import router as books_router
from routes.history import router as history_router
from routes.reader import router as reader_router
from routes.settings import router as settings_router
from routes.sync import router as sync_router
from scraper.sync import run_catalog_sync


def get_db():
    """Open the SQLite database in WAL mode and return the sqlite-utils handle."""
    import sqlite_utils

    DATA_DIR.mkdir(exist_ok=True)
    db = sqlite_utils.Database(DB_PATH)
    db.enable_wal()
    return db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: open DB, initialise schema, attach to app.state.

    After init_schema, runs the auto-sync overdue-check (D-09).  The check
    short-circuits immediately when the books table is empty (D-08) — we
    never trigger a sync on a cold-start empty DB.
    """
    db = get_db()
    init_schema(db)
    app.state.db = db

    # ── Auto-sync overdue-check (D-09) ────────────────────────────────────
    # Wrapped in try/except: a failure here must never block app boot (T-01-10).
    try:
        if book_count(db) > 0:
            auto_sync_days = int(get_setting(db, "auto_sync_days", "7"))
            last_synced_str = get_setting(db, "last_synced_at", None)
            now_utc = datetime.now(timezone.utc)

            if last_synced_str is None:
                overdue = True
            else:
                try:
                    last_synced_dt = datetime.fromisoformat(last_synced_str)
                    if last_synced_dt.tzinfo is None:
                        last_synced_dt = last_synced_dt.replace(tzinfo=timezone.utc)
                    overdue = last_synced_dt < now_utc - timedelta(days=auto_sync_days)
                except ValueError:
                    # Malformed last_synced_at — treat as overdue.
                    overdue = True

            if overdue:
                queue: asyncio.Queue = asyncio.Queue()
                threshold = timedelta(days=auto_sync_days)

                async def _run_and_record() -> None:
                    """Run the catalog sync then update last_synced_at."""
                    await run_catalog_sync(
                        queue,
                        db,
                        staleness_threshold=threshold,
                    )
                    db["settings"].upsert(
                        {
                            "key": "last_synced_at",
                            "value": datetime.now(timezone.utc).isoformat(),
                        },
                        pk="key",
                    )

                asyncio.create_task(_run_and_record())
    except Exception:
        # Never let a startup-check failure block the app from booting.
        pass

    yield
    # No explicit close needed — sqlite-utils/sqlite3 handles it via GC.


app = FastAPI(title="pubEbook", lifespan=lifespan)

# Static files — check_dir=False so import succeeds before static/ exists.
app.mount(
    "/static",
    StaticFiles(directory="static", check_dir=False),
    name="static",
)

templates = Jinja2Templates(directory="templates")

app.include_router(books_router)
app.include_router(history_router)
app.include_router(reader_router)
app.include_router(settings_router)
app.include_router(sync_router)


@app.get("/")
async def root():
    """Redirect root to the book catalog."""
    return RedirectResponse(url="/books")


@app.get("/sync", response_class=HTMLResponse)
async def sync_page(request: Request):
    """Render the catalog sync page (trigger button + live log area)."""
    return templates.TemplateResponse(request, "sync/log.html", {})
