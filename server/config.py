"""Central configuration for DPR Drishti.

@module   server.config
@layer    api
@stability stable

Every setting is read once, at import time, from an environment variable so that the same code runs on a
laptop,
in a container or on a single small cloud VM without edits. The Gemini API key is read **only** from the
``GEMINI_API_KEY`` environment variable; it is never written to disk or sent to the browser.

Environment variables
---------------------
``DRISHTI_STORE``        Data directory (runs, uploads, caches).
``DRISHTI_MOCK_LLM``     ``1`` swaps Gemini for a deterministic offline double (tests).
``DRISHTI_WORKERS``      Process-pool size for PDF page analysis.
``GEMINI_API_KEY``       Optional. Without it every feature still works in rules-only mode.
``GEMINI_DAILY_CALLS``   Daily cap on Gemini calls (default 200, below the free-tier ceiling).
``GEMINI_RPM``           Requests per minute (token bucket).
``MAX_JOBS``             Concurrent analysis jobs (default 2); the rest wait in a visible queue.
``MAX_UPLOAD_MB``        Largest accepted request body (default 200).
``MAX_FILE_MB``          Largest single uploaded file (default 100).
``MAX_PDF_PAGES``        Most pages in one uploaded PDF (default 1500).
``ZIP_MAX_RATIO``        Largest unpacked-to-packed size ratio of an Office or KMZ file (default 100).
``ZIP_MAX_UNPACKED_MB``  Largest total unpacked size of one Office or KMZ file (default 1024).
``UPLOAD_MB_PER_TOKEN_DAY``  Megabytes one visitor may upload in a day (default 600).
``STORE_MAX_MB``         Disk budget for the store; oldest unpinned data is pruned beyond it.
``KEEP_RUNS``            Recent runs kept by the retention policy (pinned runs are always kept).
``SAMPLE_COPIES_PER_VISITOR``  Sample copies (evaluator and per-level views) one visitor may hold; older ones are removed.
``SAMPLE_COPIES_KEPT``   Sample copies kept on the whole server; ``SAMPLE_TTL_HOURS`` removes idle ones; ``SAMPLE_MAX_MB`` is their disk budget.
``DRISHTI_SECRET``       Server secret for signing bearer tokens and the audit chain (auto-generated and
                         persisted under the store when absent).
``DRISHTI_ALLOW_HEADER_AUTH``  ``1`` accepts ``X-Officer`` headers as identity (tests / local dev only).
``AI_SEND_IMAGES``       ``1`` lets drawing page images go to Gemini (default ``0``: text excerpts only).
``AI_CALLS_PER_RUN``     Cap on Gemini calls spent by one analysis (default 12).
``AI_CALLS_PER_TOKEN_DAY``  Daily Gemini calls one visitor (token) may cause (default 25).
``AI_CALLS_PER_IP_DAY``  Daily Gemini calls one client IP may cause (default 4x the visitor allowance).
``AI_RESERVE_CALLS``     Part of ``GEMINI_DAILY_CALLS`` kept back from visitors for operators (default 40).
``RATE_LIMIT_SCALE``     Multiplier for the per-minute rate limits (default 1.0; tests raise it).
"""

from __future__ import annotations

import os
import pathlib
import threading
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent


def env(name: str, default: str = "") -> str:
    """Read an environment variable.

    Args:
        name: Preferred variable name (``DRISHTI_*``).
        default: Value used when the variable is unset.

    Returns:
        The variable's value, or ``default``.
    """
    if name in os.environ:
        return os.environ[name]
    return default


STORE = pathlib.Path(env("DRISHTI_STORE", str(ROOT / "store")))
for _d in ("uploads", "ingest", "profiles", "runs", "cache"):
    (STORE / _d).mkdir(parents=True, exist_ok=True)

GEMINI_MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.5-flash-lite")
GEMINI_FALLBACK_MODELS = [
    m
    for m in os.environ.get("GEMINI_FALLBACKS", "gemini-flash-lite-latest,gemini-3.1-flash-lite").split(",")
    if m
]
GEMINI_RPM = int(os.environ.get("GEMINI_RPM", "10"))  # free-tier friendly
GEMINI_DAILY_CALLS = int(os.environ.get("GEMINI_DAILY_CALLS", "200"))
GEMINI_CALL_BUDGET = int(os.environ.get("GEMINI_CALL_BUDGET", "60"))  # per job
# Quota maths: 200 calls/day / 12 per analysis ~ 16 full analyses, and on-demand explains are cached, so ~30
# typical analyses/day fit when most runs spend 4-6 calls (see docs/OPERATIONS.md).
AI_CALLS_PER_RUN = max(0, int(os.environ.get("AI_CALLS_PER_RUN", "12")))
AI_EXPLAIN_TOP_N = max(1, int(os.environ.get("AI_EXPLAIN_TOP_N", "6")))
AI_SEND_IMAGES = os.environ.get("AI_SEND_IMAGES", "0") == "1"  # privacy: page images stay on the server by default
AI_CALLS_PER_TOKEN_DAY = max(0, int(os.environ.get("AI_CALLS_PER_TOKEN_DAY", "25")))
AI_CALLS_PER_IP_DAY = max(0, int(os.environ.get("AI_CALLS_PER_IP_DAY", str(AI_CALLS_PER_TOKEN_DAY * 4))))
AI_RESERVE_CALLS = max(0, int(os.environ.get("AI_RESERVE_CALLS", "40")))
TOKEN_TTL_SECS = int(os.environ.get("DRISHTI_TOKEN_TTL_HOURS", "12")) * 3600
RATE_LIMIT_SCALE = float(os.environ.get("RATE_LIMIT_SCALE", "1.0"))
MOCK_LLM = env("DRISHTI_MOCK_LLM", "") == "1"

CV_MAX_PAGES = int(os.environ.get("CV_MAX_PAGES", "400"))  # computer vision is sampled beyond this
OCR_ENABLED = os.environ.get("OCR_ENABLED", "1") == "1"
WORKERS = int(env("DRISHTI_WORKERS", str(max(1, (os.cpu_count() or 2) - 1))))

MAX_JOBS = max(1, int(os.environ.get("MAX_JOBS", "2")))
MAX_UPLOAD_MB = int(os.environ.get("MAX_UPLOAD_MB", "200"))
MAX_FILE_MB = int(os.environ.get("MAX_FILE_MB", "100"))
MAX_PDF_PAGES = int(os.environ.get("MAX_PDF_PAGES", "1500"))
ZIP_MAX_RATIO = int(os.environ.get("ZIP_MAX_RATIO", "100"))
ZIP_MAX_UNPACKED_MB = int(os.environ.get("ZIP_MAX_UNPACKED_MB", "1024"))
ZIP_MAX_MEMBERS = int(os.environ.get("ZIP_MAX_MEMBERS", "20000"))
UPLOAD_MB_PER_TOKEN_DAY = int(os.environ.get("UPLOAD_MB_PER_TOKEN_DAY", "600"))
STORE_MAX_MB = int(os.environ.get("STORE_MAX_MB", "4096"))
KEEP_RUNS = int(os.environ.get("KEEP_RUNS", "40"))
SAMPLE_COPIES_PER_VISITOR = max(2, int(os.environ.get("SAMPLE_COPIES_PER_VISITOR", "6")))
SAMPLE_COPIES_KEPT = max(4, int(os.environ.get("SAMPLE_COPIES_KEPT", "600")))  # about 2.6 MB each: 600 copies = 1.6 GB
SAMPLE_TTL_HOURS = max(1, int(os.environ.get("SAMPLE_TTL_HOURS", "168")))  # idle (not read, not changed) for 7 days
SAMPLE_MAX_MB = max(10, int(os.environ.get("SAMPLE_MAX_MB", "2000")))
SAMPLE_NEW_PER_IP_HOUR = max(1, int(os.environ.get("SAMPLE_NEW_PER_IP_HOUR", "6")))  # new sample copies one address may start per hour
# Source-pane spreadsheet views (POST /api/page/view): a range the review cites, any other range, the response size, the caches.
SHEET_VIEW_MAX_ROWS = int(os.environ.get("SHEET_VIEW_MAX_ROWS", "400"))
SHEET_VIEW_MAX_COLS = int(os.environ.get("SHEET_VIEW_MAX_COLS", "60"))
SHEET_VIEW_MAX_CELLS = int(os.environ.get("SHEET_VIEW_MAX_CELLS", "12000"))
SHEET_SLICE_MAX_ROWS = int(os.environ.get("SHEET_SLICE_MAX_ROWS", "60"))
SHEET_SLICE_MAX_COLS = int(os.environ.get("SHEET_SLICE_MAX_COLS", "30"))
SHEET_VIEW_MAX_BYTES = int(os.environ.get("SHEET_VIEW_MAX_KB", "2048")) * 1024
SHEET_CACHE_MAX_MB = int(os.environ.get("SHEET_CACHE_MAX_MB", "64"))
SHEET_SLICE_CACHE_MAX_MB = int(os.environ.get("SHEET_SLICE_CACHE_MAX_MB", "16"))
MAX_PAGES_PER_RUN = int(os.environ.get("MAX_PAGES_PER_RUN", "3000"))


def _load_key() -> str:
    """Return the Gemini API key from the environment (empty string when none is configured)."""
    return os.environ.get("GEMINI_API_KEY", "").strip()


GEMINI_KEY = _load_key()


def write_atomic(path: pathlib.Path, text: str) -> None:
    """Write text to ``path`` via a temp file and rename.

    Why: a crash or a concurrent reader must never observe a half-written run file.

    Args:
        path: Destination file.
        text: Full file content (UTF-8).
    """
    tmp = path.with_name(path.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
    tmp.write_text(text, encoding="utf-8")
    for attempt in range(40):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:  # Windows refuses to replace a file that a reader has open for a moment; try again
            if attempt == 39:
                raise
            time.sleep(0.025)
