"""Administration data (B13): system status, record check across all reviews, read-only role list.

@module   server.admin
@layer    domain
@stability stable

The record check of one review is cached by its file signature, so the Administrator's page re-checks only reviews that
changed since the last visit.
"""

from __future__ import annotations

import json
import threading
from typing import Any, Dict, List, Tuple

from . import config, jobs, retention, roles, trail
from .llm import budget

_CHECKED: Dict[Tuple[str, int, int], Dict[str, Any]] = {}
_LOCK = threading.Lock()


def role_list() -> Dict[str, Any]:
    """Read-only roles and permission matrix (ADM-03, ADM-06)."""
    return {"roles": [roles.public_role(r) for r in roles.ROLES], "matrix": roles.matrix(), "read_only": True}


def _check(path) -> Dict[str, Any]:
    st = path.stat()
    key = (path.stem, st.st_mtime_ns, st.st_size)
    with _LOCK:
        hit = _CHECKED.get(key)
    if hit is not None:
        return hit
    try:
        run = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"ok": False, "broken_at": 0}
    v = trail.verify(run) if run.get("trail") else {"ok": True}
    res = {"ok": bool(v["ok"]), "broken_at": v.get("broken_at", 0)}
    with _LOCK:
        for k in [k for k in _CHECKED if k[0] == path.stem]:
            del _CHECKED[k]
        _CHECKED[key] = res
    return res


def record_check() -> Dict[str, Any]:
    """Record check across every stored review (ADM-08): ``{reviews, checked_at, altered[{review_id, broken_at}]}``."""
    altered: List[Dict[str, Any]] = []
    files = sorted((config.STORE / "runs").glob("*.json"))
    for f in files:
        r = _check(f)
        if not r["ok"]:
            altered.append({"review_id": f.stem, "broken_at": r["broken_at"]})
    now = trail.iso_utc(trail.now_utc())
    return {"reviews": len(files), "checked_at_utc": now, "checked_at": trail.fmt_ist(now), "altered": altered}


def status() -> Dict[str, Any]:
    """ADM-07 and ADM-08: language model state, queue, reviews kept, record check."""
    return {
        "ai": budget.get_budget().status(),
        "jobs": jobs.counts(),
        "reviews_kept": config.KEEP_RUNS,
        "store": retention.usage(),
        "record_check": record_check(),
    }


def export_trail(scope: str, fmt: str) -> bytes:
    """The access log (``scope="access"``) or every review's record (``scope="reviews"``) as ``jsonl`` or ``csv`` bytes."""
    from . import audit

    if scope == "access":
        return audit.export(fmt)
    rows = []
    for f in sorted((config.STORE / "runs").glob("*.json")):
        try:
            run = json.loads(f.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for ev in run.get("trail") or []:
            rows.append({"review_id": f.stem, "seq": ev["seq"], "at_utc": ev["at_utc"], "role_id": (ev.get("who") or {}).get("role_id", ""),
                         "what": ev["what"], "object_id": (ev.get("on") or {}).get("object_id", ""), "sentence": trail.sentence(ev), "hash": ev["hash"]})
    if fmt == "jsonl":
        return "".join(json.dumps(r, separators=(",", ":")) + "\n" for r in rows).encode("utf-8")
    import csv
    import io

    out = io.StringIO()
    w = csv.writer(out)
    cols = ["review_id", "seq", "at_utc", "role_id", "what", "object_id", "sentence", "hash"]
    w.writerow(cols)
    for r in rows:
        w.writerow([("'" + str(r[c]) if str(r[c])[:1] in ("=", "+", "-", "@") else r[c]) for c in cols])
    return ("﻿" + out.getvalue()).encode("utf-8")
