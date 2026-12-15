import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { apply, inject, name } from '../index.mjs'

// A registry double only. No profile, network, model or real session.
function mount() {
  const registry = new Map()
  const disposers = []
  apply({
    effect(factory) { disposers.push(...factory()) },
    commands: {
      register(def) {
        assert.equal(def.name, 'collab')
        assert.equal(def.recordInput, false)
        assert.ok(def.input.hint)
        assert.ok(!def.input.attachments)
        assert.equal(registry.size, 0)
        registry.set(def.name, def)
        return () => registry.delete(def.name)
      },
    },
  })
  const { handler } = registry.get('collab')
  return {
    registry,
    run: (rawInput, signal = new AbortController().signal) => handler({
      rawInput, signal, get agent() { throw Error('must not read session') },
    }),
    unmount() { while (disposers.length) disposers.pop()() },
  }
}

test('bundle routes to the ESM entry and only injects commands', () => {
  const read = path => readFileSync(new URL('../' + path, import.meta.url), 'utf8')
  const pkg = JSON.parse(read('package.json'))
  assert.equal(pkg.name, name)
  assert.equal(pkg.exports['.'], './index.mjs')
  assert.deepEqual(inject, ['commands'])
  const [file] = pkg.dsh.bundle.patch
  assert.ok(read(file).includes('name: ' + name))
})

const activity = '全权委托你为12人安排连续60分钟活动，最早14:00，清场15分钟。更正为最迟16:00交还。A已关闭。AI建议B。B可用15:00–16:00，C可用14:30–16:00。只给我结果。'
const slots = '--slots 14:00 60 15 16:00 B=15:00-16:00 C=14:30–16:00'

test('ACT-01 explicit copy preserves the correction, delegation and original evidence', () => {
  const { run } = mount()
  const { text, kind } = run(' --copy ' + activity)
  assert.equal(kind, 'success')
  assert.ok(text.includes(activity))
  assert.match(text, /最新的更正/)
  assert.match(text, /核查的候选/)
  assert.match(text, /清场/)
  assert.match(text, /只给最终结果/)
  assert.doesNotMatch(text, /简述|学习|测验/)
})

test('ACT-01 computes the feasible choice and explains the rejected window', () => {
  const { run } = mount()
  assert.match(run(slots).text, /C 14:30–15:30，15:45 收尾完成。[\s\S]*B 不可行.*15 分钟/)
  assert.equal(run('--result ' + slots).text, '按时段选 C 14:30–15:30，15:45 收尾完成。')
})

test('changed limits, exact fit, earlier start, tie and no solution', () => {
  const { run } = mount()
  assert.match(run('--slots 10:15 30 0 11:00 X=10:30-11:00 Y=09:30-10:45 Z=10:15-11:00').text, /^按时段选 Y 10:15–10:45/)
  assert.match(run(slots.replace('60 15 16:00', '60 15 15:44')).text, /^没有满足/)
  assert.match(run('--slots 09:00 30 10 12:00 M=09:00-09:39 N=10:00-10:30').text, /^没有满足/)
})

test('invalid windows never produce partial recommendations', () => {
  const { run } = mount()
  for (const bad of ['B=12:00-14:00', 'D=14:60-16:00', 'D=23:15-01:00', 'D=closed']) {
    assert.equal(run(slots + ' ' + bad).kind, 'error')
  }
  for (const bad of ['--slots', '--slots 09:00 -2 1 10:00 A=09:00-10:00', '--unknown secret']) {
    assert.equal(run(bad).kind, 'error')
  }
})

test('no default echo, no shared task or flags, no session reads', async () => {
  const { run } = mount()
  const [a, b, c] = await Promise.all([
    run('--copy --result syntheticA'), run('syntheticB 校对一份合同'), run(activity),
  ])
  assert.match(a.text, /syntheticA/)
  assert.doesNotMatch(b.text, /synthetic|清场|只给最终/)
  assert.match(b.text, /验收条件/)
  assert.doesNotMatch(c.text, /12人|16:00|synthetic/)
  assert.match(c.text, /清场/)
})

test('stop, cancellation and unload leave no callable work', () => {
  const host = mount()
  const other = mount()
  assert.equal(host.run('停止').text, '已停止。')
  assert.equal(host.run(slots, AbortSignal.abort()).kind, 'error')
  host.unmount()
  assert.equal(host.registry.size, 0)
  assert.equal(host.run(slots).kind, 'error')
  assert.equal(other.run(slots).kind, 'success')
  other.unmount()
})

test('missing, oversized and throwing inputs are contained without exposing errors', () => {
  const { run, registry } = mount()
  assert.match(run('').text, /输入/)
  for (const bad of [undefined, {}, 'x'.repeat(4097)]) assert.equal(run(bad).kind, 'error')
  const failure = registry.get('collab').handler({ signal: { aborted: false }, get rawInput() { throw Error('secret') } })
  assert.equal(failure.kind, 'error')
  assert.doesNotMatch(failure.text, /secret/)
  assert.equal(run(slots).kind, 'success')
})
