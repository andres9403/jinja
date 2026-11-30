# Checkpoint - Part 1 (reproduce)

- Skill: `cs593-hw3-reproduce` (loop mode, author: Claude)
- Branch: `hw3/issue-2069-loop`
- Commit: the phase-1 commit that adds this file (parent `15206881`, = `base_sha`, tag 3.1.6)
- Date: 2026-11-28 (EST)
- Issue: `https://github.com/pallets/jinja/issues/2069`

## Established

1. Base is faithful: `HEAD` = `origin/hw3/base-3.1.6` = `15206881`; jinja2 3.1.6 imports from the clone; baseline suite 909 passed / 0 failed / 0 skipped (`hw3/evidence/01-setup-baseline-suite.txt`).
2. The reporter's example returns `{'control', 'output'}` instead of `{'control'}` on base (`hw3/evidence/02a-repro-reporter-example.txt`).
3. `find_undeclared_variables` reports exactly the `("resolve", name)` loads of every frame the tracker enters (root, `for`, macro, block; corrected in review round 1 from "root/loop frame"); a name first assigned inside `if` branches gets such a load even when every branch assigns it (`hw3/evidence/04-explore-intermediate-symbols.txt`, `06-repro-r1-probe-base.txt`). Rendering is correct (`hw3/evidence/05-explore-case-table-base.txt`).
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

## Revision after review round 1 (2026-11-28 23:29 EST)

All six round-1 findings were valid and are addressed (`hw3/agent-log.md`, "Review round 1 - address"):

- Tests are now **11 reproductions + 16 controls**. On base: 11 failed at the assertion, 16 passed (`hw3/evidence/08-repro-r1-red-on-base.txt`). Full suite: 11 failed, 925 passed (`10-repro-r1-full-suite-head.txt`). 3.1.4 oracle: 15 failed, 12 passed, including 7 controls (`09-repro-r1-oracle-3.1.4-tests.txt`).
- The smallest trigger is now tested: `{% if 1 %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}` -> `set()`.
- New reproductions: multi-`elif`, nested `if/else`, block `set`, tuple `set`, macro frame, block frame.
- New controls: second `elif` not assigning, nested `if` not covering all paths, read in an `elif` test (`meta` and rendering), plus C10 rendering.
- **Scope rule:** *trigger* = a name assigned with `set` on every path through an `if` before any read; *expectations* = the contract. A1 (assigned on some paths, never read) and `macro`/`import` in every branch are **known deviations, out of scope, not asserted**. Part 3 must record their before/after values.
- The open doubt "Never-read names ... ambiguous" above is superseded by this rule.
