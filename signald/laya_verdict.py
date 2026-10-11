"""Laya-based verdict scoring for SIGNAL."""
import logging
import laya

log = logging.getLogger("signal.laya")

# Initialize router once globally
_router = None

def init_router():
    global _router
    if _router is None:
        try:
            _router = laya.LayaRouter(
                criteria=["Viable", "Interesting", "Pass"],
                instructions="Classify the viability of implementing this tech/approach given the context"
            )
            log.info("Laya router initialized")
        except Exception as e:
            log.error("Failed to initialize Laya router: %s", e)
            return False
    return True

def generate_verdict(summary: str, category: str, tags: list) -> dict:
    """Generate structured verdict + confidence using Laya router."""
    if not init_router():
        return {
            "verdict": "Unable to generate verdict.",
            "laya_decision": None,
            "laya_confidence": None
        }
    
    try:
        context = f"Summary: {summary}\nCategory: {category}\nTags: {', '.join(tags)}"
        
        result = _router.invoke({
            "question": "Is this viable to implement?",
            "context": context
        })
        
        # Extract decision data
        decision_data = _router.last_decision
        choice = decision_data['answers']['route']['choice']
        answer_confidence = decision_data['answers']['route']['answer_confidence']
        
        # Map to prose verdict
        verdict_map = {
            "Viable": "This is viable — strong implementation potential with clear value.",
            "Interesting": "Interesting signal worth monitoring; implementation path unclear.",
            "Pass": "Not a priority for current work or implementation context.",
        }
        
        verdict_prose = verdict_map.get(choice, f"Assessment: {choice}")
        
        return {
            "verdict": verdict_prose,
            "laya_decision": choice,
            "laya_confidence": answer_confidence
        }
    except Exception as e:
        log.error("Laya verdict failed: %s", e)
        return {
            "verdict": "Unable to generate verdict.",
            "laya_decision": None,
            "laya_confidence": None
        }


# ── Content-quality gate (runs on the SOURCE text, CPU only) ─────────────────
_gate = None

def content_is_article(text: str) -> tuple[bool, float]:
    """True if `text` looks like real article/post content rather than a bare
    URL, nav menus, an error/login page, or boilerplate. Returns (ok, p)."""
    global _gate
    if _gate is None:
        _gate = laya.Router(device="cpu")   # keep it off the GPU
    question = {"kind": {
        "type": "choice",   # neutral keys: model card warns yes/no labels can bias answers
        "instructions": "What is this text?",
        "criteria": {
            "A": "the body of an article, blog post, or document with substantive content",
            "B": "a bare URL, navigation menus, a login or error page, or boilerplate with no real content",
        },
    }}
    try:
        r = _gate.predict(text[:30000], question, model="multilingual", max_len=8192)
        a = r["answers"]["kind"]
        p = a.get("answer_confidence", a.get("confidence", 0.0))
        return a["choice"] == "A", float(p)
    except Exception as e:
        log.error("Laya content gate failed: %s", e)
        return True, 0.0   # fail open: never block analysis because the gate broke
