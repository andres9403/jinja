"""Phase 3 review round 1: measure compile/analysis cost, base vs. patched.

Checks finding `compile-cost-unmeasured`. Both sides use the same Python
interpreter and dependencies: "base" is a disposable copy of the candidate's
`src/` with only `jinja2/idtracking.py` replaced by its `base_sha` version,
"patched" is the clone's `src/`. Each measurement runs in a fresh child
process that puts its `src` first on `sys.path` (the imported file and its
hash are printed). It times `env.compile(src, raw=True)` plus
`meta.find_undeclared_variables(env.parse(src))`, best of 5, and runs the
children in alternating order to reduce drift. Run from the clone root:

    uv run --no-sync python hw3/diag/fix_r1_compile_cost.py
"""

import hashlib
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

BASE_SHA = "15206881c006c79667fe5154fe80c01c65410679"
CLONE = Path.cwd()
BASE_COPY = Path("/tmp/hw3-2069-cost-base")
IF_ELSE = "{% if a %}{% set x = 1 %}{% else %}{% set x = 2 %}{% endif %}{{ x }}"


def nested_for(depth, body):
    src = body
    for level in reversed(range(depth)):
        src = f"{{% for i{level} in s %}}{src}{{% endfor %}}"
    return src


def shapes():
    elifs = "".join(
        f"{{% elif a == {i} %}}{{% for j in s %}}{{{{ j }}}}{{% endfor %}}"
        for i in range(1, 1000)
    )
    per_level = IF_ELSE * 20
    deep60 = per_level
    for level in reversed(range(60)):
        deep60 = f"{{% for i{level} in s %}}{per_level}{deep60}{{% endfor %}}"
    return {
        "reporter example (3-branch if/elif/else)": (
            "{% if c == 1 %}{% set o = 1 %}{% elif c == 2 %}{% set o = 2 %}"
            "{% else %}{% set o = 3 %}{% endif %}{{ o }}"
        ),
        "2000 flat for loops, each with an all-branches if": (
            ("{% for i in s %}" + IF_ELSE + "{% endfor %}") * 2000
        ),
        "for nested 60 deep, 20 all-branches ifs per level": deep60,
        "for nested 120 deep, one if/else innermost": nested_for(120, IF_ELSE),
        "999 elifs, each with a for loop": (
            "{% if a == 0 %}{% for j in s %}{{ j }}{% endfor %}"
            + elifs
            + "{% else %}x{% endif %}"
        ),
    }


def child(src_dir):
    sys.path.insert(0, src_dir)
    import jinja2
    from jinja2 import Environment
    from jinja2 import meta

    env = Environment()
    result = {
        "jinja2": jinja2.__file__,
        "idtracking_sha": hashlib.sha256(
            (Path(jinja2.__file__).parent / "idtracking.py").read_bytes()
        ).hexdigest()[:16],
        "timings_ms": {},
    }
    for name, source in shapes().items():
        best = None
        for _ in range(5):
            start = time.perf_counter()
            env.compile(source, raw=True)
            meta.find_undeclared_variables(env.parse(source))
            elapsed = (time.perf_counter() - start) * 1000
            best = elapsed if best is None else min(best, elapsed)
        result["timings_ms"][name] = round(best, 1)
    print(json.dumps(result))


def run_child(src_dir):
    out = subprocess.run(
        [sys.executable, __file__, "--child", str(src_dir)],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return json.loads(out)


def main():
    if BASE_COPY.exists():
        shutil.rmtree(BASE_COPY)
    shutil.copytree(
        CLONE / "src", BASE_COPY / "src", ignore=shutil.ignore_patterns("__pycache__")
    )
    base_bytes = subprocess.run(
        ["git", "show", f"{BASE_SHA}:src/jinja2/idtracking.py"],
        cwd=CLONE,
        capture_output=True,
        check=True,
    ).stdout
    (BASE_COPY / "src/jinja2/idtracking.py").write_bytes(base_bytes)
    base_hash = hashlib.sha256(base_bytes).hexdigest()[:16]
    print("base_sha idtracking.py sha256[:16]:", base_hash)
    print("python:", sys.version.split()[0], sys.executable)

    runs = {"base": [], "patched": []}
    for order in (("base", "patched"), ("patched", "base")):
        for side in order:
            src = BASE_COPY / "src" if side == "base" else CLONE / "src"
            runs[side].append(run_child(src))
    for side, results in runs.items():
        first = results[0]
        sha = first["idtracking_sha"]
        print(f"{side}: {first['jinja2']} idtracking sha256[:16]={sha}")

    print()
    print("| template | base ms | patched ms | ratio |")
    print("|---|---|---|---|")
    for name in runs["base"][0]["timings_ms"]:
        b = min(r["timings_ms"][name] for r in runs["base"])
        p = min(r["timings_ms"][name] for r in runs["patched"])
        print(f"| {name} | {b} | {p} | x{p / b:.2f} |")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--child":
        child(sys.argv[2])
    else:
        main()
