"""Prepare everything the sample review's source panes need, ahead of the first visitor.

@module   server.prepare
@layer    ingest
@stability stable

Opening a source must never wait for pdfium or a spreadsheet parser. This module renders the pages and reads the cell
ranges that the NH-753B review cites, once, into the store's cache folders:

* ``store/cache/pages`` - every cited PDF page as WebP at the widths the interface asks for (:data:`WIDTHS`), keyed
  like the page route (:class:`server.pagecache.DiskPages`), so ``GET .../pages/<doc>/<n>`` is a file read;
* ``store/cache/xlsx`` - the cell view of every cited spreadsheet range (:func:`server.dataset.xlsx_view`), so
  ``POST /api/page/view`` is a small JSON file read and no workbook is opened by a request.

Nothing is committed to git: the source documents are not redistributed, and the prepared files are derived from them
on the machine that holds them. Run it once after the documents are copied (``deploy/oracle-setup.sh`` does), or let the
server start it in a separate low-priority process (:func:`start_at_boot`, from the gunicorn start-up hook; the web worker itself never loads a
workbook or renders ahead). It is safe to repeat: files that exist are skipped, so a second run takes about a second.

    python -m server.prepare                  # pages and sheets, progress on stdout
    python -m server.prepare --pages          # pages only (--sheets: sheets only; --first N: the first N observations only)
    python -m server.prepare --background     # what the server runs: waits, lowers its priority, exits when done
"""

from __future__ import annotations

import argparse
import logging
import os
import pathlib
import re
import subprocess
import sys
import time
from typing import Any, Dict, List, Optional, Tuple

log = logging.getLogger("drishti.prepare")

#: Page widths rendered ahead: the source pane and the document viewer (1200) and the phone layout (900).
WIDTHS = (900, 1200)
#: Seconds the background process waits before it starts, so the first visitors are served first.
START_DELAY_S = 20.0


def cited_pages(src: Optional[Dict[str, Any]] = None) -> List[Tuple[str, int]]:
    """Every distinct ``(doc_id, page)`` of a PDF source the showcase review cites."""
    from . import showcase

    src = src if src is not None else showcase.source()
    seen: Dict[Tuple[str, int], None] = {}

    def walk(o: Any) -> None:
        """Visit every nested dict and list."""
        if isinstance(o, dict):
            if o.get("kind") == "pdf" and o.get("doc_id") and isinstance(o.get("page"), int):
                seen[(str(o["doc_id"]), int(o["page"]))] = None
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)

    walk(src or {})
    return list(seen)


def pages_of_first(n: int) -> List[Tuple[str, int]]:
    """The cited pages of the ``n`` first observations in id order (a quick preparation for measurements and tests)."""
    from . import showcase

    src = showcase.source() or {}
    obs = sorted(src.get("observations") or [], key=lambda o: [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", str(o.get("id")))])[:n]
    return cited_pages({"observations": obs})


def prepare_pages(pages: Optional[List[Tuple[str, int]]] = None, widths: Tuple[int, ...] = WIDTHS) -> Dict[str, int]:
    """Render the cited pages that are not yet on disk. Returns ``{rendered, present, skipped}`` counts."""
    from . import dataset, pagecache, showcase

    src = showcase.source()
    if src:
        dataset.register(src["documents"])
    out = {"rendered": 0, "present": 0, "skipped": 0}
    for doc_id, page in pages if pages is not None else cited_pages(src):
        path = dataset.path_of(doc_id) if dataset.known(doc_id) else None
        if path is None or dataset.doc(doc_id).get("kind") != "pdf":
            out["skipped"] += 1
            continue
        version = (doc_id, path.stat().st_mtime)
        for w in widths:
            if pagecache.DISK.get(version, page, w) is not None:
                out["present"] += 1
                continue
            try:
                pagecache.DISK.put(version, page, w, dataset.render_webp(path, page, w))
                out["rendered"] += 1
            except Exception as e:  # one unreadable page must not stop the rest; it is rendered on request instead
                log.warning("page %s p.%s w=%s skipped: %s", doc_id, page, w, e)
                out["skipped"] += 1
    return out


def prepare_sheets(refs: Optional[List[Tuple[str, str, str]]] = None) -> Dict[str, int]:
    """Read the cited spreadsheet ranges into the view cache. Returns ``{prepared, skipped}`` counts."""
    from . import dataset, showcase

    src = showcase.source()
    if src:
        dataset.register(src["documents"])
    done = skipped = 0
    for doc_id, sheet, rng in refs if refs is not None else showcase.cited_ranges(src):
        path = dataset.path_of(doc_id)
        if path is None:
            skipped += 1
            continue
        try:
            dataset.xlsx_view(path, sheet, rng)
            done += 1
        except Exception as e:  # a bad cited range is read on demand instead
            log.warning("sheet %s %s!%s skipped: %s", doc_id, sheet, rng, e)
            skipped += 1
    return {"prepared": done, "skipped": skipped}


def _lock_path() -> pathlib.Path:
    """Marker file that keeps two preparation processes from running together."""
    from . import config

    return config.STORE / "cache" / ".prepare.lock"


def _alive(pid: int) -> bool:
    """True when a process with this id exists."""
    try:
        if os.name == "nt":
            out = subprocess.run(["tasklist", "/FI", f"PID eq {pid}", "/NH"], capture_output=True, text=True, timeout=10).stdout
            return str(pid) in out
        os.kill(pid, 0)
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def acquire_lock() -> bool:
    """Take the preparation lock; False when another live process holds it."""
    p = _lock_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        other = int(p.read_text().strip() or 0)
    except (OSError, ValueError):
        other = 0
    if other and other != os.getpid() and _alive(other):
        return False
    p.write_text(str(os.getpid()))
    return True


def release_lock() -> None:
    """Remove the lock file if this process holds it."""
    p = _lock_path()
    try:
        if p.read_text().strip() == str(os.getpid()):
            p.unlink()
    except OSError:
        pass


def spawn_background() -> Optional[subprocess.Popen]:
    """Start ``python -m server.prepare --background`` as a separate process (None when disabled or the documents are absent).

    Disabled by ``DRISHTI_PREPARE=0``. The process lowers its own priority and exits when everything is prepared.
    """
    from . import dataset

    if os.environ.get("DRISHTI_PREPARE", "1") == "0" or dataset.root() is None:
        return None
    root = pathlib.Path(__file__).resolve().parent.parent
    flags = 0x00000008 | 0x00000200 if os.name == "nt" else 0  # DETACHED_PROCESS | CREATE_NEW_PROCESS_GROUP
    return subprocess.Popen([sys.executable, "-m", "server.prepare", "--background"], cwd=str(root), stdin=subprocess.DEVNULL,
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags, close_fds=True)


def start_at_boot() -> Optional[subprocess.Popen]:
    """Start the background preparation from an explicit start-up hook (never from ``import server.app``).

    Called by ``deploy/gunicorn.conf.py`` (``when_ready``, once in the gunicorn master, so not on a ``kill -HUP`` reload and not per
    worker) and by ``python -m server.app``. Importing the application, as tests, scripts and ``python -c "import server.app"`` do,
    starts nothing. ``DRISHTI_PREPARE=0`` turns it off; ``server.prepare`` itself holds a lock, so a second start exits at once.

    Returns:
        The process, or None when disabled, under pytest, or when there is no dataset folder.
    """
    if "pytest" in sys.modules:
        return None
    try:
        return spawn_background()
    except Exception as e:  # preparation is an optimisation: the server must start without it
        log.warning("background preparation not started: %s", e)
        return None


def _lower_priority() -> None:
    """Make this process yield to the web worker."""
    try:
        if os.name == "nt":
            import psutil  # optional

            psutil.Process().nice(psutil.BELOW_NORMAL_PRIORITY_CLASS)
        else:
            os.nice(10)
    except Exception:  # priority is a courtesy, not a requirement
        pass


def main(argv: Optional[List[str]] = None) -> int:
    """Command line entry; returns the exit status."""
    ap = argparse.ArgumentParser(description="Prepare the cited page images and spreadsheet views of the sample review.")
    ap.add_argument("--pages", action="store_true", help="only the page images")
    ap.add_argument("--sheets", action="store_true", help="only the spreadsheet views")
    ap.add_argument("--first", type=int, default=0, metavar="N", help="only the pages cited by the first N observations (measurements)")
    ap.add_argument("--background", action="store_true", help="wait, lower priority, run quietly (started by the server)")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    if a.background:
        time.sleep(START_DELAY_S)
        _lower_priority()
    if not acquire_lock():
        log.info("another preparation is running")
        return 0
    try:
        from . import dataset

        if dataset.root() is None:
            log.info("no dataset folder: nothing to prepare (set DRISHTI_DATASET_DIR)")
            return 0
        t0 = time.time()
        both = not (a.pages or a.sheets)
        if a.pages or both:
            log.info("pages: %s (%.0fs)", prepare_pages(pages_of_first(a.first) if a.first else None), time.time() - t0)
        if a.sheets or both:
            log.info("sheets: %s (%.0fs)", prepare_sheets(), time.time() - t0)
        return 0
    finally:
        release_lock()


if __name__ == "__main__":
    sys.exit(main())
