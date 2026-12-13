# Engine against the analyst: what the rule engine finds on the NH-753B files, and what it does not

**Status: a measurement on one project, in-sample. Not an accuracy claim.** The engine's guards were written after
its false positives on these same files had been read, so the "after" precision is an in-sample figure; it says the
known false positives are gone, not that a new project will be as clean. Every finding the engine makes is a prompt
for an officer ("For officer review"), never a decision.

## Method

1. **Run.** The rule engine (`server.verify.engine.verify`, then `ingest_support` for Schedules A-D and the cost
   workbook, then `cross_validate_run`; baseline profile, no Gemini, no network) on six files: the draft DPR main
   report (77 pages), Schedules A, B, C and D, and the cost-estimate workbook. The other nine documents of the set
   (presentation, traffic and pavement reports, drawings, curve report, KMZ) were not part of the run.
   `python scripts/engine_eval.py run --dataset <folder> --save <file>` repeats it.
2. **Ground truth.** The analyst's 87 verified findings (`data/nh753b/FINAL_ANALYSIS.json`), each with its sources.
3. **Triage.** Every Critical and Major engine finding was opened, its cited quote read on the page, and judged
   true positive (TP), duplicate (DUP), false positive (FP) or unverifiable (UNV). Where a figure was in the cost
   workbook the cell and its formula were read as well. The judgements and reasons are in
   `scripts/engine_eval_labels.json`; a Critical or Major finding without a label is scored as not true.
4. **Fixes** (all in `server/verify/` and `server/intel/params.py`; unit tests in `tests/test_engine_precision.py`,
   built from small made-up tables and sentences, no NHAI text, and they pass without the dataset):
   - a figure on a line that is a levy or another basis ("GST @ 18% on Civil Cost", "Civil Cost with GST", "Civil
     Cost + Utility Shifting + ... + GST") is no longer read as the civil or project cost;
   - two formula-labelled totals on one cost build-up page are treated as sub-totals of one sheet;
   - a workbook total is compared with both the civil cost and the project cost of the report;
   - a row that gives one length per side is accepted when the lengths add up to the reach; a length column that
     rarely agrees with the chainages is not trusted; rows describing barriers, drains, walls, a repeated length
     or a dash for the other side are marked weak;
   - a total labelled for a subset ("Total PCC Lined Drain") or 20 times smaller than the column sum is marked weak;
   - Schedule A (existing site) is no longer the anchor against which the proposed works are compared, tables headed
     "existing" are left out of proposed-register comparisons, and register counts are not compared across an
     existing and a proposed document;
   - a schedule row that is a reach (`120+620` to `121+800`) matches a structure of the same type placed inside it;
   - "missing" and "extra" structures are weak unless at least 80 % of the structures could be paired;
   - a type mismatch on a row naming two types ("Underpass/Flyover") is weak;
   - a gap in a table that is only partly continuous is weak;
   - `xlsx.errors` is Critical only when the error is in a recap or summary sheet (it was also Critical for item
     abstracts; the analyst grades the same findings Major).
   A weak finding is capped at Minor, has its confidence set to at most 0.4, carries the tag `needs-officer-check`
   and states the reason in its description (`weak=` in `server/verify/common.py::add`). It keeps its evidence,
   page and quote.

## Regenerate

```
python scripts/engine_eval.py run   --dataset "<NH-753B folder>" --save "%TEMP%\engine_eval\engine_after.json"
python scripts/engine_eval.py score --before "%TEMP%\engine_eval\engine_before.json" --after "%TEMP%\engine_eval\engine_after.json" \
       --truth data/nh753b/FINAL_ANALYSIS.json --md "%TEMP%\engine_eval\engine_eval.md"
```

`engine_before.json` is the same `run` on the commit before this branch (`9cbb419`). Keep the saved runs and the
scratch store outside the repository: they hold text of the documents (the script refuses a path inside the repo).
The tables below are the output of the second command, unedited.

## Results (generated)

### 1. Run summary

| | Before (unmodified engine) | After (this branch) |
|---|---|---|
| Findings | 92 | 81 |
| Critical | 4 | 0 |
| Major | 13 | 1 |
| Minor | 44 | 49 |
| Advisory | 31 | 31 |
| Marked 'needs officer check' | 0 | 11 |
| Wall time, six files (s) | 109.0 | 70.1 |

### 2. Precision of Critical and Major findings

| | Before | After |
|---|---|---|
| Critical + Major findings | 17 | 1 |
| True positive | 1 | 1 |
| Duplicate of a real finding | 0 | 0 |
| False positive | 11 | 0 |
| Unverifiable | 5 | 0 |
| Unlabelled (counted as not true) | 0 | 0 |
| Precision, strict (TP / all) | 6 % | 100 % |
| Precision, decided only (TP / (TP + FP)) | 8 % | 100 % |

#### Before: every Critical and Major finding

| Id | Sev | Check | Title | Verdict | Reason |
|---|---|---|---|---|---|
| OBS-001 | Critical | `consistency.civil_cost` | Civil construction cost: conflicting values (790.152 vs 151.277) | FP | second figure is the 18 % GST line printed under the civil cost |
| OBS-002 | Major | `chainage.length_mismatch` | Length ≠ chainage difference (166+800–167+450) | FP | the row has two length columns (left and right); together they equal the reach |
| OBS-003 | Major | `chainage.length_mismatch` | Length ≠ chainage difference (169+600–170+100) | FP | the row has two length columns (left and right); together they equal the reach |
| OBS-004 | Major | `chainage.length_mismatch` | Length ≠ chainage difference (170+300–171+350) | FP | the row has two length columns (left and right); together they equal the reach |
| OBS-005 | Major | `consistency.project_cost` | Total project cost: conflicting values (1252.68 vs 1064.43) | FP | 1064.43 is a printed sub-total of the same build-up, not a second project cost |
| XV-001 | Critical | `arith.column_total` | Column total does not equal sum of items (p. Culvert) | FP | the 'total' in that column is a cost per running metre (a ratio), not a sum |
| XV-002 | Critical | `xlsx.errors` | 20 formula error cell(s) in visible sheets (ABS Retaining., ABS-Re wall, Abs-Misc, MES Toe | TP | formula errors exist in the item-abstract sheets and drop items from totals |
| XV-003 | Critical | `cross.fact.project_cost` | Total project cost: DPR states 1252.68, boq & cost estimates state 790.08 | FP | compares the total project cost with the civil cost of the workbook |
| XV-004 | Major | `chainage.length_mismatch` | Length ≠ chainage difference (148+250–149+560) | FP | slip road on one side is 1,060 m by design; the reach is longer than the road |
| XV-005 | Major | `chainage.length_mismatch` | Length ≠ chainage difference (120+620–121+220) | UNV | barrier rows list a per-side length shorter than the reach; no source says it must equal the reach |
| XV-006 | Major | `chainage.length_mismatch` | Length ≠ chainage difference (124+360–124+600) | UNV | barrier rows list a per-side length shorter than the reach; no source says it must equal the reach |
| XV-007 | Major | `chainage.gap_overlap` | Chainage gap of 130 m between 122+790 and 122+920 | UNV | list of separate reaches in a facilities schedule; a gap may be deliberate |
| XV-008 | Major | `arith.column_total` | Column total does not equal sum of items (p. Mes-Drain) | UNV | the total formula contains a typed deduction, so the total is not the sum of its rows (read from the cell formula); the analyst did not record this sheet, so it is engine-only and a minor typed-override at most, not a Major |
| XV-009 | Major | `schedule.chainage_shift` | 1 structure(s) sit at a different chainage in the schedule and in NH 753B Draft DPR (Main  | FP | a flyover with its slip road is listed as a reach in the schedule; the report places the flyover inside that reach |
| XV-010 | Major | `schedule.type_mismatch` | 1 structure(s) have a different type in the schedule and in NH 753B Draft DPR (Main Report | FP | compares a culvert of the existing-site Schedule A with a new underpass of the report |
| XV-011 | Major | `schedule.missing` | 143 structure(s) in the Technical Schedule are not found in NH 753B Draft DPR (Main Report | FP | the report lists only the major structures and the schedule set includes the existing-site inventory |
| XV-012 | Major | `schedule.extra` | 17 structure(s) in NH 753B Draft DPR (Main Report)-R1.pdf are not in the Technical Schedul | UNV | set difference between two partly read registers; individual rows not confirmed |

#### After: every Critical and Major finding

| Id | Sev | Check | Title | Verdict | Reason |
|---|---|---|---|---|---|
| XV-001 | Major | `xlsx.errors` | 20 formula error cell(s) in visible sheets (ABS Retaining., ABS-Re wall, Abs-Misc, MES Toe | TP | formula errors exist in the item-abstract sheets and drop items from totals |

#### False positives and unverifiable findings remaining at Critical / Major (after): 0

- none

### 3. Recall against the analyst's findings

The analyst recorded 87 findings (Critical 3, Major 22, Minor 42, Advisory 20). The run contained: cost, main, schA, schB, schC, schD. 31 analyst findings need only those documents; a further 38 need at least one more document.

- Reproduced exactly (engine finding states the same defect): 4 of 87: F-20, F-21, F-27, F-76
- Reproduced in part (same place or topic): 3: F-50, F-64, F-78
- Recall over findings testable with this run: exact 3 of 31, exact + partial 5 of 31
- Recall over all 87: exact 4, exact + partial 7
- Same topics found before and after the fixes: yes

| Topic | Analyst | Engine (after) | Level | Note |
|---|---|---|---|---|
| Formula errors (#REF!, #N/A) in the cost workbook | F-20, F-21, F-27 | XV-001 | exact |  |
| Hidden sheets that carry other-project content | F-50 | XV-038 | partial | engine reports that sheets are hidden, not what they contain |
| Typed overrides inside workbook formulas | F-27 | XV-029 | partial | engine counts formulas with embedded constants; the analyst's examples are other cells |
| Cost build-up: sub-total / total labelled with formulas | F-64 | OBS-013 | partial | after the fix this is a question to the officer, not a claim of two different project costs |
| Other-project text in the report (regression of another state) | F-76 | OBS-033 | exact | one of the points in the analyst finding Needs: pavement (not in run). |
| Design subgrade CBR 10 % (design value stated) | F-78 | OBS-031 | partial | engine compares with a reference baseline; the analyst's point is the unsupported 13 % borrow layer Needs: pavement (not in run). |
| Forest area stated four ways | F-01, F-17 | - | none | no check compares areas (ha) across chapters; land_area is extracted but not compared Needs: ppt (not in run). |
| Land requirement does not reconcile | F-02 | - | none | same: no area comparison; the other total is in the presentation, which was not in the run Needs: ppt (not in run). |
| Bituminous concrete thickness against Schedule B minimum | F-05 | - | none | no check reads a minimum from a schedule clause and compares layer thicknesses Needs: pavement, tcs (not in run). |
| Structure chainages: estimate vs binding schedule | F-09, F-10, F-33 | - | none | schedule matching works on tables; the estimate sheets were read, but the pairs reported are not these Needs: tcs (not in run). |
| Structure counts across documents | F-07, F-35, F-89 | - | none | counts are compared only between documents with a chainage table of the same class Needs: ppt (not in run). |
| Cost totals: Table 10-1 vs estimate (0.07 Cr apart) | F-08, F-04 | - | none | the difference is inside the 2 % tolerance used to call two costs the same Needs: ppt (not in run). |
| Schedule row and total arithmetic (rows do not add up) | F-82, F-83, F-84, F-85, F-86 | - | none | totals printed outside a ruled table, or off by a few metres, are skipped by the 0.05 % guard Needs: tcs (not in run). |
| Curve report: radius, spiral, gradient, superelevation | F-13, F-38, F-45, F-46, F-47 | - | none | curve report not in the run and no geometric check exists Needs: curve, pp (not in run). |
| Traffic and pavement design (PCU, MSA, VDF, CBR basis) | F-16, F-42, F-70, F-71, F-72, F-73 | - | none | traffic and pavement reports not in the run Needs: pavement, ppt, traffic (not in run). |
| Drawings: TCS, road furniture, plan and profile | F-31, F-32, F-34, F-36, F-37, F-40 | - | none | drawings not in the run; the engine reads only the text layer of a drawing Needs: rfd, tcs (not in run). |

## What these numbers do and do not say

- **Precision of Critical and Major went from 1 true in 17 to 1 true in 1; the second number is tiny.** Seven kinds
  of Critical and Major false positive are gone (a GST line read as civil cost, a printed sub-total read as a second
  project cost, a workbook civil total compared with the report's project total, side-specific lengths, a ratio
  read as a total, existing-site Schedule A against proposed works, a reach row matched to a point). Only one
  Critical or Major finding is left, so "100 %" is not a rate to quote. The honest summary is: on these files the
  top of the list no longer contains a known false claim. It is in-sample (see above).
- **Nothing real was dropped from the list.** The one true Critical or Major finding (the formula errors) is
  kept, now at Major because the error cells are in item abstracts and not in the recap sheet. One more observation
  was reopened by reading its cell formula: the Mes-Drain total hides a typed deduction. It is real but not
  recorded by the analyst (engine-only, labelled unverifiable) and it is now a Minor "needs officer check".
- **Recall is low and was not improved.** The engine reproduces 4 of the analyst's 87 findings exactly and 3 more in
  part. It finds none of the three Critical findings (forest area, land requirement, bituminous-concrete
  thickness). Reasons, per topic, are in the table above: the engine has no check that compares areas (ha) across
  chapters, none that reads a minimum from a schedule clause, none that works on a curve report or drawing
  geometry, and its cost comparison tolerates 2 % (the 0.07 crore difference between two printed totals is inside
  it). Half of the analyst's findings also need documents that were not in this run.
- **Weak findings may hide real ones.** Capping the schedule comparisons (51 missing, 17 extra) at Minor stops a
  false Major but also means a real missing structure would show at Minor. An officer who wants the full list
  should filter on the tag `needs-officer-check`.
- **Timing.** The "before" run was made while the test suite was also running, the "after" run on an idle machine;
  the difference (109 s and 70 s) is not a speed-up. The audit measured about 115 s for the same six files.
- **Not triaged.** The 49 Minor and 31 Advisory findings after the fixes were not individually judged, except
  the ones the audit and this work looked at. The residual false-positive risk is highest in: schedule matching
  (tables read by pattern; a register read from a differently laid out schedule),
  the cost-line guard (a real cost written after a levy word within 28 characters, such as "incl. 18% GST, the
  total civil cost is Rs X", would now be dropped), column totals in workbooks
  (derived columns such as rates), and length checks where the "length" column is not the reach length. Findings
  that compare with the built-in baseline (`param.*`, `code.*`, `table.*`) are Advisory by design and say so.
- **One project.** Nothing here shows how the engine behaves on another DPR. The self-made benchmark
  (`docs/BENCHMARK.md`, `python tests/corpus/score.py`) is unchanged by this work: 46 of 48 planted defects found,
  0 false-positive documents, the same two known misses (design speed and design life given two values). One
  planted defect in the bundled sample (three wrong widening lengths) was lost by an earlier, stricter version of the
  length guard and is found again.

## How an officer should read an engine finding

1. Every finding is a **machine finding for officer review**. It is not an observation of the analyst and not an
   approval or rejection.
2. Read the **quote and page** first. If the quote does not show the claim, dismiss it; do not rely on the title.
3. A finding tagged **`needs-officer-check`** says why its extraction is weak (for example "the row carries one
   length per side", "only 8 of 40 structures could be paired"). Treat it as a question.
4. A Critical or Major engine finding is rare after these fixes; that does not mean the DPR is clean. Most of what
   an analyst finds in this kind of package (area and cost reconciliation between chapters, standards compliance,
   design geometry, drawings) is outside what the engine reads. Use the analyst-style review for those.
5. Severity of the engine is a ceiling on how loudly a rule may speak, not a grade of the consequence. The
   consequence grade (against the project's materiality) is the officer's.
