import schedule
import time
from job_searcher import fetch_jobs
from ai_evaluator import evaluate_job
from notifier import send_email

def run_automation():
    print("----------------------------------------")
    print(f"Running job search automation at {time.strftime('%Y-%m-%d %H:%M:%S')}")
    
    locations = ["Ahmedabad", "Rajkot", "Pune"]
    # We will use URL-friendly keywords
    keywords = ["Software Developer", "React", "ASP.NET", "Fresher"]
    
    all_matched_jobs = []
    
    for loc in locations:
        for keyword in keywords:
            jobs = fetch_jobs(keyword, loc)
            print(f"Found {len(jobs)} jobs for '{keyword}' in '{loc}'. Evaluating...")
            
            for job in jobs:
                is_match, analysis = evaluate_job(job)
                if is_match:
                    print(f"*** Match found: {job['title']} at {job['company']} ***")
                    all_matched_jobs.append((job, analysis))
                    
            # Avoid hitting rate limits between searches
            time.sleep(2)
            
    if all_matched_jobs:
        print(f"Sending email with {len(all_matched_jobs)} matches...")
        send_email(all_matched_jobs)
    else:
        print("No matches found this run.")
    print("Automation run complete.")
    print("----------------------------------------")

if __name__ == "__main__":
    import sys
    if "--run-once" in sys.argv:
        print("Running once for cloud automation...")
        run_automation()
    else:
        print("Starting Job Automation Scheduler.")
        print("Will run immediately, then every 8 hours.")
        
        # Run once immediately
        run_automation()
        
        # Schedule to run every 8 hours
        schedule.every(8).hours.do(run_automation)
        
        while True:
            schedule.run_pending()
            time.sleep(60)
