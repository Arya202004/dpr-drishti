"""Bearer-token authentication, request gate, JSON error shapes and the server secret.

@module   server.auth
@layer    api
@stability stable

Sign-in is still "role + name" (a demonstration; a production deployment would sit behind the organisation's
single sign-on) but identity is now *proven* on every later request:

* ``POST /api/login`` issues an HMAC-SHA256 signed, expiring (12 h) token ``<payload>.<signature>``.
* Clients send ``Authorization: Bearer <token>``; the officer id and name come from the signed payload, so a client
  can no longer claim another role by setting a header.
* ``X-Officer`` headers are honoured only when ``DRISHTI_ALLOW_HEADER_AUTH=1`` (tests and local development).
* :func:`install` registers a ``before_request`` gate: every ``POST/PATCH/PUT/DELETE`` under ``/api/`` needs a valid
  token except a short public list (login, sample run, page images, presence pings), and applies rate limits.

The server secret comes from ``DRISHTI_SECRET`` or is generated once and persisted at ``store/.secret``. It also keys
the audit-log chain (see :mod:`server.approval`).
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import threading
import time
from typing import Any, Dict, Optional, Tuple

from flask import Flask, jsonify, request

from . import config, ratelimit

_LOCK = threading.Lock()
_SECRET: Optional[bytes] = None

#: Mutating routes that stay open so evaluators can look around before signing in (still rate limited).
PUBLIC_POST = {
    "/api/login",
    "/api/logout",
    "/api/demo",
    "/api/page",
    "/api/heartbeat",
    "/api/visit",
    "/api/notifications/read",
}
MUTATING = ("POST", "PUT", "PATCH", "DELETE")


class AuthError(Exception):
    """Raised for a missing, malformed, tampered or expired token.

    Attributes:
        code: ``auth_required`` | ``token_invalid`` | ``token_expired``.
    """

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


def secret() -> bytes:
    """Return the server secret: ``DRISHTI_SECRET`` if set, else a random value persisted in the store.

    Why persisted: tokens and audit-chain signatures must survive a restart.
    """
    global _SECRET
    if _SECRET is not None:
        return _SECRET
    with _LOCK:
        if _SECRET is not None:
            return _SECRET
        env = os.environ.get("DRISHTI_SECRET", "").strip()
        if env:
            _SECRET = env.encode()
        else:
            path = config.STORE / ".secret"
            try:
                val = path.read_text().strip()
            except OSError:
                val = ""
            if not val:
                val = secrets.token_hex(32)
                tmp = path.with_name(".secret.%d.tmp" % os.getpid())
                tmp.write_text(val)
                try:
                    os.chmod(tmp, 0o600)
                except OSError:
                    pass
                os.replace(tmp, path)
                val = path.read_text().strip()  # a concurrent starter may have won the race
            _SECRET = val.encode()
        return _SECRET


def reset_secret_cache() -> None:
    """Forget the cached secret (tests that change ``DRISHTI_SECRET``)."""
    global _SECRET
    _SECRET = None


def derive_key(purpose: str) -> bytes:
    """Return a purpose-specific key so a token key and an audit key are never the same bytes."""
    return hmac.new(secret(), b"drishti:" + purpose.encode(), hashlib.sha256).digest()


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def header_auth_allowed() -> bool:
    """True when ``DRISHTI_ALLOW_HEADER_AUTH=1`` (read per call so tests can toggle it)."""
    return os.environ.get("DRISHTI_ALLOW_HEADER_AUTH", "") == "1"


def issue_token(officer_id: str, name: str, now: Optional[float] = None, ttl: Optional[int] = None) -> Tuple[str, int]:
    """Create a signed bearer token.

    Args:
        officer_id: Role id (e.g. ``piu-manager``).
        name: Display name of the officer.
        now: Override for the issue time (tests).
        ttl: Lifetime in seconds (default ``config.TOKEN_TTL_SECS``, 12 h).

    Returns:
        ``(token, expires_at_epoch)``.
    """
    iat = int(now if now is not None else time.time())
    exp = iat + (ttl if ttl is not None else config.TOKEN_TTL_SECS)
    payload = _b64(json.dumps({"sub": officer_id, "name": name, "iat": iat, "exp": exp}, separators=(",", ":")).encode())
    sig = _b64(hmac.new(derive_key("token"), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}", exp


def verify_token(token: str, now: Optional[float] = None) -> Dict[str, Any]:
    """Validate a token and return its payload.

    Raises:
        AuthError: ``token_invalid`` for malformed/forged tokens, ``token_expired`` once ``exp`` has passed.
    """
    try:
        payload_b64, sig = token.strip().split(".", 1)
        want = _b64(hmac.new(derive_key("token"), payload_b64.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, want):
            raise ValueError("signature")
        data = json.loads(_unb64(payload_b64))
        sub, exp = str(data["sub"]), int(data["exp"])
    except Exception:
        raise AuthError("token_invalid", "Your session is not valid. Please sign in again.")
    if (now if now is not None else time.time()) >= exp:
        raise AuthError("token_expired", "Your session has expired. Please sign in again.")
    return {"sub": sub, "name": str(data.get("name", "")), "exp": exp, "iat": int(data.get("iat", 0))}


def identity() -> Tuple[Optional[str], str]:
    """Resolve the caller to ``(officer_id | None, name)``.

    Raises:
        AuthError: when an ``Authorization`` header is present but invalid or expired (a bad token never silently
            degrades to anonymous).
    """
    h = request.headers.get("Authorization", "")
    if h.lower().startswith("bearer "):
        d = verify_token(h[7:])
        return d["sub"], d["name"]
    if header_auth_allowed() and request.headers.get("X-Officer"):
        from urllib.parse import unquote

        return request.headers.get("X-Officer", ""), unquote(request.headers.get("X-Officer-Name", "")).strip()
    return None, ""


def client_key() -> str:
    """Rate-limit key: the token's officer when signed in, else the client IP."""
    try:
        oid, _ = identity()
    except AuthError:
        oid = None
    return f"o:{oid}" if oid else f"ip:{request.remote_addr or '?'}"


def _err(status: int, code: str, message: str, **extra: Any):
    body = {"error": message, "code": code, **extra}
    resp = jsonify(body)
    resp.status_code = status
    if status == 429:
        resp.headers["Retry-After"] = str(extra.get("retry_after", 1))
    return resp


def install(app: Flask) -> None:
    """Attach the auth gate, rate limiter, security headers and JSON error handlers to ``app``."""
    from werkzeug.exceptions import HTTPException

    @app.before_request
    def _gate():
        path = request.path
        if not path.startswith("/api/"):
            return None
        # rate limit first so unauthenticated floods are also cheap to reject
        rule = ratelimit.rule_for(request.method, path)
        if rule:
            ok, wait = ratelimit.hit(rule, client_key())
            if not ok:
                return _err(429, "rate_limited", f"Too many requests. Please wait {wait} s and try again.", retry_after=wait)
        if request.method in MUTATING and path not in PUBLIC_POST:
            try:
                oid, _ = identity()
            except AuthError as e:
                return _err(401, e.code, e.message)
            if not oid:
                return _err(401, "auth_required", "Please sign in to do this.")
        return None

    @app.after_request
    def _headers(r):
        r.headers.setdefault("X-Content-Type-Options", "nosniff")
        r.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        r.headers.setdefault("Referrer-Policy", "same-origin")
        return r

    @app.errorhandler(AuthError)
    def _auth(e: AuthError):
        return _err(401, e.code, e.message)

    @app.errorhandler(HTTPException)
    def _http(e: HTTPException):
        if not request.path.startswith("/api/"):
            return e
        codes = {400: "bad_request", 401: "auth_required", 403: "forbidden", 404: "not_found", 405: "method_not_allowed", 413: "too_large", 415: "bad_request"}
        msg = {
            413: f"That upload is larger than the {config.MAX_UPLOAD_MB} MB limit. Split it or upload fewer files at once.",
            404: "Not found.",
            405: "That action is not available here.",
        }.get(e.code or 500, e.description or "Request failed.")
        return _err(e.code or 500, codes.get(e.code or 500, "error"), str(msg))

    @app.errorhandler(Exception)
    def _boom(e: Exception):
        if not request.path.startswith("/api/"):
            raise e
        import traceback

        traceback.print_exc()  # operators see the trace in the log; users never do
        return _err(500, "server_error", "Something went wrong on the server. Your data is safe; please try again.")
