"""Help page data (B12): topic ids and the values the topics quote (grades, materiality, language model state).

@module   server.help
@layer    domain
@stability stable

Words stay in the copy deck; this module returns ids and computed values only (HLP-04 .. HLP-11).
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from . import config, showcase, severity
from .llm import budget

TOPICS = [
    ("glossary", "HLP-03"), ("grades", "HLP-04"), ("source_reference", "HLP-07"), ("keyboard", "HLP-08"), ("checks_cover", "HLP-09"),
    ("language_model", "HLP-10"), ("known_limits", "HLP-11"), ("evaluator_guide", "HLP-12"), ("about", "HLP-13"),
]
VERSION = "2.0.0"


def _sample() -> Optional[Dict[str, Any]]:
    return showcase.source()


def materiality() -> Dict[str, Any]:
    """1 percent of the sample's civil cost (HLP-06), from the sample's own project record."""
    s = _sample() or {}
    civil = (s.get("project") or {}).get("civil_cost_cr")
    return {"pct": 1, "civil_cost_cr": civil, "materiality_cr": round(civil / 100, 2) if civil else None,
            "source": "Drishti's draft grading rules (SEVERITY_FRAMEWORK 2.3); the figure is read from the sample review's civil cost"}


def grades() -> List[Dict[str, Any]]:
    """Grade definitions with one example observation of each grade from the sample (HLP-05)."""
    s = _sample() or {}
    out = []
    for g in severity.GRADES:
        ex = next((o for o in s.get("observations") or [] if (o.get("grade") or {}).get("system") == g), None)
        out.append({"grade": g, "definition": severity.DEFINITIONS[g],
                    "example": {"review_id": s.get("id"), "observation_id": ex["id"]} if ex else None})
    return out


def ai_state() -> Dict[str, Any]:
    """Language model state for HLP-10: on or off, and the daily figures."""
    st = budget.get_budget().status()
    return {"state": st.get("state"), "enabled": bool(st.get("enabled")), "send_images": config.AI_SEND_IMAGES}


def index() -> Dict[str, Any]:
    """The Help page: topics with copy ids, language model state, version, materiality, grades."""
    return {"topics": [{"id": t, "copy_id": c} for t, c in TOPICS], "ai": ai_state(), "version": VERSION, "materiality": materiality(),
            "grades": grades(), "limits": [{"id": "HLP-11"}]}


def topic(name: str) -> Optional[Dict[str, Any]]:
    """One topic: its ids and the values it quotes (None for an unknown topic)."""
    t = dict(TOPICS)
    if name not in t:
        return None
    extra: Dict[str, Any] = {"grades": {"grades": grades(), "materiality": materiality()}, "language_model": {"ai": ai_state()},
                              "about": {"version": VERSION}}.get(name, {})
    return {"id": name, "copy_id": t[name], **extra}
