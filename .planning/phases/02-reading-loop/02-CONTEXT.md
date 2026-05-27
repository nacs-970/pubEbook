# Phase 2: Reading Loop - Context

**Gathered:** 2026-05-27
**Status:** Ready for planning

<domain>
## Phase Boundary

User can read any book in-app (SE single-page HTML proxied through FastAPI, chrome stripped, styled with our own typography), track reading progress (scroll % + nearest heading anchor, persisted across sessions), and rate books thumbs up/down.

Requirements in scope: READ-01, READ-02, READ-03, RATE-01, RATE-02

</domain>

<decisions>
## Implementation Decisions

### Reader Chrome (Layout)
- **D-01:** Auto-hide chrome bar — fades out on inactivity, reappears on scroll-up or hover.
- **D-02:** Bar contains: title + back link to detail page + reading progress % + TOC button.
- **D-03:** Strip SE CSS entirely; apply our own typography — fixed-width reading column (~65ch), editorial style consistent with the rest of the app.
- **D-04:** TOC button in the auto-hide bar opens a chapter-jump dropdown/slide-in panel, populated from heading anchor structure in the SE HTML. TOC button hidden if no headings found.
- **D-05:** In-reader settings panel — a gear/settings icon in the bar opens a slide-in panel with all five customization options (see D-06). Preferences saved to the existing DB `settings` table.

### Reader Customization
- **D-06:** Five options exposed in the in-reader settings panel:
  1. **Dark / light mode** — toggles reading background (dark text on light / light text on dark)
  2. **Font family** — serif vs sans-serif (2–3 options, e.g., Georgia vs system-ui)
  3. **Font size** — Small / Medium / Large
  4. **Column width** — Narrow (~55ch) / Medium (~65ch) / Wide (~75ch)
  5. **Line height** — Compact / Comfortable / Spacious
  All preferences persisted in `settings` table (`reader.dark_mode`, `reader.font_family`, etc.).

### Progress Tracking
- **D-07:** Position detection: Intersection Observer watches `<h2>` / `<h3>` headings in the book HTML. Most recent heading that entered the viewport = saved anchor ID. `progress_pct` = `window.scrollY / (document.body.scrollHeight - window.innerHeight)`, clamped to [0, 1].
- **D-08:** Progress save trigger: debounced scroll (save after ~2–3s of no scrolling) **and** `visibilitychange` / `beforeunload` (catches tab close).
- **D-09:** Completion: auto-set `reading_history.completed = 1` when `progress_pct` reaches 1.0 (100%). **Plus** a manual "Mark as read / Mark as unread" toggle on the book detail page for corrections.
- **D-10:** Resume behavior: when user opens a previously started book, scroll to saved anchor ID on page load. Fallback to `progress_pct` scroll position if anchor no longer exists.

### Ratings
- **D-11:** Rating widget (thumbs up / thumbs down) appears in **three surfaces**:
  1. Book detail page (primary, RATE-01)
  2. Inside the reader — in the auto-hide bar or pinned below the reading area
  3. Reading history list page — inline on each card
- **D-12:** Interaction: HTMX swap — POST to `/books/{slug}/rate`, server returns updated rating widget HTML, HTMX swaps in-place. No full page reload. Consistent with Phase 1 HTMX patterns.
- **D-13:** Toggle to remove (RATE-02): clicking the active rating removes it. Clicking the other rating switches it. No separate "Remove" button.
- **D-14:** Browse grid: rated books show a small thumbs icon on their card (subtle, editorial — doesn't dominate the card).
- **D-15:** New `ratings` table required: `book_slug` (PK → books.slug), `value` (TEXT: `"up"` / `"down"`), `rated_at` (ISO datetime). Planner handles migration.

### Detail Page Updates
- **D-16:** "Read — Coming soon" disabled button → active "Read" button for unstarted books, or "Continue reading" button for books with existing progress (linking to reader at saved position).
- **D-17:** Manual "Mark as read / Mark as unread" toggle added to detail page (supports D-09 correction flow). HTMX swap.

### Reading History Page
- **D-18:** Separate `/history` route, linked in main navigation.
- **D-19:** Card grid layout — same card grid as browse page (reuses browse list visual patterns, editorial style).
- **D-20:** Each card shows: cover + title + author + progress bar (or "Completed ✓" badge) + last-read date + current rating.
- **D-21:** Card area (cover + progress) links to the reader at saved position. Title text links to the detail page.
- **D-22:** Single list sorted by `last_read_at DESC` — no tabs or sections separating in-progress from completed. Completed books shown with a badge, not separated.

### Claude's Discretion
- Exact auto-hide timing for reader chrome (e.g., fade after 2s idle — choose what feels natural).
- Exact column widths for narrow/medium/wide presets (suggested: 55ch / 65ch / 75ch).
- Empty state design for `/history` when no books have been started yet.
- Whether rating widget in the reader appears in the auto-hide bar or as a fixed element at the bottom — whichever fits better.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements and Roadmap
- `.planning/ROADMAP.md` — Phase 2 success criteria, requirements READ-01 through RATE-02
- `.planning/REQUIREMENTS.md` — Full requirement specs for READ-01, READ-02, READ-03, RATE-01, RATE-02

### Architecture and Stack
- `.planning/research/ARCHITECTURE.md` — Reader Proxy component boundary (SE single-page XHTML, strip chrome, cache locally), Rating + History API, DB schema
- `.planning/research/STACK.md` — Stack constraints: FastAPI, Jinja2, HTMX 2.0.4, SQLite + sqlite-utils, httpx (no React, no epub.js)

### Prior Phase Context
- `.planning/phases/01-catalog-foundation/01-CONTEXT.md` — Established decisions (editorial style, HTMX patterns, DB schema conventions) that carry forward

### Existing Code (read before planning)
- `db/schema.py` — Current schema: `reading_history` (already exists), `settings` (key/value). `ratings` table not yet defined — Phase 2 adds it.
- `routes/books.py` — HTMX partial swap pattern, slug handling, template context conventions
- `templates/books/detail.html` — Current detail page markup; "Read — Coming soon" button is the integration point for D-16 and D-17
- `templates/base.html` — Base template and nav structure; `/history` link added here

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- `reading_history` table: `book_slug, started_at, last_read_at, progress_pct, completed` — already created, already used by CAT-04 unread filter. Phase 2 writes to it.
- `settings` table: key/value store — already used for auto-sync interval. Phase 2 adds reader preference keys.
- HTMX partial swap pattern: `HX-Request` header detection in routes → return partial template. Established in Phase 1; use the same pattern for rating widget swaps.
- `chip` CSS class — reusable for subject chips on history cards.

### Established Patterns
- **HTMX partial swap**: route checks `hx_request` header, returns partial if true, full page if false. Use for rating widget and any other interactive elements.
- **Slug as PK**: `/ebooks/author/title` path as book primary key. Reader route URL: `/read/ebooks/author/title` (same `{slug:path}` param pattern).
- **sqlite-utils direct**: `db["table"].insert_all()`, `db["table"].get()`, `db["table"].upsert()` — no ORM.
- **CAT-04 note in schema.py**: "Do NOT add a `read` column to books. Use LEFT JOIN against reading_history.completed." — planner must respect this.

### Integration Points
- `routes/books.py` → add `/read/{slug:path}` reader route (or new `routes/reader.py`)
- `templates/books/detail.html` → replace disabled "Read" CTA with active button (D-16) + add rating widget (D-11) + add "Mark as read" toggle (D-17)
- `db/schema.py` → add `ratings` table definition (D-15)
- `db/queries.py` → add history queries, rating queries
- `templates/base.html` → add "History" link in nav
- New template: `templates/reader/reader.html` — reading page with auto-hide chrome

</code_context>

<specifics>
## Specific Ideas

- **Auto-hide chrome**: not minimal-only — the bar is always available (just hidden until needed). This enables TOC, settings, and rating access without leaving the reading flow.
- **In-reader settings**: all five options (D-06). More comprehensive than a simple dark-mode toggle. Preferences must persist across sessions via `settings` table.
- **Rating in 3 surfaces**: detail page, reader, and history list. Consistent HTMX swap pattern across all three.
- **TOC extraction**: parse SE HTML for `<h2>`/`<h3>` heading text and `id` attributes. TOC entries are `(text, anchor_id)` pairs. Order of appearance = TOC order. If book has no headings, hide TOC button.
- **History layout**: card grid (same visual as browse) — not a list. User prefers visual consistency over density.
- **History navigation**: dual link targets on each card — cover/progress area → reader, title → detail. (Pattern: separate `<a>` elements within the card.)

</specifics>

<deferred>
## Deferred Ideas

- Rate-on-finish prompt (READ-V2-01) — automatic rating prompt at ~90% progress. Already in v2 backlog.
- Chapter-level progress tracking via ToC navigation (READ-V2-03) — v2 backlog.
- DNF (Did Not Finish) tracking (READ-V2-02) — v2 backlog.

</deferred>

---

*Phase: 2-Reading Loop*
*Context gathered: 2026-05-27*
