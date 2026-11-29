"""Part 3 gate c: independent runtime oracle for every written expectation.

The oracle never calls `meta` or the symbol tracker. It renders a template
for every combination of context values of the names that appear in it
(a fixed domain plus the template's own string constants, so branches that
compare with a literal are reachable). Every present value is wrapped in a
`Tracked` proxy that records when the template actually *uses* it (truth
test, str, iteration, comparison, arithmetic, attribute/item access, call).
A name is "used from the context" if its value is used in some combination,
or if changing only that name's value changes the output or exception. That
is the contract of `find_undeclared_variables` read semantically: the names
the template uses from the context on some execution path, including reads
whose result is later discarded. An eager `resolve()` that fetches a value
and never touches it does not count.

Cases come from `tests/test_issue_2069.py` itself: the `test_repro_*`
functions (source and expected set read from their AST and evaluated in the
module's namespace), the `meta` control parameters and `MATRIX_META`. So the
oracle checks exactly what the tests assert. Section B probes known
limitations and out-of-scope (non-goal) inputs.

Run it against the base runtime, i.e. the released 3.1.6 = `base_sha`,
outside the clone; the script verifies that the imported modules are
byte-identical to `base_sha`:

    uv run --directory /tmp --isolated --no-project --with "jinja2==3.1.6" \
        --with "pytest==8.3.4" python -I <clone>/hw3/diag/fix_oracle.py <clone>

and against the patched clone:

    uv run --no-sync python hw3/diag/fix_oracle.py .
"""

import ast
import hashlib
import importlib.util
import itertools
import subprocess
import sys
from pathlib import Path

import jinja2
from jinja2 import DictLoader
from jinja2 import Environment
from jinja2 import meta
from jinja2 import nodes

BASE_SHA = "15206881c006c79667fe5154fe80c01c65410679"
MISSING = object()
DOMAIN = [MISSING, False, "P1", [1, 2]]

ENV = Environment(
    loader=DictLoader({"one.html": "{% set v = 1 %}", "two.html": "{% set v = 2 %}"})
)

PROBES = [
    # (id, source, contract value)
    (
        "L1-conditional-then-unconditional-set-in-branch",
        "{% if a %}{% if d %}{% set x = 3 %}{% endif %}{% set x = 4 %}{% else %}"
        "{% set x = 5 %}{% endif %}{{ x }}",
        {"a", "d"},
    ),
    (
        "L2-partial-if-then-covering-if",
        "{% if a %}{% set x = 1 %}{% endif %}{% if b %}{% set x = 2 %}{% else %}"
        "{% set x = 3 %}{% endif %}{{ x }}",
        {"a", "b"},
    ),
    (
        "L3-loop-target-same-name-before-if",
        "{% for x in seq %}{{ x }}{% endfor %}{% if a %}{% set x = 1 %}{% else %}"
        "{% set x = 2 %}{% endif %}{{ x }}",
        {"a", "seq"},
    ),
    (
        "A1-set-on-some-paths-never-read",
        "{% if a %}{% set x = 1 %}{% endif %}",
        {"a"},
    ),
    (
        "A1b-macro-defined-in-one-branch",
        "{% if a %}{% macro m() %}{{ x }}{% endmacro %}{{ m() }}{% set x = 1 %}"
        "{% else %}{% set x = 2 %}{% endif %}{{ x }}",
        {"a", "x"},
    ),
    (
        "S4-macro-in-both-branches",
        "{% if a %}{% macro m() %}1{% endmacro %}{% else %}"
        "{% macro m() %}2{% endmacro %}{% endif %}{{ m() }}",
        {"a"},
    ),
    (
        "S5-import-in-both-branches",
        "{% if a %}{% import 'one.html' as x %}{% else %}"
        "{% import 'two.html' as x %}{% endif %}{{ x.v }}",
        {"a"},
    ),
]


def load_test_module(clone):
    path = Path(clone) / "tests" / "test_issue_2069.py"
    spec = importlib.util.spec_from_file_location("test_issue_2069", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return path, module


def collect_cases(clone):
    """Return [(id, source, expected)] for every meta assertion in the tests."""
    path, module = load_test_module(clone)
    cases = []
    tree = ast.parse(path.read_text())
    for fn in tree.body:
        if not (isinstance(fn, ast.FunctionDef) and fn.name.startswith("test_repro_")):
            continue
        source = expected = None
        for node in ast.walk(fn):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Attribute)
                and node.func.attr == "parse"
            ):
                expr = ast.Expression(node.args[0])
                source = eval(compile(expr, str(path), "eval"), vars(module))
            if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare):
                expr = ast.Expression(node.test.comparators[0])
                expected = eval(compile(expr, str(path), "eval"), vars(module))
        cases.append((fn.name, source, expected))
    control = module.test_control_still_reported_when_context_is_used
    for param in control.pytestmark[0].args[1]:
        cases.append((f"control[{param.id}]", *param.values))
    for param in module.MATRIX_META:
        cases.append((f"matrix[{param.id}]", *param.values))
    return cases


class Tracked:
    """Wraps a context value and records the name when the value is used."""

    def __init__(self, name, value, log):
        self._name, self._value, self._log = name, value, log

    def _use(self):
        self._log.add(self._name)
        return self._value

    def __bool__(self):
        return bool(self._use())

    def __str__(self):
        return str(self._use())

    def __iter__(self):
        return iter(self._use())

    def __len__(self):
        return len(self._use())

    def __eq__(self, other):
        return self._use() == other

    def __ne__(self, other):
        return self._use() != other

    def __hash__(self):
        return id(self)

    def __add__(self, other):
        return self._use() + other

    def __radd__(self, other):
        return other + self._use()

    def __getitem__(self, key):
        return self._use()[key]

    def __contains__(self, item):
        return item in self._use()

    def __call__(self, *args, **kwargs):
        return self._use()(*args, **kwargs)

    def __getattr__(self, attr):
        if attr.startswith("__"):
            raise AttributeError(attr)
        return getattr(self._use(), attr)


def candidate_names(source):
    names = {n.name for n in ENV.parse(source).find_all(nodes.Name) if n.ctx == "load"}
    return sorted(names - set(ENV.globals))


def domain_for(source):
    consts = {
        n.value
        for n in ENV.parse(source).find_all(nodes.Const)
        if isinstance(n.value, str)
    }
    return DOMAIN + sorted(consts)


def outcome(template, context):
    try:
        return template.render(**context)
    except Exception as exc:  # an exception is an observable outcome too
        return f"ERR:{type(exc).__name__}"


def runtime_used(source):
    """Names whose context value is used, or changes the outcome, somewhere."""
    names = candidate_names(source)
    domain = domain_for(source)
    template = ENV.from_string(source)
    results = {}
    touched = set()
    for combo in itertools.product(range(len(domain)), repeat=len(names)):
        context = {
            n: Tracked(n, domain[i], touched)
            for n, i in zip(names, combo)
            if domain[i] is not MISSING
        }
        results[combo] = outcome(template, context)
    used = set(touched)
    for pos, name in enumerate(names):
        if name in used:
            continue
        for combo, out in results.items():
            for alt in range(len(domain)):
                other = combo[:pos] + (alt,) + combo[pos + 1 :]
                if results[other] != out:
                    used.add(name)
                    break
            if name in used:
                break
    return used


def file_hashes(clone):
    """Compare the imported analysis modules with base_sha."""
    pkg = Path(jinja2.__file__).parent
    rows = []
    for rel in ("idtracking.py", "compiler.py", "meta.py", "runtime.py"):
        here = hashlib.sha256((pkg / rel).read_bytes()).hexdigest()[:16]
        base = subprocess.run(
            ["git", "-C", str(clone), "show", f"{BASE_SHA}:src/jinja2/{rel}"],
            capture_output=True,
        ).stdout
        rows.append((rel, here, hashlib.sha256(base).hexdigest()[:16]))
    return rows


def main(clone):
    print("jinja2:", jinja2.__version__, "from", jinja2.__file__)
    print("python:", sys.version.split()[0])
    for rel, here, base in file_hashes(clone):
        same = "== base_sha" if here == base else "!= base_sha"
        print(f"  {rel}: sha256[:16]={here} {same}")

    print()
    print("Section A: written expectation vs. runtime oracle (and meta here)")
    disagree = 0
    for case_id, source, expected in collect_cases(clone):
        used = runtime_used(source)
        got = meta.find_undeclared_variables(ENV.parse(source))
        verdict = "AGREE" if used == expected else "DISAGREE"
        disagree += verdict == "DISAGREE"
        print(
            f"{verdict:8} {case_id}: expected={sorted(expected)} "
            f"oracle={sorted(used)} meta={sorted(got)}"
        )
    print(f"Section A disagreements: {disagree}")

    print()
    print("Section B: limitation and non-goal probes (not asserted)")
    for case_id, source, contract in PROBES:
        used = runtime_used(source)
        got = meta.find_undeclared_variables(ENV.parse(source))
        print(f"{case_id}: {source}")
        print(
            f"   contract={sorted(contract)} oracle={sorted(used)} meta={sorted(got)}"
            f" {'(meta matches contract)' if got == contract else '(meta differs)'}"
        )


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
