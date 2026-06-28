import os
import google.generativeai as genai
from dotenv import load_dotenv

load_dotenv()

# Configure the API key
api_key = os.getenv("GEMINI_API_KEY")
if api_key:
    genai.configure(api_key=api_key)

RESUME_TEXT = """
Abhi Dobariya
Role: Full Stack Developer / Software Developer
Experience: 11 months production experience (Fresher/Junior)
Target Salary: 5-6 Lakhs Per Annum (LPA)
Skills: C#, JavaScript, TypeScript, Python, Java, HTML, React, Microsoft SQL Server, ASP.NET Core, LLM Integration, RAG, Ollama, Vector Databases, CLI Development, MCP.
Projects: 
1. Bug Detector CLI tool using Node.js, TypeScript, SQLite, Ollama, Gemini/DeepSeek API, and RAG.
2. Dynamic Form Management module using React (TypeScript) and ASP.NET Web API.
3. Blogging Website using React.js, ASP.net, Material-UI.
Education: B-Tech in Computer Science (Sept 2022 - June 2026), CGPA: 9.52/10.0.
"""

def evaluate_job(job):
    if not api_key or api_key == "your_gemini_api_key":
        print("Gemini API key is not configured. Skipping evaluation.")
        return False, ""

    model = genai.GenerativeModel('gemini-2.5-flash')
    
    prompt = f"""
    You are an expert AI recruiter. Evaluate the following job description to see if it is a good match for the candidate.
    
    Candidate Profile:
    {RESUME_TEXT}
    Target Locations: Ahmedabad, Rajkot, Pune.
    Target Experience Level: 0-1 years (Entry-level, Fresher, or Junior).
    Target Salary: 5-6 LPA (if mentioned in JD, ensure it's around this range. If not mentioned, ignore).
    
    Job Details:
    Title: {job['title']}
    Company: {job['company']}
    Location: {job['location']}
    Description: {job['description']}
    
    Task:
    1. Determine if this job is a strong match for the candidate's skills (React, ASP.NET, C#, Python, etc.) and experience level (Fresher/0-1 years).
    2. If it is NOT a match (e.g., requires 3+ years experience, entirely wrong tech stack), respond with exactly the word "NO".
    3. If it IS a match, respond starting with "YES" followed by exactly 3 bullet points explaining why it's a good fit or highlighting key requirements.
    
    Response format if match:
    YES
    - Point 1
    - Point 2
    - Point 3
    """
    
    try:
        response = model.generate_content(prompt)
        text = response.text.strip()
        if text.startswith("YES"):
            # Return the points
            lines = text.split("\n")[1:] # Skip the YES
            return True, "\n".join(lines).strip()
        return False, ""
    except Exception as e:
        print(f"Error evaluating job '{job['title']}': {e}")
        return False, ""
