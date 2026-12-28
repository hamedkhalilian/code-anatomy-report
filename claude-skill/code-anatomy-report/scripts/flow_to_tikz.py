#!/usr/bin/env python3
"""Draw the views of flow.json as TikZ. Needs Graphviz (dot).

  python3 flow_to_tikz.py flow.json --out figs [--deletion deletion.json] [--layout layout.json]
        [--only FUNCTION] [--lines A-B] [--width 495]

Writes view_a.tex (functions), view_<function>.tex (statements), views.json (sizes) and
layout_auto.json (positions). Copy positions you changed by hand to layout.json, for
example {"view_main": {"35": [120, 300]}}; the next run keeps them.
Exit code 2 if a figure would be shrunk below 80 % or has too many boxes: narrow it
with --only and --lines.
"""
import argparse, collections, json, math, os, re, subprocess, sys
ap = argparse.ArgumentParser(); ap.add_argument('flow'); ap.add_argument('--out', default='figs'); ap.add_argument('--deletion'); ap.add_argument('--layout')
ap.add_argument('--only'); ap.add_argument('--lines'); ap.add_argument('--width', type=float, default=495); ap.add_argument('--max-nodes', type=int, default=18)
o = ap.parse_args(); os.makedirs(o.out, exist_ok=True)
F = json.load(open(o.flow, encoding='utf-8')); N = {n['id']: n for n in F['nodes']}; grade = {}
if o.deletion:
    us = json.load(open(o.deletion))['units']
    grade = {str(u['start']): u['grade'] for u in us}
manual = json.load(open(o.layout)) if o.layout and os.path.exists(o.layout) else {}
M = {'\\': r'\textbackslash{}', '&': r'\&', '%': r'\%', '$': r'\$', '#': r'\#', '_': r'\_', '{': r'\{', '}': r'\}', '~': r'\textasciitilde{}', '^': r'\textasciicircum{}', '<': r'\textless{}', '>': r'\textgreater{}', '"': r'\textquotedbl{}', "'": r'\textquotesingle{}'}
esc = lambda s: ''.join(M.get(c, c if ord(c) < 128 else '?') for c in s)
short = lambda s, n: s if len(s) <= n else s[:n - 3] + '...'


def text(i):
    n = N[i]; t = n['text'].rstrip(':')
    return f'{n["line"]}: {short(t, 28)}' if n['kind'] == 'statement' else short(t.replace('()', '( )'), 32)


TL = 26


def label(items):   # items: (var, type, count)
    c = {x[2] for x in items}; rows = [v + (f': {short(t, TL)}' if t and TL else '') for v, t, _ in items]
    if len(rows) > 5: rows = rows[:4] + [f'and {len(items) - 4} more']
    if len(c) == 1: return '\n'.join(rows) + f' \u00d7{c.pop()}'
    return '\n'.join(f'{r} \u00d7{x[2]}' for r, x in zip(rows, items)) if len(items) <= 5 else '\n'.join(rows)


def dot(nodes, edges, frame, rank):
    q = json.dumps
    d = f'digraph{{rankdir={rank};nodesep=.28;ranksep=.42;node[shape=box,fontname=Courier,fontsize=10,height=.32];edge[fontname=Helvetica,fontsize=9];\n'
    if frame: d += 'subgraph cluster_f{margin=10;' + ''.join(f'{q(i)}[label={q(text(i))}];' for i in nodes if N[i]['func'] == frame) + '}\n'
    d += ''.join(f'{q(i)}[label={q(text(i))}];' for i in nodes if not frame or N[i]['func'] != frame)
    for (a, b), (l, n, k) in edges.items(): d += f'{q(a)}->{q(b)}[label={q(l)}];\n'
    return json.loads(subprocess.run(['dot', '-Tjson'], input=d + '}', capture_output=True, text=True, check=True).stdout)


sizes, auto, bad = {}, {}, False


def draw(name, sel, frame=None):
    """Shorten the types, then leave them out, before giving up on a readable size."""
    global TL, bad
    was = bad
    for TL in (26, 14, 0):
        bad = was; draw1(name, group(sel), frame)
        if name not in sizes or sizes[name]['scale'] >= .8: break
    if name in sizes and TL < 26: sizes[name]['note'] = 'types shortened' if TL else 'types left out: say so in the caption'


def draw1(name, edges, frame=None):
    global bad
    nodes = sorted({x for e in edges for x in e}, key=lambda i: (N[i]['line'] or 0, i))
    if not nodes: return
    best = None
    for rank in ('TB', 'LR'):
        j = dot(nodes, edges, frame, rank); w, h = map(float, j['bb'].split(',')[2:]); 
        for land, W, H in ((False, o.width, 690), (True, 720, 440)):
            s = min(1, W / w, H / h)
            if best is None or s > best[0] + .05 and best[0] < .8: best = (s, j, w, h, land)
        if best[0] >= .8: break
    s, j, w, h, land = best; man = manual.get(name, {}); pos = {}; ids = {}
    warn = [] if s >= .8 else [f'scale {s:.2f} is below 0.80']
    if len(nodes) > o.max_nodes: warn.append(f'{len(nodes)} boxes')
    sizes[name] = dict(width=w, height=h, scale=round(s, 2), landscape=land, nodes=len(nodes), warning='; '.join(warn)); bad |= bool(warn)
    t = '\\begin{tikzpicture}[x=1bp,y=1bp]\n'; key = {i: f'n{k}' for k, i in enumerate(nodes)}; body = ''
    for x in j['objects']:
        if x['name'].startswith('cluster'):
            a, b, c, d = x['bb'].split(',')
            t += f'\\draw[flowlane] ({a},{b}) rectangle ({c},{d});\n\\node[anchor=south west,font=\\footnotesize\\bfseries,text=black!70] at ({a},{d}) {{{esc(frame)}}};\n'; continue
        i = ids[x['_gvid']] = x['name']; p = man.get(i) or [float(v) for v in x['pos'].split(',')]; pos[i] = p
        st = 'flowio' if N[i]['kind'] == 'io' else 'flowentry' if N[i]['kind'] == 'entry' else {'HALTS': 'flowhalts', 'CHANGES': 'flowchanges', 'REMOVABLE': 'flowremovable'}.get(grade.get(i), 'flowplain')
        body += f'\\node[{st},minimum width={float(x["width"])*72:.0f}bp,minimum height={float(x["height"])*72:.0f}bp] ({key[i]}) at ({p[0]:g},{p[1]:g}) {{{esc(text(i))}}};\n'
    auto[name] = {i: [round(v, 1) for v in p] for i, p in pos.items()}
    t += body
    for e in j['edges']:
        a, b = ids[e['tail']], ids[e['head']]; l, n, k = edges[a, b]; lw = f'line width={0.5 + 0.6 * math.log10(n + 1):.2f}pt'
        lab = '\\\\'.join(re.sub(r'\?(\d+)$', r'$\\times$\1', esc(r)) for r in l.split('\n'))
        if a in man or b in man:
            pa, pb = pos[a], pos[b]; path = f'({key[a]}) -- ({key[b]})'; lp = f'{(pa[0]+pb[0])/2:g},{(pa[1]+pb[1])/2:g}'
        else:
            ps = e['pos'].split(' '); end = ps[0][2:]; ps = ps[1:]; lp = e['lp']
            path = f'({ps[0]})' + ''.join(f' .. controls ({ps[i]}) and ({ps[i+1]}) .. ({ps[i+2]})' for i in range(1, len(ps), 3)) + f' -- ({end})'
        t += f'\\draw[{k},{lw}] {path};\n\\node[flowlabel] at ({lp}) {{{lab}}};\n'
    open(os.path.join(o.out, name + '.tex'), 'w').write(t + '\\end{tikzpicture}\n')


def group(sel):
    g = collections.OrderedDict()
    for (a, b, k), items in sel.items():
        l, n = label(items), max(x[2] for x in items)
        if (a, b) in g: g[a, b] = (g[a, b][0] + '\n' + l, max(n, g[a, b][1]), g[a, b][2])
        else: g[a, b] = (l, n, k)
    return g


# view A: one box per function
A = collections.OrderedDict()
home = lambda i: i if N[i]['kind'] == 'io' else 'in:' + N[i]['func']
for e in F['edges']:
    a, b = home(e['from']), home(e['to'])
    if a == b and e['kind'] != 'arg': continue
    if e['kind'] == 'data' : k = 'flowdata'
    else: k = 'flowreturn' if e['kind'] == 'return' else 'flowdata'
    v = 'returns' if e['var'] == 'return' and e['kind'] == 'return' else e['var']
    d = A.setdefault((a, b, k), collections.OrderedDict())
    t, c = d.get(v, (set(), 0)); d[v] = (t | set(filter(None, e['type'].split('|'))), c + e['count'])
for x in {x for a, b, _ in A for x in (a, b)} - set(N): N[x] = dict(id=x, kind='entry', func=x[3:], line=None, text='main program' if x == 'in:<module>' else x[3:] + '()')
A = {k: [(v, '|'.join(sorted(t)), c) for v, (t, c) in d.items()] for k, d in A.items()}
if not o.only and not o.lines: draw('view_a', A)
# one view per function
lo, hi = map(int, o.lines.split('-')) if o.lines else (0, 10**9)
for f in sorted({n['func'] for n in F['nodes'] if n['kind'] == 'statement'}):
    if o.only and f != o.only: continue
    B = collections.OrderedDict()
    for e in F['edges']:
        if e['kind'] in ('arg', 'return'): continue
        a, b = N[e['from']], N[e['to']]
        if f not in (a['func'], b['func']) or any(x['kind'] == 'statement' and not lo <= x['line'] <= hi for x in (a, b)): continue
        B.setdefault((e['from'], e['to'], 'flowloop' if e['loop'] else 'flowdata'), []).append((e['var'], e['type'] if e['kind'] == 'data' else '', e['count']))
    slug = 'view_' + (re.sub(r'\W+', '_', f).strip('_') or 'x') + (f'_{lo}_{hi}' if o.lines else '')
    draw(slug, B, f)
def merged(name, new):
    p = os.path.join(o.out, name)
    old = json.load(open(p)) if os.path.exists(p) else {}
    return {**old, **new}


auto, allsizes = merged('layout_auto.json', auto), merged('views.json', sizes)
json.dump(auto, open(os.path.join(o.out, 'layout_auto.json'), 'w'), indent=1); json.dump(allsizes, open(os.path.join(o.out, 'views.json'), 'w'), indent=1)
for k, v in sizes.items(): print(k, v)
sys.exit(2 if bad else 0)
