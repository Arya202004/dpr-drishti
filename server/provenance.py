"""Provenance wording: who produced an observation and what the reader is told about it.

@module   server.provenance
@layer    domain
@stability stable

Three origins: the saved reference analysis of the sample, a finding of the rule engine on an uploaded file, and an observation an
officer wrote. Screens carry only the short chip; the full sentence belongs in Help, ``/guide``, the documents and the export notes.
The interface strings live in ``ui/src/app/i18n.js`` (ids PRV-01..PRV-05); these constants are the server's copy and a test keeps the
two equal.
"""

from __future__ import annotations

from typing import Any, Dict

REFERENCE = "reference"
MACHINE = "machine"
OFFICER = "officer"
#: Short label and chip text by origin (screens).
LABEL = {REFERENCE: "Reference analysis", MACHINE: "Machine finding", OFFICER: "Officer observation"}
FOR_REVIEW = "for officer review"
CHIP = {REFERENCE: "Reference analysis, for officer review", MACHINE: "Machine finding, for officer review", OFFICER: "Officer observation"}
CHECK_CHIP = "Needs officer check"
#: The full statement (Help, guide, documents, export notes).
FULL = "Reference analysis, prepared offline with AI assistance and checked against the source pages; for officer review."
MACHINE_FULL = "Machine finding, raised by the rule engine on the uploaded files and not yet checked by an officer; for officer review."
SOURCE_KIND = {"analyst": REFERENCE, "engine": MACHINE, "officer": OFFICER}


def kind_of(source: Any) -> str:
    """Origin of an observation from its ``source`` field ("analyst", "engine", "officer")."""
    return SOURCE_KIND.get(str(source or ""), MACHINE)


def label(o: Dict[str, Any]) -> str:
    """Chip text of one observation (``Needs officer check`` replaces the origin chip's second half only in the detail pane)."""
    return CHIP[kind_of(o.get("source"))]


def statement(run_or_obs: Dict[str, Any]) -> str:
    """The full sentence for a review or an observation: the reference sentence for the saved analysis, else the machine one."""
    return FULL if kind_of(run_or_obs.get("source")) == REFERENCE else MACHINE_FULL


def review_kind(v: Dict[str, Any]) -> str:
    """Origin of a whole review (the v2 view): the saved reference analysis, or a review of uploaded files."""
    if v.get("schema") == "engine" or (v.get("method") or {}).get("kind") == "rule-based checks":
        return MACHINE
    return REFERENCE if (v.get("source") == "analyst" or (v.get("method") or {}).get("kind") == "analyst-verified review") else MACHINE


def note(v: Dict[str, Any]) -> str:
    """The full sentence that goes into export notes and printout notes for review view ``v``."""
    return FULL if review_kind(v) == REFERENCE else MACHINE_FULL


def short(v: Dict[str, Any]) -> str:
    """Short label with the review duty, for footers: ``Reference analysis, for officer review.``"""
    return CHIP[review_kind(v)] + "."


def view(o: Dict[str, Any]) -> Dict[str, Any]:
    """The ``provenance`` object served with every observation."""
    k = kind_of(o.get("source"))
    return {"kind": k, "label": LABEL[k], "chip": CHIP[k], "needs_check": bool(o.get("needs_officer_check")), "reason": o.get("officer_check_reason") or ""}
