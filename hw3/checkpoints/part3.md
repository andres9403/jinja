# Checkpoint - Part 3 (fix and validate)

- Skill: `cs593-hw3-fix-validate` (loop mode, author: Claude)
- Branch: `hw3/issue-2069-loop`
- Commits: the phase-3 fix commit (`src/jinja2/idtracking.py`, `CHANGES.rst`) and the validation-tests commit that adds this file (parent `9640d37`; base `15206881` = 3.1.6)
- Date: 2026-11-29 (EST)
- Issue: `https://github.com/pallets/jinja/issues/2069`

## Established

1. **Fix** (`src/jinja2/idtracking.py`, +66/-8; `CHANGES.rst` 3.1.7 entry). `Symbols.branch_update` now leaves a name `undefined` instead of `resolve` only when every branch assigns it, its first visible use there is the store, and no nested scope read it first; the alias path is unchanged. `FrameSymbolVisitor.visit_If` treats each `elif`/`else` as the else branch of the previous test, walked iteratively. Nested scopes (`for`, macro, call, `filter`, `with`, set block, `Scope`, `Block`, `OverlayScope`) record names they may read before the frame defines them (`Symbols.nested_loads`).
2. **Gate a/b:** `tests/test_issue_2069.py` 62 passed: 11 reproductions, 21 controls, 22 `meta` + 8 render matrix cases (`hw3/evidence/30-fix-repro-green.txt`). Part 1/2 tests unchanged.
3. **Gate c:** a runtime use oracle under the base 3.1.6 runtime (modules byte-identical to `base_sha`) agrees with all 44 written `meta` expectations (`33-fix-oracle.txt`). Patched `meta` equals them 44/44 (`36-fix-nongoals.txt`).
4. **Gate d:** reverting only the fix in a disposable copy gives 23 failed, which is exactly the 11 reproductions + 12 positive cases; all controls and near-misses pass. Ablating the nested-scope part fails exactly the 14 nested-read cases (`31-fix-nonvacuity.txt`).
5. **Gate e:** full suite 971 passed; all 909 baseline tests unchanged (`32-fix-full-suite.txt`). ruff, mypy 1.14.0 and the whitespace hooks are clean (`35-fix-lint-typing.txt`).
6. **Gate f:** base vs. patched on 52 templates x 7714 context combinations: 0 output differences. The only changes are the removed `resolve()` lookup and `meta` name for each fixed name (`34-fix-parity.txt`).
7. **Attempts:** 1 failed (wrong matrix expectation: an A1-kind `m`; the test was corrected, the patch unchanged), 2 failed (recursion on 999 `elif`s, `test_elif_deep`; patch fixed), 3 passed. In 3, a ruff UP037 annotation-quote finding was fixed and not counted as an attempt (see log).

## Before / after

| Test group (count) | Base 3.1.6 | Patched |
|---|---|---|
| `test_repro_*` (11), incl. the reporter example | FAIL | PASS |
| `test_control_*` meta + render (21), incl. K1-K3 | PASS | PASS |
| `test_matrix_meta[positive-*]` (12): `with`/`filter`/call/set-block/for-`else` frames, macro `elif` chain, two ifs, nested `if` in `elif`, reads after set, filtered set block, `if` in loop in `if` | FAIL | PASS |
| `test_matrix_meta[near-miss-*]` (10) | PASS | PASS |
| `test_matrix_render[*]` (8) | PASS | PASS |
| existing suite (909), incl. `test_elif_deep`, `test_load_parameter_when_set_in_all_if_branches` | PASS | PASS |

(Base column: `31-fix-nonvacuity.txt` full-revert run and `01-setup-baseline-suite.txt`.)

## 📸 Screenshot now

- Red-then-green: `31-fix-nonvacuity.txt` (23 failed with the fix reverted) next to `30-fix-repro-green.txt` (62 passed).
- The diff: `git diff 15206881 -- src/jinja2/idtracking.py CHANGES.rst`.
- The failed attempts and their corrections: the Attempt 1 and Attempt 2 entries in `hw3/agent-log.md` (wrong expectation; the `test_elif_deep` RecursionError).
- The full-suite summary `971 passed` (`32-fix-full-suite.txt`) and the parity summary (`34-fix-parity.txt`, 0 output differences).

## Open doubts / limitations

- L1/L2: a name assigned conditionally and then unconditionally before any read is still reported (over-report, as on base).
- L3: nested-scope reads are over-approximated (no shadowing), so a loop target that reuses a later `if`'s name stays reported (as on base).
- Non-goals: A1-kind names are still reported. `macro`/`import` in every branch are now not reported (contract-consistent behaviour change, recorded in `36-…`).
- Intended observable change: one fewer `resolve()` context lookup per fixed name (`context_class` / `new_context` mapping).
- Intended observable change (added in review round 1): a name read only by an `include` / `import … with context` / `from … import … with context` target before the branch's assignment is no longer reported. This is consistent with base's no-`if` form (`[]`; `meta` never follows includes), and rendering is unchanged (`37-…`/`38-…`, new control `test_control_other_template_reads_before_set`).
- Not separately tested beyond the existing suite: async parity, `Template.module` exports of the fixed names, custom extension nodes. (The reviewer's round-1 differential covered async and module exports on 7,000 generated templates: 0 differences.)
- Compile-time cost (revised in review round 1, `39-fix-r1-compile-cost.txt`): reporter example 0.8 -> 1.0 ms; flat 2000 loops x1.18; `for` nested 60-120 deep x1.84-x1.89; 999 `elif`s x1.02. This is the O(depth x size) extra AST walk per nested scope.
- The fix is not "done" until the reviewer loop and the human gates accept it.

Next: `cs593-hw3-submit-report` (after the reviewer loop and the final human gate).
