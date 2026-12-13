# DPR Drishti - user guide

For Section Officers and the reviewing officers above them. Task by task, with the four approval levels at the end. If
you are evaluating the tool rather than using it, read [EVALUATOR_GUIDE.md](EVALUATOR_GUIDE.md) instead.

What the tool does, in one sentence: it reads a DPR and its supporting files, lists observations with their evidence,
and you decide each one. It never approves anything. Limits and responsible use are in [ETHICS.md](ETHICS.md).

> The screenshots in this guide were taken from an earlier build and a constructed sample ("Demo DPR"); the screens, labels and
> navigation of the current build differ. The text of each task is current; use the live site for the present screens.

![Home](img/01-home.png)

## 1. Start

1. Open the address your office gives you (on your own machine: <http://localhost:8080>).
2. Choose your **level** and **role**, and type your name. There is no password in this version; your role and name are
   recorded against every decision you make. You can look around without signing in, but deciding, uploading and
   approving need it.
3. Choose **English** or **Hindi** at the top right. The interface changes at once. Observation text itself is written
   in English.

New here? Press **Try a sample DPR**. It loads a fictional project with a known set of planted defects so you can
practise.

## 2. Review a DPR

**Upload.** On Home, drop the DPR into the DPR box (PDF, DOCX or XLSX). Technical schedules can go in the second
box. You can add a BOQ, drawings and the alignment file later from *Supporting documents*. Press **Analyse**.

**Watch the progress.** The stages are named (reading, tables, checks, cross-validation). Large DPRs take longer; if
two other analyses are running yours waits and shows its place in the queue. If a file cannot be read, the message says
which file and why (for example "this PDF could not be read; try re-saving it").

**Read the verdict.** The top of the Review page shows one of: *Valid*, *Valid with revisions required* or *Not valid as submitted*,
with the number of Critical, Major, Minor and Advisory observations and the reason. Once supporting documents are
added, a second "package" verdict counts their observations too. Both are indicative readings of the observations,
not a ruling. Details are in [Section 3](#3-work-through-the-observations).

![Review overview](img/02-review-overview.png)

## 3. Work through the observations

Open the **IRC / MoRTH verification** tab.

- **Severity** is shown by colour, icon and word (never colour alone). Critical and Major first.
- **Filter** by severity or category (Arithmetic, Consistency, Cross-document, Compliance, Completeness, Technical
  validation, Document integrity). Search by chainage or word.
- **Open one** to see the evidence drawer: the page image with the cited value boxed, the quoted text, whether the
  quote was found on the cited page, the requirement relied on, why it has this severity, the confidence and a suggested
  action. Where the tool recomputed a figure you see the working (for example `45,000 x 1,800 = 81,000,000`).
- **Decide.** *Accept* means "this is a real problem, record it". *Dismiss* means "not an issue here". Dismissing a
  Critical or Major needs a written reason (five characters or more). Your name and the time are stored.
- **Keyboard.** A accept, D dismiss, J next, K previous, Esc closes the drawer.
- **"Insufficient evidence"** means the quote could not be matched to the cited page or no evidence is attached.
  Treat it as a prompt to check the source document.
- **Bulk actions** are available for groups of undecided observations. Bulk dismissal of Critical or Major needs one
  reason that covers them; later levels will see these as "dismissed - second look".

What confidence means: how mechanical the check is. A recomputed total in a ruled table is high; a value read from
prose is lower. It is not a probability.

![Verification list](img/03-verification-list.png)
![Evidence drawer](img/04-evidence-drawer.png)

### AI wording (optional)

If the server has an AI key, an *AI wording* button appears on Critical, Major and the most confident observations. It
rewrites the observation in plain language and is clearly labelled. The rule-based text is always shown beside it. If
the tool says "AI explanations paused", the review itself is unaffected. What leaves the server when you press the
button is listed in [ETHICS.md](ETHICS.md#privacy-what-leaves-the-server). For a restricted DPR, ask the administrator to run
the server without an AI key.

## 4. Add supporting documents and cross-validate

Open **Supporting documents & cross-validation**.

1. Add the technical schedule, BOQ, drawings, the alignment file (KMZ, KML or CSV) and any other report, each under its
   own heading. Sheets of a workbook and pages of a drawing PDF are read separately.
2. Press **Cross-validate**. The tool compares:
   - the main parameters across documents (design speed, widths, cost, project length);
   - the project extent in each document;
   - structures: the technical schedule is the anchor; a structure of the same type within 250 m counts as the same one;
   - BOQ totals against the DPR cost;
   - drawing sheet ranges (gaps between sheets) and structures drawn but not scheduled.
3. Cross-document observations are labelled and numbered `XV-nnn`; observations inside a supporting document are marked
   as such.

![Supporting documents](img/15-supporting-crossval.png)

## 5. See where a problem is

- **Map.** Needs an alignment file. Satellite or street layer, chainage labels, a pin per located observation (colour,
  icon and label by severity). Click a pin to open the observation; use *Go to chainage* to jump to, say, 14+200.
  Satellite tiles need internet access. An observation that mentions no chainage cannot be placed; the map says how many.
- **3D corridor.** The road as a ribbon along the alignment with beacons for observations. Orbit, fly-along and
  drive-through. The ground is flat and the road width is exaggerated for visibility; both are stated on screen.
- **Drawings.** Page images with pan and zoom, a strip of sheets, the title-block data of each sheet (drawing number,
  revision, scale, date, chainage range) and pins where an observation cites that page.
- **Structures.** One chainage-ordered register of bridges, culverts and underpasses across all documents, with a status
  (*Consistent*, *Chainage differs*, *Not in all documents*) and CSV export.
- **Overview.** Severity donut, category bars and a chainage heat-strip of where observations cluster along the corridor.

![Map](img/05-map.png)
![3D corridor](img/06-corridor-3d.png)
![Drawings](img/07-drawings.png)
![Structures](img/08-structures.png)

## 6. Judge the review itself

**Review quality** shows how many observations carry evidence, the confidence mix, how many you accepted (the share of
decided observations that you confirmed) and, for the sample, a scored list of planted defects including the ones the tool
missed. For your own DPRs there is no ground truth, so only the first three apply. The scored list is a self-made test,
not an accuracy claim.

![Review quality](img/09-quality.png)

## 7. Reports and exports

*Summary & approval* and the **Report** page give the consolidated result. Download:

| File | Contents |
|---|---|
| CSV, XLSX, JSON | All observations with severity, evidence and decisions |
| DOCX (observations), Report (DOCX), Summary (DOCX) | Formatted review for forwarding |
| Extraction workbook | What was read from each document (facts, structures, drawings, totals) |
| KMZ | Alignment and observations for Google Earth |
| Print | Print-ready report page |

![Report](img/10-report.png)

## 8. Saved analyses, history, standards

- **Recent analyses** under each upload box and **History** list earlier runs with who ran them, the verdict, and whether
  AI was used. Opening one never re-analyses and never calls the AI service. Re-analysis is a separate, explicit button.
- Runs marked **Saved analysis** are pre-computed samples that stay available and cannot be deleted.
- **Standards** lets you download a spreadsheet template (codes, rules, parameter keys), fill in rules from the
  documents you rely on, and upload it. Rules with a valid parameter key, operator and number are enforced while the pack
  is enabled and cite the pack, code, edition and clause. Rules extracted from an uploaded PDF are *candidates* and are
  never enforced until you enable each one. The built-in baseline is one public reference document, not an official
  clause library.

## 9. The approval workflow

A reviewed DPR moves through four levels. Each level has its own screen under **Approvals**, shows what earlier levels
decided and wrote, and never asks you to redo their work. Hand-offs notify the next level through the bell icon.

| Level | Office | Roles | Screen |
|---|---|---|---|
| 1 | PIU: Submission and Field Check | Manager, DGM, Project Director | Scrutiny desk |
| 2 | Regional Office: Regional Vetting | Technical Officer, Regional Officer (CGM/GM) | Technical review |
| 3 | DPR Cell and Technical Division: Specialised Audit | Domain Expert, DGM (DPR Cell), GM / CGM (Tech) | Decision brief |
| 4 | Apex Management: Final Sanction | Member (Projects/Tech), Chairman | Sanction console |

At level 1 any role may forward. At levels 2 and 3 only the final role of that level (Regional Officer; GM / CGM Tech)
may forward; the other roles may **record a recommendation**, which does not move the DPR. At level 4 only the Chairman
concludes. A DPR sits in a level's queue only after the level before forwarded it. For a safe way to try a level without
waiting for a colleague, use **Load the sample into my queue** on the Approvals page: it places a copy of the saved sample at your level,
with earlier levels simulated and labelled.

### Level 1 - Scrutiny desk

![Scrutiny desk](img/11-l1-scrutiny.png)

Your queue shows each DPR awaiting first review with a meter of observations decided out of the total.

1. Open a DPR. The undecided observations are listed worst first.
2. Triage quickly: accept or dismiss each, or use the bulk buttons for pending Minor and Advisory items. Critical items
   must each be decided; dismissing one needs a reason.
3. Optionally flag an observation to *escalate*: it will be put in front of level 2 even though you decided it.
4. Press **Forward to Level 2**. A scrutiny note is required. The button is disabled, with the reason, while a Critical is
   undecided.

### Level 2 - Technical review

![Technical review](img/12-l2-technical.png)

You see only what needs a second look: observations level 1 escalated, every Critical and Major, and Criticals that
level 1 dismissed ("dismissed - second look"). Beside each you see level 1's note, a diff of level 1's decisions,
cross-document anomalies and structure mismatches.

- **Forward to Level 3** with a note, or **Return to Level 1** with a reason (it goes back to the previous level's queue
  with your reason attached).
- If your role is not the final role of this level, add a **recommendation** instead.

### Level 3 - Decision brief

![Decision brief](img/13-l3-decision-brief.png)

A one-page brief: verdict, top risks, project facts with their source page (length, cost, design speed), unresolved items,
who decided what, a severity donut and a chainage heat-strip, and a compliance checklist. Recommend, return or forward.

### Level 4 - Sanction console

![Sanction console](img/14-l4-sanction.png)

An executive page: verdict, five key figures, risk register, the full audit trail and whether the tamper-evidence check
passes. Actions: **Approve**, **Approve with conditions**, **Reject** (with a reason).

- **Approve** is refused while a confirmed Critical is still open or the verdict is "Not valid as submitted", and the
  console says why.
- **Approve with conditions** needs at least one condition and a written rationale (15 characters or more); the
  rationale is stored in the audit log.
- Nothing here changes the observations. Corrections happen in the documents, followed by *Re-verify*.

## 10. When something goes wrong

| You see | What to do |
|---|---|
| "This file could not be read" | Re-save the file (PDF from the source, not a print of a print) or upload DOCX or XLSX. Scanned PDFs need OCR (an administrator setting). |
| "AI explanations paused" | The AI quota is used up or the service is unreachable. The review is unaffected; saved analyses stay available. |
| "Your queue is empty" at levels 2 to 4 | Nothing has been forwarded to your level. Ask the previous level, or use **Load the sample into my queue**. |
| The map says N observations could not be placed | Those observations mention no chainage inside the surveyed alignment. |
| A pin is missing for a chainage you expect | The alignment file has no marker near it (gaps larger than 500 m are not interpolated). |
| "Sign in to do this" | Your sign-in expired (12 hours). Sign in again. |
| Many "section missing" style notes | The reference outline expects chapters a short document does not have. They are grouped and ranked low; judge them for your DPR. |

Keyboard help: Tab and Shift+Tab move through controls; every control has a visible focus ring; the first Tab on a page
offers "Skip to main content". Animations are reduced if your system asks for reduced motion.

Language: the entry screen and Help are available in English and Hindi. All other screens are English only, and the language switch is not shown on them.
