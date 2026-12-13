"""What ``git archive`` ships: shell scripts have LF line endings, a shebang and the executable bit; no BOM; deploy files are safe.

@module   tests.test_repo_hygiene
@layer    api
@stability stable

The checks read the committed blobs and index modes (``git ls-files -s``, ``git cat-file``), not the working tree, because that is
what an archive contains whatever ``core.autocrlf`` the machine that makes the zip has. Skipped outside a git checkout.
"""

from __future__ import annotations

import pathlib
import shutil
import subprocess
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent


def _git(*args: str) -> bytes:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, check=True).stdout


def _tracked():
    if not shutil.which("git") or not (ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    out = {}
    for line in _git("ls-files", "-s", "-z").split(b"\0"):
        if line:
            meta, path = line.split(b"\t", 1)
            mode, sha, _stage = meta.split()
            out[path.decode()] = (mode.decode(), sha.decode())
    return out


def _is_unix_text(path: str) -> bool:
    name = path.rsplit("/", 1)[-1]
    return path.endswith((".sh", ".service")) or name in ("Procfile", "Dockerfile", "Caddyfile") or path == "deploy/gunicorn.conf.py"


def test_scripts_are_lf_have_a_shebang_and_are_executable_in_the_index():
    tracked = _tracked()
    scripts = [p for p in tracked if p.endswith(".sh")]
    assert {"run.sh", "ui/build.sh", "deploy/oracle-setup.sh"} <= set(scripts)
    for p in scripts:
        mode, sha = tracked[p]
        blob = _git("cat-file", "blob", sha)
        assert mode == "100755", f"{p} is mode {mode}: git update-index --chmod=+x {p}"
        assert blob.startswith(b"#!"), f"{p} has no shebang"
        assert b"\r" not in blob, f"{p} has CR characters (CRLF): ./{p} would fail on Linux"


def test_deploy_files_have_lf_endings_and_no_bom():
    tracked = _tracked()
    names = [p for p in tracked if _is_unix_text(p)]
    assert "Procfile" in names and "deploy/Caddyfile" in names and "Dockerfile" in names
    for p in names:
        blob = _git("cat-file", "blob", tracked[p][1])
        assert b"\r" not in blob, f"{p} has CRLF"
        assert not blob.startswith(b"\xef\xbb\xbf"), f"{p} starts with a BOM"


def test_gitattributes_pin_the_endings_of_the_scripts():
    text = (ROOT / ".gitattributes").read_text(encoding="utf-8")
    for rule in ("*.sh text eol=lf", "Procfile text eol=lf", "Caddyfile text eol=lf", "Dockerfile text eol=lf"):
        assert rule in text


def test_the_deploy_files_are_safe_for_a_shared_host():
    raw = (ROOT / "deploy/oracle-setup.sh").read_text(encoding="utf-8")
    setup = "\n".join(ln for ln in raw.splitlines() if not ln.lstrip().startswith("#"))  # code, not the comments that explain it
    caddy = "\n".join(ln for ln in (ROOT / "deploy/Caddyfile").read_text(encoding="utf-8").splitlines() if not ln.lstrip().startswith("#"))
    unit = (ROOT / "deploy/dpr-drishti.service").read_text(encoding="utf-8")
    assert 'PORT="${PORT:-8081}"' in setup and "0.0.0.0" not in setup
    assert "tee /etc/caddy/Caddyfile" not in setup and "> /etc/caddy/Caddyfile" not in setup  # appends a block, never overwrites
    assert "caddy validate" in setup and "iptables" not in setup and "ufw" not in setup
    assert "file_server" not in caddy and "__PORT__" in caddy and "localhost:8080" not in caddy and "lb_try_duration" in caddy
    assert "MemoryMax=__MEMORY_MAX__" in unit and "-b 127.0.0.1:__PORT__" in unit and "KillMode=control-group" in unit
    assert "deploy/gunicorn.conf.py" in unit and "RestartSec=3" in unit and "TimeoutStopSec=45" in unit
    for f in ("Dockerfile", "Procfile", "render.yaml"):
        assert "deploy/gunicorn.conf.py" in (ROOT / f).read_text(encoding="utf-8"), f


# ------------------------------------------------------------------------------------------------ import has no side effects


def test_importing_the_app_spawns_no_process_and_the_boot_hook_does(monkeypatch, tmp_path):
    """M-6: ``import server.app`` / ``create_app()`` start nothing; ``prepare.start_at_boot`` is the explicit hook."""
    import sys

    from server import app as app_mod
    from server import dataset, prepare

    started = []
    monkeypatch.setattr(prepare.subprocess, "Popen", lambda *a, **k: started.append(a) or type("P", (), {"pid": 1})())
    monkeypatch.setattr(dataset, "root", lambda: tmp_path)  # a dataset folder exists
    monkeypatch.delenv("DRISHTI_PREPARE", raising=False)
    app_mod.create_app()
    assert started == [], "creating the app must not start a preparation process"
    monkeypatch.delitem(sys.modules, "pytest")  # the hook refuses to run under pytest, as it must in tests
    try:
        assert prepare.start_at_boot() is not None and len(started) == 1
        monkeypatch.setenv("DRISHTI_PREPARE", "0")
        assert prepare.start_at_boot() is None and len(started) == 1
    finally:
        sys.modules["pytest"] = pytest
    assert prepare.start_at_boot() is None  # under pytest again: nothing


def test_the_gunicorn_hook_starts_preparation_once_in_the_master(monkeypatch):
    import importlib.util

    from server import prepare

    spec = importlib.util.spec_from_file_location("gconf", ROOT / "deploy" / "gunicorn.conf.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    calls = []
    monkeypatch.setattr(prepare, "start_at_boot", lambda: calls.append(1))

    class Log:
        def info(self, *a):
            calls.append("log")

    class Srv:
        log = Log()

    mod.when_ready(Srv())
    assert calls == [1, "log"]
    assert threading.active_count() >= 1
