---
phase: 02-reading-loop
verified: 2026-05-28T00:00:00Z
status: human_needed
score: 5/5
overrides_applied: 0
human_verification:
  - test: "Open a book and stop scrolling for 2 seconds"
    expected: "Chrome bar fades to low opacity (~15%); scrolling or mousing over bar restores full opacity"
    why_human: "CSS opacity transitions and idle timer behavior require browser rendering — not testable with pytest"
  - test: "Open a book that has TOC entries; click the TOC button (≡ in chrome bar)"
    expected: "TOC slide-in panel appears from the right; clicking a chapter scrolls to it and closes the panel; TOC button hidden when book has no TOC"
    why_human: "DOM animation and scroll navigation require browser interaction"
  - test: "Open reader settings gear; toggle Dark mode, change font, adjust size"
    expected: "Page background and text change immediately without reload; reloading the page preserves the chosen preferences"
    why_human: "CSS custom property application and persistence across reload requires browser session"
  - test: "Start reading a book, scroll partway through, close the tab, reopen the same book"
    expected: "Reader scrolls back to where you left off (saved chapter anchor or scroll percentage)"
    why_human: "sendBeacon on tab close and resume behavior require an actual browser session"
  - test: "Open any book from Standard Ebooks via the Read button on the detail page"
    expected: "Book content renders without SE site header/nav; only prose content and book TOC appear; no SE style tags"
    why_human: "Verifying the live SE HTML chrome-strip requires a network request to standardebooks.org"
---

# Phase 2: Reading Loop — Verification Report

**Phase Goal:** In-app reader, progress persistence, and ratings
**Verified:** 2026-05-28T00:00:00Z
**Status:** human_needed
**Re-verification:** No — initial verification

## Goal Achievement

### Observable Truths

| # | Truth | Status | Evidence |
|---|-------|--------|----------|
| 1 | User can open and read any book in-app without leaving the site (SE single-page HTML proxied through FastAPI) | VERIFIED | `reader/proxy.py` fetches SE single-page HTML, strips `<style>` tags and extracts `<main>`, caches to `data/book-cache/`. `routes/reader.py` calls `get_reader_content(full_slug)` and renders result via `{{ book_html \| safe }}` in `templates/reader/reader.html`. `GET /read/{slug:path}` returns 200 with `.reader-content` div. Test: `TestReaderRoute`, `TestReaderTemplate` pass. |
| 2 | User's reading position (chapter + anchor) persists across browser sessions | VERIFIED | `reader.js` uses `IntersectionObserver` on `main section[id]` to track `currentAnchorId`, saves via `navigator.sendBeacon(PROGRESS_URL, FormData)` after 2s debounce and on `visibilitychange`/`beforeunload`. `POST /books/{slug}/progress` upserts `reading_history` with `anchor_id` and `progress_pct`. On reload, `routes/reader.py` reads `get_reading_history_for_book()` and passes `resume_anchor` and `resume_pct` to template body `data-*` attributes; `reader.js` calls `scrollIntoView({behavior:"instant"})` on DOMContentLoaded. Tests: `TestProgressEndpoints`, `TestDetailCTAConditional` pass. |
| 3 | User can see a list of all books they have started or completed | VERIFIED | `routes/history.py` GET `/history` calls `get_reading_history(db)` (INNER JOIN `reading_history` + `books` + LEFT JOIN `ratings`), renders `templates/history/list.html` with card grid. Empty state shows "You haven't started any books yet." History link in `templates/base.html` nav. `main.py` registers `history_router`. Tests: `TestHistoryPage` (12 tests) pass. |
| 4 | User can rate any book thumbs up or thumbs down from the book detail page | VERIFIED | `templates/books/_rating.html` partial has `hx-post="/books/{{ slug }}/rate"` with `hx-vals '{"value": "up"}'` and `hx-swap="outerHTML"`. `POST /books/{slug}/rate` in `routes/books.py` validates `value in ("up","down")`, calls `upsert_rating()`. Widget included in `detail.html` below CTA and in `reader.html` chrome bar. Tests: `TestRatingEndpoint`, `TestDetailPageRatingWidget` pass. |
| 5 | User can update or remove a rating they previously gave | VERIFIED | Toggle logic in `rate_book()`: if `existing["value"] == value` → `delete_rating()` (remove); if `existing["value"] != value` → `upsert_rating()` (switch). Tests: `test_rate_down_after_up_switches_to_down`, `test_rate_up_twice_removes_rating` pass. |

**Score: 5/5 truths verified**

### Deferred Items

None identified.

### Required Artifacts

| Artifact | Expected | Status | Details |
|----------|----------|--------|---------|
| `reader/__init__.py` | Python package marker | VERIFIED | Exists (empty file) |
| `reader/proxy.py` | SE HTML fetch, chrome strip, TOC extraction, local cache | VERIFIED | 131 lines. Exports `get_reader_content(slug)`. Cache hit path, fetch+cache path, TOC extraction, FRONTMATTER_IDS filter all implemented. |
| `routes/reader.py` | GET /read/{slug:path} + POST /reader/settings | VERIFIED | Both routes present. GET calls `get_reader_content`, loads prefs + history + rating. POST validates key/value against allowlists (400 on invalid). |
| `templates/reader/reader.html` | Standalone reader shell with chrome bar, TOC panel, settings panel | VERIFIED | 143 lines. Standalone (no base.html extension). Chrome bar has Back link, title, progress%, TOC button, settings gear, rating widget. TOC panel, settings panel with 5 rows. Error state renders "Couldn't load this book". |
| `static/js/reader.js` | Intersection Observer, progress save, resume on load, auto-hide, panels, settings | VERIFIED | 413 lines. All behaviors implemented: `DEBOUNCE_MS=2000`, `IDLE_MS=2000`, `applyReaderPrefs()`, `openPanel`/`closePanel`, `saveProgress()` with `navigator.sendBeacon(FormData)`, `resumeAnchor` scroll on DOMContentLoaded, auto-complete at 0.99 threshold. |
| `routes/history.py` | GET /history route | VERIFIED | 43 lines. Calls `get_reading_history(db)`, normalizes cover URLs, renders `history/list.html`. |
| `templates/history/list.html` | History card grid, empty state, dual links, progress/badge, rating | VERIFIED | 64 lines. Dual sibling `<a>` card structure. Progress bar vs Completed badge conditional. Rating widget included. Empty state. Last-read date. |
| `templates/books/_rating.html` | Shared rating widget partial (HTMX hx-post, hx-swap outerHTML) | VERIFIED | 35 lines. Widget ID uses `slug \| replace("/", "-")` for valid CSS selector. Both buttons have `hx-post`, `hx-vals`, `hx-target`, `hx-swap="outerHTML"`. Active class and aria-label logic correct. |
| `templates/books/_mark_read.html` | Mark as read/unread HTMX partial | VERIFIED | 18 lines. `hx-post="/books/{{ slug }}/mark-read"`, `hx-swap="outerHTML"`. Text switches between "Mark as read" / "Mark as unread". |
| `tests/test_reader.py` | Tests for reader route, proxy cache, progress, settings | VERIFIED | Covers reader route, CTA states, progress endpoints, settings endpoint (400 validation). All pass. |
| `tests/test_rating.py` | Tests for POST /rate toggle, removal, switch, 400 on invalid value | VERIFIED | 7 tests. Toggle cycle, switch, remove, invalid value 400, unknown slug 404, detail page active state. All pass. |
| `tests/test_history.py` | Tests for /history route, card rendering, empty state, mark-read | VERIFIED | 20 tests (12 history + 8 mark-read). Empty state, cards, dual links, Completed badge, nav link, mark-read toggle cycle. All pass. |

### Key Link Verification

| From | To | Via | Status | Details |
|------|----|-----|--------|---------|
| `routes/reader.py` | `reader/proxy.py` | `await get_reader_content(full_slug)` | WIRED | Line 62: `content = await get_reader_content(full_slug)` |
| `templates/reader/reader.html` | `book_html` context variable | `{{ book_html \| safe }}` | WIRED | Line 131: `{{ book_html \| safe }}` inside `.reader-content` div |
| `templates/books/detail.html` | `/read/{slug}` | Active `<a>` CTA replacing disabled span | WIRED | Lines 99-112: three-state conditional — `Read` / `Continue reading` / `Read again` all link to `/read/{slug[1:]}` |
| `static/js/reader.js` | `POST /books/{slug}/progress` | `navigator.sendBeacon(PROGRESS_URL, FormData)` | WIRED | Line 64: `navigator.sendBeacon(PROGRESS_URL, fd)` with `FormData` containing `progress_pct` and `anchor_id` |
| `static/js/reader.js` | `section[id]` elements | `IntersectionObserver` on `document.querySelectorAll("main section[id]")` | WIRED | Line 168: `const sections = document.querySelectorAll("main section[id]")` |
| `routes/books.py` save_progress | `db/queries.py upsert_progress` | Direct call | WIRED | Line 178: `upsert_progress(db, full_slug, progress_pct, anchor_id or None)` |
| `routes/books.py` complete_book | `db/queries.py set_completed` | Direct call | WIRED | Line 191: `set_completed(db, full_slug, 1)` |
| `templates/books/_rating.html` | `POST /books/{slug}/rate` | `hx-post` with `hx-vals value=up/down` | WIRED | Lines 16, 26: `hx-post="/books/{{ slug }}/rate"` on both buttons |
| `routes/books.py` rate_book | `db/queries.py upsert_rating / delete_rating / get_rating` | Toggle logic | WIRED | Lines 218-226: `get_rating()` → `delete_rating()` or `upsert_rating()` |
| `templates/books/list_partial.html` | `book['rating_value']` | LEFT JOIN ratings in `get_books()` | WIRED | `get_books()` SQL: `LEFT JOIN ratings r ON r.book_slug = b.slug; SELECT b.*, r.value AS rating_value` |
| `routes/history.py` | `db/queries.py get_reading_history` | `history = get_reading_history(db)` | WIRED | Line 33: `history = get_reading_history(db)` |
| `templates/history/list.html` | `_rating.html` partial | `{% include "books/_rating.html" %}` | WIRED | Line 58: `{% include "books/_rating.html" %}` inside history card loop |
| `templates/books/detail.html` mark-read toggle | `POST /books/{slug}/mark-read` | `hx-post, hx-swap=outerHTML` | WIRED | `_mark_read.html` line 12: `hx-post="/books/{{ slug }}/mark-read"`, `hx-swap="outerHTML"` |
| `static/js/reader.js` | `POST /reader/settings` | `fetch POST` fire-and-forget on settings button click | WIRED | Line 409: `fetch("/reader/settings", { method: "POST", body: fd })` |
| `static/js/reader.js` | `document.documentElement.style.setProperty` | `applyReaderPrefs()` with `PREF_CSS_MAP` | WIRED | Lines 109-125: `document.documentElement.style.setProperty(prop, cssValue)` in `applyReaderPrefs()` |

### Data-Flow Trace (Level 4)

| Artifact | Data Variable | Source | Produces Real Data | Status |
|----------|---------------|--------|--------------------|--------|
| `templates/reader/reader.html` | `book_html` | `reader/proxy.py` → SE network fetch or `data/book-cache/*.html` | Yes — fetches live SE HTML or serves from local file cache | FLOWING |
| `templates/reader/reader.html` | `toc` | `reader/proxy.py` `_extract_toc()` parses `<nav id="toc">` from SE HTML | Yes — real SE HTML TOC extraction | FLOWING |
| `templates/reader/reader.html` | `resume_anchor`, `resume_pct` | `db/queries.py get_reading_history_for_book` → `reading_history` table | Yes — DB SELECT by `book_slug` PK | FLOWING |
| `templates/reader/reader.html` | `prefs` | `db/queries.py get_setting` → `settings` table | Yes — DB SELECT by `key` PK with defaults | FLOWING |
| `templates/reader/reader.html` | `rating` | `db/queries.py get_rating` → `ratings` table | Yes — DB SELECT on `ratings` table | FLOWING |
| `templates/history/list.html` | `history` | `db/queries.py get_reading_history` → INNER JOIN `reading_history + books + ratings` | Yes — real SQL query with INNER JOIN | FLOWING |
| `templates/books/detail.html` | `history`, `rating` | `get_reading_history_for_book()`, `get_rating()` in `book_detail` handler | Yes — DB lookups | FLOWING |
| `templates/books/list_partial.html` | `book['rating_value']` | `get_books()` LEFT JOIN `ratings` | Yes — SQL LEFT JOIN adds `r.value AS rating_value` | FLOWING |

### Behavioral Spot-Checks

| Behavior | Command | Result | Status |
|----------|---------|--------|--------|
| Module exports all required functions | `python -c "from reader.proxy import get_reader_content; ..."` | All exports verified | PASS |
| reader routes present | `router.routes` inspection | `/read/{slug:path}`, `/reader/settings` | PASS |
| history routes present | `history_router.routes` inspection | `/history` | PASS |
| books endpoints present | `books_router.routes` inspection | GET /books, GET /books/{slug}, POST progress, complete, rate, mark-read | PASS |
| Full test suite | `.venv/bin/python -m pytest tests/ -q` | 103 passed in 6.64s | PASS |
| Phase 2 specific tests | `.venv/bin/python -m pytest tests/test_reader.py tests/test_rating.py tests/test_history.py -v` | 61 passed | PASS |

### Probe Execution

Step 7c: SKIPPED — no `probe-*.sh` files found in `scripts/`. No probes declared in any PLAN frontmatter.

### Requirements Coverage

| Requirement | Source Plan | Description | Status | Evidence |
|-------------|------------|-------------|--------|----------|
| READ-01 | 02-01, 02-05 | User can read any book in-app without leaving the site | SATISFIED | `GET /read/{slug:path}` proxies SE HTML via `reader/proxy.py`, renders in `.reader-content`. Chrome stripped (style tags decomposed, only `<main>` extracted). Local file cache prevents re-fetch. |
| READ-02 | 02-02 | Reading progress persists across sessions as chapter + section anchor | SATISFIED | `upsert_progress()` stores `anchor_id` + `progress_pct`. `reader.js` observes `main section[id]` via IntersectionObserver, saves on debounced scroll and tab close. Resume loads from DB and scrolls to anchor on DOMContentLoaded. |
| READ-03 | 02-04 | User can see reading history list (all books started or completed) | SATISFIED | `GET /history` renders card grid from `get_reading_history()` JOIN query. Completed badge vs progress bar. Empty state. History nav link in base.html. |
| RATE-01 | 02-03 | User can rate any book thumbs up or thumbs down from the detail page | SATISFIED | `POST /books/{slug}/rate` with `hx-post` from `_rating.html` partial. Widget on detail page, reader chrome bar, and history cards. |
| RATE-02 | 02-03 | User can update or remove their rating | SATISFIED | Toggle logic in `rate_book()`: same value → `delete_rating()`, different value → `upsert_rating()`. Tests verify switch and remove-on-active cycles. |

**All 5 phase requirement IDs (READ-01, READ-02, READ-03, RATE-01, RATE-02) are satisfied.**
No orphaned requirements found for Phase 2 in REQUIREMENTS.md.

### Anti-Patterns Found

| File | Line | Pattern | Severity | Impact |
|------|------|---------|----------|--------|
| `templates/books/detail.html` | 15 | "Coming soon" in comment (not rendered HTML) | INFO | Comment is stale documentation — describes old behavior before Phase 2. No user-visible output. Not a blocker. |

No `TBD`, `FIXME`, or `XXX` debt markers found in any Phase 2 modified files.
No stub patterns (empty returns, placeholder text, hardcoded empty arrays) found in Phase 2 files.

### Human Verification Required

#### 1. Auto-hide Chrome Bar

**Test:** Open a book in the reader. Stop scrolling and moving the mouse for 2 seconds.
**Expected:** The chrome bar (with Back link, title, progress%, etc.) fades to approximately 15% opacity. Moving the mouse over the bar or scrolling restores full opacity immediately.
**Why human:** CSS opacity transitions and idle timer behavior (`IDLE_MS=2000`, `reader-chrome--idle` class toggle) require browser rendering. Not testable with pytest.

#### 2. TOC Panel Slide-in and Navigation

**Test:** Open a book that has chapter entries (e.g. a novel). Click the ≡ TOC button in the chrome bar.
**Expected:** A panel slides in from the right showing chapter entries. Clicking a chapter scrolls to that section and closes the panel. The TOC button is absent on books with no TOC.
**Why human:** DOM animation (`translateX` CSS transition), scroll behavior on `<a href="#anchor">` click, and single-panel enforcement require a browser.

#### 3. Reader Settings — Immediate Apply and Persistence

**Test:** Open any book. Click the ⚙ settings gear. Toggle Dark mode. Change font to Sans. Change size to Large.
**Expected:** Background changes to dark (#1A1916) immediately without page reload; font changes instantly. Closing and reopening the book (or reloading) preserves all changed preferences.
**Why human:** CSS custom property application (`document.documentElement.style.setProperty`) and DB persistence via `POST /reader/settings` followed by reload require a live browser session.

#### 4. Progress Save on Tab Close and Resume

**Test:** Start reading a book, scroll 30-40% through, then close the browser tab. Reopen the book from the detail page.
**Expected:** The reader scrolls back to approximately where you left off (the saved section anchor or scroll percentage).
**Why human:** `sendBeacon` behavior on `visibilitychange`/`beforeunload` and resume scroll on `DOMContentLoaded` require a real browser; pytest's `TestClient` does not exercise these browser lifecycle events.

#### 5. Live SE HTML Chrome Strip

**Test:** Open any book via the Read CTA (requires internet connection to standardebooks.org on first load).
**Expected:** Book content renders without the Standard Ebooks site header/nav. No SE logo, no navigation bar, no inline `<style>` blocks from SE. Only the book prose, cover page, and book-internal navigation.
**Why human:** Verifying the actual SE HTML structure and chrome strip requires a live network request. Tests mock the proxy.

### Gaps Summary

No gaps identified. All 5 success criteria are verified in the codebase with substantive, wired, and data-flowing artifacts. The 5 human verification items are browser-behavior checks (animations, real network, tab-close events) that are inherently untestable with the automated test harness — they do not indicate incomplete implementation.

---

_Verified: 2026-05-28T00:00:00Z_
_Verifier: Claude (gsd-verifier)_
