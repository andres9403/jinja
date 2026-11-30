"""Part 2: check the predictions derived from the root-cause mechanism.

The predictions (P1-P5 must be misreported on base, NM1-NM4 must stay as they
are) were written in hw3/agent-log.md before this script ran. For each input
it prints the base result, the predicted base result, the contract value,
and whether the prediction held. Run from the clone root:

    uv run --no-sync python hw3/diag/rc_predictions.py
"""

import sys

import jinja2
from jinja2 import Environment
from jinja2 import meta

print("jinja2:", jinja2.__version__, "from", jinja2.__file__)
print("python:", sys.version.split()[0])

IF_ELSE = "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}"

# (id, kind, source, predicted base result, contract value)
PREDICTIONS = [
    (
        "P1",
        "fail",
        "{% with %}" + IF_ELSE + "{% endwith %}",
        {"a", "x"},
        {"a"},
    ),
    (
        "P2",
        "fail",
        "{% filter upper %}" + IF_ELSE + "{% endfilter %}",
        {"a", "x"},
        {"a"},
    ),
    (
        "P3",
        "fail",
        "{% macro m() %}{{ caller() }}{% endmacro %}"
        "{% call m() %}" + IF_ELSE + "{% endcall %}",
        {"a", "x"},
        {"a"},
    ),
    (
        "P4",
        "fail",
        "{% set out %}" + IF_ELSE + "{% endset %}{{ out }}",
        {"a", "x"},
        {"a"},
    ),
    (
        "P5",
        "fail",
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}"
        "{% if b %}{% set x = 3 %}{% else %}{% set x = 4 %}{% endif %}{{ x }}",
        {"a", "b", "x"},
        {"a", "b"},
    ),
    (
        "NM1",
        "keep",
        "{% set x = 0 %}{% for i in seq %}"
        + IF_ELSE.replace("a", "i")
        + "{% endfor %}",
        {"seq"},
        {"seq"},
    ),
    (
        "NM2",
        "keep",
        "{% if x %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"x"},
        {"x"},
    ),
    (
        "NM3",
        "keep",
        "{% if a %}{% set x = 1 %}{% else %}{% set y = 2 %}{% endif %}{{ x }}{{ y }}",
        {"a", "x", "y"},
        {"a", "x", "y"},
    ),
    (
        "NM4",
        "keep",
        "{% with %}{% if a %}{% set x = 1 %}{% endif %}{{ x }}{% endwith %}",
        {"a", "x"},
        {"a", "x"},
    ),
]

env = Environment()
held = 0
for pid, kind, source, predicted, contract in PREDICTIONS:
    result = meta.find_undeclared_variables(env.parse(source))
    ok = result == predicted
    held += ok
    defect = "DEFECT (base != contract)" if result != contract else "correct"
    print()
    print(f"{pid} [{kind}] {source}")
    print(f"  base result:      {sorted(result)}")
    verdict = "HELD" if ok else "FAILED"
    print(f"  predicted (base): {sorted(predicted)} -> prediction {verdict}")
    print(f"  contract value:   {sorted(contract)} -> base is {defect}")

print()
print(f"predictions held: {held}/{len(PREDICTIONS)}")
