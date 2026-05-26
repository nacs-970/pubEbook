---
phase: 01-catalog-foundation
verified: 2026-05-27T00:00:00Z
status: human_needed
score: 6/6
overrides_applied: 0
human_verification:
  - test: "Navigate to /sync, click 'Sync catalog', and watch the live log update"
    expected: "SSE log lines appear in real time as books are fetched; 'Sync complete.' appears at the end; no JS console errors"
    why_human: "SSE streaming behavior requires a live browser session; cannot verify real-time push behavior with TestClient"
  - test: "Navigate to /books/{slug} for a seeded book (e.g., /books/ebooks/alexandre-dumas/the-count-of-monte-cristo/chapman-and-hall)"
    expected: "Hero layout shows cover (left), title/author/long_description/metadata DL (right); subject chips link to /books?tags[]=subject; 'View on Standard Ebooks' link opens SE; 'Read - Coming soon' button is visually disabled (opacity 0.5, cursor not-allowed)"
    why_human: "Visual layout, cover image render, and disabled-button styling require browser inspection"
  - test: "On /books, click two subject chips (e.g., Fiction then Romance); observe the book grid"
    expected: "Grid updates via HTMX partial swap showing only books tagged with BOTH subjects; URL updates to include both tags[]=; Previous/Next pagination available when >24 results"
    why_human: "HTMX chip interaction requires a live browser; chip active-state visual toggle and URL state need browser validation"
  - test: "On /books, tick the 'Hide read books' checkbox"
    expected: "Grid swaps via HTMX to exclude completed books; URL updates to include unread_only=true; if all visible books are read, 'You have read all books that match the current filters.' empty state appears"
    why_human: "HTMX checkbox trigger and live grid swap require browser interaction"
  - test: "Navigate to /settings, change the auto-sync interval, and click 'Save interval'"
    expected: "'Saved.' confirmation appears below the button; disappears after ~3 seconds; re-loading /settings shows the saved value"
    why_human: "HTMX inline swap and auto-remove timer behavior require a live browser"
---

# Phase 1: Catalog Foundation — Verification Report

**Phase Goal:** Browsable catalog — user can browse and filter the Standard Ebooks catalog locally: sync runs, books persist to SQLite, browse/filter/sort/paginate works, detail page renders, settings page works.
**Verified:** 2026-05-27
**Status:** HUMAN_NEEDED (all 6 automated checks VERIFIED; 5 browser-level behaviors deferred to human)
**Re-verification:** No — initial verification

---

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | Sync runs — `run_catalog_sync` is implemented and callable | VERIFIED | `scraper/sync.py` L66-185: async function with pagination, freshness logic, upsert to DB, SSE queue output; CLI entrypoint at `__main__` block |
| 2 | Books persist to SQLite — schema + upsert logic wired | VERIFIED | `db/schema.py` creates `books` (PK `slug`), `subjects`, `reading_history`, `settings`; `scraper/sync.py` L165-172: `db["books"].upsert(book_row, pk="slug")` + `db["subjects"].upsert_all()`; production DB confirmed: 183 books, 297 subjects |
| 3 | Browse/filter/sort/paginate works — `get_books()` with all 4 capabilities | VERIFIED | `db/queries.py` L51-146: AND-subject HAVING filter, VALID_SORT_VALUES allowlist + SORT_COLUMN_MAP translation, `(rows, total)` tuple with COUNT(*) independent of LIMIT/OFFSET; 17 dedicated tests in `test_browse.py` all passing |
| 4 | Detail page renders — route + substantive template | VERIFIED | `routes/books.py` L116-138: `GET /books/{slug:path}` with NotFoundError→404, subjects loaded via `rows_where`, `detail.html` rendered; `templates/books/detail.html` is 111 lines with cover, title, author, long_description, stats DL, subject chips, SE external link, disabled Read CTA |
| 5 | Settings page works — auto-sync interval read/write | VERIFIED | `routes/settings.py`: `GET /settings` reads `auto_sync_days` (default "7") from settings table; `POST /settings/autosync` validates 1-365, upserts to DB, returns `saved=True` fragment; `templates/settings/index.html` renders form with HTMX inline-swap; 6 tests verify round-trip persistence including boundary rejection |
| 6 | Tests cover behaviors — 42 tests pass | VERIFIED | `.venv/bin/python -m pytest tests/ -q` → `42 passed in 1.86s`; coverage spans sync logic (4 tests), browse query (17 tests), skeleton E2E (2 tests), detail/settings/hide-read/auto-sync (19 tests) |

**Score:** 6/6 truths verified

---

## Required Artifacts

| Artifact | Role | Status | Details |
|----------|------|--------|---------|
| `scraper/sync.py` | Catalog sync worker | VERIFIED | 237 lines; `run_catalog_sync()` async with resume + auto-sync branches, queue-based SSE output, CLI entrypoint |
| `db/schema.py` | SQLite schema init | VERIFIED | Creates `books`, `reading_history`, `subjects`, `settings` with `if_not_exists=True`; 4 sort-performance indexes |
| `db/queries.py` | Browse query + helpers | VERIFIED | `get_books()` AND-filter + sort allowlist + pagination; `get_setting()`, `book_count()` helpers |
| `config.py` | App constants | VERIFIED | `SE_SUBJECTS` (19), `VALID_SORT_VALUES`, `SORT_COLUMN_MAP`, `SORT_DIRECTION_MAP`, `PER_PAGE=24`, env-var-aware `DATA_DIR` |
| `main.py` | FastAPI app + lifespan | VERIFIED | Lifespan: creates DB, `init_schema()`, `app.state.db`, auto-sync overdue-check (D-08/D-09); all 3 routers registered |
| `routes/books.py` | Browse + detail routes | VERIFIED | `GET /books` with HTMX partial detection; `GET /books/{slug:path}` with 404 handling; Jinja2 globals registered |
| `routes/settings.py` | Settings routes | VERIFIED | `GET /settings`, `POST /settings/autosync` with 1-365 validation, HTMX fragment response |
| `routes/sync.py` | SSE sync routes | VERIFIED | `POST /sync/start` (BackgroundTask), `GET /sync/stream/{task_id}` (EventSourceResponse, yields `ServerSentEvent` directly per Pitfall 7) |
| `scraper/detail.py` | Detail page scraper | VERIFIED | `parse_detail_page()`: null-safe RDFa extraction for all fields; subjects extracted from `/subjects/` href (not display text) |
| `templates/books/detail.html` | Detail page template | VERIFIED | Full hero layout: cover, title/author, long_description, stats DL (word_count, reading_ease, pub_date), subject chips as `<a>` anchors, SE link, disabled Read CTA |
| `templates/books/list.html` | Browse page template | VERIFIED | 19 chip buttons from `all_subjects`, sort dropdown, hide-read checkbox, HTMX partial swap target |
| `templates/books/list_partial.html` | Browse grid partial | VERIFIED | Book grid, 3 empty states (filter/hide-read/cold-start), ceil-division pagination with Prev/Next |
| `templates/settings/index.html` | Settings page template | VERIFIED | Auto-sync form, "Saved." confirmation via HTMX inline swap + 3-second auto-remove |
| `templates/sync/log.html` | Sync page template | VERIFIED | Trigger form (`hx-post="/sync/start"`), SSE log container (`hx-ext="sse"`, `sse-connect`, `sse-close="sync-done"`) |
| `tests/test_browse.py` | Browse query tests | VERIFIED | 17 tests: sort allowlist, AND filter, pagination (including exact-divisor boundary), unread_only, route smoke tests |
| `tests/test_sync.py` | Sync worker tests | VERIFIED | 4 tests: honeypot skip, dynamic pagination discovery, resume branch, auto-sync branch |
| `tests/test_detail.py` | Detail/settings tests | VERIFIED | 19 tests: detail render (10), hide-read (2), settings (6), auto-sync startup empty-DB check (1) |

---

## Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `main.py` lifespan | `db/schema.py` | `init_schema(db)` call | VERIFIED | L53: `init_schema(db)` called immediately after DB open |
| `main.py` lifespan | `scraper/sync.py` | `asyncio.create_task(_run_and_record())` | VERIFIED | L95: overdue-check triggers `run_catalog_sync` wrapped in `_run_and_record()` |
| `routes/books.py` | `db/queries.py` | `get_books(db, ...)` | VERIFIED | L89: `books, total = get_books(db, tags=tags, sort=validated_sort, ...)` |
| `routes/settings.py` | `db/queries.py` | `get_setting(db, key, default)` | VERIFIED | L25: `auto_sync_days = get_setting(db, "auto_sync_days", "7")` |
| `routes/sync.py` | `scraper/sync.py` | `background_tasks.add_task(_sync_and_record)` | VERIFIED | L56: BackgroundTask wraps `run_catalog_sync(queue, db)` |
| `scraper/sync.py` | `db["books"].upsert()` | direct sqlite-utils call | VERIFIED | L165: `db["books"].upsert(book_row, pk="slug")` |
| `scraper/sync.py` | `scraper/detail.py` | `parse_detail_page(resp.text, slug)` | VERIFIED | L150: detail parsed per book; subjects extracted from href, not display text |
| `templates/books/list_partial.html` | books data | Jinja2 `books` context var | VERIFIED | L46: `{% for book in books %}` renders real DB rows from `get_books()` |
| `templates/books/detail.html` | book + subjects data | Jinja2 `book`/`subjects` context vars | VERIFIED | L45, L83: title/author/description/stats/subjects all rendered from real DB rows |

---

## Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `templates/books/list_partial.html` | `books` (list of dicts) | `get_books(db, ...)` → `db.execute(data_sql)` → SQLite | Yes — queries `books` table with LEFT JOIN `reading_history` | FLOWING |
| `templates/books/detail.html` | `book` (dict), `subjects` (list) | `db["books"].get(slug)`, `db["subjects"].rows_where(...)` | Yes — parameterised PKlookup + FK query | FLOWING |
| `templates/settings/index.html` | `auto_sync_days` (str) | `get_setting(db, "auto_sync_days", "7")` → `db["settings"].get(key)` | Yes — reads settings table (default "7" when not yet set) | FLOWING |
| `templates/sync/log.html` | Live SSE messages | `asyncio.Queue` drained from `run_catalog_sync()` | Yes — each upserted book puts a status line on the queue | FLOWING |

---

## Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| 42 test suite passes | `.venv/bin/python -m pytest tests/ -q` | `42 passed in 1.86s` | PASS |
| Production DB has real books | `sqlite_utils.Database('data/pubebook.db')['books'].count` | 183 books, 297 subjects | PASS |
| `get_books()` importable, returns tuple | Python import + type check | Passes import; L58: `-> tuple[list[dict], int]` | PASS |
| Config constants correct | `assert len(SE_SUBJECTS) == 19` | 19 subjects; `VALID_SORT_VALUES` has 5 entries matching `SORT_COLUMN_MAP` | PASS |
| SSE route uses native FastAPI SSE | `grep "from fastapi.sse"` | `routes/sync.py` L21: `from fastapi.sse import EventSourceResponse, ServerSentEvent` (not sse_starlette) | PASS |

---

## Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `templates/books/detail_stub.html` | All | Historical stub — "Full book detail page comes in Plan 04." | Info | Dead code; not referenced by any route (grep confirmed 0 references); can be removed for tidiness |
| `templates/books/detail.html` | 103 | "Read — Coming soon" text in disabled span | Info | Intentional — D-15 specifies disabled CTA; not a stub but a placeholder for Phase 2's reader proxy |

No `TBD`, `FIXME`, or `XXX` markers found in any phase file.

---

## Human Verification Required

The automated checks confirm all code paths are implemented, wired, and tested. The following behaviors require a live browser session to verify.

### 1. SSE Sync Live Stream

**Test:** Navigate to `/sync`, click "Sync catalog" (or the trigger button), observe the log area.
**Expected:** SSE log lines appear incrementally as each book is fetched; "Sync complete." appears as the final message; the SSE connection closes (`sse-close="sync-done"`); no JS console errors.
**Why human:** Real-time push behavior via `EventSourceResponse` + HTMX SSE extension cannot be verified with `TestClient` (synchronous); streaming interleaving requires a live browser event loop.

### 2. Book Detail Hero Layout

**Test:** Navigate to `/books/{slug}` for a book in the DB (e.g., after running sync, follow any book card link).
**Expected:** Desktop: cover image on left (max-width ~280px, shadow), metadata column on right (title in serif 28px, author muted, long description, stats in definition list format, subject chip links, SE external link, disabled "Read — Coming soon" button). Mobile (<640px): stacks to column. Subject chips link to `/books?tags[]=subject` (AND filter).
**Why human:** CSS hero layout and cover image rendering require visual inspection in a browser.

### 3. Subject Chip Multi-Select (AND Filter) in Browser

**Test:** On `/books`, click one chip (e.g., "Fiction"), then click a second chip (e.g., "Romance").
**Expected:** Each chip click triggers an HTMX partial swap of the grid; URL updates to include both `tags[]=fiction&tags[]=romance`; only books tagged with BOTH subjects appear; clicking an already-active chip removes it from the filter.
**Why human:** HTMX chip interaction, URL state management, and active chip visual state require browser interaction.

### 4. Hide Read Books Toggle

**Test:** On `/books`, mark a book as read in the DB (or use the unread_only test fixture pattern), then tick "Hide read books".
**Expected:** Grid swaps via HTMX partial; completed books disappear; URL gains `unread_only=true`; if no unread books remain, the "You've read all books that match the current filters." empty state appears.
**Why human:** HTMX checkbox `hx-trigger="change"` and live grid swap require browser interaction.

### 5. Settings Save and Confirmation

**Test:** Navigate to `/settings`, change the auto-sync interval number, click "Save interval".
**Expected:** "Saved." appears below the button via HTMX inline swap; it auto-removes after ~3 seconds; refreshing `/settings` shows the new value pre-filled in the input.
**Why human:** HTMX `hx-on:htmx:after-swap` timer and the inline swap behavior require a live browser to observe.

---

## Gaps Summary

No gaps. All 6 observable truths are VERIFIED with substantive implementations wired to real data sources.

The "human_needed" status reflects 5 browser-level interaction behaviors that cannot be exercised by `TestClient`. These are expected residual checks for a server-rendered HTMX app — they do not indicate implementation gaps.

---

_Verified: 2026-05-27_
_Verifier: Claude (gsd-verifier)_
