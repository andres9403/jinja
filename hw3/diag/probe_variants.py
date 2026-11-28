"""Probe candidate test inputs: find_undeclared_variables + observable render behavior."""
import jinja2
from jinja2 import Environment, meta
env = Environment()
print("jinja2", jinja2.__version__)
V = {
 "if_else": "{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}",
 "multi_elif": "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}{% elif c == 3 %}{% set o = 3 %}{% else %}{% set o = 4 %}{% endif %}{{ o }}",
 "block_set": "{% if c %}{% set o %}x{% endset %}{% else %}{% set o %}y{% endset %}{% endif %}{{ o }}",
 "if_only(ctrl)": "{% if c %}{% set o = 1 %}{% endif %}{{ o }}",
 "elif_missing(ctrl)": "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% else %}{% set o = 3 %}{% endif %}{{ o }}",
 "no_else(ctrl)": "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}{% endif %}{{ o }}",
 "read_before_set_1253(ctrl)": "{% if True %}{{ a.b }}{% set a = 1 %}{% elif False %}{% set a = 2 %}{% else %}{% set a = 3 %}{% endif %}{{ a }}",
 "read_before_if(ctrl)": "{{ o }}{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}",
}
for k, s in V.items():
    print(f"{k:28s} -> {sorted(meta.find_undeclared_variables(env.parse(s)))}")
