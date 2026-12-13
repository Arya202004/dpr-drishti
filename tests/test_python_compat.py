"""The code must run on Python 3.10 (the production host) as well as 3.12: no 3.11+/3.12-only syntax or library names.

@module   tests.test_python_compat
@layer    api
@stability stable

``ast.parse(..., feature_version=(3, 10))`` does NOT enforce the pre-3.12 f-string rules (PEP 701 relaxed them), which is how a
backslash inside an f-string replacement field reached ``server/boot.py`` unnoticed. This test checks those rules itself
and, when a Python 3.10 interpreter can be found (``DRISHTI_PY310``, ``py -3.10`` or ``uv python find 3.10``), also byte-compiles every
tracked ``.py`` file with it.
"""

from __future__ import annotations

import ast
import os
import pathlib
import shutil
import subprocess
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", "store", "__pycache__", "node_modules", ".venv", "build"}

#: names that do not exist in the 3.10 standard library
_NEW_MODULES = {"tomllib"}
_NEW_FROM_TYPING = {"Self", "LiteralString", "Never", "assert_never", "assert_type", "reveal_type", "Required", "NotRequired",
                    "Unpack", "TypeVarTuple", "override", "dataclass_transform"}
_NEW_NAMES = {"ExceptionGroup", "BaseExceptionGroup", "StrEnum", "TaskGroup", "batched"}


def _py_files():
    out = []
    for p in ROOT.rglob("*.py"):
        rel = p.relative_to(ROOT)
        if not (set(rel.parts) & SKIP_DIRS) and not rel.parts[0].startswith("."):
            out.append(p)
    return sorted(out)


def _fstring_problems(src: str, tree: ast.AST = None):
    """Replacement fields that are invalid before 3.12: a backslash, the string's own quote, a comment or a newline inside ``{}``.

    Uses the 3.12 tokenizer (which yields f-strings as FSTRING_START/MIDDLE/END with the field's tokens in between); on an older
    interpreter the compiler itself rejects such code, so there is nothing to check.
    """
    import io
    import tokenize

    if sys.version_info < (3, 12):
        return []
    bad = []
    stack = []  # [quote, brace depth] per open f-string
    for tok in tokenize.generate_tokens(io.StringIO(src).readline):
        t, text, line = tok.type, tok.string, tok.start[0]
        if t == tokenize.FSTRING_START:
            quote = text.lstrip("fFrRbBuU")
            if stack and stack[-1][1] > 0:
                if quote == stack[-1][0] or "\\" in text:
                    bad.append((line, "a nested f-string reuses the outer quote"))
            stack.append([quote, 0])
        elif t == tokenize.FSTRING_END:
            stack.pop()
        elif stack and t == tokenize.OP and text == "{" and stack[-1][1] >= 0:
            stack[-1][1] += 1
        elif stack and t == tokenize.OP and text == "}" and stack[-1][1] > 0:
            stack[-1][1] -= 1
        elif stack and stack[-1][1] > 0:
            if t == tokenize.STRING and ("\\" in text or text.lstrip("fFrRbBuU")[:len(stack[-1][0])] == stack[-1][0]):
                bad.append((line, "backslash or the string's own quote inside a replacement field"))
            elif t == tokenize.COMMENT:
                bad.append((line, "comment inside a replacement field"))
            elif t == tokenize.NL and len(stack[-1][0]) == 1:
                bad.append((line, "newline inside a replacement field of a single-quoted f-string"))
    return bad


def _syntax_problems(tree: ast.AST):
    bad = []
    for node in ast.walk(tree):
        if hasattr(ast, "TryStar") and isinstance(node, ast.TryStar):
            bad.append((node.lineno, "except* (3.11)"))
        if hasattr(ast, "TypeAlias") and isinstance(node, ast.TypeAlias):
            bad.append((node.lineno, "type statement (3.12)"))
        if getattr(node, "type_params", None):
            bad.append((node.lineno, "PEP 695 type parameters (3.12)"))
        if isinstance(node, ast.Import) and any(a.name.split(".")[0] in _NEW_MODULES for a in node.names):
            bad.append((node.lineno, "import of a 3.11+ module"))
        if isinstance(node, ast.ImportFrom):
            if (node.module or "").split(".")[0] in _NEW_MODULES:
                bad.append((node.lineno, "import of a 3.11+ module"))
            if node.module == "typing" and any(a.name in _NEW_FROM_TYPING for a in node.names):
                bad.append((node.lineno, "typing name added after 3.10"))
            if node.module == "enum" and any(a.name in ("StrEnum", "verify", "member", "nonmember") for a in node.names):
                bad.append((node.lineno, "enum name added after 3.10"))
        if isinstance(node, ast.Attribute) and node.attr in ("UTC",) and isinstance(node.value, ast.Name) and node.value.id == "datetime":
            bad.append((node.lineno, "datetime.UTC (3.11)"))
        if isinstance(node, ast.Name) and node.id in _NEW_NAMES and isinstance(node.ctx, ast.Load):
            bad.append((node.lineno, f"{node.id} (3.11+)"))
    return bad


def test_every_python_file_follows_the_3_10_grammar_and_library():
    problems = []
    files = _py_files()
    assert len(files) > 150
    for p in files:
        src = p.read_text(encoding="utf-8")
        try:
            tree = ast.parse(src, filename=str(p), feature_version=(3, 10))
        except SyntaxError as e:
            problems.append(f"{p.relative_to(ROOT)}:{e.lineno}: {e.msg}")
            continue
        for ln, what in _fstring_problems(src) + _syntax_problems(tree):
            problems.append(f"{p.relative_to(ROOT)}:{ln}: {what}")
    assert not problems, "not valid on Python 3.10:\n" + "\n".join(problems)


@pytest.mark.skipif(sys.version_info < (3, 12), reason="the checker reads f-string tokens, which only 3.12 produces; 3.10 proves it by compiling")
def test_the_checker_catches_the_old_blocker():
    """The exact construct that stopped server.app importing on 3.10/3.11."""
    src = 'x = 1\ns = f"{x}{str(x).replace(\'<\', \'\\\\u003c\')}"\n'
    assert _fstring_problems(src)
    ok = 's = f"{1}" + "\\\\n"\n'
    assert not _fstring_problems(ok)


def _py310():
    env = os.environ.get("DRISHTI_PY310")
    if env and pathlib.Path(env).exists():
        return [env]
    if os.name == "nt" and shutil.which("py"):
        r = subprocess.run(["py", "-3.10", "-c", "import sys;print(sys.executable)"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return [r.stdout.strip()]
    if shutil.which("uv"):
        r = subprocess.run(["uv", "python", "find", "3.10"], capture_output=True, text=True)
        if r.returncode == 0 and r.stdout.strip():
            return [r.stdout.strip()]
    return None


@pytest.mark.skipif(sys.version_info[:2] == (3, 10), reason="running on 3.10 already: the whole suite is the proof")
def test_a_real_python_3_10_compiles_every_file():
    exe = _py310()
    if not exe:
        pytest.skip("no Python 3.10 interpreter (set DRISHTI_PY310=<python>)")
    code = ("import sys,pathlib\nbad=[]\nfor f in sys.argv[1:]:\n"
            "    try: compile(pathlib.Path(f).read_text(encoding='utf-8'), f, 'exec')\n"
            "    except SyntaxError as e: bad.append(f'{f}:{e.lineno}: {e.msg}')\n"
            "print('\\n'.join(bad)); sys.exit(1 if bad else 0)\n")
    r = subprocess.run(exe + ["-I", "-c", code] + [str(p) for p in _py_files()], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
