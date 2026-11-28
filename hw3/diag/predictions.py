"""Root-cause predictions for #2069, written BEFORE running (expected values are the
predicted base-3.1.6 outputs; 'correct' is what the contract requires)."""
from jinja2 import Environment, meta
from jinja2.idtracking import symbols_for_node

env = Environment()
U = lambda s: set(meta.find_undeclared_variables(env.parse(s)))

# (id, kind, source, predicted_on_base, correct_per_contract)
P = [
 ("F1 if/else inside for", "FAIL",
  "{% for x in xs %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}{% endfor %}",
  {"xs", "c", "o"}, {"xs", "c"}),
 ("F2 nested if/else in a branch", "FAIL",
  "{% if a %}{% if b %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{% else %}{% set o = 3 %}{% endif %}{{ o }}",
  {"a", "b", "o"}, {"a", "b"}),
 ("F3 tuple set in all branches", "FAIL",
  "{% if c %}{% set o, p = 1, 2 %}{% else %}{% set o, p = 3, 4 %}{% endif %}{{ o }}{{ p }}",
  {"c", "o", "p"}, {"c"}),
 ("F4 set in all branches, never read", "FAIL",
  "{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}",
  {"c", "o"}, {"c"}),
 ("F5 inside macro body", "FAIL",
  "{% macro m() %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}{% endmacro %}",
  {"c", "o"}, {"c"}),
 ("N1 set before the if (parent store)", "NEAR-MISS",
  "{% set o = 0 %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}",
  {"c"}, {"c"}),
 ("N2 read inside branch before set (#1253)", "NEAR-MISS",
  "{% if c %}{{ o }}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}",
  {"c", "o"}, {"c", "o"}),
 ("N3 read in elif test before any set", "NEAR-MISS",
  "{% if c %}{% set o = 1 %}{% elif o %}{% set o = 2 %}{% else %}{% set o = 3 %}{% endif %}{{ o }}",
  {"c", "o"}, {"c", "o"}),
 ("N4 if/elif chain without else", "NEAR-MISS",
  "{% if c %}{% set o = 1 %}{% elif d %}{% set o = 2 %}{% endif %}{{ o }}",
  {"c", "d", "o"}, {"c", "d", "o"}),
 ("N5 all-branch set inside for, outer o exists", "NEAR-MISS",
  "{% set o = 0 %}{% for x in xs %}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}{% endfor %}",
  {"xs", "c"}, {"xs", "c"}),
]
ok = True
for pid, kind, src, pred, correct in P:
    got = U(src)
    verdict = "prediction HOLDS" if got == pred else "prediction WRONG"
    ok &= got == pred
    status = "defect" if got != correct else "correct"
    print(f"{pid:45s} [{kind:9s}] got={sorted(got)} predicted={sorted(pred)} contract={sorted(correct)} -> {verdict}; base is {status}")
print("ALL PREDICTIONS HOLD" if ok else "SOME PREDICTIONS WRONG")

print("\n# Blast radius: runtime code generation shares the same Symbols.loads")
src = "{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}"
for is_async in (False, True):
    e = Environment(enable_async=is_async)
    code = e.compile(src, raw=True)
    has = "resolve('o')" in code
    print(f"  enable_async={is_async}: resolve('o') in generated code: {has}")
print("  render(c=False, o='CTX') ->", repr(env.from_string(src).render(c=False, o="CTX")), "(context value never observable)")

from jinja2.runtime import Context
seen = []
class Spy(Context):
    def resolve_or_missing(self, key):
        seen.append(key); return super().resolve_or_missing(key)
e2 = Environment(); e2.context_class = Spy
e2.from_string(src).render(c=True)
print("  keys looked up in the context at runtime:", seen)
