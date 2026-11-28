"""Independent oracle for the #2069 matrix (gate 3c).

Run with the UNPATCHED 3.1.6 runtime first on PYTHONPATH (git archive of the
base, outside the clone). It does not call meta or inspect idtracking. For each
template it derives the set of undeclared names from runtime behaviour only:

  * a name that is never assigned anywhere in the template (no Name(ctx=store/param))
    and is loaded can only come from the context -> undeclared;
  * an assigned name is undeclared iff providing it in the context changes
    the rendered output for SOME assignment of the other names
    (domain: missing, False, True, 0, 1, 2, 3).

The base runtime resolves every branch-assigned name from the context (it
over-approximates), so a context value that matters is always visible there.

Usage: python oracle_matrix.py <out.json>   # also prints the comparison
"""
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tests"))
import jinja2  # noqa: E402
from jinja2 import Environment, nodes  # noqa: E402
from test_issue_2069 import MATRIX  # noqa: E402

EXTRA = {  # Part 1 reproductions/controls, same contract
    "repro-reporter": ("{% if control == 'something' %}{% set output = 1 %}{% elif control == 'something else' %}{% set output = 2 %}{% else %}{% set output = 3 %}{% endif %}{{ output }}", {"control"}),
    "repro-if-else": ("{% if c %}{% set o = 1 %}{% else %}{% set o = 2 %}{% endif %}{{ o }}", {"c"}),
    "repro-multi-elif": ("{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}{% elif c == 3 %}{% set o = 3 %}{% else %}{% set o = 4 %}{% endif %}{{ o }}", {"c"}),
    "repro-block-set": ("{% if c %}{% set o %}x{% endset %}{% else %}{% set o %}y{% endset %}{% endif %}{{ o }}", {"c"}),
    "ctrl-if-only": ("{% if c %}{% set o = 1 %}{% endif %}{{ o }}", {"c", "o"}),
    "ctrl-1253": ("{% if True %}{{ a.b }}{% set a = 1 %}{% elif False %}{% set a = 2 %}{% else %}{% set a = 3 %}{% endif %}{{ a }}", {"a"}),
}


class Sentinel:
    def __init__(self, name):
        self.name = name

    def __str__(self):
        return f"<CTX:{self.name}>"

    def __getattr__(self, attr):
        return self

    def __iter__(self):
        return iter([self])

    def __call__(self, *a, **k):
        return self


DOMAIN = [None, False, True, 0, 1, 2, 3]  # None = not provided


def render(tmpl, ctx):
    try:
        return tmpl.render(**{k: v for k, v in ctx.items() if v is not None})
    except Exception as e:  # an error is an observable outcome too
        return f"!{type(e).__name__}"


def oracle(env, source):
    ast = env.parse(source)
    names = {n.name for n in ast.find_all(nodes.Name)} - set(env.globals)
    stored = {n.name for n in ast.find_all(nodes.Name) if n.ctx in ("store", "param")}
    # template-defined names that are not Name nodes (fixed after attempt 1)
    stored |= {m.name for m in ast.find_all(nodes.Macro)}
    stored |= {i.target for i in ast.find_all(nodes.Import)}
    stored |= {
        (n[1] if isinstance(n, tuple) else n)
        for f in ast.find_all(nodes.FromImport)
        for n in f.names
    }
    tmpl = env.from_string(source)
    undeclared = {n for n in names if n not in stored}
    renders = {}
    for name in sorted(names & stored):
        others = sorted(names - {name})
        for combo in itertools.product(DOMAIN, repeat=len(others)):
            ctx = dict(zip(others, combo))
            without = render(tmpl, {**ctx, name: None})
            with_ = render(tmpl, {**ctx, name: Sentinel(name)})
            if without != with_:
                undeclared.add(name)
                break
    # sample of renders for parity (gate 3f): all combos of all names
    allnames = sorted(names)
    for combo in itertools.product([None, False, True, 1, 2], repeat=min(len(allnames), 4)):
        ctx = dict(zip(allnames, combo))
        renders[repr(sorted(ctx.items(), key=str))] = render(tmpl, ctx)
    return undeclared, renders


cases = [(p.id, p.values[0], p.values[1]) for p in MATRIX]
cases += [(k, s, e) for k, (s, e) in EXTRA.items()]
out = {"jinja2": jinja2.__file__, "cases": {}}
print("jinja2 runtime:", jinja2.__version__, jinja2.__file__)
disagree = 0
for is_async in (False, True):
    env = Environment(enable_async=is_async)
    for cid, src, expected in cases:
        got, renders = oracle(env, src)
        ok = got == set(expected)
        disagree += not ok
        key = f"{'async' if is_async else 'sync'}:{cid}"
        out["cases"][key] = {"oracle": sorted(got), "expected": sorted(expected), "renders": renders}
        print(f"{key:45s} expected={sorted(expected)} oracle={sorted(got)} -> {'AGREE' if ok else 'DISAGREE'}")
print(f"{disagree} disagreement(s) between written expectations and runtime oracle")
json.dump(out, open(sys.argv[1], "w"), indent=1, sort_keys=True)
