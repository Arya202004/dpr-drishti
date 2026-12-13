"""One-click sample analysis (fictional DPR, technical schedules, BOQ, drawings and alignment KMZ).

@module   server.api.demo
@layer    api
@stability stable

The sample exercises the whole pipeline - verification, cross-validation against schedules, BOQ and drawings,
the alignment map - without any user data. The files are produced by :mod:`server.demo.make_demo`, which also
writes ``server/demo/ground_truth.json`` (every planted defect) for ``GET /api/runs/<rid>/quality``.
"""

from __future__ import annotations

import pathlib

from flask.typing import ResponseReturnValue
from flask import Blueprint

from .. import jobs
from ..profile import ensure_baseline, load_profile
from ..verify.engine import verify as run_verify
from .state import (
    after_verify,
    cross_validate_run,
    ingest_support,
    llm_from_req,
    load_run,
    owner_ctx,
    run_lock,
    save_run,
    stage_local_file,
)

bp = Blueprint("demo", __name__)
DEMO_DIR = pathlib.Path(__file__).resolve().parent.parent / "demo"
# (category, display name, file in server/demo) for every supporting document of the sample
SUPPORT_FILES = [
    ("schedules", "Demo technical schedule.xlsx", "demo_schedule.xlsx"),
    ("boq", "Demo bill of quantities.xlsx", "demo_boq.xlsx"),
    ("drawings", "Demo drawing set (plan-profile and GAD).pdf", "demo_drawings.pdf"),
    ("alignment", "Demo alignment.kmz", "demo_alignment.kmz"),
]


@bp.post("/api/demo")
def demo_create() -> ResponseReturnValue:
    """Run the bundled sample through the normal pipeline (additive; uses no user data).

    Returns:
        ``{job}``; 404 ``{error}`` if the demo files are not installed.
    """
    if not all((DEMO_DIR / f).exists() for f in ["demo_dpr.pdf"] + [f for _, _, f in SUPPORT_FILES]):
        return {"error": "Demo files are not installed on this server."}, 404
    ensure_baseline()
    prof = load_profile(ensure_baseline())
    llm = llm_from_req()
    oid, okey = owner_ctx()
    dpr = stage_local_file(DEMO_DIR / "demo_dpr.pdf", "demo_dpr.pdf")
    staged = {
        cat: [(label, stage_local_file(DEMO_DIR / fn, fn))]
        for cat, label, fn in SUPPORT_FILES
    }

    def work(prog):
        """Job body run by the job queue."""
        rid = run_verify(
            prof,
            [dpr],
            llm=llm,
            progress=lambda st, p, m="": prog(st, p * 0.6, m),
            names={str(dpr): "Demo DPR - Four-laning of Demo Corridor (sample).pdf"},
        )["id"]
        try:
            added: list = []
            for i, (cat, files) in enumerate(staged.items()):
                lo = 0.6 + 0.15 * i / len(staged)
                added += ingest_support(
                    files,
                    cat,
                    lambda st, p, m="", lo=lo: prog("sched", lo + 0.03 * p, m),
                    0.0,
                    1.0,
                )
            with run_lock(rid):
                run = load_run(rid)
                run["support"] = added
                save_run(rid, run)
                cross_validate_run(rid, prof, prog, 0.75, 1.0)
        except Exception as e:
            prog("sched", 1.0, "Demo supporting files could not be processed: " + str(e)[:120])
        after_verify(rid, oid, okey, llm)
        return {"run_id": rid}

    return {"job": jobs.start("verify", work)["id"]}
