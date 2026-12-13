# DPR Drishti - responsible use

This page states what the tool is for, what it is not for, and how each promise is kept in the code. Where a promise
is only partly kept, that is said here too. Security controls are described in [SECURITY.md](SECURITY.md); measured
accuracy in [BENCHMARK.md](BENCHMARK.md).

## 1. Principles

1. **Assist, never approve.** The tool produces observations. It cannot accept a DPR, reject one, or change a decision.
2. **Show the evidence.** An observation that cannot point at a page, a quote and a value is not shown as a finding.
3. **Say how sure.** Each observation carries a severity with a stated reason and a confidence value; "insufficient
   evidence" is a legitimate outcome.
4. **Report accuracy honestly.** The only benchmark is self-made and is labelled that way everywhere it appears.
5. **Keep documents on the server.** Anything that leaves it is listed below, and the default is the minimum.

## 2. Human in the loop

| Promise | How it is kept |
|---|---|
| Nothing is approved automatically | The approval state machine (`server/approval.py`) advances only on an officer action. There is no scheduled or background path that forwards or approves. |
| Every decision has a name | Accept, dismiss, forward, return and approve are recorded with the signed-in role and name, a time and a note. |
| Dismissing a serious observation needs a reason | A Critical or Major observation cannot be dismissed (singly or in bulk) without a written reason; it is shown to the next level as "dismissed - second look". |
| A hand-off cannot hide open Criticals | Forwarding is refused while a Critical is undecided. |
| An invalid DPR cannot be waved through | Final approval is refused while a confirmed Critical is open or the verdict is "Not valid as submitted". The only route is *approve with conditions*, which needs at least one condition and a written rationale that is stored in the audit log. |
| The record cannot be quietly edited | Each approval entry carries a keyed hash of the previous entry; the head is also stored outside the run file. Verification detects edits, deletions, truncation and re-ordering. See SECURITY.md for what it does not cover. |
| Messages say what happened | A hand-off is reported as "forwarded", never as "approved". |

Known weakness: sign-in is a demonstration (role and name, no password). Until single sign-on is added, the name on a
decision is attribution, not proof of identity.

## 3. Explainability

Every observation has:

- the **check** that produced it (for example `arith.column_total`, `schedule.missing`) and its **category**;
- the **evidence**: document, page (with the printed page label), table, quoted text, value and, where known, a box on
  the page image;
- the **requirement relied on** and where it came from ("deterministic recomputation", "cross-document comparison",
  "baseline-profile rule R0xx"), with a status such as *verified calculation* or *for officer review*;
- a **severity** with the reason for it, and a **confidence** value;
- a **suggested action**.

A provenance guard (`server/verify/evidence.py`) re-finds each quote on its cited page; when it cannot, the drawer says
"Insufficient evidence" and tells the officer to treat it as a prompt to look, not as a finding.

Confidence is a heuristic assigned by the check (for example, a recomputed total in a ruled table scores higher than a
value read from prose). It is **not a calibrated probability**. A confidence of 0.85 does not mean "right 85 % of the
time".

## 3a. What the AI does and does not do

The language model (Google Gemini) is optional. With no key, every observation, severity and evidence link is identical
except that the extra plain-language rewording is absent. Where it is used:

- **Wording.** On an officer's request, it rewrites an observation and a suggested action in plainer language. The text
  is kept only if every number in it also occurs in the evidence; otherwise it is discarded and the rule-based text
  stays.
- **Report summary.** On request, it drafts a short executive summary from a list of counts. It is discarded if it
  contains a number that is not in that list.
- **Reference documents.** When an officer builds a rule profile from an uploaded reference document, it may read
  parameters from pages the rules cannot parse. A parameter is kept only if its value appears in a quote copied from
  the page.

It never sets a severity, never decides whether an observation is valid, and never touches the approval workflow.
Document text is wrapped as untrusted data in every prompt and the model is told to ignore instructions inside it. The
number check does not catch every wrong *claim* in AI text (it checks figures, not meaning), which is why AI wording is
labelled as such and the rule-based text is always shown beside it.

## 4. Honest benchmarking

Two sets of numbers exist, and both are self-made:

1. **The bundled sample.** A fictional project (DPR, technical schedule, BOQ, drawing set, alignment) with **23 planted
   defects** listed in `server/demo/ground_truth.json`. Eleven are the original set, twelve were added with the BOQ and
   drawings. Three are **known misses** that are kept in the list on purpose: a bridge span that differs between a
   drawing and the schedule (2 x 25 m vs 2 x 30 m), a pipe-culvert count written in prose that differs from the
   register (6 vs 7), and a right-of-way width stated differently in two chapters (45 m vs 60 m). The Review quality
   tab scores a run against this list and shows the misses. The defects were planted by the team that wrote the
   checks, so recall here is optimistic.
2. **The seeded corpus** (`tests/corpus`, `docs/BENCHMARK.md`). Synthetic documents with one planted defect each, plus
   clean copies to count false alarms, reported per defect class with denominators.

Neither says how the tool performs on a real DPR. Real-world precision and recall have not been measured, and the
sample benchmark must not be quoted as an accuracy figure. Observations that look wrong on a clean document (for
example "chainage values outside the declared extent" on a BOQ sheet that covers one reach) are known false-alarm
patterns and are tracked in the changelog.

## Privacy: what leaves the server

By default no document leaves the server. The one exception is not data from your documents but the browser's own
requests: when you open the Corridor Map, your browser loads map tiles from **OpenStreetMap** (`tile.openstreetmap.org`)
or, for the satellite view, **ArcGIS / Esri** (`server.arcgisonline.com`). Those services see your IP address, your
browser's details and the tiles you view (which show the area of the corridor you look at). Nothing is loaded from them
until you open the map; the Line Diagram, Register and Road Preview load nothing from outside. Documents are stored under `store/` on the machine that runs the tool and are
removed when a run is deleted or pruned by the retention policy (`KEEP_RUNS`, `STORE_MAX_MB`).

When `GEMINI_API_KEY` is set on the server, these items are sent to Google's Gemini API, and only these:

| Sent | When | Content |
|---|---|---|
| Observation text | An officer asks for AI wording on one observation, or for the top observations | Per observation: title, the description of the facts, up to three evidence quotes (short text excerpts) and the severity. Up to 12 observations per call. Only Critical, Major and the most confident observations are eligible. |
| Report counts | An officer asks for an AI summary of a report | A short paragraph of counts (how many observations of each severity, per area and per document type). No document text. |
| Reference-document pages | An officer builds a rule profile from an uploaded reference document with AI enabled | Up to eight text-dense pages of that reference document, four pages per call, and up to 40 rule sentences. Not the DPR under review. |
| Page images | **Only if the operator sets `AI_SEND_IMAGES=1`** | PNG renderings of drawing sheets for reading annotations. Off by default; with it off, those features return nothing and the review is unaffected. |

Not sent: the uploaded files themselves, officer names or roles, the audit log, page images (by default), or the full
text of the DPR.

Limits of this promise: the excerpts above do go to Google. What the provider keeps, and for how long, is governed by
the terms of the API key the operator configures, which this project does not control. **For restricted or
confidential DPRs, leave `GEMINI_API_KEY` unset.** The product works fully without it. `GET /api/system/status`
returns the same list in its `privacy` block so the interface can show it, and the UI states when AI is paused or off.

Other personal data: officer names and roles are kept in the activity and audit records. Uploaded documents may
contain personal data (landowner names in land-acquisition schedules, for example); treat the server as holding it and
secure and back it up accordingly (OPERATIONS.md).

## 5. Bias, coverage and limits

- **Reference bias.** The built-in baseline was mined from one public DPR for a different corridor. A value that
  "differs from the baseline" may be perfectly appropriate for the project in front of you. That is why most baseline
  comparisons are capped at Advisory and are worded "differs from the reference project", not "non-compliant". The tool
  does not contain an official IRC or MoRTH clause library; verified rule packs must be supplied by the officer.
- **Regional and design-practice bias.** Terrain, climate and state practices differ. Thresholds and edition
  catalogues that suit one region may mislead in another.
- **Language and format.** Findings are generated in English from English text. Hindi, mixed-script and scanned
  documents are handled only as far as the text layer or optional OCR allows. Unusual table layouts, chainage notations
  and merged cells can be mis-read.
- **Silence is not assurance.** "No observations" means the implemented checks found nothing. It does not mean the DPR
  is correct. Many things a reviewer checks (geotechnical judgement, rate reasonableness against the current schedule of
  rates, design adequacy) are outside the tool.
- **Automation bias.** A ranked list invites people to stop at the top. Read dismissed and low-severity items at least
  by sample, especially cross-document ones; level 2 is shown what level 1 dismissed for this reason.
- **Severity is rule-based.** It reflects the type of check and its inputs, not the cost of being wrong in this project.
- **Accessibility.** The interface targets WCAG 2.2 AA (contrast, keyboard operation, visible focus, reduced motion) and
  has been checked with automated audits and keyboard-only use. It has not been tested with screen-reader users.

## 6. Misuse and how it is limited

| Risk | Mitigation | What remains |
|---|---|---|
| Using the output as a sanction or rejection | No approval path is automatic; the final level needs a named officer, and an open Critical blocks plain approval. | Nothing stops an organisation from treating the tool's verdict as decisive. Policy must say it is not. |
| Rubber-stamping with bulk actions | Bulk dismissal of Critical or Major needs a reason and is surfaced to the next level. | A determined user can still write a meaningless reason. The log shows who. |
| Consultants tuning a DPR to pass the tool | The checks are largely arithmetic and consistency tests that a correct document passes legitimately. | A consultant could run the same checks first. That is acceptable; it improves the input. |
| Hidden instructions inside a document ("ignore the errors") | Document text is fenced as data, AI output is checked for figures, and severity and evidence do not come from the model. | A crafted document could still sway the wording of an AI rewrite; the rule-based text is always shown. |
| Targeting an individual or firm | The tool names no person and ranks no consultant. | The audit log names officers; access to it is as controlled as the server. |
| Over-collection | A signed-in officer can delete a run and its uploads; retention prunes old unpinned runs. | Backups taken by the operator are outside the tool's control. |

## 7. Practice checklist for officers

1. Open the evidence for every Critical and Major before deciding. The drawer shows the page and the arithmetic.
2. Treat confidence as a hint about how mechanical the check is, not as a probability.
3. If a quote is not found on the cited page, check the source document yourself.
4. Do not dismiss in bulk to clear a queue; write what you checked.
5. Do not use AI wording on a restricted document unless your organisation has accepted what is sent (section above).
6. Treat "no observations" as "the implemented checks passed", never as "correct".
7. Report a wrong or missing observation to the project owners so it can be added to the test corpus.

## 8. Contact and corrections

Corrections to this page, and reports of observations that were wrong or missed, should go to the project owners named
in the repository. Each planted defect that the tool misses is kept in `ground_truth.json` rather than removed.
