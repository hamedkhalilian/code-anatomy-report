#!/usr/bin/env python3
"""Call sites and applications of the bricks, taken from a trace of the backbone (any language).

  python3 usage_from_flow.py flow.json --elements elements.csv --bricks is_zero,net --tex usage.tex

Trace a file that holds bricks and backbone together. elements.csv: element_id,name,backbone_lines
with the line numbers of that file (a-b;c-d).
"""
import argparse, csv, json
ap = argparse.ArgumentParser(); ap.add_argument('flow'); ap.add_argument('--elements', required=True); ap.add_argument('--bricks', required=True); ap.add_argument('--tex'); ap.add_argument('--out', default='usage.json'); o = ap.parse_args()
F = json.load(open(o.flow)); B = o.bricks.split(','); C = {b: {} for b in B}; L = {n['id']: n['line'] for n in F['nodes']}
for e in F['edges']:
    b = e['to'][3:]
    if e['kind'] == 'arg' and b in C and L.get(e['from']): C[b][e['from']] = max(C[b].get(e['from'], 0), e['count'])
E = list(csv.DictReader(open(o.elements, encoding='utf-8-sig'))); M = {}
for e in E:
    R = [tuple(map(int, (q + '-' + q).split('-')[:2])) for q in e['backbone_lines'].split(';')]
    M[e['element_id']] = {b: sum(n for i, n in C[b].items() if any(x <= L[i] <= y for x, y in R)) for b in B}
json.dump(dict(call_sites={b: sorted(L[i] for i in C[b]) for b in B}, applications={b: sum(C[b].values()) for b in B}, matrix=M), open(o.out, 'w'), indent=1)
esc = lambda s: s.replace('_', r'\_')
if o.tex:
    t = '\\begin{tabular}{@{}l' + 'c' * len(B) + '@{}}\\toprule Element&' + '&'.join('\\rotatebox{60}{\\texttt{' + esc(b) + '}}' for b in B) + '\\\\\\midrule\n'
    for e in E: t += esc(e['element_id'] + ' ' + e['name']) + '&' + '&'.join(str(M[e['element_id']][b] or '') for b in B) + '\\\\\n'
    t += '\\midrule call sites&' + '&'.join(str(len(C[b])) for b in B) + '\\\\ applications&' + '&'.join(str(sum(C[b].values())) for b in B) + '\\\\\\bottomrule\\end{tabular}\n'; open(o.tex, 'w').write(t)
print({b: (len(C[b]), sum(C[b].values())) for b in B}); lost = {b: sum(C[b].values()) - sum(M[e][b] for e in M) for b in B}
if any(lost.values()): print('WARNING calls outside every element:', {k: v for k, v in lost.items() if v})
