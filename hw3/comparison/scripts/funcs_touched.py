"""List functions whose lines a unified diff changes (new-file side), via ast (comparison only)."""

import ast
import re
import sys

patch, newfile = sys.argv[1], sys.argv[2]
tree = ast.parse(open(newfile).read())
spans = [
    (f"{c.name}.{n.name}" if c else n.name, n.lineno, n.end_lineno)
    for c in [None] + [x for x in tree.body if isinstance(x, ast.ClassDef)]
    for n in (tree.body if c is None else c.body)
    if isinstance(n, ast.FunctionDef)
]
changed, ln = set(), 0
for line in open(patch):
    m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", line)
    if m:
        ln = int(m.group(1))
        continue
    if line.startswith("+") and not line.startswith("+++"):
        changed.add(ln)
        ln += 1
    elif line.startswith("-") and not line.startswith("---"):
        changed.add(ln)
    elif ln:
        ln += 1
print(sorted({name for name, a, b in spans for ln_ in changed if a <= ln_ <= b}))
