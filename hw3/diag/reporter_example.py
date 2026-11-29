"""Reporter's example from the issue body, run verbatim (plus diagnostics).

Issue: `https://github.com/pallets/jinja/issues/2069`
Expected (per reporter, 3.1.4 behaviour): {'control'}
"""

import sys

import jinja2
from jinja2 import Environment
from jinja2 import meta

print("python:", sys.version.split()[0])
print("jinja2:", jinja2.__version__, "from", jinja2.__file__)

env = Environment()

template = """\
{% if control == 'something' %}
    {% set output = 1 %}
{% elif control == 'something else' %}
    {% set output = 2 %}
{% else %}
    {% set output = 3 %}
{% endif %}
{{ output }}
"""
result = meta.find_undeclared_variables(env.parse(template))
print("result:", sorted(result))
print("expected:", sorted({"control"}))
print("matches expected:", result == {"control"})
