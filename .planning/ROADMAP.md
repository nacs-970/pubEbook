# Roadmap: pubEbook

## Overview

Three phases take the project from empty database to a working taste-matched recommendation loop. Phase 1 lays the data foundation and browse surface. Phase 2 closes the reading + rating loop that the recommendation engine needs as input. Phase 3 delivers the core value: opening the app and getting a recommendation that fits your taste.

## Phases

**Phase Numbering:**

- Integer phases (1, 2, 3): Planned milestone work
- Decimal phases (2.1, 2.2): Urgent insertions (marked with INSERTED)

Decimal phases appear between their surrounding integers in numeric order.

- [x] **Phase 1: Catalog Foundation** - Sync SE catalog and expose browse/detail UI
- [x] **Phase 2: Reading Loop** - In-app reader, progress persistence, and ratings (completed 2026-05-27)
- [ ] **Phase 3: Recommendations** - Embedding engine, homepage recs, and similar books

## Phase Details

### Phase 1: Catalog Foundation

**Goal**: User can discover and explore books from the Standard Ebooks catalog
**Mode:** mvp
**Depends on**: Nothing (first phase)
**Requirements**: CAT-01, CAT-02, CAT-03, CAT-04, CAT-05
**Success Criteria** (what must be TRUE):

  1. User can trigger a catalog sync that fetches the full SE catalog (~1,488 titles) into the local database
  2. User can browse all books filtered by SE subject category
  3. User can sort the book list by reading ease, word count, publication date, and title
  4. User can toggle "not yet read" to hide books already marked as read
  5. User can view a book detail page showing full description, subject tags, word count, reading ease score, cover, and author info

**Plans**: 4 plans
Plans:
**Wave 1**

- [x] 01-01-PLAN.md — Walking Skeleton: uv venv, scaffold, one real SE book scraped + rendered end-to-end

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 01-02-PLAN.md — Full catalog sync (UI button + CLI), live SSE log, resume; data-quality checkpoint

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 01-03-PLAN.md — Browse: 19 subject chips (AND multi-select), sort dropdown, 24/page pagination

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 01-04-PLAN.md — Detail hero page, hide-read toggle, settings + auto-sync startup check

**UI hint**: yes

### Phase 2: Reading Loop

**Goal**: User can read books in-app, track progress, and rate what they read
**Mode:** mvp
**Depends on**: Phase 1
**Requirements**: READ-01, READ-02, READ-03, RATE-01, RATE-02
**Success Criteria** (what must be TRUE):

  1. User can open and read any book in-app without leaving the site (SE single-page HTML proxied through FastAPI)
  2. User's reading position (chapter + anchor) persists across browser sessions
  3. User can see a list of all books they have started or completed
  4. User can rate any book thumbs up or thumbs down from the book detail page
  5. User can update or remove a rating they previously gave

**Plans**: 5 plans
Plans:
**Wave 1**

- [x] 02-01-PLAN.md — SE proxy + reader shell: fetch/strip/cache SE HTML, reader route, active Read CTA on detail page

**Wave 2** *(blocked on Wave 1 completion)*

- [x] 02-02-PLAN.md — Progress tracking: Intersection Observer, sendBeacon, resume on load, detail CTA conditional states

**Wave 3** *(blocked on Wave 2 completion)*

- [x] 02-03-PLAN.md — Rating system: _rating.html partial, POST /rate, 3 surfaces, browse card badge

**Wave 4** *(blocked on Wave 3 completion)*

- [x] 02-04-PLAN.md — Reading history page (/history), mark-read toggle, nav link

**Wave 5** *(blocked on Wave 4 completion)*

- [x] 02-05-PLAN.md — Reader polish: auto-hide chrome, TOC panel, settings panel, 5 reader preferences, POST /reader/settings

**UI hint**: yes

### Phase 3: Recommendations

**Goal**: User opens the app and sees book recommendations matched to their taste
**Mode:** mvp
**Depends on**: Phase 2
**Requirements**: REC-01, REC-02, REC-03, REC-04
**Success Criteria** (what must be TRUE):

  1. Homepage displays ranked recommendations based on taste score derived from past ratings; falls back to popularity when no ratings exist
  2. Recommendations exclude books the user has already read
  3. Book detail page shows a "similar books" section reusing the same similarity model
  4. Recommendation quality is powered by semantic embeddings (all-MiniLM-L6-v2) on book metadata and SE subject tags

**Plans**: TBD
**UI hint**: yes

## Progress

**Execution Order:**
Phases execute in numeric order: 1 → 2 → 3

| Phase | Plans Complete | Status | Completed |
|-------|----------------|--------|-----------|
| 1. Catalog Foundation | 4/4 | Complete ✓ | 2026-05-27 |
| 2. Reading Loop | 5/5 | Complete   | 2026-05-27 |
| 3. Recommendations | 0/TBD | Not started | - |
