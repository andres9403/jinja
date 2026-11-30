# HW3 task context

| Key | Value |
|---|---|
| `issue` | `https://github.com/pallets/jinja/issues/2069` |
| `upstream` | `pallets/jinja` |
| `base_ref` | `3.1.6` (fork branch `hw3/base-3.1.6`, release commit "release version 3.1.6") |
| `base_sha` | `15206881c006c79667fe5154fe80c01c65410679` |
| `clone` | `/home/andresfel9403/.local/share/gh-pr-pipeline/worktrees/andres9403/jinja/issue-2069` (gh-pr-pipeline managed worktree) |
| `origin` | `andres9403/jinja` (student's fork; submission repo) |
| `branch` | `hw3/issue-2069-loop` |
| `test_cmd` | `uv run --no-sync python -m pytest -v --tb=short` (tox `[testenv]` command `pytest -v --tb=short`, run in the clone's `.venv`) |
| `test_file` | `tests/test_issue_2069.py` |
| `target` | `jinja2.meta.find_undeclared_variables(ast)` (`src/jinja2/meta.py:34`) |
| `mode` | `loop` (gh-pr-pipeline profile `cs593-hw3`, author agent Claude in its own session) |
| `pr_base` | `hw3/base-3.1.6` (verified `origin/hw3/base-3.1.6` = `base_sha` before push) |
| `pr` | `https://github.com/andres9403/jinja/pull/1` (draft, base `hw3/base-3.1.6`) |

## Environment

- `.venv` inside the clone (pre-created; excluded via the repository's
  `info/exclude` and `.gitignore` `.venv*/`): Python 3.11.13, pytest 8.3.4,
  jinja2 3.1.6 imported from `<clone>/src/jinja2/__init__.py`.
- Baseline (`hw3/evidence/01-setup-baseline-suite.txt`): 909 passed, 0 failed,
  0 skipped on `base_sha`.

## Constraints

- Integrity limits and blinding from `cs593-hw3-conventions` apply; refs from
  other runs, if any, are listed only in `hw3/evidence/00-blinding-refs.txt`
  and are not read.
- Oracle releases (3.1.4, 3.1.5) are run only in throwaway uv environments
  outside the clone; never vendored or copied.
- No assignment-specific constraints beyond the above were stated in the launch prompt.
