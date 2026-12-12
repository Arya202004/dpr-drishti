"""Unit tests for :mod:`server.alignment` (KML parsing, chainage interpolation, KMZ export).

@module   tests.test_alignment
@layer    api
@stability stable
"""

import io
import pathlib
import zipfile

from server import alignment as AL

KMZ = pathlib.Path(__file__).resolve().parent.parent / "server" / "demo" / "demo_alignment.kmz"


def test_parse_alignment_reads_stations_and_lines():
    g = AL.parse_alignment(KMZ)
    st = g["stations"]
    assert len(st) > 10
    assert [s[0] for s in st] == sorted(s[0] for s in st)  # ordered by chainage
    ch, lat, lon, label = st[0]
    assert "+" in label and -90 < lat < 90 and -180 < lon < 180
    assert isinstance(g["lines"], list)


def test_parse_alignment_is_cached():
    assert AL.parse_alignment(KMZ) is AL.parse_alignment(KMZ)


def test_locate_inside_between_and_outside():
    st = [(1000.0, 10.0, 20.0, "1+000"), (1100.0, 11.0, 21.0, "1+100")]
    assert AL._locate(st, 1050) == (10.5, 20.5)  # linear interpolation
    assert AL._locate(st, 1000) == (10.0, 20.0)
    assert AL._locate(st, 5000) is None and AL._locate(st, 100) is None
    assert AL._locate([], 1000) is None


def test_locate_does_not_interpolate_across_survey_gap():
    st = [(1000.0, 10.0, 20.0, "a"), (2000.0, 11.0, 21.0, "b")]  # 1 km hole
    assert AL._locate(st, 1500) == (10.0, 20.0)


def test_build_payload_and_kmz(demo_run, demo_rid):
    P = AL.build_payload(demo_run)
    assert P["available"] and P["pins"] and P["range"][0] < P["range"][1]
    assert P["total"] == len(demo_run["findings"])
    buf = AL.build_kmz(demo_run, demo_rid)
    z = zipfile.ZipFile(io.BytesIO(buf.read()))
    kml = z.read("doc.kml").decode()
    assert "DPR Drishti" in kml and "Placemark" in kml
    assert ("Saar" + "thi") not in kml


def test_payload_unavailable_without_alignment_file():
    assert AL.build_payload({"support": [], "findings": []}) == {"available": False}
