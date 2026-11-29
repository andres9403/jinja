# Checkpoint - Part 2 (root cause)

- Skill: `cs593-hw3-root-cause` (loop mode, author: Claude)
- Branch: `hw3/issue-2069-loop`
- Commit: the phase-2 commit that adds this file (parent `e1e297c`; base `15206881` = 3.1.6)
- Date: 2026-11-28 (EST)
- Issue: `https://github.com/pallets/jinja/issues/2069`

## Established

1. Precondition: the Part 1 tests are still 11 failed / 16 passed on the unmodified base (`hw3/evidence/24-rootcause-part1-red-recheck.txt`). `src/` is untouched in this phase.
2. **Faulty decision:** `src/jinja2/idtracking.py:123-145` `Symbols.branch_update`. It gives every name stored by any `if` branch, and not stored earlier in the frame, the initial load `('resolve', name)`, without checking that every path assigns it first. R2 (all branches) and C1 (one branch) produce identical frame symbols (`21-rootcause-branch-trace.txt`; H1/H2 confirmed, H8 "fault is in meta" refuted).
3. **Distorted branch data** from `visit_If` (`:252-268`): there are always 3 copies (an empty `elif`/`else` copy looks like a non-assigning branch); `elif`s are analysed as sequential optional blocks on one shared copy (H6, N4 trace); and `loads.update` merge order hides a body's context read (H5).
4. **History:** `66587ce` (issue 1253, 3.1.5) removed the old "stored in all 3 copies => skip" rule. That rule was too strict for plain `if/else` and nested `if`s, and too lax for read-before-set and `elif` chains (the runtime bug). Base + the old rule reproduces the 3.1.4 oracle on 27/27 tests and re-breaks the issue-1253 test (`25-rootcause-counterfactual-pre66587ce.txt`; H3 confirmed, H4 "restore the skip" refuted). History: `22-rootcause-history.txt`.
5. **Blast radius:** the same `loads` drive code generation, causing one redundant `resolve('x')` per affected name. Rendering is unchanged (also under `StrictUndefined`), and only `meta.find_undeclared_variables` exposes the defect (`23-rootcause-blast-radius.txt`; H7).
6. **General class:** any frame kind (root, `for`, macro, block, `with`, `filter`, `call`, `set` block); 9/9 mechanism predictions held, 5 new failing inputs and 4 near-misses (`20-rootcause-predictions.txt`).
7. **Invariants for Part 3** (log, "Root cause"): keep context loads for reads-before-assignment and partially covered names, treat `elif`s as alternatives, compose nested `if`s, keep the alias path, cover all frames, leave rendering unchanged, record the non-goals (A1, `macro`/`import`).

## 📸 Screenshot now

- The hypothesis list H1-H8 with the CONFIRMED / REFUTED verdicts (`hw3/agent-log.md`, Part 2 entries).
- The good-vs-bad dump: R2 vs. C1/C6 blocks and the H8 "identical: True" line in `hw3/evidence/21-rootcause-branch-trace.txt`.
- `git show 66587ce -- src/jinja2/idtracking.py` (the removed `branch_count` skip), or `22-rootcause-history.txt`.
- The counterfactual run (`25-rootcause-counterfactual-pre66587ce.txt`) next to the 3.1.4 oracle (`09-...`).

## Open doubts

- H3 shows that `66587ce` is *sufficient* to explain the 3.1.4 -> 3.1.5 difference on these 28 tests, not that it is the only relevant change.
- The trace and H8 rely on `symbols_for_node` / `find_undeclared_variables` call paths; I did not trace the compiler's per-frame analysis for macro/block frames step by step (their results are covered by S6/S7/P1-P4).
- H8's prediction was not written down before the probe ran; the other seven were.
- The diagnosis does not prescribe a patch. Invariant 3 (`elif`s as alternatives) suggests the fix may need to touch how `visit_If` presents `elif` branches, not only `branch_update`. That is a Part 3 design decision.

**Question for the student (human gate):** do you accept this diagnosis, with `branch_update` as the faulty decision and `visit_If`'s branch modelling as a contributing cause, and the invariant list as the Part 3 contract? Or do you want to steer it before `cs593-hw3-fix-validate`?
