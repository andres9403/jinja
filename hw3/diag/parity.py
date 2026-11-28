"""Gate 3f: compare base vs patched runtime renders (from oracle_matrix JSON dumps)
and summarize generated-code differences. Usage: parity.py base.json patched.json"""
import json, sys
b, p = (json.load(open(f)) for f in sys.argv[1:3])
print("base   :", b["jinja2"]); print("patched:", p["jinja2"])
n = diff = 0
for key, case in b["cases"].items():
    for ctx, out in case["renders"].items():
        n += 1
        other = p["cases"][key]["renders"][ctx]
        if other != out:
            diff += 1
            print(f"RENDER DIFF {key} {ctx}: base={out!r} patched={other!r}")
print(f"{n} renders compared (sync + async), {diff} differ")
