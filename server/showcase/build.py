"""Regenerate the showcase snapshots from the bundled sample (developer tool).

@module   server.showcase.build
@layer    api
@stability beta

    python -m server.showcase.build

Runs the real pipeline in a throw-away store. With ``GEMINI_API_KEY`` set, the top observations also get AI
explanations and the snapshot is marked ``ai.used = true``; without a key the snapshots are rules-only and
say so.
The second snapshot adds a *simulated* officer workflow (clearly labelled) so every approval level has
content.
"""

from __future__ import annotations

import json
import os
import pathlib
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
VERSION = 2


def _wait(c, job: str) -> dict:
    """Poll a job until it is done."""
    while True:
        r = c.get("/api/jobs/" + job).json
        if r["done"]:
            return r
        time.sleep(0.2)


def main() -> None:
    """Build ``sample_full.json`` and ``sample_workflow.json`` next to this file."""
    if "DRISHTI_BUILD_CHILD" not in os.environ:
        # ``python -m`` imports the server.showcase package (and so server.config) before main() runs, which would
        # bind the real store; re-run in a clean child process that starts with the throw-away store.
        import subprocess

        env = dict(
            os.environ,
            DRISHTI_BUILD_CHILD="1",
            DRISHTI_STORE=tempfile.mkdtemp(prefix="drishti_showcase_"),
            AI_RESERVE_CALLS="0",  # the build is the operator: visitor protections must not apply to it
            AI_CALLS_PER_TOKEN_DAY="1000",
        )
        sys.exit(subprocess.call([sys.executable, "-m", "server.showcase.build"], env=env, cwd=str(HERE.parent.parent)))
    os.environ.setdefault("DRISHTI_STORE", tempfile.mkdtemp(prefix="drishti_showcase_"))
    os.environ.pop("DRISHTI_MOCK_LLM", None)
    os.environ["DRISHTI_ALLOW_HEADER_AUTH"] = "1"  # the simulated officers below sign in by header (build tool only)
    sys.path.insert(0, str(HERE.parent.parent))
    from server.api.demo import SUPPORT_FILES
    from server.app import create_app

    app = create_app()
    c = app.test_client()
    build = {"X-Officer": "piu-manager", "X-Officer-Name": "Build"}
    job = _wait(c, c.post("/api/demo", headers=build, json={"new": True}).json["job"])
    rid = job["result"]["run_id"]
    if os.environ.get("GEMINI_API_KEY"):
        # explanations are a mutating call, so sign in as the build officer (header auth is enabled above)
        c.post(f"/api/runs/{rid}/explain-top", headers=build)
    run = c.get(f"/api/runs/{rid}", headers=build).json
    # label the snapshot AI-enriched only if at least one observation really carries an AI explanation
    ai = any(f.get("ai_observation") for f in run["findings"])
    run.pop("verdict", None)
    note = "Pre-computed saved analysis of the bundled sample DPR. " + (
        "AI explanations were generated for the top observations (Gemini)."
        if ai
        else "Rules-only: no AI call was made for this snapshot; all findings come from the deterministic checks."
    )

    def finish(r: dict, rid_: str, title: str, extra: str) -> None:
        r.update(
            {
                "id": rid_,
                "pinned": True,
                "showcase": True,
                "showcase_version": VERSION,
                "showcase_title": title,
                "showcase_note": note + extra,
                "ai": {"used": ai, "mode": "gemini" if ai else "rules-only"},
                "ai_state_at_run": "ok" if ai else "off",
                "owner": "",
                "owner_key": "",
            }
        )
        for s in r.get("support", []):
            # the API no longer exposes server paths, so map the bundled demo files by category
            s["path"] = "demo:" + {cat: fn for cat, _label, fn in SUPPORT_FILES}.get(s.get("category"), "")
        (HERE / ("sample_full.json" if rid_.endswith("01") else "sample_workflow.json")).write_text(
            json.dumps(r, indent=1), encoding="utf-8"
        )

    snap1 = json.loads(json.dumps(run))
    finish(snap1, "0a11ca5e01", "Sample DPR - full analysis (saved)", "")

    # snapshot 2: simulated officer workflow up to the final authority
    H = lambda oid, name: {"X-Officer": oid, "X-Officer-Name": name}
    l1, l2 = H("piu-manager", "Demo Officer L1"), H("ro-regional-officer-cgm-gm", "Demo Officer L2")
    fs = run["findings"]
    crit = [f["id"] for f in fs if f["severity"] == "Critical"]
    minor = [f["id"] for f in fs if f["severity"] in ("Minor", "Advisory")][:6]
    c.post(
        f"/api/runs/{rid}/findings/bulk",
        headers=l1,
        json={"ids": crit, "decision": "accept", "note": "Confirmed on the cited page."},
    )
    c.post(
        f"/api/runs/{rid}/findings/bulk",
        headers=l1,
        json={
            "ids": minor[:3],
            "decision": "dismiss",
            "note": "Presentation point; no impact on the sanctioned basis.",
        },
    )
    if len(crit) > 1:
        c.patch(
            f"/api/runs/{rid}/findings/{crit[0]}",
            headers=l1,
            json={"escalate": True, "note": "Cost basis - needs technical review."},
        )
    c.post(
        f"/api/runs/{rid}/approval/forward",
        headers=l1,
        json={"note": "Scrutiny complete: Criticals confirmed, presentation points dismissed."},
    )
    c.post(
        f"/api/runs/{rid}/approval/forward",
        headers=l2,
        json={"note": "Technical review: schedule and structure mismatches verified."},
    )
    run2 = c.get(f"/api/runs/{rid}", headers=l1).json
    run2.pop("verdict", None)
    finish(
        run2,
        "0a11ca5e02",
        "Sample DPR - officer workflow in progress (saved)",
        " Officer decisions and hand-offs in this snapshot are SIMULATED for demonstration.",
    )
    print("written", [p.name for p in HERE.glob("*.json")])


if __name__ == "__main__":
    main()
