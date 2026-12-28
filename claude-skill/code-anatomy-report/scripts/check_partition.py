#!/usr/bin/env python3
"""Check that the Level 1 blocks cover every line exactly once.

  python3 check_partition.py block_inventory.csv --root SOURCE_FOLDER

An equal sum is not enough (a gap and an overlap can cancel out), so the ranges are
compared one after the other. Exit code 1 if anything is wrong.
"""
import argparse, collections, csv, os, sys
ap = argparse.ArgumentParser(); ap.add_argument('csv'); ap.add_argument('--root', default='.'); ap.add_argument('--tex', help='also check that the \\codeblock ranges in this file are the same'); o = ap.parse_args()
by = collections.defaultdict(list); bad = 0; total = 0
for r in csv.DictReader(open(o.csv, encoding='utf-8-sig')): by[r['file']].append((int(r['start_line']), int(r['end_line']), r['block_id']))
for f, bl in sorted(by.items()):
    n = len(open(os.path.join(o.root, f), encoding='utf-8', errors='replace').read().splitlines()); nxt = 1; total += n; ok = True
    for a, b, i in sorted(bl):
        if a > nxt: print(f'{f}: GAP {nxt}-{a-1} before {i}'); ok = False
        if a < nxt: print(f'{f}: OVERLAP at {i}, starts {a}, expected {nxt}'); ok = False
        if b < a: print(f'{f}: {i} ends before it starts'); ok = False
        nxt = max(nxt, b + 1)
    if nxt != n + 1: print(f'{f}: blocks end at {nxt-1}, file has {n} lines'); ok = False
    if ok: print(f'{f}: {n} lines, {len(bl)} blocks, no gap, no overlap')
    bad += not ok
if o.tex:
    import re
    T = {(os.path.basename(f), int(a), int(b)) for f, a, b in re.findall(r'\\codeblock\{.*?\}\{(.*?)\}\{(\d+)\}\{(\d+)\}', open(o.tex, encoding='utf-8').read())}; C = {(os.path.basename(f), a, b) for f, bl in by.items() for a, b, _ in bl}
    print('report shows', sum(b - a + 1 for _, a, b in T), 'lines;', 'same ranges as the inventory' if T == C else f'DIFFERENT: {sorted(T ^ C)}'); bad += T != C
print(f'total {total} lines in {len(by)} files:', 'FAILED' if bad else 'complete'); sys.exit(bool(bad))
