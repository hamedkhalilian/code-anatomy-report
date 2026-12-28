#!/usr/bin/env python3
"""Run two programs on many input files and compare what they print.

  python3 compare_programs.py --a "python3 prog.py {file} 0.03" --b "python3 second.py {file} 0.03" --out result.txt inputs/*.csv

Make a few hundred random input files first, with real repeats of the sort key, zeros and
limits among them. Numbers, order and format are reported separately.
"""
import argparse, collections, re, subprocess
ap = argparse.ArgumentParser(); ap.add_argument('--a', required=True); ap.add_argument('--b', required=True); ap.add_argument('--out'); ap.add_argument('files', nargs='+'); o = ap.parse_args()
run = lambda c, f: subprocess.run(c.format(file=f), shell=True, capture_output=True, text=True, timeout=120)
num = lambda s: re.findall(r'-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', s); C = collections.Counter(); first = {}
for f in o.files:
    a, b = run(o.a, f), run(o.b, f)
    k = 'one stops with an error' if bool(a.returncode) != bool(b.returncode) else 'same bytes' if a.stdout == b.stdout else 'same lines, other order' if sorted(a.stdout.split('\n')) == sorted(b.stdout.split('\n')) else 'same numbers, other format' if num(a.stdout) == num(b.stdout) else 'different numbers'
    C[k] += 1; first.setdefault(k, f)
t = f'{len(o.files)} files: ' + ', '.join(f'{v} {k}' for k, v in C.most_common()) + '.\n' + ''.join(f'first case of "{k}": {f}\n' for k, f in first.items() if k != 'same bytes')
print(t, end=''); o.out and open(o.out, 'w').write(t)
