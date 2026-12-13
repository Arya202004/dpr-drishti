"""Domains of the DPR Cell experts and the way an observation is assigned to them.

@module   server.desks.domains
@layer    domain
@stability stable

Interpreted by Drishti (ROLES_AND_TRAIL R8: the volume-to-expert map is not in a circular). An observation belongs to a
domain when one of the documents it cites does (matched on the document's category and label), or, for land and
environment, when it carries the environment volume. An observation that cites only general documents (the DPR main
report, the presentation) belongs to no domain and is counted under "all".
"""

from __future__ import annotations

from typing import Any, Dict, Iterable, List, Set

#: domain id -> (label, keywords matched against a document's category and label, lower case)
DOMAINS: Dict[str, Dict[str, Any]] = {
    "pavement": {"label": "Pavement and materials", "keys": ("pavement", "typical cross", "tcs")},
    "structures": {"label": "Structures", "keys": ("plan and profile", "bridge", "structure", "culvert", "gad", "schedule b", "development")},
    "traffic": {"label": "Traffic and safety", "keys": ("traffic", "road furniture", "facilities")},
    "cost": {"label": "Cost and quantities", "keys": ("cost", "boq", "estimate")},
    "land_environment": {"label": "Land and environment", "keys": ("land", "forest", "environment", "tree", "utility", "site")},
}
#: Lens focus (:data:`server.lens.FOCUS`) -> default domain of an expert with that focus.
FOCUS_DOMAIN = {"structures": "structures", "safety": "traffic", "land": "land_environment"}


def listing() -> List[Dict[str, str]]:
    """``[{id, label}]`` for the interface's domain selector."""
    return [{"id": k, "label": v["label"]} for k, v in DOMAINS.items()]


def of_document(doc: Dict[str, Any]) -> Set[str]:
    """Domains of one document ``{category, label, name}``."""
    text = f"{doc.get('category', '')} {doc.get('label', '')}".lower()
    return {k for k, v in DOMAINS.items() if any(w in text for w in v["keys"])}


def of_observation(obs: Dict[str, Any], docs: Dict[str, Dict[str, Any]]) -> Set[str]:
    """Domains of an observation from the documents it cites and its volumes."""
    out: Set[str] = set()
    for r in obs.get("refs") or []:
        out |= of_document(docs.get(r.get("doc_id"), {}))
    if "environment" in (obs.get("volumes") or []):
        out.add("land_environment")
    return out


def default_for(focus: str) -> str:
    """Default domain for a role focus (``structures`` when the focus names none)."""
    return FOCUS_DOMAIN.get(focus, "structures")


def valid(ids: Iterable[str]) -> bool:
    """True when every id is a known domain."""
    return all(i in DOMAINS for i in ids)
