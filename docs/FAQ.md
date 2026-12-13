# DPR Drishti - frequently asked questions

## About the tool

**What is it?**
A review assistant. It reads a Detailed Project Report and its supporting files and lists observations with their
evidence (document, page, quote, value). The officer accepts or dismisses each one.

**Does it approve or reject a DPR?**
No. Nothing in the product approves automatically. The four-level workflow needs a named officer at each hand-off, and
final approval is refused while a confirmed Critical observation is open unless the Chairman approves with conditions
and writes a rationale ([ETHICS.md](ETHICS.md)).

**How accurate is it?**
Unknown on real DPRs. On the bundled fictional sample it recognises most of the 23 planted defects and misses three that
are listed on purpose; on a seeded synthetic corpus it is scored per defect class with denominators
([BENCHMARK.md](BENCHMARK.md)). Both test sets were written by the team that wrote the checks, so they flatter the
tool. Use it as a triage aid and a second pair of eyes, not as a measurement of DPR quality.

**What does "confidence" mean?**
How mechanical the check is. A total recomputed in a ruled table is high; a value read from prose or rebuilt from
fragments is lower. It is a heuristic, not a probability.

**Why is something I think is serious only Minor?**
Severity is set by rule from the type of check. Comparisons with the reference project are capped at Advisory or Minor
on purpose, because that project is not an official clause. Cost, length, extent and chainage-arithmetic conflicts are
not capped. You decide; you can accept any observation and escalate it.

**What does "insufficient evidence" mean?**
The quoted text could not be found on the cited page, or no evidence is attached. Check the source document.

**What if the tool finds nothing?**
That means the implemented checks passed, not that the DPR is correct. Design adequacy, geotechnical judgement and rate
reasonableness are outside the tool.

## Documents and formats

**Which files can I upload?**
DPR: PDF, DOCX, XLSX. Schedules and BOQ: XLSX (sheets are read separately; hidden sheets are flagged), also PDF or
DOCX. Drawings: PDF or ASCII DXF. Alignment: KML, KMZ or CSV with chainage markers.

**What are the size limits?**
The request body is limited by `MAX_UPLOAD_MB` (default 200; one file 100 MB, see README) and a run by `MAX_PAGES_PER_RUN` (default 3000 pages;
split larger sets into volumes). Time grows with page count; the 16-page sample takes a few seconds. A time for a
600-page DPR has not been measured for this document and is not claimed here.

**Scanned PDFs?**
Text is read from the text layer. Scanned pages need Tesseract installed on the server and `OCR_ENABLED=1`; accuracy
depends on scan quality. Pages that stay unreadable are listed as such.

**Hindi or mixed-language documents?**
The interface is available in Hindi and English. Checks are tuned for English text and `km+mmm` chainages; Hindi text
in a DPR is carried but not analysed in depth.

**Why does my chainage not appear on the map?**
An observation is placed by the first chainage it mentions, and only inside the range surveyed in your alignment file.
Gaps larger than 500 m in the survey are not interpolated. Observations without a chainage are counted as "not placed".

**Why do I see many "section missing" observations?**
The reference outline comes from a different, longer DPR. They are grouped and ranked low; judge them against what
your DPR should contain.

**Which standards does it check against?**
A built-in baseline mined from one public reference DPR, and an IRC edition catalogue used to flag missing, mixed and
superseded editions. It does not contain an official clause library. You can add rules by filling the template under
**Standards**; those rules cite the pack, code, edition and clause. Edition data is marked "verify against the current
IRC edition".

## AI and privacy

**Does it need an AI key?**
No. Everything works without one; the AI adds plain-language rewording and a counts-based summary.

**Is my DPR sent to Google?**
Not by default. With a key configured, short text excerpts go to the Gemini API only when an officer asks for AI wording
(an observation's title, description, up to three quotes and severity), asks for an AI summary (a paragraph of counts), or
builds a rule profile from a reference document (up to eight pages of that document). Page images go only if the operator
sets `AI_SEND_IMAGES=1`. Uploaded files, officer names and the audit log are never sent. The full list is in
[ETHICS.md](ETHICS.md#privacy-what-leaves-the-server). For a confidential DPR, run the server without a key.

**What happens when the AI quota runs out?**
A calm banner says AI wording is paused. The review, evidence, map and approval keep working, and saved AI wording stays
visible. The default daily cap is 200 calls and one analysis may spend at most 12 (`AI_CALLS_PER_RUN`); wording is
on-demand, so typical use is far below the cap.

**Who can see my uploaded DPR?**
Any signed-in officer can open any run in this version: there is no per-office scoping, and roles are attribution rather
than access control until single sign-on is added ([SECURITY.md](SECURITY.md)). Reading the list of saved analyses needs
no sign-in. Do not put confidential documents on a shared evaluation server.

**How do I delete a DPR?**
Open it in History and delete (needs sign-in). The run and the uploads no other run uses are removed. Pinned saved
analyses cannot be deleted. Old unpinned runs are also pruned by `KEEP_RUNS` and `STORE_MAX_MB`.

## Approval

**Why is my queue empty at level 2, 3 or 4?**
A DPR reaches a level only when the previous level forwards it. To see a level's screen without waiting, use **Load the
sample into my queue** on the Approvals page: it places a copy of the saved sample at your level, with earlier levels
simulated and labelled.

**Why can't I forward at level 2 or 3?**
Only the final role of a level (Regional Officer at level 2, GM / CGM (Tech) at level 3) may forward. Other roles can
record a recommendation. At level 1 any role may forward.

**Is the audit log tamper-proof?**
Tamper-*evident*. Each entry carries a keyed hash of the one before it and the head is stored outside the run file, so
edits, deletions, truncation and reordering are detected. Someone with the server secret and disk access could still
forge a log; see [SECURITY.md](SECURITY.md) for the production plan (external anchoring).

**Why was "Approve" refused?**
A confirmed Critical is still open or the verdict is "Not valid as submitted". The Chairman can *approve with conditions*
with at least one condition and a written rationale of 15 characters or more; it is logged.

## Running it

**How much does it cost to run?**
Roughly USD 40 a month on one AWS t3.medium running all the time, mostly compute (the estimate and its assumptions are in
[OPERATIONS.md](OPERATIONS.md)). It is designed for one small VM, a single worker and no database.

**Can several officers work at once?**
Yes for reading and deciding. Analyses are limited to `MAX_JOBS` at a time (default 2); the others wait and show their
queue position. State is JSON on one server, so run a single worker.

**Port 8080 is busy.**
Set `PORT` (for example `PORT=8090 python -m server.app`). `START_DPR_DRISHTI.bat` stops an older instance on 8080 first.

**The sample did not load.**
The sample files must be present in `server/demo/`. Regenerate them with `python -m server.demo.make_demo`.

## Adoption (a proposal, not a record)

There is no pilot-user evidence in this repository. A sensible rollout, in order: (1) one Regional Office runs the tool
beside its normal scrutiny on 5 to 10 closed DPRs and compares observations with what the officers found, adding every
miss to the test corpus; (2) measure reviewer hours per DPR and the share of observations officers accept; (3) agree
a verified rule pack for the office's common standards and keep it in the Standards library; (4) only then add single
sign-on and per-office scoping and widen to PIUs. Success would be judged on time saved and on accepted-observation
rate, not on the tool's own benchmark.

## Where to go next

[USER_GUIDE.md](USER_GUIDE.md) for tasks, [EVALUATOR_GUIDE.md](EVALUATOR_GUIDE.md) for a guided tour,
[TECHNICAL.md](TECHNICAL.md) for how it works.
