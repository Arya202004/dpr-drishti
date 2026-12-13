"""Health, AI ping, system status and computer-vision engine status routes.

@module   server.api.system
@layer    api
@stability stable

``/api/system/status`` is what the UI polls to show the calm "AI explanations paused" banner: it reports the
Gemini quota state, store size, job queue and configured limits without ever exposing a key.
"""

from __future__ import annotations

import time

from typing import Any, Dict, Tuple

from flask.typing import ResponseReturnValue
from flask import Blueprint, jsonify

from .. import auth, config, jobs, ratelimit, retention
from ..cv import engines as cv_engines
from ..llm import allowance, budget
from .state import allowed_types, llm_from_req

bp = Blueprint("system", __name__)
_PING: Dict[str, Any] = {}
_PING_TTL = 300.0


@bp.get("/api/health")
def health() -> Dict[str, Any]:
    """Liveness probe. Returns ``{ok, ai, api}`` (``ai`` is true when a key or the offline double is present)."""
    return {"ok": True, "ai": bool(config.GEMINI_KEY) or config.MOCK_LLM, "api": 12}


@bp.post("/api/llm/ping")
def ping() -> Tuple[Dict[str, Any], int] | Dict[str, Any]:
    """Check the server-side Gemini key with one tiny call (token required). 400 when no key or the call fails."""
    g = llm_from_req()
    if config.MOCK_LLM:
        return {"ok": True, "mock": True, "model": "offline-demo"}
    if not g.key:
        return {"ok": False, "error": "No key"}, 400
    hit = _PING.get("last")
    if hit and time.time() - hit[0] < _PING_TTL:  # one real call per 5 minutes whatever the caller, failures included
        return hit[1], hit[2]
    try:
        out: Tuple[Dict[str, Any], int] = ({"ok": bool(g.ping()), "model": g.model}, 200)
    except Exception as e:
        out = ({"ok": False, "error": str(e)[:200]}, 400)
    _PING["last"] = (time.time(), out[0], out[1])
    return out


@bp.get("/api/system/status")
def system_status() -> ResponseReturnValue:
    """Operational status: AI quota state, store usage, job queue and limits.

    Returns:
        ``{ai:{state, enabled, used_today, cap, resets_at, ...}, store:{runs, mb, max_mb, pinned}, jobs:{running,
        queued, max}, limits:{max_upload_mb, max_jobs, keep_runs, ...}, watchdog:{disk_free_mb, ok}}``.
        ``ai.state`` is ``ok``, ``degraded`` or ``exhausted``; the review itself always keeps working.
    """
    key, ip = auth.owner_key(), auth.client_ip()
    ai = budget.get_budget().status()
    ai["visitor"] = allowance.status(key, ip)  # this caller's own daily allowance; the cap above is server-wide
    ai["reserve_calls"] = config.AI_RESERVE_CALLS
    return jsonify(
        {
            "ai": ai,
            "auth": {"header_auth": auth.header_auth_allowed(), "token_ttl_hours": config.TOKEN_TTL_SECS // 3600},
            "privacy": {
                "send_images": config.AI_SEND_IMAGES,
                "ai_optional": True,
                "sent_to_gemini": [
                    "Text excerpts only, and only while AI is on. During analysis: extracted text of up to four pages at a "
                    "time (at most 3,500 characters per page) for pages the rule reader cannot interpret.",
                    "For AI wording of an observation (on request, and for the top observations during analysis): its title, "
                    "its calculation description and up to three quoted evidence lines.",
                    "For the optional report summary: the figures listed in the report.",
                    "The text of the requirement rows of an enabled standards pack (not the DPR), to normalise them.",
                ]
                + (["Page images of drawing sheets (AI_SEND_IMAGES=1 on this server)."] if config.AI_SEND_IMAGES else []),
                "not_sent": ["Uploaded files themselves", "Names or roles of officers"]
                + ([] if config.AI_SEND_IMAGES else ["Page images and drawings (AI_SEND_IMAGES is off)"]),
                "note": "Documents stay on this server. AI is optional: when it is not configured or is paused, every "
                "check still runs and nothing at all is sent to Gemini. When AI is on, only the text excerpts above "
                "go to Google's Gemini API; page images go only if the operator sets AI_SEND_IMAGES=1.",
            },
            "store": retention.usage(),
            "jobs": jobs.counts(),
            "limits": {
                "max_upload_mb": config.MAX_UPLOAD_MB,
                "max_jobs": config.MAX_JOBS,
                "keep_runs": config.KEEP_RUNS,
                "store_max_mb": config.STORE_MAX_MB,
                "max_pages_per_run": config.MAX_PAGES_PER_RUN,
                "gemini_rpm": config.GEMINI_RPM,
                "ai_calls_per_run": config.AI_CALLS_PER_RUN,
                "ai_calls_per_token_day": config.AI_CALLS_PER_TOKEN_DAY,
                "ai_explain_top_n": config.AI_EXPLAIN_TOP_N,
                "allowed_types": allowed_types(),
                "rate": ratelimit.describe(),
            },
            "watchdog": retention.watchdog(),
            "dataset": _dataset_status(),
        }
    )


@bp.get("/api/cv/status")
def cv_status() -> ResponseReturnValue:
    """List the drawing-OCR engines and whether each is available on this server."""
    return jsonify(cv_engines.status(bool(config.GEMINI_KEY)))


def _dataset_status():
    """Source-document folder status for Administration; the folder path itself is not published."""
    from .. import dataset

    st = dataset.status()
    return {"available": bool(st["dir"]), "configured": st["configured"], "documents": st["documents"], "found": st["found"]}
