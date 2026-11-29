#!/usr/bin/env bash
# Reproduce the run-1 vs run-2 comparison grid (evidence 61-64) from any clone of andres9403/jinja.
# usage: hw3/comparison/scripts/run_grid.sh <empty scratch dir outside the clone> [--oracle]
#   --oracle also installs jinja2 3.1.4 and 3.1.5 from PyPI into scratch venvs for 64 (needs network).
# Needs: git, uv, python3. Runs from the clone's top level. Writes only into the scratch dir.
set -euo pipefail
OUT=$(realpath -m "$1"); ORACLE=${2:-}
BASE=15206881c006c79667fe5154fe80c01c65410679   # 3.1.6
R1=ada07c810dfab5d7aa00514e472f3950f9fcddf3     # run 1 head (branch hw3/issue-2069, before the comparison commit)
R2=d99b37e9b70aa5756e77b739c7b77d152765feda     # run 2 head (branch hw3/issue-2069-loop, PR #1)
TOP=$(git rev-parse --show-toplevel); HERE="$TOP/hw3/comparison/scripts"
mkdir -p "$OUT"; [ -z "$(ls -A "$OUT")" ] || { echo "scratch dir must be empty: $OUT" >&2; exit 1; }
for c in $BASE $R1 $R2; do git cat-file -e "$c^{commit}" 2>/dev/null || git fetch -q origin hw3/issue-2069 hw3/issue-2069-loop; done
git diff $BASE $R1 -- src > "$OUT/r1_prod.patch"; git diff $BASE $R2 -- src > "$OUT/r2_prod.patch"
git show $R1:tests/test_issue_2069.py > "$OUT/r1_tests.py"; git show $R2:tests/test_issue_2069.py > "$OUT/r2_tests.py"
for v in base r1 r2; do
  git clone -q --no-checkout "$TOP" "$OUT/g_$v"; git -C "$OUT/g_$v" checkout -q $BASE
  [ $v = base ] || git -C "$OUT/g_$v" apply "$OUT/${v}_prod.patch"
  cp "$OUT/r1_tests.py" "$OUT/g_$v/tests/test_issue_2069_run1.py"; cp "$OUT/r2_tests.py" "$OUT/g_$v/tests/test_issue_2069_run2.py"
  (cd "$OUT/g_$v" && uv venv -q .venv --python 3.11 && uv pip install -q -p .venv/bin/python -e . -r requirements/tests.txt -r requirements/typing.txt)
done
{ echo "# 61 compare grid (run_grid.sh): production source x test set; base $BASE, run1 $R1, run2 $R2"
  for v in base r1 r2; do
    echo "## source=$v import=$(cd /; "$OUT/g_$v/.venv/bin/python" -I -c 'import jinja2;print(jinja2.__version__, jinja2.__file__)')"
    for t in run1 run2; do (cd "$OUT/g_$v"; .venv/bin/python -m pytest -q --tb=no -p no:cacheprovider tests/test_issue_2069_$t.py 2>&1 | grep -E '^(FAILED|ERROR)|passed|failed' | sed "s/^/  [$v x $t] /" || true); done
    (cd "$OUT/g_$v"; .venv/bin/python -m pytest -q --tb=no -p no:cacheprovider tests --ignore=tests/test_issue_2069_run1.py --ignore=tests/test_issue_2069_run2.py 2>&1 | tail -1 | sed "s/^/  [$v x full] /")
  done; } > "$OUT/61-compare-grid.txt"
(cd /; "$OUT/g_base/.venv/bin/python" -I "$HERE/coverage_union.py" "$OUT/r1_tests.py" "$OUT/r2_tests.py" "$OUT/g_base/tests/test_regression.py" "$OUT/cov_base.json")
for v in r1 r2; do (cd /; "$OUT/g_$v/.venv/bin/python" -I "$HERE/coverage_union.py" "$OUT/r1_tests.py" "$OUT/r2_tests.py" "$OUT/g_base/tests/test_regression.py" "$OUT/cov_$v.json" "$OUT/cov_base.json"); done
python3 "$HERE/coverage_report.py" "$OUT" > "$OUT/62-compare-coverage.txt"
{ echo "# 63 compare static (run_grid.sh)"
  for v in r1 r2; do
    C=$([ $v = r1 ] && echo $R1 || echo $R2)
    echo "## $v ($C)"; git diff --numstat $BASE $C -- src CHANGES.rst
    echo "functions touched: $(python3 "$HERE/funcs_touched.py" "$OUT/${v}_prod.patch" "$OUT/g_$v/src/jinja2/idtracking.py")"
    echo "added lines: $(grep -c '^+[^+]' "$OUT/${v}_prod.patch")"
    (cd "$OUT/g_$v"; echo "ruff check: $(uvx -q ruff@0.8.4 check --no-fix src/jinja2/idtracking.py 2>&1 | tail -1)"; echo "ruff format: $(uvx -q ruff@0.8.4 format --check src/jinja2/idtracking.py 2>&1 | tail -1)"; echo "mypy: $(.venv/bin/python -m mypy 2>&1 | tail -1)")
  done
  echo "## identical added lines (whitespace-stripped, non-empty) in both production diffs:"
  comm -12 <(grep '^+[^+]' "$OUT/r1_prod.patch" | sed 's/^+[[:space:]]*//' | grep -v '^$' | sort -u) \
           <(grep '^+[^+]' "$OUT/r2_prod.patch" | sed 's/^+[[:space:]]*//' | grep -v '^$' | sort -u) | sed 's/^/  /'
  } > "$OUT/63-compare-static.txt"
{ echo "# 64 compare cross probe (run_grid.sh)"
  for v in base r1 r2; do echo "## $v"; (cd /; "$OUT/g_$v/.venv/bin/python" -I "$HERE/cross_probe.py"); done
  if [ "$ORACLE" = --oracle ]; then for o in 3.1.4 3.1.5; do
    uv venv -q "$OUT/o$o" --python 3.11; uv pip install -q -p "$OUT/o$o/bin/python" "jinja2==$o"
    echo "## PyPI $o"; (cd /; "$OUT/o$o/bin/python" -I "$HERE/cross_probe.py"); done; fi; } > "$OUT/64-compare-cross-probe.txt"
echo "done: $OUT/6[1-4]-compare-*.txt"; grep -E '\] [0-9]+ (passed|failed)' "$OUT/61-compare-grid.txt"; grep '^## ' "$OUT/62-compare-coverage.txt" | head -3
