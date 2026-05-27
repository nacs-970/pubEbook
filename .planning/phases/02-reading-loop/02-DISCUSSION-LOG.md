# Phase 2: Reading Loop - Discussion Log

> **Audit trail only.** Do not use as input to planning, research, or execution agents.
> Decisions are captured in CONTEXT.md — this log preserves the alternatives considered.

**Date:** 2026-05-27
**Phase:** 02-reading-loop
**Areas discussed:** Reader chrome, Progress tracking, Rating UI + flow, Reading history page

---

## Reader Chrome

| Option | Description | Selected |
|--------|-------------|----------|
| Minimal — text only | Fixed-width column, no persistent nav. Thin top bar with title + back link. | |
| Full chrome | Persistent header with title/author, progress bar, chapter nav, back button. | |
| Auto-hide chrome | Chrome fades out on inactivity, reappears on scroll-up or hover. | ✓ |

**User's choice:** Auto-hide chrome

---

| Option | Description | Selected |
|--------|-------------|----------|
| Title + Back link + Progress % | Enough context to know where you are and navigate away. | ✓ |
| Title + Back link only | Minimal, no progress in bar. | |
| Title + Back + Progress + Chapter nav | Prev/next chapter buttons — adds complexity. | |

**User's choice:** Title + Back link + Progress %

---

| Option | Description | Selected |
|--------|-------------|----------|
| Strip SE CSS, apply our own typography | Consistent editorial style, fixed reading column ~65ch. | ✓ |
| Preserve SE's original CSS | Keep SE typesetting, strip only site chrome. | |
| Hybrid — strip SE chrome CSS, keep SE content CSS | Preserve per-book content styles, remove page-level chrome styles. | |

**User's choice:** Strip SE CSS, apply our own typography

---

| Option | Description | Selected |
|--------|-------------|----------|
| No TOC — linear read only | Keep it simple, user scrolls top to bottom. | |
| TOC in the auto-hide bar | TOC button in bar opens dropdown/slide-in with chapter links. | ✓ |
| You decide | Planner adds chapter-jump if HTML has clear anchors. | |

**User's choice:** TOC in the auto-hide bar

---

**Reader customization (multi-select):**

| Option | Selected |
|--------|----------|
| Dark / light mode | ✓ |
| Font family | ✓ |
| Font size | ✓ |
| Column width + line height | ✓ |

**User's choice:** All four options — full in-reader settings panel via gear icon in auto-hide bar.
**Notes:** User explicitly asked for customization (font, layout, dark/light mode, appearance) mid-discussion. In-reader settings panel selected (not app-wide settings page).

---

## Progress Tracking

| Option | Description | Selected |
|--------|-------------|----------|
| Scroll % + nearest heading anchor | Intersection Observer watches h2/h3. Debounced save. | ✓ |
| Scroll position % only | Simpler, less precise for long books. | |
| Explicit chapter click from TOC | Progress only updates on TOC click. | |

**User's choice:** Scroll position as % + nearest heading anchor

---

| Option | Description | Selected |
|--------|-------------|----------|
| Debounced scroll + page unload | Most robust — frequent saves + catches tab close. | ✓ |
| Page unload only | Minimal calls but unreliable on crash. | |
| Debounced scroll only | Misses sudden tab close. | |

**User's choice:** Debounced scroll (every 2–3s idle) + page unload

---

| Option | Description | Selected |
|--------|-------------|----------|
| Auto-complete at 90%+ scroll | Automatic, no user action. | |
| Explicit "Mark as read" button | Manual, precise, adds friction. | |
| Both — auto at 90% + manual override | Auto plus detail page toggle. | |

**User's choice:** "auto at 100% + manual override" (free text — auto at 100%, not 90%, plus manual toggle on detail page)

---

## Rating UI + Flow

| Option | Description | Selected |
|--------|-------------|----------|
| Detail page only | Primary location per RATE-01. | ✓ |
| Inside the reader | Rating also in reader bar/bottom. | ✓ |
| Reading history list | Inline on history cards. | ✓ |

**User's choice:** All three surfaces

---

| Option | Description | Selected |
|--------|-------------|----------|
| HTMX swap — in-place update | POST → HTMX swaps widget. No reload. | ✓ |
| Full page reload | Simpler but jarring. | |
| Optimistic UI | Instant feedback, more JS. | |

**User's choice:** HTMX swap

---

| Option | Description | Selected |
|--------|-------------|----------|
| Small icon on book card in browse grid | Subtle thumbs indicator on rated cards. | ✓ |
| Rating only visible on detail page | No badge in grid. | |
| You decide | Planner chooses. | |

**User's choice:** Small icon on book card in browse grid

---

| Option | Description | Selected |
|--------|-------------|----------|
| Toggle: click same rating to remove | Clicking active rating removes it. | ✓ |
| Separate "Remove" button | Explicit x or "Remove rating" link. | |
| Both — toggle + Remove link | Both for clarity. | |

**User's choice:** Toggle: click same rating again to remove it

---

## Reading History Page

| Option | Description | Selected |
|--------|-------------|----------|
| Separate /history route in main nav | Dedicated page. | ✓ |
| Filtered view of browse page | /books with history filter. | |
| Tab on homepage | Recommendations / History tabs. | |

**User's choice:** Separate /history route, linked in main nav

---

**Entry contents (multi-select):**

| Option | Selected |
|--------|----------|
| Cover + title + author | ✓ |
| Progress bar / completion badge | ✓ |
| Last read date | ✓ |
| Rating | ✓ |

**User's choice:** All four

---

| Option | Description | Selected |
|--------|-------------|----------|
| Click entry → detail page | History → detail → "Continue reading" CTA | |
| Click entry → opens reader directly | Faster, skips detail | |
| Both — card links to reader, title links to detail | Two separate link targets | ✓ |

**User's choice:** Both — card area links to reader, title text links to detail

---

| Option | Description | Selected |
|--------|-------------|----------|
| List layout — horizontal rows | Cover thumbnail left, metadata right. | |
| Card grid — same as browse | Familiar, consistent. | ✓ |
| You decide | Planner chooses. | |

**User's choice:** Card grid — same as browse

---

| Option | Description | Selected |
|--------|-------------|----------|
| Together — sorted by last_read_at desc | One list, most-recent first. | ✓ |
| Two sections — In Progress then Completed | Separate sections on same page. | |
| Tabs — In Progress / Completed | Tab switcher. | |

**User's choice:** Together — sorted by last_read_at desc

---

## Claude's Discretion

- Exact auto-hide timing for reader chrome (suggested: 2s idle)
- Column width presets for narrow/medium/wide (suggested: 55ch / 65ch / 75ch)
- Empty state design for /history when no books started
- Whether rating widget in reader appears in the auto-hide bar or as a fixed bottom element

## Deferred Ideas

- Rate-on-finish prompt (READ-V2-01) — at ~90% auto-prompt. v2 backlog.
- Chapter-level progress tracking (READ-V2-03) — v2 backlog.
- DNF (Did Not Finish) tracking (READ-V2-02) — v2 backlog.
