# DPR Drishti - concept note

Deliverable 1 of the NHAI Innovation Hackathon 8.0 submission: the proposed solution, methodology, technology stack and
intended application. Companion documents: [VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) (how a finding is made and graded),
[ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) (how much to trust it), [ARCHITECTURE.md](ARCHITECTURE.md),
[FUTURE_WORK.md](FUTURE_WORK.md). The full index is [README.md](README.md).

<!-- counts:start -->
NH-753B sample review (NH-753B Sagbara-Netrang - Draft DPR R1): **87 observations** - 3 Critical, 22 Major, 42 Minor, 20 Advisory - from 15 documents.
215 structures compared; 345 quotes confirmed on their page; 37 checks with no observation; 24 not checked.
<!-- counts:end -->

## 1. The problem

A National Highway DPR is thousands of pages of reports, drawings, technical schedules, bills of quantities and cost
estimates. The notice states four consequences: review is sample-based, the quality of observations depends on the
reviewer's experience and workload, compliance is checked by hand against a changing body of references, and arithmetic
and quantity errors often surface only at execution.

The expensive defects are rarely inside one document. They sit **between** documents: the main report says one land area and
the presentation another; the schedule puts a culvert at one chainage and the drawing at another; the estimate prices a
pavement layer thinner than the contract schedule allows. A reader of one document cannot see them, and a sample-based review
rarely reaches them.

## 2. The solution

DPR Drishti reads the documents of a submission together and gives the reviewing officer a ranked list of observations. Each
observation carries:

- the **source**: document, page (or sheet and cell range, or slide), the quoted text, and a box on the page;
- the **value** extracted and, where relevant, the requirement relied on and a suggested action;
- a **grade** (Critical, Major, Minor, Advisory) with the stated reason for that grade on this project: what it is
  worth against the project's materiality, how far it reaches, what basis it rests on.

The tool does not approve, reject or re-grade on its own. Accepting, dismissing, re-grading and forwarding are officer
actions, recorded in a tamper-evident review record across four review levels. This follows the notice: assist the
Principal and Domain Experts and the Appraisal Committees, with every machine finding marked for officer review.

**What the sample shows.** The NH-753B Sagbara-Netrang submission (15 documents; counts above) is shipped as a saved review.
It is an analyst-verified analysis imported from `data/nh753b/FINAL_ANALYSIS.json`, not live engine output; the engine has a
separate path for documents a user uploads. This difference is stated on every artifact and explained in
[ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 2.

## 3. Methodology

1. **Read.** PDF, Word, Excel, PowerPoint (supporting documents), DXF, KML/KMZ and CSV are read into one page-and-table
   model (`server/ingest`). Facts, chainages, structure rows and code citations are extracted (`server/intel`).
2. **Check.** Deterministic rules recompute totals, quantity x rate, lengths against chainage differences and curve lengths,
   and compare one value across places (`server/verify`). No model decides a finding.
3. **Reconcile across documents.** The technical schedule is the anchor. Structures are matched by type and chainage across
   the schedule, the DPR, the estimate and the drawings; a structure may be missing, extra, moved, of another type or of
   another span (`server/verify/schedule_match.py`, `server/verify/cross.py`).
4. **Source.** Every quote is re-found on its cited page; a quote that is not found marks the observation unverified. A fact
   with no source is not shown as a fact.
5. **Grade with a basis.** Grade follows consequence and size relative to the project (materiality is 1 percent of civil
   cost), with caps for comparisons that rest on a reference project. Every grade is labelled provisional; the rules are
   Drishti's draft, not NHAI policy ([VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) section 3).
6. **Decide.** Officers decide at four levels (PIU scrutiny, RO vetting, HQ technical scrutiny, Appraisal desk). Sanction
   itself happens outside Drishti and is recorded as an external outcome.

## 4. Technology stack

| Layer | Choice | Why |
|---|---|---|
| Server | Python (3.10 or newer; tested on 3.12), Flask, gunicorn (one worker, eight threads) | One small process; no database or queue service to run |
| Document reading | pdfplumber, pypdfium2, openpyxl, python-docx, python-pptx, OpenCV (headless), optional Tesseract OCR | Text layers first; OCR only for scanned pages |
| Interface | React 18, esbuild, Leaflet (map), three.js (3D corridor) | Built files are committed (`ui/dist`); Node is needed only to rebuild |
| Storage | JSON files under `store/`, written atomically | A saved review reopens with one read |
| Language model | Google Gemini, optional | Wording and summaries for uploaded files only; never grades, never evidence; off for the sample |
| Integrity | HMAC-SHA256 chained records (review record, access log) | Edits, removals and re-orderings are detected |
| Deployment | Single VM (AWS t3.medium target), Caddy in front, `Dockerfile` and a systemd setup script | See [OPERATIONS.md](OPERATIONS.md) |

Exact tested versions are in `requirements.lock` (Python 3.12) and `requirements-py310.lock`.

## 5. Intended application at NHAI

| Level | Who (NHAI title) | What Drishti gives them |
|---|---|---|
| 1 PIU scrutiny | Project Director, PIU Technical Officer | A first pass over the consultant's submission: the ranked observations to decide, the 5 percent test-check and note-for-file checklist, a forward to the RO with their decisions |
| 2 RO vetting | Regional Officer, GM/DGM (RO), Joint Advisor (Environment) | What the PIU escalated or dismissed (Critical and Major dismissals are flagged), the reasons given, and a vetting record |
| 3 HQ technical scrutiny | Principal DPR Expert, Domain Expert, CGM/GM (DPR Cell), CGM(T)/GM(T), Peer Review and Road Safety Consultants | The file with the earlier levels' decisions and reasons; external consultants may remark and raise observations but never decide |
| 4 Appraisal desk | Member (Chair, PATSC/IAC), Member Secretary, CGM (Finance), Advisor (Tech) | The appraisal brief, the countersign list for provisional re-grades, and the recorded recommendation |

The roles, their duties and the limits on each are grounded in NHAI circulars read for this project (the DPR Cell circulars
and SoP, the technical scrutiny and peer review circulars, the road safety audit policy, the appraisal-level circular). Each
role and each recorded event carries its basis, marked **VERIFIED** when the circular text was read and **INFERRED** when it is
a reading of general file practice. The role catalogue is `server/data/roles_catalog.json` and `GET /api/v2/roles`. The sign-in is a
demonstration (a role, no password); production use needs single sign-on ([FUTURE_WORK.md](FUTURE_WORK.md)).

## 6. What is novel

| Idea | Where it lives | Proof |
|---|---|---|
| Cross-document reconciliation as the main method, not per-document checking | `server/verify/cross.py`, `server/verify/schedule_match.py` | Observations F-02 (two land totals), F-07 (structure counts differ in eight places), F-08 (headline cost differs between report and estimate) |
| **Two chainage systems.** After a realignment the existing road and the new design carry different chainages; documents mix them without saying so. Drishti keeps both, maps existing to design by interpolation through paired boxes read from the drawings, and refuses to place an observation on the corridor from a chainage whose system is unknown | `crosswalk` in the review data, `server/corridor/geo.py` (`DESIGN_DOCS`, `observation_place`) | `tests/test_corridor.py` (`test_observation_is_placed_only_where_a_quote_states_its_one_chainage`); observation F-11 |
| **Structure register**: one row per structure, every document's claim beside it, agreement state per row | `/evaluate/register`, `GET /api/v2/reviews/<rid>/corridor` | 215 structures from 840 source claims; states in [ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 1 |
| **Click-to-source on every finding**: the source button opens the page with the quote boxed; a figure with no source is shown as "not sourced" | `server/sourceref.py`, `/evaluate/observations/F-02` | `tests/test_v2_reviews.py` (`test_every_source_ref_is_resolvable`), `tests/test_evidence_values.py` |
| **Context-aware severity with its basis** shown on the card: consequence class, size against materiality, stage, and the rule basis | `server/grading.py`, `server/severity.py`, `GET /api/v2/help` (`materiality`) | `tests/test_submissions.py` (`test_materiality_is_one_percent_of_civil_cost`) |
| **Role desks and an audit trail grounded in NHAI circulars**: each role sees what it must decide; every action is an append-only signed event | `server/desks/`, `server/trail.py`, `server/roles.py` | `tests/test_v2_reviews.py` (`test_trail_is_append_only_chained_and_detects_edits_removals_and_reorders`), `tests/test_middleware.py` |
| **Honest coverage**: 37 checks that found nothing and 24 that could not be run are listed, kept apart from defects | Overview, "Coverage of the checks" | Counts block above |

## 7. Scalability and sustainability

- **Cost per review.** The sample review costs no model calls and no extra computing. For an upload the rule engine runs on the
  server's CPU; the optional language model typically uses 4 to 6 calls, with a hard ceiling of 12 per analysis
  (`AI_CALLS_PER_RUN`), against a free-tier daily cap that is configured (`GEMINI_DAILY_CALLS`). The target host costs about
  USD 40 a month running continuously ([OPERATIONS.md](OPERATIONS.md), cost estimate), so the cost per review falls as reviews
  rise until the single process saturates. A figure per review for a full-size DPR has **not** been measured.
- **Resource use is bounded by settings, not by luck.** Parsed reviews in memory (`RUN_CACHE_MB`), page images on disk
  (`PAGE_CACHE_MB`), sample copies (`SAMPLE_MAX_MB`, count and age limits), jobs (`MAX_JOBS`), upload size and pages
  (`MAX_UPLOAD_MB`, `MAX_PAGES_PER_RUN`), AI use per visitor and per day. Measured page speed and bytes are in
  [PERFORMANCE.md](PERFORMANCE.md); they are laptop figures and the production host has not been measured.
- **Growth path** ([ARCHITECTURE.md](ARCHITECTURE.md) section 9): the JSON store and in-memory jobs are the limits of one
  process. Moving to a database, a job queue and several workers is a change behind the existing seams (`runcache`, `jobs`,
  `store`), not a redesign; [FUTURE_WORK.md](FUTURE_WORK.md) lists the steps in order.
- **Sustainability.** Rules are data where possible: the standards catalogue (`server/data/standards_catalog.json`) lists 38
  documents by availability (10 in use, 25 held but not yet read, 3 not available) and 66 rules with their clause and page, and
  a version-gate rule announces a new edition before its effective date. Adding a rule is a data change; adding a check is one
  function and one registration.

## 8. Feasibility

The prototype runs end to end on one laptop or one small VM; the saved NH-753B review opens in one click with no sign-in; the
test suite is run with one command ([README.md](../README.md)). What is feasible today: cross-document reconciliation and
arithmetic on structured material, with every finding sourced. What is not: reading drawing geometry, a clause-complete IRC and
MoRTH rule base, and accuracy figures on real DPRs ([ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 6).

## 9. Honest limits (summary)

The 87 observations are an analyst-verified import; the engine's own benchmark is on a self-made corpus; grades are
provisional; 25 standards are held but not read and 3 are paywalled; sign-in is a demonstration; the Hindi text is a draft and
only the entry screen and Help are translated; the NHAI source PDFs are not in the repository. Detail and proof pointers:
[ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md).

## 10. Mapping to the notice

| Notice item | Where it is met |
|---|---|
| Area i, information extraction | `server/ingest`, `server/intel`; the Documents tab lists the documents of the review |
| Area ii, technical validation against IRC and MoRTH | Rule families `param.*`, `code.*`, `rule.*`; 66 catalogued rules; coverage stated ([VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) section 1, [ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) section 4) |
| Area iii, technical schedule validation | `schedule.*`, `drawing.*`, `cross.*`; the structure register |
| Area iv, completeness and consistency | `consistency.*`, `missing.*`, `structure.*`; "Not checked" list |
| Area v, generated observations with evidence and references | Observation card: source, value, requirement, action |
| Link every observation to its evidence | `SourceRef` on every observation (`server/sourceref.py`) |
| Classify by severity | Critical, Major, Minor, Advisory, with the reason ([VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) section 3) |
| Confine content to the sources | Quote verification (`server/verify/evidence.py`); model text kept only if every number in it is in the evidence (`server/llm/gemini.py`) |
| Assist, not replace, the experts | Four levels, officer decisions, no automatic approval ([FAQ_FOR_REVIEWERS.md](FAQ_FOR_REVIEWERS.md), question 4) |
| Deliverable 2, demonstration | Live site at `/evaluate`; [EVALUATOR_GUIDE.md](EVALUATOR_GUIDE.md) |
| Deliverable 3, sample outputs with references | The review itself; exports `observations.xlsx`, `register.xlsx`, `corridor.kmz` and four printable documents (`GET /api/v2/reviews/<rid>/export/<name>`, `.../print/<artefact>`); `docs/sample_outputs/` holds the observation list of the first-generation constructed sample |
| Deliverable 4, technical documentation | This note, [ARCHITECTURE.md](ARCHITECTURE.md), [VALIDATION_LOGIC.md](VALIDATION_LOGIC.md), [ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md), [FUTURE_WORK.md](FUTURE_WORK.md) |
| Deliverable 5, source code | This repository |
| Evaluation criteria | [REVIEWER_GUIDE.md](REVIEWER_GUIDE.md) maps Innovation, Feasibility, Scalability and Sustainability, and Presentation and Documentation to screens, files and tests |

The sample documents are NHAI's, provided for the hackathon; they are not in this repository.
