"""Role-based approval views: queues, per-level briefs, audit timeline and "what changed" diffs.

@module   server.workflow
@layer    api
@stability beta

The four approval levels each get a purpose-built payload so no level repeats a previous level's work:

====  ========================  ==========================================================================
L1    Scrutiny desk             my queue, completion meter, quick triage, forward with a scrutiny note
L2    Technical review          what L1 escalated or flagged Critical/Major, dismissed Criticals, L1 notes
L3    Decision brief            one-page brief: verdict, top risks, facts, unresolved items, charts
L4    Sanction console          executive summary, five key figures, risk register, audit trail
====  ========================  ==========================================================================

All functions are pure over the stored run (plus optional pre-computed extras passed in by the API layer),
so they
are cheap to test. Officer decisions remain with people; nothing here approves anything.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional

from . import approval, insights

SEVS = approval.SEVS
LEVEL_TITLES = {1: "Scrutiny desk", 2: "Technical review", 3: "Decision brief", 4: "Sanction console"}


def _title(run: Dict[str, Any]) -> str:
    """Names of the DPR documents of a run, comma separated (a saved showcase carries its own title)."""
    if run.get("copy_title") or (run.get("showcase") and run.get("showcase_title")):
        return str(run.get("copy_title") or run["showcase_title"])
    return ", ".join(d["name"] for d in run["docs"] if d.get("category", "dpr") == "dpr")[:120]


def _ts(text: Optional[str]) -> float:
    """Parse ``YYYY-MM-DD HH:MM[:SS]`` (local time) to epoch seconds; 0 when empty or malformed."""
    for fmt_ in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"):
        try:
            return time.mktime(time.strptime(text or "", fmt_))
        except ValueError:
            continue
    return 0.0


def completion(run: Dict[str, Any]) -> Dict[str, Any]:
    """Return the decision meter of a run.

    Returns:
        ``{decided, total, pct, pending:{Critical, Major, Minor, Advisory}}``.
    """
    fs = run["findings"]
    decided = sum(1 for f in fs if f.get("decision"))
    pending = {s: sum(1 for f in fs if f["severity"] == s and not f.get("decision")) for s in SEVS}
    return {
        "decided": decided,
        "total": len(fs),
        "pct": round(decided / len(fs) * 100) if fs else 100,
        "pending": pending,
    }


def last_handoff(run: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Return the most recent approval-log entry (who handed the run over, with their note) or None."""
    log = (run.get("approval") or {}).get("log") or []
    return log[-1] if log else None


def queue(runs: List[Dict[str, Any]], level: int) -> List[Dict[str, Any]]:
    """Runs currently waiting at approval level ``level`` (1-4), oldest first.

    Args:
        runs: Stored runs.
        level: 1-based approval level.

    Returns:
        Queue items ``{run_id, title, created, owner, verdict, total, decided, pct, critical_open,
        major_open, handoff, returned, pinned, showcase}``. ``returned`` carries the reason when the previous
        action on this run was a return to this level.
    """
    out = []
    for r in runs:
        a = approval.init(r)
        if a["state"] != "in_progress" or a["current"] != level - 1:
            continue
        c = completion(r)
        h = last_handoff(r)
        out.append(
            {
                "run_id": r["id"],
                "title": _title(r),
                "created": r.get("created", ""),
                "owner": r.get("owner") or "",
                "verdict": approval.verdict(r)["state"],
                "total": c["total"],
                "decided": c["decided"],
                "pct": c["pct"],
                "critical_open": c["pending"]["Critical"],
                "major_open": c["pending"]["Major"],
                "handoff": h,
                "returned": (
                    {"reason": h["comment"], "by": h["actor"], "at": h["at"]}
                    if h and h["action"] == "return" and h["stage"] != approval.STAGES[level - 1]["id"]
                    else None
                ),
                "pinned": bool(r.get("pinned")),
                "showcase": bool(r.get("showcase")),
                "seeded": bool(r.get("seeded")),
                "second_look": sum(1 for f in r["findings"] if _second_look(f)),
            }
        )
    # returned work first, your own runs before the saved sample, then oldest first
    out.sort(key=lambda i: (i["returned"] is None, i["showcase"], i["created"]))
    return out


def audit_timeline(run: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Merge approval-log entries and officer decisions into one chronological, read-only timeline.

    Returns:
        Events ``{ts, at, type, stage, role, actor, action, text, hash}`` oldest first. ``type`` is
        ``created``, ``approval`` or ``decision``. Decisions made before timestamps were recorded are omitted.
    """
    ev: List[Dict[str, Any]] = [
        {
            "ts": _ts(run.get("created")),
            "at": run.get("created", ""),
            "type": "created",
            "stage": "",
            "role": "",
            "actor": "DPR Drishti",
            "action": "analysed",
            "text": f"Analysis completed: {len(run['findings'])} observations for officer review.",
            "hash": "",
        }
    ]
    for e in (run.get("approval") or {}).get("log", []):
        text = f"{e['action'].capitalize()} at {e['stage_name']}" + (
            f": {e['comment']}" if e.get("comment") else ""
        )
        if e.get("conditions"):
            text += " | Conditions: " + "; ".join(e["conditions"])
        ev.append(
            {
                "ts": _ts(e["at"]),
                "at": e["at"],
                "type": "approval",
                "stage": e["stage"],
                "role": e["role"],
                "actor": e["actor"],
                "action": e["action"],
                "text": text,
                "hash": e.get("hash", ""),
            }
        )
    for f in run["findings"]:
        if f.get("decided_at"):
            ev.append(
                {
                    "ts": f["decided_at"],
                    "at": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(f["decided_at"])),
                    "type": "decision",
                    "stage": "",
                    "role": f.get("decided_by", ""),
                    "actor": f.get("decided_name", ""),
                    "action": f.get("decision") or "reopened",
                    "text": f"{f['id']} {f.get('decision') or 'reopened'}: {f['title'][:80]}"
                    + (f" - {f['note']}" if f.get("note") else ""),
                    "hash": "",
                }
            )
    ev.sort(key=lambda e: e["ts"])
    return ev


def changes_since(run: Dict[str, Any], since: float) -> Dict[str, Any]:
    """Describe what changed on a run after time ``since`` (epoch seconds).

    Returns:
        ``{since, events:[timeline events], decisions, approvals, new_support}`` where counts cover only the
        period after ``since``. ``since <= 0`` returns everything.
    """
    ev = [e for e in audit_timeline(run) if e["ts"] > since and e["type"] != "created"]
    return {
        "since": since,
        "events": ev,
        "decisions": sum(1 for e in ev if e["type"] == "decision"),
        "approvals": sum(1 for e in ev if e["type"] == "approval"),
    }


def _second_look(f: Dict[str, Any]) -> bool:
    """True for a Critical or Major observation an officer dismissed: the next level must look at it again."""
    return f["severity"] in ("Critical", "Major") and f.get("decision") == "dismiss"


def second_look(run: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Dismissed Critical/Major observations, labelled "dismissed - second look" in the UI."""
    return [dict(_slim(f), label="Dismissed - second look") for f in run["findings"] if _second_look(f)]


def _slim(f: Dict[str, Any]) -> Dict[str, Any]:
    """Compact finding record used inside briefs."""
    return {
        "id": f["id"],
        "severity": f["severity"],
        "title": f["title"],
        "category": f["category"],
        "scope": f.get("scope", "dpr"),
        "confidence": f.get("confidence"),
        "decision": f.get("decision", ""),
        "note": f.get("note", ""),
        "decided_name": f.get("decided_name", ""),
        "escalated": bool(f.get("escalated")),
        "second_look": _second_look(f),
    }


def _sev_rank(f: Dict[str, Any]) -> tuple:
    """Sort key: severity first, then higher confidence."""
    return (SEVS.index(f["severity"]) if f["severity"] in SEVS else 9, -(f.get("confidence") or 0))


def brief(
    run: Dict[str, Any], level: int, extras: Optional[Dict[str, Any]] = None, since: float = 0.0
) -> Dict[str, Any]:
    """Build the purpose-built payload for approval level ``level``.

    Args:
        run: Stored run.
        level: 1-4.
        extras: Optional pre-computed data from the API layer: ``facts`` (key figures from the DPR text) and
            ``structures`` (structures-register summary). Missing extras simply leave those sections empty.
        since: Epoch seconds of the officer's last visit, for the "what changed" section.

    Returns:
        A dict with the common keys ``level, title, run_id, name, stage, state, verdict, meter, handoff,
        timeline, changes`` plus level-specific sections (see module docstring).

    Raises:
        ValueError: if ``level`` is not 1-4.
    """
    if level not in LEVEL_TITLES:
        raise ValueError("level must be 1-4")
    extras = extras or {}
    a = approval.init(run)
    fs = run["findings"]
    out: Dict[str, Any] = {
        "level": level,
        "title": LEVEL_TITLES[level],
        "run_id": run["id"],
        "name": _title(run),
        "stage": approval.STAGES[a["current"]]["name"],
        "current_level": a["current"] + 1,
        "state": a["state"],
        "verdict": approval.verdict(run),
        "meter": completion(run),
        "handoff": last_handoff(run),
        "timeline": audit_timeline(run),
        "changes": changes_since(run, since),
        "log_integrity": approval.verify_log(run),
        "readonly": bool(run.get("showcase") or run.get("pinned")),
        "second_look": second_look(run) if level >= 2 else [],
        "final_gate": approval.final_gate(run) if level == 4 else None,
    }
    pending = [f for f in fs if not f.get("decision")]
    if level == 1:
        out["triage"] = [_slim(f) for f in sorted(pending, key=_sev_rank)[:25]]
        out["bulk"] = {
            "pending_critical": [f["id"] for f in pending if f["severity"] == "Critical"],
            "pending_minor_advisory": [f["id"] for f in pending if f["severity"] in ("Minor", "Advisory")],
        }
        out["forward"] = {
            "to_level": 2,
            "ready": not out["meter"]["pending"]["Critical"],
            "requires": "scrutiny note",
            "blocked_by": out["meter"]["pending"]["Critical"],
        }
    elif level == 2:
        items = []
        for f in sorted(fs, key=_sev_rank):
            why = []
            if f.get("escalated"):
                why.append("escalated by L1")
            if f["severity"] in ("Critical", "Major"):
                why.append(f["severity"].lower())
            if _second_look(f):
                why.append("dismissed - second look")
            if why:
                items.append(dict(_slim(f), why=why, escalation_note=f.get("escalation_note", "")))
        out["review_items"] = items
        out["l1_notes"] = [e for e in a["log"] if e["stage"] == "piu"]
        out["l1_decisions"] = {
            "accepted": sum(1 for f in fs if f.get("decision") == "accept"),
            "dismissed": sum(1 for f in fs if f.get("decision") == "dismiss"),
            "pending": len(pending),
            "dismissed_critical": [
                f["id"] for f in fs if f["severity"] == "Critical" and f.get("decision") == "dismiss"
            ],
            "dismissed_critical_major": [f["id"] for f in fs if _second_look(f)],
        }
        out["cross_anomalies"] = [
            _slim(f) for f in sorted(fs, key=_sev_rank) if f.get("scope") in ("cross", "supporting")
        ][:15]
        out["structures"] = (extras.get("structures") or {}).get("summary")
        out["structure_mismatches"] = [
            s for s in (extras.get("structures") or {}).get("structures", []) if s["status"] != "Consistent"
        ][:15]
    elif level == 3:
        rep = approval.report(run)
        by_who: Dict[str, int] = {}
        for f in fs:
            if f.get("decision"):
                k = f"{f.get('decided_name') or 'unknown'} ({f['decision']})"
                by_who[k] = by_who.get(k, 0) + 1
        out["top_risks"] = [
            _slim(f) for f in sorted(fs, key=_sev_rank) if f["severity"] in ("Critical", "Major")
        ][:6]
        out["facts"] = extras.get("facts") or []
        out["unresolved"] = [
            _slim(f) for f in sorted(pending, key=_sev_rank) if f["severity"] in ("Critical", "Major")
        ]
        out["who_decided"] = by_who
        out["charts"] = {
            "severity": {s: sum(1 for f in fs if f["severity"] == s) for s in SEVS},
            "category": {
                c: sum(1 for f in fs if f["category"] == c) for c in sorted({f["category"] for f in fs})
            },
            "heat_strip": insights.chainage_timeline(run)["bins"],
        }
        out["checklist"] = [
            {
                "area": x["area"],
                "total": x["total"],
                "status": "attention" if x["counts"]["Critical"] or x["counts"]["Major"] else "clear",
                "critical": x["counts"]["Critical"],
                "major": x["counts"]["Major"],
            }
            for x in rep["verification"]["areas"]
        ]
        out["conclusion"] = rep["final"]["conclusion"]
    else:
        crit_major = [f for f in sorted(fs, key=_sev_rank) if f["severity"] in ("Critical", "Major")]
        cross_n = sum(1 for f in fs if f.get("scope") in ("cross", "supporting"))
        out["key_figures"] = [
            {"label": "Observations", "value": len(fs)},
            {"label": "Critical open", "value": out["meter"]["pending"]["Critical"]},
            {"label": "Major open", "value": out["meter"]["pending"]["Major"]},
            {"label": "Decided by officers", "value": f"{out['meter']['pct']}%"},
            {"label": "Cross-document anomalies", "value": cross_n},
        ]
        out["risk_register"] = [_slim(f) for f in crit_major[:25]]
        out["summary"] = approval.summary(run)["points"]
        out["conditions"] = [c for e in a["log"] for c in e.get("conditions", [])]
        out["actions"] = ["approve", "approve_with_conditions", "reject"]
    return out
