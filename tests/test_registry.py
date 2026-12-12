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
