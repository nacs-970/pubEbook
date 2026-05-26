"""
Reusable database query functions.

get_books() is the primary browse query: AND-subject filter, sort allowlist,
pagination, and optional unread-only toggle.

get_setting(db, key, default) — reads a value from the key/value settings table.
book_count(db) — returns the number of rows in the books table (used by
    the auto-sync startup check to skip sync on an empty DB, D-08).

Security note:
  - sort param validated against VALID_SORT_VALUES (URL alphabet) then translated
    via SORT_COLUMN_MAP to the SQL column name.  Only the mapped column name is
    interpolated into the query string — user input never touches the ORDER BY.
  - All other values (tags, page, per_page) are passed as bound parameters.

See RESEARCH.md Pitfall 6, Security section lines 775-778, and Patterns doc
lines 149-194 for the design rationale.
"""
import math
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
        WHERE {where_clause}
    """
    total: int = db.execute(count_sql, params).fetchone()[0]

    # ------------------------------------------------------------------
    # 4. Data query — ORDER BY b.<column> to avoid ambiguity under LEFT JOIN.
    #    sort_column comes from SORT_COLUMN_MAP (not user input) — safe to
    #    interpolate.  All other values are bound parameters.
    # ------------------------------------------------------------------
    offset = (page - 1) * per_page
    data_sql = f"""
        SELECT b.*
        FROM books b
        LEFT JOIN reading_history rh ON b.slug = rh.book_slug
        WHERE {where_clause}
        ORDER BY b.{sort_column} {sort_direction}
        LIMIT ? OFFSET ?
    """
    cursor = db.execute(data_sql, params + [per_page, offset])
    col_names = [d[0] for d in cursor.description]
    rows = [dict(zip(col_names, row)) for row in cursor.fetchall()]

    return rows, total
