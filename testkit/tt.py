"""Try Together test entry. Repositories are expected as siblings of try-together.

python -B testkit/tt.py setup                          # pinned Node + DSH runtime, browser check
python -B testkit/tt.py test                           # every repository, L0-L3
python -B testkit/tt.py test reading --level L3 --case P02
python -B testkit/tt.py test reading --level L4 --budget 80000   # real model through the local gateway
python -B testkit/tt.py up reading writing [--real --budget 80000]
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

sys.dont_write_bytecode = True
import config  # noqa: E402
import runtime  # noqa: E402

LEVELS = ['L0', 'L1', 'L2', 'L3', 'L4']
PYTHON_REPOS = {
    'try-together': [sys.executable, '-B', '-m', 'pytest', '-q', 'tests', '-p', 'no:cacheprovider'],
    'dsh-plugin-index': [sys.executable, '-B', '-m', 'unittest', 'test_sync'],
}
SERIES = 'series'  # cross-plugin scenarios in try-together/tests/scenarios
STATUS_MARK = {'pass': 'PASS', 'fail': 'FAIL', 'unverified': 'SKIP', 'na': 'N/A '}


def parse_levels(text):
    if '-' in text:
        start, _, end = text.partition('-')
        if start in LEVELS and end in LEVELS and start <= end:
            return LEVELS[LEVELS.index(start):LEVELS.index(end) + 1]
    elif set(text.split(',')) <= set(LEVELS):
        return [level for level in LEVELS if level in text.split(',')]
    raise SystemExit(f'invalid level selection: {text}')


def resolve_targets(cfg, names):
    by_repo = {repo: plugin for plugin, repo in cfg['plugins'].items()}
    plugins, others = [], []
    for name in names or [*cfg['plugins'], *PYTHON_REPOS, SERIES]:
        if name in cfg['plugins'] or name == SERIES:
            plugins.append(name)
        elif name in by_repo:
            plugins.append(by_repo[name])
        elif name in PYTHON_REPOS:
            others.append(name)
        else:
            raise SystemExit(f'unknown target {name}')
    return plugins, others


def git_state(repo):
    def git(*args):
        r = subprocess.run(['git', '-C', str(repo), *args], capture_output=True, text=True)
        return r.stdout.strip() if r.returncode == 0 else None
    return {'commit': git('rev-parse', 'HEAD'), 'dirty': bool(git('status', '--porcelain'))}


def command_case(case_id, level, command, cwd, log, env):
    start = time.monotonic()
    with log.open('w', encoding='utf8') as handle:
        code = subprocess.run(command, cwd=cwd, env=env, stdout=handle, stderr=subprocess.STDOUT).returncode
    return {'id': case_id, 'level': level, 'status': 'pass' if code == 0 else 'fail',
            'seconds': round(time.monotonic() - start, 1),
            'command': ' '.join([Path(command[0]).name, *map(str, command[1:])]), 'log': log.name}


def contract_case(cfg, plugin, out, env):
    from host import Host
    work = out / 'L2' / plugin
    host = Host(cfg, work, [plugin], 'http://127.0.0.1:9/v1')
    host.prepare()
    meta = json.loads((config.plugin_repo(cfg, plugin) / 'package.json').read_text(encoding='utf8'))
    installed = host.profile / 'node_modules' / meta['name']
    case = command_case(f'{plugin}/L2', 'L2', [str(runtime.node_bin(cfg)), str(config.KIT / 'contract.mjs'), str(installed)],
                        installed, out / f'{plugin}-L2.log', {**env, 'DSH_HOME': str(host.home / '.dsh')})
    case['builds'] = host.builds
    lines = (out / case['log']).read_text(encoding='utf8').strip().splitlines()
    try:
        detail = json.loads(lines[-1])
        case['reason'] = '; '.join(detail['failures']) or None
        case['detail'] = {k: detail[k] for k in ('tools', 'routes', 'contexts', 'sections')}
    except (IndexError, ValueError, KeyError):
        case['status'] = 'fail'
        case['reason'] = 'contract check produced no result'
    return case


def scenario_cases(cfg, target, level, case_filter, out):
    import scenario
    folder = (config.ROOT if target == SERIES else config.plugin_repo(cfg, target)) / 'tests' / 'scenarios'
    found = scenario.load(folder, case_filter)
    if not found:
        yield {'id': f'{target}/{level}', 'level': level, 'status': 'unverified',
               'reason': 'no scenario in tests/scenarios' + (f' matching {case_filter}' if case_filter else '')}
    for sc in found:
        if level in sc.get('skip', {}):
            yield {'id': sc['id'], 'level': level, 'status': 'unverified', 'reason': sc['skip'][level]}
            continue
        if level == 'L4' and cfg['model']['budget_tokens'] <= 0:
            yield {'id': sc['id'], 'level': level, 'status': 'unverified', 'reason': 'token budget exhausted'}
            continue
        result = scenario.Session(cfg, level, sc, out / level / sc['id']).run()
        if level == 'L4':
            cfg['model']['budget_tokens'] -= result['usage']['total_tokens']
            cfg['model']['budget_tokens'] -= result.get('estimated_budget_tokens', 0)
        yield result


def write_summary(report, out):
    lines = [f'# 测试报告 {report["run"]}', '', f'层级 {", ".join(report["levels"])} · {report["env"]["os"]}', '',
             '| 用例 | 层级 | 状态 | 说明 |', '| --- | --- | --- | --- |']
    for case in report['cases']:
        reason = (case.get('reason') or '').replace('|', '/').replace('\n', ' ')[:200]
        lines.append(f'| {case["id"]} | {case["level"]} | {case["status"]} | {reason} |')
    usage = report.get('usage')
    if usage and usage['total_tokens']:
        lines += ['', f'真实模型用量 {usage["total_tokens"]} tokens，路由 {report["env"]["model_route"]}。']
    if report.get('estimated_budget_tokens'):
        lines += ['', f'部分请求未返回用量，另按估算扣减预算 {report["estimated_budget_tokens"]} tokens，实际总用量未知。']
    (out / 'summary.md').write_text('\n'.join(lines) + '\n', encoding='utf8')


def cmd_test(cfg, args):
    levels = parse_levels(args.level)
    if 'L4' in levels:
        if not args.budget or args.budget < 0:
            raise SystemExit('L4 calls the real model and costs tokens; pass --budget <tokens> to confirm')
        cfg['model']['budget_tokens'] = args.budget
        print(f'L4 uses {cfg["model"]["route"]} via {cfg["model"]["gateway"]}, budget {args.budget} tokens', flush=True)
    plugins, others = resolve_targets(cfg, args.targets)
    if any(level in levels for level in ('L2', 'L3', 'L4')) and plugins:
        runtime.ensure(cfg)
    run = datetime.now().strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
    out = args.out or config.ROOT / 'results' / 'runs' / run
    out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'}
    report = {'run': run, 'levels': levels,
              'env': {'os': platform.platform(), 'python': platform.python_version(),
                      'node': subprocess.run(['node', '-v'], capture_output=True, text=True).stdout.strip() or None,
                      'test_node': cfg['runtime']['node'], 'dsh': cfg['runtime']['dsh'],
                      'model_route': cfg['model']['route'] if 'L4' in levels else None},
              'builds': {}, 'cases': []}

    def add(cases):
        for case in cases:
            case.setdefault('mocked', None)
            report['cases'].append(case)
            print(f"{STATUS_MARK[case['status']]} {case['id']:40} {case['level']} {case.get('reason') or ''}"[:220], flush=True)

    for name in others:
        report['builds'][name] = git_state(config.SERIES / name)
        if 'L1' in levels:
            add([command_case(f'{name}/L1', 'L1', PYTHON_REPOS[name], config.SERIES / name, out / f'{name}-L1.log', env)])
    for plugin in plugins:
        if plugin == SERIES:
            for level in ('L3', 'L4'):
                if level in levels:
                    add(scenario_cases(cfg, SERIES, level, args.case, out))
            continue
        repo = config.plugin_repo(cfg, plugin)
        report['builds'][plugin] = {'repo': repo.name, **git_state(repo),
                                    'version': json.loads((repo / 'package.json').read_text(encoding='utf8')).get('version')}
        if 'L0' in levels:
            add([command_case(f'{plugin}/L0', 'L0', ['node', str(config.KIT / 'check_plugin.mjs'), '.'], repo, out / f'{plugin}-L0.log', env)])
        if 'L1' in levels:
            add([command_case(f'{plugin}/L1', 'L1', [shutil.which('npm') or 'npm', 'test'], repo, out / f'{plugin}-L1.log', env)])
        if 'L2' in levels:
            add([contract_case(cfg, plugin, out, env)])
        for level in ('L3', 'L4'):
            if level in levels:
                add(scenario_cases(cfg, plugin, level, args.case, out))
    report['usage'] = {k: sum((c.get('usage') or {}).get(k, 0) for c in report['cases'])
                       for k in ('prompt_tokens', 'completion_tokens', 'total_tokens')}
    report['estimated_budget_tokens'] = sum(c.get('estimated_budget_tokens', 0) for c in report['cases'])
    (out / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf8')
    write_summary(report, out)
    failed = [c['id'] for c in report['cases'] if c['status'] == 'fail']
    skipped = [c['id'] for c in report['cases'] if c['status'] == 'unverified']
    if not report['cases']:
        raise SystemExit('no tests selected for these targets and levels')
    outcome = 'FAILED ' + ', '.join(failed) if failed else 'ALL PASS'
    if skipped:
        outcome = (outcome if failed else 'INCOMPLETE') + f' ({len(skipped)} unverified)'
    print(outcome, '->', out / 'report.json')
    return 1 if failed else 2 if skipped else 0


def cmd_setup(cfg, _args):
    versions = runtime.ensure(cfg)
    print('runtime', versions, 'cache', cfg['runtime']['cache'])
    try:
        from playwright.sync_api import sync_playwright
        import yaml  # noqa: F401
    except ImportError as error:
        raise SystemExit(f'{error}; run: python -m pip install -r testkit/requirements.txt')
    try:
        with sync_playwright() as pw:
            pw.chromium.launch().close()
    except Exception:
        raise SystemExit('Chromium missing; run: python -m playwright install chromium')
    print('browser ok')
    return 0


def cmd_up(cfg, args):
    import tempfile
    from host import Host
    from model import ModelServer
    plugins = [p for p in resolve_targets(cfg, args.targets)[0] if p != SERIES]
    mode = 'relay' if args.real else 'scripted'
    if args.real:
        if not args.budget or args.budget < 0:
            raise SystemExit('up --real requires a positive --budget <tokens>')
        cfg['model']['budget_tokens'] = args.budget
    folder = Path(tempfile.mkdtemp(prefix='tt-up-'))
    model = ModelServer(cfg, mode)
    host = Host(cfg, folder, plugins, model.base_url, [p.name for p in config.FIXTURES.iterdir() if p.is_file()])
    try:
        host.prepare()
        print('host', host.start())
        print('workspace', host.work)
        print('model', cfg['model']['route'] if args.real else 'scripted (replies only, no tool calls)', '- Ctrl+C to stop')
        while host.proc.poll() is None:
            time.sleep(1)
    except KeyboardInterrupt:
        pass
    finally:
        host.stop()
        model.close()
        print('usage', model.usage, 'tool calls', len(model.calls))
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('setup')
    test = sub.add_parser('test')
    test.add_argument('targets', nargs='*')
    test.add_argument('--level', default='L0-L3')
    test.add_argument('--case')
    test.add_argument('--budget', type=int)
    test.add_argument('--out', type=Path)
    up = sub.add_parser('up')
    up.add_argument('targets', nargs='+')
    up.add_argument('--real', action='store_true')
    up.add_argument('--budget', type=int)
    args = parser.parse_args()
    cfg = config.load()
    return {'setup': cmd_setup, 'test': cmd_test, 'up': cmd_up}[args.command](cfg, args)


if __name__ == '__main__':
    sys.exit(main())
