#!/usr/bin/env python3
"""Turn a recording of the agentlab probe (Java) or of Flowtrace-R into flow.json.

  python3 recording_to_flow.py run.jsonl[.gz] [--out flow.json]

The recording holds calls only, so the result feeds view A (functions). The flow
inside a function must come from the source and is then INFERRED.
"""
import argparse, collections, gzip, hashlib, json
ap = argparse.ArgumentParser(); ap.add_argument('rec'); ap.add_argument('--out', default='flow.json'); o = ap.parse_args()
raw = open(o.rec, 'rb').read(); data = gzip.decompress(raw) if raw[:2] == b'\x1f\x8b' else raw
lang, name, calls, ended = '?', {}, {}, False
for l in data.decode('utf-8').splitlines():
    if not l.strip(): continue
    r = json.loads(l); k = r.get('k')
    if k == 'head': lang = r.get('lang', 'java')
    elif k == 'm': name[r['id']] = r['name']
    elif k == 'c': calls[r['i']] = r
    elif k == 'end': ended = True


def ty(v):
    if not isinstance(v, dict): return '?'
    if 'unknown' in v: return 'unknown'
    if 'at' in v: return f'structure[{len(v["at"])}]'
    x = v.get('v')
    return 'null' if x is None else 'logical' if isinstance(x, bool) else 'number' if isinstance(x, (int, float)) or x in ('NaN', 'Infinity', '-Infinity') else 'text'


E = collections.Counter(); T = collections.defaultdict(set); hits = collections.Counter()
for c in calls.values():
    f = name.get(c['m'], '?'); hits[f] += 1; p = calls.get(c.get('p'))
    a = 'in:' + name.get(p['m'], '?') if p else 'args'
    for i, v in enumerate(c.get('in', []), 1): E[a, 'in:' + f, f'argument {i}', 'arg'] += 1; T[a, 'in:' + f, f'argument {i}', 'arg'].add(ty(v))
    if not c.get('in'): E[a, 'in:' + f, 'call', 'arg'] += 1
    b = a if p else 'result'; var = 'thrown' if 'thrown' in c else 'return'
    E['in:' + f, b, var, 'return'] += 1
    if 'out' in c: T['in:' + f, b, var, 'return'].add(ty(c['out']))
ids = sorted({x for a, b, *_ in E for x in (a, b)})
nodes = [dict(id=i, kind='entry', func=i[3:], line=None, text=i[3:] + '()') if i.startswith('in:') else dict(id=i, kind='io', func=None, line=None, text={'args': 'start of recording', 'result': 'end of recording'}[i]) for i in ids]
json.dump(dict(source=o.rec, sha256=hashlib.sha256(raw).hexdigest(), language=lang, evidence='MEASURED', truncated=not ended, run=None, nodes=nodes,
               edges=[{'from': a, 'to': b, 'var': v, 'kind': k, 'count': n, 'type': '|'.join(sorted(T.get((a, b, v, k), []))), 'loop': False} for (a, b, v, k), n in sorted(E.items())],
               hits=dict(sorted(hits.items())), never_ran=[], vars=[]), open(o.out, 'w'), indent=1)
print(f'{len(calls)} calls, {len(name)} functions' + ('' if ended else ' | recording has no end line: incomplete'))
