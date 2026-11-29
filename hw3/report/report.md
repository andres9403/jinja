---
title: "CS593 HW3: Fixing pallets/jinja#2069 with an AI coding agent"
subtitle: "meta.find_undeclared_variables reports variables set in every if branch"
author: "TODO(student): name"
date: "TODO(student): submission date"
geometry: margin=2.2cm
fontsize: 10.5pt
colorlinks: true
---

Repository: `https://github.com/andres9403/jinja`, branch `hw3/issue-2069`.
Base: tag `3.1.6` = `15206881c006`. Reproduction instructions: `HW3.md`.
All claims below cite the agent log (`hw3/agent-log.md`, entries prefixed
`[Part N]`), an evidence file (`hw3/evidence/NN-*.txt`), or a commit.

# 1. Repository understanding and bug reproduction

## The bug

`jinja2.meta.find_undeclared_variables(ast)` is documented to return "all
variables in the AST that will be looked up from the context at runtime".
Issue #2069 reports that on 3.1.5+ it also returns a variable assigned with
`{% set %}` in the `if`, `elif` and `else` branches and read only after
`endif`. On the 3.1.6 base the reporter's example returns
`['control', 'output']` instead of `['control']`
(`07-repro-reporter-example.txt`).

![Reporter example printing MISMATCH on the base](screenshots/01-reporter-mismatch.png)
The reporter's example run against the unmodified 3.1.6 clone prints the wrong set.

## Setup and baseline

The agent fetched tag `3.1.6` from `upstream`; it was not present locally, and
the fork's `main` is newer, so the agent did not read it. It branched
`hw3/issue-2069` from the tag and created `.venv` following `tox.ini` and the CI
workflow. It checked that `jinja2` is imported from the clone and reports
version 3.1.6. The full suite passed with 909 tests, 0 failed, 0 skipped
(`01-setup-baseline-suite.txt`; log "[Part 1] Environment + baseline suite").

## Component map

The agent started at the target and followed real calls (log "[Part 1] Component map"):

| File / function | Role | Relevance |
|---|---|---|
| `meta.py::find_undeclared_variables` | runs `TrackingCodeGenerator` over the AST | entry point |
| `meta.py::TrackingCodeGenerator.enter_frame` | collects every `"resolve"` load of each frame | result = set of resolve loads |
| `compiler.py::CodeGenerator.enter_frame` (L584) | emits `l_0_x = resolve('x')` from the same loads | **shared** with runtime rendering |
| `idtracking.py::Symbols` | per-frame `refs` / `loads` / `stores` | symbol table |
| `idtracking.py::FrameSymbolVisitor.visit_If` (L252) | visits each branch on a copy, then merges | where branches are merged |
| `idtracking.py::Symbols.branch_update` (L123) | decides the load action of branch-stored names | suspected decision point |
| `parser.py::parse_if` | `elif` becomes a nested `If` in `If.elif_` | representation detail |
| `tests/test_api.py::TestMeta`, `tests/test_regression.py` (#1253 test) | existing coverage | neighbours to keep green |

![Component map in the agent log](screenshots/02-component-map.png)
The agent's map, built by following imports and calls from the target.

## Exploration and contract

Before running anything, the agent wrote the expected behaviour from the
docstring: a name assigned on every path before it is read should not be
reported, while a name that some path can read first should be. It also
recorded that the generated code's `resolve('o')` could support a stricter
reading (log "[Part 1] Read the issue"). It then compiled the templates to
settle that question (`05-explore-codegen.txt`):

- For `if/else`, `render(c=False, o='CTX')` gives `'2'`: the context value is never visible.
- For `if` without `else`, the same render gives `'CTX'`.

That split became the boundary between reproduction tests and controls.

The agent also dumped the symbol tables (`04-explore-symbols.txt`). Its first
assumption was that `elif` is required, because the reporter's example uses
one. A plain `if/else` already triggered the bug, which **refuted** that
assumption before any test was written (log "[Part 1] Reporter example and
intermediate values").

An oracle run with jinja2 3.1.4 in a scratch environment
(`03-repro-oracle.txt`) showed three things:

- The reporter's three-branch case is a genuine 3.1.4 to 3.1.5 regression.
- The plain `if/else` case was already wrong in 3.1.4.
- 3.1.4 returns `[]` for the #1253 template, which is wrong, so 3.1.4 is not ground truth.

## Reproduction tests

The tests are in `tests/test_issue_2069.py`, use the project's `env` fixture,
and assert exact set equality.

- **Reproductions:** 4 tests (reporter example, minimal `if/else`, several `elif`s, block `set`). All fail at the assertion with exactly one extra name.
- **Controls:** 5 tests (no `else`, `if/elif` without `else`, a branch without `set`, #1253 read-before-set, read before the `if`). All pass on the base.

Result: 4 failed, 5 passed (`02-repro-red-on-base.txt`, commit `3737f88`).

![Red test run on the base](screenshots/03-red-tests-base.png)
Four reproduction tests fail at their assertions on 3.1.6, and the five controls pass.

# 2. Bug localization and root cause

## Hypotheses

| ID | Hypothesis | Verdict | Evidence |
|---|---|---|---|
| H1 | The filter in `meta.py` is too broad | REFUTED: the symbol table already holds `('resolve','o')`, and real codegen emits `resolve('o')` | `04`, `05` |
| H2 | The nested `elif` representation is required | REFUTED: plain `if/else` triggers it | `04` |
| H3 | `branch_update` marks every name stored in any branch as `RESOLVE` | CONFIRMED: merged load `undefined` becomes `resolve`, identically for `if_only` and `if_else` | `21` |
| H4 | `66587ce` dropped the "all branches" shortcut because the last-wins merge lost a read-before-set (#1253) | CONFIRMED: replaying the pre-`66587ce` function on 3.1.6 reproduces 3.1.4 exactly, including #1253's `UndefinedError` | `23` |
| H5 | Since `cde2a54` (2017), an always-present empty `elif` pseudo-branch made plain `if/else` unfixable by the old counter | CONFIRMED | `21`, `22`, `23` |
| H6 | Per-branch loads alone can tell read-before-set from set-first | REFUTED: the `elif` branch carries `resolve` because it is analysed as an `if` without `else` | `21` |

![Hypothesis table including refuted entries](screenshots/04-hypotheses.png)
The hypothesis list from the log, including the three refuted hypotheses.

## Mechanism

The faulty decision is in `src/jinja2/idtracking.py:123-145` (`Symbols.branch_update`),
fed by `FrameSymbolVisitor.visit_If` (`:252-268`).

1. Each `if` branch is visited on a copy of the frame's symbols, and the copies are merged.
2. For every name stored in **any** branch and not already stored in the frame, `branch_update` unconditionally sets the frame-level load to `VAR_LOAD_RESOLVE`. It never checks whether every path assigns the name first.
3. `CodeGenerator` turns that into `resolve('o')`, and `meta.TrackingCodeGenerator` reports it.
4. Two details make a naive fix wrong:
   - The merge `self.loads.update(...)` is last-branch-wins, so it hides a read-before-set in an earlier branch.
   - An `elif` is analysed as a standalone `if` without the outer `else`.

![Good vs. bad intermediate state](screenshots/05-trace-good-vs-bad.png)
The instrumented `branch_update` trace (`21`) shows `undefined` turned into `resolve` for `if_else`, and an unchanged `undefined` for a straight-line `set`.

## History (up to the base only)

`git log -L`, `git blame` and `git show` were used on ancestors of `15206881`
only (`22-rootcause-history.txt`):

- `cde2a54` (2017) changed `branch_update([body, else])` to `[body, elif, else]`.
- `66587ce` (fix for #1253, released in 3.1.5) replaced the per-name branch counter with an unconditional resolve.

Restoring the old counter would reopen #1253 (`23`).

![History of branch_update](screenshots/06-history.png)
Blame of `branch_update` and the `cde2a54` diff, both from before the base.

## Predictions

The agent wrote 5 new failing inputs and 5 near-misses before running them,
and all 10 held (`20-rootcause-predictions.txt`):

- **Failing:** inside `for`, nested `if/else`, tuple `set`, never read, inside a macro.
- **Near-misses:** set before the `if`, read in a branch before its `set`, read in an `elif` test, `if/elif` without `else`, outer alias.

Blast radius: sync and async codegen both emit the redundant `resolve('o')`,
but the output is unaffected.

## Agent missteps and guidance in Parts 1-2

- **Incorrect assumption:** that `elif` is needed (H2). One probe corrected it.
- **Missing tag:** `git log 3.1.4..3.1.6` failed because tag 3.1.4 was not fetched.
- **Syntax error:** a `SyntaxError` in a diagnostic script (backslash inside an f-string expression).
- **Irrelevant code:** none recorded. `compiler.find_undeclared` was considered and found unrelated, because it uses a separate visitor.
- **Student guidance:** the student invoked each skill without extra hints and answered the checkpoint with "accept diagnosis" (log "[Part 2] Checkpoint decision").

# 3. Patch and validation

## The patch

Commit `b7faa25` changes `src/jinja2/idtracking.py` (+17/-4) and `CHANGES.rst` (+10):

```python
# FrameSymbolVisitor.visit_If: one symbol table per real execution path
branch_symbols = [inner_visit(node.body)]
for elif_ in node.elif_:
    branch_symbols.append(inner_visit([elif_.test, *elif_.body]))
branch_symbols.append(inner_visit(node.else_ or ()))
self.symbols.branch_update(branch_symbols)

# Symbols.branch_update: keep undefined only if every path assigns first
if all(
    name in sym.stores
    and sym.loads.get(target) == (VAR_LOAD_UNDEFINED, None)
    for sym in branch_symbols
):
    self.loads[target] = (VAR_LOAD_UNDEFINED, None)
    continue
```

This fixes the mechanism, not just the example:

- Paths now mirror `CodeGenerator.visit_If`: the `else` counts as a path even when it is implicit, and an `elif` is no longer judged without the outer `else`.
- The decision is made per path, before the lossy merge.
- A read before the assignment in any branch, a partial nested `if`, or a read in an `if`/`elif` test leaves `resolve` in that branch's copy, so the name keeps `resolve`.

Two alternative designs were rejected in the log ("[Part 3] Design plan"):

- **Restore the old counter:** reopens #1253.
- **Filter in `meta.py`:** would mask the symptom without fixing the cause.

![The production diff](screenshots/07-diff.png)
`git show b7faa25`: the whole production change.

## How it was refined

- The first draft indexed `sym.loads.get(target)[0]`, which is fragile and not type-safe. It was replaced before any validation gate ran (log "[Part 3] Implementation (Attempt 1)").
- The patch itself did not fail any gate. One gate failure came from the validation tooling (below).

## Before/after

| Test group | 3.1.6 | Patched |
|---|---|---|
| `test_repro_*` (4) | FAIL | PASS |
| matrix `pos-*` (13) + `mixed-tuple-partial`, sync and async (28) | FAIL | PASS |
| `test_control_*` (5) | PASS | PASS |
| matrix `neg-*`, `same-*`, `prev-1253` (13), sync and async (26) | PASS | PASS |
| `test_1253_render_unchanged`, `test_all_branches_set_render` | PASS | PASS |
| **`tests/test_issue_2069.py`** | **32 failed, 33 passed** | **65 passed** |
| **Full suite** | **909 passed** | **974 passed** |

Sources: `02`, `30`, `31` (full-revert variant), `32`, `40-submit-fresh-clone-verify.txt`.

![Green tests after the fix](screenshots/08-green-tests.png)
The same unchanged reproduction tests pass with the fix (`30`).

## Expected-behaviour matrix and independent oracle

The matrix has 27 cases, each run sync and async. They cover:

- **Positive shapes:** `for`, macro, `with`, block, nested `if`/`elif`, tuple, mixed `set` forms, sequential `if`s.
- **Near-misses:** read-before-set in `else`/`elif`, reads in tests, nested `if` without `else`, a `set` inside a `for` scope.
- **Unchanged neighbours:** alias, parameter, loop target, namespace.
- **The #1253 scenario.**

Every expectation was written with a reason before running, and all 65 tests
passed on the first run.

The oracle (`hw3/diag/oracle_matrix.py`) runs on the **unpatched** base runtime
and derives the undeclared names from rendering alone. A name is undeclared if
it is never assigned, or if providing it in the context can change the output.

- **First attempt:** 4 disagreements. The oracle called the macro name `m` undeclared because `{% macro m %}` is not a `Name(store)` node.
- **Resolution:** the oracle was at fault, not the expectations, so the oracle was fixed (`33-fix-oracle-attempt1-oracle-bug.txt`). Its first fix also used a wrong attribute for `Import`, which the agent caught on re-reading.
- **Rerun:** 0 disagreements on 66 cases, on both runtimes (`33`, `34`).

![Oracle disagreement and correction](screenshots/09-oracle-attempt.png)
A failed validation attempt: the oracle disagreed, and the agent showed the oracle (not the expectation) was wrong before rerunning.

## Non-vacuity

The fix was reverted only in disposable copies, never in the candidate tree (`31-fix-nonvacuity.txt`):

| Variant | Result |
|---|---|
| Full revert | 32 tests fail, all of them reproduction or positive cases; no near-miss fails |
| Only the `visit_If` change | the same 32 fail |
| Only the `branch_update` change | the same 32 fail (the empty `elif` pseudo-branch still blocks it) |
| No read-before-set guard | 16 near-miss and #1253 tests fail, including the original `test_regression.py` #1253 test |

So both halves of the fix are necessary, and the guard is what keeps #1253 closed.

While doing this, the agent found it had mislabeled one case as negative and renamed it
`mixed-tuple-partial`. Only the label changed; the expectation did not.

![Non-vacuity runs](screenshots/10-nonvacuity.png)
Reverting either half of the fix, or the guard, turns the corresponding tests red.

## Regression suite and parity

- **Full suite:** 974 passed. The 909 pre-existing tests have the same per-test outcomes as on the base (`32`).
- **Lint and types:** ruff 0.8.4 and mypy 1.14 are clean, the same as on the base (`36`).
- **Rendering parity:** 9,970 base-vs-patched renders, sync and async, 0 differ.
- **Generated code:** it only drops `resolve('o')` where `o` is assigned on every path (`35`).
- **Fresh clone:** every `HW3.md` command was re-verified in a fresh clone (`40`).

![Full-suite summary](screenshots/11-full-suite.png)
The full regression suite: 974 passed.

## Remaining limitations

These are from the log, "[Part 3] Self-review":

1. For hand-built ASTs, an `elif` node's own `elif_`/`else_` is now ignored by symbol analysis, as the compiler already ignores it.
2. A name assigned in every branch *and* defined in an outer scope keeps a redundant `ALIAS` load. This is unchanged and not reported.
3. Custom `Context` subclasses see fewer `resolve_or_missing` calls. Output is unchanged.
4. The scope includes the plain `if/else` case, which was already wrong before 3.1.5. This was the default the student accepted.
5. The oracle is strong evidence on the chosen inputs, not a proof.

# 4. Reflection on agent performance

**What the agent did well (from the log):**

- It wrote the contract down before running code, and it used rendering to settle what "looked up from the context" means.
- It treated 3.1.4 as an oracle rather than ground truth, and it found that 3.1.4 itself mishandles #1253.
- It replayed the historical algorithm to *test* the history explanation instead of just reading the diff (H4).
- It wrote its predictions and expectations before executing them.
- It ran non-vacuity checks per half of the fix, which showed that both changes are necessary.

**Where it struggled:**

- An early assumption that `elif` is required (H2).
- An incomplete oracle (macro names) and a wrong attribute in the oracle fix.
- The same f-string `SyntaxError` twice, in Part 2 and in Part 3.
- A mislabeled test case.
- A fragile first draft of the patch.

All of these were caught by execution or by re-reading, and all are logged.

**Premature success claims:** none were recorded. The agent never claimed the
bug fixed before Part 3's gate passed. The decision most open to scrutiny is
attributing the oracle disagreement to the oracle rather than to the patch.
The justification is that `m` is a macro defined by the template itself, so
it can never come from the context. TODO(student): state whether you agree.

**Student interventions** (quoted from the log):

- `/cs593-hw3-reproduce https://github.com/pallets/jinja/issues/2069 base 3.1.6 repo at ~/jinja`
- `/cs593-hw3-root-cause`
- "accept diagnosis"
- `/cs593-hw3-fix-validate`
- `/cs593-hw3-submit-report`

The student also committed `hw3/checkpoints/part1.md` (`c6ad423`). There were
no technical hints or corrections.

**Human effort estimate:** TODO(student). The log shows five prompts and one
scope decision, which was accepted by default. Add your own time spent
reviewing checkpoints and capturing screenshots.

**What this suggests about agents maintaining unfamiliar code:** TODO(student),
your own judgment. Points from this run you may want to weigh:

- The skill-enforced evidence trail made errors visible.
- The fix was small, but justifying it took most of the work.
- An independent oracle can itself be wrong.

![Screenshots of student prompts / checkpoints](screenshots/12-interventions.png)
The checkpoint exchange where the student accepted the diagnosis.

# 5. Single agent vs adversarial loop

After submission, the same issue was solved a second time from the same base:

- **Run 2** used the adversarial loop (`gh-pr-pipeline --profile cs593-hw3`).
- **Authors.** A Claude author agent ran the three phase skills, the same model as run 1 (`claude-opus-5-5`).
- **Reviewer.** A separate Claude reviewer session attacked each phase. The author addressed its findings, and the reviewer verified them.
- **Gates.** The student passed every human gate.
- **Blinding.** Run 2 was blind to run 1, and the audit found no trace of run 1 in its diff, log, PR, or agent tool calls (`60`).
- **Rubric.** The measures were pre-registered in `ada07c8` before run 2 started. The filled-in rubric is `hw3/comparison/comparison.md`.

## Outcome

| source \ tests | run 1 tests | run 2 tests | pre-existing suite |
|---|---|---|---|
| base 3.1.6 | 32 failed / 33 passed | 23 failed / 42 passed | 909 passed |
| run 1 fix | 65 passed | **14 failed** / 51 passed | 909 passed |
| run 2 fix | 65 passed | 65 passed | 909 passed |

The 14 failures are a defect in run 1's fix, decided by rendering rather than by
either run's tests (`64`). When a nested scope reads a variable before every
`if` branch assigns it, run 1's fix changes rendering:

```
{% if a %}{% with %}{{ x }}{% endwith %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}
x='ctx': 3.1.4 / 3.1.5 / 3.1.6 / run 2 -> 'ctx1'    run 1 -> '1' (UndefinedError with StrictUndefined)
```

The nested scope can be a loop, filter, block `set`, macro, `with` or `call`.
Section 3's claim that output is unchanged (9,970 renders, 0 differ) is therefore
true only for the shapes that corpus contained. It contradicts the run's own
invariant 4. Over the union of both runs' 87 templates, run 1's fix changes
rendering in 8 and run 2's in none (`62`).

Both fixes change the same decision in `Symbols.branch_update`, and they share 7
identical added lines. Run 2's fix (+58/−8) also records names read inside
child scopes, and it walks the `elif` chain as nested else-branches. Both are
lint- and type-clean (`63`).

## Process and cost

| | Run 1 | Run 2 |
|---|---|---|
| Hypotheses (refuted) | 6 (3) | 8 (2) |
| Agent missteps: caught by self / reviewer / student | 9 / n.a. / 0 | 12 / 10 / 0 |
| Fix attempts (failed) | 1 (0) | 3 (2) |
| Review findings | n.a. | 11 (2 Blocking), reviewer right 11/11, 1 round per phase |
| Human decisions / technical hints | 6 / 0 | 7 / 0, plus about 10 manual driver steps |
| Agent launches | 4 skill invocations | 14 (2 ended by usage limits) |
| Agent-active time (transcripts, post-hoc) | about 40 min | about 2 h (author + reviewer) |
| Wall-clock | about 3.5 h including checkpoints | about 18 h, dominated by gate waits and usage limits |

The reviewer finding that mattered most was raised in the root-cause phase
(`child-scope-reads-invisible`, Blocking). `branch_update` never sees reads in
child scopes, and that is exactly the gap behind run 1's regression. Run 2's own
ablation corroborates it: removing just that tracking from run 2's fix
reproduces run 1's `14 failed, 51 passed`.

**Validity threats.**

- One issue, one base.
- Run 2 ran second.
- The student, who knew run 1's answer, made every gate decision on advice from
  the run-1 session.
- The same model plays author and reviewer.
- Different skill versions: run 1 used `bf608d1`/`9c7f578` (inferred), run 2 used `aa58d6b`.
- Run 1's log timestamps are estimates, not clock reads: they postdate the
  commits that contain them. The comparison therefore uses transcript times as a post-hoc check.

**Student interpretation.**

- TODO(student): which approach you would use for a task like this and why,
  weighing the defect run 1 shipped against run 2's cost in time, launches
  and gate waits.
- TODO(student): what the reviewer contributed beyond the author's own gates.
  Were the 9 non-Blocking findings worth the extra review rounds? Would a stronger
  single-agent gate (for example, a parity corpus that includes nested scopes) have
  caught the same defect?
- TODO(student): whether the submitted fix should stay as is, be replaced by
  run 2's, or be amended. Sections 3 and 4 and `HW3.md` §3 still state run 1's
  original parity claim.

# Appendix: screenshot checklist

| Slot | Capture |
|---|---|
| 01 | Terminal: `.venv/bin/python hw3/diag/repro_2069.py` with the base idtracking.py (MISMATCH) |
| 02 | `hw3/agent-log.md`, "[Part 1] Component map" |
| 03 | Terminal: red test run (`hw3/evidence/02-repro-red-on-base.txt` or a live run) |
| 04 | `hw3/agent-log.md`, "[Part 2] Hypothesis list" table |
| 05 | `hw3/evidence/21-rootcause-trace-branch-update.txt`, `ctrl_no_if` vs `if_else` blocks |
| 06 | `hw3/evidence/22-rootcause-history.txt` (blame + `cde2a54` diff) |
| 07 | `git show b7faa25` |
| 08 | Terminal: 65 passed (`hw3/evidence/30-fix-repro-green.txt` or a live run) |
| 09 | `hw3/evidence/33-fix-oracle-attempt1-oracle-bug.txt` DISAGREE lines next to the `33-fix-oracle.txt` summary |
| 10 | `hw3/evidence/31-fix-nonvacuity.txt` |
| 11 | Last line of `hw3/evidence/32-fix-full-suite.txt` (974 passed) |
| 12 | The agent session: the Part 2 checkpoint question and the "accept diagnosis" reply |
