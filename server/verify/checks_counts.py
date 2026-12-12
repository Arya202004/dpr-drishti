"""Count checks: structures counted in the text against the structures listed in the document's own tables.

@module    server.verify.checks_counts
@layer     verify
@stability stable

A DPR summary typically says "the corridor includes 1 major bridge, 6 pipe culverts ..." while a table later
lists every structure with its chainage. When the two disagree one of them is wrong, and reviewers rely on
exactly this count when they cost and inspect structures. Output findings are appended to the run like every
other check; ``ALL`` lists the checks run on every document.
"""

from __future__ import annotations

from typing import Any, Dict, List, Tuple

import collections
import re

from ..intel import chainage as CH
from ..intel.textutil import flat
from .common import Ctx, add, ev

# Structure classes shared with the register check, in the order the classifier tests them.
CLASSES: List[Tuple[str, str]] = [
    ("box culvert", r"box\s*culvert"),
    ("pipe culvert", r"pipe\s*culvert|hume\s*pipe|\bHPC\b"),
    ("slab culvert", r"slab\s*culvert"),
    ("minor bridge", r"minor\s*bridge|\bMNB\b"),
    ("major bridge", r"major\s*bridge|\bMJB\b"),
    ("vup", r"\bVUP\b|vehicular\s*underpass"),
    ("pup", r"\bPUP\b|pedestrian\s*underpass"),
]
WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
         "ten": 10, "eleven": 11, "twelve": 12}
_NUM = r"(\d{1,3}|" + "|".join(WORDS) + r")"
_NAME = (
    r"((?:pipe|box|slab|hume\s+pipe)\s+culverts?|minor\s+bridges?|major\s+bridges?|"
    r"vehicular\s+underpass(?:es)?|pedestrian\s+underpass(?:es)?|culverts?|bridges?)"
)
# '6 pipe culverts', 'six pipe culverts', '6 nos. of pipe culverts', 'pipe culverts (6 nos)', '1 major bridge(s)'
STATEMENT = re.compile(
    r"\b" + _NUM + r"\s*(?:nos\.?\s*(?:of\s+)?)?" + _NAME + r"(?:\(s\))?|\b" + _NAME + r"\s*\(\s*" + _NUM + r"\s*nos",
    re.I,
)
# Wording that marks a statement as describing the whole corridor rather than a subset (new / replaced / widened).
WHOLE = re.compile(r"\b(includes?|comprises?|consists?|total|corridor|project road|proposed)\b", re.I)
SUBSET = re.compile(r"\b(replac\w+|reconstruct\w+|widen\w+|retain\w+|existing|rehabilitat\w+|repair\w+|new|additional|of which)\b", re.I)


def _classify(text: str) -> str:
    """Structure class named in a statement, or '' for a generic plural ('culverts', 'bridges')."""
    t = text.lower()
    for cls, rx in CLASSES:
        if re.search(rx, t, re.I):
            return cls
    if "culvert" in t:
        return "culverts"
    if "bridge" in t:
        return "bridges"
    return ""


def table_counts(doc: Dict[str, Any]) -> Dict[str, List[Tuple[int, int]]]:
    """Distinct structures listed in the tables of a document, by class.

    Args:
        doc: Ingested document.

    Returns:
        ``{class: [(chainage_m, page), ...]}``; a structure listed twice at the same chainage counts once.
    """
    seen, out = set(), collections.defaultdict(list)
    for p in doc["pages"]:
        if "hidden-sheet" in p["flags"]:
            continue
        for t in p.get("tables", []):
            for r in t["rows"]:
                j = " ".join(str(c or "") for c in r)
                m = CH.CH.search(j)
                if not m:
                    continue
                cls = next((c for c, rx in CLASSES if re.search(rx, j, re.I)), None)
                if not cls:
                    continue
                ch = round(CH.parse_ch(m.group(0)) or 0)
                if (cls, ch) in seen:
                    continue
                seen.add((cls, ch))
                out[cls].append((ch, p["n"]))
    return out


def check_structure_count(ctx: Ctx) -> None:
    """Check: Structure counts stated in the text against the structures table of the same document.

    Args:
        ctx: Check context; findings are appended to ctx.findings.

    Returns:
        None
    """
    for d in ctx.docs:
        if d["kind"] != "pdf" and d["kind"] != "docx":
            continue
        listed = table_counts(d)
        n_tab = {c: len(v) for c, v in listed.items()}
        if sum(n_tab.values()) < 4:
            continue  # no real register in this document
        n_tab["culverts"] = sum(n_tab.get(c, 0) for c in ("box culvert", "pipe culvert", "slab culvert"))
        n_tab["bridges"] = n_tab.get("minor bridge", 0) + n_tab.get("major bridge", 0)
        stated: Dict[str, List[Tuple[int, int, str, str]]] = collections.defaultdict(list)
        for p in d["pages"]:
            if len(re.findall(r"\.{5,}", p.get("text", ""))) >= 4:
                continue  # contents page
            t = flat(p.get("body", p.get("text", "")))
            for m in STATEMENT.finditer(t):
                g = [x for x in m.groups() if x]
                num, name = (g[0], g[1]) if g[0][0].isdigit() or g[0].lower() in WORDS else (g[1], g[0])
                n = int(num) if num.isdigit() else WORDS.get(num.lower())
                cls = _classify(name)
                if n is None or not cls:
                    continue
                ctxt = t[max(0, m.start() - 90) : m.end() + 50]
                if SUBSET.search(ctxt) and not WHOLE.search(ctxt):
                    continue  # a count of replaced / new structures, not of all of them
                stated[cls].append((n, p["n"], ctxt, name))
        for cls, items in stated.items():
            real = n_tab.get(cls, 0)
            if real < 2 and cls not in ("culverts", "bridges"):
                continue
            if any(n == real for n, *_ in items):
                continue  # the document agrees with its own table at least once
            n, page, quote, name = items[0]
            whole = bool(WHOLE.search(quote)) or page <= 4
            first = (listed.get(cls) or [(0, 1)])[0]
            add(
                ctx,
                "consistency.structure_count",
                "Consistency",
                "Major" if whole else "Minor",
                f"{cls.title()} count differs: {n} stated, {real} listed in the structures table",
                f"The text says {n} {name.lower()} (p. {d['pages'][page - 1].get('label') or page}) but the "
                f"structures table of the same document lists {real}. One of the two is wrong, which changes "
                "the quantities and inspection list.",
                [ev(d, page, quote, "target", value=n),
                 ev(d, (listed.get(cls) or [(0, first[1])])[0][1], f"{real} {cls} rows with a chainage", "target", value=real)],
                requirement={
                    "text": "Structure counts in the text must equal the structures register",
                    "source": "internal consistency",
                    "status": "verified comparison",
                },
                action="Reconcile the summary with the structures table and the structures schedule.",
                conf=0.7 if whole else 0.5,
            )


ALL = [check_structure_count]
