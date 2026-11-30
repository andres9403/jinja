"""Part 3 gate d: non-vacuity of the tests against the fix.

1. Full revert: copy the candidate's `src/`, `tests/` and `pyproject.toml`
   into a disposable directory, replace only `src/jinja2/idtracking.py` with
   its `base_sha` version (the fix's only source change), check that this is
   the only difference, and run the issue's tests there with PYTHONPATH set
   to the copy (the imported path is printed). The working tree is never
   touched; nothing is checked out.
2. Component ablation: in the candidate, disable only the nested-scope part
   (`FrameSymbolVisitor._note_nested_loads` -> no-op) and run the same tests.

Expected: with the full revert, the reproductions and the positive matrix
cases fail, while every control, near-miss and render case passes. With the
ablation, only cases that depend on reads inside nested scopes fail.

Run from the clone root: `uv run --no-sync python hw3/diag/fix_nonvacuity.py`
"""

import filecmp
import os
import shutil
import subprocess
import sys
from pathlib import Path

BASE_SHA = "15206881c006c79667fe5154fe80c01c65410679"
CLONE = Path.cwd()
TMP = Path("/tmp/hw3-2069-nonvacuity")
TEST = "tests/test_issue_2069.py"


def run(cmd, cwd, env=None):
    proc = subprocess.run(cmd, cwd=cwd, env=env, capture_output=True, text=True)
    return proc.returncode, proc.stdout + proc.stderr


def summarize(output):
    failed = [
        ln.split("FAILED ", 1)[1].split(" - ")[0]
        for ln in output.splitlines()
        if ln.startswith("FAILED ")
    ]
    groups = {}
    for test in failed:
        name = test.split("::", 1)[1]
        key = name.split("[", 1)[0]
        if "[" in name and key == "test_matrix_meta":
            key += "[" + name.split("[", 1)[1].split("-", 1)[0] + "-*]"
        groups[key] = groups.get(key, 0) + 1
    return failed, groups


def section(title):
    print()
    print("=" * 78)
    print(title)


# --- 1. full revert in a disposable copy -----------------------------------
if TMP.exists():
    shutil.rmtree(TMP)
ignore = shutil.ignore_patterns("__pycache__", "*.pyc")
shutil.copytree(CLONE / "src", TMP / "src", ignore=ignore)
shutil.copytree(CLONE / "tests", TMP / "tests", ignore=ignore)
shutil.copy2(CLONE / "pyproject.toml", TMP / "pyproject.toml")
base = subprocess.run(
    ["git", "show", f"{BASE_SHA}:src/jinja2/idtracking.py"],
    cwd=CLONE,
    capture_output=True,
    check=True,
).stdout
(TMP / "src/jinja2/idtracking.py").write_bytes(base)

section("1. Full revert of the fix in " + str(TMP))
diff = filecmp.dircmp(CLONE / "src/jinja2", TMP / "src/jinja2", ignore=["__pycache__"])
print("files differing from the candidate src/jinja2:", diff.diff_files)
print("only in candidate:", diff.left_only, "only in copy:", diff.right_only)
env = dict(os.environ, PYTHONPATH=str(TMP / "src"))
_, out = run([sys.executable, "-c", "import jinja2; print(jinja2.__file__)"], TMP, env)
print("imported in copy:", out.strip())
code, out = run(
    [
        sys.executable,
        "-m",
        "pytest",
        "-p",
        "no:cacheprovider",
        "-q",
        "-rf",
        "--tb=line",
        TEST,
    ],
    TMP,
    env,
)
print(out.rstrip())
failed, groups = summarize(out)
print("failed by group:", groups)

# --- 2. component ablation in the candidate --------------------------------
section("2. Candidate with only _note_nested_loads disabled (in-process)")
driver = (
    "import sys, pytest, jinja2\n"
    "from jinja2 import idtracking\n"
    "print('imported:', jinja2.__file__)\n"
    "idtracking.FrameSymbolVisitor._note_nested_loads = lambda self, node: None\n"
    f"sys.exit(pytest.main(['-p', 'no:cacheprovider', '-q', '-rf', '--tb=line', "
    f"'{TEST}']))\n"
)
code, out = run([sys.executable, "-c", driver], CLONE)
print(out.rstrip())
failed, groups = summarize(out)
print("failed by group:", groups)
