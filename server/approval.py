"""Four-level approval routing, tamper-evident log, verdict and consolidated report for a run.

@module    server.approval
@layer     api
@stability stable

Levels: PIU, Regional Office, DPR Cell / HQ, Apex. The officer decides; the tool only records. Every
action is appended to a hash-chained log. Since the security release each entry is keyed with an HMAC of the server
secret (so a person who edits the stored JSON cannot recompute it) and the chain head is also anchored outside the run
file (``store/audit_anchor.json``, itself signed) so truncating or rewriting the log is detected. Logs written by older
releases stay readable and are reported as ``legacy-unsigned`` rather than ``tampered``.

Approval rules enforced here: undecided Criticals block any forward; the *final* approval is refused while a confirmed
Critical is open or the verdict is "Not valid as submitted", unless it is an approval with conditions carrying a written
rationale that is logged.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

import collections
import hashlib
import hmac
import json
import os
import threading
import time

from . import auth, config

CHAIN_ALG = "hmac-sha256"
MIN_RATIONALE = 15  # characters; a one-word override is not a rationale


class RuleError(ValueError):
    """A workflow rule refused an action (HTTP 400). ``code`` is machine readable, ``blockers`` explains why."""

    def __init__(self, message: str, code: str = "rule_violation", blockers: Optional[List[str]] = None) -> None:
        super().__init__(message)
        self.code = code
        self.blockers = blockers or []

def _stages() -> List[Dict[str, Any]]:
    """The four review levels in the legacy stage shape, built from :mod:`server.roles` (one source of truth).

    ``final_role`` is the title of the role that moves the review on at that level (PD, RO, CGM(T)/GM(T), Member).
    """
    from . import roles

    focus = {
        1: ["Consistency", "Cross-document", "Document integrity"],
        2: ["Arithmetic", "Completeness", "Cross-document"],
        3: ["Technical validation", "Compliance", "Arithmetic"],
        4: [],
    }
    out = []
    for n, L in roles.LEVELS.items():
        members = [r for r in roles.ROLES if r["level"] == n]
        out.append(
            {
                "id": L["id"],
                "name": L["label"],
                "office": L["office"],
                "roles": [r["title"] for r in members],
                "role_ids": [r["id"] for r in members],
                "final_role": roles.get(roles.LEVEL_HOLDER[n])["title"],
                "purpose": "",
                "focus": focus[n],
            }
        )
    return out


STAGES = _stages()
ALL_ROLES = [r for s in STAGES for r in s["roles"]]


def init(run: Dict[str, Any]) -> Dict[str, Any]:
    """Create the approval record of a run on first use.

    Args:
        run: Stored run (modified in place).

    Returns:
        The run's approval record.
    """
    if "approval" not in run:
        run["approval"] = {
            "current": 0,
            "state": "in_progress",
            "stages": [
                {"id": s["id"], "status": "pending", "actor": None, "role": None, "comment": "", "at": None}
                for s in STAGES
            ],
            "log": [],
        }
        run["approval"]["stages"][0]["status"] = "active"
    return run["approval"]


def summary(run: Dict[str, Any]) -> Dict[str, Any]:
    """Consolidated summary: counts, top items, per-document totals and plain-language points.

    Args:
        run: Stored run.

    Returns:
        Summary used by the approval screens.
    """
    fs = run["findings"]
    sev = collections.Counter(f["severity"] for f in fs)
    decided = [f for f in fs if f.get("decision")]
    und_crit = [f for f in fs if f["severity"] == "Critical" and not f.get("decision")]
    und_major = [f for f in fs if f["severity"] == "Major" and not f.get("decision")]
    bydoc = collections.defaultdict(lambda: collections.Counter())
    for f in fs:
        d = next((e for e in f["evidence"] if e.get("role") in ("target", "dpr", "support")), None)
        if d:
            bydoc[(d["doc"], d.get("doc_category", "dpr"))][f["severity"]] += 1
    second_look = [
        {"id": f["id"], "severity": f["severity"], "title": f["title"], "note": f.get("note", ""), "decided_name": f.get("decided_name", "")}
        for f in fs
        if f["severity"] in ("Critical", "Major") and f.get("decision") == "dismiss"
    ]
    cats = collections.Counter(f["category"] for f in fs)
    scope = collections.Counter(f.get("scope", "dpr") for f in fs)
    top = [
        {
            "id": f["id"],
            "severity": f["severity"],
            "title": f["title"],
            "category": f["category"],
            "decision": f.get("decision", ""),
        }
        for f in fs
        if f["severity"] in ("Critical", "Major")
    ][:12]
    pts = []
    pts.append(
        f"{len(fs)} observations across {len(run['docs'])} document(s): {sev.get('Critical',0)} Critical, {sev.get('Major',0)} Major, {sev.get('Minor',0)} Minor, {sev.get('Advisory',0)} Advisory."
    )
    if cats:
        pts.append(
            "Most observations relate to " + ", ".join(f"{k} ({v})" for k, v in cats.most_common(3)) + "."
        )
    if scope.get("cross"):
        pts.append(
            f"Cross-validation against supporting documents raised {scope['cross']} observation(s); {scope.get('supporting',0)} more arise inside supporting documents."
        )
    m = (run.get("cross") or {}).get("matrix", [])
    if m:
        mism = sum(1 for r in m for c in r["support"].values() if not c["match"])
        tot = sum(len(r["support"]) for r in m)
        pts.append(
            f"{tot} parameter comparisons were made against supporting documents; {tot - mism} agree and {mism} differ."
        )
    pts.append(
        f"Officer decisions recorded on {len(decided)} of {len(fs)} observations; {len(und_crit)} Critical and {len(und_major)} Major are still undecided."
    )
    pts.append(
        "Machine-generated observations support, and do not replace, the decision of the competent authority."
    )
    return {
        "points": pts,
        "severity": dict(sev),
        "categories": dict(cats),
        "scope": dict(scope),
        "decided": len(decided),
        "total": len(fs),
        "undecided_critical": len(und_crit),
        "undecided_major": len(und_major),
        "second_look": second_look,
        "documents": [
            {"doc": k[0], "category": k[1], **dict(v), "total": sum(v.values())} for k, v in bydoc.items()
        ],
        "top": top,
    }


def final_gate(run: Dict[str, Any]) -> Dict[str, Any]:
    """Describe whether a plain final approval is allowed for ``run``.

    Returns:
        ``{blocked, reasons:[str], needs_rationale, confirmed_critical, verdict}``. ``blocked`` is True while an
        accepted (confirmed) Critical observation exists or the verdict is "Not valid as submitted"; the only way
        through is an approval with conditions and a written rationale.
    """
    v = verdict(run)
    confirmed = [f["id"] for f in run["findings"] if f["severity"] == "Critical" and f.get("decision") == "accept"]
    reasons = []
    if confirmed:
        reasons.append(f"{len(confirmed)} confirmed Critical observation(s) are still open: " + ", ".join(confirmed[:6]))
    if v["state"] == "not_valid":
        reasons.append(f"The indicative verdict is \"{v['label']}\".")
    return {
        "blocked": bool(reasons),
        "reasons": reasons,
        "needs_rationale": bool(reasons),
        "confirmed_critical": confirmed,
        "verdict": v["state"],
    }


def act(
    run: Dict[str, Any],
    stage_idx: int,
    action: str,
    role: str,
    name: str,
    comment: str,
    conditions: Optional[List[str]] = None,
    officer: Optional[str] = None,
) -> Dict[str, Any]:
    """Record an approval action (approve, recommend, return, reject) at the current stage and move the
    workflow on.

    Args:
        run: Stored run (modified in place).
        stage_idx: 0-based stage; must be the current one.
        action: approve, recommend, return or reject.
        role: Officer's role; must be authorised at the stage.
        name: Officer's name.
        comment: Note; required for return and reject.
        conditions: Conditions of a final approval.
        officer: Officer id, stored inside the hashed entry.

    Returns:
        The updated approval record.

    Raises:
        RuleError: (a ``ValueError``) if the action breaks a workflow rule: closed workflow, wrong stage or role,
            undecided Criticals, missing comment, misplaced conditions, or a blocked final approval.
    """
    a = init(run)
    st = a["stages"]
    if a["state"] in ("approved", "rejected"):
        raise RuleError("Workflow already closed", "workflow_closed")
    if stage_idx != a["current"]:
        raise RuleError("Only the current stage can act", "wrong_stage")
    S = STAGES[stage_idx]
    if role not in S["roles"]:
        raise RuleError(f"{role} is not an authorised role at this stage", "wrong_role")
    if not name.strip():
        raise RuleError("Enter the officer's name", "bad_request")
    now = time.strftime("%Y-%m-%d %H:%M:%S")
    sm = summary(run)
    if action in ("approve", "return", "reject"):
        # Permission matrix (ROLES_AND_TRAIL 2.4): only roles holding "forward" / "recommend" / "return" move a review.
        from . import roles as _roles

        rid_ = officer or next((r["id"] for r in _roles.ROLES if r["title"] == role), "")
        need = {"approve": "recommend" if stage_idx == len(STAGES) - 1 else "forward", "return": "return_to_level", "reject": "recommend"}[action]
        if action == "approve" and stage_idx == 2 and _roles.can(rid_, "put_up") and rid_ == "hq-td":
            need = "put_up"
        if action == "return" and stage_idx == 0:
            need = "return_for_compliance"
        if not _roles.can(rid_, need):
            raise RuleError(f"{role} cannot {_roles._VERB[need]} at this level.", "wrong_role")
    if action == "approve":
        if sm["undecided_critical"]:
            raise RuleError(
                f"{sm['undecided_critical']} Critical observation(s) still need an officer decision (confirm or dismiss) before approval",
                "undecided_critical",
            )
    conditions = [c.strip() for c in (conditions or []) if str(c).strip()]
    if conditions and (action != "approve" or stage_idx != len(STAGES) - 1):
        raise RuleError("Conditions can only be attached to the final approval", "rule_violation")
    if action in ("return", "reject") and not comment.strip():
        raise RuleError("A comment is required to return or reject", "note_required")
    override = None
    if action == "approve" and stage_idx == len(STAGES) - 1:
        gate = final_gate(run)
        if gate["blocked"]:
            if not conditions:
                raise RuleError(
                    "Final approval is blocked: " + " ".join(gate["reasons"])
                    + " Use 'Approve with conditions' and write your rationale, or return / reject.",
                    "final_blocked",
                    gate["reasons"],
                )
            if len(comment.strip()) < MIN_RATIONALE:
                raise RuleError(
                    f"Approving with open Criticals needs a written rationale of at least {MIN_RATIONALE} characters "
                    "(it is recorded in the audit log).",
                    "rationale_required",
                    gate["reasons"],
                )
            override = {"reason": comment.strip(), "blockers": gate["reasons"]}
    entry = {
        "at": now,
        "stage": S["id"],
        "stage_name": S["name"],
        "role": role,
        "actor": name.strip(),
        "action": action,
        "comment": comment.strip(),
        "snapshot": {
            "total": sm["total"],
            "critical": sm["severity"].get("Critical", 0),
            "major": sm["severity"].get("Major", 0),
            "undecided_critical": sm["undecided_critical"],
        },
    }
    if conditions:
        entry["conditions"] = conditions
    if officer:
        entry["officer"] = officer  # inside the hashed body, so the chain stays verifiable
    if override:
        entry["override"] = override
    entry["alg"] = CHAIN_ALG
    entry["prev"] = a["log"][-1].get("hash", "") if a["log"] else ""
    entry["hash"] = _sign(entry["prev"], {k: v for k, v in entry.items() if k != "hash"})
    a["log"].append(entry)
    _anchor_put(run.get("id", ""), len(a["log"]), entry["hash"])
    _mirror_to_trail(run, entry, stage_idx, officer, name)
    if action == "recommend":
        return a
    st[stage_idx].update(
        {
            "status": {"approve": "approved", "return": "returned", "reject": "rejected"}[action],
            "actor": name.strip(),
            "role": role,
            "comment": comment.strip(),
            "at": now,
        }
    )
    if action == "approve":
        if stage_idx == len(STAGES) - 1:
            a["state"] = "approved"
            if conditions:
                a["conditions"] = (
                    conditions  # "approved with conditions": the hash-chained log keeps the wording
                )
        else:
            a["current"] += 1
            st[a["current"]]["status"] = "active"
    elif action == "return":
        if stage_idx == 0:
            st[0]["status"] = "active"
        else:
            a["current"] -= 1
            st[a["current"]]["status"] = "active"
            st[stage_idx]["status"] = "pending"
    else:
        a["state"] = "rejected"
    wf = run.get("workflow")
    if isinstance(wf, dict):  # keep the v2 workflow cache in step (engine runs can be moved by either API)
        wf["level"] = a["current"] + 1
        if a["state"] != "in_progress":
            wf["status"] = "closed"
    return a


def _mirror_to_trail(run: Dict[str, Any], entry: Dict[str, Any], stage_idx: int, officer: Optional[str], name: str) -> None:
    """Record a legacy approval action in the v2 review record too, so History shows every movement once."""
    from . import trail

    what = {
        "approve": "recommend" if stage_idx == len(STAGES) - 1 else "forward",
        "return": "return_for_compliance" if stage_idx == 0 else "return_to_level",
        "reject": "recommend",
        "recommend": "comment",
    }[entry["action"]]
    who = trail.who_of({"id": officer or ""}, name.strip())
    trail.append(
        run,
        what,
        who,
        after={"level": stage_idx + 1, "action": entry["action"]},
        why={"reason_text": entry.get("comment", "")} if entry["action"] in ("return", "reject") else None,
        extra={"note": entry.get("comment", ""), "conditions": entry.get("conditions"), "legacy": True},
        action_text={"forward": "forwarded the review", "recommend": "recorded the recommendation",
                     "return_for_compliance": "returned the review", "return_to_level": "returned the review",
                     "comment": "added a remark"}[what],
    )
    wf = run.get("workflow")
    if isinstance(wf, dict):
        wf["moved"] = wf.get("moved") or entry["action"] == "approve"


def _entry_hash(prev: str, body: Dict[str, Any]) -> str:
    """Legacy (unkeyed) hash of a log entry: first 16 hex chars of SHA-256 over ``prev`` and the body."""
    return hashlib.sha256((prev + json.dumps(body, sort_keys=True, default=str)).encode()).hexdigest()[:16]


def _sign(prev: str, body: Dict[str, Any]) -> str:
    """Keyed hash of one entry: full HMAC-SHA256 over ``prev`` and the canonical body, using the audit key."""
    msg = (prev + json.dumps(body, sort_keys=True, default=str)).encode()
    return hmac.new(auth.derive_key("audit"), msg, hashlib.sha256).hexdigest()


_ANCHOR_LOCK = threading.Lock()


def _anchor_path():
    return config.STORE / "audit_anchor.json"


def _anchor_sig(rid: str, n: int, head: str) -> str:
    return hmac.new(auth.derive_key("anchor"), f"{rid}|{n}|{head}".encode(), hashlib.sha256).hexdigest()


def _anchor_put(rid: str, n: int, head: str) -> None:
    """Persist the chain head of run ``rid`` outside the run file (signed, so editing it needs the secret)."""
    if not rid:
        return
    with _ANCHOR_LOCK:
        try:
            data = json.loads(_anchor_path().read_text())
        except Exception:
            data = {}
        data[rid] = {"n": n, "head": head, "sig": _anchor_sig(rid, n, head)}
        config.write_atomic(_anchor_path(), json.dumps(data))


def _anchor_get(rid: str) -> Optional[Dict[str, Any]]:
    try:
        return json.loads(_anchor_path().read_text()).get(rid)
    except Exception:
        return None


def verify_log(run: Dict[str, Any]) -> Dict[str, Any]:
    """Check the tamper-evident chain of the approval log.

    Detects edited entries, removed or stripped hashes, reordering, truncation (via the signed head anchor) and
    rewritten-and-rehashed entries (they cannot carry a valid HMAC without the server secret). Entries written by
    earlier releases carry only an unkeyed 16-character hash; they are still chain-checked but reported as
    ``legacy-unsigned`` because their integrity cannot be proven against someone who can edit the file.

    Args:
        run: Stored run.

    Returns:
        ``{ok, status, entries, legacy_unsigned, mode}`` where ``status`` is ``verified`` (all keyed),
        ``legacy-unsigned`` (only old entries), ``mixed`` (old entries followed by keyed ones) or ``tampered``;
        on failure ``{ok: False, status: "tampered", broken_at, reason, ...}``.
    """
    log = run.get("approval", {}).get("log", [])
    prev = ""
    legacy = 0
    keyed = 0
    for i, e in enumerate(log):
        body = {k: v for k, v in e.items() if k != "hash"}
        if e.get("alg") == CHAIN_ALG:
            if "hash" not in e or e.get("prev", "") != prev or not hmac.compare_digest(str(e["hash"]), _sign(prev, body)):
                return _broken(i, "entry was altered, removed or re-ordered", len(log))
            keyed += 1
        else:
            if keyed:
                return _broken(i, "an unsigned entry follows signed entries", len(log))  # downgrade / forgery
            if "hash" not in e:
                prev = ""
                legacy += 1
                continue  # written before hashing existed
            no_officer = {k: v for k, v in body.items() if k != "officer"}
            if e.get("prev", "") != prev or e["hash"] not in (_entry_hash(prev, body), _entry_hash(prev, no_officer)):
                return _broken(i, "entry was altered or removed", len(log))
            legacy += 1
        prev = e["hash"]
    anchor = _anchor_get(run.get("id", ""))
    if anchor:
        if not hmac.compare_digest(anchor.get("sig", ""), _anchor_sig(run.get("id", ""), anchor.get("n", 0), anchor.get("head", ""))):
            return _broken(0, "the stored chain anchor was modified", len(log))
        n = anchor["n"]
        if len(log) < n:
            return _broken(len(log), f"the log was truncated ({len(log)} of {n} entries remain)", len(log))
        if log[n - 1].get("hash") != anchor["head"]:
            return _broken(n - 1, "an entry before the anchored head was rewritten", len(log))
    status = "verified" if keyed and not legacy else "legacy-unsigned" if legacy and not keyed else "mixed" if legacy else "verified"
    return {
        "ok": True,
        "status": status,
        "entries": len(log),
        "legacy_unsigned": legacy,
        "mode": CHAIN_ALG if keyed else "legacy-sha256",
    }


def _broken(index0: int, reason: str, n: int) -> Dict[str, Any]:
    """Failure record of :func:`verify_log` (``broken_at`` is 1-based like the old API)."""
    return {"ok": False, "status": "tampered", "broken_at": index0 + 1, "reason": reason, "entries": n}


def outcome(run: Dict[str, Any]) -> Dict[str, str]:
    """Describe the most recent approval action precisely, for toasts and notifications.

    Returns:
        ``{outcome, message}``; ``outcome`` is forwarded | returned | approved | approved_with_conditions |
        rejected | recommended. A forward is never described as an approval.
    """
    a = run["approval"]
    e = a["log"][-1] if a["log"] else None
    if not e:
        return {"outcome": "none", "message": ""}
    nxt = STAGES[a["current"]]["name"] if a["state"] == "in_progress" else ""
    lvl = a["current"] + 1
    if e["action"] == "recommend":
        return {"outcome": "recommended", "message": "Your recommendation was recorded; the stage has not moved."}
    if e["action"] == "reject":
        return {"outcome": "rejected", "message": "Rejection recorded. The workflow is closed."}
    if e["action"] == "return":
        return {"outcome": "returned", "message": f"Returned to Level {lvl} - {nxt} with your reason."}
    if a["state"] == "approved":
        if e.get("override"):
            return {
                "outcome": "approved_with_conditions",
                "message": "Final sanction recorded WITH CONDITIONS; your override rationale is in the audit log.",
            }
        if e.get("conditions"):
            return {"outcome": "approved_with_conditions", "message": "Final sanction recorded with conditions."}
        return {"outcome": "approved", "message": "Final sanction recorded."}
    return {"outcome": "forwarded", "message": f"Forwarded to Level {lvl} - {nxt}. This is a hand-off, not an approval."}


def verdict(run: Dict[str, Any]) -> Dict[str, Any]:
    """Indicative validity of the DPR against the IRC / MoRTH-based checks; the competent authority
    decides.

    Args:
        run: Stored run.

    Returns:
        {state, label, reason, critical, major, minor, advisory, total, package, basis}.
    """
    dpr = [f for f in run["findings"] if f.get("scope", "dpr") == "dpr"]
    c = sum(f["severity"] == "Critical" for f in dpr)
    m = sum(f["severity"] == "Major" for f in dpr)
    n = len(dpr)
    if c:
        state, label, why = (
            "not_valid",
            "Not valid as submitted",
            f"{c} Critical deviation(s) affect the sanctioned basis and must be resolved first.",
        )
    elif m:
        state, label, why = (
            "revise",
            "Valid with revisions required",
            f"No Critical deviations, but {m} Major deviation(s) need correction before acceptance.",
        )
    else:
        state, label, why = "valid", "Valid", "No Critical or Major deviations were found."
    allf = run["findings"]
    pc = sum(f["severity"] == "Critical" for f in allf)
    pm = sum(f["severity"] == "Major" for f in allf)
    extra = [f for f in allf if f.get("scope") in ("cross", "supporting")]
    pkg = None
    if run.get("support"):
        ps = "not_valid" if pc else "revise" if pm else "valid"
        pkg = {
            "state": ps,
            "label": {
                "not_valid": "Package not valid as submitted",
                "revise": "Package valid with revisions required",
                "valid": "Package valid",
            }[ps],
            "critical": pc,
            "major": pm,
            "reason": f"Including the supporting documents and cross-validation: {pc} Critical and {pm} Major observation(s) across {len(allf)}; {sum(f['severity'] == 'Critical' for f in extra)} of the Critical and {sum(f['severity'] == 'Major' for f in extra)} of the Major arise outside the DPR itself.",
            "stale": bool(run.get("cross_stale")),
        }
    return {
        "package": pkg,
        "state": state,
        "label": label,
        "reason": why,
        "critical": c,
        "major": m,
        "minor": sum(f["severity"] == "Minor" for f in dpr),
        "advisory": sum(f["severity"] == "Advisory" for f in dpr),
        "total": n,
        "basis": (
            "Checked against the built-in IRC / MoRTH standards baseline, the IRC / MoRTH edition "
            "catalogue and any requirement packs you enabled. Indicative only - the competent "
            "authority decides."
        ),
    }


AREAS = [
    (
        "Compliance",
        "IRC / MoRTH codes and editions",
        "Codes cited, editions, superseded or mixed editions, requirement packs",
    ),
    (
        "Technical validation",
        "Design parameters, benchmark tables and formulae",
        "Values compared with the IRC / MoRTH-based baseline and enabled requirement packs",
    ),
    (
        "Completeness",
        "Chapters, sections and required content",
        "Mandatory chapters, annexures, tables, figures and open items",
    ),
    (
        "Arithmetic",
        "Calculations, totals and chainages",
        "Column totals, length / chainage arithmetic, curve geometry",
    ),
    (
        "Consistency",
        "Internal consistency",
        "Conflicting values, foreign-project text, serial numbers, dates",
    ),
    ("Document integrity", "Document integrity", "Hidden text, unreadable pages, workbook hygiene"),
]
TYPES = [
    ("dpr", "DPR (main report)"),
    ("reports", "Supporting reports"),
    ("schedules", "Technical schedules"),
    ("drawings", "Drawings & GADs"),
    ("boq", "BOQ & cost estimates"),
    ("alignment", "Alignment & curve data"),
    ("other", "Other / presentations"),
]
SEV_DEF = {
    "Critical": "Affects approval: a figure or fact that changes the project's financial or technical basis.",
    "Major": "Material deviation or inconsistency to be resolved before the DPR can be accepted.",
    "Minor": "Presentation, completeness or hygiene issue to correct in the next revision.",
    "Advisory": "For the reviewer's awareness; depends on context or an unverifiable source.",
}
SEVS = ["Critical", "Major", "Minor", "Advisory"]
LIMITS = [
    (
        "IRC / MoRTH baseline",
        (
            "The built-in IRC / MoRTH verification rests on the single public reference document and "
            "the public IRC edition catalogue available to this prototype, not on the official clause "
            "text of the codes, MoRTH Specifications or NHAI circulars. Findings against the baseline "
            "show where the DPR departs from that reference; compliance with a specific clause must be "
            "confirmed by the officer. Loading official requirement packs through the rule template "
            "extends the checks without changing the system."
        ),
    ),
    (
        "Drawings",
        (
            "Drawing sheets are read through their text layer, OCR and (for DXF) their annotation "
            "entities. Geometry is not interpreted: spans, clearances and cross-section dimensions are "
            "compared only where they appear as text."
        ),
    ),
    (
        "Recomputation",
        (
            "Line amounts, totals, units, duplicates and rate outliers are recomputed. Design "
            "quantities are not re-derived from drawings, and pavement thickness, traffic projection "
            "and economic returns are not recomputed."
        ),
    ),
    (
        "Scope of automation",
        (
            "Observations are machine-generated to support, not replace, the Principal and Domain "
            "Experts and Appraisal Committees. Every finding is marked for officer review."
        ),
    ),
]


def report_facts(R: Dict[str, Any]) -> str:
    """Plain-text facts of a report: the only material the optional AI summary may draw on.

    Args:
        R: Partial report.

    Returns:
        Facts text.
    """
    v, o, X = R["verdict"], R["overall"], R["cross"]
    L = [
        f"DPR verification result: {v['label']} ({v['critical']} Critical, {v['major']} Major, {v['minor']} Minor, {v['advisory']} Advisory in the DPR itself).",
        f"All observations including supporting documents: {o['Critical']} Critical, {o['Major']} Major, {o['Minor']} Minor, {o['Advisory']} Advisory.",
    ]
    for a in R["areas"]:
        if a["total"]:
            L.append(f"{a['area']}: {a['total']} observation(s).")
    for t in R["types"]:
        if t["supplied"]:
            L.append(
                f"{t['label']}: {len(t['documents'])} document(s), {sum(t['counts'].values()) if t['counts'] else 0} observation(s)."
            )
    if X["done"]:
        L.append(
            f"Cross-validation against the technical schedules: {X['discrepancies']} discrepancies between documents, {X['completeness_observations']} completeness observations, {X['inside_documents']} observations inside supporting documents."
        )
    return " ".join(L)


def report(run: Dict[str, Any]) -> Dict[str, Any]:
    """Consolidated review report: verification, per-document-type analysis, cross-validation and final
    severity classes.

    Args:
        run: Stored run.

    Returns:
        Report used by the Review Report page and the DOCX export.
    """
    a = init(run)
    fs = run["findings"]
    v = verdict(run)
    cnt = lambda L: {s: sum(f["severity"] == s for f in L) for s in SEVS}
    top = lambda L, n=5: [
        {"id": f["id"], "severity": f["severity"], "title": f["title"], "decision": f.get("decision", "")}
        for f in sorted(
            L,
            key=lambda f: (
                SEVS.index(f["severity"]) if f["severity"] in SEVS else 9,
                -f.get("confidence", 0),
            ),
        )[:n]
    ]
    dpr = [f for f in fs if f.get("scope", "dpr") == "dpr"]
    areas = []
    for cat, label, hint in AREAS:
        L = [f for f in dpr if f["category"] == cat]
        areas.append({"area": label, "hint": hint, "counts": cnt(L), "total": len(L), "top": top(L, 3)})
    X = run.get("cross") or {}
    S = X.get("schedule") or {}
    M = X.get("matrix", [])
    xs = [f for f in fs if f.get("scope") in ("cross", "supporting")]
    mism = sum(1 for r in M for c in r["support"].values() if not c["match"])
    tot = sum(len(r["support"]) for r in M)
    cross = {
        "done": bool(X),
        "stale": bool(run.get("cross_stale")),
        "has_schedule": bool(S.get("anchor")),
        "anchor": S.get("anchor", []),
        "documents_compared": len(S.get("docs", [])),
        "schedule_observations": S.get("observations", 0),
        "completeness_observations": S.get("completeness", 0),
        "parameter_comparisons": tot,
        "parameter_mismatches": mism,
        "discrepancies": sum(f.get("scope") == "cross" for f in xs),
        "inside_documents": sum(f.get("scope") == "supporting" for f in xs),
        "counts": cnt(xs),
        "classes": S.get("classes", []),
        "top": top([f for f in xs if "schedule-anchor" in (f.get("tags") or [])] or xs, 6),
    }
    shown = {x["id"] for a_ in areas for x in a_["top"]} | {x["id"] for x in cross["top"]}
    docs = {d["id"]: d for d in run["docs"]}
    sup = {s["id"]: s for s in run.get("support", [])}

    def owner(f):
        """The owner key of the run."""
        e = next(
            (
                e
                for e in f["evidence"]
                if e.get("role") in ("target", "dpr", "support") and e.get("docid") in docs
            ),
            None,
        )
        return e["docid"] if e else None

    bydoc = {}
    for f in fs:
        o = owner(f)
        if o:
            bydoc.setdefault(o, []).append(f)
    types = []
    for key, label in TYPES:
        items = []
        for d in run["docs"]:
            if (d.get("category") or "dpr") != key:
                continue
            L = bydoc.get(d["id"], [])
            s = sup.get(d["id"], {})
            items.append(
                {
                    "name": d["name"],
                    "pages": d["npages"],
                    "kind": d["kind"],
                    "parameters": s.get("facts"),
                    "structures": s.get("structures"),
                    "tables": s.get("tables"),
                    "counts": cnt(L),
                    "total": len(L),
                    "top": top([f for f in L if f["id"] not in shown and key != "dpr"], 3),
                    "elsewhere": sum(1 for f in L if f["id"] in shown or key == "dpr"),
                }
            )
        types.append(
            {
                "key": key,
                "label": label,
                "supplied": bool(items),
                "documents": items,
                "counts": (
                    cnt(
                        [
                            f
                            for it in items
                            for f in bydoc.get(
                                next(i for i, d in docs.items() if d["name"] == it["name"]), []
                            )
                        ]
                    )
                    if items
                    else {}
                ),
            }
        )
    by_scope = {
        "DPR verification": cnt(dpr),
        "Cross-document discrepancies": cnt([f for f in xs if f.get("scope") == "cross"]),
        "Inside supporting documents": cnt([f for f in xs if f.get("scope") == "supporting"]),
    }
    overall = cnt(fs)
    decided = sum(1 for f in fs if f.get("decision"))
    und = [f for f in fs if f["severity"] in ("Critical", "Major") and not f.get("decision")]
    if overall["Critical"]:
        concl = f"{overall['Critical']} Critical observation(s) affect the sanctioned basis; the DPR should not proceed until they are resolved."
    elif overall["Major"]:
        concl = f"No Critical observations, but {overall['Major']} Major observation(s) need resolution before acceptance."
    else:
        concl = "No Critical or Major observations were found."
    facts_text = report_facts(
        {
            "verdict": v,
            "overall": overall,
            "cross": cross,
            "areas": areas,
            "types": types,
            "by_scope": by_scope,
        }
    )
    return {
        "facts_text": facts_text,
        "title": ", ".join(d["name"] for d in run["docs"] if (d.get("category") or "dpr") == "dpr"),
        "created": run["created"],
        "verified_against": run["profile_name"],
        "verdict": v,
        "verification": {"areas": areas, "counts": cnt(dpr), "total": len(dpr)},
        "types": types,
        "cross": cross,
        "classes": [
            {
                "severity": s,
                "definition": SEV_DEF[s],
                "total": overall[s],
                **{k: by_scope[k][s] for k in by_scope},
            }
            for s in SEVS
        ],
        "scopes": list(by_scope),
        "final": {
            "total": len(fs),
            "conclusion": concl,
            "decided": decided,
            "undecided_critical_major": len(und),
            "workflow": a["state"],
            "stage": STAGES[a["current"]]["name"],
        },
        "log_integrity": verify_log(run),
        "limitations": [{"title": a, "text": b} for a, b in LIMITS],
        "disclaimer": run.get("disclaimer", ""),
    }
