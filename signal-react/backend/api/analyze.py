from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional

from signald.pipeline import run_pipeline, PipelineError
from signald.db import save_entry

router = APIRouter()

class AnalyzeRequest(BaseModel):
    raw_input: str
    source_type: Optional[str] = None
    provider: Optional[str] = None
    tier_override: Optional[str] = None
    base_url: Optional[str] = None
    model_override: Optional[str] = None
    run_enrich: bool = True
    api_key: Optional[str] = None

class AnalyzeResponse(BaseModel):
    entry: dict
    notices: list[str]

@router.post("/analyze", response_model=AnalyzeResponse)
def analyze_content(request: AnalyzeRequest):
    """Run the analysis pipeline on input content."""
    try:
        entry, notices = run_pipeline(
            raw_input=request.raw_input,
            source_type=request.source_type,
            provider=request.provider,
            tier_override=request.tier_override,
            base_url=request.base_url,
            model_override=request.model_override,
            run_enrich=request.run_enrich,
            api_key=request.api_key,
            log=print,
        )
        
        # Save the entry
        save_entry(entry)
        
        return {"entry": entry, "notices": notices}
    except PipelineError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")