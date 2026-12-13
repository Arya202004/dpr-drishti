"""When each stored review was last opened: the "last access" that sample-copy retention evicts by.

@module   server.lastseen
@layer    domain
@stability stable

A review file's modification time says when it was last *changed*, not when somebody last came back to it, and the file's own
access time is no help (a ``relatime`` mount refreshes it whenever retention itself reads the file, which would make every idle copy
look busy after each restart). So reads are recorded here: ``store/last_seen.json`` maps a run id to the time it was last opened,
kept in memory, written at most once a minute and read back at start. :func:`server.retention.last_active` takes the later of this and
the file's modification time. Recording a read costs a dictionary write at most once per ``TOUCH_EVERY_S`` per review.
"""

from __future__ import annotations

import json
import pathlib
import threading
import time
from typing import Dict, Iterable, Optional

from . import config

#: A review opened again within this many seconds of its last recorded read is not recorded again.
TOUCH_EVERY_S = 600.0
#: The file is rewritten at most this often.
FLUSH_EVERY_S = 60.0

_LOCK = threading.Lock()
_SEEN: Dict[str, float] = {}
_LOADED: Optional[pathlib.Path] = None
_dirty = False
_flushed_at = 0.0


def _path() -> pathlib.Path:
    return config.STORE / "last_seen.json"


def _ensure_loaded() -> None:
    """Read the file once per store location (the store can differ between tests)."""
    global _LOADED, _SEEN, _dirty
    p = _path()
    if _LOADED == p:
        return
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        _SEEN = {str(k): float(v) for k, v in data.items()} if isinstance(data, dict) else {}
    except (OSError, ValueError, TypeError):
        _SEEN = {}
    _LOADED, _dirty = p, False


def touch(rid: str, now: Optional[float] = None) -> None:
    """Record that review ``rid`` was just opened (throttled)."""
    global _dirty
    t = time.time() if now is None else now
    with _LOCK:
        _ensure_loaded()
        if t - _SEEN.get(rid, 0.0) < TOUCH_EVERY_S:
            return
        _SEEN[rid] = t
        _dirty = True
        due = t - _flushed_at >= FLUSH_EVERY_S
    if due:
        flush()


def seen(rid: str) -> float:
    """When ``rid`` was last recorded as opened (0 when never)."""
    with _LOCK:
        _ensure_loaded()
        return _SEEN.get(rid, 0.0)


def flush(force: bool = False) -> None:
    """Write the record to disk when something changed (atomic; a failure is ignored)."""
    global _dirty, _flushed_at
    with _LOCK:
        _ensure_loaded()
        if not (_dirty or force):
            return
        text = json.dumps(_SEEN, separators=(",", ":"))
        _dirty, _flushed_at = False, time.time()
    try:
        config.write_atomic(_path(), text)
    except OSError:
        pass


def forget(keep: Iterable[str]) -> None:
    """Drop the entries of reviews that no longer exist (everything not in ``keep``)."""
    global _dirty
    keep = set(keep)
    with _LOCK:
        _ensure_loaded()
        gone = [k for k in _SEEN if k not in keep]
        for k in gone:
            del _SEEN[k]
        _dirty = _dirty or bool(gone)
