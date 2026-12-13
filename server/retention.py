"""Storage retention and a small disk/memory watchdog for single-instance deployments.

@module   server.retention
@layer    api
@stability stable

Policy (keeps a small cloud disk from filling up, never touches pinned showcase analyses):

1. keep the ``KEEP_RUNS`` most recent runs plus every run flagged ``pinned``;
2. delete uploads and ingest caches that no kept run (or profile) references, once they are older than
   six hours (younger files may belong to a job that is still running);
3. if the store still exceeds ``STORE_MAX_MB``, drop the oldest unpinned runs one by one (never fewer than
three);
4. remove stale temporary upload files.
"""

from __future__ import annotations

import json
import pathlib
import shutil
import threading
import time
from typing import Any, Dict, Iterable, Set, Tuple

from . import config

_GRACE_SECS = 6 * 3600
_usage_cache: Tuple[float, Dict[str, Any]] = (0.0, {})
_refreshing = False


def _dir_bytes(p: pathlib.Path) -> int:
    """Total size in bytes of all files under ``p`` (0 if missing)."""
    total = 0
    if p.is_file():
        return p.stat().st_size
    for f in p.rglob("*"):
        try:
            if f.is_file():
                total += f.stat().st_size
        except OSError:
            pass
    return total


def _run_refs(run: Dict[str, Any]) -> Set[str]:
    """Return the document ids a run depends on (DPR documents and supporting documents)."""
    ids = {d["id"] for d in run.get("docs", []) if d.get("id")}
    ids |= {s["id"] for s in run.get("support", []) if s.get("id")}
    return ids


def _profile_refs() -> Set[str]:
    """Upload ids referenced by stored profiles (reference DPRs)."""
    out: Set[str] = set()
    for f in (config.STORE / "profiles").glob("*.json"):
        try:
            sid = json.loads(f.read_text(encoding="utf-8")).get("source", {}).get("id")
            if sid:
                out.add(sid)
        except Exception:
            pass
    return out


def _load_runs() -> list:
    """Return ``[(mtime, path, run_dict)]`` for every stored run, newest first."""
    rows = []
    for f in (config.STORE / "runs").glob("*.json"):
        try:
            rows.append((f.stat().st_mtime, f, json.loads(f.read_text(encoding="utf-8"))))
        except Exception:
            continue
    rows.sort(key=lambda r: -r[0])
    return rows


def _old(p: pathlib.Path, grace: float = _GRACE_SECS) -> bool:
    """True when ``p`` was last modified more than ``grace`` seconds ago."""
    try:
        return time.time() - p.stat().st_mtime > grace
    except OSError:
        return False


def _sweep_unreferenced(keep_ids: Iterable[str]) -> int:
    """Delete old upload folders and ingest caches not in ``keep_ids``; return the number removed."""
    keep = set(keep_ids)
    n = 0
    for d in (config.STORE / "uploads").iterdir():
        if d.name == "_tmp" or d.name in keep or not d.is_dir() or not _old(d):
            continue
        shutil.rmtree(d, ignore_errors=True)
        n += 1
    for f in (config.STORE / "ingest").glob("*.json.gz"):
        if f.name.split(".")[0] not in keep and _old(f):
            f.unlink(missing_ok=True)
            n += 1
    return n


#: Sample copies (evaluator and role demonstration copies) kept, most recently active first, besides ``KEEP_RUNS`` real reviews.
SAMPLE_COPIES_KEPT = config.SAMPLE_COPIES_KEPT


def last_active(st: Any, rid: str = "") -> float:
    """When a stored review was last used: the later of its last change and its last recorded read (:mod:`server.lastseen`)."""
    from . import lastseen

    return max(st.st_mtime, lastseen.seen(rid) if rid else 0.0)


def prune_samples(now: float | None = None) -> int:
    """Keep the store from growing with every new visitor: remove surplus sample copies (cheap; called on each new copy).

    A sample copy (the evaluator's own, a per-level view or a role's demonstration copy; ~2.4 MB each) is removed when it
    is archived and idle for an hour, idle longer than ``SAMPLE_TTL_HOURS`` (7 days), beyond ``SAMPLE_COPIES_PER_VISITOR``
    for its visitor, beyond ``SAMPLE_COPIES_KEPT`` on the server, or when the copies together exceed ``SAMPLE_MAX_MB``.
    "Idle" and the order of removal follow **last activity** (the later of the last change and the last read), so a judge who
    comes back to a review keeps it while copies nobody opens go first: a crowd of new visitors pushes out the idle, not the
    active. Real reviews and the pinned showcase are never touched. Reads the cached run metadata, not the run files.

    Returns:
        The number of copies removed.
    """
    from . import access

    now = time.time() if now is None else now
    rows = []
    for f in (config.STORE / "runs").glob("*.json"):
        m = access.meta(f.stem)
        if m and m["sample_copy"] and not m["showcase"]:
            try:
                st = f.stat()
            except OSError:
                continue
            rows.append((last_active(st, f.stem), st.st_size, f, m))
    rows.sort(key=lambda r: -r[0])  # most recently active first
    drop: Set[pathlib.Path] = set()
    per: Dict[str, int] = {}
    for mt, _sz, f, m in rows:
        n = per[m["owner_key"]] = per.get(m["owner_key"], 0) + 1
        if (m["archived"] and now - mt > 3600) or now - mt > config.SAMPLE_TTL_HOURS * 3600 or n > config.SAMPLE_COPIES_PER_VISITOR:
            drop.add(f)
    keep = [r for r in rows if r[2] not in drop]
    for r in keep[config.SAMPLE_COPIES_KEPT:]:
        drop.add(r[2])
    keep = keep[: config.SAMPLE_COPIES_KEPT]
    budget = config.SAMPLE_MAX_MB * 1048576
    total = sum(r[1] for r in keep)
    while keep and total > budget:
        r = keep.pop()
        total -= r[1]
        drop.add(r[2])
    for f in drop:
        f.unlink(missing_ok=True)
    return len(drop)


def _last_active_path(path: pathlib.Path) -> float:
    """:func:`last_active` of a file (0 when it is gone)."""
    try:
        return last_active(path.stat(), path.stem)
    except OSError:
        return 0.0


def prune(keep_runs: int | None = None, max_mb: int | None = None) -> Dict[str, Any]:
    """Apply the retention policy.

    Args:
        keep_runs: Recent unpinned runs to keep (default ``config.KEEP_RUNS``).
        max_mb: Store size budget in MB (default ``config.STORE_MAX_MB``).

    Returns:
        ``{"runs_removed": int, "files_removed": int, "mb": float}``.
    """
    keep_runs = config.KEEP_RUNS if keep_runs is None else keep_runs
    max_mb = config.STORE_MAX_MB if max_mb is None else max_mb
    rows = _load_runs()
    pinned = [r for r in rows if r[2].get("pinned")]
    other = [r for r in rows if not r[2].get("pinned")]
    removed = 0
    # sample copies (one per visitor and level) have their own allowance so a crowd of visitors cannot push real reviews out
    samples = [r for r in other if r[2].get("sample_copy")]
    samples.sort(key=lambda r: -_last_active_path(r[1]))  # most recently read or changed first: the idle go first
    other = [r for r in other if not r[2].get("sample_copy")]
    for _, path, _run in other[keep_runs:] + samples[SAMPLE_COPIES_KEPT:]:
        path.unlink(missing_ok=True)
        removed += 1
    other = other[:keep_runs] + samples[:SAMPLE_COPIES_KEPT]

    def refs(rs: list) -> Set[str]:
        """Run ids referenced by saved reviews."""
        out = _profile_refs()
        for r in rs:
            out |= _run_refs(r[2])
        return out

    files = _sweep_unreferenced(refs(pinned + other))
    while _dir_bytes(config.STORE) > max_mb * 1024 * 1024 and len(other) > 3:
        _, path, _run = other.pop()
        path.unlink(missing_ok=True)
        removed += 1
        files += _sweep_unreferenced(refs(pinned + other))
    try:
        from . import dataset, lastseen

        lastseen.forget(f.stem for f in (config.STORE / "runs").glob("*.json"))
        dataset.trim_caches()  # spreadsheet views are bounded by bytes, least recently used first
    except Exception:
        pass
    tmp = config.STORE / "uploads" / "_tmp"
    if tmp.exists():
        for f in tmp.iterdir():
            if _old(f, 3600):
                f.unlink(missing_ok=True)
    return {
        "runs_removed": removed,
        "files_removed": files,
        "mb": round(_dir_bytes(config.STORE) / 1048576, 1),
    }


def _measure() -> Dict[str, Any]:
    """Walk the store once (slow on a big disk, so never on a request thread after the first call)."""
    from . import access

    runs = list((config.STORE / "runs").glob("*.json"))
    pinned = sum(1 for f in runs if (access.meta(f.stem) or {}).get("showcase"))
    return {
        "runs": len(runs),
        "pinned": pinned,
        "mb": round(_dir_bytes(config.STORE) / 1048576, 1),
        "max_mb": config.STORE_MAX_MB,
    }


def _refresh() -> None:
    """Background refresh of the usage figures; a failure keeps the previous numbers."""
    global _usage_cache, _refreshing
    try:
        _usage_cache = (time.time(), _measure())
    except Exception:
        pass
    finally:
        _refreshing = False


def usage() -> Dict[str, Any]:
    """Return ``{runs, pinned, mb, max_mb}``.

    The first call measures synchronously; afterwards stale figures (older than 30 s) are returned immediately while a
    background thread refreshes them, so polling ``/api/system/status`` can never stall a request behind a disk walk.
    """
    global _refreshing
    if not _usage_cache[1]:
        _refresh()
    elif time.time() - _usage_cache[0] > 30 and not _refreshing:
        _refreshing = True
        threading.Thread(target=_refresh, daemon=True, name="usage-refresh").start()
    return dict(_usage_cache[1])


def watchdog() -> Dict[str, Any]:
    """Report free disk space (and process memory when ``psutil`` is installed).

    Returns:
        ``{disk_free_mb, ok, memory_mb?}``; ``ok`` is False when under 500 MB of disk is left.
    """
    free = shutil.disk_usage(config.STORE).free / 1048576
    out: Dict[str, Any] = {"disk_free_mb": round(free), "ok": free > 500}
    try:
        import psutil  # optional

        out["memory_mb"] = round(psutil.Process().memory_info().rss / 1048576)
    except Exception:
        pass
    return out
