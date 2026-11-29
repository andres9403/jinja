"""Phase 3 review round 1: `include` / `import ... with context` before a set.

Checks finding `include-import-meta-change`. For each case it prints `meta`
and the rendering for every combination of `a` and `x` (present/absent), and
the `meta` of the same template *without* the `if` (the no-if form), for
comparison. The reviewer's `lib.html` was not posted; the one below
reproduces the renderings the review quotes.

Run under the base runtime (released 3.1.6 = base_sha, outside the clone):

    uv run --directory /tmp --isolated --no-project --with "jinja2==3.1.6" \
        python -I <clone>/hw3/diag/fix_r1_include_probe.py

and under the patched clone: `uv run --no-sync python hw3/diag/fix_r1_include_probe.py`
"""

import itertools
import sys

import jinja2
from jinja2 import DictLoader
from jinja2 import Environment
from jinja2 import meta

print("jinja2:", jinja2.__version__, "from", jinja2.__file__)
print("python:", sys.version.split()[0])

ENV = Environment(
    loader=DictLoader(
        {
            "inc.html": "<{{ x }}>",
            "lib.html": "{% macro show() %}[{{ x }}]{% endmacro %}{% set libv = x %}",
        }
    )
)

CASES = [
    (
        "inc",
        "{% if a %}{% include 'inc.html' %}{% set x = 'p' %}"
        "{% else %}{% set x = 'q' %}{% endif %}{{ x }}",
        "{% include 'inc.html' %}{% set x = 'p' %}{{ x }}",
    ),
    (
        "imp",
        "{% if a %}{% import 'lib.html' as L with context %}{{ L.show() }}"
        "{{ L.libv }}{% set x = 'p' %}{% else %}{% set x = 'q' %}{% endif %}{{ x }}",
        "{% import 'lib.html' as L with context %}{{ L.show() }}{{ L.libv }}"
        "{% set x = 'p' %}{{ x }}",
    ),
    (
        "from",
        "{% if a %}{% from 'lib.html' import show with context %}{{ show() }}"
        "{% set x = 'p' %}{% else %}{% set x = 'q' %}{% endif %}{{ x }}",
        "{% from 'lib.html' import show with context %}{{ show() }}"
        "{% set x = 'p' %}{{ x }}",
    ),
]

for label, source, no_if in CASES:
    print()
    print(f"{label}: {source}")
    print(f"   meta: {sorted(meta.find_undeclared_variables(ENV.parse(source)))}")
    print(
        f"   meta of the no-if form {no_if!r}: "
        f"{sorted(meta.find_undeclared_variables(ENV.parse(no_if)))}"
    )
    tmpl = ENV.from_string(source)
    for a, x in itertools.product((True, False), ("X", None)):
        ctx = {"a": a} if x is None else {"a": a, "x": x}
        try:
            out = repr(tmpl.render(**ctx))
        except Exception as exc:
            out = f"ERR:{type(exc).__name__}"
        print(f"   render{ctx} -> {out}")
