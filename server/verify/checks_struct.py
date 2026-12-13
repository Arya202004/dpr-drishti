"""Completeness checks against the reference structure (chapters, tables and figures expected in a DPR).

@module    server.verify.checks_struct
@layer     verify
@stability stable
"""

from __future__ import annotations

from .common import Ctx


from ..intel.textutil import sim
from .common import add, ev


def _grouped_missing(ctx: Ctx, doc: dict, n_headings: int, chapters: list, sections: list) -> None:
    """Report every chapter and section of the reference outline that the target lacks as ONE observation.

    Why: the reference outline is a single sample DPR, so a short document lacks dozens of its headings at once.
    Dozens of separate Minor observations bury the real findings; one grouped observation with the full list
    keeps the information and lets the officer judge it in a single decision.

    Args:
        ctx: Check context.
        doc: Target document.
        n_headings: Number of headings recognised in the target.
        chapters: Reference chapters (level 1) with no counterpart.
        sections: Reference sections (level 2) with no counterpart, outside the missing chapters.
    """
    ref_doc = ctx.profile["_doc"]
    items = [
        {"num": r["num"], "title": r["title"], "level": r["level"], "ref_page": r["page"]}
        for r in chapters + sections
    ]
    ch_txt = "; ".join(f"{r['num']} {r['title']}" for r in chapters)
    sec_txt = "; ".join(f"{r['num']} {r['title']}" for r in sections[:40]) + (
        f"; and {len(sections) - 40} more" if len(sections) > 40 else ""
    )
    desc = (
        "The reference outline (one sample DPR, not an official template) has headings the target does not. "
        + (f"Chapters not found ({len(chapters)}): {ch_txt}. " if chapters else "")
        + (f"Sections not found ({len(sections)}): {sec_txt}. " if sections else "")
        + "A heading may be present under a different name or sit in another volume."
    )
    evs = [
        ev(ref_doc, r["page"], r["num"] + " " + r["title"], "reference") for r in (chapters + sections)[:4]
    ] + [ev(doc, 1, f"{n_headings} headings scanned; none matches the listed titles", "target")]
    f = add(
        ctx,
        "structure.missing_items",
        "Completeness",
        "Minor",
        f"{len(chapters)} chapter(s) and {len(sections)} section(s) of the reference outline not found",
        desc,
        evs,
        action=(
            "Check whether each topic is covered elsewhere (an annexure, another volume or a differently named "
            "heading). Ask the consultant to add what is genuinely absent."
        ),
        conf=0.6,
    )
    f["items"] = items


def check_structure(ctx: Ctx) -> None:
    """Check: Chapters and sections expected by the reference structure but missing, merged or very short
    in the DPR.

    Args:
        ctx: Check context; findings are appended to ctx.findings.

    Returns:
        None
    """
    ref = ctx.profile["outline"]
    tgt = ctx.intel[ctx.primary["id"]]["outline"]
    doc = ctx.primary
    tsecs = tgt["sections"]
    if len(tsecs) < 3:
        add(
            ctx,
            "structure.no_toc",
            "Completeness",
            "Major",
            "Target structure could not be recognised",
            (
                "No table of contents / numbered headings were detected in the target; section-level "
                "completeness could not be assessed."
            ),
            [ev(doc, 1, doc["pages"][0]["text"][:200])],
            action="Provide a text-searchable report with a table of contents.",
            conf=0.6,
        )
        return
    matched, miss_l1 = {}, []
    for r in ref["sections"]:
        if r["level"] > 2:
            continue
        cands = [
            (sim(r["title"], t["title"]) + (0.08 if t["num"] == r["num"] else 0), t)
            for t in tsecs
            if abs(t["level"] - r["level"]) <= 1
        ]
        s, t = max(cands, key=lambda x: x[0]) if cands else (0, None)
        thr = 0.55 if r["level"] == 1 else 0.62
        if s >= thr:
            matched[r["num"]] = t
        elif r["level"] == 1:
            miss_l1.append(r)
    missing_l1_nums = {r["num"] for r in miss_l1}
    miss_l2 = [
        r
        for r in ref["sections"]
        if r["level"] == 2 and r["num"] not in matched and r["num"].split(".")[0] not in missing_l1_nums
    ]
    if miss_l1 or miss_l2:
        _grouped_missing(ctx, doc, len(tsecs), miss_l1, miss_l2)

    # size anomalies
    def spans(outline, npages):
        """Span counts read from a structure description."""
        l1 = [e for e in outline["sections"] if e["level"] == 1]
        return {
            e["num"]: ((l1[i + 1]["page"] if i + 1 < len(l1) else npages + 1) - e["page"])
            for i, e in enumerate(l1)
        }

    rs, ts = spans(ref, ctx.profile["npages"]), spans(tgt, doc["npages"])
    for num, t in matched.items():
        if "." in num:
            continue
        a, b = rs.get(num), ts.get(t["num"])
        if a and b is not None and a >= 6 and b <= 0.3 * a:
            add(
                ctx,
                "structure.thin_chapter",
                "Completeness",
                "Advisory",
                f"Chapter {t['num']} '{t['title']}' is much shorter than the baseline",
                f"Baseline chapter {num} spans {a} pages; the target chapter spans {b}.",
                [
                    ev(ctx.profile["_doc"], ref["sections"][0]["page"], "", "reference", value=f"{a} pages"),
                    ev(doc, t["page"], t["num"] + " " + t["title"], value=f"{b} pages"),
                ],
                action="Check the chapter for omitted analyses, tables or drawings.",
                conf=0.5,
            )
    # annexures
    tann = tgt["annexures"]
    for a in ref["annexures"]:
        if not any(
            sim(a["title"] or a["id"], b["title"] or b["id"]) > 0.6
            or (a["id"] and a["id"] == b["id"] and a["kind"] == b["kind"])
            for b in tann
        ):
            add(
                ctx,
                "structure.missing_annexure",
                "Completeness",
                "Major",
                f"{a['kind']} {a['id']} {a['title']} not found",
                f"The baseline includes {a['kind']} {a['id']} '{a['title']}' (p. {a.get('label') or a['page']}); no similar annexure was detected in the target.",
                [ev(ctx.profile["_doc"], a["page"], f"{a['kind']} {a['id']} {a['title']}", "reference")],
                action="Request the annexure or confirm it is submitted as a separate volume.",
                conf=0.65,
            )


def check_inventory(ctx: Ctx) -> None:
    """Check: Tables and figures listed in the baseline that have no counterpart in the DPR.

    Args:
        ctx: Check context; findings are appended to ctx.findings.

    Returns:
        None
    """
    ref_items = ctx.profile["outline"]["captions"]
    tgt = ctx.intel[ctx.primary["id"]]["outline"]["captions"]
    doc = ctx.primary
    by_chapter = {}
    for r in ref_items:
        if len(r["title"]) < 6:
            continue
        ok = any(sim(r["title"], t["title"]) >= 0.7 for t in tgt if t["kind"] == r["kind"])
        if not ok:
            ch = r["no"].split(".")[0]
            by_chapter.setdefault((ch, r["kind"]), []).append(r)
    if len(tgt) < 5 or not by_chapter:
        return
    flat_items = [(ch, kind, it) for (ch, kind), its in sorted(by_chapter.items()) for it in its]
    n_t = sum(1 for _c, k, _i in flat_items if k == "table")
    n_f = len(flat_items) - n_t
    listing = "; ".join(f"{k} {it['no']} {it['title'][:50]}" for _c, k, it in flat_items[:12])
    f = add(
        ctx,
        "structure.missing_inventory",
        "Completeness",
        "Advisory",
        f"{n_t} table(s) and {n_f} figure(s) of the reference have no similarly captioned counterpart",
        "Reference tables and figures without a similar caption in the target: "
        + listing
        + (f"; and {len(flat_items) - 12} more" if len(flat_items) > 12 else "")
        + ". Captions differ between documents, so this is a prompt to look, not a defect.",
        [
            ev(ctx.profile["_doc"], it["page"], f"{k.title()} {it['no']}: {it['title']}", "reference")
            for _c, k, it in flat_items[:4]
        ],
        action="Verify that the equivalent tables and figures exist (possibly under different captions) or request them.",
        conf=0.4,
    )
    f["items"] = [{"kind": k, "no": it["no"], "title": it["title"], "ref_page": it["page"]} for _c, k, it in flat_items]
