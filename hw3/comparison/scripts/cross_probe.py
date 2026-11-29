"""Render + meta probe for the run1-fix x run2-tests cross failures (comparison only)."""

import jinja2
from jinja2 import Environment
from jinja2 import meta
from jinja2 import StrictUndefined

M = "{% macro m() %}{{ caller() }}{% endmacro %}"
CASES = [
    (
        "for-body-in-branch",
        "{% if a %}{% for i in seq %}{{ x }}{% endfor %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "seq": [0], "x": "ctx"},
    ),
    (
        "filter-body-in-branch",
        "{% if a %}{% filter upper %}{{ x }}{% endfilter %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "x": "ctx"},
    ),
    (
        "set-block-in-branch",
        "{% if a %}{% set y %}{{ x }}{% endset %}{% set x = 1 %}{{ y }}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "x": "ctx"},
    ),
    (
        "for-loop-before-if",
        "{% for i in seq %}{{ x }}{% endfor %}{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "seq": [0], "x": "ctx"},
    ),
    (
        "macro-in-branch",
        "{% if a %}{% macro m() %}{{ x }}{% endmacro %}{{ m() }}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "x": "ctx"},
    ),
    (
        "macro-before-if",
        "{% macro m() %}{{ x }}{% endmacro %}{% if a %}{{ m() }}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "x": "ctx"},
    ),
    (
        "with-in-branch",
        "{% if a %}{% with %}{{ x }}{% endwith %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "x": "ctx"},
    ),
    (
        "call-in-branch",
        M
        + "{% if a %}{% call m() %}{{ x }}{% endcall %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "x": "ctx"},
    ),
    (
        "no-if-for-body (contract ref)",
        "{% for i in seq %}{{ x }}{% endfor %}{% set x = 1 %}{{ x }}",
        {"seq": [0], "x": "ctx"},
    ),
    (
        "no-if-with (contract ref)",
        "{% with %}{{ x }}{% endwith %}{% set x = 1 %}{{ x }}",
        {"x": "ctx"},
    ),
    (
        "issue example",
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a": True, "x": "ctx"},
    ),
]


def run(src, ctx, undefined=None):
    env = Environment(undefined=undefined) if undefined else Environment()
    try:
        return repr(env.from_string(src).render(**ctx))
    except Exception as e:
        return f"{type(e).__name__}: {e}"


print("jinja2", jinja2.__version__, jinja2.__file__)
for name, src, ctx in CASES:
    print(
        f"{name:32s} meta={sorted(meta.find_undeclared_variables(Environment().parse(src)))} "
        f"render={run(src, ctx)} strict={run(src, ctx, StrictUndefined)} "
        f"render(no x)={run(src, {k:v for k,v in ctx.items() if k!='x'})}"
    )
