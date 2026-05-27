---
phase: 02-reading-loop
reviewed: 2026-05-28T00:00:00Z
depth: standard
files_reviewed: 19
files_reviewed_list:
  - db/queries.py
  - db/schema.py
  - reader/__init__.py
  - reader/proxy.py
  - routes/books.py
  - routes/history.py
  - routes/reader.py
  - static/css/app.css
  - static/js/reader.js
  - templates/base.html
  - templates/books/_mark_read.html
  - templates/books/_rating.html
  - templates/books/detail.html
  - templates/books/list_partial.html
  - templates/history/list.html
  - templates/reader/reader.html
  - tests/test_detail.py
  - tests/test_history.py
  - tests/test_rating.py
  - tests/test_reader.py
findings:
  critical: 0
  warning: 6
  info: 3
  total: 9
status: issues_found
---

# Phase 02: Code Review Report

**Reviewed:** 2026-05-28T00:00:00Z
**Depth:** standard
**Files Reviewed:** 19
**Status:** issues_found

## Summary

Phase 02 implements the reading loop: SE proxy, reader shell, progress/completion tracking, rating widget, mark-read toggle, and reading history page. Security fundamentals are solid — sort injection is prevented via allowlist + map, slug parameters flow through DB lookup before reaching any filesystem path, and the `| safe` XSS exemption is correctly scoped to a trusted static source with documented rationale.

Six warnings were found, concentrated in two areas: filter-state loss in the browse template when switching subjects or sort, and several reader-JS behavioral gaps (TOC active-state CSS corruption, empty anchor overwrite on fast exit, progress events firing on the error page, and the complete-before-confirm race). Three info items cover a CSS duplicate rule, a hardcoded email in proxy headers, and a missing test for the resume-at-anchor behavior in the history template.

No critical/security issues found.

## Warnings

### WR-01: Subject chips and sort dropdown silently drop `unread_only` filter

**File:** `templates/books/list_partial.html:42` and `:59`
**Issue:** The "Hide read books" checkbox preserves `sort` when toggled (line 26), but the reverse is not true. Subject chip `hx-get` URLs (line 42) and the sort dropdown `hx-get` URL (line 59) do not include `unread_only`. Clicking any subject chip or changing sort resets the filter silently. Pagination buttons (lines 129, 145) correctly carry `unread_only`, making the omission inconsistent and confusing.
**Fix:**
```html
{# Chip hx-get — add unread_only parameter: #}
hx-get="/books?{% for s in toggled %}tags[]={{ s }}&{% endfor %}sort={{ sort }}&page=1{% if unread_only %}&unread_only=true{% endif %}"

{# Sort hx-get — add unread_only parameter: #}
hx-get="/books?{% for s in selected_subjects %}tags[]={{ s }}&{% endfor %}page=1{% if unread_only %}&unread_only=true{% endif %}"
```

---

### WR-02: TOC active-state highlight corrupts entry layout

**File:** `static/js/reader.js:187-189`
**Issue:** When the IntersectionObserver marks a TOC entry as active, it adds both `"chip"` and `"chip--active"` classes to the `<a>` element. `.reader-panel__toc-entry` is `display: block; padding: 8px 0` (app.css:1145-1149). Adding `.chip` overrides this to `display: inline-flex; padding: 4px 12px; border-radius: 20px` (app.css:273-288), reformatting the active item as a pill inside the block list and breaking the visual layout.
**Fix:**
```javascript
// Define a single highlight class and add it to app.css instead of reusing .chip:
link.classList.add("reader-panel__toc-entry--active");
// then remove it:
link.classList.remove("reader-panel__toc-entry--active");
```
Add to app.css:
```css
.reader-panel__toc-entry--active {
  color: #1E3A5F;
  font-weight: 600;
}
```

---

### WR-03: Fast-exit saves empty anchor, overwriting a previously saved position

**File:** `static/js/reader.js:37,59-64`
**Issue:** `currentAnchorId` is initialized to `""` (line 37). The IntersectionObserver fires asynchronously after page load. If the user opens the reader and immediately switches tabs or navigates away, `visibilitychange`/`beforeunload` fires `saveProgress()` (lines 231-238) before any observer callback has run, sending `anchor_id=""`. In `routes/books.py` line 178, `anchor_id or None` converts this to `None`, and `upsert_progress` writes `anchor_id=None` — overwriting any previously saved anchor in the database.
**Fix:** Skip the beacon call entirely when no scroll has occurred yet (progress is still at the initial resume value), or initialize `currentAnchorId` to `null` and skip the anchor field when null:
```javascript
// Initialize to null to distinguish "not yet observed" from "observed empty"
let currentAnchorId = null;

function saveProgress() {
    const pct = getProgressPct();
    const fd = new FormData();
    fd.append("progress_pct", String(pct));
    // Only include anchor_id if the observer has fired at least once
    if (currentAnchorId !== null) {
        fd.append("anchor_id", currentAnchorId);
    }
    navigator.sendBeacon(PROGRESS_URL, fd);
    // ...
}
```
On the server side, `routes/books.py` line 178 already uses `anchor_id or None` — the null value could also be treated as "do not update anchor" in `upsert_progress`.

---

### WR-04: reader.js runs on the error-state page, creating spurious reading_history rows

**File:** `routes/reader.py:63-68` and `templates/reader/reader.html:138-141`
**Issue:** When `get_reader_content` raises and the error template is returned, the template still loads `reader.js` (line 141 of reader.html). `SLUG` is read from `data-slug` (which is set in the error context), so the scroll and `visibilitychange` listeners are active. Any scroll or tab-close event fires `saveProgress()`, which POSTs to `/books/{slug}/progress` and calls `upsert_progress` — creating a `reading_history` row with `progress_pct=0` for a book whose content could not be loaded. This erroneously marks the book as "started" in the history page.
**Fix:** Pass `error=True` to the template and conditionally skip loading `reader.js`:
```html
{% if not error %}
<script src="/static/js/reader.js"></script>
{% endif %}
```
Or, inside reader.js, guard initialization behind a check for the presence of `.reader-content`:
```javascript
if (!document.querySelector(".reader-content")) {
    // Error state — skip all progress tracking
    // ... (place all event listener setup inside this guard)
}
```

---

### WR-05: "Read again" for completed books resumes at the saved anchor, not the beginning

**File:** `templates/books/detail.html:101-103` and `routes/reader.py:72`
**Issue:** The completed-state CTA (line 103) links to `/read/{slug}` with no hash fragment, expressing intent to start from the top. However, `routes/reader.py` unconditionally loads `resume_anchor` from `reading_history` (line 72) and passes it to the template regardless of `completed` status. The JS on load (reader.js line 145-149) then calls `scrollIntoView` on that anchor, jumping the reader to wherever the user finished — typically near the end — rather than to the beginning.
**Fix:** In `routes/reader.py`, suppress `resume_anchor` when the book is completed:
```python
history = get_reading_history_for_book(db, full_slug)
is_completed = history.get("completed") if history else False
resume_anchor = history.get("anchor_id") if history and not is_completed else None
resume_pct = history.get("progress_pct", 0) if history and not is_completed else 0
```

---

### WR-06: `completeSent` flips before the network request confirms, blocking retry on failure

**File:** `static/js/reader.js:67-70`
**Issue:** When `pct >= 0.99`, `completeSent` is set to `true` on line 68 before `fetch(COMPLETE_URL)` is fired on line 69. The fetch is fire-and-forget with no error handling. If the POST fails (network hiccup, server restart), `completeSent` remains `true` and the book is never re-attempted for completion marking, even if the user continues reading past 99%.
**Fix:**
```javascript
if (pct >= 0.99 && !completeSent) {
    completeSent = true;  // optimistic guard against double-fire
    fetch(COMPLETE_URL, { method: "POST" }).catch(function () {
        completeSent = false;  // allow retry on failure
    });
}
```

---

## Info

### IN-01: Duplicate `.btn--secondary` rule in app.css

**File:** `static/css/app.css:824-832` and `:988-998`
**Issue:** `.btn--secondary` is declared twice with conflicting definitions. The first declaration (line 824) sets `color: #1E3A5F` (accent blue) for the reader error state back-link. The second declaration (line 988) sets `color: #1A1916` (primary text, no accent) for the mark-read button. The second declaration overrides the first, so the reader error-state back-link now renders in dark text rather than accent blue, breaking the intended visual design.
**Fix:** Merge into a single declaration or use a more specific class for the mark-read button (e.g., `.btn--outline`) to avoid the override.

---

### IN-02: Personal email address hardcoded in proxy User-Agent header

**File:** `reader/proxy.py:33-36`
**Issue:** `HEADERS` contains `"contact: athj.work@gmail.com"` in the User-Agent string. This is appropriate for SE's request guidelines but means the email is committed permanently into version history and appears in any public repository. Not a security vulnerability for a localhost-only tool, but worth noting.
**Fix:** Move to a config constant or environment variable if this project is ever shared or published:
```python
CONTACT_EMAIL = os.getenv("PUBEBOOK_CONTACT_EMAIL", "athj.work@gmail.com")
HEADERS = {"User-Agent": f"pubEbook/1.0 (personal local tool; contact: {CONTACT_EMAIL})"}
```

---

### IN-03: No test covers the case where a saved anchor URL fragment is included in the history card reader-link

**File:** `tests/test_history.py`
**Issue:** `test_history_card_reader_link_points_to_reader` (line 216) only checks that `/read/ebooks/jane-austen/pride-and-prejudice` appears in the response. The `client_with_history` fixture seeds `anchor_id=None`. There is no test verifying that when `anchor_id` is set, the history card reader-link includes `#<anchor_id>` in the href. The template renders `{{ book.anchor_id }}` (list.html line 28), which is the primary resume path — an un-exercised branch.
**Fix:** Add a fixture with `anchor_id="chapter-5"` and assert `#chapter-5` in the reader-link href.

---

_Reviewed: 2026-05-28T00:00:00Z_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
