"""A4/A5 coverage union (comparison only, not part of either run).

Collects every template literal from both runs' test files (module-level AST
expressions that evaluate to a string containing Jinja markup), plus the
#1253 regression template from tests/test_regression.py, and evaluates them on
the jinja2 importable from the current interpreter. For each template it records:
  meta     = find_undeclared_variables
  outcomes = default and StrictUndefined render result for every assignment of
             values {False, True, [1], {'b': 0}} to the candidate names
  used     = names whose removal from the context changes the strict outcome
             for at least one assignment (runtime oracle, independent of meta)
Output: one JSON object (written to argv[4]). argv[5], if given, is the base
run's JSON; its candidate names are reused so all versions see identical contexts.
"""

import ast
import itertools
import json
import sys

import jinja2
from jinja2 import DictLoader
from jinja2 import Environment
from jinja2 import meta
from jinja2 import StrictUndefined

LOADER = {
    "inc.html": "<{{ x }}>",
    "lib.html": "{% macro show() %}[{{ x }}]{% endmacro %}{% set libv = x %}",
}
VALUES = [False, True, [1], {"b": 0}]


def templates_from(path):
    src = open(path).read()
    tree = ast.parse(src)
    ns = {}
    # evaluate module-level constant assignments (e.g. IF_ELSE_X) for BinOp templates
    for node in tree.body:
        if isinstance(node, ast.Assign):
            try:
                ns.update(
                    {
                        t.id: eval(
                            compile(ast.Expression(node.value), path, "eval"), ns
                        )
                        for t in node.targets
                        if isinstance(t, ast.Name)
                    }
                )
            except Exception:
                pass
    out = []

    def visit(node):
        if isinstance(node, (ast.BinOp, ast.Constant, ast.JoinedStr)):
            try:
                v = eval(compile(ast.Expression(node), path, "eval"), dict(ns))
                if isinstance(v, str) and ("{%" in v or "{{" in v):
                    out.append(v)
                    return
            except Exception:
                pass
        for c in ast.iter_child_nodes(node):
            visit(c)

    visit(tree)
    return out


def outcome(env, src, ctx):
    try:
        return "OK:" + env.from_string(src).render(**ctx)
    except Exception as e:
        return "EXC:" + type(e).__name__


def main():
    r1, r2, regr, out = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4]
    # names file: the base run's JSON, so every version renders the same contexts
    fixed = (
        {
            t["src"]: t["names"]
            for t in json.load(open(sys.argv[5]))["templates"]
            if "names" in t
        }
        if len(sys.argv) > 5
        else {}
    )
    srcs = {}
    for tag, p in (("run1", r1), ("run2", r2)):
        for t in templates_from(p):
            srcs.setdefault(t, set()).add(tag)
    t1253 = (
        "{% if True %}{{ a.b }}{% set a = 1 %}{% elif False %}{% set a = 2 %}"
        "{% else %}{% set a = 3 %}{% endif %}{{ a }}"
    )
    assert t1253.replace(" ", "") in open(regr).read().replace(
        '"\n        "', ""
    ).replace(" ", ""), "1253 template drifted"
    srcs.setdefault(t1253, set()).add("test_regression#1253")
    d_env = Environment(loader=DictLoader(LOADER))
    s_env = Environment(loader=DictLoader(LOADER), undefined=StrictUndefined)
    res = {"jinja2": jinja2.__file__, "templates": []}
    for src, tags in sorted(srcs.items()):
        rec = {"src": src, "from": sorted(tags)}
        try:
            rec["meta"] = sorted(meta.find_undeclared_variables(d_env.parse(src)))
        except Exception as e:
            rec["meta"] = "EXC:" + type(e).__name__
            res["templates"].append(rec)
            continue
        names = sorted(
            set(rec["meta"])
            | {"a", "b", "c", "d", "x", "seq", "output", "control"}
            & set(ascii_names(src))
        )
        names = fixed.get(src, names[:6])
        default, strict, used = {}, {}, set()
        for combo in itertools.product(VALUES, repeat=len(names)):
            ctx = dict(zip(names, combo))
            key = json.dumps(combo)
            default[key] = outcome(d_env, src, ctx)
            strict[key] = so = outcome(s_env, src, ctx)
            for n in names:
                if (
                    n not in used
                    and outcome(s_env, src, {k: v for k, v in ctx.items() if k != n})
                    != so
                ):
                    used.add(n)
        rec.update(names=names, used=sorted(used), default=default, strict=strict)
        res["templates"].append(rec)
    json.dump(res, open(out, "w"))


def ascii_names(src):
    import re

    return re.findall(r"[A-Za-z_][A-Za-z0-9_]*", src)


main()
