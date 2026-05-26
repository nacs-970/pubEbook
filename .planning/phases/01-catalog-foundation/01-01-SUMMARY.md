---
phase: 01-catalog-foundation
plan: 01
subsystem: catalog-foundation
tags: [fastapi, sqlite, scraper, jinja2, htmx, walking-skeleton]
dependency_graph:
  requires: []
  provides: [fastapi-app, sqlite-schema, se-scraper, book-card-template, e2e-test]
  affects: [01-02, 01-03, 01-04]
tech_stack:
  added:
    - fastapi[standard] 0.136.3
    - sqlite-utils 3.39
    - httpx 0.28.1
    - beautifulsoup4 4.14.3
    - lxml 6.1.1
    - uvicorn (via fastapi[standard])
    - jinja2 3.1.6
    - pytest 9.0.3
  patterns:
    - FastAPI lifespan DB init with app.state.db
    - sqlite-utils table creation with if_not_exists=True
    - null-safe RDFa extraction via BeautifulSoup
    - Starlette new-style TemplateResponse(request, name, context) API
key_files:
  created:
    - pyproject.toml
    - .gitignore
    - tests/test_skeleton.py
    - main.py
    - config.py
    - db/__init__.py
    - db/schema.py
    - routes/__init__.py
    - routes/books.py
    - scraper/__init__.py
    - scraper/detail.py
    - scraper/catalog.py
    - templates/base.html
    - templates/books/list.html
    - templates/books/list_partial.html
    - templates/books/detail_stub.html
    - static/css/app.css
  modified: []
decisions:
  - "Use PUBEBOOK_DATA_DIR env var in config.py so TestClient tests can isolate DB (DATA_DIR = pathlib.Path(os.environ.get('PUBEBOOK_DATA_DIR', 'data')))"
  - "Use Starlette new-style TemplateResponse(request, name, context) API to avoid Jinja2 LRU cache TypeError on Python 3.14"
  - "Use check_dir=False on StaticFiles mount so Task 3 import succeeds before Task 4 creates static/"
  - "Suppress XMLParsedAsHTMLWarning in scrapers (SE pages are HTML5; lxml html parser handles them correctly)"
  - "uv project-local venv at .venv/ pinned to Python 3.14"
  - "Plain httpx (no [asyncio] extra — does not exist per RESEARCH.md)"
metrics:
  duration: "~35 minutes (Tasks 3-4 continuation; Tasks 1-2 done by prior agent)"
  completed: "2026-05-26"
  tasks_completed: 4
  files_created: 17
  files_modified: 0
---

# Phase 1 Plan 01: Walking Skeleton Summary

**One-liner:** FastAPI + SQLite walking skeleton with null-safe SE HTML scraper, editorial Jinja2/HTMX templates, and E2E test proving the full scrape→DB→/books→card pipeline.

## Objective

Build the thinnest end-to-end slice proving the complete stack works: uv venv setup, FastAPI lifespan DB init, SE scraping (listing + detail pages), SQLite WAL schema, Jinja2 template rendering with editorial CSS, and HTMX scaffold. De-risks the architecturally critical pipeline before the full ~1,488-book sync in Plan 02.

## Tasks Completed

| Task | Name | Commit | Status |
|------|------|--------|--------|
| 1 | Write failing E2E skeleton test + install deps | 1852879 | Done |
| 2 | Package legitimacy gate | — | Approved (human gate) |
| 3 | Scaffold config, schema, DB-backed FastAPI app | 3f80bf4 | Done |
| 4 | Seed one real SE book; render card; pass E2E test | 2fa27eb | Done |

## What Was Built

### config.py
- `DATA_DIR` honours `PUBEBOOK_DATA_DIR` env var for test isolation
- `SE_SUBJECTS` = 19 exact subjects (`adventure` … `travel`)
- `SE_SUBJECT_LABELS` for `childrens` and `science-fiction`
- `VALID_SORT_VALUES` (URL alphabet: `reading-ease`, `length`, not SQL names)
- `SORT_COLUMN_MAP` translating URL values to SQL column names (`reading-ease` → `reading_ease`, `length` → `word_count`)
- `PER_PAGE = 24`

### db/schema.py
- `init_schema(db)` creates `books`, `reading_history`, `subjects`, `settings` with `if_not_exists=True`
- Performance indexes on `reading_ease`, `word_count`, `pub_date`, `title` (CAT-03)
- No `read` column on books — CAT-04 uses `reading_history` LEFT JOIN

### main.py
- `lifespan` context manager: creates `data/` dir, opens WAL DB, calls `init_schema`, sets `app.state.db`
- `StaticFiles` with `check_dir=False` (static/ created in Task 4)
- `GET /` → `RedirectResponse("/books")`

### scraper/detail.py
- `parse_detail_page(html, slug)` with null-safe RDFa extraction for all fields
- Extracts: description, long_description, word_count (int), pub_date, language, reading_ease (float via regex), subjects (list)
- Suppresses `XMLParsedAsHTMLWarning` (SE pages are HTML5, not XML)

### scraper/catalog.py
- `parse_listing_page(html)` skips `/honeypot` hrefs (T-01-01 mitigation)
- `seed_one_book(client, db)` async: fetches listing → first real book slug → detail page → merges metadata → upsert to DB + subjects table; uses `await asyncio.sleep(1.0)` between requests (not time.sleep)

### templates
- `base.html`: htmx core → htmx-ext-sse → pretext in correct CDN order; no pretext API calls (D-18 scaffold-only)
- `books/list.html`: extends base, heading "Catalog", includes `list_partial.html` inside `#book-grid-container`
- `books/list_partial.html`: `.book-grid` with `.book-card` links: cover + title + author only (D-02)
- `books/detail_stub.html`: Plan 04 placeholder returning HTTP 200

### static/css/app.css
- Editorial palette: page bg `#FAF7F2`, card bg `#FFFFFF`, border `#E5DFD3`
- Serif title font stack (`Iowan Old Style`, `Palatino Linotype`, Georgia, serif)
- Responsive 3/2/1 column grid (>=1024/640-1023/<640), 24px gap
- `.book-card` hover box-shadow lift; cover aspect-ratio 2/3 object-fit cover

## Verification Results

```
$ pytest tests/test_skeleton.py -v
2 passed in 2.96s

$ python -c "from main import app; from config import SE_SUBJECTS; assert len(SE_SUBJECTS)==19"
imports OK, 19 subjects

Live scrape result (data/pubebook.db):
  Tables: books, reading_history, subjects, settings
  Books: 1
    - The Count of Monte Cristo by Alexandre Dumas
      slug: /ebooks/alexandre-dumas/the-count-of-monte-cristo/chapman-and-hall
      word_count: 461521, reading_ease: 69.72, pub_date: 2021-02-11
```

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 3 - Blocking] PUBEBOOK_DATA_DIR env var required for test isolation**
- **Found during:** Task 3
- **Issue:** The test seeds a temp DB via `monkeypatch.setenv("PUBEBOOK_DATA_DIR", ...)` and imports `app`. The plan said `DATA_DIR = pathlib.Path("data")` (hardcoded), which would point the app at `data/pubebook.db` while the test seeds `tmp_path/pubebook.db` — the test would never see "Pride and Prejudice".
- **Fix:** `DATA_DIR = pathlib.Path(os.environ.get("PUBEBOOK_DATA_DIR", "data"))` and `DB_PATH = DATA_DIR / "pubebook.db"`
- **Files modified:** `config.py`, `main.py`
- **Commit:** 3f80bf4

**2. [Rule 3 - Blocking] StaticFiles raises RuntimeError when static/ does not exist**
- **Found during:** Task 3
- **Issue:** `StaticFiles(directory="static")` raises `RuntimeError: Directory 'static' does not exist` at import time. Task 3 file list does not include `static/`.
- **Fix:** `StaticFiles(directory="static", check_dir=False)` — Task 4 creates the directory.
- **Files modified:** `main.py`
- **Commit:** 3f80bf4

**3. [Rule 1 - Bug] Starlette TemplateResponse old-style API causes Jinja2 LRU cache TypeError on Python 3.14**
- **Found during:** Task 4 (first test run)
- **Issue:** Calling `TemplateResponse("books/list.html", {"request": request, ...})` (old positional-args API) passes the context dict as the `name` parameter. Jinja2's LRU cache constructs a `(loader, globals)` tuple as cache key — the globals contain the list-of-dicts context — which is unhashable. Result: `TypeError: cannot use 'tuple' as a dict key (unhashable type: 'dict')` on Python 3.14.
- **Fix:** New Starlette API: `TemplateResponse(request, "books/list.html", {"books": books, ...})`
- **Files modified:** `routes/books.py`
- **Commit:** 2fa27eb

**4. [Rule 2 - Missing] XMLParsedAsHTMLWarning suppression in scrapers**
- **Found during:** Task 4 (live scrape)
- **Issue:** BeautifulSoup/lxml emits `XMLParsedAsHTMLWarning` when parsing SE's XHTML-doctyped pages with the HTML parser. The warning is a false positive — lxml's HTML parser handles SE pages correctly — but it floods stderr and masks real issues.
- **Fix:** Added `warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)` at module level in both scraper files.
- **Files modified:** `scraper/catalog.py`, `scraper/detail.py`
- **Commit:** 2fa27eb

## Known Stubs

- `templates/books/detail_stub.html` — Book detail page is a Plan 04 placeholder. Returns HTTP 200 with title/author only. Full hero layout (reading proxy, subject chips, word count, reading ease) is implemented in Plan 04.

## Threat Flags

None. All surfaces are localhost-only. Honeypot filter mitigates T-01-01. T-01-02 (hostile HTML parsing) accepted per threat model.

## Architecture Realised

The full scrape→DB→FastAPI→Jinja2→browser pipeline is proven:
1. `seed_one_book` fetches SE listing + detail pages (2 HTTP reqs, 1s polite delay)
2. Metadata upserted to `books` + `subjects` tables in WAL SQLite
3. `GET /books` reads `app.state.db`, renders `list.html` via Jinja2
4. Book card displayed with cover, title, author (editorial CSS)
5. E2E test validates the full path with a seeded book

This is the SKELETON.md architecture realised.

## Self-Check: PASSED

Files confirmed created:
- FOUND: main.py
- FOUND: config.py
- FOUND: db/schema.py
- FOUND: scraper/detail.py
- FOUND: scraper/catalog.py
- FOUND: templates/base.html
- FOUND: templates/books/list.html
- FOUND: templates/books/list_partial.html
- FOUND: static/css/app.css

Commits verified in git log:
- FOUND: 1852879 (test(01-01): add failing E2E skeleton test)
- FOUND: 3f80bf4 (feat(01-01): scaffold FastAPI app, config, DB schema, books route)
- FOUND: 2fa27eb (feat(01-01): scraper, templates, CSS; E2E test green, real SE book seeded)

E2E test: 2 passed.
