"""Shared pytest fixtures: an isolated store, the offline AI double and a ready-made sample run.

@module   tests.conftest
@layer    api
@stability stable

Environment variables are set *before* ``server`` is imported because :mod:`server.config` reads them at import
time. The store is a temporary directory, so tests never touch real data and never call Gemini.
"""

from __future__ import annotations

import os
import pathlib
import sys
import tempfile
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
_STORE = tempfile.mkdtemp(prefix="drishti_test_")
os.environ["DRISHTI_STORE"] = _STORE
os.environ["DRISHTI_MOCK_LLM"] = "1"
os.environ.pop("GEMINI_API_KEY", None)
os.environ["DRISHTI_ALLOW_HEADER_AUTH"] = "1"  # legacy header identity for the existing suite; test_security turns it off
os.environ["RATE_LIMIT_SCALE"] = "50"  # the suite hammers the API; test_security restores real limits
os.environ["DRISHTI_SECRET"] = "test-secret-not-for-production"
_AXE = ROOT / "tests" / ".axe" / "axe.min.js"  # written by tests/fetch_axe.py; makes the axe proofs run without setting AXE_JS
if not os.environ.get("AXE_JS") and _AXE.is_file():
    os.environ["AXE_JS"] = str(_AXE)

HEADERS_L1 = {"X-Officer": "piu-pd", "X-Officer-Name": "Test Officer One"}
HEADERS_L2 = {"X-Officer": "ro-ro", "X-Officer-Name": "Test Officer Two"}
HEADERS_L3 = {"X-Officer": "hq-td", "X-Officer-Name": "Test Officer Three"}
HEADERS_L4 = {"X-Officer": "l4-member", "X-Officer-Name": "Test Chairman"}


#: One person (one browser) signing in under several roles: the visitor id is what makes the runs theirs.
VISITOR = "a1" * 16


def token_headers(client, oid: str = HEADERS_L1["X-Officer"], name: str = "Test Officer", visitor: str = VISITOR) -> dict:
    """Sign in through ``/api/login`` and return ``{Authorization: Bearer ...}`` headers."""
    r = client.post("/api/login", json={"id": oid, "name": name, "visitor": visitor})
    assert r.status_code == 200, r.json
    _LAST_AUTH.update({"Authorization": "Bearer " + r.json["token"]})
    return {"Authorization": "Bearer " + r.json["token"]}


#: The most recent token minted by :func:`token_headers`; job polling needs a signed-in caller and any one will do.
_LAST_AUTH: dict = {}


def wait_job(client, job_id: str, timeout: float = 120.0) -> dict:
    """Poll ``/api/jobs/<id>`` until the job is done and return its final record."""
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = client.get("/api/jobs/" + job_id, headers=_LAST_AUTH or None).json
        if r["done"]:
            return r
        time.sleep(0.1)
    raise TimeoutError(job_id)


@pytest.fixture(scope="session")
def app():
    """The Flask application under test."""
    from server.app import create_app

    return create_app()


@pytest.fixture(scope="session")
def client(app):
    """A Flask test client that is signed in as the Level-1 officer (legacy header identity) unless a call overrides it.

    Runs are owner-scoped, so the suite needs a default owner; tests of anonymous or other-role behaviour pass their
    own headers or use :func:`anon_client`.
    """
    c = app.test_client()
    c.environ_base.update({"HTTP_X_OFFICER": HEADERS_L1["X-Officer"], "HTTP_X_OFFICER_NAME": HEADERS_L1["X-Officer-Name"]})
    return c


@pytest.fixture(scope="session")
def anon_client(app):
    """A Flask test client with no identity at all."""
    return app.test_client()


def make_demo_run(client, headers: dict | None = None) -> str:
    """Run the bundled sample through the pipeline and return the new run id (owned by ``headers``' officer)."""
    if headers is None:
        headers = HEADERS_L1 if os.environ.get("DRISHTI_ALLOW_HEADER_AUTH") == "1" else token_headers(client)
    job = client.post("/api/demo", headers=headers, json={"new": True}).json["job"]  # the sample is idempotent unless a new one is asked for
    done = wait_job(client, job)
    assert done["error"] is None, done["error"]
    return done["result"]["run_id"]


@pytest.fixture(scope="session")
def demo_rid(client) -> str:
    """One shared sample run for read-only tests."""
    return make_demo_run(client)


@pytest.fixture(scope="session")
def demo_run(client, demo_rid) -> dict:
    """The stored sample run as saved on the server (the API strips file paths; the alignment code needs them)."""
    from server.api.state import load_run

    return load_run(demo_rid)


@pytest.fixture()
def fresh_rid(client) -> str:
    """A private sample run that a test may modify (decisions, approvals)."""
    return make_demo_run(client)


def purge_sample_copies():
    """Remove every sample or demonstration copy from the shared test store (tests that count copies start clean)."""
    import json

    from server import config

    for f in (config.STORE / "runs").glob("*.json"):
        try:
            if json.loads(f.read_text(encoding="utf-8")).get("sample_copy"):
                f.unlink()
        except (OSError, ValueError):
            pass
