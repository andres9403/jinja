"""Dump AST and root-frame symbol loads/stores for #2069 inputs (diagnostic only)."""
import sys
from jinja2 import Environment, meta
from jinja2.idtracking import symbols_for_node

env = Environment()
CASES = {
    "reporter (if/elif/else)": "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}{% else %}{% set o = 3 %}{% endif %}{{ o }}",
    "if/else only": "{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}",
    "if/elif, no else": "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}{% endif %}{{ o }}",
    "if only": "{% if c %}{% set o = 1 %}{% endif %}{{ o }}",
    "if/elif/else, elif missing set": "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% else %}{% set o = 3 %}{% endif %}{{ o }}",
}
for name, src in CASES.items():
    ast = env.parse(src)
    print("==", name)
    print("  src  :", src)
    if "-v" in sys.argv:
        print("  ast  :", ast)
    sym = symbols_for_node(ast)
    print("  root stores:", sorted(sym.stores))
    print("  root loads :", dict(sorted(sym.loads.items())))
    print("  find_undeclared_variables:", sorted(meta.find_undeclared_variables(ast)))
