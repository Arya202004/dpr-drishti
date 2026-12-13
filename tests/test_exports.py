"""Print views and exports of the NH753B sample copy: headers and footers, workbooks, KMZ.

@module   tests.test_exports
@layer    api
@stability stable
"""

from __future__ import annotations

import io
import re
import zipfile

import openpyxl
import pytest

from server import config, ratelimit
from tests.conftest import token_headers
from tests.test_v2_reviews import act_as, evaluator


@pytest.fixture(autouse=True)
def real_auth(monkeypatch):
    monkeypatch.setenv("DRISHTI_ALLOW_HEADER_AUTH", "0")
    monkeypatch.setattr(config, "RATE_LIMIT_SCALE", 50.0)
    ratelimit.reset()


@pytest.fixture()
def sample(client):
    h, sid = evaluator(client, "c1" * 16)
    return h, sid


def test_observation_list_has_header_footer_and_every_row(client, sample):
    h, sid = sample
    r = client.get(f"/api/v2/reviews/{sid}/print/observation-list", headers=h)
    assert r.status_code == 200 and r.mimetype == "text/html" and r.headers["Cache-Control"] == "private, no-store"
    html = r.get_data(as_text=True)
    assert "DPR Drishti - Observation list" in html and "Printed by Evaluator" in html and "e-Office file: not entered" in html
    assert "Filters: none. Rows: 87 of 87." in html
    assert "Record check: " in html and "none altered" in html and "provisional" in html.lower()
    assert "@bottom-left" in html and "size: A4 landscape" in html
    assert html.count("<tr>") == 88
    f = client.get(f"/api/v2/reviews/{sid}/print/observation-list?grade=Critical", headers=h).get_data(as_text=True)
    assert "Filters: grade Critical. Rows: 3 of 87." in f


def test_other_printouts_and_unknown_artefact(client, sample):
    h, sid = sample
    for a, needle in (("decision-record", "7 Record check"), ("review-summary", "Facts found, with their sources"), ("decision-note", "DRAFT - NOT SENT")):
        r = client.get(f"/api/v2/reviews/{sid}/print/{a}", headers=h)
        assert r.status_code == 200 and needle in r.get_data(as_text=True), a
    assert "size: A4 portrait" in client.get(f"/api/v2/reviews/{sid}/print/decision-record", headers=h).get_data(as_text=True)
    assert client.get(f"/api/v2/reviews/{sid}/print/nope", headers=h).status_code == 404


def test_print_escapes_text(client, sample):
    h, sid = sample
    r = client.put(f"/api/v2/reviews/{sid}/draft-note", headers=h, json={"text": "<script>alert(1)</script>"})
    assert r.status_code == 200
    html = client.get(f"/api/v2/reviews/{sid}/print/decision-note", headers=h).get_data(as_text=True)
    assert "<script>alert" not in html and "&lt;script&gt;" in html


def test_observations_workbook_opens_and_every_row_has_a_document_and_page(client, sample):
    h, sid = sample
    r = client.get(f"/api/v2/reviews/{sid}/export/observations.xlsx", headers=h)
    assert r.status_code == 200 and "NH" in r.headers["Content-Disposition"] and r.headers["Cache-Control"] == "private, no-store"
    wb = openpyxl.load_workbook(io.BytesIO(r.data))
    assert wb.sheetnames == ["Observations", "About"]
    rows = list(wb["Observations"].iter_rows(values_only=True))
    head = rows[0]
    assert len(rows) == 88 and head[6] == "Document" and head[7] == "Page"
    assert all(x[6] for x in rows[1:])
    assert sum(1 for x in rows[1:] if x[1] == "Critical") == 3


def test_register_workbook_counts_215_structures(client, sample):
    h, sid = sample
    wb = openpyxl.load_workbook(io.BytesIO(client.get(f"/api/v2/reviews/{sid}/export/register.xlsx", headers=h).data))
    assert wb.sheetnames == ["Counts", "Structures", "About"]
    assert wb["Structures"].max_row == 216
    counts = {r[1]: r[2] for r in wb["Counts"].iter_rows(min_row=2, values_only=True)}
    assert counts["Structures"] == 215


def test_corridor_kmz_holds_only_sourced_positioned_items(client, sample):
    h, sid = sample
    r = client.get(f"/api/v2/reviews/{sid}/export/corridor.kmz", headers=h)
    assert r.status_code == 200
    kml = zipfile.ZipFile(io.BytesIO(r.data)).read("doc.kml").decode()
    n = kml.count("<Placemark>")
    assert n > 100 and re.search(r"<description>\d+ items with a source", kml)
    assert kml.count("Source: ") == n


def test_export_needs_the_export_permission_and_access(client, sample):
    h, sid = sample
    other = token_headers(client, "piu-pd", "Other", "c2" * 16)
    assert client.get(f"/api/v2/reviews/{sid}/export/register.xlsx", headers=other).status_code == 404
    assert client.get(f"/api/v2/reviews/{sid}/export/zzz.xlsx", headers=h).status_code == 404
    admin = token_headers(client, "admin", "A", "c3" * 16)
    assert client.get(f"/api/v2/reviews/{sid}/export/register.xlsx", headers=admin).status_code == 403


def test_every_print_and_download_leaves_a_record_on_the_server(client, sample):
    h, sid = sample
    client.get(f"/api/v2/reviews/{sid}/print/decision-record", headers=h)
    client.get(f"/api/v2/reviews/{sid}/export/observations.xlsx", headers=h)
    assert client.get(f"/api/v2/reviews/{sid}/print/nope", headers=h).status_code == 404
    ev = [e for e in client.get(f"/api/v2/reviews/{sid}/history", headers=h).json["events"] if e["what"] == "export"]
    assert [(e["after"]["artefact"], e["after"]["format"]) for e in ev[-2:]] == [("decision-record", "print"), ("observations.xlsx", "xlsx")]
    assert all(e["who"]["role_id"] == "piu-pd" and e["at_utc"] and e["on"]["object_type"] == "review" for e in ev)
