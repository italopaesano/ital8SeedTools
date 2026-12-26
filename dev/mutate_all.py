"""Breaks the code by itself, everywhere, one small change at a time, and lists the changes that no test notices.

Usage, inside `nix develop`: python dev/mutate_all.py FILE_OR_FOLDER... [--sample N]
For every change it runs only the tests that go through that line, the quickest first. What survives is either a hole in
the tests, or a change that makes no difference: a person has to look at it.
"""

import argparse
import ast
import json
import os
import random
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as xml
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "src" / "ital8_seed_tools"
COPIED = ("src", "tests", "vectors", "docs", "dev", "pyproject.toml", "SPEC.md", "HOW-TO-VERIFY.md")
COMPARE = {ast.Lt: ast.LtE, ast.LtE: ast.Lt, ast.Gt: ast.GtE, ast.GtE: ast.Gt, ast.Eq: ast.NotEq, ast.NotEq: ast.Eq, ast.In: ast.NotIn, ast.NotIn: ast.In,
           ast.Is: ast.IsNot, ast.IsNot: ast.Is}
COMPUTE = {ast.Add: ast.Sub, ast.Sub: ast.Add, ast.Mult: ast.FloorDiv, ast.FloorDiv: ast.Mult, ast.Mod: ast.Mult, ast.Pow: ast.Mult, ast.LShift: ast.RShift,
           ast.RShift: ast.LShift, ast.BitAnd: ast.BitOr, ast.BitOr: ast.BitAnd, ast.BitXor: ast.BitOr}


def changes(tree: ast.Module):
    """Pairs (node, its replacement as text). Texts for people, annotations and imports are left alone."""
    skipped = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.Module)) and ast.get_docstring(node):
            skipped.add(node.body[0].value)
        for name in ("annotation", "returns"):
            if inner := getattr(node, name, None):
                skipped |= set(ast.walk(inner))
        if isinstance(node, ast.JoinedStr):
            skipped |= set(ast.walk(node))
        if isinstance(node, ast.Raise) and isinstance(node.exc, ast.Call) and getattr(node.exc.func, "id", "") in ("ValueError", "RuntimeError", "AssertionError"):
            skipped |= {argument for argument in node.exc.args if isinstance(argument, ast.Constant)}  # said to programmers only
    for node in ast.walk(tree):
        if node in skipped:
            continue
        if isinstance(node, ast.Compare) and type(node.ops[0]) in COMPARE:
            yield node, ast.unparse(ast.Compare(node.left, [COMPARE[type(node.ops[0])](), *node.ops[1:]], node.comparators))
        elif isinstance(node, ast.BoolOp):
            yield node, ast.unparse(ast.BoolOp(ast.Or() if isinstance(node.op, ast.And) else ast.And(), node.values))
        elif isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            yield node, ast.unparse(node.operand)
        elif isinstance(node, ast.BinOp) and type(node.op) in COMPUTE:
            yield node, ast.unparse(ast.BinOp(node.left, COMPUTE[type(node.op)](), node.right))
        elif isinstance(node, ast.Constant) and isinstance(node.value, bool):
            yield node, repr(not node.value)
        elif isinstance(node, ast.Constant) and isinstance(node.value, int):
            yield node, repr(node.value + 1)
        elif isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)) and node.value:
            yield node, repr(node.value[:-1] + ("~" if isinstance(node.value, str) else b"~"))
        elif isinstance(node, ast.Return) and node.value and not isinstance(node.value, ast.Constant):
            yield node, "return None"
        elif isinstance(node, (ast.Raise, ast.Assign, ast.AugAssign, ast.Delete)) or isinstance(node, ast.Expr) and isinstance(node.value, ast.Call):
            yield node, "pass"


def with_change(source: str, node: ast.AST, new: str) -> str:
    lines = source.encode().splitlines(keepends=True)
    start = sum(map(len, lines[:node.lineno - 1])) + node.col_offset
    end = sum(map(len, lines[:node.end_lineno - 1])) + node.end_col_offset
    data = source.encode()
    return (data[:start] + (f"({new})" if isinstance(node, ast.expr) else new).encode() + data[end:]).decode()


def which_tests(folder: Path) -> tuple[dict[tuple[str, int], set[str]], dict[str, float]]:
    """The tests that go through each line, and how long each one takes."""
    settings, start = folder / "coverage", folder / "start"
    settings.write_text(f"[run]\nsource_pkgs = ital8_seed_tools\ndynamic_context = test_function\nparallel = True\nsigterm = True\ndata_file = {folder}/data/c\n")
    (folder / "data").mkdir()
    start.mkdir()
    (start / "sitecustomize.py").write_text("try:\n    import coverage; coverage.process_startup()\nexcept ImportError:\n    pass\n")
    env = {**os.environ, "COVERAGE_PROCESS_START": str(settings), "PYTHONPATH": f"{start}:{ROOT / 'src'}"}
    run = lambda *command, **options: subprocess.run([sys.executable, "-m", *command], cwd=ROOT, capture_output=True, text=True, **options)
    run("pytest", "-q", "-n", "14", "-p", "no:randomly", "-p", "no:cacheprovider", "-W", "ignore", f"--junit-xml={folder / 'times.xml'}", "tests", env=env)
    run("coverage", "combine", f"--rcfile={settings}", str(folder / "data"))
    run("coverage", "json", f"--rcfile={settings}", "--show-contexts", "-o", str(folder / "lines.json"))
    times: dict[str, float] = defaultdict(float)
    for case in xml.parse(folder / "times.xml").iter("testcase"):
        times[f"{case.get('classname')}.{case.get('name').partition('[')[0]}"] += float(case.get("time"))
    lines: dict[tuple[str, int], set[str]] = defaultdict(set)
    for path, found in json.loads((folder / "lines.json").read_text())["files"].items():
        everybody = {context for contexts in found["contexts"].values() for context in contexts if context}
        for line, contexts in found["contexts"].items():
            # Done when the module is imported, or by a command in another process: whoever uses the file may notice.
            named = {context for context in contexts if context} or everybody | ({"test_cli"} if "/cli/" in path else set())
            lines[str((ROOT / path).resolve()), int(line)] |= named
    return lines, times


def noticed(change: tuple[Path, ast.AST, str], tests: list[str], slow: float) -> str:
    path, node, new = change
    with tempfile.TemporaryDirectory(prefix="mutazione-") as place:
        folder = Path(place)
        for name in COPIED:
            (shutil.copytree if (ROOT / name).is_dir() else shutil.copy)(ROOT / name, folder / name)
        target = folder / path.relative_to(ROOT)
        try:
            target.write_text(with_change(target.read_text("utf-8"), node, new), "utf-8")
            ast.parse(target.read_text("utf-8"))
        except SyntaxError:
            return "not valid"
        env = {**os.environ, "PYTHONPATH": str(folder / "src"), "HOME": place, "I8ST_DEEP": ""}
        try:
            run = subprocess.run([sys.executable, "-m", "pytest", "-x", "-q", "-p", "no:randomly", "-p", "no:cacheprovider", "-W", "ignore", *tests],
                                 cwd=folder, env=env, capture_output=True, timeout=max(60, slow * 6))
        except subprocess.TimeoutExpired:
            return "noticed"  # it never ends: somebody would see it
        return "SURVIVED" if run.returncode == 0 else "noticed"


def main() -> None:
    arguments = argparse.ArgumentParser(description=__doc__)
    arguments.add_argument("places", nargs="+")
    arguments.add_argument("--sample", type=int, help="only this many changes, chosen at random")
    options = arguments.parse_args()
    files = sorted(path for place in options.places for path in ([PACKAGE / place] if place.endswith(".py") else (PACKAGE / place).rglob("*.py")))
    with tempfile.TemporaryDirectory(prefix="copertura-") as place:
        lines, times = which_tests(Path(place))
    work, untested = [], []
    for path in files:
        for node, new in changes(ast.parse(path.read_text("utf-8"))):
            found = {test for line in range(node.lineno, node.end_lineno + 1) for test in lines.get((str(path), line), ())}
            (work if found else untested).append(((path, node, new), sorted(found, key=lambda test: times.get(test, 9))))
    if options.sample:
        work = random.Random(1).sample(work, min(options.sample, len(work)))

    def attempt(item):
        change, tests = item
        chosen = tests[:90]
        # pytest wants `file::name`, coverage gives `module.name`.
        names = [f"tests/{module.rpartition('.')[2] or name}.py" + (f"::{name}" if module else "") for module, _, name in (test.rpartition(".") for test in chosen)]
        return change, noticed(change, names, sum(times.get(test, 9) for test in chosen))

    with ThreadPoolExecutor(int(os.environ.get("INSIEME") or 14)) as pool:
        outcomes = list(pool.map(attempt, work))
    print(f"{len(work)} changes to try", file=sys.stderr)
    show = lambda path, node, new: f"{path.relative_to(PACKAGE)}:{node.lineno}  {' '.join(ast.unparse(node).split())[:90]}  ->  {' '.join(new.split())[:90]}"
    for change, outcome in outcomes:
        if outcome == "SURVIVED":
            print("SURVIVED ", show(*change))
    for change, _ in untested:
        print("NO TEST  ", show(*change))
    counted = [outcome for _, outcome in outcomes if outcome != "not valid"]
    print(f"{counted.count('noticed')} noticed of {len(counted)}; {len(untested)} on lines that no test goes through")


if __name__ == "__main__":
    main()
