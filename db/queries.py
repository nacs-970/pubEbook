"""
Reusable database query functions.

get_books() is the primary browse query: AND-subject filter, sort allowlist,
pagination, and optional unread-only toggle.

get_setting(db, key, default) — reads a value from the key/value settings table.
book_count(db) — returns the number of rows in the books table (used by
    the auto-sync startup check to skip sync on an empty DB, D-08).

Phase 2 additions (Plan 02-01):
  get_rating, upsert_rating, delete_rating — ratings table CRUD (D-15)
  upsert_progress, set_completed — reading_history write operations (D-07, D-09)
  get_reading_history_for_book — single-book reading state (D-10 resume)
  get_reading_history — full history list for /history page (D-18)

Security note:
  - sort param validated against VALID_SORT_VALUES (URL alphabet) then translated
    via SORT_COLUMN_MAP to the SQL column name.  Only the mapped column name is
    interpolated into the query string — user input never touches the ORDER BY.
  - All other values (tags, page, per_page) are passed as bound parameters.
  - progress_pct clamped to [0.0, 1.0] server-side before writing (Pitfall 5).
  - Slug prepend "/" is the caller's responsibility (RESEARCH Pitfall 5).

See RESEARCH.md Pitfall 6, Security section lines 775-778, and Patterns doc
lines 149-194 for the design rationale.
"""
import math
from datetime import datetime, timezone
from sqlite_utils import Database
from sqlite_utils.db import NotFoundError

from config import VALID_SORT_VALUES, SORT_COLUMN_MAP, SORT_DIRECTION_MAP


def get_setting(db: Database, key: str, default: str | None = None) -> str | None:
    """Return the value for a settings key, or default if not found.

    Args:
        db:      open sqlite-utils Database handle
        key:     settings key (e.g. "auto_sync_days")
        default: value to return when the key does not exist
    """
    try:
        row = db["settings"].get(key)
        return row["value"]
    except NotFoundError:
        return default


def book_count(db: Database) -> int:
    """Return the number of books in the books table.

    Used by the auto-sync startup check (D-08): if count is 0, skip sync.
    """
    result = db.execute("SELECT COUNT(*) FROM books").fetchone()
    return result[0] if result else 0


def get_books(
    db: Database,
    tags: list[str],
    sort: str,
    page: int,
    per_page: int,
    unread_only: bool = False,
) -> tuple[list[dict], int]:
    """Return a (rows, total) tuple for the browse/filter/sort/pagination query.

    Args:
        db:          open sqlite-utils Database handle
        tags:        list of SE subject slugs to AND-filter on (empty = all books)
        sort:        URL sort value; validated against VALID_SORT_VALUES; unknown
                     values silently fall back to "popularity"
        page:        1-based page number
        per_page:    number of books per page
        unread_only: if True, exclude books with reading_history.completed = 1

    Returns:
        (rows, total) where:
          rows  — list of dicts for the current page (at most per_page items)
          total — count of ALL matching books (before pagination)
    """
    # ------------------------------------------------------------------
    # 1. Validate + translate sort parameter.
    #    VALID_SORT_VALUES uses the URL alphabet ("reading-ease", "length").
    #    SORT_COLUMN_MAP translates these to SQL column names.
    #    popularity → ORDER BY b.rowid (insertion / SE-curation order).
    # ------------------------------------------------------------------
    validated_sort = sort if sort in VALID_SORT_VALUES else "popularity"
    sort_column = SORT_COLUMN_MAP[validated_sort]
    sort_direction = SORT_DIRECTION_MAP[validated_sort]

    # ------------------------------------------------------------------
    # 2. Build parameterised WHERE clause fragments.
    # ------------------------------------------------------------------
    params: list = []
    where_fragments: list[str] = []

    if tags:
        placeholders = ",".join(["?"] * len(tags))
        where_fragments.append(
            f"""b.slug IN (
                SELECT book_slug
                FROM subjects
                WHERE subject IN ({placeholders})
                GROUP BY book_slug
                HAVING COUNT(DISTINCT subject) = ?
            )"""
        )
        params.extend(tags)
        params.append(len(tags))

    if unread_only:
        # LEFT JOIN ensures books with NO reading_history row produce
        # rh.completed = NULL, which satisfies the IS NULL branch → included.
        # Only rows with completed = 1 are excluded.
        where_fragments.append(
            "(rh.completed IS NULL OR rh.completed = 0)"
        )

    where_clause = " AND ".join(where_fragments) if where_fragments else "1=1"

    # ------------------------------------------------------------------
    # 3. Count query — same WHERE, no LIMIT/OFFSET.
    #    LEFT JOIN reading_history required even when unread_only=False so
    #    the count WHERE clause can reference rh columns consistently.
    # ------------------------------------------------------------------
    count_sql = f"""
        SELECT COUNT(*)
        FROM books b
        LEFT JOIN reading_history rh ON b.slug = rh.book_slug
        LEFT JOIN ratings r ON r.book_slug = b.slug
        WHERE {where_clause}
    """
    total: int = db.execute(count_sql, params).fetchone()[0]

    # ------------------------------------------------------------------
    # 4. Data query — ORDER BY b.<column> to avoid ambiguity under LEFT JOIN.
    #    sort_column comes from SORT_COLUMN_MAP (not user input) — safe to
    #    interpolate.  All other values are bound parameters.
    #    r.value AS rating_value — available as book["rating_value"] in browse
    #    template for D-14 browse grid thumbs badge (T-02-11: alias only, safe).
    # ------------------------------------------------------------------
    offset = (page - 1) * per_page
    data_sql = f"""
        SELECT b.*, r.value AS rating_value
        FROM books b
        LEFT JOIN reading_history rh ON b.slug = rh.book_slug
        LEFT JOIN ratings r ON r.book_slug = b.slug
        WHERE {where_clause}
        ORDER BY b.{sort_column} {sort_direction}
        LIMIT ? OFFSET ?
    """
    cursor = db.execute(data_sql, params + [per_page, offset])
    col_names = [d[0] for d in cursor.description]
    rows = [dict(zip(col_names, row)) for row in cursor.fetchall()]

    return rows, total


# ---------------------------------------------------------------------------
# Phase 2: Rating queries (D-15)
# ---------------------------------------------------------------------------


def get_rating(db: Database, book_slug: str) -> dict | None:
    """Return current rating for a book, or None if unrated.

    Args:
        db:        open sqlite-utils Database handle
        book_slug: full path slug with leading / (e.g. "/ebooks/...")
    """
    try:
        return dict(db["ratings"].get(book_slug))
    except NotFoundError:
        return None


def upsert_rating(db: Database, book_slug: str, value: str) -> None:
    """Insert or update a rating (D-13: clicking other value switches).

    Args:
        db:        open sqlite-utils Database handle
        book_slug: full path slug with leading /
        value:     "up" or "down" (caller validates before calling)
    """
    db["ratings"].upsert(
        {
            "book_slug": book_slug,
            "value": value,
            "rated_at": datetime.now(timezone.utc).isoformat(),
        },
        pk="book_slug",
    )


def delete_rating(db: Database, book_slug: str) -> None:
    """Remove a rating (D-13: clicking active rating removes it).

    Idempotent: silently ignores NotFoundError if rating was already removed.
    """
    try:
        db["ratings"].delete(book_slug)
    except NotFoundError:
        pass


# ---------------------------------------------------------------------------
# Phase 2: Reading history queries (D-07, D-09, D-10)
# ---------------------------------------------------------------------------


def upsert_progress(
    db: Database,
    book_slug: str,
    progress_pct: float,
    anchor_id: str | None,
) -> None:
    """Upsert reading_history progress. Creates row if not exists.

    Args:
        db:           open sqlite-utils Database handle
        book_slug:    full path slug with leading / (RESEARCH Pitfall 5)
        progress_pct: scroll fraction in [0.0, 1.0] — clamped server-side
        anchor_id:    most recently visible section[id], or None

    Security: progress_pct is clamped to max(0.0, min(1.0, pct)) before writing.
    """
    now = datetime.now(timezone.utc).isoformat()
    # Clamp progress_pct to [0.0, 1.0] server-side (RESEARCH Security section)
    clamped_pct = max(0.0, min(1.0, progress_pct))

    existing = None
    try:
        existing = db["reading_history"].get(book_slug)
    except NotFoundError:
        pass

    row: dict = {
        "book_slug": book_slug,
        "progress_pct": clamped_pct,
        "last_read_at": now,
        "anchor_id": anchor_id,
    }
    if existing is None:
        row["started_at"] = now
        row["completed"] = 0
    db["reading_history"].upsert(row, pk="book_slug")


def set_completed(db: Database, book_slug: str, completed: int) -> None:
    """Upsert reading_history setting the completed flag.

    Creates the row if it does not exist (e.g., book completed via direct nav).
    completed: 0 = in progress, 1 = completed.
    """
    now = datetime.now(timezone.utc).isoformat()
    existing = None
    try:
        existing = db["reading_history"].get(book_slug)
    except NotFoundError:
        pass

    row: dict = {
        "book_slug": book_slug,
        "completed": completed,
        "last_read_at": now,
    }
    if existing is None:
        row["started_at"] = now
        row["progress_pct"] = 1.0 if completed else 0.0
        row["anchor_id"] = None
    db["reading_history"].upsert(row, pk="book_slug")


def get_reading_history_for_book(db: Database, book_slug: str) -> dict | None:
    """Return the reading_history row for a single book, or None if not started.

    Args:
        db:        open sqlite-utils Database handle
        book_slug: full path slug with leading /
    """
    try:
        return dict(db["reading_history"].get(book_slug))
    except NotFoundError:
        return None


def get_reading_history(db: Database) -> list[dict]:
    """Return all books with reading history, ordered by last_read_at DESC.

    Includes book metadata + progress + rating for history card display (D-20).
    Uses INNER JOIN (not LEFT) on books — orphan rows without a matching book
    are excluded to avoid rendering errors on the history page.

    Returns list of dicts with keys:
      slug, title, author, cover_url, progress_pct, completed, last_read_at,
      anchor_id, rating_value
    """
    sql = """
        SELECT
            b.slug, b.title, b.author, b.cover_url,
            rh.progress_pct, rh.completed, rh.last_read_at, rh.anchor_id,
            r.value AS rating_value
        FROM reading_history rh
        JOIN books b ON b.slug = rh.book_slug
        LEFT JOIN ratings r ON r.book_slug = rh.book_slug
        ORDER BY rh.last_read_at DESC
    """
    cursor = db.execute(sql)
    col_names = [d[0] for d in cursor.description]
    return [dict(zip(col_names, row)) for row in cursor.fetchall()]
