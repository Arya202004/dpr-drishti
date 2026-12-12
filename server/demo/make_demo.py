"""Regenerate the bundled fictional sample project and its ground truth (developer tool).

@module   server.demo.make_demo
@layer    api
@stability stable

    python -m server.demo.make_demo

Writes into this folder: ``demo_dpr.pdf``, ``demo_schedule.xlsx``, ``demo_boq.xlsx``, ``demo_drawings.pdf``,
``demo_alignment.kmz`` and ``ground_truth.json``. The output is deterministic (fixed dates, no randomness), so
re-running it on an unchanged checkout produces identical files apart from compression details.

After regenerating, rebuild the showcase snapshots (``python -m server.showcase.build``) because they embed
the findings of the previous files.
"""

from __future__ import annotations

import json
import pathlib

from . import _drawings, _dpr, _files
from .ground_truth import planted_defects

HERE = pathlib.Path(__file__).resolve().parent


def main() -> None:
    """Write every sample file and ``ground_truth.json``."""
    _files.write_kmz(HERE / "demo_alignment.kmz")
    _files.write_schedule(HERE / "demo_schedule.xlsx")
    boq_facts = _files.write_boq(HERE / "demo_boq.xlsx")
    _dpr.build_dpr(HERE / "demo_dpr.pdf")
    _drawings.build_drawings(HERE / "demo_drawings.pdf")
    truth = {
        "about": (
            "Defects deliberately planted in the fictional sample project. Used to score the sample run; "
            "this is a self-made test set, not a statistical measure of accuracy on real DPRs."
        ),
        "files": {
            "dpr": "demo_dpr.pdf",
            "schedule": "demo_schedule.xlsx",
            "boq": "demo_boq.xlsx",
            "drawings": "demo_drawings.pdf",
            "alignment": "demo_alignment.kmz",
        },
        "defects": planted_defects(boq_facts),
    }
    (HERE / "ground_truth.json").write_text(json.dumps(truth, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"wrote 5 files and {len(truth['defects'])} planted defects to {HERE}")


if __name__ == "__main__":
    main()
