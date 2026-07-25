# 📡 Page Pulse — Web Audit Tool

> A lightweight web tool that audits any URL and returns a structured report on HTTP health, SEO metadata, accessibility signals, and content metrics.

Built for the **Digital Heroes SDE Internship Qualification Task** · [digitalheroesco.com](https://digitalheroesco.com)

---

## What it does

Paste any URL into Page Pulse and get an instant audit covering:

| Metric | Description |
|---|---|
| **HTTP Status** | The response status code returned by the server |
| **Response Time** | End-to-end latency in milliseconds |
| **Page Title** | Contents of the `<title>` tag |
| **Meta Description** | `<meta name="description">` or Open Graph fallback |
| **H1 Count** | Number of `<h1>` tags (SEO best practice: exactly 1) |
| **Images Missing Alt** | Count and list of `<img>` tags with absent or empty `alt` attributes |
| **Word Count** | Approximate visible word count (strips scripts, styles, and hidden elements) |

---

## Project Structure

```
Digital Heroes Assignment/
├── app.py              # Flask server — routes and HTTP fetch logic
├── parser.py           # Pure HTML parsing logic (independently testable)
├── requirements.txt    # Python dependencies
├── templates/
│   └── index.html      # Jinja2 template (served by Flask at '/')
├── static/
│   ├── css/style.css   # Design system and UI layout
│   └── js/app.js       # Client-side fetch and DOM rendering
└── tests/
    ├── test_parser.py  # Unit tests for HTML parsing logic
    └── test_api.py     # Flask route integration tests
```

---

## Setup & Running Locally

### Prerequisites
- Python 3.10+
- `conda` or `venv` for environment management

### 1. Clone the repository
```bash
git clone <your-repo-url>
cd "Digital Heroes Assignment"
```

### 2. Create and activate a virtual environment
```bash
# Using conda
conda create -p ./myvenv python=3.11
conda activate ./myvenv

# Or using venv
python -m venv venv
venv\Scripts\activate   # Windows
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Run the development server
```bash
python app.py
```

Open your browser at **http://127.0.0.1:5000**

### 5. Run the tests
```bash
pytest tests/ -v
```

---

## API Contract

### `POST /api/audit`

Accepts a URL, fetches it, parses the HTML, and returns a structured JSON report.

**Request**
```http
POST /api/audit
Content-Type: application/json

{
  "url": "https://example.com"
}
```

> The `url` field is required. If the scheme (`https://`) is missing, it is prepended automatically.

---

**Success Response — `200 OK`**
```json
{
  "url": "https://example.com",
  "status_code": 200,
  "response_time_ms": 142,
  "content_type": "text/html; charset=UTF-8",
  "title": "Example Domain",
  "meta_description": "This domain is for use in illustrative examples.",
  "h1_count": 1,
  "images_missing_alt_count": 0,
  "images_missing_alt": [],
  "word_count": 350
}
```

---

**Error Responses**

| HTTP Code | `code` field | When it occurs |
|---|---|---|
| `400` | `MISSING_URL` | Request body is not JSON or `url` key is absent |
| `422` | `INVALID_URL` | URL fails scheme/domain validation |
| `422` | `NON_HTML_CONTENT` | Server returned a non-HTML `Content-Type` (PDF, ZIP, image, etc.) |
| `422` | `PAGE_TOO_LARGE` | Downloaded content exceeds the 5 MB safety limit |
| `502` | `CONNECTION_ERROR` | Domain does not exist or refused the connection |
| `504` | `TIMEOUT_ERROR` | Server did not respond within 10 seconds |
| `500` | `PARSE_ERROR` | HTML parsing failed unexpectedly |

All error responses follow this shape:
```json
{
  "error": "Human-readable title",
  "details": "Specific explanation of what went wrong",
  "code": "MACHINE_READABLE_CODE"
}
```

---

## Design Decisions

### Decision 1 — Decoupled Parser Module (`parser.py`)

**What:** All HTML parsing logic lives in `parser.py` as a pure function `parse_html(html, base_url)`. It has zero knowledge of Flask, HTTP, or routing.

**Why:** This is the *separation of concerns* principle applied directly. Because `parse_html` is a plain Python function with no external dependencies, I can write unit tests against it without spinning up a web server, mocking HTTP requests, or needing a live internet connection. The test suite simply passes raw HTML strings in and asserts on the returned dictionary. This makes tests fast (milliseconds), deterministic, and completely isolated.

The alternative is embedding parsing logic inside the Flask route function. Iould have made the code harder to read, harder to test in isolation, and more fragile to change. Keeping parsing separate also makes it easy to swap the parser (e.g., replace `lxml` with `html5lib`) without touching any routing code.

---

### Decision 2 — Streaming Request with Pre-Flight Content-Type Check

**What:** The HTTP fetch uses `requests.get(..., stream=True)`. The `Content-Type` header is inspected *before* any of the response body is downloaded. If it is not `text/html`, the connection is closed immediately and a `422` error is returned. A 5 MB hard cap is also enforced during chunked download.

**Why:** Without this guard, auditing a URL like `https://example.com/video.mp4` would cause the server to silently download hundreds of megabytes into memory before realising the content cannot be parsed as HTML. In a production setting with concurrent requests, this would exhaust server RAM and make the service easy to abuse intentionally (resource exhaustion attack).

The streaming approach means we read HTTP response *headers* first (which are always tiny), make a cheap decision, and only proceed to download the body when we know the content is suitable. This costs no extra latency on valid HTML pages.

---

### Decision 3 — Machine-Readable Error Codes Alongside Human Messages

**What:** Every error response includes three fields: `error` (a short title), `details` (a full sentence explaining what went wrong), and `code` (an `ALL_CAPS_SNAKE_CASE` constant like `TIMEOUT_ERROR`).

**Why:** There are two consumers of this API: the UI and a developer. The human-readable `details` string is what the frontend displays directly to the user without any mapping logic. The machine-readable `code` is there so that a future client (a CLI tool, a CI pipeline plugin, a mobile app) can programmatically branch on specific failure types without parsing English strings — which would be brittle and break on any wording change. Separating these two concerns from the start means the API can evolve its error messages freely without breaking downstream consumers that rely on the `code` field.

---

## AI Usage

I used Gemini / Claude as a pair-programming assistant throughout this task to accelerate implementation and pressure-test design decisions. Specifically:

- Used AI to scaffold the initial Flask route structure and discuss error-handling patterns
- Debugged the `outerHTML` / repeated-audit bug with AI assistance (the root cause: replacing an element via `outerHTML` destroys its `id` in the DOM, breaking subsequent lookups)
- All design decisions, the architecture split between `app.py` and `parser.py`, and the final code were reviewed, understood, and edited by me before committing
- The frontend design and major coding were also done by it.
