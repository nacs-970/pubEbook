# Requirements: pubEbook

**Defined:** 2026-05-26
**Core Value:** Open the app, get a recommendation that fits your taste, and read it — without leaving the browser.

## v1 Requirements

### Catalog

- [ ] **CAT-01**: App syncs Standard Ebooks catalog (~600 books) on demand, storing title, author, description, subjects, word count, reading ease, and cover URL in SQLite
- [ ] **CAT-02**: User can browse all books filtered by SE subject category
- [ ] **CAT-03**: User can sort books by reading ease, length (word count), publication date, and title
- [ ] **CAT-04**: User can toggle "not yet read" to hide finished books from browse
- [ ] **CAT-05**: User can view book detail page with full description, subject tags, word count, reading ease score, and author info

### Reader

- [ ] **READ-01**: User can read any book in-app without leaving the site (SE single-page HTML proxied through FastAPI, site chrome stripped)
- [ ] **READ-02**: Reading progress persists across sessions, stored as chapter + stable section anchor ID
- [ ] **READ-03**: User can see their reading history list (all books started or completed)

### Ratings

- [ ] **RATE-01**: User can rate any book thumbs up or thumbs down from the book detail page
- [ ] **RATE-02**: User can update or remove their rating for any book

### Recommendations

- [ ] **REC-01**: Homepage displays top book recommendations ranked by taste score, with popularity fallback when no ratings exist yet
- [ ] **REC-02**: App computes content-based recommendations using semantic embeddings (`all-MiniLM-L6-v2`) on book metadata + SE subject tag similarity
- [ ] **REC-03**: Book detail page shows similar books ("more like this") reusing the same similarity model
- [ ] **REC-04**: Already-read books are excluded from recommendations

## v2 Requirements

### Recommendations

- **REC-V2-01**: Cold-start seed flow — dedicated onboarding UI to mark books already enjoyed before any in-app ratings exist
- **REC-V2-02**: "Why recommended?" explanation showing top contributing factors per recommendation
- **REC-V2-03**: Adjustable taste decay — recency weighting as a user-controlled parameter
- **REC-V2-04**: Series/companion detection — surface "next in series" from SE collection metadata

### Reading

- **READ-V2-01**: Rate-on-finish prompt — automatic thumbs up/down prompt when reading progress reaches ~90%
- **READ-V2-02**: DNF (Did Not Finish) tracking — weaker negative signal than thumbs down
- **READ-V2-03**: Chapter-level progress tracking via ToC navigation

### Discovery

- **DISC-V2-01**: Reading stats page — books read, words read, genre distribution
- **DISC-V2-02**: Taste profile visualization — dominant subjects, preferred length, difficulty level

## Out of Scope

| Feature | Reason |
|---------|--------|
| User accounts / authentication | Single user, personal tool — auth adds zero value |
| Multi-user support | Personal tool — no need for separate profiles or shared state |
| Books outside Standard Ebooks | Quality constraint — SE's curation is part of the value |
| Social features (sharing, follows, public lists) | Personal tool — no other users to interact with |
| Highlights and annotations | High complexity, not core to recommendation value |
| Cloud sync | Local server only — deliberate constraint |
| EPUB download management | SE proxied HTML is simpler and verified working; EPUB parsing deferred |
| Goodreads / LibraryThing import | Out-of-scope data source; manual seeding via v2 REC-V2-01 if needed |
| Reading challenges / gamification | Not the core value prop |

## Traceability

| Requirement | Phase | Status |
|-------------|-------|--------|
| CAT-01 | Phase 1 | Pending |
| CAT-02 | Phase 1 | Pending |
| CAT-03 | Phase 1 | Pending |
| CAT-04 | Phase 1 | Pending |
| CAT-05 | Phase 1 | Pending |
| READ-01 | Phase 2 | Pending |
| READ-02 | Phase 2 | Pending |
| READ-03 | Phase 2 | Pending |
| RATE-01 | Phase 2 | Pending |
| RATE-02 | Phase 2 | Pending |
| REC-01 | Phase 3 | Pending |
| REC-02 | Phase 3 | Pending |
| REC-03 | Phase 3 | Pending |
| REC-04 | Phase 3 | Pending |

**Coverage:**
- v1 requirements: 14 total
- Mapped to phases: 14
- Unmapped: 0 ✓

---
*Requirements defined: 2026-05-26*
*Last updated: 2026-05-26 after roadmap creation*
