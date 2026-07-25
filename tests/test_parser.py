"""
Unit tests for parser.py — tests the HTML parsing logic in complete isolation.
No network calls, no Flask server needed — just raw HTML strings in, dicts out.
"""

import sys
import os

# Make sure Python can find parser.py from the project root
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

import pytest
from parser import parse_html


# Fixtures: reusable HTML snippets

HAPPY_PATH_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>Test Page Title</title>
    <meta name="description" content="A great test page for auditing.">
</head>
<body>
    <h1>Main Heading</h1>
    <p>This is the first paragraph with some visible words.</p>
    <p>Here is another sentence to increase the word count.</p>
    <img src="/images/logo.png" alt="Company Logo">
    <img src="/images/hero.png" alt="Hero banner">
</body>
</html>
"""

MISSING_METADATA_HTML = """
<!DOCTYPE html>
<html>
<head></head>
<body>
    <p>A page with no title, no meta description, and no H1 at all.</p>
</body>
</html>
"""

MIXED_ALT_HTML = """
<!DOCTYPE html>
<html>
<head><title>Image Test</title></head>
<body>
    <h1>Gallery</h1>
    <img src="/img/a.png" alt="Valid alt text">
    <img src="/img/b.png" alt="">
    <img src="/img/c.png">
    <img src="/img/d.png" alt="   ">
</body>
</html>
"""

MULTIPLE_H1_HTML = """
<!DOCTYPE html>
<html>
<head><title>Multi H1 Page</title></head>
<body>
    <h1>First Heading</h1>
    <h1>Second Heading</h1>
    <h1>Third Heading</h1>
</body>
</html>
"""

OG_DESCRIPTION_HTML = """
<!DOCTYPE html>
<html>
<head>
    <title>OG Test</title>
    <meta property="og:description" content="This is an Open Graph description.">
</head>
<body><h1>OG Page</h1></body>
</html>
"""

SCRIPT_NOISE_HTML = """
<!DOCTYPE html>
<html>
<head><title>Script Test</title></head>
<body>
    <h1>Real Content</h1>
    <p>One two three four five.</p>
    <script>var x = "these words should not be counted";</script>
    <style>.foo { color: red; }</style>
    <noscript>Enable JavaScript.</noscript>
</body>
</html>
"""

MALFORMED_HTML = """
<html>
<head><title>Broken Page
<body>
<h1>Unclosed tags everywhere
<p>No closing tags at all
<img src="test.jpg"
"""

EMPTY_HTML = ""


# Test: Happy Path

class TestHappyPath:
    """Tests against a well-formed, complete HTML page."""

    def test_title_extracted(self):
        result = parse_html(HAPPY_PATH_HTML)
        assert result["title"] == "Test Page Title"

    def test_meta_description_extracted(self):
        result = parse_html(HAPPY_PATH_HTML)
        assert result["meta_description"] == "A great test page for auditing."

    def test_h1_count_correct(self):
        result = parse_html(HAPPY_PATH_HTML)
        assert result["h1_count"] == 1

    def test_no_missing_alt_when_all_present(self):
        result = parse_html(HAPPY_PATH_HTML)
        assert result["images_missing_alt_count"] == 0
        assert result["images_missing_alt"] == []

    def test_word_count_is_positive(self):
        result = parse_html(HAPPY_PATH_HTML)
        assert result["word_count"] > 0

    def test_return_type_is_dict(self):
        result = parse_html(HAPPY_PATH_HTML)
        assert isinstance(result, dict)

    def test_all_expected_keys_present(self):
        result = parse_html(HAPPY_PATH_HTML)
        expected_keys = {
            "title", "meta_description", "h1_count",
            "images_missing_alt_count", "images_missing_alt", "word_count"
        }
        assert expected_keys == set(result.keys())


# Test: Missing Metadata (Failure Case 1)

class TestMissingMetadata:
    """Tests graceful handling when a page omits common SEO tags."""

    def test_missing_title_returns_none(self):
        result = parse_html(MISSING_METADATA_HTML)
        assert result["title"] is None

    def test_missing_meta_description_returns_none(self):
        result = parse_html(MISSING_METADATA_HTML)
        assert result["meta_description"] is None

    def test_missing_h1_returns_zero(self):
        result = parse_html(MISSING_METADATA_HTML)
        assert result["h1_count"] == 0

    def test_no_images_returns_zero_count(self):
        result = parse_html(MISSING_METADATA_HTML)
        assert result["images_missing_alt_count"] == 0


# Test: Image Alt Text Detection (Failure Case 2)

class TestImageAltText:
    """Tests that missing, empty, and whitespace-only alt attributes are caught."""

    def test_counts_images_without_alt(self):
        result = parse_html(MIXED_ALT_HTML)
        # /img/b.png has empty alt, /img/c.png has no alt, /img/d.png has whitespace-only alt
        assert result["images_missing_alt_count"] == 3

    def test_valid_alt_not_counted(self):
        result = parse_html(MIXED_ALT_HTML)
        # /img/a.png has a real alt — should NOT be in the missing list
        missing_srcs = result["images_missing_alt"]
        assert not any("a.png" in src for src in missing_srcs)

    def test_missing_alt_list_contains_src_urls(self):
        result = parse_html(MIXED_ALT_HTML, base_url="https://example.com")
        # All missing-alt image srcs should appear in the list as absolute URLs
        assert any("b.png" in src for src in result["images_missing_alt"])
        assert any("c.png" in src for src in result["images_missing_alt"])
        assert any("d.png" in src for src in result["images_missing_alt"])

    def test_relative_paths_resolved_to_absolute(self):
        result = parse_html(MIXED_ALT_HTML, base_url="https://example.com")
        for src in result["images_missing_alt"]:
            assert src.startswith("https://example.com"), f"Expected absolute URL, got: {src}"


# Test: Multiple H1 Tags

class TestMultipleH1:
    def test_counts_all_h1_tags(self):
        result = parse_html(MULTIPLE_H1_HTML)
        assert result["h1_count"] == 3


# Test: Open Graph Description Fallback

class TestOGFallback:
    def test_og_description_used_when_no_standard_meta(self):
        result = parse_html(OG_DESCRIPTION_HTML)
        assert result["meta_description"] == "This is an Open Graph description."


# Test: Script/Style Noise Excluded from Word Count

class TestWordCount:
    def test_script_content_not_counted(self):
        result = parse_html(SCRIPT_NOISE_HTML)
        # The visible text has "One two three four five" (5 words) + "Real Content" (2 words)
        # Script/style/noscript content must NOT be counted
        assert result["word_count"] < 20, "Script/style content appears to be leaking into word count"

    def test_word_count_is_integer(self):
        result = parse_html(SCRIPT_NOISE_HTML)
        assert isinstance(result["word_count"], int)


# Test: Malformed and Empty HTML (Failure Case 3)

class TestEdgeCases:
    """Tests that the parser never raises an exception on bad input."""

    def test_malformed_html_does_not_crash(self):
        # Should return a dict, not raise any exception
        result = parse_html(MALFORMED_HTML)
        assert isinstance(result, dict)

    def test_malformed_html_still_extracts_title(self):
        result = parse_html(MALFORMED_HTML)
        assert result["title"] == "Broken Page"

    def test_empty_string_does_not_crash(self):
        result = parse_html(EMPTY_HTML)
        assert isinstance(result, dict)

    def test_empty_string_returns_none_for_title(self):
        result = parse_html(EMPTY_HTML)
        assert result["title"] is None

    def test_empty_string_returns_zero_word_count(self):
        result = parse_html(EMPTY_HTML)
        assert result["word_count"] == 0
