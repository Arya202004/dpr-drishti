"""Boot data of the entry screen: the public figures and the role catalogue, embedded in the HTML of ``/``.

@module   server.boot
@layer    api
@stability stable

The entry screen needs two public answers before it can show its sample result and the level diagram:
``GET /api/v2/evaluator/summary`` and ``GET /api/v2/roles``. :func:`payload` builds the same two objects in process, so the
server can write them into the page (``<script type="application/json" id="boot">``) and the interface renders at once, with
no API round trip (PERFORMANCE plan items 5 and 6). :func:`version` fingerprints them: the server-rendered markup of the entry
screen (``ui/dist/entry.json``, made by ``ui/ssr.mjs`` at build time from this payload) is used only while its fingerprint is
the current one, so a changed catalogue or summary can never be shown stale.

    python -m server.boot --out boot.json      # what ui/build.sh feeds to the server-side render
"""

from __future__ import annotations

import hashlib
import json
import sys
from typing import Any, Dict


def roles_payload() -> Dict[str, Any]:
    """The ``GET /api/v2/roles`` body: catalogue, levels, matrix, reason codes, certificates, event names and grade definitions."""
    from . import roles, severity, trail

    cat = roles.catalogue()
    cat["event_types"] = [{"code": k, **v} for k, v in trail.EVENT_TYPES.items()]
    cat["grades"] = [{"grade": g, "definition": severity.DEFINITIONS[g]} for g in severity.GRADES]
    return cat


def payload() -> Dict[str, Any]:
    """``{summary, roles}``: the two public answers the entry screen reads."""
    from . import public

    return {"summary": public.summary(), "roles": roles_payload()}


def dumps(data: Dict[str, Any]) -> str:
    """Canonical JSON text of a boot payload (stable key order, compact)."""
    return json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def version(data: Dict[str, Any]) -> str:
    """Fingerprint of a boot payload (12 hex characters)."""
    return hashlib.sha1(dumps(data).encode("utf-8")).hexdigest()[:12]


def script_tag(data: Dict[str, Any]) -> str:
    """The ``<script type="application/json" id="boot">`` element for a payload (``<`` escaped so the page cannot be broken out of)."""
    body = dumps(data).replace("<", "\\u003c")  # computed outside the f-string: a backslash inside {} is a SyntaxError before 3.12
    return f'<script type="application/json" id="boot" data-v="{version(data)}">{body}</script>'


def main(argv: list) -> int:
    """``--out <file>`` writes the payload and, beside it, ``<file>.version`` (used by the UI build)."""
    out = argv[argv.index("--out") + 1] if "--out" in argv else None
    data = payload()
    text = dumps(data)
    if out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        with open(out + ".version", "w", encoding="utf-8") as f:
            f.write(version(data))
    else:
        print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
