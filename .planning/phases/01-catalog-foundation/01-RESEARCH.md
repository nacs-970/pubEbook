# Phase 1: Catalog Foundation - Research

**Researched:** 2026-05-26
**Domain:** SE HTML scraping, FastAPI/Jinja2/HTMX patterns, SQLite schema design, walking skeleton scaffolding
**Confidence:** HIGH (core stack, scraping targets, SSE pattern) / MEDIUM (pretext deferral, catalog count discrepancy)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** Card grid layout (2-3 columns). Editorial visual style.
- **D-02:** Cards show cover image + title + author only. Word count, reading ease, and subjects live on the detail page.
- **D-03:** Pagination (not infinite scroll). Target ~24-36 books per page.
- **D-04:** Default sort: SE catalog order (popularity/curation). User can sort by reading ease, word count, publication date, or title.
- **D-05:** Sync triggered via UI button and CLI. Both call the same FastAPI sync endpoint.
- **D-06:** Live log stream during sync (HTMX SSE or polling). Format: "Syncing book 47/600 — [Title]..."
- **D-07:** Resume sync on failure. Track `fetched_at` per book; only re-fetch stale/missing books.
- **D-08:** No auto-trigger on empty DB. Sync is always manually initiated.
- **D-09:** Auto-sync interval setting on settings page. App checks on startup if overdue.
- **D-10:** Tag chip/pills UI, horizontally scrollable above book grid.
- **D-11:** Multi-select subject chips.
- **D-12:** All SE subject categories as chips; row is horizontally scrollable. No "More..." expander.
- **D-13:** AND logic for multiple selected subjects.
- **D-14:** Hero layout on detail page. Large cover at top.
- **D-15:** "Read" button disabled, labeled "Coming soon."
- **D-16:** Detail page metadata: full description, all subject tags, word count, reading ease, author info, link to SE site.
- **D-17:** Subject chips on detail page are clickable — navigate to browse filtered by that subject.
- **D-18:** Use pretext (https://github.com/chenglou/pretext) for all text measurement/layout throughout the app.

### Claude's Discretion

- Page size (24 or 36 per page) — planner chooses what fits the grid cleanly.
- SSE vs polling for live sync log — whichever is simpler with HTMX 2.x.
- Exact settings page design for auto-sync interval.

### Deferred Ideas (OUT OF SCOPE)

- Cold-start seed flow UI (REC-V2-01)
- Rate-on-finish prompt (READ-V2-01)

</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| CAT-01 | App syncs SE catalog (~600 books) on demand, storing title, author, description, subjects, word count, reading ease, and cover URL in SQLite | SE HTML scraping verified; RDFa + `<section id="description">` targets confirmed; `schema:wordCount` and reading ease in `<aside id="reading-ease">` |
| CAT-02 | User can browse all books filtered by SE subject category | 19 SE filter categories confirmed live; `tags[]` URL param pattern verified |
| CAT-03 | User can sort books by reading ease, length, publication date, and title | SE sort values: `reading-ease`, `length`, `popularity`; SQLite `ORDER BY` with indexed columns |
| CAT-04 | User can toggle "not yet read" to hide finished books | Requires `reading_history` table (or `read` flag on `books`); HTMX hx-get filter toggle |
| CAT-05 | User can view book detail page with full description, subject tags, word count, reading ease score, and author info | All fields confirmed in SE HTML; description in `<section id="description">`, subjects in `<ul class="tags">` |

</phase_requirements>

---

## Summary

Phase 1 builds the catalog foundation of pubEbook: scraping Standard Ebooks HTML to populate SQLite, then exposing a browsable/filterable/sortable book grid and a book detail page. The walking skeleton must prove the full vertical slice — scraper writes to DB, FastAPI reads from DB, Jinja2 renders HTML, HTMX drives live sync progress and subject filtering.

**Critical discrepancy from planning docs:** The SE catalog has ~1,488 books (31 pages × 48/page, confirmed by live count on 2026-05-26), not ~600 as stated in CONTEXT.md, ARCHITECTURE.md, and the phase description. Sync at 1 req/s takes ~25 minutes, not ~10. The planner must decide whether to update the project count assumption or investigate further. CAT-01 and D-06 reference "~600 books" — this number should be confirmed before the sync format string is hardcoded.

**Subject category discrepancy:** CONTEXT.md D-12 references "all ~30 SE categories." The live catalog filter shows 19 distinct categories (plus "All"). ARCHITECTURE.md references "~30" SE categories. The actual count is 19, not ~30. This affects subject chip UI sizing estimates.

**pretext deferral:** D-18 mandates pretext globally but there is no Phase 1 capability that requires browser-side text measurement. pretext v0.0.7 is pre-1.0 and browser-only (Canvas API); server-side support is marked as eventual on the GitHub README. The planner should scaffold pretext CDN/npm install in the walking skeleton, but defer actual integration until Phase 2 (reader UI), where line-height and reading-pane measurement are genuinely needed.

**Primary recommendation:** Use FastAPI BackgroundTask + asyncio.Queue + SSE (FastAPI 0.136 native EventSourceResponse) for sync progress. Use BeautifulSoup4 + lxml for HTML scraping. sqlite-utils for all DB operations. HTMX 2.0.4 + htmx-ext-sse 2.2.4 for live log stream.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| Catalog scraping (CAT-01) | API / Backend (FastAPI BackgroundTask) | Database (SQLite) | Heavy I/O, not user-visible during execution; runs as background task |
| Book browse + filter + sort (CAT-02, CAT-03) | Frontend Server (Jinja2 SSR + HTMX partials) | Database (SQLite) | Server renders HTML; HTMX swaps in filtered/sorted list without page reload |
| "Not yet read" toggle (CAT-04) | Frontend Server (Jinja2 SSR + HTMX) | Database (SQLite) | Filter state lives in URL params or session; server renders filtered result |
| Book detail page (CAT-05) | Frontend Server (Jinja2 SSR) | Database (SQLite) | Full page render; no client-side data fetching needed |
| Sync progress live stream (D-06) | API / Backend (FastAPI SSE endpoint) | Browser / Client (HTMX SSE extension) | Server pushes log events; HTMX appends HTML lines to log div |
| Subject filter chip UI (D-10–D-13) | Browser / Client (HTMX hx-get) | Frontend Server (Jinja2 partial) | Chip click triggers GET with updated tags[] params; server returns book grid partial |
| Auto-sync interval settings (D-09) | API / Backend (FastAPI POST) + Frontend Server | Database (SQLite settings table) | User sets interval in UI; stored in DB; checked on app startup |

---

## Standard Stack

### Core (Phase 1 Only)

| Library | Version | Purpose | Why Standard |
|---------|---------|---------|--------------|
| fastapi | 0.136.3 | Web framework, routing, SSE | Project decision; natively includes EventSourceResponse for SSE [VERIFIED: PyPI] |
| jinja2 | 3.x (bundled with fastapi[standard]) | Server-side HTML templates | Project decision; zero build step [ASSUMED - bundled version not pinned] |
| sqlite-utils | 3.39 | SQLite ORM-lite: upsert, pagination, WAL mode | Project decision; Simon Willison library, mature, CLI included [VERIFIED: PyPI] |
| httpx | 0.28.1 | HTTP client for SE scraping | Project decision; async-capable, same package doubles as FastAPI test client [VERIFIED: PyPI] |
| beautifulsoup4 | 4.14.3 | HTML parsing for SE pages (RDFa extraction) | Standard Python scraping library; lxml parser available [VERIFIED: PyPI] |
| lxml | 6.1.1 | HTML parser backend for BeautifulSoup | Faster than html.parser; already installed on this system [VERIFIED: PyPI] |

### Frontend (CDN, No Install)

| Asset | Version | Purpose | CDN URL |
|-------|---------|---------|---------|
| htmx.org | 2.0.4 | Partial HTML updates, SSE attribute hooks | `https://unpkg.com/htmx.org@2.0.4` (project decision) |
| htmx-ext-sse | 2.2.4 | SSE extension for HTMX 2.x (separate from core) | `https://cdn.jsdelivr.net/npm/htmx-ext-sse@2.2.4` [VERIFIED: npm registry (npm view)] |
| @chenglou/pretext | 0.0.7 | Text measurement (Phase 2+) — scaffold only in Phase 1 | `npm install @chenglou/pretext` (v0.0.7 is pre-1.0; defer actual usage to Phase 2) [VERIFIED: npm registry (npm view)] |

### Deferred to Later Phases

| Library | Phase | Purpose |
|---------|-------|---------|
| sentence-transformers | Phase 3 | Semantic embeddings for recommendations |
| scikit-learn | Phase 3 | TF-IDF as supplemental signal |

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| BeautifulSoup4+lxml | extruct | extruct gives structured RDFa parsing with one call; but BS4 is sufficient for SE's simple RDFa meta tags and the `<section id="description">` content |
| FastAPI native SSE | sse-starlette (third party) | FastAPI 0.135+ includes EventSourceResponse natively — sse-starlette is now unnecessary |
| asyncio.Queue for sync progress | global dict polling | Queue is cleaner async pattern; polling requires client-side timer and round-trips |
| HTMX SSE extension | HTMX polling (`hx-trigger="every 2s"`) | SSE is simpler for log stream (no timer management); polling is acceptable fallback if SSE extension CDN fails |

**Installation (backend):**
```bash
pip install "fastapi[standard]" sqlite-utils "httpx[asyncio]" beautifulsoup4 lxml
```

**Version verification results (all confirmed against PyPI 2026-05-26):**
- fastapi: 0.136.3 (installed and current)
- sqlite-utils: 3.39 (installed and current)
- httpx: 0.28.1 (installed, 0.28.1 is current)
- beautifulsoup4: 4.14.3 (installed, 4.14.3 is current)
- lxml: 6.1.1 (installed, 6.1.1 is current)

---

## Package Legitimacy Audit

> slopcheck was not installable in this environment — all packages below are tagged [ASSUMED] regardless of PyPI confirmation. Planner must add `checkpoint:human-verify` before each install task.

*Note: The packages below are well-established, maintained projects from known authors with multi-year histories. The [ASSUMED] tag reflects the protocol requirement (slopcheck unavailable), not any actual concern about legitimacy.*

| Package | Registry | Age (est.) | Downloads | Source Repo | slopcheck | Disposition |
|---------|----------|-----------|-----------|-------------|-----------|-------------|
| fastapi | PyPI | 6+ yrs | Very high | github.com/fastapi/fastapi | [ASSUMED] | Approved (pending human-verify) |
| sqlite-utils | PyPI | 6+ yrs | High | github.com/simonw/sqlite-utils | [ASSUMED] | Approved (pending human-verify) |
| httpx | PyPI | 5+ yrs | Very high | github.com/encode/httpx | [ASSUMED] | Approved (pending human-verify) |
| beautifulsoup4 | PyPI | 10+ yrs | Very high | crummy.com/software/BeautifulSoup | [ASSUMED] | Approved (pending human-verify) |
| lxml | PyPI | 15+ yrs | Very high | lxml.de | [ASSUMED] | Approved (pending human-verify) |
| htmx-ext-sse | npm | 3+ yrs | Moderate | github.com/bigskysoftware/htmx-extensions | [ASSUMED] | Approved (pending human-verify) |
| @chenglou/pretext | npm | ~1 yr | Low (pre-1.0) | github.com/chenglou/pretext | [ASSUMED] | Scaffold only; actual use deferred Phase 2 |

**Packages removed due to slopcheck [SLOP] verdict:** none
**Packages flagged as suspicious [SUS]:** none identified, but @chenglou/pretext is pre-1.0 (v0.0.7) — treat as experimental scaffold

*slopcheck was unavailable at research time. All packages above are tagged [ASSUMED]; planner must gate each install behind a `checkpoint:human-verify` task.*

---

## Architecture Patterns

### System Architecture Diagram

```
User Browser
     │
     │  GET /books?tags[]=fiction&sort=reading-ease&page=2
     │  (HTMX hx-get on chip click, sort change, page nav)
     ▼
FastAPI Web Layer
     ├── GET  /books                → Jinja2 full page render (books list)
     ├── GET  /books/partial        → Jinja2 partial render (HTMX swap target)
     ├── GET  /books/{slug}         → Jinja2 full page render (detail)
     ├── POST /sync/start           → Start BackgroundTask, return task_id
     ├── GET  /sync/stream/{id}     → SSE EventSourceResponse (log stream)
     ├── POST /settings/autosync    → Write auto-sync interval to DB
     └── GET  /                     → Redirect to /books (Phase 1)
          │
          ▼
     BackgroundTask (asyncio)
          │ SE HTML scraping (httpx + BeautifulSoup4)
          │ 1 req/s throttle with asyncio.sleep(1.0)
          │ Progress → asyncio.Queue
          │
          ▼
     SQLite (sqlite-utils)
          │ WAL mode, single file: data/pubebook.db
          ├── books table    (upsert by SE slug)
          ├── subjects table (upsert by book_id + subject)
          └── settings table (key/value: auto_sync_days, last_synced_at)
```

### Recommended Project Structure

```
pubEbook/
├── main.py                  # FastAPI app, lifespan, StaticFiles mount
├── config.py                # DB path, settings constants
├── db/
│   ├── schema.py            # Table definitions, db init, WAL enable
│   └── queries.py           # Reusable query functions (get_books, get_book)
├── scraper/
│   ├── catalog.py           # Listing page scraper (paginated fetch)
│   └── detail.py            # Individual book page scraper (metadata extract)
├── routes/
│   ├── books.py             # /books, /books/{slug} routes
│   ├── sync.py              # /sync/start, /sync/stream/{id} routes
│   └── settings.py          # /settings routes
├── templates/
│   ├── base.html            # Base layout: nav, HTMX CDN, htmx-ext-sse CDN
│   ├── books/
│   │   ├── list.html        # Full page: subject chips + book grid + pagination
│   │   ├── list_partial.html # HTMX swap target: book grid + pagination only
│   │   └── detail.html      # Full page: hero cover, metadata
│   ├── sync/
│   │   └── log.html         # Sync trigger button + SSE log div
│   └── settings/
│       └── index.html       # Auto-sync interval form
├── static/
│   ├── css/
│   │   └── app.css          # Editorial CSS, card grid, chip UI
│   └── js/                  # Minimal JS if needed (Alpine.js fallback)
└── data/
    └── pubebook.db          # SQLite database (gitignored)
```

### Pattern 1: SE HTML Scraping (catalog listing page)

**What:** GET `https://standardebooks.org/ebooks?sort=popularity&per-page=48&page=N`, parse book entries with BeautifulSoup4 lxml parser.

**SE catalog URL parameters (verified 2026-05-26):**
- `sort`: `default` | `author-alpha` | `reading-ease` | `length` | `popularity`
- `per-page`: `12` | `24` | `48`
- `page`: integer (31 pages at 48/page = ~1,488 books)
- `tags[]`: multi-value, e.g. `?tags[]=fiction&tags[]=adventure`

**RDFa targets on listing page (verified):**
```python
# Source: live fetch of standardebooks.org/ebooks (2026-05-26)
from bs4 import BeautifulSoup

soup = BeautifulSoup(html, "lxml")
for book_el in soup.find_all(attrs={"typeof": "schema:Book"}):
    slug = book_el.get("about")          # "/ebooks/jane-austen/pride-and-prejudice"
    title = book_el.find(attrs={"property": "schema:name"}).get_text()
    author = book_el.find(attrs={"typeof": "schema:Person"}).find(
        attrs={"property": "schema:name"}
    ).get_text()
    cover_img = book_el.find("img", attrs={"property": "schema:image"})
    cover_url = cover_img.get("src") if cover_img else None
```

### Pattern 2: SE HTML Scraping (individual book detail page)

**What:** GET `https://standardebooks.org{slug}`, extract all metadata fields.

**Metadata targets (verified via live fetch of Pride and Prejudice):**
```python
# Source: live fetch of standardebooks.org/ebooks/jane-austen/pride-and-prejudice (2026-05-26)
soup = BeautifulSoup(html, "lxml")

# Short description (schema:description meta tag)
short_desc_tag = soup.find("meta", attrs={"property": "schema:description"})
short_desc = short_desc_tag.get("content") if short_desc_tag else None

# Word count (schema:wordCount meta tag)
word_count_tag = soup.find("meta", attrs={"property": "schema:wordCount"})
word_count = int(word_count_tag.get("content")) if word_count_tag else None

# Publication date (schema:datePublished meta tag)
pub_date_tag = soup.find("meta", attrs={"property": "schema:datePublished"})
pub_date = pub_date_tag.get("content") if pub_date_tag else None  # "2014-05-25"

# Long description (<section id="description">)
desc_section = soup.find("section", id="description")
long_desc = desc_section.find("p").get_text(strip=True) if desc_section else None

# Reading ease (parsed from <aside id="reading-ease"> paragraph text)
# Format: "121,970 words (7 hours 24 minutes) with a reading ease of 60.95 (average difficulty)"
import re
ease_aside = soup.find("aside", id="reading-ease")
if ease_aside:
    ease_text = ease_aside.get_text()
    m = re.search(r"reading ease of ([\d.]+)", ease_text)
    reading_ease = float(m.group(1)) if m else None

# Subject tags (<ul class="tags"> <li><a href="/subjects/X">Tag</a></li>)
subjects = []
tags_ul = soup.find("ul", class_="tags")
if tags_ul:
    subjects = [a.get_text(strip=True) for a in tags_ul.find_all("a")]

# Author name and info
author_el = soup.find(attrs={"property": "schema:author"})
author_name = author_el.find(attrs={"property": "schema:name"}).get_text() if author_el else None
```

**Cover image URL pattern (verified):**
Format: `https://standardebooks.org/images/covers/{author-slug}_{title-slug}-{hash}-cover.jpg`
Use the `schema:image` `img` src from the detail page (or listing page) — the hash portion varies per book.

### Pattern 3: Sync Progress Stream (FastAPI BackgroundTask + asyncio.Queue + SSE)

**What:** POST /sync/start → starts BackgroundTask → returns task_id. GET /sync/stream/{task_id} → SSE endpoint reads from Queue, yields log lines. HTMX SSE extension appends each line to a `<div>`.

```python
# Source: FastAPI official docs (fastapi.tiangolo.com/tutorial/server-sent-events/) + background tasks pattern
import asyncio
from collections.abc import AsyncIterable
from fastapi import BackgroundTasks, FastAPI
from fastapi.sse import EventSourceResponse, ServerSentEvent

sync_queues: dict[str, asyncio.Queue] = {}

@app.post("/sync/start")
async def start_sync(background_tasks: BackgroundTasks):
    task_id = str(uuid.uuid4())
    queue: asyncio.Queue = asyncio.Queue()
    sync_queues[task_id] = queue
    background_tasks.add_task(run_catalog_sync, queue)
    return {"task_id": task_id}

async def run_catalog_sync(queue: asyncio.Queue):
    # httpx scraping loop — must use asyncio.sleep (not time.sleep)
    async with httpx.AsyncClient(headers={"User-Agent": "pubEbook/1.0"}) as client:
        for page_num in range(1, MAX_PAGES + 1):
            html = await client.get(f"https://standardebooks.org/ebooks?page={page_num}&per-page=48")
            books = parse_listing_page(html.text)
            for book in books:
                detail_html = await client.get(f"https://standardebooks.org{book['slug']}")
                metadata = parse_detail_page(detail_html.text)
                upsert_book(db, metadata)
                await queue.put(f"Syncing: {metadata['title']} ({book_count}/{total_count})")
                await asyncio.sleep(1.0)  # Polite rate limit: 1 req/s
    await queue.put(None)  # Signal completion

@app.get("/sync/stream/{task_id}", response_class=EventSourceResponse)
async def sync_stream(task_id: str) -> AsyncIterable[ServerSentEvent]:
    queue = sync_queues.get(task_id)
    if not queue:
        yield ServerSentEvent(data="<p>Error: sync not found</p>", event="log")
        return
    while True:
        msg = await queue.get()
        if msg is None:
            yield ServerSentEvent(data="<p>Sync complete.</p>", event="log")
            yield ServerSentEvent(data="", event="sync-done")  # triggers sse-close
            break
        yield ServerSentEvent(data=f"<p>{msg}</p>", event="log")
```

**HTMX SSE HTML (sync log area):**
```html
<!-- SSE extension loaded separately from core HTMX -->
<script src="https://cdn.jsdelivr.net/npm/htmx-ext-sse@2.2.4"></script>

<div id="sync-log"
     hx-ext="sse"
     sse-connect="/sync/stream/{{ task_id }}"
     sse-swap="log"
     hx-swap="beforeend"
     sse-close="sync-done">
</div>
```

### Pattern 4: Subject Filter with HTMX (chip click → partial swap)

**What:** Chip click triggers hx-get with updated tags[] query params; server returns book grid partial only; HTMX swaps it into the grid container.

```html
<!-- Chip row above book grid -->
<div id="subject-chips">
  {% for subject in all_subjects %}
  <button class="chip {% if subject in selected_subjects %}active{% endif %}"
          hx-get="/books/partial?{% for s in selected_toggle(subject) %}tags[]={{ s }}&{% endfor %}sort={{ current_sort }}"
          hx-target="#book-grid-container"
          hx-swap="innerHTML"
          hx-push-url="true">
    {{ subject }}
  </button>
  {% endfor %}
</div>

<div id="book-grid-container">
  {% include "books/list_partial.html" %}
</div>
```

### Pattern 5: FastAPI + Jinja2 Partial vs Full Page Detection

```python
# Source: testdriven.io/blog/fastapi-htmx (verified pattern)
from typing import Annotated
from fastapi import Header, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

templates = Jinja2Templates(directory="templates")

@app.get("/books", response_class=HTMLResponse)
async def books_page(
    request: Request,
    tags: list[str] = Query(default=[]),
    sort: str = "popularity",
    page: int = 1,
    hx_request: Annotated[str | None, Header()] = None,
):
    books, total = get_books(db, tags=tags, sort=sort, page=page, per_page=24)
    context = {
        "request": request,
        "books": books,
        "total": total,
        "page": page,
        "per_page": 24,
        "sort": sort,
        "selected_subjects": tags,
        "all_subjects": ALL_SUBJECTS,
    }
    if hx_request:
        # Return partial HTML for HTMX swap
        return templates.TemplateResponse("books/list_partial.html", context)
    return templates.TemplateResponse("books/list.html", context)
```

### Pattern 6: SQLite Schema (sqlite-utils upsert)

```python
# Source: sqlite-utils.datasette.io/en/stable/python-api.html (verified)
from sqlite_utils import Database

db = Database("data/pubebook.db")
db.enable_wal()

# Upsert a book (creates table on first run with inferred schema)
db["books"].upsert({
    "slug": "/ebooks/jane-austen/pride-and-prejudice",  # PRIMARY KEY
    "title": "Pride and Prejudice",
    "author": "Jane Austen",
    "description": "A Regency-era novel...",
    "long_description": "Pride and Prejudice may today...",
    "word_count": 121970,
    "reading_ease": 60.95,
    "language": "en-GB",
    "cover_url": "https://standardebooks.org/images/covers/...",
    "pub_date": "2014-05-25",
    "fetched_at": "2026-05-26T12:00:00Z",
}, pk="slug")

# Upsert subjects (many per book)
db["subjects"].upsert_all([
    {"book_slug": slug, "subject": s}
    for s in subjects
], pk=("book_slug", "subject"))

# Paginated query with AND subject filter
if subject_tags:
    placeholders = ",".join(["?" for _ in subject_tags])
    rows = list(db.execute(f"""
        SELECT b.*
        FROM books b
        WHERE b.slug IN (
            SELECT book_slug FROM subjects
            WHERE subject IN ({placeholders})
            GROUP BY book_slug
            HAVING COUNT(DISTINCT subject) = ?
        )
        ORDER BY {sort_column}
        LIMIT ? OFFSET ?
    """, subject_tags + [len(subject_tags), per_page, (page-1)*per_page]).fetchall())
```

### Anti-Patterns to Avoid

- **Do not call `time.sleep()` inside the async scrape loop** — blocks the FastAPI event loop. Use `await asyncio.sleep(1.0)`.
- **Do not use `BackgroundTasks.add_task()` with a synchronous function that does I/O** — wrap in `asyncio.to_thread()` or write as async.
- **Do not follow any link with `/honeypot` in the href** — SE bans IPs that hit this URL for 24 hours.
- **Do not hardcode `600` as the book count** — actual count is ~1,488; use a dynamic count from listing page pagination.
- **Do not return full page HTML for HTMX partial swap targets** — check `HX-Request` header and return the appropriate template.
- **Do not use `sse-starlette` package** — FastAPI 0.135+ includes `EventSourceResponse` natively; third-party SSE package is unnecessary.
- **Do not use sqlite3 directly for upserts** — `sqlite-utils` `.upsert()` handles INSERT OR REPLACE semantics correctly.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| HTML parsing / RDFa extraction | Custom regex parser | BeautifulSoup4 + lxml | Regex on HTML is fragile; BS4 handles malformed HTML, encoding, attribute traversal |
| SSE streaming in FastAPI | Custom StreamingResponse + manual SSE format | FastAPI native `EventSourceResponse` (0.135+) | Keep-alive pings, cache headers, Last-Event-ID resume — all handled automatically |
| Rate-limiting async scrape | Manual sleep loops | `await asyncio.sleep(1.0)` per request (simple) or `aiometer` (for parallel bounded) | asyncio.sleep is sufficient for serial 1-req/s; aiometer if parallel is ever needed |
| DB upsert logic | `INSERT OR REPLACE` + manual primary key check | `sqlite-utils.upsert()` | Handles partial updates correctly; `INSERT OR REPLACE` deletes+reinserts (lossy) |
| Pagination SQL | Custom OFFSET arithmetic | sqlite-utils `rows_where(limit=N, offset=M)` or raw parameterized SQL | Standard pattern; avoid manual string interpolation in SQL |
| Reading ease extraction from prose text | Complex NLP | Parse the `<aside id="reading-ease">` tag with regex `reading ease of ([\d.]+)` | SE already computes and displays the Flesch score — just read it |

**Key insight:** SE's structured HTML (schema.org RDFa + semantic `<aside>`/`<section>` IDs) makes metadata extraction far simpler than general web scraping. The data is already structured — don't overthink parsing.

---

## Discrepancies with Existing Planning Docs

**Catalog size:** CONTEXT.md, ARCHITECTURE.md, STACK.md, and the phase description all state "~600 books." Live SE catalog (2026-05-26) shows 31 pages × 48 books/page = approximately **1,488 books**. This is 2.5× the documented assumption. The planner must:
1. Update D-06 sync format string if hardcoded count is used
2. Adjust sync duration estimates (1 req/s → ~25 min sync, not ~10 min)
3. Consider whether the 48/page assumption is right — a single request with `per-page=48` confirms 31 pages

This discrepancy should be flagged for user confirmation — it may affect scraping strategy (pagination count) and UX copy.

**Subject category count:** D-12 references "all ~30 SE categories." ARCHITECTURE.md references "~30 broad SE-defined categories." Live SE catalog filter (2026-05-26) shows **19 distinct subject categories** (Adventure, Autobiography, Biography, Children's, Comedy, Drama, Fantasy, Fiction, Horror, Memoir, Mystery, Nonfiction, Philosophy, Poetry, Satire, Science Fiction, Shorts, Spirituality, Travel). The chip row design should plan for 19 chips, not 30.

---

## Common Pitfalls

### Pitfall 1: SE Honeypot Link
**What goes wrong:** Scraper follows `href="/honeypot"` anchor (CSS-hidden from humans) → IP banned for 24 hours.
**Why it happens:** Generic link-following scrapers don't check for honeypot paths; CSS `display:none` hides it from browsers but not from code that reads HTML.
**How to avoid:** Filter all `<a>` hrefs before following. Skip any href containing `/honeypot`. Check `visibility` or `display` CSS on anchor elements in listing pages.
**Warning signs:** Sync stops responding; 403 errors on subsequent requests.

### Pitfall 2: Blocking the Event Loop with time.sleep()
**What goes wrong:** Using `time.sleep(1.0)` inside an async FastAPI route or BackgroundTask async function → entire server becomes unresponsive during sync.
**Why it happens:** `time.sleep()` blocks the OS thread; FastAPI's async event loop cannot process other requests.
**How to avoid:** Always use `await asyncio.sleep(1.0)` inside async functions. If scraper is synchronous, run via `asyncio.to_thread()`.
**Warning signs:** App stops responding to all requests while sync is running.

### Pitfall 3: asyncio.Queue Created Before Event Loop
**What goes wrong:** `asyncio.Queue()` created at module import time (outside of async context) → queue is attached to the wrong event loop → `RuntimeError: no running event loop`.
**Why it happens:** Python 3.10+ requires Queue creation inside a running event loop.
**How to avoid:** Create queues inside route handlers or lifespan functions, not at module level.
**Warning signs:** `RuntimeError: no running event loop` on first sync request.

### Pitfall 4: HTMX SSE Extension Not Loaded
**What goes wrong:** `hx-ext="sse"` attribute has no effect; no SSE connection made; log div stays empty.
**Why it happens:** HTMX 2.x removed built-in SSE support — it's now a separate extension that must be loaded explicitly.
**How to avoid:** Load `htmx-ext-sse` script tag AFTER the core htmx script. Both must be present in base.html.
**Warning signs:** Browser console shows no EventSource connection; hx-ext="sse" silently fails.

### Pitfall 5: SE Cover Image URL Hash Changes
**What goes wrong:** Stored cover URL becomes 404 after SE updates their cover (the hash in the filename changes on re-release).
**Why it happens:** SE cover URLs include a content hash: `/images/covers/slug-{hash}-cover.jpg`. If SE updates the cover, the hash changes.
**How to avoid:** For Phase 1 this is acceptable (just store what we scrape); for a more robust solution, consider caching cover images locally. Flag in DB design: `cover_url` should be treated as mutable.
**Warning signs:** 404 errors on cover `<img>` tags; broken cover images in grid.

### Pitfall 6: Multi-Subject AND Filter SQL
**What goes wrong:** Books matching ANY selected subject are returned instead of ALL selected subjects.
**Why it happens:** Simple `WHERE subject IN (...)` returns books that have at least one matching subject.
**How to avoid:** Use `GROUP BY book_slug HAVING COUNT(DISTINCT subject) = N` pattern (shown in Pattern 6 above) to enforce AND logic.
**Warning signs:** Filtering for Adventure + Fiction shows books that are only Fiction.

### Pitfall 7: sse-starlette Import Error
**What goes wrong:** `from sse_starlette.sse import EventSourceResponse` → ImportError. Or sse_starlette version conflict with FastAPI 0.136.
**Why it happens:** Tutorials written before FastAPI 0.135 used sse-starlette as a third-party package. FastAPI now includes SSE natively.
**How to avoid:** Use `from fastapi.sse import EventSourceResponse, ServerSentEvent` — no third-party package needed.
**Warning signs:** ImportError on startup; pip install sse-starlette brings in conflicting Starlette version.

---

## Code Examples

### Walking Skeleton: Minimal FastAPI App

**Recommended thin-slice order (MVP walking skeleton):** The architecturally riskiest piece is the sync-to-DB path — if SE HTML scraping fails or the schema is wrong, nothing else works. The recommended first vertical slice is: scraper fetches 1 book page → upserts to SQLite → `/books` route reads from DB → Jinja2 renders one card. This proves the full pipeline (scrape → DB → FastAPI → Jinja2 → browser) with minimal code before expanding to the full 1,488-book sync. Do NOT start with the full sync — prototype on 20 books first (noted in STATE.md blockers).

```python
# Source: FastAPI official docs (fastapi.tiangolo.com) + project conventions
# main.py — minimal walking skeleton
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
    # Ensure tables exist on startup
    init_schema(db)
    app.state.db = db
    yield

app = FastAPI(lifespan=lifespan)
app.mount("/static", StaticFiles(directory="static"), name="static")
templates = Jinja2Templates(directory="templates")
```

### SQLite Schema Init

```python
# Source: sqlite-utils.datasette.io/en/stable/python-api.html
def init_schema(db: Database):
    db["books"].create({
        "slug": str,          # SE path slug, e.g. "/ebooks/jane-austen/pride-and-prejudice"
        "title": str,
        "author": str,
        "description": str,   # Short (from schema:description meta)
        "long_description": str,  # Long (from <section id="description">)
        "word_count": int,
        "reading_ease": float,
        "language": str,
        "cover_url": str,
        "pub_date": str,
        "fetched_at": str,    # ISO datetime — used for resume-sync (D-07)
    }, pk="slug", if_not_exists=True)

    # reading_history table — Phase 1 creates schema now; CAT-04 "not yet read"
    # filter uses LEFT JOIN reading_history WHERE completed IS NOT NULL
    # This matches ARCHITECTURE.md design and avoids a Phase 2 migration.
    # NOTE: A "read: int" flag on books was considered but rejected — it loses
    # progress history (last_read_at, progress_pct) that Phase 2 needs.
    db["reading_history"].create({
        "book_slug": str,           # FK → books.slug
        "started_at": str,          # ISO datetime
        "last_read_at": str,        # ISO datetime
        "progress_pct": float,      # 0.0–1.0
        "completed": int,           # 0/1; 1 = finished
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

> **Schema conflict note (ARCHITECTURE.md vs naive approach):** ARCHITECTURE.md specifies a `reading_history` table with `completed`, `started_at`, `last_read_at`, `progress_pct`. A naive Phase 1 implementation might add a `read: int` column directly to `books` to satisfy CAT-04's filter toggle — but this diverges from ARCHITECTURE.md and forces a data migration in Phase 2. The schema above uses `reading_history` now. The CAT-04 query filters with: `LEFT JOIN reading_history rh ON b.slug = rh.book_slug WHERE (rh.completed IS NULL OR rh.completed = 0)`.

### SE Subject Category Constants

```python
# Source: live fetch of standardebooks.org/ebooks filter (2026-05-26) — 19 categories, not ~30
SE_SUBJECTS = [
    "adventure", "autobiography", "biography", "childrens", "comedy",
    "drama", "fantasy", "fiction", "horror", "memoir", "mystery",
    "nonfiction", "philosophy", "poetry", "satire", "science-fiction",
    "shorts", "spirituality", "travel",
]
# Display labels (for chip UI)
SE_SUBJECT_LABELS = {
    "childrens": "Children's",
    "science-fiction": "Science Fiction",
    # others: title-case the slug value
}
```

---

## State of the Art

| Old Approach | Current Approach | When Changed | Impact |
|--------------|------------------|--------------|--------|
| sse-starlette (third party) | FastAPI native `EventSourceResponse` | FastAPI 0.135.0 (late 2024) | No extra package needed; fewer version conflicts |
| htmx built-in SSE (`hx-sse=""`) | htmx-ext-sse extension (`hx-ext="sse"`) | HTMX 2.0 release | Must load separate CDN script for SSE extension |
| htmx 1.x | htmx 2.0.x | HTMX 2.0 (2024) | Breaking change: `hx-sse` attribute removed from core |
| OPDS catalog sync | HTML scraping | Always (OPDS requires patron auth) | Must scrape `/ebooks` listing and detail pages |

**Deprecated/outdated:**
- `hx-sse="connect:<url>"` — HTMX 1.x only; replaced by `sse-connect="<url>"` on the HTMX 2.x extension
- `sse-starlette.sse.EventSourceResponse` — redundant since FastAPI 0.135; use `fastapi.sse.EventSourceResponse`

---

## pretext (D-18) Deferral Assessment

D-18 mandates pretext for "all text measurement and layout throughout the app." Before the planner schedules pretext integration, the following facts apply:

- **@chenglou/pretext v0.0.7** is pre-1.0 and explicitly a browser-side library (Canvas 2D API + Intl.Segmenter). Server-side rendering support is listed as "eventual" on the GitHub README. [VERIFIED: npm view, GitHub README fetch]
- **Phase 1 has no client-side text measurement need.** Cards show cover + title + author — pure HTML. Detail page is static metadata. Sync log is append-only. Subject chips are standard buttons.
- **Where pretext becomes load-bearing:** Phase 2 reader — measuring text for pagination, computing reading-pane line heights, laying out text columns. That is the use case for which pretext was designed.

**Planner recommendation:** Include `@chenglou/pretext` as a CDN `<script>` tag in `base.html` scaffold (respecting D-18 as a global directive) but do not build any Phase 1 feature around it. The first actual pretext `prepare()`/`layout()` call belongs in Phase 2.

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | SE catalog is ~1,488 books (31 pages × 48/page) | Summary, Pitfalls | Sync time estimates wrong; pagination loop needs adjustment |
| A2 | SE does not impose rate limits beyond the honeypot trap for 1 req/s scraping | Scraping patterns | IP ban if throttle is insufficient; may need to increase delay |
| A3 | All schema.org RDFa metadata fields (wordCount, datePublished, description) are present on all book pages | Code Examples | Some older books may lack certain fields; scraper needs null-safe extraction |
| A4 | ~~`fastapi.sse` module exists at FastAPI 0.136.3 with `EventSourceResponse` and `ServerSentEvent`~~ — **CONFIRMED** (`python -c "from fastapi.sse import EventSourceResponse, ServerSentEvent; print('ok')"` returned ok on 2026-05-26) | Standard Stack | No risk — verified in this environment |
| A5 | pretext v0.0.7 browser-only status will persist through Phase 2 | pretext Deferral | If server-side support lands in a new version before Phase 2, earlier integration becomes viable |
| A6 | @chenglou/pretext package on npm is the correct official package for pretext by chenglou | Standard Stack | Package name mismatch (though GitHub README confirms `npm install @chenglou/pretext`) |
| A7 | The 19 SE subject categories shown in the live filter are the complete list | SE Subjects section | Categories could be added by SE; code should not hardcode the list as exhaustive |

**High-risk assumptions:** A1 (catalog count) — should be verified in a Wave 0 task before the sync pagination loop is written. A4 (FastAPI SSE API) has been verified and is no longer high-risk.

---

## Open Questions

1. **Catalog size confirmation**
   - What we know: Live count shows ~1,488 books (31 pages × 48/page). All planning docs say ~600.
   - What's unclear: Was the ~600 number from an older SE catalog snapshot? Or was it always ~1,488 and the estimate was wrong?
   - Recommendation: Planner should add a Wave 0 task to verify exact book count and update all project docs.

2. **FastAPI SSE API surface (0.136.3)** — RESOLVED
   - Verified: `from fastapi.sse import EventSourceResponse, ServerSentEvent` imports successfully in FastAPI 0.136.3 on this machine. No open question remaining.

3. **pretext integration scope**
   - What we know: D-18 mandates pretext globally. Phase 1 has no text-measurement need. pretext v0.0.7 is browser-only and pre-1.0.
   - What's unclear: Whether the user wants pretext scaffolded in Phase 1 (as CDN-include) or if they're OK deferring even the CDN inclusion.
   - Recommendation: Planner includes CDN link in base.html scaffold; marks actual pretext API usage as Phase 2 work.

4. **Settings page scope in Phase 1**
   - What we know: D-09 requires a settings page for auto-sync interval. This is listed as a Phase 1 decision.
   - What's unclear: Whether the settings page is a full UI or a minimal form. The planner must decide scope.
   - Recommendation: Minimal settings form (just auto-sync days input + submit). Full settings UI is Phase 2+ concern.

---

## Environment Availability

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| Python 3 | FastAPI/uvicorn | ✓ | (system python3) | — |
| fastapi | Web layer | ✓ | 0.136.3 | — |
| sqlite-utils | DB layer | ✓ | 3.39 | — |
| httpx | SE scraper | ✓ | 0.28.1 | — |
| beautifulsoup4 | HTML parsing | ✓ | 4.14.3 | — |
| lxml | BS4 parser | ✓ | 6.1.1 | — |
| uvicorn | ASGI server (bundled with fastapi[standard]) | Bundled | — | — |
| jinja2 | Templates (bundled with fastapi[standard]) | Bundled | — | — |

**Missing dependencies with no fallback:** None identified.
**Missing dependencies with fallback:** None identified.

**Note:** All core backend packages are already installed in the project environment. No new installs required before starting Phase 1 implementation.

---

## Security Domain

> security_enforcement: true, security_asvs_level: 1

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | No | Single-user, localhost-only — no auth |
| V3 Session Management | No | No sessions |
| V4 Access Control | No | No users to differentiate |
| V5 Input Validation | Yes (low risk) | Query params (tags[], sort, page) validated via FastAPI type annotations; sort validated against allowlist |
| V6 Cryptography | No | No passwords or secrets stored |

### Known Threat Patterns for this Stack

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| SQL injection via sort/tags[] params | Tampering | Use parameterized queries (sqlite-utils + `db.execute("... WHERE subject IN (?)", [...])`) — never string-interpolate user input into SQL |
| SSRF via sync endpoint | Elevation of Privilege | Sync target is hardcoded to `standardebooks.org` — no user-supplied URL; not a concern |
| Path traversal in slug param | Tampering | Book slugs are stored in DB; detail page lookups use `db["books"].get(slug)` where slug comes from DB, not user input directly |
| Open redirect via hx-push-url | Spoofing | `hx-push-url` only updates browser URL bar, does not redirect; not a security issue here |

**Security assessment:** This is a localhost personal tool with no auth, no external users, and no secrets. ASVS Level 1 compliance primarily means: use parameterized queries (already enforced by sqlite-utils), and validate the `sort` parameter against an allowlist to prevent ORDER BY injection.

```python
# Sort parameter allowlist (prevents ORDER BY injection)
VALID_SORT_COLUMNS = {"popularity", "reading_ease", "word_count", "pub_date", "title"}
sort_column = sort if sort in VALID_SORT_COLUMNS else "popularity"
```

---

## Sources

### Primary (HIGH confidence)
- `standardebooks.org/ebooks` (live fetch, 2026-05-26) — catalog HTML structure, RDFa attributes, sort/filter URL params, category list, book count/pagination
- `standardebooks.org/ebooks/jane-austen/pride-and-prejudice` (live fetch, 2026-05-26) — individual book page HTML: schema.org meta tags, `<section id="description">`, `<ul class="tags">`, `<aside id="reading-ease">`
- `standardebooks.org/robots.txt` (live fetch, 2026-05-26) — confirms `/honeypot` disallowed, `/ebooks` catalog pages permitted
- `fastapi.tiangolo.com/tutorial/server-sent-events/` — FastAPI native SSE: `EventSourceResponse`, `ServerSentEvent`, code examples
- `htmx.org/extensions/sse/` — HTMX 2.x SSE extension: `hx-ext="sse"`, `sse-connect`, `sse-swap`, `sse-close` attributes
- `sqlite-utils.datasette.io/en/stable/python-api.html` — `upsert()`, `upsert_all()`, `rows_where()`, `enable_wal()`, table creation
- `github.com/chenglou/pretext` (live fetch, 2026-05-26) — confirms browser-only (Canvas API), `prepare()`/`layout()` API, `npm install @chenglou/pretext`
- PyPI registry (2026-05-26): fastapi 0.136.3, sqlite-utils 3.39, httpx 0.28.1, beautifulsoup4 4.14.3, lxml 6.1.1 — all confirmed current
- npm registry (2026-05-26): htmx-ext-sse 2.2.4, @chenglou/pretext 0.0.7 — both confirmed

### Secondary (MEDIUM confidence)
- `testdriven.io/blog/fastapi-htmx/` — FastAPI + HTMX + Jinja2 partial response pattern (HX-Request header detection)
- FastAPI background tasks + asyncio.Queue SSE progress pattern (synthesized from FastAPI docs + community patterns)
- `standardebooks.org/about` — honeypot IP-ban warning ("Following this link will ban your IP for 24 hours")

### Tertiary (LOW confidence)
- SE subject category count ("~30" in ARCHITECTURE.md/CONTEXT.md) — contradicted by live count of 19; LOW confidence in the planning doc number

---

## Metadata

**Confidence breakdown:**
- Standard Stack: HIGH — all packages verified against PyPI/npm registries, versions confirmed
- SE HTML scraping targets: HIGH — verified via live fetches of catalog and detail pages
- Architecture patterns: HIGH — FastAPI + HTMX + sqlite-utils combination is well-documented
- Catalog book count: MEDIUM — live count ~1,488, contradicts planning docs' ~600
- pretext integration: MEDIUM — v0.0.7 confirmed browser-only pre-1.0; Phase 1 deferral is a recommendation, not a user decision
- Pitfalls: HIGH — honeypot verified in robots.txt; asyncio pitfalls are standard Python issues

**Research date:** 2026-05-26
**Valid until:** 2026-06-26 (SE catalog structure is stable; package versions may update)
