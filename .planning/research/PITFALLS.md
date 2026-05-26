# Domain Pitfalls

**Domain:** Personal ebook recommendation and reader webapp (Standard Ebooks catalog)
**Researched:** 2026-05-26
**Confidence:** MEDIUM — Most findings verified against official SE docs and primary sources; recommendation algorithm pitfalls from academic papers and practitioner blog posts.

---

## Critical Pitfalls

### Pitfall 1: Full Catalog Access Requires Patron Status

**What goes wrong:** You assume the OPDS feed at `https://standardebooks.org/feeds/opds` is freely accessible for all ~600 books. It is not. Standard Ebooks gates full ebook feed access behind Patrons Circle membership (donation required) or contributing an ebook to the project. The "New Releases" feed (Atom/RSS) is publicly accessible, but the complete browsable/downloadable catalog feed requires authentication.

**Why it happens:** The SE feeds page documents this, but many developers assume a public-domain ebook project offers open programmatic access. The website's book pages are publicly accessible HTML; the feed API is not.

**Consequences:**
- Catalog sync fails silently or returns 401 Unauthorized on the OPDS endpoint
- Building against the OPDS feed creates a dependency on an auth-gated API that can break if your patron status lapses
- Alternative: scraping the public website is fragile and violates reasonable-use expectations

**Prevention:** Use the SE website's public individual book pages (`/ebooks/[author]/[title]`) for metadata, or use the GitHub repository `standardebooks/web` as a reference. The individual book download URLs (`/ebooks/[author]/[title]/downloads/[author]_[title].epub`) work without authentication. Scrape the public `/ebooks` listing page for catalog enumeration rather than relying on OPDS. Alternatively, join the Patrons Circle — it is inexpensive and directly supports the project.

**Warning signs:** HTTP 401 errors when accessing `/feeds/opds`. Feed returns only recent additions rather than the full catalog.

**Build phase:** Phase 1 (Catalog Sync). Must be resolved before any other work proceeds. Prototype catalog access before committing to an architecture.

---

### Pitfall 2: Recommendation Engine Built Before Ratings Exist

**What goes wrong:** You build the full recommendation pipeline first, then discover it produces nothing useful until 10–20+ books have been rated. The user opens the app on day one, sees "Not enough data," and never returns.

**Why it happens:** Recommendation systems are typically designed for the steady state (many ratings), not the cold start. The cold start problem for a single-user system is the user cold start — no ratings = no signal = no recommendations.

**Consequences:** The app is unusable from the moment it launches, which for a personal tool means it never gets used enough to gather ratings, which means it never works well. A personal tool with no value on day one typically gets abandoned.

**Prevention:**
1. **Seed profile UI first**: Build a "books you've read and enjoyed" bootstrapping screen before building the recommendation engine. Let the user mark 5–10 known-good books from the catalog to establish a taste profile.
2. **Popularity fallback**: For zero-rating state, show a curated "most loved classics" list rather than blank. Standard Ebooks curates their catalog heavily — editorial quality is a proxy for a starting list.
3. **Content-based works at zero ratings**: TF-IDF similarity on book metadata (subjects, descriptions, author era) can suggest "similar to what you just read" even with one rating. Implement this before building any user-preference model.

**Warning signs:** If you're writing the similarity scoring code before the ratings schema and seed-profile UI, you've inverted the priority.

**Build phase:** Phase 1 (cold start bootstrap) must precede Phase 2 (ratings). Design the empty-state experience first.

---

### Pitfall 3: TF-IDF on Descriptions Produces Trivially Similar Results

**What goes wrong:** You build content-based filtering using TF-IDF vectorization of book descriptions and discover that the top recommendations for any Victorian novel are always other Victorian novels with similar-sounding summaries — specifically because the vocabulary of 19th century prose descriptions overlaps heavily regardless of genre or tone. "Adventure," "mystery," "young woman," "society" appear in hundreds of descriptions. The system finds surface-level textual similarity, not thematic or tonal similarity.

**Why it happens:** TF-IDF is a bag-of-words model. In a corpus of ~600 public domain books where descriptions are necessarily brief and genre vocabulary is limited, IDF weights flatten out — there is no long tail. A documented real-world example: in a small dataset, TF-IDF produced clusters where "Learn Spanish" and "Learn Dutch" were most similar to each other and least similar to everything else — technically correct, utterly useless.

**Consequences:** Recommendations feel mechanical. User rates Sherlock Holmes stories highly, gets more Holmes stories and then generic "detective mystery England Victorian" matches regardless of quality or actual similarity. Filter bubble sets in immediately on a 600-book corpus.

**Prevention:**
1. Combine TF-IDF description vectors with structured metadata: subject tags (SE provides these), author name, publication decade, genre. Weight structured fields more heavily than free-text descriptions.
2. Use subject tag overlap as the primary similarity signal — SE subject tags are hand-curated and semantically meaningful.
3. Add a diversity constraint: never recommend two books from the same author consecutively unless explicitly requested.
4. Consider sentence-transformers (e.g., `all-MiniLM-L6-v2`) for semantic embeddings on descriptions as a better alternative to TF-IDF. At 600 books, the compute cost is negligible (precompute once, cache).

**Warning signs:** Top 5 recommendations for any book are all by the same author or in the same 10-year publication window. The similarity matrix has obvious clusters that don't align with human intuitions.

**Build phase:** Phase 2 (Recommendation Engine). Build a simple evaluation harness: pick 5 books you know well and check if top-10 recommendations pass a smell test.

---

### Pitfall 4: EPUB CSS Isolation Breaks Standard Ebooks Formatting

**What goes wrong:** Standard Ebooks books link to three CSS files: `/css/web.css` (SE's global styles), `../css/core.css` (book-level standard styles), and `../css/local.css` (book-specific overrides). If you render individual chapter HTML files in an iframe or embed them in your app without serving those CSS files, the formatting breaks completely — no margins, no typography, no visual hierarchy.

**Why it happens:** The SE chapter HTML files are XHTML with relative CSS paths (`../css/core.css`). When you fetch a chapter and inject it into your app's DOM, the relative CSS paths resolve relative to your app's URL, not SE's server. epub.js has a related problem: iframe-based pagination shares CSS multi-column layout limitations and can clip content or produce incorrect pagination on books that use complex typographic conventions.

**Consequences:** The "read in app" feature looks broken even though the content is correct. Footnotes, poetry formatting, side notes, and anything in `local.css` will render as unstyled elements.

**Prevention:**
1. **Proxy approach**: Fetch chapter content server-side (Python backend), rewrite relative CSS URLs to point to SE's CDN, and serve the chapter through your backend. This correctly preserves SE's typography.
2. **Cache the CSS files**: On initial catalog sync, also download and cache `core.css` and `local.css` per book. Serve them locally alongside cached chapter content.
3. **Do not inject SE chapter HTML directly into your app's DOM** — always use an iframe with a base URL set to `https://standardebooks.org/` or serve through a local proxy.

**Warning signs:** Test with a poetry collection (e.g., Keats or Whitman). If verse breaks are wrong or indentation is missing, CSS is not loading correctly. Test with a book that has footnotes.

**Build phase:** Phase 3 (Reader). The proxying strategy must be designed before the reader is built, not retrofitted.

---

## Moderate Pitfalls

### Pitfall 5: Reading Progress Position Drift

**What goes wrong:** You track reading progress as a chapter index and scroll percentage. After a browser resize, orientation change, or switching between chapter-paginated and scroll modes, the saved position maps to the wrong location in the text.

**Why it happens:** Scroll percentage is a function of rendered height, which changes with viewport. Chapter index is coarse — a chapter in a Victorian novel may be 8,000 words. epub.js's paginated mode uses CSS column layout and inherits the known problem that `nextPage()`/`prevPage()` can desync after several pages; the underlying CFI (Canonical Fragment Identifier) position can drift differently than scroll percentage.

**Prevention:** Store position as the CFI string (if using epub.js) or as chapter + first visible paragraph's `id` attribute (if using SE's HTML reader approach). Do not store scroll percentage as the primary locator. SE chapter HTML uses `id` attributes on section elements — these are stable anchors you can rely on.

**Warning signs:** After closing and reopening a book, the app consistently opens 1–2 pages before or after the last position.

**Build phase:** Phase 3 (Reader). Design the position storage schema correctly from the start — retrofitting CFI-based tracking after building percentage-based tracking requires rework.

---

### Pitfall 6: Catalog Sync Misses Deletions and Renames

**What goes wrong:** Standard Ebooks occasionally renames books (slug changes when metadata is corrected), removes books, or significantly updates their content. A naive sync that only adds new books and updates existing ones will accumulate orphaned records. Worse: a book slug change looks like a deletion plus an addition, causing the app to lose reading history and ratings for that book.

**Why it happens:** SE ebook URLs follow the pattern `/ebooks/[author]/[title]` where both author and title are slugified. Author and title can change when SE corrects bibliographic metadata. SE does not publish a deprecation or rename log.

**Consequences:** Ratings attached to the old slug become invisible. The book appears twice (old slug + new slug) if both are synced. Reading history is lost.

**Prevention:**
1. Store the SE "identifier" (the slug path) as the canonical key in your database, but also store the full OPDS entry `id` field which SE uses as a stable identifier.
2. On sync, diff the full catalog by identifier. Orphaned slugs that no longer appear in the feed should be flagged (not silently deleted) so you can manually reconcile ratings.
3. Consider a lightweight content hash on title + author to detect renames vs genuine new books.

**Warning signs:** The database has books not present in the current SE catalog. Duplicate-looking entries with slightly different slugs.

**Build phase:** Phase 1 (Catalog Sync). The sync schema must include a stable identifier field from the first iteration.

---

### Pitfall 7: OPDS Feed XML Parsing Failures

**What goes wrong:** SE's OPDS feed at `/feeds/opds` includes an `xml-stylesheet` processing instruction that causes some XML parsers to fail or behave unexpectedly. KOReader documented this exact issue (GitHub issue #9372, 2022). Python's `lxml` or `feedparser` may handle it correctly, but custom parsers written against the Atom spec alone may not.

**Why it happens:** The OPDS 1.2 spec allows Atom extensions. SE uses `xml-stylesheet` and various `<link rel="...">` types that are valid but uncommon in minimal Atom parsers.

**Prevention:** Use `feedparser` (Python) for OPDS/Atom parsing rather than rolling your own XML parser. Test parsing against the actual SE OPDS endpoint during development, not against a mock. Verify that all expected fields (`<summary>`, `<category>`, `<link rel="http://opds-spec.org/image">`, download links) are extracted correctly.

**Warning signs:** Parser returns correct book count but missing fields (summaries are blank, subjects are empty). Silent failures on books with unusual characters in titles.

**Build phase:** Phase 1 (Catalog Sync). Write a validation test that checks extracted field completeness on a sample of 20 books.

---

### Pitfall 8: "Add One More Feature" Loop Kills Personal Projects

**What goes wrong:** The app works as a catalog sync and reader by Phase 3. Then: "it would be nice to have highlights." Then: "I should add Goodreads import." Then: "collection tags." Then: "reading statistics." None of these ship. The project stalls in "almost done but needs one more thing" for months.

**Why it happens:** Personal projects lack external forcing functions (no users, no deadline, no stakeholder). The dopamine hit from planning new features exceeds the satisfaction of polishing existing ones. A 600-book catalog creates a false sense of "there's so much more I could do with this."

**Consequences:** The core value proposition — "open app, get recommendation, read book" — never gets used because the project never reaches a stable, usable state.

**Prevention:**
1. **Define "done" before building**: Write the definition of MVP in PROJECT.md and commit to it. The current PROJECT.md already has a good scope — honor it.
2. **Out of scope list is load-bearing**: The existing out-of-scope items (Gutenberg, social features, auth) exist for a reason. Don't let them drift back in.
3. **Ship a working version after each phase** — use it for a week before adding more. Real use kills hypothetical features faster than any planning.
4. **Capture ideas in a backlog, not the codebase** — a FUTURE.md file is cheaper than half-implemented code.

**Warning signs:** More than 2 active branches beyond the current phase. Requirements doc growing faster than code ships. "I just need to add X before this is usable" recurring for 3+ consecutive sessions.

**Build phase:** All phases. Establish a "no new requirements mid-phase" rule.

---

## Minor Pitfalls

### Pitfall 9: Serving EPUB Files Directly to the Browser

**What goes wrong:** You link to a downloaded `.epub` file directly from your web app. Browsers don't open EPUB natively — the user gets a download prompt instead of an in-app reading experience.

**Prevention:** Either use epub.js (JavaScript EPUB renderer) to parse and display the EPUB in-browser, or use SE's own per-chapter HTML format (available at `/ebooks/[author]/[title]/text/chapter-N`) as the reading format. For a local server app, the HTML approach is simpler and avoids epub.js's iframe/pagination complexity entirely.

**Build phase:** Phase 3 (Reader). Decision between EPUB parsing vs HTML proxy must be made at the start of this phase.

---

### Pitfall 10: Recommendation List Stagnation

**What goes wrong:** After 20+ ratings, the homepage always shows the same 3–5 books because they score highest on the similarity function and never change until the user rates them. The user gets bored and stops using the app.

**Why it happens:** Pure content-based similarity is deterministic. Same ratings + same catalog = same top recommendations, every time.

**Prevention:** Add controlled randomness or exploration:
1. Each page load, pick top-10 candidates, then randomly surface 1 from positions 6–10 to create variety.
2. Add a "show me something different" button that applies a diversity constraint (de-ranks books similar to the current top recommendation).
3. Weight recently-added SE books slightly higher to surface new catalog additions.

**Warning signs:** The top-3 recommendations haven't changed after 5+ sessions of use. User has 15+ ratings but still sees the same suggestions.

**Build phase:** Phase 2 (Recommendation Engine). Design exploration vs exploitation from the start; it is easier to add than to retrofit.

---

### Pitfall 11: SQLite Locking Under Concurrent Reader + Sync

**What goes wrong:** The catalog sync job updates the database while the user is actively reading and the app is writing reading progress. SQLite's default journal mode can produce `database is locked` errors when a write from sync collides with a write from the reading session.

**Why it happens:** SQLite allows only one writer at a time by default (WAL mode off). For a local single-user app, this is usually fine, but a background sync process and an active reading session can collide.

**Prevention:** Enable WAL mode (`PRAGMA journal_mode=WAL;`) on database initialization. This is a single-line fix that allows concurrent readers and one writer without locking errors.

**Warning signs:** Intermittent 500 errors or silent write failures during sync. `OperationalError: database is locked` in logs.

**Build phase:** Phase 1 (Database setup). Set WAL mode on first migration.

---

## Phase-Specific Warnings

| Phase Topic | Likely Pitfall | Mitigation |
|-------------|---------------|------------|
| Catalog sync (Phase 1) | OPDS auth requirement blocks full catalog | Verify access strategy before writing sync code |
| Catalog sync (Phase 1) | Book slug renames lose ratings history | Use stable identifier field; flag orphans, don't delete |
| Database setup (Phase 1) | SQLite write lock under concurrent access | Enable WAL mode at init |
| Cold start UX (Phase 1/2) | App unusable until ratings exist | Build seed/bootstrap UI before recommendation engine |
| Recommendation engine (Phase 2) | TF-IDF flattens on small public-domain corpus | Prioritize SE subject tags over description text; add diversity |
| Recommendation engine (Phase 2) | Recommendations never change (stagnation) | Build exploration mechanism at design time |
| Reader (Phase 3) | CSS breaks when serving SE HTML out of context | Proxy chapter content through backend; preserve relative CSS paths |
| Reader (Phase 3) | Reading position drifts after resize | Use stable anchor IDs, not scroll percentage |
| All phases | Feature creep kills project | Honor the out-of-scope list; ship after each phase |

---

## Sources

- Standard Ebooks feeds page (direct): https://standardebooks.org/feeds
- Standard Ebooks OPDS auth issue (KOReader): https://github.com/koreader/koreader/issues/9372
- Standard Ebooks "Cannot get catalog info from nil" (KOReader): https://github.com/koreader/koreader/issues/13520
- SE bulk downloads access policy: https://standardebooks.org/bulk-downloads
- Standard Ebooks chapter HTML structure (verified direct): https://standardebooks.org/ebooks/agatha-christie/the-murder-on-the-links/text/chapter-1
- TF-IDF small corpus limitation (practitioner, MEDIUM confidence): https://peritract.github.io/2020/05/09/book-recommendations-with-tfidf/
- Book recommendation TF-IDF cosine similarity: https://www.researchgate.net/publication/380503705_Book_recommendation_system_using_TF-IDF_and_cosine_similarity
- Cold start problem overview (Wikipedia): https://en.wikipedia.org/wiki/Cold_start_(recommender_systems)
- Filter bubble in recommender systems (arxiv): https://arxiv.org/html/2307.01221
- epub.js scroll position issue (GitHub): https://github.com/futurepress/epub.js/issues/726
- epub.js pagination bugs (GitHub): https://github.com/futurepress/epub.js/issues/418
- Foliate-js alternative (GitHub): https://github.com/johnfactotum/foliate-js
- Personal project abandonment patterns: https://medium.com/@travis.bumgarner/lessons-from-12-years-of-abandoning-side-projects-b264fcea307d
- Sebsync (SE OPDS sync tool, now 404): https://github.com/pbryan/sebsync
