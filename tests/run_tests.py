#!/usr/bin/env python3
"""python3 tests/run_tests.py"""
import json, pathlib, re, shutil, subprocess, sys, tempfile, unittest, zipfile
ROOT = pathlib.Path(__file__).resolve().parent.parent; S = ROOT / 'claude-skill/code-anatomy-report/scripts'; PY = ROOT / 'examples/loans-python'; VBA = ROOT / 'examples/loan-book-vba'
sys.path.insert(0, str(ROOT / 'tests')); import build_skill


def run(script, *a, cwd, ok=True):
    p = subprocess.run([sys.executable, str(S / script), *map(str, a)], cwd=cwd, capture_output=True, text=True, timeout=400)
    assert not ok or p.returncode == 0, p.stdout + p.stderr
    return p


class T(unittest.TestCase):
    def setUp(self):
        self.t = pathlib.Path(tempfile.mkdtemp()); self.w = self.t / 'w'; self.w.mkdir()
        shutil.copy(PY / 'source/loans.py', self.w); shutil.copy(PY / 'sample/loans.csv', self.w)

    def tearDown(self): shutil.rmtree(self.t)

    def program(self, name, text): (self.w / name).write_text(text); return name

    def trace(self, name, *a): run('trace_python.py', name, '--out', self.t / 'f.json', '--', *a, cwd=self.w); return json.loads((self.t / 'f.json').read_text())

    def test_trace_counts_types_and_defaults(self):
        f = self.trace('loans.py', 'loans.csv', '0.03'); e = {(x['from'], x['to'], x['var']): x for x in f['edges']}
        self.assertEqual(f['run']['stdout'], (PY / 'sample/out_normal.txt').read_text())
        self.assertEqual(e['30', '32', 'loans']['count'], 1); self.assertEqual(e['24', '24', 'value']['count'], 15); self.assertTrue(e['24', '24', 'value']['loop'])
        self.assertIn(('default', 'in:main', 'fee'), e); self.assertEqual(f['never_ran'], [34])
        self.assertEqual({v['name']: v['count'] for v in f['vars'] if v['func'] == 'present_value'}['t'], 18)

    def test_trace_statement_over_several_lines_runs_once(self):
        f = self.trace(self.program('p.py', 'a = 3\nb = [i * a\n     for i in range(4)\n     if i]\nprint(b,\n      a)\n')); self.assertEqual(f['hits'], {'1': 1, '2': 1, '5': 1})

    def test_trace_recursion_through_generator(self):
        f = self.trace(self.program('p.py', 'def d(t):\n    if not t:\n        return 0\n    return 1 + max(d(x) for x in t)\nprint(d([[[]], []]))\n'))
        self.assertTrue(any(e['from'] == '4' and e['to'] == 'in:d' for e in f['edges']))

    def test_deletion_grades_and_partners(self):
        run('deletion_test.py', 'loans.py', '--cmd', f'{sys.executable} loans.py loans.csv 0.03', '--out', self.t / 'd.json', cwd=self.w); d = json.loads((self.t / 'd.json').read_text()); g = {u['start']: u['grade'] for u in d['units']}
        self.assertEqual(d['redundant_partner_lines'], [11, 30]); self.assertEqual((g[29], g[37], g[30]), ('HALTS', 'CHANGES', 'REMOVABLE'))
        out = subprocess.run([sys.executable, str(self.t / 'd_backbone.py'), 'loans.csv', '0.03'], cwd=self.w, capture_output=True, text=True).stdout; self.assertEqual(out, (PY / 'sample/out_normal.txt').read_text())

    def test_deletion_reports_noise(self):
        p = run('deletion_test.py', self.program('p.py', 'import time\nprint(time.time_ns())\n'), '--cmd', f'{sys.executable} p.py', cwd=self.w, ok=False); self.assertNotEqual(p.returncode, 0); self.assertIn('NOISE', p.stderr)

    def test_partition_finds_gap_and_overlap_that_cancel(self):
        (self.t / 'b.csv').write_text('block_id,file,start_line,end_line\nA,loans.py,1,21\nB,loans.py,21,42\nC,loans.py,44,44\n'); p = run('check_partition.py', self.t / 'b.csv', cwd=self.w, ok=False)
        self.assertEqual(p.returncode, 1); self.assertIn('GAP', p.stdout); self.assertIn('OVERLAP', p.stdout)

    def test_compare_programs(self):
        (self.w / 'a.txt').write_text(''); x, y = self.program('x.py', 'print("B 1"); print("A 2")\n'), self.program('y.py', 'print("A 2"); print("B 1")\n')
        p = run('compare_programs.py', '--a', f'{sys.executable} {x}', '--b', f'{sys.executable} {y}', 'a.txt', cwd=self.w); self.assertIn('1 same lines, other order', p.stdout)

    @unittest.skipUnless(shutil.which('dot'), 'Graphviz is missing')
    def test_figures(self):
        self.trace('loans.py', 'loans.csv', '0.03'); run('flow_to_tikz.py', self.t / 'f.json', '--out', self.t / 'figs', cwd=self.w); self.assertIn(r'\begin{tikzpicture}', (self.t / 'figs/view_main.tex').read_text())

    @unittest.skipUnless(shutil.which('Rscript'), 'R is missing')
    def test_trace_r(self):
        prog = 'half <- function(x, d = 2) {\n  x / d\n}\nm <- matrix(1:4, 2)\nfor (i in 1:3) {\n  if (i > 5) print("never")\n  y <- half(m[1, ]) + i\n}\nprint(y)\n'
        self.program('p.R', prog); r = lambda *a: subprocess.run(['Rscript', *map(str, a)], cwd=self.w, capture_output=True, text=True)
        p = r(S / 'trace_r.R', 'p.R', '--out', self.t / 'r.json'); self.assertEqual(p.returncode, 0, p.stderr); f = json.loads((self.t / 'r.json').read_text())
        self.assertEqual(p.stdout, r('p.R').stdout); self.assertEqual((f['hits']['2'], f['hits']['7'], f['hits']['9']), (3, 3, 1))
        self.assertIn(('7', '9', 'y'), {(e['from'], e['to'], e['var']) for e in f['edges']})
        r(S / 'trace_r.R', 'p.R', '--units', self.w / 'u.csv')
        run('deletion_test.py', 'p.R', '--cmd', 'Rscript p.R', '--units', 'u.csv', '--noop', 'NULL', '--out', self.t / 'd.json', cwd=self.w)
        g = {u['start']: u['grade'] for u in json.loads((self.t / 'd.json').read_text())['units']}; self.assertEqual((g[4], g[9]), ('HALTS', 'CHANGES'))

    def test_usage_from_flow(self):
        f = self.trace(self.program('p.py', 'def half(x):\n    return x / 2\nt = 0\nfor i in range(3):\n    t += half(i)\nprint(half(t))\n'))
        (self.w / 'e.csv').write_text('element_id,name,block_id,bricks,backbone_lines\nE1,loop,B1,K1,3-5\nE2,output,B1,K1,6\n')
        run('usage_from_flow.py', self.t / 'f.json', '--elements', 'e.csv', '--bricks', 'half', '--tex', 'u.tex', cwd=self.w); self.assertEqual(json.loads((self.w / 'usage.json').read_text())['applications'], {'half': 4})

    def test_recording(self):
        (self.t / 'r.jsonl').write_text('{"k":"head","v":1,"lang":"r"}\n{"k":"m","id":1,"name":"price"}\n{"k":"m","id":2,"name":"df"}\n{"k":"c","i":2,"p":1,"m":2,"in":[{"v":2}],"out":{"v":1}}\n{"k":"c","i":1,"p":0,"m":1,"in":[{"v":100}],"out":{"v":193}}\n{"k":"end","calls":2}\n')
        run('recording_to_flow.py', self.t / 'r.jsonl', '--out', self.t / 'r.json', cwd=self.w); self.assertIn(('in:price', 'in:df'), {(e['from'], e['to']) for e in json.loads((self.t / 'r.json').read_text())['edges']})

    def test_vba_static(self):
        p = run('vba_static.py', VBA / 'LoanBook.bas', '--out', self.t / 'v', cwd=self.w); v = json.loads((self.t / 'v/vba.json').read_text())
        self.assertEqual({d['name']: d['type'] for d in v['declarations'] if d['line'] == 6}, {'r': 'Variant (not declared)', 'lastRow': 'Integer'})
        self.assertIn(('ActiveSheet', 'write'), {(a['sheet'], a['how']) for a in v['sheet_access']}); self.assertIn('Option Explicit', p.stdout)

    def test_vba_active_sheet(self):
        self.program('M.bas', 'Sub A()\nDim n As Long\nn = Cells(Rows.Count, 1).End(xlUp).Row\nEnd Sub\n')
        p = run('vba_static.py', 'M.bas', '--out', self.t / 'v', cwd=self.w); self.assertIn('active sheet', p.stdout + (self.t / 'v/vba.json').read_text())

    def test_vba_declarations(self):
        self.program('M.bas', 'Option Explicit\nPrivate Const RATE As Double = 0.5, N = 3\nSub A()\nDim a(1 To 3) As Long, b, c As New Collection, d As String * 5\nEnd Sub\n')
        run('vba_static.py', 'M.bas', '--out', self.t / 'v', cwd=self.w); d = {x['name']: x['type'] for x in json.loads((self.t / 'v/vba.json').read_text())['declarations']}
        self.assertEqual(d, {'RATE': 'Double', 'N': 'constant', 'a': 'Long', 'b': 'Variant (not declared)', 'c': 'Collection', 'd': 'String'})

    @unittest.skipUnless(shutil.which('soffice'), 'LibreOffice is missing')
    def test_vba_run_reports_result_error_and_endless_loop(self):
        r = lambda m, n, **k: run('vba_run.py', m, '--book', VBA / 'loans.xlsx', '--macro', n, '--timeout', k.get('t', 60), cwd=self.w, ok=False)
        p = r(VBA / 'LoanBook.bas', 'PriceBook'); self.assertEqual(p.returncode, 0, p.stdout + p.stderr); self.assertIn('Loans!H1: empty -> 170409.66', p.stdout)
        p = r(self.program('e.bas', 'Sub A()\nx = Nope(3)\nEnd Sub\n'), 'A'); self.assertEqual(p.returncode, 1); self.assertIn('ERROR', p.stdout)
        p = r(self.program('l.bas', 'Sub A()\nDo\nLoop\nEnd Sub\n'), 'A', t=8); self.assertEqual(p.returncode, 1); self.assertIn('STOPPED', p.stdout)

    def test_prompt_messages_are_short(self):
        for f in ('excel-vba.md', 'any-language.md'):
            m = re.findall(r'```text\n(.*?)```', (ROOT / 'prompts-for-other-llms' / f).read_text(encoding='utf-8'), re.S); self.assertGreaterEqual(len(m), 10)
            for x in m: self.assertLess(len(x), 2000, f'{f}: {x[:40]}')

    def test_gates_match_the_standard(self):
        t = (S.parent / 'references/standard-v4.md').read_text(encoding='utf-8'); t = t[t.index('## 14.'):t.index('## 15.')]
        self.assertEqual(sum(l.startswith('- ') for l in t.split('\n')), len((S.parent / 'assets/gates.csv').read_text(encoding='utf-8').strip().split('\n')) - 1)

    def test_dist_is_up_to_date(self):
        with zipfile.ZipFile(ROOT / 'dist/code-anatomy-report.skill') as z: self.assertEqual({n: z.read(n) for n in z.namelist()}, {p.relative_to(build_skill.src).as_posix(): p.read_bytes() for p in build_skill.files()}, 'run tests/build_skill.py')


if __name__ == '__main__': unittest.main(verbosity=2)
