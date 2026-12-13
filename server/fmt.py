"""Officer number, money, chainage and date formats used in server-written text (COPY_DECK A3).

@module   server.fmt
@layer    domain
@stability stable

The interface has the same rules in ``ui/src/app/format.js``; text composed on the server (facts, history sentences,
print headers) uses these so both sides read the same.
"""

from __future__ import annotations

from typing import Optional


def indian(n: float, decimals: int = 0) -> str:
    """Indian digit grouping: ``1234567.8`` -> ``12,34,567.80`` (FMT-06 .. FMT-09)."""
    neg = n < 0
    s = f"{abs(n):.{decimals}f}"
    whole, _, frac = s.partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return ("-" if neg else "") + whole + (("." + frac) if frac else "")


def rupees(amount_rs: float) -> str:
    """Money in officer form: ``Rs 1,252.58 crore`` at or above 1 crore, else ``Rs 40.00 lakh`` (FMT-06, FMT-07)."""
    if abs(amount_rs) >= 1e7:
        return f"Rs {indian(amount_rs / 1e7, 2)} crore"
    return f"Rs {indian(amount_rs / 1e5, 2)} lakh"


def crore(cr: Optional[float]) -> str:
    """``790.08`` (crore) -> ``Rs 790.08 crore``; empty for ``None``."""
    return "" if cr is None else rupees(cr * 1e7)


def chainage(m: Optional[float], existing: bool = False) -> str:
    """Metres -> ``Km 162+950`` (FMT-01) or ``Km 162+840 (existing)`` (FMT-02)."""
    if m is None:
        return ""
    m = int(round(m))
    s = f"Km {m // 1000}+{m % 1000:03d}"
    return s + " (existing)" if existing else s


def chainage_text(raw: str) -> str:
    """``"116+670"`` -> ``Km 116+670``."""
    return f"Km {raw.strip()}" if raw else ""


def plural(n: int, one: str, many: Optional[str] = None) -> str:
    """Computed plural (TON-10): ``1 observation``, ``2 observations``."""
    return f"{n} {one if n == 1 else (many or one + 's')}"
