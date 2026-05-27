---
phase: 02-reading-loop
plan: "05"
subsystem: reader
tags: [reader, settings, auto-hide, css-custom-properties, panels, javascript]
dependency_graph:
  requires: [02-01, 02-02, 02-03]
  provides: [reader-settings-endpoint, auto-hide-chrome, toc-panel, settings-panel, reader-prefs-css]
  affects: [routes/reader.py, static/js/reader.js, static/css/app.css, templates/reader/reader.html]
tech_stack:
  added: []
  patterns:
    - CSS custom properties applied from body data-* attributes via JS on page load
    - Fire-and-forget fetch POST for preference persistence (not HTMX — no page reload)
    - Single-panel enforcement via shared openPanel/closePanel helpers
    - Idle timer pattern for auto-hide UI (clearTimeout + setTimeout on events)
key_files:
  created: []
  modified:
    - routes/reader.py
    - templates/reader/reader.html
    - static/js/reader.js
    - static/css/app.css
    - tests/test_reader.py
decisions:
  - "Settings buttons use data-key/data-value + fetch POST (not HTMX) — immediate CSS apply without page reload (D-06, critical_antipatterns)"
  - "TOC button hidden when toc list is empty — conditional render, panel not added to DOM"
  - "IntersectionObserver extended (not duplicated) to highlight active TOC entry"
  - "applyReaderPrefs() accepts optional overrides dict — used both on load and on button click"
metrics:
  duration: "~30 minutes"
  completed_date: "2026-05-28"
  tasks_completed: 2
  tasks_total: 2
  files_changed: 5
---

# Phase 02 Plan 05: Reader Polish Summary

Reader polish completed — full auto-hide chrome bar, TOC slide-in panel, settings slide-in panel with 5 preference rows, immediate CSS custom property application, and POST /reader/settings persistence endpoint.

## What Was Built

### Task 1: POST /reader/settings + chrome bar HTML + panels

**routes/reader.py** — Added `POST /reader/settings` endpoint with full input validation:
- Key allowlist: `reader.dark_mode`, `reader.font_family`, `reader.font_size`, `reader.column_width`, `reader.line_height`
- Per-key value allowsets (e.g., `{"serif", "sans"}` for `font_family`)
- Returns 204 on success, 400 on invalid key or value (T-02-15, T-02-16)
- Added `Form`, `Response` imports

**templates/reader/reader.html** — Expanded chrome bar with full element order per UI-SPEC:
1. Back link (← Back)
2. Book title (flex: 1)
3. Progress % span (`id="progress-display"`, updated by JS)
4. TOC button (hidden when `toc` list is empty — conditional render)
5. Settings gear button
6. Rating widget (preserved from Plan 03)

Added TOC panel (only rendered when `toc` is non-empty) with chapter entry links and close button. Added settings panel with 5 preference rows, each using chip buttons with active state from `prefs` context.

**tests/test_reader.py** — Added `TestReaderSettings` class with 5 tests covering valid key/value (204 + persistence), invalid key (400), invalid value (400), and all 5 allowlisted keys.

### Task 2: Auto-hide JS + panel toggle JS + CSS

**static/js/reader.js** — Extended with:

- `applyReaderPrefs(overrides?)` — reads body `data-*` attributes, applies 5 CSS custom properties (`--reader-font-family`, `--reader-font-size`, `--reader-column-width`, `--reader-line-height`, `--reader-bg/fg/link` for dark mode) on `DOMContentLoaded`
- Progress % display updated on scroll and initialized from `resumePct` on load
- Auto-hide chrome (`IDLE_MS=2000`): `resetIdleTimer()` called on scroll, mousemove over bar, focusin within bar; adds/removes `reader-chrome--idle` class
- `openPanel`/`closePanel` helpers with `aria-hidden`, `aria-expanded`, and active button class management
- TOC panel toggle (single-panel enforcement: closes settings if open)
- IntersectionObserver callback extended to update active TOC entry class on scroll
- Settings panel toggle with immediate `applyReaderPrefs()` call + chip active state update + fire-and-forget `fetch POST /reader/settings`

**static/css/app.css** — Appended Plan 05 section:
- `.reader-chrome { transition: opacity 0.3s ease; }` — auto-hide transition
- `.reader-chrome--idle { opacity: 0.15; }` — idle state
- `.reader-chrome__progress`, `.reader-chrome__toc-btn`, `.reader-chrome__settings-btn` — chrome bar element styles
- `.reader-chrome__toc-btn--active`, `.reader-chrome__settings-btn--active` — panel-open button states
- `.reader-panel` — shared panel base (fixed position, slide-in, z-index 99)
- `.reader-panel--open { transform: translateX(0); }` — open animation
- `.reader-panel--toc` (260px), `.reader-panel--settings` (280px) — panel widths
- `.reader-panel__close`, `.reader-panel__heading`, `.reader-panel__toc-entry` — panel content styles
- `.settings-row`, `.settings-row__label`, `.settings-btn-group` — settings panel layout
- Mobile: panels go full-width (100vw) on `< 640px`

## Test Results

```
103 passed in 6.10s
```

All Phase 2 tests pass including the 5 new `TestReaderSettings` tests.

## Commits

| Task | Commit | Description |
|------|--------|-------------|
| Task 1 | 37d5f0c | feat(02-05): add POST /reader/settings endpoint, chrome bar, and panels |
| Task 2 | 6b22d42 | feat(02-05): add auto-hide chrome, panel toggle JS, and panel CSS |

## Deviations from Plan

None — plan executed exactly as written.

The one judgment call: the plan mentioned "HTMX hx-post" in the UI-SPEC for settings buttons, but the `<critical_antipatterns>` block in the execution prompt and the plan body both specify fire-and-forget `fetch POST` to avoid page reload. Used `fetch POST` throughout (consistent with D-06 requirement for immediate CSS apply without reload).

## Threat Surface Scan

No new security surface beyond what is in the plan's threat model. The POST /reader/settings endpoint is the only new network endpoint; it is covered by T-02-15 and T-02-16 with full key/value allowlist validation. No new file access patterns, auth paths, or schema changes introduced.

## Self-Check

### Files exist

- [x] routes/reader.py — contains `save_reader_setting` function
- [x] templates/reader/reader.html — contains `progress-display`, `toc-btn`, `settings-panel`
- [x] static/js/reader.js — contains `applyReaderPrefs`, `IDLE_MS`, `resetIdleTimer`
- [x] static/css/app.css — contains `.reader-chrome--idle`, `.reader-panel--open`
- [x] tests/test_reader.py — contains `TestReaderSettings`

### Commits exist

- [x] 37d5f0c — feat(02-05): add POST /reader/settings endpoint, chrome bar, and panels
- [x] 6b22d42 — feat(02-05): add auto-hide chrome, panel toggle JS, and panel CSS

## Self-Check: PASSED
