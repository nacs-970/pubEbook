# Feature Landscape: Personal Public Domain Ebook Recommendation Webapp

**Domain:** Personal local-server ebook discovery and reading tool
**Catalog:** Standard Ebooks only (~600 titles)
**Researched:** 2026-05-26
**Confidence:** MEDIUM — derivable from constraints plus verified analogues (StoryGraph, Calibre-Web, LibraryThing)

---

## Context and Constraints That Shape Every Feature Decision

Before listing features, these constraints eliminate entire feature categories:

- **~600 books** is a small, finite catalog. Every user will eventually see the full catalog. This means browse-first UX is viable and faceted search is overkill.
- **Single user, local, no auth** kills social, sharing, accounts, cloud sync, public lists, follows, comments.
- **Content-based filtering only** (decided in PROJECT.md) means no collaborative filtering cold-start assumptions apply. Metadata quality is the engine's fuel.
- **Standard Ebooks only** means consistent, high-quality metadata is available: SE subjects, LCSH subjects, word count, Flesch reading ease score, author data, short and long descriptions.
- **Built-in reader** means the reading experience is part of the product loop, not a handoff to a third-party app.

---

## Standard Ebooks Metadata Available for Filtering and Recommendations

(Confirmed from standardebooks.org/manual/1.7.0/9-metadata — HIGH confidence)

This gates which features are feasible:

| Field | Available | Usefulness for Recs |
|-------|-----------|---------------------|
| SE subjects (broad) | Yes — 18 categories | Genre-level filtering and taste dimensions |
| LCSH subjects | Yes — Library of Congress headings | Fine-grained theme matching |
| Short description (1 sentence) | Yes | Display |
| Long description | Yes — encyclopedia-style | TF-IDF text similarity |
| Word count | Yes — computed per release | Length preferences |
| Flesch reading ease score | Yes — computed per release | Difficulty preferences |
| Author name, Wikipedia link, LoC ID | Yes | Author affinity |
| Language (IETF tags) | Yes | e.g. en-US vs en-GB dialect, translations |
| Series / collection info | Yes | Series continuation |
| Publication/modification date | Yes | Recency sorting |

This metadata is rich enough to build a solid content-based recommender with subject similarity, description similarity (TF-IDF / cosine), difficulty match, and length match.

---

## Table Stakes

Features whose absence makes the app feel broken or useless. Missing any of these = leave immediately.

| Feature | Why Expected | Complexity | Notes |
|---------|--------------|------------|-------|
| **Homepage recommendation** | This is the stated core loop — open app, get a rec | Medium | Must degrade gracefully to "browse" when no ratings yet |
| **Catalog browse** | With 600 books, users browse even without searching | Low | Grid/list view; filter by SE subject; sort by reading ease, length, date |
| **Book detail page** | Title, author, description, subjects, word count, reading ease, cover | Low | Source the cover from Standard Ebooks directly |
| **In-app reading (HTML)** | Explicitly required; Standard Ebooks provides clean HTML per book | High | Render SE's web-readable format in an iframe or parsed view |
| **Reading progress tracking** | Required for "pick up where I left off" and for rating-on-finish trigger | Medium | Store scroll position or chapter position per book |
| **Rate books** | Core signal for the recommendation engine | Low | Thumbs up/down is sufficient; star ratings are optional refinement |
| **Recommendations improve after ratings** | The stated value proposition | High | Content-based: user taste vector built from rated books' metadata |
| **Persist state between sessions** | Ratings, progress, history must survive page refresh | Low | Backend DB; local server; single user — no auth complexity |
| **Reading history** | "What have I already read?" — prevents re-recommending finished books | Low | Simple list; exclude finished books from recommendations |

---

## Cold Start Experience (First Use, Zero Ratings)

This deserves its own section because it determines whether users engage at all.

**The problem:** A content-based rec engine with zero ratings has no taste profile. The naive solution (show random books) feels like the app is broken.

**How analogues handle it:**

- **StoryGraph:** Survey-based onboarding — asks genre preferences, pace preferences, mood preferences, and optionally specific books the user has enjoyed. Sophisticated but heavyweight.
- **LibraryThing:** Catalog-seeded recs — recommendations based on what you have in your catalog (no ratings needed). Useful because catalog membership is a signal.
- **Goodreads:** Requires 20 ratings before any recommendations are shown. Poor cold-start experience — users feel unrewarded.

**Recommended cold-start approach for this project:**

1. **"Books I've already read" seeding** (in PROJECT.md as "seed recommendations from known likes"): Show a subset of the catalog (~20-30 books) and let the user mark which they've enjoyed outside this app. This bootstraps the taste vector without requiring in-app ratings.
2. **Genre/vibe selector as fallback:** If user skips seeding, show subject-category cards (Adventure, Mystery, Science Fiction, etc.) and let them pick 2-3 they like. Use this as a weak prior for initial recommendations.
3. **"Popular on Standard Ebooks" as zero-state homepage:** While taste profile is empty, show highest-rated / most-downloaded SE titles as a neutral starting point. Communicates catalog quality without pretending to know the user.

**Anti-pattern to avoid:** Hiding the homepage until N ratings are complete. Users won't do it.

**Dependency:** Cold start → seeding → taste vector → recommendations is the critical path. The seeding UI must be built alongside the rec engine, not deferred.

---

## Browse and Search (Non-Recommendation Discovery)

With 600 books, users will browse even when they have recommendations, because they're curious, not because recs failed.

**Recommended approach:**

- **Subject filtering** (the 18 SE subject categories) as primary facet. This is the right granularity for 600 books — LCSH subjects would give hundreds of facets.
- **Sort options:** Reading ease (easiest first), length (shortest first), SE release date (newest first), author name (alphabetical). These four cover the main "what am I in the mood for?" axes.
- **Text search:** Title and author search. Full-text description search is a nice-to-have, not table stakes at 600 books.
- **"Not yet read" filter:** Toggle to hide books already in reading history. This is the single most useful filter for a user who has been using the app for a while.

**Anti-pattern:** Faceted search with multiple simultaneous filters (subject + length range + reading ease range + date range). At 600 books this is over-engineering — users can scroll.

| Browse Feature | Priority | Complexity | Notes |
|----------------|----------|------------|-------|
| Filter by SE subject | Table stakes | Low | 18 categories; single-select or multi-select |
| Sort (4 axes above) | Table stakes | Low | Dropdown |
| Text search (title/author) | Table stakes | Low | Server-side substring match is fine |
| "Not yet read" toggle | High value | Low | Exclude books in reading_history |
| Pagination or infinite scroll | Table stakes | Low | 600 books, 24 per page = 25 pages |
| Length range filter | Nice to have | Low | Short story vs novel — word count buckets |
| Reading ease range filter | Nice to have | Low | "Easy read" bucket |

---

## Differentiators

Features that go beyond baseline and create a delightful, distinctive experience. These are the things that make this tool feel like it was built specifically for you.

| Feature | Value Proposition | Complexity | Notes |
|---------|-------------------|------------|-------|
| **Taste profile visualization** | Show the user what the system thinks they like: dominant subjects, preferred length, difficulty level. Makes the "black box" transparent and trustworthy. | Medium | Bar charts or tag cloud of high-rated book attributes |
| **"Why recommended?"** explanation | Show which attributes drove the recommendation: "Because you liked _Treasure Island_ (Adventure, fast-paced)." Builds trust in the engine. | Medium | Log the top-N contributing features per recommendation |
| **Rate-on-finish prompt** | When reading progress hits ~90-100%, surface "How was it?" with rating UI. Natural trigger; no hunting for where to rate. | Low-Medium | Coupling between reader and rec engine — good |
| **"Similar to" navigation** | On any book page, show "More like this." Allows user-directed exploration alongside algorithm-driven recs. | Medium | Reuse the rec engine's similarity logic; just anchor to a specific book |
| **Series / companion detection** | If a book is part of a series, surface "Next in series" automatically. SE includes collection metadata. | Low | Prevents the frustrating gap between Book 1 and Book 2 |
| **Reading stats page** | How many books read, total words read, reading pace over time, genre distribution. | Low-Medium | Satisfying for the single-user personal tool experience |
| **Adjustable taste decay** | Recent ratings matter more than old ones — but how much more is a setting. "Forget old preferences" slider. | Low | Just a decay parameter in the taste vector computation |
| **DNF (Did Not Finish) tracking** | A book abandoned at 30% is weaker negative signal than one rated 1 star. Distinguishes "not for me right now" from "bad book." | Low | Add DNF status alongside ratings |

---

## Reader Features

The built-in reader is a distinct feature axis. These are the reader-specific features, separate from discovery.

| Feature | Priority | Complexity | Notes |
|---------|----------|------------|-------|
| Render Standard Ebooks HTML | Table stakes | High | SE provides clean, well-structured HTML per book; embed or proxy it |
| Reading progress persistence | Table stakes | Medium | Store position (chapter + scroll offset) in backend DB |
| Font size controls | Table stakes | Low | Browser can handle this with CSS variables |
| Dark/light mode | Table stakes | Low | CSS; user OS preference as default |
| "Return to book" last-position resume | Table stakes | Low | Load stored position on re-open |
| Chapter / TOC navigation | High value | Medium | SE HTML has consistent heading structure |
| Highlights / notes | Anti-feature | High | See anti-features section |
| Dictionary lookup | Nice to have | Medium | Could use an open dictionary API on text selection |
| Font family choice | Nice to have | Low | SE already uses excellent typography; don't fight it |
| Horizontal vs vertical scroll | Anti-feature | Medium | Pick one (vertical) and do it well |
| Full-screen / distraction-free mode | Nice to have | Low | Hide UI chrome while reading |

---

## Anti-Features

Things to deliberately not build. Each represents a complexity cost with no proportionate value for a personal, local, single-user tool.

| Anti-Feature | Why Avoid | What to Do Instead |
|--------------|-----------|-------------------|
| **User accounts / authentication** | Zero value for single-user local tool; adds session management, password hashing, token complexity | No auth; assume single user on localhost |
| **Highlights and annotations** | High implementation complexity (selection, storage, rendering overlay); marginal reading value vs e-ink device | DNF + rating is enough signal; don't replicate Kindle |
| **Social features** (sharing, public lists, follows) | Out of scope in PROJECT.md; adds surface area with no single-user value | None |
| **Multi-format reader** (EPUB, AZW3, MOBI) | SE provides clean HTML web-readable format; parsing EPUB for in-browser rendering is a separate large project | Use SE's web-readable HTML only |
| **Collaborative filtering** | Requires multiple users; not applicable to single-user setup | Content-based filtering on metadata |
| **Faceted search with multiple simultaneous filters** | Overkill for 600 books; 600 / 18 subjects ≈ 33 books per genre — users can scroll | Single-filter browse + sort is enough |
| **Import from Goodreads/LibraryThing** | Adds integration complexity; SE catalog does not overlap with most Goodreads content anyway | Manual seeding of 10-20 "books I've enjoyed" is equivalent |
| **Reading challenges and goals** (annual reading challenge, page count goals) | Engagement mechanic for social apps; irrelevant for personal local tool | Reading stats page provides this intrinsically |
| **Notifications / reminders** (email, push) | Localhost tool; no notifications infrastructure; patronizing for personal tool | None |
| **EPUB download management** (library, format conversion) | Calibre already solves this; don't rebuild Calibre | Link to SE download page; in-app reading via HTML |
| **Wishlists / TBR shelf** | With 600 books, the entire catalog IS effectively the TBR shelf; dedicated TBR adds no signal | "Not yet read" filter in browse serves this purpose |
| **Cloud sync** | Local tool; no deployment; no sync target | Local SQLite is sufficient |
| **Mobile native app** | Out of scope; webapp responsive to mobile viewport is good enough | Responsive CSS |

---

## How Analogues Handle Recommendations

### Goodreads
- Collaborative filtering: based on shelves and ratings of other users who share books with you
- Requires 20 ratings to unlock recommendations
- Poor cold-start experience (users feel blocked)
- "People who read this also read" widget on book pages
- **Lesson for this project:** Don't gate recommendations on a rating count threshold. Show something useful from day one.

### LibraryThing
- Catalog-based recs: recommends books not in your catalog that are common among people with similar catalogs
- No ratings required — catalog membership alone is the signal
- Tends to give "sure thing" recommendations (conservative, close to what you already have)
- **Lesson for this project:** Catalog seeding (marking books read outside the app) can bootstrap a taste profile before any in-app ratings exist.

### Calibre-Web
- No recommendation engine at all — pure library management and reading interface
- Browse by author, title, category, series; custom shelves; search
- In-browser reading with progress tracking
- **Lesson for this project:** Calibre-Web proves that browse + read + progress tracking is a solid baseline. What makes this project different is the recommendation layer on top.

### StoryGraph
- Content and mood-based filtering: pace, mood descriptors (dark, hopeful, tense), themes, genre
- Survey-based onboarding captures explicit preferences (genres, moods, content warnings to avoid)
- Goodreads import to warm-start with existing reading history
- "Read a book similar to X" as a query mode
- **Lesson for this project:** Mood/pace tags are more actionable than genre alone. SE's reading ease score and word count approximate "pace." LCSH subjects provide theme depth beyond SE's 18 broad categories.

---

## Feature Dependencies

```
Standard Ebooks catalog sync
  └─> Book metadata stored in DB
        ├─> Browse / search (subjects, sort, text search)
        ├─> Book detail page
        └─> Recommendation engine (content-based vectors)
              ├─> Cold start: "books I've read" seeding
              │     └─> Initial taste vector
              ├─> Cold start: genre/vibe selection
              │     └─> Weak prior taste vector
              └─> In-app ratings
                    └─> Refined taste vector
                          └─> Homepage recommendations
                                └─> "Why recommended?" explanation

In-app reader (HTML)
  └─> Reading progress tracking (position persistence)
        ├─> "Resume reading" on re-open
        ├─> Reading history (finished books)
        │     └─> "Not yet read" filter in browse
        │     └─> Exclude finished from recommendations
        └─> Rate-on-finish prompt
              └─> Rating stored
                    └─> Taste vector update

Taste vector (computed from ratings + seeding)
  └─> Homepage recommendations
  └─> "Similar to" navigation
  └─> Taste profile visualization
```

**Critical path for MVP:**
1. Catalog sync → metadata in DB
2. Browse + detail page (immediately useful even without recs)
3. In-app reader + progress tracking
4. Rate-on-finish prompt + rating storage
5. Content-based recommendation engine + taste vector
6. Cold-start seeding UI (must ship with rec engine, not after)
7. Homepage recommendation display

Everything else is additive.

---

## MVP Recommendation

**Build these first (table stakes + critical path):**
1. Catalog sync with SE metadata
2. Browse page (subject filter + 4 sort axes + "not yet read" toggle)
3. Book detail page
4. In-app HTML reader with progress persistence
5. Rating UI (thumbs up/down, triggered on finish)
6. Reading history
7. Content-based rec engine (subject similarity + description TF-IDF + length/ease matching)
8. Cold-start seeding flow ("pick books you've enjoyed" from catalog subset)
9. Homepage showing top recommendation(s)

**Build second (high-value differentiators):**
- "Why recommended?" explanation
- "Similar to" on book detail page
- Series/companion detection
- Taste profile visualization
- Reading stats page
- DNF tracking

**Defer indefinitely (anti-features or out-of-scope):**
- Anything in the anti-features table above
- Dictionary lookup (nice-to-have, not core)
- Advanced reader controls (font choice, horizontal scroll)

---

## Sources

- Standard Ebooks metadata manual: https://standardebooks.org/manual/1.7.0/9-metadata
- Standard Ebooks catalog browse page: https://standardebooks.org/ebooks
- StoryGraph overview and recommendation approach: https://thissplendidshambles.com/the-storygraph-full-review/ and https://mollychristiantyler.com/storygraph-recommendations/
- Calibre-Web features: https://github.com/janeczku/calibre-web
- LibraryThing vs Goodreads recommendations: https://bookriot.com/goodreads-v-librarything-part-one/
- Cold start problem strategies: https://gopractice.io/product/how-to-solve-the-cold-start-problem-in-an-ml-recommendation-system/
- Content-based book recommendation engine: https://www.kdnuggets.com/2020/07/building-content-based-book-recommendation-engine.html
