#!/usr/bin/env python3
"""Check the public manuscript assets and the pages that display them."""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[2]
MAIN_PANELS = [f'Figure{number}_{letter}' for number in (2, 3) for letter in 'ABCDEF']
STATIC_PANELS = [f'ExtendedDataFigure2_{letter}' for letter in 'ABCD']
REQUIRED_TABLES = ('primary', 'cac_auc', 'cac_fixed', 'cac_paired', 'cac_matched',
                   'table3', 's1', 's2', 's3', 's4')


def safe_path(root: Path, relative: str) -> Path:
    rel = Path(relative)
    if not relative or rel.is_absolute() or '..' in rel.parts or '\\' in relative:
        raise ValueError(f'Unsafe manifest path: {relative}')
    path = root
    for part in rel.parts:
        path = path / part
        if path.is_symlink():
            raise ValueError(f'Symbolic link in manifest path: {relative}')
    if root.resolve() not in path.resolve().parents:
        raise ValueError('Manifest path escapes repository')
    return path


def manifest_entries(manifest):
    if manifest.get('version') != 'v2.0.0' or not isinstance(manifest.get('assets'), list):
        raise ValueError('Expected v2.0.0 aggregate manifest')
    entries = manifest['assets']
    names = set()
    for item in entries:
        name = item['path']
        if not name.startswith('paper_plots/') or name in names or name.endswith('submission_manifest.json'):
            raise ValueError(f'Unexpected or repeated asset: {name}')
        if not re.fullmatch(r'[a-f0-9]{64}', item['sha256']) or not isinstance(item['bytes'], int) or item['bytes'] <= 0:
            raise ValueError(f'Invalid digest or size: {name}')
        names.add(name)
    required = {f'paper_plots/{p}.{ext}' for p in MAIN_PANELS for ext in ('png', 'pdf', 'svg')}
    required.update(f'paper_plots/{p}.png' for p in STATIC_PANELS)
    if any(name.startswith('paper_plots/ExtendedDataFigure2_') and name not in required for name in names):
        raise ValueError('Extended Data Figure 2 permits only the four manuscript PNGs')
    required.update(f'paper_plots/tables/{t}.csv' for t in REQUIRED_TABLES)
    if not required <= names:
        raise ValueError('Missing required v2 figure panels or tables')
    return entries


def check_bundle(root: Path) -> dict:
    root = Path(root).resolve()
    failures = []
    try:
        folder = safe_path(root, 'paper_plots')
        index = safe_path(root, 'paper_plots/submission_manifest.json')
        entries = manifest_entries(json.loads(index.read_text(encoding='utf-8')))
        approved = {entry['path'] for entry in entries}
        for entry in entries:
            name = entry['path']
            path = safe_path(root, name)
            if not path.is_file():
                failures.append('Exists: ' + name)
            elif path.stat().st_size != entry['bytes'] or hashlib.sha256(path.read_bytes()).hexdigest() != entry['sha256']:
                failures.append('Checksum: ' + name)
        for path in sorted(folder.rglob('*')):
            if path.is_symlink():
                failures.append('Unexpected symbolic link: ' + str(path.relative_to(root)))
            elif path.is_file() and path != index and str(path.relative_to(root)) not in approved:
                failures.append('No unreviewed result file: ' + str(path.relative_to(root)))
        if not failures:
            script = root / 'code/plotting/build_github_english_release.py'
            spec = importlib.util.spec_from_file_location('public_pages', script)
            builder = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(builder)
            for page, expected in builder.expected_pages(root).items():
                if not page.exists() or page.read_text(encoding='utf-8') != expected:
                    failures.append('Stale page: ' + str(page.relative_to(root)))
    except (OSError, ValueError, KeyError, TypeError) as error:
        failures.append(str(error))
    return {'status': 'FAIL' if failures else 'PASS', 'failures': failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=ROOT)
    result = check_bundle(parser.parse_args().root)
    print(json.dumps(result, indent=2))
    return int(bool(result['failures']))


if __name__ == '__main__':
    raise SystemExit(main())
