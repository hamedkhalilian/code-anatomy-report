#!/usr/bin/env python3
"""Deletion test in three grades: HALTS, CHANGES, REMOVABLE.

  python3 deletion_test.py SRC --cmd "python3 loans.py loans.csv 0.03" [--dir FOLDER]
        [--outputs FILE ...] [--units units.csv --noop TEXT] [--mask REGEX] [--target REGEX] [--out deletion.json]

Without --target the target output is ALL of stdout plus --outputs. Name the same target
in the report: with another target other lines are removable.
Every run happens in a fresh temporary copy of FOLDER (default: folder of SRC).
CAUTION: it runs damaged versions of the program. Removing a guard can let a dangerous
line run. Use it only on code without effects outside its folder, or with stubs.
Python: the units are all statements. Other languages: give units.csv with start,end
and a no-op that keeps the syntax valid (R: NULL, Java: ;). In a compiled language a
unit whose removal breaks compilation is HALTS for a syntactic reason; say so.
"""
import argparse, ast, csv, json, os, re, shutil, subprocess, sys, tempfile, time
ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('--cmd', required=True); ap.add_argument('--dir'); ap.add_argument('--outputs', nargs='*', default=[])
ap.add_argument('--units'); ap.add_argument('--noop', default='pass'); ap.add_argument('--mask'); ap.add_argument('--target', help='only stdout lines matching this expression are the target'); ap.add_argument('--out', default='deletion.json')
ap.add_argument('--max-runs', type=int, default=2000)
o = ap.parse_args()
root = os.path.abspath(o.dir or os.path.dirname(os.path.abspath(o.src))); rel = os.path.relpath(os.path.abspath(o.src), root)
text = open(o.src, encoding='utf-8').read(); lines = text.splitlines(); cache = {}; runs = 0; limit = 120


def variant(removed):
    out = lines[:]
    for a, b in removed:
        ind = out[a - 1][:len(out[a - 1]) - len(out[a - 1].lstrip())]
        out[a - 1] = ind + o.noop
        for i in range(a, b): out[i] = ''
    return '\n'.join(out) + '\n'


def run(removed):
    global runs
    key = tuple(sorted(removed))
    if key in cache: return cache[key]
    runs += 1
    if runs > o.max_runs: sys.exit(f'more than {o.max_runs} runs: test blocks instead of statements (--units)')
    with tempfile.TemporaryDirectory() as t:
        d = os.path.join(t, 'w'); shutil.copytree(root, d, ignore=shutil.ignore_patterns('.git', '__pycache__'))
        open(os.path.join(d, rel), 'w', encoding='utf-8').write(variant(removed))
        for f in o.outputs:
            if os.path.exists(os.path.join(d, f)): os.remove(os.path.join(d, f))
        try:
            p = subprocess.run(o.cmd, shell=True, cwd=d, capture_output=True, timeout=limit, stdin=subprocess.DEVNULL)
            so = p.stdout.decode('utf-8', 'replace')
            fs = [open(os.path.join(d, f), 'rb').read() if os.path.exists(os.path.join(d, f)) else None for f in o.outputs]
            if o.mask:
                so = re.sub(o.mask, '#', so); fs = [x and re.sub(o.mask.encode(), b'#', x) for x in fs]
            if o.target: so = '\n'.join(l for l in so.splitlines() if re.search(o.target, l))
            res = (p.returncode, so, fs)
        except subprocess.TimeoutExpired: res = ('timeout', '', [None] * len(o.outputs))
    cache[key] = res; return res


t0 = time.time(); base = run([]); took = time.time() - t0; cache.clear(); second = run([])
if base != second: sys.exit('NOISE: two unchanged runs differ. Fix the seed or give --mask with a regular expression.')
if base[0] != 0: sys.exit(f'the unchanged program ends with {base[0]}; use a valid sample')
limit = max(5, 10 * took)


def grade(removed):
    r = run(removed)
    if r == base: return 'REMOVABLE'
    if r[0] != base[0] or (base[1] and not r[1]) or any(x is not None and y is None for x, y in zip(base[2], r[2])): return 'HALTS'
    return 'CHANGES'


if o.units: units = [(int(r['start']), int(r['end'])) for r in csv.DictReader(open(o.units))]
else:
    starts = {}
    for s in ast.walk(ast.parse(text)):
        if isinstance(s, ast.stmt):
            a = min([s.lineno] + [d.lineno for d in getattr(s, 'decorator_list', [])])
            if text.splitlines()[a - 1][:s.col_offset].strip() or isinstance(s, ast.Pass): continue   # not the first on its line
            if a not in starts or s.end_lineno > starts[a]: starts[a] = s.end_lineno
    units = sorted(starts.items())
    # an elif is an If statement of its own, but it cannot be replaced alone
    units = [u for u in units if not lines[u[0] - 1].lstrip().startswith(('elif', 'else'))]
g = {u: grade([u]) for u in units}


def fixpoint(order):
    gone = []
    while True:
        n = len(gone)
        for u in order:
            if any(a <= u[0] and u[1] <= b for a, b in gone): continue
            trial = [x for x in gone if not (u[0] <= x[0] and x[1] <= u[1])] + [u]
            if grade(trial) == 'REMOVABLE': gone = trial
        if len(gone) == n: return sorted(gone)
        # a removed parent can absorb children, so compare content on the next pass
        if fixpoint.seen == sorted(gone): return sorted(gone)
        fixpoint.seen = sorted(gone)


fixpoint.seen = None; back = fixpoint(units[::-1]); fixpoint.seen = None; front = fixpoint(units)
cover = lambda us: {n for a, b in us for n in range(a, b + 1) if lines[n - 1].strip()}
cb, cf = cover(back), cover(front)
first = [u for u in units if g[u] == 'REMOVABLE']
res = dict(command=o.cmd, target=o.target or 'all of standard output' + (' and ' + ', '.join(o.outputs) if o.outputs else ''), runs=runs, evidence='MEASURED',
           counts={k: sum(v == k for v in g.values()) for k in ('HALTS', 'CHANGES', 'REMOVABLE')},
           units=[dict(start=a, end=b, grade=g[a, b]) for a, b in units],
           fixed_point_last_to_first=back, fixed_point_first_to_last=front,
           redundant_partner_lines=sorted(cb ^ cf),
           removable_alone_but_kept=[u for u in first if not set(range(u[0], u[1] + 1)) & cb],
           removable_only_after_others=sorted(n for n in cb if n not in cover(first)),
           all_first_pass_deletions_together=grade([u for u in first if not any(v != u and v[0] <= u[0] and u[1] <= v[1] for v in first)]))
json.dump(res, open(o.out, 'w'), indent=1)
bb = os.path.splitext(o.out)[0] + '_backbone' + os.path.splitext(o.src)[1]
keep = [l for l in variant(back).split('\n') if l.strip()]
if o.src.endswith('.py'):           # drop a no-op wherever the syntax does not need it
    for i in range(len(keep) - 1, -1, -1):
        if keep[i].strip() == o.noop:
            trial = keep[:i] + keep[i + 1:]
            try: ast.parse('\n'.join(trial)); keep = trial
            except SyntaxError: pass
keep = '\n'.join(keep) + '\n'
open(bb, 'w', encoding='utf-8').write(keep)
print(json.dumps({k: v for k, v in res.items() if k != 'units'}, indent=1)); print('backbone:', bb, len(keep.splitlines()), 'of', len(lines), 'lines')
