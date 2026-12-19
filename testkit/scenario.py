"""Run scenario files against a fresh local host (L3 scripted model, L4 real model)."""
import hashlib
import json
import re
import sqlite3
from contextlib import closing
import time
import traceback
from pathlib import Path

import yaml
from playwright.sync_api import expect, sync_playwright

from host import Host
from model import ModelServer

TURN_TIMEOUT = {'L3': 90, 'L4': 300}
FAILED_TURN = re.compile('本轮失败|This turn failed|请求失败')


class StepFailed(AssertionError):
    pass


def load(folder, case=None):
    found = []
    for path in sorted(folder.glob('*.yaml')):
        data = yaml.safe_load(path.read_text(encoding='utf8'))
        data['file'] = path
        if case and case not in (data['id'], *data.get('covers', [])):
            continue
        found.append(data)
    return found


def subset(expected, actual):
    if isinstance(expected, dict):
        return isinstance(actual, dict) and all(k in actual and subset(v, actual[k]) for k, v in expected.items())
    return expected == actual


def match_in_order(expected, calls):
    def matches(want, call):
        return (call['name'] == want['name'] and subset(want.get('args', {}), call['args'])
                and all(piece in (call['result'] or '') for piece in want.get('result_contains', [])))

    position = 0
    for want in expected:
        while position < len(calls) and not matches(want, calls[position]):
            position += 1
        if position == len(calls):
            return want
        position += 1
    return None


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def file_problem(path, rule):
    if rule.get('exists', True) != path.exists():
        return f'exists={path.exists()}'
    text = path.read_text(encoding='utf8', errors='replace') if path.exists() else ''
    for piece in rule.get('contains', []):
        if piece not in text:
            return f'does not contain {piece!r}'
    for piece in rule.get('absent', []):
        if piece in text:
            return f'still contains {piece!r}'
    if 'equals' in rule and text.replace('\r\n', '\n') != rule['equals']:
        return 'content differs from expected'
    return None


def role_locator(page, spec):
    exact = spec.get('exact', True)
    if 'label' in spec:
        return page.get_by_label(spec['label'], exact=exact)
    if 'text' in spec:
        return page.get_by_text(spec['text'], exact=exact)
    return page.get_by_role(spec['role'], name=spec['name'], exact=exact)


class Session:
    def __init__(self, cfg, level, scenario, out):
        self.cfg, self.level, self.scenario, self.out = cfg, level, scenario, out
        self.mode = 'scripted' if level == 'L3' else 'relay'

    def run(self):
        sc = self.scenario
        result = {'id': sc['id'], 'title': sc.get('title'), 'covers': sc.get('covers', []), 'level': self.level,
                  'mocked': self.mode == 'scripted', 'status': 'pass', 'reason': None, 'steps': [], 'pageerrors': []}
        self.out.mkdir(parents=True, exist_ok=True)
        model = ModelServer(self.cfg, self.mode)
        if self.mode == 'scripted' and 'organizer_script' in sc:
            model.organizer_script = sc['organizer_script']
        model.allowed_tools = set(sc['allowed_tools']) if 'allowed_tools' in sc else None
        host = Host(self.cfg, self.out / 'host', sc['plugins'], model.base_url, sc.get('fixtures', []))
        try:
            host.prepare()
            host.start()
            result['builds'] = host.builds
            with sync_playwright() as pw:
                browser = pw.chromium.launch()
                context = browser.new_context(locale=self.cfg['host']['locale'], viewport={'width': 1440, 'height': 900})
                context.route('**/*', lambda r: r.continue_() if r.request.url.startswith('http://127.0.0.1:') or
                              r.request.url.startswith('data:') or r.request.url.startswith('blob:') else r.abort())
                page = context.new_page()
                page.on('pageerror', lambda e: result['pageerrors'].append(str(e)))
                try:
                    self._open(page, host)
                    for index, step in enumerate(sc['steps'], 1):
                        record = self._step(page, host, model, index, step)
                        result['steps'].append(record)
                        if record['status'] == 'fail':
                            result['status'], result['reason'] = 'fail', f'step {index}: {record["reason"]}'
                            break
                finally:
                    browser.close()
            if result['status'] == 'pass' and result['pageerrors']:
                result['status'], result['reason'] = 'fail', 'page errors: ' + result['pageerrors'][0][:300]
            if result['status'] == 'pass' and model.errors:
                result['status'], result['reason'] = 'fail', 'model server: ' + model.errors[0]
            skipped = [step['reason'] for step in result['steps'] if step['status'] == 'unverified']
            if result['status'] == 'pass' and skipped:
                result.update(status='unverified', reason=' / '.join(skipped))
        except Exception as error:
            result['status'], result['reason'] = 'fail', f'{type(error).__name__}: {error}'
            (self.out / 'error.txt').write_text(traceback.format_exc(), encoding='utf8')
        finally:
            host.stop()
            model.close()
        result['usage'] = model.usage
        if model.estimated_tokens:
            result.update(usage_unknown=True, estimated_budget_tokens=model.estimated_tokens)
        result['models'] = sorted(model.models)
        result['model_errors'] = model.errors
        return result

    def _open(self, page, host):
        page.goto(host.url, wait_until='domcontentloaded')
        notice = page.get_by_role('button', name='继续', exact=True)
        workspace = page.get_by_role('button', name='选择工作区')
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            if notice.count() and notice.first.is_visible() and notice.first.is_enabled():
                notice.first.click(timeout=2000)
            if workspace.count() and '默认工作区' in (workspace.first.inner_text() or ''):
                break
            page.wait_for_timeout(300)
        else:
            raise StepFailed('host page did not reach a session with the default workspace')
        if name := self.scenario.get('explore_together_profile'):
            profile = page.evaluate("""async name => {
                const response = await fetch('/explore-together/settings', {method:'POST',
                    headers:{'X-Explore-Together-Settings':'1','Content-Type':'application/json'},
                    body:JSON.stringify({action:'create',name})})
                if (!response.ok) throw Error('create profile: ' + response.status)
                return response.json()
            }""", name)
            if not profile['enabled'] or profile['current']['name'] != name:
                raise StepFailed('test profile not enabled')
        self._select_preset(page)

    def _select_preset(self, page):
        preset = self.scenario.get('preset')
        if preset:
            page.get_by_role('button', name='标准模式').first.click()
            page.get_by_role('menuitem', name=re.compile(re.escape(preset))).first.click()
            expect(page.get_by_role('button', name=re.compile(re.escape(preset.split(' · ')[0])))).to_be_visible(timeout=5000)

    def _step(self, page, host, model, index, step):
        start = time.monotonic()
        record = {'index': index, 'say': step.get('say'), 'do': step.get('do'), 'status': 'pass', 'reason': None,
                  'tool_calls': []}
        expect_ = step.get('expect', {})
        before = {name: digest(host.work / name) for name in expect_.get('unchanged', [])}
        if self.level in step.get('skip', {}):
            record.update(status='unverified', reason=step['skip'][self.level], seconds=0)
            return record
        try:
            if 'say' in step:
                model.begin_turn(step.get('script', []) if self.mode == 'scripted' else [],
                                 expect_.get('system_counts', {}))
                self._say(page, model, step['say'])
                record['tool_calls'] = model.turn_calls()
                record['requests'] = list(model.snapshots.get(model.turn, []))
            for action in step.get('do', []):
                self._do(page, action)
            self._check(page, host, model, record, expect_, before)
        except StepFailed as error:
            record['status'], record['reason'] = 'fail', str(error)
        except Exception as error:
            record['status'], record['reason'] = 'fail', f'{type(error).__name__}: {str(error).splitlines()[0][:300]}'
        shot = self.out / f'{index:02d}.png'
        page.screenshot(path=str(shot))
        record['screenshot'] = shot.name
        record['seconds'] = round(time.monotonic() - start, 1)
        return record

    def _say(self, page, model, text):
        editor = page.get_by_role('textbox', name=re.compile('描述你想要构建|发消息或创建任务'))
        editor.fill(text)
        page.get_by_role('button', name='发送消息', exact=True).click()
        send = page.get_by_role('button', name='发送消息', exact=True)
        deadline = time.monotonic() + TURN_TIMEOUT[self.level]
        while time.monotonic() < deadline:
            page.wait_for_timeout(400)
            if model.errors:
                raise StepFailed('model server: ' + model.errors[0])
            if FAILED_TURN.search(page.locator('main').inner_text() if page.locator('main').count() else ''):
                raise StepFailed('host reported a failed turn')
            if model.turn in model.finished and send.count() and send.first.is_visible():
                page.wait_for_timeout(500)
                return
        raise StepFailed(f'turn did not finish within {TURN_TIMEOUT[self.level]}s')

    def _do(self, page, action):
        if 'click' in action:
            role_locator(page, action['click']).first.click()
        elif 'new_session' in action:
            if action['new_session'] is not True:
                raise StepFailed('new_session action must be true')
            page.get_by_role('button', name=re.compile('新建会话|New Session|New session')).first.click()
            expect(page.get_by_role('textbox', name=re.compile('描述你想要构建'))).to_be_visible()
            self._select_preset(page)
        elif 'fill' in action:
            role_locator(page, action['fill']).first.fill(str(action['fill']['value']))
        elif 'press' in action:
            page.keyboard.press(action['press'])
        elif 'wait' in action:
            page.wait_for_timeout(int(action['wait']))
        else:
            raise StepFailed(f'unknown action {action}')
        page.wait_for_timeout(300)

    def _check_activity(self, page, host, model, record, rule):
        path = host.home / '.dsh' / 'explore-together' / 'profiles.sqlite'
        deadline = time.monotonic() + (50 if self.level == 'L4' else 5)
        with closing(sqlite3.connect(path.as_uri() + '?mode=ro', uri=True)) as db:
            while True:
                if model.errors:
                    raise StepFailed(model.errors[0])
                sessions = db.execute('''SELECT s.session FROM memory_sources s
                    JOIN profiles p ON p.id=s.profile AND p.since IS NOT NULL
                    JOIN session_profiles b ON b.profile=p.id AND b.session=s.session
                    WHERE p.name=? AND s.processed=1 ORDER BY s.id''', (self.scenario['explore_together_profile'],)).fetchall()
                if len(sessions) >= rule['sessions']:
                    break
                if time.monotonic() >= deadline:
                    raise StepFailed('organizer did not commit the expected sources')
                page.wait_for_timeout(150)
            if len(set(sessions)) != rule['sessions'] or len(sessions) != rule['sessions']:
                raise StepFailed('expected one processed message per distinct session')
            events = db.execute('''SELECT a.id,e.progress,e.question,n.quote,s.session,e.note
                FROM activity_events e JOIN activities a ON a.id=e.activity
                JOIN notes n ON n.id=e.note AND n.profile=a.profile AND n.space=a.space
                JOIN memory_blocks b ON b.note=n.id
                JOIN memory_sources s ON s.id=b.source AND s.profile=n.profile AND s.space=n.space''').fetchall()
            if len(events) != 1 or db.execute('SELECT count(*) FROM activities').fetchone()[0] != 1:
                raise StepFailed('expected exactly one sourced activity and one event')
            key, progress, question, quote, session, note = events[0]
            if quote != self.scenario['steps'][0]['say'] or session != sessions[0][0]:
                raise StepFailed('activity evidence does not match the first user turn')
            if not re.search(rule['progress'], progress) or not re.search(rule['question'], question or ''):
                raise StepFailed('stored progress or open question missing')
            record['activity'] = dict(id=key, note=note, sessions=len(sessions), progress=progress, question=question)
            if rule.get('followup'):
                found = False
                for call in record['tool_calls']:
                    if call['name'] == 'activity_search':
                        found = any(row['id'] == key for row in json.loads(call['result']))
                    if found and call['name'] == 'activity_read' and call['args'].get('id') == key:
                        detail = json.loads(call['result'])
                        if detail['id'] == key and any(subset(dict(note=note, progress=progress, question=question,
                                                                quote=quote), e) for e in detail['events']):
                            return
                raise StepFailed('search and read did not return the saved event in order')

    def _check(self, page, host, model, record, want, before):
        calls = record['tool_calls']
        if 'activity' in want:
            self._check_activity(page, host, model, record, want['activity'])
        if 'system_counts' in want or 'each_offered' in want or 'initial_views' in want:
            requests = [r for r in record.get('requests', []) if r['tools']]
            if not requests:
                raise StepFailed('no agent request with tools')
            if not set(want.get('initial_views', [])).issubset(requests[0]['views']):
                raise StepFailed(f'initial view context mismatch: {requests[0]["views"]}')
            for request in requests:
                if request['system'] != want.get('system_counts', {}):
                    raise StepFailed(f'prompt mismatch: {request["system"]}')
                missing = set(want.get('each_offered', [])) - set(request['tools'])
                if missing:
                    raise StepFailed(f'missing at step {request["step"]}: {sorted(missing)}')
        if want.get('tools'):
            missing = match_in_order(want['tools'], calls)
            if missing:
                seen = [(c['name'], c['args']) for c in calls]
                raise StepFailed(f'expected tool call {missing} in order; saw {seen}')
        missing = set(want.get('offered', [])) - model.offered.get(model.turn, set())
        if missing:
            raise StepFailed(f'tools not offered to the model: {sorted(missing)}')
        if want.get('no_tools') and calls:
            raise StepFailed(f'expected no tool call; saw {[c["name"] for c in calls]}')
        if not want.get('allow_tool_errors'):
            for call in calls:
                if call['result'] and re.search(r'"error"\s*:\s*(?!null\b|false\b|""|\{\}|\[\])', call['result']):
                    raise StepFailed(f'tool {call["name"]} returned an error: {call["result"][:300]}')
        for spec in want.get('ui', []):
            locator = role_locator(page, spec).first
            if spec.get('state', 'visible') == 'visible':
                expect(locator).to_be_visible(timeout=15000)
            else:
                expect(locator).to_be_hidden(timeout=15000)
            if 'contains' in spec:
                expect(locator).to_contain_text(str(spec['contains']), timeout=15000)
            if 'value' in spec:
                expect(locator).to_have_value(str(spec['value']), timeout=15000)
        for name, old in before.items():
            if digest(host.work / name) != old:
                raise StepFailed(f'{name} changed but should not')
        for name, rule in want.get('files', {}).items():
            problem = file_problem(host.work / name, rule)
            deadline = time.monotonic() + 10
            while problem and time.monotonic() < deadline:
                page.wait_for_timeout(500)
                problem = file_problem(host.work / name, rule)
            if problem:
                raise StepFailed(f'{name}: {problem}')
        body = page.locator('body').inner_text()
        if self.level == 'L4':
            for pattern in want.get('live_reply_patterns', []):
                if not re.search(pattern, model.last_reply) or not re.search(pattern, body):
                    raise StepFailed(f'final answer missing {pattern!r}')
        for piece in want.get('reply_contains', []):
            if piece not in body:
                raise StepFailed(f'page does not show {piece!r}')
