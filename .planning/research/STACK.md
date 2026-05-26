# Technology Stack

**Project:** pubEbook — personal public domain ebook recommendation webapp
**Researched:** 2026-05-26

---

## Recommended Stack

### Web Framework

**FastAPI 0.136.x**

Use FastAPI with Jinja2 templates (not pure API mode). It renders server-side HTML pages + returns HTML fragments for HTMX partial updates. The `Jinja2Templates` + `TemplateResponse` pattern is first-class in FastAPI and well-documented.

Why FastAPI over Flask: automatic request validation via Python type hints, built-in Swagger UI for inspecting the API during development, and `uvicorn` hot-reload is faster to iterate on. The async support is not needed here (single user, no concurrent load), but the DX is better — type-checked route params and Pydantic models for request bodies catch bugs early with no extra tooling.

Why not Flask: Flask 3.x works fine, but it requires more boilerplate for the same result. The main Flask advantage — "simpler for beginners" — is not relevant here.

Why not Django: ORM, admin, auth, migrations, signals — all overhead with zero payoff for a single-user local tool.

```bash
pip install fastapi[standard]  # includes uvicorn, jinja2, python-multipart
```

Version: `0.136.3` (current as of May 2026)

Confidence: HIGH — verified current version from PyPI, official docs confirm Jinja2 template support.

---

### Frontend Layer

**HTMX 2.0 + Jinja2 templates (no JS build step)**

Serve full-page HTML from FastAPI/Jinja2. Use HTMX attributes for partial page updates (loading recommendations, submitting ratings, updating reading progress) without writing JavaScript. No React, no Vue, no build pipeline.

The "FastAPI + HTMX + Jinja2" combination has become the standard 2025 pattern for server-rendered Python webapps. It eliminates `node_modules`, eliminates a build step, and the entire frontend is plain HTML files. For a personal tool this is the right call — no framework overhead, nothing to maintain.

Add Alpine.js (15KB) for any small client-side interactivity that HTMX cannot handle (reader progress bar, keyboard shortcuts). Nothing heavier than that.

What NOT to use:
- React/Next.js: Massive build chain, unnecessary for a local personal tool with no concurrent users
- Vue/Svelte: Same problem — build pipeline complexity buys nothing here
- Plain HTML + vanilla JS only: Fine, but HTMX's `hx-get`/`hx-post` attributes eliminate the fetch/DOM manipulation boilerplate for free

```html
<script src="https://unpkg.com/htmx.org@2.0.4"></script>
```

Version: HTMX `2.0.4` (current)

Confidence: HIGH — Context7 verified, widely used with FastAPI.

---

### Database

**SQLite via sqlite-utils 3.39**

SQLite is correct. It is a single file, zero configuration, ships with Python's standard library (`sqlite3`), and handles 600-book catalogs with trivial performance.

Use `sqlite-utils` (Simon Willison's library) as the Python interface layer rather than raw `sqlite3` or SQLAlchemy. It provides Pythonic insert/query/upsert on dicts, full-text search configuration, and a CLI for inspecting the database during development. No ORM overhead, no migration framework needed.

Schema will be simple: `books`, `ratings`, `reading_progress`, `embeddings_cache` — four tables at most. No need for SQLAlchemy's relationship machinery.

What NOT to use:
- PostgreSQL / MySQL: Deployment overhead for no benefit
- SQLAlchemy ORM: Correct for multi-model production apps; over-engineered here
- Raw `sqlite3` only: Works, but sqlite-utils adds enough convenience (upsert, FTS, CLI) to justify the dependency

```bash
pip install sqlite-utils
```

Version: `3.39` (current)

Confidence: HIGH — sqlite-utils is a mature, actively maintained library from a known author; sqlite is the obvious single-user local choice.

---

### Recommendation Engine

**sentence-transformers 5.5.x with `all-MiniLM-L6-v2`**

Content-based filtering is the only viable approach for a single user. The catalog has ~600 books with rich metadata: titles, long descriptions, SE subject tags (19 categories), LCSH subjects, authors, word count, reading ease scores.

Use `sentence-transformers` with `all-MiniLM-L6-v2` to embed the concatenated metadata (title + description + subjects) into 384-dimensional vectors. Store embeddings in the SQLite DB (as JSON blobs, or use `sqlite-vec` extension). At inference time, build a taste profile vector by averaging the user's liked-book embeddings (weighted by rating), then rank all 600 books by cosine similarity.

Why sentence-transformers over scikit-learn TF-IDF:
- TF-IDF is purely keyword-based — "adventure" in a description matches "Adventure" subject tag but misses semantic neighbors like "journey" or "quest"
- For book descriptions and subject metadata, semantic embeddings are materially better at capturing similarity (a mystery novel set in ancient Rome and one set in 1920s Paris are far more similar to each other than TF-IDF on their word overlap would suggest)
- `all-MiniLM-L6-v2` is only 22MB, runs in ~50ms on CPU for 600 books, and requires no GPU
- The model downloads once on first use and is cached locally

The cold start problem (no ratings yet) is real but solvable: provide a seed-ratings screen where the user picks from 20-30 well-known public domain titles to bootstrap the taste profile. This is listed as a project requirement.

Why NOT these alternatives:
- **scikit-learn TF-IDF + cosine**: Still useful as a fallback or hybrid signal, but inferior for semantic similarity on book metadata. Use it only as a supplement if sentence-transformers feels too heavy.
- **Surprise (SVD, KNN)**: Requires a user-item ratings matrix with multiple users — impossible with a single user.
- **implicit (ALS)**: Designed for implicit feedback (views, clicks) with multiple users — not applicable.
- **LightFM**: Hybrid collaborative-content model — requires multiple users for the collaborative component to work.
- **OpenAI/external embeddings API**: Network call, rate limit, cost, privacy exposure — all unacceptable for a local personal tool.

```bash
pip install sentence-transformers
```

Version: `5.5.1` (current as of May 2026)

Confidence: HIGH — verified from PyPI, Context7 confirmed API, semantics > TF-IDF for this use case.

---

### Ebook Rendering

**Proxy Standard Ebooks HTML directly — no EPUB library needed**

This is the most important stack finding. Standard Ebooks serves each book as structured XHTML at predictable URLs:
- Table of contents: `https://standardebooks.org/ebooks/{author}/{title}/text`
- Individual chapters: `https://standardebooks.org/ebooks/{author}/{title}/text/chapter-{n}`

The HTML is semantic EPUB-marked-up XHTML with no JavaScript and a single external stylesheet (`/css/web.css`). This means the correct reader approach is:

1. **Proxy the SE chapter HTML through FastAPI** — fetch the chapter from standardebooks.org, strip the SE site chrome (nav, header, footer), inject your own reader CSS and navigation controls, and return it as part of your own page layout.
2. **Store the book identifier** (the SE URL slug, e.g. `jane-austen/pride-and-prejudice`) in the database, not the full EPUB.
3. **Track progress** as chapter number + scroll position, stored in SQLite and restored via a small JS snippet on page load.

This approach requires no EPUB parsing library, no file storage of books (they stay on standardebooks.org servers), and the reading experience is clean semantic HTML you control completely.

For offline/cached reading (nice-to-have, not MVP): download the EPUB, unzip it (EPUB is a ZIP), extract the XHTML files, and serve them locally from FastAPI `StaticFiles`. Python's built-in `zipfile` handles this with no extra dependencies.

What NOT to use:
- **epub.js**: No longer actively maintained (last real activity 2022-2023), documented instability issues in v0.3 issue tracker.
- **foliate-js**: Actively maintained but explicitly "not stable, expect API to break at any time" per their own README. No formal releases published.
- **Calibre as a library**: Heavyweight, GPL-licensed, designed for format conversion not web reading.
- **A full EPUB JS renderer**: Unnecessary when SE already publishes clean HTML — this would add complexity with no benefit.

Confidence: HIGH — verified by fetching actual SE chapter HTML (confirmed: complete XHTML document, semantic structure, single external stylesheet, prev/next chapter navigation links, no JavaScript).

---

### Standard Ebooks Data Access

**OPDS feed for catalog sync (requires SE Patrons Circle), or GitHub API as fallback**

The ideal data source is the SE OPDS 1.2 feed at `https://standardebooks.org/feeds/opds`. It is an Atom-based feed exposing title, author, description, subjects, download links (epub, azw3), and cover images. However, the full catalog OPDS feed requires SE Patrons Circle membership — the public-facing feed only shows new releases.

**Practical approach for catalog bootstrap:**

Option A (recommended): Parse the SE website's book listing pages. The SE website (`standardebooks.org/ebooks`) is structured HTML with predictable patterns. Scrape it once at setup time to build the local catalog. Metadata (subjects, descriptions, word counts) is on each book's detail page.

Option B: Use the SE GitHub organization. Each book has a repository (e.g., `github.com/standardebooks/jane-austen_pride-and-prejudice`) containing a `src/epub/content.opf` file with all metadata in OPF/XML format. The GitHub API allows listing all repos for an org and fetching individual files. This is programmatic but slower (600 API calls or use bulk archive).

Option C: Become a Patrons Circle member ($10+/month) to unlock the full OPDS feed and bulk downloads. This is the cleanest solution if the user supports SE financially.

Regardless of ingestion method, the metadata to extract is:
- SE subject tags (19 categories — Adventure, Fiction, Mystery, etc.)
- LCSH subjects (granular tags — e.g., "Domestic fiction", "England — Social life — 19th century")
- Title, author(s), description (short + long)
- Word count, Flesch reading ease score
- SE URL slug (used as the reading URL and database identifier)

Confidence: MEDIUM — OPDS auth requirement verified by direct fetch attempt (HTTP 401). GitHub approach and scraping approach are inference from SE's published structure; exact scraping implementation needs to be validated in Phase 1.

---

## Full Stack Summary

| Layer | Technology | Version | Install |
|-------|-----------|---------|---------|
| Web framework | FastAPI | 0.136.3 | `pip install fastapi[standard]` |
| Templates | Jinja2 | (bundled with FastAPI) | — |
| Frontend interactivity | HTMX | 2.0.4 | CDN or `pip install htmx` |
| Database interface | sqlite-utils | 3.39 | `pip install sqlite-utils` |
| Recommendation | sentence-transformers | 5.5.1 | `pip install sentence-transformers` |
| Embedding model | all-MiniLM-L6-v2 | (downloaded on first use) | — |
| EPUB parsing (offline mode) | Python stdlib zipfile | builtin | — |
| HTTP client (catalog sync) | httpx | 0.27+ | `pip install httpx` |

### What NOT to Use (and Why)

| Technology | Reason to Avoid |
|-----------|----------------|
| Django | ORM, auth, migrations — all overhead for single-user local tool |
| Flask | Works, but FastAPI has better DX for this project with no tradeoff |
| React / Vue / Svelte | Build pipeline complexity; unnecessary for personal tool |
| SQLAlchemy ORM | Over-engineered for a 4-table local schema |
| PostgreSQL / MySQL | Deployment overhead; SQLite is correct here |
| Surprise / implicit / LightFM | All require multiple users; content-based is the right approach |
| epub.js | Effectively unmaintained; not needed given SE's HTML serving |
| foliate-js | Explicitly "not stable, API changes at any time" per their README |
| OpenAI embeddings API | Network dependency, cost, privacy exposure on personal tool |
| Bulk EPUB storage | SE serves HTML at stable URLs; no need to store files locally |

---

## Installation

```bash
# Core
pip install fastapi[standard] sqlite-utils sentence-transformers httpx

# Dev utilities
pip install pytest httpx  # httpx doubles as test client for FastAPI
```

---

## Sources

- FastAPI official docs: https://fastapi.tiangolo.com/advanced/templates/ (Jinja2 support confirmed)
- FastAPI GitHub Context7: `/fastapi/fastapi` (version 0.136.3 from PyPI)
- HTMX + FastAPI pattern: https://testdriven.io/blog/fastapi-htmx/
- sentence-transformers `all-MiniLM-L6-v2`: https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2
- sentence-transformers Context7: `/huggingface/sentence-transformers` (version 5.5.1 from PyPI)
- sqlite-utils Context7: `/simonw/sqlite-utils` (version 3.39 from PyPI)
- SE HTML structure: verified by fetching https://standardebooks.org/ebooks/jane-austen/pride-and-prejudice/text/chapter-1 (complete XHTML, semantic structure, single external stylesheet)
- SE OPDS feed: direct fetch attempt at `https://standardebooks.org/opds` returned HTTP 401 (auth required)
- SE feeds page: https://standardebooks.org/feeds (confirmed: full catalog requires Patrons Circle)
- foliate-js README: https://github.com/johnfactotum/foliate-js ("not stable, expect it to break")
- epub.js maintenance: https://github.com/futurepress/epub.js (confirmed inactive)
- SE metadata fields: https://standardebooks.org/manual/1.0.0/9-metadata (19 SE subject categories, LCSH subjects, long description, word count, reading ease confirmed)
- scikit-learn version 1.8.0 from PyPI
