# pubEbook

<!-- GSD:project-start source:PROJECT.md -->
## Project

**pubEbook** — personal local-server webapp for discovering and reading public domain books from the Standard Ebooks catalog (~600 titles).

Core loop: rate books → system learns taste → recommend next books. Open the app, get a taste-matched recommendation, read in-app.

- Single user, no auth, runs on localhost only
- Standard Ebooks source only (quality constraint)
- Python backend, FastAPI framework

See `.planning/PROJECT.md` for full context, requirements, and decisions.
<!-- GSD:project-end -->

<!-- GSD:stack-start source:STACK.md -->
## Technology Stack

- **FastAPI 0.136.3** — web framework (Pydantic validation, auto-docs)
- **Jinja2** — server-side HTML templates (no frontend build step)
- **HTMX 2.0.4** — frontend interactivity via CDN (replaces JS fetch/DOM)
- **SQLite + sqlite-utils 3.39** — database (WAL mode, no ORM)
- **sentence-transformers 5.5.1** — recommendation engine (`all-MiniLM-L6-v2`, 22MB, CPU-only)
- **httpx 0.27+** — HTTP client for SE catalog scraping and HTML proxy

**Avoid:** Django, React/Vue/Svelte, SQLAlchemy ORM, PostgreSQL, epub.js, foliate-js, external embedding APIs, collaborative filtering libs (Surprise/implicit/LightFM require multiple users).

See `.planning/research/STACK.md` for full rationale.
<!-- GSD:stack-end -->

<!-- GSD:conventions-start source:CONVENTIONS.md -->
## Conventions

Conventions not yet established. Will populate as patterns emerge during development.
<!-- GSD:conventions-end -->

<!-- GSD:architecture-start source:ARCHITECTURE.md -->
## Architecture

Six components (monolithic Python process, no microservices):

1. **Catalog Sync Worker** — scrapes SE HTML listings, upserts to SQLite, triggers similarity recompute
2. **Metadata Store (SQLite)** — tables: `books`, `subjects`, `ratings`, `reading_history`, `similarity_cache`, `taste_profile`; WAL mode
3. **Recommender Engine** — precomputed 600×600 cosine similarity matrix, taste vector as weighted sum of rated-book embeddings
4. **Reader Proxy** — fetches SE `/ebooks/{author}/{title}/text/single-page` (self-contained XHTML), caches locally, strips SE chrome
5. **Rating + History API** — writes DB, triggers taste vector rebuild
6. **Web Layer (FastAPI)** — routes, JSON API, Jinja2 templates, static assets

**Key constraint:** SE single-page HTML is public and self-contained (embedded CSS + base64 images). No EPUB rendering needed.
**Key constraint:** SE OPDS feed requires Patron auth. Use HTML scraping or GitHub API for catalog ingestion.

See `.planning/research/ARCHITECTURE.md` for component boundaries and build order.
<!-- GSD:architecture-end -->

<!-- GSD:skills-start source:skills/ -->
## Project Skills

No project skills found. Add skills to `.claude/skills/` with a `SKILL.md` index file.
<!-- GSD:skills-end -->

<!-- GSD:workflow-start source:GSD defaults -->
## GSD Workflow Enforcement

Before using Edit, Write, or other file-changing tools, start work through a GSD command so planning artifacts and execution context stay in sync.

Use these entry points:
- `/gsd:quick` for small fixes, doc updates, and ad-hoc tasks
- `/gsd:debug` for investigation and bug fixing
- `/gsd:execute-phase` for planned phase work

Do not make direct repo edits outside a GSD workflow unless the user explicitly asks to bypass it.
<!-- GSD:workflow-end -->

<!-- GSD:profile-start -->
## Developer Profile

> Profile not yet configured. Run `/gsd:profile-user` to generate your developer profile.
> This section is managed by `generate-claude-profile` — do not edit manually.
<!-- GSD:profile-end -->
