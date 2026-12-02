"""
signald/pipeline.py — single ingestion pipeline shared by the worker and the
Streamlit inline fallback. Raises PipelineError with a user-facing message on
bad input / failed fetches so nothing junk gets saved.
"""
import re
import time
from datetime import datetime

from signald.scrapers import (
    detect_input_type,
    fetch_url_content,
    fetch_instagram_content,
    fetch_reel_cards_with_vision,
    enrich_with_repos,
    is_instagram_carousel,
)
from signald.analyzer import analyze_content, run_enrichment

URL_RE = re.compile(r"https?://")
MIN_ARTICLE_CHARS = 800


class PipelineError(Exception):
    """Expected, user-facing failure (bad fetch, empty page, etc.)."""


def _resolve_type(raw_input: str, source_type: str | None) -> str:
    if not source_type or source_type.lower() in ("auto", "auto-detect", "autodetect"):
        return detect_input_type(raw_input)
    return source_type.lower()


def run_pipeline(
    raw_input: str,
    source_type: str | None = None,
    provider: str | None = None,
    tier_override: str | None = None,
    base_url: str | None = None,
    model_override: str | None = None,
    run_enrich: bool = True,
    api_key: str | None = None,
    log=print,
) -> tuple[dict, list[str]]:
    """Fetch → repo-enrich → analyze → (enrich) → build entry.

    Returns (entry, notices). Does NOT save; caller calls save_entry().
    """
    raw_input = raw_input.strip()
    if not raw_input:
        raise PipelineError("Empty input.")

    detected = _resolve_type(raw_input, source_type)
    content = raw_input
    instagram_meta = None
    repo_data: list = []
    notices: list[str] = []

    if URL_RE.match(raw_input):
        if detected == "instagram":
            if is_instagram_carousel(raw_input):
                log("Fetching Instagram carousel with vision...")
                content, instagram_meta = fetch_reel_cards_with_vision(raw_input)
                parts = ["Fetched carousel with vision"]
            else:
                log("Fetching Instagram post...")
                content, instagram_meta = fetch_instagram_content(raw_input)
                parts = ["Fetched Instagram post"]

            m = instagram_meta or {}
            if m.get("is_carousel"):
                parts.append(f"{len(m.get('cards') or [])} cards")
            if m.get("is_video"):
                parts.append("reel")
            t = m.get("transcript") or ""
            if t and not t.startswith("[transcription error"):
                parts.append("audio transcript")
            notices.append(" · ".join(parts) + f" ({len(content or '')} chars)")

            if not content or content.startswith("["):
                raise PipelineError(f"Couldn't fetch Instagram content: {(content or '')[:200]}")
        else:
            log(f"Fetching URL {raw_input[:60]}...")
            content = fetch_url_content(raw_input)
            if (not content or content.startswith("[Could not")
                    or content.strip() == raw_input or len(content) < MIN_ARTICLE_CHARS):
                raise PipelineError(
                    f"Couldn't get article text ({len(content or '')} chars). "
                    "Paste the article body instead of the URL."
                )
            notices.append(f"Fetched {len(content)} chars from URL")

    # Repo references → metadata
    log("Running repo enrichment...")
    enriched, repo_data = enrich_with_repos(content, raw_input)
    if repo_data:
        content = enriched
        n = len(repo_data)
        notices.append(f"{n} repo{'s' if n > 1 else ''} found")

    log(f"Analyzing via {provider or 'provider chain'}...")
    result = analyze_content(
        content, detected, provider, tier_override,
        base_url=base_url, model_override=model_override, api_key=api_key,
    )

    enrichment = None
    if run_enrich:
        log("Running secondary enrichment...")
        enrichment = run_enrichment(content, result, provider)

    entry = {
        "id": str(int(time.time() * 1000)),
        "created_at": datetime.now().isoformat(),
        "raw_url": raw_input if URL_RE.match(raw_input) else None,
        "source_type": detected,
        "instagram_meta": instagram_meta,
        "repos": repo_data,
        **result,
        "enrichment": enrichment or {},
        "model_used": result.get("_model_used", "unknown"),
    }
    return entry, notices
