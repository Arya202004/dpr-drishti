"""Request middleware: one layer that resolves identity, role, permission and data scope for every ``/api`` route.

@module   server.middleware
@layer    api
@stability stable

Order of work for each request (docs/ARCHITECTURE.md, "Request middleware"):

1. **Request id** - ``X-Request-Id`` (a safe client value is kept, else one is minted); ``g.ctx.request_id``.
2. **Rate limit** (:mod:`server.ratelimit`), keyed by visitor and IP.
3. **Identity** - the signed token (or header identity in development) -> :class:`server.access.Principal`.
4. **Role** - the role id the request acts as (an evaluator acts as the role chosen in "Act as").
5. **Route policy** - every route is declared once in :data:`POLICY`. A route that exists but is not declared is refused
   (``route_not_declared``); a path that matches no route is ``not_found``. This is deny-by-default: adding a route
   without a policy makes it unusable, and ``tests/test_middleware.py`` fails.
6. **Permission matrix** - for ``action`` policies the role must hold at least one of the listed actions
   (:func:`server.roles.can`). Level and volume-scope rules stay in :mod:`server.reviews`, which knows the review.
7. **Data scope** - :func:`server.access.gate`: owner, routed officer or read-only showcase reader.

After the handler: the response gets ``X-Request-Id``; error bodies get ``request_id`` (one error shape for the whole
API); every mutation and every denial is appended to the access log (:mod:`server.audit`). Handlers hold no
authorisation logic of their own beyond what depends on the review's state.
"""

from __future__ import annotations

import json
import re
import uuid
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

from flask import Flask, current_app, g, has_request_context, jsonify, request
from flask import Response
from werkzeug.exceptions import HTTPException

from . import access, audit, auth, ratelimit, roles

PUBLIC, SIGNED_IN, ACTION, EVALUATOR, ADMIN = "public", "signed_in", "action", "evaluator", "admin"
_REQUEST_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
_RECEIPT = ("record_receipt",)
_DECIDERS = ("decide", "refer", "propose")
_MOVES = ("put_up", "forward", "return_to_level", "return_for_compliance", "recommend", "record_outcome", "reserved_decision")


@dataclass(frozen=True)
class Policy:
    """How one route is guarded: ``kind`` and, for ``action`` policies, the actions of which the role needs one."""

    kind: str
    actions: Tuple[str, ...] = ()


@dataclass(frozen=True)
class Context:
    """What the middleware resolved for the request (``g.ctx``).

    Attributes:
        request_id: The id sent back in ``X-Request-Id``.
        principal: The caller, or None when nobody valid is signed in.
        role_id: Role the request acts as ("act as" for an evaluator), or "" when nobody is signed in.
        policy: The route's policy, or None for non-API paths.
        rule: The Flask rule string (never the concrete path).
        review_id: The review id named by the route, if any.
    """

    request_id: str
    principal: Optional[access.Principal]
    role_id: str
    policy: Optional[Policy]
    rule: str
    review_id: str


def context() -> Optional[Context]:
    """The current request's :class:`Context` (None outside a request or before the middleware ran)."""
    return g.get("ctx") if has_request_context() else None


def request_id() -> str:
    """The current request id ("" outside a request)."""
    c = context()
    return c.request_id if c else ""


def _declare(rows) -> Dict[Tuple[str, str], Policy]:
    out: Dict[Tuple[str, str], Policy] = {}
    for methods, rule, kind, *actions in rows:
        for m in methods.split():
            out[(m, rule)] = Policy(kind, tuple(actions[0]) if actions else ())
    return out


#: Route policies, ``(methods, flask rule, kind[, actions])``. Only the sign-in routes (health, login, logout, the role
#: directory and role catalogue the sign-in diagram draws) and the Help documentation (owner decision: static text ids,
#: no review data) are ``public``; every other route, showcase and page images included, needs a signed-in role (``tests/test_middleware.py`` generates that check from the app's url map).
POLICY: Dict[Tuple[str, str], Policy] = _declare(
    [
        # system, directory, presence
        ("GET", "/api/health", PUBLIC),
        ("GET", "/api/system/status", SIGNED_IN),
        ("GET", "/api/cv/status", SIGNED_IN),
        ("POST", "/api/llm/ping", SIGNED_IN),
        ("GET", "/api/officers", PUBLIC),
        ("POST", "/api/login", PUBLIC),
        ("POST", "/api/v2/enter", PUBLIC),
        ("POST", "/api/logout", PUBLIC),
        ("POST", "/api/heartbeat", SIGNED_IN),
        ("POST", "/api/visit", SIGNED_IN),
        ("GET", "/api/me", SIGNED_IN),
        ("GET", "/api/notifications", SIGNED_IN),
        ("POST", "/api/notifications/read", SIGNED_IN),
        ("GET", "/api/dashboard", SIGNED_IN),
        ("GET", "/api/approval/config", SIGNED_IN),
        ("GET", "/api/approval/queue", SIGNED_IN),
        ("GET", "/api/history", SIGNED_IN),
        ("GET", "/api/jobs/<jid>", SIGNED_IN),
        # rule packs and profiles: Administrator
        ("GET", "/api/profiles", SIGNED_IN),
        ("GET", "/api/profiles/<pid>", SIGNED_IN),
        ("PATCH", "/api/profiles/<pid>", ACTION, ("administer",)),
        ("GET", "/api/library", SIGNED_IN),
        ("GET", "/api/library/template.xlsx", SIGNED_IN),
        ("POST", "/api/library", ACTION, ("administer",)),
        ("PATCH DELETE", "/api/library/<pid>", ACTION, ("administer",)),
        # page images (public: showcase readers; the page route itself rate limits renders)
        ("POST", "/api/page", SIGNED_IN),
        ("POST", "/api/page/view", SIGNED_IN),
        # legacy analyses
        ("POST", "/api/verify", ACTION, _RECEIPT),
        ("POST", "/api/demo", ACTION, _RECEIPT),
        ("GET", "/api/runs", SIGNED_IN),
        ("GET DELETE", "/api/runs/<rid>", SIGNED_IN),
        ("POST", "/api/runs/<rid>/clone", SIGNED_IN),
        ("POST", "/api/runs/<rid>/cross-validate", ACTION, _RECEIPT),
        ("POST", "/api/runs/<rid>/explain-top", ACTION, _DECIDERS),
        ("POST", "/api/runs/<rid>/findings/<fid>/explain", ACTION, _DECIDERS),
        ("PATCH", "/api/runs/<rid>/findings/<fid>", ACTION, ("decide", "refer")),
        ("POST", "/api/runs/<rid>/findings/bulk", ACTION, ("decide", "refer")),
        ("POST", "/api/runs/<rid>/support", ACTION, _RECEIPT),
        ("DELETE", "/api/runs/<rid>/support/<docid>", ACTION, _RECEIPT),
        ("GET", "/api/runs/<rid>/alignment", SIGNED_IN),
        ("GET", "/api/runs/<rid>/drawing-pins", SIGNED_IN),
        ("GET", "/api/runs/<rid>/export.<fmt>", SIGNED_IN),
        ("GET", "/api/runs/<rid>/extraction", SIGNED_IN),
        ("GET", "/api/runs/<rid>/extraction.xlsx", SIGNED_IN),
        ("GET", "/api/runs/<rid>/observations.kmz", SIGNED_IN),
        ("GET", "/api/runs/<rid>/quality", SIGNED_IN),
        ("GET", "/api/runs/<rid>/report", SIGNED_IN),
        ("GET", "/api/runs/<rid>/structures", SIGNED_IN),
        ("GET", "/api/runs/<rid>/timeline", SIGNED_IN),
        ("GET", "/api/runs/<rid>/approval", SIGNED_IN),
        ("POST", "/api/runs/<rid>/approval", ACTION, _MOVES),
        ("GET", "/api/runs/<rid>/approval/brief", SIGNED_IN),
        ("GET", "/api/runs/<rid>/approval/timeline", SIGNED_IN),
        ("POST", "/api/runs/<rid>/approval/forward", ACTION, ("put_up", "forward")),
        ("POST", "/api/runs/<rid>/approval/return", ACTION, ("return_to_level", "return_for_compliance")),
        ("POST", "/api/runs/<rid>/approval/conclude", ACTION, ("recommend", "record_outcome")),
        # v2 reviews
        ("GET", "/api/v2/roles", PUBLIC),
        ("GET", "/api/v2/me", SIGNED_IN),
        ("POST", "/api/v2/act-as", EVALUATOR),
        ("POST", "/api/v2/sample", EVALUATOR),
        ("POST", "/api/v2/sample/reset", EVALUATOR),
        ("GET", "/api/v2/reviews", SIGNED_IN),
        ("GET", "/api/v2/reviews/<rid>", SIGNED_IN),
        ("GET", "/api/v2/reviews/<rid>/observations", SIGNED_IN),
        ("GET", "/api/v2/reviews/<rid>/observations/<oid>", SIGNED_IN),
        ("POST", "/api/v2/reviews/<rid>/observations", ACTION, ("raise_observation",)),
        ("POST", "/api/v2/reviews/<rid>/observations/<oid>/decision", ACTION, ("decide", "refer")),
        ("POST", "/api/v2/reviews/<rid>/observations/<oid>/proposal", ACTION, ("propose",)),
        ("POST", "/api/v2/reviews/<rid>/observations/<oid>/grade", ACTION, ("regrade",)),
        ("POST", "/api/v2/reviews/<rid>/observations/<oid>/countersign", ACTION, ("countersign",)),
        ("POST", "/api/v2/reviews/<rid>/observations/<oid>/remarks", ACTION, ("remark",)),
        ("POST", "/api/v2/reviews/<rid>/remarks", ACTION, ("remark",)),
        ("POST", "/api/v2/reviews/<rid>/bulk", ACTION, ("decide", "refer")),
        ("GET", "/api/v2/reviews/<rid>/decision", SIGNED_IN),
        ("PUT", "/api/v2/reviews/<rid>/draft-note", ACTION, _MOVES),
        ("POST", "/api/v2/reviews/<rid>/movements", ACTION, _MOVES),
        ("POST", "/api/v2/reviews/<rid>/pull-back", ACTION, _MOVES),
        ("POST", "/api/v2/reviews/<rid>/certificates", ACTION, ("record_certificate",)),
        ("POST", "/api/v2/reviews/<rid>/compliance", ACTION, ("record_receipt",)),
        ("GET", "/api/v2/reviews/<rid>/history", SIGNED_IN),
        ("GET", "/api/v2/reviews/<rid>/corridor", SIGNED_IN),
        ("GET", "/api/v2/reviews/<rid>/refs/<ref_id>", SIGNED_IN),
        ("GET", "/api/v2/reviews/<rid>/pages/<doc_id>/<int:page>", SIGNED_IN),
        # v2 desks, submissions, print and export, evaluator route, standards, help, administration
        ("GET", "/api/v2/me/desk", SIGNED_IN),
        ("GET", "/api/v2/submissions/options", ACTION, ("record_receipt",)),
        ("GET", "/api/v2/submissions/window", ACTION, ("record_receipt",)),
        ("POST", "/api/v2/submissions", ACTION, ("record_receipt",)),
        ("GET", "/api/v2/submissions/<sid>/progress", ACTION, ("record_receipt",)),
        ("GET", "/api/v2/reviews/<rid>/print/<artefact>", ACTION, ("export",)),
        ("GET", "/api/v2/reviews/<rid>/export/<name>", ACTION, ("export",)),
        ("GET", "/api/v2/evaluator/route", EVALUATOR),
        ("GET", "/api/v2/standards", SIGNED_IN),
        ("GET", "/api/v2/standards/<sid>", SIGNED_IN),
        ("GET", "/api/v2/evaluator/summary", PUBLIC),  # the public showcase summary: a precomputed file, no store, session or query (server/public.py)
        ("GET", "/api/v2/help", PUBLIC),  # static documentation (topic ids, grade definitions, version): no review data
        ("GET", "/api/v2/help/<topic>", PUBLIC),
        ("GET", "/api/v2/admin/roles", ADMIN),
        ("GET", "/api/v2/admin/status", ADMIN),
        ("GET", "/api/v2/admin/trail/export", ADMIN),
    ]
)

#: Rules of the single-page UI (non-API); the middleware ignores them.
_UI_RULES = {"/", "/<path:path>"}
#: Public, GET-only pages outside ``/api`` (:mod:`server.public`): the plain-text guide, crawler files, documentation and
#: the ``/evaluate`` entry. They read the public showcase only; ``tests/test_front_door.py`` fails when a non-API route is
#: added here or elsewhere without being listed.
PUBLIC_PAGES = {"/guide", "/evaluate-text", "/llms.txt", "/robots.txt", "/sitemap.xml", "/docs", "/docs/<name>", "/evaluate", "/evaluate/<path:screen>"}


def declared(method: str, rule: str) -> bool:
    """True when ``(method, rule)`` has a policy (HEAD is declared with GET)."""
    return ((method if method != "HEAD" else "GET"), rule) in POLICY


def _deny(status: int, code: str, message: str, **extra: Any) -> Response:
    resp = jsonify({"error": message, "code": code, **extra})
    resp.status_code = status
    return resp


def _mint(raw: str) -> str:
    return raw if _REQUEST_ID.match(raw or "") else uuid.uuid4().hex[:16]


def _role_of(p: Optional[access.Principal]) -> str:
    """Role id the request acts as: the "act as" role of an evaluator, else the signed-in role."""
    if not p:
        return ""
    o = p.officer or {}
    return str(o.get("act_as") or o.get("id") or "") if o.get("evaluator") else p.sub


def _refuse_for_policy(pol: Policy, p: Optional[access.Principal], role_id: str) -> Optional[Response]:
    """Authentication and permission-matrix checks of one policy; a response when the request must be refused."""
    if pol.kind == PUBLIC:
        return None
    if not p or not roles.get(role_id):
        return _deny(401, "auth_required", "Please sign in to do this.")
    if pol.kind == EVALUATOR and p.sub != "evaluator":
        return _deny(403, "forbidden", "This is available in evaluator mode only.")
    if pol.kind == ADMIN and not roles.can(role_id, "administer"):
        return _deny(403, "forbidden", "Administration is open to the Administrator only.")
    if pol.kind == ACTION and not any(roles.can(role_id, a) for a in pol.actions):
        try:
            roles.check(role_id, pol.actions[0])
        except roles.PermissionDenied as e:
            return _deny(403, e.code, e.message)
        return _deny(403, "forbidden", "Your role cannot do this in DPR Drishti.")
    return None


def _get_route_exists(path: str) -> bool:
    """True when ``path`` is a real (non-UI) route that only answers GET: the caller used another method (405, not 404)."""
    try:
        matched, _ = current_app.url_map.bind("localhost").match(path, method="GET", return_rule=True)
    except HTTPException:
        return False
    return matched.rule not in _UI_RULES


def gate() -> Optional[Response]:
    """The ``before_request`` hook: see the module docstring for the order of work."""
    rid = _mint(request.headers.get("X-Request-Id", ""))
    path = request.path
    rule = request.url_rule.rule if request.url_rule else ""
    g.ctx = Context(rid, None, "", None, rule, "")
    if not path.startswith("/api/") or request.method == "OPTIONS":
        return None
    if not rule and _get_route_exists(path):
        return _deny(405, "method_not_allowed", "This method is not allowed here.")
    if not rule or rule in _UI_RULES:
        return _deny(404, "not_found", "Not found.")
    pol = POLICY.get(("GET" if request.method == "HEAD" else request.method, rule))
    if pol is None:
        return _deny(403, "route_not_declared", "This route is not available.")
    limited = ratelimit.rule_for(request.method, path)
    if limited:
        ok, wait = ratelimit.hit(limited, auth.client_key())
        if not ok:
            resp = _deny(429, "rate_limited", f"Too many requests. Please wait {wait} s and try again.", retry_after=wait)
            resp.headers["Retry-After"] = str(wait)
            return resp
    principal = access.principal()
    if principal is None and request.headers.get("Authorization") and pol.kind != PUBLIC:
        try:
            auth.identity()
        except auth.AuthError as e:
            return _deny(401, e.code, e.message)
    role_id = _role_of(principal)
    review_id = str((request.view_args or {}).get("rid", ""))
    g.ctx = Context(rid, principal, role_id, pol, rule, review_id)
    refusal = _refuse_for_policy(pol, principal, role_id)
    if refusal is not None:
        return refusal
    return access.gate()


def finish(resp: Response) -> Response:
    """The ``after_request`` hook: request id, one error shape, and the access log for mutations and denials."""
    c = context()
    if c is None or not request.path.startswith("/api/"):
        return resp
    resp.headers["X-Request-Id"] = c.request_id
    code = ""
    if resp.status_code >= 400 and resp.mimetype == "application/json" and not resp.headers.get("Content-Encoding"):
        try:
            body = json.loads(resp.get_data())
        except ValueError:
            body = None
        if isinstance(body, dict):
            code = str(body.get("code", ""))
            body.setdefault("request_id", c.request_id)
            resp.set_data(json.dumps(body))
    if request.method in auth.MUTATING or resp.status_code in (401, 403):
        p = c.principal
        audit.record(
            request_id=c.request_id,
            method=request.method,
            route=c.rule,
            status=resp.status_code,
            role_id=c.role_id,
            subject=p.name if p else "",
            review_id=c.review_id,
            reason_code=code,
        )
    return resp


def install(app: Flask) -> None:
    """Attach the request gate and the response finisher to ``app`` (call after :func:`server.auth.install`)."""
    app.before_request(gate)
    app.after_request(finish)
