"""Who may open or change which run: owner-scoped analyses, read-only showcase, routed approvals.

@module   server.access
@layer    api
@stability stable

Rules (enforced for every ``/api/runs/<id>/...`` and ``/api/v2/reviews/<id>/...`` route by :func:`gate`, called from
:mod:`server.middleware`, so no individual route can forget them):

* **Showcase / pinned runs** are readable by everyone, signed in or not, and writable by nobody: no decisions, no
  approvals, no deletion, no re-analysis. ``POST /api/runs/<id>/clone`` gives a signed-in visitor an editable copy.
* **Every other run** is readable and writable only by its **owner** (the visitor id in the token, else the role id)
  or by officers who have been **routed** it: the run was forwarded at least once and the officer's level is the run's
  current level or a later one (or the officer's role already acted on it). Level-1 role-mates are never routed
  somebody else's run, and runs seeded into one officer's queue are theirs alone.
* Anonymous callers see showcase runs only (401 for anything else); signed-in callers get 404 for runs that are not
  theirs, so the existence of a run is not revealed.

Run metadata used for these decisions is cached per file modification time, so the gate costs one ``stat`` per
request instead of re-parsing a multi-megabyte run.
"""

from __future__ import annotations

import json
import re
import threading
from dataclasses import dataclass
from typing import Any, Dict, Iterator, List, Optional, Tuple

from flask import jsonify, request

from . import auth, config, officers, roles

RUN_PATH = re.compile(r"^/api/runs/([0-9a-f]{6,16})(?:/(.*))?$")
V2_PATH = re.compile(r"^/api/v2/reviews/([0-9a-f]{6,16})(?:/(.*))?$")
READ_ONLY_MESSAGE = "This review is read only. Sign in as an evaluator to work on your own copy of it."


@dataclass(frozen=True)
class Principal:
    """The authenticated caller.

    Attributes:
        sub: Role id from the token (``piu-manager``).
        name: Display name.
        vid: Visitor id, if the token carries one.
        officer: The role's directory record (``stage_idx``, ``role``...), or None for an unknown role.
    """

    sub: str
    name: str
    vid: Optional[str]
    officer: Optional[Dict[str, Any]]

    @property
    def key(self) -> str:
        """Ownership key: visitor id when present, else the role id."""
        return self.vid or self.sub

    @property
    def stage(self) -> int:
        """0-based approval stage of the caller's role (0 when the role is unknown)."""
        return int((self.officer or {}).get("stage_idx") or 0)


def principal() -> Optional[Principal]:
    """Return the caller as a :class:`Principal`, or None when nobody (valid) is signed in."""
    try:
        oid, name, vid = auth.identity_full()
    except auth.AuthError:
        return None
    if not oid:
        return None
    return Principal(oid, name, vid, officers.get(oid, auth.act_as()))


# ------------------------------------------------------------------ run metadata
_META: Dict[str, Tuple[Tuple[int, int], Dict[str, Any]]] = {}
_LOCK = threading.Lock()


def meta_of(run: Dict[str, Any]) -> Dict[str, Any]:
    """Reduce a run document to the few fields access decisions need."""
    a = run.get("approval") or {}
    log = a.get("log") or []
    wf = run.get("workflow") or {}
    moves = [e for e in run.get("trail") or [] if e.get("what") in ("forward", "put_up", "return_to_level", "recommend")]
    return {
        "schema": run.get("schema") or "engine",
        "archived": bool(run.get("archived")),
        "id": run.get("id", ""),
        "owner": run.get("owner") or "",
        "owner_key": run.get("owner_key") or "",
        "showcase": bool(run.get("showcase") or run.get("pinned")),
        "seeded": bool(run.get("seeded")),
        "seeded_for": run.get("seeded_for") or "",
        "sample_copy": bool(run.get("sample_copy")),
        "demo_level": int(run.get("demo_level") or 0),
        "demo_eval": bool(run.get("demo_eval")),
        "cloned_from": run.get("cloned_from") or "",
        "current": (int(wf["level"]) - 1) if wf.get("level") else int(a.get("current", 0) or 0),
        "forwarded": any(e.get("action") == "approve" for e in log) or bool(wf.get("moved")),
        "actor_roles": {e.get("role") for e in log if e.get("role")} | {(e.get("who") or {}).get("role_title") for e in moves},
    }


def meta(rid: str) -> Optional[Dict[str, Any]]:
    """Return the cached access metadata of run ``rid`` (None when the run does not exist or is unreadable)."""
    path = config.STORE / "runs" / f"{rid}.json"
    try:
        st = path.stat()
    except OSError:
        return None
    sig = (st.st_mtime_ns, st.st_size)
    with _LOCK:
        hit = _META.get(rid)
        if hit and hit[0] == sig:
            return hit[1]
    try:
        m = meta_of(json.loads(path.read_text(encoding="utf-8")))
    except Exception:
        return None
    with _LOCK:
        _META[rid] = (sig, m)
    return m


def remember(rid: str, run: Dict[str, Any]) -> None:
    """Record the access metadata of a run that has just been saved, so the next :func:`meta` call does not parse the file again."""
    path = config.STORE / "runs" / f"{rid}.json"
    try:
        st = path.stat()
        m = meta_of(run)
    except Exception:  # the next meta() call reads the file instead
        return
    with _LOCK:
        _META[rid] = ((st.st_mtime_ns, st.st_size), m)


def is_readonly(m: Dict[str, Any]) -> bool:
    """True for pinned showcase analyses, which nobody may change."""
    return bool(m["showcase"])


def is_owner(m: Dict[str, Any], p: Optional[Principal]) -> bool:
    """True when ``p`` owns the run (legacy runs without an owner key match on the role id)."""
    if not p:
        return False
    if m["owner_key"]:
        return m["owner_key"] == p.key
    return bool(m["owner"]) and m["owner"] == p.sub


def can_access(m: Dict[str, Any], p: Optional[Principal]) -> bool:
    """May ``p`` read this run? (Write access is the same check, plus :func:`is_readonly`.)"""
    if m["showcase"]:
        return True
    if not p:
        return False
    if m["sample_copy"] and m["owner_key"] == p.key:
        ev = bool((p.officer or {}).get("evaluator"))
        if ev != (not m["demo_level"] or m["demo_eval"]):
            return False  # an evaluator sees its own copies (base and per-level view copies), a signed-in role only its demonstration copies
    if is_owner(m, p):
        return True
    if m["sample_copy"]:
        return False  # a sample copy belongs to the one visitor who owns it, however far it has moved
    if m["seeded"] or not m["forwarded"] or not p.officer:
        return False
    if p.officer.get("stage_idx") is None:
        return p.officer.get("id") == "chairman" and m["current"] >= 3  # reserved matters reach the Chairman at L4 only
    s = p.stage
    return s >= 1 and (s >= m["current"] or p.officer["role"] in m["actor_roles"])


def can_access_run(run: Dict[str, Any], p: Optional[Principal]) -> bool:
    """:func:`can_access` for a run document already in memory."""
    return can_access(meta_of(run), p)


def _listed(m: Dict[str, Any], v2: bool, p: Optional[Principal] = None) -> bool:
    """Legacy listings show engine runs only; v2 listings show both kinds. Archived reviews are never listed.

    An evaluator's lists hold one copy of the sample: the one viewed as the role acted as (:func:`view_copy_id`).
    """
    if m["archived"] or not (v2 or m["schema"] != "v2"):
        return False
    if p and m["sample_copy"] and m["owner_key"] == p.key and (p.officer or {}).get("evaluator"):
        return m["id"] == view_copy_id(p.key, (p.officer or {}).get("act_as"))
    return True


def visible_runs(p: Optional[Principal], limit: Optional[int] = None, v2: bool = False) -> Iterator[Tuple[Any, Dict[str, Any]]]:
    """Yield ``(path, run)`` for runs ``p`` may open, newest first (parses only runs that pass the cheap check).

    ``v2=False`` (legacy routes) skips v2 reviews, whose schema the legacy routes do not read.
    """
    files = sorted((config.STORE / "runs").glob("*.json"), key=lambda f: -f.stat().st_mtime)
    n = 0
    for f in files:
        m = meta(f.stem)
        if not m or not can_access(m, p) or not _listed(m, v2, p):
            continue
        try:
            run = json.loads(f.read_text(encoding="utf-8"))
        except Exception:
            continue
        yield f, run
        n += 1
        if limit and n >= limit:
            return


def visible_ids(p: Optional[Principal], limit: int, v2: bool = False) -> List[str]:
    """Ids of the ``limit`` most recent runs ``p`` may open (no parsing of the run bodies)."""
    out: List[str] = []
    for f in sorted((config.STORE / "runs").glob("*.json"), key=lambda f: -f.stat().st_mtime):
        m = meta(f.stem)
        if m and can_access(m, p) and _listed(m, v2, p):
            out.append(f.stem)
            if len(out) >= limit:
                break
    return out


def sample_id(key: Optional[str]) -> Optional[str]:
    """Id of the evaluator's live (not archived) copy of the sample owned by ``key``, or None."""
    if not key:
        return None
    for f in sorted((config.STORE / "runs").glob("*.json"), key=lambda p: -p.stat().st_mtime):
        m = meta(f.stem)
        if m and m["sample_copy"] and not m["demo_level"] and m["owner_key"] == key and not m["archived"] and m["schema"] == "v2":
            return f.stem
    return None


def demo_copy_id(key: Optional[str], level: int, evaluator: bool = False) -> Optional[str]:
    """Id of the visitor's demonstration copy at ``level`` (made when they signed in as a role), or None.

    ``evaluator=True`` looks for the evaluator's own per-level view copy instead (made when acting as a role).
    """
    if not key:
        return None
    for f in sorted((config.STORE / "runs").glob("*.json"), key=lambda p: -p.stat().st_mtime):
        m = meta(f.stem)
        if m and m["demo_level"] == level and m["demo_eval"] == evaluator and m["owner_key"] == key and not m["archived"] and m["schema"] == "v2":
            return f.stem
    return None


def view_copy_id(key: Optional[str], role_id: Optional[str]) -> Optional[str]:
    """Id of the copy an evaluator sees when acting as ``role_id``: the base sample when the file is at that role's level,
    else the evaluator's own demonstration copy at that level, else the base sample (roles outside the four levels)."""
    base = sample_id(key)
    level = (roles.get(role_id or "") or {}).get("level")
    if not base or not level:
        return base
    m = meta(base)
    if m and m["current"] + 1 == level:
        return base
    return demo_copy_id(key, level, evaluator=True) or base


def _deny(status: int, code: str, message: str):
    resp = jsonify({"error": message, "code": code})
    resp.status_code = status
    return resp


def gate() -> Optional[Any]:
    """Data-scope check of the middleware (:mod:`server.middleware`) for ``/api/runs/<id>/...`` and ``/api/v2/reviews/<id>/...``.

    Returns:
        None to let the request through, or a JSON error response: 401 for an anonymous caller on a private run, 404 for a
        run the caller may not open (its existence is not revealed), 403 ``read_only`` for a change to the showcase.
    """
    m_ = RUN_PATH.match(request.path) or V2_PATH.match(request.path)
    if not m_:
        return None
    legacy = request.path.startswith("/api/runs/")
    rid, rest = m_.group(1), (m_.group(2) or "")
    m = meta(rid)
    if m is None:
        return None  # unknown run: the route answers 404 itself
    if legacy and m["schema"] == "v2" and not (request.method == "DELETE" and rest == ""):
        return _deny(404, "v2_review", "This review opens through /api/v2/reviews.")
    p = principal()
    if not can_access(m, p):
        if p is None:
            return _deny(401, "auth_required", "Please sign in to open this analysis.")
        return _deny(404, "not_found", "That item was not found. It may have been removed.")
    if request.method in auth.MUTATING and is_readonly(m) and not (request.method == "POST" and rest == "clone") and legacy:
        return _deny(403, "read_only", READ_ONLY_MESSAGE)
    return None
