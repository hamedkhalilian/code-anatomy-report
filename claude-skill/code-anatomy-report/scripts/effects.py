#!/usr/bin/env python3
"""Change one input at a time and measure the relative change of the target number.

  python3 effects.py --cmd "python3 prog.py {file} {market}" --set market=0.03 \\
        --file file=loans.csv --cols principal,rate,years [--target "TOTAL (\\S+)"] [--out effects.csv]

Decimal inputs are multiplied by 1.01, whole numbers below 1000 get +1 (in every row
of a column).
Inputs of zero do not change under a factor; they are reported as such.
"""
import argparse, csv, io, os, re, subprocess, tempfile
ap = argparse.ArgumentParser(); ap.add_argument('--cmd', required=True); ap.add_argument('--set', nargs='*', default=[]); ap.add_argument('--file'); ap.add_argument('--cols', default='')
ap.add_argument('--target', default=r'(-?[\d.]+(?:[eE][-+]?\d+)?)\s*$'); ap.add_argument('--out', default='effects.csv'); o = ap.parse_args()
v = dict(x.split('=', 1) for x in o.set); fn, path = o.file.split('=', 1) if o.file else (None, None)


def run(vals):
    p = subprocess.run(o.cmd.format(**vals), shell=True, capture_output=True, text=True, timeout=300); m = re.findall(o.target, p.stdout, re.M)
    return float(m[-1]) if p.returncode == 0 and m else None


def step(x):
    try: return str(int(x) + 1), '+1'
    except ValueError: return repr(float(x) * 1.01), 'x 1.01'


base = run({**v, **({fn: path} if fn else {})}); rows = [dict(input='(none)', change='', target=base, effect='')]
if base is None: raise SystemExit('the unchanged run gives no target number')


def note(name, how, r): rows.append(dict(input=name, change=how, target='stopped' if r is None else r, effect='' if r is None or not base else f'{(r / base - 1) * 100:+.3f} %'))


for k in v: n, how = step(v[k]); note(k, how, run({**v, **({fn: path} if fn else {}), k: n}))
for c in filter(None, o.cols.split(',')):
    R = list(csv.DictReader(open(path, encoding='utf-8-sig')))
    small = all(re.fullmatch(r'-?\d{1,3}', r[c]) for r in R); how = '+1' if small else 'x 1.01'   # large whole numbers behave like amounts
    for r in R: r[c] = str(int(r[c]) + 1) if small else repr(float(r[c]) * 1.01)
    with tempfile.NamedTemporaryFile('w', suffix='.csv', delete=False, newline='') as f: w = csv.DictWriter(f, R[0].keys()); w.writeheader(); w.writerows(R)
    note(c, how, run({**v, fn: f.name})); os.unlink(f.name)
w = csv.DictWriter(open(o.out, 'w', newline=''), rows[0].keys()); w.writeheader(); w.writerows(rows)
for r in rows: print(r)
