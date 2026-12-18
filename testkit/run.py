"""Run L0/L1 checks across the Try Together repositories and write report.json.

python -B testkit/run.py                      # every repository, L0 and L1
python -B testkit/run.py read-together --level L1
Repositories are expected as siblings of try-together.
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

KIT = Path(__file__).resolve().parent
ROOT = KIT.parent
SERIES = ROOT.parent
PLUGINS = ['draw-together', 'explore-together', 'read-together', 'search-together', 'write-together']
PYTHON_REPOS = {
    'try-together': [sys.executable, '-B', '-m', 'pytest', '-q', 'tests', '-p', 'no:cacheprovider'],
    'dsh-plugin-index': [sys.executable, '-B', '-m', 'unittest', 'test_sync'],
}


def git(repo, *args):
    done = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True)
    return done.stdout.strip() if done.returncode == 0 else None


def version(command):
    try:
        return subprocess.run(command, capture_output=True, text=True).stdout.strip() or None
    except OSError:
        return None


def steps(name, levels):
    if name in PYTHON_REPOS:
        return [('L1', PYTHON_REPOS[name])] if 'L1' in levels else []
    found = []
    if 'L0' in levels:
        found.append(('L0', ['node', str(KIT / 'check_plugin.mjs'), '.']))
    if 'L1' in levels:
        found.append(('L1', [shutil.which('npm') or 'npm', 'test']))
    return found


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('repos', nargs='*', default=PLUGINS + list(PYTHON_REPOS))
    parser.add_argument('--level', default='L0,L1')
    parser.add_argument('--out', type=Path)
    a = parser.parse_args()
    levels = set(a.level.split(','))
    unknown = [r for r in a.repos if r not in PLUGINS and r not in PYTHON_REPOS]
    if unknown:
        raise SystemExit('unknown repository: ' + ', '.join(unknown))

    run = datetime.now().strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
    out = a.out or ROOT / 'results' / 'runs' / run
    out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'}
    report = {
        'run': run,
        'levels': sorted(levels),
        'mocked': None,
        'env': {'os': platform.platform(), 'node': version(['node', '-v']), 'python': platform.python_version()},
        'builds': {},
        'cases': [],
    }
    for name in a.repos:
        repo = SERIES / name
        meta = {}
        if (repo / 'package.json').exists():
            meta = json.loads((repo / 'package.json').read_text(encoding='utf8'))
        report['builds'][name] = {
            'commit': git(repo, 'rev-parse', 'HEAD'),
            'dirty': bool(git(repo, 'status', '--porcelain')),
            'version': meta.get('version'),
        }
        for level, command in steps(name, levels):
            log = out / f'{name}-{level}.log'
            start = time.monotonic()
            with log.open('w', encoding='utf8') as handle:
                code = subprocess.run(command, cwd=repo, env=env, stdout=handle, stderr=subprocess.STDOUT).returncode
            case = {
                'id': f'{name}/{level}',
                'status': 'pass' if code == 0 else 'fail',
                'seconds': round(time.monotonic() - start, 1),
                'command': ' '.join([Path(command[0]).name, *command[1:]]),
                'log': log.name,
            }
            report['cases'].append(case)
            print(f"{case['status'].upper():4} {case['id']:28} {case['seconds']:6.1f}s", flush=True)
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    failed = [c['id'] for c in report['cases'] if c['status'] != 'pass']
    print(('FAILED ' + ', '.join(failed)) if failed else 'ALL PASS', '->', out / 'report.json')
    return 1 if failed else 0


if __name__ == '__main__':
    sys.exit(main())
