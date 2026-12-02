from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from pydantic import BaseModel

from signald.db import enqueue_job, get_jobs_feed, retry_job, update_job_status

router = APIRouter()

class JobResponse(BaseModel):
    id: str
    raw_input: str
    source_type: str
    provider: str | None
    tier_override: str | None
    base_url: str | None
    model_override: str | None
    run_enrich: int
    status: str
    error: str | None
    created_at: str
    updated_at: str
    entry_id: str | None
    attempts: int | None = None

class JobListResponse(BaseModel):
    jobs: list[JobResponse]
    total: int

class JobCreateRequest(BaseModel):
    raw_input: str
    source_type: str
    provider: str
    tier_override: str | None = None
    base_url: str | None = None
    model_override: str | None = None
    run_enrich: int = 1

@router.get("/jobs", response_model=JobListResponse)
async def list_jobs(
    status: Optional[str] = Query(None),
    limit: int = Query(50, ge=1, le=200),
):
    """Get recent jobs with optional status filter."""
    jobs = get_jobs_feed(limit=limit)
    
    if status:
        jobs = [j for j in jobs if j.get("status") == status]
    
    return {"jobs": jobs, "total": len(jobs)}

@router.post("/jobs", response_model=JobResponse, status_code=201)
async def create_job(job_data: JobCreateRequest):
    """Create a new job in the queue."""
    job_id = enqueue_job(job_data.model_dump())
    # Fetch the created job
    from signald.db import get_db
    conn = get_db()
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=500, detail="Failed to create job")
    return dict(row)

@router.post("/jobs/{job_id}/retry", response_model=JobResponse)
async def retry_job_by_id(job_id: str):
    """Retry a failed job."""
    from signald.db import get_db
    conn = get_db()
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="Job not found")
    
    job = dict(row)
    if job.get("status") != "failed":
        raise HTTPException(status_code=400, detail="Only failed jobs can be retried")
    
    retry_job(job_id)
    
    # Fetch updated job
    row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
    return dict(row)