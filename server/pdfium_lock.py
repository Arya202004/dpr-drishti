"""One process-wide lock for every pdfium call.

@module   server.pdfium_lock
@layer    ingest
@stability stable

pdfium is not thread-safe. The page-image route, the drawing analysis and the in-process PDF reader can all run
at the same moment (a browser asks for a thumbnail while a job reads a PDF), and an unguarded overlap kills the
whole server process with an access violation instead of raising an exception. Every code path that touches
``pypdfium2`` in the server process takes this re-entrant lock first.
"""

from __future__ import annotations

import threading

PDFIUM_LOCK = threading.RLock()
