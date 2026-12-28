#!/usr/bin/env python3
r"""Numbers for the report text as LaTeX commands, so that nobody types them.

  python3 make_values.py flow.json deletion.json > values.tex
Also writes observed.csv (every parameter, result and variable with observed type and range).
Gives \\valHalts \\valChanges \\valRemovable \\valStatements \\valTarget \\valSha \\valLanguage
\\valExit \\valNeverRan \\valPartners and \\hits{LINE} (executions of a line).
"""
import csv, json, sys
f, d = (json.load(open(p)) for p in sys.argv[1:3]); e = lambda s: ''.join({'_': r'\_', '%': r'\%', '&': r'\&', '#': r'\#', '$': r'\$'}.get(c, c) for c in str(s))
c = d['counts']; L = lambda x: ', '.join(map(str, x)) or 'none'
V = dict(Halts=c['HALTS'], Changes=c['CHANGES'], Removable=c['REMOVABLE'], Statements=sum(c.values()), Target=d.get('target', '?'), Sha=f['sha256'], Language=f['language'], Exit=(f['run'] or {}).get('exit', 'not run'), NeverRan=L(f['never_ran']), Partners=L(d['redundant_partner_lines']))
for k, v in V.items(): print(f'\\newcommand{{\\val{k}}}{{{e(v)}}}')
print(r'\newcommand{\hits}[1]{\csname hits#1\endcsname}'); print(''.join(f'\\expandafter\\def\\csname hits{k}\\endcsname{{{v}}}' for k, v in f['hits'].items()))

g = lambda x: '' if x is None else f'{x:.6g}' if isinstance(x, float) else str(x)
with open('observed.csv', 'w', newline='', encoding='utf-8') as h:
    w = csv.writer(h); w.writerow(['function', 'name', 'observed_type', 'times', 'values_seen'])
    for v in f['vars']: w.writerow([v['func'], v['name'], ' or '.join(v['types']), v['count'], g(v['lo']) if v['lo'] == v['hi'] and v['lo'] is not None else f"{g(v['lo'])} to {g(v['hi'])}" if v['lo'] is not None else '; '.join(v['examples'])])
