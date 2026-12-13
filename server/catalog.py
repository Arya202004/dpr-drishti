"""Read-only catalogues shipped with the server: roles (duties, windows) and standards.

@module   server.catalog
@layer    domain
@stability stable

``server/data/roles_catalog.json`` is the NHAI role catalogue the redesign was built on (ROLES_AND_TRAIL) and
``server/data/standards_catalog.json`` the catalogue of standards, circulars and extracted rules (STANDARDS_AVAILABILITY).
Both are read once and cached. Nothing here is written at run time.
"""

from __future__ import annotations

import functools
import json
import pathlib
from typing import Any, Dict, Optional

DATA = pathlib.Path(__file__).resolve().parent / "data"


@functools.lru_cache(maxsize=None)
def roles_catalog() -> Dict[str, Any]:
    """The role catalogue (``roles[]`` with ``duties``, ``citations``, ``timelines``; cost bands; review windows)."""
    return json.loads((DATA / "roles_catalog.json").read_text(encoding="utf-8"))


@functools.lru_cache(maxsize=None)
def standards_catalog() -> Dict[str, Any]:
    """The standards catalogue (``sources[]``, ``rules[]``, ``classes``)."""
    return json.loads((DATA / "standards_catalog.json").read_text(encoding="utf-8"))


def duties_of(rid: Optional[str]) -> Dict[str, Any]:
    """The catalogue entry ``R<n>`` of a role (``{}`` when the role has none, e.g. Administrator)."""
    return next((r for r in roles_catalog()["roles"] if r["id"] == rid), {})
