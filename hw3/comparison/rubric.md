<!-- Copied verbatim from andres9403/cs593_hw3-skills@aa58d6b56239cc35ed91f31a0c2de499d57910de skills/cs593-hw3-compare/references/rubric.md on 2026-11-28 21:27, before run 2 started. -->

# Pre-registered comparison rubric: single-agent run vs adversarial loop

This rubric is fixed **before** the second run starts, and the commit that adds it
is the timestamp. `cs593-hw3-compare` fills it in and must not add, drop, or
redefine a measure afterwards. Measures added later go in a separate
"post-hoc" table, labelled as such.

Runs:
- **Run 1, single agent:** the manual phase skills, one agent, student checkpoints between phases.
- **Run 2, adversarial loop:** `gh-pr-pipeline --profile cs593-hw3`, author and reviewer agents, human gates.

Every value cites its source: an evidence file, a commit, a log heading, or a pipeline-state history entry.

## A. Outcome quality

| ID | Measure | How it is computed |
|---|---|---|
| A1 | Own tests | Pass/fail of each run's `test_file` against its own fix, and against `base_sha` (the reproductions must be red on the base) |
| A2 | Cross tests | Each run's production diff applied to `base_sha`, tested with the **other** run's `test_file`, in both directions. Failures are inspected and classified as a defect in the fix, or a test expectation that disagrees with the documented contract |
| A3 | Regression suite | Full `test_cmd` on each fix, compared with the shared base baseline (pass/fail/skip counts, new failures) |
| A4 | Input-class coverage | Which shapes of the root cause's input class each fix handles. Use the union of both runs' matrices plus the issue's example, executed on both fixes |
| A5 | Previously fixed scenarios | Behaviour of earlier fixes in the same code (for #2069: #1253) on both fixes, checked by running them |
| A6 | Fix size and locus | Changed production files and lines (`--numstat`), the functions touched, and whether the two fixes address the same mechanism |
| A7 | Lint and type checks | The project's linters and type checker on each fix |

## B. Process

| ID | Measure | How it is computed |
|---|---|---|
| B1 | Hypotheses | Count of stated hypotheses and of REFUTED ones, from each run's Part 2 log |
| B2 | Agent missteps | Log entries with `Agent misstep? yes`, and who caught each one: self (execution or re-reading), reviewer, or student |
| B3 | Failed gate attempts | `Attempt N` entries in Part 3 |
| B4 | Review findings (run 2 only) | Per phase: findings by severity, and the "Reviewer right? yes/no/partly" counts from the address logs and verify outcomes |
| B5 | Defects caught before the human gate | Real problems found by the reviewer that the author's own gate had not caught (run 2). For run 1, problems caught only by the student |
| B6 | Review rounds | Rounds per phase, and whether the loop hit the cap (from pipeline-state history) |

## C. Cost and human effort

| ID | Measure | How it is computed |
|---|---|---|
| C1 | Wall-clock time per phase | Run 1: log timestamps, first to last entry per Part. Run 2: pipeline-state history timestamps |
| C2 | Human interventions | Run 1: student prompts quoted in the log. Run 2: `actor: human` history entries plus manual steps outside the driver. Count decisions separately from technical hints |
| C3 | Agent launches | Run 2: number of agent runs per stage. Run 1: number of skill invocations |

## D. Validity threats (always reported)

- **Order and knowledge.** Run 2 ran after run 1. The student had seen run 1's answer and made run 2's gate decisions.
- **Model.** Record each run's author and reviewer model. With `--author codex`, model and process differ at the same time.
- **Blinding.** Report the blinding audit result: no references to run 1's branch, commits, or files in run 2's diff, log, or PR.
- **Skill versions.** The skills-repo commit used by each run.
- **Single issue.** One issue and one base version. No statistical claims.
