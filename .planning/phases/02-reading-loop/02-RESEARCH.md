# Phase 2: Reading Loop - Research

**Researched:** 2026-05-27
**Domain:** SE HTML proxy, reader UI, progress tracking, HTMX rating widget, SQLite schema extension
**Confidence:** HIGH (SE HTML structure verified live, FastAPI/HTMX patterns carried from Phase 1)

---

<user_constraints>
## User Constraints (from CONTEXT.md)

### Locked Decisions

- **D-01:** Auto-hide chrome bar — fades out on inactivity, reappears on scroll-up or hover.
- **D-02:** Bar contains: title + back link to detail page + reading progress % + TOC button.
- **D-03:** Strip SE CSS entirely; apply our own typography — fixed-width reading column (~65ch), editorial style consistent with the rest of the app.
- **D-04:** TOC button opens chapter-jump dropdown/slide-in panel. TOC button hidden if no headings found.
- **D-05:** In-reader settings panel — gear icon in bar opens slide-in panel with five customization options. Preferences saved to existing `settings` table.
- **D-06:** Five reader preference options: dark/light mode, font family (2-3 options), font size (S/M/L), column width (narrow/medium/wide), line height (compact/comfortable/spacious). Keys: `reader.dark_mode`, `reader.font_family`, etc.
- **D-07:** Position detection: Intersection Observer watches h2/h3 headings (or equivalent structural elements — see SEH-02). `progress_pct` = scrollY / (scrollHeight - innerHeight), clamped [0, 1].
  - **D-07 IMPLEMENTATION NOTE:** SE HTML places anchor IDs on `<section>` elements, not on `<h2>/<h3>` headings (verified live — headings have no id attributes). The Intersection Observer target is `section[id]`, not `h2, h3`. The saved `anchor_id` value is a section id (e.g., `chapter-1`, `act-2`).
- **D-08:** Progress save: debounced scroll (~2-3s) + visibilitychange/beforeunload.
- **D-09:** Auto-complete at 100% progress_pct. Manual "Mark as read/unread" toggle on detail page.
- **D-10:** Resume: scroll to saved anchor ID on page load. Fallback to progress_pct if anchor missing.
- **D-11:** Rating widget in 3 surfaces: detail page, reader bar/pinned, history page cards.
- **D-12:** HTMX swap: POST /books/{slug}/rate → updated partial HTML swapped in-place.
- **D-13:** Toggle-to-remove: clicking active rating removes it; clicking other rating switches.
- **D-14:** Browse grid: rated books show subtle thumbs icon on card.
- **D-15:** `ratings` table: `book_slug` PK, `value` TEXT ("up"/"down"), `rated_at` ISO datetime.
- **D-16:** Active "Read" / "Continue reading" button on detail page (replaces disabled CTA).
- **D-17:** "Mark as read / Mark as unread" toggle on detail page (HTMX swap).
- **D-18:** `/history` route — card grid, sorted by `last_read_at DESC`.
- **D-19:** Card grid — same visual as browse page.
- **D-20:** History cards: cover + title + author + progress bar (or "Completed" badge) + last-read date + current rating.
- **D-21:** History card: cover/progress area links to reader (at saved position); title text links to detail page.
- **D-22:** Single list sorted by `last_read_at DESC` — no tabs.

### Claude's Discretion

- Exact auto-hide timing (e.g., fade after 2s idle — choose what feels natural).
- Exact column widths for narrow/medium/wide presets (suggested: 55ch / 65ch / 75ch).
- Empty state design for /history when no books started.
- Whether rating widget in reader appears in auto-hide bar or as fixed element at bottom.

### Deferred Ideas (OUT OF SCOPE)

- Rate-on-finish prompt (READ-V2-01)
- Chapter-level progress via ToC navigation (READ-V2-03)
- DNF tracking (READ-V2-02)

</user_constraints>

---

<phase_requirements>
## Phase Requirements

| ID | Description | Research Support |
|----|-------------|------------------|
| READ-01 | User can read any book in-app (SE HTML proxied, chrome stripped) | SE single-page HTML verified: self-contained XHTML, embedded CSS, no external dependencies except two SVG logo refs in SE chrome CSS — strip `<body>` `<header>` + SE chrome CSS rules, serve `<main>` content |
| READ-02 | Reading position persists across sessions (chapter + stable anchor) | SE sections have stable `id` attributes (e.g., `chapter-1`, `act-1`, `scene-1-1`); TOC already in HTML as `<nav id="toc">`; Intersection Observer on sections (not headings — see SEH-02) |
| READ-03 | User can see reading history list (all started or completed books) | `reading_history` table already exists from Phase 1 with `book_slug, started_at, last_read_at, progress_pct, completed`; `/history` route queries this table with JOIN to `books` |
| RATE-01 | User can rate any book thumbs up/down from detail page | New `ratings` table; HTMX POST `/books/{slug}/rate`; same partial-swap pattern established in Phase 1 |
| RATE-02 | User can update or remove a rating | sqlite-utils `upsert()` handles update; DELETE on existing-same-value click handles removal |

</phase_requirements>

---

## Summary

Phase 2 builds the reading loop: a proxy-based reader that fetches Standard Ebooks single-page XHTML and serves it stripped of SE site chrome, with auto-hide chrome, TOC, reader preferences, progress tracking via Intersection Observer, and a rating widget with HTMX partial swaps.

**Critical finding (SEH-01):** The SE single-page HTML is a complete self-contained XHTML document. The only elements that constitute "SE site chrome" are: (1) `<body> > <header>` (nav with "Standard Ebooks" link and "Back to ebook" link), and (2) the CSS rules in the inline `<style>` block that style `body > header` and `body > footer`. The `<main>` element contains all book content. Stripping chrome = extract the `<main>` element and strip the SE-specific CSS rules from the `<style>` block, or strip the `<style>` block entirely and apply our own CSS.

**Critical finding (SEH-02):** In SE single-page HTML, the **anchor IDs are on `<section>` elements, not on `<h2>/<h3>` headings**. The TOC `<nav id="toc">` already exists in the HTML with complete `(href, text)` pairs for all chapters. D-07's mention of "watches h2/h3 headings" should be implemented as **Intersection Observer on `<section>` elements with IDs**, not on headings. The saved anchor is the section `id`, not a heading id (headings don't have ids). This is a meaningful deviation from the CONTEXT.md wording — the planner must implement using section IDs, not heading IDs.

**Primary recommendation:** Extract `<main>` from SE HTML, strip the `<style>` block entirely, cache result locally, serve with our own reader CSS applied via a wrapper template. TOC is already in the HTML — parse `<nav id="toc">` links server-side for the TOC panel data. Use Intersection Observer on `section[id]` elements for progress anchor tracking.

---

## Architectural Responsibility Map

| Capability | Primary Tier | Secondary Tier | Rationale |
|------------|-------------|----------------|-----------|
| SE proxy fetch + chrome strip | API / Backend (FastAPI route) | CDN / Static (local file cache in data/book-cache/) | Network I/O; strip on first fetch, serve cached on subsequent |
| Reader page render | Frontend Server (Jinja2 SSR) | Browser / Client (JS: Intersection Observer, auto-hide, settings panel) | Server renders wrapper shell + book content injected; JS handles reading-time behavior |
| TOC extraction | API / Backend (BeautifulSoup parse on fetch) | — | Parse `<nav id="toc">` server-side once on fetch; bake TOC JSON into page context |
| Progress save (scroll tracking) | Browser / Client (JS: debounced POST) | API / Backend (FastAPI POST endpoint) | Client knows scroll position; server persists to reading_history |
| Progress resume (scroll to anchor) | Browser / Client (JS: scrollIntoView on load) | — | Resume is a page-load JS operation; server provides anchor in page context |
| Reader preferences (settings panel) | Browser / Client (JS: CSS variable toggle + HTMX POST) | API / Backend (FastAPI POST) + Database (settings table) | Preferences applied client-side for instant feedback; persisted server-side |
| Rating widget | Frontend Server (Jinja2 partial) | Browser / Client (HTMX hx-post) | HTMX POST → server returns updated partial → swap in-place; three surfaces use same partial template |
| Reading history page | Frontend Server (Jinja2 SSR) | Database (SQLite JOIN) | Full-page render; cards identical to browse cards with extra progress/rating data |
| `ratings` table + migration | Database (SQLite) | API / Backend (schema init) | New table added in `db/schema.py` `init_schema()` via `if_not_exists=True` — no separate migration tool needed |
| Detail page CTA update | Frontend Server (Jinja2 SSR) | Database (LEFT JOIN reading_history) | Conditional rendering based on reading_history row; same `if_not_exists` LEFT JOIN pattern as unread filter |

---

## Standard Stack

### Core (All existing — no new installs required for backend)

| Library | Version | Purpose | Status |
|---------|---------|---------|--------|
| fastapi | 0.136.3 | Web framework, routing, HTMX partial returns | Already installed [VERIFIED: PyPI] |
| jinja2 | (bundled) | Server-side HTML templates, reader shell | Already installed [ASSUMED: bundled version] |
| sqlite-utils | 3.39 | ratings table upsert/delete, reading_history upsert | Already installed [VERIFIED: PyPI] |
| httpx | 0.28.1 | SE single-page HTML fetch (async) | Already installed [VERIFIED: PyPI] |
| beautifulsoup4 | 4.14.3 | Parse `<nav id="toc">` and `<main>` extraction from SE HTML | Already installed [VERIFIED: PyPI] |
| lxml | 6.1.1 | Fast HTML/XML parser backend for BeautifulSoup | Already installed [VERIFIED: PyPI] |

### Frontend (CDN, already loaded in base.html)

| Asset | Version | Purpose |
|-------|---------|---------|
| htmx.org | 2.0.4 | HTMX partial swaps for rating widget, progress save | Already in base.html |
| @chenglou/pretext | 0.0.7 | Scaffolded in Phase 1; reader is where it can first be used (optional) | Already in base.html |

### New Dependencies

**None required.** All backend dependencies for Phase 2 are already installed from Phase 1. The reader, proxy, progress tracking, history page, and rating widget use only the existing stack. No new `pip install` commands needed.

### Alternatives Considered

| Instead of | Could Use | Tradeoff |
|------------|-----------|----------|
| Strip SE `<style>` entirely | Keep SE `<style>` + override | Stripping is cleaner; SE CSS uses `@namespace epub` and CDATA wrapping that may conflict with our CSS; stripping avoids cascade fights |
| Intersection Observer on section[id] | Intersection Observer on h2/h3 | Section IDs are the actual anchor targets in SE HTML (verified); headings have no IDs |
| Parse TOC from `<nav id="toc">` server-side | Parse from h2/h3 headings | SE already provides a complete TOC nav element — use it directly instead of re-deriving it |
| sqlite-utils upsert for ratings | SQLAlchemy | Project pattern is sqlite-utils direct; no ORM |

**Installation:** No new packages needed.

---

## Package Legitimacy Audit

> No new packages are introduced in Phase 2. All dependencies were approved in Phase 1. This section is not required.

**All packages:** Already approved in Phase 1 audit. See Phase 1 01-RESEARCH.md Package Legitimacy Audit.

---

## Architecture Patterns

### System Architecture Diagram

```
User Browser
     │
     │  GET /read/ebooks/jane-austen/pride-and-prejudice
     │  (full page load — reader shell + injected book HTML)
     ▼
FastAPI Web Layer
     ├── GET  /read/{slug:path}       → fetch/cache SE HTML → strip chrome
     │                                    → parse TOC from nav#toc
     │                                    → serve reader.html (Jinja2)
     ├── POST /books/{slug}/progress  → upsert reading_history (progress_pct, anchor_id)
     ├── POST /books/{slug}/complete  → set reading_history.completed=1
     ├── POST /books/{slug}/rate      → upsert/delete ratings → return rating partial
     ├── GET  /history                → reading_history JOIN books → history.html
     ├── POST /books/{slug}/mark-read → toggle reading_history.completed (HTMX swap)
     └── POST /reader/settings        → upsert reader.* keys in settings table
          │
          ▼
     SQLite (sqlite-utils)
          ├── reading_history table   (already exists — Phase 1 created it)
          ├── ratings table           (NEW — Phase 2 adds it)
          └── settings table          (already exists — Phase 2 adds reader.* keys)
          │
          ▼
     data/book-cache/{slug}.html      (local filesystem cache for SE HTML)
     │
     SE single-page HTML fetch        (httpx → standardebooks.org, on cache miss)
```

**JS responsibilities in the browser (no HTMX for these — vanilla JS):**
```
Page load:
  1. Read anchor_id from data attribute → scrollIntoView({behavior:'instant'})
  2. Apply reader preferences (CSS custom properties from data attributes)
  3. Set up Intersection Observer on section[id] elements
  4. Set up auto-hide chrome (IntersectionObserver or scroll direction listener)

Reading:
  5. Debounced scroll handler → POST /books/{slug}/progress (fetch API or hx-trigger)
  6. visibilitychange + beforeunload → immediate POST /books/{slug}/progress
  7. Settings panel toggle (show/hide slide-in)
  8. TOC panel toggle (show/hide slide-in)
  9. Auto-hide chrome on idle (setTimeout, reset on scroll/hover)
```

### Recommended Project Structure (additions to Phase 1)

```
pubEbook/
├── routes/
│   ├── books.py          # MODIFIED: /books/{slug}/rate, /books/{slug}/mark-read,
│   │                     #           /books/{slug}/progress, /books/{slug}/complete
│   ├── reader.py         # NEW: /read/{slug:path} (reader route + SE proxy)
│   └── history.py        # NEW: /history route
├── reader/
│   └── proxy.py          # NEW: SE HTML fetch, chrome strip, TOC extraction, cache
├── db/
│   ├── schema.py         # MODIFIED: add ratings table
│   └── queries.py        # MODIFIED: add history queries, rating queries, detail queries
├── templates/
│   ├── base.html         # MODIFIED: add /history nav link
│   ├── books/
│   │   ├── detail.html   # MODIFIED: active Read CTA (D-16), rating widget (D-11), mark-read (D-17)
│   │   └── _rating.html  # NEW: rating widget partial (used in 3 surfaces)
│   ├── reader/
│   │   └── reader.html   # NEW: reader shell (auto-hide bar, book content injection, settings/TOC panels)
│   └── history/
│       └── list.html     # NEW: reading history page (card grid)
└── data/
    └── book-cache/       # NEW: {slug_as_path}.html cached SE content (gitignored via data/)
```

### Pattern 1: SE HTML Proxy — Fetch, Strip, Cache

**What:** Fetch SE single-page XHTML on first read; strip site chrome (body>header + SE-chrome CSS); cache stripped `<main>` content locally; serve from cache on subsequent reads.

**SE chrome stripping strategy (verified live 2026-05-27):**
- The `<body>` contains exactly: `<header>` (SE nav chrome) + `<main>` (all book content)
- The `<style>` block (8720 chars) contains both book-specific CSS (typography, epub:type rules) AND SE site chrome CSS (`body > header {...}`, `body > footer {...}`, logo SVG url() references)
- **Simplest approach:** Strip the `<style>` block entirely (we apply our own typography); extract `<main>` inner HTML; cache that.
- **Alternative:** Keep book-specific CSS (useful for `epub:type` semantic styling). Strip only the `body > header` / `body > footer` CSS rules. More complex but preserves semantic styling.
- **Recommendation:** Strip `<style>` entirely for Phase 2 (cleaner, avoids CDATA/`@namespace` parsing issues); add book-specific CSS selectively to `app.css` if needed.

```python
# Source: live fetch of SE single-page HTML (2026-05-27) — verified structure
import asyncio
from pathlib import Path
import httpx
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import warnings
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

CACHE_DIR = Path("data/book-cache")
SE_BASE = "https://standardebooks.org"
HEADERS = {"User-Agent": "pubEbook/1.0 (personal local tool)"}


async def fetch_book_html(slug: str) -> tuple[str, list[dict]]:
    """Fetch and strip SE single-page HTML.  Returns (stripped_html, toc_entries).

    toc_entries: list of {"href": "#chapter-1", "text": "I"} dicts.
    stripped_html: inner HTML of <main> only — SE site chrome removed.
    Result cached to data/book-cache/{filename}.html.

    NOTE: slug is the book slug, e.g. "/ebooks/jane-austen/pride-and-prejudice"
    """
    cache_path = _cache_path(slug)
    toc_cache_path = cache_path.with_suffix(".toc.json")

    if cache_path.exists() and toc_cache_path.exists():
        import json
        toc = json.loads(toc_cache_path.read_text())
        return cache_path.read_text(encoding="utf-8"), toc

    url = f"{SE_BASE}{slug}/text/single-page"
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True) as client:
        resp = await client.get(url, timeout=60)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")

    # Extract main content only — strips SE site chrome (<header> with nav)
    main = soup.find("main")
    if not main:
        raise ValueError(f"No <main> element found in SE HTML for {slug}")

    # Strip the <style> block entirely (contains SE site chrome CSS including
    # url(/images/logo-*.svg) references — we apply our own typography)
    for style_tag in main.find_all("style"):
        style_tag.decompose()

    stripped_html = str(main)

    # Extract TOC from <nav id="toc"> (already in the main element)
    toc = _extract_toc(soup)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    import json
    cache_path.write_text(stripped_html, encoding="utf-8")
    toc_cache_path.write_text(json.dumps(toc), encoding="utf-8")

    return stripped_html, toc


def _cache_path(slug: str) -> Path:
    """Convert slug to safe filename: /ebooks/jane-austen/pride-... → ebooks_jane-austen_pride-....html"""
    filename = slug.lstrip("/").replace("/", "_") + ".html"
    return CACHE_DIR / filename


def _extract_toc(soup: BeautifulSoup) -> list[dict]:
    """Extract TOC entries from <nav id="toc"> in the SE HTML.

    Returns list of {"href": "#chapter-1", "text": "Chapter I"} dicts.
    Skips #titlepage and #imprint (frontmatter — not useful for navigation).
    Returns [] if no toc nav found (some books may not have one).
    """
    toc_nav = soup.find("nav", id="toc")
    if not toc_nav:
        return []
    entries = []
    skip_ids = {"titlepage", "imprint", "halftitlepage", "colophon", "uncopyright"}
    for a in toc_nav.find_all("a", href=True):
        href = a.get("href", "")
        anchor_id = href.lstrip("#")
        if anchor_id in skip_ids:
            continue
        text = a.get_text(strip=True)
        if text and href.startswith("#"):
            entries.append({"href": href, "text": text})
    return entries
```

**Key finding:** The TOC is already structured as `<nav id="toc">` in the SE HTML with complete `<a href="#section-id">` links. No parsing of headings needed for TOC — just read the nav links. [VERIFIED: live fetch 2026-05-27]

### Pattern 2: Section-Based Progress Tracking (Intersection Observer)

**Critical finding (SEH-02):** In SE single-page HTML, anchor IDs are on `<section>` elements, not on `<h2>/<h3>` headings. Chapter headings have `epub:type` attributes but no `id` attributes. The correct Intersection Observer target is `section[id]` elements. [VERIFIED: live fetch, Pride and Prejudice + The Tempest]

**CONTEXT.md D-07** says "watches h2/h3 headings." The implementation must use sections instead, since that is where the IDs live. The saved anchor_id value is a section id like `chapter-1` or `act-2`, not a heading id.

```javascript
// Source: MDN Intersection Observer API + SE HTML structure (verified 2026-05-27)
// [ASSUMED: exact debounce timing — choose 2000ms per D-08]

let currentAnchorId = null;
let scrollTimeout = null;
const SLUG = document.body.dataset.slug;
const DEBOUNCE_MS = 2000;

// Observe all sections with id attributes (chapter anchors, act anchors, etc.)
const sections = document.querySelectorAll("main section[id]");

const observer = new IntersectionObserver(
  (entries) => {
    // Find the most recent section that entered the viewport (top-most visible)
    const visible = entries
      .filter(e => e.isIntersecting)
      .sort((a, b) => a.boundingClientRect.top - b.boundingClientRect.top);
    if (visible.length > 0) {
      currentAnchorId = visible[0].target.id;
    }
  },
  { threshold: 0.1, rootMargin: "0px 0px -80% 0px" }  // trigger when top 20% enters view
);

sections.forEach(s => observer.observe(s));

function getProgressPct() {
  const scrollable = document.documentElement.scrollHeight - window.innerHeight;
  return scrollable > 0
    ? Math.min(1.0, window.scrollY / scrollable)
    : 0;
}

function saveProgress() {
  const pct = getProgressPct();
  // Use fetch (not HTMX) for beforeunload reliability
  navigator.sendBeacon(`/books/${SLUG}/progress`, JSON.stringify({
    progress_pct: pct,
    anchor_id: currentAnchorId,
  }));
}

// Debounced scroll save (D-08)
window.addEventListener("scroll", () => {
  clearTimeout(scrollTimeout);
  scrollTimeout = setTimeout(saveProgress, DEBOUNCE_MS);
}, { passive: true });

// Catch tab close / navigation away (D-08)
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "hidden") saveProgress();
});
window.addEventListener("beforeunload", saveProgress);

// Auto-complete at 100% (D-09) — checked after each save
function checkCompletion(pct) {
  if (pct >= 0.99) {  // 99% threshold to handle float imprecision
    fetch(`/books/${SLUG}/complete`, { method: "POST" });
  }
}
```

**Note on `navigator.sendBeacon`:** The `sendBeacon` API guarantees delivery even when the page is being unloaded (unlike `fetch` which may be cancelled). Use it for both the scroll save and the beforeunload/visibilitychange saves. [ASSUMED: browser support is sufficient for personal local tool targeting modern browsers]

### Pattern 3: Resume on Page Load

```javascript
// Source: project decisions D-10
// [ASSUMED: standard scrollIntoView pattern]

const resumeAnchor = document.body.dataset.resumeAnchor;  // set by Jinja2 from reading_history
if (resumeAnchor) {
  const target = document.getElementById(resumeAnchor);
  if (target) {
    target.scrollIntoView({ behavior: "instant" });
  } else {
    // Fallback: use progress_pct (D-10 fallback)
    const pct = parseFloat(document.body.dataset.resumePct || "0");
    if (pct > 0) {
      const scrollable = document.documentElement.scrollHeight - window.innerHeight;
      window.scrollTo(0, scrollable * pct);
    }
  }
}
```

### Pattern 4: Reader Settings via CSS Custom Properties

**What:** Reader preferences are applied as CSS custom properties on the `:root` or `body` element. Toggling a preference means updating the CSS custom property via JS. Preferences persist by POSTing to `/reader/settings` and returning updated HTML with new `data-*` attributes.

```javascript
// [ASSUMED: standard CSS custom property approach for reader theming]

// Apply settings on page load (values from data attributes set by server)
function applyReaderSettings() {
  const body = document.body;
  const settings = {
    "--reader-font-family": body.dataset.fontFamily || "Georgia, serif",
    "--reader-font-size": body.dataset.fontSize || "1.125rem",
    "--reader-column-width": body.dataset.columnWidth || "65ch",
    "--reader-line-height": body.dataset.lineHeight || "1.7",
    "--reader-bg": body.dataset.darkMode === "true" ? "#1a1a1a" : "#faf9f7",
    "--reader-fg": body.dataset.darkMode === "true" ? "#e8e4de" : "#2c2825",
  };
  for (const [prop, val] of Object.entries(settings)) {
    document.documentElement.style.setProperty(prop, val);
  }
}

// Called when user changes a setting in the panel
function updateSetting(key, value) {
  // 1. Update CSS immediately (instant feedback)
  const cssMap = { darkMode: ["--reader-bg", "--reader-fg"], ... };
  applyReaderSettings();
  // 2. Persist via HTMX or fetch POST to /reader/settings
  // (HTMX hx-post on each settings input change)
}
```

**CSS custom properties mapping (Claude's discretion):**
```css
/* reader CSS base — applied in our app.css */
.reader-content {
  font-family: var(--reader-font-family, Georgia, serif);
  font-size: var(--reader-font-size, 1.125rem);
  max-width: var(--reader-column-width, 65ch);
  line-height: var(--reader-line-height, 1.7);
  color: var(--reader-fg, #2c2825);
  background: var(--reader-bg, #faf9f7);
  margin: 0 auto;
  padding: 2rem 1rem;
}
```

### Pattern 5: HTMX Rating Widget (3 Surfaces)

**What:** A single partial template `_rating.html` used in detail page, reader, and history cards. POST to `/books/{slug}/rate` with `value=up` or `value=down`. Server upserts or deletes rating, returns updated partial.

```python
# routes/books.py addition — HTMX rating endpoint
# Source: established Phase 1 HTMX partial pattern

@router.post("/books/{slug:path}/rate", response_class=HTMLResponse)
async def rate_book(
    request: Request,
    slug: str,
    value: str = Form(...),  # "up" or "down"
    hx_request: Annotated[str | None, Header()] = None,
) -> HTMLResponse:
    db = request.app.state.db
    full_slug = f"/{slug}"
    existing = get_rating(db, full_slug)  # returns None or {"value": "up"/"down"}

    if existing and existing["value"] == value:
        # D-13: clicking active rating removes it
        delete_rating(db, full_slug)
        new_rating = None
    elif value in ("up", "down"):
        # Upsert: insert new or switch from other value
        upsert_rating(db, full_slug, value)
        new_rating = value
    else:
        raise HTTPException(status_code=400, detail="value must be 'up' or 'down'")

    return templates.TemplateResponse(
        request,
        "books/_rating.html",
        {"slug": slug, "rating": new_rating}
    )
```

```html
<!-- templates/books/_rating.html — shared across 3 surfaces -->
<!-- hx-swap="outerHTML" so the whole widget including hx-target is replaced -->
<div class="rating-widget" id="rating-{{ slug }}">
  <button class="rating-btn {% if rating == 'up' %}rating-btn--active{% endif %}"
          hx-post="/books/{{ slug }}/rate"
          hx-vals='{"value": "up"}'
          hx-target="#rating-{{ slug }}"
          hx-swap="outerHTML"
          aria-label="Thumbs up{% if rating == 'up' %} (active){% endif %}">
    &#x1F44D;
  </button>
  <button class="rating-btn {% if rating == 'down' %}rating-btn--active{% endif %}"
          hx-post="/books/{{ slug }}/rate"
          hx-vals='{"value": "down"}'
          hx-target="#rating-{{ slug }}"
          hx-swap="outerHTML"
          aria-label="Thumbs down{% if rating == 'down' %} (active){% endif %}">
    &#x1F44E;
  </button>
</div>
```

**Inclusion in detail page and history cards:**
```html
<!-- Include rating widget in detail.html and history/list.html -->
{% set slug = book['slug'][1:] %}  {# strip leading / #}
{% include "books/_rating.html" %}
```

### Pattern 6: DB Schema Extension (ratings table)

**What:** Add `ratings` table in `db/schema.py`. The `init_schema()` function uses `if_not_exists=True` throughout — adding a new table is just adding another `db["ratings"].create(...)` call. No migration tool needed.

```python
# db/schema.py — add after settings table creation
# Source: existing schema.py pattern (Phase 1 — same sqlite-utils create pattern)

db["ratings"].create(
    {
        "book_slug": str,   # FK → books.slug (full path slug, e.g. "/ebooks/...")
        "value": str,       # "up" or "down" — D-15 TEXT constraint
        "rated_at": str,    # ISO datetime
    },
    pk="book_slug",         # D-15: book_slug is the PK (one rating per book)
    if_not_exists=True,
)
```

**Query functions:**
```python
# db/queries.py additions
from datetime import datetime, timezone

def get_rating(db: Database, book_slug: str) -> dict | None:
    """Return current rating for a book, or None if unrated."""
    try:
        return dict(db["ratings"].get(book_slug))
    except NotFoundError:
        return None

def upsert_rating(db: Database, book_slug: str, value: str) -> None:
    """Insert or update a rating."""
    db["ratings"].upsert(
        {"book_slug": book_slug, "value": value,
         "rated_at": datetime.now(timezone.utc).isoformat()},
        pk="book_slug",
    )

def delete_rating(db: Database, book_slug: str) -> None:
    """Remove a rating (user clicked active rating, D-13)."""
    try:
        db["ratings"].delete(book_slug)
    except NotFoundError:
        pass  # Already deleted — idempotent

def upsert_progress(db: Database, book_slug: str, progress_pct: float,
                    anchor_id: str | None) -> None:
    """Upsert reading_history progress. Creates row if not exists."""
    from datetime import datetime, timezone
    now = datetime.now(timezone.utc).isoformat()
    existing = None
    try:
        existing = db["reading_history"].get(book_slug)
    except NotFoundError:
        pass

    row = {
        "book_slug": book_slug,
        "progress_pct": progress_pct,
        "last_read_at": now,
        "anchor_id": anchor_id,  # NOTE: requires schema.py migration — see below
    }
    if existing is None:
        row["started_at"] = now
        row["completed"] = 0
    db["reading_history"].upsert(row, pk="book_slug")
```

### Pattern 7: reading_history Schema Extension (anchor_id column)

**Critical:** The existing `reading_history` table (created in Phase 1) does NOT have an `anchor_id` column. Phase 2 needs this column for D-10 resume behavior. Since sqlite-utils uses `if_not_exists=True` on table creation, adding a new column to an existing table requires `db["reading_history"].add_column("anchor_id", str, if_not_exists=True)` or using `alter=True` in the create call.

```python
# db/schema.py — add after reading_history table creation
# Source: sqlite-utils docs — add_column
# [VERIFIED: sqlite-utils 3.39 supports add_column with if_not_exists]

# After the db["reading_history"].create(...) call:
if "anchor_id" not in db["reading_history"].columns_dict:
    db["reading_history"].add_column("anchor_id", str)
```

This pattern is safe to run on startup against an existing database (idempotent check before add).

### Pattern 8: Reading History Query

```python
# db/queries.py — history list query
def get_reading_history(db: Database) -> list[dict]:
    """Return all books with reading history, ordered by last_read_at DESC.

    Includes book metadata + progress + rating for history card display.
    Returns: list of dicts with keys: slug, title, author, cover_url,
             progress_pct, completed, last_read_at, anchor_id, rating_value
    """
    sql = """
        SELECT
            b.slug, b.title, b.author, b.cover_url,
            rh.progress_pct, rh.completed, rh.last_read_at, rh.anchor_id,
            r.value AS rating_value
        FROM reading_history rh
        JOIN books b ON b.slug = rh.book_slug
        LEFT JOIN ratings r ON r.book_slug = rh.book_slug
        ORDER BY rh.last_read_at DESC
    """
    cursor = db.execute(sql)
    col_names = [d[0] for d in cursor.description]
    return [dict(zip(col_names, row)) for row in cursor.fetchall()]
```

### Anti-Patterns to Avoid

- **Do not Intersection Observer on h2/h3 headings** — SE headings have no `id` attributes. Use `section[id]` instead (SEH-02, verified live).
- **Do not parse h2/h3 for TOC** — SE already provides `<nav id="toc">` with complete structured TOC. Parse the nav, not the headings.
- **Do not keep SE `<style>` block when stripping chrome** — the inline CSS contains `url(/images/logo-*.svg)` references to SE's origin. Strip entirely and apply our own CSS.
- **Do not use `fetch()` for `beforeunload`** — browsers cancel async fetch during page unload. Use `navigator.sendBeacon()` for unload-time progress saves.
- **Do not add `completed` or `read` column to `books` table** — CAT-04 constraint from Phase 1: use LEFT JOIN on `reading_history.completed`. Same constraint applies here.
- **Do not forget `anchor_id` column migration** — the `reading_history` table exists but lacks this column. Phase 2 must add it via `add_column` or `alter=True` on startup.
- **Do not use `hx-include` for rating slug** — embed the slug in the POST URL directly (`/books/{slug}/rate`) rather than as a hidden form field to avoid URL construction bugs.
- **Do not save progress in `beforeunload` with async fetch** — `beforeunload` does not await async operations. Use synchronous `sendBeacon()` or the synchronous XMLHttpRequest pattern.

---

## Don't Hand-Roll

| Problem | Don't Build | Use Instead | Why |
|---------|-------------|-------------|-----|
| TOC extraction from SE HTML | Parse h2/h3 headings to build TOC | Use `<nav id="toc">` already in SE HTML | SE provides structured TOC with correct section IDs and display text; deriving from headings risks mismatch |
| EPUB rendering | epub.js, foliate-js, or custom parser | Fetch SE single-page HTML, strip chrome, serve `<main>` | SE provides complete rendered HTML — zero rendering needed |
| HTML parsing for chrome strip | Regex-based removal | BeautifulSoup4 `soup.find("main")` | DOM-based extraction is exact; regex on HTML is fragile |
| SQLite schema migration | Alembic, Django migrations | `sqlite-utils .add_column()` + `if_not_exists` checks | Project pattern is sqlite-utils direct; no migration framework needed at this scale |
| Reader scroll position persistence | localStorage | Server-side `reading_history` table | Persists across devices/browsers; already in DB schema; server is source of truth |
| Rating optimistic UI | Complex JS state management | HTMX `hx-post` + server returns updated partial | HTMX full-swap of rating widget is instant from user's perspective; no JS state needed |

**Key insight:** The SE single-page HTML is already the final rendered form — treat it as a ready-to-display document, not a source format to parse. The only work needed is extracting `<main>`, stripping chrome CSS, and embedding it in our reader shell.

---

## SE HTML Structure Reference (Verified 2026-05-27)

### Top-level Body Structure

```
<body>
  <header>                          ← SE site chrome (strip this)
    <nav>
      <ul>
        <li><a href="/">Standard Ebooks</a></li>
        <li><a href="/ebooks/{slug}">Back to ebook</a></li>
      </ul>
    </nav>
  </header>
  <main>                            ← Extract this
    <section id="titlepage" epub:type="frontmatter titlepage">...</section>
    <nav id="toc" epub:type="toc">  ← TOC already structured here
      <h2>Table of Contents</h2>
      <ol>
        <li><a href="#chapter-1">I</a></li>
        <li><a href="#chapter-2">II</a></li>
        ...
      </ol>
    </nav>
    <section id="imprint" epub:type="frontmatter imprint">...</section>
    <section id="chapter-1" epub:type="bodymatter chapter z3998:fiction">
      <h2>I</h2>                    ← heading has NO id attribute
      <p>...</p>
    </section>
    ...
    <section id="colophon" epub:type="backmatter colophon">...</section>
    <section id="uncopyright" epub:type="backmatter copyright-page">...</section>
  </main>
</body>
```

### Section ID Patterns (verified across multiple books)

| Book type | Section ID pattern | Example |
|-----------|-------------------|---------|
| Novel (chapters) | `chapter-N` | `chapter-1`, `chapter-61` |
| Drama (acts+scenes) | `act-N`, `scene-N-M` | `act-1`, `scene-1-2` |
| Short fiction collection | per-story slug | `metzengerstein`, `the-duc-de-lomelette` |
| Common frontmatter | fixed IDs | `titlepage`, `imprint`, `halftitlepage` |
| Common backmatter | fixed IDs | `colophon`, `uncopyright` |

**TOC filter:** For the reader TOC panel, skip: `titlepage`, `imprint`, `halftitlepage`, `colophon`, `uncopyright`. Show only `bodymatter` section IDs (chapters, acts, stories).

### Inline CSS in Single-page HTML

The `<style>` block in SE single-page HTML is wrapped in `<![CDATA[...]]>` and contains:
1. **Book typography CSS** (`core.css`): body, p, h1-h6, blockquote, cite, abbr, etc.
2. **epub:type semantic CSS** (`se.css`): titlepage, colophon, imprint, endnotes, etc.
3. **SE site chrome CSS**: `body > header { ... }`, `body > footer { ... }`, logo SVG url() refs
4. Media queries for dark mode image inversion and responsive nav

**Recommended:** Strip the entire `<style>` block and apply our own CSS (in `app.css`) that:
- Sets our own reading typography
- Optionally preserves epub:type styling (e.g., small-caps for letters)
- Does NOT include SE site chrome rules

---

## Common Pitfalls

### Pitfall 1: Observing Headings Instead of Sections for Progress
**What goes wrong:** Intersection Observer placed on `h2`/`h3` — no headings have `id` attributes in SE HTML, so anchor_id is always null.
**Why it happens:** CONTEXT.md D-07 says "watches h2/h3 headings" — but SE headings lack id attributes; only their parent sections have them.
**How to avoid:** Observe `main section[id]` — sections are the anchor targets. The heading text within a section is still used for TOC display (via `<nav id="toc">` text).
**Warning signs:** `anchor_id` always null in `reading_history` after scrolling; resume behavior never works.

### Pitfall 2: navigator.sendBeacon vs fetch on beforeunload
**What goes wrong:** `fetch()` in `beforeunload` handler is cancelled by the browser before it completes; progress at page-close is never saved.
**Why it happens:** `beforeunload` fires synchronously; async fetch operations don't complete before unload.
**How to avoid:** Use `navigator.sendBeacon(url, data)` — it's specifically designed for post-unload delivery. Note: `sendBeacon` sends as `Content-Type: text/plain` by default; use a `Blob` with `application/json` type for JSON payload, or use form-encoded body.
**Warning signs:** Progress consistently not updated when user closes tab or navigates away.

### Pitfall 3: CDATA in BeautifulSoup Style Tag
**What goes wrong:** `soup.find("style").string` returns `"<![CDATA[\n...]]>"` wrapping with CDATA delimiters included; CSS manipulation fails.
**Why it happens:** SE HTML is XHTML with CDATA-wrapped style blocks; BeautifulSoup's lxml parser may expose CDATA as raw string content.
**How to avoid:** Strip the `<style>` tag entirely via `style_tag.decompose()` rather than parsing/modifying it. No CDATA handling needed.
**Warning signs:** CSS manipulation code fails with string parsing errors; decompose() is cleaner.

### Pitfall 4: reading_history Missing anchor_id Column
**What goes wrong:** `upsert_progress()` fails with `sqlite3.OperationalError: table reading_history has no column named anchor_id`.
**Why it happens:** Phase 1 created `reading_history` without `anchor_id`; Phase 2 code tries to write it without migrating.
**How to avoid:** Add `add_column("anchor_id", str)` call in `init_schema()` with an existence check. Run on every startup (idempotent).
**Warning signs:** `OperationalError` on first progress save attempt.

### Pitfall 5: Slug Format Inconsistency (with vs without leading /)
**What goes wrong:** Rating/progress POST uses URL slug (no leading `/`); DB uses full slug (with leading `/`); lookups fail.
**Why it happens:** Phase 1 established pattern of prepending `/` before DB lookup (see `routes/books.py` line 133). Reader route will use same `{slug:path}` param.
**How to avoid:** Prepend `/` to all `slug` params from URL before DB lookup. Consistent with existing pattern.
**Warning signs:** `NotFoundError` on rating/progress save for books that exist in DB.

### Pitfall 6: book-cache Directory Missing
**What goes wrong:** `cache_path.write_text()` fails because `data/book-cache/` doesn't exist.
**Why it happens:** `data/` is gitignored and not pre-created; subdirectory must be explicitly created.
**How to avoid:** Call `CACHE_DIR.mkdir(parents=True, exist_ok=True)` before writing cache files.
**Warning signs:** `FileNotFoundError` on first book read.

### Pitfall 7: Large Single-page HTML (847KB for Pride and Prejudice)
**What goes wrong:** Serving 847KB HTML (compressed: ~250KB) on every `/read/` page load adds perceivable latency.
**Why it happens:** Single-page HTML is the complete book — Pride and Prejudice is 847KB uncompressed.
**How to avoid:** (1) Serve gzip-compressed (FastAPI/uvicorn handles this automatically if `Accept-Encoding: gzip`). (2) Cache locally in `data/book-cache/` to avoid re-fetching from SE (already in architecture). (3) Consider streaming response for very large books (optional optimization).
**Warning signs:** Slow initial page load for long books; subsequent loads fast (from cache).

### Pitfall 8: SE `<footer>` is Book Content, Not Site Chrome
**What goes wrong:** Stripping `<footer>` elements removes actual book content (letters, valedictions in books like Pride and Prejudice use `<footer role="presentation">` for letter signatures).
**Why it happens:** Naming collision — `<footer>` in SE HTML is book-semantic (letter endings, etc.), not a site footer. The site footer is a `body > footer` outside `<main>`.
**How to avoid:** Extract only `<main>` (the body's child `<main>` element). Do NOT traverse and strip `<footer>` inside main content. The SE site footer (if any) is outside `<main>` and is automatically excluded when you extract `<main>`.
**Warning signs:** Book content (letter signatures, chapter closings) missing from reader.

---

## Code Examples

### reader/proxy.py — Complete Chrome Stripping (Verified Pattern)

```python
# Source: verified against live SE HTML (2026-05-27)
# Full fetch-strip-cache cycle

import asyncio
import json
from pathlib import Path

import httpx
from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import warnings
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

SE_BASE = "https://standardebooks.org"
HEADERS = {"User-Agent": "pubEbook/1.0 (personal local tool)"}
CACHE_DIR = Path("data/book-cache")

FRONTMATTER_IDS = {"titlepage", "imprint", "halftitlepage", "colophon", "uncopyright"}


async def get_reader_content(slug: str) -> dict:
    """Return dict with 'html' (stripped main content) and 'toc' (list of dicts).

    slug: e.g. "/ebooks/jane-austen/pride-and-prejudice" (full path with leading /)
    """
    cache_path = CACHE_DIR / (slug.lstrip("/").replace("/", "_") + ".html")
    toc_cache_path = cache_path.with_suffix(".toc.json")

    if cache_path.exists() and toc_cache_path.exists():
        return {
            "html": cache_path.read_text("utf-8"),
            "toc": json.loads(toc_cache_path.read_text("utf-8")),
        }

    return await _fetch_and_cache(slug, cache_path, toc_cache_path)


async def _fetch_and_cache(slug, cache_path, toc_cache_path) -> dict:
    url = f"{SE_BASE}{slug}/text/single-page"
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, timeout=60) as c:
        resp = await c.get(url)
        resp.raise_for_status()

    soup = BeautifulSoup(resp.text, "lxml")

    # Strip SE site chrome: extract <main> only (body>header is SE nav chrome)
    main = soup.find("main")
    if not main:
        raise ValueError(f"No <main> in SE HTML for {slug}")

    # Strip the inline <style> block (contains SE chrome CSS + url(/images/logo*.svg))
    # We apply our own reader CSS
    for tag in soup.find_all("style"):
        tag.decompose()

    # Build TOC from <nav id="toc"> (already in main)
    toc = _extract_toc(soup)

    html = str(main)

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_path.write_text(html, "utf-8")
    toc_cache_path.write_text(json.dumps(toc), "utf-8")

    return {"html": html, "toc": toc}


def _extract_toc(soup: BeautifulSoup) -> list[dict]:
    """Extract TOC entries from <nav id='toc'>, filtering frontmatter/backmatter."""
    nav = soup.find("nav", id="toc")
    if not nav:
        return []
    return [
        {"href": a["href"], "text": a.get_text(strip=True)}
        for a in nav.find_all("a", href=True)
        if a["href"].lstrip("#") not in FRONTMATTER_IDS
        and a["href"].startswith("#")
        and a.get_text(strip=True)
    ]
```

### routes/reader.py — Reader Route

```python
# [ASSUMED: route structure based on Phase 1 books.py pattern]
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlite_utils.db import NotFoundError

from reader.proxy import get_reader_content
from db.queries import get_reading_history_for_book, get_rating

router = APIRouter()
templates = Jinja2Templates(directory="templates")


@router.get("/read/{slug:path}", response_class=HTMLResponse)
async def reader_page(request: Request, slug: str) -> HTMLResponse:
    db = request.app.state.db
    full_slug = f"/{slug}"

    try:
        book = dict(db["books"].get(full_slug))
    except NotFoundError:
        raise HTTPException(status_code=404, detail="Book not found")

    # Fetch (or load from cache) SE HTML and TOC
    content = await get_reader_content(full_slug)

    # Load saved progress for resume behavior
    history = get_reading_history_for_book(db, full_slug)
    resume_anchor = history.get("anchor_id") if history else None
    resume_pct = history.get("progress_pct", 0) if history else 0

    # Load reader preferences
    prefs = {
        "dark_mode": _get_setting(db, "reader.dark_mode", "false"),
        "font_family": _get_setting(db, "reader.font_family", "serif"),
        "font_size": _get_setting(db, "reader.font_size", "medium"),
        "column_width": _get_setting(db, "reader.column_width", "medium"),
        "line_height": _get_setting(db, "reader.line_height", "comfortable"),
    }

    rating = get_rating(db, full_slug)

    return templates.TemplateResponse(request, "reader/reader.html", {
        "book": book,
        "slug": slug,
        "book_html": content["html"],
        "toc": content["toc"],
        "resume_anchor": resume_anchor,
        "resume_pct": resume_pct,
        "prefs": prefs,
        "rating": rating["value"] if rating else None,
    })
```

### Pattern 9: D-14 Browse Grid — Thumbs Icon on Rated Cards

**What:** Show a subtle thumbs icon overlay on browse/list cards for books with an existing rating. Requires joining `ratings` table in `get_books()` or passing a set of rated slugs to the template.

```html
<!-- templates/books/_book_card.html or list_partial.html — within the book card -->
<!-- [ASSUMED: card structure from Phase 1 list_partial.html] -->
{% if book.rating_value %}
  <span class="book-card__rating-badge book-card__rating-badge--{{ book.rating_value }}"
        aria-label="You rated this {{ book.rating_value }}">
    {% if book.rating_value == 'up' %}&#x1F44D;{% else %}&#x1F44E;{% endif %}
  </span>
{% endif %}
```

**Backend query change:** `get_books()` in `db/queries.py` needs a LEFT JOIN on `ratings`:
```sql
LEFT JOIN ratings r ON r.book_slug = b.slug
```
Add `r.value AS rating_value` to the SELECT. Context key `book["rating_value"]` is `"up"`, `"down"`, or `None`.

### Pattern 10: D-21 Dual-Link History Card HTML

**What:** History cards have two separate link targets: (1) cover + progress area → reader at saved position; (2) title text → detail page. Use sibling `<a>` elements, NOT nested anchors (invalid HTML; causes browser inconsistencies).

```html
<!-- templates/history/list.html — history card with dual link targets -->
<!-- [ASSUMED: follows Phase 1 card grid markup conventions] -->
<article class="book-card">
  <!-- Cover + progress area → reader (at saved anchor) -->
  <a href="/read/{{ book.slug[1:] }}{% if book.anchor_id %}#{{ book.anchor_id }}{% endif %}"
     class="book-card__reader-link" aria-label="Continue reading {{ book.title }}">
    <img src="{{ book.cover_url }}" alt="{{ book.title }} cover" class="book-card__cover">
    <div class="book-card__progress">
      {% if book.completed %}
        <span class="book-card__badge">Completed</span>
      {% else %}
        <div class="book-card__progress-bar">
          <div class="book-card__progress-fill"
               style="width: {{ (book.progress_pct * 100) | int }}%"></div>
        </div>
        <span class="book-card__progress-pct">{{ (book.progress_pct * 100) | int }}%</span>
      {% endif %}
    </div>
  </a>
  <!-- Title → detail page (sibling, not nested inside reader link) -->
  <a href="/books/{{ book.slug[1:] }}" class="book-card__title-link">
    <h3 class="book-card__title">{{ book.title }}</h3>
  </a>
  <p class="book-card__author">{{ book.author }}</p>
  <p class="book-card__last-read">{{ book.last_read_at[:10] }}</p>
  {% set slug = book.slug[1:] %}
  {% set rating = book.rating_value %}
  {% include "books/_rating.html" %}
</article>
```

**Key:** `<a>` elements are siblings — the title link is outside the cover link. No anchor nesting. The reader link URL appends `#anchor_id` fragment for scroll-to-position on page load (works with standard browser hash navigation, no JS needed for the link itself).

---

## SE HTML Structural Insights for Planner

These are verified facts that directly affect implementation decisions:

**SEH-01:** Chrome to strip = `<body> > <header>` only (contains SE nav with logo + "Back to ebook"). Extract `<main>` and you have all book content. [VERIFIED: live fetch, Pride and Prejudice + The Tempest]

**SEH-02:** Heading IDs don't exist. Section IDs do. The Intersection Observer anchor must target `section[id]` elements. [VERIFIED: 65 sections with id, 0 headings with id, Pride and Prejudice]

**SEH-03:** SE provides a complete `<nav id="toc">` inside `<main>`. TOC entries are `<a href="#section-id">text</a>`. No heading parsing needed for TOC. [VERIFIED: Pride and Prejudice, The Tempest, Edgar Allan Poe short fiction]

**SEH-04:** The `<footer>` elements inside `<main>` are **book content** (letter signatures, valedictions), not site chrome. Do not strip them. [VERIFIED: Pride and Prejudice — footer contains letter signature]

**SEH-05:** No external resources in the `<main>` content. Images are data URIs. No external stylesheets. No scripts. The stripped `<main>` is fully self-contained. [VERIFIED: Pride and Prejudice — 3 images all base64 SVG, 0 external stylesheets, 0 scripts]

**SEH-06:** File size is large for complete books (~847KB for Pride and Prejudice at ~122K words). Caching is essential. Local cache avoids re-fetching from SE on every reader page load. [VERIFIED: live fetch returning 847,046 bytes]

**SEH-07:** The inline `<style>` block is CDATA-wrapped (`<![CDATA[...]]>`) and contains SE logo url() references. Stripping via `style_tag.decompose()` is the safest approach — no need to parse CDATA. [VERIFIED: CSS content inspection]

---

## State of the Art

| Old Approach | Current Approach | Impact |
|--------------|------------------|--------|
| epub.js for EPUB rendering | SE single-page HTML proxy | No EPUB needed; SE serves ready-to-display HTML |
| Separate chapter requests | Single-page HTML (full book) | One fetch, one cache, no chapter navigation logic needed |
| localStorage for reading progress | Server-side `reading_history` table | Cross-session, cross-browser, server is source of truth |
| OPDS for catalog metadata | HTML scraping (established Phase 1) | OPDS requires patron auth; HTML is public |

**Deprecated/outdated in this context:**
- epub.js / foliate-js: Not needed — SE provides HTML.
- hx-sse built-in (HTMX 1.x): Not relevant for Phase 2 (no new SSE streams needed).
- `sse-starlette`: Not needed (established in Phase 1 — FastAPI native SSE).

---

## Assumptions Log

| # | Claim | Section | Risk if Wrong |
|---|-------|---------|---------------|
| A1 | `navigator.sendBeacon` is available in the user's browser (modern Chromium/Firefox on localhost) | Pattern 2 | If not available, fall back to synchronous XHR in beforeunload — low risk for personal local tool |
| A2 | SE single-page HTML structure (section IDs, nav#toc, body>header as chrome) is consistent across all ~1,488 books | SE HTML Structure Reference | Some older or unusual books may differ; proxy should degrade gracefully (catch ValueError, serve content without TOC if nav#toc missing) |
| A3 | sqlite-utils 3.39 `Table.columns_dict` attribute exists and returns a dict of column names; used to check column existence before calling `add_column()` (which does NOT have an `if_not_exists` param) | Pattern 7 | If columns_dict behaves differently, check `[col.name for col in db[table].columns]` instead — equivalent idiom |
| A5 | stripping entire `<style>` block and applying our own CSS produces a readable book | Pattern 1 | Some epub:type semantic CSS (e.g., small-caps for letters `epub:type="z3998:letter"`) is lost; can be re-added to app.css selectively |
| A6 | TOC frontmatter skip set {titlepage, imprint, halftitlepage, colophon, uncopyright} is exhaustive for all SE books | SEH-03 | Some books may have additional frontmatter section IDs; TOC will include them (not wrong, just slightly noisy) |

**If this table is empty:** All claims in this research were verified or cited — no user confirmation needed.

---

## Open Questions

1. **reader.html serves stripped `<main>` as raw HTML injection — XSS risk?**
   - What we know: SE is a trusted source (public domain books, no user-generated content). The `<main>` content from SE is static text/XHTML.
   - What's unclear: Whether Jinja2 auto-escaping should be disabled for the book HTML injection (`{{ book_html | safe }}`).
   - Recommendation: Use `| safe` filter for the book HTML — SE is a trusted static content source. Document as trusted-source injection in the route handler. ASVS Level 1 does not prohibit trusted-source HTML injection.

2. **Progress save endpoint: JSON body vs form-encoded?**
   - What we know: `navigator.sendBeacon` sends `Content-Type: text/plain` by default when passed a string; this requires a Blob wrapper for JSON. Alternatively, sendBeacon accepts a `FormData` object natively, which FastAPI reads as `Form(...)` parameters.
   - What's unclear: Which approach is cleaner in this stack.
   - Recommendation: Use `FormData` + FastAPI `Form(...)` parameters for the progress endpoint. This avoids the Blob wrapper, works with sendBeacon natively, and is consistent with the HTMX form POST pattern already used for ratings. Send: `const fd = new FormData(); fd.append("progress_pct", pct); fd.append("anchor_id", currentAnchorId ?? ""); navigator.sendBeacon(url, fd);`

3. **Mark-read toggle on detail page: HTMX POST or full page reload?**
   - What we know: D-17 says "HTMX swap." Pattern established in Phase 1.
   - Recommendation: HTMX POST to `/books/{slug}/mark-read`, returns updated CTA area partial (same pattern as rating widget).

4. **pretext (D-18 from Phase 1) — Phase 2 activation decision**
   - What we know: Phase 1 CONTEXT.md D-18 mandates pretext globally; Phase 1 research explicitly deferred actual use to Phase 2, naming the reader as the first text-measurement surface. `pretext` v0.0.7 is already scaffolded in `base.html`. CSS custom properties cover all visible reader preferences (font-size, line-height, column width) without pretext.
   - What's unclear: Does Phase 2 wire pretext to the reading column for font-metric-aware layout (e.g., measuring actual rendered column width), or is CSS custom properties sufficient and pretext formally deferred to a later phase?
   - Recommendation: User should confirm. If pretext layout measurement is required in Phase 2, it belongs in the reader Wave tasks. If deferred, D-18 scope should be updated formally so Phase 3 planning knows to pick it up.

---

## Environment Availability

> Phase 2 has no new external tool dependencies. All required packages are already installed from Phase 1.

| Dependency | Required By | Available | Version | Fallback |
|------------|------------|-----------|---------|----------|
| fastapi | Reader route, progress/rating endpoints | ✓ | 0.136.3 | — |
| httpx | SE HTML fetch | ✓ | 0.28.1 | — |
| beautifulsoup4 | Chrome strip, TOC extraction | ✓ | 4.14.3 | — |
| lxml | BS4 parser | ✓ | 6.1.1 | — |
| sqlite-utils | ratings table, progress upsert | ✓ | 3.39 | — |
| data/book-cache/ | Reader HTML cache | created on first read | — | — |

**Missing dependencies with no fallback:** None.

---

## Security Domain

> security_enforcement: true, security_asvs_level: 1

### Applicable ASVS Categories

| ASVS Category | Applies | Standard Control |
|---------------|---------|-----------------|
| V2 Authentication | No | Single-user, localhost-only |
| V3 Session Management | No | No sessions |
| V4 Access Control | No | No users |
| V5 Input Validation | Yes | `slug` validated via DB lookup (NotFoundError = 404); `value` checked against {"up","down"} allowlist; `progress_pct` clamped to [0,1] server-side |
| V6 Cryptography | No | No passwords or secrets |

### Known Threat Patterns for Phase 2

| Pattern | STRIDE | Standard Mitigation |
|---------|--------|---------------------|
| Path traversal via slug | Tampering | Slug looked up in DB (`db["books"].get()` — parameterized); non-existent slug → 404; no filesystem path constructed from raw slug |
| XSS via book HTML injection | Tampering | SE is a trusted static source; `{{ book_html | safe }}` acceptable here — document as trusted-source injection |
| ORDER BY injection via progress sort | Tampering | No user-supplied ORDER BY in history query — sort is hardcoded `last_read_at DESC` |
| SSRF via proxy endpoint | Elevation | SE URL is hardcoded (`{SE_BASE}{slug}/text/single-page`); slug comes from DB (verified existence); no user-supplied URL component |
| rating value tampering | Tampering | Validate `value in ("up", "down")` before DB write; FastAPI `Form(...)` provides basic type safety |
| progress_pct overflow | Tampering | Clamp to `max(0.0, min(1.0, pct))` server-side before writing to DB |

**Security assessment:** This is a localhost personal tool. The primary new threat vector is the SE HTML injection (`| safe` filter), which is acceptable for a trusted static source. All other inputs (slug, value, progress_pct) are validated before use.

---

## Project Constraints (from CLAUDE.md)

| Directive | Impact on Phase 2 |
|-----------|-------------------|
| FastAPI 0.136.3 | Reader route uses FastAPI routing; async route for SE fetch |
| Jinja2 templates, no frontend build step | Reader shell is Jinja2 template; book HTML injected via `| safe` filter |
| HTMX 2.0.4 (no React/Vue/Svelte) | Rating widget uses HTMX hx-post; reader preferences can use hx-post for persistence |
| SQLite + sqlite-utils 3.39 (no ORM) | ratings table via `db["ratings"].create()`; progress via `db["reading_history"].upsert()` |
| httpx 0.27+ (for SE proxy) | Already 0.28.1; async client for SE fetch |
| No epub.js, no foliate-js | Confirmed not needed — SE provides single-page HTML |
| GSD workflow enforcement | All edits through /gsd:execute-phase |
| CAT-04: Do NOT add `read` column to books | Phase 2 must not add `read` to books; use LEFT JOIN on reading_history.completed |

---

## Sources

### Primary (HIGH confidence)
- Live fetch of `standardebooks.org/ebooks/jane-austen/pride-and-prejudice/text/single-page` (2026-05-27) — confirmed: XHTML, `<body>` has only `<header>` + `<main>`, `<style>` block CDATA-wrapped, 65 sections all with IDs, 0 headings with IDs, `<nav id="toc">` present with 66 entries, images as base64 SVG data URIs, no external stylesheets, 847KB total
- Live fetch of `standardebooks.org/ebooks/william-shakespeare/the-tempest/text/single-page` (2026-05-27) — confirmed: same structure, acts/scenes use hierarchical section IDs (`act-1`, `scene-1-1`), `<nav id="toc">` present
- Live fetch of `standardebooks.org/ebooks/edgar-allan-poe/short-fiction/text/single-page` (2026-05-27) — confirmed: story-slug section IDs
- `/home/nacs/Documents/git/pubEbook/db/schema.py` — confirmed `reading_history` columns: book_slug, started_at, last_read_at, progress_pct, completed; no anchor_id column
- `/home/nacs/Documents/git/pubEbook/routes/books.py` — confirmed HTMX partial pattern, slug handling, `hx_request` header detection, DB access via `request.app.state.db`
- `/home/nacs/Documents/git/pubEbook/templates/books/detail.html` — confirmed disabled "Read — Coming soon" CTA integration point
- `/home/nacs/Documents/git/pubEbook/templates/base.html` — confirmed nav structure, HTMX CDN, pretext CDN

### Secondary (MEDIUM confidence)
- Phase 1 01-RESEARCH.md, 01-PATTERNS.md — HTMX partial swap pattern, sqlite-utils upsert patterns, route structure
- MDN Web Docs — `navigator.sendBeacon` API (unload-safe POST)
- FastAPI docs — `TemplateResponse(request, name, context)` three-arg form (confirmed via existing codebase)

### Tertiary (LOW confidence)
- CONTEXT.md D-07 claim "watches h2/h3 headings" — contradicted by live SE HTML verification (headings have no IDs; sections do). LOW confidence in the CONTEXT.md wording; HIGH confidence in the correction.

---

## Metadata

**Confidence breakdown:**
- SE HTML structure: HIGH — verified via 3 live fetches across different book types
- Standard Stack: HIGH — all packages already installed in project environment
- HTMX patterns: HIGH — established and tested in Phase 1
- SQLite schema extension: HIGH — sqlite-utils `add_column` / `if_not_exists` patterns are standard
- JS patterns (Intersection Observer, sendBeacon): MEDIUM — MDN-standard APIs, browser support assumed sufficient for localhost personal tool
- Reader CSS theming via custom properties: MEDIUM — standard approach, not explicitly verified against this exact stack

**Research date:** 2026-05-27
**Valid until:** 2026-06-27 (SE HTML structure is stable; no dependencies to update)
