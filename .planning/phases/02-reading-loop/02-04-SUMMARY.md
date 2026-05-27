---
phase: 02-reading-loop
plan: 04
subsystem: ui
tags: [history, mark-read, htmx, partial, tdd, reading-history]

requires:
  - phase: 02-01
    provides: get_reading_history, set_completed, get_reading_history_for_book DB queries
  - phase: 02-03
    provides: _rating.html partial, rating widget include pattern, slug/replace CSS fix

provides:
  - GET /history route with card grid of started/completed books
  - history/list.html template with dual-link cards, progress bar, Completed badge
  - POST /books/{slug}/mark-read toggle endpoint (D-17)
  - _mark_read.html partial with HTMX outerHTML swap
  - History nav link in base.html
  - Secondary button CSS (.btn--secondary)
  - History card CSS (.book-card__reader-link, __progress-bar, __badge, __last-read)

affects:
  - 03-recommender (history data available for taste profile input)
  - any future plan touching books/detail.html (mark-read toggle now present)

tech-stack:
  added: []
  patterns:
    - "tdd-red-green: failing tests committed before implementation"
    - "htmx-outerHTML-swap-on-button: no ID with slug needed when swapping trigger element directly"
    - "dual-anchor-card: sibling <a> elements (reader-link + title-link) — no nested anchors"

key-files:
  created:
    - routes/history.py
    - templates/history/list.html
    - templates/books/_mark_read.html
    - tests/test_history.py
  modified:
    - templates/base.html
    - main.py
    - routes/books.py
    - templates/books/detail.html
    - static/css/app.css

key-decisions:
  - "mark-read partial uses hx-swap=outerHTML on the button itself — no ID with slug needed since HTMX swaps the trigger element directly (no CSS selector with / characters)"
  - "mark-read toggle placed AFTER rating widget div in detail.html (not before as comment implied)"
  - "history route: INNER JOIN on books ensures orphan history rows never cause rendering errors"

patterns-established:
  - "Pattern: outerHTML swap on trigger button avoids slug-in-CSS-selector problem entirely"
  - "Pattern: dual sibling <a> cards — never nested anchors (HTML validity)"

requirements-completed:
  - READ-03

duration: ~20min
completed: "2026-05-28"
---

# Phase 2 Plan 04: Reading History and Mark-Read Toggle Summary

**Reading history page at /history with dual-link card grid, progress bars, Completed badges, and manual mark-read/unread toggle on detail pages via HTMX outerHTML swap**

## Performance

- **Duration:** ~20 minutes
- **Started:** 2026-05-28 (wave 4)
- **Completed:** 2026-05-28
- **Tasks:** 2 (each TDD: RED + GREEN)
- **Files modified:** 9 (4 created, 5 modified)

## Accomplishments

- GET /history returns card grid of all started/completed books ordered by last_read_at DESC
- History cards: cover/progress area links to reader at saved anchor; title links to detail page (dual sibling `<a>` elements)
- Completed badge shown for completed books; progress bar with fill % for in-progress books
- "History" link added to main site nav (D-18)
- POST /books/{slug}/mark-read toggles `completed` 0↔1, creates history row if none exists (D-17)
- _mark_read.html partial with `hx-swap="outerHTML"` on the button directly — no slug ID needed
- All 75 tests pass (prior 67 + 8 new in test_history.py)

## Task Commits

Each task was committed atomically (TDD pattern):

1. **Task 1 RED — Failing tests for history page** — `5ba3e46` (test)
2. **Task 1 GREEN — History route, template, nav, main.py, CSS** — `8b5e81f` (feat)
3. **Task 2 GREEN — Mark-read endpoint, partial, detail.html** — `d8eb142` (feat)

_Note: Task 2 RED tests were included in the Task 1 RED commit (single test file covers both tasks)._

## Files Created/Modified

- `routes/history.py` — GET /history using get_reading_history, cover_url normalization
- `templates/history/list.html` — card grid with dual links, progress bar / Completed badge, last-read date, rating widget
- `templates/books/_mark_read.html` — HTMX partial button with outerHTML swap; label switches between "Mark as read" / "Mark as unread"
- `tests/test_history.py` — 20 tests covering history page, empty state, card rendering, and mark-read toggle
- `templates/base.html` — added History nav link
- `main.py` — registered history_router
- `routes/books.py` — added `mark_read` endpoint after `rate_book`
- `templates/books/detail.html` — added mark-read toggle include after rating widget
- `static/css/app.css` — history card CSS classes, `.btn--secondary`, `.book-detail__mark-read`

## Decisions Made

- **outerHTML swap on button without ID**: The `_mark_read.html` partial uses `hx-swap="outerHTML"` directly on the `<button>` element with no `hx-target`. HTMX swaps the trigger element by default — this avoids constructing any CSS ID with the slug (which would contain `/` characters, causing selector failures as learned in 02-03).
- **mark-read placed after rating widget**: Positioned after `book-detail__rating` div per plan action body instruction ("below the rating widget block"), superseding the stale placeholder comment that was positioned before the rating widget.

## Deviations from Plan

None — plan executed exactly as written. The `_mark_read.html` partial was implemented without an explicit `hx-target` attribute (using HTMX's default trigger-element swap behavior) rather than constructing a slug-based ID. This is consistent with the SLUG-IN-CSS-SELECTOR antipattern discovered in 02-03 and is the cleanest approach per the plan spec.

## Known Stubs

None. All history and mark-read functionality is wired end-to-end.

## Threat Flags

No new threat surface beyond the 02-04-PLAN.md threat model.
- T-02-12 mitigated: `db["books"].get(full_slug)` validates slug before any write in `mark_read`
- T-02-13 accepted: `get_reading_history` uses hardcoded `ORDER BY last_read_at DESC`
- T-02-14 accepted: cover_url normalization mirrors books.py pattern

## TDD Gate Compliance

- RED gate: commit `5ba3e46` — `test(02-04)` prefix, all history + mark_read tests failing (405/404 for unimplemented routes)
- GREEN gate: commit `8b5e81f` — `feat(02-04)` Task 1, 12 history tests passing
- GREEN gate: commit `d8eb142` — `feat(02-04)` Task 2, 8 mark_read tests passing; 75 total

## Self-Check: PASSED

| Check | Result |
|-------|--------|
| routes/history.py exists | FOUND |
| templates/history/list.html exists | FOUND |
| templates/books/_mark_read.html exists | FOUND |
| tests/test_history.py exists | FOUND |
| base.html contains /history link | FOUND |
| main.py registers history_router | FOUND |
| routes/books.py mark_read endpoint | FOUND |
| templates/books/detail.html includes _mark_read.html | FOUND |
| 5ba3e46 (test RED) | FOUND |
| 8b5e81f (feat GREEN T1) | FOUND |
| d8eb142 (feat GREEN T2) | FOUND |
| 75 total tests pass | PASSED |

---
*Phase: 02-reading-loop*
*Completed: 2026-05-28*
