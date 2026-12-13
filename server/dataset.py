"""Source documents of the NH-753B showcase review, read from a folder outside the repository.

@module   server.dataset
@layer    ingest
@stability stable

The NHAI documents (PDF, XLSX, PPTX, KMZ) are **not** committed to git. They are read at run time from the folder
named by ``DRISHTI_DATASET_DIR``; when it is unset the first existing default is used:

1. ``~/Downloads/NH753B Sagbara Netrang-20261130T173359Z-1-001`` (the extracted hackathon folder on a laptop),
2. ``~/nh753b`` (the path used on the server, see docs/OPERATIONS.md).

Each showcase document carries ``path_relative`` (relative to the dataset folder, as extracted). When that exact path
is missing - for example the server copy was flattened - the file is found by name anywhere below the folder.

Viewers (all return what the shared source pane shows; COPY_DECK B0.6):

* :func:`render_pdf` - PNG of a PDF page with the quoted text boxed (pdfium, under the process-wide pdfium lock);
* :func:`xlsx_view` - rows around a cell range with value and formula per cell (SRC-11, SRC-12);
* :func:`pptx_view` - the text of one slide, shapes and table rows (REF-04);
* :func:`kmz_view` - alignment placemarks nearest to a chainage (REF-06).

Only document ids registered by an installed showcase review can be opened (no path ever comes from a request).
"""

from __future__ import annotations

import collections
import io
import os
import pathlib
import re
import threading
import zipfile
from typing import Any, Dict, List, Optional, Tuple

_LOCK = threading.RLock()
#: doc_id -> document record (id, label, name, kind, pages, path_relative) registered by showcase installs.
_REGISTRY: Dict[str, Dict[str, Any]] = {}
_FOUND: Dict[str, Optional[pathlib.Path]] = {}
_WB_CACHE: "collections.OrderedDict[Tuple[str, bool], Any]" = collections.OrderedDict()
_WB_MAX = 3
#: Seconds the spreadsheet warm-up waits after start-up (keeps first renders fast).
WARM_DELAY_S = 45.0


def candidates() -> List[pathlib.Path]:
    """Folders searched for the dataset, in order (``DRISHTI_DATASET_DIR`` first)."""
    out = []
    env = os.environ.get("DRISHTI_DATASET_DIR", "").strip()
    if env:
        out.append(pathlib.Path(env).expanduser())
    home = pathlib.Path.home()
    out += [home / "Downloads" / "NH753B Sagbara Netrang-20261130T173359Z-1-001", home / "nh753b"]
    return out


def root() -> Optional[pathlib.Path]:
    """The dataset folder in use, or ``None`` when none of :func:`candidates` exists."""
    for c in candidates():
        if c.is_dir():
            return c
    return None


def status() -> Dict[str, Any]:
    """Dataset status for ``/api/system/status`` and Administration: folder, documents registered and found."""
    r = root()
    docs = list(_REGISTRY.values())
    found = sum(1 for d in docs if path_of(d["id"]))
    return {"dir": str(r) if r else None, "configured": bool(os.environ.get("DRISHTI_DATASET_DIR")), "documents": len(docs), "found": found}


def register(documents: List[Dict[str, Any]]) -> None:
    """Register the documents of an installed showcase review (idempotent)."""
    with _LOCK:
        for d in documents:
            _REGISTRY[d["id"]] = dict(d)
            _FOUND.pop(d["id"], None)


def known(doc_id: str) -> bool:
    """True when ``doc_id`` belongs to a registered showcase document."""
    return doc_id in _REGISTRY


def doc(doc_id: str) -> Optional[Dict[str, Any]]:
    """Registered document record, or ``None``."""
    return _REGISTRY.get(doc_id)


def path_of(doc_id: str) -> Optional[pathlib.Path]:
    """Resolve a registered document to a file on disk (``None`` when the dataset or the file is missing)."""
    with _LOCK:
        if doc_id in _FOUND and (_FOUND[doc_id] is None or _FOUND[doc_id].exists()):
            if _FOUND[doc_id] is not None:
                return _FOUND[doc_id]
        d = _REGISTRY.get(doc_id)
        base = root()
        p: Optional[pathlib.Path] = None
        if d and base:
            rel = base / d.get("path_relative", "")
            if d.get("path_relative") and rel.is_file():
                p = rel
            else:
                name = d.get("name", "")
                for hit in base.rglob("*"):
                    if hit.is_file() and hit.name == name:
                        p = hit
                        break
        _FOUND[doc_id] = p
        return p


def kind_of(name: str) -> str:
    """Document kind from the file extension: ``pdf``, ``xlsx``, ``pptx``, ``kmz`` (else ``other``)."""
    ext = pathlib.Path(name).suffix.lower()
    return {".pdf": "pdf", ".xlsx": "xlsx", ".xlsm": "xlsx", ".pptx": "pptx", ".kmz": "kmz", ".kml": "kmz"}.get(ext, "other")


# --------------------------------------------------------------------------------------------------- PDF


def pdf_page_count(path: pathlib.Path) -> int:
    """Number of pages of a PDF (pdfium, under the pdfium lock)."""
    import pypdfium2 as pdfium

    from .pdfium_lock import PDFIUM_LOCK

    with PDFIUM_LOCK:
        pdf = pdfium.PdfDocument(str(path))
        try:
            return len(pdf)
        finally:
            pdf.close()


def render_pdf(path: pathlib.Path, page: int, width: int = 900, boxes: Optional[List[Dict[str, Any]]] = None) -> bytes:
    """Render a PDF page to PNG and box the quoted text.

    Args:
        path: PDF file.
        page: 1-based page number.
        width: Output width in pixels.
        boxes: ``[{box:[x0,y0,x1,y1], role}]`` in PDF points, display orientation (rotation applied), origin top-left -
            the convention of every ``bbox`` in FINAL_ANALYSIS.json and of the engine's evidence boxes.

    Returns:
        PNG bytes.

    Raises:
        ValueError: when the page does not exist.
    """
    import pypdfium2 as pdfium
    from PIL import ImageDraw

    from .pdfium_lock import PDFIUM_LOCK

    with PDFIUM_LOCK:
        pdf = pdfium.PdfDocument(str(path))
        try:
            if page < 1 or page > len(pdf):
                raise ValueError(f"This document has {len(pdf)} pages; page {page} does not exist.")
            pg = pdf[page - 1]
            w, _h = pg.get_size()  # rotation applied, like the stored boxes
            scale = width / w
            img = pg.render(scale=scale).to_pil().convert("RGB")
        finally:
            pdf.close()
    draw = ImageDraw.Draw(img, "RGBA")
    for b in boxes or []:
        try:
            x0, y0, x1, y1 = [float(v) * scale for v in b["box"]]
        except (KeyError, TypeError, ValueError):
            continue
        pad = 3
        # Quote box: institutional accent outline on a light tint (the one highlight convention of every viewer).
        col = (11, 92, 142) if b.get("role", "quote") in ("quote", "target") else (95, 107, 119)
        draw.rectangle([x0 - pad, y0 - pad, x1 + pad, y1 + pad], fill=col + (38,), outline=col + (255,), width=3)
    buf = io.BytesIO()
    img.save(buf, "PNG", optimize=True)
    return buf.getvalue()


# --------------------------------------------------------------------------------------------------- XLSX

_CELL = re.compile(r"^([A-Z]{1,3})(\d+)$")


def _col_num(letters: str) -> int:
    n = 0
    for ch in letters:
        n = n * 26 + (ord(ch) - 64)
    return n


def _col_letters(n: int) -> str:
    s = ""
    while n:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


def parse_range(rng: str) -> Tuple[int, int, int, int]:
    """``"B5:J5"`` -> ``(min_col, min_row, max_col, max_row)`` (1-based). A single cell gives a 1x1 range.

    Raises:
        ValueError: for anything that is not an A1 cell or range.
    """
    parts = [p.strip().replace("$", "").upper() for p in str(rng).split(":")]
    if not 1 <= len(parts) <= 2:
        raise ValueError("bad range")
    cells = []
    for p in parts:
        m = _CELL.match(p)
        if not m:
            raise ValueError("bad range")
        cells.append((_col_num(m.group(1)), int(m.group(2))))
    (c0, r0), (c1, r1) = cells[0], cells[-1]
    return min(c0, c1), min(r0, r1), max(c0, c1), max(r0, r1)


def _workbook(path: pathlib.Path, data_only: bool):
    """Load (and keep a few) workbooks: one copy with formulas, one with cached values."""
    import openpyxl

    key = (str(path), data_only)
    with _LOCK:
        if key in _WB_CACHE:
            _WB_CACHE.move_to_end(key)
            return _WB_CACHE[key]
    wb = openpyxl.load_workbook(str(path), data_only=data_only)
    with _LOCK:
        _WB_CACHE[key] = wb
        while len(_WB_CACHE) > _WB_MAX:
            _WB_CACHE.popitem(last=False)
    return wb


def _sheet(wb, name: str):
    """Find a sheet by name, tolerating trailing spaces and the "(hidden sheet)" suffix used in the analysis."""
    want = re.sub(r"\s*\(hidden sheet\)\s*$", "", name or "").strip()
    for ws in wb.worksheets:
        if ws.title == name or ws.title.strip() == want:
            return ws
    raise KeyError(f"Sheet {name!r} was not found in this workbook.")


def _cache_file(path: pathlib.Path, sheet: str, rng: str, context: int, max_cols: int) -> pathlib.Path:
    """Where the rendered cell view of one cited range is kept (keyed by file, size, modified time and range)."""
    import hashlib

    from . import config

    st = path.stat()
    key = f"{path}|{st.st_size}|{st.st_mtime_ns}|{sheet}|{rng}|{context}|{max_cols}"
    return config.STORE / "cache" / "xlsx" / (hashlib.sha1(key.encode("utf-8")).hexdigest() + ".json")


def _read_window(path: pathlib.Path, sheet: str, row_a: int, row_b: int, col_a: int, col_b: int):
    """Values and formulas of a window, read from the file's stream (no whole-workbook load, which takes up to a minute)."""
    import openpyxl

    out = {}
    hidden = False
    title = sheet
    for data_only in (True, False):
        wb = openpyxl.load_workbook(str(path), read_only=True, data_only=data_only)
        try:
            ws = _sheet(wb, sheet)
            title = ws.title
            hidden = ws.sheet_state != "visible"
            for r, row in enumerate(ws.iter_rows(min_row=row_a, max_row=row_b, min_col=col_a, max_col=col_b), start=row_a):
                for c, cell in enumerate(row, start=col_a):
                    out[(r, c, data_only)] = getattr(cell, "value", None)
        finally:
            wb.close()
    return out, title, hidden


def xlsx_view(path: pathlib.Path, sheet: str, rng: str, context: int = 3, max_cols: int = 40) -> Dict[str, Any]:
    """Rows around a cell range with value and formula per cell (the cell viewer of the source pane).

    The whole cited range is always returned (it is never clipped to the window); the window grows by one column on
    each side and ``context`` rows above and below. A view is read from the file's stream and kept on disk, so a
    repeat is a file read (:func:`warm_xlsx` prepares the cited ranges ahead of time).

    Args:
        path: Workbook.
        sheet: Sheet name as cited.
        rng: A1 range as cited (``B5:J5``).
        context: Rows shown above and below the range.
        max_cols: Widest column window returned (never narrower than the cited range).

    Returns:
        ``{sheet, range, hidden, columns:[letters], rows:[{r, cells:[{ref, value, formula, in_range}]}]}``.
    """
    import json

    c0, r0, c1, r1 = parse_range(rng)
    cache = _cache_file(path, sheet, rng, context, max_cols)
    try:
        return json.loads(cache.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    col_a = max(1, c0 - 1)
    col_b = max(min(c1 + 1, col_a + max(max_cols, c1 - c0 + 3) - 1), c1)
    row_a, row_b = max(1, r0 - context), r1 + context
    cells_by, title, hidden = _read_window(path, sheet, row_a, row_b, col_a, col_b)
    rows = []
    for r in range(row_a, row_b + 1):
        cells = []
        for c in range(col_a, col_b + 1):
            vv = cells_by.get((r, c, True))
            fv = cells_by.get((r, c, False))
            formula = fv if isinstance(fv, str) and fv.startswith("=") else None
            cells.append(
                {
                    "ref": f"{_col_letters(c)}{r}",
                    "value": vv if not isinstance(vv, (bytes, bytearray)) else None,
                    "formula": formula,
                    "in_range": c0 <= c <= c1 and r0 <= r <= r1,
                }
            )
        rows.append({"r": r, "cells": cells})
    out = {
        "kind": "xlsx",
        "sheet": title,
        "range": rng,
        "hidden": hidden,
        "columns": [_col_letters(c) for c in range(col_a, col_b + 1)],
        "rows": rows,
    }
    try:
        cache.parent.mkdir(parents=True, exist_ok=True)
        tmp = cache.with_suffix(".tmp")
        tmp.write_text(json.dumps(out, default=str), encoding="utf-8")
        os.replace(tmp, cache)
    except (OSError, TypeError, ValueError):
        pass
    return out


def warm_xlsx(refs: List[Tuple[str, str, str]]) -> int:
    """Prepare the cell views of cited ranges ``(doc_id, sheet, range)`` so the first reader does not wait.

    Returns the number prepared; a range that cannot be read is skipped (it is read on demand instead).
    """
    import logging

    import time

    done = 0
    time.sleep(WARM_DELAY_S)  # let the first visitors be served before the warm-up competes for the interpreter
    for doc_id, sheet, rng in refs:
        time.sleep(0.05)
        path = path_of(doc_id)
        if path is None:
            continue
        try:
            xlsx_view(path, sheet, rng)
            done += 1
        except Exception as e:  # one bad cited range must not stop the rest
            logging.getLogger(__name__).info("xlsx warm-up skipped %s %s!%s: %s", doc_id, sheet, rng, e)
    return done


# --------------------------------------------------------------------------------------------------- PPTX


def pptx_view(path: pathlib.Path, slide: int) -> Dict[str, Any]:
    """Text of one slide: one block per shape, tables as rows (grouped shapes included).

    Returns:
        ``{kind:"pptx", slide, slides, blocks:[{shape, text}|{shape, rows:[[cell]]}]}``.

    Raises:
        ValueError: when the slide does not exist.
    """
    from pptx import Presentation

    prs = Presentation(str(path))
    n = len(prs.slides)
    if slide < 1 or slide > n:
        raise ValueError(f"This presentation has {n} slides; slide {slide} does not exist.")
    blocks: List[Dict[str, Any]] = []

    def walk(shapes):
        """Visit every nested dict and list."""
        for sh in shapes:
            if getattr(sh, "shape_type", None) == 6 and hasattr(sh, "shapes"):  # group
                walk(sh.shapes)
            elif getattr(sh, "has_table", False) and sh.has_table:
                rows = [[c.text for c in row.cells] for row in sh.table.rows]
                blocks.append({"shape": sh.name, "rows": rows})
            elif getattr(sh, "has_text_frame", False) and sh.has_text_frame and sh.text_frame.text.strip():
                blocks.append({"shape": sh.name, "text": sh.text_frame.text})

    walk(prs.slides[slide - 1].shapes)
    return {"kind": "pptx", "slide": slide, "slides": n, "blocks": blocks}


# --------------------------------------------------------------------------------------------------- KMZ

_KML_CACHE: Dict[str, List[Dict[str, Any]]] = {}


def chainage_m(text: str) -> Optional[int]:
    """``"117+300"``, ``"Km 117+300"``, ``"117.3"`` or ``"117300"`` -> metres (ERR-21 formats); ``None`` otherwise."""
    s = str(text or "").lower().replace("km", "").strip()
    m = re.fullmatch(r"(\d{1,4})\s*\+\s*(\d{1,3}(?:\.\d+)?)", s)
    if m:
        return int(m.group(1)) * 1000 + int(round(float(m.group(2))))
    m = re.fullmatch(r"(\d{1,4})\.(\d{1,3})", s)
    if m:
        return int(round(float(s) * 1000))
    m = re.fullmatch(r"\d{4,7}", s)
    return int(s) if m else None


def _placemarks(path: pathlib.Path) -> List[Dict[str, Any]]:
    """Point placemarks of a KMZ/KML with name, chainage (if the name is one) and lon/lat."""
    key = str(path)
    if key in _KML_CACHE:
        return _KML_CACHE[key]
    if path.suffix.lower() == ".kmz":
        with zipfile.ZipFile(path) as z:
            kml_name = next(n for n in z.namelist() if n.lower().endswith(".kml"))
            text = z.read(kml_name).decode("utf-8", "replace")
    else:
        text = path.read_text(encoding="utf-8", errors="replace")
    out = []
    for pm in re.findall(r"<Placemark.*?</Placemark>", text, re.S):
        if "<Point" not in pm:
            continue
        nm = re.search(r"<name>(.*?)</name>", pm, re.S)
        co = re.search(r"<coordinates>\s*([-\d.]+),([-\d.]+)", pm, re.S)
        if not co:
            continue
        name = (nm.group(1).strip() if nm else "")
        out.append({"name": name, "chainage_m": chainage_m(name), "lon": float(co.group(1)), "lat": float(co.group(2))})
    _KML_CACHE[key] = out
    return out


def kmz_view(path: pathlib.Path, chainage: Optional[str] = None, name: Optional[str] = None, k: int = 3) -> Dict[str, Any]:
    """Placemarks nearest to a chainage (or matching a name) in the alignment file.

    Returns:
        ``{kind:"kmz", target_m, placemarks:[{name, chainage_m, lon, lat, distance_m}], total}``.
    """
    pms = _placemarks(path)
    target = chainage_m(chainage) if chainage else None
    if name:
        hits = [dict(p, distance_m=0) for p in pms if p["name"] == name]
    elif target is not None:
        located = [p for p in pms if p["chainage_m"] is not None]
        located.sort(key=lambda p: abs(p["chainage_m"] - target))
        hits = [dict(p, distance_m=abs(p["chainage_m"] - target)) for p in located[:k]]
    else:
        hits = [dict(p, distance_m=None) for p in pms[:k]]
    return {"kind": "kmz", "target_m": target, "placemarks": hits, "total": len(pms)}
