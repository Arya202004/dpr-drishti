# DPR Drishti - performance, accuracy and limitations

An assessment of how far the output can be trusted, how that was established, and what has not been done. Written to be
read without the team: every figure is either computed from a file named beside it or stated with its source. This is part of
deliverable 4. Page speed and load are in [PERFORMANCE.md](PERFORMANCE.md) and are not repeated here.

<!-- counts:start -->
NH-753B sample review (NH-753B Sagbara-Netrang - Draft DPR R1): **87 observations** - 3 Critical, 22 Major, 42 Minor, 20 Advisory - from 15 documents.
215 structures compared; 345 quotes confirmed on their page; 37 checks with no observation; 24 not checked.
<!-- counts:end -->

**Read this first.** There are two different bodies of evidence, and they must not be mixed.

0. **How results are labelled.** The reference analysis carries one statement wherever it is exported or described: "Reference analysis, prepared offline with AI assistance and checked against the source pages; for officer review." Screens show only the short chip ("Reference analysis, for officer review"). Findings the rule engine raises on uploaded files carry the chip "Machine finding, for officer review"; those it is unsure of also carry "Needs officer check" with the reason in the detail pane. None of these labels is an approval.
1. The **87 observations and 215 structures** of the NH-753B review are an **analyst-verified import**, not live engine output.
   Their reliability rests on the verification described in section 1.
2. The **rule engine** (`server/verify`), which processes documents a user uploads, has been measured only on **constructed**
   material written by the same team (section 3). Its precision and recall on real DPRs are **not known**, and it has **not**
   been run on the NH-753B documents.

## 1. How the 87 observations and 215 structures were verified

### 1.1 Method

The method is recorded in the data itself (`data/nh753b/FINAL_ANALYSIS.json`, key `method`) and summarised here.

1. **Two analyses, then a third reading.** One set of findings came from the reports and contract schedules (43 findings), one
   from the drawings, alignment and cost workbook (51). A second reviewer, independent of the first, re-checked each against
   the documents; a consolidation step then merged and de-duplicated them.
2. **Re-reading, not re-asking.** Every cited cell of the cost workbook was re-opened and the arithmetic recomputed (forest and
   land areas, the financing base, unpriced items, the normative comparison, culvert and bridge counts). The presentation was
   re-read including grouped shapes. PDF pages were re-extracted; plan-and-profile structure boxes were parsed by word geometry
   (269 boxes); curve-report rows were recomputed (superelevation, side friction, speed sections, tangents, gradients) and compared
   with Schedule D.
3. **Structure register.** Built from 840 source claims into 215 structure entities, matched one to one within each class
   family by chainage windows (bridges, grade separators and foot overbridges 50 m; culverts the smaller of 25 m and 0.4 of the
   neighbour spacing; a second pass at 100 m for items found in one source only). The existing-to-design chainage map uses 81
   paired boxes.
4. **Grading** against the draft framework, target gate appraisal, materiality Rs 7.90 Cr ([VALIDATION_LOGIC.md](VALIDATION_LOGIC.md)
   section 3).
5. **Evidence audit.** Every evidence value was tested against its own quote and its page text; every PDF quote was re-tested for
   verbatim text, a bounding box, and box content. The rule is now enforced by `tests/test_evidence_values.py`.

Outcome recorded in the data (`summary`): of the 51 drawing, alignment and cost findings, 38 were confirmed and 10 confirmed with
a correction, and 3 were rejected; of the 43 reports and schedules findings 26 were confirmed, 15 confirmed with a correction,
and 2 were rejected, with 5 new findings added by the verifier. Five findings in all were rejected and are kept in the data
(`rejected`) with the reason, so a reader can see what was considered and refused. The 87 final observations are 13 merged from
both sets, 6 new cross-document and 68 carried from one set.

### 1.2 Corrections independent verification found

The verification changed the result; examples that are in the data (`origins[].note`, `rejected[]`):

| Item | What the first pass said | What verification found | Effect |
|---|---|---|---|
| Wildlife clearance (F-60) | Critical: clearance missing | The "100 km" remark sat on the wrong table row; the real defect is a status with no stated basis while 2.76 km of road lies in the sanctuary | Lowered to Major |
| Land requirement (F-02), forest area (F-01) | Major | The arithmetic is exact and the sums at stake exceed materiality | Raised to Critical |
| Flexible service-road life (F-79) | "The 6-year life has no stated basis" | The basis is stated in the pavement report (circular, construction period plus 6 years) | Claim withdrawn; stronger points added (rigid required by Schedule B; rainfall) |
| Economic analysis (F-67) | "No net-benefit figure" | Table 13-1 does print one; what is missing is the discount rate, benefit-cost ratio, sensitivity and FIRR | Statement corrected |
| Superelevation at one curve | Drawing contradicts itself | The diagram labels sit at a different curve; no contradiction | Rejected |
| Four curves of 301 m radius | No widening applied | The rule requires widening only for 101 to 300 m | Rejected |
| Missing chapters of the main report | Chapters absent | Those belong to other DPR volumes not provided | Rejected as framed; recorded as "volumes not provided" |
| Rigid-pavement traffic of 3,483 CVPD | Not reconciled | It is exactly the 2028 row of the report's own table | Rejected |

A separate **evidence audit before release** (analyst working notes, not shipped in this repository) found, among 343 evidence
items, 34 whose value was not in their quote or page, 1 quote not verbatim, 2 citations on contents pages and 12 boxes not on the
quote text; all were corrected from the source page (the audit raised the count of items to 345). Where a value is computed
from quoted figures it is marked `derived` (19 items); where it is printed elsewhere on the same page it is marked `page` (28).

### 1.3 What a machine checks and what an analyst checked

| Property | Checked by | Strength |
|---|---|---|
| Counts on every screen equal the data (87, 3/22/42/20, 15, 215, 345, 37, 24) | `tests/test_front_door.py`, `tests/test_v2_reviews.py` (`test_importer_counts_equal_final_analysis`) | Machine, on every test run |
| Each quote is found on its cited page; each PDF quote has a box that contains it | `tests/test_evidence_values.py` (`test_every_pdf_quote_is_verified_and_boxed`) | Machine, **only when the NHAI documents and `pymupdf` are present**; skipped on a clean checkout |
| Each evidence value is in its quote, or marked derived or page | `tests/test_evidence_values.py` (`test_numeric_values_are_in_their_quote_unless_marked`) | Machine, on the data |
| Every source reference resolves | `tests/test_v2_reviews.py` (`test_every_source_ref_is_resolvable`) | Machine |
| A finding exists, is a real defect, and its arithmetic is right | The analyst and the second reviewer, from the documents | **Human**; not re-derived by any test |
| The grade | The analyst against draft rules | **Human judgement, provisional** |
| The structure register and its agreement states | Script from 840 claims, then the analyst | Human; the tests check counts, not the matching |
| What the standards say | The analyst's reading of catalogued documents | Human; 10 of 38 documents in use |

### 1.4 The structure register

States of the 215 structures (`structures[].agreement.state`, counted from the data; tolerance printed on each row: agree up to
2 m, minor 3 to 25 m, material above 25 m):

| State | Count | Meaning |
|---|---|---|
| ALL_AGREE | 162 | Every document that should list it agrees within tolerance |
| CH_DIFFERS | 18 | Chainage differs between documents |
| TYPE_DIFFERS | 2 | Documents give different structure types |
| EXISTING_ONLY | 13 | Only the existing road has it (to be removed or abandoned) |
| NOT_COMPARABLE | 19 | Inside a realignment or bypass; the existing chainage cannot be mapped |
| ONE_SOURCE | 1 | One document only |

The existing-to-design map is an interpolation; its leave-one-out residual is in `crosswalk.residual`: median 11.6 m,
90th percentile 35.8 m, maximum 143.3 m. A chainage converted through it is **not** accurate to the metre.

## 2. Provenance, again

The NH-753B review is shown without being recomputed. The server does not run the engine on it, and no language model is called
for it. This is stated in the README, the guide at `/guide`, Help, and the reviewer guide. A reviewer who wants to test the
engine on real documents can upload them (path `Upload` in the app); the result will be graded "Rule-based check".

## 3. The engine: what was measured

| Measure | Result | Source | Limit |
|---|---|---|---|
| Synthetic corpus: 65 documents (47 with one planted defect, 18 clean), 21 defect classes, 48 seeded defects | 46 detected (96 percent recall), 0 false-positive documents, 2 misses (two design-speed and design-life cases worded in a way the lexicon cannot read); the engine at the start of that fix wave found 22 of 48 | `docs/BENCHMARK.md`; reproduce with `python tests/corpus/score.py` | Written by the team that wrote the checks, from the same templates. Optimistic by construction |
| Bundled sample: 23 planted defects | The 11 original ("core") defects are all found (`tests/test_registry.py`, `test_quality_benchmark_finds_all_planted_defects`); 3 are known misses kept on purpose (a bridge span on the drawing 2 x 25 m against 2 x 30 m in the schedule; "6 pipe culverts" in prose against 7 in the register; a right-of-way of 45 m in one chapter and 60 m in another) | `server/demo/ground_truth.json`, `server/demo/score.py`, `GET /api/runs/<id>/quality` | Same authors; a regression guard, not an accuracy claim |
| Clean documents | No clean document has a finding in the core families (arithmetic, chainage, consistency, schedule) or a Major or Critical finding; about 16 reference-comparison findings per document remain, all Advisory or Minor and saying only "differs from the reference project" | `docs/BENCHMARK.md` | Reference-comparison findings are noise by design; they are capped |
| Test suite | An independent review (Gate 3B, 13 Dec 2026, on commit `e5ed4c6`, clean machine, no NHAI documents) recorded 411 passed, 33 skipped, 0 failed and 77 percent line coverage of `server`. Re-run it on the commit you are reading: `python -m pytest tests -rs` (the figure moves with every commit) | `reviews/gate3/GATE3B.md` in the team's review notes (not shipped); the command is the proof | Skips depend on the machine (see below); coverage was weakest in the DXF reader, the computer-vision engines and the Office readers |

What skips on a clean machine, and why (`python -m pytest tests -rs` lists each with its reason): the browser tests need
`DRISHTI_E2E=1`, Playwright, Chrome and axe-core (`python tests/fetch_axe.py`); with `DRISHTI_E2E=1` and no axe they fail rather than skip;
the tests that read the source pages need `DRISHTI_DATASET_DIR` and `pymupdf`; one test needs a PDF the corpus does not hold.
[REVIEWER_GUIDE.md](REVIEWER_GUIDE.md) lists each proof that skips and the command that runs it.

## 4. Standards coverage

`server/data/standards_catalog.json` lists 38 documents, each in one of three classes (`GET /api/v2/standards`, screen
`/standards`):

| Class | Count | What it means for a finding |
|---|---|---|
| In use (USABLE_NOW) | 10 | Read, with clause-level rules extracted. IRC:SP:84-2014, IRC:SP:87-2013, IRC:37-2018, IRC:73-1980, the 2017 DPR consultancy RFP, and NHAI circulars PC 11.128/2026, PC 10.2.47/2026, PC 11.81/2026, PC 11.63/2024, plus the NHAI library catalogue |
| Held, not yet read (AVAILABLE_NOT_READ) | 25 | The text is available but no rule has been extracted: for example the MoRTH Specifications (5th revision), the Standard Data Book, IRC:5, IRC:6, IRC:86, IRC:SP:13, SP:42, SP:50, SP:55, SP:73 and SP:99. A finding cannot cite them as a rule |
| Not available (PAYWALLED_UNAVAILABLE) | 3 | MoRTH Specifications 6th revision, IRC:58 and IRC:35. Unverified items are listed (8 in the catalogue) and never used as a rule |

The 66 catalogued rules, all marked read from the text, come from eight of the ten documents in use: IRC:SP:84-2014 (36 rules),
the 2017 RFP (13), IRC:37-2018 (6), PC 10.2.47/2026 (4), IRC:73-1980 (3), IRC:SP:87-2013 (2), PC 11.128/2026 (1) and PC 11.81/2026
(1). One rule is flagged "clause unverified". Consequences to know:

- **Edition mismatch.** The project cites IRC:SP:84-2019; the catalogue holds the 2014 edition. Findings that rest on it are
  marked indicative.
- **Most design-parameter checks are not clause-complete.** A deviation from IRC:SP:84-2014 is a deviation from that edition
  only. The check compares with 36 rules, not with the whole code.
- **Version gate.** The sixth revision of the MoRTH Specifications applies from 01.01.2027 to bids received on or after that date
  (PC 11.128/2026). Only the fifth revision is held, so no finding can say what the sixth requires.

## 5. Known false-positive and false-negative risks

Engine (uploads), from [BENCHMARK.md](BENCHMARK.md), [TECHNICAL.md](TECHNICAL.md) section 10 and the sample benchmark:

| Risk | Direction | Mitigation today |
|---|---|---|
| A reach sheet or drawing sheet that legitimately covers only part of the road raises "chainage outside the declared extent" | False positive | Ceiling Minor (`chainage.outside_extent`, `cross.chainage_outside`) |
| Blank cells in a Total row or a title row of a bill of quantities | False positive | Minor |
| Totals attributed to the wrong block of a multi-block table | False positive or negative | Not mitigated |
| Cost-unit normalisation (lakh, crore, million) | False "conflicting values" | A unit-slip check exists; confirm on the card |
| Comparison with the one reference DPR | False positive for "deviation" | Capped at Advisory or Minor and worded "differs from the reference project" |
| A parameter worded in a way the lexicon does not read; a span on a drawing against the schedule; a count in prose against the register; the same quantity in two chapters | False negative | Known misses are listed |
| A structure moved by more than 1 km | Reported as one missing and one extra | By design |
| Two chainage systems after a realignment; chainages written `12 km 350 m` or in metres only; scanned pages; a table continuing over a page | False negative or wrong value | Not exercised by the corpus |

Sample review (analyst):

- **Provisional grades.** All 87 are provisional. A different officer may grade differently; 75 rest on "provisional judgement".
- **Pro-rata money.** Where an amount in doubt had to be inferred from a lump sum (forest area, land area), the figure is a
  pro-rata estimate and is shown as a range.
- **Reading limits.** Not every drawing sheet was read visually. The 24 items under "Not checked" say which parts were not read
  and why (for example only selected plan sheets, service-road sheets and typical-section sheets were rendered and read). The
  37 checks that found nothing are listed so that an empty result is distinguishable from an unchecked one.
- **Existing-chainage conversion** has a stated residual (section 1.4).
- **One placed observation.** Only 1 of the 87 observations has a single unambiguous design chainage that a source states, so
  only 1 appears on the corridor line. This is deliberate (nothing is guessed), and it means the corridor is thin for this review.
- **Single verifier.** Independent verification was done by one second reviewer, not by a panel or by NHAI officers.

## 6. What is not done

- No accuracy figure on real DPRs; no expert-labelled set; no comparison of the engine with the analyst's 87.
- No automatic grading by the framework in the engine (the five-part rule is applied by the analyst); no officer validation of the
  thresholds.
- No reading of drawing geometry; no quantity take-off from drawings; no GAD span comparison.
- 25 standards are not read; 3 are not available; the catalogue is not an official clause library.
- No production authentication; roles are attribution, not access control.
- No measurement of the production host; no cost per full-size upload.
- Hindi is a draft and covers the entry screen and Help only.
- The NHAI source documents are not in the repository, so page images need `DRISHTI_DATASET_DIR`; every quote still appears as text.

Next steps in order are in [FUTURE_WORK.md](FUTURE_WORK.md).
