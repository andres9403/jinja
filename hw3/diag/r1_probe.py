"""Review round 1 probe: re-check the reviewer's cases on our own head.

The reviewer's probe script was not posted, so the inputs below were written
by the author from the review's descriptions (N3-N5, S1-S8, the smaller
triggers, A1, C10 rendering). Run it against the clone
(`uv run --no-sync python hw3/diag/r1_probe.py`) and, as an oracle only,
against an older release in a throwaway environment outside the clone:

    uv run --directory /tmp --isolated --no-project \
        --with "jinja2==3.1.4" python -I <clone>/hw3/diag/r1_probe.py

For every case it prints `undeclared` (meta.find_undeclared_variables), the
contract-derived `expected` set (None = not asserted), and the rendering
with `render_ctx` (None = not rendered, e.g. imports need a loader).
"""

import sys

import jinja2
from jinja2 import DictLoader
from jinja2 import Environment
from jinja2 import meta

print("jinja2:", jinja2.__version__, "from", jinja2.__file__)
print("python:", sys.version.split()[0])

# (label, source, expected undeclared or None, render ctx or None, expected render)
CASES = [
    # --- smaller triggers (finding smaller-trigger-untested) ---
    (
        "T0 smallest: constant test, if/else both set, never read",
        "{% if 1 %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}",
        set(),
        {"x": "CTX"},
        "",
    ),
    (
        "R3 if/else both set, never read",
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}",
        {"a"},
        {"a": False, "x": "CTX"},
        "",
    ),
    # --- near-miss controls (finding controls-accept-wrong-rule) ---
    (
        "N3 read in an elif test",
        "{% if a %}{% set x = 1 %}{% elif x %}{% set x = 2 %}"
        "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
        {"a", "x"},
        {"a": False, "x": "CTX"},
        "2",
    ),
    (
        "N4 two elifs, second does not set",
        "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}{% elif c %}"
        "{% else %}{% set x = 4 %}{% endif %}{{ x }}",
        {"a", "b", "c", "x"},
        {"a": False, "b": False, "c": True, "x": "CTX"},
        "CTX",
    ),
    (
        "N5 nested if in body does not cover all paths",
        "{% if a %}{% if b %}{% set x = 1 %}{% endif %}{% else %}"
        "{% set x = 2 %}{% endif %}{{ x }}",
        {"a", "b", "x"},
        {"a": True, "b": False, "x": "CTX"},
        "CTX",
    ),
    (
        "C10 render: all set, elif branch reads before its set",
        "{% if c %}{% set x = 1 %}{% elif d %}{{ x }}{% set x = 2 %}"
        "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
        {"c", "d", "x"},
        {"c": False, "d": True, "x": "FROM-CONTEXT"},
        "FROM-CONTEXT2",
    ),
    # --- sibling triggers (finding sibling-triggers-uncovered) ---
    (
        "S1 nested if/else inside the if body, all paths set",
        "{% if a %}{% if b %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}"
        "{% else %}{% set x = 3 %}{% endif %}{{ x }}",
        {"a", "b"},
        {"a": True, "b": False, "x": "CTX"},
        "2",
    ),
    (
        "S2 block set in both branches",
        "{% if a %}{% set x %}1{% endset %}{% else %}{% set x %}2{% endset %}"
        "{% endif %}{{ x }}",
        {"a"},
        {"a": False, "x": "CTX"},
        "2",
    ),
    (
        "S3 tuple unpacking in both branches",
        "{% if a %}{% set x, y = 1, 2 %}{% else %}{% set x, y = 3, 4 %}"
        "{% endif %}{{ x }}{{ y }}",
        {"a"},
        {"a": False, "x": "CTX", "y": "CTY"},
        "34",
    ),
    (
        "S4 macro defined in both branches",
        "{% if a %}{% macro m() %}1{% endmacro %}{% else %}"
        "{% macro m() %}2{% endmacro %}{% endif %}{{ m() }}",
        {"a"},
        {"a": False},
        "2",
    ),
    (
        "S5 import in both branches",
        "{% if a %}{% import 'one.html' as x %}{% else %}"
        "{% import 'two.html' as x %}{% endif %}{{ x.v }}",
        {"a"},
        {"a": False},
        "2",
    ),
    (
        "S6 if/else inside a macro body",
        "{% macro m(a) %}{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}"
        "{% endif %}{{ x }}{% endmacro %}{{ m(0) }}",
        set(),
        {"x": "CTX"},
        "2",
    ),
    (
        "S7 if/else inside a block",
        "{% block b %}{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}"
        "{% endif %}{{ x }}{% endblock %}",
        {"a"},
        {"a": False, "x": "CTX"},
        "2",
    ),
    (
        "S8 if/elif/elif/else, every branch sets",
        "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}{% elif c %}"
        "{% set x = 3 %}{% else %}{% set x = 4 %}{% endif %}{{ x }}",
        {"a", "b", "c"},
        {"a": False, "b": False, "c": False, "x": "CTX"},
        "4",
    ),
    # --- question a1-ambiguity-inconsistent ---
    (
        "A1 if only sets, never read (out of scope, not asserted)",
        "{% if a %}{% set x = 1 %}{% endif %}",
        None,
        {"a": False, "x": "CTX"},
        "",
    ),
]

env = Environment(
    loader=DictLoader(
        {
            "one.html": "{% set v = 1 %}",
            "two.html": "{% set v = 2 %}",
        }
    )
)

for label, source, expected, render_ctx, expected_render in CASES:
    result = meta.find_undeclared_variables(env.parse(source))
    try:
        rendered = env.from_string(source).render(**render_ctx)
        render_note = "OK" if rendered == expected_render else "DIFF"
        rendered = repr(rendered)
    except Exception as exc:  # older releases may fail at runtime (oracle only)
        rendered = f"RENDER ERROR {type(exc).__name__}: {exc}"
        render_note = "DIFF"
    if expected is None:
        meta_note = "n/a"
    else:
        meta_note = "OK" if result == expected else "DIFF"
    print()
    print(label)
    print("  source:     ", source)
    print("  undeclared: ", sorted(result))
    print("  expected:   ", None if expected is None else sorted(expected), meta_note)
    print("  render ctx: ", render_ctx)
    print("  rendered:   ", rendered, "expected", repr(expected_render), render_note)
