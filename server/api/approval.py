"""Approval workflow routes: the original per-run endpoint plus per-level queues, briefs and hand-offs.

@module   server.api.approval
@layer    api
@stability stable

Backward compatible: ``GET/POST /api/runs/<rid>/approval`` and ``GET /api/approval/config`` behave as before.
New helpers (``queue``, ``brief``, ``timeline``, ``forward``, ``return``, ``conclude``) are thin wrappers
around the
same :func:`server.approval.act`, so every action lands in the one tamper-evident, hash-chained log.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from flask.typing import ResponseReturnValue
from flask import Blueprint, jsonify, request

from .. import access, approval, auth, officers, registry, workflow
from ..ingest import ingest_file
from ..intel.analyze import analyze_cached
from .reports import extractions
from .state import current_officer, load_run, run_lock, save_run

bp = Blueprint("approval", __name__)

_FACT_KEYS = (
    "project_length",
    "project_cost",
    "civil_cost",
    "cost_per_km",
    "design_speed",
    "carriageway_width",
)
_VERB = {"approve": "forwarded", "recommend": "commented on", "return": "returned", "reject": "rejected"}


def _payload(run: Dict[str, Any]) -> Dict[str, Any]:
    """Standard response of the approval endpoints: state, summary, stage definitions and an accurate ``outcome``/``message``."""
    return {
        "approval": run["approval"],
        "summary": approval.summary(run),
        "stages": approval.STAGES,
        **approval.outcome(run),
    }


def _notify_handoff(run: Dict[str, Any], rid: str, officer: Dict[str, Any]) -> None:
    """Notify the officers who are now responsible (next level on forward, previous level on return).

    Recipients are addressed by role id (everyone signed in at the receiving level, who are routed the run) and by the
    ownership key of the run's owner and of the acting officer. Nobody else is told: the text names the DPR.
    """
    a = run["approval"]
    e = a["log"][-1]
    dpr = ", ".join(d["name"] for d in run["docs"] if d.get("category", "dpr") == "dpr")
    if len(dpr) > 50:
        dpr = dpr[:49].rstrip(" .,-(") + "…"  # elide visibly; a mid-word cut read like a typo
    nxt = ""
    if a["state"] == "in_progress" and e["action"] in ("approve", "return"):
        nxt = " — now with " + approval.STAGES[a["current"]]["name"]
    elif a["state"] != "in_progress":
        nxt = " — workflow " + a["state"]
    verb = "gave final sanction to" if a["state"] == "approved" else _VERB[e["action"]]
    text = f"{e['actor']} ({e['role']}) {verb} “{dpr}”{nxt}." + (
        f" Comment: {e['comment']}" if e["comment"] else ""
    )
    if e.get("conditions"):
        text += " Conditions: " + "; ".join(e["conditions"]) + "."
    roles_acted = {x.get("role") for x in a["log"]}
    if a["state"] == "in_progress" and e["action"] in ("approve", "return"):
        who = officers.ids_at_stage(a["current"])
    else:  # closed: everyone who handled the run learns the outcome
        who = [o["id"] for o in officers.directory() if o["role"] in roles_acted]
    to: Any = list({*who, officer["id"], auth.owner_key() or officer["id"], *([run["owner_key"]] if run.get("owner_key") else [])})
    officers.notify("approval", rid, text, to=to, by=officer["id"])


def _act(rid: str, stage: Optional[int], action: str, comment: str, conditions: Optional[List[str]] = None):
    """Shared implementation of every approval action.

    Args:
        rid: Run id.
        stage: 0-based stage; ``None`` means the run's current stage.
        action: approve | recommend | return | reject.
        comment: Officer's note.
        conditions: Conditions attached to a final approval.

    Returns:
        A Flask response: the updated approval payload, 401 when nobody is signed in, or 400 ``{error}``.
    """
    o, nm = current_officer()
    if not o:
        return {"error": "Sign in as an officer to act on a DPR", "code": "auth_required"}, 401
    with run_lock(rid):
        run = load_run(rid)
        if stage is None:
            stage = approval.init(run)["current"]
        try:
            a = approval.act(
                run, int(stage), action, o["role"], nm or o["role"], comment, conditions, o["id"]
            )
        except approval.RuleError as e:
            return {"error": str(e), "code": e.code, "blockers": e.blockers}, 400
        except ValueError as e:
            return {"error": str(e), "code": "rule_violation"}, 400
        save_run(rid, run)
    _notify_handoff(run, rid, o)
    return jsonify(_payload(run))


@bp.get("/api/approval/config")
def appr_cfg() -> ResponseReturnValue:
    """The four approval stages (id, name, office, roles, final role, purpose, focus categories)."""
    return jsonify(approval.STAGES)


@bp.get("/api/runs/<rid>/approval")
def appr_get(rid: str) -> ResponseReturnValue:
    """Approval state, consolidated summary and stage definitions of a run (initialises approval if needed)."""
    run = load_run(rid)
    if "approval" not in run:  # first look at an older run; showcase and finished runs already carry theirs
        with run_lock(rid):
            run = load_run(rid)
            approval.init(run)
            save_run(rid, run)
    return jsonify(_payload(run))


@bp.post("/api/runs/<rid>/approval")
def appr_act(rid: str) -> ResponseReturnValue:
    """Act at a stage.

    Body: ``{stage:int, action:"approve"|"recommend"|"return"|"reject", comment?, conditions?:[str]}``.
    401 when not signed in; 400 ``{error}`` for rule violations (wrong stage, role, undecided Criticals,
    missing comment on return/reject, conditions on a non-final approval).
    """
    b = request.get_json(silent=True, force=True)
    try:
        stage, action = int(b["stage"]), str(b["action"])
    except (TypeError, KeyError, ValueError):
        return {"error": "Send stage (number) and action.", "code": "bad_request"}, 400
    if action not in ("approve", "recommend", "return", "reject"):
        return {"error": "Unknown action.", "code": "bad_request"}, 400
    return _act(rid, stage, action, str(b.get("comment", "")), b.get("conditions"))


@bp.get("/api/approval/queue")
def appr_queue() -> ResponseReturnValue:
    """Runs waiting at an approval level.

    Query: ``level`` 1-4 (default: the signed-in officer's level, else 1).

    Returns:
        ``{level, title, items:[{run_id, title, created, owner, verdict, total, decided, pct, critical_open,
        major_open, handoff, returned, pinned, showcase}]}``, oldest first.
    """
    o, _ = current_officer()
    level = request.args.get("level", type=int) or ((o["stage_idx"] + 1) if o else 1)
    if level not in workflow.LEVEL_TITLES:
        return {"error": "level must be 1-4", "code": "bad_request"}, 400
    # only runs the caller may open: the saved samples, their own runs and runs routed to their level
    runs = [load_run(i) for i in access.visible_ids(access.principal(), 200)]
    return jsonify(
        {"level": level, "title": workflow.LEVEL_TITLES[level], "items": workflow.queue(runs, level)}
    )


def _facts(run: Dict[str, Any]) -> List[Dict[str, Any]]:
    """Key figures stated in the DPR text (length, cost, speed...) with their page, for the L3 brief."""
    out: Dict[str, Dict[str, Any]] = {}
    try:
        from ..verify.cross import _src_path

        for d in run["docs"]:
            if d.get("category", "dpr") != "dpr":
                continue
            for f in analyze_cached(ingest_file(_src_path(d["id"]), d["name"]))["facts"]:
                if f["key"] in _FACT_KEYS and f["key"] not in out:
                    out[f["key"]] = {k: f[k] for k in ("key", "label", "value", "unit", "page")} | {
                        "doc": d["name"]
                    }
    except Exception:
        pass
    return list(out.values())


@bp.get("/api/runs/<rid>/approval/brief")
def appr_brief(rid: str) -> ResponseReturnValue:
    """Purpose-built payload for one approval level.

    Query: ``level`` 1-4 (default: the run's current level) and ``since`` (epoch seconds; default the signed-in
    officer's previous visit to this run). See :func:`server.workflow.brief` for the sections of each level.
    """
    run = load_run(rid)
    o, _ = current_officer()
    level = request.args.get("level", type=int) or (approval.init(run)["current"] + 1)
    if level not in workflow.LEVEL_TITLES:
        return {"error": "level must be 1-4", "code": "bad_request"}, 400
    since = request.args.get("since", type=float)
    if since is None:
        since = officers.last_visit_ts(o["id"], rid) if o else 0.0
    extras: Dict[str, Any] = {}
    if level == 3:
        extras["facts"] = _facts(run)
    if level == 2:
        try:
            extras["structures"] = registry.build_structures(run, extractions(rid))
        except Exception:
            extras["structures"] = None
    return jsonify(workflow.brief(run, level, extras, since))


@bp.get("/api/runs/<rid>/approval/timeline")
def appr_timeline(rid: str) -> ResponseReturnValue:
    """Read-only audit timeline (analysis, approval actions with hashes, officer decisions) plus log integrity."""
    run = load_run(rid)
    return jsonify({"events": workflow.audit_timeline(run), "log_integrity": approval.verify_log(run)})


@bp.post("/api/runs/<rid>/approval/forward")
def appr_forward(rid: str) -> ResponseReturnValue:
    """Hand the run to the next level. Body ``{note}`` (required). Equivalent to ``approve`` at the current stage."""
    note = (request.get_json(silent=True) or {}).get("note", "").strip()
    if not note:
        return {"error": "A scrutiny note is required to forward to the next level", "code": "note_required"}, 400
    return _act(rid, None, "approve", note)


@bp.post("/api/runs/<rid>/approval/return")
def appr_return(rid: str) -> ResponseReturnValue:
    """Return the run to the previous level. Body ``{reason}`` (required)."""
    reason = (request.get_json(silent=True) or {}).get("reason", "").strip()
    if not reason:
        return {"error": "A reason is required to return", "code": "note_required"}, 400
    return _act(rid, None, "return", reason)


@bp.post("/api/runs/<rid>/approval/conclude")
def appr_conclude(rid: str) -> ResponseReturnValue:
    """Final-authority decision (level 4 only).

    Body: ``{decision:"approve"|"approve_with_conditions"|"reject", comment?, conditions?:[str]}``. Conditions are
    required for ``approve_with_conditions``; a reason (``comment``) is required for ``reject``. Plain ``approve`` is
    refused (``final_blocked``) while a confirmed Critical is open or the verdict is "Not valid as submitted";
    ``approve_with_conditions`` then needs a written rationale in ``comment`` (``rationale_required``), which is logged.
    """
    b = request.get_json(silent=True) or {}
    d = b.get("decision", "")
    if d not in ("approve", "approve_with_conditions", "reject"):
        return {"error": "decision must be approve, approve_with_conditions or reject", "code": "bad_request"}, 400
    conds = [c for c in (b.get("conditions") or []) if str(c).strip()]
    if d == "approve_with_conditions" and not conds:
        return {"error": "List at least one condition", "code": "rule_violation"}, 400
    run = load_run(rid)
    if approval.init(run)["current"] != len(approval.STAGES) - 1:
        return {
            "error": "Only the final authority can conclude, after the earlier levels have forwarded the run",
            "code": "wrong_stage",
        }, 400
    return _act(
        rid,
        len(approval.STAGES) - 1,
        "reject" if d == "reject" else "approve",
        b.get("comment", ""),
        conds if d == "approve_with_conditions" else None,
    )
