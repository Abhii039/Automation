import requests
from bs4 import BeautifulSoup
import time

def fetch_jobs(keywords, location):
    print(f"Fetching jobs for '{keywords}' in '{location}'...")
    url = f"https://www.linkedin.com/jobs-guest/jobs/api/seeMoreJobPostings/search?keywords={keywords}&location={location}&start=0"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers)
        if response.status_code != 200:
            print(f"Failed to fetch jobs for {location}. Status Code: {response.status_code}")
            return []
            
        soup = BeautifulSoup(response.text, 'html.parser')
        job_cards = soup.find_all("li")
        
        jobs = []
        for card in job_cards:
            try:
                job_id_elem = card.find("div", {"class": "base-card"})
                if not job_id_elem:
                    continue
                
                urn_str = job_id_elem.get("data-entity-urn")
                if not urn_str:
                    continue
                    
                job_id = urn_str.split("urn:li:jobPosting:")[1]
                
                title_elem = card.find("h3", {"class": "base-search-card__title"})
                company_elem = card.find("h4", {"class": "base-search-card__subtitle"})
                location_elem = card.find("span", {"class": "job-search-card__location"})
                
                if not (title_elem and company_elem and location_elem):
                    continue
                    
                title = title_elem.text.strip()
                company = company_elem.text.strip()
                location_text = location_elem.text.strip()
                link = f"https://www.linkedin.com/jobs/view/{job_id}"
                
                # Fetch job description
                jd_url = f"https://www.linkedin.com/jobs-guest/jobs/api/jobPosting/{job_id}"
                jd_response = requests.get(jd_url, headers=headers)
                jd_soup = BeautifulSoup(jd_response.text, 'html.parser')
                description_elem = jd_soup.find("div", {"class": "show-more-less-html__markup"})
                description = description_elem.text.strip() if description_elem else "Description not found."
                
                jobs.append({
                    "id": job_id,
                    "title": title,
                    "company": company,
                    "location": location_text,
                    "link": link,
                    "description": description
                })
                
                # Sleep briefly to avoid getting blocked quickly
                time.sleep(1) 
            except Exception as e:
                print(f"Error parsing a job card: {e}")
                continue
                
        return jobs
    except Exception as e:
        print(f"Error during fetching jobs: {e}")
        return []
