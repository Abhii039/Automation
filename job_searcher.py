import requests
from bs4 import BeautifulSoup
import xml.etree.ElementTree as ET
import time
import json
import re

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/122.0.0.0 Safari/537.36",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,application/json;q=0.8,*/*;q=0.7",
}

TECH_KEYWORDS = [
    "react", "asp.net", ".net", "c#", "typescript", "sql", "full stack", 
    "fullstack", "front end", "frontend", "back end", "backend", "software developer", 
    "software engineer", "web developer", "mssql", "sql server"
]

def clean_html_text(html_content):
    """Strips HTML tags and normalizes whitespace."""
    if not html_content:
        return ""
    try:
        soup = BeautifulSoup(html_content, "html.parser")
        return soup.get_text(separator=" ").strip()
    except Exception:
        return re.sub(r'<[^>]+>', ' ', html_content).strip()

def matches_target_skills(text):
    """Quick keyword check to pre-filter before sending to AI."""
    lower = text.lower()
    return any(k in lower for k in TECH_KEYWORDS)

# ==========================================
# 1. REMOTE OK (Global Remote Tech Jobs)
# ==========================================
def fetch_remoteok_jobs():
    print("[RemoteOK] Fetching remote jobs...")
    url = "https://remoteok.com/api"
    jobs = []
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        if res.status_code != 200:
            print(f"[RemoteOK] Failed with status {res.status_code}")
            return []
        
        items = res.json()
        for item in items:
            if not isinstance(item, dict):
                continue
            
            title = item.get("position", "")
            tags = " ".join(item.get("tags", []))
            company = item.get("company", "Unknown")
            description = clean_html_text(item.get("description", ""))
            
            combined_text = f"{title} {tags} {description}"
            if matches_target_skills(combined_text):
                job_id = f"remoteok_{item.get('id', item.get('slug'))}"
                link = item.get("apply_url") or item.get("url") or f"https://remoteok.com/remote-jobs/{item.get('id')}"
                location = item.get("location") or "Worldwide / Remote"
                
                jobs.append({
                    "id": job_id,
                    "title": title,
                    "company": company,
                    "location": location,
                    "link": link,
                    "description": description[:3500],
                    "source": "RemoteOK"
                })
        print(f"[RemoteOK] Found {len(jobs)} relevant jobs.")
    except Exception as e:
        print(f"[RemoteOK] Error fetching jobs: {e}")
    return jobs

# ==========================================
# 2. WE WORK REMOTELY (WWR) (International Remote Jobs)
# ==========================================
def fetch_weworkremotely_jobs():
    print("[WeWorkRemotely] Fetching remote developer RSS feeds...")
    rss_urls = [
        "https://weworkremotely.com/categories/remote-full-stack-programming-jobs.rss",
        "https://weworkremotely.com/categories/remote-front-end-programming-jobs.rss",
        "https://weworkremotely.com/categories/remote-back-end-programming-jobs.rss"
    ]
    jobs = []
    seen_links = set()
    
    for url in rss_urls:
        try:
            res = requests.get(url, headers=HEADERS, timeout=15)
            if res.status_code != 200:
                continue
            
            root = ET.fromstring(res.content)
            items = root.findall(".//item")
            for item in items:
                link_elem = item.find("link")
                title_elem = item.find("title")
                desc_elem = item.find("description")
                
                link = link_elem.text.strip() if link_elem is not None and link_elem.text else ""
                title_full = title_elem.text.strip() if title_elem is not None and title_elem.text else ""
                desc = clean_html_text(desc_elem.text if desc_elem is not None and desc_elem.text else "")
                
                if not link or link in seen_links:
                    continue
                seen_links.add(link)
                
                # Title format on WWR is typically: "Company: Job Title"
                company = "Unknown"
                title = title_full
                if ":" in title_full:
                    parts = title_full.split(":", 1)
                    company = parts[0].strip()
                    title = parts[1].strip()
                    
                combined_text = f"{title} {desc}"
                if matches_target_skills(combined_text):
                    jobs.append({
                        "id": f"wwr_{abs(hash(link))}",
                        "title": title,
                        "company": company,
                        "location": "Worldwide / Remote",
                        "link": link,
                        "description": desc[:3500],
                        "source": "WeWorkRemotely"
                    })
        except Exception as e:
            print(f"[WeWorkRemotely] Error fetching {url}: {e}")
            
    print(f"[WeWorkRemotely] Found {len(jobs)} relevant jobs.")
    return jobs

# ==========================================
# 3. REMOTIVE (Curated Software Dev Remote Jobs)
# ==========================================
def fetch_remotive_jobs():
    print("[Remotive] Fetching curated remote developer jobs...")
    url = "https://remotive.com/api/remote-jobs?category=software-dev"
    jobs = []
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        if res.status_code != 200:
            print(f"[Remotive] Status code {res.status_code}")
            return []
            
        data = res.json()
        job_list = data.get("jobs", [])
        for item in job_list:
            title = item.get("title", "")
            tags = " ".join(item.get("tags", []))
            desc = clean_html_text(item.get("description", ""))
            
            combined_text = f"{title} {tags} {desc}"
            if matches_target_skills(combined_text):
                location = item.get("candidate_required_location") or "Worldwide / Remote"
                jobs.append({
                    "id": f"remotive_{item.get('id')}",
                    "title": title,
                    "company": item.get("company_name", "Unknown"),
                    "location": location,
                    "link": item.get("url"),
                    "description": desc[:3500],
                    "source": "Remotive"
                })
        print(f"[Remotive] Found {len(jobs)} relevant jobs.")
    except Exception as e:
        print(f"[Remotive] Error fetching jobs: {e}")
    return jobs

# ==========================================
# 4. JOBICY (Global Remote Tech Jobs API)
# ==========================================
def fetch_jobicy_jobs():
    print("[Jobicy] Fetching remote developer jobs...")
    url = "https://jobicy.com/api/v2/remote-jobs?count=50&industry=dev"
    jobs = []
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        if res.status_code == 200:
            data = res.json()
            for item in data.get("jobs", []):
                title = item.get("jobTitle", "")
                desc = clean_html_text(item.get("jobDescription", ""))
                combined = f"{title} {desc}"
                if matches_target_skills(combined):
                    jobs.append({
                        "id": f"jobicy_{item.get('id')}",
                        "title": title,
                        "company": item.get("companyName", "Unknown"),
                        "location": item.get("jobGeo", "Worldwide / Remote"),
                        "link": item.get("url"),
                        "description": desc[:3500],
                        "source": "Jobicy"
                    })
        print(f"[Jobicy] Found {len(jobs)} relevant jobs.")
    except Exception as e:
        print(f"[Jobicy] Error fetching jobs: {e}")
    return jobs

# ==========================================
# 5. ARBEITNOW (European & Global Tech Jobs)
# ==========================================
def fetch_arbeitnow_jobs():
    print("[Arbeitnow] Fetching remote/tech jobs...")
    url = "https://www.arbeitnow.com/api/job-board-api"
    jobs = []
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        if res.status_code == 200:
            data = res.json().get("data", [])
            for item in data:
                title = item.get("title", "")
                tags = " ".join(item.get("tags", []))
                desc = clean_html_text(item.get("description", ""))
                if matches_target_skills(f"{title} {tags} {desc}"):
                    loc = item.get("location", "Remote")
                    if item.get("remote"):
                        loc = f"{loc} (Remote)"
                    jobs.append({
                        "id": f"arbeitnow_{item.get('slug')}",
                        "title": title,
                        "company": item.get("company_name", "Unknown"),
                        "location": loc,
                        "link": item.get("url"),
                        "description": desc[:3500],
                        "source": "Arbeitnow"
                    })
        print(f"[Arbeitnow] Found {len(jobs)} relevant jobs.")
    except Exception as e:
        print(f"[Arbeitnow] Error fetching jobs: {e}")
    return jobs

# ==========================================
# 6. WELLFOUND (Startups & Global Tech Hubs)
# ==========================================
def fetch_wellfound_jobs():
    print("[Wellfound] Fetching startup jobs...")
    url = "https://wellfound.com/jobs"
    jobs = []
    try:
        res = requests.get(url, headers=HEADERS, timeout=15)
        if res.status_code == 200:
            soup = BeautifulSoup(res.text, "html.parser")
            script = soup.find("script", {"id": "__NEXT_DATA__"})
            if script and script.string:
                next_data = json.loads(script.string)
                apollo = next_data.get("props", {}).get("pageProps", {}).get("apolloState", {}).get("data", {})
                listings = [v for k, v in apollo.items() if k.startswith("JobListing:")]
                for l in listings:
                    title = l.get("title", "")
                    sref = l.get("startup", {}).get("__ref") if isinstance(l.get("startup"), dict) else None
                    company = apollo.get(sref, {}).get("name", "Startup") if sref else "Startup"
                    
                    if matches_target_skills(title):
                        job_id = str(l.get("id"))
                        slug = l.get("slug", "")
                        link = f"https://wellfound.com/jobs/{job_id}-{slug}"
                        loc_names = l.get("locationNames", [])
                        loc = ", ".join(loc_names) if loc_names else ("Remote" if l.get("remote") else "Startup Location")
                        comp = l.get("compensation", "Competitive")
                        desc = f"{title} at {company}. Compensation: {comp}. Location: {loc}. Role: Full Stack / Software Developer."
                        
                        jobs.append({
                            "id": f"wellfound_{job_id}",
                            "title": title,
                            "company": company,
                            "location": loc,
                            "link": link,
                            "description": desc,
                            "source": "Wellfound"
                        })
        print(f"[Wellfound] Found {len(jobs)} relevant jobs.")
    except Exception as e:
        print(f"[Wellfound] Error fetching jobs: {e}")
    return jobs

# ==========================================
# 7. LINKEDIN (Guest API - International & Remote)
# ==========================================
def fetch_single_linkedin_search(keywords, location):
    url = f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords={keywords}&location={location}&start=0"
    jobs = []
    try:
        response = requests.get(url, headers=HEADERS, timeout=8)
        if response.status_code != 200:
            return []
            
        soup = BeautifulSoup(response.text, "html.parser")
        job_cards = soup.find_all("li")
        
        for card in job_cards[:6]: # Check top 6 cards per search
            try:
                job_id_elem = card.find("div", {"class": "base-card"})
                if not job_id_elem:
                    continue
                urn_str = job_id_elem.get("data-entity-urn")
                if not urn_str or "urn:li:jobPosting:" not in urn_str:
                    continue
                job_id = urn_str.split("urn:li:jobPosting:")[1]
                
                title_elem = card.find("h3", {"class": "base-search-card__title"})
                company_elem = card.find("h4", {"class": "base-search-card__subtitle"})
                location_elem = card.find("span", {"class": "job-search-card__location"})
                
                if not (title_elem and company_elem and location_elem):
                    continue
                    
                title = title_elem.text.strip()
                company = company_elem.text.strip()
                loc_text = location_elem.text.strip()
                
                # Get direct canonical job URL
                full_link_elem = card.find("a", {"class": "base-card__full-link"})
                if full_link_elem and full_link_elem.get("href"):
                    link = full_link_elem.get("href").split("?")[0]
                else:
                    link = f"https://www.linkedin.com/jobs/view/{job_id}"
                
                # Fast JD fetch with short timeout
                description = f"{title} at {company} in {loc_text}"
                try:
                    jd_url = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
                    jd_res = requests.get(jd_url, headers=HEADERS, timeout=4)
                    if jd_res.status_code == 200:
                        jd_soup = BeautifulSoup(jd_res.text, "html.parser")
                        desc_elem = jd_soup.find("div", {"class": "show-more-less-html__markup"})
                        if desc_elem:
                            description = desc_elem.text.strip()
                except Exception:
                    pass
                
                jobs.append({
                    "id": f"linkedin_{job_id}",
                    "title": title,
                    "company": company,
                    "location": loc_text,
                    "link": link,
                    "description": description[:3500],
                    "source": "LinkedIn"
                })
                time.sleep(0.5)
            except Exception:
                continue
    except Exception as e:
        print(f"[LinkedIn] Error for {keywords} in {location}: {e}")
    return jobs

def fetch_linkedin_jobs():
    print("[LinkedIn] Fetching remote & international tech jobs...")
    searches = [
        ("Full Stack Developer", "Remote"),
        ("Full Stack Developer", "India"),
        ("ASP.NET React", "India")
    ]
    all_jobs = []
    seen_ids = set()
    
    for kw, loc in searches:
        found = fetch_single_linkedin_search(kw, loc)
        for j in found:
            if j["id"] not in seen_ids:
                seen_ids.add(j["id"])
                all_jobs.append(j)
        time.sleep(1)
        
    print(f"[LinkedIn] Found {len(all_jobs)} relevant jobs.")
    return all_jobs

# ==========================================
# AGGREGATOR: Fetch All Sources
# ==========================================
def fetch_all_jobs():
    """
    Queries all supported job boards:
    - RemoteOK (International Remote)
    - We Work Remotely (International Remote Developer)
    - Remotive (International Remote Software Dev)
    - Jobicy (Global Remote Developer)
    - Arbeitnow (European & International Remote)
    - Wellfound (Startups & Tech Companies)
    - LinkedIn (Remote, Worldwide, India)
    """
    print("========================================")
    print("Starting Multi-Platform Job Search...")
    print("========================================")
    
    all_jobs = []
    
    # Run each source independently
    all_jobs.extend(fetch_remoteok_jobs())
    all_jobs.extend(fetch_weworkremotely_jobs())
    all_jobs.extend(fetch_remotive_jobs())
    all_jobs.extend(fetch_jobicy_jobs())
    all_jobs.extend(fetch_arbeitnow_jobs())
    all_jobs.extend(fetch_wellfound_jobs())
    all_jobs.extend(fetch_linkedin_jobs())
    
    print("========================================")
    print(f"Total raw jobs collected across all platforms: {len(all_jobs)}")
    print("========================================")
    return all_jobs
