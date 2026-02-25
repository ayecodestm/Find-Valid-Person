import time
import random
from flask import Flask, render_template, request, jsonify
from duckduckgo_search import DDGS

app = Flask(__name__)

def find_person_logic(company, designation):
    # 1. Create a natural search query
    query = f'"{designation}" of {company} LinkedIn'
    
    # 2. Add a random delay to look like a human (Prevents Ratelimit)
    time.sleep(random.uniform(2, 4))
    
    candidates = []
    
    try:
        # 3. Use the 'lite' version of DDGS which is harder to block
        with DDGS() as ddgs:
            # We only need the first 5 results to find a name
            results = list(ddgs.text(query, max_results=5))
            
            if not results:
                return {"error": "No results found. Try again in a few minutes."}

            for res in results:
                title = res.get('title', '')
                snippet = res.get('body', '')
                
                # Simple logic: Most LinkedIn titles are "Name - Designation - Company"
                if " - " in title:
                    potential_name = title.split(" - ")[0]
                    # Filter out common non-name words
                    if len(potential_name.split()) <= 4 and "LinkedIn" not in potential_name:
                        candidates.append({
                            "name": potential_name,
                            "source": res.get('href'),
                            "snippet": snippet
                        })

    except Exception as e:
        if "202" in str(e) or "Ratelimit" in str(e):
            return {"error": "Search engine is resting. Please wait 1 minute or switch to a Hotspot."}
        return {"error": str(e)}

    # Return the best candidate or a "not found" message
    if candidates:
        return {"success": True, "person": candidates[0]}
    else:
        return {"success": False, "message": "No valid person matches found."}

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/search', methods=['POST'])
def search():
    data = request.json
    company = data.get('company')
    designation = data.get('designation')
    
    result = find_person_logic(company, designation)
    return jsonify(result)

if __name__ == '__main__':
    # Using 127.0.0.1 is more stable for local Windows testing
    app.run(host='127.0.0.1', port=5000, debug=True)