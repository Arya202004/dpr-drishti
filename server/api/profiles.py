"""Compliance-profile routes (the built-in IRC / MoRTH baseline and its officer overrides).

@module   server.api.profiles
@layer    api
@stability stable
"""

from __future__ import annotations

from flask.typing import ResponseReturnValue
from flask import Blueprint, jsonify, request

from ..profile import list_profiles, load_profile, save_profile

bp = Blueprint("profiles", __name__)


@bp.get("/api/profiles")
def profiles() -> ResponseReturnValue:
    """List stored compliance profiles (id, name, counts)."""
    return jsonify(list_profiles())


@bp.get("/api/profiles/<pid>")
def profile_get(pid: str) -> ResponseReturnValue:
    """Return one profile without its private ``_doc`` cache."""
    p = load_profile(pid)
    p.pop("_doc", None)
    return jsonify(p)


@bp.patch("/api/profiles/<pid>")
def profile_patch(pid: str) -> ResponseReturnValue:
    """Apply officer overrides to a profile.

    Body (all keys optional): ``rules`` {rule_id: status}, ``param_class`` {key: class},
    ``severity_overrides`` {check: severity}, ``tables`` {caption: disabled}.
    """
    p = load_profile(pid)
    b = request.get_json(force=True)
    for rid, st in (b.get("rules") or {}).items():
        for r in p["rules"]:
            if r["id"] == rid:
                r["status"] = st
    for k, c in (b.get("param_class") or {}).items():
        p["param_class"][k] = c
    for k, s in (b.get("severity_overrides") or {}).items():
        p["severity_overrides"][k] = s
    for cap, dis in (b.get("tables") or {}).items():
        for t in p["tables"]:
            if t["caption"] == cap:
                t["disabled"] = bool(dis)
    save_profile(p)
    return {"ok": True}
