# Architecture Patterns

**Domain:** Personal single-user ebook recommendation webapp
**Researched:** 2026-05-26

---

## Recommended Architecture

```
┌──────────────────────────────────────────────────────────────────┐
│                        Browser (Frontend)                        │
│  [ Recommendation UI ] [ Reader View ] [ Rating Widget ]         │
│  [ History / Progress ] [ Seed/Bootstrap UI ]                    │
└────────────────────────────┬─────────────────────────────────────┘
                             │ HTTP (JSON API + static assets)
┌────────────────────────────▼─────────────────────────────────────┐
│                     Python Web Layer (FastAPI)                   │
│  Routes: /api/books  /api/recommend  /api/rate                   │
│          /api/history  /api/read/<id>  /api/sync                 │
└──┬──────────────┬────────────────┬───────────────────────────────┘
   │              │                │
   ▼              ▼                ▼
┌──────┐   ┌───────────┐   ┌─────────────────┐
│Sync  │   │Recommender│   │ Reader Proxy    │
│Worker│   │ Engine    │   │ (on-demand HTML │
└──┬───┘   └─────┬─────┘   │  fetch+cache)   │
   │             │          └─────────────────┘
   ▼             ▼
┌──────────────────────────────────────────────────────────────────┐
│                     SQLite Database (single file)                │
│  tables: books, subjects, ratings, reading_history, taste_cache  │
└──────────────────────────────────────────────────────────────────┘
```

---

## Component Boundaries

### 1. Catalog Sync Worker

**Responsibility:** Fetch and normalize the Standard Ebooks catalog into local storage. Runs on demand (manual trigger or scheduled cron), not on the hot path.

**Inputs:** Live scrape of `https://standardebooks.org/ebooks` (paginated HTML listing) and individual book pages.

**Outputs:** Populated `books` and `subjects` tables in SQLite.

**Communicates with:** Database only. Does not call Recommender directly — similarity matrix is rebuilt separately after sync.

**Boundary note:** The OPDS feed at `standardebooks.org/feeds/opds` requires patron authentication (confirmed). The HTML catalog at `/ebooks?sort=popularity` is public and uses schema.org RDFa microdata per listing. Individual book pages expose: `schema:description`, `schema:wordCount`, `schema:inLanguage`, `schema:datePublished`, subject tags as `<a href="/subjects/X">`, and collection memberships as `schema:isPartOf`. These are the ingestion targets.

**Rate limit discipline:** 600 books = ~600 HTTP requests at polite throttle (1 req/s = ~10 minutes). Cache raw HTML locally (filesystem or DB BLOB) and re-parse from cache on subsequent syncs. Only re-fetch when `dcterms:modified` changes or after a 24h TTL.

---

### 2. Metadata Store (SQLite)

**Responsibility:** Persist catalog data, user ratings, reading history, and precomputed similarity scores.

**Tables:**

| Table | Key Columns | Notes |
|-------|-------------|-------|
| `books` | `id` (SE slug), `title`, `author`, `description`, `word_count`, `reading_ease`, `language`, `cover_url`, `text_url`, `fetched_at` | One row per book |
| `subjects` | `book_id`, `subject`, `source` (se_category \| lc_heading \| collection) | Many subjects per book |
| `ratings` | `book_id`, `rating` (int -1/0/+1), `rated_at` | User's explicit signal |
| `reading_history` | `book_id`, `started_at`, `last_read_at`, `progress_pct`, `completed` | Scroll position proxy |
| `similarity_cache` | `book_a_id`, `book_b_id`, `score` (float) | 600×600 ≈ 360K rows, recomputed after sync or rating change |
| `taste_profile` | `feature`, `weight`, serialized JSON blob or row-per-feature | Derived from ratings; rebuilt on demand |

**Boundary:** No business logic here. Raw storage only. All computation lives in the Recommender Engine.

---

### 3. Recommender Engine

**Responsibility:** Given the current taste profile (seed preferences + accumulated ratings), score all unread books and return a ranked list.

**Not responsible for:** Storing ratings (that's the rating API endpoint writing to DB), fetching catalog data (that's Sync).

**Algorithm — content-based filtering with subject-weighted TF-IDF:**

Step 1 — Feature vector construction (per book):
- Binary/frequency vector of `se:subject` categories (Adventure, Fiction, Poetry, etc. — ~30 categories): one-hot encoded
- Binary vector of Library of Congress subject headings scraped from book pages: top-N most common across catalog
- TF-IDF of `dc:description` text (short sentence per book): sparse vector from scikit-learn `TfidfVectorizer`
- Scalar features: `word_count` (log-normalized), `reading_ease` (Flesch score), `publication_century`

Step 2 — Similarity matrix (precomputed at sync time):
- Concatenate above vectors per book, compute cosine similarity across all 600×600 pairs
- 600 books × 600 books × float32 = ~1.4 MB in memory. Store in `similarity_cache` table or a `.npy` file alongside the DB.
- No ANN (approximate nearest neighbors), no clustering, no ML model training needed at this scale.

Step 3 — Taste profile construction:
- Positive-rated books contribute +weight to their feature centroids
- Negative-rated books contribute -weight
- Seeded books (bootstrap picker) contribute +weight with lower confidence multiplier
- Result: a single "taste vector" in the same feature space as books

Step 4 — Scoring:
- For each unread/unrated book: `score = cosine_similarity(book_vector, taste_vector)`
- Rank by score descending
- Surface top-3 on homepage

**Cold-start handling (critical — this is the first-run case):**
The seed picker UI must be built before the recommender is useful. The `TasteProfile` component accepts either seeded preferences (manually chosen) or accumulated ratings through the same interface. Without either, the recommender returns a popularity-ranked fallback (word count, reading ease median, no personal signal).

**Rebuild trigger:** Rebuild similarity matrix after catalog sync. Rebuild taste vector after every rating. The taste vector rebuild is fast (weighted average over rated books' feature vectors, O(n_ratings × n_features)).

---

### 4. Reader Proxy

**Responsibility:** Serve book content to the browser for in-app reading.

**Key architectural fact (verified):** Standard Ebooks exposes a single-page HTML version of every book at `/ebooks/{author}/{title}/text/single-page`. This document is:
- Self-contained (full XHTML, embedded CSS via `<style>` block)
- Images inlined as base64 SVG data URIs
- Freely accessible (public domain, no auth required)
- Structured with semantic `<section>` elements, `epub:type` attributes, ToC `<nav>`

**Consequence:** An EPUB JavaScript renderer (epub.js, foliate-js) is NOT needed. The reader is a thin proxy:

```
Browser → GET /api/read/{book-id}
  → Python fetches standardebooks.org/ebooks/{slug}/text/single-page  (first time)
  → Stores raw HTML in local cache (filesystem: data/book-cache/{slug}.html)
  → Strips SE site chrome (header/footer/nav), injects reader CSS overrides
  → Returns cleaned HTML to browser
  → Browser renders inline in a <div> or full-page scroll view
```

**Progress tracking:** Scroll-position percentage. JS `scroll` event listener → debounced POST to `/api/history/{book-id}/progress` with `{ progress_pct: 0.34 }`. No CFI coordinates needed (that's an EPUB concern).

**Cache policy:** Fetch once, serve from local file forever (public domain content, no versioning concern). Optional: re-fetch if `fetched_at` > 90 days.

**epub.js / foliate-js status (verified):**
- epub.js v0.3.88 (July 2020) — dormant, 484 open issues, no active maintenance
- foliate-js — no stable release, explicitly marked unstable API
- Both avoided because SE single-page HTML makes them unnecessary.

---

### 5. Rating and History API

**Responsibility:** Accept user signals and persist them. Trigger taste profile rebuild on each rating.

**Endpoints:**
- `POST /api/rate` — `{ book_id, rating: -1|0|1 }` → write to `ratings`, enqueue taste rebuild
- `POST /api/history/progress` — `{ book_id, progress_pct }` → upsert `reading_history`
- `GET /api/history` — reading history list for history UI

**Boundary:** No recommendation logic here. Writes DB, fires rebuild signal only.

---

### 6. Web Layer (FastAPI)

**Responsibility:** HTTP routing, static file serving, JSON serialization, orchestration between components.

**Why FastAPI:** Native Python, async-ready (important for the reader proxy fetch), Pydantic validation, auto-generated OpenAPI docs useful during development, natural fit alongside numpy/scikit-learn in the same process.

**Frontend:** Vanilla JS or lightweight framework (no build toolchain needed for a single-user local tool). Served as static files from FastAPI's `StaticFiles` mount.

---

## Data Flow: Four Paths

### Path 1 — Catalog Ingestion

```
Sync trigger (manual/cron)
  → Fetch /ebooks listing pages (paginated HTML scrape, ~50 pages)
  → For each book URL: fetch individual book page
  → Parse: title, author, description, subjects, word_count, reading_ease
  → Upsert into books + subjects tables
  → Recompute similarity matrix → write to similarity_cache / .npy file
  → Done
```

### Path 2 — Read Path

```
User opens book
  → GET /api/read/{book-id}
  → Check data/book-cache/{slug}.html
  → Cache miss: fetch SE single-page HTML, strip chrome, write cache
  → Cache hit: serve from file
  → Browser renders HTML, JS tracks scroll position
  → Debounced POST /api/history/progress on scroll
```

### Path 3 — Rate Path

```
User submits rating
  → POST /api/rate { book_id, rating }
  → Write to ratings table
  → Recompute taste_vector (fast: O(n_ratings))
  → Return 200
```

### Path 4 — Recommend Path

```
User opens homepage
  → GET /api/recommend
  → Load taste_vector from DB/cache
  → If no ratings and no seeds: return popularity-ranked fallback
  → Else: score all unread books with cosine_similarity(book_vec, taste_vec)
  → Return top-3 ranked books with score, metadata, cover
```

---

## Standard Ebooks Data Model (Verified)

### URL Structure

```
Book page:        /ebooks/{author-slug}/{title-slug}[/{edition-slug}]
Single-page HTML: /ebooks/{author-slug}/{title-slug}/text/single-page
Chapter view:     /ebooks/{author-slug}/{title-slug}/text
Download EPUB:    /ebooks/{author-slug}/{title-slug}/downloads/{author-slug}_{title-slug}.epub
Download AZW3:    /ebooks/{author-slug}/{title-slug}/downloads/{author-slug}_{title-slug}.azw3
Cover image:      /images/covers/{author-slug}_{title-slug}.jpg (inferred from listing)
```

Edition slug is only present when multiple editions exist (e.g., different translators). Most books omit it.

### Metadata Fields Available via Scrape

From the catalog listing page (schema.org RDFa):
- `schema:name` — title
- `schema:author` → `schema:Person` — author name
- `schema:url` — canonical book URL
- `schema:image` — cover image

From individual book page:
- `schema:description` — short single-sentence description
- `schema:wordCount` — integer
- `schema:inLanguage` — IETF tag (en-GB, en-US, fr, etc.)
- `schema:datePublished` — SE edition date (not original publication)
- `schema:isPartOf` — collection memberships (BBC list, Harvard Classics, etc.)
- Subject tags — `<a href="/subjects/{subject}">` links (e.g., Fiction, Adventure, Poetry)

From content.opf (inside EPUB, accessible if downloading the file):
- `se:subject` — ~30 broad SE-defined categories
- `dc:subject` — Library of Congress Subject Headings (LCSH) with authority/term pairs
- `se:long-description` — multi-paragraph HTML description (richer than page description)
- `se:word-count`, `se:reading-ease.flesch` — same as page
- `dc:creator`, `dc:contributor` with MARC relator roles

**Ingestion strategy recommendation:** Scrape the HTML listing + individual pages for the ~15 fields available without downloading EPUBs. Download EPUBs only if richer LCSH subject headings are needed for recommendation quality — try without first, as SE's subject tags on the page (~1-5 per book) may be sufficient for content-based filtering on 600 titles.

---

## Recommendation Pipeline Detail

### Feature Engineering (per book, at sync time)

```python
# Feature vector for one book (conceptual, not final API)
features = {
    # Categorical — SE subjects (one-hot, ~30 categories)
    "subject_fiction": 1,
    "subject_adventure": 0,
    "subject_poetry": 0,
    # ... etc

    # Text — TF-IDF on description (sparse, ~500 features)
    # Using: TfidfVectorizer(max_features=500, stop_words='english')
    "tfidf_...": float,

    # Scalar — normalized
    "word_count_log": 0.72,      # log10(word_count) / 6.0
    "reading_ease_norm": 0.61,   # flesch / 100.0
    "pub_century": 0.19,         # (year - 1600) / 500.0
}
```

Concatenate → L2-normalize → cosine similarity.

### Taste Vector Construction

```
taste_vector = zeros(n_features)
for (book_id, rating) in ratings:
    taste_vector += rating * book_vectors[book_id]
# rating: +1 = liked, -1 = disliked
# seeds: treat as +0.5 (lower confidence)
taste_vector = L2_normalize(taste_vector)
```

### Scoring

```
scores = similarity_matrix @ taste_vector   # shape: (600,)
# mask out already-read/rated books
# rank descending
```

### Anti-patterns to Avoid

| Anti-Pattern | Why Bad | Instead |
|---|---|---|
| Collaborative filtering | Single user, no other users' signal | Content-based only |
| ANN libraries (FAISS, Annoy) | Overkill for 600 items, adds dep complexity | Brute-force cosine |
| Live OPDS calls on user requests | OPDS requires patron auth; feed not needed at query time | Scrape and cache catalog data locally |
| epub.js / EPUB rendering | epub.js is abandoned; SE provides single-page HTML | Proxy SE's HTML, strip chrome |
| Rebuilding similarity matrix on every request | O(600²) is cheap but still wasteful | Precompute at sync time, load from file |
| Storing taste profile as ML model weights | Overengineering for single-user | Single taste vector in DB, rebuilt from ratings |
| Server-side EPUB parsing for reading | Complex extraction; SE HTML is already clean | Fetch and cache single-page HTML |

---

## Build Order (Dependency Graph)

```
1. Database schema + migrations
       │
       ▼
2. Catalog Sync Worker
   (can't do anything without books in DB)
       │
       ▼
3. Basic Web API + book browsing endpoints
   (verify data model, build frontend scaffolding)
       │
   ┌───┴────────────────────┐
   ▼                        ▼
4a. Reader Proxy            4b. Rating + History API
    (orthogonal to ratings)      (orthogonal to reader)
   └───────────┬────────────┘
               │ both needed before recommender is testable
               ▼
5. Recommendation Engine (content-based)
   - Build feature vectors from catalog
   - Precompute similarity matrix
   - Implement taste vector + scoring
       │
       ▼
6. Seed/Bootstrap UI
   (cold-start mechanism — must ship with recommender, not after)
       │
       ▼
7. Homepage recommendation display
   (wires everything together)
```

**Why this order:**
- Sync before everything: no data = no development possible
- Reader and rating API are independent; build in parallel or either-first
- Recommender requires catalog data (step 2) and at minimum one taste signal path (rating or seed) to be testable
- Seed UI is part of phase 5/6, not a later feature — without it, recommender always cold-starts to popularity fallback
- Progress tracking (scroll position) is a lightweight addition to the reader phase, not a standalone phase

---

## Scalability Considerations (for context — not needed for this project)

| Concern | At 600 books (this project) | At 10K books | At 100K books |
|---------|----------------------------|--------------|---------------|
| Similarity matrix | 1.4 MB, in-memory OK | 400 MB, needs disk | ANN required |
| Catalog sync | ~10 min scrape, per-book HTML | Needs incremental sync | OPDS/API required |
| DB | SQLite, single file | SQLite still fine | PostgreSQL |
| Recommender | Brute-force cosine, <1ms | Still fast | Need batching |

SQLite is appropriate for this project in all dimensions. No migration to PostgreSQL warranted.

---

## Sources

- Standard Ebooks individual book page (Pride and Prejudice): structure and metadata verified via live fetch
- Standard Ebooks `/ebooks` catalog listing: schema.org RDFa fields verified via live fetch
- SE OPDS feed access: patron authentication required, confirmed via live fetch to `standardebooks.org/feeds/opds`
- SE single-page HTML: `standardebooks.org/ebooks/jane-austen/pride-and-prejudice/text/single-page` — confirmed public, self-contained, embedded CSS and base64 images
- SE Manual of Style §9 Metadata: `standardebooks.org/manual/1.0.0/9-metadata` — all OPF fields documented
- epub.js GitHub: v0.3.88 last released July 2020, 484 open issues, dormant
- foliate-js GitHub: no stable release, explicitly unstable API
- scikit-learn TF-IDF + cosine similarity: standard pattern, multiple sources, HIGH confidence
