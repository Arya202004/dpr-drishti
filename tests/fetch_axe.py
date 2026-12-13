"""Fetch axe-core's ``axe.min.js`` for the accessibility proofs (nothing is vendored in the repository).

@module   tests.fetch_axe
@layer    api
@stability stable

    python tests/fetch_axe.py            # needs Node's npm and network access once; writes tests/.axe/axe.min.js
    DRISHTI_E2E=1 python -m pytest tests/test_first_minute_browser.py -rs      # now runs the axe tests (conftest finds tests/.axe)

The browser tests, ``tests/smoke_desks_chrome.py`` and ``tests/smoke_corridor_chrome.py`` take the file's path (``AXE_JS`` or an
argument), so ``AXE_JS=<any axe.min.js>`` works too, for example one from an existing ``node_modules/axe-core``.
"""

from __future__ import annotations

import pathlib
import shutil
import subprocess
import sys
import tarfile
import tempfile

VERSION = "4.14.1"
TARGET = pathlib.Path(__file__).resolve().parent / ".axe" / "axe.min.js"


def require_axe() -> str:
    """Path of ``axe.min.js``, found or fetched: ``AXE_JS``, then ``tests/.axe/axe.min.js``, then ``npm pack`` (once). Never returns None.

    The accessibility proofs call this so that a missing axe is a FAILURE with the command to fix it, never a silent skip or a stub.

    Raises:
        RuntimeError: when axe cannot be found or fetched.
    """
    import os

    env = os.environ.get("AXE_JS")
    if env and pathlib.Path(env).is_file():
        return env
    if not TARGET.is_file() and main() != 0:
        raise RuntimeError("axe-core is required for this proof and could not be found or fetched: run `python tests/fetch_axe.py` "
                           "(needs npm and network) or set AXE_JS=<path to axe.min.js>")
    os.environ["AXE_JS"] = str(TARGET)
    return str(TARGET)


def main() -> int:
    """Download the axe-core package with ``npm pack`` and keep only ``axe.min.js``."""
    npm = shutil.which("npm")
    if not npm:
        print("npm was not found: install Node.js, or set AXE_JS to an existing axe.min.js", file=sys.stderr)
        return 1
    with tempfile.TemporaryDirectory() as tmp:
        r = subprocess.run([npm, "pack", f"axe-core@{VERSION}", "--silent", "--pack-destination", tmp], capture_output=True, text=True, cwd=tmp)
        if r.returncode != 0:
            print(r.stderr or r.stdout, file=sys.stderr)
            return 1
        tgz = next(pathlib.Path(tmp).glob("*.tgz"))
        with tarfile.open(tgz) as t:
            member = t.getmember("package/axe.min.js")
            TARGET.parent.mkdir(parents=True, exist_ok=True)
            TARGET.write_bytes(t.extractfile(member).read())
    print(f"AXE_JS={TARGET}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
