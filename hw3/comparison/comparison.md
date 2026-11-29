# Run 1 vs run 2: single agent vs adversarial loop (pallets/jinja#2069, base 3.1.6)

This fills in the pre-registered rubric ([`rubric.md`](rubric.md), copied from
`andres9403/cs593_hw3-skills@aa58d6b` and committed in `ada07c8` before run 2
started). No measure was added, dropped or redefined. The extra measures at the
end are labelled **post-hoc**.

| | Run 1: single agent | Run 2: adversarial loop |
|---|---|---|
| Driver | manual phase skills, student checkpoints | `gh-pr-pipeline --profile cs593-hw3 --author claude`, human gates |
| Branch / head | `hw3/issue-2069` @ `ada07c8` (fix `b7faa25`, tests `72a866f`) | `hw3/issue-2069-loop` @ `d99b37e`, PR `andres9403/jinja#1` (open, `ready_to_merge`) |
| Base | `15206881c006c79667fe5154fe80c01c65410679` (3.1.6) | same: pipeline state `base_sha`, `origin/hw3/base-3.1.6` |
| Author model | `claude-opus-5-5` (session `97ae4045`) | `claude-opus-5-5` (author session `01977411`) |
| Reviewer model | none | `claude-opus-5-5` (separate session `9409fba0`) |
| Skills commit | not recorded in run 1's log. Inferred from timestamps: `bf608d1` (17:25), with `9c7f578` (18:03, checkpoint saving) from Part 2 on | `aa58d6b` (HEAD of the skills repo, branch `adversarial-loop`, clean tree, committed 21:27 on 2026-11-28 before run 2 started at 21:36) |
| Completion | Parts 1-4 done, pushed | all 3 phases, 1 review round each, stage `ready_to_merge`, not capped |

Both runs start from the same `base_sha`, checked in the pipeline state and in
`git ls-remote origin` (`hw3/base-3.1.6` = `15206881`).

Evidence: `hw3/evidence/60-64-compare-*.txt`. Scripts: `hw3/comparison/scripts/`.
Reproduce with `hw3/comparison/scripts/run_grid.sh <empty dir> --oracle` (see `HW3.md`).

## Cross-test grid (`61-compare-grid.txt`)

Production source (`git diff <base> <head> -- src`) applied to a clean
`base_sha` checkout, × test set. Each cell lists failed and passed tests. "Full" is
the pre-existing suite without either issue file.

| source \ tests | run 1 tests (65) | run 2 tests (65) | full suite |
|---|---|---|---|
| base 3.1.6 | 32 failed, 33 passed | 23 failed, 42 passed | 909 passed |
| run 1 fix | **65 passed** | **14 failed**, 51 passed | 909 passed |
| run 2 fix | 65 passed | **65 passed** | 909 passed |

The import identity was checked in every cell (`jinja2 3.1.6` from that cell's
own scratch clone).

### The 14 cross failures (run 1 fix × run 2 tests)

These are 8 distinct templates, listed in `62` (RENDER-DIFF) and `64`. In each,
`x` is read inside a nested scope (`for`, `filter`, block `set`, `macro`,
`with`, `call`) before the `if` branches assign it, either earlier in the same
branch or before the `if`. Example (`64-compare-cross-probe.txt`, context
`a=True, x='ctx'`):

```
{% if a %}{% with %}{{ x }}{% endwith %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}
3.1.4 / 3.1.5 / 3.1.6 / run 2 fix:  meta ['a','x']  render 'ctx1'  StrictUndefined 'ctx1'
run 1 fix:                          meta ['a']      render '1'     StrictUndefined UndefinedError: 'x' is undefined
```

**Classification: a defect in run 1's fix, not a test expectation that disagrees
with the contract.** Run 1's fix changes *rendering*, not only `meta`. Templates
that rendered the context value in every 3.1.x release checked now render an
undefined value, and they raise under `StrictUndefined`. This breaks run 1's own
Part 2 invariant 4 ("Runtime output must not change for any template"). Run 1's
parity gate (`35-fix-parity.txt`, 9,970 renders, 0 differ) did not include these
shapes. Mechanism: `FrameSymbolVisitor` does not descend into child scopes, so a
read there never reaches the branch symbol tables. Run 1's new
`branch_update` shortcut then sees "every branch assigns first" and drops the
`resolve` that the child scope needed.

There is one nuance, reported but not decisive. Without an `if`, 3.1.6 already
renders `'1'` for `{% with %}{{ x }}{% endwith %}{% set x = 1 %}{{ x }}` (`64`,
"no-if" rows). Run 1's fix therefore makes the `if` form behave like the
straight-line form. That consistency is not what the issue asked for, and it
changes output that users of 3.1.x could observe.

Run 2's own phase-3 non-vacuity check corroborates this independently. Its
"nested-scope ablation" removes only the child-scope tracking from run 2's fix,
which makes it behave like run 1's fix. It gives the same **14 failed, 51 passed**
(run 2 log, "[Part 3] Review round 1 - address", gate d).

The reverse direction (run 2 fix × run 1 tests) has no failures.

## A. Outcome quality

| ID | Run 1 | Run 2 | Source |
|---|---|---|---|
| A1 own tests | 65/65 on own fix. Base: 32 red (4 repro + 14 positive matrix cases, sync and async), 33 green | 65/65 on own fix. Base: 23 red (11 repro + 12 positive matrix cases), 42 green | `61` |
| A2 cross tests | 14 of run 2's tests fail. **Defect in the fix** (render regression, see above) | 0 of run 1's tests fail | `61`, `64` |
| A3 regression suite | 909/909, the same as base. Own count with issue file: 974 (`32-fix-full-suite.txt`) | 909/909, the same as base. Own count: 974 (909 + 65, run 2 address log for phase 3) | `61` |
| A4 input-class coverage | 87 executed templates (union of both runs' literals + #1253). 8 templates render differently from base. 3 names under-reported (all `include` / `import … with context` before the branch's `set`) | 0 render differences. The same 3 `include`/`import` under-reports, which run 2 records as an intended, contract-consistent change (phase-3 finding `include-import-meta-change`) | `62` |
| A5 earlier fix (#1253) | `test_regression.py::test_load_parameter_when_set_in_all_if_branches` passes. `meta` gives `['a']` (the same as base) | the same | `61` (full suite), `62` |
| A6 size and locus | `idtracking.py` +17/−4, `CHANGES.rst` +10. Functions: `Symbols.branch_update`, `FrameSymbolVisitor.visit_If` | `idtracking.py` +58/−8, `CHANGES.rst` +10. Functions: `branch_update`, `visit_If` (nested `elif` chain), new `_note_nested_loads` called from 9 child-scope visitors, `Symbols.__init__` / `copy` | `63` |
| A7 lint and types | ruff 0.8.4 check and format clean. mypy 1.14.0: no issues in 25 files | the same | `63` |

**A6, the same mechanism?** Yes. Both fixes change the coverage decision in
`Symbols.branch_update` ("keep the load undefined only if every branch stores the name and its
own load is still undefined"), and both make `visit_If` stop treating an `elif`
as a lone `if`. The core `all(...)` condition is almost the same text: 7
added lines are textually identical (`63`, "identical added lines"). That is
expected for two correct readings of the same diagnosis, and it does not count as a
blinding hit. Run 2 adds two things run 1 lacks:
- reads in child scopes are recorded (`nested_loads`), which prevents the regression above;
- the `elif` chain is modelled as nested else-branches, walked iteratively (its attempt-2 recursion
  failed the existing `test_elif_deep`).

## B. Process

| ID | Run 1 | Run 2 | Source |
|---|---|---|---|
| B1 hypotheses | 6 (H1-H6), 3 REFUTED (H1 `meta` filter, H2 `elif` needed, H6 per-branch loads suffice) | 8 (H1-H8), 2 REFUTED (H4 restore count skip, stated as expected-refuted; H8 `meta` is the faulty decision). Also refuted in Part 1: "R2 is the minimal regression" | run 1 log "[Part 2] Hypothesis list"; run 2 log Part 2 probe verdicts |
| B2 agent missteps | 9 logged (Part 1: 3, Part 2: 1, Part 3: 4, Part 4: 1). All caught by self: execution 7, re-reading 2. Student: 0 | 12 log entries with `yes`/`partly`. Items caught by self: 12 (case-table script abort, R2 assumption, expectations order, claims order, regex, N4 explanation, count filter, gate-b expectation, gate-e recursion, clock ×3: Parts 1, 2, 3). By reviewer: 10 (phase 1: 6, phase 2: 3, phase 3: 1). By student: 0 | `Agent misstep?` lines in both logs |
| B3 failed gate attempts | 1 attempt, 0 failed. The first gate-c oracle run showed 4 DISAGREE, traced to an oracle bug | 3 attempts, 2 failed: gate b (wrong near-miss expectation), gate e (`test_elif_deep` recursion) | run 1 "[Part 3] Gate c"; run 2 "[Part 3] Attempt 1/2/3" |
| B4 review findings | n/a (no reviewer) | Phase 1: 1 Blocking, 4 Nonblocking, 1 Question. Phase 2: 1 Blocking, 2 Nonblocking. Phase 3: 0 Blocking, 2 Nonblocking. 11 findings, "Reviewer right? yes" 11/11, 0 declined, all 11 verified Addressed | PR reviews `6101169396`, `6101484717`, `6104405859` and their verify reviews; address log entries |
| B5 defects caught before the human gate | Problems caught only by the student: 0 | Most consequential: phase 2 Blocking `child-scope-reads-invisible`, the exact gap behind run 1's render regression (A2). It was found by the reviewer, missed by the author's Part 2 gate, and fixed before Part 3. Also phase 1 Blocking `smaller-trigger-untested`, and phase 3 `include-import-meta-change` (an unrecorded `meta` change, no defect) | phase-2 review body; run 2 "[Part 2] Review round 1 - address" |
| B6 review rounds | n/a | 1 per phase (3 total), cap 3, `loop_capped: false` | pipeline history |

## C. Cost and human effort

**C1 wall-clock per phase**

| Phase | Run 1 (log timestamps, as the rubric defines) | Run 2 (pipeline history) |
|---|---|---|
| 1 | 17:34 → 17:50 = 16 min | 02:36:40 → 04:36:51Z = 2 h 00 m (agent stages 35 m; human gates 1 h 25 m) |
| 2 | 18:04 → 18:26 = 22 min (incl. checkpoint) | 04:36:51 → 16:21:35Z = 11 h 45 m (agent 30 m; human gates 11 h 15 m, overnight) |
| 3 | 18:44 → 19:12 = 28 min | 16:21:35 → 20:35:26Z = 4 h 14 m (agent 3 h 18 m including a 2 h 40 m review stage stalled by a usage limit; human gates 56 m) |
| 4 / final | 20:33 → 20:57 = 24 min (submission) | n/a (run 2 has no Part 4; the final `approve` is 20:35:26Z) |

**Caveat (post-hoc finding):** run 1's log timestamps are not clock reads. They
postdate the commits that contain them: `3737f88` was committed at 17:37:46 but
its log already has entries stamped 17:47 and 17:50. The same holds for `9996fd1`
(18:06:27, entries to 18:12) and `72a866f` (18:49:23, entries to 19:12). Run 2's
author found and corrected the same habit in its own log three times. See
"Post-hoc measures" for transcript-based active times.

**C2 human interventions**

| | Run 1 | Run 2 |
|---|---|---|
| Decisions | 6: four skill invocations (`/cs593-hw3-reproduce …`, `/cs593-hw3-root-cause`, `/cs593-hw3-fix-validate`, `/cs593-hw3-submit-report`), "accept diagnosis", and the publish answer "Push and set default (Recommended)" with "tomorrow and I am in charge on manual submission" | 7 `actor: human` history entries: `skip-triage` (start), `continue` ×3, `approve` ×3. The phase-3 `continue` (19:35:42Z) was recorded by the run-1-aware comparison session at the student's explicit instruction (`respond … continue --no-run`) |
| Technical hints | 0 | 0 (no human history entry has `notes`) |
| Manual steps outside the driver | the student committed `hw3/checkpoints/part1.md` (`c6ad423`) | preparation: pin `hw3/base-3.1.6` and switch the fork's default branch to `main` (the default-branch switch is recorded in run 1's "[Comparison] Preparation" entry; who pushed the pin is not recorded); then `gh-pr-pipeline start`, create `.venv` in the worktree, ≥4 `gh-pr-pipeline run` invocations (the initial one, two after usage-limit failures, one after the `--no-run` decision), one rejected `respond` ("respond is valid only at a human gate"), and the PR left draft state outside the loop (flagged by the phase-2 verifier; actor not recorded) |

**C3 agent launches**

| | Run 1 | Run 2 |
|---|---|---|
| Launches | 4 skill invocations in one session (`97ae4045`) | 14 agent runs: author 6 (implement ×3, address ×3, all completed); reviewer 8 (review ×3, verify ×3 completed; 2 phase-3 review launches ended by the 5-hour usage limit at 17:05Z and 19:15Z) |

## D. Validity threats

- **Order and knowledge.** Run 2 ran after run 1. The student had seen run 1's
  answer, and made every run-2 gate decision with advice from the run-1 session
  (this thread). That session recommended `continue` at the phase-3 gate and
  recorded that decision itself. All of those decisions were "continue" or "approve",
  without technical content, but they were not made blind.
- **Model.** Both authors are `claude-opus-5-5`, and so is the reviewer. Model is held constant,
  so the comparison isolates process. The reviewer shares the author's model
  family, so their blind spots may be correlated.
- **Blinding.** No hit (`60-compare-blinding.txt`). Run 1's branch name and head
  SHA appear in run 2 only in the mandated ref listing, the not-read statement,
  and self-audit greps. Transcripts of both run-2 agents show no read of
  `~/jinja`, run 1's branch, or any broad ref listing. The check covers tool-call
  inputs. It cannot exclude knowledge that reached the agents another way.
- **Skill versions.** Run 1 ran on `bf608d1` / `9c7f578` (inferred from
  timestamps, not recorded). Run 2 ran on `aa58d6b`, which adds the loop skills,
  blinding rules, and per-phase checkpoint files. The phase skills' gates
  differ slightly between versions.
- **Single issue.** One issue and one base version. No statistical claims.
- **Run-2 conditions (post-hoc).** Usage-limit failures and an overnight gate
  dominate run 2's wall-clock time. They are not costs of the method itself.

## Post-hoc measures (not in the rubric)

| Measure | Run 1 | Run 2 | Source |
|---|---|---|---|
| Agent-active time per phase, from session transcripts (first prompt to last reply) | P1 3 m 13 s, P2 2 m 35 s, P3 5 m 50 s, P4 27 m 35 s (includes a wait on the publish question) | author: P1 12 m 09 s + 5 m 40 s, P2 10 m 34 s + 6 m 40 s, P3 22 m 42 s + 8 m 51 s. Reviewer: 13 m 00 s + 3 m 32 s, 8 m 46 s + 4 m 04 s, 20 m 39 s (failed) + 6 m 51 s + 3 m 55 s | transcripts `97ae4045`, `01977411`, `9409fba0` |
| Templates whose rendering changed vs 3.1.6 | 8 of 87 | 0 of 87 | `62` |

## Summary

- **Caught.** Both fixes repair the reported case and its whole input class:
  - each passes its own and run 1's tests and the full suite;
  - each keeps #1253 fixed;
  - each is ruff- and mypy-clean.

  Run 2's reviewer found 11 real problems, all accepted. The most consequential
  was the phase-2 Blocking finding that reads in child scopes are invisible to
  `branch_update`. Because it was raised before any code was written, run 2's
  fix tracks those reads.
- **Missed.** Run 1 shipped a fix that changes rendering, not only `meta`, for
  8 of the 87 union templates. A read of a variable in a loop, filter, block `set`,
  macro, `with` or `call` body before an all-branches `set` now yields undefined
  instead of the context value. That contradicts run 1's own invariant and its
  report's "output unchanged" claim. Run 1's parity corpus did not contain these
  shapes, and no checkpoint caught it. Both fixes stop reporting a name read
  only by an `include`/`import … with context` target before the branch's `set`.
  Run 2 records this as intended, and run 1 does not mention it.
- **Cost.**
  - Run 1: about 40 agent-minutes in one session, 6 human decisions, no hints.
  - Run 2: 14 agent launches (2 lost to usage limits), about 2 h of agent time
    across two sessions, 7 recorded decisions plus about 10 manual driver steps,
    no hints. Its wall-clock time (about 18 h) is dominated by human gates and
    usage limits.
  - Run 2's fix is about 3× larger (+58/−8 vs +17/−4).
