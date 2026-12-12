"""Document ingestion entry point: any supported file -> one JSON page/line/table model.

@module    server.ingest
@layer     ingest
@stability stable

Inputs: a path to a PDF, DOCX, XLSX, PPTX, KML/KMZ, DXF or CSV file. Output: a ``doc`` dict ``{id, name,
kind, npages, meta, pages[...], path}`` that every later stage reads. Results are cached on disk by
content hash (``store/ingest``), so re-opening a document never re-parses it.
"""

from __future__ import annotations

from typing import Any, Callable, Dict, Optional, Union

import hashlib, json, gzip, pathlib
from .. import config
from .pdf import ingest_pdf
from .office import ingest_docx, ingest_xlsx, ingest_pptx


def file_id(path: Union[str, pathlib.Path]) -> str:
    """Content hash that identifies a file everywhere (uploads, caches, evidence).

    Args:
        path: File to hash.

    Returns:
        First 16 hex characters of the SHA-1 of the file content.
    """
    h = hashlib.sha1()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()[:16]


def ingest_file(
    path: Union[str, pathlib.Path],
    name: Optional[str] = None,
    progress: Optional[Callable[[int, int], None]] = None,
    use_cache: bool = True,
) -> Dict[str, Any]:
    """Ingest any supported file into the common page/line/table model (cached by content hash).

    Args:
        path: File to read.
        name: Display name (defaults to the file name).
        progress: Called with (done, total) pages.
        use_cache: Reuse the cached ingest when present.

    Returns:
        Document with keys id, name, kind, npages, meta, pages and path.

    Raises:
        ValueError: For an unsupported extension or a binary DXF.
    """
    path = pathlib.Path(path)
    name = name or path.name
    did = file_id(path)
    cache = config.STORE / "ingest" / f"{did}.json.gz"
    if use_cache and cache.exists():
        with gzip.open(cache, "rt", encoding="utf8") as f:
            doc = json.load(f)
        doc["path"] = str(
            path
        )  # a cached ingest may come from another machine or folder; always point at the file we were given
        return doc
    ext = path.suffix.lower()
    if ext == ".pdf":
        doc = ingest_pdf(path, name, progress)
    elif ext == ".docx":
        doc = ingest_docx(path, name, progress)
    elif ext in (".xlsx", ".xlsm"):
        doc = ingest_xlsx(path, name, progress)
    elif ext == ".pptx":
        doc = ingest_pptx(path, name, progress)
    elif ext in (".kml", ".kmz"):
        from .geo import ingest_kml

        doc = ingest_kml(path, name, progress)
    elif ext == ".dxf":
        from .dxf import ingest_dxf

        doc = ingest_dxf(path, name, progress)
    elif ext == ".csv":
        from .geo import ingest_csv

        doc = ingest_csv(path, name, progress)
    else:
        raise ValueError(
            f"Unsupported file type: {ext} (supported: PDF, DOCX, XLSX, PPTX, KML/KMZ, DXF, CSV)"
        )
    doc["id"] = did
    doc["path"] = str(path)
    with gzip.open(cache, "wt", encoding="utf8") as f:
        json.dump(doc, f, default=float)
    return doc
