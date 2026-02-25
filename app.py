import os
import re
from dataclasses import dataclass, asdict
from typing import List, Dict, Any, Optional, Tuple

from flask import Flask, jsonify, request, send_from_directory
from duckduckgo_search import DDGS
import requests
from bs4 import BeautifulSoup

app = Flask(__name__, static_folder="static", static_url_path="/static")

DESIGNATION_ALIASES: Dict[str, List[str]] = {
    "ceo": ["CEO", "Chief Executive Officer"],
    "cto": ["CTO", "Chief Technology Officer"],
    "cfo": ["CFO", "Chief Financial Officer"],
    "coo": ["COO", "Chief Operating Officer"],
    "cmo": ["CMO", "Chief Marketing Officer"],
    "founder": ["Founder", "Co-Founder", "Co-Founder"],
    "chairman": ["Chairman", "Chairperson"],
    "president": ["President"],
}

SOURCE_PRIORITIES: Dict[str, int] = {
    "linkedin": 100,
    "company": 90,
    "wikipedia": 80,
    "news": 70,
    "crunchbase": 70,
    "other": 50,
}

@dataclass
class PersonCandidate:
    first_name: str
    last_name: str
    title: str
    source_url: str
    source_type: str
    confidence: float
    raw_snippet: str
    search_source: str

def normalise_designation(designation: str) -> Tuple[str, List[str]]:
    key = designation.strip().lower()
    key = re.sub(r"[^a-z]+", "", key)
    for base, aliases in DESIGNATION_ALIASES.items():
        if key == base: return base, aliases
        for alias in aliases:
            alias_key = re.sub(r"[^a-z]+", "", alias.lower())
            if key == alias_key:
                return base, aliases
    return designation.strip(), [designation.strip()]

def generate_queries(company: str, designation: str) -> List[Dict[str, Any]]:
    base_designation, aliases = normalise_designation(designation)
    primary = aliases[0]
    
    # Broadened search queries to improve hit rate
    query_strings = [
        f'"{primary}" "{company}" site:linkedin.com',
        f'"{primary}" at {company}',
        f'who is the {primary} of {company}',
        f'{company} {primary} "LinkedIn"',
        f'"{company}" official "{primary}"'
    ]
    
    queries = [{"q": qs, "source": "duckduckgo_text"} for qs in query_strings]
    queries.append({"q": f'"{company}" "{primary}" appointment', "source": "duckduckgo_news"})
    
    return queries

def classify_source(url: str) -> str:
    url_lower = url.lower()
    if "linkedin.com" in url_lower: return "linkedin"
    if "wikipedia.org" in url_lower: return "wikipedia"
    if "crunchbase.com" in url_lower: return "crunchbase"
    news_domains = ["bloomberg.com", "reuters.com", "nytimes.com", "forbes.com", "cnbc.com", "techcrunch.com"]
    if any(d in url_lower for d in news_domains): return "news"
    return "other"

def extract_name_from_metadata(url: str, title: str) -> Optional[Tuple[str, str]]:
    if not title: return None
    title_clean = title.strip()
    url_lower = url.lower()

    if "linkedin.com" in url_lower:
        # LinkedIn titles: "Name - Title - Company | LinkedIn"
        main = title_clean.split("|")[0]
        name_part = main.split(" - ")[0].split(" – ")[0].strip()
    elif "wikipedia.org" in url_lower:
        name_part = title_clean.split(" - ")[0].split(" – ")[0].strip()
    else:
        return None

    # More inclusive name pattern (handles multi-part names)
    name_pattern = re.compile(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)")
    m = name_pattern.search(name_part)
    if m:
        parts = m.group(1).split()
        if len(parts) >= 2:
            return parts[0], parts[-1]
    return None

def fetch_page_title(url: str) -> Optional[str]:
    try:
        # Using a more standard User-Agent to avoid immediate bot-blocking
        headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"}
        resp = requests.get(url, timeout=4.0, headers=headers)
        if resp.ok and "text/html" in resp.headers.get("Content-Type", ""):
            soup = BeautifulSoup(resp.text, "html.parser")
            return soup.title.string.strip() if soup.title else None
    except:
        pass
    return None

def extract_name_and_title(text: str, company: str, aliases: List[str]) -> Optional[Tuple[str, str, str]]:
    if not text: return None
    
    # Look for capitalized names that aren't the company name
    name_pattern = re.compile(r"([A-Z][a-z]+(?:\s+[A-Z][a-z]+)+)")
    candidates = name_pattern.findall(text)
    
    forbidden = {company.lower(), "linkedin", "wikipedia", "profile", "directory", "news", "about"}
    
    best_name = None
    for cand in candidates:
        if cand.lower() not in forbidden:
            best_name = cand
            break
            
    if not best_name: return None
    
    parts = best_name.split()
    first, last = parts[0], parts[-1]
    
    # Title fallback: use the first designation alias found or the primary one
    found_title = aliases[0]
    for alias in aliases:
        if alias.lower() in text.lower():
            found_title = alias
            break
            
    return first, last, found_title

def search_duckduckgo(queries: List[Dict[str, Any]], company: str, aliases: List[str]) -> List[PersonCandidate]:
    candidates = []
    with DDGS() as ddgs:
        for spec in queries:
            try:
                results = ddgs.text(spec["q"], max_results=8) if spec["source"] == "duckduckgo_text" else ddgs.news(spec["q"], max_results=5)
                if not results: continue

                for r in results:
                    url = r.get("href") or r.get("link") or ""
                    snippet_text = f"{r.get('title', '')} {r.get('body', r.get('snippet', ''))}"
                    
                    if not url: continue

                    # Try to get live title, but don't stop if it fails
                    page_title = fetch_page_title(url)
                    full_context = f"{page_title} {snippet_text}" if page_title else snippet_text

                    # 1. Try metadata extraction first
                    extracted = None
                    if page_title:
                        meta = extract_name_from_metadata(url, page_title)
                        if meta:
                            extracted = (meta[0], meta[1], aliases[0])

                    # 2. Fallback to heuristic extraction from snippet
                    if not extracted:
                        extracted = extract_name_and_title(full_context, company, aliases)

                    if extracted:
                        first, last, title = extracted
                        source_type = classify_source(url)
                        base_score = SOURCE_PRIORITIES.get(source_type, 50)
                        
                        # Add relevance scoring
                        score = float(base_score)
                        if company.lower() in full_context.lower(): score += 15
                        if any(a.lower() in full_context.lower() for a in aliases): score += 15

                        candidates.append(PersonCandidate(
                            first_name=first, last_name=last, title=title,
                            source_url=url, source_type=source_type,
                            confidence=min(score / 120.0, 1.0),
                            raw_snippet=full_context[:300],
                            search_source=spec["source"]
                        ))
            except Exception as e:
                print(f"Search error: {e}")
                continue
    return candidates

def aggregate_candidates(candidates: List[PersonCandidate]) -> List[PersonCandidate]:
    grouped = {}
    for c in candidates:
        key = (c.first_name.lower(), c.last_name.lower())
        grouped.setdefault(key, []).append(c)

    aggregated = []
    for _, group in grouped.items():
        group.sort(key=lambda x: x.confidence, reverse=True)
        best = group[0]
        # Multi-source bonus
        unique_urls = len({g.source_url for g in group})
        final_conf = min(best.confidence + (unique_urls * 0.05), 1.0)
        
        best.confidence = round(final_conf, 2)
        aggregated.append(best)

    return sorted(aggregated, key=lambda x: x.confidence, reverse=True)

@app.route("/api/search", methods=["POST"])
def api_search():
    data = request.get_json(force=True, silent=True) or {}
    company = (data.get("company") or "").strip()
    designation = (data.get("designation") or "").strip()

    if not company or not designation:
        return jsonify({"error": "Missing input", "results": []}), 400

    base_designation, aliases = normalise_designation(designation)
    queries = generate_queries(company, designation)
    
    try:
        raw_results = search_duckduckgo(queries, company, aliases)
        final_results = aggregate_candidates(raw_results)
    except Exception as e:
        return jsonify({"error": str(e), "results": []}), 500

    return jsonify({
        "company": company,
        "designation": designation,
        "results": [asdict(c) for c in final_results],
        "error": None if final_results else "No matches found."
    })

@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)), debug=True)