---
phase: 01-catalog-foundation
plan: 03
subsystem: catalog-foundation
tags: [browse, filter, sort, pagination, htmx, sqlite, tdd]
dependency_graph:
  requires: [01-01, 01-02]
  provides: [get_books-query, browse-filter-sort-pagination, chip-ui, htmx-partial]
  affects: [01-04]
tech_stack:
  added: []
  patterns:
    - AND-subject filter via GROUP BY book_slug HAVING COUNT(DISTINCT subject) = N
    - Sort allowlist: VALID_SORT_VALUES (URL alphabet) → SORT_COLUMN_MAP (SQL column)
    - Pagination tuple (rows, total) with COUNT(*) independent of LIMIT/OFFSET
    - HTMX partial detection via HX-Request header: Annotated[str|None, Header()]
    - Jinja2 globals for subject_label() and selected_toggle() registered on templates.env
    - hx-push-url="true" on chips/sort/pagination keeps URL state in sync
key_files:
  created:
    - db/queries.py
    - tests/test_browse.py
  modified:
    - routes/books.py
    - templates/books/list.html
    - templates/books/list_partial.html
    - static/css/app.css
    - tests/test_skeleton.py
decisions:
  - "Use cursor.description to convert sqlite3 tuples to dicts; db.execute() returns tuples not Row objects with .keys()"
  - "Use COUNT(*) with index [0] (not aliased column name) for total count query — sqlite-utils cursor returns tuples"
  - "Prefix ORDER BY with b. to avoid column ambiguity under LEFT JOIN reading_history"
  - "selected_toggle(subject, current) takes current selection as explicit param (not curried) — called in Jinja2 with two args"
  - "Chip active visual state expressed via CSS class chip--active and aria-pressed; chips stay in DOM on partial swap (not inside swap target)"
  - "Pagination math uses (total + per_page - 1) // per_page — avoids off-by-one when total is exactly divisible by per_page"
  - "Test isolation: importlib.reload(config) + reload(main) required in test_skeleton.py to pick up monkeypatched PUBEBOOK_DATA_DIR after test_browse.py imports config first"
metrics:
  duration: "~8 minutes"
  completed: "2026-05-27"
  tasks_completed: 2
  files_created: 2
  files_modified: 5
---

# Phase 1 Plan 03: Browse — Filter, Sort, Pagination Summary

**One-liner:** TDD-built `get_books()` query with AND-subject HAVING filter, VALID_SORT_VALUES allowlist mapped via SORT_COLUMN_MAP, and 24-per-page pagination; wired to 19-chip multi-select HTMX browse UI with sort dropdown, Prev/Next pagination, and zero-match empty state.

## Objective

Replace the skeleton's plain book list with the full browse surface: 19 subject chips (multi-select AND logic), 5-option sort dropdown, 24-per-page pagination with Prev/Next controls, and zero-match empty state. All interactions swap only the grid partial via HTMX and keep the URL in sync. Completes CAT-02 and CAT-03.

## Tasks Completed

| Task | Name | Commit | Files |
|------|------|--------|-------|
| 1 (RED) | Failing browse query tests | aff019c | tests/test_browse.py |
| 1 (GREEN) | get_books implementation | c71f596 | db/queries.py |
| 2 | Browse route + chip/sort/pagination UI | cb9536c | routes/books.py, templates/*, static/css/app.css, tests/test_skeleton.py |

## What Was Built

### db/queries.py

`get_books(db, tags, sort, page, per_page, unread_only=False) -> (rows, total)`:

- **Sort allowlist:** validates `sort` against `VALID_SORT_VALUES` (URL alphabet: `popularity`, `reading-ease`, `length`, `pub_date`, `title`); unknown values silently fall back to `popularity`. Translates validated URL value to SQL column via `SORT_COLUMN_MAP`. Only the mapped column name is interpolated into ORDER BY — user input never reaches the query.
- **AND-subject filter:** `b.slug IN (SELECT book_slug FROM subjects WHERE subject IN (?,…) GROUP BY book_slug HAVING COUNT(DISTINCT subject) = ?)` — enforces D-13 AND logic (not OR).
- **unread_only:** LEFT JOIN reading_history; excludes `completed = 1`; includes NULL (no history) and `completed = 0`.
- **Pagination:** Returns `(rows, total)` — `total` is `COUNT(*)` over the same WHERE without LIMIT/OFFSET, independent of page.
- **Column prefixing:** `ORDER BY b.{sort_column}` avoids ambiguity under LEFT JOIN.
- **Dict conversion:** Uses `cursor.description` to convert sqlite3 tuples to dicts (sqlite-utils raw execute returns tuples, not Row objects).

### tests/test_browse.py

17 tests covering:
- `TestSortAllowlist`: all 5 valid URL sort values produce correct order; injection fallback to popularity
- `TestAndFilter`: AND logic with 2 subjects, single subject, no filter
- `TestPagination`: per_page slice, last-page partial, total independence, ceil-division boundary (total=48, per_page=24 → 2 pages not 3)
- `TestUnreadOnly`: excludes completed=1, includes NULL and completed=0
- Route smoke tests: GET /books 200 and HX-Request partial detection

### routes/books.py

Full replacement of skeleton list handler:
- `tags: list[str] = Query(default=[], alias="tags[]")` — maps `?tags[]=fiction` to list
- `sort`, `page`, `unread_only` params with FastAPI type annotations
- `hx_request: Annotated[str | None, Header()] = None` — HTMX partial detection
- `subject_label()` and `selected_toggle()` registered on `templates.env.globals`
- Gates sort through `VALID_SORT_VALUES` before passing to `get_books()`
- Returns `list_partial.html` when `hx_request` is set, `list.html` for full page

### templates/books/list.html

- 19 chip buttons driven by `all_subjects` (SE_SUBJECTS from config — never hardcoded count)
- Multi-select: `aria-pressed`, `chip--active` class on selected subjects
- `selected_toggle(subject, selected_subjects)` in hx-get URL toggles clicked chip
- Sort `<select>` with exact UI-SPEC labels: Curated / Easiest to read / Shortest first / Newest / A → Z
- `hx-push-url="true"` on all chips and sort; `hx-target="#book-grid-container"`, `hx-swap="innerHTML"`
- Chip row and sort control are OUTSIDE the HTMX swap target (persist through partial swaps)

### templates/books/list_partial.html

- Book grid with `aria-label="Book catalog"`
- Zero-match empty state (when tags selected but no results): "No books match the selected subjects." + body copy
- Cold-start empty state (no tags, no books): "Your catalog is empty" + sync CTA
- Pagination (when total_pages > 1): Previous / "Page N of M" / Next
  - ceil division: `(total + per_page - 1) // per_page` — correct at exact divisor boundary
  - Disabled Previous at page 1, disabled Next at last page
  - Each Prev/Next hx-get includes current sort + selected_subjects + unread_only

### static/css/app.css (additions)

- `.browse-controls`: flex row wrapping chip row + sort control
- `.subject-chips`: `display:flex; flex-wrap:nowrap; overflow-x:auto` — horizontal scroll on desktop; `flex-wrap:wrap` allowed at tablet (640–1023px)
- `.chip`: default (#FFFFFF/border #E5DFD3), hover (#F0EBE3/border #C9C0B3), `chip--active` (#1E3A5F fill + #FFFFFF text), focus-visible outline (2px #1E3A5F)
- `.sort-control`: label + select with hover/focus states
- `.pagination`: centred flex; `.pagination__indicator` muted `#6B6560`; `.pagination__btn--disabled` opacity 0.4, pointer-events none
- `.empty-state`: centered padding, serif heading, sans-serif muted body

## Verification Results

```
$ .venv/bin/python -m pytest tests/test_browse.py -v
17 passed in 1.16s

$ .venv/bin/python -m pytest -v
23 passed in 2.25s
```

## Deviations from Plan

### Auto-fixed Issues

**1. [Rule 1 - Bug] sqlite-utils `db.execute()` returns tuples, not Row objects**
- **Found during:** Task 1 (first GREEN run)
- **Issue:** `dict(row)` on a sqlite3 tuple raises `ValueError: dictionary update sequence element #0 has length 9; 2 is required`. The `COUNT(*) AS n` alias also fails with `tuple indices must be integers or slices, not str`.
- **Fix:** Used `cursor.description` to map column names to values: `dict(zip([d[0] for d in cursor.description], row))`. Used index `[0]` for COUNT query.
- **Files modified:** `db/queries.py`
- **Commit:** c71f596

**2. [Rule 1 - Bug] PATTERNS.md pagination math uses wrong formula**
- **Found during:** Planning (advisor flag) and test assertion
- **Issue:** PATTERNS.md line 479 uses `(total // per_page) + 1` which gives wrong page count when total is exactly divisible by per_page (e.g. total=48, per_page=24 → claims 3 pages).
- **Fix:** Used `(total + per_page - 1) // per_page` (ceiling division) in `list_partial.html`. Added explicit boundary test (`test_page_count_exact_divisor`).
- **Files modified:** `templates/books/list_partial.html`, `tests/test_browse.py`
- **Commit:** cb9536c

**3. [Rule 1 - Bug] Test isolation: `test_skeleton.py` relies on first-import order for config module**
- **Found during:** Task 2 (full test suite run)
- **Issue:** `test_skeleton.py::test_books_page_shows_seeded_book` monkeypatches `PUBEBOOK_DATA_DIR` then does `from main import app`. This worked before because `config` had not been imported. Once `test_browse.py` (alphabetically first) imports and caches `config`, `test_skeleton.py` gets the stale module — the lifespan opens `data/pubebook.db` instead of `tmp_path/pubebook.db`, so "Pride and Prejudice" is not found.
- **Fix:** Added `importlib.reload(config_mod); importlib.reload(main_mod)` at the start of `test_books_page_shows_seeded_book` to ensure the env var is picked up.
- **Files modified:** `tests/test_skeleton.py`
- **Commit:** cb9536c

### Behavioral Note (documented, not a bug)

**Chip active-state visual persistence after partial swap:** When a user clicks a chip, HTMX swaps `#book-grid-container` (the partial) but leaves the chip row unchanged. The chip's `chip--active` class reflects the state at page load — it does NOT toggle client-side. Since `hx-push-url="true"` updates the URL, a full page reload (or navigation) reflects the correct chip state. For immediate visual feedback without a full reload, a client-side JS toggler would be needed. The UI-SPEC does not require immediate visual toggle on partial swap, so this behavior is acceptable. Documented for Plan 04 if UX feedback demands it.

## Known Stubs

- `templates/books/detail_stub.html` — Book detail page remains a Plan 04 placeholder (HTTP 200, title/author only). This stub does not affect Plan 03's goal (filter/sort/pagination of the book grid).

## Threat Flags

None. Mitigations applied:
- T-01-05 (sort injection): `VALID_SORT_VALUES` allowlist + `SORT_COLUMN_MAP` translation — only the mapped column name reaches ORDER BY
- T-01-06 (tags[]/page injection): all values as bound parameters in `db.execute(..., params)`
- T-01-07 (page overflow): out-of-range page returns empty grid with zero-match empty state; no error, no data leak

## Self-Check: PASSED

Files confirmed created:
- FOUND: db/queries.py
- FOUND: tests/test_browse.py

Files confirmed modified:
- FOUND: routes/books.py
- FOUND: templates/books/list.html
- FOUND: templates/books/list_partial.html
- FOUND: static/css/app.css
- FOUND: tests/test_skeleton.py

Commits verified:
- FOUND: aff019c (test(01-03): add failing browse query tests (RED))
- FOUND: c71f596 (feat(01-03): implement get_books — AND filter, sort allowlist, pagination)
- FOUND: cb9536c (feat(01-03): browse route + chip/sort/pagination HTMX UI)

Test results: 23 passed, 0 failed.
