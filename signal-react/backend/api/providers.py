from fastapi import APIRouter
from signald.providers import get_provider_chain

router = APIRouter()

@router.get("/providers")
async def get_providers():
    """Get the provider chain."""
    chain = get_provider_chain()
    # Don't expose API keys
    return [
        {
            "label": p["label"],
            "base_url": p["base_url"],
            "model": p["model"],
        }
        for p in chain
    ]