#!/usr/bin/env python3
"""Rewrite the repository source manifest (SHA256SUMS.txt).

The manifest lists every tracked file of the working tree with its SHA-256, in the
`sha256  path` format produced by sha256sum. It is a local integrity aid: no code
or workflow reads it, and it is not a release manifest (those are written next to
a published APK by tools/publish_verified_134.py).

`research/` is excluded: it is pulled in by sparse-checkout on demand, so a
manifest written without it stays meaningfully comparable across checkouts.

Usage:
    python3 tools/write_source_manifest.py            # rewrite SHA256SUMS.txt
    python3 tools/write_source_manifest.py --check    # verify and report drift only
"""
import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'SHA256SUMS.txt'
EXCLUDED_PREFIXES = ('research/',)
SELF = 'SHA256SUMS.txt'


def tracked_files():
    output = subprocess.run(['git', 'ls-files', '-z'], cwd=ROOT, check=True,
                            capture_output=True).stdout
    for raw in output.split(b'\0'):
        if not raw:
            continue
        name = raw.decode('utf-8')
        if name == SELF or name.startswith(EXCLUDED_PREFIXES):
            continue
        if (ROOT / name).is_file():
            yield name


def digest(path):
    hasher = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1 << 20), b''):
            hasher.update(block)
    return hasher.hexdigest()


def current():
    rows = [(digest(ROOT / name), name) for name in tracked_files()]
    rows.sort(key=lambda row: row[1])
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--check', action='store_true',
                        help='compare with the existing manifest without rewriting it')
    args = parser.parse_args()
    rows = current()
    text = ''.join(f'{value}  {name}\n' for value, name in rows)
    if args.check:
        existing = MANIFEST.read_text(encoding='utf-8') if MANIFEST.is_file() else ''
        if existing == text:
            print(f'up to date: {len(rows)} files')
            return 0
        old = {line.split('  ', 1)[1]: line.split('  ', 1)[0]
               for line in existing.splitlines() if '  ' in line}
        new = dict((name, value) for value, name in rows)
        changed = [name for name in new if name in old and old[name] != new[name]]
        added = [name for name in new if name not in old]
        removed = [name for name in old if name not in new]
        print(f'out of date: {len(changed)} changed, {len(added)} added, {len(removed)} removed')
        for name in (changed[:5] + added[:5] + removed[:5]):
            print(' ', name)
        return 1
    MANIFEST.write_text(text, encoding='utf-8')
    print(f'wrote {len(rows)} entries to {MANIFEST.name}')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
