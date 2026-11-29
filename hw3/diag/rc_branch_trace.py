"""Part 2 probe: trace Symbols.branch_update on failing cases and controls.

Instrumentation is applied from outside the source tree: the diag wraps
`jinja2.idtracking.Symbols.branch_update` and `FrameSymbolVisitor.visit_If`
with read-only loggers and then calls the real functions, so `src/` stays
pristine. Run from the clone root:

    uv run --no-sync python hw3/diag/rc_branch_trace.py

For every branch merge it prints each branch copy's `stores` and `loads`,
the merged `loads` *before* the fix-up loop (what `self.loads.update(...)`
produces), the per-name store count, and the frame's `loads` after the call.
"""

import sys

import jinja2
from jinja2 import Environment
from jinja2 import idtracking
from jinja2 import meta

print("jinja2:", jinja2.__version__, "from", jinja2.__file__)
print("python:", sys.version.split()[0])

_labels = {}


def label(sym):
    """Short name for a Symbols object (S0, S1, ...), unique within a case.

    The registry keeps a reference to every labelled object, so CPython cannot
    free it and reuse its id for a different copy while the case is traced
    (review round 1, finding `trace-labels-alias`). Labels follow first-seen
    order, which is deterministic, so they are reproducible across runs.
    """
    key = id(sym)
    if key not in _labels:
        _labels[key] = (f"S{len(_labels)}", sym)
    return _labels[key][0]


def fmt_loads(loads):
    return "{" + ", ".join(f"{k}: {v[0]}" for k, v in sorted(loads.items())) + "}"


_depth = [0]
_orig_branch_update = idtracking.Symbols.branch_update
_orig_visit_if = idtracking.FrameSymbolVisitor.visit_If


def traced_visit_if(self, node, **kwargs):
    ind = "  " * _depth[0]
    print(
        f"{ind}visit_If(line {node.lineno}) on {label(self.symbols)}"
        f" elif_nodes={len(node.elif_)} has_else={bool(node.else_)}"
    )
    _depth[0] += 1
    try:
        return _orig_visit_if(self, node, **kwargs)
    finally:
        _depth[0] -= 1


def traced_branch_update(self, branch_symbols):
    ind = "  " * _depth[0]
    names = ["body", "elif", "else"] if len(branch_symbols) == 3 else None
    print(
        f"{ind}branch_update on {label(self)} (level {self.level}),"
        f" stores before = {sorted(self.stores)}"
    )
    union = set()
    for i, branch in enumerate(branch_symbols):
        tag = names[i] if names else str(i)
        union |= branch.stores
        print(
            f"{ind}  {tag:4} copy {label(branch)}: stores={sorted(branch.stores)}"
            f" loads={fmt_loads(branch.loads)}"
        )
    merged = dict(self.loads)
    for branch in branch_symbols:
        merged.update(branch.loads)
    counts = {
        n: sum(n in b.stores for b in branch_symbols)
        for n in sorted(union - self.stores)
    }
    print(f"{ind}  merged loads before fix-up = {fmt_loads(merged)}")
    print(
        f"{ind}  names fixed up (union - self.stores) = {sorted(counts)};"
        f" store count per name = {counts} of {len(branch_symbols)} copies"
    )
    _orig_branch_update(self, branch_symbols)
    print(f"{ind}  loads after = {fmt_loads(self.loads)}")


idtracking.Symbols.branch_update = traced_branch_update
idtracking.FrameSymbolVisitor.visit_If = traced_visit_if

CASES = [
    (
        "R2 failing: if/else both set, then read",
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
    ),
    (
        "C1 control: if only sets, then read",
        "{% if a %}{% set x = 1 %}{% endif %}{{ x }}",
    ),
    (
        "C6 control: set before if, both branches re-set",
        "{% set x = 0 %}{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}"
        "{% endif %}{{ x }}",
    ),
    (
        "R4 failing: if/elif/else all set",
        "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}"
        "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
    ),
    (
        "C9 control: test_regression issue-1253 template (body reads a.b first)",
        "{% if True %}{{ a.b }}{% set a = 1 %}{% elif False %}{% set a = 2 %}"
        "{% else %}{% set a = 3 %}{% endif %}{{ a }}",
    ),
    (
        "N4 control: second elif does not set (shared elif copy)",
        "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}{% elif c %}"
        "{% else %}{% set x = 4 %}{% endif %}{{ x }}",
    ),
    (
        "S1 failing: nested if/else in body, all paths set",
        "{% if a %}{% if b %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}"
        "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
    ),
]

env = Environment()
for title, source in CASES:
    _labels.clear()
    print()
    print("=" * 78)
    print(title)
    print("source:", source)
    result = meta.find_undeclared_variables(env.parse(source))
    print("find_undeclared_variables ->", sorted(result))

# H8: can meta.TrackingCodeGenerator tell a failing case from a control by
# looking only at the frame's final symbols? Restore the real functions and
# dump the final root Symbols for R2 (failing) and C1 (control).
idtracking.Symbols.branch_update = _orig_branch_update
idtracking.FrameSymbolVisitor.visit_If = _orig_visit_if
print()
print("=" * 78)
print("H8: final root-frame symbols (what meta's enter_frame can see)")
final = {}
for title, source in [
    (
        "R2 failing",
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
    ),
    ("C1 control", "{% if a %}{% set x = 1 %}{% endif %}{{ x }}"),
]:
    sym = idtracking.symbols_for_node(env.parse(source))
    final[title] = (dict(sym.refs), dict(sym.loads), set(sym.stores))
    print(f"{title}: refs={sym.refs} loads={sym.loads} stores={sorted(sym.stores)}")
print("identical (refs, loads, stores):", final["R2 failing"] == final["C1 control"])
