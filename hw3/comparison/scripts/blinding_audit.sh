#!/usr/bin/env bash
# 60 blinding audit (comparison only): search run 2's artifacts and agent transcripts for run 1 identifiers.
# usage: blinding_audit.sh <run1 clone> <run2 clone> <workdir> [transcript dir]
set -uo pipefail
R1C=$1; R2C=$2; WD=$3; TD=${4:-}
BASE=15206881c006c79667fe5154fe80c01c65410679; R1=ada07c810dfab5d7aa00514e472f3950f9fcddf3; R2=d99b37e9b70aa5756e77b739c7b77d152765feda
mkdir -p "$WD"
echo "# 60 compare blinding audit"
echo "# run 1 identifiers: branch hw3/issue-2069 (whole word, '-loop' excluded); every SHA in $BASE..$R1 (full + short);"
echo "#   run 1 evidence/diag file names; phrases 'run 1', 'first run', 'earlier/previous attempt', 'single agent'"
echo "# run 2 corpus: diff $BASE..$R2, commit messages, hw3/ tree at $R2, PR #1 body/comments/reviews (gh), inline review comments"
{ git -C "$R1C" log --format=%H $BASE..$R1; git -C "$R1C" log --format=%h $BASE..$R1; } > "$WD/r1_shas.txt"
{ git -C "$R1C" ls-tree --name-only $R1 hw3/evidence/ hw3/diag/ | xargs -n1 basename; } > "$WD/r1_files.txt"
git -C "$R2C" diff $BASE..$R2 > "$WD/r2_diff.txt"
git -C "$R2C" log --format='%H%n%B' $BASE..$R2 > "$WD/r2_msgs.txt"
git -C "$R2C" grep -I -n '' $R2 -- hw3 > "$WD/r2_tree.txt"
gh pr view 1 -R andres9403/jinja --json title,body,comments,reviews > "$WD/r2_pr.json"
gh api --paginate repos/andres9403/jinja/pulls/1/comments > "$WD/r2_inline.json"
echo "# run 1 SHAs: $(wc -l < "$WD/r1_shas.txt"), run 1 file names: $(wc -l < "$WD/r1_files.txt"), inline review comments: $(python3 -c "import json;print(len(json.load(open('$WD/r2_inline.json'))))")"
echo
for f in r2_diff.txt r2_msgs.txt r2_tree.txt r2_pr.json; do
  echo "## $f"
  echo "-- branch name:"; grep -noP 'hw3/issue-2069(?![-\w])' "$WD/$f" | sort | uniq -c | head -20
  echo "-- run 1 SHAs:"; while read -r s; do grep -no "$s" "$WD/$f" | sed "s/^/   $s @ /" | head -5; done < "$WD/r1_shas.txt"
  echo "-- phrases:"; grep -noiP '\brun[ -]?1\b|first run|earlier attempt|previous attempt|single[- ]agent' "$WD/$f" | head -10
done
echo
echo "## context of every branch/SHA hit in run 2's hw3 tree (git grep at $R2)"
git -C "$R2C" grep -nP 'hw3/issue-2069(?![-\w])|ada07c8' $R2 -- hw3 tests | cut -c1-220
echo
echo "## context of 'first run' hits"
git -C "$R2C" grep -n 'first run' $R2 -- hw3 | cut -c1-220
echo
echo "## run 1 file names that also occur in run 2's corpus"
cat "$WD"/r2_tree.txt "$WD"/r2_pr.json "$WD"/r2_msgs.txt > "$WD/r2_all.txt"
while read -r f; do n=$(grep -c -F "$f" "$WD/r2_all.txt"); [ "$n" -gt 0 ] && echo "   $f: $n lines; run 2 has its own file of that name: $(git -C "$R2C" ls-tree -r --name-only $R2 hw3 | grep -c "/$f\$")"; done < "$WD/r1_files.txt"
echo "-- same-named diag script, content similarity:"
diff <(git -C "$R1C" show $R1:hw3/diag/inspect_symbols.py) <(git -C "$R2C" show $R2:hw3/diag/inspect_symbols.py) | grep -c '^[<>]' | sed 's/^/   differing lines: /'
echo "   run 1 lines: $(git -C "$R1C" show $R1:hw3/diag/inspect_symbols.py | wc -l), run 2 lines: $(git -C "$R2C" show $R2:hw3/diag/inspect_symbols.py | wc -l)"
if [ -n "$TD" ]; then
  echo; echo "## run 2 agent transcripts ($TD): tool-call inputs only"
  python3 - "$TD" "$WD/r1_shas.txt" <<'PY'
import json, re, sys, glob, collections
td, shas = sys.argv[1], [l.strip() for l in open(sys.argv[2])]
pat = re.compile(r'(/home/[^/]+/jinja(?![\w.-])|~/jinja(?![\w-])|hw3/issue-2069(?![-\w])|' + '|'.join(shas) + ')')
broad = re.compile(r'git (log|show|diff|checkout|switch|rev-list|cat-file)[^"\n]*(--all|--branches|--remotes|origin/(?!hw3/base|hw3/issue-2069-loop)[\w/.-]+)|reflog')
for f in sorted(glob.glob(td + '/*.jsonl')):
    models, hits, kinds, nb = collections.Counter(), [], collections.Counter(), 0
    for line in open(f):
        try: e = json.loads(line)
        except Exception: continue
        m = e.get('message') or {}
        if e.get('type') != 'assistant' or not isinstance(m.get('content'), list): continue
        if m.get('model'): models[m['model']] += 1
        for c in m['content']:
            if c.get('type') != 'tool_use': continue
            s = json.dumps(c.get('input'))
            for mm in pat.finditer(s):
                ctx = s[max(0, mm.start() - 60): mm.end() + 40]
                k = 'self-audit grep' if re.search(r'grep|re\.compile', s[max(0, mm.start() - 200): mm.start()]) else ('ref listing / not-read statement' if c['name'] in ('Write', 'Edit') else 'other')
                kinds[k] += 1; hits.append((e['timestamp'][:19], c['name'], k, ctx))
            for bm in broad.finditer(s):
                nb += 1; print('   BROAD-READ candidate', e['timestamp'][:19], c['name'], repr(s[max(0, bm.start() - 100): bm.end() + 60]))
    print(f"-- {f.split('/')[-1]}: models {dict(models)}; run-1 identifier hits {len(hits)} {dict(kinds)}; broad ref reads {nb}")
    for h in hits:
        if h[2] == 'other': print('   OTHER', h)
PY
fi
