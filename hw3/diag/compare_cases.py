"""Print find_undeclared_variables for a fixed case table, plus runtime lookups.

Run it against the clone (`uv run --no-sync python hw3/diag/compare_cases.py`)
and, as a behavioural oracle only, against older releases in throwaway
environments outside the clone (run with `python -I` so the clone is not on
sys.path). Older releases are not ground truth.

For every case it prints:
  * `undeclared`: meta.find_undeclared_variables(env.parse(src)), sorted;
  * `expected`: the contract-derived expectation written down in
    hw3/agent-log.md before the tests were written (None = ambiguous);
  * `ctx_lookups`: names the compiled template actually asked the context
    for while rendering with `render_ctx` (a runtime cross-check, see log).
"""

import sys

import jinja2
from jinja2 import Environment
from jinja2 import meta
from jinja2.runtime import Context

print("jinja2:", jinja2.__version__, "from", jinja2.__file__)
print("python:", sys.version.split()[0])

# (label, source, expected undeclared set or None if ambiguous, render context)
CASES = [
    (
        "R1 reporter: if/elif/else all set, then read",
        "{% if control == 'something' %}{% set output = 1 %}"
        "{% elif control == 'something else' %}{% set output = 2 %}"
        "{% else %}{% set output = 3 %}{% endif %}{{ output }}",
        {"control"},
        {"control": "nope", "output": "FROM-CONTEXT"},
    ),
    (
        "R2 minimal: if/else both set, then read",
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a"},
        {"a": False, "x": "FROM-CONTEXT"},
    ),
    (
        "R3 if/else both set, never read",
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}",
        {"a"},
        {"a": False, "x": "FROM-CONTEXT"},
    ),
    (
        "R4 minimal with elif: if/elif/else all set, then read",
        "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}"
        "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
        {"a", "b"},
        {"a": False, "b": False, "x": "FROM-CONTEXT"},
    ),
    (
        "R5 inside for loop: if/else both set, then read",
        "{% for i in seq %}{% if i %}{% set x = 1 %}{% else %}{% set x = 2 %}"
        "{% endif %}{{ x }}{% endfor %}",
        {"seq"},
        {"seq": [0, 1], "x": "FROM-CONTEXT"},
    ),
    (
        "C1 control: if only sets, then read",
        "{% if a %}{% set x = 1 %}{% endif %}{{ x }}",
        {"a", "x"},
        {"a": False, "x": "FROM-CONTEXT"},
    ),
    (
        "C2 control: if/elif (no else) both set, then read",
        "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a", "b", "x"},
        {"a": False, "b": False, "x": "FROM-CONTEXT"},
    ),
    (
        "C8 control: if/elif/else, elif does NOT set, then read",
        "{% if a %}{% set x = 1 %}{% elif b %}{% else %}{% set x = 3 %}"
        "{% endif %}{{ x }}",
        {"a", "b", "x"},
        {"a": False, "b": True, "x": "FROM-CONTEXT"},
    ),
    (
        "C9 control: test_regression #1253 template (read before set in body)",
        "{% if True %}{{ a.b }}{% set a = 1 %}"
        "{% elif False %}{% set a = 2 %}"
        "{% else %}{% set a = 3 %}{% endif %}"
        "{{ a }}",
        {"a"},
        {"a": {"b": 0}},
    ),
    (
        "C10 control: all set, elif branch reads before its set",
        "{% if c %}{% set x = 1 %}{% elif d %}{{ x }}{% set x = 2 %}"
        "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
        {"c", "d", "x"},
        {"c": False, "d": True, "x": "FROM-CONTEXT"},
    ),
    (
        "C6 control: set before if, both branches re-set, then read",
        "{% set x = 0 %}{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}"
        "{% endif %}{{ x }}",
        {"a"},
        {"a": False, "x": "FROM-CONTEXT"},
    ),
    (
        "A1 ambiguous: if only sets, never read",
        "{% if a %}{% set x = 1 %}{% endif %}",
        None,
        {"a": False, "x": "FROM-CONTEXT"},
    ),
]


class LoggingContext(Context):
    lookups = []

    def resolve_or_missing(self, key):
        LoggingContext.lookups.append(key)
        return super().resolve_or_missing(key)


env = Environment()
env.context_class = LoggingContext

for label, source, expected, render_ctx in CASES:
    result = meta.find_undeclared_variables(env.parse(source))
    LoggingContext.lookups = []
    try:
        rendered = repr(env.from_string(source).render(**render_ctx))
    except Exception as exc:  # older releases may fail at runtime (oracle only)
        rendered = f"RENDER ERROR {type(exc).__name__}: {exc}"
    lookups = sorted(set(LoggingContext.lookups))
    verdict = "n/a" if expected is None else ("OK" if result == expected else "DIFF")
    print()
    print(label)
    print("  source:     ", source)
    print("  undeclared: ", sorted(result))
    print("  expected:   ", None if expected is None else sorted(expected), verdict)
    print("  render ctx: ", render_ctx)
    print("  rendered:   ", rendered)
    print("  ctx_lookups:", lookups)
