"""Structures register and review-quality routes.

@module   server.api.structures
@layer    api
@stability stable
"""

from __future__ import annotations

from flask.typing import ResponseReturnValue
from flask import Blueprint, jsonify

from .. import registry
from .reports import extractions
from .state import RUN_ID, load_run

bp = Blueprint("structures", __name__)


def _run_or_error(rid: str):
    """Return ``(run, None)`` or ``(None, (json, status))`` for a malformed or unknown run id."""
    if not RUN_ID.match(rid):
        return None, ({"error": "bad run id"}, 400)
    try:
        return load_run(rid), None
    except FileNotFoundError:
        return None, ({"error": "run not found"}, 404)


@bp.get("/api/runs/<rid>/structures")
def run_structures(rid: str) -> ResponseReturnValue:
    """Chainage-ordered structures register merged across documents.

    Returns ``{documents, structures:[{type, chainage, ch_m, status, note, sources, lat, lon}], summary, by_type}``.
    """
    run, err = _run_or_error(rid)
    if err:
        return err
    try:
        return jsonify(registry.build_structures(run, extractions(rid)))
    except Exception as e:
        return {"error": "Could not build the structures register: " + str(e)[:120]}, 500


@bp.get("/api/runs/<rid>/quality")
def run_quality(rid: str) -> ResponseReturnValue:
    """Review-quality panel: evidence rate, decisions, officer precision, confidence mix and sample benchmark.

    ``benchmark`` is non-null only for the bundled sample run (scored against server/demo/ground_truth.json).
    """
    run, err = _run_or_error(rid)
    if err:
        return err
    st = None
    try:
        from ..demo.score import is_sample_run

        if is_sample_run(run):
            st = registry.build_structures(run, extractions(rid))
    except Exception:
        st = None
    return jsonify(registry.build_quality(run, st))
