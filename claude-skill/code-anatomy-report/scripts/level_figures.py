#!/usr/bin/env python3
"""Draw three of the four level figures from the inventories.

  python3 level_figures.py --blocks block_inventory.csv --elements elements.csv
        --bricks brick_inventory.csv --backbone BACKBONE_FILE --root SOURCE --out figs

elements.csv: element_id,name,block_id,bricks   (blocks and bricks separated by ;)
brick_inventory.csv needs brick_id,name,source_locations (file:a-b;...),applications
and may have decision (yes/no). Writes fig_stack, fig_shrinkage, fig_fanout (.tex).
The fourth figure, the vertical slice, is written in the report with \\codeslice.
"""
import argparse, csv, math, os, re
ap = argparse.ArgumentParser()
for x in ('blocks', 'elements', 'bricks', 'backbone'): ap.add_argument('--' + x, required=True)
ap.add_argument('--root', default='.'); ap.add_argument('--out', default='figs'); o = ap.parse_args(); os.makedirs(o.out, exist_ok=True)
rd = lambda p: list(csv.DictReader(open(p, encoding='utf-8-sig'))); B, L2, K = rd(o.blocks), rd(o.elements), rd(o.bricks)
esc = lambda s: re.sub(r'([&%$#_{}])', r'\\\1', s)
W = 700
known = {k['brick_id'] for k in K}; ids = {b['block_id'] for b in B}
for e in L2:
    assert set(e['block_id'].split(';')) <= ids, f'{e["element_id"]}: unknown block {e["block_id"]}'
    for k in filter(None, e['bricks'].split(';')): assert k in known, f'{e["element_id"]}: unknown brick {k}'
lonely = known - {k for e in L2 for k in e['bricks'].split(';')}
if lonely: print('WARNING bricks used by no element:', sorted(lonely))
# figure 1: stack
has = {b for e in L2 for b in e['block_id'].split(';')}; t = '\\begin{tikzpicture}[x=1bp,y=1bp]\n'; P = {}


def row(items, y, key, name, style):
    global t
    step = W / len(items); w = min(step - 8, 150)
    if w < 48: print(f'WARNING {len(items)} boxes in one row: draw this figure per module')
    for i, x in enumerate(items):
        P[x[key]] = 'p' + re.sub(r'\W', '', x[key])
        t += f'\\node[{style(x)},text width={w-8:.0f}bp] ({P[x[key]]}) at ({step*(i+.5):.0f},{y}) {{\\textbf{{{esc(x[key])}}}\\\\{esc(x[name])}}};\n'


row(B, 260, 'block_id', 'name', lambda x: 'levelone' if x['block_id'] in has else 'levelplain')
row(L2, 130, 'element_id', 'name', lambda x: 'leveltwo'); row(K, 0, 'brick_id', 'name', lambda x: 'levelthree')
for y, s in ((260, 'Level 1'), (130, 'Level 2'), (0, 'Level 3')): t += f'\\node[anchor=east,font=\\bfseries\\small] at (-6,{y}) {{{s}}};\n'
for i, e in enumerate(L2):
    for b in e['block_id'].split(';'): t += f'\\draw[contains] ({P[b]}.south) -- ({P[e["element_id"]]}.north);\n'
    for k in filter(None, e['bricks'].split(';')): t += f'\\draw[uses] ({P[e["element_id"]]}.south) -- ({P[k]}.north);\n'
t += f'\\draw[contains] ({W/2-150},-62) -- +(30,0) node[right,font=\\small,text=black] {{contains}};\\draw[uses] ({W/2+30},-62) -- +(30,0) node[right,font=\\small,text=black] {{uses}};\n'
open(os.path.join(o.out, 'fig_stack.tex'), 'w').write(t + '\\end{tikzpicture}\n')
# figure 2: shrinkage
code = lambda p: [l for l in open(p, encoding='utf-8', errors='replace').read().splitlines()]
real = lambda ls: sum(bool(l.strip()) and not l.strip().startswith(('#', '//', '--', '%')) for l in ls)
fs = sorted({b['file'] for b in B}); src = [l for f in fs for l in code(os.path.join(o.root, f))]
bl = {(f, n) for k in K for loc in k['source_locations'].split(';') for f, a, b in [re.match(r'(.+):(\d+)(?:-(\d+))?$', loc.strip()).groups()] for n in range(int(a), int(b or a) + 1)}
bars = [('all lines', len(src)), ('code lines', real(src)), ('backbone lines', real(code(o.backbone))), ('brick lines', len(bl))]
t = '\\begin{tikzpicture}[x=1bp,y=1bp]\n'
for i, (n, v) in enumerate(bars):
    w = 330 * v / max(1, bars[0][1]); t += f'\\node[anchor=east,font=\\small] at (-6,{-30*i}) {{{n}}};\\fill[levelcolor{"ABCD"[i]}] (0,{-30*i-7}) rectangle ({w:.1f},{-30*i+7});\\node[anchor=west,font=\\small] at ({w+4:.1f},{-30*i}) {{{v}}};\n'
blank = sum(not l.strip() for l in src); com = bars[0][1] - bars[1][1] - blank
why = [' and '.join(x for x in (blank and f'{blank} blank', com and f'{com} comment') if x) or 'none', 'removable lines, joined functions', 'loops, branches, input and output']
for i, r in enumerate(why):
    t += f'\\node[anchor=west,font=\\footnotesize\\itshape,text=black!65] at (4,{-30*i-15}) {{{bars[i][1]-bars[i+1][1]} fewer: {r}}};\n'
open(os.path.join(o.out, 'fig_shrinkage.tex'), 'w').write(t + '\\end{tikzpicture}\n'); print(bars)
# figure 3: fan-out, log scale
K = sorted(K, key=lambda k: -float(k['applications'])); top = max(1, math.log10(max(float(k['applications']) for k in K) + 1)); t = '\\begin{tikzpicture}[x=1bp,y=1bp]\n'
for i, k in enumerate(K):
    v = float(k['applications']); w = 280 * math.log10(v + 1) / top; d = k.get('decision', '').lower().startswith('y')
    t += f'\\node[anchor=east,font=\\small] at (-6,{-24*i}) {{{esc(k["brick_id"])} {esc(k["name"])}}};\\fill[{"levelcolorC" if d else "levelcolorB"}] (0,{-24*i-7}) rectangle ({w:.1f},{-24*i+7});\\node[anchor=west,font=\\small] at ({w+4:.1f},{-24*i}) {{{v:g}{" (decides)" if d else ""}}};\n'
open(os.path.join(o.out, 'fig_fanout.tex'), 'w').write(t + '\\end{tikzpicture}\n')
