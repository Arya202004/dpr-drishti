"""Officer directory, demo sign-in, presence, per-run progress and notifications.

@module    server.officers
@layer     api
@stability stable

Sign-in is a demo (role plus name, no password); a production deployment would sit behind the
organisation's single sign-on. Notifications and visits are kept in ``store/activity.json`` under a lock.
Presence (who is online) is deliberately **in memory only**: the browser pings every ~20 s, and a disk write per ping
made that endpoint slower than it needs to be; presence is worthless after a restart anyway.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, List, Optional, Union

import json, time, threading, uuid, re, os
from . import config, approval, roles

LOCK = threading.RLock()
ONLINE_SECS = 45  # the browser pings every 20 s
_PRESENCE: Dict[str, Dict[str, Any]] = {}
_PRES_LOCK = threading.Lock()


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def directory() -> List[Dict[str, Any]]:
    """One entry per role of the v2 catalogue (:mod:`server.roles`), in the shape older callers expect.

    Returns:
        Entries with ``id``, ``role`` (NHAI title), ``stage_id``, ``stage_idx`` (0-based level, ``None`` outside the
        chain), ``stage_name`` (level label), ``office``, ``final`` (the role that moves the review on) and ``level``.
    """
    out = []
    for r in roles.ROLES:
        lv = r["level"]
        L = roles.LEVELS.get(lv) if lv else None
        out.append(
            {
                "id": r["id"],
                "role": r["title"],
                "designation": r["designation"],
                "stage_id": L["id"] if L else r["kind"],
                "stage_idx": (lv - 1) if lv else None,
                "stage_name": L["label"] if L else ("Matters reserved to the Authority" if r["kind"] == "reserved" else r["title"]),
                "office": r["office"],
                "final": r["id"] == roles.LEVEL_HOLDER.get(lv or 0),
                "level": lv,
                "kind": r["kind"],
            }
        )
    return out


def get(oid: str, act: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """Look up a role by id; for the evaluator, return the role chosen in "Act as" marked ``evaluator``.

    Args:
        oid: Role id (``piu-pd``, ``evaluator`` ...).
        act: For ``oid == "evaluator"``: the role being acted as (default :data:`server.roles.EVALUATOR_DEFAULT_ROLE`).

    Returns:
        Directory entry, or None for an unknown id.
    """
    if oid == "evaluator":
        as_id = act if act in roles.ACTABLE else roles.EVALUATOR_DEFAULT_ROLE
        base = next((o for o in directory() if o["id"] == as_id), None)
        return {**base, "evaluator": True, "act_as": as_id, "login_role": "evaluator"} if base else None
    return next((o for o in directory() if o["id"] == oid), None)


def _file():
    return config.STORE / "activity.json"


def _load():
    try:
        return json.loads(_file().read_text())
    except Exception:
        return {"presence": {}, "visits": {}, "notes": [], "read": {}}


def _save(d):
    tmp = _file().with_suffix(".tmp")
    tmp.write_text(json.dumps(d))
    os.replace(tmp, _file())


def login(oid: str, name: str, act: Optional[str] = None) -> Dict[str, Any]:
    """Demonstration sign-in with a role and a name (no password; COPY_DECK SGN-08).

    Args:
        oid: Role id. ``evaluator`` signs in without a name and acts as ``act``.
        name: Officer's name (required for every role except the evaluator).
        act: Evaluator only: the role to act as.

    Returns:
        Role entry plus the name.

    Raises:
        ValueError: For an unknown role or an empty name (COPY_DECK ERR-01 / ERR-02).
    """
    if not oid:
        raise ValueError("Select your role.")
    o = get(oid, act)
    if not o:
        raise ValueError("Select your role.")
    if oid == "evaluator":
        name = "Evaluator"
    if not name.strip():
        raise ValueError("Enter your name. It is recorded with every decision.")
    with _PRES_LOCK:
        _PRESENCE[oid] = {
            "name": name.strip(),
            "last_seen": time.time(),
            "online": True,
            "run": None,
            "view": None,
            "login_at": time.strftime("%H:%M"),
        }
    return {**o, "id": oid if oid != "evaluator" else "evaluator", "name": name.strip()}


def logout(oid: str) -> None:
    """Mark an officer offline.

    Args:
        oid: Role id.

    Returns:
        None
    """
    with _PRES_LOCK:
        if oid in _PRESENCE:
            _PRESENCE[oid]["online"] = False


def heartbeat(oid: str, name: str, run: Optional[str], view: Optional[str]) -> None:
    """Record presence and what the officer is viewing.

    Args:
        oid: Role id.
        name: Officer's name.
        run: Run being viewed.
        view: Screen being viewed.

    Returns:
        None
    """
    if not get(oid):
        return
    with _PRES_LOCK:  # memory only: no file read, no file write, no waiting on other requests' I/O
        p = _PRESENCE.setdefault(oid, {"login_at": time.strftime("%H:%M")})
        p.update(
            {
                "name": name or p.get("name", ""),
                "last_seen": time.time(),
                "online": True,
                "run": run,
                "view": view,
            }
        )


def visit(oid: str, run: Optional[str], tab: str) -> None:
    """Record that an officer opened a tab of a run.

    Args:
        oid: Role id.
        run: Run id.
        tab: Tab name.

    Returns:
        None
    """
    if not get(oid) or not run:
        return
    with LOCK:
        d = _load()
        v = (
            d["visits"]
            .setdefault(run, {})
            .setdefault(oid, {"tabs": {}, "first": time.strftime("%Y-%m-%d %H:%M")})
        )
        v["tabs"][tab] = time.strftime("%H:%M:%S")
        v["last"] = time.strftime("%Y-%m-%d %H:%M")
        v["last_ts"] = time.time()
        _save(d)


def ids_at_stage(stage_idx: int) -> List[str]:
    """Ids of every officer role at an approval stage.

    Args:
        stage_idx: 0-based stage.

    Returns:
        Officer ids.
    """
    return [o["id"] for o in directory() if o["stage_idx"] == stage_idx]


def ids_for_roles(roles: Any) -> List[str]:
    """Ids of the officer roles whose role name is in ``roles`` (used to tell the people who handled a run)."""
    wanted = set(roles)
    return [o["id"] for o in directory() if o["role"] in wanted]


def last_visit_ts(oid: str, run: str) -> float:
    """When the officer last opened this run.

    Args:
        oid: Role id.
        run: Run id.

    Returns:
        Epoch seconds, 0 if never.
    """
    return float(_load()["visits"].get(run, {}).get(oid, {}).get("last_ts", 0))


def notify(
    kind: str, run: str, text: str, to: Union[str, List[str]] = "all", by: Optional[str] = None
) -> None:
    """Add a notification.

    Args:
        kind: verdict, template, cross or approval.
        run: Run id.
        text: Message.
        to: 'all' or a list of officer ids.
        by: Sender id.

    Returns:
        None
    """
    with LOCK:
        d = _load()
        d["notes"].append(
            {
                "id": uuid.uuid4().hex[:8],
                "ts": time.time(),
                "at": time.strftime("%d %b %H:%M"),
                "kind": kind,
                "run": run,
                "text": text,
                "to": to,
                "by": by,
            }
        )
        d["notes"] = d["notes"][-300:]
        _save(d)


def notes_for(oid: str, key: Optional[str] = None) -> Dict[str, Any]:
    """Notifications addressed to an officer, newest first (at most 40).

    Args:
        oid: Role id (notes sent to everyone at a level are addressed by role id).
        key: Ownership key (visitor id) - notes about the visitor's own runs are addressed to it, and the read marker
            is kept per visitor so role-mates do not clear each other's unread badge.

    Returns:
        {items, unread}.
    """
    d = _load()
    me = key or oid
    last = d["read"].get(me, 0)
    mine = [
        n
        for n in d["notes"]
        if n["to"] == "all" or (isinstance(n["to"], list) and (oid in n["to"] or me in n["to"]))
    ]
    mine = sorted(mine, key=lambda n: -n["ts"])[:40]
    return {
        "items": [dict(n, unread=n["ts"] > last) for n in mine],
        "unread": sum(1 for n in mine if n["ts"] > last),
    }


def mark_read(oid: str, key: Optional[str] = None) -> None:
    """Mark all notifications as read for an officer.

    Args:
        oid: Role id.
        key: Ownership key (visitor id); the read marker is stored under it when given.

    Returns:
        None
    """
    with LOCK:
        d = _load()
        d["read"][key or oid] = time.time()
        _save(d)


def _step_states(run, oid, visits):
    """Progress of one officer on one run, derived from what that officer has actually opened / decided."""
    tabs = (visits.get(run["id"], {}).get(oid) or {}).get("tabs", {})
    fs = run["findings"]
    dpr = [f for f in fs if f.get("scope", "dpr") == "dpr"]
    xs = [f for f in fs if f.get("scope") in ("cross", "supporting")]
    und = lambda L: sum(1 for f in L if f["severity"] in ("Critical", "Major") and not f.get("decision"))
    has_sched = any(s.get("category") == "schedules" for s in run.get("support", []))
    mine = lambda L: sum(1 for f in L if f.get("decided_by") == oid)
    if "dpr" not in tabs:
        a = {"state": "todo", "text": "IRC / MoRTH verification not reviewed yet"}
    elif und(dpr):
        a = {
            "state": "doing",
            "text": f"IRC / MoRTH verification: {und(dpr)} Critical/Major still undecided ({mine(dpr)} decided by this officer)",
        }
    else:
        a = {"state": "done", "text": "IRC / MoRTH verification reviewed"}
    if not has_sched:
        b = {"state": "blocked", "text": "Technical schedules not uploaded – cross-validation cannot run"}
    elif "cross" not in tabs:
        b = {"state": "todo", "text": "Schedules and supporting documents not cross-validated yet"}
    elif und(xs):
        b = {
            "state": "doing",
            "text": f"Cross-validation: {und(xs)} Critical/Major still undecided ({mine(xs)} decided by this officer)",
        }
    else:
        b = {"state": "done", "text": "Schedules cross-validated against supporting documents"}
    c = (
        {"state": "done", "text": "Final summary reviewed"}
        if "approval" in tabs
        else {"state": "todo", "text": "Final summary not opened yet"}
    )
    return [a, b, c]


def _status(run, o):
    A = run.get("approval") or {}
    mine = [e for e in A.get("log", []) if e.get("role") == o["role"]]
    if mine:
        e = mine[-1]
        return {
            "status": {
                "approve": "Approved",
                "recommend": "Commented",
                "return": "Returned",
                "reject": "Rejected",
            }[e["action"]],
            "comment": e["comment"],
            "at": e["at"],
        }
    cur = A.get("current", 0)
    if A.get("state") in ("approved", "rejected"):
        return {"status": "Closed (" + A["state"] + ")", "comment": "", "at": ""}
    if o["stage_idx"] > cur:
        return {"status": "Awaiting earlier stage", "comment": "", "at": ""}
    return {"status": "Pending", "comment": "", "at": ""}


def dashboard(load_run_fn: Callable[[str], Dict[str, Any]], list_runs_fn: List[str]) -> Dict[str, Any]:
    """Officer-by-officer progress board and the recent runs' approval status.

    Args:
        load_run_fn: Loads a run by id.
        list_runs_fn: Run ids to include.

    Returns:
        {officers, runs, stages, now}.
    """
    d = _load()
    with _PRES_LOCK:
        presence = {k: dict(v) for k, v in _PRESENCE.items()}
    now = time.time()
    runs = {r["id"]: r for r in (load_run_fn(i) for i in list_runs_fn)}
    for r in runs.values():
        approval.init(r)
    rows = []
    for o in directory():
        p = presence.get(o["id"])
        online = bool(p and p.get("online") and now - p.get("last_seen", 0) < ONLINE_SECS)
        touched = [rid for rid in runs if o["id"] in d["visits"].get(rid, {})]
        assigned = [
            rid
            for rid, r in runs.items()
            if r["approval"]["state"] == "in_progress"
            and r["approval"]["current"] == o["stage_idx"]
            and rid not in touched
        ]
        items = []
        for rid in (touched + assigned)[:6]:
            r = runs[rid]
            st = _status(r, o)
            items.append(
                {
                    "run_id": rid,
                    "name": ", ".join(x["name"] for x in r["docs"] if x.get("category", "dpr") == "dpr")[:80],
                    "created": r["created"],
                    "steps": _step_states(r, o["id"], d["visits"]),
                    "assigned": rid in assigned,
                    **st,
                    "stage_now": (
                        approval.STAGES[r["approval"]["current"]]["name"]
                        if r["approval"]["state"] == "in_progress"
                        else r["approval"]["state"]
                    ),
                }
            )
        rows.append(
            {
                **o,
                "name": (p or {}).get("name", ""),
                "online": online,
                "last_seen": (p or {}).get("last_seen", 0),
                "seen_ago": int(now - p["last_seen"]) if p else None,
                "viewing_run": (p or {}).get("run"),
                "viewing": (p or {}).get("view"),
                "login_at": (p or {}).get("login_at"),
                "runs": items,
            }
        )
    rl = [
        {
            "id": rid,
            "name": ", ".join(x["name"] for x in r["docs"] if x.get("category", "dpr") == "dpr")[:80],
            "created": r["created"],
            "state": r["approval"]["state"],
            "stage": r["approval"]["current"],
            "stage_name": approval.STAGES[r["approval"]["current"]]["name"],
            "total": r["stats"]["total"],
            "accepted": sum(1 for f in r["findings"] if f.get("decision") == "accept"),
            "dismissed": sum(1 for f in r["findings"] if f.get("decision") == "dismiss"),
            "critical": r["stats"]["by_severity"].get("Critical", 0),
            "major": r["stats"]["by_severity"].get("Major", 0),
            "steps": [
                {
                    "id": a["id"],
                    "status": a["status"],
                    "actor": a["actor"],
                    "role": a["role"],
                    "comment": a["comment"],
                    "at": a["at"],
                }
                for a in r["approval"]["stages"]
            ],
            "recs": [
                {
                    "at": l["at"],
                    "stage": l["stage_name"],
                    "actor": l["actor"],
                    "role": l["role"],
                    "action": l["action"],
                    "comment": l["comment"],
                }
                for l in r["approval"]["log"]
            ][-6:],
        }
        for rid, r in runs.items()
    ]
    return {"officers": rows, "runs": rl, "stages": approval.STAGES, "now": now}
