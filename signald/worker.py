import time
import signal
import logging
import traceback

from signald.db import claim_job, update_job_status, requeue_running_jobs, save_entry
from signald.analyzer import set_notification_callback
from signald.pipeline import run_pipeline, PipelineError

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [SIGNAL-WORKER:%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
    force=True,  # signald modules configure logging on import; override it
)
log = logging.getLogger("signal.worker")

keep_running = True


def signal_handler(signum, frame):
    global keep_running
    log.info(f"Received signal {signum}. Shutting down after current job...")
    keep_running = False


signal.signal(signal.SIGTERM, signal_handler)
signal.signal(signal.SIGINT, signal_handler)

# Provider fallback notices → journal instead of st.toast
set_notification_callback(lambda msg, icon="": log.info(f"{icon} {msg}".strip()))


def process_job(job: dict):
    job_id = job["id"]
    raw_input = job.get("raw_input") or ""
    log.info(f"Starting job {job_id} ({raw_input[:50]!r})")
    try:
        entry, notices = run_pipeline(
            raw_input,
            source_type=job.get("source_type"),
            provider=job.get("provider"),
            tier_override=job.get("tier_override"),
            base_url=job.get("base_url"),
            model_override=job.get("model_override"),
            run_enrich=bool(job.get("run_enrich", 1)),
            log=log.info,
        )
        for n in notices:
            log.info(n)
        entry_id = save_entry(entry)
        update_job_status(job_id, "done", entry_id=str(entry_id))
        log.info(f"Job {job_id} done → entry {entry_id}")
    except PipelineError as e:
        log.warning(f"Job {job_id} rejected: {e}")
        update_job_status(job_id, "failed", error=str(e))
    except Exception as e:
        log.error(f"Job {job_id} failed: {type(e).__name__}: {e}")
        log.error(traceback.format_exc())
        update_job_status(job_id, "failed", error=f"{type(e).__name__}: {e}")


def main():
    log.info("Worker started. Polling for jobs...")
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
