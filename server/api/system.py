"""Health, AI ping, system status and computer-vision engine status routes.

@module   server.api.system
@layer    api
@stability stable

``/api/system/status`` is what the UI polls to show the calm "AI explanations paused" banner: it reports the
Gemini quota state, store size, job queue and configured limits without ever exposing a key.
"""

from __future__ import annotations

from typing import Any, Dict, Tuple

from flask.typing import ResponseReturnValue
from flask import Blueprint, jsonify

from .. import config, jobs, retention
from ..cv import engines as cv_engines
from ..llm import budget
from .state import llm_from_req

bp = Blueprint("system", __name__)


@bp.get("/api/health")
def health() -> Dict[str, Any]:
    """Liveness probe. Returns ``{ok, ai, api}`` (``ai`` is true when a key or the offline double is present)."""
    return {"ok": True, "ai": bool(config.GEMINI_KEY) or config.MOCK_LLM, "api": 12}


@bp.post("/api/llm/ping")
def ping() -> Tuple[Dict[str, Any], int] | Dict[str, Any]:
    """Check the server-side Gemini key with one tiny call. 400 when no key or the call fails."""
    g = llm_from_req()
    if config.MOCK_LLM:
        return {"ok": True, "mock": True, "model": "offline-demo"}
    if not g.key:
        return {"ok": False, "error": "No key"}, 400
    try:
        return {"ok": bool(g.ping()), "model": g.model}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}, 400


@bp.get("/api/system/status")
def system_status() -> ResponseReturnValue:
    """Operational status: AI quota state, store usage, job queue and limits.

    Returns:
        ``{ai:{state, enabled, used_today, cap, resets_at, ...}, store:{runs, mb, max_mb, pinned}, jobs:{running,
        queued, max}, limits:{max_upload_mb, max_jobs, keep_runs, ...}, watchdog:{disk_free_mb, ok}}``.
        ``ai.state`` is ``ok``, ``degraded`` or ``exhausted``; the review itself always keeps working.
    """
    return jsonify(
        {
            "ai": budget.get_budget().status(),
            "store": retention.usage(),
            "jobs": jobs.counts(),
            "limits": {
                "max_upload_mb": config.MAX_UPLOAD_MB,
                "max_jobs": config.MAX_JOBS,
                "keep_runs": config.KEEP_RUNS,
                "store_max_mb": config.STORE_MAX_MB,
                "max_pages_per_run": config.MAX_PAGES_PER_RUN,
                "gemini_rpm": config.GEMINI_RPM,
            },
            "watchdog": retention.watchdog(),
        }
    )


@bp.get("/api/cv/status")
def cv_status() -> ResponseReturnValue:
    """List the drawing-OCR engines and whether each is available on this server."""
    return jsonify(cv_engines.status(bool(config.GEMINI_KEY)))
