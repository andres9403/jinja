# HW3 task context

| Key | Value |
|---|---|
| `issue` | https://github.com/pallets/jinja/issues/2069 |
| `upstream` | `pallets/jinja` |
| `base_ref` | `3.1.6` (tag, fetched from upstream with `--no-tags`) |
| `base_sha` | `15206881c006c79667fe5154fe80c01c65410679` |
| `clone` | `~/jinja` (`/home/andresfel9403/jinja`) |
| `origin` | `https://github.com/andres9403/jinja` (student fork, submission repo) |
| `branch` | `hw3/issue-2069` (created from `3.1.6`) |
| `test_cmd` | `.venv/bin/python -m pytest -v --tb=short` |
| `test_file` | `tests/test_issue_2069.py` |
| `target` | `jinja2.meta.find_undeclared_variables()` |

## Environment

- `.venv/` (excluded via `.git/info/exclude`): CPython 3.11.15 via `uv venv`, with
  `uv pip install -e . -r requirements/tests.txt` (pinned pytest 8.3.4, trio 0.27.0).
- Verified: `jinja2.__file__ == /home/andresfel9403/jinja/src/jinja2/__init__.py`, `__version__ == 3.1.6`.
- `test_cmd` source: `tox.ini` `[testenv] commands = pytest -v --tb=short ...`, run by
  `.github/workflows/tests.yaml` (`tox run -e py3.x`). `pyproject.toml` sets `testpaths = ["tests"]`.
- Lint: `.pre-commit-config.yaml` pins ruff `v0.8.4` (`uvx ruff@0.8.4 check` / `format --check`).
- Baseline on base: 909 passed, 0 failed, 0 skipped (`hw3/evidence/01-setup-baseline-suite.txt`).

## Oracle

- jinja2 3.1.4 from PyPI in a scratch venv outside the clone
  (`/tmp/claude-1000/.../scratchpad/oracle314`). Used for comparison only, never as code.

## Constraints

- No student-specific constraints were stated beyond the base version `3.1.6`.
- Due date: 2026-11-29 (student: "tomorrow", asked on 2026-11-28).
- Submission channel: manual submission by the student.
- Publication: branch `hw3/issue-2069` pushed to `origin` and set as the fork's default branch (student-approved).
