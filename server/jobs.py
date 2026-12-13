"""In-process background job registry with a bounded worker pool and a visible queue.

@module   server.jobs
@layer    api
@stability stable

Long analyses (verify, ingest, cross-validate, OCR) run on daemon threads; the browser polls
``GET /api/jobs/<id>``. To protect a small single-instance deployment, at most ``config.MAX_JOBS`` jobs
execute at
once; the rest wait in FIFO order and report ``queue_pos`` (1 = next to start, 0 = running or finished).

Jobs live in memory only: the *results* (runs) are persisted by the callers, so a restart loses nothing but
in-flight progress.
"""

from __future__ import annotations

import collections
import threading
import time
import traceback
import uuid
from typing import Any, Callable, Deque, Dict

from . import config

JOBS: Dict[str, Dict[str, Any]] = {}
_cv = threading.Condition()
_queue: Deque[str] = collections.deque()
_running = 0
_KEEP_DONE_SECS = 3600  # why: the dict would otherwise grow for the lifetime of the process

ProgressFn = Callable[..., None]


def _forget_old() -> None:
    """Drop finished jobs older than an hour (called with ``_cv`` held)."""
    now = time.time()
    for jid in [k for k, j in JOBS.items() if j["done"] and now - j["t0"] > _KEEP_DONE_SECS]:
        JOBS.pop(jid, None)


def finished(kind: str, result: Any) -> Dict[str, Any]:
    """Register an already-completed job carrying ``result`` (used when an idempotent request has nothing to run)."""
    jid = uuid.uuid4().hex[:10]
    job: Dict[str, Any] = {
        "id": jid, "kind": kind, "stage": "done", "pct": 1.0, "msg": "", "log": [], "result": result,
        "error": None, "t0": time.time(), "done": True, "queue_pos": 0,
    }
    with _cv:
        _forget_old()
        JOBS[jid] = job
    return job


def friendly_error(e: BaseException) -> str:
    """Translate an internal exception into a short sentence an officer can act on (no class names, no paths)."""
    raw = f"{type(e).__name__} {e}".lower()
    if "pdfium" in raw or "failed to load document" in raw or "pdf" in raw and ("damaged" in raw or "password" in raw):
        return "This PDF could not be opened. It may be damaged, password-protected or not a real PDF."
    if "badzip" in raw or "zip" in raw and "file" in raw:
        return "This Office file could not be read. It may be damaged or saved in an unsupported format."
    if "memory" in raw:
        return "The file is too large to analyse on this server. Try splitting it into smaller parts."
    if isinstance(e, (FileNotFoundError, PermissionError, OSError)):
        return "A stored file could not be read. Please upload the document again."
    msg = str(e).strip()
    # messages raised deliberately by the pipeline (for example 'name.pdf: ...') are already user-facing
    return msg[:240] if isinstance(e, RuntimeError) and msg else (
        "The analysis could not be completed for this file. Please check it opens normally and try again."
    )


def counts() -> Dict[str, int]:
    """Return ``{"running": n, "queued": m, "max": config.MAX_JOBS}`` for the status panel."""
    with _cv:
        return {"running": _running, "queued": len(_queue), "max": config.MAX_JOBS}


def start(kind: str, fn: Callable[[ProgressFn], Any]) -> Dict[str, Any]:
    """Queue ``fn`` to run on a background thread.

    Args:
        kind: Label shown in the UI (``verify``, ``ingest``, ``cross``, ``ocr``).
        fn: Callable taking a progress callback ``prog(stage, pct, msg="")`` and returning the job result.

    Returns:
        The job record (also stored in :data:`JOBS`): ``id, kind, stage, pct, msg, log, result, error,
        done, queue_pos``. Mutated in place as the job advances.
    """
    jid = uuid.uuid4().hex[:10]
    job: Dict[str, Any] = {
        "id": jid,
        "kind": kind,
        "stage": "queued",
        "pct": 0.0,
        "msg": "",
        "log": [],
        "result": None,
        "error": None,
        "t0": time.time(),
        "done": False,
        "queue_pos": 0,
    }
    with _cv:
        _forget_old()
        JOBS[jid] = job
        _queue.append(jid)

    def prog(stage: str, pct: float, msg: str = "") -> None:
        """Record progress of the job."""
        job["stage"], job["pct"], job["msg"] = stage, round(float(pct), 3), msg
        if not job["log"] or job["log"][-1]["stage"] != stage:
            job["log"].append({"stage": stage, "t": round(time.time() - job["t0"], 1)})

    def run() -> None:
        """Run the job body in a worker thread."""
        global _running
        with _cv:
            while not (_queue[0] == jid and _running < config.MAX_JOBS):
                job["queue_pos"] = list(_queue).index(jid) + 1
                job["msg"] = f"Waiting in queue (position {job['queue_pos']})"
                _cv.wait(1.0)
            _queue.popleft()
            _running += 1
            job["queue_pos"] = 0
            job["msg"] = ""
            _cv.notify_all()
        try:
            job["result"] = fn(prog)
        except Exception as e:  # a failed job must report, never kill the worker thread silently
            job["error"] = friendly_error(e)
            traceback.print_exc()  # full detail stays in the server log only
        job["done"] = True
        job["pct"] = 1.0 if not job["error"] else job["pct"]
        with _cv:
            _running -= 1
            _cv.notify_all()

    threading.Thread(target=run, daemon=True).start()
    return job
