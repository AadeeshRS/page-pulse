import re
from urllib.parse import urljoin, urlparse
from bs4 import BeautifulSoup


def parse_html(html: str, base_url: str = "") -> dict:
    """
    Parses raw HTML content and extracts key audit metrics.

    Args:
        html: Raw HTML string to parse.
        base_url: The original URL (used to resolve relative image paths).

    Returns:
        A dictionary containing all audit data points.
    """
    soup = BeautifulSoup(html, "lxml")

    # 1. Page Title
    title_tag = soup.find("title")
    title = title_tag.get_text(strip=True) if title_tag else None

    # 2. Meta Description
    # Try standard meta description first, then fall back to Open Graph
    meta_desc_tag = soup.find("meta", attrs={"name": "description"})
    if not meta_desc_tag:
        meta_desc_tag = soup.find("meta", attrs={"property": "og:description"})
    meta_description = meta_desc_tag.get("content", "").strip() if meta_desc_tag else None

    # 3. H1 Count
    h1_tags = soup.find_all("h1")
    h1_count = len(h1_tags)

    # 4. Images Missing Alt Text
    all_images = soup.find_all("img")
    missing_alt = []
    for img in all_images:
        alt = img.get("alt", None)
        # Missing alt = no alt attribute at all, or alt is purely whitespace
        if alt is None or alt.strip() == "":
            src = img.get("src", "")
            # Resolve relative paths to absolute using the base URL
            if src and base_url:
                src = urljoin(base_url, src)
            missing_alt.append(src or "unknown-src")

    # 5. Word Count (visible text only)
    # Remove non-visible tags before counting words
    for tag in soup(["script", "style", "noscript", "head"]):
        tag.decompose()

    visible_text = soup.get_text(separator=" ")
    # Split on whitespace and filter empty strings
    words = [w for w in visible_text.split() if w]
    word_count = len(words)

    return {
        "title": title,
        "meta_description": meta_description,
        "h1_count": h1_count,
        "images_missing_alt_count": len(missing_alt),
        "images_missing_alt": missing_alt,
        "word_count": word_count,
    }
