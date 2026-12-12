# Sample benchmark (seeded errors)

This is a **small, self-made check, not a statistical claim**. Synthetic files (a BOQ workbook, schedules and drawing
sheets built from the bundled sample DPR) carry a fixed number of deliberately injected errors, and identical clean
copies are used to count false alarms. Error types and counts are fixed in `tests/benchmark.py`, so the run is
reproducible (`python tests/benchmark.py --write-docs`).

Read the table as follows: *Seeded* is the denominator (injected errors of that type), *Detected* is how many the
named check reported, and *False positives* counts findings of the same check on the clean copy. Any row with
Detected below Seeded is a miss and is shown as is.

| Seeded error type | Seeded | Detected | Recall | False positives on clean copy |
|---|---|---|---|---|
| BOQ: line amount | 3 | 3 | 100 % | 1 |
| BOQ: unit mismatch | 2 | 2 | 100 % | 0 |
| BOQ: duplicate line | 2 | 2 | 100 % | 0 |
| BOQ: rate outlier | 1 | 1 | 100 % | 0 |
| BOQ: column total | 2 | 2 | 100 % | 1 |
| Schedule: structures missing from a register (3 dropped) | 1 | 1 | 100 % | 1 |
| Schedule: structures not in the schedule (2 added) | 1 | 1 | 100 % | 1 |
| Drawings: chainage gap between sheets (300 m) | 1 | 1 | 100 % | 0 |
| Drawings: structure drawn but not scheduled | 1 | 1 | 100 % | 0 |
| **Total** | **14** | **14** | **100 %** | **4** |

On this sample no seeded error was missed, and 4 false alarms appeared on the clean copies.

## What this does and does not show

- It covers only the deterministic estimate, schedule and drawing checks. It does not measure the IRC / MoRTH
  parameter comparison, the text-reading steps or the optional AI wording.
- The seeded errors were written by the same team that wrote the checks, so the recall figure is optimistic for real
  documents, which contain layouts and mistakes nobody anticipated.
- The clean copies are also synthetic; the false-positive count says nothing about how noisy the tool is on a real
  DPR. Real-world precision and recall have not been measured.
- Separately, the bundled sample DPR has 11 planted defects and `/api/demo` is expected to find all 11 (see the
  Review quality tab). That is a single document used as a regression guard.
