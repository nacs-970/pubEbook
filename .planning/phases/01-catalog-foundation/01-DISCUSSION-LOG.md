# Phase 1: Catalog Foundation - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-26
**Phase:** 1-Catalog Foundation
**Areas discussed:** Browse page layout, Sync trigger + progress feedback, Subject filter UI, Book detail page design

---

## Browse Page Layout

| Option | Description | Selected |
|--------|-------------|----------|
| Card grid | 2-3 columns of cards with cover image, title, author. Scannable, visual. | ✓ |
| Compact list | One row per book — title, author, word count, reading ease. Dense. | |
| Table | Sortable columns layout. Utilitarian. | |

**User's choice:** Card grid (Recommended), with "editorial style" modifier specified

---

| Option | Description | Selected |
|--------|-------------|----------|
| Cover + title + author | Visual, clean. Metadata on detail page. | ✓ |
| Cover + title + author + reading ease + word count | Dense, all metadata at-a-glance. | |
| Cover + title + author + top subject tag | Genre visible on card. | |

**User's choice:** Cover + title + author — with editorial style

---

| Option | Description | Selected |
|--------|-------------|----------|
| Pagination | 24-36 books per page with page controls. | ✓ |
| Infinite scroll / load more | HTMX hx-trigger='revealed' loads next batch. | |
| All at once | Render all 600 in one page. | |

**User's choice:** Pagination (Recommended)

---

| Option | Description | Selected |
|--------|-------------|----------|
| Title (alphabetical) | Predictable, easy to find a specific book. | |
| Reading ease (easiest first) | Surfaces accessible reads first. | |
| Popularity / SE catalog order | SE's own quality-curated ordering. Good for discovery. | ✓ |

**User's choice:** Popularity / SE catalog order (Recommended)

---

## Sync Trigger + Progress Feedback

| Option | Description | Selected |
|--------|-------------|----------|
| UI button only | Stays in-browser, no terminal needed. | |
| CLI command only | Simpler, no UI work. | |
| Both UI button + CLI | UI calls FastAPI sync endpoint; CLI is an alias. | ✓ |

**User's choice:** Both UI button + CLI

---

| Option | Description | Selected |
|--------|-------------|----------|
| Live log stream | SSE or polling shows "Syncing book 47/600 — Title..." | ✓ |
| Simple progress bar | Shows % complete with no detail. | |
| Just 'Sync started' + 'Done' | Fire-and-forget minimal UI. | |

**User's choice:** Live log stream (Recommended)

---

| Option | Description | Selected |
|--------|-------------|----------|
| Resume from last successful book | Track fetched_at per book. Only re-fetches stale/missing. | ✓ |
| Restart from scratch | Blow away partial data and re-sync fully. | |
| Fail visibly, user retries | Log error, stop. User re-triggers. | |

**User's choice:** Resume from last successful book (Recommended)

---

| Option | Description | Selected |
|--------|-------------|----------|
| Always manual | User explicitly triggers. No surprise 10-min scrape on startup. | ✓ |
| Auto-trigger if DB is empty | First launch auto-starts sync. | |

**User's choice:** Always manual (Recommended)

---

| Option | Description | Selected |
|--------|-------------|----------|
| Setting in app UI | Auto-sync interval toggle/dropdown in settings page. | ✓ |
| Config file only | Set interval in config.json/.env. Developer-level. | |
| Skip auto-sync for now | Defer to later phase. | |

**User's choice:** Setting in the app UI (Recommended)
**Notes:** User specified this via freeform — "in sync have a setting for auto sync after period of time"

---

## Subject Filter UI

| Option | Description | Selected |
|--------|-------------|----------|
| Tag chips / pills | Horizontal scrollable row above book grid. | ✓ |
| Sidebar checklist | Left sidebar with checkboxes per category. | |
| Dropdown select | Single dropdown. Simple, saves space. | |

**User's choice:** Tag chips / pills (Recommended)

---

| Option | Description | Selected |
|--------|-------------|----------|
| Single-select | One active category at a time. | |
| Multi-select | Multiple categories simultaneously. | ✓ |
| Single-select with 'All' default | Same as single-select with visible reset. | |

**User's choice:** Multi-select

---

| Option | Description | Selected |
|--------|-------------|----------|
| Show all 30 chips, horizontally scrollable | Always visible. User scrolls row. | ✓ |
| Show top 10-15, 'More...' expander | Cleaner initial view. | |
| Show only subjects in filtered results | Dynamic chips — complex. | |

**User's choice:** Show all 30 chips, horizontally scrollable (Recommended)

---

| Option | Description | Selected |
|--------|-------------|----------|
| OR logic — any selected subject | Broader results. | |
| AND logic — all selected subjects | Narrower results, more precise. | ✓ |

**User's choice:** AND logic

---

## Book Detail Page Design

| Option | Description | Selected |
|--------|-------------|----------|
| Hero — large cover top of page | Cover dominates, editorial feel. | ✓ |
| Side panel — cover left, metadata right | Two-column, info-dense. | |
| Small thumbnail — metadata-first | Utilitarian. | |

**User's choice:** Hero — large cover top of page (Recommended)

---

| Option | Description | Selected |
|--------|-------------|----------|
| Disabled 'Read' button with 'Coming soon' | Placeholder for Phase 2 reader. | ✓ |
| Link to SE site | Opens book externally. | |
| No CTA yet | Purely informational. | |

**User's choice:** Disabled 'Read' button with 'Coming soon' (Recommended)

---

| Option | Description | Selected |
|--------|-------------|----------|
| All CAT-05 fields + SE link | Full metadata + external link to SE book page. | ✓ |
| All CAT-05 fields only | Strictly requirements, no external link. | |
| All CAT-05 + collections/series info | Richer, shows series membership. | |

**User's choice:** All CAT-05 fields + SE link (Recommended)

---

| Option | Description | Selected |
|--------|-------------|----------|
| Yes — clickable subject tags → filtered browse | Tags are navigation links. | ✓ |
| No — display only | Tags shown as text labels. | |

**User's choice:** Yes — clickable subject tags link to filtered browse (Recommended)

---

## Claude's Discretion

- Page size for pagination (24 or 36 per page)
- SSE vs polling for live sync log stream (whichever simpler with HTMX 2.x)
- Exact settings page design for auto-sync interval

## Deferred Ideas

- Cold-start seed flow UI (REC-V2-01) — v2 backlog (pre-existing deferral from project init)
- Rate-on-finish prompt (READ-V2-01) — v2 backlog (pre-existing deferral from project init)

## Notable User References

- **pretext** (https://github.com/chenglou/pretext) — user specified use "in everything"; JS library for text measurement without DOM reflow
