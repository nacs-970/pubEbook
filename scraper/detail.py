"""
Standard Ebooks book detail page scraper.

parse_detail_page(html, slug) extracts metadata from a single SE book page
using null-safe RDFa + structured HTML extraction.  Every field is guarded
against absent elements so the function never raises on missing data.
"""
import re
import warnings

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning

# SE pages are served as HTML5; lxml's HTML parser handles them correctly.
# Suppress the false-positive XMLParsedAsHTMLWarning.
warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)


def parse_detail_page(html: str, slug: str) -> dict:
    """Parse a Standard Ebooks detail page and return a metadata dict.

    Args:
        html:  Raw HTML text of the detail page.
        slug:  SE URL path, e.g. "/ebooks/jane-austen/pride-and-prejudice".

    Returns:
        Dict with keys: slug, description, long_description, word_count,
        reading_ease, pub_date, language, subjects.
        Any field that cannot be extracted is None (word_count is int or None;
        reading_ease is float or None; subjects is always a list).
    """
    soup = BeautifulSoup(html, "lxml")

    # Short description — RDFa meta tag.
    short_desc_tag = soup.find("meta", attrs={"property": "schema:description"})
    short_desc = short_desc_tag.get("content") if short_desc_tag else None

    # Word count — RDFa meta tag, coerce to int.
    word_count_tag = soup.find("meta", attrs={"property": "schema:wordCount"})
    word_count = int(word_count_tag.get("content")) if word_count_tag else None

    # Publication date — RDFa meta tag.
    pub_date_tag = soup.find("meta", attrs={"property": "schema:datePublished"})
    pub_date = pub_date_tag.get("content") if pub_date_tag else None

    # Language — RDFa meta tag.
    language_tag = soup.find("meta", attrs={"property": "schema:inLanguage"})
    language = language_tag.get("content") if language_tag else None

    # Long description — first paragraph of description section.
    desc_section = soup.find("section", id="description")
    long_desc = None
    if desc_section:
        first_p = desc_section.find("p")
        long_desc = first_p.get_text(strip=True) if first_p else None

    # Reading ease — regex inside aside#reading-ease.
    reading_ease = None
    ease_aside = soup.find("aside", id="reading-ease")
    if ease_aside:
        m = re.search(r"reading ease of ([\d.]+)", ease_aside.get_text())
        reading_ease = float(m.group(1)) if m else None

    # Subjects — slug from href (/subjects/<slug>) inside ul.tags.
    # Anchors have title-case text ("Fiction") but we store the URL slug
    # ("fiction") so they match the chip filter params (tags[]=fiction).
    subjects: list[str] = []
    tags_ul = soup.find("ul", class_="tags")
    if tags_ul:
        for a in tags_ul.find_all("a"):
            href = a.get("href", "")
            if "/subjects/" in href:
                subjects.append(href.split("/subjects/")[-1].strip("/"))

    return {
        "slug": slug,
        "description": short_desc,
        "long_description": long_desc,
        "word_count": word_count,
        "reading_ease": reading_ease,
        "pub_date": pub_date,
        "language": language,
        "subjects": subjects,
    }
