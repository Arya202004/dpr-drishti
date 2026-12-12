"""Corpus scorer: runs the real engine over the seeded corpus and prints per-class precision and recall.

@module    tests.corpus.score
@layer     verify
@stability stable

For every case in the manifest written by :mod:`tests.corpus.make_corpus` the DPR (and its schedule or BOQ
workbook, when present) goes through ``verify`` and ``cross_validate`` exactly as the application does, with
no AI. Findings are then matched to defect classes by *detector* functions (check family and, where needed,
title), and the scorer reports:

* per class: seeded documents, detected, recall, and false-positive documents (documents of another class
  or clean documents on which this class's detector fires);
* per clean document: findings in the core families (arithmetic, chainage, consistency, schedule), findings
  of the reference-comparison families, and the total observation count;
* the list of misses.

Usage::

    python tests/corpus/score.py [--jobs N] [--write-docs] [--save-before] [--only CASE ...]

The corpus is self-made by the same team that wrote the checks, so every figure is optimistic for real
documents; it is a regression and honesty instrument, not an accuracy claim.
"""

from __future__ import annotations

import argparse
import collections
import json
import multiprocessing as mp
import os
import pathlib
import re
import shutil
import sys
import tempfile
from typing import Any, Callable, Dict, List, Tuple

ROOT = pathlib.Path(__file__).resolve().parent.parent.parent
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(HERE))

BASELINE_FAMILIES = ("structure.", "param.", "rule.", "table.", "code.", "baseline.")
COST_CHECKS = ("consistency.civil_cost", "consistency.project_cost", "consistency.cost", "cross.boq_total",
               "cross.fact.civil_cost", "cross.fact.project_cost")
BEFORE_FILE = HERE / "baseline_before.json"


def _t(f: Dict[str, Any]) -> str:
    """Lower-cased title plus description of a finding."""
    return (f.get("title", "") + " " + f.get("description", "")).lower()


# Detectors: class -> predicate over one finding. They name check families, not corpus values.
DETECT: Dict[str, Callable[[Dict[str, Any]], bool]] = {
    "boq_line": lambda f: f["check"] == "estimate.line_amount",
    "boq_total": lambda f: f["check"] == "arith.column_total",
    "chainage_gap": lambda f: f["check"] == "chainage.gap_overlap" and " gap" in f["title"].lower(),
    "chainage_overlap": lambda f: f["check"] == "chainage.gap_overlap" and "overlap" in f["title"].lower(),
    "chainage_reversed": lambda f: f["check"] == "chainage.reversed",
    "row_length": lambda f: f["check"] == "chainage.length_mismatch",
    "project_length": lambda f: f["check"] in ("chainage.extent_vs_length", "consistency.project_length"),
    "extent_conflict": lambda f: f["check"] == "chainage.extent_conflict",
    "struct_count": lambda f: f["check"] in ("consistency.structure_count", "register.count"),
    "unit_slip": lambda f: f["check"].startswith(COST_CHECKS),
    "cost_conflict": lambda f: f["check"].startswith(COST_CHECKS),
    "param_speed": lambda f: f["check"] == "consistency.design_speed",
    "param_width": lambda f: f["check"] == "consistency.carriageway_width",
    "param_life": lambda f: f["check"] == "consistency.design_life",
    "param_cbr": lambda f: f["check"] == "consistency.subgrade_cbr",
    "sched_shift": lambda f: f["check"] == "schedule.chainage_shift",
    "sched_dropped": lambda f: f["check"] == "schedule.extra",  # in the DPR, not in the schedule
    "sched_added": lambda f: f["check"] == "schedule.missing",  # in the schedule, not in the DPR
    "sched_type": lambda f: f["check"] == "schedule.type_mismatch",
    "sched_span": lambda f: f["check"] == "schedule.span_mismatch",
}
# A cost slip is a kind of cost conflict, so each detector may fire on the other's documents without penalty.
ALSO: Dict[str, Tuple[str, ...]] = {"unit_slip": ("cost_conflict",), "cost_conflict": ("unit_slip",),
                                    "boq_total": ("cost_conflict",), "project_length": ("extent_conflict",),
                                    "extent_conflict": ("project_length",), "sched_shift": ()}
# What a document of a given class legitimately also triggers (same defect seen by a second check).
SECONDARY: Dict[str, Tuple[str, ...]] = {
    "chainage_gap": ("row_length",), "chainage_overlap": ("row_length",), "chainage_reversed": ("row_length",),
    "boq_total": ("cost_conflict", "unit_slip"), "project_length": ("extent_conflict",),
    "boq_line": ("cost_conflict", "unit_slip"),  # an inflated line also moves the BOQ total away from the DPR cost
    "sched_shift": ("struct_count",), "sched_dropped": ("struct_count",), "sched_added": ("struct_count",),
    "sched_type": ("struct_count",),
}
CHAPTER_TITLES = ["engineering surveys", "socio-economic", "design standards", "traffic analysis",
                  "improvement proposals", "rate analysis", "project cost estimate", "land acquisition", "introduction"]


def _stage(path: pathlib.Path, label: str) -> pathlib.Path:
    """Copy a file into the store's content-addressed upload folder, as an upload would be."""
    from server.ingest import file_id
    from server import config
    d = config.STORE / "uploads" / file_id(path)
    d.mkdir(parents=True, exist_ok=True)
    dest = d / label
    shutil.copy(path, dest)
    return dest


def analyse(case: Dict[str, Any], corpus: pathlib.Path) -> List[Dict[str, Any]]:
    """Run one case through verify (+ cross-validation when supporting files exist) and return its findings.

    Args:
        case: Manifest entry.
        corpus: Corpus directory.

    Returns:
        The run's findings (all severities).
    """
    from server.profile import ensure_baseline, load_profile
    from server.verify.engine import verify
    from server.verify.cross import cross_validate
    from server.ingest import ingest_file
    from server import config
    import json as _json

    prof = load_profile(ensure_baseline())
    dpr = _stage(corpus / case["files"]["dpr"], f"{case['id']}_dpr.pdf")
    run = verify(prof, [dpr], llm=None, names={str(dpr): f"{case['id']}_dpr.pdf"})
    sup = []
    for role, cat in (("schedule", "schedules"), ("boq", "boq")):
        if role in case["files"]:
            ext = pathlib.Path(case["files"][role]).suffix
            name = f"{case['id']}_{role}{ext}"
            dest = _stage(corpus / case["files"][role], name)
            d = ingest_file(dest, name)
            sup.append({"id": d["id"], "name": name, "category": cat, "path": str(dest), "npages": d["npages"], "kind": d["kind"]})
    if sup:
        run["support"] = sup
        config.write_atomic(config.STORE / "runs" / f"{run['id']}.json", _json.dumps(run, default=float))
        run = cross_validate(run, prof)
    return run["findings"]


_WORK: Dict[str, Any] = {}


def _init_worker() -> None:
    """Give each worker process its own throw-away store before ``server`` is imported."""
    os.environ["DRISHTI_STORE"] = tempfile.mkdtemp(prefix="drishti_corpus_")
    os.environ["DRISHTI_MOCK_LLM"] = "1"
    os.environ["DRISHTI_WORKERS"] = "1"  # pool workers are daemonic and may not start their own process pools
    os.environ.pop("GEMINI_API_KEY", None)


def _job(arg: Tuple[Dict[str, Any], str]) -> Tuple[str, List[Dict[str, Any]]]:
    """Worker entry point: analyse one case and return slim findings (check, severity, title, description, confidence)."""
    case, corpus = arg
    fs = analyse(case, pathlib.Path(corpus))
    slim = [{k: f.get(k) for k in ("check", "severity", "title", "description", "confidence", "category")}
            for f in fs]
    return case["id"], slim


def chapters_listed(findings: List[Dict[str, Any]]) -> List[str]:
    """Baseline chapter names mentioned by completeness findings (single or grouped).

    Args:
        findings: Slim findings of one document.

    Returns:
        Lower-case chapter keywords found in structure.missing_* findings.
    """
    txt = " ".join(_t(f) for f in findings if f["check"].startswith("structure.missing_chapter")
                   or f["check"] == "structure.missing_items")
    return [c for c in CHAPTER_TITLES if c in txt]


def score(man: Dict[str, Any], results: Dict[str, List[Dict[str, Any]]]) -> Dict[str, Any]:
    """Compute per-class recall/precision and clean-document noise from findings.

    Args:
        man: Corpus manifest.
        results: Findings per case id.

    Returns:
        ``{classes: {cls: {...}}, clean: {...}, misses: [...]}``.
    """
    cases = man["cases"]
    out: Dict[str, Any] = {"classes": {}, "misses": [], "fp_detail": []}
    for cls, det in DETECT.items():
        seeded = [c for c in cases if c["cls"] == cls]
        hit = [c for c in seeded if any(det(f) for f in results[c["id"]])]
        out["misses"] += [f"{c['id']} ({man['classes'][cls]})" for c in seeded if c not in hit]
        fp = []
        for c in cases:
            if c["cls"] == cls or c["cls"] in ALSO.get(cls, ()) or cls in SECONDARY.get(c["cls"] or "", ()):
                continue
            n = [f for f in results[c["id"]] if det(f)]
            if n:
                fp.append((c["id"], len(n)))
        out["classes"][cls] = {"seeded": len(seeded), "detected": len(hit), "fp_docs": len(fp),
                               "fp_findings": sum(n for _, n in fp), "fp_ids": [i for i, _ in fp]}
    # missing chapters are scored per chapter
    tp = fn = fp = 0
    for c in cases:
        listed = set(chapters_listed(results[c["id"]]))
        dropped = {k for k in CHAPTER_TITLES if any(k in d.lower() for d in c.get("dropped", []))}
        tp += len(listed & dropped)
        fn += len(dropped - listed)
        fp += len(listed - dropped)
        if dropped - listed:
            out["misses"].append(f"{c['id']} (chapter not listed: {', '.join(sorted(dropped - listed))})")
        if listed - dropped:
            out["fp_detail"].append(f"{c['id']}: chapters wrongly listed {sorted(listed - dropped)}")
    out["classes"]["missing_chapter"] = {"seeded": tp + fn, "detected": tp, "fp_docs": fp, "fp_findings": fp, "fp_ids": []}
    clean = [c for c in cases if c["clean"]]
    core_n, base_n, tot_n, maj_docs, core_docs = [], [], [], 0, 0
    by_check: collections.Counter = collections.Counter()
    for c in clean:
        fs = results[c["id"]]
        core = [f for f in fs if not f["check"].startswith(BASELINE_FAMILIES) and f["severity"] in ("Critical", "Major", "Minor")]
        base = [f for f in fs if f["check"].startswith(BASELINE_FAMILIES)]
        core_n.append(len(core))
        base_n.append(len(base))
        tot_n.append(len(fs))
        maj_docs += any(f["severity"] in ("Critical", "Major") for f in fs)
        core_docs += bool(core)
        by_check.update(f["check"] for f in core)
    n = max(1, len(clean))
    out["clean"] = {"docs": len(clean), "core_per_doc": round(sum(core_n) / n, 2), "docs_with_core": core_docs,
                    "baseline_per_doc": round(sum(base_n) / n, 1), "total_per_doc": round(sum(tot_n) / n, 1),
                    "docs_with_major_or_critical": maj_docs, "core_by_check": dict(by_check.most_common())}
    seeded_all = [c for c in cases if not c["clean"]]
    out["totals"] = {"seeded_docs": len(seeded_all), "clean_docs": len(clean)}
    return out


def table(res: Dict[str, Any], before: Dict[str, Any], man: Dict[str, Any]) -> str:
    """Render the per-class results as a Markdown table (with the stored BEFORE column when available).

    Args:
        res: Output of :func:`score`.
        before: Earlier output of :func:`score` or {}.
        man: Corpus manifest (class descriptions).

    Returns:
        Markdown table text.
    """
    rows = ["| Defect class | Seeded | Detected | Recall | FP docs | Precision |" + (" Before: recall / FP docs |" if before else ""),
            "|---|---|---|---|---|---|" + ("---|" if before else "")]
    T = D = F = 0
    for cls, r in res["classes"].items():
        s, d, fp = r["seeded"], r["detected"], r["fp_docs"]
        T, D, F = T + s, D + d, F + fp
        prec = f"{d / (d + fp) * 100:.0f} % ({d}/{d + fp})" if d + fp else "n/a"
        line = f"| {cls} | {s} | {d} | {d / s * 100:.0f} % | {fp} | {prec} |" if s else f"| {cls} | 0 | 0 | n/a | {fp} | n/a |"
        if before and cls in before["classes"]:
            b = before["classes"][cls]
            line += f" {b['detected']}/{b['seeded']} ({b['detected'] / max(1, b['seeded']) * 100:.0f} %) / {b['fp_docs']} |"
        rows.append(line)
    tot = f"| **Total** | **{T}** | **{D}** | **{D / max(1, T) * 100:.0f} %** | **{F}** | **{D / max(1, D + F) * 100:.0f} % ({D}/{D + F})** |"
    if before:
        bt = sum(r["seeded"] for r in before["classes"].values())
        bd = sum(r["detected"] for r in before["classes"].values())
        bf = sum(r["fp_docs"] for r in before["classes"].values())
        tot += f" {bd}/{bt} ({bd / max(1, bt) * 100:.0f} %) / {bf} |"
    rows.append(tot)
    return "\n".join(rows)


def write_docs(res: Dict[str, Any], before: Dict[str, Any], man: Dict[str, Any]) -> None:
    """Write ``docs/BENCHMARK.md`` from the measured results (nothing in the file is typed by hand).

    Args:
        res: Output of :func:`score` for the current engine.
        before: Output of :func:`score` for the engine before the fix wave (``baseline_before.json``), or {}.
        man: Corpus manifest.
    """
    cl, bc = res["clean"], before.get("clean", {})
    n_seed = res["totals"]["seeded_docs"]
    support = HERE / "support_benchmark.md"
    sup = support.read_text(encoding="utf-8") if support.exists() else "(run `python tests/benchmark.py --write-docs` to add it)\n"
    desc = "\n".join(f"- `{k}`: {v}" for k, v in man["classes"].items())
    misses = "\n".join(f"- {m}" for m in res["misses"]) or "- none on this corpus"
    text = f"""# Engine benchmark (self-made corpus)

**This is a regression and honesty instrument, not an accuracy claim.** The corpus was written by the team that wrote
the checks, from the same family of templates, so every figure below is optimistic for real documents. Real-world
precision and recall have not been measured. A different random seed gives a different draw of the same generator,
not independent data.

## How it is built and scored

`python tests/corpus/make_corpus.py` generates {len(man['cases'])} synthetic documents from a fixed seed
({n_seed} with exactly one planted defect, {cl['docs']} clean). They vary in font family and size, heading style,
table style (ruled, horizontal rules only, borderless), page furniture, contents page, chainage notation
(`Km 12+350`, `Ch. 12+350`, `12/350`), money units (crore, lakh, million, rupees) and the wording of key sentences.
Some clean documents carry legitimate traps: a test stretch with its own chainage range, service-road sub-stretches,
costs below Rs 100 crore, costs written in lakh or million. A few seeded documents word the planted parameter in a
way the engine's lexicon cannot read, so a miss is possible and shown.

`python tests/corpus/score.py --write-docs` runs the real engine (no AI) on every document, as the application does
(DPR verification, then cross-validation for the supporting schedule or BOQ), matches findings to defect classes by
the check that produced them, and writes this file. *Seeded* is the number of documents with that defect, *Detected*
those in which the matching check fired, *FP docs* the documents of any other kind (clean or seeded with something
else) on which that class's check fired, and *Precision* is detected / (detected + FP docs). For `missing_chapter` the
unit is the dropped chapter, not the document. Where one planted defect legitimately shows up in a second check
(a stated BOQ total also moves the cost conflict) the second check is not counted as a false positive.

## Results by defect class

{table(res, before, man)}

*Before* is the engine at the start of this fix wave, measured on the same corpus with the same scorer.

## Clean documents

| Measure (per clean document) | Before | Now |
|---|---|---|
| Findings in the core families (arithmetic, chainage, consistency, schedule) | {bc.get('core_per_doc', 'n/a')} | {cl['core_per_doc']} |
| Clean documents with at least one core finding | {bc.get('docs_with_core', 'n/a')} of {cl['docs']} | {cl['docs_with_core']} of {cl['docs']} |
| Reference-comparison findings (structure, parameter, rule, table, code) | {bc.get('baseline_per_doc', 'n/a')} | {cl['baseline_per_doc']} |
| Total observations | {bc.get('total_per_doc', 'n/a')} | {cl['total_per_doc']} |
| Clean documents with a Major or Critical finding | {bc.get('docs_with_major_or_critical', 'n/a')} of {cl['docs']} | {cl['docs_with_major_or_critical']} of {cl['docs']} |

The reference-comparison findings come from comparing the document with one sample DPR (the built-in baseline). They are
Advisory or Minor, and the many "section missing" items are now one grouped observation with the full list. The
remaining ones (parameters stated differently from the sample, citations without an edition) say nothing about
correctness.

## Misses and known weaknesses on this corpus

{misses}

Known limits that the corpus does not exercise: chainages written as `12 km 350 m` or as metres only, two chainage
systems after a realignment, scanned pages, a table that continues over a page break, and wording the lexicon has not
seen. A structure moved by more than 1 km is reported as one missing and one extra, not as a shift. A count in the
text of only the new or replaced structures is not compared with the full register.

## Supporting-document benchmark on the bundled sample

{sup}
Here the "false positives" are findings of the same checks on the clean copy (the sample DPR carries its own planted
BOQ errors, which is why two remain), and register rows are counted only on the register file. A dropped structure
that is replaced by a different type within 20 m is reported as a type change, so it counts once for the "dropped"
and once for the "added" row.

## Defect classes

{desc}
"""
    (ROOT / "docs" / "BENCHMARK.md").write_text(text, encoding="utf-8")


def main() -> int:
    """CLI entry point.

    Returns:
        Process exit code (0).
    """
    ap = argparse.ArgumentParser(description="Score the engine on the seeded corpus")
    ap.add_argument("--jobs", type=int, default=max(1, min(6, (os.cpu_count() or 2) - 1)))
    ap.add_argument("--corpus", default=None, help="existing corpus directory (default: generate into a temp dir)")
    ap.add_argument("--write-docs", action="store_true")
    ap.add_argument("--save-before", action="store_true", help="store this result as the BEFORE snapshot")
    ap.add_argument("--only", nargs="*", default=None)
    ap.add_argument("--seed", type=int, default=20260101, help="corpus seed (a different seed is a fresh hold-out draw)")
    a = ap.parse_args()
    import make_corpus as MC
    corpus = pathlib.Path(a.corpus) if a.corpus else pathlib.Path(tempfile.mkdtemp(prefix="drishti_corpus_files_"))
    man = MC.build_corpus(corpus, a.seed) if not a.corpus else json.loads((corpus / "manifest.json").read_text(encoding="utf-8"))
    if a.only:
        man = dict(man, cases=[c for c in man["cases"] if c["id"] in a.only])
    jobs = [(c, str(corpus)) for c in man["cases"]]
    if a.jobs > 1:
        with mp.Pool(a.jobs, initializer=_init_worker) as pool:
            results = dict(pool.map(_job, jobs, chunksize=1))
    else:
        _init_worker()
        results = dict(_job(j) for j in jobs)
    res = score(man, results)
    before = json.loads(BEFORE_FILE.read_text(encoding="utf-8")) if BEFORE_FILE.exists() and not a.save_before else {}
    md = table(res, before, man)
    print(md)
    cl = res["clean"]
    print(f"\nClean documents ({cl['docs']}): core findings per doc {cl['core_per_doc']} "
          f"(docs with any: {cl['docs_with_core']}), reference-comparison findings per doc {cl['baseline_per_doc']}, "
          f"total observations per doc {cl['total_per_doc']}, docs with Major/Critical: {cl['docs_with_major_or_critical']}")
    print("core findings on clean docs by check:", cl["core_by_check"])
    print("\nMisses:\n  " + "\n  ".join(res["misses"]))
    print("\nFalse-positive docs by class:")
    for cls, r in res["classes"].items():
        if r["fp_ids"]:
            print(f"  {cls}: {r['fp_ids'][:12]}")
    for line in res["fp_detail"]:
        print("  ", line)
    if a.write_docs:
        write_docs(res, before, man)
    if a.save_before:
        BEFORE_FILE.write_text(json.dumps(res, indent=1), encoding="utf-8")
    (HERE / "last_result.json").write_text(json.dumps({"res": res, "results": results}, indent=1), encoding="utf-8")
    return 0


if __name__ == "__main__":
    sys.exit(main())
