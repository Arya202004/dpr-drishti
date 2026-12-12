"""Single source of truth for the fictional sample project: alignment geometry, structures, curves, costs.

@module   server.demo._model
@layer    api
@stability stable

Every generated document (DPR, schedule, BOQ, drawings, KMZ) reads its numbers from here so that the files
agree with each other wherever they are supposed to. The few places where they deliberately disagree are
applied by the individual writers and listed in ``ground_truth.json``.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, List, Tuple

START_M = 10_000  # chainage of the first station, metres
END_M = 22_000
LAT0, LON0 = 21.300000, 73.200000  # fictional start point
HEADING0_DEG = 38.0  # initial direction, degrees anticlockwise from east
STEP_M = 5.0


def fmt_ch(m: float) -> str:
    """Format metres as ``km+mmm`` (for example ``12+350``)."""
    m = int(round(m))
    return f"{m // 1000}+{m % 1000:03d}"


@dataclass(frozen=True)
class Curve:
    """A circular curve with symmetric transition spirals.

    Attributes:
        no: Curve number along the route.
        ts: Chainage of the tangent-to-spiral point, metres.
        ls: Length of each transition spiral, metres.
        arc: Length of the circular part, metres.
        radius: Radius of the circular part, metres.
        sign: +1 turns left, -1 turns right.
    """

    no: int
    ts: float
    ls: float
    arc: float
    radius: float
    sign: int

    @property
    def mid(self) -> float:
        """Chainage of the middle of the curve, metres."""
        return self.ts + self.ls + self.arc / 2

    @property
    def deflection_deg(self) -> float:
        """Total deflection angle in degrees (circular part plus both spirals)."""
        return math.degrees((self.arc + self.ls) / self.radius)

    @property
    def length(self) -> float:
        """Curve length used in the curve table, ``pi * R * delta / 180`` (metres)."""
        return math.pi * self.radius * self.deflection_deg / 180.0


CURVES: List[Curve] = [
    Curve(1, 10_700, 90, 220, 600, +1),
    Curve(2, 12_050, 80, 300, 450, -1),
    Curve(3, 14_000, 70, 180, 250, +1),  # the DPR text names an improvement at Km 14+200
    Curve(4, 15_300, 80, 260, 500, +1),
    Curve(5, 16_600, 60, 400, 900, -1),
    Curve(6, 18_300, 70, 220, 300, -1),  # improvement at Km 18+600
    Curve(7, 19_800, 60, 350, 700, +1),
    Curve(8, 21_000, 50, 300, 1000, -1),
]


def curvature(ch: float) -> float:
    """Signed curvature (1/m) of the centre line at chainage ``ch``."""
    for c in CURVES:
        a, b, d, e = c.ts, c.ts + c.ls, c.ts + c.ls + c.arc, c.ts + 2 * c.ls + c.arc
        if a <= ch < b:
            return c.sign * (ch - a) / c.ls / c.radius
        if b <= ch < d:
            return c.sign / c.radius
        if d <= ch < e:
            return c.sign * (1 - (ch - d) / c.ls) / c.radius
    return 0.0


def centre_line() -> List[Tuple[float, float, float, float]]:
    """Integrate the curvature profile into plan coordinates.

    Returns:
        ``(chainage_m, x_m, y_m, heading_rad)`` every ``STEP_M`` metres, x east and y north from the start.
    """
    x = y = 0.0
    th = math.radians(HEADING0_DEG)
    out = [(float(START_M), x, y, th)]
    ch = float(START_M)
    while ch < END_M - 1e-6:
        k = curvature(ch + STEP_M / 2)
        th_mid = th + k * STEP_M / 2
        x += STEP_M * math.cos(th_mid)
        y += STEP_M * math.sin(th_mid)
        th += k * STEP_M
        ch += STEP_M
        out.append((ch, x, y, th))
    return out


def to_lonlat(x: float, y: float) -> Tuple[float, float]:
    """Convert local metres to ``(lon, lat)`` around the fictional origin."""
    lat = LAT0 + y / 110_574.0
    lon = LON0 + x / (111_320.0 * math.cos(math.radians(LAT0)))
    return lon, lat


def ground_level(ch: float) -> float:
    """Existing ground level (metres above datum) along the route; smooth and invented."""
    s = ch - START_M
    return 132.0 + 5.5 * math.sin(s / 1150.0) + 2.6 * math.sin(s / 330.0 + 1.0) + s * 0.0006


def road_level(ch: float) -> float:
    """Proposed finished road level; follows the ground with a gentler grade line."""
    s = ch - START_M
    return 133.4 + 4.2 * math.sin(s / 1150.0 + 0.1) + s * 0.0006


@dataclass(frozen=True)
class Structure:
    """A cross-drainage or grade-separated structure of the design.

    Attributes:
        no: Serial number.
        kind: Type label as written in the documents.
        ch: Design chainage in metres.
        size: Span / size text.
        remark: New, Reconstruction or Widening.
    """

    no: int
    kind: str
    ch: int
    size: str
    remark: str


STRUCTURES: List[Structure] = [
    Structure(1, "Pipe culvert", 10_650, "1 x 1.2 m", "New"),
    Structure(2, "Pipe culvert", 11_100, "1 x 1.2 m", "New"),
    Structure(3, "Box culvert", 11_780, "1 x 2 x 2 m", "Reconstruction"),
    Structure(4, "Major bridge", 12_350, "2 x 30 m", "Reconstruction"),
    Structure(5, "Pipe culvert", 13_250, "1 x 1.2 m", "New"),
    Structure(6, "Pedestrian underpass", 14_050, "1 x 3 x 2.5 m", "New"),
    Structure(7, "Minor bridge", 15_600, "1 x 12 m", "Widening"),
    Structure(8, "Pipe culvert", 16_300, "1 x 1.2 m", "New"),
    Structure(9, "Pipe culvert", 17_800, "1 x 1.2 m", "New"),
    Structure(10, "Box culvert", 18_900, "1 x 3 x 3 m", "New"),
    Structure(11, "Pipe culvert", 19_500, "1 x 1.2 m", "New"),
    Structure(12, "Box culvert", 20_300, "1 x 3 x 3 m", "New"),
    Structure(13, "Vehicular underpass", 20_900, "1 x 7 x 4.5 m", "New"),
    Structure(14, "Pipe culvert", 21_450, "1 x 1.2 m", "New"),
]

# Reaches of the widening schedule: (from, to, true length, length printed in the DPR, proposal).
WIDENING: List[Tuple[int, int, int, int, str]] = [
    (10_000, 14_200, 4200, 4200, "Two lane to four lane"),
    (14_200, 18_600, 4400, 4000, "Two lane to four lane"),  # DPR prints 4000: planted
    (18_600, 22_000, 3400, 3400, "Two lane to four lane"),
    (16_800, 19_300, 2500, 1800, "Service road"),  # DPR prints 1800: planted
    (12_000, 13_500, 1500, 900, "Service road"),  # DPR prints 900: planted
]

VILLAGES: List[Tuple[str, int, int, float]] = [
    ("Demo Khurd", 10_400, 11_300, 16.0),
    ("Sample Nagar", 13_600, 14_700, 15.0),
    ("Example Wadi", 17_100, 18_100, 15.0),
    ("Test Pur", 20_600, 21_500, 17.0),
]

# BOQ unit rates (Rs) and per-km quantities used by the BOQ writer.
RATES = {
    "Earthwork in embankment": ("cum", 45_000, 285),
    "Granular sub-base": ("cum", 7_500, 1_850),
    "Wet mix macadam": ("cum", 6_200, 2_250),
    "Dense bituminous macadam": ("cum", 2_400, 9_900),
    "Bituminous concrete": ("cum", 1_400, 11_200),
    "Lined drain (RCC)": ("m", 2_000, 4_200),
    "Metal beam crash barrier": ("m", 1_000, 3_400),
    "Road markings, signs and studs": ("km", 1, 1_650_000),
}

REACHES: List[Tuple[str, int, int]] = [
    ("A", 10_000, 14_200),
    ("B", 14_200, 18_600),
    ("C", 18_600, 22_000),
]

STRUCTURE_RATES: Dict[str, Tuple[str, int]] = {
    "Pipe culvert": ("nos", 450_000),
    "Box culvert": ("nos", 5_200_000),
    "Major bridge": ("m", 1_050_000),
    "Minor bridge": ("m", 850_000),
    "Vehicular underpass": ("nos", 38_000_000),
    "Pedestrian underpass": ("nos", 9_500_000),
}
