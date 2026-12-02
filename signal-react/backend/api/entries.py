from fastapi import APIRouter, HTTPException, Query
from typing import Optional
from pydantic import BaseModel

from signald.db import load_entries, save_entry, get_entry, update_entry, delete_entry, search_entries
from signald.config import CAT_COLORS, CAT_LABELS

router = APIRouter()

class EntryResponse(BaseModel):
    id: str
    doc_id: str
    created_at: str
    raw_url: str | None
    source_type: str
    instagram_meta: dict | None
    repos: list[dict] | None
    title: str
    summary: str
    verdict: str
    category: str
    tags: list[str] | None
    implementability: str
    work_relevance: str
    opencode_fit: str
    confidence: float
    model_used: str | None = None
    enrichment: dict | None
    laya_decision: str | None = None
    laya_confidence: float | None = None
    next_steps: list[str] | None = None

class EntryListResponse(BaseModel):
    entries: list[EntryResponse]
    total: int

@router.get("/entries", response_model=EntryListResponse)
async def list_entries(
    search: Optional[str] = Query(None),
    category: Optional[str] = Query(None),
    limit: int = Query(500, ge=1, le=1000),
    offset: int = Query(0, ge=0),
):
    """Get all entries with optional search and filter."""
    if search:
        entries = search_entries(search)
    else:
        entries = load_entries()
    
    if category:
        entries = [e for e in entries if e.get("category") == category]
    
    total = len(entries)
    entries = entries[offset:offset + limit]
    
    # Ensure model_used is never None for response validation
    for e in entries:
        if e.get("model_used") is None:
            e["model_used"] = "unknown"
    
    return {"entries": entries, "total": total}

@router.get("/entries/{doc_id}", response_model=EntryResponse)
async def get_entry_by_id(doc_id: str):
    """Get a single entry by doc_id."""
    entry = get_entry(doc_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    if entry.get("model_used") is None:
        entry["model_used"] = "unknown"
    return entry

@router.post("/entries", response_model=EntryResponse, status_code=201)
async def create_entry(entry_data: dict):
    """Create a new entry directly (bypasses pipeline)."""
    doc_id = save_entry(entry_data)
    entry = get_entry(doc_id)
    if not entry:
        raise HTTPException(status_code=500, detail="Failed to create entry")
    if entry.get("model_used") is None:
        entry["model_used"] = "unknown"
    return entry

@router.patch("/entries/{doc_id}", response_model=EntryResponse)
async def update_entry_by_id(doc_id: str, fields: dict):
    """Update an entry."""
    success = update_entry(doc_id, fields)
    if not success:
        raise HTTPException(status_code=404, detail="Entry not found or no valid fields")
    entry = get_entry(doc_id)
    if entry.get("model_used") is None:
        entry["model_used"] = "unknown"
    return entry

@router.delete("/entries/{doc_id}", status_code=204)
async def delete_entry_by_id(doc_id: str):
    """Delete an entry."""
    entry = get_entry(doc_id)
    if not entry:
        raise HTTPException(status_code=404, detail="Entry not found")
    delete_entry(doc_id)
    return None

@router.get("/categories")
async def get_categories():
    """Get category colors and labels."""
    return {
        "colors": CAT_COLORS,
        "labels": CAT_LABELS,
    }