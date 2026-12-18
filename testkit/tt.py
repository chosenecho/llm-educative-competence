"""Try Together test entry. Repositories are expected as siblings of try-together.

python -B testkit/tt.py setup                          # pinned Node + DSH runtime, browser check
python -B testkit/tt.py test                           # engineering regression, every repository, L0-L3
python -B testkit/tt.py test reading --level L3 --case P02
python -B testkit/tt.py accept [WR-01 ...]             # load AI product-acceptance cards
python -B testkit/tt.py evaluate [EV-01 ...]           # load real-model evaluations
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
import matrix  # noqa: E402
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


def regression_folder(cfg, target):
    return (config.ROOT if target == SERIES else config.plugin_repo(cfg, target)) / 'tests' / matrix.REGRESSION_DIR


def regression_cases(cfg, target, level, case_filter, out):
    """Run only scripted engineering regressions; real-model lanes load separately."""
    import scenario
    entries = matrix.load_regression(regression_folder(cfg, target))
    found = entries if case_filter is None else [
        entry for entry in entries if case_filter == entry.id or case_filter in entry.covers
    ]
    if not found:
        if case_filter is not None:
            return
        yield {'id': f'{target}/{level}', 'level': level, 'status': 'unverified',
               'reason': 'no scenario in tests/scenarios'}
    for entry in found:
        sc = entry.data
        if level in sc.get('skip', {}):
            yield {'id': sc['id'], 'level': level, 'status': 'unverified', 'reason': sc['skip'][level]}
            continue
        result = scenario.Session(cfg, level, sc, out / level / sc['id']).run()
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
    """Engineering regression: automatic, scripted model for L3, never real-model lanes."""
    levels = parse_levels(args.level)
    if 'L4' in levels:
        raise SystemExit('L4 真实模型不属于工程回归；产品验收卡用 tt.py accept，真实模型评估用 tt.py evaluate')
    plugins, others = resolve_targets(cfg, args.targets)
    if args.case is not None:
        available = []
        for target in plugins:
            available.extend(matrix.load_regression(regression_folder(cfg, target)))
        matrix.select_regression(available, args.case)
    if any(level in levels for level in ('L2', 'L3', 'L4')) and plugins:
        runtime.ensure(cfg)
    run = datetime.now().strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6]
    out = args.out or config.ROOT / 'results' / 'runs' / run
    out.mkdir(parents=True, exist_ok=True)
    env = {**os.environ, 'PYTHONDONTWRITEBYTECODE': '1', 'PYTHONUTF8': '1', 'PYTHONIOENCODING': 'utf-8'}
    report = {'run': run, 'lane': 'regression', 'levels': levels,
              'env': {'os': platform.platform(), 'python': platform.python_version(),
                      'node': subprocess.run(['node', '-v'], capture_output=True, text=True).stdout.strip() or None,
                      'test_node': cfg['runtime']['node'], 'dsh': cfg['runtime']['dsh'],
                      'model_route': None},
              'builds': {}, 'cases': []}

    def add(cases):
        for case in cases:
            case.setdefault('mocked', None)
            case.setdefault('lane', 'regression')
            report['cases'].append(case)
            print(f"{STATUS_MARK[case['status']]} {case['id']:40} {case['level']} {case.get('reason') or ''}"[:220], flush=True)

    for name in others:
        report['builds'][name] = git_state(config.SERIES / name)
        if 'L1' in levels:
            add([command_case(f'{name}/L1', 'L1', PYTHON_REPOS[name], config.SERIES / name, out / f'{name}-L1.log', env)])
    for plugin in plugins:
        if plugin == SERIES:
            if 'L3' in levels:
                add(regression_cases(cfg, SERIES, 'L3', args.case, out))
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
        if 'L3' in levels:
            add(regression_cases(cfg, plugin, 'L3', args.case, out))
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


def cmd_accept(cfg, args):
    """Show AI product-acceptance cards. This only loads cards; it does not judge them."""
    entries = matrix.load_acceptance()
    if not args.ids:
        print('AI 验收卡（真实模型；工程回归之外的产品能力验收入口）')
        for entry in entries:
            pending = matrix.pending_acceptance_sections(entry)
            state = '骨架待填：' + '、'.join(pending) if pending else '已填写'
            print(f'{entry.id:8} {entry.plugin:8} {state:18} {entry.path.relative_to(config.ROOT)}')
        return 0
    selected = []
    for case in args.ids:
        selected.extend(entry for entry in matrix.select_entry(entries, case) if entry not in selected)
    for index, entry in enumerate(selected):
        if index:
            print()
        print(entry.text.rstrip())
        pending = matrix.pending_acceptance_sections(entry)
        if pending:
            print(f'\n[骨架] {entry.id} 尚未填写：{"、".join(pending)}；不能据此判定通过或失败。')
    return 0


def cmd_evaluate(cfg, args):
    """Show real-model evaluations. No evaluation entries are defined in the skeleton."""
    entries = matrix.load_evaluations()
    if not args.ids:
        if not entries:
            print('暂无真实模型评估用例。格式见 tests/evaluations/README.md；评估不是发版必过项。')
            return 0
        print('真实模型评估（独立记录，不作为日常提交或发版必过项）')
        for entry in entries:
            print(f'{entry.id:8} {entry.plugin:8} {entry.path.relative_to(config.ROOT)}')
        return 0
    selected = []
    for case in args.ids:
        selected.extend(entry for entry in matrix.select_entry(entries, case) if entry not in selected)
    for index, entry in enumerate(selected):
        if index:
            print()
        print(entry.text.rstrip())
    return 0


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('setup')
    test = sub.add_parser('test')
    test.add_argument('targets', nargs='*')
    test.add_argument('--level', default='L0-L3')
    test.add_argument('--case')
    test.add_argument('--out', type=Path)
    accept = sub.add_parser('accept')
    accept.add_argument('ids', nargs='*')
    evaluate = sub.add_parser('evaluate')
    evaluate.add_argument('ids', nargs='*')
    up = sub.add_parser('up')
    up.add_argument('targets', nargs='+')
    up.add_argument('--real', action='store_true')
    up.add_argument('--budget', type=int)
    args = parser.parse_args()
    cfg = config.load()
    try:
        return {'setup': cmd_setup, 'test': cmd_test, 'accept': cmd_accept,
                'evaluate': cmd_evaluate, 'up': cmd_up}[args.command](cfg, args)
    except matrix.MatrixLookupError as error:
        print(error, file=sys.stderr)
        return 2


if __name__ == '__main__':
    sys.exit(main())
