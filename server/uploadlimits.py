"""Upload limits: size, file type by content, archive expansion, page count and a daily quota per visitor.

@module   server.uploadlimits
@layer    domain
@stability stable

Every upload goes through :func:`check_file` (one file) and :func:`charge` (the whole request). Nothing here trusts the
file name or the declared size:

* **Size** - one file may not exceed ``MAX_FILE_MB`` and a request may not exceed ``MAX_UPLOAD_MB`` (the web framework
  refuses a larger body before any of this runs; :mod:`server.auth` words that refusal).
* **Type** - decided by content. A PDF must start ``%PDF``; Word, Excel, PowerPoint and KMZ files must be real zip
  archives that hold the part that format requires; KML, DXF and CSV must be text.
* **Archives** - Office files and KMZ are zip archives. The unpacked size is read from the archive's own directory
  and refused when the total exceeds ``ZIP_MAX_UNPACKED_MB``, when it exceeds ``ZIP_MAX_RATIO`` times the packed size,
  or when the archive holds more than ``ZIP_MAX_MEMBERS`` parts. (The readers used afterwards stop at the declared
  size of each part, so a directory that understates a part cannot expand further.)
* **Pages** - a PDF may hold at most ``MAX_PDF_PAGES`` pages; a password-protected or damaged PDF is refused with a
  plain message (COPY_DECK ERR-12).
* **Quota** - one visitor (else one client address) may upload ``UPLOAD_MB_PER_TOKEN_DAY`` megabytes a day, counted
  in ``store/upload_quota.json``; the address gets four times that.

Messages follow COPY_DECK ERR-10, ERR-11, ERR-12 and ERR-20..ERR-24; they are safe to show verbatim.
"""

from __future__ import annotations

import json
import os
import pathlib
import threading
import zipfile
from typing import IO, Any, Dict, Optional, Sequence

from . import config

MB = 1024 * 1024
#: Part a zip archive of each format must hold, else it is not that format.
_ZIP_PART = {".docx": "word/document.xml", ".xlsx": "xl/workbook.xml", ".xlsm": "xl/workbook.xml", ".pptx": "ppt/presentation.xml"}
_TEXT = (".kml", ".dxf", ".csv")
_LOCK = threading.Lock()
_USED: Optional[Dict[str, Any]] = None


class UploadRefused(ValueError):
    """A file or request refused by a limit; the message is the wording of the contract and is shown verbatim.

    ``status`` is 413 when a size or quota limit refused it, else 400.
    """

    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


def human(n: float) -> str:
    """``12.4 MB`` / ``850 KB`` for a byte count."""
    return f"{n / MB:.1f} MB" if n >= MB else f"{max(1, round(n / 1024))} KB"


def size_of(stream: IO[bytes]) -> int:
    """Byte length of a seekable stream (position restored to the start)."""
    stream.seek(0, os.SEEK_END)
    n = stream.tell()
    stream.seek(0)
    return n


def _zip_check(name: str, ext: str, stream: IO[bytes], packed: int) -> None:
    """Refuse a zip that is not the format, expands too far, or holds too many parts."""
    try:
        z = zipfile.ZipFile(stream)
        infos = z.infolist()
    except (zipfile.BadZipFile, OSError, ValueError):
        raise UploadRefused(f"{name} does not look like a real {ext.lstrip('.').upper()} file (it may be damaged or renamed). Save it again from the program that made it and upload it again.")
    finally:
        stream.seek(0)
    names = {i.filename for i in infos}
    need = _ZIP_PART.get(ext)
    if (need and need not in names) or (ext == ".kmz" and not any(n.lower().endswith(".kml") for n in names)):
        raise UploadRefused(f"{name} is not a {ext.lstrip('.').upper()} file: the content does not match the file type. Save it again from the program that made it and upload it again.")
    unpacked = sum(i.file_size for i in infos)
    if len(infos) > config.ZIP_MAX_MEMBERS or unpacked > config.ZIP_MAX_UNPACKED_MB * MB or unpacked > config.ZIP_MAX_RATIO * max(packed, 1):
        raise UploadRefused(
            f"{name} expands to {human(unpacked)} from {human(packed)} and {len(infos)} parts. The limits are {config.ZIP_MAX_UNPACKED_MB} MB unpacked, "
            f"{config.ZIP_MAX_RATIO} times the file size and {config.ZIP_MAX_MEMBERS} parts. Upload a smaller copy.", 413)


def _pdf_check(name: str, stream: IO[bytes]) -> None:
    """Refuse a PDF that needs a password, cannot be opened, or has more than ``MAX_PDF_PAGES`` pages."""
    import pypdfium2 as pdfium

    from .pdfium_lock import PDFIUM_LOCK

    try:
        with PDFIUM_LOCK:
            try:
                doc = pdfium.PdfDocument(stream)
            except (AttributeError, TypeError, ValueError, OSError) as e:
                if "password" in str(e).lower():
                    raise
                # Python 3.10's SpooledTemporaryFile (an upload held in memory) has no seekable()/readable(): give pdfium the bytes instead
                stream.seek(0)
                doc = pdfium.PdfDocument(stream.read())
            try:
                pages = len(doc)
            finally:
                doc.close()
    except Exception as e:  # pdfium raises its own error type with the cause in the text
        if "password" in str(e).lower():
            raise UploadRefused(f"{name} is protected by a password, so it cannot be read. Ask the consultant for an unprotected copy.")
        raise UploadRefused(f"{name} could not be opened as a PDF (it may be damaged). Save it again and upload it again.")
    finally:
        stream.seek(0)
    if pages > config.MAX_PDF_PAGES:
        raise UploadRefused(f"{name} has {pages} pages; the limit is {config.MAX_PDF_PAGES} pages for one file. Split the volume or ask the Administrator to raise the limit.", 413)


def check_file(name: str, ext: str, stream: IO[bytes], allowed: Sequence[str], label: str = "") -> int:
    """Validate one uploaded file by size and content; return its size in bytes.

    Args:
        name: File name as sent.
        ext: Lower-case extension with the dot.
        stream: Seekable file stream (restored to the start).
        allowed: Extensions this slot accepts.
        label: Name of the document slot ("the DPR main report"), used in the wrong-type message.

    Raises:
        UploadRefused: with the contract wording when a limit or check fails.
    """
    if not name:
        raise UploadRefused("A file arrived without a name. Choose the file again.")
    if ext not in allowed:
        kinds = ", ".join(e.lstrip(".").upper() for e in allowed)
        raise UploadRefused(f"{name} cannot be used as {label or 'this document'}. Upload it as {kinds}.")
    size = size_of(stream)
    if not size:
        raise UploadRefused(f"{name} is empty. Check the file and upload it again.")
    if size > config.MAX_FILE_MB * MB:
        raise UploadRefused(f"{name} is {human(size)}; the limit is {config.MAX_FILE_MB} MB. Split the volume or ask the Administrator to raise the limit.", 413)
    head = stream.read(8)
    stream.seek(0)
    if ext == ".pdf":
        if not head.startswith(b"%PDF"):
            raise UploadRefused(f"{name} is not a PDF: the content does not match the file type. Save it again as a PDF and upload it again.")
        _pdf_check(name, stream)
    elif ext in _ZIP_PART or ext == ".kmz":
        if not head.startswith(b"PK"):
            raise UploadRefused(f"{name} is not a {ext.lstrip('.').upper()} file: the content does not match the file type. Save it again from the program that made it and upload it again.")
        _zip_check(name, ext, stream, size)
    elif ext in _TEXT:
        sample = stream.read(8192)
        stream.seek(0)
        if b"\x00" in sample or head.startswith((b"%PDF", b"PK")):
            raise UploadRefused(f"{name} is not a {ext.lstrip('.').upper()} text file: the content does not match the file type.")
    return size


# ------------------------------------------------------------------------------------------------------ quota


def _path() -> pathlib.Path:
    return config.STORE / "upload_quota.json"


def _today() -> str:
    from .llm import budget

    return budget._now_local().strftime("%Y-%m-%d")


def _load() -> Dict[str, Any]:
    """Counters of today (rolled over at midnight); the caller holds the lock."""
    global _USED
    if _USED is None or _USED.get("day") != _today() or _USED.get("path") != str(_path()):
        try:
            d = json.loads(_path().read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        if d.get("day") != _today():
            d = {"day": _today(), "keys": {}, "ips": {}}
        d["path"] = str(_path())
        _USED = d
    return _USED


def reset() -> None:
    """Forget the counters (tests)."""
    global _USED
    with _LOCK:
        _USED = None
        try:
            _path().unlink()
        except OSError:
            pass


def charge(key: Optional[str], ip: Optional[str], sizes: Sequence[int]) -> None:
    """Count the files of one request against the daily quota of ``key`` and ``ip``.

    Raises:
        UploadRefused: when the request is over the size of one request or would take the visitor over the day's quota
            (nothing is counted then).
    """
    total = sum(sizes)
    if total > config.MAX_UPLOAD_MB * MB:
        raise UploadRefused(f"These files total {human(total)}; the limit for one upload is {config.MAX_UPLOAD_MB} MB. Upload fewer files at once or ask the Administrator to raise the limit.", 413)
    cap = config.UPLOAD_MB_PER_TOKEN_DAY * MB
    with _LOCK:
        d = _load()
        k, i = (key or "anonymous"), (ip or "?")
        if d["keys"].get(k, 0) + total > cap or d["ips"].get(i, 0) + total > cap * 4:
            left = max(0, cap - d["keys"].get(k, 0))
            raise UploadRefused(f"The daily upload allowance is used: {human(left)} left of {config.UPLOAD_MB_PER_TOKEN_DAY} MB today. Try again tomorrow or ask the Administrator to raise the limit.", 413)
        d["keys"][k] = d["keys"].get(k, 0) + total
        d["ips"][i] = d["ips"].get(i, 0) + total
        try:
            tmp = f"{_path()}.{os.getpid()}.{threading.get_ident()}.tmp"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump({k2: v for k2, v in d.items() if k2 != "path"}, fh)
            os.replace(tmp, _path())
        except OSError:
            pass
