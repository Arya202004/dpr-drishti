"""Public summary of the NH-753B showcase: the one source of every count shown outside the review screens.

@module   server.showcase.build_summary
@layer    domain
@stability stable

``python -m server.showcase.build_summary`` reads the shipped showcase review (``server/showcase/nh753b.json``, the
analyst-verified analysis in the v2 schema), computes the public figures and writes

* ``server/showcase/evaluator_summary.json`` - what ``GET /api/v2/evaluator/summary``, ``/guide``, ``/llms.txt`` and the
  entry screen read (the request handlers read only this file: no store, no session, no query);
* ``docs/_generated/counts.md`` and the counts block between ``<!-- counts:start -->`` and ``<!-- counts:end -->`` in
  ``README.md`` and ``docs/REVIEWER_GUIDE.md``.

``--check`` exits 1 when any of those is out of date (``tests/test_front_door.py`` runs the same comparison);
``--release-check`` exits 1 while the repository or video link is still a placeholder (:mod:`server.showcase.links`).

Public means: titles, counts, grades, page references and levels of the NHAI sample. Never quotes, page images, file
paths, names of people, tokens or the contents of any evaluator's own copy.
"""

from __future__ import annotations

import json
import pathlib
import re
import sys
from typing import Any, Dict, Iterable, List

from .. import provenance, roles

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent.parent
SOURCE = HERE / "nh753b.json"
SUMMARY = HERE / "evaluator_summary.json"
GENERATED = ROOT / "docs" / "_generated" / "counts.md"
BLOCK_FILES = (ROOT / "README.md",) + tuple(ROOT / "docs" / n for n in ("REVIEWER_GUIDE.md", "EVALUATOR_GUIDE.md", "ACCURACY_AND_LIMITATIONS.md", "CONCEPT_NOTE.md", "FAQ_FOR_REVIEWERS.md", "VALIDATION_LOGIC.md"))
BLOCK = re.compile(r"(<!-- counts:start -->\n).*?(\n<!-- counts:end -->)", re.S)
SCHEMA = "dpr-drishti/evaluator-summary/1"
#: Public id of the sample (the store ids are internal).
SAMPLE_ID = "nh753b-dpr-r1"
GRADES = ("Critical", "Major", "Minor", "Advisory")
#: One line per level: what the level does with the file (COPY_DECK A2.7, ROLES_AND_TRAIL).
DUTY = {1: "checks the file and forwards it", 2: "vets it, then forwards or returns it", 3: "scrutinises it as experts", 4: "appraises it and records the recommendation"}
#: Short deep-link keys (``/evaluate?as=``) of the four levels.
AS_KEY = {1: "pd", 2: "ro", 3: "hq", 4: "appraisal"}
VERIFY = ["Open an observation.", "Select a reference that reads \"Document, page N\".", "Compare the highlighted quote on that page with the observation."]
LIMITS = [
    "{nc} checks were not run; the list is on the Overview, under Coverage of the checks.",
    "Grades are indicative; the officer decides.",
    "Sign-in is a demonstration; it checks no password.",
    "The NH-753B result is a saved reference analysis; the rule engine runs live only on uploaded files, and its findings are marked as machine findings.",
    "Sanction is not decided in Drishti; it is recorded as an external outcome.",
]


def _ref_label(r: Dict[str, Any]) -> str:
    return f"{r['doc_label']} p. {r['page']}"


def _sources(o: Dict[str, Any], limit: int = 2) -> List[Dict[str, Any]]:
    """Up to ``limit`` page references of an observation (distinct document and page), as the entry and guide show them."""
    out, seen = [], set()
    for r in o["refs"]:
        key = (r["doc_label"], r.get("page"))
        if r.get("page") is None or key in seen:
            continue
        seen.add(key)
        out.append({"document": r["doc_label"], "page": r["page"], "label": _ref_label(r), "url": f"/evaluate/observations/{o['id']}?src={r['ref_id']}"})
        if len(out) == limit:
            break
    return out


def _levels() -> List[Dict[str, Any]]:
    cat = roles.catalogue()
    out = []
    for lv in cat["levels"]:
        titles = [r["title"] for r in cat["roles"] if r["level"] == lv["n"] and r["kind"] in ("officer", "external")]
        out.append({"n": lv["n"], "name": lv["name"], "duty": DUTY[lv["n"]], "roles": titles, "url": f"/evaluate?as={AS_KEY[lv['n']]}"})
    out.append({"n": 5, "name": "Sanction (external outcome)", "duty": "is decided outside Drishti and recorded as an outcome", "roles": [], "url": None})
    return out


def build(src: Dict[str, Any] | None = None) -> Dict[str, Any]:
    """The public summary computed from the showcase review (deterministic: same input, same output)."""
    from ..desks import evaluator as route
    from ..help import VERSION

    src = src or json.loads(SOURCE.read_text(encoding="utf-8"))
    obs = sorted(src["observations"], key=lambda o: int(o["id"].split("-")[1]))
    by_grade = {g: sum(1 for o in obs if o["grade"]["system"] == g) for g in GRADES}
    crit = [o for o in obs if o["grade"]["system"] == "Critical"]
    cats: Dict[str, int] = {}
    for o in obs:
        cats[o["category"]] = cats.get(o["category"], 0) + 1
    proj = src["project"]
    nc = len(src["not_checked"])
    return {
        "schema": SCHEMA,
        "generated_from": "server/showcase/nh753b.json",
        "data_build": src["created"],
        "product": {"name": "DPR Drishti", "version": VERSION, "purpose": "Detailed Project Report review for National Highways"},
        "sample": {
            "id": SAMPLE_ID,
            "title": src["short_title"],
            "extent": proj["extent"]["design"],
            "length_km": proj["length"]["design_km"],
            "total_project_cost_cr": proj["total_project_cost_cr"],
        },
        "counts": {
            "observations": len(obs),
            "by_grade": by_grade,
            "by_category": dict(sorted(cats.items(), key=lambda kv: (-kv[1], kv[0]))),
            "documents": len(src["documents"]),
            "structures": len(src["structures"]),
            "quotes_verified": sum(1 for o in obs for r in o["refs"] if r.get("quote_verified")),
            "checked_no_observation": len(src["checked_and_ok"]),
            "not_checked": nc,
        },
        "levels": _levels(),
        "guided_route_steps": len(route.ROUTE),
        "critical_observations": [
            {"id": o["id"], "title": o["title"], "in_doubt": re.sub(r"^Gross:\s*", "", o["grade"]["magnitude"]), "sources": _sources(o), "url": f"/evaluate/observations/{o['id']}"}
            for o in crit
        ],
        "example_observation": {"id": crit[1]["id"] if len(crit) > 1 else crit[0]["id"]},
        "deep_links": {
            "entry": "/evaluate",
            "overview": "/evaluate/overview",
            "observation_example": f"/evaluate/observations/{(crit[1] if len(crit) > 1 else crit[0])['id']}",
            "corridor_example": "/evaluate/corridor?ch=119700",
            "register": "/evaluate/register",
            "history": "/evaluate/history",
            "decision": "/evaluate/decision",
            "text_guide": "/guide",
            "llms_txt": "/llms.txt",
        },
        "provenance": provenance.FULL,
        "how_to_verify": VERIFY,
        "limits": [s.format(nc=nc) for s in LIMITS],
    }


def load() -> Dict[str, Any]:
    """The precomputed summary file (the only thing the public routes read)."""
    return json.loads(SUMMARY.read_text(encoding="utf-8"))


def counts_lines(s: Dict[str, Any]) -> str:
    """The counts block used by the README, the reviewer guide and ``docs/_generated/counts.md`` (generated, not typed)."""
    c, g = s["counts"], s["counts"]["by_grade"]
    return "\n".join([
        f"NH-753B sample review ({s['sample']['title']}): **{c['observations']} observations** - "
        f"{g['Critical']} Critical, {g['Major']} Major, {g['Minor']} Minor, {g['Advisory']} Advisory - from {c['documents']} documents.",
        f"{c['structures']} structures compared; {c['quotes_verified']} quotes confirmed on their page; "
        f"{c['checked_no_observation']} checks with no observation; {c['not_checked']} not checked.",
    ])


def _render_block(text: str, block: str) -> str:
    return BLOCK.sub(lambda m: m.group(1) + block + m.group(2), text)


def stale(s: Dict[str, Any]) -> List[str]:
    """Generated files that differ from what the current data produces (empty when everything is up to date)."""
    out: List[str] = []
    want = json.dumps(s, indent=2, ensure_ascii=False) + "\n"
    if not SUMMARY.exists() or SUMMARY.read_text(encoding="utf-8") != want:
        out.append(str(SUMMARY.relative_to(ROOT)))
    block = counts_lines(s)
    gen = f"<!-- generated by python -m server.showcase.build_summary; do not edit -->\n{block}\n"
    if not GENERATED.exists() or GENERATED.read_text(encoding="utf-8") != gen:
        out.append(str(GENERATED.relative_to(ROOT)))
    for f in BLOCK_FILES:
        if f.exists() and _render_block(f.read_text(encoding="utf-8"), block) != f.read_text(encoding="utf-8"):
            out.append(str(f.relative_to(ROOT)))
    return out


def write(s: Dict[str, Any]) -> List[str]:
    """Write the summary file, the generated include and the counts blocks; returns the files changed."""
    changed = stale(s)
    block = counts_lines(s)
    SUMMARY.write_text(json.dumps(s, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    GENERATED.parent.mkdir(parents=True, exist_ok=True)
    GENERATED.write_text(f"<!-- generated by python -m server.showcase.build_summary; do not edit -->\n{block}\n", encoding="utf-8")
    for f in BLOCK_FILES:
        if f.exists():
            f.write_text(_render_block(f.read_text(encoding="utf-8"), block), encoding="utf-8")
    return changed


def flatten_keys(obj: Any, prefix: str = "") -> Iterable[str]:
    """Dotted key paths of a JSON value (list items are written ``[]``); used by the whitelist test."""
    if isinstance(obj, dict):
        for k, v in obj.items():
            yield from flatten_keys(v, f"{prefix}.{k}" if prefix else k)
            yield f"{prefix}.{k}" if prefix else k
    elif isinstance(obj, list):
        for v in obj:
            yield from flatten_keys(v, f"{prefix}[]")


def main(argv: List[str]) -> int:
    """Command line: no argument writes; ``--check`` and ``--release-check`` verify."""
    from . import links

    if "--release-check" in argv:
        bad = links.unresolved()
        print("placeholder links still set: " + ", ".join(bad) if bad else "public links are set")
        return 1 if bad else 0
    s = build()
    if "--check" in argv:
        old = stale(s)
        print("out of date: " + ", ".join(old) if old else "up to date")
        return 1 if old else 0
    changed = write(s)
    print("written: " + (", ".join(changed) if changed else "nothing changed"))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
