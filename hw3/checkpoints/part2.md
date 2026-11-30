# Checkpoint - Part 2 (root cause)

- Skill: `cs593-hw3-root-cause` (loop mode, author: Claude)
- Branch: `hw3/issue-2069-loop`
- Commit: the phase-2 commit that adds this file (parent `e1e297c`; base `15206881` = 3.1.6)
- Date: 2026-11-28 (EST)
- Issue: `https://github.com/pallets/jinja/issues/2069`

## Established

1. Precondition: the Part 1 tests are still 11 failed / 16 passed on the unmodified base (`hw3/evidence/24-rootcause-part1-red-recheck.txt`). `src/` is untouched in this phase.
2. **Faulty decision:** `src/jinja2/idtracking.py:123-145` `Symbols.branch_update`. It gives every name stored by any `if` branch, and not stored earlier in the frame, the initial load `('resolve', name)`, without checking that every path assigns it first. R2 (all branches) and C1 (one branch) produce identical frame symbols (`21-rootcause-branch-trace.txt`; H1/H2 confirmed, H8 "fault is in meta" refuted).
3. **Distorted branch data** from `visit_If` (`:252-268`): there are always 3 copies (an empty `elif`/`else` copy looks like a non-assigning branch); `elif`s are analysed as sequential optional blocks on one shared copy (H6, N4 trace); and `loads.update` merge order hides a body's context read (H5). **Absent branch data** (added in review round 1): `FrameSymbolVisitor` does not descend into child scopes (`:291-318`), so a read inside a `for`/`filter`/`call`/`with`/set-block body that runs before the branch's `set` never reaches `branch_update`. R2 and K2 give it identical input (`26-rootcause-r1-child-scope.txt`, Part A), yet only K2 must keep resolving `x` (renders `'CTX1'`). No rule inside `branch_update` on today's inputs can be correct; that information must reach the decision.
4. **History:** `66587ce` (issue 1253, 3.1.5) removed the old "stored in all 3 copies => skip" rule. That rule was too strict for plain `if/else` and nested `if`s, and too lax for read-before-set and `elif` chains (the runtime bug). Base + the old rule reproduces the 3.1.4 oracle on 27/27 tests and re-breaks the issue-1253 test (`25-rootcause-counterfactual-pre66587ce.txt`; H3 confirmed, H4 "restore the skip" refuted). History: `22-rootcause-history.txt`.
5. **Blast radius** (revised in review round 1): the same `loads` drive code generation. Rendered output is unchanged (also under `StrictUndefined`). There is one redundant context lookup per affected name, observable through `Environment.context_class` or a shared mapping passed to `Template.new_context` (`23-rootcause-blast-radius.txt`, `27-rootcause-r1-new-context.txt`). `meta.find_undeclared_variables` is the API whose *result* is wrong (H7).
6. **General class:** any frame kind (root, `for`, macro, block, `with`, `filter`, `call`, `set` block); 9/9 mechanism predictions held, 5 new failing inputs and 4 near-misses (`20-rootcause-predictions.txt`).
7. **Invariants for Part 3** (log, "Root cause"): keep context loads for reads-before-assignment, **including reads inside a child scope of a branch** (K1 `'ctx1'`, K2 `'CTX1'`, K3 `'ctx1'`; 5 new controls), and for partially covered names. Treat `elif`s as alternatives, compose nested `if`s, keep the alias path, cover all frames (now also for-`else`), and leave rendering unchanged (a removed redundant lookup is an intended, observable change). Record the non-goals (A1, `macro`/`import`).

## 📸 Screenshot now

- The hypothesis list H1-H8 with the CONFIRMED / REFUTED verdicts (`hw3/agent-log.md`, Part 2 entries).
- The good-vs-bad dump: R2 vs. C1/C6 blocks and the H8 "identical: True" line in `hw3/evidence/21-rootcause-branch-trace.txt`.
- `git show 66587ce -- src/jinja2/idtracking.py` (the removed `branch_count` skip), or `22-rootcause-history.txt`.
- The counterfactual run (`25-rootcause-counterfactual-pre66587ce.txt`) next to the 3.1.4 oracle (`09-...`).

## Open doubts

- H3 shows that `66587ce` is *sufficient* to explain the 3.1.4 -> 3.1.5 difference on these 28 tests, not that it is the only relevant change.
- The trace and H8 rely on `symbols_for_node` / `find_undeclared_variables` call paths; I did not trace the compiler's per-frame analysis for macro/block frames step by step. (Round 1: the fix-up-ablation probe shows the fix-up loop is the only source of the extra name in R5, S6, S7, P1-P4 and M1; `26-…`, Part C.)
- H8's prediction was not written down before the probe ran; the other seven were.
- The diagnosis does not prescribe a patch. Invariant 3 (`elif`s as alternatives) suggests the fix may need to touch how `visit_If` presents `elif` branches, not only `branch_update`. Since round 1, the child-scope finding also means that "this branch reads the name, in any nested child scope, before it assigns it" must be computed somewhere and reach the decision. The visitor today does not descend into child scopes. Where that happens is a Part 3 design decision.
- Pre-existing, out of scope: a child-scope read followed by a plain `set` in the same frame with no `if` (P6) already shadows the context value on base. Part 3 should not change it, and need not fix it.

**Question for the student (human gate):** do you accept this diagnosis, with `branch_update` as the faulty decision, and `visit_If`'s branch modelling plus the visitor's non-descent into child scopes as contributing causes, and the invariant list as the Part 3 contract? Or do you want to steer it before `cs593-hw3-fix-validate`?

## Revision after review round 1 (2026-11-29 EST)

All three findings were valid and are addressed (`hw3/agent-log.md`, "[Part 2] Review round 1 - address"). Items 3, 5 and 7, open doubts 2 and 4, and the question above were updated in place. Tests: 11 reproductions fail at the assertion, 21 controls pass on base (`28-rootcause-r1-tests-on-base.txt`). Full suite: 11 failed, 930 passed (`29-rootcause-r1-full-suite.txt`). `src/` is still untouched.
