"""Phase 2, review round 1: reads inside child scopes of an if-branch.

Checks finding `child-scope-reads-invisible`. Diagnostic only; `src/` is not
modified (instrumentation is applied from this script). Run from the clone
root:

    uv run --no-sync python hw3/diag/rc_r1_child_scope.py

Part A dumps the complete input of the root-frame `branch_update` call
(frame + every branch copy: refs, loads, stores) for R2 and K2.
Part B prints meta and rendering for K1-K3 (and P6, a child-scope read
followed by a plain `set` without any `if`) on the base.
Part C repeats B under an ablated `branch_update` (the base merge without
its fix-up loop, `idtracking.py:136-145`) - a counterfactual, not a fix -
and runs tests/test_issue_2069.py under it to see which controls notice.
"""

import sys

import pytest

import jinja2
from jinja2 import Environment
from jinja2 import idtracking
from jinja2 import meta

print("jinja2:", jinja2.__version__, "from", jinja2.__file__)
print("python:", sys.version.split()[0])

R2 = "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}"
K1 = (
    "{% if a %}{% for i in seq %}{{ x }}{% endfor %}{% set x = 1 %}"
    "{% else %}{% set x = 2 %}{% endif %}{{ x }}"
)
K2 = (
    "{% if a %}{% filter upper %}{{ x }}{% endfilter %}{% set x = 1 %}"
    "{% else %}{% set x = 2 %}{% endif %}{{ x }}"
)
K3 = (
    "{% if a %}{% set y %}{{ x }}{% endset %}{% set x = 1 %}{{ y }}"
    "{% else %}{% set x = 2 %}{% endif %}{{ x }}"
)
P6 = "{% for i in seq %}{{ x }}{% endfor %}{% set x = 1 %}{{ x }}"
C1 = "{% if a %}{% set x = 1 %}{% endif %}{{ x }}"

CASES = [
    ("R2", R2, {"a": True, "x": "ctx"}),
    ("C1", C1, {"a": False, "x": "ctx"}),
    ("K1", K1, {"a": True, "seq": [0], "x": "ctx"}),
    ("K2", K2, {"a": True, "x": "ctx"}),
    ("K3", K3, {"a": True, "x": "ctx"}),
    ("P6", P6, {"seq": [0], "x": "ctx"}),
]

IF_ELSE = "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}"
# meta-only frame cases (reviewer's ablation claim: the fix-up is the sole
# source of the extra names in every frame kind)
FRAME_CASES = [
    ("R5 for", "{% for i in seq %}" + IF_ELSE.replace("a", "i") + "{% endfor %}"),
    ("S6 macro", "{% macro m(a) %}" + IF_ELSE + "{% endmacro %}{{ m(0) }}"),
    ("S7 block", "{% block b %}" + IF_ELSE + "{% endblock %}"),
    ("P1 with", "{% with %}" + IF_ELSE + "{% endwith %}"),
    ("P2 filter", "{% filter upper %}" + IF_ELSE + "{% endfilter %}"),
    (
        "P3 call",
        "{% macro m() %}{{ caller() }}{% endmacro %}{% call m() %}"
        + IF_ELSE
        + "{% endcall %}",
    ),
    ("P4 set-block", "{% set out %}" + IF_ELSE + "{% endset %}{{ out }}"),
    ("M1 for-else", "{% for i in seq %}{% else %}" + IF_ELSE + "{% endfor %}"),
]

env = Environment()


def snapshot(sym):
    return (dict(sym.refs), dict(sym.loads), frozenset(sym.stores))


# --- Part A: full input of the root branch_update call -------------------
print()
print("=" * 78)
print("Part A: complete input of the root-frame branch_update (self + 3 copies)")
captured = {}
_orig = idtracking.Symbols.branch_update


def capture(self, branch_symbols):
    if self.level == 0 and self.parent is None:
        captured.setdefault(
            "calls", [(snapshot(self), [snapshot(b) for b in branch_symbols])]
        )
    return _orig(self, branch_symbols)


inputs = {}
for name, source in (("R2", R2), ("K2", K2)):
    captured.clear()
    idtracking.Symbols.branch_update = capture
    idtracking.symbols_for_node(env.parse(source))
    idtracking.Symbols.branch_update = _orig
    self_snap, branch_snaps = captured["calls"][0]
    inputs[name] = (self_snap, branch_snaps)
    print(f"{name} self ={self_snap}")
    for tag, snap in zip(("body", "elif", "else"), branch_snaps):
        print(f"   {tag:4} ={snap}")
print("R2 and K2 give branch_update identical input:", inputs["R2"] == inputs["K2"])


# --- Part B: base behaviour ----------------------------------------------
def show(title):
    print()
    print("=" * 78)
    print(title)
    for name, source, ctx in CASES:
        result = sorted(meta.find_undeclared_variables(env.parse(source)))
        rendered = env.from_string(source).render(**ctx)
        print(f"{name} {source}")
        print(f"   meta={result}  render{ctx} -> {rendered!r}")
    for name, source in FRAME_CASES:
        result = sorted(meta.find_undeclared_variables(env.parse(source)))
        print(f"{name}: meta={result}")


show("Part B: base behaviour")


# --- Part C: ablated fix-up (counterfactual, not a fix) --------------------
def ablated_branch_update(self, branch_symbols):
    stores = set()
    for branch in branch_symbols:
        stores.update(branch.stores)
    stores.difference_update(self.stores)
    for sym in branch_symbols:
        self.refs.update(sym.refs)
        self.loads.update(sym.loads)
        self.stores.update(sym.stores)
    # fix-up loop (idtracking.py:136-145) deliberately removed


idtracking.Symbols.branch_update = ablated_branch_update
show("Part C: base merge WITHOUT the fix-up loop (diagnostic ablation)")
print()
print("Part C (cont.): tests/test_issue_2069.py under the ablation", flush=True)
code = pytest.main(
    ["-p", "no:cacheprovider", "-q", "--tb=line", "-rf"] + ["tests/test_issue_2069.py"]
)
idtracking.Symbols.branch_update = _orig
print("pytest exit code under ablation:", int(code))
