"""Provenance wording and the public origin: chips, exports, printouts, public pages, link tags, absolute URLs.

@module   tests.test_provenance
@layer    api
@stability stable
"""

from __future__ import annotations

import io
import json
import re
import zipfile

import openpyxl
import pytest

from server import config, origin, provenance, ratelimit, reviews
from tests.test_v2_reviews import evaluator

FULL = "Reference analysis, prepared offline with AI assistance and checked against the source pages; for officer review."


@pytest.fixture(autouse=True)
def real_auth(monkeypatch):
    monkeypatch.setenv("DRISHTI_ALLOW_HEADER_AUTH", "0")
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()


@pytest.fixture()
def sample(client):
    return evaluator(client, "d1" * 16)


def _engine_run():
    f = lambda i, tags, desc: {"id": f"F{i:04d}", "check": "x.y", "category": "Cost", "severity": "Minor", "title": "T", "description": desc, "evidence": [],
                               "tags": tags, "action": "", "confidence": 0.4}
    return {"id": "r1", "schema": "engine", "docs": [], "findings": [
        f(1, [], "Plain."), f(2, ["needs-officer-check"], "Plain. Needs officer check: the table block may be mis-read."),
        {**f(3, ["needs-officer-check"], "x"), "weak_reason": "stored reason"}]}


def test_engine_findings_are_machine_findings_and_weak_ones_carry_their_reason():
    obs = reviews.observations(_engine_run())
    p = {o["id"]: o["provenance"] for o in obs}
    assert p["F0001"]["kind"] == "machine" and p["F0001"]["chip"] == "Machine finding, for officer review" and not p["F0001"]["needs_check"]
    assert p["F0002"]["needs_check"] and p["F0002"]["reason"] == "the table block may be mis-read."
    assert p["F0003"]["reason"] == "stored reason"


def test_sample_observations_are_reference_analysis(client, sample):
    h, sid = sample
    b = client.get(f"/api/v2/reviews/{sid}", headers=h).json
    rows = b["observations"]
    assert rows and all(o["provenance"]["kind"] == "reference" and o["provenance"]["chip"] == "Reference analysis, for officer review" for o in rows)


def test_exports_and_printouts_carry_the_provenance(client, sample):
    h, sid = sample
    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"/api/v2/reviews/{sid}/export/observations.xlsx", headers=h).data))
    head = [c.value for c in wb["Observations"][1]]
    assert {"Origin", "Value extracted", "Quote"} <= set(head)
    assert wb["Observations"].cell(2, head.index("Origin") + 1).value == "Reference analysis, for officer review"
    about = {r[0]: r[1] for r in wb["About"].iter_rows(min_row=2, values_only=True)}
    assert about["Provenance"] == FULL
    reg = openpyxl.load_workbook(io.BytesIO(client.get(f"/api/v2/reviews/{sid}/export/register.xlsx", headers=h).data))
    assert {r[0]: r[1] for r in reg["About"].iter_rows(min_row=2, values_only=True)}["Provenance"] == FULL
    kml = zipfile.ZipFile(io.BytesIO(client.get(f"/api/v2/reviews/{sid}/export/corridor.kmz", headers=h).data)).read("doc.kml").decode()
    assert "prepared offline with AI assistance" in kml and "Reference analysis, for officer review." in kml
    page = client.get(f"/api/v2/reviews/{sid}/print/review-summary", headers=h).get_data(as_text=True)
    assert "Reference analysis, for officer review." in page and "<svg" in page


def test_public_pages_and_summary_state_the_provenance(anon_client):
    assert anon_client.get("/api/v2/evaluator/summary").json["provenance"] == FULL
    assert FULL in anon_client.get("/guide").get_data(as_text=True)
    assert FULL in anon_client.get("/llms.txt").get_data(as_text=True)
    assert provenance.FULL == FULL


def test_ui_strings_match_the_server_constants():
    s = open(config.ROOT / "ui/src/features/review/strings.js", encoding="utf-8").read()
    for pid, text in (("PRV-01", provenance.CHIP["reference"]), ("PRV-02", provenance.CHIP["machine"]), ("PRV-03", provenance.CHECK_CHIP)):
        assert re.search(rf'"{pid}": \{{ en: "{re.escape(text)}"', s), pid
    assert FULL in open(config.ROOT / "ui/src/features/info/strings.js", encoding="utf-8").read()


# ------------------------------------------------------------------------------------------------ links, tags, origin


def test_head_tags_on_shell_guide_and_404(anon_client, monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://drishti.example.org/")
    for path in ("/", "/guide", "/help", "/no-such-page"):
        t = anon_client.get(path).get_data(as_text=True)
        assert 'property="og:image" content="https://drishti.example.org/og-image.png"' in t, path
        assert 'name="twitter:image"' in t and 'rel="manifest" href="/site.webmanifest"' in t and 'rel="apple-touch-icon"' in t, path
        assert t.count('property="og:image"') == 1 and t.count('rel="manifest"') == 1, path
    assert 'content="https://drishti.example.org/guide"' in anon_client.get("/guide").get_data(as_text=True)


def test_public_base_url_is_used_for_every_absolute_url(anon_client, monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "https://drishti.example.org")
    assert "https://drishti.example.org/sitemap.xml" in anon_client.get("/robots.txt").get_data(as_text=True)
    assert "<loc>https://drishti.example.org/guide</loc>" in anon_client.get("/sitemap.xml").get_data(as_text=True)
    assert "(https://drishti.example.org/evaluate)" in anon_client.get("/llms.txt").get_data(as_text=True)


def test_invalid_public_base_url_is_ignored(anon_client, monkeypatch):
    monkeypatch.setenv("PUBLIC_BASE_URL", "javascript:alert(1)")
    assert origin.configured() is None
    assert "javascript:" not in anon_client.get("/sitemap.xml").get_data(as_text=True)


def test_forwarded_headers_count_only_from_the_loopback_proxy_when_trusted(anon_client, monkeypatch):
    monkeypatch.delenv("PUBLIC_BASE_URL", raising=False)
    fwd = {"X-Forwarded-Proto": "https", "X-Forwarded-Host": "drishti.example.org"}
    env = lambda addr: {"REMOTE_ADDR": addr}
    # not trusted by default
    assert "https://drishti.example.org" not in anon_client.get("/sitemap.xml", headers=fwd, environ_overrides=env("127.0.0.1")).get_data(as_text=True)
    monkeypatch.setenv("DRISHTI_TRUST_PROXY", "1")
    assert "<loc>https://drishti.example.org/guide</loc>" in anon_client.get("/sitemap.xml", headers=fwd, environ_overrides=env("127.0.0.1")).get_data(as_text=True)
    # a spoofed header from any other address is ignored
    spoof = anon_client.get("/sitemap.xml", headers=fwd, environ_overrides=env("203.0.113.9")).get_data(as_text=True)
    assert "drishti.example.org" not in spoof and "<loc>http" in spoof
    # no header: the request's own origin
    plain = anon_client.get("/sitemap.xml", environ_overrides=env("127.0.0.1")).get_data(as_text=True)
    assert "<loc>http://localhost/guide</loc>" in plain
    # a malformed forwarded host is not echoed
    bad = anon_client.get("/sitemap.xml", headers={"X-Forwarded-Proto": "https", "X-Forwarded-Host": "evil.example/<x>"}, environ_overrides=env("127.0.0.1")).get_data(as_text=True)
    assert "<x>" not in bad and "evil.example" not in bad


def test_manifest_is_valid_and_its_icons_exist():
    m = json.loads((config.ROOT / "ui/src/site.webmanifest").read_text(encoding="utf-8"))
    assert m["name"] == "DPR Drishti" and m["theme_color"] == "#0B5C8E" and m["background_color"].lower() == "#ffffff"
    assert {i["purpose"] for i in m["icons"]} == {"any", "maskable"}
    for i in m["icons"]:
        assert (config.ROOT / "ui/src/brand" / i["src"].lstrip("/")).exists(), i
