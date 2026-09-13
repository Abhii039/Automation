import json
import os
import hashlib

TRACKER_FILE = os.path.join(os.path.dirname(__file__), "seen_jobs.json")

def _generate_job_hash(job):
    """
    Generates a unique signature for a job using its URL or title + company.
    """
    raw_key = job.get("link") or f"{job.get('title')}_{job.get('company')}"
    return hashlib.md5(raw_key.strip().lower().encode("utf-8")).hexdigest()

def load_seen_jobs():
    """Loads previously seen job hashes from seen_jobs.json."""
    if not os.path.exists(TRACKER_FILE):
        return set()
    try:
        with open(TRACKER_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
            return set(data)
    except Exception as e:
        print(f"Warning: Could not read {TRACKER_FILE}: {e}")
        return set()

def save_seen_jobs(seen_set):
    """Saves seen job hashes to seen_jobs.json."""
    try:
        data = list(seen_set)[-5000:]
        with open(TRACKER_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except Exception as e:
        print(f"Warning: Could not save to {TRACKER_FILE}: {e}")

def filter_unseen_jobs(jobs):
    """
    Filters out jobs that have already been seen in previous runs
    or duplicated in the current run.
    """
    seen_hashes = load_seen_jobs()
    unique_unseen = []
    current_batch_hashes = set()

    for job in jobs:
        h = _generate_job_hash(job)
        if h not in seen_hashes and h not in current_batch_hashes:
            current_batch_hashes.add(h)
            unique_unseen.append(job)

    return unique_unseen

def mark_jobs_as_seen(jobs):
    """Marks a list of jobs as seen and saves to disk."""
    seen_hashes = load_seen_jobs()
    for job in jobs:
        seen_hashes.add(_generate_job_hash(job))
    save_seen_jobs(seen_hashes)
