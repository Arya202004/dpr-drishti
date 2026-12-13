"""Role lens of the Corridor and Register screens (R-ROLE): what each role sees first, computed on the server.

@module   server.corridor.lens
@layer    domain
@stability stable

The screens never test role names. They receive a *lens* and apply it::

    {
      "id": "structures" | "land" | "appraisal" | "safety" | "all",
      "label":  "Structures and differences",          # shown beside "Show everything"
      "note":   "...",                                  # one line: why this view, what is not available
      "tracks": {"cross": true, "structures": true, "observations": true, "sheets": true, "signs": false, "land": false},
      "diff_only": true,                                # Register / map open on "differs" rows
      "structures": [id, ...] | null,                   # null = every structure
      "observations": [id, ...] | null                  # null = every observation
    }

Which lens a role gets is decided here from the role catalogue (:mod:`server.roles`): a volume scope (the Joint
Advisor's environment volume), the level (Level 4, the Appraisal desk), or the role's duty for the DPR Cell domain
experts and the external reviewers. Everything else gets the complete view. The lens only orders and pre-filters; the
officer can always switch to "Show everything".
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

#: Roles whose duty is a domain rather than a level (ROLES_AND_TRAIL R8 - R10).
DUTY_LENS = {"hq-de": "structures", "hq-pde": "structures", "ext-prc": "structures", "ext-rsc": "safety"}

_TRACKS_DEFAULT = {"cross": True, "structures": True, "observations": True, "sheets": True, "signs": False, "land": False}

#: Observation states that are still open at the Appraisal desk (not dismissed).
_OPEN = ("to_decide", "accepted", "referred", "issued")


def lens_id(role: Optional[Dict[str, Any]]) -> str:
    """The lens of a role (catalogue entry or its public view)."""
    if not role:
        return "all"
    if role.get("scope") == "environment":
        return "land"
    if role.get("level") == 4:
        return "appraisal"
    return DUTY_LENS.get(role.get("id", ""), "all")


def for_actor(role: Optional[Dict[str, Any]], structures: List[Dict[str, Any]], observations: List[Dict[str, Any]], links: Dict[str, List[str]]) -> Dict[str, Any]:
    """Build the lens payload for a role.

    Args:
        role: Role catalogue entry of the caller (the "act as" role for an evaluator); None for a reader without one.
        structures: Register structures of the review (``id``, ``agreement``).
        observations: Observations in the v2 view with ``status`` and ``grade`` (:func:`server.reviews.observations`).
        links: Structure id -> linked observation ids (:func:`server.corridor.geo.links`).

    Returns:
        The lens (see module docstring).
    """
    lid = lens_id(role)
    tracks = dict(_TRACKS_DEFAULT)
    out: Dict[str, Any] = {"id": lid, "label": "", "note": "", "tracks": tracks, "diff_only": False, "structures": None, "observations": None}
    if lid == "structures":
        out.update(
            label="Structures and differences",
            note="Structures where the documents differ are shown first; agreeing structures stay one click away.",
            diff_only=True,
        )
    elif lid == "safety":
        tracks["signs"] = True
        out.update(label="Signs and structures", note="Sign positions are detected from the road furniture drawing and are approximate.")
    elif lid == "land":
        tracks.update(land=True, sheets=False)
        env = [o["id"] for o in observations if "environment" in (o.get("volumes") or [])]
        out.update(
            label="Land and environment",
            note="Right of way from the cross-section sheets, realignment and bypass from Schedule B. Forest and sanctuary "
            "limits are not given by chainage in the documents, so they are not drawn.",
            observations=env,
        )
    elif lid == "appraisal":
        crit = [
            o["id"]
            for o in observations
            if ((o.get("grade") or {}).get("display") or (o.get("grade") or {}).get("system")) in ("Critical", "Major")
            and (o.get("status") or {}).get("code", "to_decide") in _OPEN
        ]
        keep = set(crit)
        sids = [s["id"] for s in structures if keep.intersection(links.get(s["id"], []))]
        out.update(
            label="Open Critical and Major",
            note="Only structures and observations tied to open Critical or Major observations are shown.",
            structures=sids,
            observations=crit,
        )
    return out
