#!/usr/bin/env python3
"""Run a VBA macro without Excel, in LibreOffice, and report every changed cell.

  python3 vba_run.py MODULE.bas [MORE.bas ...] --book INPUT.xlsx --macro Main [--out OUTPUT.xlsx] [--timeout 60]

INPUT.xlsx is not changed. LibreOffice is NOT Excel: it covers common Range, Cells,
Worksheets and WorksheetFunction code, not Integer overflow in an intermediate product, copying one cell to another without .Value
(Range("A1") = Range("B1") stays empty here), forms, charts, ActiveX, Outlook, ADO or Windows
calls. Label results "MEASURED in LibreOffice" and confirm important ones in Excel.
Prints SHEET!CELL: before -> after; exit code 1 if the macro stopped with an error.
"""
import argparse, os, re, shutil, subprocess, sys, tempfile, time
try: import uno
except ImportError:
    for p in ('/usr/lib/python3/dist-packages', '/usr/lib/libreoffice/program'): sys.path.append(p)
    try: import uno
    except ImportError:
        if os.path.exists('/usr/bin/python3') and os.path.realpath(sys.executable) != os.path.realpath('/usr/bin/python3'): os.execv('/usr/bin/python3', ['/usr/bin/python3'] + sys.argv)
        sys.exit('python3-uno is missing: run the macro in Excel instead')
from com.sun.star.beans import PropertyValue
ap = argparse.ArgumentParser(); ap.add_argument('modules', nargs='+'); ap.add_argument('--book', required=True); ap.add_argument('--macro', required=True)
ap.add_argument('--out'); ap.add_argument('--timeout', type=int, default=60); o = ap.parse_args()


def pv(n, v): p = PropertyValue(); p.Name, p.Value = n, v; return p


def cells(doc):
    d = {}
    for s in doc.Sheets:
        c = s.createCursor(); c.gotoEndOfUsedArea(False); R, C = c.RangeAddress.EndRow, c.RangeAddress.EndColumn
        rng = s.getCellRangeByPosition(0, 0, C, R)
        for r, (vals, fs) in enumerate(zip(rng.DataArray, rng.FormulaArray)):
            for k, v in enumerate(vals):
                if v != '' or fs[k] != '':
                    a, n = '', k + 1
                    while n: n, m = divmod(n - 1, 26); a = chr(65 + m) + a
                    e = s.getCellByPosition(k, r).getError()
                    d[f'{s.Name}!{a}{r+1}'] = f'#ERROR {e}' if e else repr(round(v, 10) if isinstance(v, float) else v) + (f'  [{fs[k]}]' if str(fs[k]).startswith('=') else '')
    return d


if 'VBA_RUN_CHILD' not in os.environ:   # a watchdog outside, because a hanging macro blocks this process
    tmp = tempfile.mkdtemp(); kid = subprocess.Popen([sys.executable] + sys.argv, env={**os.environ, 'VBA_RUN_CHILD': tmp}, start_new_session=True)
    try: rc = kid.wait(o.timeout)
    except subprocess.TimeoutExpired:
        rc = 1; print(f'STOPPED after {o.timeout} s: endless loop, or a dialog waiting', flush=True); os.killpg(kid.pid, 9)
    finally:
        try: os.killpg(int(open(os.path.join(tmp, 'pid')).read()), 9)
        except (OSError, ValueError): pass
        shutil.rmtree(tmp, ignore_errors=True)
    sys.exit(rc)
tmp = os.environ['VBA_RUN_CHILD']; book = os.path.join(tmp, 'book' + os.path.splitext(o.book)[1]); shutil.copy(o.book, book); code = 0
proc = subprocess.Popen(['soffice', f'-env:UserInstallation=file://{tmp}/profile', '--headless', '--norestore', '--nologo', f'--accept=pipe,name=v{os.getpid()};urp;'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
open(os.path.join(tmp, 'pid'), 'w').write(str(proc.pid))
try:
    res = uno.getComponentContext().ServiceManager.createInstance('com.sun.star.bridge.UnoUrlResolver')
    for _ in range(80):
        try: ctx = res.resolve(f'uno:pipe,name=v{os.getpid()};urp;StarOffice.ComponentContext'); break
        except Exception: time.sleep(.25)
    else: sys.exit('LibreOffice did not start')
    desk = ctx.ServiceManager.createInstanceWithContext('com.sun.star.frame.Desktop', ctx)
    doc = desk.loadComponentFromURL('file://' + book, '_blank', 0, (pv('MacroExecutionMode', 4),))
    before = cells(doc); libs = doc.BasicLibraries; libs.VBACompatibilityMode = True
    if not libs.hasByName('Standard'): libs.createLibrary('Standard')
    lib = libs.getByName('Standard'); home = None
    for m in o.modules:
        t = open(m, encoding='utf-8-sig', errors='replace').read(); t = re.sub(r'(?m)^Attribute VB_.*\n?', '', t.replace('\r', ''))
        n = re.sub(r'\W', '_', os.path.splitext(os.path.basename(m))[0])
        lib.insertByName(n, 'Option VBASupport 1\n' + t)
        if re.search(rf'(?mi)^\s*(public\s+)?(sub|function)\s+{re.escape(o.macro)}\b', t): home = n
    if not home: sys.exit(f'no public Sub {o.macro}')
    lib.insertByName('zzRunner', f'''Option VBASupport 1
Function zzRun() As String
On Error GoTo bad
{home}.{o.macro}
zzRun = "OK"
Exit Function
bad:
zzRun = "error " & Err & ": " & Error$
End Function
''')
    try:
        got = doc.getScriptProvider().getScript('vnd.sun.star.script:Standard.zzRunner.zzRun?language=Basic&location=document').invoke((), (), ())[0]
        if got != 'OK': code = 1; print('ERROR', got or 'the code does not compile in LibreOffice')
    except Exception as e:
        code = 1; msg = getattr(e, 'Message', str(e)); line = getattr(e, 'lineNumber', None)
        cause = getattr(getattr(e, 'TargetException', None), 'Message', '')
        print('ERROR', re.sub(r'\s+', ' ', (cause or msg))[:300])
    after = cells(doc)
    for k in sorted(set(before) | set(after), key=lambda k: (k.split('!')[0], int(re.search(r'\d+$', k)[0]), k)):
        if before.get(k) != after.get(k): print(f'{k}: {before.get(k, "empty")} -> {after.get(k, "empty")}')
    if o.out: doc.storeToURL('file://' + os.path.abspath(o.out), (pv('FilterName', 'Calc MS Excel 2007 XML'),))
    doc.close(True)
finally:
    try: os.killpg(proc.pid, 15)
    except ProcessLookupError: pass
    shutil.rmtree(tmp, ignore_errors=True)
sys.exit(code)
