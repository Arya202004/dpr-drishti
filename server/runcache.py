"""Bounded cache of parsed reviews for read-only requests.

@module   server.runcache
@layer    domain
@stability stable

A review is 2.4-2.6 MB of JSON; parsing it takes about 6 ms and holds about three times its file size in memory. A request
used to parse it again for every check it made (the access gate, the handler, its helpers). :class:`RunCache` keeps the parsed
document per run, keyed by the file's modification time and size, so a save changes the key and the next read parses the new
version.

The cache is **bounded in two ways** - at most ``max_items`` reviews and an estimated ``max_bytes`` of memory (file size times
:data:`PARSED_FACTOR`) - and drops the least recently used first. With 200 visitors, each holding a review, memory stays near
:data:`MAX_BYTES` instead of growing by about 8 MB per visitor.

The returned object is **shared**: read-only handlers may read it, never change it. A handler that writes loads its own copy
with ``server.api.state.load_run`` under the run's lock and saves it. ``tests/test_perf.py`` checks both the bound and that a
read never alters the stored file.
"""

from __future__ import annotations

import collections
import json
import os
import pathlib
import threading
from typing import Any, Dict, Tuple

from . import lastseen

#: Parsed size as a multiple of the file size (measured 2.96 on the NH-753B review with tracemalloc; rounded up).
PARSED_FACTOR = 3.5
#: Default bounds: eight reviews or 64 MB of estimated parsed size, whichever is reached first.
MAX_ITEMS = 8
MAX_BYTES = int(os.environ.get("RUN_CACHE_MB", "64")) * 1024 * 1024


class RunCache:
    """Thread-safe LRU of parsed reviews bounded by count and estimated bytes."""

    def __init__(self, max_items: int = MAX_ITEMS, max_bytes: int = MAX_BYTES) -> None:
        """Create an empty cache with the given bounds."""
        self.max_items = max_items
        self.max_bytes = max_bytes
        self._items: "collections.OrderedDict[str, Tuple[Tuple[int, int], int, Dict[str, Any]]]" = collections.OrderedDict()
        self._bytes = 0
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def load(self, rid: str, path: pathlib.Path) -> Dict[str, Any]:
        """The parsed review stored at ``path`` (shared, read only); parsed again only when the file changed.

        Raises:
            FileNotFoundError: when the file does not exist.
        """
        st = path.stat()
        sig = (st.st_mtime_ns, st.st_size)
        lastseen.touch(rid)  # a visitor who comes back keeps their copy when idle copies are evicted
        with self._lock:
            hit = self._items.get(rid)
            if hit and hit[0] == sig:
                self._items.move_to_end(rid)
                self.hits += 1
                return hit[2]
            self.misses += 1
        run = json.loads(path.read_text(encoding="utf-8"))
        cost = int(st.st_size * PARSED_FACTOR)
        with self._lock:
            old = self._items.pop(rid, None)
            if old:
                self._bytes -= old[1]
            if cost <= self.max_bytes:
                self._items[rid] = (sig, cost, run)
                self._bytes += cost
            while self._items and (len(self._items) > self.max_items or self._bytes > self.max_bytes):
                _k, (_s, c, _r) = self._items.popitem(last=False)
                self._bytes -= c
        return run

    def stats(self) -> Dict[str, int]:
        """``{items, bytes, hits, misses}`` (bytes are the estimate the bound uses)."""
        with self._lock:
            return {"items": len(self._items), "bytes": self._bytes, "hits": self.hits, "misses": self.misses}

    def clear(self) -> None:
        """Drop every entry (tests)."""
        with self._lock:
            self._items.clear()
            self._bytes = 0
            self.hits = self.misses = 0


#: The process-wide cache.
CACHE = RunCache()
