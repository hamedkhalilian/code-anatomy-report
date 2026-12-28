#!/usr/bin/env python3
"""Pack claude-skill/ into dist/code-anatomy-report.skill (same input, same bytes)."""
import pathlib, zipfile
root = pathlib.Path(__file__).resolve().parent.parent; src = root / 'claude-skill'


def files(): return [p for p in sorted(src.rglob('*')) if p.is_file() and '__pycache__' not in p.parts]


if __name__ == '__main__':
    out = root / 'dist' / 'code-anatomy-report.skill'
    with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
        for p in files(): z.writestr(zipfile.ZipInfo(p.relative_to(src).as_posix(), (2026, 1, 1, 0, 0, 0)), p.read_bytes(), zipfile.ZIP_DEFLATED)
    print(out, len(files()), 'files')
