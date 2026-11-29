"""Summarise cov_{base,r1,r2}.json into the 62-compare-coverage evidence (comparison only)."""

import json
import sys

S = sys.argv[1]
D = {
    v: {t["src"]: t for t in json.load(open(f"{S}/cov_{v}.json"))["templates"]}
    for v in ("base", "r1", "r2")
}
srcs = sorted(D["base"])
print(
    "# 62 compare coverage: union of both runs' template literals + #1253 regression template"
)
for v in D:
    print(
        f"# {v}: jinja2 imported from {json.load(open(f'{S}/cov_{v}.json'))['jinja2']}"
    )
print(
    f"# templates: {len(srcs)} (run1 only {sum(D['base'][s]['from']==['run1'] for s in srcs)}, run2 only {sum(D['base'][s]['from']==['run2'] for s in srcs)}, shared/other {sum(len(D['base'][s]['from'])>1 or 'test_regression#1253' in D['base'][s]['from'] for s in srcs)})"
)
exc = [s for s in srcs if isinstance(D["base"][s]["meta"], str)]
print(
    f"# templates where meta raises on base (syntax-error fixtures etc.), skipped: {len(exc)}"
)
for s in exc:
    print("#   ", D["base"][s]["meta"], {v: D[v][s]["meta"] for v in D}, repr(s))
print(
    "# oracle: values {False, True, [1], {'b': 0}} for every candidate name (same names for all versions);"
)
print(
    "#   used = removal changes the StrictUndefined outcome; under = used - meta (contract violation); over = meta - used"
)
print()
for v in ("base", "r1", "r2"):
    under, over, rd, sd = [], 0, [], []
    for s in srcs:
        t, b = D[v][s], D["base"][s]
        if "default" not in t:
            continue
        u = set(t["used"]) - set(t["meta"])
        if u:
            under.append((s, sorted(u)))
        over += len(set(t["meta"]) - set(t["used"]))
        if t["default"] != b["default"]:
            rd.append(s)
        if t["strict"] != b["strict"]:
            sd.append(s)
    print(
        f"## {v}: templates with under-reports {len(under)}; over-reported names {over}; render diffs vs base: default {len(rd)}, strict {len(sd)}"
    )
    for s, u in under:
        print(f"  UNDER {u}  from={D['base'][s]['from']}  {s!r}")
    for s in sorted(set(rd) | set(sd)):
        b, t = D["base"][s], D[v][s]
        k = next(
            k
            for k in b["strict"]
            if b["strict"][k] != t["strict"][k] or b["default"][k] != t["default"][k]
        )
        n = sum(
            b["strict"][k2] != t["strict"][k2] or b["default"][k2] != t["default"][k2]
            for k2 in b["strict"]
        )
        print(
            f"  RENDER-DIFF {n}/{len(b['strict'])} ctxs  from={b['from']}  {s!r}\n      e.g. names={b['names']} values={k}: base default={b['default'][k]!r} strict={b['strict'][k]!r} | {v} default={t['default'][k]!r} strict={t['strict'][k]!r}"
        )
    print()
print("## per-template meta (base | r1 | r2), used set from base")
for s in srcs:
    if "default" not in D["base"][s]:
        continue
    m = [D[v][s]["meta"] for v in D]
    flag = "" if m[1] == m[2] else "  <-- fixes differ"
    print(f"  {m[0]} | {m[1]} | {m[2]}  used={D['base'][s]['used']}{flag}  {s!r}")
