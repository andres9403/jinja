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
