"""Review report, extracted-data register and file exports (JSON, XLSX, DOCX).

@module   server.api.reports
@layer    api
@stability stable
"""

from __future__ import annotations

import io
import json
import os
import threading
from typing import Any, Dict, List

from flask.typing import ResponseReturnValue
from flask import Blueprint, abort, jsonify, request, send_file

from .. import approval
from .. import extract as extractor
from ..report import export
from .state import doc_for, llm_from_req, load_run, public_run

bp = Blueprint("reports", __name__)


def extractions(rid: str) -> List[Dict[str, Any]]:
    """Run the structured extractor over every document of run ``rid`` (DPR and supporting)."""
    run = load_run(rid)
    out = []
    for d in run["docs"]:
        e = extractor.extract(doc_for(d["id"]))
        e["id"] = d["id"]
        e["category"] = d.get("category", "dpr")
        out.append(e)
    return out


@bp.get("/api/runs/<rid>/report")
def run_report(rid: str) -> ResponseReturnValue:
    """Consolidated review report (verdict, areas, document types, cross-validation, severity classes).

    ``ai_summary`` is an optional Gemini executive summary, null when AI is off, slow (> ``REPORT_AI_TIMEOUT``
    seconds, default 8) or when its numbers are not in the facts.
    """
    from ..llm import gemini as G

    R = approval.report(load_run(rid))
    R["ai_summary"] = None
    g = llm_from_req()
    if g.enabled:
        box: Dict[str, Any] = {}

        def _sum() -> None:
            try:
                box["v"] = G.llm_exec_summary(g, R["facts_text"])
            except Exception:
                pass

        t = threading.Thread(target=_sum, daemon=True)
        t.start()
        t.join(
            float(os.environ.get("REPORT_AI_TIMEOUT", "8"))
        )  # never let a slow Gemini call block the report
        R["ai_summary"] = box.get("v")
    return jsonify(R)


@bp.get("/api/runs/<rid>/extraction")
def run_extraction(rid: str) -> ResponseReturnValue:
    """Everything extracted from each document (parameters, tables, codes, structures) with page references."""
    return jsonify(extractions(rid))


@bp.get("/api/runs/<rid>/extraction.xlsx")
def run_extraction_xlsx(rid: str) -> ResponseReturnValue:
    """Download the extraction register as XLSX."""
    return send_file(
        io.BytesIO(extractor.to_xlsx(extractions(rid))),
        as_attachment=True,
        download_name=f"dpr_extracted_data_{rid}.xlsx",
    )


@bp.get("/api/runs/<rid>/export.<fmt>")
def run_export(rid: str, fmt: str) -> ResponseReturnValue:
    """Download the review as ``json``, ``xlsx``, ``docx``, ``report`` (full report .docx) or ``summary`` (.docx).

    Query ``scope=cross`` restricts the export to supporting-document / cross-validation observations. 404 for
    other formats.
    """
    r = load_run(rid)
    if request.args.get("scope") == "cross":
        fs = [f for f in r["findings"] if f.get("scope") in ("cross", "supporting")]
        r = dict(r, findings=fs, stats=dict(r["stats"], total=len(fs)))
    if fmt == "json":
        return send_file(
            io.BytesIO(json.dumps(public_run(r), indent=1).encode()),
            mimetype="application/json",
            as_attachment=True,
            download_name=f"dpr_review_{rid}.json",
        )
    makers = {
        "report": (lambda: export.report_docx(approval.report(r)), f"dpr_review_report_{rid}.docx"),
        "summary": (lambda: export.approval_docx(r), f"dpr_review_summary_{rid}.docx"),
        "xlsx": (lambda: export.to_xlsx(r), f"dpr_review_{rid}.xlsx"),
        "docx": (lambda: export.to_docx(r), f"dpr_review_{rid}.docx"),
    }
    if fmt not in makers:
        abort(404)
    make, name = makers[fmt]
    return send_file(io.BytesIO(make()), as_attachment=True, download_name=name)
