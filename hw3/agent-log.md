# HW3 agent log: pallets/jinja#2069

Student prompt (verbatim): `/cs593-hw3-reproduce https://github.com/pallets/jinja/issues/2069 base 3.1.6 repo at ~/jinja`

### [Part 1] Preflight and base checkout - 2026-11-28 17:34
- **Action:** `git remote -v`; `git status --porcelain`; `git rev-parse -q --verify 3.1.6^{commit}`.
- **Observation:** `origin` = andres9403/jinja (fork), `upstream` = pallets/jinja (already present, nothing added). Tree clean on `main` at `5ef7011`. Tag `3.1.6` was **not** present locally, so `git fetch upstream tag 3.1.6 --no-tags` -> `15206881c006`. There was no existing `hw3/issue-2069` branch, so `git switch -c hw3/issue-2069 3.1.6`.
- **Hypothesis / decision:** Work starts from the mandated base. The fork's `main` (newer than base) was not read.
- **Agent misstep?** no
- **Screenshot:** none

### [Part 1] Environment + baseline suite - 2026-11-28 17:36
- **Action:** Read `tox.ini`, `.github/workflows/tests.yaml`, `pyproject.toml`, `requirements/tests.txt` to find the test command. `uv venv .venv --python 3.11`; `uv pip install -e . -r requirements/tests.txt`; added `.venv/` to `.git/info/exclude`. Ran `.venv/bin/python -m pytest -v --tb=short`.
- **Observation:** `jinja2` imports from `~/jinja/src/jinja2/__init__.py`, version `3.1.6`. Suite: **909 passed in 2.54s**, no failures/skips/xfails (`hw3/evidence/01-setup-baseline-suite.txt`).
- **Hypothesis / decision:** `test_cmd = pytest -v --tb=short` (tox's command). The baseline for Part 3 is 909/909 green.
- **Agent misstep?** no
- **Screenshot:** none

### [Part 1] Read the issue - 2026-11-28 17:37
- **Action:** `gh issue view 2069 -R pallets/jinja` (body only; comments were **not** read).
- **Observation:** On 3.1.5, `find_undeclared_variables` returns `{'control', 'output'}` for a template where `output` is `{% set %}` in the `if`, `elif` and `else` branches and read after `endif`. 3.1.4 returned `{'control'}`. The reporter suspects the fix for #1253 (PR #1665).
- **Contract (written before running anything):** The docstring of `meta.find_undeclared_variables` says it "Returns a set of all variables in the AST that will be looked up from the context at runtime. Because at compile time it's not known which variables will be used depending on the path the execution takes at runtime, all variables are returned." So:
  - If a name is assigned on **every** path before it is read, its context value is never observable, so it should **not** be reported.
  - If **some** path reads it before an assignment (no `else`, a branch without `set`, a read before the `if`, or a read inside a branch before its `set`), it **should** be reported.
  - Possible disagreement: the generated code may still call `resolve()` on such names. A literal reading of "looked up" could then justify the current output. I treat the observable-value reading as the contract, since the docstring's own example (`{% set foo = 42 %}{{ bar + foo }}` -> `{'bar'}`) excludes names that are assigned before use.
- **Agent misstep?** no
- **Screenshot:** the issue body

### [Part 1] Component map - 2026-11-28 17:40
- **Action:** Opened `src/jinja2/meta.py` (the target), `src/jinja2/idtracking.py` (`Symbols`, `FrameSymbolVisitor.visit_If`, `branch_update`), `src/jinja2/compiler.py` (`enter_frame` L584, `visit_If` L1320), `tests/test_api.py::TestMeta`, `tests/conftest.py` (`env` fixture), and `tests/test_regression.py::test_load_parameter_when_set_in_all_if_branches`.
- **Map:**
  - `meta.py::find_undeclared_variables` -> runs `TrackingCodeGenerator` (a `CodeGenerator` subclass that writes nothing) over the AST -> it is the entry point.
  - `meta.py::TrackingCodeGenerator.enter_frame` -> collects every `frame.symbols.loads` entry whose action is `"resolve"` and is not in `env.globals` -> the result is exactly the set of "resolve" loads.
  - `compiler.py::CodeGenerator.enter_frame` (L584) -> turns the same `loads` into `l_0_x = resolve('x')` in the generated Python -> **shared** with real template rendering, so a later fix in symbol tracking changes runtime code too.
  - `idtracking.py::Symbols` (`store`, `load`, `copy`) -> per-frame symbol table: `refs`, `loads` (name -> load action), `stores`.
  - `idtracking.py::FrameSymbolVisitor.visit_If` (L252) -> visits body / `elif_` / `else_` on copies of the symbols, then calls `branch_update` -> where if-branch information is merged.
  - `idtracking.py::Symbols.branch_update` (L123) -> decides the load action for names stored inside branches -> the most likely place where `output` gets `resolve` (to confirm in Part 2).
  - `parser` -> `elif` is stored as a list of nested `If` nodes in `If.elif_` (seen in the AST dump).
  - Tests: `tests/test_api.py::TestMeta::test_find_undeclared_variables` (only existing coverage of the target; no `if` cases). `tests/test_regression.py::test_load_parameter_when_set_in_all_if_branches` is the #1253 runtime test and a neighbour that any fix must keep green.
- **Agent misstep?** no
- **Screenshot:** this component map

### [Part 1] Reporter example and intermediate values - 2026-11-28 17:42
- **Action:** `hw3/diag/repro_2069.py` (reporter's code verbatim, assert -> print); `hw3/diag/inspect_symbols.py -v` (AST + root `Symbols` via `idtracking.symbols_for_node`).
- **Observation:** Base 3.1.6: `result = ['control', 'output']`, **MISMATCH** (`hw3/evidence/07-repro-reporter-example.txt`). The root symbol table has `'l_0_o': ('resolve', 'o')` for **every** shape tried, including a plain `if/else` with no `elif` (`hw3/evidence/04-explore-symbols.txt`).
- **Hypothesis / decision:** At first I expected the nested-`If` representation of `elif` to matter. That is **REFUTED** for the base: `{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}` already reports `o`. So the smallest trigger needs no `elif`.
- **Agent misstep?** minor: I guessed the `elif` structure was needed. One probe corrected that before any test was written.
- **Screenshot:** the MISMATCH output of `repro_2069.py`

### [Part 1] Generated code: what does "looked up" mean here? - 2026-11-28 17:43
- **Action:** `hw3/diag/show_codegen.py` (`env.compile(src, raw=True)` plus renders with a context value for `o`).
- **Observation:** For both `if/else` and `if`-only, root emits `l_0_o = resolve('o')`. For `if/else`, `render(c=False, o='CTX')` -> `'2'`: the context value is never visible. For `if`-only, the same render -> `'CTX'`: the context value **is** visible (`hw3/evidence/05-explore-codegen.txt`).
- **Hypothesis / decision:** This confirms the contract split above. `if`-only must keep reporting `o` (control). All-branches-set must not report it (reproduction).
- **Agent misstep?** no
- **Screenshot:** none

### [Part 1] Reporter's suspected change (history up to base only) - 2026-11-28 17:45
- **Action:** `CHANGES.rst` 3.1.5 entry for `:issue:1253`; fetched tag `3.1.4` (an older release, allowed); `git log 3.1.4..3.1.6 -- src/jinja2/idtracking.py src/jinja2/meta.py`; `git merge-base --is-ancestor 66587ce 3.1.6` (yes); `git show 66587ce`.
- **Observation:** Commit `66587ce` "Fix bug where set would sometimes fail within if" (in base history) changed `Symbols.branch_update`. It removed the per-name branch count that skipped names "stored in all branches" and added `tests/test_regression.py::test_load_parameter_when_set_in_all_if_branches`.
- **Hypothesis / decision:** The reporter's suspicion is plausible. Diagnosis is deferred to Part 2. Note: the removed logic compared against `len(branch_symbols)` (always 3: body, elif, else). That suggests 3.1.4 also mishandled a two-branch `if/else`, which the oracle should check.
- **Agent misstep?** The first `git log 3.1.4..3.1.6` failed (`bad revision`) because tag 3.1.4 was not fetched. I fetched it and reran.
- **Screenshot:** none

### [Part 1] Oracle: jinja2 3.1.4 - 2026-11-28 17:47
- **Action:** Scratch venv **outside the clone** with `jinja2==3.1.4` from PyPI. Ran the diag scripts with `python -I`, and `test_issue_2069.py` with pytest (`hw3/evidence/03-repro-oracle.txt`).
- **Observation:** 3.1.4 gives `['control']` for the reporter example and `['c']` for multiple `elif`s with an `else`, **but** `['c', 'o']` for plain `if/else` and for block-`set` in `if/else`. It also gives `[]` for the #1253 shape, where `a` is really read from the context before the `set`, which is wrong.
- **Hypothesis / decision:** 3.1.4 is **not** ground truth (integrity limit 4):
  - The reporter's three-branch case is a real 3.1.4 -> 3.1.5 regression.
  - The two-branch `if/else` case is a pre-existing defect of the same kind (the contract is violated in both versions).
  - Restoring 3.1.4 behaviour verbatim would bring back a wrong `meta` answer for #1253.
  - Limitation: the oracle is a different release built from PyPI wheels, compared only by observable output.
- **Agent misstep?** no
- **Screenshot:** the side-by-side of `06-explore-variants-base.txt` vs. the 3.1.4 section of `03-repro-oracle.txt`

### [Part 1] Reproduction tests - 2026-11-28 17:50
- **Action:** Probed variants (`hw3/diag/probe_variants.py`, `hw3/evidence/06-explore-variants-base.txt`). Wrote `tests/test_issue_2069.py` (module-level pytest functions using the shared `env` fixture from `tests/conftest.py`, exact set equality as in `TestMeta`). I chose a dedicated file over adding to `tests/test_api.py::TestMeta` so the diff is obvious and the controls are grouped with the reproductions. Ran `.venv/bin/python -m pytest -v --tb=short tests/test_issue_2069.py`. Lint: `uvx ruff@0.8.4 check` / `format --check` (the project's pinned version) both clean.
- **Observation (`hw3/evidence/02-repro-red-on-base.txt`):** 4 failed, 5 passed. Each red test fails at its `assert ... ==` with exactly the extra name that is set in every branch (`{'control', 'output'} == {'control'}`, `{'c', 'o'} == {'c'}` x3). There are no import, collection or setup errors.
  - Reproductions (RED): `test_repro_reporter_example`, `test_repro_minimal_if_else` (smallest trigger), `test_repro_multiple_elif_all_set`, `test_repro_block_set_in_all_branches` (`AssignBlock`, to show the defect is in branch merging and not specific to `Assign`).
  - Controls (GREEN on base; they distinguish the defect from correct neighbouring behaviour): `set_only_in_if_branch`, `if_elif_without_else`, `one_branch_missing_set`, `read_inside_branch_before_set` (#1253 shape; also asserts the render `"01"`), `read_before_if_block`.
- **Hypothesis / decision:** The defect is reproduced for the reported reason: a name assigned on every path of an `if/else` is reported as undeclared. The controls pin the cases where it must still be reported.
- **Agent misstep?** I first numbered evidence files out of the skill's scheme. I renamed them to `03-repro-oracle.txt`, etc. before committing, and no content changed.
- **Screenshot:** the red test run (`02-repro-red-on-base.txt`)

---

Student prompt (verbatim): `/cs593-hw3-root-cause` (no extra guidance). Before starting, I noted that the student had added commit `c6ad423` (`hw3/checkpoints/part1.md`). I did not modify it.

### [Part 2] Preconditions - 2026-11-28 18:04
- **Action:** `git status --porcelain`; `git diff 3.1.6 --stat -- src`; `pytest -q tests/test_issue_2069.py`.
- **Observation:** Tree clean, `src/` identical to base, 4 failed / 5 passed (unchanged from Part 1).
- **Agent misstep?** no
- **Screenshot:** none

### [Part 2] Hypothesis list
| ID | Hypothesis (mechanism + prediction) | Probe | Verdict |
|---|---|---|---|
| H1 | The `meta.py` filter (`TrackingCodeGenerator.enter_frame`) is too broad. Predicted: the root `Symbols.loads` would *not* contain `resolve` for `o`. | `04-explore-symbols.txt`, `05-explore-codegen.txt` | **REFUTED**: the symbol table already says `('resolve', 'o')`, and real codegen emits `resolve('o')`. `meta.py` faithfully reports what idtracking decided. |
| H2 | (from Part 1) The nested-`If` representation of `elif` is needed to trigger the bug. | `inspect_symbols.py` | **REFUTED**: a plain `if/else` triggers it. |
| H3 | `Symbols.branch_update` marks **every** name stored in **any** branch as `VAR_LOAD_RESOLVE`, whether or not all paths store it. Predicted: for `if/else`, merged loads before the final loop are `undefined` and become `resolve` after. | `trace_branch_update.py` | **CONFIRMED** (`21-...txt`): `merged ... 'l_0_o': ('undefined', None)` -> `AFTER ... 'l_0_o': ('resolve', 'o')`. This happens identically for `if_only`, `if_else` and `reporter`, so `branch_update` no longer distinguishes them. |
| H4 | `66587ce` removed the "stored in all branches -> skip" shortcut because the merge `self.loads.update(sym.loads)` is last-branch-wins. A branch that *reads* the name before storing it (`resolve`) gets overwritten by a later branch's `undefined`, so the shortcut produced `undefined` for #1253. Predicted: replaying the old algorithm on the base reproduces 3.1.4's outputs and the #1253 `UndefinedError`. | `replay_old_branch_update.py` | **CONFIRMED** (`23-...txt`): replay gives reporter `['c']`, if_else `['c','o']`, multi_elif `['c']`, #1253 `[]`, and render raises `UndefinedError: 'a' is undefined`. This matches the 3.1.4 oracle exactly (`03-repro-oracle.txt`). The trace shows #1253's body branch `('resolve','a')` overwritten by the else branch's `('undefined', None)`. |
| H5 | The plain `if/else` case was broken even before `66587ce`. Since `cde2a54` (2017), `visit_If` always passes 3 branches `[body, elif, else]`, and with no `elif` the middle one is an empty copy that stores nothing. So `branch_count == len(branch_symbols)` (=3) can never hold for 2 real branches. Predicted: the trace shows `[elif] stores=[]` for `if_else`, and the replay still reports `o`. | trace + replay + `git show cde2a54` | **CONFIRMED** (`21`, `22`, `23`). |
| H6 | A fix can tell "read before set" from "set first" just by looking at each branch's `loads` for the name. Predicted: in the reporter's template, no branch has `resolve` for `o`. | trace, `reporter` case | **REFUTED**: the `[elif]` branch carries `('resolve', 'o')` even though it only stores `o`. The `elif` node is visited as a standalone nested `If` (its own `else_` is empty, the real `else` belongs to the outer node). Its own `branch_update` therefore declares `o` "maybe unset" and resolves it. Per-branch loads are polluted by the nested-elif representation. |

### [Part 2] Instrumented trace of `branch_update` - 2026-11-28 18:06
- **Action:** `hw3/diag/trace_branch_update.py` monkeypatches `Symbols.branch_update` from outside `src/` and prints each branch's stores/loads plus the merged state before and after (`hw3/evidence/21-rootcause-trace-branch-update.txt`).
- **Observation (good vs. bad):**
  - The control with no `if` (`{% set o = 1 %}{{ o }}`) ends with `'l_0_o': ('undefined', None)` and reports `[]`.
  - `if_else` and `if_only` produce **identical** pre- and post-merge states (`resolve`), although only `if_only` can observe the context value.
  - The reporter's template calls `branch_update` twice: once for the nested `elif` `If` (3 branches, only the body stores `o` -> `resolve`), then for the outer `If`.
- **Hypothesis / decision:** H3 and H5 are confirmed and H6 is refuted (table above).
- **Agent misstep?** no
- **Screenshot:** the `if_else` vs. `ctrl_no_if` blocks of `21-...txt` (good vs. bad intermediate state)

### [Part 2] History up to base - 2026-11-28 18:08
- **Action:** `git log -L '/def branch_update/,/def dump_stores/:src/jinja2/idtracking.py' 3.1.6`; `git blame -L 123,146 3.1.6` and `-L 252,268`; `git show 66587ce^:src/jinja2/idtracking.py`; `git show cde2a54 -- jinja2/idtracking.py` (both are ancestors of the base). Output in `hw3/evidence/22-rootcause-history.txt`.
- **Observation:**
  - `branch_update` dates from `b5d9921` (new id tracking).
  - `cde2a54` "Compile `elif` tag to `elif` instead of `else: if`" changed `[body_symbols, else_symbols]` to `[body_symbols, elif_symbols, else_symbols]`.
  - `66587ce` replaced the per-name branch counter with an unconditional resolve for any branch-stored name.
- **Hypothesis / decision:** H4 and H5 are supported. The replay (next entry) tests them by execution.
- **Agent misstep?** no
- **Screenshot:** `git show cde2a54` diff and the blame of lines 124-137

### [Part 2] Replay of the pre-66587ce algorithm - 2026-11-28 18:10
- **Action:** `hw3/diag/replay_old_branch_update.py` (old function body copied from `git show 66587ce^`, monkeypatched onto the 3.1.6 tree).
- **Observation:** It reproduces every 3.1.4 oracle result, including the wrong `[]` for #1253 and the runtime `UndefinedError` that #1253 reported (`23-...txt`).
- **Hypothesis / decision:** H4 is **CONFIRMED**. Restoring the old shortcut is not a valid fix because it reopens #1253.
- **Agent misstep?** no
- **Screenshot:** `23-rootcause-replay-old-algorithm.txt`

### [Part 2] Predictions + blast radius - 2026-11-28 18:12
- **Action:** `hw3/diag/predictions.py`. Expected values were written into the script **before** running. Output in `hw3/evidence/20-rootcause-predictions.txt`.
- **Observation:** `ALL PREDICTIONS HOLD`.
  - 5 new failing inputs: F1 inside `for`, F2 nested `if/else` in a branch, F3 tuple `set`, F4 set in all branches but never read, F5 inside a macro.
  - 5 near-misses that are correct on the base: N1 set before the `if`, N2 read inside a branch before its set, N3 read in an `elif` *test*, N4 `if/elif` without `else`, N5 outer `o` exists (alias).
  - Blast radius: sync and async codegen both emit `resolve('o')`. A spy `Context.resolve_or_missing` records `['c', 'o']` at render time, but the context value is never observable in the output (`'2'`).
- **Hypothesis / decision:** The defect is in shared symbol tracking. Runtime rendering performs a redundant but harmless context lookup. `meta.find_undeclared_variables` exposes it as a wrong answer. `compiler.find_undeclared` (used for `caller`/`self`/`loop` detection) uses a separate `UndeclaredNameVisitor` and is not involved.
- **Agent misstep?** yes, trivial: the first run of `predictions.py` died with a `SyntaxError` (a backslash inside an f-string expression, which is invalid on Python 3.11) in the blast-radius printout. I fixed the line and reran. No prediction was changed.
- **Screenshot:** `20-rootcause-predictions.txt`

## Root cause

**Location (base 3.1.6):**
- `src/jinja2/idtracking.py:123-145`: `Symbols.branch_update` (the faulty decision).
- `src/jinja2/idtracking.py:252-268`: `FrameSymbolVisitor.visit_If`, which feeds it `[body, elif, else]` where `elif` is a nested `If` analyzed as if it had no `else`.
- Consumers: `src/jinja2/compiler.py:584-598` (`CodeGenerator.enter_frame` emits `resolve(...)`) and `src/jinja2/meta.py:26-32` (`TrackingCodeGenerator.enter_frame` reports every `resolve` load).

**Mechanism:**
1. Symbol analysis visits each `if` branch on a copy of the frame's `Symbols`, then `branch_update` merges the copies.
2. For every name stored in *any* branch but not already stored in the frame, `branch_update` (lines 136-145) unconditionally sets the frame-level load to `VAR_LOAD_RESOLVE` (or `ALIAS` if an outer scope defines it). It never asks whether **every** execution path assigns the name before reading it.
3. A name `{% set %}` in both the `if` and `else` branches is therefore initialised from the context at frame entry exactly like a name set only in the `if` branch.
4. `meta.TrackingCodeGenerator` reports all such `resolve` loads, so `output` appears as undeclared although its context value can never be observed.
5. There is a second, latent flaw: the per-branch information needed to decide correctly is lost or polluted before the decision. `self.loads.update(sym.loads)` is last-branch-wins, so a later branch's `undefined` overwrites an earlier branch's read-before-set `resolve`. An `elif` chain is analyzed as a nested `If` without the outer `else`, so it reports "maybe unset" on its own (H6).

**Relation to earlier changes:**
- `b5d9921`/pre-2017: `branch_update` skipped names stored in all branches (`branch_count == len(branch_symbols)`).
- `cde2a54` (2017, `elif` compiled natively) added an always-present `elif` pseudo-branch. For a plain `if/else` the count can then reach only 2 of 3, so the plain `if/else` case has been reported as undeclared ever since. This pre-existing part is also wrong in 3.1.4.
- The shortcut also ignored read-before-set inside a branch (masked by the last-wins merge), which caused #1253 (`UndefinedError` at runtime).
- `66587ce` (3.1.5, fix for #1253) removed the shortcut entirely instead of making it aware of reads. That fixed #1253 but turned the 3-branch case (`if/elif/else`, the reporter's example) into a regression, while the 2-branch case stayed broken.

**General class of affected inputs:** a name that is assigned (`set`, block `set`, tuple `set`) on every path of an `if` that has an `else` (with any number of `elif`s, at any nesting level, in any frame: template root, `for`, macro), and that is not read on any path before its assignment. Predictions F1-F5 and N1-N5 were verified in `20-rootcause-predictions.txt`.

**Invariants a correct fix must preserve:**
1. #1253: a name read inside a branch before its `set` must stay `resolve`. That means `find_undeclared_variables` reports it and the render still gives `"01"` (`tests/test_regression.py::test_load_parameter_when_set_in_all_if_branches`).
2. Any path that can reach the read without assigning the name (no `else`, a branch without `set`, a read in the `if`/`elif` test, a read before the `if`) keeps `resolve`.
3. If an outer scope defines the name, the `ALIAS` load is kept.
4. Runtime output must not change for any template. Only the initial load of always-assigned names may change (from `resolve` to `undefined`/`missing`).
5. The `elif` chain must be treated as branches of the outer `if` together with its `else`. A nested `elif` `If` must not be judged in isolation (H6).
6. The full suite (909 on base) and the 5 controls stay green, and sync and async codegen agree.

### [Part 2] Checkpoint decision - 2026-11-28 18:26
- **Student intervention (verbatim):** "accept diagnosis"
- **Decision:** The diagnosis in "## Root cause" is accepted without steering. The student did not answer the scope question (plain `if/else` vs. the regressed `if/elif/else` only). Unless the student says otherwise, Part 3 will use the recommended default: cover every if-with-else shape, because the docstring contract is violated in both.
- **Agent misstep?** no
- **Screenshot:** none
