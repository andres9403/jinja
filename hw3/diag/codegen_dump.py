"""Dump the 'resolve(...)' lines of generated code per matrix case (run under base and patched)."""
import os, re, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "tests"))
from jinja2 import Environment
from test_issue_2069 import MATRIX
RESOLVE = re.compile(r"resolve\(.*?\)")
for is_async in (False, True):
    env = Environment(enable_async=is_async)
    for prm in MATRIX:
        code = env.compile(prm.values[0], raw=True)
        print(f"{'async' if is_async else 'sync'}:{prm.id}: {sorted(set(RESOLVE.findall(code)))}")
