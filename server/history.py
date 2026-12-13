"""Saved-analysis history: which runs exist per upload section, who made them, and whether AI was used.

@module   server.history
@layer    api
@stability stable

The history lets every upload section (DPR, schedules, drawings, BOQ, alignment, other) offer a "Recent
analyses" list under its drop zone. Opening an item only reads the stored run; it never re-analyses and never
calls Gemini.
"""

from __future__ import annotations

import json
from typing import Any, Dict, List, Optional

from . import access, approval, config

KINDS = ("dpr", "schedules", "support", "drawings", "boq", "alignment", "reports", "other")
_SUPPORT_CATS = ("schedules", "drawings", "boq", "alignment", "reports", "other")


def ai_used(run: Dict[str, Any]) -> bool:
    """Return True when AI contributed to a run (live calls, cached answers or an AI explanation).

    Why: evaluators must be able to tell AI-enriched analyses from rules-only ones. The offline test double is
    deliberately not counted as AI.
    """
    if run.get("ai", {}).get("used") is not None:
        return bool(run["ai"]["used"])
    llm = run.get("llm") or {}
    if llm.get("calls") or llm.get("cached") or llm.get("ai_explained"):
        return True
    return any(f.get("ai_observation") for f in run.get("findings", []))


def run_kinds(run: Dict[str, Any]) -> List[str]:
    """Return the history sections a run appears in (``dpr`` plus one per supporting-document category)."""
    kinds = ["dpr"]
    cats = {s.get("category", "other") for s in run.get("support", [])}
    kinds += sorted(c for c in cats if c in _SUPPORT_CATS)
    if cats:
        kinds.append("support")
    return kinds


def _title(run: Dict[str, Any]) -> str:
    """Human title of a run: its DPR document names (showcase runs and copies carry their own title)."""
    if run.get("copy_title") or run.get("showcase_title"):
        return run.get("copy_title") or run["showcase_title"]
    names = [d["name"] for d in run.get("docs", []) if d.get("category", "dpr") == "dpr"]
    return ", ".join(names)[:140] or run.get("id", "")


def _who(run: Dict[str, Any]) -> str:
    """Readable owner label: the owner's role (for example ``Manager``), else the raw id."""
    from . import officers

    oid = run.get("owner") or ""
    return (officers.get(oid) or {}).get("role", oid)


def entry(run: Dict[str, Any], kind: str = "dpr") -> Dict[str, Any]:
    """Build one history item for ``run`` as seen from section ``kind``.

    Returns:
        ``{id, kind, title, created, who, verdict, verdict_label, counts, total, state, ai_used,
        ai_state_at_run, pinned, showcase, documents}``.
    """
    v = approval.verdict(run)
    docs = [
        s["name"] for s in run.get("support", []) if kind in ("support", "dpr") or s.get("category") == kind
    ]
    return {
        "id": run["id"],
        "kind": kind,
        "title": _title(run),
        "created": run.get("created", ""),
        "who": _who(run),
        "verdict": v["state"],
        "verdict_label": v["label"],
        "counts": {s: v.get(s.lower(), 0) for s in ("Critical", "Major", "Minor", "Advisory")},
        "total": run.get("stats", {}).get("total", len(run.get("findings", []))),
        "state": (run.get("approval") or {}).get("state", "in_progress"),
        "ai_used": ai_used(run),
        "ai_state_at_run": run.get("ai_state_at_run") or ("ok" if ai_used(run) else "off"),
        "pinned": bool(run.get("pinned")),
        "showcase": bool(run.get("showcase")),
        "copy_of": run.get("cloned_from"),
        "documents": (
            docs
            if kind != "dpr"
            else [d["name"] for d in run.get("docs", []) if d.get("category", "dpr") == "dpr"]
        ),
    }


def recent(kind: Optional[str] = None, limit: int = 20, who: Optional[access.Principal] = None) -> List[Dict[str, Any]]:
    """List recent runs for a history section: the saved showcase analyses plus the caller's own runs.

    Args:
        kind: One of :data:`KINDS`; ``None`` or ``"all"`` means every run (as ``dpr`` entries).
        limit: Maximum items (pinned showcase runs always come first).
        who: The signed-in caller (None for an anonymous visitor, who sees the showcase only). Other people's runs
            are never listed, not even when they were routed to the caller (those appear in the approval queue).

    Returns:
        History entries, pinned first, then newest first.
    """
    kind = None if kind in (None, "", "all") else kind
    files = sorted((config.STORE / "runs").glob("*.json"), key=lambda p: -p.stat().st_mtime)
    out = []
    for f in files:
        m = access.meta(f.stem)
        if not m or m["schema"] == "v2" or m["archived"] or not (m["showcase"] or access.is_owner(m, who)):
            continue  # v2 reviews are listed by /api/v2/reviews; archived reviews leave every list
        try:
            run = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        if run.get("seeded"):
            continue  # per-officer seeded copies live in the approval queue, not in the shared history
        if kind is None or kind in run_kinds(run):
            out.append(entry(run, kind or "dpr"))
    out.sort(key=lambda e: not e["pinned"])
    return out[: max(1, limit)]
