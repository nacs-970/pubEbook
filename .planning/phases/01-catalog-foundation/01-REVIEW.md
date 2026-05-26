---
phase: 01-catalog-foundation
reviewed: 2026-05-27T00:00:00Z
depth: standard
files_reviewed: 22
files_reviewed_list:
  - config.py
  - main.py
  - db/queries.py
  - db/schema.py
  - routes/books.py
  - routes/settings.py
  - routes/sync.py
  - scraper/catalog.py
  - scraper/detail.py
  - scraper/sync.py
  - static/css/app.css
  - templates/base.html
  - templates/books/detail.html
  - templates/books/detail_stub.html
  - templates/books/list.html
  - templates/books/list_partial.html
  - templates/settings/index.html
  - templates/sync/log.html
  - templates/sync/log_partial.html
  - tests/test_browse.py
  - tests/test_detail.py
  - tests/test_skeleton.py
  - tests/test_sync.py
findings:
  critical: 3
  warning: 5
  info: 2
  total: 10
status: issues_found
---

# Phase 01: Code Review Report

**Reviewed:** 2026-05-27
**Depth:** standard
**Files Reviewed:** 22
**Status:** issues_found

## Summary

Reviewed the full Phase 01 catalog foundation: FastAPI app entry point, SQLite schema and queries, four route modules, two scraper modules, Jinja2 templates, CSS, and all four test files.

The security-sensitive paths are sound: the ORDER BY allowlist + `SORT_COLUMN_MAP` indirection correctly prevents SQL injection; the slug lookup is fully parameterized; SSE queue isolation per `task_id` is correctly implemented with per-request `asyncio.Queue` creation inside the handler.

Three correctness bugs are present. Two produce wrong data silently on every sync (sort direction, subject case mismatch), and one means manual syncs never clear the auto-sync timer. Five warnings cover missing cleanup, a silent exception swallow, concurrency, an uncaught ValueError, and a test env-var leak.

---

## Critical Issues

### CR-01: Sort direction wrong for "Easiest to read" and "Newest" — always ascending

**File:** `db/queries.py:138`

**Issue:** The `ORDER BY b.{sort_column}` clause is always ascending. Two UI labels promise the opposite order:
- `reading-ease` label is "Easiest to read" (UI: `templates/books/list.html:61`). Flesch reading ease is scored higher for easier text, so ascending order delivers *hardest-first*.
- `pub_date` label is "Newest" (UI: `templates/books/list.html:63`). Ascending order delivers *oldest-first*.

The test suite codifies the bug: `test_sort_reading_ease` and `test_sort_pub_date` in `tests/test_browse.py:100-119` both assert `sorted(scores)` / `sorted(dates)` (ascending), which is the wrong direction for those two sort modes. The tests pass, but they validate incorrect behavior.

**Fix:** Add a `DESC` suffix for columns where larger values are "better first":

```python
# config.py
SORT_DIRECTION_MAP = {
    "popularity": "ASC",
    "reading-ease": "DESC",   # higher ease = easier → show easiest first
    "length": "ASC",          # lower word_count = shorter → show shortest first
    "pub_date": "DESC",       # most recent pub_date first
    "title": "ASC",
}
```

Then in `db/queries.py`:

```python
# import SORT_DIRECTION_MAP from config
sort_direction = SORT_DIRECTION_MAP[validated_sort]
data_sql = f"""
    ...
    ORDER BY b.{sort_column} {sort_direction}
    ...
"""
```

Update `test_sort_reading_ease` to assert `list(reversed(sorted(scores)))` and `test_sort_pub_date` to assert `list(reversed(sorted(dates)))`.

---

### CR-02: Subjects scraped as display text ("Fiction") never match stored slugs ("fiction") — filter always returns 0 results

**File:** `scraper/detail.py:67`

**Issue:** The scraper extracts subjects by calling `a.get_text(strip=True)` on the `<ul class="tags">` anchors. The SE HTML uses title-cased display text — the project research notes confirm this pattern: `<a href="/subjects/{subject}">` with values like "Fiction", "Adventure", "Science Fiction" (`.planning/research/ARCHITECTURE.md:245`). The test fixture in `tests/test_sync.py:71-74` reproduces the real format: `<a href="/subjects/fiction">Fiction</a>`.

The subjects table stores whatever the scraper returns, so a real sync populates subjects with "Fiction", "Romance", etc. The browse query in `db/queries.py:93-98` then filters `WHERE subject IN (?)` using the URL chip values — which come from `config.py:SE_SUBJECTS` as lowercase slugs ("fiction"). SQLite's default collation is BINARY (case-sensitive), so `WHERE subject IN ('fiction')` never matches the stored "Fiction". Every subject chip click returns 0 results on a real synced database.

Unit tests (`tests/test_browse.py:149-150`) insert subjects as lowercase directly, bypassing the scraper, so the tests pass while masking the production bug.

**Fix:** Extract the slug from the anchor's `href` attribute instead of the display text:

```python
# scraper/detail.py:66-67
if tags_ul:
    subjects = [
        a["href"].rsplit("/", 1)[-1]   # e.g. "/subjects/science-fiction" → "science-fiction"
        for a in tags_ul.find_all("a", href=True)
    ]
```

This produces lowercase slugs ("fiction", "science-fiction") that match `SE_SUBJECTS` and the filter query's bound parameters.

---

### CR-03: Manual sync via POST `/sync/start` never updates `last_synced_at`

**File:** `routes/sync.py:48`

**Issue:** `background_tasks.add_task(run_catalog_sync, queue, db)` invokes the sync worker directly. The `last_synced_at` settings key is only updated in the `_run_and_record` wrapper inside `main.py:80-93`, which is used exclusively for the auto-sync path at startup.

Consequence: after a user manually triggers a sync from the UI, `last_synced_at` remains at its previous value (or `None`). On the next application restart, `main.py:64-74` computes `overdue=True` again and enqueues another auto-sync, even though a full sync just completed. Over repeated restarts this results in redundant full syncs (each ~25 minutes at 1 req/s for ~1,488 books).

**Fix:** Wrap the manual sync call in a coroutine that updates the setting on completion, matching the lifespan pattern:

```python
# routes/sync.py
async def _sync_and_record(queue: asyncio.Queue, db) -> None:
    await run_catalog_sync(queue, db)
    db["settings"].upsert(
        {"key": "last_synced_at", "value": datetime.now(timezone.utc).isoformat()},
        pk="key",
    )

@router.post("/sync/start", response_class=HTMLResponse)
async def start_sync(request: Request, background_tasks: BackgroundTasks) -> HTMLResponse:
    task_id = str(uuid.uuid4())
    queue: asyncio.Queue = asyncio.Queue()
    sync_queues[task_id] = queue
    db = request.app.state.db
    background_tasks.add_task(_sync_and_record, queue, db)
    ...
```

Add `from datetime import datetime, timezone` to the imports.

---

## Warnings

### WR-01: `sync_queues` dict leaks entries when SSE client never connects

**File:** `routes/sync.py:30, 83`

**Issue:** `sync_queues` is a module-level dict. An entry is added in `start_sync` (line 46) and removed via `sync_queues.pop(task_id, None)` only when `queue.get()` yields the `None` sentinel (line 83). If the browser navigates away before connecting to `/sync/stream/{task_id}`, or if the SSE client disconnects before `run_catalog_sync` puts the sentinel, the dict entry is never removed. The queue object and its contents accumulate for the lifetime of the process.

For a personal single-user app the practical impact is low, but the sentinel put in `run_catalog_sync` when `max_books` is hit (line 182) also competes with the stream consumer not being present. A process running many manual syncs without connected clients grows unboundedly.

**Fix:** Add a cleanup path when the stream generator exits without seeing the sentinel (e.g., via `try/finally`):

```python
@router.get("/sync/stream/{task_id}", response_class=EventSourceResponse)
async def sync_stream(task_id: str):
    queue = sync_queues.get(task_id)
    if not queue:
        yield ServerSentEvent(...)
        return
    try:
        while True:
            msg = await queue.get()
            if msg is None:
                yield ServerSentEvent(raw_data="<p ...>Sync complete.</p>", event="log")
                yield ServerSentEvent(raw_data="", event="sync-done")
                break
            ...
    finally:
        sync_queues.pop(task_id, None)
```

---

### WR-02: Bare `except Exception: pass` silently swallows all auto-sync startup errors

**File:** `main.py:96-98`

**Issue:** The entire auto-sync overdue-check is wrapped in a bare `except Exception: pass`. While the intent (never block app boot) is correct, this also silently ignores logic errors in the check itself. In particular, `int(get_setting(db, "auto_sync_days", "7"))` at line 60 raises `ValueError` if the settings value is non-numeric (e.g., corrupted). The exception is swallowed and `overdue` is never set, so auto-sync is silently disabled with no log entry.

**Fix:** At minimum, log the exception so silent failures are diagnosable:

```python
except Exception as exc:
    # Never let a startup-check failure block the app from booting.
    import logging
    logging.getLogger(__name__).warning(
        "Auto-sync startup check failed (non-fatal): %s", exc
    )
```

---

### WR-03: Concurrent manual syncs allowed — two background tasks hit SE.org simultaneously

**File:** `routes/sync.py:33-54`

**Issue:** Each POST to `/sync/start` unconditionally creates a new `asyncio.Queue` and schedules `run_catalog_sync` as a background task. Nothing prevents two concurrent requests from spawning two full sync workers at the same time. Both workers call `await asyncio.sleep(1.0)` between detail-page fetches, but they interleave, effectively halving the inter-request gap to ~0.5 s per worker. The research notes mandate polite rate limiting (RESEARCH Pitfall 2, `scraper/sync.py:178`).

**Fix:** Track whether a sync is in progress and reject duplicate start requests:

```python
_sync_running: bool = False

@router.post("/sync/start", response_class=HTMLResponse)
async def start_sync(request: Request, background_tasks: BackgroundTasks) -> HTMLResponse:
    global _sync_running
    if _sync_running:
        return HTMLResponse("<p>Sync already in progress.</p>", status_code=409)
    _sync_running = True
    ...
    # In the background task wrapper, set _sync_running = False when done.
```

---

### WR-04: `scraper/detail.py` can raise `ValueError` on malformed HTML — contradicts "never raises" contract

**File:** `scraper/detail.py:39, 61`

**Issue:** The module docstring (line 18-29) states the function "never raises on missing data." Two paths violate this:

1. Line 39: `int(word_count_tag.get("content"))` — if the `content` attribute exists but contains non-numeric text (e.g., `content="unknown"`), `int()` raises `ValueError`. The guard `if word_count_tag` only ensures the tag exists, not that its content is a valid integer.
2. Line 61: `float(m.group(1))` — `re.search(r"reading ease of ([\d.]+)", ...)` only matches digit/dot characters, which is safe for the match group itself; this path is lower risk but still warrants a note.

When the scraper is called from `scraper/sync.py:150`, an unhandled `ValueError` would propagate up through `run_catalog_sync`, putting no sentinel on the queue and leaving the SSE stream hanging indefinitely.

**Fix:**

```python
# scraper/detail.py:38-39
word_count = None
if word_count_tag:
    try:
        word_count = int(word_count_tag.get("content", ""))
    except (ValueError, TypeError):
        pass
```

---

### WR-05: `make_temp_db` in `tests/test_sync.py` sets `os.environ` directly — env var leaks across test sessions

**File:** `tests/test_sync.py:84-85`

**Issue:** The `make_temp_db` helper sets `os.environ["PUBEBOOK_DATA_DIR"]` directly without using `monkeypatch`. This env var is never restored after the test, so any test that imports `config` after this one (in the same process) inherits the stale temp path, which may no longer exist. The other test files use `monkeypatch.setenv` correctly.

**Fix:**

```python
def make_temp_db(tmp_path: Path, monkeypatch):
    """Create an isolated SQLite DB for testing."""
    monkeypatch.setenv("PUBEBOOK_DATA_DIR", str(tmp_path))
    ...
```

Pass `monkeypatch` from the test function signature (add it as a parameter to each test that calls `make_temp_db`).

---

## Info

### IN-01: SSE log lines interpolate unsanitized scraper output into raw HTML

**File:** `routes/sync.py:88`

**Issue:** `raw_data=f"<p class='sync-log__line'>[{ts}] {msg}</p>"` interpolates `msg` directly into HTML without escaping. `msg` originates from `scraper/sync.py:176`: `f"Syncing: {title} ({total_synced}/{total_estimate})"`, where `title` is scraped from SE.org. Standard Ebooks is a trusted source and unlikely to serve malicious titles, but a book title containing `<`, `>`, or `'` (e.g., "Alice's Adventures in Wonderland") would break the HTML structure of the log line.

**Fix:** Escape the message before interpolation:

```python
from html import escape
...
raw_data=f"<p class='sync-log__line'>[{ts}] {escape(msg)}</p>",
```

---

### IN-02: `detail_stub.html` is a dead template — superseded by `detail.html`

**File:** `templates/books/detail_stub.html`

**Issue:** `templates/books/detail_stub.html` is the walking-skeleton stub template that was replaced by `templates/books/detail.html` in Plan 04. The stub is no longer referenced by any route. Keeping it creates ambiguity about which template is canonical.

**Fix:** Remove `templates/books/detail_stub.html` from the repository.

---

_Reviewed: 2026-05-27_
_Reviewer: Claude (gsd-code-reviewer)_
_Depth: standard_
