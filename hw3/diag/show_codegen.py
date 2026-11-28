"""Show generated Python for if/else-assigned vs if-only-assigned names (diagnostic only)."""
from jinja2 import Environment
env = Environment()
for src in [
    "{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}",
    "{% if c %}{% set o = 1 %}{% endif %}{{ o }}",
]:
    print("==", src)
    code = env.compile(src, raw=True)
    body = code.split("def root", 1)[1].split("blocks = {}")[0]
    print("def root" + body)
    print("render(c=True, o='CTX') ->", repr(env.from_string(src).render(c=True, o="CTX")))
    print("render(c=False, o='CTX') ->", repr(env.from_string(src).render(c=False, o="CTX")))
