#!/usr/bin/env python3
"""Count call sites and applications of the bricks in a Python backbone, and make the matrix.

  python3 brick_usage.py L2_backbone.py L3_bricks.py --elements elements.csv [--tex usage.tex] -- ARGS

elements.csv needs element_id,name,backbone_lines (a-b). Brick functions are matched by
name; brick_inventory.csv should carry the same names in its column signature.
"""
import argparse, ast, collections, contextlib, csv, importlib.util, io, json, os, sys
a = sys.argv[1:]; k = a.index('--') if '--' in a else len(a)
ap = argparse.ArgumentParser(); ap.add_argument('l2'); ap.add_argument('l3'); ap.add_argument('--elements', required=True); ap.add_argument('--tex'); ap.add_argument('--out', default='usage.json')
o = ap.parse_args(a[:k]); args = a[k + 1:]
bricks = [f.name for f in ast.parse(open(o.l3).read()).body if isinstance(f, ast.FunctionDef)]
sites = collections.defaultdict(list)
for x in ast.walk(ast.parse(open(o.l2).read())):
    if isinstance(x, ast.Call):
        n = x.func.attr if isinstance(x.func, ast.Attribute) else getattr(x.func, 'id', None)
        if n in bricks: sites[n].append(x.lineno)
name = os.path.splitext(os.path.basename(o.l3))[0]; spec = importlib.util.spec_from_file_location(name, o.l3); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); sys.modules[name] = m
runs = collections.Counter(); per = collections.Counter()
def wrap(n, f):
    def g(*p, **q):
        runs[n] += 1; per[n, sys._getframe(1).f_lineno] += 1; return f(*p, **q)
    return g
for n in bricks: setattr(m, n, wrap(n, getattr(m, n)))
sys.argv = [o.l2] + args
with contextlib.redirect_stdout(io.StringIO()): exec(compile(open(o.l2).read(), o.l2, 'exec'), {'__name__': '__main__', '__file__': o.l2})
E = list(csv.DictReader(open(o.elements, encoding='utf-8-sig'))); M = {}
for e in E:
    r = [tuple(map(int, (q + '-' + q).split('-')[:2])) for q in e['backbone_lines'].split(';')]
    M[e['element_id']] = {n: sum(c for (b, l), c in per.items() if b == n and any(x <= l <= y for x, y in r)) for n in bricks if any(x <= l <= y for l in sites[n] for x, y in r)}
json.dump(dict(call_sites={n: sites[n] for n in bricks}, applications={n: runs[n] for n in bricks}, matrix=M), open(o.out, 'w'), indent=1)
esc = lambda s: s.replace('_', r'\_')
if o.tex:
    t = '\\begin{tabular}{@{}l' + 'c' * len(bricks) + '@{}}\\toprule Element&' + '&'.join('\\rotatebox{60}{\\texttt{' + esc(n) + '}}' for n in bricks) + '\\\\\\midrule\n'
    for e in E: t += esc(e['element_id'] + ' ' + e['name']) + '&' + '&'.join(str(M[e['element_id']].get(n, '')) for n in bricks) + '\\\\\n'
    t += '\\midrule call sites&' + '&'.join(str(len(sites[n])) for n in bricks) + '\\\\ applications&' + '&'.join(str(runs[n]) for n in bricks) + '\\\\\\bottomrule\\end{tabular}\n'; open(o.tex, 'w').write(t)
print({n: (len(sites[n]), runs[n]) for n in bricks})
