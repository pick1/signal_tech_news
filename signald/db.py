"""SQLite operations for SIGNAL."""

import sqlite3
import json
import logging
from datetime import datetime
from signald.config import DB_PATH

log = logging.getLogger("signal.db")

def get_db() -> sqlite3.Connection:
    """Return a singleton SQLite connection."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    _ensure_schema(conn)
    return conn

def _ensure_schema(conn: sqlite3.Connection):
    """Create necessary tables if they don't exist."""
    # Entries table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS entries (
            doc_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            raw_url TEXT,
            source_type TEXT,
            instagram_meta TEXT,
            repos TEXT,
            title TEXT,
            summary TEXT,
            verdict TEXT,
            category TEXT,
            tags TEXT,
            implementability TEXT,
            work_relevance TEXT,
            opencode_fit TEXT,
            confidence REAL,
            model_used TEXT,
            enrichment TEXT
        )
    """)
    
    # Jobs table
    conn.execute("""
        CREATE TABLE IF NOT EXISTS jobs (
            id TEXT PRIMARY KEY,
            raw_input TEXT,
            source_type TEXT,
            provider TEXT,
            tier_override TEXT,
            base_url TEXT,
            model_override TEXT,
            run_enrich INTEGER,
            status TEXT DEFAULT 'queued',
            error TEXT,
            created_at TEXT,
            updated_at TEXT,
            entry_id TEXT
        )
    """)
    conn.commit()

# ─── Entries API ──────────────────────────────────────────────────────────

def load_entries() -> list[dict]:
    """Load all entries, sorted newest-first."""
    conn = get_db()
    rows = conn.execute("SELECT * FROM entries ORDER BY created_at DESC").fetchall()
    
    entries = []
    for row in rows:
        entry = dict(row)
        entry["id"] = entry.get("doc_id")  # legacy key used by app/mcp
        # Deserialize JSON fields
        for field in ["instagram_meta", "repos", "tags", "enrichment"]:
            val = entry.get(field)
            if val:
                try:
                    entry[field] = json.loads(val)
                except (json.JSONDecodeError, TypeError):
                    pass
        entries.append(entry)
    return entries

def save_entry(entry: dict) -> int:
    """Insert an entry and return its doc_id."""
    conn = get_db()
    doc_id = str(entry.get("doc_id") or entry.get("id") or int(datetime.now().timestamp() * 1000))
    entry["id"] = entry["doc_id"] = doc_id
    
    # Prepare data for insertion
    fields = [
        "doc_id", "created_at", "raw_url", "source_type", "instagram_meta",
        "repos", "title", "summary", "verdict", "category", "tags",
        "implementability", "work_relevance", "opencode_fit", "confidence",
        "model_used", "enrichment"
    ]
    
    values = []
    for f in fields:
        val = entry.get(f)
        if f in ["instagram_meta", "repos", "tags", "enrichment"] and val is not None:
            val = json.dumps(val)
        values.append(val)
        
    placeholders = ", ".join(["?"] * len(fields))
    query = f"INSERT OR REPLACE INTO entries ({', '.join(fields)}) VALUES ({placeholders})"
    
    conn.execute(query, values)
    conn.commit()
    return doc_id

_JSON_FIELDS = ("instagram_meta", "repos", "tags", "enrichment")
_ENTRY_COLS = ("created_at", "raw_url", "source_type", "instagram_meta", "repos", "title",
               "summary", "verdict", "category", "tags", "implementability", "work_relevance",
               "opencode_fit", "confidence", "model_used", "enrichment")


def _row_to_entry(row) -> dict:
    entry = dict(row)
    entry["id"] = entry.get("doc_id")
    for f in _JSON_FIELDS:
        v = entry.get(f)
        if v:
            try:
                entry[f] = json.loads(v)
            except (json.JSONDecodeError, TypeError):
                pass
    return entry


def get_entry(doc_id: str) -> dict | None:
    """Fetch one entry by doc_id."""
    row = get_db().execute("SELECT * FROM entries WHERE doc_id = ?", (str(doc_id),)).fetchone()
    return _row_to_entry(row) if row else None


def update_entry(doc_id: str, fields: dict) -> bool:
    """Update known columns of one entry. Unknown keys are ignored. Returns True if a row changed."""
    cols = [k for k in fields if k in _ENTRY_COLS]
    if not cols:
        return False
    vals = [json.dumps(fields[k]) if k in _JSON_FIELDS and fields[k] is not None else fields[k] for k in cols]
    conn = get_db()
    cur = conn.execute(
        f"UPDATE entries SET {', '.join(c + ' = ?' for c in cols)} WHERE doc_id = ?",
        (*vals, str(doc_id)),
    )
    conn.commit()
    return cur.rowcount == 1


def delete_entry(doc_id: str):
    """Remove an entry by its doc_id."""
    conn = get_db()
    conn.execute("DELETE FROM entries WHERE doc_id = ?", (str(doc_id),))
    conn.commit()

def search_entries(query: str, field: str = None) -> list[dict]:
    """Search entries; if field is None, search across title/summary/verdict/tags."""
    conn = get_db()
    q_lower = query.lower()
    
    if field:
        sql = f"SELECT * FROM entries WHERE LOWER({field}) LIKE ?"
        params = [f"%{q_lower}%"]
    else:
        sql = """
            SELECT * FROM entries 
            WHERE LOWER(title) LIKE ? 
               OR LOWER(summary) LIKE ? 
               OR LOWER(verdict) LIKE ?
               OR LOWER(tags) LIKE ?
        """
        params = [f"%{q_lower}%", f"%{q_lower}%", f"%{q_lower}%", f"%{q_lower}%"]
    
    rows = conn.execute(sql, params).fetchall()
    
    entries = []
    for row in rows:
        entry = dict(row)
        entry["id"] = entry.get("doc_id")  # legacy key used by app/mcp
        for field in ["instagram_meta", "repos", "tags", "enrichment"]:
            val = entry.get(field)
            if val:
                try:
                    entry[field] = json.loads(val)
                except (json.JSONDecodeError, TypeError):
                    pass
        entries.append(entry)
    return entries

def get_stats() -> dict:
    """Return aggregate statistics over the whole database."""
    entries = load_entries()
    if not entries:
        return {"total": 0}
    
    from collections import Counter
    cats = Counter(e.get("category", "unknown") for e in entries)
    sources = Counter(e.get("source_type", "unknown") for e in entries)
    all_tags = []
    for e in entries:
        all_tags.extend(e.get("tags") or [])
    top_tags = Counter(all_tags).most_common(10)
    
    return {
        "total": len(entries),
        "categories": dict(cats),
        "sources": dict(sources),
        "top_tags": top_tags,
    }

# ─── Jobs API ─────────────────────────────────────────────────────────────

def enqueue_job(job_data: dict):
    """Create a new job in the queue."""
    conn = get_db()
    job_id = job_data.get("id") or str(int(datetime.now().timestamp() * 1000))
    
    fields = [
        "id", "raw_input", "source_type", "provider", "tier_override",
        "base_url", "model_override", "run_enrich", "status", 
        "error", "created_at", "updated_at", "entry_id"
    ]
    
    values = []
    now = datetime.now().isoformat()
    for f in fields:
        val = job_data.get(f)
        if f == "id": val = job_id
        if f == "created_at" or f == "updated_at": val = now
        if f == "run_enrich" and val is None: val = 1 # Default to True
        if f == "status" and val is None: val = "queued"
        values.append(val)
        
    placeholders = ", ".join(["?"] * len(fields))
    query = f"INSERT INTO jobs ({', '.join(fields)}) VALUES ({placeholders})"
    
    conn.execute(query, values)
    conn.commit()
    return job_id

#def claim_job() -> dict | None:
#    """Atomically claim a queued job."""
#    conn = get_db()
#    now = datetime.now().isoformat()
#    # Using SQLite's RETURNING clause for atomic claim (requires SQLite 3.35+)
#    query = """
#        UPDATE jobs 
#        SET status = 'running', updated_at = ?
#        WHERE id = (
#            SELECT id FROM jobs 
#            WHERE status = 'queued' 
#            ORDER BY created_at ASC 
#            LIMIT 1
#        )
#        RETURNING *
#    """
#    row = conn.execute(query, (now,)).fetchone()
#    if row:
#        conn.commit()
#        return dict(row)
#    return None

def claim_job() -> dict | None:
    """Atomically claim a queued job (SQLite < 3.35 compatible, no RETURNING)."""
    conn = get_db()
    for _ in range(5):  # retry if another worker wins the race
        cand = conn.execute(
            "SELECT id FROM jobs WHERE status = 'queued' "
            "ORDER BY created_at ASC LIMIT 1"
        ).fetchone()
        if cand is None:
            return None
        job_id = cand[0]
        now = datetime.now().isoformat()
        cur = conn.execute(
            "UPDATE jobs SET status = 'running', updated_at = ? "
            "WHERE id = ? AND status = 'queued'",
            (now, job_id),
        )
        if cur.rowcount == 1:
            row = conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
            conn.commit()
            return dict(row)
        conn.commit()  # lost the race; release and retry
    return None


def update_job_status(job_id: str, status: str, error: str = None, entry_id: str = None):
    """Update job progress/status."""
    conn = get_db()
    now = datetime.now().isoformat()
    
    if error is not None:
        conn.execute(
            "UPDATE jobs SET status = ?, error = ?, updated_at = ? WHERE id = ?",
            (status, error, now, job_id)
        )
    elif entry_id is not None:
        conn.execute(
            "UPDATE jobs SET status = ?, entry_id = ?, updated_at = ? WHERE id = ?",
            (status, entry_id, now, job_id)
        )
    else:
        conn.execute(
            "UPDATE jobs SET status = ?, updated_at = ? WHERE id = ?",
            (status, now, job_id)
        )
    conn.commit()

MAX_ATTEMPTS = 3


def _ensure_jobs_attempts(conn):
    cols = {r[1] for r in conn.execute("PRAGMA table_info(jobs)")}
    if "attempts" not in cols:
        conn.execute("ALTER TABLE jobs ADD COLUMN attempts INTEGER DEFAULT 0")
        conn.commit()


def get_jobs_feed(limit: int = 50) -> list[dict]:
    """Return recent jobs for the UI."""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM jobs ORDER BY created_at DESC LIMIT ?", (limit,)
    ).fetchall()
    return [dict(r) for r in rows]


def retry_job(job_id: str):
    """Move a failed job back to queued (manual retry resets the attempt count)."""
    conn = get_db()
    _ensure_jobs_attempts(conn)
    conn.execute(
        "UPDATE jobs SET status = 'queued', error = NULL, attempts = 0, updated_at = ? WHERE id = ?",
        (datetime.now().isoformat(), job_id),
    )
    conn.commit()


def requeue_running_jobs():
    """On worker startup: jobs left 'running' were interrupted (likely killed the worker).
    Count the attempt; requeue if under MAX_ATTEMPTS, otherwise mark failed."""
    conn = get_db()
    _ensure_jobs_attempts(conn)
    now = datetime.now().isoformat()
    conn.execute(
        "UPDATE jobs SET attempts = COALESCE(attempts, 0) + 1, updated_at = ? WHERE status = 'running'",
        (now,),
    )
    conn.execute(
        "UPDATE jobs SET status = 'failed', "
        "error = 'Interrupted ' || attempts || 'x (worker died mid-job); not auto-retrying', updated_at = ? "
        "WHERE status = 'running' AND attempts >= ?",
        (now, MAX_ATTEMPTS),
    )
    conn.execute("UPDATE jobs SET status = 'queued' WHERE status = 'running'")
    conn.commit()


def truncate():
    """Clear everything (used by UI debug/clear)."""
    conn = get_db()
    conn.execute("DELETE FROM entries")
    conn.execute("DELETE FROM jobs")
    conn.commit()
