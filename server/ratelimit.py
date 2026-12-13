"""Small in-process sliding-window rate limiter for the expensive API routes.

@module   server.ratelimit
@layer    api
@stability stable

One gunicorn worker is the supported deployment (see docs/OPERATIONS.md), so an in-memory limiter is sufficient and
adds no service to pay for. Limits are per client key (visitor or role plus client IP, else IP alone - see :func:`server.auth.client_key`) and per rule. They are
deliberately generous for people and tight for scripts; ``RATE_LIMIT_SCALE`` rescales them (tests raise it).
"""

from __future__ import annotations

import collections
import re
import threading
import time
from typing import Deque, Dict, List, Optional, Tuple

from . import config

#: (rule name, method, path regex, max hits, window seconds)
RULES: List[Tuple[str, str, "re.Pattern[str]", int, int]] = [
    ("login", "POST", re.compile(r"^/api/login$"), 20, 60),
    ("analysis", "POST", re.compile(r"^/api/(verify|demo|v2/submissions|runs/[0-9a-f]+/(reverify|support|cross-validate|drawing-ocr))$"), 12, 60),
    ("ai", "POST", re.compile(r"^/api/(llm/ping|runs/[0-9a-f]+/findings/[^/]+/explain|runs/[0-9a-f]+/explain-top)$"), 10, 60),
    ("page", "POST", re.compile(r"^/api/page(/view)?$"), 240, 60),
    ("export", "GET", re.compile(r"^/api/runs/[0-9a-f]+/(export\..*|report|extraction\.xlsx)$"), 40, 60),
    ("decide", "PATCH", re.compile(r"^/api/runs/[0-9a-f]+/findings/.*$"), 120, 60),
    ("clone", "POST", re.compile(r"^/api/runs/[0-9a-f]+/clone$"), 6, 60),
    ("seed", "POST", re.compile(r"^/api/approval/seed-sample$"), 6, 60),
]
#: Uncached page-image renders per client and minute (applied by the page route itself: a browser-cached or 304
#: answer costs nothing and is not counted).
RENDER_RULE = ("page_render", 90, 60)
_HITS: Dict[Tuple[str, str], Deque[float]] = collections.defaultdict(collections.deque)
_LOCK = threading.Lock()


def rule_for(method: str, path: str) -> Optional[Tuple[str, int, int]]:
    """Return ``(name, limit, window)`` of the first rule matching the request, or None."""
    for name, m, rx, limit, window in RULES:
        if m == method and rx.match(path):
            return name, max(1, int(limit * config.RATE_LIMIT_SCALE)), window
    return None


def render_rule() -> Tuple[str, int, int]:
    """:data:`RENDER_RULE` with ``RATE_LIMIT_SCALE`` applied."""
    name, limit, window = RENDER_RULE
    return name, max(1, int(limit * config.RATE_LIMIT_SCALE)), window


def hit(rule: Tuple[str, int, int], key: str, now: Optional[float] = None) -> Tuple[bool, int]:
    """Record one request against ``rule`` for ``key``.

    Returns:
        ``(allowed, retry_after_seconds)``; ``retry_after`` is 0 when allowed.
    """
    name, limit, window = rule
    t = now if now is not None else time.time()
    with _LOCK:
        q = _HITS[(name, key)]
        while q and t - q[0] >= window:
            q.popleft()
        if len(q) >= limit:
            return False, max(1, int(window - (t - q[0])) + 1)
        q.append(t)
        return True, 0


def reset() -> None:
    """Clear all counters (tests)."""
    with _LOCK:
        _HITS.clear()


def describe() -> Dict[str, Dict[str, int]]:
    """Return the active limits for ``/api/system/status``."""
    out = {}
    for name, _m, _rx, limit, window in RULES:
        out[name] = {"max": max(1, int(limit * config.RATE_LIMIT_SCALE)), "per_seconds": window}
    name, limit, window = render_rule()
    out[name] = {"max": limit, "per_seconds": window}
    return out
