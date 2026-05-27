---
phase: 02-reading-loop
plan: 01
subsystem: reader
tags: [reader, proxy, schema, routes, templates, css, tdd]
dependency_graph:
  requires: []
  provides: [reader-route, reader-template, reader-css, se-proxy, ratings-schema, anchor-id-migration]
  affects: [detail-page-cta, db-schema]
tech_stack:
  added: []
  patterns: [se-html-proxy, cache-hit-no-network, trusted-source-injection, slug-normalization, tdd-red-green]
key_files:
  created:
    - reader/__init__.py
    - reader/proxy.py
    - routes/reader.py
    - templates/reader/reader.html
    - tests/test_reader.py
  modified:
    - db/schema.py
    - db/queries.py
    - main.py
    - static/css/app.css
    - templates/books/detail.html
    - tests/test_detail.py
decisions:
  - "reader.html is standalone (not extending base.html) — needs full <html>/<body> control for data-* reader preference attributes (D-06)"
  - "Style tags stripped from entire soup (not just <main>) via decompose() — avoids CDATA parsing issues (SEH-07, Pitfall 3)"
  - "Footer elements inside <main> preserved — those are book content (letter signatures), not SE chrome (Pitfall 8, SEH-04)"
  - "test_detail_contains_read_cta_disabled renamed to test_detail_contains_read_cta_active — Rule 3 deviation: blocking update caused by Plan 02-01 replacing disabled CTA"
metrics:
  duration: "~30 minutes"
  completed: "2026-05-27"
  tasks_completed: 2
  files_created: 5
  files_modified: 6
---

# Phase 2 Plan 01: SE Reader Proxy and Route Summary

SE single-page HTML fetched, chrome-stripped, and cached; reader shell renders content with a static chrome bar and Back link; detail page Read CTA changed from disabled span to active anchor linking to /read/{slug}.

## Tasks Completed

| # | Task | Commit | Files |
|---|------|--------|-------|
| 1 (RED) | Failing tests — proxy, schema, route | ec165e5 | tests/test_reader.py |
| 1 (GREEN) | SE proxy + schema extension + reader route | 4d67825 | reader/__init__.py, reader/proxy.py, db/schema.py, db/queries.py, routes/reader.py, main.py, templates/reader/reader.html |
| 2 (RED) | Failing tests — template, CSS, detail CTA | 1328c4a | tests/test_reader.py |
| 2 (GREEN) | Reader template + CSS + active Read CTA | a8b0b6f | templates/reader/reader.html, templates/books/detail.html, static/css/app.css, tests/test_reader.py, tests/test_detail.py |

## Verification

All 60 tests pass (42 Phase 1 + 18 new in test_reader.py):
```
60 passed in 2.66s
```

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] asyncio.get_event_loop() deprecated — replaced with asyncio.run()**
- **Found during:** Task 1 GREEN — test_cache_hit_returns_without_network
- **Issue:** `asyncio.get_event_loop().run_until_complete()` raises RuntimeError ("There is no current event loop in thread 'MainThread'") in Python 3.14
- **Fix:** Changed to `asyncio.run()` — the correct modern API
- **Files modified:** tests/test_reader.py
- **Commit:** 4d67825

**2. [Rule 1 - Bug] AsyncMock for synchronous raise_for_status produced RuntimeWarning**
- **Found during:** Task 1 GREEN — test_cache_miss_fetches_and_caches
- **Issue:** httpx's `raise_for_status()` is a synchronous method; using `AsyncMock` produced "coroutine was never awaited" RuntimeWarning
- **Fix:** Changed to `MagicMock()` for mock_response and mock_response.raise_for_status
- **Files modified:** tests/test_reader.py
- **Commit:** 4d67825

**3. [Rule 3 - Blocking] test_detail_contains_read_cta_disabled asserted old behavior**
- **Found during:** Task 2 — detail.html CTA replacement breaks existing test
- **Issue:** test_detail.py TestBookDetail::test_detail_contains_read_cta_disabled asserted "Coming soon" in response and no href="/read..." — directly contradicts Plan 02-01's done criteria
- **Fix:** Renamed test to test_detail_contains_read_cta_active; updated assertions to verify active link is present and "Coming soon" is absent. This is a Rule 3 deviation (blocking issue directly caused by current task's changes).
- **Files modified:** tests/test_detail.py
- **Commit:** a8b0b6f

## Key Implementation Notes

**SE proxy architecture:**
- `reader/proxy.py` uses `CACHE_DIR = Path("data/book-cache")` as a module-level constant — patchable in tests via `monkeypatch.setattr(proxy_mod, "CACHE_DIR", ...)`
- Cache path: `{slug.lstrip("/").replace("/", "_")}.html` — prevents directory traversal (T-02-04)
- `style_tag.decompose()` on all soup style tags (not just inside main) — ensures removal even if lxml restructures the tree
- `<footer>` elements inside `<main>` are preserved per SEH-04 (book content, not chrome)

**Schema migration (idempotent):**
- `ratings` table: `if_not_exists=True` — safe on re-run
- `anchor_id` column: `if "anchor_id" not in db["reading_history"].columns_dict:` then `add_column()` — sqlite-utils 3.39 add_column has no `if_not_exists` parameter (Assumption A3 confirmed)

**Route behavior:**
- `ValueError` or `httpx.HTTPError` from proxy → soft error state template (200 with error=True), not 500
- Cover URL normalized to absolute before passing to template (mirrors books.py pattern)

**Template:**
- `reader.html` is standalone (does not extend base.html) — required for full `<html>/<body>` control over data-* reader preference attributes
- HTMX 2.0.4 CDN only; pretext and htmx-ext-sse excluded per Q4 resolution (deferred)
- `{{ book_html | safe }}` with trusted-source comment documenting T-02-02 acceptance

## Known Stubs

None. All implemented functionality is wired end-to-end. The reader preferences (data-* attributes) are set from the database but CSS custom properties are not yet applied by client-side JS — that is intentional deferral to Plan 05 (D-01 auto-hide, D-06 preferences). The static chrome bar is correct for Plan 01 per spec.

## Threat Flags

No new threat surface beyond the threat model in 02-01-PLAN.md. T-02-01 through T-02-04 and T-02-SC are all addressed as specified.

## Self-Check: PASSED

| Check | Result |
|-------|--------|
| reader/__init__.py exists | FOUND |
| reader/proxy.py exists | FOUND |
| routes/reader.py exists | FOUND |
| templates/reader/reader.html exists | FOUND |
| tests/test_reader.py exists | FOUND |
| 02-01-SUMMARY.md exists | FOUND |
| db/schema.py modified | FOUND |
| db/queries.py modified | FOUND |
| main.py modified | FOUND |
| static/css/app.css modified | FOUND |
| templates/books/detail.html modified | FOUND |
| tests/test_detail.py modified | FOUND |
| ec165e5 (test RED 1) | FOUND |
| 4d67825 (feat GREEN 1) | FOUND |
| 1328c4a (test RED 2) | FOUND |
| a8b0b6f (feat GREEN 2) | FOUND |
| All 60 tests pass | PASSED |
