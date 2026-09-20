import schedule
import time
import sys

# Ensure immediate real-time console printing
try:
    sys.stdout.reconfigure(line_buffering=True)
except Exception:
    pass

from job_searcher import fetch_all_jobs
from ai_evaluator import evaluate_job
from notifier import send_email
import tracker

def run_automation(force=False):
    print("------------------------------------------------------------")
    print(f"Starting Multi-Platform Job Search & AI Evaluation at {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("Focus: SDE 1 / Entry-Level Full Stack Developer (React, ASP.NET, TypeScript, SQL)")
    print("Sources: Company Career Sites (Honeywell, NeoSOFT, Stripe, Databricks, MongoDB,")
    print("         GitLab, Elastic, Cloudflare) + LinkedIn, WWR, Remotive, Jobicy, Arbeitnow, Wellfound")
    print("------------------------------------------------------------")

    # 1. Fetch from company career sites + all job boards
    raw_jobs = fetch_all_jobs()
    print(f"\n[Step 1] Collected {len(raw_jobs)} total matching jobs across all platforms.")
    
    # 2. Deduplicate and filter out previously evaluated/seen jobs
    if force:
        jobs_to_evaluate = raw_jobs
        print(f"[Step 2] Force mode active: Evaluating all {len(jobs_to_evaluate)} jobs without cache filter.")
    else:
        jobs_to_evaluate = tracker.filter_unseen_jobs(raw_jobs)
        print(f"[Step 2] After deduplication & history filter: {len(jobs_to_evaluate)} brand new jobs to evaluate.")
        
    if not jobs_to_evaluate:
        print("No new jobs found since the last run. All caught up!")
        print("------------------------------------------------------------")
        return
        
    # Limit max evaluations per batch to stay safely within API quotas.
    # Company career site jobs are fetched first and get priority.
    batch_limit = 50
    if len(jobs_to_evaluate) > batch_limit:
        print(f"Prioritizing top {batch_limit} newest jobs for AI evaluation to conserve API quota.")
        jobs_to_evaluate = jobs_to_evaluate[:batch_limit]
        
    # 3. AI Evaluation using Gemini 2.5 Flash
    all_matched_jobs = []
    print(f"\n[Step 3] Evaluating {len(jobs_to_evaluate)} jobs with Gemini AI recruiter...")
    
    for i, job in enumerate(jobs_to_evaluate, 1):
        print(f"[{i}/{len(jobs_to_evaluate)}] [{job.get('source')}] Evaluating: {job.get('title')} at {job.get('company')}...")
        is_match, analysis = evaluate_job(job)
        
        if is_match:
            print(f"  >>> MATCH FOUND: {job.get('title')} ({job.get('source')})")
            all_matched_jobs.append((job, analysis))
            
        # Pacing between Gemini calls to respect API limits
        time.sleep(1.2)
        
    # 4. Mark these evaluated jobs as seen so they are not re-processed
    tracker.mark_jobs_as_seen(jobs_to_evaluate)
    
    # 5. Dispatch notifications if matches were found
    print(f"\n[Step 4] Evaluation complete. Found {len(all_matched_jobs)} strong matches.")
    if all_matched_jobs:
        print(f"Sending email notification with {len(all_matched_jobs)} matches...")
        send_email(all_matched_jobs)
    else:
        print("No new matches met the strict candidate criteria this run.")
        
    print("------------------------------------------------------------")
    print(f"Automation cycle finished at {time.strftime('%Y-%m-%d %H:%M:%S')}")
    print("------------------------------------------------------------\n")

if __name__ == "__main__":
    force_mode = "--force" in sys.argv
    run_once = "--run-once" in sys.argv

    if run_once:
        print("Running once for cloud / CI automation...")
        run_automation(force=force_mode)
    else:
        print("==================================================")
        print("   AI Job Hunting Assistant (Multi-Source)")
        print("   Running immediately, then scheduled every 8 hours.")
        print("==================================================")
        
        run_automation(force=force_mode)
        
        schedule.every(8).hours.do(run_automation)
        
        while True:
            schedule.run_pending()
            time.sleep(60)
