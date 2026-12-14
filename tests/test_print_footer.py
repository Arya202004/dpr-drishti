"""The page footer of every printout sits in the page margin and never overprints the body or itself.

@module   tests.test_print_footer
@layer    api
@stability stable

The CSS rules are checked always. The geometry check prints each printout to PDF in Chrome (Playwright), reads the character boxes with
pdfium and needs Chrome, Playwright and pypdfium2; it is skipped when one is missing.
"""

from __future__ import annotations

import re

import pytest

from tests.test_exports import real_auth  # noqa: F401  (fixture)
from tests.test_v2_reviews import act_as, evaluator

ARTEFACTS = ("observation-list", "decision-note", "review-summary", "decision-record")
MARGIN_BOTTOM_PT = 26 / 25.4 * 72


@pytest.fixture()
def sample(client):
    """Its own visitor, so the prints made here do not enter the record another test counts."""
    return evaluator(client, "f7" * 16)


def _html(client, sample, role, artefact):
    h, sid = sample
    if role:
        h = act_as(client, h, role)
    r = client.get(f"/api/v2/reviews/{sid}/print/{artefact}", headers=h)
    assert r.status_code == 200
    return r.get_data(as_text=True)


def test_footer_boxes_fit_beside_each_other_and_in_the_margin(client, sample):
    css = _html(client, sample, None, "decision-record")
    widths = {m.group(1): int(m.group(2)) for m in re.finditer(r"@bottom-(left|center|right) \{[^}]*?width: (\d+)%", css)}
    assert set(widths) == {"left", "center", "right"}
    # the centre box is centred on the page: the side boxes must fit in what is left beside it
    assert widths["left"] <= (100 - widths["center"]) // 2 and widths["right"] <= (100 - widths["center"]) // 2
    assert re.search(r"margin: 24mm 14mm 26mm 14mm", css)
    assert "break-inside: avoid" in css and "break-after: avoid" in css
    assert ".screen-footer { display: none; }" in css


@pytest.mark.parametrize("role", [None, "l4-secy"])
@pytest.mark.parametrize("artefact", ARTEFACTS)
def test_pdf_footer_does_not_overprint(client, sample, tmp_path, role, artefact):
    sync = pytest.importorskip("playwright.sync_api")
    pdfium = pytest.importorskip("pypdfium2")
    f = tmp_path / "p.html"
    f.write_text(_html(client, sample, role, artefact), encoding="utf8")
    try:
        with sync.sync_playwright() as p:
            b = p.chromium.launch(channel="chrome")
            pg = b.new_page()
            pg.goto(f.as_uri())
            pg.emulate_media(media="print")
            pdf = pg.pdf(format="A4", prefer_css_page_size=True)
            b.close()
    except Exception as e:  # no Chrome on this machine
        pytest.skip(f"Chrome not available: {e}")
    doc = pdfium.PdfDocument(pdf)
    saw_check = False
    for i in range(len(doc)):
        page = doc[i]
        tp = page.get_textpage()
        boxes = []
        for k in range(tp.count_chars()):
            if tp.get_text_range(k, 1).strip():
                l, b_, r, t = tp.get_charbox(k)
                boxes.append((l, b_, r, t))
        footer = [x for x in boxes if x[3] <= MARGIN_BOTTOM_PT + 1]
        body = [x for x in boxes if x[3] > MARGIN_BOTTOM_PT + 1]
        assert footer, f"page {i + 1} has no footer"
        assert all(x[1] >= MARGIN_BOTTOM_PT - 1 for x in body), f"body text runs into the footer margin on page {i + 1}"
        for a in range(len(footer)):
            for c in range(a + 1, len(footer)):
                A, C = footer[a], footer[c]
                h = min(A[3] - A[1], C[3] - C[1])
                dx = min(A[2], C[2]) - max(A[0], C[0])
                dy = min(A[3], C[3]) - max(A[1], C[1])
                assert not (dx > 0.3 * h and dy > 0.3 * h), f"footer characters overprint on page {i + 1}"
        saw_check = saw_check or "Record check" in tp.get_text_range()
    assert saw_check
