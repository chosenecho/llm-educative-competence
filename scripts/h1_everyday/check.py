"""Check the local transcript, separately from human interpretation of quality."""
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
LOGS = ROOT / 'results/h1/everyday'
BODY = (HERE / 'skill-v12.md').read_text('utf8').split('---\n')[2].strip()
PRIMARY = json.loads((HERE / 'cases.json').read_text('utf8'))
TRANSFER = json.loads((HERE / 'transfer.json').read_text('utf8'))


def check(name, cases, arms):
    rows = [json.loads(line) for line in (LOGS / (name + '.jsonl')).read_text('utf8').splitlines()]
    by_id = {c['id']: c for c in cases}
    expected = {(arm, c['id'], step) for c in cases for arm in arms
                for step in (['main', 'next'] if 'next' in c else ['main'])}
    assert len(rows) == len(expected)
    seen = {}
    tools = rows[0]['calls'][0].get('tools', [])
    assert [t['name'] for t in tools] == ([] if name == 'bare' else ['skill'])
    counts = {arm: Counter() for arm in arms}
    for row in rows:
        arm, key, step = row['arm'], row['id'], row['stage']
        expected.remove((arm, key, step))
        case, calls = by_id[key], row['calls']
        prefix = '/try-with-me ' if arm == 'explicit' else ''
        messages = calls[0]['messages']
        source = [m['source'] for m in messages]
        assert source.count('skill-catalog') == int(arm in ('catalog', 'explicit'))
        assert source.count('skill-invocation') == int(arm == 'explicit')
        assert messages[0]['role'] == 'system'
        base = [b['text'] for b in messages[0]['content']]
        assert base == ['You are an AI agent powered by DeepSeek Harness.', '你是中文助手，请按用户要求完成任务。'] + (
            [TRANSFER['cue']] if arm in ('cue', 'bareCue') else [])
        users = [m['content'][0]['text'] for m in messages if m['source'] == 'user']
        assert users == case.get('before', [])[:1] + [prefix + case['user']] + (
            [case['next']] if step == 'next' else [])
        texts = [b['text'] for m in messages if m['role']=='assistant' for b in m['content'] if b['type']=='text']
        assert texts == case.get('before', [])[1:] + ([seen[arm, key]] if step == 'next' else [])
        count = counts[arm]
        count['turns'] += 1
        for i, call in enumerate(calls):
            assert call.get('tools', []) == tools
            if 'model' not in call:
                assert i == 3 and len(calls) == 4 and row['reason'] == 'error'
                continue
            assert call['model'] == 'local-q35-2b'
            count['requests'] += 1
            count['tokens'] += call['usage']['total_tokens']
            if call['finish_reason'] == 'tool_calls':
                result = calls[i+1]['messages'][-1]
                tc = call['message']['tool_calls'][0]
                assert tc['function']['name'] == 'skill' and result['toolCallId'] == tc['id']
                text = result['content'][0]['text']
                if BODY in text:
                    assert json.loads(tc['function']['arguments'])['name'] == 'try-with-me'
                    count['loaded'] += 1
                else:
                    assert text.startswith('Error:')
                    count['bad_tool'] += 1
        if arm == 'explicit':
            assert any(BODY in m['content'][0]['text'] for m in messages if m['source']=='skill-invocation')
        if row['reason'] == 'completed':
            assert calls[-1]['finish_reason'] in ('stop', 'length')
            count[calls[-1]['finish_reason']] += 1
            seen[arm, key] = calls[-1]['message']['content']
        else:
            assert len(calls) == 4 and 'model' not in calls[-1]
            count['blocked'] += 1
    assert not expected
    for arm, count in counts.items():
        print(name, arm, dict(count))


if __name__ == '__main__':
    if not __debug__:
        raise RuntimeError('Run without -O')
    check('primary', PRIMARY, ['plain', 'catalog', 'explicit'])
    check('transfer', TRANSFER['cases'], ['plain', 'catalog', 'cue'])
    check('bare', TRANSFER['cases'], ['bare', 'bareCue'])
