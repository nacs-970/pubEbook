"""
SQLite schema initialisation via sqlite-utils.

Call init_schema(db) once at app startup (inside lifespan).  All tables use
if_not_exists=True so re-running is safe.

CAT-04: Do NOT add a `read` column to books.  Unread filtering uses a
LEFT JOIN against reading_history.completed instead — see PATTERNS.md.
"""
from sqlite_utils import Database


def init_schema(db: Database) -> None:
    """Create all four application tables and performance indexes."""

    # Books — primary catalog record, keyed by SE URL path slug.
    db["books"].create(
        {
            "slug": str,               # PK — e.g. "/ebooks/jane-austen/pride-and-prejudice"
            "title": str,
            "author": str,
            "description": str,        # Short description (schema:description meta)
            "long_description": str,   # Long description (<section id="description">)
            "word_count": int,
            "reading_ease": float,
            "language": str,
            "cover_url": str,
            "pub_date": str,
            "fetched_at": str,         # ISO datetime — resume-sync key (D-07)
        },
        pk="slug",
        if_not_exists=True,
    )

    # Reading history — CAT-04 unread filter joins here, not a `read` flag on books.
    db["reading_history"].create(
        {
            "book_slug": str,          # FK → books.slug
            "started_at": str,
            "last_read_at": str,
            "progress_pct": float,
            "completed": int,          # 0/1
        },
        pk="book_slug",
        if_not_exists=True,
    )

    # Subjects — many-to-many join table (composite PK).
    db["subjects"].create(
        {
            "book_slug": str,
            "subject": str,
        },
        pk=("book_slug", "subject"),
        if_not_exists=True,
    )

    # Settings — simple key/value store.
    db["settings"].create(
        {
            "key": str,
            "value": str,
        },
        pk="key",
        if_not_exists=True,
    )

    # Indexes for CAT-03 sort performance.
    db["books"].create_index(["reading_ease"], if_not_exists=True)
    db["books"].create_index(["word_count"], if_not_exists=True)
    db["books"].create_index(["pub_date"], if_not_exists=True)
    db["books"].create_index(["title"], if_not_exists=True)
