# Phase 1: Catalog Foundation - Context

**Gathered:** 2026-05-26
**Status:** Ready for planning

<domain>
## Phase Boundary

Sync the Standard Ebooks catalog (~600 titles) into local SQLite, expose a browsable/filterable/sortable book grid, and a book detail page with full metadata. No reading, rating, or recommendations in this phase.

Requirements in scope: CAT-01, CAT-02, CAT-03, CAT-04, CAT-05

</domain>

<decisions>
## Implementation Decisions

### Browse Layout
- **D-01:** Card grid layout (2-3 columns). Editorial visual style — clean, publication-quality aesthetic.
- **D-02:** Cards show cover image + title + author only. Word count, reading ease, and subjects live on the detail page.
- **D-03:** Pagination (not infinite scroll). Target ~24-36 books per page with page controls.
- **D-04:** Default sort order: SE catalog order (popularity/curation). User can then sort by reading ease, word count, publication date, or title via sort controls (CAT-03).

### Sync Trigger and Progress
- **D-05:** Sync triggered via both: (a) UI button in the app, (b) CLI command. Both call the same FastAPI sync endpoint/logic.
- **D-06:** Progress feedback during sync: live log stream (HTMX SSE or polling). Format: "Syncing book 47/600 — [Title]..." Updated every few books. Honest, debuggable.
- **D-07:** On failure/interruption: resume from last successful book. Track `fetched_at` per book in DB; re-sync only fetches stale/missing books. Do not restart from scratch.
- **D-08:** No auto-trigger on empty DB. Sync is always manually initiated.
- **D-09:** Auto-sync interval setting exposed in app UI (e.g., settings page). User can configure "auto-sync every N days." App checks on startup if overdue and runs sync if so.

### Subject Filter UI
- **D-10:** Tag chip/pills UI — horizontally scrollable row of category chips displayed above the book grid.
- **D-11:** Multi-select — user can select multiple subject chips simultaneously.
- **D-12:** All ~30 SE subject categories shown as chips; row is horizontally scrollable. No "More..." expander.
- **D-13:** AND logic — when multiple chips are selected, show only books tagged with ALL selected subjects (narrowing filter).

### Book Detail Page
- **D-14:** Hero layout — large cover image at top of page (prominent, editorial). Title and author below.
- **D-15:** Primary CTA: disabled "Read" button labeled "Coming soon" (reading implemented in Phase 2). No link-out to SE site as the CTA.
- **D-16:** Metadata shown: full description, all subject tags, word count, reading ease score, author info, and a link to the book's page on standardebooks.org. Matches CAT-05 fully.
- **D-17:** Subject tag chips on the detail page are clickable — clicking a subject navigates to browse page filtered by that subject.

### Text Measurement and Layout (Global)
- **D-18:** Use pretext (https://github.com/chenglou/pretext) for all text measurement and layout throughout the app. Avoids DOM reflow from `getBoundingClientRect`/`offsetHeight`.

### Claude's Discretion
- Page size for pagination (24 or 36 per page) — planner chooses what fits the grid cleanly.
- SSE vs polling implementation for live sync log — whichever is simpler with HTMX 2.x.
- Exact settings page design for auto-sync interval.

</decisions>

<canonical_refs>
## Canonical References

**Downstream agents MUST read these before planning or implementing.**

### Requirements and Roadmap
- `.planning/ROADMAP.md` — Phase 1 success criteria, requirement mapping (CAT-01 to CAT-05)
- `.planning/REQUIREMENTS.md` — Full requirement specs for CAT-01 through CAT-05

### Architecture and Stack
- `.planning/research/ARCHITECTURE.md` — Component boundaries (Catalog Sync Worker, Metadata Store, Web Layer), DB schema, HTML scraping approach, rate-limit discipline
- `.planning/research/STACK.md` — Technology choices: FastAPI 0.136.x, Jinja2, HTMX 2.0.4, SQLite + sqlite-utils, httpx

### Project Context
- `.planning/STATE.md` — Known decisions (OPDS 401 confirmed → HTML scraping, RDFa microdata targets), blockers (prototype scraping on 20 books before production sync)

### External Libraries
- `https://github.com/chenglou/pretext` — Text measurement/layout library. Use globally for all text sizing/layout. Avoids DOM reflow.

</canonical_refs>

<code_context>
## Existing Code Insights

### Reusable Assets
- None yet — this is the first phase; greenfield codebase.

### Established Patterns
- None yet — patterns will emerge during Phase 1 execution.

### Integration Points
- Sync worker → SQLite `books` + `subjects` tables (defined in ARCHITECTURE.md)
- Browse/detail routes → FastAPI + Jinja2 templates
- HTMX partial updates for: sync progress stream, subject filter chip clicks, sort/pagination controls

</code_context>

<specifics>
## Specific Ideas

- **Editorial visual style** — user wants a clean, publication-quality aesthetic throughout. Cards should feel like a curated reading list, not a database browser.
- **pretext everywhere** — user explicitly requested pretext for all text measurement/layout (not just one component).
- **Live sync log** — not a progress bar; a readable stream of what's being synced. Debuggable.
- **Subject filter AND logic** — intentional narrowing behavior. Selecting Adventure + Fiction means books that are both.

</specifics>

<deferred>
## Deferred Ideas

- Cold-start seed flow UI (REC-V2-01) — v2 backlog, deferred at project init
- Rate-on-finish prompt (READ-V2-01) — v2 backlog, deferred at project init

</deferred>

---

*Phase: 1-Catalog Foundation*
*Context gathered: 2026-05-26*
