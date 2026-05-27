---
phase: 02-reading-loop
plan: 03
subsystem: rating
tags: [rating, htmx, partial, browse-badge, tdd]
dependency_graph:
  requires: [02-01, 02-02]
  provides: [rating-endpoint, rating-widget, browse-card-badge, reader-bar-rating]
  affects: [detail-page, reader-chrome, browse-grid, get_books-query]
tech_stack:
  added: []
  patterns: [htmx-outerHTML-swap, toggle-to-remove, left-join-denormalization, tdd-red-green]
key_files:
  created:
    - templates/books/_rating.html
    - tests/test_rating.py
  modified:
    - routes/books.py
    - templates/books/detail.html
    - templates/reader/reader.html
    - templates/books/list_partial.html
    - db/queries.py
    - static/css/app.css
decisions:
  - "Widget id uses slug | replace('/', '-') for valid CSS selector — HTMX hx-target uses querySelector; slashes in ID break selector parsing"
  - "hx-post URL retains slash-form slug; only the element id is sanitized"
  - "Inline badge in list_partial.html (no _book_card.html partial) — planner decision per PATTERNS.md"
  - "Rating widget in reader chrome bar right-aligned via margin-left: auto on reader-chrome__rating"
metrics:
  duration: "~20 minutes"
  completed: "2026-05-27"
  tasks_completed: 2
  files_created: 2
  files_modified: 6
---

# Phase 2 Plan 03: Rating System End-to-End Summary

HTMX thumbs-up/down rating widget shared across three surfaces (detail page, reader chrome bar, browse grid badge); POST /books/{slug}/rate toggles with D-13 remove-on-active; LEFT JOIN ratings in get_books() powers the browse card badge.

## Tasks Completed

| # | Task | Commit | Files |
|---|------|--------|-------|
| 1 (RED) | Failing tests — rating endpoint toggle, removal, switch, 400 | 9a05236 | tests/test_rating.py |
| 1 (GREEN) | rate_book endpoint + _rating.html partial + detail page integration | daab54f | routes/books.py, templates/books/_rating.html, templates/books/detail.html |
| 2 | Rating in reader bar + browse card badge + CSS | e8852e1 | templates/reader/reader.html, templates/books/list_partial.html, db/queries.py, static/css/app.css |

## Verification

All 78 tests pass (71 prior + 7 new in test_rating.py):
```
78 passed in 12.52s
```

Plan verification command also passes:
```bash
.venv/bin/python -m pytest tests/test_rating.py tests/test_reader.py tests/test_detail.py -x -q
# 55 passed
```

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] Slug with slashes produces invalid CSS selector for HTMX hx-target**
- **Found during:** Task 1 GREEN — design analysis before writing _rating.html
- **Issue:** The URL-form slug (e.g. `ebooks/jane-austen/pride-and-prejudice`) contains `/` characters. Using it directly in `id="rating-{{ slug }}"` produces `id="rating-ebooks/jane-austen/..."`. HTMX resolves `hx-target` via `document.querySelector()` — `/` is not a valid CSS identifier character, so the selector would fail silently (widget swap broken in browser even if tests pass).
- **Fix:** Used `slug | replace('/', '-')` for the element `id` and `hx-target` attribute. The `hx-post` URL retains the slash-form slug since that's a URL path, not a CSS selector.
- **Files modified:** templates/books/_rating.html
- **Commit:** daab54f

## Key Implementation Notes

**Rate endpoint toggle logic:**
- `existing["value"] == value` → `delete_rating()` (D-13 remove-on-active)
- `existing["value"] != value` OR no existing → `upsert_rating()` (switch or new)
- Returns `_rating.html` partial with updated `{"slug": slug, "rating": new_rating}`

**_rating.html widget:**
- `widget_id = "rating-" ~ slug | replace("/", "-")` — computed once at top of template
- Both buttons share the same `hx-target="#{{ widget_id }}"` and `hx-swap="outerHTML"`
- `aria-label="Thumbs up{% if rating == 'up' %} (active){% endif %}"` — accessible state

**get_books() LEFT JOIN:**
- Both `count_sql` and `data_sql` get `LEFT JOIN ratings r ON r.book_slug = b.slug`
- `data_sql` SELECT changed from `b.*` to `b.*, r.value AS rating_value`
- No risk of double-counting (ratings PK is book_slug — max one row per book)

**Reader chrome bar:**
- `routes/reader.py` already passes `rating` context (confirmed in Plan 01 code)
- Guard `{% if slug and rating is defined %}` — renders widget only when context present
- `.reader-chrome__rating` uses `margin-left: auto` to push widget right

## Known Stubs

None. All rating functionality is wired end-to-end. The reader auto-hide bar behavior (fade at idle) is deferred to Plan 05 per plan comments — the chrome bar layout is correct.

## Threat Flags

No new threat surface beyond the 02-03-PLAN.md threat model. T-02-09 (value validation) and T-02-10 (slug validation) implemented as specified.

## TDD Gate Compliance

- RED gate: commit `9a05236` — `test(02-03)` prefix with 7 failing tests
- GREEN gate: commit `daab54f` — `feat(02-03)` prefix, all 7 tests passing

## Self-Check: PASSED

| Check | Result |
|-------|--------|
| templates/books/_rating.html exists | FOUND |
| tests/test_rating.py exists | FOUND |
| routes/books.py rate_book endpoint | FOUND |
| routes/books.py book_detail passes rating context | FOUND |
| templates/books/detail.html includes _rating.html | FOUND |
| templates/reader/reader.html includes _rating.html | FOUND |
| templates/books/list_partial.html book-card__rating-badge | FOUND |
| db/queries.py get_books LEFT JOIN ratings | FOUND |
| static/css/app.css rating-btn styles | FOUND |
| 9a05236 (test RED) | FOUND |
| daab54f (feat GREEN) | FOUND |
| e8852e1 (feat Task 2) | FOUND |
| 78 total tests pass | PASSED |
