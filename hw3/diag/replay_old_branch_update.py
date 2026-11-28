"""Replay the pre-66587ce branch_update (copied from `git show 66587ce^:src/jinja2/idtracking.py`,
i.e. history BEFORE the base) on the 3.1.6 tree via monkeypatch, to test whether it alone explains
the 3.1.4 oracle results. Diagnostic only; src/ is untouched."""
from jinja2 import Environment, meta
from jinja2.idtracking import Symbols, VAR_LOAD_ALIAS, VAR_LOAD_RESOLVE

def old_branch_update(self, branch_symbols):
    stores = {}
    for branch in branch_symbols:
        for target in branch.stores:
            if target in self.stores:
                continue
            stores[target] = stores.get(target, 0) + 1
    for sym in branch_symbols:
        self.refs.update(sym.refs)
        self.loads.update(sym.loads)
        self.stores.update(sym.stores)
    for name, branch_count in stores.items():
        if branch_count == len(branch_symbols):
            continue
        target = self.find_ref(name)
        if self.parent is not None:
            outer_target = self.parent.find_ref(name)
            if outer_target is not None:
                self.loads[target] = (VAR_LOAD_ALIAS, outer_target)
                continue
        self.loads[target] = (VAR_LOAD_RESOLVE, name)

CASES = {
 "reporter": "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}{% else %}{% set o = 3 %}{% endif %}{{ o }}",
 "if_else": "{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}",
 "multi_elif": "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}{% elif c == 3 %}{% set o = 3 %}{% else %}{% set o = 4 %}{% endif %}{{ o }}",
 "issue1253": "{% if True %}{{ a.b }}{% set a = 1 %}{% elif False %}{% set a = 2 %}{% else %}{% set a = 3 %}{% endif %}{{ a }}",
}
env = Environment()
new = Symbols.branch_update
for label, impl in (("base 3.1.6 branch_update", new), ("replayed pre-66587ce branch_update", old_branch_update)):
    Symbols.branch_update = impl
    print("==", label)
    for k, s in CASES.items():
        print(f"  {k:10s} -> {sorted(meta.find_undeclared_variables(env.parse(s)))}")
    try:
        print("  issue1253 render(a={'b': 0}) ->", repr(env.from_string(CASES['issue1253']).render(a={"b": 0})))
    except Exception as e:
        print("  issue1253 render(a={'b': 0}) raised", type(e).__name__, e)
Symbols.branch_update = new
