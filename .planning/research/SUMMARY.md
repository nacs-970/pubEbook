# Project Research Summary

**Project:** pubEbook — personal public domain ebook recommendation webapp
**Domain:** Single-user local-server ebook discovery and reading tool
**Researched:** 2026-05-26
**Confidence:** HIGH (stack verified from primary sources; architecture confirmed via live SE fetches)

---

## Executive Summary

pubEbook is a personal local webapp for discovering and reading Standard Ebooks titles (~600 books) through a rate-learn-recommend loop. The canonical implementation pattern is: FastAPI + Jinja2 for server-rendered HTML, HTMX for partial updates without a JS build pipeline, SQLite for storage, and sentence-transformers (`all-MiniLM-L6-v2`) for content-based recommendation via semantic embeddings. The entire frontend is served as plain HTML with no Node.js toolchain.

**The single most important architectural decision:** Standard Ebooks provides a public single-page HTML rendering of every book (`/ebooks/{author}/{title}/text/single-page`) that is self-contained XHTML with embedded CSS and base64 images. This eliminates the need for any EPUB rendering library (epub.js is dormant; foliate-js is explicitly unstable). The reader is a thin proxy.

**Two blocking risks:**
1. SE OPDS feed requires Patron Circle auth (HTTP 401 confirmed) — catalog ingestion method must be prototyped before Phase 1 planning
2. Cold start — a recommendation engine with zero ratings is useless; seed-profile UI must ship alongside the engine, never after

---

## Recommended Stack

| Technology | Version | Role |
|------------|---------|------|
| FastAPI | 0.136.3 | Web framework — Pydantic validation, auto-docs, better DX than Flask |
| Jinja2 | bundled | Server-side HTML rendering — no frontend build step |
| HTMX | 2.0.4 (CDN) | Frontend interactivity — replaces JS fetch/DOM entirely |
| sqlite-utils | 3.39 | Database — Pythonic upsert/query, FTS, CLI for dev inspection |
| sentence-transformers | 5.5.1 | Recommendation engine — `all-MiniLM-L6-v2` (22MB, CPU-only) |
| httpx | 0.27+ | HTTP client — catalog scraping + SE HTML proxy |

**Avoid:** Django, React/Vue/Svelte, SQLAlchemy ORM, PostgreSQL, epub.js, foliate-js, any external embedding API, collaborative filtering libraries (Surprise, implicit, LightFM all require multiple users).

---

## Table Stakes Features (v1)

- Homepage recommendation — degrades to popular-books fallback at zero ratings
- Catalog browse — SE subject filter + 4 sort axes + "not yet read" toggle
- Book detail page — title, author, description, subjects, word count, reading ease, cover
- In-app HTML reader — proxy SE single-page HTML, strip chrome, inject reader CSS
- Reading progress persistence — chapter + stable anchor ID (not scroll percentage)
- Rating UI — thumbs up/down, triggered via rate-on-finish prompt at ~90% progress
- Reading history — exclude finished books from recommendations
- Content-based recommendation engine — semantic embeddings + subject similarity + scalar features
- Cold-start seed flow — "mark books you've enjoyed" bootstrap UI; ships with recommender

---

## Architecture Overview

**Six components:**

1. **Catalog Sync Worker** — scrapes SE HTML listings + individual book pages, upserts to SQLite, triggers similarity matrix recompute; runs on demand
2. **Metadata Store (SQLite)** — tables: `books`, `subjects`, `ratings`, `reading_history`, `similarity_cache`, `taste_profile`; WAL mode enabled from init
3. **Recommender Engine** — precomputed 600×600 cosine similarity matrix (1.4MB), taste vector as weighted sum of rated-book embeddings, popularity fallback for cold start
4. **Reader Proxy** — fetches SE single-page HTML on first access, caches to `data/book-cache/{slug}.html`, strips SE site chrome, serves through FastAPI
5. **Rating + History API** — `POST /api/rate`, `POST /api/history/progress`; writes DB and triggers taste vector rebuild
6. **Web Layer (FastAPI)** — HTTP routing, JSON API, Jinja2 templates, static assets

**Build order:**
1. DB schema (WAL mode, stable book ID, slug rename handling)
2. Catalog Sync Worker
3. Browse + book detail API + basic Jinja2 scaffolding
4a. Reader Proxy (parallel with 4b)
4b. Rating + History API (parallel with 4a)
5. Recommendation Engine + Seed UI (both in same phase — never split)
6. Homepage recommendation display

---

## Critical Pitfalls

1. **OPDS feed requires Patron Circle auth** — HTTP 401 confirmed. Prototype HTML scraping on 20 books and verify field completeness before writing production sync code.

2. **Cold start kills engagement** — Build seed-profile UI before or alongside the recommendation engine. Zero-rating state must show popularity fallback, not blank screen.

3. **TF-IDF degrades on small corpus** — Use semantic embeddings (`all-MiniLM-L6-v2`) as primary signal; SE subject tags as structured override. Pure TF-IDF on 600 Victorian-era descriptions collapses vocabulary distinctions.

4. **CSS isolation breaks SE reader** — SE chapter HTML uses relative CSS paths. Proxy server-side, rewrite CSS URLs, cache SE stylesheets locally. Test with poetry book + footnote-heavy book early.

5. **Reading position drift** — Scroll percentage breaks on resize. Store chapter + stable `id` attribute of last visible section element.

6. **Book slug renames lose history** — SE occasionally corrects slugs. Store stable identifier alongside slug. Never silently delete on sync.

7. **Feature creep abandons the project** — Out-of-scope list is load-bearing. Capture ideas in FUTURE.md, not the codebase.

---

## Roadmap Implications

**4 phases:**

| Phase | Goal | Key constraint |
|-------|------|----------------|
| 1. Foundation | DB schema + catalog sync + browse/detail | Nothing else possible without books in DB |
| 2. Reading Loop | SE HTML reader proxy + progress + ratings | Prerequisite for testing rec engine end-to-end |
| 3. Recommendations | Embedding engine + cold-start seed + homepage | Seed UI ships here, never after |
| 4. Polish | Differentiators + stats | Purely additive; all reuse existing components |

**Research flags:**
- Phase 1: Catalog ingestion prototype needed before planning (OPDS vs HTML scraping vs GitHub API)
- Phase 3: Embedding weight tuning needs smell-test harness (rate 10 books, validate top-10 recs)
- Phases 2 & 4: Standard patterns, skip research-phase

---

## Open Questions

1. **Catalog ingestion method (highest priority):** Does HTML scraping return long descriptions + LCSH subjects needed for embedding quality? Prototype on 20 books before committing.
2. **SE OPDS with patron membership:** Does minimum donation unlock the feed? Worth checking before ruling it out.
3. **SE single-page HTML coverage:** Verified for prose novels. Confirm for poetry collections, multi-volume works, and translated texts.
4. **EPUB content.opf for LCSH subjects:** May improve recommendation quality vs page-scraped tags. Try without first; add EPUB parsing only if recs feel flat.

---

*Research completed: 2026-05-26 | Ready for requirements: yes*
