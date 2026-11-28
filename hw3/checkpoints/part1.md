# Part 1 checkpoint — agent's report (verbatim)

- Skill: `/cs593-hw3-reproduce`
- Branch / commit at checkpoint: `hw3/issue-2069` @ `3737f88` (from tag `3.1.6`)
- Saved: 2026-11-28, for use in the reflection report (sections 1 and 4)

---

Part 1 is done. The bug reproduces on 3.1.6, and four tests fail for the reason the issue reports. Everything is committed as `3737f88` on `hw3/issue-2069`, which branches from tag `3.1.6`. Nothing was pushed and no production code was changed.

**What I found**

- **Setup:** I made a `.venv` inside the repo (excluded from git) and checked that `jinja2` loads from `~/jinja/src` and reports version 3.1.6. Before any changes, the full suite passes: 909 passed, 0 failed, 0 skipped. That is the regression baseline for Part 3. The output is in `hw3/evidence/01-setup-baseline-suite.txt`.
- **The bug:** the reporter's example returns `['control', 'output']` instead of `['control']` (`hw3/evidence/07-repro-reporter-example.txt`).
- **Smallest trigger:** a plain `{% if %}…{% else %}` that sets the name in both branches. No `elif` is needed.
- **Where it comes from:** `output` gets a "look this up in the context" entry in the symbol table built by `src/jinja2/idtracking.py` (`Symbols.branch_update`). `find_undeclared_variables` reports every such entry.
- **Contract:** the docstring says the function returns variables looked up from the context at runtime. I checked rendering to settle what that means here.
  - With `if/else`, a value for `o` passed in from outside never shows in the output, so `o` should not be reported.
  - With `if` alone, it does show (`'CTX'`), so `o` must still be reported.
  - The output is in `hw3/evidence/05-explore-codegen.txt`.
- **3.1.4 comparison:** I installed 3.1.4 in a throwaway environment outside the repo.
  - The reporter's three-branch case is a real regression: it worked in 3.1.4.
  - A plain `if/else` was already wrong in 3.1.4.
  - 3.1.4 also gets the #1253 case wrong: it returns nothing, though `a` really is read from outside. So simply restoring the old behaviour would bring that error back.
  - The output is in `hw3/evidence/03-repro-oracle.txt`.
- **Suspected cause:** the reporter blames commit `66587ce` (the #1253 fix). It is part of the 3.1.6 history, so I was allowed to read it. It removed a shortcut in `branch_update` for names set in all branches. I stopped there; working out why belongs to Part 2.

**Tests** (`tests/test_issue_2069.py`; run output in `hw3/evidence/02-repro-red-on-base.txt`)

- **Failing on 3.1.6 (4):** the reporter's example, the minimal `if/else`, several `elif`s plus `else`, and block-style `{% set %}…{% endset %}` in both branches. Each fails at its assertion with exactly the one extra name, with no import or setup errors.
- **Controls, passing on 3.1.6 (5):** `if` only; `if/elif` with no `else`; one branch that doesn't set the name; the #1253 case (read before set); a read before the `if`. These pin the cases where the name must still be reported.
- The test file passes the project's linter.

The full step-by-step log is in `hw3/agent-log.md`. It records two small mistakes:

- I first assumed `elif` was needed to trigger the bug. One test run showed a plain `if/else` is enough.
- I first numbered the evidence files out of the skill's scheme, then renamed them before committing.

I did not read the issue's comments.

📸 **Screenshot now:**

1. The `MISMATCH` output of `hw3/diag/repro_2069.py`.
2. The test run in `hw3/evidence/02-repro-red-on-base.txt`: 4 failed, 5 passed.
3. The component map entry in `hw3/agent-log.md`.
4. Optional: `hw3/evidence/06-explore-variants-base.txt` next to the 3.1.4 section of `hw3/evidence/03-repro-oracle.txt`.

**Open questions:**

- I'm reading "looked up from the context" as "the outside value can actually show up in the output". A strict reading could argue the current answer is right, because the generated code still calls `resolve('o')`. My reading matches the docstring's own example, but it is an interpretation.
- Whether the plain `if/else` case belongs to this issue or is a separate, older defect is a scope decision for you. I treat it as the same defect.
- Any fix in this code also changes the code Jinja generates for rendering templates, not just this function. Part 3 has to keep the #1253 rendering test passing.

Next step: run `cs593-hw3-root-cause` when you're ready.
