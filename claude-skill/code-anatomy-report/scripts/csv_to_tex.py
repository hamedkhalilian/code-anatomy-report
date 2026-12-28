#!/usr/bin/env python3
"""CSV to a longtable that breaks over pages.

  python3 csv_to_tex.py table.csv --cols name,declared_type,unit [--widths 2,3,2] [--mono name] > table.tex
Widths are relative. Cells are escaped, so formulas belong in the text, not in the CSV.
"""
import argparse, csv
ap = argparse.ArgumentParser(); ap.add_argument('csv'); ap.add_argument('--cols'); ap.add_argument('--widths'); ap.add_argument('--mono', default=''); ap.add_argument('--require', default='', help='stop if one of these columns is missing'); o = ap.parse_args()
req = [x for x in o.require.split(',') if x]
rows = list(csv.DictReader(open(o.csv, encoding='utf-8-sig'))); cols = o.cols.split(',') if o.cols else list(rows[0]); mono = o.mono.split(',')
if set(req) - set(rows[0]): raise SystemExit(f'missing columns: {sorted(set(req) - set(rows[0]))}')
M = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#', '_': r'\_\allowbreak{}', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}', '<': r'\textless{}', '>': r'\textgreater{}'}
esc = lambda s: ''.join(M.get(c, c) for c in (s or ''))
w = [float(x) for x in o.widths.split(',')] if o.widths else [1] * len(cols); k = sum(w); n = len(cols)
spec = ''.join(f'>{{\\raggedright\\arraybackslash}}p{{\\dimexpr {x/k:.4f}\\linewidth-{2*(n-1)/n:.4f}\\tabcolsep\\relax}}' for x in w)
print('{\\footnotesize\\setlength{\\tabcolsep}{3pt}\\begin{longtable}{@{}' + spec + '@{}}\\toprule')
print(' & '.join('\\textbf{' + esc(c.replace('_', ' ')) + '}' for c in cols) + r' \\\midrule\endhead\bottomrule\endfoot')
for r in rows: print(' & '.join('\\texttt{' + esc(r.get(c)) + '}' if c in mono else esc(r.get(c)) for c in cols) + r' \\')
print('\\end{longtable}}')
