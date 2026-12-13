"""Standards page data (B11): documents with availability class, rules used and version gates.

@module   server.standards
@layer    domain
@stability stable

Reads ``server/data/standards_catalog.json`` (:mod:`server.catalog`). A document's status is derived from the catalogue
class: ``USABLE_NOW`` is *in use*, ``AVAILABLE_NOT_READ`` is *held, not yet read*, ``PAYWALLED_UNAVAILABLE`` is *not
available* (STD-04). Counts are computed, never typed. A rule of type ``version-gate`` names the date from which a
newer edition applies; it is *announced* before that date and *in force* from it (STD-03).
"""

from __future__ import annotations

import datetime as _dt
import re
from typing import Any, Dict, List, Optional

from . import catalog

STATUS = {"USABLE_NOW": "in_use", "AVAILABLE_NOT_READ": "held", "PAYWALLED_UNAVAILABLE": "not_available"}
STATUSES = ["in_use", "held", "not_available"]
#: Rule ``source`` text (as written in the rule list) -> catalogue document id.
RULE_SOURCE = {
    "IRC:SP:84-2014": "IRC-SP-84",
    "NHAI-RFP-DPR-Aug2017": "NHAI-DPR-RFP-2017",
    "IRC:37-2018": "IRC-37-2018",
    "NHAI-PC-10.2.47/2026": "NHAI-PC-10.2.47-2026",
    "IRC:73-1980": "IRC-73",
    "IRC:SP:87-2013": "IRC-SP-87",
    "NHAI-PC-11.128/2026": "NHAI-PC-11.128-2026",
    "NHAI-PC-11.81/2026": "NHAI-PC-11.81-2026",
}
_DATE = re.compile(r"effective\s+(\d{2})\.(\d{2})\.(\d{4})")
_PAGE = re.compile(r"\bpp?\.\s*([\d\-, ]+)")
_CLAUSE = re.compile(r"\b(?:cl|clause|Table|Annex)\.?\s*[\w.\-()]+(?:\s+Table\s+[\w.\-]+)?")


def _status_of(source_id: str) -> str:
    cls = catalog.standards_catalog()["classes"]
    return next((STATUS[k] for k, ids in cls.items() if source_id in ids), "held")


def _rules_by_source() -> Dict[str, List[Dict[str, Any]]]:
    out: Dict[str, List[Dict[str, Any]]] = {}
    for r in catalog.standards_catalog()["rules"]:
        out.setdefault(RULE_SOURCE.get(r["source"], r["source"]), []).append(r)
    return out


def _gates(today: _dt.date) -> List[Dict[str, Any]]:
    gates = []
    for r in catalog.standards_catalog()["rules"]:
        if r["rule_type"] != "version-gate":
            continue
        m = _DATE.search(r["rule_text"])
        frm = _dt.date(int(m.group(3)), int(m.group(2)), int(m.group(1))) if m else None
        gates.append({
            "id": r["rule_id"], "rule_id": r["rule_id"], "title": r["rule_text"][:140], "applies_from": frm.isoformat() if frm else None,
            "status": "in_force" if frm and today >= frm else "announced", "basis": f"{r['source']}, {r['locator']}",
            "held_edition": "5th Revision (2013)" if "5th" in r["rule_text"] else "", "note": r["rule_text"],
        })
    return gates


def listing(status: Optional[str] = None, q: Optional[str] = None, today: Optional[_dt.date] = None) -> Dict[str, Any]:
    """The standards page: summary counts, version gates and the (optionally filtered) document list."""
    cat = catalog.standards_catalog()
    by_src = _rules_by_source()
    items = []
    for s in cat["sources"]:
        st = _status_of(s["id"])
        items.append({
            "id": s["id"], "title": s["title"], "issuer": s["issuer"], "edition": s["year_edition"], "status": st,
            "class": s["classification"], "rules_used": len(by_src.get(s["id"], [])), "note": s.get("notes", ""),
        })
    summary = {
        "rules": len(cat["rules"]), "rule_documents": len({k for k, v in by_src.items() if v}), "documents": len(items),
        "in_use": sum(1 for i in items if i["status"] == "in_use"), "held": sum(1 for i in items if i["status"] == "held"),
        "not_available": sum(1 for i in items if i["status"] == "not_available"),
    }
    shown = [i for i in items if (not status or i["status"] == status) and (not q or q.lower() in i["title"].lower())]
    return {"summary": summary, "version_gates": _gates(today or _dt.date.today()), "items": shown, "statuses": STATUSES, "total": len(items)}


def detail(source_id: str) -> Optional[Dict[str, Any]]:
    """One document with its rules (STD-11), or None when the id is unknown."""
    cat = catalog.standards_catalog()
    s = next((x for x in cat["sources"] if x["id"] == source_id), None)
    if not s:
        return None
    rules = []
    for r in _rules_by_source().get(source_id, []):
        pg = _PAGE.search(r["locator"])
        cl = _CLAUSE.search(r["locator"])
        rules.append({"rule_id": r["rule_id"], "clause": cl.group(0) if cl else r["locator"], "page": pg.group(1).strip() if pg else "",
                      "parameter": r["parameter"], "text": r["rule_text"], "type": r["rule_type"]})
    return {"id": s["id"], "title": s["title"], "issuer": s["issuer"], "edition": s["year_edition"], "status": _status_of(s["id"]),
            "note": s.get("notes", ""), "licence": s.get("licence_redistribution", ""), "rules": rules}
