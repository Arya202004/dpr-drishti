"""One-click sample analysis (fictional DPR + schedule + alignment KMZ).

@module   server.api.demo
@layer    api
@stability stable

The sample exercises the whole pipeline - verify, schedule cross-validation, alignment map - without any user
data, and carries 11 deliberately planted defects that ``GET /api/runs/<rid>/quality`` scores.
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
    officer_id,
    run_lock,
    save_run,
    stage_local_file,
)

bp = Blueprint("demo", __name__)
DEMO_DIR = pathlib.Path(__file__).resolve().parent.parent / "demo"


@bp.post("/api/demo")
def demo_create() -> ResponseReturnValue:
    """Run the bundled sample through the normal pipeline (additive; uses no user data).

    Returns:
        ``{job}``; 404 ``{error}`` if the demo files are not installed.
    """
    if not (DEMO_DIR / "demo_dpr.pdf").exists():
        return {"error": "Demo files are not installed on this server."}, 404
    ensure_baseline()
    prof = load_profile(ensure_baseline())
    llm = llm_from_req()
    oid = officer_id()
    dpr = stage_local_file(DEMO_DIR / "demo_dpr.pdf", "demo_dpr.pdf")
    sch = stage_local_file(DEMO_DIR / "demo_schedule.xlsx", "demo_schedule.xlsx")
    kmz = stage_local_file(DEMO_DIR / "demo_alignment.kmz", "demo_alignment.kmz")

    def work(prog):
        rid = run_verify(
            prof,
            [dpr],
            llm=llm,
            progress=lambda st, p, m="": prog(st, p * 0.6, m),
            names={str(dpr): "Demo DPR - Four-laning of Demo Corridor (sample).pdf"},
        )["id"]
        try:
            added = ingest_support(
                [("Demo technical schedule.xlsx", sch)],
                "schedules",
                lambda st, p, m="": prog("sched", 0.6 + 0.1 * p, m),
                0.0,
                1.0,
            )
            added += ingest_support(
                [("Demo alignment.kmz", kmz)],
                "alignment",
                lambda st, p, m="": prog("sched", 0.7 + 0.05 * p, m),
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
        after_verify(rid, oid)
        return {"run_id": rid}

    return {"job": jobs.start("verify", work)["id"]}
