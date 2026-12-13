"""Access log: one signed line for every mutation and every denial, readable by the Administrator.

@module   server.audit
@layer    domain
@stability stable

The review record (:mod:`server.trail`) holds what officers did *to a review*. It cannot hold facts that belong to no
review: a sign-in attempt refused, a route that does not exist for a role, an upload that failed, an export of the
whole trail. :func:`record` appends those to ``store/audit/access.jsonl``. Every line carries the request id that is
also sent to the caller (``X-Request-Id``) and stored in the ``extra`` of the review event the request produced, so
the two records can be joined.

Lines are chained like the review record: ``hash = HMAC(prev_hash + line)`` with a key derived from the server secret
(:func:`server.auth.derive_key`). :func:`verify` recomputes the chain; an edited or removed line is reported with its
sequence number. No personal data beyond the role id and the display name is stored.
"""

from __future__ import annotations

import csv
import hashlib
import hmac
import io
import json
import threading
from typing import Any, Dict, Iterator, List, Optional

from . import auth, config, trail

_LOCK = threading.Lock()
_HEAD: Dict[str, Any] = {"seq": 0, "hash": "", "loaded": False}
FIELDS = ("seq", "at_utc", "request_id", "method", "route", "status", "outcome", "role_id", "subject", "review_id", "reason_code")


def _path():
    d = config.STORE / "audit"
    d.mkdir(parents=True, exist_ok=True)
    return d / "access.jsonl"


def _sign(prev: str, body: Dict[str, Any]) -> str:
    """Keyed HMAC of one line, chained to the previous hash."""
    msg = prev + json.dumps(body, sort_keys=True, separators=(",", ":"))
    return hmac.new(auth.derive_key("audit-access"), msg.encode(), hashlib.sha256).hexdigest()


def _load_head() -> None:
    """Read the last line once so the chain continues after a restart (caller holds the lock)."""
    if _HEAD["loaded"]:
        return
    last: Optional[Dict[str, Any]] = None
    try:
        with open(_path(), "rb") as fh:
            for raw in fh:
                if raw.strip():
                    last = json.loads(raw)
    except (OSError, ValueError):
        last = None
    _HEAD.update({"seq": int((last or {}).get("seq", 0)), "hash": (last or {}).get("hash", ""), "loaded": True})


def reset_head() -> None:
    """Forget the cached chain head (tests that point the store elsewhere)."""
    with _LOCK:
        _HEAD.update({"seq": 0, "hash": "", "loaded": False})


def record(
    *,
    request_id: str,
    method: str,
    route: str,
    status: int,
    role_id: str = "",
    subject: str = "",
    review_id: str = "",
    reason_code: str = "",
) -> Dict[str, Any]:
    """Append one line to the access log and return it.

    Args:
        request_id: The request id sent to the caller.
        method: HTTP method.
        route: The Flask rule (``/api/v2/reviews/<rid>/decision``), never the concrete path, so ids are not logged.
        status: Response status.
        role_id: Role the request acted as (empty when nobody was signed in).
        subject: Display name from the token (empty when nobody was signed in).
        review_id: Review the request concerned, when its route names one.
        reason_code: Error code of a denial or failure.

    Returns:
        The stored line, including ``seq`` and ``hash``.
    """
    outcome = "ok" if status < 400 else ("denied" if status in (401, 403) else "failed")
    with _LOCK:
        _load_head()
        line: Dict[str, Any] = {
            "seq": _HEAD["seq"] + 1,
            "at_utc": trail.iso_utc(trail.now_utc()),
            "request_id": request_id,
            "method": method,
            "route": route,
            "status": status,
            "outcome": outcome,
            "role_id": role_id,
            "subject": subject[:80],
            "review_id": review_id,
            "reason_code": reason_code,
            "prev": _HEAD["hash"],
        }
        line["hash"] = _sign(line["prev"], {k: v for k, v in line.items() if k != "hash"})
        with open(_path(), "a", encoding="utf-8") as fh:
            fh.write(json.dumps(line, separators=(",", ":")) + "\n")
        _HEAD.update({"seq": line["seq"], "hash": line["hash"]})
    return line


def lines() -> Iterator[Dict[str, Any]]:
    """Yield every stored line, oldest first (an unreadable line ends the iteration)."""
    try:
        with open(_path(), encoding="utf-8") as fh:
            for raw in fh:
                if raw.strip():
                    yield json.loads(raw)
    except (OSError, ValueError):
        return


def verify() -> Dict[str, Any]:
    """Recompute the chain. Returns ``{ok, lines}`` and, on failure, ``broken_at`` (sequence number) and ``reason``."""
    prev, n = "", 0
    for line in lines():
        n += 1
        body = {k: v for k, v in line.items() if k != "hash"}
        if line.get("prev") != prev or not hmac.compare_digest(str(line.get("hash", "")), _sign(prev, body)):
            return {"ok": False, "lines": n, "broken_at": line.get("seq", n), "reason": "the line does not match its stored fingerprint"}
        prev = line["hash"]
    return {"ok": True, "lines": n}


def export(fmt: str) -> bytes:
    """The whole log as ``jsonl`` or ``csv`` bytes (UTF-8; CSV cells that start with a formula character are quoted safe)."""
    if fmt == "jsonl":
        return "".join(json.dumps(x, separators=(",", ":")) + "\n" for x in lines()).encode("utf-8")
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(FIELDS)
    for x in lines():
        w.writerow([_safe(x.get(k, "")) for k in FIELDS])
    return ("﻿" + out.getvalue()).encode("utf-8")


def _safe(v: Any) -> Any:
    """Neutralise spreadsheet formula injection in an exported cell."""
    s = str(v)
    return "'" + s if s[:1] in ("=", "+", "-", "@") else v


def tail(n: int = 50) -> List[Dict[str, Any]]:
    """The last ``n`` lines, newest first."""
    return list(lines())[-n:][::-1]
