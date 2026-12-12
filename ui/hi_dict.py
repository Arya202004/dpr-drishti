# -*- coding: utf-8 -*-
"""Hindi dictionary checker for the portal.

@module   ui/hi_dict
@layer    ui
@stability stable

``src/app/hi.json`` (English text -> Hindi) is the source of truth for the Hindi interface. This script reports
dictionary keys whose English text no longer occurs anywhere in ``src`` (candidates for removal).

Usage: ``python ui/hi_dict.py``
"""
import json
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
SRC = HERE / "src"


def main() -> None:
    """Print the dictionary keys that no source file mentions."""
    keys = json.loads((SRC / "app" / "hi.json").read_text(encoding="utf-8"))
    blob = "\n".join(
        p.read_text(encoding="utf-8", errors="ignore")
        for p in SRC.rglob("*")
        if p.suffix in (".js", ".jsx", ".html") and p.name != "hi.json"
    )
    unused = [k for k in keys if k not in blob]
    print(f"{len(keys)} entries, {len(unused)} not found verbatim in the sources (may be built dynamically):")
    for k in unused:
        print("  -", k[:100])


if __name__ == "__main__":
    main()
