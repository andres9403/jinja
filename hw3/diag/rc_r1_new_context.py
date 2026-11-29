"""Phase 2, review round 1: is the redundant lookup observable publicly?

Checks finding `blast-radius-overclaim`. Uses only public API: a plain
`collections.abc.Mapping` that records access is passed to
`Template.new_context(mapping, shared=True)`, and the template is rendered
through `root_render_func`. Run from the clone root:

    uv run --no-sync python hw3/diag/rc_r1_new_context.py
"""

import sys
from collections.abc import Mapping

import jinja2
from jinja2 import Environment

print("jinja2:", jinja2.__version__, "from", jinja2.__file__)
print("python:", sys.version.split()[0])


class RecordingMapping(Mapping):
    def __init__(self, data):
        self._data = dict(data)
        self.asked = []

    def __getitem__(self, key):
        self.asked.append(key)
        return self._data[key]

    def __contains__(self, key):
        self.asked.append(key)
        return key in self._data

    def __iter__(self):
        return iter(self._data)

    def __len__(self):
        return len(self._data)


CASES = {
    "R2 failing": "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}"
    "{% endif %}{{ x }}",
    "C6 control": "{% set x = 0 %}{% if a %}{% set x = 1 %}{% else %}"
    "{% set x = 2 %}{% endif %}{{ x }}",
}

env = Environment()
for label, source in CASES.items():
    tmpl = env.from_string(source)
    mapping = RecordingMapping({"a": False, "x": "FROM-MAPPING"})
    ctx = tmpl.new_context(mapping, shared=True)
    output = "".join(tmpl.root_render_func(ctx))
    print()
    print(label, source)
    print(f"  output={output!r}; mapping asked for {sorted(set(mapping.asked))}")
