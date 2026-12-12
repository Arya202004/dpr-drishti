"""Consistency checks on a real (sample) run: ids, evidence references, ranges and approval-log integrity.

@module   tests.test_consistency
@layer    api
@stability stable
"""

from server import approval
from tests.conftest import HEADERS_L1

SEVERITIES = {"Critical", "Major", "Minor", "Advisory", "Info"}


def test_finding_ids_are_unique_and_severities_valid(demo_run):
    ids = [f["id"] for f in demo_run["findings"]]
    assert len(ids) == len(set(ids))
    assert {f["severity"] for f in demo_run["findings"]} <= SEVERITIES


def test_every_evidence_item_references_a_known_document(demo_run):
    known = {d["id"] for d in demo_run["docs"]}
    for f in demo_run["findings"]:
        assert f["evidence"], f["id"]  # no claim without evidence
        for e in f["evidence"]:
            assert e["docid"] in known or e["docid"] == "baseline"  # "baseline" = built-in IRC/MoRTH reference
            assert e["page"] is None or e["page"] >= 1


def test_stats_match_findings(demo_run):
    assert demo_run["stats"]["total"] == len(demo_run["findings"])
    assert sum(demo_run["stats"]["by_severity"].values()) == len(demo_run["findings"])


def test_confidence_between_zero_and_one(demo_run):
    assert all(0 <= (f.get("confidence") or 0) <= 1 for f in demo_run["findings"])


def test_demo_run_is_rules_only(demo_run):
    from server.history import ai_used

    assert ai_used(demo_run) is False


def test_approval_log_chain_verifies_and_detects_tampering(client, fresh_rid):
    crit = [f["id"] for f in client.get(f"/api/runs/{fresh_rid}").json["findings"] if f["severity"] == "Critical"]
    client.post(f"/api/runs/{fresh_rid}/findings/bulk", headers=HEADERS_L1, json={"ids": crit, "decision": "accept"})
    r = client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L1, json={"note": "ok"})
    assert r.status_code == 200
    run = client.get(f"/api/runs/{fresh_rid}").json
    v = approval.verify_log(run)
    assert v["ok"] is True and v["entries"] == 1 and v["status"] == "verified"
    run["approval"]["log"][0]["comment"] = "edited afterwards"
    assert approval.verify_log(run)["ok"] is False
