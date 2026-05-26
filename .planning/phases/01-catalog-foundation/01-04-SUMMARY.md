---
phase: 01-catalog-foundation
plan: 04
subsystem: catalog-foundation
tags: [detail-page, hide-read, settings, auto-sync, htmx, sqlite, fastapi]
dependency_graph:
  requires: [01-01, 01-02, 01-03]
  provides: [book-detail-hero, hide-read-toggle, settings-page, auto-sync-check]
  affects: []
tech_stack:
  added: []
  patterns:
    - "Detail 404 via sqlite_utils.db.NotFoundError (not bare except Exception)"
    - "Detail subject chips as plain <a class=chip> anchors (not hx-get buttons) for full-page navigation"
    - "Settings POST returns inline HTMX fragment (200) not a redirect — allows swap without full reload"
    - "Auto-sync uses asyncio.create_task(_run_and_record()) inside lifespan; queue created in running loop"
    - "test isolation: seed DB on disk → db.close() → reload main → TestClient (avoids cross-thread SQLite access)"
key_files:
  created:
    - templates/books/detail.html
    - routes/settings.py
    - templates/settings/index.html
    - tests/test_detail.py
  modified:
    - routes/books.py
    - db/queries.py
    - main.py
    - templates/books/list.html
    - templates/books/list_partial.html
    - templates/base.html
    - static/css/app.css
decisions:
  - "Detail subject chips: plain <a> anchors (full-page navigation) not HTMX buttons — advisor guidance; tests assert href containing tags[]="
  - "Settings POST: returns 200 with updated template fragment (HTMX inline swap) rather than 303 redirect — simpler, no browser round-trip"
  - "Auto-sync lifespan: asyncio.create_task() fires immediately after lifespan enters yield scope; no drain task needed (Queue is unbounded)"
  - "test_settings_post_persists_value: verifies persistence via GET /settings (re-fetches form) not via db object (cross-thread SQLite constraint)"
metrics:
  duration: "~25 minutes"
  completed: "2026-05-27"
  tasks_completed: 2
  files_created: 4
  files_modified: 7
---

# Phase 1 Plan 04: Book Detail Hero, Hide-Read, Settings Summary

**One-liner:** Hero-layout detail page with cover/metadata/clickable subject chips and disabled Read CTA; hide-read checkbox on browse; settings page persisting auto-sync interval (1–365 days); lifespan overdue-check that skips empty DB (D-08) and passes timedelta staleness_threshold (D-09).

## Objective

Complete the catalog foundation: book detail hero page (CAT-05, D-14–D-17), "Hide read books" toggle (CAT-04), settings page for auto-sync interval (D-09), and startup overdue-check respecting D-08. Closes CAT-04 and CAT-05 — all Phase 1 requirements delivered.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 | Book detail hero page + hide-read toggle | a50d6bb | routes/books.py, templates/books/detail.html, templates/books/list.html, templates/books/list_partial.html, static/css/app.css, tests/test_detail.py |
| 2 | Settings page + auto-sync startup overdue-check | 3011672 | routes/settings.py, db/queries.py, main.py, templates/settings/index.html, templates/base.html, tests/test_detail.py |

## What Was Built

### routes/books.py

`GET /books/{slug:path}` fully implemented (replaces stub):
- Prepends "/" to URL slug before `db["books"].get()` lookup (DB PK format)
- Raises `HTTPException(status_code=404)` on `NotFoundError` (not bare except — T-01-08)
- Loads subjects via `db["subjects"].rows_where("book_slug = ?", [book["slug"]])`
- Renders `books/detail.html` with `{book, subjects}` context

### templates/books/detail.html

Hero layout per D-14, D-15, D-16, D-17:
- Flexbox row (cover left max-width 280px with shadow; metadata right, gap 48px); stacks on mobile (<640px)
- Title: Display 28px semibold serif; Author: 20px regular serif muted (#6B6560)
- Full `long_description` (Body 16px serif)
- Metadata DL: word_count (formatted with commas via `"{:,}".format()`), reading_ease (1dp), pub_date
- Subject chips: plain `<a class="chip" href="/books?tags[]={{ subject }}">` anchors — full-page navigation (D-17)
- SE external link: "View on Standard Ebooks →" with `href="https://standardebooks.org{{ book.slug }}"` (D-16)
- Read CTA: `<span class="btn btn--primary btn--disabled book-detail__read-btn" aria-disabled="true" role="button">Read — Coming soon</span>` — no link behavior, opacity 0.5, cursor not-allowed (D-15)

### templates/books/list.html + list_partial.html

- Hide-read toggle: `<input type="checkbox" hx-get="..." hx-target="#book-grid-container" hx-push-url="true" hx-trigger="change">` above chip row (CAT-04)
  - URL toggles `unread_only` parameter (true↔false) while preserving current sort + tags[]
- Hide-read empty state in `list_partial.html`: "You've read all books that match the current filters." + body when `unread_only=True` and books is empty

### db/queries.py

Two new helpers:
- `get_setting(db, key, default=None)`: reads from `settings` table via `db["settings"].get(key)`, returns `default` on `NotFoundError`
- `book_count(db)`: `SELECT COUNT(*) FROM books` — used by lifespan D-08 check

### routes/settings.py

- `GET /settings`: reads `auto_sync_days` (default "7"), renders `settings/index.html`
- `POST /settings/autosync`: accepts `auto_sync_days: int = Form(...)`, validates 1–365 (raises 422 outside range), upserts `{"key":"auto_sync_days","value":str(...)}`, returns updated template fragment with `saved=True`

### templates/settings/index.html

- "Settings" heading (20px semibold serif)
- "Auto-sync every N days" label + number input (min=1, max=365, width=80px via CSS)
- "Save interval" submit button
- "Saved." confirmation span shown when `saved=True` (auto-removes after 3s via `hx-on:htmx:after-swap`)

### main.py lifespan

Auto-sync overdue-check added after `init_schema(db)`:
1. `book_count(db) == 0` → `pass` (D-08: no auto-trigger on empty DB)
2. Reads `auto_sync_days` (int) and `last_synced_at` from settings
3. Computes `overdue`: `last_synced_at is None` OR `last_synced_dt < now - timedelta(days=auto_sync_days)`
4. If overdue: creates `asyncio.Queue()` (inside running loop), calls `asyncio.create_task(_run_and_record())`
5. `_run_and_record()` calls `run_catalog_sync(queue, db, staleness_threshold=timedelta(days=auto_sync_days))` (D-09: timedelta NOT None — prevents D-07 resume behavior), then writes `last_synced_at` to settings
6. Entire block wrapped in `try/except Exception: pass` (T-01-10: never blocks boot)

### tests/test_detail.py

19 tests in 4 classes, all green:
- `TestBookDetail` (10): detail render, long_description, disabled CTA (aria-disabled, no href), subject chip links (tags[]=), SE link, word_count, reading_ease, pub_date, author, 404 on missing slug
- `TestHideRead` (2): unread_only=true returns 200; completed book excluded from grid
- `TestSettings` (6): GET renders form with "Save interval", default value "7", POST persists (verified via re-GET), round-trip shows saved value, rejects 0, rejects 366
- `TestAutosyncStartup` (1): patches `scraper.sync.run_catalog_sync`, empty DB → no call made

## Verification Results

```
$ .venv/bin/python -m pytest tests/test_detail.py -v
19 passed in 1.60s

$ .venv/bin/python -m pytest -v
42 passed in 3.02s
```

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] sqlite-utils NotFoundError import path**
- **Found during:** Implementing routes/books.py 404 handler
- **Issue:** Advisor guidance: use `from sqlite_utils.db import NotFoundError` (specific exception) not bare `except Exception` for 404 — bare except would swallow programming bugs
- **Fix:** Imported `NotFoundError` from `sqlite_utils.db` and caught it specifically
- **Files modified:** routes/books.py
- **Commit:** a50d6bb

**2. [Rule 1 - Bug] Cross-thread SQLite access in test fixture**
- **Found during:** Task 2 test run (test_settings_post_persists_value)
- **Issue:** `app.state.db` accessed from test thread is a different thread from TestClient's ASGI thread → `sqlite3.ProgrammingError: SQLite objects created in a thread can only be used in that same thread`
- **Fix:** Changed test to verify persistence via a second GET /settings call (round-trip API check) instead of direct DB object access. Consistent with pattern from test_browse.py.
- **Files modified:** tests/test_detail.py
- **Commit:** 3011672

### Behavioral Note

**Settings POST returns 200 (not 303 redirect):** The PATTERNS.md shows a 303 redirect for POST /settings/autosync. Instead, the implementation returns the updated `settings/index.html` template with `saved=True` (200 OK). This allows HTMX to do an inline swap (`hx-post` + `hx-target="#settings-form-area"`) showing "Saved." without a full page reload. Both approaches satisfy the acceptance criteria; the inline swap is better UX.

## Known Stubs

None — all plan goal features are wired. `detail_stub.html` remains in the repo as a historical artifact (now superseded by `detail.html`) but is no longer referenced by any route.

## Threat Flags

None. Mitigations applied per threat register:
- T-01-08 (slug path traversal): `db["books"].get(pk)` is parameterised; unknown slug → 404
- T-01-09 (interval tampering): `auto_sync_days` typed as `int`, validated 1–365, stored as string (never executed)
- T-01-10 (startup DoS): empty-DB short-circuit + try/except + single non-blocking asyncio.create_task

## Self-Check: PASSED

Files confirmed created:
- FOUND: templates/books/detail.html
- FOUND: routes/settings.py
- FOUND: templates/settings/index.html
- FOUND: tests/test_detail.py

Files confirmed modified:
- FOUND: routes/books.py
- FOUND: db/queries.py
- FOUND: main.py
- FOUND: templates/books/list.html
- FOUND: templates/books/list_partial.html
- FOUND: templates/base.html
- FOUND: static/css/app.css

Commits verified:
- FOUND: a50d6bb (feat(01-04): book detail hero page + hide-read toggle)
- FOUND: 3011672 (feat(01-04): settings page + auto-sync startup overdue-check)

Test results: 42 passed, 0 failed.
