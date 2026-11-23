import time
import signal
import logging
import sys
import traceback
from datetime import datetime

from signald.db import get_db, claim_job, update_job_status, enqueue_job, requeue_running_jobs, retry_job
from signald.scrapers import (
    detect_input_type,
    fetch_url_content,
    fetch_instagram_content,
    enrich_with_repos,
    is_instagram_carousel
)
from signald.analyzer import analyze_content, run_enrichment
from signald.config import INSTAGRAM_RE

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [SIGNAL-WORKER:%(levelname)s] %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger("signal.worker")

# Global for graceful shutdown
keep_running = True

def signal_handler(signum, frame):
    global keep_running
    log.info(f"Received signal {signum}. Shutting down gracefully...")
    keep_running = False

signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)

def process_job(job):
    job_id = job['id']
    raw_input = job['raw_input']
    source_type = job['source_type']
    provider = job['provider']
    tier_override = job['tier_override']
    base_url = job['base_url']
    model_override = job['model_override']
    run_enrich = bool(job['run_enrich'])
    
    log.info(f"Starting job {job_id} ({raw_input[:50]}...)")
    
    try:
        # 1. Determine Input Type and Fetch Content
        detected = detect_input_type(raw_input) if source_type == "auto-detect" else source_type
        content = ""
        instagram_meta = None
        repo_data = []
        
        if raw_input.startswith("http"):
            if detected == "instagram":
                if is_instagram_carousel(raw_input):
                    log.info("Detected Instagram carousel. Fetching with vision...")
                    # Note: vision_analyze is not available here; 
                    # We'll fall back to standard fetch if we can't do vision in a headless worker
                    # or rely on the fact that the worker might have access to tools if run via agent.
                    # Since this is a systemd service, we'll use standard fetch.
                    content, instagram_meta = fetch_instagram_content(raw_input)
                else:
                    log.info("Fetching Instagram post...")
                    content, instagram_meta = fetch_instagram_content(raw_input)
            else:
                log.info("Fetching URL content...")
                content = fetch_url_content(raw_input)
                if not content or "[Could not" in content:
                    raise ValueError(f"Failed to fetch URL content: {content[:100]}")
        else:
            # Manual text entry
            content = raw_input
            detected = "article"

        # 2. Enrich with Repos
        log.info("Running repo enrichment...")
        enriched_content, repo_data = enrich_with_repos(content, raw_input)
        content = enriched_content
        
        # 3. Analyze Content (LLM)
        log.info(f"Analyzing via {provider}...")
        result = analyze_content(
            content, detected, provider, tier_override,
            base_url=base_url, model_override=model_override
        )
        
        # 4. Run Enrichment (if requested)
        enrichment = None
        if run_enrich:
            log.info("Running secondary enrichment...")
            enrichment = run_enrichment(content, result, provider)
            
        # 5. Save Entry
        log.info("Saving entry to database...")
        entry = {
            "id": str(int(datetime.now().timestamp() * 1000)),
            "created_at": datetime.now().isoformat(),
            "raw_url": raw_input if raw_input.startswith("http") else None,
            "source_type": detected,
            "instagram_meta": instagram_meta,
            "repos": repo_data,
            **result,
            "enrichment": enrichment or {},
            "model_used": result.get("_model_used", "unknown"),
        }
        
        from signald.db import save_entry
        entry_id = save_entry(entry)
        
        # 6. Mark Job as Done
        update_job_status(job_id, "done", entry_id=entry_id)
        log.info(f"Job {job_id} completed successfully. Entry ID: {entry_id}")

    except Exception as e:
        error_msg = f"{type(e).__name__}: {str(e)}"
        log.error(f"Job {job_id} failed: {error_msg}")
        log.error(traceback.format_exc())
        update_job_status(job_id, "failed", error=error_msg)

def main():
    log.info("Worker started. Polling for jobs...")
    
    # Recovery on startup
    from signald.db import requeue_running_jobs
    log.info("Running recovery for stuck jobs...")
    requeue_running_jobs()
    
    while keep_running:
        job = claim_job()
        if job:
            process_job(job)
        else:
            time.sleep(3)
            
    log.info("Worker stopped.")

if __name__ == "__main__":
    main()
