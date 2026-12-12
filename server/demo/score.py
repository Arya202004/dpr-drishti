"""Score a sample run against ``ground_truth.json``.

@module   server.demo.score
@layer    report
@stability beta

Inputs: a stored run (its ``findings``) and optionally the structures register summary. Output: one row per
planted defect saying whether an observation recognising it exists, which one, and whether its severity is
at least what a careful reviewer would assign. The ground truth is a self-made list, so the result is a
regression and honesty check on the bundled sample, never an accuracy figure for real DPRs.
"""

from __future__ import annotations

import json
import pathlib
import re
from functools import lru_cache
from typing import Any, Dict, List, Optional

TRUTH = pathlib.Path(__file__).resolve().parent / "ground_truth.json"
_RANK = {"Critical": 0, "Major": 1, "Minor": 2, "Advisory": 3}


@lru_cache(maxsize=1)
def load_truth() -> Dict[str, Any]:
    """Read ``ground_truth.json`` (cached).

    Returns:
        The parsed ground-truth document with ``defects`` and ``files``.
    """
    return json.loads(TRUTH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def _sample_doc_id() -> str:
    """Content-addressed document id of the bundled sample DPR ('' when the file is absent)."""
    from ..ingest import file_id

    f = TRUTH.parent / "demo_dpr.pdf"
    return file_id(f) if f.exists() else ""


def is_sample_run(run: Dict[str, Any]) -> bool:
    """True when ``run`` analysed the bundled sample DPR, whatever display name it was stored under."""
    sid = _sample_doc_id()
    docs = run.get("docs") or []
    return bool(docs) and (bool(sid) and any(d.get("id") == sid for d in docs) or str(docs[0].get("name", "")).startswith("Demo DPR"))


def _match(d: Dict[str, Any], findings: List[Dict[str, Any]], structures: Optional[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Find the observation (or register status) that recognises defect ``d``.

    Returns:
        ``{id, title, severity}`` of the matching observation, a register marker, or None.
    """
    det = d["detect"]
    if "structures" in det:
        sm = (structures or {}).get("summary", {})
        if sm.get(det["structures"]):
            return {"id": "", "title": "Structures register", "severity": ""}
        return None
    rx = re.compile(det["regex"], re.I)
    for f in findings:
        if det.get("scope") and f.get("scope") != det["scope"]:
            continue
        title = f.get("title", "")
        text = title + " " + f.get("description", "")
        if not rx.search(text):
            continue
        if det.get("also") and not re.search(det["also"], title, re.I):
            continue
        if det.get("text_also") and not re.search(det["text_also"], text, re.I):
            continue
        return {"id": f.get("id", ""), "title": title[:90], "severity": f.get("severity", "")}
    return None


def score_run(run: Dict[str, Any], structures: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """Score one sample run.

    Args:
        run: Stored run with ``findings``.
        structures: Structures register (``build_structures`` output); needed for the two register defects.

    Returns:
        ``{rows, found, total, core_found, core_total, severity_ok, notes}``; each row has the ground-truth
        fields plus ``found``, ``by``, ``by_id``, ``severity`` and ``severity_ok``.
    """
    truth = load_truth()
    rows = []
    for d in truth["defects"]:
        hit = _match(d, run.get("findings", []), structures)
        sev = hit["severity"] if hit else ""
        rows.append(
            {
                "id": d["id"], "defect": d["title"], "kind": d["kind"], "core": d["core"],
                "known_miss": d["known_miss"], "chainage": d["chainage"],
                "expected_severity": d["expected_severity"], "found": bool(hit),
                "by": hit["title"] if hit else "", "by_id": hit["id"] if hit else "", "severity": sev,
                "severity_ok": bool(sev) and _RANK.get(sev, 9) <= _RANK[d["expected_severity"]],
                "note": d["note"],
            }
        )
    core = [r for r in rows if r["core"]]
    return {
        "rows": rows,
        "found": sum(r["found"] for r in rows),
        "total": len(rows),
        "core_found": sum(r["found"] for r in core),
        "core_total": len(core),
        "severity_ok": sum(r["severity_ok"] for r in rows),
        "notes": truth["about"],
    }
