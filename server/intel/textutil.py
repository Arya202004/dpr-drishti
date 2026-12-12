"""Small text utilities: normalisation, fuzzy similarity, sentence splitting and number parsing.

@module    server.intel.textutil
@layer     intel
@stability stable
"""

from __future__ import annotations

from typing import Any, List, Optional

import re, difflib

STOP = set(
    "a an and are as at be by for from in is it of on or the to with this that these those shall will".split()
)
SYN = [
    ("survey", "investigation", "reconnaissance"),
    ("junction", "intersection"),
    ("bypass", "realignment"),
    ("estimate", "estimation", "cost"),
    ("bridge", "structure"),
    ("environment", "environmental"),
    ("socio", "socioeconomic"),
    ("drainage", "drain"),
    ("signs", "signage"),
    ("traffic", "volume"),
]
SYNMAP = {w: g[0] for g in SYN for w in g}


def norm_tokens(t: Optional[str]) -> List[str]:
    """Normalise text into comparison tokens (lower-case, stop words removed, synonyms folded).

    Args:
        t: Text.

    Returns:
        Tokens.
    """
    t = re.sub(r"[^a-z0-9 ]+", " ", (t or "").lower())
    toks = []
    for w in t.split():
        if w in STOP or w.isdigit():
            continue
        if len(w) > 4 and w.endswith("s") and not w.endswith("ss"):
            w = w[:-1]
        toks.append(SYNMAP.get(w, w))
    return toks


def norm(t: Optional[str]) -> str:
    """Normalised text for equality comparison.

    Args:
        t: Text.

    Returns:
        Space-joined tokens.
    """
    return " ".join(norm_tokens(t))


def sim(a: str, b: str) -> float:
    """Fuzzy similarity of two texts.

    Args:
        a: First text.
        b: Second text.

    Returns:
        Similarity in 0..1.
    """
    ta, tb = set(norm_tokens(a)), set(norm_tokens(b))
    if not ta or not tb:
        return 0.0
    jac = len(ta & tb) / len(ta | tb)
    cont = len(ta & tb) / min(len(ta), len(tb))
    seq = difflib.SequenceMatcher(None, norm(a), norm(b)).ratio()
    return max(jac, 0.85 * cont if min(len(ta), len(tb)) >= 2 else 0, seq * 0.95)


def flat(page_text: Optional[str]) -> str:
    """Collapse whitespace.

    Args:
        page_text: Text.

    Returns:
        Single-spaced text.
    """
    return re.sub(r"\s+", " ", page_text or "")


def sentences(text: str) -> List[str]:
    """Split text into sentences.

    Args:
        text: Text.

    Returns:
        Sentences.
    """
    t = flat(text)
    parts = re.split(r"(?<=[\.;])\s+(?=[A-Z0-9•\(])", t)
    return [p.strip() for p in parts if 25 <= len(p.strip()) <= 600]


NUMW = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8, "ten": 10}


def to_num(s: Any) -> Optional[float]:
    """Parse a number written in digits or words ('1,250', 'four').

    Args:
        s: Text.

    Returns:
        Value or None.
    """
    s = str(s).strip().lower().replace(",", "")
    if s in NUMW:
        return float(NUMW[s])
    try:
        return float(s)
    except Exception:
        return None
