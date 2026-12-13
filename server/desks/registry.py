"""Registry of desks keyed by role (COPY_DECK B2.1 .. B2.13).

@module   server.desks.registry
@layer    domain
@stability stable

Every role of :data:`server.roles.ROLES` resolves to exactly one desk. The evaluator resolves to the desk of the role
chosen in "Act as" (INB-EV-01). ``tests/test_desks.py`` fails when a role has no desk or a desk names an unknown role.
"""

from __future__ import annotations

from typing import Dict, Optional

from .appraisal import APPRAISAL
from .base import Desk
from .external import PRC, RSC
from .hq import DE, DPRCELL, TD
from .piu import PD, PTO
from .reserved import ADMIN, CHAIRMAN
from .ro import JA, RO

DESKS: Dict[str, Desk] = {d.id: d for d in (PD, PTO, RO, JA, DE, DPRCELL, TD, PRC, RSC, APPRAISAL, CHAIRMAN, ADMIN)}
BY_ROLE: Dict[str, Desk] = {r: d for d in DESKS.values() for r in d.roles}


def for_role(role_id: str) -> Optional[Desk]:
    """The desk of ``role_id`` (None for an unknown role; the evaluator is resolved to its acted-as role by the caller)."""
    return BY_ROLE.get(role_id)
