"""Approval workflow: queues per level, forward / return / conclude, conditions, briefs and audit timeline.

@module   tests.test_workflow
@layer    api
@stability stable
"""

from tests.conftest import HEADERS_L1, HEADERS_L2, HEADERS_L3, HEADERS_L4


def _accept_criticals(client, rid):
    run = client.get(f"/api/runs/{rid}").json
    ids = [f["id"] for f in run["findings"] if f["severity"] in ("Critical",)]
    for i in ids:  # Critical observations are decided one by one (batch accept is for Minor and Advisory only)
        assert client.patch(f"/api/runs/{rid}/findings/{i}", headers=HEADERS_L1, json={"decision": "accept"}).status_code == 200


def test_queue_lists_new_run_at_level_one(client, fresh_rid):
    q = client.get("/api/approval/queue?level=1").json
    item = next(i for i in q["items"] if i["run_id"] == fresh_rid)
    assert item["critical_open"] >= 1 and item["pct"] == 0
    assert all(i["run_id"] != fresh_rid for i in client.get("/api/approval/queue?level=2").json["items"])
    assert client.get("/api/approval/queue?level=9").status_code == 400


def test_forward_requires_note_and_decided_criticals(client, anon_client, fresh_rid):
    assert client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L1, json={}).status_code == 400
    r = client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L1, json={"note": "n"})
    assert r.status_code == 400 and "Critical" in r.json["error"]
    assert anon_client.post(f"/api/runs/{fresh_rid}/approval/forward", json={"note": "n"}).status_code == 401


def test_full_hand_off_with_conditions_and_audit(client, fresh_rid):
    _accept_criticals(client, fresh_rid)
    assert client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L1, json={"note": "scrutiny done"}).status_code == 200
    assert any(i["run_id"] == fresh_rid for i in client.get("/api/approval/queue?level=2").json["items"])
    # L2 returns with a reason, L1 gets it back
    assert client.post(f"/api/runs/{fresh_rid}/approval/return", headers=HEADERS_L2, json={}).status_code == 400
    assert client.post(f"/api/runs/{fresh_rid}/approval/return", headers=HEADERS_L2, json={"reason": "Check bridge chainage"}).status_code == 200
    q1 = client.get("/api/approval/queue?level=1").json["items"]
    back = next(i for i in q1 if i["run_id"] == fresh_rid)
    assert back["returned"]["reason"] == "Check bridge chainage"
    # forward again through L2 and L3
    client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L1, json={"note": "fixed"})
    assert client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L2, json={"note": "technically ok"}).status_code == 200
    assert client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L3, json={"note": "recommend sanction"}).status_code == 200
    # only the final authority concludes; conditions are mandatory for approve_with_conditions
    assert client.post(f"/api/runs/{fresh_rid}/approval/conclude", headers=HEADERS_L4, json={"decision": "approve_with_conditions"}).status_code == 400
    r = client.post(f"/api/runs/{fresh_rid}/approval/conclude", headers=HEADERS_L4, json={"decision": "approve_with_conditions", "conditions": ["Correct the design speed", "Resubmit the BOQ"], "comment": "Critical items accepted; sanction subject to the listed conditions."})
    assert r.status_code == 200 and r.json["approval"]["state"] == "approved"
    assert r.json["approval"]["conditions"] == ["Correct the design speed", "Resubmit the BOQ"]
    tl = client.get(f"/api/runs/{fresh_rid}/approval/timeline").json
    assert tl["log_integrity"]["ok"] is True and tl["log_integrity"]["entries"] == 6
    actions = [e["action"] for e in tl["events"] if e["type"] == "approval"]
    assert actions[:2] == ["approve", "return"] and actions[-1] == "approve"
    assert any(e["type"] == "decision" for e in tl["events"])


def test_only_level_four_can_conclude(client, fresh_rid):
    _accept_criticals(client, fresh_rid)
    client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L1, json={"note": "scrutiny done"})  # now routed to L2
    r = client.post(f"/api/runs/{fresh_rid}/approval/conclude", headers=HEADERS_L4, json={"decision": "reject", "comment": "no"})
    assert r.status_code == 400


def test_wrong_role_cannot_act(client, fresh_rid):
    # a run nobody has forwarded is invisible to other levels (404), not merely refused
    r = client.post(f"/api/runs/{fresh_rid}/approval", headers=HEADERS_L4, json={"stage": 0, "action": "recommend", "comment": "x"})
    assert r.status_code == 404
    _accept_criticals(client, fresh_rid)
    client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L1, json={"note": "scrutiny done"})
    # routed to level 2: the L2 officer can open it, but the approval rules still stop acting at a stage that is not theirs
    r = client.post(f"/api/runs/{fresh_rid}/approval", headers=HEADERS_L2, json={"stage": 0, "action": "recommend", "comment": "x"})
    assert r.status_code == 400 and "current stage" in r.json["error"]


def test_legacy_approval_endpoint_still_works(client, fresh_rid):
    g = client.get(f"/api/runs/{fresh_rid}/approval").json
    assert g["stages"][0]["id"] == "piu" and g["approval"]["state"] == "in_progress"
    r = client.post(f"/api/runs/{fresh_rid}/approval", headers=HEADERS_L1, json={"stage": 0, "action": "recommend", "comment": "looks fine"})
    assert r.status_code == 200 and r.json["approval"]["log"][-1]["action"] == "recommend"


def test_briefs_differ_per_level(client, fresh_rid):
    b = {n: client.get(f"/api/runs/{fresh_rid}/approval/brief?level={n}").json for n in (1, 2, 3, 4)}
    assert [b[n]["title"] for n in b] == ["Scrutiny desk", "Technical review", "Decision brief", "Sanction console"]
    assert b[1]["triage"] and b[1]["forward"]["to_level"] == 2 and b[1]["meter"]["total"] > 0
    assert b[2]["review_items"] and "l1_decisions" in b[2]
    assert b[3]["top_risks"] and b[3]["charts"]["severity"] and b[3]["checklist"]
    assert len(b[4]["key_figures"]) == 5 and b[4]["risk_register"] and b[4]["log_integrity"]["ok"]
    assert client.get(f"/api/runs/{fresh_rid}/approval/brief?level=7").status_code == 400


def test_escalation_and_dismissed_critical_reach_level_two(client, fresh_rid):
    run = client.get(f"/api/runs/{fresh_rid}").json
    crit = next(f["id"] for f in run["findings"] if f["severity"] == "Critical")
    minor = next(f["id"] for f in run["findings"] if f["severity"] == "Minor")
    client.patch(f"/api/runs/{fresh_rid}/findings/{crit}", headers=HEADERS_L1, json={"decision": "dismiss", "reason_code": "DIS-01", "note": "the check misread the page"})
    client.patch(f"/api/runs/{fresh_rid}/findings/{minor}", headers=HEADERS_L1, json={"escalate": True, "note": "please look"})
    items = {i["id"]: i for i in client.get(f"/api/runs/{fresh_rid}/approval/brief?level=2").json["review_items"]}
    assert "dismissed - second look" in items[crit]["why"]
    assert items[minor]["why"] == ["escalated by L1"] and items[minor]["escalation_note"] == "please look"
    f = next(x for x in client.get(f"/api/runs/{fresh_rid}").json["findings"] if x["id"] == minor)
    assert not f.get("decision")  # escalating must not decide the item


def test_changes_since(client, fresh_rid):
    import time

    t = time.time()
    time.sleep(1.1)
    client.post(f"/api/runs/{fresh_rid}/approval", headers=HEADERS_L1, json={"stage": 0, "action": "recommend", "comment": "note"})
    ch = client.get(f"/api/runs/{fresh_rid}/approval/brief?level=1&since={t}").json["changes"]
    assert ch["approvals"] == 1
    assert client.get(f"/api/runs/{fresh_rid}/approval/brief?level=1&since={time.time() + 100}").json["changes"]["approvals"] == 0


def test_handoff_notifies_next_level(client, fresh_rid):
    _accept_criticals(client, fresh_rid)
    client.post(f"/api/runs/{fresh_rid}/approval/forward", headers=HEADERS_L1, json={"note": "go"})
    n = client.get("/api/notifications", headers=HEADERS_L2).json["items"]
    assert any(i["run"] == fresh_rid and "now with Level 2 - RO vetting" in i["text"] for i in n)
