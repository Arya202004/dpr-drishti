"""Standards library routes: officer-supplied IRC / MoRTH requirement packs.

@module   server.api.library
@layer    api
@stability stable
"""

from __future__ import annotations

import io
import pathlib

from flask.typing import ResponseReturnValue
from flask import Blueprint, abort, jsonify, request, send_file

from .. import library
from .state import save_upload

bp = Blueprint("library", __name__)


@bp.get("/api/library")
def lib_list() -> ResponseReturnValue:
    """List all standards packs (enabled or not)."""
    return jsonify(library.list_packs())


@bp.get("/api/library/template.xlsx")
def lib_template() -> ResponseReturnValue:
    """Download the fill-in XLSX template for a standards pack."""
    return send_file(
        io.BytesIO(library.template_xlsx()),
        as_attachment=True,
        download_name="DPR_Drishti_Standards_Pack_Template.xlsx",
    )


@bp.post("/api/library")
def lib_upload() -> ResponseReturnValue:
    """Import a pack from a filled template (XLSX/CSV) or a source document (PDF/DOCX → candidate rules).

    Form: ``file`` (required), ``name`` (optional). 400 ``{error}`` if the file cannot be parsed.
    """
    f = request.files.get("file") or abort(400)
    fid, dest = save_upload(f)
    name = request.form.get("name") or pathlib.Path(f.filename).stem
    try:
        if f.filename.lower().endswith((".xlsx", ".csv")):
            pk = library.import_template(dest, name)
        else:
            pk = library.import_document(dest, name, f.filename)
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}, 400
    return jsonify(pk)


@bp.patch("/api/library/<pid>")
def lib_patch(pid: str) -> ResponseReturnValue:
    """Enable/disable a pack (``enabled``) or approve/reject rules (``rules`` {rule_id: status})."""
    pk = library.load(pid)
    b = request.get_json(force=True)
    if "enabled" in b:
        pk["enabled"] = bool(b["enabled"])
    for rid, st in (b.get("rules") or {}).items():
        for r in pk["rules"]:
            if r["id"] == rid and (st != "approved" or r.get("key")):
                r["status"] = st
    library.save(pk)
    return jsonify(pk)


@bp.delete("/api/library/<pid>")
def lib_delete(pid: str) -> ResponseReturnValue:
    """Delete a pack."""
    library.delete(pid)
    return {"ok": True}
