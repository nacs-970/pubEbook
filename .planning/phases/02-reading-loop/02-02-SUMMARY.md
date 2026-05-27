---
phase: 02-reading-loop
plan: 02
subsystem: reader
tags: [reader, progress, reading-history, intersection-observer, sendbeacon, tdd]
dependency_graph:
  requires: [02-01]
  provides: [progress-endpoint, complete-endpoint, cta-conditional-states, reader-js]
  affects: [detail-page-cta, reading-history-db]
tech_stack:
  added: []
  patterns: [intersection-observer, sendbeacon-formdata, debounced-scroll, resume-on-load, 204-fire-and-forget, tdd-red-green]
key_files:
  created:
    - static/js/reader.js
  modified:
    - routes/books.py
    - templates/books/detail.html
    - templates/reader/reader.html
    - tests/test_reader.py
decisions:
  - "sendBeacon with FormData chosen over fetch() — fetch is cancelled on page unload; FormData is the correct body type for FastAPI Form(...) parameters (RESEARCH Open Question 2 resolved)"
  - "completeSent flag prevents duplicate POST /complete calls on repeated scroll-to-bottom events"
  - "Auto-complete threshold is 0.99 (not 1.0) to account for float imprecision in scroll position calculations"
  - "Intersection Observer uses rootMargin 0px 0px -80% 0px — triggers when top 20% of section enters viewport, matches the reading focus area"
metrics:
  duration: "~25 minutes"
  completed: "2026-05-27"
  tasks_completed: 2
  files_created: 1
  files_modified: 4
---

# Phase 2 Plan 02: Reading Progress Persistence Summary

Intersection Observer tracks current section anchor; debounced scroll saves progress every 2s via sendBeacon FormData; tab close triggers immediate save; reader resumes at saved anchor or percentage on next open; auto-complete sets completed=1 at 99%; detail page CTA now shows Read/Continue reading/Read again based on reading_history.

## Tasks Completed

| # | Task | Commit | Files |
|---|------|--------|-------|
| 1 (RED) | Failing tests — progress endpoints and CTA conditional states | a3ba279 | tests/test_reader.py |
| 1 (GREEN) | Progress/complete endpoints + detail handler + CTA template | 289e19d | routes/books.py, templates/books/detail.html |
| 2 | reader.js + reader.html script tag | 4209ade | static/js/reader.js, templates/reader/reader.html |

## Verification

All 71 tests pass (60 Phase 1 + 11 new in Plan 02-02):
```
71 passed in 4.21s
```

Plan verification command also passes:
```bash
.venv/bin/python -m pytest tests/test_reader.py tests/test_detail.py -x -q
# 48 passed
```

## Deviations from Plan

None — plan executed exactly as written.

## Key Implementation Notes

**Progress endpoint (routes/books.py):**
- `POST /books/{slug:path}/progress` accepts FormData via `Form(...)`, validates slug exists (404 on `NotFoundError`), delegates clamping to `upsert_progress()` which already clamps to [0.0, 1.0] (T-02-05 mitigated). Returns `Response(status_code=204)`.
- `POST /books/{slug:path}/complete` validates slug, calls `set_completed(db, full_slug, 1)`. Returns 204.
- `book_detail` handler now calls `get_reading_history_for_book(db, book["slug"])` and passes `history` to template context.

**reader.js architecture:**
- Observes `document.querySelectorAll("main section[id]")` — SE sections carry `id` attributes; h2/h3 do not (SEH-02 confirmed).
- `saveProgress()` constructs `FormData` with `progress_pct` and `anchor_id`, calls `navigator.sendBeacon(PROGRESS_URL, fd)` — survives page unload unlike `fetch()`.
- Auto-complete uses `completeSent` flag to ensure POST fires at most once per page session even on repeated scroll-to-bottom events.
- Resume order: anchor-by-id first (exact scroll), fallback to pct-based `window.scrollTo` if anchor not found.

**detail.html CTA conditional:**
- Three Jinja2 branches: `history['completed']` → "Read again"; `history['progress_pct'] > 0` → "Continue reading" with `#anchor_id` fragment; else → "Read".
- `id="read-cta-area"` replaces the per-book id from Plan 01 (detail page is per-book, so this is fine).

## Known Stubs

None. All implemented functionality is wired end-to-end. The `completeSent` flag resets on page reload (intentional — JS state, not persistent). Reader settings (data-* attributes) remain as deferred per Plan 01 — they are consumed by Plan 05.

## Threat Flags

No new threat surface. T-02-05 (progress_pct clamping) and T-02-08 (slug validation) mitigated as specified in the threat model.

## TDD Gate Compliance

- RED gate: commit `a3ba279` — `test(02-02)` prefix with 14 failing tests
- GREEN gate: commit `289e19d` — `feat(02-02)` prefix, all 14 tests passing

## Self-Check: PASSED

| Check | Result |
|-------|--------|
| static/js/reader.js exists | FOUND |
| routes/books.py modified (imports + endpoints + history context) | FOUND |
| templates/books/detail.html — three CTA states | FOUND |
| templates/reader/reader.html — reader.js script tag | FOUND |
| tests/test_reader.py — new test classes | FOUND |
| a3ba279 (test RED) | FOUND |
| 289e19d (feat GREEN) | FOUND |
| 4209ade (feat Task 2) | FOUND |
| reader.js observes main section[id] | FOUND |
| reader.js uses navigator.sendBeacon with FormData | FOUND |
| reader.js DEBOUNCE_MS = 2000 | FOUND |
| 71 total tests pass | PASSED |
