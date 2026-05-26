"""
pubEbook — FastAPI application entry point.

Startup sequence (lifespan):
  1. Ensure data/ directory exists.
  2. Open SQLite DB in WAL mode.
  3. Run init_schema (idempotent — if_not_exists=True).
  4. Attach DB to app.state so every route can access it.

All routes access the DB via ``request.app.state.db``.
"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from config import DATA_DIR, DB_PATH
from db.schema import init_schema
from routes.books import router as books_router
from routes.sync import router as sync_router


def get_db():
    """Open the SQLite database in WAL mode and return the sqlite-utils handle."""
    import sqlite_utils

    DATA_DIR.mkdir(exist_ok=True)
    db = sqlite_utils.Database(DB_PATH)
    db.enable_wal()
    return db


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan: open DB, initialise schema, attach to app.state."""
    db = get_db()
    init_schema(db)
    app.state.db = db
    yield
    # No explicit close needed — sqlite-utils/sqlite3 handles it via GC.


app = FastAPI(title="pubEbook", lifespan=lifespan)

# Static files — check_dir=False so import succeeds before Task 4 creates static/.
app.mount(
    "/static",
    StaticFiles(directory="static", check_dir=False),
    name="static",
)

templates = Jinja2Templates(directory="templates")

app.include_router(books_router)
app.include_router(sync_router)


@app.get("/")
async def root():
    """Redirect root to the book catalog."""
    return RedirectResponse(url="/books")


@app.get("/sync", response_class=HTMLResponse)
async def sync_page(request: Request):
    """Render the catalog sync page (trigger button + live log area)."""
    return templates.TemplateResponse(request, "sync/log.html", {})
