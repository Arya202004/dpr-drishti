# DPR Drishti - operations on a small budget

Target: one AWS `t3.medium` instance (2 vCPU, 4 GiB), about USD 130 of credit, Gemini free tier. Nothing in the design
needs more: a single gunicorn worker, no queue service, no database, no autoscaling.

## Run

```sh
pip install -r requirements.txt
export GEMINI_API_KEY=...        # optional; without it every feature works rules-only
gunicorn -w 1 --threads 8 -t 300 -b 0.0.0.0:8080 server.app:app
```

`deploy/oracle-setup.sh` installs the same as a systemd service on an Ubuntu VM (keep the key in the service's
environment file, never in the repository). Health check: `GET /api/health`; status page data: `GET /api/system/status`.

## Settings (environment)

| Variable | Default | Effect |
|---|---|---|
| `DRISHTI_STORE` | `./store` | data directory |
| `GEMINI_API_KEY` | none | enables AI wording / summaries; read from the environment only |
| `GEMINI_DAILY_CALLS` | 200 | daily cap; after it the AI state is `exhausted`, rules-only continues |
| `GEMINI_RPM` | 10 | token-bucket calls per minute |
| `GEMINI_CALL_BUDGET` | 60 | calls per analysis job |
| `MAX_JOBS` | 2 | concurrent analyses; others wait with a visible queue position |
| `MAX_UPLOAD_MB` | 3072 | largest request body |
| `MAX_PAGES_PER_RUN` | 3000 | analysis refuses larger DPR sets (split into volumes) |
| `STORE_MAX_MB` | 4096 | disk budget; oldest unpinned runs and orphaned uploads/caches are pruned beyond it |
| `KEEP_RUNS` | 40 | recent runs kept (pinned showcase runs are always kept) |
| `CV_MAX_PAGES` | 400 | computer-vision features sampled beyond this many pages |
| `OCR_ENABLED` | 1 | Tesseract fallback for scanned pages (needs the binary) |
| `DRISHTI_WORKERS` | cpu-1 | PDF page workers |
| `REPORT_AI_TIMEOUT` | 8 | seconds the report waits for an AI summary |

## Cost guard behaviour

- **AI quota**: persistent daily counter (`store/usage.json`), token bucket, back-off on 429, circuit breaker that opens
  after 4 consecutive failures for 2 minutes then retries once. Identical prompts are served from the response cache and
  never cost quota, even when exhausted. The UI reads `ai.state` and shows "AI explanations paused - rule-based review
  continues; saved analyses are available".
- **Disk**: retention runs at start and after every analysis; temp uploads older than an hour are removed. The watchdog in
  `/api/system/status` reports free disk (and memory if `psutil` is installed).
- **CPU / memory**: heavy steps are opt-in or capped (OCR of drawings, vision reads, `CV_MAX_PAGES`, `MAX_JOBS`).

## Monthly cost estimate (approximate, USD; verify in the AWS pricing calculator)

Assumes the Mumbai (ap-south-1) region, Linux on-demand, running 24x7. Figures are list prices as I know them and can change.

| Item | Basis | Per month |
|---|---|---|
| Compute | t3.medium about 0.045 USD/h x 730 h | about 33 |
| Storage | 30 GB gp3 about 0.09 USD/GB-month | about 3 |
| Public IPv4 / Elastic IP | about 0.005 USD/h x 730 h | about 3.7 |
| Data transfer out | first 100 GB/month free; a review UI moves little | about 0 to 2 |
| Gemini | free tier | 0 |
| **Total (24x7)** | | **about 40** |

USD 130 therefore covers roughly three months of continuous running. To stretch it: stop the instance outside evaluation
windows (a stopped instance costs only the disk and the Elastic IP, about 7 per month), or use a smaller burst-friendly size
for demos. Saved showcase analyses mean evaluators can see complete output even if the instance was cold-started
without a Gemini key.

## Backups

The whole state is the `store/` directory. A nightly `tar` of `store/runs`, `store/library` and `store/activity.json` is
enough; uploads and caches can be regenerated from the originals.
