#!/usr/bin/env python3
"""Check a compiled report: LaTeX errors, wide boxes, smallest text; turn pages into images.

  python3 check_pdf.py report.pdf [--log report.log] [--png DIR] [--min-pt 6]
"""
import argparse, os, re, subprocess, sys
ap = argparse.ArgumentParser(); ap.add_argument('pdf'); ap.add_argument('--log'); ap.add_argument('--png'); ap.add_argument('--min-pt', type=float, default=6); o = ap.parse_args(); bad = 0
log = o.log or os.path.splitext(o.pdf)[0] + '.log'
if os.path.exists(log):
    s = open(log, errors='replace').read(); e = re.findall(r'^!.*', s, re.M); w = [float(x) for x in re.findall(r'Overfull \\[hv]box \(([\d.]+)pt', s)]; u = re.findall(r'undefined (?:references|citations)', s)
    print('errors', len(e), '| overfull boxes', len(w), 'widest', max(w, default=0), 'pt | undefined references', len(u)); bad |= bool(e or u or max(w, default=0) > 20)
else: print('no log file: errors NOT CHECKED'); bad = 1
try:
    import pdfplumber
    with pdfplumber.open(o.pdf) as p:
        for i, pg in enumerate(p.pages, 1):
            # line numbers, exponents and indices are small on purpose: count only runs of letters
            z = {}
            for x in pg.chars:
                if x['text'].isalpha(): z[round(x['size'], 1)] = z.get(round(x['size'], 1), 0) + 1
            small = {k: v for k, v in z.items() if k < o.min_pt and v > 8}
            if small: print(f'page {i}: letters below {o.min_pt} pt:', small); bad = 1
            low = max([x['bottom'] for x in pg.chars if x['bottom'] < pg.height * .93 and pg.width * .06 < x['x0'] < pg.width * .94] + [r['bottom'] for r in pg.rects] + [0]) / pg.height
            if low < .4: print(f'page {i}: only the top {low:.0%} is used; can it join a neighbour?')
        print(len(p.pages), 'pages')
except ImportError: print('pdfplumber missing: text size NOT CHECKED')
if o.png:
    os.makedirs(o.png, exist_ok=True); subprocess.run(['pdftoppm', '-r', '80', '-png', o.pdf, os.path.join(o.png, 'page')], check=True); print('images in', o.png, '- look at every one')
print('PROBLEMS' if bad else 'OK'); sys.exit(bool(bad))
