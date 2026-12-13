"""Rendered page images: a bounded on-disk LRU of WebP pages and an in-memory LRU of boxed PNGs, addressed by ETag.

@module   server.pagecache
@layer    api
@stability stable

Rendering a PDF page takes 100-600 ms under the process-wide pdfium lock, and an officer steps through the same pages
again and again (J/K through observations, the source pane, the document viewer). The cache keeps the PNG bytes of
recent renders so a repeat request costs no pdfium time, and the key doubles as the HTTP ETag so a browser that
already holds the image gets ``304 Not Modified`` without a body.

The key covers everything that changes the pixels: the document identity and its file modification time, the page,
the width, the boxes drawn and the format. Memory is bounded by both an item count and a byte budget (oldest evicted
first).

Plain pages (no boxes drawn, which is what every screen asks for: the quote box is a CSS overlay) are stored as WebP
files under ``store/cache/pages`` (:class:`DiskPages`, bounded by :data:`DISK_MAX_BYTES`, least recently used removed
first). ``python -m server.prepare`` renders every cited page there ahead of time, so a request never reaches pdfium for
the pages the review cites. Boxed renders and the PNG fallback for clients without WebP stay in memory.

    etag, png = CACHE.get_or_render(("d_dpr", mtime), 27, 900, boxes, lambda: render(...))
    path = DISK.get(("d_dpr", mtime), 27, 900)            # a Path, or None when not prepared yet
"""

from __future__ import annotations

import collections
import hashlib
import json
import os
import pathlib
import threading
from typing import Any, Callable, Dict, Hashable, List, Optional, Tuple

#: Default bounds: about 250 pages at 900 px (typical PNG 150-400 KB) within 64 MB.
MAX_ITEMS = 256
MAX_BYTES = 64 * 1024 * 1024


def page_key(doc: Hashable, page: int, width: int, boxes: Optional[List[Dict[str, Any]]], fmt: str = "png") -> str:
    """Return the cache key and ETag for one rendered page.

    Args:
        doc: Anything identifying the document version, e.g. ``(doc_id, file_mtime)``.
        page: 1-based page number.
        width: Output width in pixels.
        boxes: Boxes drawn on the page (``[{box, role}]``); order matters because numbering follows it.
        fmt: Image format (``png`` or ``webp``); a different format is a different representation, so a different ETag.

    Returns:
        A 40-character hex digest.
    """
    raw = json.dumps([repr(doc), int(page), int(width), boxes or []] + ([fmt] if fmt != "png" else []), sort_keys=True, default=str)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()


class PageCache:
    """Thread-safe LRU of PNG bytes bounded by item count and total bytes."""

    def __init__(self, max_items: int = MAX_ITEMS, max_bytes: int = MAX_BYTES) -> None:
        """Create an empty cache.

        Args:
            max_items: Most images kept.
            max_bytes: Most bytes kept (sum of PNG sizes).
        """
        self.max_items = max_items
        self.max_bytes = max_bytes
        self._items: "collections.OrderedDict[str, bytes]" = collections.OrderedDict()
        self._bytes = 0
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: str) -> Optional[bytes]:
        """Return the cached PNG for ``key`` (marking it recently used) or None."""
        with self._lock:
            png = self._items.get(key)
            if png is None:
                self.misses += 1
                return None
            self._items.move_to_end(key)
            self.hits += 1
            return png

    def has(self, key: str) -> bool:
        """True when ``key`` is cached (does not count as a hit or change the order)."""
        with self._lock:
            return key in self._items

    def put(self, key: str, png: bytes) -> None:
        """Store ``png`` under ``key`` and evict the least recently used entries beyond the bounds.

        An image larger than the whole byte budget is not stored.
        """
        if len(png) > self.max_bytes:
            return
        with self._lock:
            old = self._items.pop(key, None)
            if old is not None:
                self._bytes -= len(old)
            self._items[key] = png
            self._bytes += len(png)
            while self._items and (len(self._items) > self.max_items or self._bytes > self.max_bytes):
                _k, v = self._items.popitem(last=False)
                self._bytes -= len(v)

    def get_or_render(
        self, doc: Hashable, page: int, width: int, boxes: Optional[List[Dict[str, Any]]], render: Callable[[], bytes]
    ) -> Tuple[str, bytes]:
        """Return ``(etag, png)``, calling ``render()`` only when the page is not cached.

        Args:
            doc: Document version identity (see :func:`page_key`).
            page: 1-based page.
            width: Width in pixels.
            boxes: Boxes drawn.
            render: Zero-argument function producing the PNG bytes; it may raise ``ValueError`` for a bad page.

        Returns:
            The ETag (cache key) and the PNG bytes.
        """
        key = page_key(doc, page, width, boxes)
        png = self.get(key)
        if png is None:
            png = render()
            self.put(key, png)
        return key, png

    def stats(self) -> Dict[str, int]:
        """Counters for diagnostics: ``{items, bytes, hits, misses}``."""
        with self._lock:
            return {"items": len(self._items), "bytes": self._bytes, "hits": self.hits, "misses": self.misses}

    def clear(self) -> None:
        """Drop every cached image (tests and dataset changes)."""
        with self._lock:
            self._items.clear()
            self._bytes = 0
            self.hits = self.misses = 0


#: Most bytes of prepared pages kept on disk (the 249 cited pages at two widths are about 40 MB).
DISK_MAX_BYTES = int(os.environ.get("PAGE_CACHE_MB", "400")) * 1024 * 1024
#: A file read is recorded as use (for least-recently-used removal) at most this often (seconds).
_TOUCH_EVERY = 600


class DiskPages:
    """WebP page images on disk, one file per page version and width, bounded in bytes (least recently used removed first)."""

    def __init__(self, directory: Optional[pathlib.Path] = None, max_bytes: int = DISK_MAX_BYTES) -> None:
        """Create the cache over ``directory`` (default ``store/cache/pages``, made on first use)."""
        self._dir = directory
        self.max_bytes = max_bytes
        self._lock = threading.Lock()
        self._bytes: Optional[int] = None
        self._flight: Dict[Tuple[str, int, int], threading.Lock] = {}
        self.hits = 0
        self.misses = 0

    @property
    def directory(self) -> pathlib.Path:
        """The cache folder (created when missing)."""
        if self._dir is None:
            from . import config

            self._dir = config.STORE / "cache" / "pages"
        self._dir.mkdir(parents=True, exist_ok=True)
        return self._dir

    def _path(self, doc: Hashable, page: int, width: int) -> pathlib.Path:
        """File of one prepared page."""
        return self.directory / (page_key(doc, page, width, None, "webp") + ".webp")

    def get(self, doc: Hashable, page: int, width: int) -> Optional[pathlib.Path]:
        """The prepared file of a plain page, or None. A hit is recorded as use at most every few minutes."""
        p = self._path(doc, page, width)
        try:
            st = p.stat()
        except OSError:
            self.misses += 1
            return None
        self.hits += 1
        if st.st_mtime < __import__("time").time() - _TOUCH_EVERY:
            try:
                os.utime(p, None)
            except OSError:
                pass
        return p

    def put(self, doc: Hashable, page: int, width: int, data: bytes) -> pathlib.Path:
        """Store the WebP bytes of a plain page (atomically) and remove the oldest files beyond the byte bound."""
        p = self._path(doc, page, width)
        tmp = p.with_name(p.name + f".{os.getpid()}.{threading.get_ident()}.tmp")
        tmp.write_bytes(data)
        os.replace(tmp, p)
        with self._lock:
            if self._bytes is not None:
                self._bytes += len(data)
            if self._bytes is None or self._bytes > self.max_bytes:
                self._prune()
        return p

    def get_or_render(self, doc: Hashable, page: int, width: int, render: Callable[[], bytes]) -> Tuple[bytes, bool]:
        """Return ``(webp_bytes, was_prepared)``; a missing page is rendered once even when several requests ask at once."""
        p = self.get(doc, page, width)
        if p is not None:
            try:
                return p.read_bytes(), True
            except OSError:
                pass
        key = (repr(doc), page, width)
        with self._lock:
            lock = self._flight.setdefault(key, threading.Lock())
        with lock:
            p = self.get(doc, page, width)
            if p is not None:
                try:
                    return p.read_bytes(), True
                except OSError:
                    pass
            data = render()
            self.put(doc, page, width, data)
        with self._lock:
            self._flight.pop(key, None)
        return data, False

    def _prune(self) -> None:
        """Re-measure the folder and delete least recently used files until it fits (lock held)."""
        files = []
        for f in self.directory.glob("*.webp"):
            try:
                st = f.stat()
            except OSError:
                continue
            files.append((st.st_mtime, st.st_size, f))
        total = sum(s for _m, s, _f in files)
        for _m, size, f in sorted(files):
            if total <= self.max_bytes:
                break
            try:
                f.unlink()
                total -= size
            except OSError:
                pass
        self._bytes = total

    def stats(self) -> Dict[str, int]:
        """Counters: ``{files, bytes, hits, misses}`` (measured from the folder)."""
        files = list(self.directory.glob("*.webp"))
        return {"files": len(files), "bytes": sum(f.stat().st_size for f in files if f.exists()), "hits": self.hits, "misses": self.misses}


#: The process-wide caches used by the page route.
CACHE = PageCache()
DISK = DiskPages()
