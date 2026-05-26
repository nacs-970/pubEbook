# Phase 1: Catalog Foundation - Pattern Map

**Mapped:** 2026-05-26
**Files analyzed:** 17 (greenfield — no existing source code)
**Analogs found:** 0 / 17 (greenfield codebase; RESEARCH.md patterns substitute for codebase analogs)

---

## File Classification

| New File | Role | Data Flow | Closest Analog | Match Quality |
|----------|------|-----------|----------------|---------------|
| `main.py` | config/entrypoint | request-response | RESEARCH.md Pattern 5 (Walking Skeleton, lines 569–597) | research-pattern |
| `config.py` | config | — | RESEARCH.md Subject Constants (lines 648–661) | research-pattern |
| `db/schema.py` | model | CRUD | RESEARCH.md Pattern 6 + Schema Init (lines 435–641) | research-pattern |
| `db/queries.py` | utility | CRUD | RESEARCH.md Pattern 6 AND-filter SQL (lines 461–474) | research-pattern |
| `scraper/catalog.py` | service | batch / file-I/O | RESEARCH.md Pattern 1 (lines 243–255) | research-pattern |
| `scraper/detail.py` | service | batch / file-I/O | RESEARCH.md Pattern 2 (lines 263–301) | research-pattern |
| `routes/books.py` | controller | request-response | RESEARCH.md Pattern 5 (lines 398–427) | research-pattern |
| `routes/sync.py` | controller | event-driven / streaming | RESEARCH.md Pattern 3 (lines 311–355) | research-pattern |
| `routes/settings.py` | controller | request-response | RESEARCH.md Pattern 5 (lines 398–427) | research-pattern |
| `templates/base.html` | template | request-response | RESEARCH.md Pattern 3 HTMX HTML (lines 358–368) | research-pattern |
| `templates/books/list.html` | template | request-response | RESEARCH.md Pattern 4 chip HTML (lines 376–392) | research-pattern |
| `templates/books/list_partial.html` | template | request-response | RESEARCH.md Pattern 5 partial detection (lines 423–427) | research-pattern |
| `templates/books/detail.html` | template | request-response | None (detail layout is new) | none |
| `templates/sync/log.html` | template | streaming | RESEARCH.md Pattern 3 HTMX HTML (lines 358–368) | research-pattern |
| `templates/settings/index.html` | template | request-response | None (simple form, no analog) | none |
| `static/css/app.css` | style | — | None (editorial CSS is net-new) | none |
| `static/js/` | utility | — | None (minimal JS, scaffold only) | none |

---

## Pattern Assignments

### `main.py` (config/entrypoint, request-response)

**Source:** RESEARCH.md lines 569–597 (Walking Skeleton section)

**Pattern — lifespan + DB init + mounts:**
```python
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlite_utils import Database
import pathlib

DATA_DIR = pathlib.Path("data")
DATA_DIR.mkdir(exist_ok=True)

def get_db() -> Database:
    db = Database(DATA_DIR / "pubebook.db")
    db.enable_wal()
    return db

@asynccontextmanager
async def lifespan(app: FastAPI):
    db = get_db()
    init_schema(db)
    app.state.db = db
    yield

app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")
```

**Key:** `app.state.db` is set once in lifespan; routes access via `request.app.state.db`.

**Auto-sync startup check (D-09):** Add inside `lifespan` after `init_schema(db)`. Read `settings["auto_sync_days"]` and `settings["last_synced_at"]`; if overdue, call `run_catalog_sync(queue)` as a background task.

---

### `config.py` (config)

**Source:** RESEARCH.md lines 648–661 (SE Subject Category Constants section) and lines 776–778 (Security section)

**Pattern — subject list + sort allowlist:**
```python
SE_SUBJECTS = [
    "adventure", "autobiography", "biography", "childrens", "comedy",
    "drama", "fantasy", "fiction", "horror", "memoir", "mystery",
    "nonfiction", "philosophy", "poetry", "satire", "science-fiction",
    "shorts", "spirituality", "travel",
]
SE_SUBJECT_LABELS = {
    "childrens": "Children's",
    "science-fiction": "Science Fiction",
    # others: title-case the slug value
}

VALID_SORT_COLUMNS = {"popularity", "reading_ease", "word_count", "pub_date", "title"}

PER_PAGE = 24  # Planner's choice (fits 2–3 col grid cleanly)
```

**Key:** 19 subjects, not ~30 (RESEARCH.md lines 513, 648–655). Sort allowlist prevents ORDER BY injection (RESEARCH.md lines 776–778).

---

### `db/schema.py` (model, CRUD)

**Source:** RESEARCH.md lines 600–641 (SQLite Schema Init section)

**Pattern — sqlite-utils table creation with `if_not_exists`:**
```python
from sqlite_utils import Database

def init_schema(db: Database):
    db["books"].create({
        "slug": str,          # PK — SE path e.g. "/ebooks/jane-austen/pride-and-prejudice"
        "title": str,
        "author": str,
        "description": str,   # Short (schema:description meta)
        "long_description": str,  # Long (<section id="description">)
        "word_count": int,
        "reading_ease": float,
        "language": str,
        "cover_url": str,
        "pub_date": str,
        "fetched_at": str,    # ISO datetime — resume-sync key (D-07)
    }, pk="slug", if_not_exists=True)

    db["reading_history"].create({
        "book_slug": str,     # FK → books.slug
        "started_at": str,
        "last_read_at": str,
        "progress_pct": float,
        "completed": int,     # 0/1
    }, pk="book_slug", if_not_exists=True)

    db["subjects"].create({
        "book_slug": str,
        "subject": str,
    }, pk=("book_slug", "subject"), if_not_exists=True)

    db["settings"].create({
        "key": str,
        "value": str,
    }, pk="key", if_not_exists=True)
```

**Critical:** Use `reading_history` table (not a `read` flag on `books`). The CAT-04 filter join is: `LEFT JOIN reading_history rh ON b.slug = rh.book_slug WHERE (rh.completed IS NULL OR rh.completed = 0)`. See RESEARCH.md lines 619–644 for the schema conflict note.

**Indexes to add after table creation:** Index `books.reading_ease`, `books.word_count`, `books.pub_date`, `books.title` for CAT-03 sort performance.

---

### `db/queries.py` (utility, CRUD)

**Source:** RESEARCH.md lines 461–474 (Pattern 6 — paginated AND-filter SQL)

**Pattern — parameterized paginated query with AND subject filter:**
```python
from sqlite_utils import Database

def get_books(db: Database, tags: list[str], sort: str, page: int, per_page: int,
              unread_only: bool = False):
    sort_column = sort if sort in VALID_SORT_COLUMNS else "popularity"
    params = []
    where_clause = "1=1"

    if tags:
        placeholders = ",".join(["?" for _ in tags])
        where_clause += f"""
            AND b.slug IN (
                SELECT book_slug FROM subjects
                WHERE subject IN ({placeholders})
                GROUP BY book_slug
                HAVING COUNT(DISTINCT subject) = ?
            )
        """
        params.extend(tags)
        params.append(len(tags))

    if unread_only:
        where_clause += """
            AND (rh.completed IS NULL OR rh.completed = 0)
        """

    rows = list(db.execute(f"""
        SELECT b.*
        FROM books b
        LEFT JOIN reading_history rh ON b.slug = rh.book_slug
        WHERE {where_clause}
        ORDER BY {sort_column}
        LIMIT ? OFFSET ?
    """, params + [per_page, (page - 1) * per_page]).fetchall())

    total = ...  # COUNT(*) with same WHERE, no LIMIT
    return rows, total
```

**Key:** `HAVING COUNT(DISTINCT subject) = N` enforces AND logic (D-13). Never interpolate `sort_column` from user input — always pass through `VALID_SORT_COLUMNS` allowlist first.

---

### `scraper/catalog.py` (service, batch)

**Source:** RESEARCH.md lines 243–255 (Pattern 1 — SE listing page scrape)

**Pattern — paginated listing scrape with RDFa extraction:**
```python
import httpx
from bs4 import BeautifulSoup

SE_BASE = "https://standardebooks.org"
HEADERS = {"User-Agent": "pubEbook/1.0 (personal local tool; contact: your@email.com)"}

async def fetch_listing_page(client: httpx.AsyncClient, page_num: int) -> list[dict]:
    url = f"{SE_BASE}/ebooks?sort=popularity&per-page=48&page={page_num}"
    resp = await client.get(url)
    soup = BeautifulSoup(resp.text, "lxml")
    books = []
    for book_el in soup.find_all(attrs={"typeof": "schema:Book"}):
        href = book_el.get("about")
        # CRITICAL: skip honeypot links (RESEARCH.md Pitfall 1, lines 519–527)
        if href and "/honeypot" in href:
            continue
        slug = href
        title = book_el.find(attrs={"property": "schema:name"}).get_text()
        author_el = book_el.find(attrs={"typeof": "schema:Person"})
        author = author_el.find(attrs={"property": "schema:name"}).get_text() if author_el else None
        cover_img = book_el.find("img", attrs={"property": "schema:image"})
        cover_url = cover_img.get("src") if cover_img else None
        books.append({"slug": slug, "title": title, "author": author, "cover_url": cover_url})
    return books
```

**Key:** Use `await asyncio.sleep(1.0)` between requests — NOT `time.sleep()` (RESEARCH.md Pitfall 2, lines 525–529). Honeypot filter is mandatory (RESEARCH.md Pitfall 1, lines 519–524). Dynamic pagination: detect total pages from listing rather than hardcoding 31.

---

### `scraper/detail.py` (service, batch)

**Source:** RESEARCH.md lines 263–301 (Pattern 2 — individual book detail scrape)

**Pattern — null-safe RDFa + structured HTML extraction:**
```python
import re
from bs4 import BeautifulSoup

def parse_detail_page(html: str, slug: str) -> dict:
    soup = BeautifulSoup(html, "lxml")

    short_desc_tag = soup.find("meta", attrs={"property": "schema:description"})
    short_desc = short_desc_tag.get("content") if short_desc_tag else None

    word_count_tag = soup.find("meta", attrs={"property": "schema:wordCount"})
    word_count = int(word_count_tag.get("content")) if word_count_tag else None

    pub_date_tag = soup.find("meta", attrs={"property": "schema:datePublished"})
    pub_date = pub_date_tag.get("content") if pub_date_tag else None

    desc_section = soup.find("section", id="description")
    long_desc = desc_section.find("p").get_text(strip=True) if desc_section else None

    reading_ease = None
    ease_aside = soup.find("aside", id="reading-ease")
    if ease_aside:
        m = re.search(r"reading ease of ([\d.]+)", ease_aside.get_text())
        reading_ease = float(m.group(1)) if m else None

    subjects = []
    tags_ul = soup.find("ul", class_="tags")
    if tags_ul:
        subjects = [a.get_text(strip=True) for a in tags_ul.find_all("a")]

    return {
        "slug": slug,
        "description": short_desc,
        "long_description": long_desc,
        "word_count": word_count,
        "reading_ease": reading_ease,
        "pub_date": pub_date,
        "subjects": subjects,
    }
```

**Key:** All fields must be null-safe (RESEARCH.md Assumption A3, line 698). `subjects` returned as list for separate upsert into `subjects` table.

---

### `routes/books.py` (controller, request-response)

**Source:** RESEARCH.md lines 398–427 (Pattern 5 — HX-Request partial detection)

**Pattern — full-page vs partial response + sort allowlist:**
```python
from typing import Annotated
from fastapi import Header, Query, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="templates")

@router.get("/books", response_class=HTMLResponse)
async def books_page(
    request: Request,
    tags: list[str] = Query(default=[], alias="tags[]"),
    sort: str = "popularity",
    page: int = 1,
    unread_only: bool = False,
    hx_request: Annotated[str | None, Header()] = None,
):
    sort = sort if sort in VALID_SORT_COLUMNS else "popularity"
    db = request.app.state.db
    books, total = get_books(db, tags=tags, sort=sort, page=page,
                             per_page=PER_PAGE, unread_only=unread_only)
    context = {
        "request": request,
        "books": books,
        "total": total,
        "page": page,
        "per_page": PER_PAGE,
        "sort": sort,
        "selected_subjects": tags,
        "all_subjects": SE_SUBJECTS,
        "unread_only": unread_only,
    }
    if hx_request:
        return templates.TemplateResponse("books/list_partial.html", context)
    return templates.TemplateResponse("books/list.html", context)

@router.get("/books/{slug:path}", response_class=HTMLResponse)
async def book_detail(request: Request, slug: str):
    db = request.app.state.db
    book = db["books"].get(f"/{slug}")  # slug from URL, prepend /
    subjects = list(db["subjects"].rows_where("book_slug = ?", [book["slug"]]))
    return templates.TemplateResponse("books/detail.html", {
        "request": request, "book": book, "subjects": subjects
    })
```

**Key:** `alias="tags[]"` maps URL `?tags[]=fiction` to `tags` list param. `HX-Request` header check for partial vs full render.

---

### `routes/sync.py` (controller, event-driven / streaming)

**Source:** RESEARCH.md lines 311–355 (Pattern 3 — BackgroundTask + Queue + SSE)

**Pattern — POST start + GET SSE stream:**
```python
import asyncio
import uuid
from collections.abc import AsyncIterable
from fastapi import BackgroundTasks, Request
from fastapi.sse import EventSourceResponse, ServerSentEvent

sync_queues: dict[str, asyncio.Queue] = {}

@router.post("/sync/start")
async def start_sync(request: Request, background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    # Create queue INSIDE the route handler (not at module level) — Pitfall 3
    queue: asyncio.Queue = asyncio.Queue()
    sync_queues[task_id] = queue
    db = request.app.state.db
    background_tasks.add_task(run_catalog_sync, queue, db)
    return {"task_id": task_id}

@router.get("/sync/stream/{task_id}")
async def sync_stream(task_id: str) -> EventSourceResponse:
    async def event_generator() -> AsyncIterable[ServerSentEvent]:
        queue = sync_queues.get(task_id)
        if not queue:
            yield ServerSentEvent(data="<p>Error: sync not found</p>", event="log")
            return
        while True:
            msg = await queue.get()
            if msg is None:
                yield ServerSentEvent(data="<p>Sync complete.</p>", event="log")
                yield ServerSentEvent(data="", event="sync-done")
                del sync_queues[task_id]
                break
            yield ServerSentEvent(data=f"<p>{msg}</p>", event="log")
    return EventSourceResponse(event_generator())
```

**Key:** Queue created inside route handler (not module level) — see RESEARCH.md Pitfall 3 (lines 532–535). Use `from fastapi.sse import EventSourceResponse, ServerSentEvent` — NOT sse-starlette (RESEARCH.md Pitfall 7, lines 555–559). Use `await asyncio.sleep(1.0)` in `run_catalog_sync` — NOT `time.sleep()` (RESEARCH.md Pitfall 2).

---

### `routes/settings.py` (controller, request-response)

**Source:** RESEARCH.md Pattern 5 structure (lines 398–427) — same controller shape as books.py but for a simple form POST.

**Pattern — GET form page + POST setting write:**
```python
@router.get("/settings", response_class=HTMLResponse)
async def settings_page(request: Request):
    db = request.app.state.db
    auto_sync_days = db["settings"].get("auto_sync_days")["value"] if "auto_sync_days" in db["settings"] else "7"
    return templates.TemplateResponse("settings/index.html", {
        "request": request, "auto_sync_days": auto_sync_days
    })

@router.post("/settings/autosync")
async def save_autosync(request: Request, auto_sync_days: int = Form(...)):
    db = request.app.state.db
    db["settings"].upsert({"key": "auto_sync_days", "value": str(auto_sync_days)}, pk="key")
    return RedirectResponse("/settings", status_code=303)
```

---

### `templates/base.html` (template, request-response)

**Source:** RESEARCH.md lines 358–368 (Pattern 3 HTMX HTML), lines 107–110 (Standard Stack CDN URLs)

**Pattern — CDN script includes in correct order:**
```html
<!-- HTMX core MUST load before extension -->
<script src="https://unpkg.com/htmx.org@2.0.4"></script>
<!-- SSE extension loaded separately — HTMX 2.x removed built-in SSE (Pitfall 4) -->
<script src="https://cdn.jsdelivr.net/npm/htmx-ext-sse@2.2.4"></script>
<!-- pretext scaffold per D-18 — no Phase 1 API calls; actual usage deferred to Phase 2 -->
<script src="https://unpkg.com/@chenglou/pretext@0.0.7/dist/pretext.js"></script>
```

**Key:** SSE extension must load AFTER htmx core (RESEARCH.md Pitfall 4, lines 537–541). pretext CDN included as scaffold per D-18 but no `prepare()`/`layout()` calls in Phase 1 (RESEARCH.md pretext Deferral section, lines 683–688).

---

### `templates/books/list.html` (template, request-response)

**Source:** RESEARCH.md lines 376–392 (Pattern 4 — subject chip HTML)

**Pattern — subject chip row + book grid container:**
```html
<div id="subject-chips">
  {% for subject in all_subjects %}
  <button class="chip {% if subject in selected_subjects %}active{% endif %}"
          hx-get="/books?{% for s in selected_toggle(subject) %}tags[]={{ s }}&{% endfor %}sort={{ sort }}"
          hx-target="#book-grid-container"
          hx-swap="innerHTML"
          hx-push-url="true">
    {{ subject_label(subject) }}
  </button>
  {% endfor %}
</div>

<div id="book-grid-container">
  {% include "books/list_partial.html" %}
</div>
```

**Key:** `hx-push-url="true"` keeps the browser URL in sync with filter state. `selected_toggle(subject)` is a Jinja2 custom filter/function that returns the new selected-subjects list with the clicked subject toggled.

---

### `templates/books/list_partial.html` (template, request-response)

**Source:** RESEARCH.md Pattern 5 (lines 423–427) — the partial is the swap target for chip clicks and pagination.

**Pattern — book grid + pagination controls (HTMX swap target):**
```html
<!-- This is the swap target: hx-target="#book-grid-container" -->
<div class="book-grid">
  {% for book in books %}
  <a href="/books/{{ book.slug[1:] }}" class="book-card">
    <img src="{{ book.cover_url }}" alt="{{ book.title }}">
    <h3>{{ book.title }}</h3>
    <p>{{ book.author }}</p>
  </a>
  {% endfor %}
</div>

<!-- Pagination controls also use hx-get to swap this partial -->
{% if total > per_page %}
<div class="pagination">
  {% if page > 1 %}
  <button hx-get="/books?page={{ page - 1 }}&sort={{ sort }}{% for s in selected_subjects %}&tags[]={{ s }}{% endfor %}"
          hx-target="#book-grid-container" hx-swap="innerHTML" hx-push-url="true">
    Prev
  </button>
  {% endif %}
  <span>Page {{ page }} of {{ (total // per_page) + 1 }}</span>
  {% if page * per_page < total %}
  <button hx-get="/books?page={{ page + 1 }}&sort={{ sort }}{% for s in selected_subjects %}&tags[]={{ s }}{% endfor %}"
          hx-target="#book-grid-container" hx-swap="innerHTML" hx-push-url="true">
    Next
  </button>
  {% endif %}
</div>
{% endif %}
```

---

### `templates/sync/log.html` (template, streaming)

**Source:** RESEARCH.md lines 358–368 (Pattern 3 HTMX SSE HTML)

**Pattern — SSE log div:**
```html
<form hx-post="/sync/start" hx-target="#sync-trigger-area" hx-swap="outerHTML">
  <button type="submit">Sync Catalog</button>
</form>

<!-- After POST returns task_id, render this area -->
<div id="sync-log"
     hx-ext="sse"
     sse-connect="/sync/stream/{{ task_id }}"
     sse-swap="log"
     hx-swap="beforeend"
     sse-close="sync-done">
</div>
```

**Key:** `sse-swap="log"` matches the `event="log"` name in `ServerSentEvent`. `sse-close="sync-done"` closes connection when server sends `event="sync-done"`. Extension attributes use `sse-*` prefix in HTMX 2.x, not `hx-sse-*` (RESEARCH.md State of the Art, lines 667–676).

---

## Shared Patterns

### Sort Parameter Allowlist (SQL injection prevention)
**Source:** RESEARCH.md lines 776–778 (Security section)
**Apply to:** `routes/books.py` sort param, `db/queries.py` ORDER BY construction
```python
VALID_SORT_COLUMNS = {"popularity", "reading_ease", "word_count", "pub_date", "title"}
sort_column = sort if sort in VALID_SORT_COLUMNS else "popularity"
```

### asyncio.sleep Rate Throttle (event loop safety)
**Source:** RESEARCH.md lines 479–480 (Anti-Patterns), Pitfall 2 (lines 525–529)
**Apply to:** `scraper/catalog.py`, `scraper/detail.py`, `routes/sync.py` background task
```python
# CORRECT — inside async function:
await asyncio.sleep(1.0)
# WRONG — blocks event loop, server becomes unresponsive:
# time.sleep(1.0)
```

### Parameterized SQL (SQL injection prevention)
**Source:** RESEARCH.md lines 462–474 (Pattern 6), Security section lines 763–765
**Apply to:** `db/queries.py`, any raw `db.execute()` call
```python
# Always parameterize — never f-string user input into SQL
db.execute("SELECT * FROM books WHERE slug = ?", [slug])
# NOT: f"SELECT * FROM books WHERE slug = '{slug}'"
```

### Honeypot Link Filter
**Source:** RESEARCH.md Pitfall 1 (lines 519–524)
**Apply to:** `scraper/catalog.py`, `scraper/detail.py`
```python
# Skip any href containing /honeypot before following
if href and "/honeypot" in href:
    continue
```

### asyncio.Queue Creation Location
**Source:** RESEARCH.md Pitfall 3 (lines 532–535)
**Apply to:** `routes/sync.py`
```python
# CORRECT — create inside route handler (running event loop):
@router.post("/sync/start")
async def start_sync(...):
    queue: asyncio.Queue = asyncio.Queue()  # created here
# WRONG — at module level (no running event loop at import time):
# sync_queue = asyncio.Queue()
```

### DB Access via app.state
**Source:** RESEARCH.md Walking Skeleton (lines 589–595)
**Apply to:** All route files
```python
# Access DB from any route handler via:
db = request.app.state.db
```

### HX-Request Partial Detection
**Source:** RESEARCH.md Pattern 5 (lines 397–427)
**Apply to:** `routes/books.py` (and any future route with HTMX partials)
```python
hx_request: Annotated[str | None, Header()] = None
# ...
if hx_request:
    return templates.TemplateResponse("books/list_partial.html", context)
return templates.TemplateResponse("books/list.html", context)
```

---

## No Analog Found

All files have no codebase analog — this is a greenfield project. Planner should use RESEARCH.md patterns (cited above) as the implementation reference.

| File | Role | Data Flow | Reason |
|------|------|-----------|--------|
| All 17 files | various | various | Greenfield codebase — only `CLAUDE.md` exists outside `.planning/`. RESEARCH.md patterns are the definitive reference. |

Notable files with no RESEARCH.md pattern either (use UI-SPEC + decisions):
| File | Reason |
|------|--------|
| `templates/books/detail.html` | Detail page layout (D-14–D-17) is specified in CONTEXT.md + UI-SPEC; no code pattern needed — hero layout with cover, metadata fields, disabled Read button, clickable subject chips |
| `templates/settings/index.html` | Minimal auto-sync interval form (D-09); single `<input type="number">` + submit; no pattern needed |
| `static/css/app.css` | Editorial CSS for card grid, chip row, hero layout — net-new design work per D-01, UI-SPEC |
| `static/js/` | Minimal JS scaffold; no Phase 1 feature requires custom JS beyond HTMX |

---

## Discrepancies to Carry Forward

These RESEARCH.md findings affect planning decisions:

1. **Catalog size:** ~1,488 books (not ~600). Sync loop must use dynamic pagination count, not a hardcoded 31. D-06 format string should read "Syncing book N/~1,488" or use a dynamic total. (RESEARCH.md lines 506–512)

2. **Subject count:** 19 categories (not ~30). Chip row CSS should size for 19 chips. (RESEARCH.md lines 513, 648)

3. **pretext:** Scaffold CDN include in `base.html` only. No `prepare()`/`layout()` calls in Phase 1. First use is Phase 2 reader. (RESEARCH.md lines 683–688)

4. **CAT-04 schema:** Use `reading_history` table with LEFT JOIN + `completed` flag. Do NOT add `read: int` to `books` table. (RESEARCH.md lines 619–644)

---

## Metadata

**Analog search scope:** Full project tree (`/home/nacs/Documents/git/pubEbook`)
**Files scanned:** 1 source file found outside `.planning/` (`CLAUDE.md` — config only, no code patterns)
**Pattern source:** RESEARCH.md (`.planning/phases/01-catalog-foundation/01-RESEARCH.md`) — Patterns 1–6 and code examples
**Pattern extraction date:** 2026-05-26
