#!/usr/bin/env python3
"""Run a Python program and record how data flows through its own source file.

  python3 trace_python.py SRC.py [--out flow.json] [--no-values] [--max-events N] -- ARGS...

Runs SRC in the current directory, so call it from a scratch copy.
flow.json holds: run (command, exit code, stdout), nodes, edges (variable, observed
type, how often the reading statement ran), vars (observed types and ranges), hits (executions per line).
Known limits: one source file; attribute and element changes count as a change of the
whole object; flow through library callbacks and threads is not followed.
"""
import argparse, ast, collections, contextlib, hashlib, io, json, os, platform, sys, time, types

ap = argparse.ArgumentParser()
ap.add_argument('src'); ap.add_argument('--out', default='flow.json')
ap.add_argument('--no-values', action='store_true', help='do not store example values')
ap.add_argument('--max-events', type=int, default=3_000_000)
argv = sys.argv[1:]
cut = argv.index('--') if '--' in argv else len(argv)
opt = ap.parse_args(argv[:cut]); args = argv[cut + 1:]
SRC = os.path.abspath(opt.src); raw = open(SRC, 'rb').read(); code_text = raw.decode('utf-8-sig')
lines = code_text.splitlines(); tree = ast.parse(code_text)

COMPOUND = (ast.For, ast.AsyncFor, ast.While, ast.If, ast.With, ast.AsyncWith, ast.Try, ast.Match)
DEFS = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
S = {}          # statement line -> dict(func, r, w, kind, end)
at = {}         # any line -> statement line


def names(nodes):
    r, w, bound = set(), set(), set()
    for top in nodes:
        for x in ast.walk(top):
            if isinstance(x, ast.comprehension):
                bound |= {y.id for y in ast.walk(x.target) if isinstance(y, ast.Name)}
            elif isinstance(x, ast.Lambda):
                bound |= {a.arg for a in x.args.args}
            elif isinstance(x, ast.Name):
                (r if isinstance(x.ctx, ast.Load) else w).add(x.id)
            elif isinstance(x, (ast.Subscript, ast.Attribute)) and not isinstance(x.ctx, ast.Load):
                y = x.value
                while isinstance(y, (ast.Subscript, ast.Attribute)): y = y.value
                if isinstance(y, ast.Name): w.add(y.id)
            elif isinstance(x, ast.AugAssign) and isinstance(x.target, ast.Name):
                r.add(x.target.id)
    for top in nodes:   # x.append(...) as a whole statement changes x
        if isinstance(top, ast.Expr) and isinstance(top.value, ast.Call) and isinstance(top.value.func, ast.Attribute):
            y = top.value.func.value
            if isinstance(y, ast.Name): w.add(y.id)
    return r - bound, w - bound


def calls(nodes):
    for top in nodes:
        for x in ast.walk(top):
            if isinstance(x, ast.Call):
                f = x.func; n = f.id if isinstance(f, ast.Name) else f.attr if isinstance(f, ast.Attribute) else None
                star = any(isinstance(a, ast.Starred) for a in x.args) or any(k.arg is None for k in x.keywords)
                yield n, len(x.args), {k.arg for k in x.keywords}, star, isinstance(f, ast.Attribute)


def omitted(up, code, f):
    """Parameters the calling statement leaves to their default value."""
    if not up or not up['cur']: return set()
    parts = f.split('.'); own = parts[-2] if parts[-1] == '__init__' and len(parts) > 1 else parts[-1]
    c = [x for x in S[up['cur']].get('calls', []) if x[0] == own]
    if len(c) != 1 or c[0][3]: return set()
    ps = code.co_varnames[:code.co_argcount + code.co_kwonlyargcount]; pos = c[0][1]
    if ps and ps[0] in ('self', 'cls'): pos += 1
    return set(ps) - set(ps[:min(pos, code.co_argcount)]) - c[0][2]


def visit(body, func):
    for s in body:
        if isinstance(s, DEFS):
            visit(s.body, (func + '.' if func != '<module>' else '') + s.name); continue
        if isinstance(s, (ast.Import, ast.ImportFrom, ast.Pass, ast.Global, ast.Nonlocal)): continue
        head = [s]
        if isinstance(s, (ast.For, ast.AsyncFor)): head = [s.iter, s.target]
        elif isinstance(s, (ast.While, ast.If)): head = [s.test]
        elif isinstance(s, (ast.With, ast.AsyncWith)): head = [y for i in s.items for y in (i.context_expr, i.optional_vars) if y]
        elif isinstance(s, ast.Match): head = [s.subject]
        elif isinstance(s, ast.Try): head = []
        r, w = names(head)
        src = ' '.join(ast.unparse(h) for h in head)
        last = s.body[0].lineno - 1 if isinstance(s, COMPOUND) and getattr(s, 'body', None) else s.end_lineno
        S.setdefault(s.lineno, dict(func=func, r=set(), w=set(), src='', once=None))
        d = S[s.lineno]; d.setdefault('calls', []).extend(calls(head)); d['r'] |= r; d['w'] |= w; d['src'] += src
        if isinstance(s, (ast.For, ast.AsyncFor, ast.With, ast.AsyncWith)): d['once'] = s.end_lineno
        for n in range(s.lineno, max(last, s.lineno) + 1): at[n] = s.lineno
        for part in ('body', 'orelse', 'finalbody'): visit(getattr(s, part, []) or [], func)
        for h in getattr(s, 'handlers', []): visit(h.body, func)
        for c in getattr(s, 'cases', []): visit(c.body, func)


CLASSES = set()


def classes(node, pre):
    for c in ast.iter_child_nodes(node):
        p = pre + c.name + '.' if isinstance(c, DEFS) else pre
        if isinstance(c, ast.ClassDef): CLASSES.add(p[:-1])
        classes(c, p)


classes(tree, '')
visit(tree.body, '<module>')
E = collections.Counter(); T = collections.defaultdict(set); hits = collections.Counter()
V = {}; files = {}; live = {}; events = 0; truncated = False
GEN = 0x20 | 0x80 | 0x200


def tname(v):
    t = type(v).__name__
    if hasattr(v, 'shape') and not callable(getattr(v, 'shape')): return f'{t}{tuple(v.shape)}'
    if isinstance(v, (list, tuple, set, dict)) and v:
        k = {type(x).__name__ for x in list(v.values() if isinstance(v, dict) else v)[:50]}
        return f'{t}[{"|".join(sorted(k))}]'
    return t


def see(func, var, v):
    d = V.setdefault((func, var), dict(types=set(), count=0, lo=None, hi=None, examples=[]))
    d['count'] += 1; d['types'].add(tname(v))
    if opt.no_values: return
    if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v:
        d['lo'] = v if d['lo'] is None else min(d['lo'], v); d['hi'] = v if d['hi'] is None else max(d['hi'], v)
    elif len(d['examples']) < 3:
        try:
            x = repr(v); x = x if len(x) <= 45 else x[:42] + '...'
            if x not in d['examples']: d['examples'].append(x)
        except Exception: pass


def caller(fr):
    """Nearest traced frame above; steps over comprehensions, lambdas and library frames."""
    fr = fr.f_back
    while fr and id(fr) not in live: fr = fr.f_back
    return live[id(fr)] if fr else None


def is_data(v): return not (callable(v) or isinstance(v, types.ModuleType))


def edge(a, b, var, t, kind='data'):
    E[a, b, var, kind] += 1
    if t: T[a, b, var, kind].add(t)


def fname(fr):
    q = fr.f_code.co_qualname if hasattr(fr.f_code, 'co_qualname') else fr.f_code.co_name
    return q.replace('.<locals>', '')


def tracer(fr, ev, arg):
    global events, truncated
    if fr.f_code.co_filename != SRC: return None
    f = fname(fr)
    if '<lambda>' in f or 'comp>' in f or 'genexpr>' in f: return None
    events += 1
    if events > opt.max_events: truncated = True; sys.settrace(None); return None
    k = id(fr)
    if ev == 'call':
        if k in live: return tracer               # generator resumed
        st = live[k] = dict(frame=fr, last={}, cur=None, func=f)
        if f == '<module>' or f in CLASSES: return tracer
        n = fr.f_code.co_argcount + fr.f_code.co_kwonlyargcount
        n += bool(fr.f_code.co_flags & 4) + bool(fr.f_code.co_flags & 8)
        up = caller(fr); gone = omitted(up, fr.f_code, f)
        for v in fr.f_code.co_varnames[:n]:
            if v not in fr.f_locals: continue
            st['last'][v] = 'in:' + f; see(f, v, fr.f_locals[v])
            if v in gone: edge('default', 'in:' + f, v, tname(fr.f_locals[v]), 'arg')
            elif up and up['cur']: edge(up['cur'], 'in:' + f, v, tname(fr.f_locals[v]), 'arg')
        if up and up['cur'] and not n: edge(up['cur'], 'in:' + f, 'call', '', 'arg')
        return tracer
    st = live.get(k)
    if st is None: return tracer
    if ev == 'line':
        L = at.get(fr.f_lineno)
        # a statement over several lines, or with a comprehension, reports its lines
        # again and again; it is still one execution
        if L is not None and st['cur'] == L and 'pending' in st: return tracer
        settle(st, fr, fr.f_lineno)
        if L is None: return tracer
        d = S[L]; prev = st['cur']; st['cur'] = L; hits[L] += 1
        again = d['once'] and prev is not None and L <= prev <= d['once']
        for v in () if again else sorted(d['r']):
            if v in fr.f_locals: val, src = fr.f_locals[v], st['last'].get(v)
            elif v in fr.f_globals: val, src = fr.f_globals[v], glob.get(v)
            else: continue
            if src and is_data(val): edge(src, L, v, tname(val))
        st['pending'] = L
    elif ev == 'return':
        settle(st, fr)
        up = caller(fr)
        if arg is not None and st['func'] not in CLASSES | {'<module>'}:
            see(st['func'], 'return', arg)
            if up and up['cur'] and st['cur']: edge(st['cur'], up['cur'], 'return', tname(arg), 'return')
        if not fr.f_code.co_flags & GEN: live.pop(k, None)
    return tracer


glob = {}


def settle(st, fr, nxt=None):
    """After a statement ran: remember it as last writer and look at what it wrote."""
    L = st.pop('pending', None)
    if L is None: return
    end = S[L]['once']
    if end and not (nxt and L < nxt <= end): return      # the header only ended its loop or block
    for v in S[L]['w']:
        st['last'][v] = L
        if st['func'] == '<module>' or v not in fr.f_locals: glob[v] = L
        val = fr.f_locals.get(v, fr.f_globals.get(v))
        if val is not None and is_data(val): see(st['func'], v, val)


def audit(ev, a):
    if ev != 'open' or not isinstance(a[0], str): return
    p = os.path.abspath(a[0])
    if p.endswith(('.py', '.pyc', '.so', '.pyd')) or p.startswith((sys.prefix, sys.base_prefix, '/proc', '/dev')): return
    fr = sys._getframe(1)
    while fr and id(fr) not in live: fr = fr.f_back
    if fr and live[id(fr)]['cur']:
        write = any(c in str(a[1]) for c in 'wax+') if a[1] else bool((a[2] or 0) & 3)
        n = os.path.basename(p); c = live[id(fr)]['cur']; files['file:' + n] = n
        edge(c, 'file:' + n, 'text', '', 'io') if write else edge('file:' + n, c, 'text', '', 'io')


sys.argv = [opt.src] + args; sys.path[0] = os.path.dirname(SRC)
mod = types.ModuleType('__main__'); mod.__file__ = SRC; me = sys.modules['__main__']; sys.modules['__main__'] = mod
buf, err, code = io.StringIO(), '', 0
compiled = compile(code_text, SRC, 'exec'); sys.addaudithook(audit)
with contextlib.redirect_stdout(buf):
    sys.settrace(tracer)
    try: exec(compiled, mod.__dict__)
    except SystemExit as e: code = e.code if isinstance(e.code, int) else 0 if e.code is None else 1; err = '' if isinstance(e.code, int) or e.code is None else str(e.code)
    except BaseException as e: code, err = 1, f'{type(e).__name__}: {e}'
    finally: sys.settrace(None)
sys.modules['__main__'] = me
for L, n in hits.items():
    s = S[L]['src']
    if 'print(' in s or 'sys.stdout' in s: E[L, 'stdout', 'text', 'io'] = n
    if 'sys.argv' in s or 'parse_args' in s: E['args', L, 'argv', 'io'] = n
    if 'environ' in s or 'getenv' in s: E['env', L, 'environment', 'io'] = n
    if 'input(' in s: E['user', L, 'typed text', 'io'] = n
label = dict(stdout='standard output', args='arguments', env='environment', user='keyboard', default='default values', **files)
ids = {x for a, b, *_ in E for x in (a, b)} | set(hits)
nodes = []
for i in sorted(ids, key=str):
    if isinstance(i, int): nodes.append(dict(id=str(i), kind='statement', func=S[i]['func'], line=i, text=lines[i - 1].strip()))
    elif i.startswith('in:'): nodes.append(dict(id=i, kind='entry', func=i[3:], line=None, text=i[3:] + '()'))
    else: nodes.append(dict(id=i, kind='io', func=None, line=None, text=label.get(i, i)))
edges = [{'from': str(a), 'to': str(b), 'var': v, 'kind': k, 'count': n, 'type': '|'.join(sorted(T.get((a, b, v, k), []))),
          'loop': isinstance(a, int) and isinstance(b, int) and k == 'data' and S[a]['func'] == S[b]['func'] and a >= b}
         for (a, b, v, k), n in sorted(E.items(), key=lambda x: tuple(map(str, x[0])))]
out = dict(source=os.path.basename(SRC), sha256=hashlib.sha256(raw).hexdigest(), language='Python ' + platform.python_version(),
           evidence='MEASURED', truncated=truncated,
           run=dict(command=' '.join(['python3', opt.src] + args), exit=code, error=err, stdout=buf.getvalue()),
           nodes=nodes, edges=edges, hits={str(k): v for k, v in sorted(hits.items())},
           never_ran=sorted(set(S) - set(hits)),
           vars=[dict(func=f, name=v, types=sorted(d['types']), count=d['count'], lo=d['lo'], hi=d['hi'], examples=d['examples']) for (f, v), d in sorted(V.items())])
json.dump(out, open(opt.out, 'w', encoding='utf-8'), indent=1, ensure_ascii=False, default=str)
sys.stdout.write(buf.getvalue())
print(f'[trace] exit {code} {err} | {len(nodes)} nodes, {len(edges)} edges, never ran: {out["never_ran"]}' + (' | TRUNCATED' if truncated else ''), file=sys.stderr)
