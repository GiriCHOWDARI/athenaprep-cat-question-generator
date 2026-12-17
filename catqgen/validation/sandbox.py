"""Execute model-written `solve()` code in a separate, isolated Python process.

The code runs with `python -I` (isolated mode: no user site-packages, no cwd on
sys.path) inside a temporary directory, with a wall-clock timeout.  Imports
outside a small allow-list are rejected before execution.  This is defence in
depth for a prototype, not a security boundary: for production, run it in a
container or a WASM interpreter with no network.
"""
from __future__ import annotations

import ast
import subprocess
import sys
import tempfile
from fractions import Fraction
from typing import Optional

ALLOWED_IMPORTS = {"math", "fractions", "itertools", "functools", "decimal", "statistics"}
BLOCKED_NAMES = {"open", "exec", "eval", "compile", "__import__", "input", "globals", "locals", "getattr", "setattr", "delattr"}


def static_check(code: str) -> Optional[str]:
    try:
        tree = ast.parse(code)
    except SyntaxError as e:
        return f"syntax error: {e}"
    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            mods = [a.name.split(".")[0] for a in node.names] if isinstance(node, ast.Import) else [(node.module or "").split(".")[0]]
            bad = [m for m in mods if m not in ALLOWED_IMPORTS]
            if bad:
                return f"import not allowed: {bad}"
        if isinstance(node, ast.Name) and node.id in BLOCKED_NAMES:
            return f"name not allowed: {node.id}"
        if isinstance(node, ast.Attribute) and node.attr.startswith("__"):
            return f"dunder attribute not allowed: {node.attr}"
    if not any(isinstance(n, ast.FunctionDef) and n.name == "solve" for n in tree.body):
        return "no solve() function"
    return None


def run_solution(code: str, timeout: float = 5.0) -> tuple[Optional[Fraction], str]:
    err = static_check(code)
    if err:
        return None, err
    runner = code + "\n\nif __name__ == '__main__':\n    from fractions import Fraction as _F\n    _r = solve()\n    print(repr(_F(_r).limit_denominator(10**9) if isinstance(_r, float) else _F(_r)))\n"
    with tempfile.TemporaryDirectory() as td:
        path = f"{td}/solution.py"
        with open(path, "w") as f:
            f.write(runner)
        try:
            out = subprocess.run([sys.executable, "-I", path], cwd=td, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return None, "timeout"
    if out.returncode != 0:
        return None, out.stderr.strip().splitlines()[-1] if out.stderr.strip() else "runtime error"
    txt = out.stdout.strip()
    try:
        val = eval(txt, {"Fraction": Fraction})  # repr of a Fraction only
        return Fraction(val), ""
    except Exception as e:  # pragma: no cover
        return None, f"could not parse result {txt!r}: {e}"
