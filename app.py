import time
import requests
from flask import Flask, request, jsonify, render_template
from urllib.parse import urlparse

from parser import parse_html

app = Flask(__name__)

# Constants 

REQUEST_TIMEOUT = 10  # seconds before we give up on a slow server
MAX_CONTENT_SIZE = 5 * 1024 * 1024  # 5 MB limit to prevent huge downloads

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}


# Helper: URL Validation

def normalize_url(url: str) -> str | None:
    """
    Prepends https:// if the user forgot the scheme.
    Returns None if the URL is clearly invalid.
    """
    url = url.strip()
    if not url:
        return None
    if not url.startswith(("http://", "https://")):
        url = "https://" + url

    parsed = urlparse(url)
    # Must have a valid scheme and at least a domain
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None

    return url


# Routes

@app.route("/")
def index():
    """Serves the main frontend page using Jinja2 templating."""
    return render_template("index.html")


@app.route("/api/audit", methods=["POST"])
def audit():
    """
    Accepts a URL, fetches the page, and returns a JSON audit report.

    Expected request body:
        { "url": "https://example.com" }
    """
    data = request.get_json(silent=True)

    # Validate incoming JSON
    if not data or "url" not in data:
        return jsonify({
            "error": "Bad Request",
            "details": "Request body must be JSON with a 'url' field.",
            "code": "MISSING_URL"
        }), 400

    raw_url = data["url"]
    url = normalize_url(raw_url)

    if not url:
        return jsonify({
            "error": "Invalid URL",
            "details": f"'{raw_url}' is not a valid URL. Try: https://example.com",
            "code": "INVALID_URL"
        }), 422

    # Fetch the target page
    try:
        start_time = time.time()

        response = requests.get(
            url,
            headers=HEADERS,
            timeout=REQUEST_TIMEOUT,
            stream=True   # Stream so we can check Content-Type before downloading body
        )

        elapsed_ms = round((time.time() - start_time) * 1000)

        # Check Content-Type before downloading the body.
        # This prevents wasting bandwidth on PDFs, ZIPs, images, etc.
        content_type = response.headers.get("Content-Type", "")
        if "text/html" not in content_type:
            return jsonify({
                "error": "Not an HTML page",
                "details": f"The URL returned content type '{content_type}', not text/html.",
                "code": "NON_HTML_CONTENT"
            }), 422

        # Safety: limit download size to 5 MB
        html_content = b""
        for chunk in response.iter_content(chunk_size=8192):
            html_content += chunk
            if len(html_content) > MAX_CONTENT_SIZE:
                return jsonify({
                    "error": "Page Too Large",
                    "details": "The page exceeds the 5 MB size limit.",
                    "code": "PAGE_TOO_LARGE"
                }), 422

        html_text = html_content.decode("utf-8", errors="replace")

    except requests.exceptions.Timeout:
        return jsonify({
            "error": "Request Timed Out",
            "details": f"The server did not respond within {REQUEST_TIMEOUT} seconds.",
            "code": "TIMEOUT_ERROR"
        }), 504

    except requests.exceptions.ConnectionError:
        return jsonify({
            "error": "Connection Failed",
            "details": f"Could not connect to '{url}'. Check the URL and try again.",
            "code": "CONNECTION_ERROR"
        }), 502

    except requests.exceptions.RequestException as e:
        return jsonify({
            "error": "Request Failed",
            "details": str(e),
            "code": "REQUEST_ERROR"
        }), 500

    # Parse the HTML
    try:
        audit_data = parse_html(html_text, base_url=url)
    except Exception as e:
        return jsonify({
            "error": "Parsing Failed",
            "details": f"Could not parse page content: {str(e)}",
            "code": "PARSE_ERROR"
        }), 500

    # Build and return the full report
    return jsonify({
        "url": url,
        "status_code": response.status_code,
        "response_time_ms": elapsed_ms,
        "content_type": content_type,
        **audit_data   # Unpacks: title, meta_description, h1_count, images_missing_alt, word_count
    }), 200


if __name__ == "__main__":
    app.run(debug=True)
