#!/usr/bin/env python3
"""Read VBA source and list what a report needs. Nothing is run.

  python3 vba_static.py FILE.xlsm|FILE.bas ... --out DIR

Writes DIR/source/*.bas (from .xlsm, needs oletools), vba.json, flow.json (calls and
sheet access, evidence READ: view A), units_<module>.csv (for deletion_test.py), and prints
procedures, sheet reads and writes, and risky constructs. Known limits: line based;
addresses built at run time are shown as written; calls through Application.Run,
buttons and events are listed only if their name stands in the code.
"""
import argparse, collections, csv, hashlib, json, os, re
ap = argparse.ArgumentParser(); ap.add_argument('files', nargs='+'); ap.add_argument('--out', default='vba'); o = ap.parse_args()
os.makedirs(os.path.join(o.out, 'source'), exist_ok=True); mods = {}
for f in o.files:
    if f.lower().endswith(('.bas', '.cls', '.frm', '.txt', '.vba')):
        b = open(f, 'rb').read()
        try: t = b.decode('utf-8-sig')
        except UnicodeDecodeError: t = b.decode('cp1252')
        mods[os.path.splitext(os.path.basename(f))[0]] = t
    else:
        try: from oletools.olevba import VBA_Parser
        except ImportError: raise SystemExit('pip install oletools, or export the modules as .bas')
        for _, _, n, t in VBA_Parser(f).extract_macros(): mods[os.path.splitext(n)[0]] = t
for m, t in mods.items():
    t = '\n'.join(l.rstrip() for l in t.replace('\r\n', '\n').replace('\r', '\n').split('\n')); mods[m] = t = t.rstrip('\n') + '\n'
    open(os.path.join(o.out, 'source', m + '.bas'), 'w', encoding='utf-8').write(t)


def bare(l):   # drop strings' content and comments, keep length of code
    out, q = '', False
    for c in l:
        if c == '"': q = not q; out += c
        elif c == "'" and not q: break
        else: out += ' ' if q else c
    return '' if re.match(r'\s*rem\b', out, re.I) else out


def uncomment(l):
    n = len(bare(l)); return l[:n]


def logical(t):   # join continued lines -> (first, last, text, text without strings)
    L = t.split('\n'); i = 0
    while i < len(L):
        a = i; s = uncomment(L[i]); 
        while s.rstrip().endswith(' _') and i + 1 < len(L): i += 1; s = s.rstrip()[:-1] + uncomment(L[i]).strip()
        yield a + 1, i + 1, s.strip(), bare(s).strip(); i += 1


PROC = re.compile(r'^(?:(public|private|friend)\s+)?(?:static\s+)?(sub|function|property\s+(?:get|let|set))\s+(\w+)\s*(?:\((.*)\))?\s*(?:as\s+([\w.]+))?', re.I)
OPEN = re.compile(r'^(for\b|do\b|while\b|with\b|select\s+case\b|if\b.*\bthen\s*$)', re.I); CLOSE = re.compile(r'^(next\b|loop\b|wend\b|end\s+(with|select|if)\b)', re.I)
SHEET = re.compile(r'(?:(?:\bWorksheets|\bSheets)\s*\(\s*("[^"]*"|[^)]*)\)|\b(ActiveSheet)|\b(\w+))?\s*(\.)?\s*\b(Range|Cells)\s*(\((?:[^()]|\([^()]*\))*\))', re.I)
RISK = [(r'^on error resume next', 'errors are hidden from here on'), (r'\bactivesheet\b|\bactivecell\b|\bselection\b|\bactiveworkbook\b', 'depends on what the user has selected'),
        (r'(?<![.\w])round\s*\(', 'VBA Round rounds halves to the even digit; the worksheet function ROUND does not'), (r'\bas integer\b', 'Integer ends at 32,767; larger values overflow'),
        (r'\bval\s*\(', 'Val expects a point, whatever the system setting'), (r'\b(cdbl|csng|ccur|cdate|isdate|format)\s*\(', 'depends on the regional settings'),
        (r'(?<![.\w])(now|date|time|timer)\b(?!\s*as)(?!\s*=)', 'hidden input: clock'), (r'\brnd\b', 'hidden input: random number'), (r'\b(inputbox|msgbox)\b', 'waits for the user'),
        (r'\b(createobject|getobject|shell|declare)\b', 'reaches outside Excel'), (r'\b(kill|filecopy|rmdir)\b|\.(delete|clear|clearcontents|saveas|save|send)\b', 'deletes, saves or sends'),
        (r'\bapplication\.(calculation|enableevents|displayalerts|screenupdating)\s*=', 'changes a setting of Excel; is it set back, also after an error?'), (r'\bapplication\.run\b|\bcallbyname\b', 'call that cannot be followed by reading'), (r'\bgoto\b(?!\s*0)', 'jump')]
procs, access, risks, decl, edges, order = [], [], [], [], collections.OrderedDict(), []
parsed = {m: list(logical(t)) for m, t in mods.items()}
for m, L in parsed.items():
    cur = None
    if not any(re.match(r'option explicit', b, re.I) for *_, b in L): risks.append((m, 0, 'no Option Explicit: a misspelt name becomes a new empty variable'))
    for a, z, s, b in L:
        p = PROC.match(s)
        if p and not b.lower().startswith('declare'):
            args = [x.strip() for x in re.split(r',(?![^()]*\))', p[4] or '') if x.strip()]; pa = []
            for x in args:
                q = re.match(r'(?:(optional)\s+)?(?:(byval|byref)\s+)?(?:paramarray\s+)?(\w+)(?:\(\))?(?:\s+as\s+([\w.]+))?(?:\s*=\s*(.+))?', x, re.I)
                if q: pa.append(dict(name=q[3], type=q[4] or 'Variant (not declared)', by=(q[2] or 'ByRef (not written)'), default=q[5]))
            cur = dict(module=m, name=p[3], kind=p[2].title(), scope=(p[1] or 'Public (not written)'), start=a, end=None, args=pa, returns=p[5] or ('Variant (not declared)' if p[2].lower() == 'function' else None)); procs.append(cur)
        elif re.match(r'end\s+(sub|function|property)\b', b, re.I) and cur: cur['end'] = z; cur = None
        d = re.match(r'(?:(?:public|private|static|dim|const|redim)\s+)+(.*)', s, re.I)
        if d and not p:
            parts = re.split(r',(?![^()]*\))', d[1])
            for x in parts:
                q = re.match(r'\s*(?:const\s+)?(\w+)\s*(\([^)]*\))?\s*(?:\bas\s+(?:new\s+)?([\w.]+))?(?:\s*=\s*(.+))?', x, re.I)
                if q: decl.append(dict(module=m, proc=cur and cur['name'], line=a, name=q[1], type=q[3] or ('constant' if q[4] else 'Variant (not declared)'), value=q[4]))
            typed = [bool(re.search(r'\bas\b', x, re.I)) for x in parts]
            if any(typed) and not all(typed): risks.append((m, a, 'only names with their own "As" get the type; the others are Variant'))
        for r, why in RISK:
            if re.search(r, b, re.I): risks.append((m, a, why))
names = {p['name'].lower(): p for p in procs}
own = {(p['module'], n): p for p in procs for n in range(p['start'], (p['end'] or p['start']) + 1)}
for m, L in parsed.items():
    alias = {}
    for a, z, s, b in L:
        q = re.match(r'set\s+(\w+)\s*=\s*(?:\w+\.)*(?:Worksheets|Sheets)\s*\(\s*("[^"]*"|[^)]*)\)\s*$', s, re.I)
        if q: alias[q[1].lower()] = q[2]
        elif re.match(r'set\s+(\w+)\s*=\s*activesheet', s, re.I): alias[re.match(r'set\s+(\w+)', s, re.I)[1].lower()] = 'ActiveSheet'
        p = own.get((m, a))
        if not p: continue
        eq = re.match(r'^(?:let\s+|if\b.*?\bthen\s+)?[\w.]*(?:\((?:[^()]|\([^()]*\))*\)[\w.]*)*\s*=', s, re.I); eqpos = eq.end() if eq and not re.match(r'(if|elseif|while|do|loop|for|case|set)\b', s, re.I) else 0
        for x in SHEET.finditer(s):
            obj = x[1] or x[2] or (alias.get(x[3].lower(), x[3]) if x[3] and x[4] else None) or 'the active sheet (not written)'
            if x[3] and x[3].lower() == 'with': obj = 'With object'
            elif x[4] and not (x[1] or x[2] or x[3]): obj = 'With object'
            tail = s[x.end():]
            if re.match(r'\s*\.\s*(End|Rows|Row|Column|Count)\b', tail, re.I): how = 'size'
            else: how = 'write' if x.end() <= eqpos or re.match(r'\s*\.\s*(clear|clearcontents|delete|paste|insert)', tail, re.I) else 'read'
            obj = obj.strip('"'); ad = x[5] + x[6]; access.append(dict(module=m, proc=p['name'], line=a, sheet=obj, address=ad, how=how))
            e = (('in:' + p['name'], 'sheet:' + obj) if how == 'write' else ('sheet:' + obj, 'in:' + p['name'])) + ('values' if how != 'size' else 'last row', 'io'); edges.setdefault(e, set()).add(a)
        if a == p['start']: continue
        for w in set(re.findall(r'(?<![.\w])([A-Za-z]\w*)', b)):
            c = names.get(w.lower())
            if c and c is not p:
                for v in c['args'] or [dict(name='call', type='')]: edges.setdefault(('in:' + p['name'], 'in:' + c['name'], v['name'], 'arg'), set()).add(a)
                if c['returns']: edges.setdefault(('in:' + c['name'], 'in:' + p['name'], 'return', 'return'), set()).add(a)
            elif c is p and re.search(rf'\b{w}\s*\(', b) and not re.match(rf'{w}\s*(\([^)]*\))?\s*=', b, re.I): edges.setdefault(('in:' + p['name'], 'in:' + p['name'], 'recursion', 'arg'), set()).add(a)
    for x in {(x['line'], x['address'].split('(')[0]) for x in access if x['module'] == m and x['sheet'].startswith('the active sheet')}: risks.append((m, x[0], f'{x[1]} without a sheet: reads or writes the sheet that is active at that moment (in a sheet module: that sheet)'))
    # units for the deletion test: whole blocks and single statements inside procedures
    U, st = [], []
    for a, z, s, b in L:
        if not b or not own.get((m, a)) or PROC.match(s) or re.match(r'end\s+(sub|function|property)\b', b, re.I): continue
        if OPEN.match(b): st.append(a)
        elif CLOSE.match(b):
            if st: U.append((st.pop(), z))
        elif not re.match(r'(else|elseif|case)\b', b, re.I) and not re.match(r'\w+:$', b): U.append((a, z))
    csv.writer(open(os.path.join(o.out, f'units_{m}.csv'), 'w', newline='')).writerows([('start', 'end')] + sorted(U))
ptype = {(p['name'], v['name']): v['type'] for p in procs for v in p['args']}
nid = sorted({x for a, b, *_ in edges for x in (a, b)} | {'in:' + p['name'] for p in procs})
nodes = [dict(id=i, kind='entry', func=i[3:], line=None, text=i[3:] + '()') if i[:3] == 'in:' else dict(id=i, kind='io', func=None, line=None, text='sheet ' + i[6:]) for i in nid]
E = [{'from': a, 'to': b, 'var': v, 'kind': k, 'count': len(ls), 'type': (ptype.get((b[3:], v)) or '').replace(' (not declared)', '') if k == 'arg' else (names[a[3:].lower()]['returns'] or '').replace(' (not declared)', '') if k == 'return' else '', 'loop': False, 'lines': sorted(ls)} for (a, b, v, k), ls in edges.items()]
json.dump(dict(source=', '.join(o.files), sha256=hashlib.sha256('\0'.join(mods[m] for m in sorted(mods)).encode()).hexdigest(), language='VBA', evidence='READ', counts='number of source lines, not of executions', truncated=False, run=None, nodes=nodes, edges=E, hits={}, never_ran=[], vars=[]), open(os.path.join(o.out, 'flow.json'), 'w'), indent=1)
json.dump(dict(procedures=procs, declarations=decl, sheet_access=access, risks=[dict(module=m, line=l, why=w) for m, l, w in risks]), open(os.path.join(o.out, 'vba.json'), 'w'), indent=1)
called = {b for _, b, _, k in edges if k == 'arg'}
for p in procs: print(f"{p['module']}:{p['start']}-{p['end']} {p['kind']} {p['name']}({', '.join(v['name'] + ': ' + v['type'] for v in p['args'])})" + (f" -> {p['returns']}" if p['returns'] else '') + ('' if 'in:' + p['name'] in called else '   [possible entry point]'))
for x in access: print(f"  {x['how']:5} {x['sheet']}!{x['address']} in {x['proc']}, line {x['line']}")
for m, l, w in risks: print(f'  ! {m}:{l} {w}')
