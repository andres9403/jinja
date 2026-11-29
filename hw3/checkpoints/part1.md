# Checkpoint - Part 1 (reproduce)

- Skill: `cs593-hw3-reproduce` (loop mode, author: Claude)
- Branch: `hw3/issue-2069-loop`
- Commit: the phase-1 commit that adds this file (parent `15206881`, = `base_sha`, tag 3.1.6)
- Date: 2026-11-28 (EST)
- Issue: `https://github.com/pallets/jinja/issues/2069`

## Established

1. Base is faithful: `HEAD` = `origin/hw3/base-3.1.6` = `15206881`; jinja2 3.1.6 imports from the clone; baseline suite 909 passed / 0 failed / 0 skipped (`hw3/evidence/01-setup-baseline-suite.txt`).
2. The reporter's example returns `{'control', 'output'}` instead of `{'control'}` on base (`hw3/evidence/02a-repro-reporter-example.txt`).
3. `find_undeclared_variables` reports exactly the root/loop frame's `("resolve", name)` loads; a name first assigned inside `if` branches gets such a load even when every branch assigns it (`hw3/evidence/04-explore-intermediate-symbols.txt`). Rendering is correct (`hw3/evidence/05-explore-case-table-base.txt`).
4. `tests/test_issue_2069.py`: 4 reproductions fail at the assertion with exactly the all-branches-assigned name extra; 9 controls pass (`hw3/evidence/02-repro-red-on-base.txt`).
5. Oracles (`hw3/evidence/03-repro-oracle-3.1.4*.txt`, `03-repro-oracle-3.1.5.txt`): 3.1.5 = base. 3.1.4 gets the reporter/`elif` cases right but already reports plain `if/else`, and it gets read-before-set wrong (C9/C10: `meta` misses the name and rendering breaks). Neither release passes all 13 tests, so the target is the documented contract, not 3.1.4.
6. Suspected change (reporter): base `CHANGES.rst:57-59` (3.1.5, issue 1253) and its runtime test `tests/test_regression.py:753`; not yet diagnosed.

## 📸 Screenshot now

- The reporter example's wrong output (`hw3/evidence/02a-repro-reporter-example.txt`).
- The red test run: `uv run --no-sync python -m pytest -v --tb=short tests/test_issue_2069.py` (4 failed, 9 passed).
- The component map entry in `hw3/agent-log.md` ("[Part 1] Component map").
- The 3.1.4 vs. base case tables (R1/R4 vs. R2; C9/C10).

## Open doubts

- **Scope of `if/else`:** `test_repro_minimal_if_else` and `test_repro_if_else_inside_for_loop` encode the contract, but per the 3.1.4 oracle they are *pre-existing*, not part of the 3.1.5 regression. If the student or the reviewer limits scope to the regression, those two become out-of-scope expectations; the reporter and `elif` tests are unaffected.
- **"Looked up" wording:** the base runtime literally calls `resolve('output')` before overwriting it on every path. I read the contract semantically ("used from the context"), as the docstring example and reporter do; a literal reading would call the base correct.
- **Never-read names** (`{% if a %}{% set x = 1 %}{% endif %}` -> `{'a', 'x'}` on base and 3.1.4) are left untested as ambiguous; a Part 3 fix may or may not change them.
- Oracles are older releases, not ground truth; 3.1.4 is demonstrably wrong on C9/C10.

Next: `cs593-hw3-root-cause` (after the reviewer loop and the human gates).
