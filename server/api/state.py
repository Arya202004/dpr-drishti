"""Shared helpers for the API blueprints: run storage, locking, uploads, officer identity.

@module   server.api.state
@layer    api
@stability stable

Every blueprint needs the same few primitives: read/write a run file safely, serialise writers per run,
save an
upload under its content hash, build the Gemini client, and identify the calling officer from request headers.
They live here so the blueprints stay thin and none of them imports another.
"""

from __future__ import annotations

import collections
import glob
import json
import os
import pathlib
import re
import shutil
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple
from urllib.parse import unquote

from flask import abort, request
from werkzeug.datastructures import FileStorage

from .. import approval, config, officers
from ..ingest import file_id, ingest_file
from ..llm.gemini import Gemini

RUN_ID = re.compile(r"^[0-9a-f]{6,16}$")
UI_DIR = pathlib.Path(__file__).resolve().parent.parent.parent / "ui" / "dist"
SUPPORT_EXT = (".pdf", ".docx", ".xlsx", ".xlsm", ".pptx", ".kml", ".kmz", ".dxf", ".csv")
SCHEDULE_EXT = (".pdf", ".docx", ".xlsx", ".xlsm", ".csv")

# One writer per run: uploads in quick succession must not overwrite each other's changes.
_RUN_LOCKS: Dict[str, threading.RLock] = collections.defaultdict(threading.RLock)
_DOCS: Dict[str, dict] = {}  # in-memory cache of re-ingested documents (page rendering, extraction)

ProgressFn = Callable[..., None]


def run_lock(rid: str) -> threading.RLock:
    """Return the re-entrant lock that serialises read-modify-write cycles on run ``rid``."""
    return _RUN_LOCKS[rid]


def run_path(rid: str) -> pathlib.Path:
    """Return the JSON path of a run.

    Raises:
        FileNotFoundError: if ``rid`` is not a well-formed run id (blocks path tricks) .
    """
    if not RUN_ID.match(rid or ""):
        raise FileNotFoundError(rid)
    return config.STORE / "runs" / f"{rid}.json"


def load_run(rid: str) -> Dict[str, Any]:
    """Load a run document.

    Args:
        rid: Run id (hex string).

    Returns:
        The run dict (findings, docs, support, approval, cross, ...).

    Raises:
        FileNotFoundError: if the run does not exist (mapped to HTTP 404 by the app).
    """
    return json.loads(run_path(rid).read_text(encoding="utf-8"))


def public_run(run: Dict[str, Any]) -> Dict[str, Any]:
    """Return a copy of ``run`` safe to send to a browser: server-side file paths are removed."""
    out = dict(run)
    for key in ("docs", "support"):
        out[key] = [{k: v for k, v in d.items() if k != "path"} for d in run.get(key, [])]
    return out


def save_run(rid: str, run: Dict[str, Any]) -> None:
    """Persist a run atomically. Callers that modify a run should hold :func:`run_lock`."""
    config.write_atomic(run_path(rid), json.dumps(run, default=float))


def recent_run_ids(limit: int) -> List[str]:
    """Return the ids of the ``limit`` most recently modified runs, newest first."""
    files = sorted((config.STORE / "runs").glob("*.json"), key=lambda p: -p.stat().st_mtime)
    return [f.stem for f in files[:limit]]


def llm_from_req() -> Gemini:
    """Build the Gemini client. The key is configured on the server and never travels to the browser."""
    return Gemini(api_key=config.GEMINI_KEY or None, model=None, budget=None)


def current_officer() -> Tuple[Optional[dict], str]:
    """Identify the calling officer from the ``X-Officer`` / ``X-Officer-Name`` headers.

    Returns:
        ``(officer_record_or_None, display_name)``. Sign-in is a demo (role + name); production would use SSO.
    """
    o = officers.get(request.headers.get("X-Officer", ""))
    return o, unquote(request.headers.get("X-Officer-Name", "")).strip()


def officer_id() -> Optional[str]:
    """Return the calling officer's id, or None when nobody is signed in."""
    return (current_officer()[0] or {}).get("id")


def save_upload(f: FileStorage) -> Tuple[str, pathlib.Path]:
    """Store an uploaded file under ``uploads/<content-hash>/<name>``.

    Why: content-addressed storage makes re-uploads free and lets ingest caches be shared between runs.

    Args:
        f: The uploaded file.

    Returns:
        ``(file_id, destination_path)``.
    """
    tmp = config.STORE / "uploads" / "_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    p = tmp / f"{os.getpid()}_{pathlib.Path(f.filename).name}"
    f.save(p)
    fid = file_id(p)
    d = config.STORE / "uploads" / fid
    d.mkdir(parents=True, exist_ok=True)
    dest = d / pathlib.Path(f.filename).name
    shutil.move(p, dest)
    return fid, dest


def stage_local_file(src: pathlib.Path, name: str) -> pathlib.Path:
    """Copy a bundled file into ``uploads/<hash>/`` as if it had been uploaded (used by the sample run).

    Args:
        src: Existing file.
        name: File name to store it under.

    Returns:
        The stored path.
    """
    tmp = config.STORE / "uploads" / "_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    t = tmp / f"{os.getpid()}_{name}"
    shutil.copy(src, t)
    fid = file_id(t)
    d = config.STORE / "uploads" / fid
    d.mkdir(parents=True, exist_ok=True)
    dest = d / name
    shutil.move(t, dest)
    return dest


def doc_for(docid: str) -> dict:
    """Return the ingested document whose id (or upload folder) is ``docid``, re-ingesting from disk if needed.

    Raises:
        werkzeug.exceptions.NotFound: if no stored upload matches.
    """
    if docid in _DOCS:
        return _DOCS[docid]
    for c in glob.glob(str(config.STORE / "uploads" / "*" / "*")):
        if pathlib.Path(c).parent.name == docid or file_id(c) == docid:
            d = ingest_file(c, pathlib.Path(c).name)
            _DOCS[docid] = d
            return d
    abort(404)


def ingest_support(
    saved: List[Tuple[str, pathlib.Path]], cat: str, prog: ProgressFn, lo: float = 0.05, hi: float = 0.85
) -> List[dict]:
    """Read and summarise supporting documents (extraction plus per-document counts).

    Args:
        saved: ``(display_name, stored_path)`` pairs.
        cat: Category (schedules, drawings, boq, alignment, reports, other).
        prog: Progress callback.
        lo: Progress fraction at the start of this phase.
        hi: Progress fraction at the end of this phase.

    Returns:
        Support-document records to append to ``run["support"]``.

    Raises:
        RuntimeError: if a file cannot be read (message names the file).
    """
    from ..intel.analyze import analyze_cached
    from ..verify.cross import _reg_counts

    added = []
    for i, (fn, dest) in enumerate(saved):
        prog("ingest", lo + (hi - lo) * i / len(saved), f"Reading {fn}")
        try:
            d = ingest_file(dest, fn)
        except Exception as e:
            raise RuntimeError(f"{fn}: {str(e)[:200]}")
        prog("extract", lo + (hi - lo) * (i + 0.6) / len(saved), f"Extracting values from {fn}")
        try:
            an = analyze_cached(d)
            facts = len([x for x in an["facts"] if not x["key"].startswith("kv:")])
        except Exception:
            facts = 0
        try:
            structs = sum(_reg_counts(d).values())
        except Exception:
            structs = 0
        added.append(
            {
                "id": d["id"],
                "name": fn,
                "category": cat,
                "path": str(dest),
                "npages": d["npages"],
                "kind": d["kind"],
                "facts": facts,
                "structures": structs,
                "tables": sum(len(p.get("tables", [])) for p in d["pages"]),
            }
        )
    return added


def cross_validate_run(rid: str, prof: dict, prog: ProgressFn, lo: float = 0.0, hi: float = 1.0) -> dict:
    """Run cross-validation on run ``rid`` and persist the result (caller holds the run lock).

    Returns:
        The updated run.
    """
    from ..verify.cross import cross_validate

    run = cross_validate(load_run(rid), prof, lambda st, p, m="": prog("sched", lo + (hi - lo) * p, m))
    run["cross_stale"] = False
    save_run(rid, run)
    return run


def after_verify(rid: str, oid: Optional[str]) -> None:
    """Initialise approval, record the owner and notify them of the verdict once a verify job finishes."""
    with run_lock(rid):
        r = load_run(rid)
        r["owner"] = oid
        approval.init(r)
        save_run(rid, r)
    v = approval.verdict(r)
    nm = ", ".join(d["name"] for d in r["docs"])
    nm = nm if len(nm) <= 70 else nm[:69] + "…"
    if oid:
        officers.notify(
            "verdict", rid, f"{nm}: {v['label']} — {v['critical']} Critical, {v['major']} Major.", to=[oid]
        )
        officers.notify(
            "template",
            rid,
            "Want to verify this DPR against other IRC / MoRTH documents too? "
            "Fill the rule template, upload it, then re-verify.",
            to=[oid],
        )
    try:  # keep the disk budget: prune old unpinned runs after each new analysis
        from .. import retention

        retention.prune()
    except Exception:
        pass
