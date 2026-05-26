# pubEbook

## What This Is

A personal local-server webapp for discovering and reading public domain books from the Standard Ebooks catalog. You open the app, get a taste-matched recommendation, and read the book in-app. The more you rate, the better the recommendations get.

## Core Value

Open the app, get a recommendation that fits your taste, and read it — without leaving the browser.

## Requirements

### Validated

(None yet — ship to validate)

### Active

- [ ] Sync Standard Ebooks catalog (~600 titles) with metadata (author, genre, description, subjects)
- [ ] Built-in ebook reader — render books in-app (HTML/EPUB from Standard Ebooks)
- [ ] Rate books (thumbs up / down or star rating) after reading
- [ ] Recommendation engine that learns from ratings over time (collaborative or content-based)
- [ ] Homepage shows top recommendation(s) based on current taste profile
- [ ] Reading history and progress tracking per book
- [ ] Seed recommendations from known likes (pick books you've enjoyed to bootstrap taste profile)
- [ ] Backend database persisting ratings, history, and taste profile

### Out of Scope

- Deployment / hosting — local server only, no cloud infra needed
- Authentication / accounts — single user, personal tool
- Multi-user support — not needed
- Books outside Standard Ebooks — Project Gutenberg, Gutenberg Australia, etc. deferred
- Social features — no sharing, no public lists

## Context

Standard Ebooks (https://standardebooks.org/) is a volunteer project producing free, high-quality, carefully formatted public domain ebooks. Catalog is ~600 titles as of 2025, all carefully curated and typeset. They provide OPDS feeds and direct download links. Books are available as HTML (web-readable), EPUB, and AZW3.

The recommendation engine needs to work on a small catalog (~600 books). Classic collaborative filtering requires many users; content-based filtering on book metadata (genre, subject tags, author era, writing style) is more appropriate for a single-user personal tool.

## Constraints

- **Stack**: Python backend — user's preference, also natural fit for recommendation/ML logic
- **Deployment**: Local server only — runs on localhost, no production hosting
- **Catalog**: Standard Ebooks only — quality constraint, ~600 titles
- **Single user**: No auth, no multi-tenancy — simplifies everything

## Key Decisions

| Decision | Rationale | Outcome |
|----------|-----------|---------|
| Python backend | User preference; natural fit for recommendation logic | — Pending |
| Standard Ebooks only | High quality catalog, consistent metadata, manageable size (~600) | — Pending |
| Local server (not deployed) | Personal tool, no auth overhead, simpler data model | — Pending |
| Content-based filtering (vs collaborative) | Single user means no other users' ratings to leverage | — Pending |
| Built-in reader (vs link-out) | User wants to read in-app, track progress | — Pending |

## Evolution

This document evolves at phase transitions and milestone boundaries.

**After each phase transition** (via `/gsd-transition`):
1. Requirements invalidated? → Move to Out of Scope with reason
2. Requirements validated? → Move to Validated with phase reference
3. New requirements emerged? → Add to Active
4. Decisions to log? → Add to Key Decisions
5. "What This Is" still accurate? → Update if drifted

**After each milestone** (via `/gsd:complete-milestone`):
1. Full review of all sections
2. Core Value check — still the right priority?
3. Audit Out of Scope — reasons still valid?
4. Update Context with current state

---
*Last updated: 2026-05-26 after initialization*
