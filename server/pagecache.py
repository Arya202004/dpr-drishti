"""Rendered page images, kept in a bounded in-memory LRU and addressed by a strong validator (ETag).

@module   server.pagecache
@layer    api
@stability stable

Rendering a PDF page takes 100-600 ms under the process-wide pdfium lock, and an officer steps through the same pages
again and again (J/K through observations, the source pane, the document viewer). The cache keeps the PNG bytes of
recent renders so a repeat request costs no pdfium time, and the key doubles as the HTTP ETag so a browser that
already holds the image gets ``304 Not Modified`` without a body.

The key covers everything that changes the pixels: the document identity and its file modification time, the page,
the width and the boxes drawn. Memory is bounded by both an item count and a byte budget (oldest evicted first).

    etag, png = CACHE.get_or_render(("d_dpr", mtime), 27, 900, boxes, lambda: render(...))
"""

from __future__ import annotations

import collections
import hashlib
import json
import threading
from typing import Any, Callable, Dict, Hashable, List, Optional, Tuple

#: Default bounds: about 250 pages at 900 px (typical PNG 150-400 KB) within 64 MB.
MAX_ITEMS = 256
MAX_BYTES = 64 * 1024 * 1024


def page_key(doc: Hashable, page: int, width: int, boxes: Optional[List[Dict[str, Any]]]) -> str:
    """Return the cache key and ETag for one rendered page.

    Args:
        doc: Anything identifying the document version, e.g. ``(doc_id, file_mtime)``.
        page: 1-based page number.
        width: Output width in pixels.
        boxes: Boxes drawn on the page (``[{box, role}]``); order matters because numbering follows it.

    Returns:
        A 40-character hex digest.
    """
    raw = json.dumps([repr(doc), int(page), int(width), boxes or []], sort_keys=True, default=str)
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


#: The process-wide cache used by the page route.
CACHE = PageCache()
