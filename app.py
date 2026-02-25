import time
import random
import requests
from flask import Flask, render_template, request, jsonify
from duckduckgo_search import DDGS
from bs4 import BeautifulSoup

app = Flask(__name__)

def google_fallback(query):
    """
    If DuckDuckGo blocks the IP, this tries a standard Google scrape 
    to ensure the user still gets a result.
    """
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
    }
    url = f"https://www.google.com/search?q={query}"
    try:
        response = requests.get(url, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            # Google search result titles are usually in h3 tags
            for g in soup.find_all('div', class_='tF2Cxc'):
                title = g.find('h3').text if g.find('h3') else ""
                link = g.find('a')['href'] if g.find('a') else ""
                
                # Logic: Find LinkedIn profiles and split the name
                if "linkedin.com" in link and " - " in title:
                    name = title.split(" - ")[0].split(" | ")[0]
                    return {"name": name, "source": link}
    except Exception as e:
        print(f"Google Fallback failed: {e}")
    return None

def find_person_logic(company, designation):
    # Construct a query that targets LinkedIn profiles
    query = f'"{designation}" "{company}" LinkedIn'
    
    # 1. Human-like delay to prevent blocking
    time.sleep(random.uniform(2, 4))
    
    try:
        # 2. Attempt DuckDuckGo Search
        with DDGS() as ddgs:
            results = list(ddgs.text(query, max_results=5))
            
            if results:
                for res in results:
                    title = res.get('title', '')
                    if " - " in title or " | " in title:
                        # Extract name (usually before the first dash or pipe)
                        name = title.split(" - ")[0].split(" | ")[0]
                        if len(name.split()) <= 4 and "LinkedIn" not in name:
                            return {
                                "success": True, 
                                "person": {"name": name, "source": res.get('href')}
                            }
    except Exception as e:
        print(f"Primary Search Blocked (202/Ratelimit): {e}")

    # 3. Fallback to Google if DuckDuckGo is resting
    print("Attempting Fallback Search...")
    fallback_result = google_fallback(query)
    
    if fallback_result:
        return {"success": True, "person": fallback_result}
    
    # 4. Final Error if both fail
    return {
        "success": False, 
        "message": "The search engine is currently resting. Please wait 1-2 minutes or switch to a Hotspot."
    }

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/search', methods=['POST'])
def search():
    data = request.json
    company = data.get('company')
    designation = data.get('designation')
    
    if not company or not designation:
        return jsonify({"success": False, "message": "Company and Designation are required."})
    
    result = find_person_logic(company, designation)
    return jsonify(result)

if __name__ == '__main__':
    # Local development server
    app.run(host='127.0.0.1', port=5000, debug=True)