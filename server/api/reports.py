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
from .state import doc_for, llm_from_req, load_run, public_run, settle_ai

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

    ``ai_summary`` is an optional Gemini executive summary: a previously generated one is returned from the cache for
    free; ``?ai=1`` generates a new one (one call, counted against the daily quota). It is null when AI is off, slow (> ``REPORT_AI_TIMEOUT``
    seconds, default 8) or when its numbers are not in the facts.
    """
    from ..llm import gemini as G

    run = load_run(rid)
    R = approval.report(run)
    R["readonly"] = bool(run.get("showcase") or run.get("pinned"))  # saved analyses: the UI offers "Make my copy"
    R["ai_summary"] = None
    g = llm_from_req()
    if g.enabled:
        # quota: a saved summary is served for free; a new one is generated only on request (?ai=1)
        want_new = request.args.get("ai") == "1"
        box: Dict[str, Any] = {}

        def _sum() -> None:
            try:
                box["v"] = G.llm_exec_summary(g, R["facts_text"], cache_only=not want_new)
            except Exception:
                pass

        t = threading.Thread(target=_sum, daemon=True)
        t.start()
        t.join(
            float(os.environ.get("REPORT_AI_TIMEOUT", "8"))
        )  # never let a slow Gemini call block the report
        R["ai_summary"] = box.get("v")
        settle_ai(g)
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


def _findings_csv(run: Dict[str, Any]) -> bytes:
    """Observations as CSV (UTF-8 with BOM so Excel opens Hindi/English text correctly).

    Cells starting with ``= + - @`` are prefixed with an apostrophe so a hostile document cannot plant a spreadsheet formula.
    """
    import csv

    def safe(v: Any) -> str:
        """Make a value safe to put in a file name."""
        t = "" if v is None else " ".join(str(v).split())
        return "'" + t if t[:1] in ("=", "+", "-", "@") else t

    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "severity", "category", "title", "status", "confidence", "document", "page", "evidence_quote", "decision", "decided_by", "note"])
    for f in run["findings"]:
        ev = (f.get("evidence") or [{}])[0]
        w.writerow([safe(x) for x in (f["id"], f["severity"], f["category"], f["title"], f.get("status", ""), f.get("confidence", ""),
                                      ev.get("doc", ""), ev.get("page", ""), ev.get("quote", ""), f.get("decision", ""),
                                      f.get("decided_name", ""), f.get("note", ""))])
    return b"\xef\xbb\xbf" + buf.getvalue().encode("utf-8")


@bp.get("/api/runs/<rid>/export.<fmt>")
def run_export(rid: str, fmt: str) -> ResponseReturnValue:
    """Download the review as ``json``, ``csv``, ``xlsx``, ``docx``, ``report`` (full report .docx) or ``summary`` (.docx).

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
    if fmt == "csv":
        return send_file(
            io.BytesIO(_findings_csv(r)),
            mimetype="text/csv",
            as_attachment=True,
            download_name=f"dpr_review_{rid}.csv",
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
