"""Alignment map data and Google Earth (KMZ) export routes.

@module   server.api.alignment
@layer    api
@stability stable

Thin HTTP wrappers over :mod:`server.alignment`; all geometry logic lives there.
"""

from __future__ import annotations

from flask.typing import ResponseReturnValue
from flask import Blueprint, jsonify, send_file

from .. import alignment as AL
from .state import RUN_ID, load_run

bp = Blueprint("alignment", __name__)


def _run_or_error(rid: str):
    """Return ``(run, None)`` or ``(None, (json, status))`` for a malformed or unknown run id."""
    if not RUN_ID.match(rid):
        return None, ({"error": "bad run id"}, 400)
    try:
        return load_run(rid), None
    except FileNotFoundError:
        return None, ({"error": "run not found"}, 404)


@bp.get("/api/runs/<rid>/alignment")
def run_alignment(rid: str) -> ResponseReturnValue:
    """Alignment polyline, chainage markers and observation pins placed by chainage.

    Returns ``{available:false, reason?}`` when no usable KML/KMZ is attached, else ``{available:true, source,
    range, bounds, alignment, lines, pins, unmapped, total}``.
    """
    run, err = _run_or_error(rid)
    if err:
        return err
    try:
        return jsonify(AL.build_payload(run))
    except Exception as e:
        return {"available": False, "reason": "The alignment file could not be read: " + str(e)[:120]}


@bp.get("/api/runs/<rid>/observations.kmz")
def run_kmz(rid: str) -> ResponseReturnValue:
    """Download the observations as a KMZ for Google Earth (404 if no alignment file is attached)."""
    run, err = _run_or_error(rid)
    if err:
        return err
    try:
        buf = AL.build_kmz(run, rid)
    except Exception as e:
        return {"error": "Could not build the KMZ: " + str(e)[:120]}, 500
    if buf is None:
        return {
            "error": "Upload an alignment KMZ/KML (with chainage markers) as a supporting document first."
        }, 404
    return send_file(
        buf,
        mimetype="application/vnd.google-earth.kmz",
        as_attachment=True,
        download_name=f"DPR_Drishti_observations_{rid}.kmz",
    )
