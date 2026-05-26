"""
Application configuration constants.
"""
import os
import pathlib

# DATA_DIR respects PUBEBOOK_DATA_DIR env var so tests can point at a temp dir.
DATA_DIR = pathlib.Path(os.environ.get("PUBEBOOK_DATA_DIR", "data"))
DB_PATH = DATA_DIR / "pubebook.db"

# Standard Ebooks subject slugs (exactly 19).
SE_SUBJECTS = [
    "adventure", "autobiography", "biography", "childrens", "comedy",
    "drama", "fantasy", "fiction", "horror", "memoir", "mystery",
    "nonfiction", "philosophy", "poetry", "satire", "science-fiction",
    "shorts", "spirituality", "travel",
]

# Display labels for slugs that don't title-case cleanly; others title-cased at render time.
SE_SUBJECT_LABELS = {
    "childrens": "Children's",
    "science-fiction": "Science Fiction",
}

# Sort values as emitted by the UI/URL (URL alphabet, NOT SQL column names).
VALID_SORT_VALUES = {"popularity", "reading-ease", "length", "pub_date", "title"}

# Translate validated URL sort values to their SQL ORDER BY column names.
# CRITICAL: URL alphabet ("reading-ease", "length") differs from SQL columns
# ("reading_ease", "word_count").  Never validate URL values against column
# names — every real sort would silently fall back to popularity.
SORT_COLUMN_MAP = {
    "popularity": "rowid",
    "reading-ease": "reading_ease",
    "length": "word_count",
    "pub_date": "pub_date",
    "title": "title",
}

# Sort direction per UI label intent:
#   reading-ease DESC = highest Flesch score first = "Easiest to read"
#   pub_date DESC = most recent first = "Newest"
SORT_DIRECTION_MAP = {
    "popularity": "ASC",
    "reading-ease": "DESC",
    "length": "ASC",
    "pub_date": "DESC",
    "title": "ASC",
}

# Books per page for paginated catalog listing.
PER_PAGE = 24
