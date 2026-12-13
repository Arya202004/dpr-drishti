# DPR Drishti - evaluator guide (three minutes)

For a human judge or an AI reviewer who has never seen the product. Everything here works without an AI key and without a
password. The same facts are available as plain text at `/guide`, as an index for crawlers at `/llms.txt`, and as data at
`/api/v2/evaluator/summary`. Each judging criterion mapped to a screen, a file and a test is in
[REVIEWER_GUIDE.md](REVIEWER_GUIDE.md); every question a reviewer is likely to ask is in
[FAQ_FOR_REVIEWERS.md](FAQ_FOR_REVIEWERS.md).

<!-- counts:start -->
NH-753B sample review (NH-753B Sagbara-Netrang - Draft DPR R1): **87 observations** - 3 Critical, 22 Major, 42 Minor, 20 Advisory - from 15 documents.
215 structures compared; 345 quotes confirmed on their page; 37 checks with no observation; 24 not checked.
<!-- counts:end -->

## What you are looking at

DPR Drishti is a complete review system for a National Highway DPR: a submission arrives, is scrutinised at the PIU (Level 1),
vetted by the Regional Office (Level 2), scrutinised at HQ with the DPR Cell (Level 3) and appraised (Level 4); sanction is then
recorded as an external outcome. Each level has its own screen and duties, and the file and its record move between them.
The review you open is the NH-753B Sagbara-Netrang Draft DPR R1: an **analyst-verified analysis** of 15 NHAI documents, imported
from `data/nh753b/FINAL_ANALYSIS.json`, not live engine output (see "Read before judging" below).

## The three-minute path

Open `/evaluate` on the live site (or `http://127.0.0.1:8080/evaluate` after `python -m server.app`). No sign-in: you are the
Evaluator, on your own copy of the review, at the Overview.

| Time | Do | You should see | If not |
|---|---|---|---|
| 0:00 | Open `/evaluate` | The Overview. Tasks first ("Decide Critical"), the Critical observations F-01, F-02 and F-05 each with source buttons such as "DPR p. 27"; "Observations by grade" summing to the total in the counts block | Reload; the sample copy may have expired (user menu, "Reset the sample") |
| 0:30 | Open `/evaluate/observations/F-02`, press the source button "DPR p. 27" | The page opens with the quoted text boxed: "Additional Land to be acquired ... 163.4213 Ha". Press the second source ("DPR p. 46"): the table gives a different total. That contradiction is the finding | Without the NHAI documents (`DRISHTI_DATASET_DIR`) the page image is replaced by a notice and the quote shows as text; this is expected on a copy of the repository |
| 1:00 | Read the grade on F-02 | "Critical" with the reason: consequence class, magnitude (26.16 ha), materiality Rs 7.90 Cr, and "provisional judgement" as the basis | Help, topic "Grades", defines each grade |
| 1:30 | Open `/evaluate/register` | 215 structures; each row shows what each document says; filter to rows that differ | `/evaluate/corridor?ch=119700` opens the corridor at Km 119+700 with the same data as a line diagram |
| 2:00 | In the Evaluator bar choose the guided route "Follow this DPR through all four levels" | "Step n of N" (N from the route data); each step opens that role's own copy at that level: PIU, RO, HQ DPR Cell, Technical Division, Appraisal | Skippable at any time; it never blocks |
| 2:30 | At the last steps open the Decision page (Member Secretary) | The record check ("verified"); History with the earlier levels' decisions and hand-overs on this copy, marked as demonstration records; the action "Record external outcome". No sanction is recorded in the sample: the page offers the action | `/evaluate/history` shows the record; an edit to it would fail the check |
| 3:00 | Open `/standards` | 38 documents by availability (in use, held not read, not available) and the version gate for the MoRTH specifications | Help, topic "Known limits" |

AI reviewers can read the same path without a browser: `/guide` is plain text, `/api/v2/evaluator/summary` is JSON with the
counts, the Critical observations, their sources and the deep links, and `tests/aria/entry.aria.yml` is the saved
accessibility tree of the entry screen.

## Switching role

`/evaluate?as=pd`, `?as=ro`, `?as=hq` and `?as=appraisal` open the copy as the first role of that level. In the Evaluator bar the
"View as" choice switches role and keeps your place. Roles are attribution, not access control: a demonstration sign-in labelled
as such.

## Read before judging

| Fact | Where it is stated |
|---|---|
| The 87 observations are an analyst-verified import; the rule engine was not run on these documents | README, `/guide`, Help, [ACCURACY_AND_LIMITATIONS.md](ACCURACY_AND_LIMITATIONS.md) |
| Grades are provisional and use draft rules, not NHAI policy | The grade card, Help, printed footers, [VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) |
| 24 checks were not run; 37 ran and found nothing; both lists are on the Overview under "Coverage of the checks" | Overview |
| Sign-in is a demonstration; there is no password | Entry screen, [SECURITY.md](SECURITY.md) |
| The earlier levels' hand-overs on your copy are demonstration records, created so each level has something to read. What you do yourself is recorded for real, signed and chained | History ("Demonstration record"), [VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) section 6 |
| The Hindi text is a draft and covers the entry screen and Help only | Help |
| The NHAI source PDFs are not in the repository | README, [OPERATIONS.md](OPERATIONS.md) |
| Only 1 of 87 observations is placed on the corridor line, on purpose: an observation is placed only where one design chainage is stated in a source | [VALIDATION_LOGIC.md](VALIDATION_LOGIC.md) section 2.3 |

## Things worth testing

- **Source or nothing.** Open any observation and press each source button; the quote must be on the page. Where a source is
  missing the screen says "not sourced".
- **The officer decides.** Accept a Critical: a coded reason and text are required. Lower a Critical or Major, or change a grade by
  two steps or more: a reason of at least 20 characters is required (5 for any other change); a lowered Critical or Major is shown as
  provisional until a later level countersigns.
- **The record.** After a decision open History: who, when, level, reason; the "record check" is a recomputation of the chain.
- **A wrong file.** View as the Project Director, open `/reviews/new` and attach a file named `.pdf` that is not a PDF: it is
  refused with a plain sentence, not a stack trace (`tests/test_submissions.py`, `test_a_renamed_file_is_refused`).
- **Keyboard.** `?` lists shortcuts; `g` then `r` goes to Reviews; `J` and `K` step through observations inside one.

## Run it yourself

```sh
python -m venv .venv && . .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m server.app                                # then open http://127.0.0.1:8080/evaluate
```

Tests: `pip install -r requirements-dev.txt && python -m pytest tests -rs`. The documentation checks are
`tests/test_front_door.py` (counts equal the data; the reviewer guide names only things that exist) and
`tests/test_gate2_docs.py` (public-route list, links, licence, privacy disclosure).

To see the source pages, copy the NHAI folder and set `DRISHTI_DATASET_DIR=<folder>`, then run `python -m server.prepare` once
(resumable) so no request waits on a page render ([OPERATIONS.md](OPERATIONS.md)).

## Demo video

Not yet recorded: `<video URL - to be set in server/data/public_links.json>`. Until it is set the link appears nowhere.
Chapter names are fixed (30-second tour; a finding and its source; checked, not checked; four levels; officer decides; scale;
under the hood; accessibility); timestamps are added to the video description when it is recorded.

More: [README.md](../README.md), [USER_GUIDE.md](USER_GUIDE.md), [ETHICS.md](ETHICS.md).
