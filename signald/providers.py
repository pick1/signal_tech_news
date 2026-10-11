"""
SIGNAL Provider Chain
=====================
Free models are fetched dynamically from OpenRouter and sorted by parameter
count (largest = highest quality first). Local gateway is always appended as
final fallback.
"""

import os
import re


def _key(env_var):
    if env_var is None:
        return ""
    return os.getenv(env_var, "")


def _param_count(model_id):
    """Extract parameter count in billions from model ID. Returns 0 if not found."""
    # Match patterns like 550b, 120b, 27b, 3.5b, 2.6b
    m = re.search(r'(\d+(?:\.\d+)?)\s*b(?:\b|_|-|:)', model_id.lower())
    if m:
        return float(m.group(1))
    # MoE models often have an active-param count (a4b, a12b, a55b) — use total if present
    m = re.search(r'(\d+)b-a\d+b', model_id.lower())
    if m:
        return float(m.group(1))
    return 0.0


FALLBACK_MODELS = [
    "nvidia/nemotron-3-ultra-550b-a55b:free",
    "nvidia/nemotron-3-super-120b-a12b:free",
    "google/gemma-4-31b-it:free",
    "qwen/qwen3.8-27b:free",
    "google/gemma-4-26b-a4b-it:free",
    "nvidia/nemotron-3.5-lightning:free",
]

LOCAL_GATEWAY = {
    "label": "Local · Gateway",
    "base_url": "http://localhost:8088/v1",
    "api_key_env": None,
    "model": "qwen3-coder",
    "enabled": True,
}


def _fetch_free_models():
    """Fetch free models from OpenRouter, sorted by param count descending."""
    import requests
    api_key = _key("OPENROUTER_API_KEY")
    headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
    try:
        r = requests.get(
            "https://openrouter.ai/api/v1/models",
            headers=headers,
            timeout=5,
        )
        models = r.json().get("data", [])
        free = [m["id"] for m in models if ":free" in m["id"]]
        return sorted(free, key=_param_count, reverse=True)
    except Exception:
        return FALLBACK_MODELS


def _build_chain_def():
    free_models = _fetch_free_models()
    chain = [
        {
            "label": f"OpenRouter · {m.split('/')[1].replace(':free', '')}",
            "base_url": "https://openrouter.ai/api/v1",
            "api_key_env": "OPENROUTER_API_KEY",
            "model": m,
            "enabled": True,
        }
        for m in free_models
    ]
    chain.append(LOCAL_GATEWAY)
    return chain


def get_provider_chain():
    """Return enabled providers with resolved API keys, highest quality first."""
    return [
        {
            "label": e["label"],
            "base_url": e["base_url"],
            "api_key": _key(e["api_key_env"]),
            "model": e["model"],
        }
        for e in _build_chain_def() if e.get("enabled", True)
    ]
