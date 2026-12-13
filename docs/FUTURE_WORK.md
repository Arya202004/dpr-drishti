# DPR Drishti - potential for further development

What would turn the prototype into something an NHAI division could rely on, in the order in which the work should be done.
Each item says what exists today, what is missing, a first step that can be started without waiting for anything else, and what
it needs from outside. Nothing here is built unless the item says so. The current limits are in
[ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md); the seams where growth happens are in
[ARCHITECTURE.md](ARCHITECTURE.md) section 9.

## A. Measure before claiming (first)

| # | Work | Today | First step | Needs |
|---|---|---|---|---|
| A1 | Score the engine against the analyst's 87 | The sample review is an analyst-verified import; the engine was never run on the NH-753B documents, so its recall on real DPR material is unknown | Run the upload path on the 15 documents and match each engine finding to an analyst observation by source page and quote; report found, missed and extra, per category | The NHAI documents (already used for the sample) |
| A2 | Expert-labelled set from real DPRs | The benchmark corpus is synthetic and written by the authors | Agree with two serving officers a labelling rule; label 5 to 10 DPR chapters independently; report agreement and the engine's precision and recall | Officer time; DPRs NHAI is willing to share |
| A3 | Per-check precision from officer decisions | Every accept and dismiss is already a signed event with a reason code | Aggregate the review record by check id: dismissal rate and reasons per check; retire or cap checks that are mostly dismissed | A pilot with real officers |
| A4 | Measure the production host | Page-speed figures are laptop figures; gunicorn behind Caddy on the target VM was not measured ([PERFORMANCE.md](PERFORMANCE.md)) | Run the existing opt-in budget test and a load script against the VM; record CPU, memory and the cost of one upload analysis for a DPR of several hundred pages | The VM |

## B. Grading that follows the framework

| # | Work | Today | First step |
|---|---|---|---|
| B1 | Put the combination rule in the engine | The five-part rule (class, magnitude, reach, fix window, gate) was applied by the analyst to the sample. The engine's checks choose a grade directly, with ceilings, and no check sets the amount in doubt, so uploaded reviews show materiality but no size tier | Give each check a consequence class and an `delta_cr` where money is involved; compute the grade from the table in `docs/VALIDATION_LOGIC.md` section 3.4 |
| B2 | Property tests for the grade | Not written | Test that a larger error never gets a lower grade, a later stage never lowers a grade, a capped check never exceeds its cap, and the same inputs give the same grade |
| B3 | Validate the thresholds with officers | The one-percent materiality and the tier cut points are draft | Have 5 to 10 officers grade 30 observations blind; report agreement per grade and where the rule and the officers differ; adjust or confirm the numbers, then drop "provisional" only for what was confirmed |
| B4 | Stage gates | The target is fixed at appraisal | Add a gate table (Draft, Appraisal, Award, Construction) as data, so a missing clearance or a "TBC" cell grades differently at award |

## C. Standards and rules

| # | Work | Today | First step |
|---|---|---|---|
| C1 | Read the 25 held documents | 38 documents are catalogued: 10 in use, 25 held but not read, 3 not available ([ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 4) | Extract clause-level rules from IRC:SP:84, MoRTH Specifications (5th revision), IRC:5, IRC:6 and IRC:86 first, each with clause, page and a verified-read status, so design checks have an official text behind them |
| C2 | The three unavailable documents | IRC:58, IRC:35 and the MoRTH 6th revision are not available to the project | Obtain licensed copies through NHAI; add as `in use` only after rules are extracted |
| C3 | Edition matching | The catalogue holds IRC:SP:84-2014 and IRC:73-1980; the project cites SP:84-2019, so such citations are indicative | Add the cited editions, or show the edition mismatch on the card (it is stated in the observation today) |
| C4 | Rule packs with owners | Officer-supplied packs exist as a spreadsheet template (`server/library.py`) | Version each pack, record who approved it, and show on a card which pack and version produced it |

## D. Reading more of a DPR

| # | Work | Today | First step |
|---|---|---|---|
| D1 | Drawing geometry | Drawings are read from text layers, title blocks and annotations; geometry is not interpreted. A span on a general arrangement drawing (2 x 25 m) against the schedule (2 x 30 m) is a planted defect of the constructed sample that the engine misses (`server/demo/ground_truth.json`) | Extract dimension strings and callouts from GAD sheets and compare spans with the schedule; add the case to the corpus first |
| D2 | Two chainage systems in the engine | The sample has a stored existing-to-design map built by the analyst from 81 paired boxes; the engine does not infer it | Build the map in `server/corridor` from any drawing that prints both chainages, with its residual, and use it in `cross.py` |
| D3 | Quantities from drawings | Not done | Start with counts (culverts, signs) that can be read from labels, then lengths |
| D4 | Scanned documents | Tesseract is optional and only used when installed | Measure OCR accuracy on the scanned circulars and DPR pages; decide whether a better engine is needed |
| D5 | Other volumes of a DPR | Hydrology, drainage, environment and land plans are separate volumes that the sample does not include | Add document categories and the checks that need them |

## E. Production readiness

| # | Work | Today | First step |
|---|---|---|---|
| E1 | Real sign-in | Demonstration sign-in: a role, no password; roles are attribution | Single sign-on mapped to the role catalogue; per-user audit identity |
| E2 | A database and a job queue | JSON files and in-memory jobs on one process | Move reviews, the record and the access log to a relational store; run analyses in worker processes |
| E3 | Data residency | Page images stay on the server; short text excerpts go to Gemini only for uploads and only with a key | Offer an on-premises model for the optional wording, or turn the layer off by policy |
| E4 | Accessibility audit | Automated axe checks exist as opt-in browser tests (`tests/test_first_minute_browser.py`); no audit with users of assistive technology | Test with screen-reader users and keyboard-only officers |
| E5 | Hindi | The entry screen and Help are in Hindi as a draft; other screens are English only | Rajbhasha review of the draft text, then translate the review screens with the same copy ids |
| E6 | e-Office hand-off | The decision note and record print as A4 documents | Export the note in the format the division files |
| E7 | Backup and restore drill | `store/` is the whole state; a nightly archive is described | Write and rehearse the restore |

## F. What would be a mistake

- Replacing an officer's decision with a score. The notice asks for assistance, and every circular read for the role model
  keeps the decision with named officers.
- Letting a language model grade or cite. The design keeps it to wording, for uploads, behind number-grounding.
- Raising the count of findings. The sample review has 37 checks that found nothing and 24 that were not run, listed on purpose;
  a tool that reports only what it found hides how much it looked at.
