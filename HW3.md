# CS593 HW3: pallets/jinja#2069

Fix for [pallets/jinja#2069](https://github.com/pallets/jinja/issues/2069),
"`meta.find_undeclared_variables` returning variables set in if blocks as of
3.1.5". The work was done with an AI coding agent driven by the CS593 HW3
skills, and every step is traced in [`hw3/`](hw3/).

| | |
|---|---|
| Issue | https://github.com/pallets/jinja/issues/2069 |
| Base | tag `3.1.6` = `15206881c006c79667fe5154fe80c01c65410679` |
| Branch | `hw3/issue-2069` (contains the full upstream history up to the base) |
| Production change | `src/jinja2/idtracking.py` (`Symbols.branch_update`, `FrameSymbolVisitor.visit_If`) |
| Tests | `tests/test_issue_2069.py` (65 tests) |
| Report | [`hw3/report/report.pdf`](hw3/report/report.pdf) (source: `hw3/report/report.md`) |

**The bug:**

```python
from jinja2 import Environment, meta
src = """{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}
{% else %}{% set o = 3 %}{% endif %}{{ o }}"""
meta.find_undeclared_variables(Environment().parse(src))
# 3.1.6: {'c', 'o'}    fixed: {'c'}
```

**The fix, briefly:** symbol tracking treated every name stored in *any* branch
of an `if` as loaded from the context. It now analyses one symbol table per real
execution path (body, each `elif`, the `else` or the implicit empty `else`).
It keeps a name unloaded only if every path assigns it before reading it.
A read before the assignment still resolves the name, so #1253 stays fixed.

## Changes relative to the base

`git diff 15206881c006c79667fe5154fe80c01c65410679..HEAD --stat -- src CHANGES.rst tests`:

```
 CHANGES.rst              |  10 ++
 src/jinja2/idtracking.py |  21 +++-
 tests/test_issue_2069.py | 319 +++++++++++++++++++++++++++++++++++++++++++++++
 3 files changed, 346 insertions(+), 4 deletions(-)
```

Everything else on the branch is documentation and evidence: `HW3.md`, a
banner at the top of `README.md`, and `hw3/`.

Commits on top of the base (`git log --oneline 15206881..HEAD`):

| Commit | Content |
|---|---|
| `3737f88` | Add failing reproduction tests for #2069 (Part 1) |
| `c6ad423` | Save Part 1 checkpoint report (`hw3/checkpoints/part1.md`) |
| `9996fd1` | Add root-cause diagnosis (Part 2) |
| `eca01f9` | Record student acceptance of the diagnosis |
| `b7faa25` | **Fix** undeclared variables for names set in all if branches (source + changelog) |
| `72a866f` | Add validation tests and evidence (Part 3) |
| later | `HW3.md`, README banner, reflection report (Part 4) |

## 1. Set up

Tested with CPython 3.11 and [uv](https://docs.astral.sh/uv/). Plain `python -m venv` + `pip` works the same way.

```bash
git clone -b hw3/issue-2069 https://github.com/andres9403/jinja.git jinja-hw3
cd jinja-hw3
uv venv .venv --python 3.11            # or: python3.11 -m venv .venv
uv pip install -p .venv/bin/python -e . -r requirements/tests.txt
                                       # or: .venv/bin/pip install -e . -r requirements/tests.txt
.venv/bin/python -c "import jinja2; print(jinja2.__file__, jinja2.__version__)"
# expected: <clone>/src/jinja2/__init__.py 3.1.6
```

The test command is the one `tox.ini` uses: `pytest -v --tb=short`.

## 2. Reproduce the original failure

Put the production file back to the base version (the tests stay as they are), then run the issue tests:

```bash
git checkout 15206881c006c79667fe5154fe80c01c65410679 -- src/jinja2/idtracking.py
.venv/bin/python -m pytest -v --tb=short tests/test_issue_2069.py
# expected: 32 failed, 33 passed
```

These fail on the base, each at an `assert ... == ...` with exactly one extra
name: the one set on every path.

- The 4 `test_repro_*` tests (reporter example, minimal `if/else`, several `elif`s, block `set`).
- 14 `test_matrix[...]` cases and the same 14 `test_matrix_async[...]` cases: the 13 `pos-*` cases plus `mixed-tuple-partial`.

These still pass on the base:

- The 5 `test_control_*` tests.
- The `neg-*`, `same-*` and `prev-1253-*` matrix cases (sync and async).
- `test_1253_render_unchanged` and `test_all_branches_set_render`. Those check rendered output, which was already correct.

Restore the fix and rerun:

```bash
git checkout HEAD -- src/jinja2/idtracking.py
.venv/bin/python -m pytest -v --tb=short tests/test_issue_2069.py
# expected: 65 passed
```

To see only the reporter's example:

```bash
.venv/bin/python hw3/diag/repro_2069.py   # MATCH with the fix, MISMATCH on the base
```

## 3. Validation and regression tests

```bash
.venv/bin/python -m pytest -v --tb=short
# expected: 974 passed   (909 pre-existing tests, all passing as on the base, + 65 new)
```

The base 3.1.6 suite has 909 passed, 0 failed, 0 skipped
(`hw3/evidence/01-setup-baseline-suite.txt`). With the fix: 974 passed
(`hw3/evidence/32-fix-full-suite.txt`).

Optional linters (versions pinned by the project):

```bash
uvx ruff@0.8.4 check src/jinja2/idtracking.py tests/test_issue_2069.py
uvx ruff@0.8.4 format --check src/jinja2/idtracking.py tests/test_issue_2069.py
uv pip install -p .venv/bin/python -r requirements/typing.txt && .venv/bin/mypy
# expected: All checks passed! / 2 files already formatted / Success: no issues found in 25 source files
```

Optional runtime oracle and parity (see `hw3/agent-log.md`, Part 3 gates c and f).
These need an unpatched copy of the base outside the clone:

```bash
B=$(mktemp -d) && git archive 15206881c006c79667fe5154fe80c01c65410679 src | tar -x -C "$B"
PYTHONPATH="$B/src" .venv/bin/python hw3/diag/oracle_matrix.py "$B/base.json" | tail -1
.venv/bin/python hw3/diag/oracle_matrix.py "$B/patched.json" | tail -1
.venv/bin/python hw3/diag/parity.py "$B/base.json" "$B/patched.json" | tail -1
# expected: 0 disagreement(s) ... (twice), then: 9970 renders compared (sync + async), 0 differ
```

## 4. What is in `hw3/`

| Path | Content |
|---|---|
| `hw3/context.md` | Task parameters (issue, base, branch, test command, target) |
| `hw3/agent-log.md` | Chronological agent log: actions, observations, hypotheses (with refuted ones), missteps, student prompts, root-cause section |
| `hw3/checkpoints/` | Checkpoint reports saved by the student |
| `hw3/evidence/01-07` | Part 1: baseline suite, red tests, 3.1.4 oracle, symbol and codegen dumps |
| `hw3/evidence/20-23` | Part 2: predictions, `branch_update` trace, history, replay of the pre-#1253 algorithm |
| `hw3/evidence/30-36` | Part 3: green tests, non-vacuity, full suite, oracle (including the failed first attempt), parity, lint |
| `hw3/diag/` | Diagnostic scripts that produced the evidence (no production code) |
| `hw3/report/` | Reflection report (`report.md` and `report.pdf`) and its `screenshots/` |
| `hw3/comparison/` | Run 1 vs run 2 comparison: pre-registered `rubric.md`, `comparison.md`, `scripts/` |
| `hw3/evidence/60-64` | Comparison: blinding audit, cross-test grid, coverage union, static checks, render probe |

## 5. Tooling

The agent was driven by the skills in
[andres9403/cs593_hw3-skills](https://github.com/andres9403/cs593_hw3-skills):

| Part | Skill |
|---|---|
| 1. Explore and reproduce | `cs593-hw3-reproduce` |
| 2. Root cause | `cs593-hw3-root-cause` |
| 3. Fix and validate | `cs593-hw3-fix-validate` |
| 4. Submission and report | `cs593-hw3-submit-report` |
| All parts | `cs593-hw3-conventions` (integrity limits, log protocol) |

Integrity: no upstream fix, PR, or later version of the affected source was
consulted. History was read only up to the base commit. The 3.1.4 release was
used only as a behavioural oracle, in a separate environment.

## 6. Run 1 vs Run 2

The fix on this branch is **run 1**: one agent, the manual phase skills, and
student checkpoints. **Run 2** solved the same issue again from the same base,
blind to run 1, in an adversarial loop: an author agent, a separate reviewer
agent, and human gates (`gh-pr-pipeline --profile cs593-hw3`). Its result is
branch `hw3/issue-2069-loop` at `d99b37e`, open as PR
[andres9403/jinja#1](https://github.com/andres9403/jinja/pull/1) against
`hw3/base-3.1.6`. The full comparison, filled in from the rubric pre-registered
in `ada07c8`, is [`hw3/comparison/comparison.md`](hw3/comparison/comparison.md).

Cross-test grid. Each run's production diff was applied to a clean `15206881`
checkout and run against each test set:

| source \ tests | run 1 tests (65) | run 2 tests (65) | pre-existing suite |
|---|---|---|---|
| base 3.1.6 | 32 failed, 33 passed | 23 failed, 42 passed | 909 passed |
| run 1 fix (this branch) | 65 passed | **14 failed**, 51 passed | 909 passed |
| run 2 fix (PR #1) | 65 passed | 65 passed | 909 passed |

The 14 failures are a real defect in run 1's fix. Take a template where a
nested scope reads a variable before every `if` branch assigns it, for example
`{% if a %}{% with %}{{ x }}{% endwith %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}`
with `x='ctx'`. It renders `'ctx1'` on 3.1.4, 3.1.5, 3.1.6 and run 2's fix. With run 1's fix it
renders `'1'`, and it raises under `StrictUndefined`
(`hw3/evidence/64-compare-cross-probe.txt`). The nested scope can be a loop,
filter, block `set`, macro, `with` or `call`. Section 3's parity check (9,970 renders,
0 differ) did not include these shapes. Run 2's reviewer flagged this gap during
its root-cause phase, so run 2's fix tracks reads in nested scopes.

Reproduce the grid, the coverage union and the render probe from a fresh clone.
This needs `uv`, and network access for PyPI 3.1.4/3.1.5, which are used only as oracles:

```bash
git clone https://github.com/andres9403/jinja.git jinja-hw3 && cd jinja-hw3
git checkout hw3/issue-2069
git fetch origin hw3/issue-2069-loop          # run 2's head d99b37e
hw3/comparison/scripts/run_grid.sh /tmp/hw3-grid --oracle
# expected (61): [r1 x run2] 14 failed, 51 passed; every other fix cell all passed; 909 passed x3
# expected (62): r1 render diffs vs base: default 8, strict 8; r2: default 0, strict 0
```

The output files match `hw3/evidence/61-64-compare-*.txt`, apart from scratch
paths and timings. The blinding audit (`60`) also reads the run-2 agent
transcripts, which exist only on the student's machine:
`hw3/comparison/scripts/blinding_audit.sh`.

