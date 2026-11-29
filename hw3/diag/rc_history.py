"""Capture the history evidence for Part 2 (root cause).

Only history up to and including base_sha is read (integrity limit 3): the
suspect commit is checked to be an ancestor of base_sha before it is shown.
Run from the clone root: `uv run --no-sync python hw3/diag/rc_history.py`.
"""

import subprocess

BASE_SHA = "15206881c006c79667fe5154fe80c01c65410679"
SUSPECT = "66587ce989e5a478e0bb165371fa2b9d42b7040f"

COMMANDS = [
    [
        "git",
        "log",
        "--format=%h %ad %s",
        "--date=short",
        BASE_SHA,
        "--",
        "src/jinja2/idtracking.py",
    ],
    ["git", "blame", "-L", "123,145", BASE_SHA, "--", "src/jinja2/idtracking.py"],
    ["git", "blame", "-L", "252,268", BASE_SHA, "--", "src/jinja2/idtracking.py"],
    ["git", "blame", "-L", "753,760", BASE_SHA, "--", "tests/test_regression.py"],
    ["git", "merge-base", "--is-ancestor", SUSPECT, BASE_SHA],
    [
        "git",
        "show",
        "--stat",
        "--format=commit %H%nDate: %ad%nCommit: %cd%n%n%B",
        SUSPECT,
    ],
    ["git", "show", "--format=", SUSPECT, "--", "src/jinja2/idtracking.py"],
    ["git", "show", "--format=", SUSPECT, "--", "tests/test_regression.py"],
    # The pre-change branch_update, as it was in the parent of the suspect commit.
    ["git", "show", f"{SUSPECT}~1:src/jinja2/idtracking.py"],
]

for cmd in COMMANDS:
    print("$ " + " ".join(cmd))
    proc = subprocess.run(cmd, capture_output=True, text=True)
    out = proc.stdout
    if cmd[1] == "show" and cmd[2].endswith(":src/jinja2/idtracking.py"):
        # Keep only Symbols.branch_update and FrameSymbolVisitor.visit_If.
        lines = out.splitlines()
        keep = []
        for start_marker in ("    def branch_update", "    def visit_If"):
            start = next(
                i for i, line in enumerate(lines) if line.startswith(start_marker)
            )
            end = start + 1
            while end < len(lines) and not lines[end].startswith("    def "):
                end += 1
            keep.append(f"# lines {start + 1}-{end}")
            keep.extend(lines[start:end])
        out = "\n".join(keep) + "\n"
    print(out, end="")
    if proc.stderr:
        print(proc.stderr, end="")
    print(f"[exit {proc.returncode}]")
    print()
