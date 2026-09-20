import os
import time
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

api_key = os.getenv("GEMINI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

CANDIDATE_PROFILE = """
Candidate: Abhi Dobariya
Current Role: Full Stack Developer / Software Developer
Production Experience: 11 months production experience (Junior / Early Career Full Stack Developer)
Core Tech Stack:
- Frontend: React.js, TypeScript, JavaScript, HTML5, CSS3, Material-UI, Tailwind CSS
- Backend: ASP.NET Core, C#, Web API, Node.js, Python, RESTful Services
- Databases: Microsoft SQL Server, PostgreSQL, SQLite, Vector Databases (ChromaDB)
- AI & Tools: LLM Integration, RAG, Ollama, Gemini API, CLI Development, Git, Docker basics

Featured Projects:
1. Bug Detector CLI Tool: Built with TypeScript, Node.js, SQLite, Ollama, Gemini API, and RAG.
2. Dynamic Form Management: React (TypeScript) frontend + ASP.NET Web API backend + SQL Server.
3. Blogging Platform: Full-stack application with React.js, ASP.NET Core, and Material-UI.

Target Roles: SDE 1 / Software Development Engineer (Entry Level), Software Engineer I/II,
Full Stack Developer, React Developer, ASP.NET / .NET Developer, Software Engineer.
Target Locations: 
- Remote (Worldwide / Global / Anywhere / US & EU remote friendly)
- India (Remote, Hybrid, or On-site)
Target Compensation: Open to international salaries (USD/EUR, competitive remote rates) or 5-6+ LPA in India.
"""

def evaluate_job(job):
    """
    Evaluates a job listing using Gemini 2.5 Flash against candidate's profile.
    Returns (is_match: bool, analysis: str).
    """
    if not api_key or api_key == "your_gemini_api_key":
        print("Gemini API key is not configured. Skipping evaluation.")
        return False, ""

    model = genai.GenerativeModel("gemini-2.5-flash")
    
    prompt = f"""
You are an expert technical AI recruiter reviewing an international job opportunity for candidate Abhi Dobariya.

Candidate Profile:
{CANDIDATE_PROFILE}

Job Listing to Evaluate:
- Platform: {job.get('source', 'Web')}
- Title: {job.get('title')}
- Company: {job.get('company')}
- Location: {job.get('location')}
- Link: {job.get('link')}

Job Description / Summary:
{job.get('description', '')[:3500]}

Evaluation Guidelines:
1. Tech Stack Match:
   - Strong preference for Full Stack, React, TypeScript, ASP.NET / .NET / C#, or SQL / database roles.
   - Also consider software developer roles where candidate's strong foundation in React + TypeScript + Backend is applicable.
2. Experience Level:
   - Candidate has 11 months production experience + strong projects.
   - STRONG preference for SDE 1 / Software Engineer I / Early Career / Graduate / Associate roles.
   - Acceptable: Fresher, Entry-level, Junior, Associate, Early Career (0-2 years), or any role that does NOT explicitly require 4+ years of senior experience.
   - REJECT: Strictly Senior, Staff, Lead, Architect, or 5+ years mandatory requirement.
3. Location / Remote Eligibility:
   - Accept: Remote (Worldwide, Anywhere, Global, Remote-friendly, US/EU/UK remote where international candidates can apply, or India).
   - REJECT: Only if the job strictly demands on-site physical residency in a foreign country (e.g., "Must be physically residing in Dallas, Texas on-site").
4. Compensation:
   - Accept competitive international USD/EUR rates or 5-6+ LPA for Indian roles.

Decision:
- If this position is NOT a good fit, reply ONLY with the word "NO".
- If this position IS a good fit, reply starting with "YES" on the first line, followed by exactly 3 crisp bullet points:
  * Skill Match: How the job aligns with their React, TypeScript, ASP.NET, or SQL skills.
  * Experience & Role Fit: Why it fits their 11-month early-career / junior background.
  * Work Mode & Advantage: Remote/international aspect and key highlight from the posting.
"""

    max_retries = 3
    for attempt in range(max_retries):
        try:
            response = model.generate_content(prompt)
            text = response.text.strip()
            
            if text.startswith("YES"):
                lines = text.split("\n")[1:]
                analysis = "\n".join(lines).strip()
                return True, analysis
            return False, ""
        except Exception as e:
            err_msg = str(e)
            if "429" in err_msg or "ResourceExhausted" in err_msg:
                wait_time = (attempt + 1) * 5
                print(f"[Gemini] Quota rate limit hit. Pausing {wait_time}s before retry...")
                time.sleep(wait_time)
            else:
                print(f"[Gemini] Error evaluating '{job.get('title')}': {e}")
                return False, ""

    return False, ""
