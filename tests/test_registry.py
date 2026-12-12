"""Unit tests for :mod:`server.registry` (structures register and review-quality panel).

@module   tests.test_registry
@layer    api
@stability stable
"""

from server import registry
from server.api.reports import extractions


def test_structures_register_merges_documents(demo_run, demo_rid):
    S = registry.build_structures(demo_run, extractions(demo_rid))
    assert S["summary"]["total"] == len(S["structures"]) > 0
    assert S["summary"]["differs"] >= 1 and S["summary"]["partial"] >= 1  # planted mismatches
    ch = [s["ch_m"] for s in S["structures"]]
    assert ch == sorted(ch)
    assert {"type", "chainage", "status", "sources"} <= set(S["structures"][0])


def test_quality_benchmark_finds_all_planted_defects(demo_run, demo_rid):
    S = registry.build_structures(demo_run, extractions(demo_rid))
    Q = registry.build_quality(demo_run, S)
    assert Q["benchmark"]["found"] == Q["benchmark"]["total"] == 11
    assert Q["evidence_rate"] == 100 and Q["total"] == len(demo_run["findings"])


def test_quality_without_benchmark_for_other_runs():
    run = {"findings": [{"id": "1", "evidence": [], "confidence": 0.9}], "docs": [{"name": "x.pdf"}]}
    Q = registry.build_quality(run)
    assert Q["benchmark"] is None and Q["evidence_rate"] == 0 and Q["confidence"]["high"] == 1


def test_locate_prefers_the_row_that_holds_the_quote():
    """A one-token fragment ("14+200") must not outrank the full table row that contains the quote."""
    from server.verify.common import locate

    doc = {"pages": [{"w": 600, "h": 800, "lines": [
        {"t": "14+200", "b": [96, 168, 128, 178]},
        {"t": "1 cum 120000 250 30000000", "b": [65, 159, 530, 169]},
        {"t": "2 Granular sub-base, Km 14+200 to 18+600 cum 45000 1800 85000000", "b": [65, 186, 530, 195]},
    ]}]}
    hit = locate(doc, 1, "2 | Granular sub-base, Km 14+200 to 18+600 | cum | 45000 | 1800 | 85000000")
    assert hit["box"] == [65, 186, 530, 195]
    assert locate(doc, 1, "unrelated words entirely") is None


def test_sample_is_scored_whatever_its_display_name(client):
    """The benchmark must not depend on the DPR's display name (a renamed upload of the sample is still scored)."""
    from tests.conftest import make_demo_run

    rid = make_demo_run(client)
    b = client.get(f"/api/runs/{rid}/quality").json["benchmark"]
    assert b["total"] == 11 and b["found"] == 11 and b["extended_total"] == 23
    assert b["extended_found"] >= 18 and len(b["known_misses"]) == 3
