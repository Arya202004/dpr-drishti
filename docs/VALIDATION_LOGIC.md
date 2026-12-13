# DPR Drishti - validation logic

How an observation is made, matched to a source, graded and decided. This is part of deliverable 4 of the hackathon.
It describes what the code does; where a rule exists only as the analyst's practice for the NH-753B sample, it says so.
For how much to trust the output see [ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md); for the module map see
[ARCHITECTURE.md](ARCHITECTURE.md).

<!-- counts:start -->
NH-753B sample review (NH-753B Sagbara-Netrang - Draft DPR R1): **87 observations** - 3 Critical, 22 Major, 42 Minor, 20 Advisory - from 15 documents.
215 structures compared; 345 quotes confirmed on their page; 37 checks with no observation; 24 not checked.
<!-- counts:end -->

## 0. Two paths, one result shape

| Path | Input | Who produces the observations | Grade basis shown |
|---|---|---|---|
| Sample review | The 15 NH-753B documents | An analyst, who read the documents, recomputed the arithmetic and re-checked every quote; imported by `python -m server.showcase.import_analysis` from `data/nh753b/FINAL_ANALYSIS.json` | "provisional judgement" (75 observations), "standard shall clause" (9), "NHAI-source consequence" (3) |
| Upload | A DPR and supporting files a user submits | The rule engine in `server/verify`, with an optional language model for wording only | "Rule-based check" |

Both are shown through the same read model (`server/reviews.py`: `view`, `observation_view`, `adapt`), so the screens, the
source pane and the decision record do not depend on the path. Sections 1, 2 and 4 describe the engine; section 3 describes the
grading framework, which the analyst applied to the sample and the engine applies only in part (see 3.6).

## 1. Rule families

Each check is a function that calls `server/verify/common.py::add`, which stamps the check id, category, severity, confidence,
evidence, the requirement relied on and the status "For officer review". The ids below are those present in `server/verify`.

| Family | Check ids | What is tested |
|---|---|---|
| Arithmetic | `arith.column_total`, `arith.serial_dup`, `arith.serial_gap`, `estimate.line_amount`, `estimate.duplicate_line`, `estimate.unit_mismatch`, `estimate.rate_outlier`, `formula.differs` | A total equals the sum of its lines; amount = quantity x rate; serial numbers; units; one rate far from its peers |
| Chainage | `chainage.extent_conflict`, `chainage.extent_vs_length`, `chainage.gap_overlap`, `chainage.length_mismatch`, `chainage.outside_extent`, `chainage.reversed`, `geometry.curve_length` | Project extent stated twice; stated length against chainage difference; reaches that overlap or leave a gap; "to" before "from"; curve length L = pi R delta / 180 |
| Consistency | `consistency.civil_cost`, `consistency.project_cost`, `consistency.cost_unit_slip`, `consistency.structure_count`, `text.numword`, `text.duplicate`, `text.placeholder`, `date.mixed`, `contamination.nh`, `contamination.state` | One quantity stated with two values; a lakh/crore slip; a number written in words and digits that disagree; content from another project |
| Compliance and citations | `code.*` (missing, mixed, older, newer or superseded edition, not in the reference), `rule.*`, `param.*` | Citations to IRC and MoRTH documents and their editions; differences from the reference baseline and from officer-supplied rule packs |
| Structure and completeness | `structure.missing_annexure`, `structure.missing_inventory`, `structure.missing_items`, `structure.no_toc`, `structure.thin_chapter`, `missing.blank_cells`, `missing.open_items`, `table.missing`, `table.values` | Chapters or tables expected in a DPR but absent or thin; blank and open ("TBC") cells |
| Integrity | `visual.hidden_text`, `visual.unreadable`, `visual.ocr`, `visual.mixed_rev`, `visual.caption_no_figure`, `xlsx.errors`, `xlsx.external`, `xlsx.hardcoded`, `xlsx.hidden`, `xref.unresolved` | Hidden text, unreadable pages, workbook errors (`#REF!`, `#N/A`), external links, hard-coded totals, hidden sheets, unresolved cross-references |
| Cross-document | `schedule.missing`, `schedule.extra`, `schedule.chainage_shift`, `schedule.type_mismatch`, `schedule.span_mismatch`, `schedule.unreadable`, `register.count`, `register.drift`, `cross.boq_total`, `cross.extent`, `cross.dimensions`, `cross.project_identity`, `cross.chainage_outside`, `cross.fact.*`, `cross.missing.*`, `drawing.not_in_schedule`, `drawing.schedule_not_drawn`, `drawing.sheet_gap`, `geo.length_vs_dpr`, `geo.path_vs_chainage` | The technical schedule is the anchor (see 2); BOQ total against the DPR cost; drawing sheet coverage; alignment length against the DPR |

A check that raises an exception is recorded and never stops the run (`server/verify/engine.py`). A cross-document step that
crashes is recorded as "not checked" with its reason (`run["cross"]["coverage"]`) and is listed in the review's "Not checked"
list, apart from the defects (`tests/test_gate2_server.py`, `test_a_crashed_cross_check_is_recorded_as_not_checked`).

## 2. Cross-document reconciliation

### 2.1 Structures (`server/verify/schedule_match.py`)

The technical schedule lists every structure with chainage, type and span; the DPR, estimate and drawings list them again.
`register_items` reads such a table into rows (chainages accepted as `12+350`, `Km 12+350`, `12/350`; spans as `1 x 12 m`).
`match_registers` pairs the schedule with another document and reports each difference under its own heading, because "not
found" tells the officer nothing about what to fix:

| Result | Rule (constants in the module) |
|---|---|
| same | Same chainage within `SAME_M` (20 m); the nearest pair wins, same type preferred |
| type changed | Within 20 m but a different structure class |
| moved | Unmatched, same class, within `SHIFT_M` (1000 m), and the only candidate on each side. In a dense register an ambiguous pair is not called a shift, so a real missing or extra structure is not hidden |
| span differs | Same pair, spans written with the same number of dimensions and differing by more than 5 percent in any dimension |
| missing / extra | Left over on the schedule side / on the other side |

The v1 structures register (`server/registry.py`) merges rows of the same type within 250 m into one structure and flags
chainages that differ by more than 5 m. It serves uploaded runs.

### 2.2 The NH-753B register

For the sample the analyst built the register from 840 source claims (Schedule A existing, Schedule B, BOQ, plan and profile
structure boxes, DPR tables, presentation slides) into 215 structure entities, matched one to one per class family. The
agreement state of each structure uses these tolerances, printed on every row (`agreement.tolerance` in the data): agree when
the difference is 2 m or less, minor from 3 to 25 m, material above 25 m. States and counts are in
[ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 1. A structure present in fewer documents than expected is
shown with the documents that are silent.

### 2.3 Two chainage systems

An existing road and its new design carry different chainages after a realignment or bypass. NH-753B has an existing extent of
118+745 to 175+100 and a design extent of 116+670 to 172+900. Documents mix the two without labels (observation F-11), so a
chainage read from text is ambiguous. Drishti handles it in three steps, none of which guesses:

1. **Keep both.** Each structure carries `design_m` and, where known, `existing_m`; Schedule A lists existing chainages, the
   contract schedules, drawings, curve data and estimate list design chainages (`DESIGN_DOCS` in `server/corridor/geo.py`).
2. **Map existing to design** by piecewise-linear interpolation through paired chainages read from the plan-and-profile
   structure boxes that print both (81 pairs, anchored at the two project ends). The residual is stated in the data
   (`crosswalk.residual`: leave-one-out median, 90th percentile and maximum, in metres). Existing chainage inside a realignment
   or bypass is **not** mapped, because that road is abandoned there; those structures stay on the existing axis and are
   marked not comparable.
3. **Place an observation on the corridor only when unambiguous.** `observation_place` places an observation only when its own
   words name exactly one design location and the verbatim quote of one of its sources, from a design-chainage document, states
   that same chainage. Several locations, an existing chainage or an unstated chainage give "Not placed". The count placed is
   shown, not hidden (Overview and Corridor).

For uploads the engine parses chainages in metres (`server/intel/chainage.py`; `km+mmm` canonical, `parse_ch`, `project_extent`)
and does not infer which system a chainage belongs to; the benchmark lists two chainage systems among the cases it does not
exercise ([BENCHMARK.md](BENCHMARK.md)).

### 2.4 Other cross-document steps (`server/verify/cross.py`)

Identity (same NH?), parameter matrix (a parameter in each document), project extent, cost (BOQ total against the DPR cost),
coverage by document category, drawing dimensions and sheet coverage (gaps between sheets, structures drawn but not scheduled
and the reverse), alignment geometry (KMZ length against the DPR). Findings carry `scope` of `cross` or `supporting` and are
merged into the run, keeping earlier officer decisions on identical items.

## 3. Severity

### 3.1 Definitions an officer reads

From `server/severity.py` (`DEFINITIONS`), the same text as `GET /api/v2/help`:

| Grade | Meaning |
|---|---|
| Critical | If this goes forward uncorrected, the safety basis, the cost or scope, or a statutory pre-condition is wrong, and correcting it needs re-survey, re-design, re-estimation or a decision by the competent authority |
| Major | A real error or gap in something the next level relies on; it must be corrected and re-issued, or formally waived, before the next stage, but no redesign is needed |
| Minor | A real defect that would not change any decision at this stage; correct it in the next revision |
| Advisory | Not a proven defect: a point for judgement, because it depends on context or on a source that could not be verified |

Grades are defined by the remedial action they need, not by adjectives, so two officers can test a grade against the document.

### 3.2 What the card shows

Every observation of the sample carries, in `grade`: the system grade, the **basis** (what kind of reason the grade rests on),
the **consequence class** (cost, scope and extent, safety or design basis, legal or contractual, presentation only),
the **magnitude** with its figures, **why this grade**, the **stage** (DPR appraisal) and the **materiality** statement. An
example is observation F-02: class "Cost (decision-basis money)", magnitude Gross (26.16 ha at about Rs 0.33 to 0.77 Cr per ha),
materiality Rs 7.90 Cr.

### 3.3 Materiality

Materiality is **1 percent of the project's civil construction cost** (the project cost if no civil cost is found), in
`server/grading.py`. For NH-753B the civil cost is Rs 790.08 Cr (BOQ summary sheet), so materiality is Rs 7.90 Cr. The amount in
doubt is placed in a tier by its share of materiality:

| Tier | Share of materiality |
|---|---|
| Trivial | below 0.05 |
| Small | 0.05 to below 0.25 |
| Material | 0.25 to below 1 |
| Gross | 1 or more |

`tests/test_submissions.py` (`test_materiality_is_one_percent_of_civil_cost`) fixes these cut points. The same error is Material
on a small project and Trivial on a large one, which is the intended behaviour.

### 3.4 How the analyst combined them (sample)

For the NH-753B grades the analyst followed the draft framework: take the worst consequence class; read a base grade from class
and magnitude (for example cost, Gross gives Critical; cost, Material gives Major); move one step for systemic reach or for a
fix that needs re-design; lower one step when the document itself shows which value is right and the fix is a text edit;
apply floors (a headline sanction figure that is wrong by a Small amount or more is at least Major; an unmet checklist item at
the target gate is at least Major); apply caps last (a comparison with an official benchmark, not an arithmetic error, cannot
exceed Major; a heuristic cannot exceed Minor; presentation only cannot exceed Minor). Severity, confidence (how sure the
finding is real) and coverage (what was not checked) are kept as three separate things. The rules are **not NHAI policy**.

### 3.5 Provisional status

**Every grade is provisional.** The one-percent figure, the tier cut points, the floors and the caps are Drishti's draft rules,
chosen by analogy with audit materiality and quality-defect practice. They have not been tested with serving officers. The
statement is carried on the grade (`provisional_basis: true` for uploads; for the sample, `rules` reads "Graded by the analyst review against the draft
grading rules (SEVERITY_FRAMEWORK); not NHAI policy."), in the Help topic on grades, and in the footer of every printed document
(`server/printing.py`: "Grades are computed by Drishti's draft grading rules, not NHAI policy"). Where a grade rests on an NHAI
source (for example circular PC 10.2.47/2026 for service roads, observation F-79) the basis says so.

### 3.6 What the engine automates

For an upload the engine's check chooses the grade from what is at stake and then applies **ceilings** so the tool does not
over-claim (`SEV_CEIL_EXACT`, `SEV_CEIL_PREFIX` in `server/verify/common.py`): any `rule.*` or `param.*` comparison is at most
Advisory, as are `table.values`, `table.missing` and `cross.fact.design_speed`; `structure.missing_items`, `chainage.outside_extent`,
`cross.chainage_outside`, `xlsx.external`, `visual.hidden_text`, `visual.unreadable`, `geo.length_vs_dpr`, `register.count`,
`contamination.nh` and `drawing.not_in_schedule` are at most Minor. Cost, length and chainage-arithmetic conflicts are not
capped. For an upload the card shows the engine's grade, its reason, and the materiality of the project when a cost was found.
The amount-in-doubt tier (`grading.tier`) exists and is tested, but no check sets the amount on a finding yet, so the tier line
does not appear for uploads. The combination rule in 3.4 is therefore applied by the analyst for the sample and is future work for
the engine ([FUTURE_WORK.md](FUTURE_WORK.md)).

`server/approval.py::verdict` still turns the counts of Critical and Major observations in the DPR itself into an indicative
statement ("Not valid as submitted", "Valid with revisions required", "Valid") for uploaded runs. It changes no decision.

### 3.7 The officer's grade

An officer may disagree. `server/severity.py::validate_regrade` and `validate_dismiss` enforce, on the server:

- a reason code and a reason text for every re-grade; at least 20 characters when the change is two or more steps, or any
  lowering of a Critical or Major grade, otherwise at least 5;
- a lowered Critical or Major is **provisional until an officer at a later level countersigns**; until then the gates (for
  example "every Critical has a decision") use the system grade, the conservative reading;
- dismissal needs a coded reason and text for every grade;
- both grades are always shown: the system grade is never overwritten and the officer grade carries who, when, level, code and
  reason.

## 4. Evidence and sources

1. **Capture.** Each finding keeps document, page, quote, value and, for PDFs, a bounding box
   (`server/verify/evidence.py`; for the sample, `server/sourceref.py`).
2. **Re-find.** `verify_quotes` searches the quote on the cited page; a quote not found marks the finding unverified
   ("Quote not matched on every cited page").
3. **Check the value.** For the sample, every evidence value is compared with its own quote and page text; a value computed from
   quoted figures is marked `derived` and a value printed elsewhere on the same page is marked `page`
   (`tests/test_evidence_values.py`).
4. **Show.** The source button reads "Document - page N" (or sheet and range, or slide) and opens the page with the quote boxed.
   A fact with no source is shown as "not sourced" or not shown.
5. **Model text.** Where the optional model words an observation, the text is discarded unless every number in it occurs in the
   evidence (`server/llm/gemini.py`, `grounded`); text with verdict language is rejected (`tests/test_security.py`,
   `test_ai_text_with_verdict_language_is_rejected`). The model never sets a grade, a source or a decision.

## 5. Version gate for specifications

Standards change. The catalogue (`server/data/standards_catalog.json`, read by `server/standards.py`) holds, besides documents
and rules, rules of type `version-gate`: a statement that a newer edition applies from a date. The one present is R065, from
NHAI circular PC 11.128/2026: the MoRTH Specifications for Road and Bridge Works, **sixth revision**, effective 01.01.2027 and
applying to bids received on or after that date, replacing the fifth revision referred to in Schedule D. The Standards page shows
a gate as **announced** before its date and **in force** from it, and records the edition held (here the fifth). Observation F-90 uses
the gate rather than a verdict: whether the sixth revision applies to a given DPR depends on a bid date the
documents do not give, so the observation is Advisory. A document whose edition is held but not read is shown as such
([ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 4).

## 6. Decision logic after the observation

| Rule | Where |
|---|---|
| Accepting a Critical needs a coded reason and text; a Critical must be decided before the file is forwarded | `server/reviews.py`, `server/roles.py` |
| Only the current level acts; a hand-off needs a note; a return needs a reason; Level 4 concludes | `server/workflow.py`, `tests/test_workflow.py` |
| Every mutating API route is checked against a role matrix; a route without a declared policy is refused | `server/middleware.py`, `tests/test_middleware.py` |
| Every action is an append-only, HMAC-chained event; an edit, removal or re-ordering is detected | `server/trail.py`, `tests/test_v2_reviews.py` (`test_trail_is_append_only_chained_and_detects_edits_removals_and_reorders`) |
| Sanction is not decided in Drishti; it is recorded as an external outcome | `server/roles.py`, `GET /api/v2/evaluator/route` |
