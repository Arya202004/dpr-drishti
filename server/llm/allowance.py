"""Per-visitor daily AI allowance and a global reserve, so no one can burn the whole Gemini quota.

@module   server.llm.allowance
@layer    llm
@stability stable

Tokens are free and anyone can sign in, so the server-wide daily cap alone is not protection: one visitor (or a
script) could spend it all and every other evaluator would see "AI paused". Three layers keep that from happening:

* a **per-visitor** daily allowance (``AI_CALLS_PER_TOKEN_DAY``, default 25 calls, keyed by visitor id or role id);
* a **per-IP** daily allowance (``AI_CALLS_PER_IP_DAY``, default 4x the visitor allowance) against token farming;
* a **global reserve** (``AI_RESERVE_CALLS``, default 40): visitors are refused once only the reserve is left, so
  operators and saved-analysis rebuilds can still run after a busy day.

When a visitor is refused, nothing breaks: the rule-based review and every saved analysis keep working and the UI
shows a plain message. Counters are persisted in ``store/ai_visitors.json`` and roll over with the quota day.
"""

from __future__ import annotations

import json
import os
import threading
import time
import uuid
from typing import Any, Dict, Optional

from .. import config
from . import budget as _budget

_LOCK = threading.Lock()
_state: Optional[Dict[str, Any]] = None
#: Calls promised to jobs that have started but not yet been charged: token -> (key, ip, calls, expires). A hold lapses
#: after ``HOLD_SECS`` so a job that never settles cannot lock the allowance for the day.
_HOLDS: Dict[str, Any] = {}
HOLD_SECS = 1800


def _path() -> str:
    return str(config.STORE / "ai_visitors.json")


def _today() -> str:
    return _budget._now_local().strftime("%Y-%m-%d")


def _load() -> Dict[str, Any]:
    """Load (or roll over) the counters; callers hold ``_LOCK``."""
    global _state
    today = _today()
    if _state is None or _state.get("day") != today or _state.get("path") != _path():
        try:
            d = json.loads(open(_path(), encoding="utf-8").read())
        except Exception:
            d = {}
        if d.get("day") != today:
            d = {"day": today, "keys": {}, "ips": {}}
        d["path"] = _path()
        _state = d
    return _state


def _save(d: Dict[str, Any]) -> None:
    try:
        tmp = f"{_path()}.{os.getpid()}.{threading.get_ident()}.tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({k: v for k, v in d.items() if k != "path"}, f)
        os.replace(tmp, _path())
    except OSError:
        pass


def reset() -> None:
    """Forget cached and stored counters (tests)."""
    global _state
    with _LOCK:
        _state = None
        _HOLDS.clear()
        try:
            os.remove(_path())
        except OSError:
            pass


def reserve_blocked() -> bool:
    """True when the server-wide cap is down to the operator reserve (visitors are refused, operators are not)."""
    b = _budget.get_budget()
    return b.used_today() >= max(0, b.daily_cap - config.AI_RESERVE_CALLS)


def _held(key: Optional[str], ip: Optional[str]) -> Any:
    """Calls held by running jobs for ``key`` and for ``ip`` (caller holds the lock); expired holds are dropped."""
    now = time.time()
    for t in [t for t, h in _HOLDS.items() if h[3] < now]:
        del _HOLDS[t]
    return (sum(h[2] for h in _HOLDS.values() if key and h[0] == key), sum(h[2] for h in _HOLDS.values() if ip and h[1] == ip))


def hold(key: Optional[str], ip: Optional[str], calls: int) -> str:
    """Reserve ``calls`` of the visitor's allowance for a job that is starting (so parallel jobs cannot overspend it).

    Returns the hold token to pass to :func:`release` ("" when ``calls`` is 0).
    """
    if calls <= 0:
        return ""
    token = uuid.uuid4().hex
    with _LOCK:
        _held(key, ip)
        _HOLDS[token] = (key, ip, calls, time.time() + HOLD_SECS)
    return token


def release(token: str) -> None:
    """Give a hold back (the calls really made are charged with :func:`spend`)."""
    with _LOCK:
        _HOLDS.pop(token, None)


def status(key: Optional[str], ip: Optional[str]) -> Dict[str, Any]:
    """Describe the caller's AI allowance.

    Returns:
        ``{allowance, used, remaining, state}`` where ``state`` is ``ok``, ``allowance_used`` (this visitor spent
        the day's allowance), ``reserve`` (visitors paused to protect the reserve) or ``off`` (no key configured).
    """
    with _LOCK:
        d = _load()
        used = int(d["keys"].get(key or "", 0)) if key else 0
        ip_used = int(d["ips"].get(ip or "", 0)) if ip else 0
        held_key, held_ip = _held(key, ip)
    left = max(0, config.AI_CALLS_PER_TOKEN_DAY - used - held_key)
    ip_left = max(0, config.AI_CALLS_PER_IP_DAY - ip_used - held_ip)
    remaining = min(left, ip_left)
    state = "ok"
    if not (config.GEMINI_KEY or config.MOCK_LLM):
        state = "off"
    elif reserve_blocked():
        state = "reserve"
    elif remaining <= 0:
        state = "allowance_used"
    return {"allowance": config.AI_CALLS_PER_TOKEN_DAY, "used": used, "remaining": remaining, "state": state}


def remaining(key: Optional[str], ip: Optional[str]) -> int:
    """Calls this visitor may still spend today (0 when paused for any reason)."""
    s = status(key, ip)
    return s["remaining"] if s["state"] == "ok" else 0


def spend(key: Optional[str], ip: Optional[str], calls: int) -> None:
    """Add ``calls`` live Gemini calls to the visitor's and the IP's counters (cached answers are free)."""
    if calls <= 0:
        return
    with _LOCK:
        d = _load()
        if key:
            d["keys"][key] = int(d["keys"].get(key, 0)) + calls
        if ip:
            d["ips"][ip] = int(d["ips"].get(ip, 0)) + calls
        _save(d)
