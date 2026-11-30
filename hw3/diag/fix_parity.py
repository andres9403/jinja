"""Part 3 gate f: base vs. patched parity of everything the change feeds.

The patched code (symbol tables) also drives code generation, so for every
template in the issue's tests and the oracle probes, and for every
combination of context values (same domain as `fix_oracle.py`), this records:

* the rendered output (or exception type): must be identical;
* the names the runtime asked the context for (`Environment.context_class`,
  the public hook from the Part 2 blast radius);
* the compiled `resolve(...)` lines;
* `meta.find_undeclared_variables`.

Usage (dump under each runtime, then compare):

    uv run --directory /tmp --isolated --no-project --with "jinja2==3.1.6" \
        --with "pytest==8.3.4" python -I <clone>/hw3/diag/fix_parity.py \
        dump <clone> /tmp/hw3-2069-parity-base.json
    uv run --no-sync python hw3/diag/fix_parity.py dump . \
        /tmp/hw3-2069-parity-patched.json
    uv run --no-sync python hw3/diag/fix_parity.py compare \
        /tmp/hw3-2069-parity-base.json /tmp/hw3-2069-parity-patched.json
"""

import importlib.util
import itertools
import json
import sys
from pathlib import Path

ORACLE_PATH = Path(__file__).with_name("fix_oracle.py")


def load_oracle():
    spec = importlib.util.spec_from_file_location("fix_oracle", ORACLE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def corpus(oracle, clone):
    sources = {}
    for case_id, source, _ in oracle.collect_cases(clone):
        sources.setdefault(source, case_id)
    _, tests = oracle.load_test_module(clone)
    render_lists = [
        ("render-control", tests.test_control_render_falls_back_to_context),
    ]
    for prefix, fn in render_lists:
        for param in fn.pytestmark[0].args[1]:
            sources.setdefault(param.values[0], f"{prefix}[{param.id}]")
    for param in tests.MATRIX_RENDER:
        sources.setdefault(param.values[0], f"matrix-render[{param.id}]")
    for case_id, source, _ in oracle.PROBES:
        sources.setdefault(source, f"probe[{case_id}]")
    return sources


def dump(clone, out_path):
    oracle = load_oracle()
    from jinja2.runtime import Context

    class LoggingContext(Context):
        lookups = set()

        def resolve_or_missing(self, key):
            LoggingContext.lookups.add(key)
            return super().resolve_or_missing(key)

    env = oracle.ENV
    env.context_class = LoggingContext
    data = {"jinja2": oracle.jinja2.__file__, "cases": {}}
    for source, case_id in corpus(oracle, clone).items():
        names = oracle.candidate_names(source)
        domain = oracle.domain_for(source)
        template = env.from_string(source)
        outputs = {}
        LoggingContext.lookups = set()
        for combo in itertools.product(range(len(domain)), repeat=len(names)):
            context = {
                n: domain[i]
                for n, i in zip(names, combo)
                if domain[i] is not oracle.MISSING
            }
            outputs[",".join(map(str, combo))] = oracle.outcome(template, context)
        code = env.compile(source, raw=True)
        data["cases"][case_id] = {
            "source": source,
            "outputs": outputs,
            "lookups": sorted(LoggingContext.lookups),
            "resolve_lines": sorted(
                ln.strip() for ln in code.splitlines() if "resolve(" in ln
            ),
            "meta": sorted(oracle.meta.find_undeclared_variables(env.parse(source))),
        }
    Path(out_path).write_text(json.dumps(data, indent=1, sort_keys=True))
    print("dumped", len(data["cases"]), "templates from", data["jinja2"])


def compare(base_path, patched_path):
    base = json.loads(Path(base_path).read_text())
    patched = json.loads(Path(patched_path).read_text())
    print("base runtime:   ", base["jinja2"])
    print("patched runtime:", patched["jinja2"])
    assert base["cases"].keys() == patched["cases"].keys(), "different corpora"
    combos = output_diffs = 0
    for case_id in sorted(base["cases"]):
        b, p = base["cases"][case_id], patched["cases"][case_id]
        combos += len(b["outputs"])
        diff = [k for k in b["outputs"] if b["outputs"][k] != p["outputs"].get(k)]
        output_diffs += len(diff)
        changes = []
        if diff:
            changes.append(f"OUTPUT DIFFERS in {len(diff)} combinations")
        if b["lookups"] != p["lookups"]:
            removed = sorted(set(b["lookups"]) - set(p["lookups"]))
            added = sorted(set(p["lookups"]) - set(b["lookups"]))
            changes.append(f"lookups -{removed} +{added}")
        if b["resolve_lines"] != p["resolve_lines"]:
            removed = sorted(set(b["resolve_lines"]) - set(p["resolve_lines"]))
            added = sorted(set(p["resolve_lines"]) - set(b["resolve_lines"]))
            changes.append(f"resolve lines -{removed} +{added}")
        if b["meta"] != p["meta"]:
            changes.append(f"meta {b['meta']} -> {p['meta']}")
        print(f"{case_id}: {'; '.join(changes) if changes else 'identical'}")
    print()
    print(f"templates: {len(base['cases'])}; render combinations compared: {combos}")
    print(f"combinations with a different output or exception: {output_diffs}")


if __name__ == "__main__":
    if sys.argv[1] == "dump":
        dump(sys.argv[2], sys.argv[3])
    else:
        compare(sys.argv[2], sys.argv[3])
