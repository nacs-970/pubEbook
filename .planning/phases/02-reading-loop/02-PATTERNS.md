# Phase 2: Reading Loop - Pattern Map

**Mapped:** 2026-05-27
**Files analyzed:** 18 (9 new + 9 modified)
**Analogs found:** 14 / 18

---

## File Classification

| New/Modified File | Role | Data Flow | Closest Analog | Match Quality |
|-------------------|------|-----------|----------------|---------------|
| `routes/reader.py` | route | request-response | `routes/books.py` | exact |
| `routes/history.py` | route | request-response | `routes/books.py` | exact |
| `reader/__init__.py` | config | — | `scraper/__init__.py` | exact |
| `reader/proxy.py` | service | file-I/O + request-response | `scraper/catalog.py` | role-match |
| `db/schema.py` (MODIFIED) | model | CRUD | `db/schema.py` itself | self |
| `db/queries.py` (MODIFIED) | model | CRUD | `db/queries.py` itself | self |
| `main.py` (MODIFIED) | config | — | `main.py` itself | self |
| `routes/books.py` (MODIFIED) | route | request-response | `routes/settings.py` | exact (HTMX POST pattern) |
| `templates/reader/reader.html` | component | request-response | `templates/sync/log.html` | partial |
| `templates/books/_rating.html` | component | request-response | `templates/settings/index.html` | role-match |
| `templates/history/list.html` | component | request-response | `templates/books/list.html` | exact |
| `templates/books/detail.html` (MODIFIED) | component | request-response | `templates/books/detail.html` itself | self |
| `templates/base.html` (MODIFIED) | config | — | `templates/base.html` itself | self |
| `templates/books/list_partial.html` (MODIFIED) | component | request-response | `templates/books/list_partial.html` itself | self |
| `static/js/reader.js` | utility | event-driven | no codebase analog | none |
| `static/css/app.css` (MODIFIED) | config | — | no codebase analog | none |
| `tests/test_reader.py` | test | request-response | `tests/test_detail.py` | exact |
| `tests/test_history.py` | test | request-response | `tests/test_detail.py` | exact |
| `tests/test_rating.py` | test | request-response | `tests/test_detail.py` | exact |

---

## Pattern Assignments

### `routes/reader.py` (route, request-response)

**Analog:** `routes/books.py`

**Imports pattern** (`routes/books.py` lines 17–28):
```python
from typing import Annotated

from fastapi import APIRouter, Header, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlite_utils.db import NotFoundError

from db.queries import get_setting   # reader prefs come from settings table

router = APIRouter()
templates = Jinja2Templates(directory="templates")
```

**Slug handling** (`routes/books.py` lines 121–135):
```python
@router.get("/books/{slug:path}", response_class=HTMLResponse)
async def book_detail(request: Request, slug: str) -> HTMLResponse:
    db = request.app.state.db
    try:
        book = dict(db["books"].get(f"/{slug}"))   # prepend "/" — DB PKs have leading /
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Book not found")
```
Reader route mirrors this exactly: `@router.get("/read/{slug:path}")` with `f"/{slug}"` before every DB lookup. This is the established slug-normalization pattern. See RESEARCH Pitfall 5.

**DB access pattern** (`routes/books.py` lines 88–96):
```python
    db = request.app.state.db
    books, total = get_books(
        db,
        tags=tags,
        sort=validated_sort,
        page=page,
        per_page=PER_PAGE,
        unread_only=unread_only,
    )
```
All Phase 2 routes use `request.app.state.db` — no import of DB, just read from `app.state`.

**Full-page template return** (`routes/books.py` lines 142–146):
```python
    return templates.TemplateResponse(
        request,
        "books/detail.html",
        {"book": book, "subjects": subjects},
    )
```
Three-arg form `TemplateResponse(request, name, context)` — mandatory (see RESEARCH Sources).

---

### `routes/history.py` (route, request-response)

**Analog:** `routes/books.py`

Same router/templates/imports setup as reader.py above. The history route is simpler — single GET, no slug param, just calls `get_reading_history(db)` and renders `history/list.html`.

**Empty-state handling analog** (`templates/books/list_partial.html` lines 78–95):
```html
{% if books | length == 0 %}
  <div class="empty-state" role="status" aria-live="polite">
    <p class="empty-state__heading">Your catalog is empty</p>
    ...
  </div>
{% else %}
  ...
{% endif %}
```
History page uses the same `empty-state` CSS class and ARIA pattern. The empty state text is Claude's discretion (per CONTEXT.md).

---

### `reader/__init__.py` (package marker)

**Analog:** `scraper/__init__.py` (empty file)

Empty file. No content needed — just marks `reader/` as a Python package so `from reader.proxy import get_reader_content` works.

---

### `reader/proxy.py` (service, file-I/O + request-response)

**Analog:** `scraper/catalog.py`

**Imports + constants pattern** (`scraper/catalog.py` lines 9–27):
```python
import asyncio
import warnings
from datetime import datetime, timezone

import httpx
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

from scraper.detail import parse_detail_page

SE_BASE = "https://standardebooks.org"
HEADERS = {
    "User-Agent": (
        "pubEbook/1.0 (personal local tool; contact: athj.work@gmail.com)"
    )
}
```
Proxy uses the same `SE_BASE`, same `HEADERS` dict, same `warnings.filterwarnings` suppress. Add `from pathlib import Path` and `import json` for cache file I/O.

**Async httpx + BeautifulSoup parse pattern** (`scraper/catalog.py` lines 69–93):
```python
async def seed_one_book(client: httpx.AsyncClient, db) -> dict | None:
    resp = await client.get(listing_url, headers=HEADERS)
    resp.raise_for_status()

    stubs = parse_listing_page(resp.text)
    ...

    # lxml parser; soup.find() for element extraction
    soup = BeautifulSoup(html, "lxml")
```
Proxy follows the same pattern: open `httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=60)`, `await client.get(url)`, `resp.raise_for_status()`, `BeautifulSoup(resp.text, "lxml")`.

**Core proxy logic** (from RESEARCH Pattern 1 / Code Example):
```python
CACHE_DIR = Path("data/book-cache")
FRONTMATTER_IDS = {"titlepage", "imprint", "halftitlepage", "colophon", "uncopyright"}

async def get_reader_content(slug: str) -> dict:
    cache_path = CACHE_DIR / (slug.lstrip("/").replace("/", "_") + ".html")
    toc_cache_path = cache_path.with_suffix(".toc.json")
    if cache_path.exists() and toc_cache_path.exists():
        return {"html": cache_path.read_text("utf-8"), "toc": json.loads(toc_cache_path.read_text("utf-8"))}
    return await _fetch_and_cache(slug, cache_path, toc_cache_path)
```

**Critical implementation notes:**
- Strip `<style>` via `style_tag.decompose()` — never parse CDATA (RESEARCH Pitfall 3, SEH-07)
- Extract `<main>` only — do NOT strip inner `<footer>` elements (RESEARCH Pitfall 8, SEH-04)
- `CACHE_DIR.mkdir(parents=True, exist_ok=True)` before any write (RESEARCH Pitfall 6)
- TOC from `soup.find("nav", id="toc")` — NOT from h2/h3 headings (SEH-03)

---

### `db/schema.py` (MODIFIED — add `ratings` table + `anchor_id` column)

**Analog:** `db/schema.py` itself (extend the existing `init_schema` function)

**Existing table creation pattern** (`db/schema.py` lines 13–66):
```python
def init_schema(db: Database) -> None:
    db["books"].create(
        {
            "slug": str,
            ...
        },
        pk="slug",
        if_not_exists=True,
    )

    db["reading_history"].create(
        {
            "book_slug": str,
            "started_at": str,
            "last_read_at": str,
            "progress_pct": float,
            "completed": int,
        },
        pk="book_slug",
        if_not_exists=True,
    )
```

**Add after existing table definitions** (RESEARCH Pattern 6):
```python
    # Ratings — one rating per book (PK = book_slug), D-15
    db["ratings"].create(
        {
            "book_slug": str,   # FK → books.slug (full path, e.g. "/ebooks/...")
            "value": str,       # "up" or "down"
            "rated_at": str,    # ISO datetime
        },
        pk="book_slug",
        if_not_exists=True,
    )

    # reading_history.anchor_id — added in Phase 2 for resume behavior (D-10)
    # Idempotent: check column presence before calling add_column
    # (add_column does NOT have if_not_exists; use columns_dict check instead)
    if "anchor_id" not in db["reading_history"].columns_dict:
        db["reading_history"].add_column("anchor_id", str)
```

**Critical:** `add_column()` does not accept `if_not_exists=True` in sqlite-utils 3.39 — use `columns_dict` check (RESEARCH Pattern 7, Assumption A3). See RESEARCH Pitfall 4.

---

### `db/queries.py` (MODIFIED — add rating + history + progress functions)

**Analog:** `db/queries.py` itself (extend with new query functions)

**Existing sqlite-utils `.get()` + NotFoundError pattern** (`db/queries.py` lines 27–39):
```python
def get_setting(db: Database, key: str, default: str | None = None) -> str | None:
    try:
        row = db["settings"].get(key)
        return row["value"]
    except NotFoundError:
        return default
```
All three rating functions (`get_rating`, `upsert_rating`, `delete_rating`) use this same `try/except NotFoundError` pattern. `get_rating` returns `dict | None`.

**Existing upsert pattern** (`routes/settings.py` lines 50–53):
```python
    db["settings"].upsert(
        {"key": "auto_sync_days", "value": str(auto_sync_days)},
        pk="key",
    )
```
`upsert_rating` uses `db["ratings"].upsert({...}, pk="book_slug")`.

**Existing JOIN query pattern** (`db/queries.py` lines 120–144):
```python
    count_sql = f"""
        SELECT COUNT(*)
        FROM books b
        LEFT JOIN reading_history rh ON b.slug = rh.book_slug
        WHERE {where_clause}
    """
    total: int = db.execute(count_sql, params).fetchone()[0]

    cursor = db.execute(data_sql, params + [per_page, offset])
    col_names = [d[0] for d in cursor.description]
    rows = [dict(zip(col_names, row)) for row in cursor.fetchall()]
```
`get_reading_history()` uses `db.execute(sql)` with `cursor.description` + `zip` to produce `list[dict]`. The history query adds a LEFT JOIN on `ratings` (RESEARCH Pattern 8).

**New functions to add** (RESEARCH Patterns 6 and 8):
- `get_rating(db, book_slug) -> dict | None`
- `upsert_rating(db, book_slug, value) -> None`
- `delete_rating(db, book_slug) -> None`
- `upsert_progress(db, book_slug, progress_pct, anchor_id) -> None`
- `set_completed(db, book_slug, completed: int) -> None`
- `get_reading_history_for_book(db, book_slug) -> dict | None`
- `get_reading_history(db) -> list[dict]`

**`get_books()` modification for D-14** (`db/queries.py` lines 134–144):
```python
    data_sql = f"""
        SELECT b.*
        FROM books b
        LEFT JOIN reading_history rh ON b.slug = rh.book_slug
        WHERE {where_clause}
        ORDER BY b.{sort_column} {sort_direction}
        LIMIT ? OFFSET ?
    """
```
Add `LEFT JOIN ratings r ON r.book_slug = b.slug` and `r.value AS rating_value` to SELECT so browse cards can show the thumbs badge (RESEARCH Pattern 9). Both count_sql and data_sql need the join.

---

### `main.py` (MODIFIED — register reader + history routers)

**Analog:** `main.py` itself

**Existing router registration** (`main.py` lines 28–30 imports + lines 115–117):
```python
from routes.books import router as books_router
from routes.settings import router as settings_router
from routes.sync import router as sync_router
...
app.include_router(books_router)
app.include_router(settings_router)
app.include_router(sync_router)
```
Add two more import + `app.include_router()` calls:
```python
from routes.reader import router as reader_router
from routes.history import router as history_router
...
app.include_router(reader_router)
app.include_router(history_router)
```

---

### `routes/books.py` (MODIFIED — add rating + progress + mark-read endpoints)

**Analog for HTMX POST → partial return:** `routes/settings.py` lines 33–59

**HTMX POST pattern** (`routes/settings.py` lines 33–59):
```python
@router.post("/settings/autosync", response_class=HTMLResponse)
async def save_autosync(
    request: Request,
    auto_sync_days: int = Form(...),
) -> HTMLResponse:
    if auto_sync_days < 1 or auto_sync_days > 365:
        raise HTTPException(status_code=422, detail="...")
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
```

New endpoints follow this exact pattern:
- `POST /books/{slug:path}/rate` — `value: str = Form(...)`, validate `value in ("up", "down")`, upsert/delete rating, return `"books/_rating.html"` partial
- `POST /books/{slug:path}/progress` — `progress_pct: float = Form(...)`, `anchor_id: str = Form("")`, upsert progress, return `Response(status_code=204)`
- `POST /books/{slug:path}/complete` — set `completed=1` in `reading_history`, return `Response(status_code=204)`
- `POST /books/{slug:path}/mark-read` — toggle `completed` value, return updated CTA partial

**Add imports to books.py** (`routes/books.py` lines 17–26):
```python
from fastapi import APIRouter, Form, Header, HTTPException, Query, Request
from fastapi.responses import HTMLResponse, Response
```
Add `Form` and `Response` to the existing import.

**Slug normalization** — every new endpoint prepends `"/"` before DB lookup, same as `book_detail` line 133:
```python
    full_slug = f"/{slug}"
```

---

### `templates/reader/reader.html` (NEW — reader shell)

**Analog:** `templates/sync/log.html` (page with JS interaction; closest template with client-side behavior)

The reader does NOT extend `base.html` — it needs full control over `<html>/<body>` to set `data-*` attributes for reader settings. It is a standalone full-page template.

**`<body>` data attributes pattern** (from RESEARCH Pattern 3):
```html
<body
  data-slug="{{ slug }}"
  data-resume-anchor="{{ resume_anchor or '' }}"
  data-resume-pct="{{ resume_pct }}"
  data-dark-mode="{{ prefs.dark_mode }}"
  data-font-family="{{ prefs.font_family }}"
  data-font-size="{{ prefs.font_size }}"
  data-column-width="{{ prefs.column_width }}"
  data-line-height="{{ prefs.line_height }}">
```

**Trusted-source HTML injection** (RESEARCH Open Question 1):
```html
<div class="reader-content">
  {{ book_html | safe }}
</div>
```
`| safe` is required — SE is a trusted static source (no user-generated content). Document with a comment.

**Chip CSS class reuse** (`templates/books/list_partial.html` line 41):
```html
<button class="chip{% if subject in selected_subjects %} chip--active{% endif %}">
```
TOC entries in the reader panel use `class="chip"` — same reusable chip style.

**HTMX includes** — script tags copied verbatim from `templates/base.html` lines 21–25:
```html
<script src="https://unpkg.com/htmx.org@2.0.4"></script>
<script src="https://unpkg.com/@chenglou/pretext@0.0.7/dist/pretext.js"></script>
```
Reader-specific JS loaded from `/static/js/reader.js` — placed after HTMX.

---

### `templates/books/_rating.html` (NEW — rating widget partial)

**Analog:** `templates/settings/index.html` (HTMX form fragment with swap target)

**HTMX swap pattern** (`templates/settings/index.html` lines 15–22):
```html
<form
  hx-post="/settings/autosync"
  hx-target="#settings-form-area"
  hx-swap="innerHTML"
  hx-select="#settings-form-area">
```

Rating widget uses `hx-swap="outerHTML"` (replaces the whole widget including its own `id`):
```html
<div class="rating-widget" id="rating-{{ slug }}">
  <button class="rating-btn {% if rating == 'up' %}rating-btn--active{% endif %}"
          hx-post="/books/{{ slug }}/rate"
          hx-vals='{"value": "up"}'
          hx-target="#rating-{{ slug }}"
          hx-swap="outerHTML"
          aria-label="Thumbs up{% if rating == 'up' %} (active){% endif %}">
    &#x1F44D;
  </button>
  <button class="rating-btn {% if rating == 'down' %}rating-btn--active{% endif %}"
          hx-post="/books/{{ slug }}/rate"
          hx-vals='{"value": "down"}'
          hx-target="#rating-{{ slug }}"
          hx-swap="outerHTML"
          aria-label="Thumbs down{% if rating == 'down' %} (active){% endif %}">
    &#x1F44E;
  </button>
</div>
```

**Inclusion pattern** (RESEARCH Pattern 5):
```html
{% set slug = book['slug'][1:] %}  {# strip leading / #}
{% set rating = book.get('rating_value') %}
{% include "books/_rating.html" %}
```
`slug` and `rating` must be set in the template scope before `{% include %}`.

---

### `templates/history/list.html` (NEW — reading history page)

**Analog:** `templates/books/list.html` + `templates/books/list_partial.html`

**Base template extension** (`templates/books/list.html` lines 1–12):
```html
{% extends "base.html" %}

{% block content %}
<h1 class="page-heading">History</h1>
<div id="history-content">
  <!-- card grid here -->
</div>
{% endblock %}
```

**Card grid structure** (`templates/books/list_partial.html` lines 101–112):
```html
<div class="book-grid" aria-label="Book catalog">
  {% for book in books %}
  <a href="/books/{{ book['slug'][1:] }}" class="book-card">
    <img src="{{ book['cover_url'] }}" alt="{{ book['title'] }}" class="book-card__cover"
         onerror="this.style.display='none'">
    <h3 class="book-card__title">{{ book['title'] }}</h3>
    <p class="book-card__author">{{ book['author'] }}</p>
  </a>
  {% endfor %}
</div>
```
History cards use `class="book-grid"` and `class="book-card"` for visual consistency. The card structure is modified per D-20/D-21 (dual links, progress bar, badge, rating).

**Dual-link card pattern** (RESEARCH Pattern 10):
```html
<article class="book-card">
  <!-- Cover + progress → reader -->
  <a href="/read/{{ book.slug[1:] }}{% if book.anchor_id %}#{{ book.anchor_id }}{% endif %}"
     class="book-card__reader-link">
    <img src="{{ book.cover_url }}" ...>
    <div class="book-card__progress">
      {% if book.completed %}
        <span class="book-card__badge">Completed</span>
      {% else %}
        <div class="book-card__progress-bar">
          <div class="book-card__progress-fill" style="width: {{ (book.progress_pct * 100) | int }}%"></div>
        </div>
      {% endif %}
    </div>
  </a>
  <!-- Title → detail page (sibling anchor — NOT nested) -->
  <a href="/books/{{ book.slug[1:] }}" class="book-card__title-link">
    <h3 class="book-card__title">{{ book.title }}</h3>
  </a>
  <p class="book-card__author">{{ book.author }}</p>
  {% set slug = book.slug[1:] %}
  {% set rating = book.rating_value %}
  {% include "books/_rating.html" %}
</article>
```
**Key:** Two sibling `<a>` elements — not nested anchors (invalid HTML).

---

### `templates/books/detail.html` (MODIFIED — D-16, D-17, D-11)

**Analog:** `templates/books/detail.html` itself (lines 99–104 are the integration point)

**Current disabled CTA** (`templates/books/detail.html` lines 99–104):
```html
      {# Disabled Read CTA (D-15) — no link, no href, cursor not-allowed #}
      <div class="book-detail__cta">
        <span class="btn btn--primary btn--disabled book-detail__read-btn"
              aria-disabled="true"
              role="button">Read &#x2014; Coming soon</span>
      </div>
```
Replace lines 99–104 with:
- Active "Read" or "Continue reading" `<a>` button (D-16) — conditional on `reading_history` row presence
- "Mark as read / Mark as unread" toggle (D-17) — HTMX POST, same swap pattern as settings
- Rating widget inclusion (D-11) — `{% include "books/_rating.html" %}`

The `book` context dict must be enriched in `routes/books.py` `book_detail` handler to include `reading_history` row and `rating_value` before rendering `detail.html`.

---

### `templates/base.html` (MODIFIED — add /history nav link)

**Analog:** `templates/base.html` itself (lines 10–14)

**Current nav** (`templates/base.html` lines 10–14):
```html
  <nav class="site-nav">
    <a href="/" class="site-nav__logo">pubEbook</a>
    <a href="/sync" class="site-nav__link">Sync</a>
    <a href="/settings" class="site-nav__link">Settings</a>
  </nav>
```
Add `<a href="/history" class="site-nav__link">History</a>` as a sibling link.

---

### `templates/books/list_partial.html` (MODIFIED — D-14 thumbs badge on rated cards)

**Analog:** `templates/books/list_partial.html` itself (lines 102–111)

**Current card markup** (lines 102–111):
```html
  <a href="/books/{{ book['slug'][1:] }}" class="book-card">
    {% if book['cover_url'] %}
    <img src="{{ book['cover_url'] }}" alt="{{ book['title'] }}" class="book-card__cover"
         onerror="this.style.display='none'">
    {% endif %}
    <h3 class="book-card__title">{{ book['title'] }}</h3>
    <p class="book-card__author">{{ book['author'] }}</p>
  </a>
```

**Planner decision required:** RESEARCH Pattern 9 suggests `_book_card.html` or inline modification of `list_partial.html`. **No `_book_card.html` partial exists** in the codebase — card markup is inline in `list_partial.html`. Planner must choose:
1. Add the thumbs badge inline (simpler, no new file)
2. Extract the card to `templates/books/_book_card.html` partial (more reusable, but extra file)

The thumbs badge to add (RESEARCH Pattern 9):
```html
{% if book.get('rating_value') %}
  <span class="book-card__rating-badge book-card__rating-badge--{{ book['rating_value'] }}"
        aria-label="You rated this {{ book['rating_value'] }}">
    {% if book['rating_value'] == 'up' %}&#x1F44D;{% else %}&#x1F44E;{% endif %}
  </span>
{% endif %}
```
`get_books()` must include `rating_value` from the `ratings` LEFT JOIN for this to work.

---

### `static/js/reader.js` (NEW — Intersection Observer, progress save, settings)

**No codebase analog.** No JavaScript files exist in the project yet.

**Use RESEARCH patterns directly:**
- Pattern 2 (Intersection Observer on `section[id]`, sendBeacon, debounce, visibilitychange)
- Pattern 3 (resume on page load via `scrollIntoView`)
- Pattern 4 (CSS custom properties for reader settings)

**Key implementation constraints from RESEARCH:**
- Observe `document.querySelectorAll("main section[id]")` — NOT `h2, h3` (SEH-02, Pitfall 1)
- Use `navigator.sendBeacon(url, formData)` for progress save — NOT `fetch()` in beforeunload (Pitfall 2)
- Use `FormData` for sendBeacon body — FastAPI reads as `Form(...)` params (RESEARCH Open Question 2)
- `DEBOUNCE_MS = 2000` per D-08 (Claude's discretion — 2s feels natural)
- Auto-hide chrome: `setTimeout` reset on scroll/hover; fade after 2s idle (D-01, Claude's discretion)
- Slug read from `document.body.dataset.slug` (set by Jinja2 in reader.html)

---

### `static/css/app.css` (MODIFIED — reader theme CSS custom properties)

**No specific codebase analog** — the existing `app.css` has no reader styles yet.

**CSS custom properties base** (RESEARCH Pattern 4):
```css
.reader-content {
  font-family: var(--reader-font-family, Georgia, serif);
  font-size: var(--reader-font-size, 1.125rem);
  max-width: var(--reader-column-width, 65ch);
  line-height: var(--reader-line-height, 1.7);
  color: var(--reader-fg, #2c2825);
  background: var(--reader-bg, #faf9f7);
  margin: 0 auto;
  padding: 2rem 1rem;
}
```
Column width presets per D-06: `55ch` (narrow) / `65ch` (medium) / `75ch` (wide) — Claude's discretion.

---

### `tests/test_reader.py`, `tests/test_history.py`, `tests/test_rating.py` (NEW)

**Analog:** `tests/test_detail.py` (exact match — same test infrastructure)

**TestClient + tmp_path + importlib.reload pattern** (`tests/test_detail.py` lines 59–83):
```python
def _make_client(tmp_path, monkeypatch):
    monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))

    import config as config_mod
    importlib.reload(config_mod)

    from db.schema import init_schema
    db = Database(tmp_path / "pubebook.db")
    init_schema(db)
    _seed_book(db)
    db.close()

    import main as main_mod
    importlib.reload(main_mod)

    return main_mod.app
```

**Fixture pattern** (`tests/test_detail.py` lines 91–99):
```python
@pytest.fixture()
def client(self, tmp_path, monkeypatch):
    from fastapi.testclient import TestClient

    app = _make_client(tmp_path, monkeypatch)
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
```

**DB seeding happens before TestClient opens** (before lifespan runs) — this is critical. The lifespan opens its own DB handle; seeding must be on disk first.

**Seed helpers needed for Phase 2 tests:**
- `_seed_reading_history(db, slug)` — upsert a reading_history row (analog: `_mark_completed` in `test_browse.py` lines 67–77)
- `_seed_rating(db, slug, value)` — upsert a ratings row
- `_seed_book(db)` — reuse or copy from `test_detail.py` lines 26–56

**For `test_reader.py`:** Mock `reader.proxy.get_reader_content` to avoid live SE fetches. Pattern:
```python
monkeypatch.setattr("reader.proxy.get_reader_content", fake_get_reader_content)
```

---

## Shared Patterns

### Slug Normalization (applies to all routes with `{slug:path}`)
**Source:** `routes/books.py` line 133
**Apply to:** `routes/reader.py`, `routes/history.py` N/A (no slug), all new endpoints in `routes/books.py`
```python
full_slug = f"/{slug}"   # DB PKs have leading /; URL params do not
```

### DB Access via app.state (applies to all routes)
**Source:** `routes/books.py` line 88
**Apply to:** All new route handlers
```python
db = request.app.state.db
```

### HTMX Partial Return (applies to all HTMX POST endpoints)
**Source:** `routes/settings.py` lines 54–59
**Apply to:** `/books/{slug}/rate`, `/books/{slug}/mark-read`
```python
return templates.TemplateResponse(
    request,
    "books/_rating.html",
    {"slug": slug, "rating": new_rating},
)
```
Three-arg `TemplateResponse(request, name, context)` — always.

### NotFoundError Handling (applies to all sqlite-utils `.get()` calls)
**Source:** `db/queries.py` lines 27–39
**Apply to:** All new `get_*` query functions, all route handlers calling DB `.get()`
```python
try:
    row = db["table"].get(pk_value)
    return dict(row)
except NotFoundError:
    return None   # or raise HTTPException(status_code=404) in routes
```

### 204 Response for Fire-and-Forget POSTs
**Source:** No existing analog — introduce in Phase 2.
**Apply to:** `POST /books/{slug}/progress`, `POST /books/{slug}/complete`
```python
from fastapi.responses import Response
return Response(status_code=204)
```
Progress and complete endpoints don't need to return HTML — the client-side JS calls these and discards the response.

### sqlite-utils Upsert (applies to all write query functions)
**Source:** `routes/settings.py` lines 50–53
**Apply to:** `upsert_rating`, `upsert_progress`, `set_completed`
```python
db["table"].upsert(
    {"pk_col": pk_value, "col1": val1, "col2": val2},
    pk="pk_col",
)
```

---

## No Analog Found

Files with no close codebase match (planner should use RESEARCH.md patterns directly):

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| `static/js/reader.js` | utility | event-driven | No JavaScript files exist in the codebase; use RESEARCH Patterns 2-4 |
| `static/css/app.css` reader additions | config | — | No reader CSS in codebase; use RESEARCH Pattern 4 |
| `templates/reader/reader.html` auto-hide chrome | component | event-driven | No interactive template with JS chrome in codebase; use RESEARCH Patterns 1-5 as spec |

---

## Planner Decisions Required

1. **D-14 browse card badge** (`templates/books/list_partial.html`): Inline badge vs extract `_book_card.html` partial. No partial exists — planner must choose approach before writing the plan for this task.

2. **Rating widget in reader** (CONTEXT.md Claude's discretion): In the auto-hide bar or fixed at bottom. Affects `templates/reader/reader.html` layout. Planner decides placement.

3. **`reader/settings` endpoint URL**: RESEARCH Architecture shows `POST /reader/settings` for persisting reader preferences. This endpoint is NOT in `routes/books.py` — it belongs in a new `routes/reader.py` or `routes/settings.py`. Planner must assign it to a route file.

---

## Metadata

**Analog search scope:** `routes/`, `db/`, `templates/`, `tests/`, `scraper/`, `main.py`, `config.py`
**Files scanned:** 19 project files (excluding `.venv/`)
**Pattern extraction date:** 2026-05-27
