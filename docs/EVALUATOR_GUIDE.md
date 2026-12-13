# DPR Drishti - evaluator guide (five minutes)

> Version 2 note: the fastest path now is `/evaluate` (see the README, "Try it in sixty seconds") and the criteria map in
> [REVIEWER_GUIDE.md](REVIEWER_GUIDE.md). The walk below describes the first-generation sample project and is kept for
> the features it covers.

A guided path through the product for a judge, with what to click, what you should see, and where it is weaker than it
looks. Everything here works without an AI key and without signing in beyond the one-click evaluator sign-in.

The sample is a **fictional** 12 km four-laning (Km 10+000 to 22+000): a 16-page DPR, a technical schedule, a bill of
quantities, a three-sheet drawing set and an alignment file. Every defect in it was planted; the list is in
`server/demo/ground_truth.json`.

## The path

| Time | Do this | You should see |
|---|---|---|
| 0:00 | Open the site and enter as an evaluator at any level. Press **Try a sample DPR**. | Named stages (reading, tables, checks, cross-validation), then the Review page within a few seconds. Verdict: **Not valid as submitted**, with a handful of Critical and a dozen or so Major observations among about seventy. |
| 0:45 | In **IRC / MoRTH verification**, open the first Critical (a bill line whose amount is not quantity x rate, page 10 of the DPR). | The evidence drawer: the page image with the row boxed, the quoted row, the recomputed figure (`45,000 x 1,800 = 81,000,000` against the stated 85,000,000), why it is Critical, confidence, suggested action. Press **A** to accept, **J** for the next one. |
| 1:30 | Open the **Review quality** tab. | A scored list of the 23 planted defects, each linked to the observation that caught it, with severities, and the **three misses shown as misses**. Also the evidence rate (every observation carries a page and quote) and the confidence mix. |
| 2:15 | Open **Supporting documents & cross-validation**. | The schedule, BOQ, drawing set and alignment, with cross-document observations numbered `XV-`: a BOQ pipe culvert at 11+010 against the schedule's 11+100, a drawing that shows a culvert at 17+880 instead of 17+800, a gap between drawing sheets (16+000 to 16+400), a column total that is not the sum of its lines, a box culvert in the schedule that the DPR omits. |
| 3:00 | Open **Map**. | A satellite or street map of the corridor with red (Critical) and orange (Major) pins along 10+000 to 22+000. Click a pin to open its observation. Use *Go to chainage* with `14+200`. Download the KMZ if you have Google Earth. |
| 3:30 | Open **3D corridor**; try *fly-along*. | The road ribbon along the surveyed alignment, with beacons at observations. The terrain is deliberately flat and the road width is exaggerated; the screen says so. |
| 4:00 | Open **Drawings**; pick sheet 2. | The drawing page with its title-block data (drawing number, revision, scale, date, chainage range) and pins where observations cite the sheet. |
| 4:30 | Open **Approvals**. At the level you signed in with, choose **Load the sample into my queue** (this makes your own copy); open it. At level 4 press **Approve**. | A purpose-built screen for your level. At level 4 plain approval is **refused** with the reasons (confirmed Critical, verdict "Not valid"), **Approve with conditions** asks for conditions and a written rationale, and the timeline shows the audit chain as verified. |
| 4:50 | Open **History** and the saved sample (`Demo ...`). | A banner: *Saved analysis - read only. Make my copy to decide, forward or approve.* Saved samples are read only for everyone. Press **Make my copy** to get your own editable copy; your runs are private to you. |
| 5:00 | Read the footer links: ethics, privacy, limits. | What leaves the server: text excerpts only, and only while AI is on (optional); page images only if the operator enables them; never the files. The honest limits. |

## What is most worth your time

1. **The evidence drawer.** This is the product. Every observation can be checked against the page by a person who has
   not seen the tool before.
2. **The approval gate.** The tool will not let a DPR with confirmed Critical observations be approved without a written
   rationale on the record.
3. **The Review quality tab.** It lists what the tool missed, not only what it found.

## Known limits (please test these)

- **The benchmark is self-made.** The 23 planted defects were written by the team that wrote the checks. Treat the score as
  a regression guard, not as accuracy on real DPRs, which has not been measured.
- **Three planted defects are not found**, on purpose: a bridge span on a drawing (2 x 25 m) that differs from the
  schedule (2 x 30 m); "6 pipe culverts" in the summary against 7 in the register; a right-of-way of 45 m in one chapter
  and 60 m in another. The tool compares those values with a reference project, not with each other.
- **Some severities are lower than a human would give.** Conflicts such as design speed 80 vs 100 km/h or cost Rs 185 crore
  vs Rs 34 crore are reported, but the ground truth rates them Major and the tool may show Minor. The Review quality tab
  shows the difference.
- **A few false alarms remain**, notably "chainage values outside the declared extent" on reach sheets of the BOQ and on
  drawings, and blank-cell notes on BOQ total rows.
- **The standards baseline is one public reference DPR**, not an official clause library. Most compliance observations
  read "differs from the reference project". Verified rules come from the Standards template.
- **AI is optional and off in the saved analyses unless stated.** The saved analyses on the server say whether AI was used.
  With a key, the AI only rewords observations and summarises counts; it never changes severity or evidence.
- **Drawing geometry is not interpreted**; sheets are read from text, title blocks and annotations.
- **Sign-in is a demonstration** (role and name, no password); roles are attribution, not access control.
- **Satellite tiles need internet**; everything else works offline.
- **Scale.** Only the 16-page sample and synthetic documents were run for this guide; no timing for a 600-page DPR is
  claimed. Limits and the cost estimate are in [OPERATIONS.md](OPERATIONS.md).

## Things worth trying

- Upload a corrupt file or a `.txt` as the DPR: you should get a plain sentence, not a stack trace.
- Switch to **Hindi** (top right): the interface changes everywhere; observation text stays English.
- Dismiss a Critical without a reason: refused. Bulk-dismiss one with a reason, then sign in as level 2: it appears as
  "dismissed - second look".
- Reload in the middle of an analysis: the result survives and opens.
- Run the checks yourself: `python -m pytest tests -q`; regenerate the sample with `python -m server.demo.make_demo`.

## Where each claim is verified

| Claim | Evidence |
|---|---|
| Every observation cites its evidence | Quality panel: evidence rate; `server/verify/evidence.py` provenance guard |
| Planted defects and misses | `server/demo/ground_truth.json`, `server/demo/score.py`, the Review quality tab |
| Nothing is approved automatically | `server/approval.py`; `tests/test_workflow.py`, `tests/test_security.py` |
| Works without AI | Every run in this guide is rules-only; `DRISHTI_MOCK_LLM` double in tests |
| What is sent to Gemini | [ETHICS.md](ETHICS.md#privacy-what-leaves-the-server); `GET /api/system/status` -> `privacy` |
| Cost and limits | [OPERATIONS.md](OPERATIONS.md), `GET /api/system/status` |

More: [README.md](../README.md), [USER_GUIDE.md](USER_GUIDE.md), [FAQ.md](FAQ.md).
