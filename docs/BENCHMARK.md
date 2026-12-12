# Engine benchmark (self-made corpus)

**This is a regression and honesty instrument, not an accuracy claim.** The corpus was written by the team that wrote
the checks, from the same family of templates, so every figure below is optimistic for real documents. Real-world
precision and recall have not been measured. A different random seed gives a different draw of the same generator,
not independent data.

## How it is built and scored

`python tests/corpus/make_corpus.py` generates 65 synthetic documents from a fixed seed
(47 with exactly one planted defect, 18 clean). They vary in font family and size, heading style,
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

| Defect class | Seeded | Detected | Recall | FP docs | Precision | Before: recall / FP docs |
|---|---|---|---|---|---|---|
| boq_line | 3 | 3 | 100 % | 0 | 100 % (3/3) | 3/3 (100 %) / 0 |
| boq_total | 3 | 3 | 100 % | 0 | 100 % (3/3) | 1/3 (33 %) / 0 |
| chainage_gap | 2 | 2 | 100 % | 0 | 100 % (2/2) | 0/2 (0 %) / 0 |
| chainage_overlap | 2 | 2 | 100 % | 0 | 100 % (2/2) | 0/2 (0 %) / 0 |
| chainage_reversed | 2 | 2 | 100 % | 0 | 100 % (2/2) | 2/2 (100 %) / 0 |
| row_length | 2 | 2 | 100 % | 0 | 100 % (2/2) | 2/2 (100 %) / 0 |
| project_length | 3 | 3 | 100 % | 0 | 100 % (3/3) | 0/3 (0 %) / 0 |
| extent_conflict | 2 | 2 | 100 % | 0 | 100 % (2/2) | 2/2 (100 %) / 41 |
| struct_count | 3 | 3 | 100 % | 0 | 100 % (3/3) | 0/3 (0 %) / 0 |
| unit_slip | 3 | 3 | 100 % | 0 | 100 % (3/3) | 0/3 (0 %) / 1 |
| cost_conflict | 3 | 3 | 100 % | 0 | 100 % (3/3) | 2/3 (67 %) / 1 |
| param_speed | 2 | 1 | 50 % | 0 | 100 % (1/1) | 1/2 (50 %) / 0 |
| param_width | 2 | 2 | 100 % | 0 | 100 % (2/2) | 2/2 (100 %) / 0 |
| param_life | 2 | 1 | 50 % | 0 | 100 % (1/1) | 1/2 (50 %) / 0 |
| param_cbr | 2 | 2 | 100 % | 0 | 100 % (2/2) | 2/2 (100 %) / 0 |
| sched_shift | 2 | 2 | 100 % | 0 | 100 % (2/2) | 0/2 (0 %) / 0 |
| sched_dropped | 2 | 2 | 100 % | 0 | 100 % (2/2) | 0/2 (0 %) / 0 |
| sched_added | 1 | 1 | 100 % | 0 | 100 % (1/1) | 0/1 (0 %) / 0 |
| sched_type | 1 | 1 | 100 % | 0 | 100 % (1/1) | 0/1 (0 %) / 0 |
| sched_span | 2 | 2 | 100 % | 0 | 100 % (2/2) | 0/2 (0 %) / 0 |
| missing_chapter | 4 | 4 | 100 % | 0 | 100 % (4/4) | 4/4 (100 %) / 0 |
| **Total** | **48** | **46** | **96 %** | **0** | **100 % (46/46)** | 22/48 (46 %) / 43 |

*Before* is the engine at the start of this fix wave, measured on the same corpus with the same scorer.

## Clean documents

| Measure (per clean document) | Before | Now |
|---|---|---|
| Findings in the core families (arithmetic, chainage, consistency, schedule) | 1.11 | 0.0 |
| Clean documents with at least one core finding | 18 of 18 | 0 of 18 |
| Reference-comparison findings (structure, parameter, rule, table, code) | 80.0 | 15.8 |
| Total observations | 81.7 | 16.4 |
| Clean documents with a Major or Critical finding | 0 of 18 | 0 of 18 |

The reference-comparison findings come from comparing the document with one sample DPR (the built-in baseline). They are
Advisory or Minor, and the many "section missing" items are now one grouped observation with the full list. The
remaining ones (parameters stated differently from the sample, citations without an edition) say nothing about
correctness.

## Misses and known weaknesses on this corpus

- param_speed_2 (Design speed given two different values)
- param_life_2 (Design life given two different values)

Known limits that the corpus does not exercise: chainages written as `12 km 350 m` or as metres only, two chainage
systems after a realignment, scanned pages, a table that continues over a page break, and wording the lexicon has not
seen. A structure moved by more than 1 km is reported as one missing and one extra, not as a shift. A count in the
text of only the new or replaced structures is not compared with the full register.

## Supporting-document benchmark on the bundled sample

(run `python tests/benchmark.py --write-docs` to add it)

Here the "false positives" are findings of the same checks on the clean copy (the sample DPR carries its own planted
BOQ errors, which is why two remain), and register rows are counted only on the register file. A dropped structure
that is replaced by a different type within 20 m is reported as a type change, so it counts once for the "dropped"
and once for the "added" row.

## Defect classes

- `boq_line`: BOQ line amount differs from quantity x rate
- `boq_total`: Stated BOQ total differs from the sum of its lines
- `chainage_gap`: Gap between consecutive reaches in a table
- `chainage_overlap`: Overlap between consecutive reaches in a table
- `chainage_reversed`: 'To' chainage smaller than 'From' chainage
- `row_length`: Reach length differs from the chainage difference
- `project_length`: Stated project length differs from the chainage extent
- `extent_conflict`: Start / end chainage differs between two places in the text
- `struct_count`: Structure count in the summary differs from the structures table
- `unit_slip`: Cost stated with a lakh / crore / million slip
- `cost_conflict`: Civil cost in the text differs from the BOQ total
- `param_speed`: Design speed given two different values
- `param_width`: Carriageway width given two different values
- `param_life`: Design life given two different values
- `param_cbr`: Subgrade CBR given two different values
- `sched_shift`: Schedule structure chainage shifted against the DPR
- `sched_dropped`: Structure in the DPR missing from the schedule
- `sched_added`: Structure only in the schedule
- `sched_type`: Structure type differs between DPR and schedule
- `sched_span`: Structure span differs between DPR and schedule
- `missing_chapter`: A chapter of the usual DPR outline is absent
