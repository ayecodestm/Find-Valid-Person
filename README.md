## Valid Person Finder

A small assessment tool that takes a **company** and **designation** (for example, `Meta` + `CEO`), runs public‑web searches, and returns the most likely person holding that role, together with:

- first name and last name
- current title
- source URL and source type
- confidence score

The tool uses only free, publicly available sources (no direct LinkedIn scraping) and exposes both:

- a **JSON API** for programmatic access
- a **simple HTML/JS frontend** for interactive use

---

### Tech stack

- **Backend**: Python, Flask
- **Search**: `duckduckgo-search` (web + news)
- **Parsing**: `requests`, `beautifulsoup4`, `re`
- **Frontend**: Plain HTML/CSS/JS

---

### Setup

1. **Clone the repository** (or copy this folder).

2. **Create and activate a virtual environment** (recommended):

```bash
python -m venv .venv
.venv\Scripts\activate  # on Windows PowerShell
```

3. **Install dependencies**:

```bash
pip install -r requirements.txt
```

4. **Environment variables** (optional):

- Copy `.env.example` to `.env` if you want to add API keys for additional search providers in the future (Brave, LangSearch, etc.).
- By default, the app runs on port `5000`. To override:

```bash
set PORT=8000  # PowerShell / cmd
```

5. **Run the backend**:

```bash
python app.py
```

6. **Open the UI**:

- Navigate to `http://localhost:5000/` in your browser.
- Enter a company and designation, then click **“Find person”**.

---

### API

#### `POST /api/search`

**Request body (JSON)**:

```json
{
  "company": "Meta",
  "designation": "CEO"
}
```

**Response body (JSON)**:

```json
{
  "company": "Meta",
  "designation": "CEO",
  "normalised_designation": "ceo",
  "results": [
    {
      "first_name": "Mark",
      "last_name": "Zuckerberg",
      "current_title": "CEO, Meta",
      "source_url": "https://example.com/article",
      "source_type": "news",
      "confidence": 0.92
    }
  ],
  "error": null
}
```

If no suitable person is found, `results` will be an empty array and `error` will contain a human‑readable message; the endpoint always responds with structured JSON.

---

### How it works

- **Query construction**
  - Normalises the designation (e.g. `CEO` → `["CEO", "Chief Executive Officer"]`).
  - Generates multiple smart query variants, such as:
    - `"CEO" "Meta" site:linkedin.com`
    - `"CEO" "Meta"`
    - `"Chief Executive Officer" "Meta"`
    - News‑oriented queries like `"Meta" "CEO" appointment OR announces OR names`.

- **Search API integration**
  - Uses `duckduckgo-search`:
    - `DDGS.text(...)` for general web search.
    - `DDGS.news(...)` for news search.
  - These are treated as two independent search sources and are both used for cross‑validation.
  - Basic error handling and timeouts ensure the tool degrades gracefully if a search fails.

- **Name extraction & source validation**
  - For each search result, the tool:
    - Fetches the HTML page (where possible) and reads the `<title>` using `requests` + `BeautifulSoup`.
    - Combines page title, search title, and snippet into one text block.
    - Uses heuristics to extract:
      - a capitalised full name near the company and designation,
      - an inferred title string around the designation mention.
  - Each URL is classified into a source type:
    - `linkedin`, `company`, `wikipedia`, `news`, `crunchbase`, or `other`.
  - A base confidence score is assigned by source type and boosted when both the company and designation appear in context.

- **Cross‑validation & confidence scoring**
  - Candidates are grouped by `(first_name, last_name)`.
  - Scores from different URLs and search sources are combined:
    - More distinct URLs and search sources → higher confidence bonus.
  - Results are sorted by final confidence and returned as a list, so the caller can inspect alternates.

- **Output & error handling**
  - Always returns structured JSON with:
    - `first_name`, `last_name`, `current_title`, `source_url`, `source_type`, `confidence`.
  - Clear error messaging when inputs are missing or when no viable person can be found.

---

### Frontend UI

- Implemented as `static/index.html` (plain HTML/JS).
- Features:
  - Company and designation inputs.
  - Loading state while the backend is searching.
  - Clean card‑based rendering of candidates, with:
    - name, inferred title, source type, confidence bar, and source link.

---

### Notes & extensions

- **No direct LinkedIn scraping** is performed; the tool only uses:
  - search result snippets and
  - publicly indexable pages retrieved via `requests` + `BeautifulSoup`.
- For **bonus agentic behaviour** (not implemented yet), this project can be extended with:
  - LangChain or CrewAI agents that:
    - refine queries when initial signals are weak,
    - cross‑check names across more independent sources,
    - produce richer confidence explanations.
- To add more search providers (e.g. Brave, LangSearch):
  - Store their API keys in `.env`.
  - Add additional search functions alongside DuckDuckGo and incorporate them into the aggregation step.

---

### Demo video

When you record the 2–3 minute demo:

- Show the full flow:
  - starting the Flask app,
  - opening the UI,
  - entering sample companies + designations,
  - inspecting the structured JSON in browser devtools (Network tab).
- Briefly walk through:
  - `app.py` (query generation, search, extraction, aggregation),
  - `static/index.html` (frontend wiring).
- Upload to YouTube (unlisted) or Google Drive and place the link here in the README under this section.

