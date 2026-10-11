"""LLM analysis for SIGNAL.

Supports Ollama (local) and OpenAI-compatible API providers with
content-type routing, model tiers, and automatic fallback.
"""

import json
import logging
import re

import ollama
import requests

# ─── Logging ─────────────────────────────────────────────────────────────────
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [SIGNAL:%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("signal.analyzer")

from signald.config import (
    MODEL_TIERS,
    SOURCE_TIER,
    SYSTEM_PROMPT,
    OPENAI_BASE_URL,
    OPENAI_API_KEY,
    FALLBACK_ENABLED,
    OLLAMA_MODEL,
    ENRICHMENT_REQUESTS,
)
from signald.laya_verdict import generate_verdict
# Callback for UI notifications (injected by app.py if needed)
_notification_callback = None


def set_notification_callback(callback):
    """Register a callback for non-critical notifications (e.g., fallback warnings)."""
    global _notification_callback
    _notification_callback = callback


def _notify(msg: str, icon: str = "ℹ️"):
    if _notification_callback:
        _notification_callback(msg, icon)


# ─── Parsing ─────────────────────────────────────────────────────────────────


def parse_json_result(raw: str) -> dict:
    """Parse JSON from model output, stripping markdown fences."""
    clean = re.sub(r"```json|```", "", raw).strip()
    try:
        return json.loads(clean)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", raw, re.DOTALL)
        if match:
            return json.loads(match.group())
        raise ValueError("Could not parse JSON from model output:\n" + raw[:500])


# ─── Prompt Building ─────────────────────────────────────────────────────────


def build_prompt(content: str, source_hint: str) -> tuple[str, str]:
    """Return (system_prompt, user_prompt)."""
    user_prompt = "Analyze this " + source_hint + ":\n\n---\n" + content[:6000] + "\n---"
    return SYSTEM_PROMPT, user_prompt


# ─── Ollama ─────────────────────────────────────────────────────────────────


def analyze_with_ollama(content: str, source_hint: str, model: str) -> dict:
    """Analyze content using a local Ollama model."""
    system_prompt, user_prompt = build_prompt(content, source_hint)
    try:
        response = ollama.chat(
            model=model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user",   "content": user_prompt},
            ],
            options={"temperature": 0.3, "num_ctx": 8192},
        )
        raw = response["message"]["content"]
        return parse_json_result(raw)
    except Exception as e:
        log.error("Ollama (%s) failed: %s", model, e)
        raise ValueError(f"Ollama ({model}) failed: {e}")


# ─── OpenAI-Compatible API ────────────────────────────────────────────────────


def analyze_with_openai(
    content: str,
    source_hint: str,
    model: str,
    base_url: str | None = None,
    api_key: str | None = None,
) -> dict:
    """Analyze content using an OpenAI-compatible API."""
    system_prompt, user_prompt = build_prompt(content, source_hint)
    resolved_base_url = (base_url or OPENAI_BASE_URL).rstrip("/")
    resolved_api_key = api_key if api_key is not None else OPENAI_API_KEY
    headers = {
        "Content-Type": "application/json",
    }
    if resolved_api_key:
        headers["Authorization"] = f"Bearer {resolved_api_key}"
    payload = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user",   "content": user_prompt},
        ],
        "temperature": 0.3,
        "max_tokens": 4096,
    }
    try:
        resp = requests.post(
            resolved_base_url + "/chat/completions",
            headers=headers,
            json=payload,
            timeout=120,
        )
        resp.raise_for_status()
        raw = resp.json()["choices"][0]["message"]["content"]
        return parse_json_result(raw)
    except Exception as e:
        log.error("OpenAI API (%s) @ %s failed: %s", model, resolved_base_url, e)
        raise ValueError(f"OpenAI API ({model}) failed: {e}")


# ─── Model Selection ──────────────────────────────────────────────────────────


def pick_model(source_type: str, provider: str, tier_override: str | None = None) -> str:
    """Pick model based on source type, provider, and optional tier override."""
    if tier_override and tier_override != "auto":
        tier = tier_override
    else:
        tier = SOURCE_TIER.get(source_type, "default")

    model_map = MODEL_TIERS.get(tier, MODEL_TIERS["default"])
    return model_map.get(provider, model_map.get("ollama", OLLAMA_MODEL))


# ─── Dispatch ────────────────────────────────────────────────────────────────


def analyze_content(
    content: str,
    source_hint: str,
    provider: str = "openai",
    tier_override: str | None = None,
    base_url: str | None = None,
    api_key: str | None = None,
    model_override: str | None = None,
) -> dict:
    """Walk the provider chain until one succeeds."""
    from signald.providers import get_provider_chain
    chain = get_provider_chain()

    # If caller supplied explicit base_url/model, try that first
    if base_url and model_override:
        try:
            return analyze_with_openai(content, source_hint, model_override,
                                       base_url=base_url, api_key=api_key or "")
        except Exception as e:
            log.warning("Explicit provider failed (%s): %s", model_override, e)
            _notify(f"Explicit provider failed, trying chain…", "⚠️")

    errors = []
    for entry in chain:
        label   = entry["label"]
        emodel  = entry["model"]
        eurl    = entry["base_url"]
        ekey    = entry["api_key"]
        try:
            log.info("Trying %s (%s)", label, emodel)
            result = analyze_with_openai(content, source_hint, emodel,
                                         base_url=eurl, api_key=ekey)
            result["_model_used"] = f"{label} · {emodel}"
            laya_result = generate_verdict(
                result.get("summary", ""),
                result.get("category", "watch"),
                result.get("tags", [])
            )
            result["laya_verdict"] = laya_result["verdict"]
            result["laya_decision"] = laya_result["laya_decision"]
            result["laya_confidence"] = laya_result["laya_confidence"]
            
            _notify(f"✓ {label}", "✅")
            return result
        except Exception as e:
            msg = f"{label} failed: {e}"
            log.error("%s", msg)
            errors.append(msg)
            _notify(f"{label} failed, trying next…", "⚠️")

    raise ValueError("All providers failed:\n" + "\n".join(errors))


# ─── Enrichment Integration ──────────────────────────────────────────────────


def run_enrichment(content: str, analysis: dict, provider: str = "ollama") -> dict | None:
    """Post-analysis enrichment: extract entities, search for resources.

    Args:
        content: Original text content.
        analysis: Analysis result dict.
        provider: The LLM provider to use ('ollama' or 'openai').

    Returns enrichment dict or None if enrichment is disabled or fails.
    """
    if not any(ENRICHMENT_REQUESTS.values()):
        return None
    try:
        from signald.enricher import enrich
        return enrich(content, analysis, provider)
    except Exception as e:
        _notify(f"Enrichment failed: {e}", "⚠️")
        return None
