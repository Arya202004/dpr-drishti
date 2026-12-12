"""Gemini quota guard: daily cap, token bucket, back-off, circuit breaker and a response cache.

@module   server.llm.budget
@layer    llm
@stability stable

Gemini is an *enhancer*: the review works without it. This module makes sure that a free-tier key is never
hammered and that failures degrade quietly:

* a **persistent daily counter** (``store/usage.json``) with a cap from ``GEMINI_DAILY_CALLS``;
* a **token bucket** limiting calls per minute (``GEMINI_RPM``);
* **exponential back-off** helper for 429 / quota responses;
* a **circuit breaker** that opens after repeated failures and closes again after a cool-down;
* a **content-hash response cache** so identical prompts never spend quota twice.

Inputs: call outcomes reported by :mod:`server.llm.gemini`. Outputs: ``allow()`` decisions and the
``status()``
dictionary exposed by ``GET /api/system/status``.
"""

from __future__ import annotations

import datetime as _dt
import json
import os
import pathlib
import threading
import time
from typing import Any, Dict, Optional, Tuple

from .. import config

try:  # Gemini's free-tier quota resets at midnight Pacific time
    from zoneinfo import ZoneInfo

    _TZ: Any = ZoneInfo("America/Los_Angeles")
except Exception:  # tzdata missing (some Windows installs): fixed UTC-8 is close enough for a counter
    _TZ = _dt.timezone(_dt.timedelta(hours=-8))


TYPICAL_CALLS_PER_ANALYSIS = 6  # documented in docs/OPERATIONS.md (quota maths)


def _now_local() -> _dt.datetime:
    """Return the current time in the quota-reset time zone."""
    return _dt.datetime.now(_TZ)


class Budget:
    """Process-wide quota, rate-limit and circuit-breaker state for Gemini calls.

    Args:
        path: JSON file holding the persistent daily counter.
        daily_cap: Maximum calls per quota day.
        rpm: Calls per minute allowed by the token bucket.
        fail_threshold: Consecutive failures that open the circuit.
        cooldown: Seconds the circuit stays open before a trial call is allowed.
    """

    def __init__(
        self,
        path: Optional[os.PathLike] = None,
        daily_cap: Optional[int] = None,
        rpm: Optional[int] = None,
        fail_threshold: int = 4,
        cooldown: float = 120.0,
    ) -> None:
        self.path = path or (config.STORE / "usage.json")
        self.daily_cap = int(daily_cap if daily_cap is not None else config.GEMINI_DAILY_CALLS)
        self.rpm = max(1, int(rpm if rpm is not None else config.GEMINI_RPM))
        self.fail_threshold = fail_threshold
        self.cooldown = cooldown
        self._lock = threading.RLock()
        self._tokens = float(self.rpm)
        self._stamp = time.monotonic()
        self._fails = 0
        self._open_until = 0.0
        self._last_error = ""

    # ------------------------------------------------------------------ persistent counter
    def _load(self) -> Dict[str, Any]:
        """Load the counter, rolling it over when the quota day has changed."""
        today = _now_local().strftime("%Y-%m-%d")
        try:
            d = json.loads(open(self.path, encoding="utf-8").read())
        except Exception:
            d = {}
        if d.get("day") != today:
            d = {"day": today, "used": 0, "exhausted": False}
        return d

    def _save(self, d: Dict[str, Any]) -> None:
        """Persist the counter atomically (best effort: quota accounting must never break a request)."""
        try:
            tmp = f"{self.path}.{threading.get_ident()}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump(d, f)
            os.replace(tmp, self.path)
        except OSError:
            pass

    def used_today(self) -> int:
        """Return the number of Gemini calls made on the current quota day."""
        with self._lock:
            return int(self._load()["used"])

    # ------------------------------------------------------------------ decisions
    def circuit_open(self) -> bool:
        """Return True while the circuit breaker is open (calls are being skipped)."""
        return time.time() < self._open_until

    def allow(self) -> Tuple[bool, str]:
        """Decide whether one more Gemini call may be made right now.

        Returns:
            ``(True, "")`` if allowed, else ``(False, reason)`` where reason is ``"circuit-open"`` or
            ``"daily-cap"``.
        """
        with self._lock:
            if self.circuit_open():
                return False, "circuit-open"
            d = self._load()
            if d.get("exhausted") or d["used"] >= self.daily_cap:
                return False, "daily-cap"
            return True, ""

    def wait_for_token(self, max_wait: float = 75.0) -> bool:
        """Block until the token bucket has a token (``rpm`` refills per minute).

        Args:
            max_wait: Longest time to wait, in seconds.

        Returns:
            True when a token was taken, False if ``max_wait`` elapsed first.
        """
        deadline = time.monotonic() + max_wait
        while True:
            with self._lock:
                now = time.monotonic()
                self._tokens = min(float(self.rpm), self._tokens + (now - self._stamp) * self.rpm / 60.0)
                self._stamp = now
                if self._tokens >= 1.0:
                    self._tokens -= 1.0
                    return True
                need = (1.0 - self._tokens) * 60.0 / self.rpm
            if time.monotonic() + need > deadline:
                return False
            time.sleep(min(need, 2.0))

    # ------------------------------------------------------------------ outcomes
    def record_call(self) -> None:
        """Count one call against the daily quota (call this when a request is actually sent)."""
        with self._lock:
            d = self._load()
            d["used"] += 1
            self._save(d)

    def record_success(self) -> None:
        """Close the circuit and reset the failure streak after a good response."""
        with self._lock:
            self._fails = 0
            self._open_until = 0.0
            self._last_error = ""

    def record_failure(self, reason: str = "", quota: bool = False) -> None:
        """Register a failed call; open the circuit after ``fail_threshold`` in a row.

        Args:
            reason: Short description kept for the status panel (never contains the API key).
            quota: True when the API said the *daily* quota is exhausted (stops calls until reset).
        """
        with self._lock:
            self._fails += 1
            self._last_error = reason[:120]
            if quota:
                d = self._load()
                d["exhausted"] = True
                self._save(d)
            if self._fails >= self.fail_threshold:
                self._open_until = time.time() + self.cooldown

    @staticmethod
    def backoff(
        attempt: int, retry_after: Optional[float] = None, base: float = 2.0, cap: float = 60.0
    ) -> float:
        """Seconds to sleep before retry number ``attempt`` (0-based) after a 429.

        Args:
            attempt: Zero-based retry index.
            retry_after: Server hint in seconds; honoured when larger than the computed delay.
            base: Delay of the first retry.
            cap: Upper bound on the delay.

        Returns:
            Delay in seconds, ``min(cap, base * 2**attempt)`` or the server hint, whichever is larger.
        """
        d = min(cap, base * (2**attempt))
        return min(cap, max(d, retry_after or 0.0))

    # ------------------------------------------------------------------ reporting
    def status(self) -> Dict[str, Any]:
        """Describe the AI service for the UI.

        Returns:
            ``{state, enabled, used_today, cap, resets_at, circuit_open, last_error}`` where ``state`` is
            ``ok``, ``degraded`` (no key, circuit open or recent failures) or ``exhausted`` (daily cap reached).
        """
        with self._lock:
            d = self._load()
            nxt = (_now_local() + _dt.timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
            enabled = bool(config.GEMINI_KEY) or config.MOCK_LLM
            if d.get("exhausted") or d["used"] >= self.daily_cap:
                state = "exhausted"
            elif not enabled or self.circuit_open() or self._fails:
                state = "degraded"
            else:
                state = "ok"
            return {
                "state": state,
                "enabled": enabled,
                "used_today": d["used"],
                "cap": self.daily_cap,
                "rpm": self.rpm,
                "resets_at": nxt.isoformat(),
                "circuit_open": self.circuit_open(),
                "last_error": self._last_error,
                "remaining": max(0, self.daily_cap - d["used"]),
                "calls_per_run": config.AI_CALLS_PER_RUN,
                "send_images": config.AI_SEND_IMAGES,
                # typical analysis spends ~4 calls plus ~2 for on-demand wording of Critical/Major items
                "analyses_left_estimate": max(0, self.daily_cap - d["used"]) // TYPICAL_CALLS_PER_ANALYSIS,
                "mode_note": (
                    "Gemini enhances wording and extraction; every check also runs rules-only. "
                    f"At most {config.AI_CALLS_PER_RUN} AI calls are spent per analysis; repeated content is cached."
                ),
            }


class ResponseCache:
    """Disk-backed cache of Gemini JSON responses keyed by a content hash.

    Why: identical prompts (same model, task, text, image count) must never spend quota twice, also across
    server restarts.
    """

    def __init__(self, path: Optional[os.PathLike] = None, max_bytes: int = 30_000_000) -> None:
        self.path = path or (config.STORE / "cache" / "llm_cache.json")
        self.max_bytes = max_bytes
        self._lock = threading.Lock()
        try:
            self._data: Dict[str, Any] = json.loads(open(self.path, encoding="utf-8").read())
        except Exception:
            self._data = {}

    def get(self, key: str) -> Any:
        """Return the cached value for ``key`` or None."""
        with self._lock:
            return self._data.get(key)

    def __contains__(self, key: str) -> bool:
        with self._lock:
            return key in self._data

    def put(self, key: str, value: Any) -> None:
        """Store ``value`` and persist the cache (dropping the oldest half if it grows past the size cap)."""
        with self._lock:
            self._data[key] = value
            blob = json.dumps(self._data)
            if len(blob) > self.max_bytes:
                keys = list(self._data)[len(self._data) // 2 :]
                self._data = {k: self._data[k] for k in keys}
                blob = json.dumps(self._data)
            try:
                tmp = pathlib.Path(str(self.path) + f".{os.getpid()}.tmp")
                tmp.write_text(blob, encoding="utf-8")
                os.replace(tmp, self.path)  # atomic: a crash never leaves a half-written cache
            except OSError:
                pass


_budget: Optional[Budget] = None
_cache: Optional[ResponseCache] = None
_singleton_lock = threading.Lock()


def get_budget() -> Budget:
    """Return the process-wide :class:`Budget` (created on first use)."""
    global _budget
    with _singleton_lock:
        if _budget is None:
            _budget = Budget()
        return _budget


def get_cache() -> ResponseCache:
    """Return the process-wide :class:`ResponseCache` (created on first use)."""
    global _cache
    with _singleton_lock:
        if _cache is None:
            _cache = ResponseCache()
        return _cache
