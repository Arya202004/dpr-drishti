#!/usr/bin/env python
"""Compare the rule engine's findings with the analyst's verified findings (ground truth) and write the tables.

Two modes.

Run the engine (no AI, no network) on a folder of the sample documents and save the run::

    python scripts/engine_eval.py run --dataset "<folder with the NH-753B files>" --save "<temp dir>/engine_after.json"

Score saved runs (the "before" run was saved from the unmodified engine, the "after" run from this branch)::

    python scripts/engine_eval.py score --before "<temp dir>/engine_before.json" --after "<temp dir>/engine_after.json" \
        --truth data/nh753b/FINAL_ANALYSIS.json --md "<temp dir>/engine_eval.md"

Saved runs contain quotes from the documents: keep them outside the repository.

What is measured
  * Precision of the engine's Critical and Major findings. Each one was opened and judged against the analyst's
    verified findings and the source files; the judgement is in ``scripts/engine_eval_labels.json`` (verdict true
    positive / duplicate / false positive / unverifiable, with a reason). A Critical or Major finding that has no
    label is reported as "unlabelled" and counted as not true, so a new finding can never raise the score before
    somebody has read it.
  * Recall by topic: for each topic the analyst raised, whether the engine produced a finding about the same
    defect. A topic is only testable when every document it needs was part of the run; the rest are listed as
    "not in this run".

Standard library only; ``run`` mode also imports the repository's own analysis code.
"""

from __future__ import annotations

import argparse
import json
import os
import pathlib
import re
import sys
import tempfile
import time
from collections import Counter
from typing import Any, Dict, List, Optional, Tuple

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parent
LOUD = ("Critical", "Major")
RANK = {"Critical": 0, "Major": 1, "Minor": 2, "Advisory": 3}

# Which engine finding counts as "the same defect" as which analyst finding. ``level`` is "exact" when the engine
# finding states the defect itself and "partial" when it points at the same place or topic but not the whole
# analyst observation. ``text`` is matched against the title, the description and the quotes of the engine finding.
TOPICS: List[Dict[str, Any]] = [
    {"topic": "Formula errors (#REF!, #N/A) in the cost workbook", "analyst": ["F-20", "F-21", "F-27"],
     "check": r"^xlsx\.errors$", "text": r"#REF!|#N/A", "level": "exact"},
    {"topic": "Hidden sheets that carry other-project content", "analyst": ["F-50"],
     "check": r"^xlsx\.hidden$", "text": r"", "level": "partial",
     "note": "engine reports that sheets are hidden, not what they contain"},
    {"topic": "Typed overrides inside workbook formulas", "analyst": ["F-27"],
     "check": r"^xlsx\.hardcoded$", "text": r"hard-coded", "level": "partial",
     "note": "engine counts formulas with embedded constants; the analyst's examples are other cells"},
    {"topic": "Cost build-up: sub-total / total labelled with formulas", "analyst": ["F-64"],
     "check": r"^consistency\.project_cost$", "text": r"A\+ii|sub-total", "level": "partial",
     "note": "after the fix this is a question to the officer, not a claim of two different project costs"},
    {"topic": "Other-project text in the report (regression of another state)", "analyst": ["F-76"],
     "check": r"^contamination\.state$", "text": r"Assam", "level": "exact",
     "note": "one of the points in the analyst finding"},
    {"topic": "Design subgrade CBR 10 % (design value stated)", "analyst": ["F-78"],
     "check": r"^param\.subgrade_cbr$", "text": r"10", "level": "partial",
     "note": "engine compares with a reference baseline; the analyst's point is the unsupported 13 % borrow layer"},
    {"topic": "Forest area stated four ways", "analyst": ["F-01", "F-17"], "check": r"^$", "level": "none",
     "why": "no check compares areas (ha) across chapters; land_area is extracted but not compared"},
    {"topic": "Land requirement does not reconcile", "analyst": ["F-02"], "check": r"^$", "level": "none",
     "why": "same: no area comparison; the other total is in the presentation, which was not in the run"},
    {"topic": "Bituminous concrete thickness against Schedule B minimum", "analyst": ["F-05"], "check": r"^$",
     "level": "none", "why": "no check reads a minimum from a schedule clause and compares layer thicknesses"},
    {"topic": "Structure chainages: estimate vs binding schedule", "analyst": ["F-09", "F-10", "F-33"],
     "check": r"^$", "level": "none",
     "why": "schedule matching works on tables; the estimate sheets were read, but the pairs reported are not these"},
    {"topic": "Structure counts across documents", "analyst": ["F-07", "F-35", "F-89"], "check": r"^$",
     "level": "none", "why": "counts are compared only between documents with a chainage table of the same class"},
    {"topic": "Cost totals: Table 10-1 vs estimate (0.07 Cr apart)", "analyst": ["F-08", "F-04"], "check": r"^$",
     "level": "none", "why": "the difference is inside the 2 % tolerance used to call two costs the same"},
    {"topic": "Schedule row and total arithmetic (rows do not add up)", "analyst": ["F-82", "F-83", "F-84", "F-85", "F-86"],
     "check": r"^$", "level": "none",
     "why": "totals printed outside a ruled table, or off by a few metres, are skipped by the 0.05 % guard"},
    {"topic": "Curve report: radius, spiral, gradient, superelevation", "analyst": ["F-13", "F-38", "F-45", "F-46", "F-47"],
     "check": r"^$", "level": "none", "why": "curve report not in the run and no geometric check exists"},
    {"topic": "Traffic and pavement design (PCU, MSA, VDF, CBR basis)", "analyst": ["F-16", "F-42", "F-70", "F-71", "F-72", "F-73"],
     "check": r"^$", "level": "none", "why": "traffic and pavement reports not in the run"},
    {"topic": "Drawings: TCS, road furniture, plan and profile", "analyst": ["F-31", "F-32", "F-34", "F-36", "F-37", "F-40"],
     "check": r"^$", "level": "none", "why": "drawings not in the run; the engine reads only the text layer of a drawing"},
]

# Documents of a run, reduced to a short key so analyst names and engine names compare.
DOC_KEYS = [
    ("main", r"main report|draft dpr"), ("schA", r"schedule[\s_-]*a\b"), ("schB", r"schedule[\s_-]*b\b"),
    ("schC", r"schedule[\s_-]*c\b"), ("schD", r"schedule[\s_-]*d\b"), ("cost", r"cost estimate|cost\.xlsx|estimate"),
    ("ppt", r"\.pptx?$|patsc"), ("pavement", r"pavement"), ("traffic", r"traffic"), ("tcs", r"tcs"),
    ("pp", r"plan\s*&\s*profile"), ("rfd", r"road furniture"), ("curve", r"curve"), ("kmz", r"\.kmz"),
]


def doc_key(name: str) -> str:
    """Short key for a document name (analyst or engine spelling)."""
    n = (name or "").lower()
    for k, rx in DOC_KEYS:
        if re.search(rx, n):
            return k
    return n


def load(path: str) -> Dict[str, Any]:
    """Read a JSON file."""
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def finding_text(f: Dict[str, Any]) -> str:
    """Title, description and evidence quotes of an engine finding, for topic matching."""
    parts = [f.get("title", ""), f.get("description", "")]
    for e in f.get("evidence") or []:
        parts.append(str(e.get("quote") or ""))
        parts.append(str(e.get("value") or ""))
    return " ".join(parts)


def label_for(f: Dict[str, Any], labels: List[Dict[str, Any]], which: str) -> Optional[Dict[str, Any]]:
    """First label rule that matches a finding (check name and title pattern, run name)."""
    for lab in labels:
        if lab.get("run") not in (which, "both"):
            continue
        if not re.search(lab["check"], f.get("check", "")):
            continue
        if lab.get("title") and not re.search(lab["title"], f.get("title", "")):
            continue
        if lab.get("evidence") and not re.search(lab["evidence"], finding_text(f)):
            continue
        return lab
    return None


def triage(run: Dict[str, Any], labels: List[Dict[str, Any]], which: str) -> Dict[str, Any]:
    """Precision numbers and the labelled list of Critical / Major findings of one run."""
    rows = []
    for f in run["findings"]:
        if f["severity"] not in LOUD:
            continue
        lab = label_for(f, labels, which)
        rows.append({
            "id": f["id"], "severity": f["severity"], "check": f["check"], "title": f["title"],
            "verdict": lab["verdict"] if lab else "UNLABELLED",
            "reason": lab["reason"] if lab else "no label: read the finding, then add a rule to engine_eval_labels.json",
            "analyst": lab.get("analyst", []) if lab else [],
            "sources": sorted({f"{e.get('doc', '')} p. {e.get('page')}" for e in f.get("evidence") or []})[:3],
        })
    c = Counter(r["verdict"] for r in rows)
    n = len(rows)
    tp, dup = c.get("TP", 0), c.get("DUP", 0)
    return {
        "n": n, "counts": dict(c), "rows": rows,
        "precision_strict": (tp / n) if n else None,
        "precision_with_duplicates": ((tp + dup) / n) if n else None,
        "precision_decided": (tp / (tp + c.get("FP", 0))) if (tp + c.get("FP", 0)) else None,
        "by_severity": dict(Counter(f["severity"] for f in run["findings"])),
        "needs_check": sum(1 for f in run["findings"] if "needs-officer-check" in (f.get("tags") or [])),
        "total": len(run["findings"]),
        "seconds": run.get("_wall_s") or (run.get("stats") or {}).get("seconds"),
    }


def run_docs(run: Dict[str, Any]) -> List[str]:
    """Document keys that were part of a run."""
    return sorted({doc_key(d["name"]) for d in run.get("docs", [])})


def topic_recall(run: Dict[str, Any], truth: Dict[str, Any]) -> Dict[str, Any]:
    """Which analyst findings and topics the engine reproduces in a run."""
    in_run = set(run_docs(run))
    analyst = {f["id"]: f for f in truth["findings"]}

    def needs(fid: str) -> List[str]:
        return sorted({doc_key(e.get("doc", "")) for e in analyst[fid]["evidence"]})

    testable = {fid for fid in analyst if set(needs(fid)) <= in_run}
    touching = {fid for fid in analyst if set(needs(fid)) & in_run}
    out_topics, exact, partial = [], set(), set()
    for t in TOPICS:
        hits = []
        if t["level"] != "none":
            for f in run["findings"]:
                if re.search(t["check"], f["check"]) and re.search(t.get("text") or "", finding_text(f), re.I):
                    hits.append(f)
        ids = [i for i in t["analyst"] if i in analyst]
        level = t["level"] if hits else "none"
        if level == "exact":
            exact.update(ids)
        elif level == "partial":
            partial.update(ids)
        miss_docs = sorted({d for i in ids for d in needs(i)} - in_run)
        out_topics.append({
            "topic": t["topic"], "analyst": ids, "level": level,
            "engine": [f["id"] for f in hits][:4], "note": t.get("note") or t.get("why") or "",
            "not_in_run": miss_docs,
        })
    partial -= exact
    sev = Counter(analyst[i]["severity"]["grade"] for i in analyst)
    return {
        "analyst_total": len(analyst), "analyst_by_grade": dict(sev), "in_run_docs": sorted(in_run),
        "testable": len(testable), "touching": len(touching),
        "exact": sorted(exact), "partial": sorted(partial),
        "exact_in_testable": len(exact & testable), "partial_in_testable": len(partial & testable),
        "topics": out_topics,
    }


def pct(x: Optional[float]) -> str:
    """Percentage text."""
    return "n/a" if x is None else f"{100 * x:.0f} %"


def render(before: Dict[str, Any], after: Dict[str, Any], rec_b: Dict[str, Any], rec_a: Dict[str, Any]) -> str:
    """The report as markdown."""
    L: List[str] = []
    L.append("### 1. Run summary\n")
    L.append("| | Before (unmodified engine) | After (this branch) |\n|---|---|---|")
    for lab, key in (("Findings", "total"), ("Critical", None), ("Major", None), ("Minor", None), ("Advisory", None)):
        if key:
            L.append(f"| {lab} | {before[key]} | {after[key]} |")
        else:
            L.append(f"| {lab} | {before['by_severity'].get(lab, 0)} | {after['by_severity'].get(lab, 0)} |")
    L.append(f"| Marked 'needs officer check' | {before['needs_check']} | {after['needs_check']} |")
    L.append(f"| Wall time, six files (s) | {before['seconds']} | {after['seconds']} |")
    L.append("\n### 2. Precision of Critical and Major findings\n")
    L.append("| | Before | After |\n|---|---|---|")
    L.append(f"| Critical + Major findings | {before['n']} | {after['n']} |")
    for v, name in (("TP", "True positive"), ("DUP", "Duplicate of a real finding"), ("FP", "False positive"),
                    ("UNV", "Unverifiable"), ("UNLABELLED", "Unlabelled (counted as not true)")):
        L.append(f"| {name} | {before['counts'].get(v, 0)} | {after['counts'].get(v, 0)} |")
    L.append(f"| Precision, strict (TP / all) | {pct(before['precision_strict'])} | {pct(after['precision_strict'])} |")
    L.append(f"| Precision, decided only (TP / (TP + FP)) | {pct(before['precision_decided'])} | {pct(after['precision_decided'])} |")
    for name, tri in (("Before", before), ("After", after)):
        L.append(f"\n#### {name}: every Critical and Major finding\n")
        L.append("| Id | Sev | Check | Title | Verdict | Reason |\n|---|---|---|---|---|---|")
        for r in tri["rows"]:
            L.append(f"| {r['id']} | {r['severity']} | `{r['check']}` | {r['title'][:90]} | {r['verdict']} | {r['reason']} |")
    rem = [r for r in after["rows"] if r["verdict"] in ("FP", "UNV", "UNLABELLED")]
    L.append(f"\n#### False positives and unverifiable findings remaining at Critical / Major (after): {len(rem)}\n")
    for r in rem:
        L.append(f"- {r['id']} `{r['check']}` {r['title'][:90]} ({r['verdict']})")
    if not rem:
        L.append("- none")
    L.append("\n### 3. Recall against the analyst's findings\n")
    r = rec_a
    L.append(f"The analyst recorded {r['analyst_total']} findings ({', '.join(f'{k} {v}' for k, v in sorted(r['analyst_by_grade'].items(), key=lambda kv: RANK[kv[0]]))}). "
             f"The run contained: {', '.join(r['in_run_docs'])}. "
             f"{r['testable']} analyst findings need only those documents; a further {r['touching'] - r['testable']} need at least one more document.\n")
    L.append(f"- Reproduced exactly (engine finding states the same defect): {len(r['exact'])} of {r['analyst_total']}: {', '.join(r['exact']) or 'none'}")
    L.append(f"- Reproduced in part (same place or topic): {len(r['partial'])}: {', '.join(r['partial']) or 'none'}")
    L.append(f"- Recall over findings testable with this run: exact {r['exact_in_testable']} of {r['testable']}, "
             f"exact + partial {r['exact_in_testable'] + r['partial_in_testable']} of {r['testable']}")
    L.append(f"- Recall over all {r['analyst_total']}: exact {len(r['exact'])}, exact + partial {len(r['exact']) + len(r['partial'])}")
    same = rec_b["exact"] == rec_a["exact"] and rec_b["partial"] == rec_a["partial"]
    L.append(f"- Same topics found before and after the fixes: {'yes' if same else 'no (before: exact ' + ', '.join(rec_b['exact']) + '; partial ' + ', '.join(rec_b['partial']) + ')'}")
    L.append("\n| Topic | Analyst | Engine (after) | Level | Note |\n|---|---|---|---|---|")
    for t in rec_a["topics"]:
        nir = f" Needs: {', '.join(t['not_in_run'])} (not in run)." if t["not_in_run"] else ""
        L.append(f"| {t['topic']} | {', '.join(t['analyst'])} | {', '.join(t['engine']) or '-'} | {t['level']} | {t['note']}{nir} |")
    return "\n".join(L) + "\n"


def cmd_score(a: argparse.Namespace) -> int:
    """Score saved runs and write the report."""
    truth = load(a.truth)
    labels = load(a.labels)["rules"]
    rb, ra = load(a.before), load(a.after)
    before, after = triage(rb, labels, "before"), triage(ra, labels, "after")
    rec_b, rec_a = topic_recall(rb, truth), topic_recall(ra, truth)
    md = render(before, after, rec_b, rec_a)
    if a.md:
        pathlib.Path(a.md).write_text(md, encoding="utf-8")
    if a.json:
        pathlib.Path(a.json).write_text(
            json.dumps({"before": before, "after": after, "recall_before": rec_b, "recall_after": rec_a}, indent=1),
            encoding="utf-8")
    sys.stdout.buffer.write(md.encode("utf-8"))
    return 0


def cmd_run(a: argparse.Namespace) -> int:
    """Run the engine (rules only) on the main report, Schedules A-D and the cost workbook of a folder."""
    # The staged copies of the documents and the saved run hold the document text: keep both outside the repository.
    store = pathlib.Path(a.store or tempfile.mkdtemp(prefix="engine_eval_")).resolve()
    if ROOT in store.parents or ROOT in pathlib.Path(a.save).resolve().parents:
        raise SystemExit("--store and --save must be outside the repository (they hold text of the documents)")
    os.environ["DRISHTI_STORE"] = str(store)
    for k in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        os.environ.pop(k, None)
    sys.path.insert(0, str(ROOT))
    from server.profile import ensure_baseline, load_profile
    from server.verify.engine import verify
    from server.api.state import stage_local_file, ingest_support, cross_validate_run, load_run, save_run, run_lock

    root = pathlib.Path(a.dataset)

    def find(pattern: str) -> pathlib.Path:
        hits = sorted(root.glob(f"**/{pattern}"))
        if not hits:
            raise SystemExit(f"not found under {root}: {pattern}")
        return hits[0]

    t0 = time.time()
    prof = load_profile(ensure_baseline())
    main_name = find("*Draft DPR (Main Report)*.pdf")
    dpr = stage_local_file(main_name, "main_report.pdf")
    run = verify(prof, [dpr], llm=None, progress=lambda *x: None, names={str(dpr): main_name.name})
    rid = run["id"]
    quiet = lambda *x: None  # noqa: E731
    sched = [stage_local_file(find(f"Schedule {x}*.pdf"), f"Schedule {x}.pdf") for x in "ABCD"]
    cost = [stage_local_file(find("Cost Estimate*.xlsx"), "cost.xlsx")]
    sup: List[Any] = []
    for cat, files in (("schedules", sched), ("boq", cost)):
        sup += ingest_support([(p.name, p) for p in files], cat, quiet, 0.0, 1.0)
    with run_lock(rid):
        r = load_run(rid)
        r["support"] = sup
        save_run(rid, r)
    cross_validate_run(rid, prof, quiet, 0.0, 1.0)
    r = load_run(rid)
    r["_wall_s"] = round(time.time() - t0, 1)
    pathlib.Path(a.save).parent.mkdir(parents=True, exist_ok=True)
    pathlib.Path(a.save).write_text(json.dumps(r, default=str), encoding="utf-8")
    print(f"saved {a.save}: {len(r['findings'])} findings in {r['_wall_s']} s (engine only, no AI)")
    return 0


def main(argv: Optional[List[str]] = None) -> int:
    """Command line entry point."""
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run", help="run the engine on the sample documents and save the run")
    r.add_argument("--dataset", required=True, help="folder that holds the NH-753B files (searched recursively)")
    r.add_argument("--save", required=True, help="where to write the run JSON")
    r.add_argument("--store", help="scratch store directory outside the repository (default: a new temporary directory)")
    r.set_defaults(fn=cmd_run)
    s = sub.add_parser("score", help="score a before and an after run against the analyst findings")
    s.add_argument("--before", required=True)
    s.add_argument("--after", required=True)
    s.add_argument("--truth", default=str(ROOT / "data" / "nh753b" / "FINAL_ANALYSIS.json"))
    s.add_argument("--labels", default=str(HERE / "engine_eval_labels.json"))
    s.add_argument("--md")
    s.add_argument("--json")
    s.set_defaults(fn=cmd_score)
    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    sys.exit(main())
