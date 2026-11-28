"""Instrument idtracking.Symbols.branch_update from outside src/ (monkeypatch).

For each If visited during symbol analysis of the ROOT frame, print each
branch's stores and loads, the parent loads before merging, the merged loads
after `loads.update(...)` (before the final resolve loop), and the final loads.
Usage: python trace_branch_update.py [case ...]
"""
import sys
from jinja2 import Environment, meta
from jinja2 import idtracking
from jinja2.idtracking import Symbols, symbols_for_node

ORIG = Symbols.branch_update
LABELS = ("body", "elif", "else")


def traced(self, branch_symbols):
    print(f"  branch_update on Symbols(level={self.level}, id={id(self) % 10000})")
    print(f"    parent stores before : {sorted(self.stores)}")
    print(f"    parent loads before  : {dict(sorted(self.loads.items()))}")
    for lab, b in zip(LABELS, branch_symbols):
        new = {k: v for k, v in b.loads.items() if self.loads.get(k) != v}
        print(f"    [{lab:4s}] stores={sorted(b.stores)} new/changed loads={new}")
    merged = dict(self.loads)
    for b in branch_symbols:
        merged.update(b.loads)
    print(f"    merged loads (last branch wins, before resolve loop): {dict(sorted(merged.items()))}")
    ORIG(self, branch_symbols)
    print(f"    loads AFTER branch_update: {dict(sorted(self.loads.items()))}")


Symbols.branch_update = traced

CASES = {
    "ctrl_no_if": "{% set o = 1 %}{{ o }}",
    "if_else": "{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}",
    "reporter": "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}{% else %}{% set o = 3 %}{% endif %}{{ o }}",
    "if_only": "{% if c %}{% set o = 1 %}{% endif %}{{ o }}",
    "issue1253": "{% if True %}{{ a.b }}{% set a = 1 %}{% elif False %}{% set a = 2 %}{% else %}{% set a = 3 %}{% endif %}{{ a }}",
}
env = Environment()
for name in sys.argv[1:] or CASES:
    src = CASES[name]
    print(f"== {name}: {src}")
    sym = symbols_for_node(env.parse(src))
    print(f"  ROOT final loads: {dict(sorted(sym.loads.items()))}")
    Symbols.branch_update = ORIG
    print(f"  find_undeclared_variables: {sorted(meta.find_undeclared_variables(env.parse(src)))}")
    Symbols.branch_update = traced
