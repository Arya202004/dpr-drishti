"""Public links of the submission: source repository and demo video (one place, read by every artifact).

@module   server.showcase.links
@layer    domain
@stability stable

The repository address is set; the demo video address is not known yet. Both live in ``server/data/public_links.json`` and
are overridden by the environment variables ``DRISHTI_REPO_URL`` and ``DRISHTI_VIDEO_URL``. A link that is not set is an
empty string and is **not shown anywhere** (no dead link): the site footer, ``/guide``, ``/llms.txt``, the summary JSON and
the generated documentation blocks all read :func:`links` and leave the entry out. :func:`unresolved` names the links that
are still empty; the release check (``python -m server.showcase.build_summary --release-check``) fails while any remain.
"""

from __future__ import annotations

import json
import os
import pathlib
import re
from typing import Dict, List

FILE = pathlib.Path(__file__).resolve().parent.parent / "data" / "public_links.json"
ENV = {"repository": "DRISHTI_REPO_URL", "video": "DRISHTI_VIDEO_URL"}
#: Paths on this site that the other artifacts point at.
SITE = {"documentation": "/docs", "reviewer_guide": "/docs/REVIEWER_GUIDE", "text_guide": "/guide", "llms_txt": "/llms.txt", "summary": "/api/v2/evaluator/summary"}


def _clean(url: str) -> str:
    """The url when it is an http(s) address without spaces or quotes, else an empty string."""
    return url if re.fullmatch(r"https?://[^\s\"'<>]+", url or "") else ""


def links() -> Dict[str, str]:
    """``{repository, video, documentation, reviewer_guide, text_guide, llms_txt, summary}`` (environment overrides the file)."""
    base = json.loads(FILE.read_text(encoding="utf-8"))
    out = {k: _clean(os.environ.get(ENV[k], "").strip()) or _clean(base.get(k, "")) for k in ENV}
    out = {k: ("" if re.match(r"https?://[^/]*\.invalid(/|$)", v) else v) for k, v in out.items()}
    return {**out, **SITE}


def unresolved() -> List[str]:
    """Names of the external links that are not set (empty, or a leftover ``.invalid`` placeholder)."""
    cur = links()
    return [k for k in ENV if not cur[k]]
