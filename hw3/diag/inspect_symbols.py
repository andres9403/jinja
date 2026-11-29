"""Inspect intermediate values for the issue's input and nearby variants.

For each template this prints:
  * the root frame's symbol `loads` as seen by meta.TrackingCodeGenerator
    (the exact data find_undeclared_variables filters on),
  * meta.find_undeclared_variables(...) on the clone,
  * the compiled module's top-level `resolve(...)` lines (what the runtime
    actually fetches from the context before running the body).

Read-only diagnostics; does not modify jinja2.
"""

import sys

import jinja2
from jinja2 import Environment
from jinja2 import meta

print("jinja2:", jinja2.__version__, "from", jinja2.__file__)
print("python:", sys.version.split()[0])


class LoggingTracker(meta.TrackingCodeGenerator):
    def __init__(self, environment):
        super().__init__(environment)
        self.frames = []

    def enter_frame(self, frame):
        self.frames.append(dict(frame.symbols.loads))
        super().enter_frame(frame)


CASES = {
    "R1 reporter: if/elif/else all set, then read": (
        "{% if control == 'something' %}{% set output = 1 %}"
        "{% elif control == 'something else' %}{% set output = 2 %}"
        "{% else %}{% set output = 3 %}{% endif %}{{ output }}"
    ),
    "R2 if/else both set, then read": (
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}"
    ),
    "R3 if/else both set, never read": (
        "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}"
    ),
    "R4 if/elif/else all set, never read": (
        "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}"
        "{% else %}{% set x = 3 %}{% endif %}"
    ),
    "C1 if only (no else) sets, then read": (
        "{% if a %}{% set x = 1 %}{% endif %}{{ x }}"
    ),
    "C2 if/elif (no else) both set, then read": (
        "{% if a %}{% set x = 1 %}{% elif b %}{% set x = 2 %}{% endif %}{{ x }}"
    ),
    "C3 if/else, only else sets, then read": (
        "{% if a %}{% else %}{% set x = 2 %}{% endif %}{{ x }}"
    ),
    "C4 if only sets, never read": "{% if a %}{% set x = 1 %}{% endif %}",
    "C5 if/else both set, read inside if body": (
        "{% if a %}{% set x = 1 %}{{ x }}{% else %}{% set x = 2 %}{% endif %}"
    ),
    "C6 set before if, if/else both re-set, then read": (
        "{% set x = 0 %}{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}"
        "{% endif %}{{ x }}"
    ),
    "C7 docstring example": "{% set foo = 42 %}{{ bar + foo }}",
    "C8 if/elif/else, elif branch does NOT set, then read": (
        "{% if a %}{% set x = 1 %}{% elif b %}{% else %}{% set x = 3 %}"
        "{% endif %}{{ x }}"
    ),
}

env = Environment()

for label, source in CASES.items():
    ast = env.parse(source)
    tracker = LoggingTracker(env)
    tracker.visit(ast)
    result = meta.find_undeclared_variables(env.parse(source))
    code = env.compile(source, raw=True)
    resolve_lines = [
        line.strip()
        for line in code.splitlines()
        if "resolve_or_missing(" in line or "resolve(" in line
    ]
    print()
    print("=" * 72)
    print(label)
    print("  source:", source)
    print("  frame loads:", tracker.frames)
    print("  find_undeclared_variables:", sorted(result))
    print("  compiled resolve lines:")
    for line in resolve_lines:
        print("    ", line)
