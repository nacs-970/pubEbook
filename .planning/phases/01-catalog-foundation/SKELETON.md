# Walking Skeleton: pubEbook

**Created:** 2026-05-26 (Phase 1, Plan 01)
**Status:** Architectural contract — subsequent phases build on these decisions without renegotiating them.

This document records the architectural decisions baked into the Phase 1 Walking Skeleton: the thinnest end-to-end slice that proves the full stack (scrape → SQLite → FastAPI → Jinja2 → browser). Later plans and phases extend this skeleton; they do not redesign it.

---

## Stack (locked)

| Layer | Choice | Version | Notes |
|-------|--------|---------|-------|
| Language | Python | 3.14.5 | System interpreter is Arch externally-managed — DO NOT install into it |
| Env / package manager | `uv` | 0.11.x | Project-local venv at `.venv/`; all installs go here |
| Web framework | FastAPI | 0.136.3 | Includes native SSE (`fastapi.sse`); no `sse-starlette` |
| ASGI server | uvicorn | 0.48.x | Bundled with `fastapi[standard]`; dev run `uvicorn main:app --reload` |
| Templates | Jinja2 | 3.1.x | Server-side render, no frontend build step |
| Frontend interactivity | HTMX | 2.0.4 | CDN: `https://unpkg.com/htmx.org@2.0.4` |
| SSE extension | htmx-ext-sse | 2.2.4 | CDN, loaded AFTER htmx core (HTMX 2.x removed built-in SSE) |
| Text layout (scaffold) | @chenglou/pretext | 0.0.7 | CDN scaffold only per D-18; zero runtime calls in Phase 1 |
| Database | SQLite via sqlite-utils | 3.39 | WAL mode, single file `data/pubebook.db` |
| HTTP client | httpx | 0.28.1 | Async; install as plain `httpx` (NO `[asyncio]` extra — it does not exist) |
| HTML parsing | beautifulsoup4 + lxml | 4.14.3 / 6.1.1 | `BeautifulSoup(html, "lxml")` |

**Install command (project-local venv):**
```bash
uv venv .venv --python 3.14
uv pip install --python .venv/bin/python "fastapi[standard]" sqlite-utils httpx beautifulsoup4 lxml
```

> Verified 2026-05-26: all packages resolve and install cleanly into a `uv venv` on Python 3.14.5. RESEARCH.md claimed they were already installed system-wide — they are NOT (`sqlite-utils` and `httpx` were absent). The venv is the source of truth.

---

## Directory Layout (locked)

```
pubEbook/
├── .venv/                  # uv-managed virtualenv (gitignored)
├── pyproject.toml          # project metadata + dependency list
├── .gitignore              # ignores .venv/, data/, __pycache__/
├── main.py                 # FastAPI app, lifespan (DB init), StaticFiles mount, router includes
├── config.py               # DB path, SE_SUBJECTS (19), SE_SUBJECT_LABELS, VALID_SORT_VALUES, SORT_COLUMN_MAP, PER_PAGE
├── db/
│   ├── __init__.py
│   ├── schema.py           # init_schema(db): books, subjects, reading_history, settings tables + indexes
│   └── queries.py          # get_books(), get_book(), count helpers (Plan 03+)
├── scraper/
│   ├── __init__.py
│   ├── catalog.py          # listing-page scrape (Plan 01 seed: 1 book; Plan 02: full paginated)
│   └── detail.py           # detail-page metadata extraction
├── routes/
│   ├── __init__.py
│   ├── books.py            # /books, /books/{slug}
│   ├── sync.py             # /sync/start, /sync/stream/{id} (Plan 02)
│   └── settings.py         # /settings (Plan 04)
├── templates/
│   ├── base.html           # nav, CDN scripts (htmx, htmx-ext-sse, pretext)
│   └── books/
│       ├── list.html       # full page: chips + grid + pagination (Plan 03)
│       ├── list_partial.html  # HTMX swap target: grid + pagination
│       └── detail.html     # hero layout (Plan 04)
├── static/
│   └── css/
│       └── app.css         # editorial CSS (palette, grid, chips, hero) per UI-SPEC
└── data/
    └── pubebook.db         # SQLite (gitignored)
```

---

## Architectural Decisions (locked)

1. **DB access via `app.state.db`.** A single `sqlite_utils.Database` is created in the FastAPI `lifespan` startup, schema-initialised, and stored on `app.state.db`. Routes read it via `request.app.state.db`. No per-request connection creation.

2. **Full schema created in Phase 1, not just Phase 1 tables.** `init_schema()` creates `books`, `subjects`, `reading_history`, and `settings` now (per ARCHITECTURE.md). This avoids a Phase 2 migration. CAT-04 "hide read" filters via `LEFT JOIN reading_history` — there is NO `read` flag on `books`.

3. **Primary key on `books.slug`.** SE path slug (e.g. `/ebooks/jane-austen/pride-and-prejudice`) is the natural key. Re-sync uses `upsert(pk="slug")`. `fetched_at` (ISO datetime) supports resume-sync (D-07).

4. **Sync is a shared async function.** `run_catalog_sync()` (Plan 02) is callable from both the HTTP endpoint (`POST /sync/start`) and a CLI entrypoint (`python -m ...`), satisfying D-05. It NEVER calls `time.sleep()` — always `await asyncio.sleep(1.0)`.

5. **HTMX partial vs full render via `HX-Request` header.** Routes that serve both a full page and an HTMX swap target check the `HX-Request` header and return `list_partial.html` vs `list.html`.

6. **pretext is scaffold-only in Phase 1.** The CDN `<script>` tag is in `base.html` per D-18, but no `prepare()`/`layout()` calls exist until Phase 2 (reader pane).

7. **Subject source of truth is `config.SE_SUBJECTS`** — exactly 19 entries (not ~30). UI and queries reference this list, never a hardcoded count.

8. **Dev deployment = `uvicorn main:app --reload`** from the project root with the venv active. No production server config in Phase 1 (localhost personal tool).

---

## What the skeleton proves (Plan 01 acceptance)

After Plan 01, with the venv active and `uvicorn main:app` running:
- `GET /` redirects to `/books`
- `GET /books` returns HTTP 200 and renders at least one real Standard Ebooks book card (cover + title + author) that was scraped from a live SE detail page and written to `data/pubebook.db`
- The DB file exists, is in WAL mode, and contains all four tables
- An end-to-end test asserts the seeded book's title appears in the `/books` HTML

This is the thinnest slice that exercises every layer. Plan 02 expands the seed into a full ~1,488-book sync.
