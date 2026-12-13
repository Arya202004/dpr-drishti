"""v2 foundation: roles and permissions, review record (trail), importer counts, SourceRefs, evaluator sample, grades.

@module   tests.test_v2_reviews
@layer    api
@stability stable

Real bearer tokens are used (header identity off). The NH-753B showcase is installed by ``create_app()``; every test
that changes anything works on an evaluator's own copy or on an engine run owned by the test visitor.
"""

from __future__ import annotations

import json
import pathlib

import pytest

from server import access, config, dataset, ratelimit, reviews, roles, severity, sourceref, trail
from server.showcase import import_analysis
from tests.conftest import token_headers

ROOT = pathlib.Path(__file__).resolve().parent.parent
FA_PATH = ROOT / "data" / "nh753b" / "FINAL_ANALYSIS.json"
SID = import_analysis.SHOWCASE_ID


@pytest.fixture(autouse=True)
def real_auth(monkeypatch):
    monkeypatch.setenv("DRISHTI_ALLOW_HEADER_AUTH", "0")
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()
    yield
    ratelimit.reset()


@pytest.fixture(scope="module")
def fa():
    return json.loads(FA_PATH.read_text(encoding="utf-8"))


def evaluator(client, visitor="e0" * 16, act=None):
    r = client.post("/api/login", json={"id": "evaluator", "visitor": visitor, **({"act": act} if act else {})})
    assert r.status_code == 200, r.json
    return {"Authorization": "Bearer " + r.json["token"]}, r.json["sample"]["review_id"]


def act_as(client, h, role):
    r = client.post("/api/v2/act-as", headers=h, json={"role": role})
    assert r.status_code == 200, r.json
    return {"Authorization": "Bearer " + r.json["token"]}


# ------------------------------------------------------------------ importer
def test_importer_counts_equal_final_analysis(fa):
    run = import_analysis.build(fa)
    obs = reviews.observations(run)
    c = reviews.counts(run, obs)
    assert c["observations"] == fa["summary"]["final_findings"] == len(fa["findings"])
    assert c["by_grade"] == fa["summary"]["by_grade"]
    assert c["by_category"] == fa["summary"]["by_category"]
    assert c["structures"] == fa["summary"]["structures"]
    assert c["structure_states"] == fa["summary"]["structure_states"]
    assert c["documents"] == len(fa["documents"])
    assert c["not_checked"] == len(fa["not_checked"]) and c["checked_and_ok"] == len(fa["checked_and_ok"])
    assert sum(len(o["refs"]) for o in obs) == fa["summary"]["evidence_items"]
    assert run["method"]["kind"] == "analyst-verified review"
    assert all(o["language_model"] is False for o in obs)
    assert run["alignment"] is None  # alignment only when given; the shipped file includes it
    assert run["trail"] == [] and run["workflow"] is None  # reading and counting never write to the record


def test_shipped_showcase_matches_the_importer(fa):
    shipped = json.loads((ROOT / "server" / "showcase" / "nh753b.json").read_text(encoding="utf-8"))
    al = json.loads((FA_PATH.parent / "alignment_nh753b.geojson").read_text(encoding="utf-8"))
    rebuilt = import_analysis.build(fa, al)
    assert [o["id"] for o in shipped["observations"]] == [o["id"] for o in rebuilt["observations"]]
    assert {k for k in shipped["refs"] if k.startswith("r_")} == set(rebuilt["refs"]) and shipped["alignment"]["features"]
    assert "counts" not in shipped and "summary" not in shipped  # counts are computed, never stored


def test_every_evidence_item_has_a_curated_meaningful_label(fa):
    labels = import_analysis.load_labels(FA_PATH)
    keys = [f"{f['id']}#{i}" for f in fa["findings"] for i in range(1, len(f["evidence"]) + 1)]
    assert sorted(labels) == sorted(keys)  # the analyst map covers every evidence item, nothing else
    shipped = json.loads((ROOT / "server" / "showcase" / "nh753b.json").read_text(encoding="utf-8"))
    for o in shipped["observations"]:
        for r in o["refs"]:
            lab = r.get("evidence_label") or ""
            assert lab.strip() and not import_analysis._NUMERIC.match(lab), (o["id"], r["ref_id"], lab)
            assert lab != r.get("quote_as_cited") and lab != r["label"]  # never a raw fragment or the source link
    assert import_analysis.evidence_label({"value": "92", "doc_label": "DPR"}) == "Value as printed, DPR"
    assert import_analysis.evidence_label({"value": "68.222 ha private land", "doc_label": "BOQ", "locator": {"sheet": "Forest-LA"}}) == "Private land, Forest-LA sheet"


def test_observation_placement_is_one_sourced_field(fa):
    shipped = json.loads((ROOT / "server" / "showcase" / "nh753b.json").read_text(encoding="utf-8"))
    placed = [o for o in shipped["observations"] if o.get("chainage")]
    assert placed, "the showcase places at least one observation"
    for o in placed:
        ch = o["chainage"]
        ref = next(r for r in o["refs"] if r["ref_id"] == ch["ref"])  # the pin's SourceRef is one of its evidence refs
        km = f"{ch['design_m'] // 1000}+{ch['design_m'] % 1000:03d}"
        assert km in ref["quote"] and ch["label"].startswith(f"Km {km}") and ch["basis"].startswith("Stated in")
    assert "obs_ch" not in shipped["corridor"]  # no second derivation for the corridor


def test_an_owned_copy_is_never_rewritten_on_read(client):
    from server.api.state import load_run, run_lock, save_run

    h, rid = evaluator(client, visitor="e7" * 16)
    with run_lock(rid):
        run = load_run(rid)
        run["content_version"] = 1
        run["observations"][0]["chainage"] = None
        save_run(rid, run)
    path = config.STORE / "runs" / f"{rid}.json"
    before = path.read_bytes()
    fresh = client.get(f"/api/v2/reviews/{rid}", headers=h).json
    assert path.read_bytes() == before and fresh["observations"][0]["chainage"] is None


def test_every_source_ref_is_resolvable(fa):
    run = import_analysis.build(fa)
    docs = {d["id"] for d in run["documents"]}
    problems = []
    for o in run["observations"]:
        for r in o["refs"]:
            if r["doc_id"] not in docs or sourceref.resolvable(r):
                problems.append((o["id"], r["ref_id"], sourceref.resolvable(r)))
            assert r["label"] and r["aria"] and " - " in r["label"]
    assert problems == []
    for f in run["facts"]:
        assert f["refs"], f["key"]  # R-SRC: no fact without a source
    for s in run["structures"]:
        for src in s["sources"]:
            assert src["ref"]["doc_id"] in docs and src["ref"]["label"]


def test_source_ref_labels_follow_the_copy_deck():
    docs = {"d_dpr": {"label": "DPR", "name": "NH 753B Draft DPR (Main Report)-R1.pdf", "kind": "pdf"},
            "d_boq": {"label": "BOQ", "name": "Cost.xlsx", "kind": "xlsx"},
            "d_ppt": {"label": "PPT", "name": "PATSC.pptx", "kind": "pptx"},
            "d_kmz": {"label": "KMZ", "name": "a.kmz", "kind": "kmz"}}
    assert sourceref.make({"doc_id": "d_dpr", "page": 45}, docs, "r")["label"] == "DPR - page 45"
    assert sourceref.make({"doc_id": "d_dpr", "page": 45}, docs, "r")["aria"] == "Open NH 753B Draft DPR (Main Report)-R1.pdf, page 45"
    assert sourceref.make({"doc_id": "d_boq", "locator": {"sheet": "Grade Separator", "range": "B11:G11"}}, docs, "r")["label"] == "BOQ - sheet Grade Separator, cells B11 to G11"
    assert sourceref.make({"doc_id": "d_boq", "locator": {"sheet": "RECAP (HAM)", "range": "C21"}}, docs, "r")["label"] == "BOQ - sheet RECAP (HAM), cell C21"
    assert sourceref.make({"doc_id": "d_ppt", "page": 1}, docs, "r")["label"] == "PPT - slide 1"
    assert sourceref.make({"doc_id": "d_kmz", "locator": {"chainage": "117+300"}}, docs, "r")["label"] == "KMZ - point Km 117+300"


# ------------------------------------------------------------------ showcase: read only, record check, public read
def test_showcase_is_signed_in_read_only_and_passes_its_record_check(client, anon_client):
    assert anon_client.get(f"/api/v2/reviews/{SID}").status_code == 401
    h = token_headers(anon_client, "piu-pd", "K. Patel", "ab" * 16)
    v = anon_client.get(f"/api/v2/reviews/{SID}", headers=h).json
    assert v["showcase"] is True and v["record_check"]["ok"] is True and v["record_check"]["entries"] >= 1
    assert v["counts"]["observations"] == len(v["observations"]) == 87
    oid = v["observations"][0]["id"]
    r = anon_client.post(f"/api/v2/reviews/{SID}/observations/{oid}/decision", headers=h, json={"action": "accept"})
    assert r.status_code == 403 and r.json["code"] == "read_only"
    assert anon_client.delete(f"/api/runs/{SID}", headers=h).status_code == 403
    assert anon_client.get(f"/api/runs/{SID}", headers=h).status_code == 404  # legacy routes do not read v2 reviews
    assert all(i["id"] != SID for i in anon_client.get("/api/v2/reviews?view=all", headers=h).json["items"])


def test_showcase_signed_on_another_machine_is_reinstalled_not_reported_tampered(tmp_path, monkeypatch):
    """AUDIT problem 3: a store copy whose record fails the check is re-installed from the shipped file."""
    from server import showcase

    monkeypatch.setattr(config, "STORE", tmp_path)
    (tmp_path / "runs").mkdir()
    assert showcase.install() == [SID]
    p = tmp_path / "runs" / f"{SID}.json"
    run = json.loads(p.read_text(encoding="utf-8"))
    run["trail"][0]["who"]["name"] = "Edited"  # simulate a copy signed elsewhere / edited
    p.write_text(json.dumps(run), encoding="utf-8")
    assert trail.verify(json.loads(p.read_text(encoding="utf-8")))["ok"] is False
    assert showcase.install() == [SID]
    assert trail.verify(json.loads(p.read_text(encoding="utf-8")))["ok"] is True
    assert showcase.install() == []


# ------------------------------------------------------------------ trail
def test_trail_is_append_only_chained_and_detects_edits_removals_and_reorders():
    run = {"id": "abc123def0", "trail": []}
    who = trail.who_of({"id": "piu-pd"}, "K. Patel", "k" * 32)
    for i in range(4):
        trail.append(run, "comment", who, after={"text": f"r{i}"})
    assert trail.verify(run)["ok"] and [e["seq"] for e in run["trail"]] == [1, 2, 3, 4]
    e = run["trail"][0]
    assert e["at_utc"].endswith("Z") and e["at_ist"].endswith("+05:30") and e["who"]["login"] != "k" * 32
    assert e["who"]["role_title"] == "Project Director" and e["who"]["office"] == "PIU" and e["who"]["level"] == 1
    edited = json.loads(json.dumps(run))
    edited["trail"][1]["after"]["text"] = "changed"
    assert trail.verify(edited) == {**trail.verify(edited), "ok": False, "broken_at": 2}
    cut = json.loads(json.dumps(run))
    cut["trail"].pop()
    assert trail.verify(cut)["ok"] is False
    swapped = json.loads(json.dumps(run))
    swapped["trail"][1], swapped["trail"][2] = swapped["trail"][2], swapped["trail"][1]
    assert trail.verify(swapped)["ok"] is False
    assert "IST" in trail.public(run["trail"][0])["at"] and trail.public(run["trail"][0])["sentence"].startswith(trail.fmt_ist(e["at_utc"]))


def test_trail_filters():
    run = {"id": "abc123def1", "trail": []}
    pd = trail.who_of({"id": "piu-pd"}, "K. Patel")
    ro = trail.who_of({"id": "ro-ro"}, "S. Iyer")
    trail.append(run, "accept", pd, on={"object_type": "observation", "object_id": "F-01"})
    trail.append(run, "comment", ro, on={"object_type": "observation", "object_id": "F-01"})
    trail.append(run, "forward", pd)
    assert len(trail.select(run["trail"], observation="F-01")) == 2
    assert [e["what"] for e in trail.select(run["trail"], decisions_only=True)] == ["accept", "forward"]
    assert len(trail.select(run["trail"], role="ro-ro")) == 1 and len(trail.select(run["trail"], level=1)) == 2
    assert len(trail.select(run["trail"], what=["forward"])) == 1 and len(trail.select(run["trail"], person="patel")) == 2
    with pytest.raises(ValueError):
        trail.append(run, "made_up", pd)


# ------------------------------------------------------------------ permission matrix
@pytest.mark.parametrize(
    "role,action,allowed",
    [
        ("piu-to", "decide", False), ("piu-to", "propose", True), ("piu-to", "forward", False), ("piu-to", "put_up", True),
        ("piu-pd", "decide", True), ("piu-pd", "forward", True), ("piu-pd", "regrade", True), ("piu-pd", "return_to_level", False),
        ("ro-ja", "decide", True), ("ro-ja", "forward", False), ("ro-ro", "countersign", True),
        ("hq-de", "forward", False), ("hq-de", "put_up", True), ("hq-td", "put_up", True), ("hq-td", "recommend", False),
        ("ext-prc", "decide", False), ("ext-prc", "regrade", False), ("ext-prc", "remark", True), ("ext-rsc", "raise_observation", True),
        ("l4-member", "recommend", True), ("l4-secy", "recommend", False), ("l4-secy", "record_outcome", True),
        ("l4-fin", "decide", False), ("l4-advisor", "remark", True), ("chairman", "decide", False), ("chairman", "reserved_decision", True),
        ("admin", "view", False), ("admin", "administer", True),
    ],
)
def test_permission_matrix(role, action, allowed):
    assert roles.can(role, action) is allowed
    if not allowed:
        with pytest.raises(roles.PermissionDenied):
            roles.check(role, action)


def test_level_and_scope_gates():
    with pytest.raises(roles.PermissionDenied) as e:
        roles.check("ro-ro", "decide", review_level=1)
    assert e.value.code == "wrong_level" and "Level 1 - PIU scrutiny" in e.value.message
    roles.check("ro-ro", "decide", review_level=1, level_waived=True)
    with pytest.raises(roles.PermissionDenied) as e:
        roles.check("ro-ja", "decide", review_level=2, observation={"volumes": []})
    assert e.value.code == "out_of_scope"
    roles.check("ro-ja", "decide", review_level=2, observation={"volumes": ["environment"]})
    with pytest.raises(roles.PermissionDenied):
        roles.check("piu-pd", "forward", review_level=1, closed=True)
    assert roles.appraisal_authority(790.08)["authority"] == "CGM(T)"


def test_level_titles_follow_nhai_and_no_retired_names():
    cat = roles.catalogue()
    assert [l["label"] for l in cat["levels"]] == ["Level 1 - PIU scrutiny", "Level 2 - RO vetting", "Level 3 - HQ technical scrutiny", "Level 4 - Appraisal desk"]
    text = json.dumps(cat)
    for banned in ("Scrutiny desk", "Sanction console", "Final Sanction", "Decision brief", "Specialized Audit"):
        assert banned not in text


def test_api_enforces_roles_on_engine_runs(client):
    """The legacy decision route refuses the PIU Technical Officer (proposes only) and roles at other levels."""
    from tests.conftest import make_demo_run

    pd = token_headers(client, "piu-pd", "K. Patel", "a7" * 16)
    to = token_headers(client, "piu-to", "R. Verma", "a7" * 16)
    rid = make_demo_run(client, pd)
    fid = next(f["id"] for f in client.get(f"/api/runs/{rid}", headers=pd).json["findings"] if f["severity"] == "Minor")
    r = client.patch(f"/api/runs/{rid}/findings/{fid}", headers=to, json={"decision": "accept"})
    assert r.status_code == 403 and r.json["code"] == "forbidden"
    assert client.post(f"/api/runs/{rid}/approval/forward", headers=to, json={"note": "n"}).status_code == 400  # wrong_role
    assert client.patch(f"/api/runs/{rid}/findings/{fid}", headers=pd, json={"decision": "accept"}).status_code == 200
    hist = client.get(f"/api/v2/reviews/{rid}/history?observation={fid}", headers=pd).json
    assert [e["what"] for e in hist["events"]] == ["accept"] and hist["record_check"]["ok"]
    # an engine run reads through the v2 API with grade, basis and refs mapped
    v = client.get(f"/api/v2/reviews/{rid}", headers=pd).json
    assert v["schema"] == "engine" and v["observations"] and all(o["grade"]["basis"] for o in v["observations"])
    assert any(o["refs"] for o in v["observations"])


# ------------------------------------------------------------------ evaluator sample: copy, reset, full flow
def test_evaluator_gets_an_own_copy_once_and_can_reset_it(client, anon_client):
    h, sid = evaluator(client, "e1" * 16)
    h2, sid2 = evaluator(client, "e1" * 16)
    assert sid == sid2 and sid != SID
    other_h, other_sid = evaluator(client, "e2" * 16)
    assert other_sid != sid and client.get(f"/api/v2/reviews/{sid}", headers=other_h).status_code == 404
    assert anon_client.get(f"/api/v2/reviews/{sid}").status_code == 401
    inbox = client.get("/api/v2/reviews", headers=h).json
    assert [i["id"] for i in inbox["items"]] == [sid] and inbox["tiles"][0]["value"] == 1
    me = client.get("/api/v2/me", headers=h).json
    assert me["evaluator"] and me["act_as"] == "piu-pd" and me["sample_id"] == sid
    r = client.post("/api/v2/sample/reset", headers=h).json
    assert r["created"] is True and r["previous"] == sid and r["review_id"] != sid
    old = client.get(f"/api/v2/reviews/{sid}/history", headers=h).json
    assert [e["what"] for e in old["events"]][-2:] == ["sample_reset", "archived"]
    assert client.post("/api/v2/sample", headers=token_headers(client, "piu-pd", "K", "e3" * 16)).status_code == 403


def test_decisions_grades_and_movements_through_the_levels(client):
    h, sid = evaluator(client, "e4" * 16)
    base = f"/api/v2/reviews/{sid}"
    v = client.get(base, headers=h).json
    crit = [o["id"] for o in v["observations"] if o["grade"]["system"] == "Critical"]
    assert len(crit) == v["counts"]["by_grade"]["Critical"] == 3
    # dismiss needs a coded reason; accept is plain
    r = client.post(f"{base}/observations/{crit[0]}/decision", headers=h, json={"action": "dismiss"})
    assert r.status_code == 400 and r.json["code"] == "reason_code_required"
    assert client.post(f"{base}/observations/{crit[0]}/decision", headers=h, json={"action": "accept", "reason_code": "ACC-01", "reason_text": "Confirmed on the cited page."}).status_code == 200
    # re-grade: lowering a Critical needs 20 characters and stays provisional; system grade kept
    r = client.post(f"{base}/observations/{crit[1]}/grade", headers=h, json={"grade": "Major", "reason_code": "RGR-03", "reason_text": "see p.46"})
    assert r.status_code == 400 and r.json["code"] == "reason_too_short"
    r = client.post(f"{base}/observations/{crit[1]}/grade", headers=h, json={"grade": "Major", "reason_code": "RGR-03", "reason_text": "Resolved in the land table on page 46.", "dimension": "size"})
    assert r.status_code == 200 and r.json["event"]["after"]["provisional"] is True
    o = client.get(f"{base}/observations/{crit[1]}", headers=h).json
    assert o["grade"]["system"] == "Critical" and o["grade"]["display"] == "Major" and o["grade"]["gate"] == "Critical" and o["grade"]["provisional"]
    # forward is blocked: Criticals undecided, certificates missing, note missing
    r = client.post(f"{base}/movements", headers=h, json={"action": "forward"})
    assert r.status_code == 400 and r.json["code"] == "blocked"
    ids = {b["id"] for b in r.json["blockers"]}
    assert {"critical_decided", "cert_test_check_5pct", "cert_inspection_report", "note_written"} <= ids
    assert r.json["error"].startswith("Forward to Regional Office is not available:")
    for c in crit[1:]:
        assert client.post(f"{base}/observations/{c}/decision", headers=h, json={"action": "accept", "reason_code": "ACC-01", "reason_text": "Confirmed on the cited page."}).status_code == 200
    for kind in ("test_check_5pct", "inspection_report"):
        assert client.post(f"{base}/certificates", headers=h, json={"kind": kind, "date": "13 Dec 2026"}).status_code == 200
    page = client.get(f"{base}/decision", headers=h).json
    assert page["action"] == "forward" and all(row["done"] for row in page["checklist"] if row["blocking"] and row["id"] != "note_written")
    r = client.post(f"{base}/movements", headers=h, json={"action": "forward", "note": "Scrutiny done; check land figures."})
    assert r.status_code == 200 and r.json["event"]["to_whom"]["role_title"] == "Regional Officer"
    # now at Level 2: the PD can no longer decide; a Level 2 officer can, and countersigns the provisional grade
    assert client.post(f"{base}/observations/{crit[0]}/decision", headers=h, json={"action": "clear"}).status_code == 200  # evaluator waiver: still acts as PD
    ro = act_as(client, h, "ro-ro")
    v2 = client.get(base, headers=ro).json
    assert v2["position"]["level"] == 2 and v2["position"]["with_you"] is True
    assert client.post(f"{base}/observations/{crit[1]}/countersign", headers=ro, json={}).status_code == 200
    o = client.get(f"{base}/observations/{crit[1]}", headers=ro).json
    assert o["grade"]["provisional"] is False and o["grade"]["gate"] == "Major"
    assert [e["what"] for e in o["history"]] == ["grade_change", "accept", "countersign"]
    # return to Level 1 needs a coded reason
    assert client.post(f"{base}/movements", headers=ro, json={"action": "return_to_level", "note": "n"}).json["code"] == "reason_code_required"
    assert client.post(f"{base}/movements", headers=ro, json={"action": "return_to_level", "note": "Recheck land.", "reason_code": "RC-LAND-UTIL-TREE", "reason_text": "Land table differs."}).status_code == 200
    hist = client.get(f"{base}/history?decisions_only=1", headers=ro).json
    assert hist["record_check"]["ok"] and {"forward", "return_to_level", "certificate_recorded", "countersign"} <= {e["what"] for e in hist["events"]}


def test_pull_back_until_opened(client):
    h, sid = evaluator(client, "e5" * 16)
    base = f"/api/v2/reviews/{sid}"
    to = act_as(client, h, "piu-to")
    assert client.post(f"{base}/movements", headers=to, json={"action": "put_up", "note": "Proposals ready for the PD."}).status_code == 200
    sent = client.get("/api/v2/reviews?view=sent", headers=to).json  # the sample stays in the evaluator's inbox too
    assert client.post(f"{base}/pull-back", headers=to).status_code == 200
    assert client.post(f"{base}/pull-back", headers=to).status_code == 403  # nothing left to pull back
    assert sent["counts"]["all"] == 1


def test_piu_officer_proposes_and_external_reviewer_raises(client):
    h, sid = evaluator(client, "e6" * 16)
    base = f"/api/v2/reviews/{sid}"
    oid = client.get(base, headers=h).json["observations"][5]["id"]
    to = act_as(client, h, "piu-to")
    assert client.post(f"{base}/observations/{oid}/decision", headers=to, json={"action": "accept"}).status_code == 403
    assert client.post(f"{base}/observations/{oid}/proposal", headers=to, json={"decision": "accept", "reason_text": "Checked on site"}).status_code == 200
    o = client.get(f"{base}/observations/{oid}", headers=to).json
    assert o["status"]["code"] == "to_decide" and o["status"]["proposal"]["label"] == "Proposed by PIU officer"
    prc = act_as(client, h, "ext-prc")
    assert client.post(f"{base}/observations/{oid}/grade", headers=prc, json={"grade": "Minor", "reason_code": "RGR-01", "reason_text": "x" * 25}).status_code == 403
    r = client.post(f"{base}/observations", headers=prc, json={"title": "Drain outfall not shown", "doc_id": "d_dpr", "page": 30, "quote": "drain", "grade": "Minor"})
    assert r.status_code == 200 and r.json["observation"]["id"] == "OF-1" and r.json["observation"]["refs"][0]["label"] == "DPR - page 30"
    assert client.post(f"{base}/remarks", headers=prc, json={"text": "Peer review started."}).status_code == 200


def test_grade_rules_unit():
    assert severity.validate_regrade("Minor", "Critical", "RGR-05", "Impact is larger than the checks saw here.")["provisional"] is False
    with pytest.raises(severity.GradeError):
        severity.validate_regrade("Minor", "Critical", "RGR-05", "short")  # two steps needs 20 characters
    assert severity.validate_regrade("Minor", "Advisory", "RGR-06", "minor point")["provisional"] is False
    with pytest.raises(severity.GradeError):
        severity.validate_regrade("Major", "Major", "RGR-01", "x" * 30)
    with pytest.raises(severity.GradeError):
        severity.validate_dismiss("DIS-06", "too short")


# ------------------------------------------------------------------ dataset pages
needs_dataset = pytest.mark.skipif(dataset.root() is None, reason="NH-753B dataset folder not available")


@needs_dataset
def test_source_pages_are_served_with_highlight(anon_client):
    h = token_headers(anon_client, "piu-pd", "K. Patel", "ab" * 16)
    v = anon_client.get(f"/api/v2/reviews/{SID}", headers=h).json
    refs = [r for o in v["observations"] for r in o["refs"]]
    pdf = next(r for r in refs if r["kind"] == "pdf" and r["bbox"])
    r = anon_client.post("/api/page", headers=h, json={"docid": pdf["doc_id"], "page": pdf["page"], "width": 600, "boxes": [{"box": pdf["bbox"], "role": "quote"}]})
    assert r.status_code == 200 and r.mimetype == "image/png" and r.data[:4] == b"\x89PNG"
    x = next(r for r in refs if r["kind"] == "xlsx")
    cells = anon_client.post("/api/page/view", headers=h, json={"docid": x["doc_id"], **x["locator"]}).json
    assert cells["kind"] == "xlsx" and any(c["in_range"] for row in cells["rows"] for c in row["cells"])
    s = next(r for r in refs if r["kind"] == "pptx")
    slide = anon_client.post("/api/page/view", headers=h, json={"docid": s["doc_id"], "slide": s["locator"]["slide"]}).json
    assert slide["kind"] == "pptx" and slide["blocks"]
    km = anon_client.post("/api/page/view", headers=h, json={"docid": "d_kmz", "chainage": "117+300"}).json
    assert km["placemarks"][0]["name"] == "117+300" and km["placemarks"][0]["distance_m"] == 0
    assert anon_client.post("/api/page", headers=h, json={"docid": pdf["doc_id"], "page": 9999}).status_code == 400
    assert anon_client.post("/api/page/view", headers=h, json={"docid": "../etc/passwd"}).status_code == 404


def test_dataset_ids_never_map_to_request_paths():
    assert not dataset.known("../../secret") and dataset.path_of("unknown") is None
    assert dataset.chainage_m("Km 162+950") == 162950 and dataset.chainage_m("131.3") == 131300 and dataset.chainage_m("abc") is None
    assert dataset.parse_range("B5:J5") == (2, 5, 10, 5) and dataset.parse_range("C21") == (3, 21, 3, 21)


# ------------------------------------------------------------------ light theme only (R-DESIGN 1)
def test_no_dark_mode_or_theme_switch_remains():
    import re

    files = [p for p in (ROOT / "ui" / "src").rglob("*") if p.is_file() and "vendor" not in p.parts and p.suffix in (".js", ".jsx", ".css", ".html", ".md")]
    files += [ROOT / "ui" / "DESIGN.md", ROOT / "README.md", *(ROOT / "docs").glob("*.md")]
    banned = re.compile(r"\bdark\b|data-theme|prefers-color-scheme:\s*dark|theme-boot|setTheme|useTheme|CountUp|count-up", re.I)
    hits = [f"{p.relative_to(ROOT)}:{i}" for p in files for i, line in enumerate(p.read_text(encoding="utf-8", errors="ignore").splitlines(), 1) if banned.search(line)]
    assert hits == []
    assert not (ROOT / "ui" / "src" / "theme-boot.js").exists()
    tokens = (ROOT / "ui" / "src" / "styles" / "tokens.css").read_text(encoding="utf-8")
    assert "color-scheme: light" in tokens and "prefers-color-scheme" not in tokens
    css = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "ui" / "src" / "styles").glob("*.css"))
    assert "radial-gradient" not in css and "text-shadow" not in css  # no glow, no decorative gradients
