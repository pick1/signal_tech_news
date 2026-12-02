from fastapi import APIRouter
from signald.db import get_stats

router = APIRouter()

@router.get("/stats")
async def get_statistics():
    """Get aggregate statistics."""
    return get_stats()