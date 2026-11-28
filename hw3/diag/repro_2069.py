"""Reporter's example from pallets/jinja#2069, run verbatim (assert replaced by print)."""
import jinja2
from jinja2 import Environment, meta

print("jinja2", jinja2.__version__, "from", jinja2.__file__)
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
print("result   =", sorted(result))
print("expected =", ["control"])
print("MATCH" if result == {"control"} else "MISMATCH")
