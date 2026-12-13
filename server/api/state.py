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
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from flask import abort, request
from werkzeug.datastructures import FileStorage

from .. import approval, auth, config, officers
from ..ingest import file_id, ingest_file
from ..llm import allowance
from ..llm.gemini import Gemini

RUN_ID = re.compile(r"^[0-9a-f]{6,16}$")
UI_DIR = pathlib.Path(__file__).resolve().parent.parent.parent / "ui" / "dist"
SUPPORT_EXT = (".pdf", ".docx", ".xlsx", ".xlsm", ".pptx", ".kml", ".kmz", ".dxf", ".csv")
DPR_EXT = (".pdf", ".docx", ".xlsx")
SCHEDULE_EXT = (".pdf", ".docx", ".xlsx", ".xlsm", ".csv")


def allowed_types() -> Dict[str, List[str]]:
    """Accepted upload extensions per slot (without the dot) - the single source of truth the UI reads.

    Exposed as ``limits.allowed_types`` by ``GET /api/system/status`` so the file pickers, the drop-zone captions and
    the client-side pre-check can never disagree with what the server really accepts.
    """
    strip = lambda t: [e.lstrip(".") for e in t]
    return {"dpr": strip(DPR_EXT), "schedules": strip(SCHEDULE_EXT), "support": strip(SUPPORT_EXT)}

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

    A copy of the showcase made from an older shipped version is refreshed once, under the run lock, and saved
    (:func:`server.showcase.refresh_copy`).
    """
    from .. import showcase

    run = json.loads(run_path(rid).read_text(encoding="utf-8"))
    if showcase.stale_copy(run):
        with run_lock(rid):
            run = json.loads(run_path(rid).read_text(encoding="utf-8"))
            if showcase.refresh_copy(run):
                save_run(rid, run)
    return run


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
    """Build the Gemini client for the calling visitor. The key is configured on the server and never travels to the browser.

    The call budget is the per-analysis cap, lowered to what is left of the visitor's daily allowance; when the
    allowance or the visitor share of the server cap is used up the budget is 0 and every feature runs rules-only.
    The visitor and IP are remembered on the client so :func:`settle_ai` can charge the calls that were really made.
    """
    key, ip = auth.owner_key(), auth.client_ip()
    left = allowance.remaining(key, ip)
    g = Gemini(api_key=config.GEMINI_KEY or None, model=None, budget=min(config.AI_CALLS_PER_RUN, left))
    g.visitor_key, g.visitor_ip = key, ip  # type: ignore[attr-defined]
    return g


def settle_ai(g: Gemini) -> None:
    """Charge the live Gemini calls ``g`` made to its visitor's daily allowance (cached answers are free)."""
    n = int(getattr(g, "calls", 0) or 0) - int(getattr(g, "_settled", 0))
    if n > 0:
        allowance.spend(getattr(g, "visitor_key", None), getattr(g, "visitor_ip", None), n)
        g._settled = int(getattr(g, "calls", 0))  # type: ignore[attr-defined]


def current_officer() -> Tuple[Optional[dict], str]:
    """Identify the calling officer from the signed bearer token (or, in dev/tests, the ``X-Officer`` headers).

    Returns:
        ``(officer_record_or_None, display_name)``. A missing, expired or forged token yields ``(None, "")``;
        the request gate in :mod:`server.auth` has already answered 401 for routes that require a token.
    """
    try:
        oid, name = auth.identity()
    except auth.AuthError:
        return None, ""
    o = officers.get(oid or "", auth.act_as())
    if o and o.get("evaluator"):
        name = "Evaluator"
    return o, (name or "").strip()


def officer_id() -> Optional[str]:
    """Return the calling officer's id, or None when nobody is signed in."""
    return (current_officer()[0] or {}).get("id")


def owner_ctx() -> Tuple[Optional[str], Optional[str]]:
    """Return ``(role id, ownership key)`` of the caller, for stamping new runs and addressing notifications."""
    oid = officer_id()
    return oid, (auth.owner_key() or oid)


def stamp_owner(run: Dict[str, Any], oid: Optional[str], key: Optional[str]) -> None:
    """Record who owns ``run``: the role id (for display and routing) and the ownership key (visitor or role id)."""
    run["owner"] = oid
    run["owner_key"] = key or oid


_SAFE_NAME = re.compile(r"[^\w .()\-\[\]]+", re.UNICODE)
_MAGIC = {".pdf": (b"%PDF",), ".docx": (b"PK",), ".xlsx": (b"PK",), ".xlsm": (b"PK",), ".pptx": (b"PK",), ".kmz": (b"PK",)}


class UploadError(ValueError):
    """A user-correctable upload problem; the message is safe to show verbatim (HTTP 400, ``bad_file``)."""


def safe_name(name: str) -> str:
    """Return a filesystem-safe file name (no path parts, no control or shell-special characters)."""
    base = pathlib.Path((name or "").replace("\\", "/")).name
    base = _SAFE_NAME.sub("_", base).strip(" .") or "upload"
    return base[:150]


def check_upload(f: FileStorage, allowed: Tuple[str, ...]) -> None:
    """Validate an uploaded file by extension and by its first bytes.

    Args:
        f: The uploaded file (its stream position is restored).
        allowed: Accepted extensions, lower case with dot.

    Raises:
        UploadError: with a plain-English reason when the file is empty, of the wrong type, or its content does not
            match its extension (for example a renamed executable).
    """
    name = f.filename or ""
    ext = pathlib.Path(name).suffix.lower()
    if not name:
        raise UploadError("A file arrived without a name. Please choose the file again.")
    if ext not in allowed:
        raise UploadError(
            f"{name}: this file type ({ext or 'no extension'}) is not accepted here. Accepted: "
            + ", ".join(e.lstrip(".").upper() for e in allowed) + "."
        )
    head = f.stream.read(8)
    f.stream.seek(0)
    if not head:
        raise UploadError(f"{name} is empty. Please check the file and upload it again.")
    magic = _MAGIC.get(ext)
    if magic and not any(head.startswith(m) for m in magic):
        raise UploadError(
            f"{name} does not look like a real {ext.lstrip('.').upper()} file (it may be damaged or renamed). "
            "Please open it, save it again as a PDF/Office file and retry."
        )


def _unique_tmp(name: str) -> pathlib.Path:
    """A collision-free temp path (unique per call, so concurrent uploads of the same name never clash)."""
    tmp = config.STORE / "uploads" / "_tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    return tmp / f"{uuid.uuid4().hex}_{safe_name(name)}"


def _commit(tmp: pathlib.Path, name: str) -> Tuple[str, pathlib.Path]:
    """Move ``tmp`` into ``uploads/<content-hash>/<name>`` and return ``(file_id, path)``."""
    fid = file_id(tmp)
    d = config.STORE / "uploads" / fid
    d.mkdir(parents=True, exist_ok=True)
    dest = d / safe_name(name)
    os.replace(tmp, dest)
    return fid, dest


def save_upload(f: FileStorage) -> Tuple[str, pathlib.Path]:
    """Store an uploaded file under ``uploads/<content-hash>/<name>``.

    Why: content-addressed storage makes re-uploads free and lets ingest caches be shared between runs; the temp
    name is unique per request so simultaneous uploads of equally named files cannot overwrite each other.

    Args:
        f: The uploaded file.

    Returns:
        ``(file_id, destination_path)``.
    """
    tmp = _unique_tmp(f.filename or "upload")
    f.save(tmp)
    return _commit(tmp, f.filename or "upload")


def stage_local_file(src: pathlib.Path, name: str) -> pathlib.Path:
    """Copy a bundled file into ``uploads/<hash>/`` as if it had been uploaded (used by the sample run).

    Args:
        src: Existing file.
        name: File name to store it under.

    Returns:
        The stored path.
    """
    t = _unique_tmp(name)
    shutil.copy(src, t)
    return _commit(t, name)[1]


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


def after_verify(rid: str, oid: Optional[str], key: Optional[str] = None, llm: Optional[Gemini] = None) -> None:
    """Initialise approval, record the owner and notify them of the verdict once a verify job finishes.

    Args:
        rid: Run id.
        oid: Owner's role id.
        key: Owner's ownership key (visitor id); defaults to ``oid``.
        llm: The Gemini client the analysis used; its calls are charged to the owner's daily allowance.
    """
    if llm is not None:
        settle_ai(llm)
    key = key or oid
    with run_lock(rid):
        r = load_run(rid)
        stamp_owner(r, oid, key)
        approval.init(r)
        save_run(rid, r)
    v = approval.verdict(r)
    nm = ", ".join(d["name"] for d in r["docs"] if d.get("category", "dpr") == "dpr") or ", ".join(d["name"] for d in r["docs"])
    nm = nm if len(nm) <= 70 else nm[:69].rstrip(" .,-(") + "…"
    if oid:
        officers.notify(
            "verdict", rid, f"{nm}: {v['label']} — {v['critical']} Critical, {v['major']} Major.", to=[key]
        )
        officers.notify(
            "template",
            rid,
            "Want to verify this DPR against other IRC / MoRTH documents too? "
            "Fill the rule template, upload it, then re-verify.",
            to=[key],
        )
    try:  # keep the disk budget: prune old unpinned runs after each new analysis
        from .. import retention

        retention.prune()
    except Exception:
        pass


def current_actor():
    """The caller as a :class:`server.reviews.Actor` (role, name, ownership key, evaluator flag), or None."""
    from .. import reviews

    o, nm = current_officer()
    if not o:
        return None
    return reviews.Actor(
        role_id=o.get("act_as") or o["id"],
        name=nm or o.get("role", ""),
        key=auth.owner_key(),
        evaluator=bool(o.get("evaluator")),
        officer=o,
    )
