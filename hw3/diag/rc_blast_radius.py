"""Part 2 probe (H7): who else consumes the symbol table's `loads`?

Prints (1) the consumers of `loads` / `branch_update` in src (git grep at
HEAD, src is identical to base_sha), (2) for a failing case and a control:
the compiled `resolve(...)` lines, the rendered output and the names the
runtime context was asked for, and (3) find_undeclared_variables under the
async, sandboxed and StrictUndefined environments. Run from the clone root:

    uv run --no-sync python hw3/diag/rc_blast_radius.py
"""

import subprocess
import sys

import jinja2
from jinja2 import Environment
from jinja2 import meta
from jinja2 import StrictUndefined
from jinja2.runtime import Context
from jinja2.sandbox import SandboxedEnvironment

print("jinja2:", jinja2.__version__, "from", jinja2.__file__)
print("python:", sys.version.split()[0])

cmd = [
    "git",
    "grep",
    "-n",
    "-E",
    r"branch_update|symbols\.loads|\.find_load\(|VAR_LOAD_RESOLVE",
    "--",
    "src/jinja2",
]
print()
print("$ " + " ".join(cmd))
print(subprocess.run(cmd, capture_output=True, text=True).stdout, end="")


class LoggingContext(Context):
    lookups = []

    def resolve_or_missing(self, key):
        LoggingContext.lookups.append(key)
        return super().resolve_or_missing(key)


CASES = {
    "R2 failing": "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}"
    "{% endif %}{{ x }}",
    "C6 control": "{% set x = 0 %}{% if a %}{% set x = 1 %}{% else %}"
    "{% set x = 2 %}{% endif %}{{ x }}",
}

env = Environment()
env.context_class = LoggingContext
for label, source in CASES.items():
    code = env.compile(source, raw=True)
    lines = [ln.strip() for ln in code.splitlines() if "resolve(" in ln]
    LoggingContext.lookups = []
    rendered = env.from_string(source).render(a=False, x="FROM-CONTEXT")
    print()
    print(label, source)
    print("  compiled resolve lines:", lines)
    print("  render(a=False, x='FROM-CONTEXT') ->", repr(rendered))
    print("  context lookups:", sorted(set(LoggingContext.lookups)))
    print(
        "  find_undeclared_variables:",
        sorted(meta.find_undeclared_variables(env.parse(source))),
    )

print()
source = CASES["R2 failing"]
for name, other in [
    ("enable_async=True", Environment(enable_async=True)),
    ("SandboxedEnvironment", SandboxedEnvironment()),
    ("undefined=StrictUndefined", Environment(undefined=StrictUndefined)),
]:
    result = meta.find_undeclared_variables(other.parse(source))
    print(f"{name}: find_undeclared_variables(R2) -> {sorted(result)}")

strict = Environment(undefined=StrictUndefined)
print(
    "StrictUndefined render(R2, a=False) without x in context ->",
    repr(strict.from_string(source).render(a=False)),
)
