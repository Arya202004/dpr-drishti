"""Pinned showcase analyses shipped with the product.

@module   server.showcase
@layer    api
@stability stable

``server/showcase/*.json`` hold pre-computed runs built from the bundled sample DPR (see
:mod:`server.showcase.build`).
:func:`install` copies them into the store on start-up (idempotent) flagged ``pinned`` and ``showcase`` so the
retention policy never removes them, and re-stages the sample files so page images and maps still work.

They exist so that evaluators can open a complete analysis, including the officer workflow, even when no
Gemini key or quota is available. Each snapshot states honestly whether AI contributed (``ai.used``).
"""

from __future__ import annotations

import json
import pathlib
from typing import List

from .. import config

SHOWCASE_DIR = pathlib.Path(__file__).resolve().parent
DEMO_DIR = SHOWCASE_DIR.parent / "demo"
_FILES = {"demo_dpr.pdf", "demo_schedule.xlsx", "demo_boq.xlsx", "demo_drawings.pdf", "demo_alignment.kmz"}


def install() -> List[str]:
    """Load every showcase snapshot into the store.

    Returns:
        Ids of the snapshots that were written (empty when all were already present and current).
    """
    from ..api.state import stage_local_file

    written: List[str] = []
    staged = {}
    for jf in sorted(SHOWCASE_DIR.glob("*.json")):
        run = json.loads(jf.read_text(encoding="utf-8"))
        dest = config.STORE / "runs" / f"{run['id']}.json"
        if dest.exists():
            try:
                if json.loads(dest.read_text(encoding="utf-8")).get("showcase_version") == run.get(
                    "showcase_version"
                ):
                    continue
            except Exception:
                pass
        for (
            name
        ) in _FILES:  # why: runs reference stored uploads by path; the sample files ship in server/demo
            if name not in staged and (DEMO_DIR / name).exists():
                staged[name] = stage_local_file(DEMO_DIR / name, name)
        for s in run.get("support", []):
            key = str(s.get("path", "")).replace("demo:", "")
            if key in staged:
                s["path"] = str(staged[key])
        config.write_atomic(dest, json.dumps(run))
        written.append(run["id"])
    return written
