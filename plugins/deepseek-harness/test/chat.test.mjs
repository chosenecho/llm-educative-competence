import test from 'node:test'
import assert from 'node:assert/strict'
import { apply, name } from '../index.mjs'

const human = text => ({
  role: 'user', id: 'same-id', content: [{ type: 'text', text }], source: { kind: 'user' },
})
const hints = messages => messages.filter(m => m.source.kind === name)
const activity = '帮我核对活动排期，A 厅关闭，只给结果'
const budget = '帮我按新预算重新安排采购，报销上限改为 90 元'

function harness() {
  const hooks = new Map()
  const teardown = []
  const warnings = []
  apply({
    logger: { warn: message => warnings.push(message) },
    on(key, callback) { hooks.set(key, callback); return () => hooks.delete(key) },
    effect(factory) { teardown.push(...factory()) },
    commands: { register() { return () => {} } },
  })
  const emit = (key, ...args) => hooks.get(key)?.(...args)
  function agent() {
    const events = []
    const nodes = []
    const session = {
      id: 'same-id', surface: { nodes }, events,
      async readEvents() { return events.slice() },
      deriveMessages() {
        return nodes.map(seq => events[seq]).filter(e => e.type === 'user/message').map(e => e.data)
      },
      append(type, data, options) {
        const event = { type, data, seq: events.length }
        if (type === 'developer/message') {
          if (session.fail) throw Error('synthetic write failure')
          const { startSeq, endSeq } = options.surfaceOp
          assert.deepEqual(options.sourceEventSeqs, [startSeq])
          assert.equal(startSeq, endSeq)
          assert.equal(events[startSeq].data.source.kind, name)
          assert.deepEqual(data.message.content, [])
          nodes[nodes.indexOf(startSeq)] = event.seq
        } else if (type === 'user/message') nodes.push(event.seq)
        events.push(event)
        emit('session/event', session, event)
      },
    }
    return { session, whenIdle: async () => {} }
  }
  async function step(agent, messages, options = {}) {
    const payload = { agent, messages, turn: 1, step: 1, signal: new AbortController().signal, ...options }
    const next = () => ({ kind: 'enter', messages, startsRequestSeries: true })
    const decision = await emit('agent/pre-step', payload, options.next ?? next)
    if (decision.kind === 'enter' && !payload.signal.aborted) {
      for (const m of decision.messages) agent.session.append('user/message', m)
    }
    return decision
  }
  return { hooks, emit, agent, step, warnings, unload() { while (teardown.length) teardown.pop()() } }
}

test('ACT, KIT and open planning use current requests and preserve the original messages', async () => {
  const host = harness()
  const a = host.agent()
  const b = host.agent()
  const input = Object.freeze(human(activity))
  const [one, two] = await Promise.all([host.step(a, [input]), host.step(b, [human(budget)])])
  assert.equal(one.messages[0], input)
  assert.equal(one.startsRequestSeries, true)
  const [act] = hints(one.messages)
  const [kit] = hints(two.messages)
  assert.match(act.content[0].text, /清场|收尾/)
  assert.match(act.content[0].text, /只给最终结果/)
  assert.match(kit.content[0].text, /预算/)
  assert.doesNotMatch(kit.content[0].text, /90 元|时间窗/)
  assert.notEqual(act.id, kit.id)
  host.emit('agent/turn-stopping', { agent: a })
  assert.deepEqual(a.session.deriveMessages(), [input])
  assert.equal(hints(b.session.deriveMessages()).length, 1)
  const open = await host.step(a, [human('和我一起规划社区活动')], { turn: 2 })
  assert.match(hints(open.messages)[0].content[0].text, /分工和关键取舍/)
  host.unload()
  assert.equal(host.hooks.size, 0)
  for (const agent of [a, b]) assert.equal(hints(agent.session.deriveMessages()).length, 0)
})

test('ordinary, quoted, synthetic, ambiguous, rejected and aborted inputs pass through', async () => {
  const host = harness()
  const a = host.agent()
  for (const text of ['今天周几', '停止协作', '“帮我排期”', '> 帮我排期', '帮我翻译“帮我排期”',
    '示例：帮我排期', '帮我核对排期。\n停止协作', '/collab 帮我', '~~~\n帮我排期\n~~~',
    '对方说，上限有变，请重新选箱子。', '停止协作，帮我按普通聊天处理。']) {
    const input = [human(text)]
    assert.equal((await host.step(a, input)).messages, input)
  }
  const synthetic = { ...human(activity), source: { kind: 'runtime-context' } }
  for (const batch of [[synthetic], [human(activity), human('退出')], []]) {
    assert.equal((await host.step(a, batch)).messages, batch)
  }
  const rejected = { kind: 'reject' }
  assert.equal(await host.step(a, [human(activity)], { next: () => rejected }), rejected)
  assert.equal((await host.step(a, [human(activity)], { signal: AbortSignal.abort() })).messages.length, 1)
  assert.equal(hints(a.session.deriveMessages()).length, 0)
})

test('a change before the request, synchronized drafts and explicit re-entry', async () => {
  const host = harness()
  const a = host.agent()
  const cases = [
    [' A 厅不能用了，你重新帮我安排一下，其他条件不变。', /保留未变条件/],
    ['上限从80改为90元，其他条件不变，请重新选箱子。', /最新预算/],
    ['帮我同步更新内部排班和居民公告，只拟稿，不发布。', /每份交付物.*共同事实一致[\s\S]*不发送、不发布/],
    ['交付日期提前，请重新评估资源。', /最新更正/],
  ]
  for (const [i, [input, expected]] of cases.entries()) {
    await host.step(a, [human('停止协作')], { turn: i * 2 + 1 })
    const result = await host.step(a, [human(input)], { turn: i * 2 + 2 })
    assert.match(hints(result.messages)[0].content[0].text, expected)
    assert.equal(hints(a.session.deriveMessages()).length, 1)
  }
})

test('research cases distinguish confirmed changes, scoped delegation and unrelated clock times', async () => {
  const host = harness()
  const a = host.agent()
  const cases = [
    ['最迟 16:00 交还，A 关了，剩下全交给你，只要结果。', /收尾时间[\s\S]*只给最终结果/],
    ['B 的清场超了，保留其余要求，和我核对。', /时间窗/],
    ['交还改为 15:44，其他不变。', /时间窗/],
    ['预算最多 80 元。你决定，只给方案。', /最新预算[\s\S]*只给最终结果/],
    ['报销上限已确认改为 90 元，其余不变。', /最新预算/],
    ['两份都替我改，只拟稿。', /每份交付物[\s\S]*不发布/],
    ['帮我检查居民公告，网页 12:00 截止。', /核查已有建议/],
    ['帮我核对活动公告 16:00 发布。', /核查已有建议/],
    ['帮我审查广告预算。', /最新预算/],
  ]
  for (const [input, expected] of cases) {
    const [note] = hints((await host.step(a, [human(input)])).messages)
    const text = note.content[0].text
    assert.match(text, expected)
    assert.doesNotMatch(text, /整组|容量/)
    if (!/清场|交还/.test(input)) assert.doesNotMatch(text, /时间窗|收尾时间|清场/)
  }
  for (const input of ['同事问‘能改成 90 吗’，还没批。', '如果改为 90 会怎样？先别改。',
    '报销上限改为 90 元，尚未批准。', '预算改为 90 元吗？', '“交还改为 15:44，其他不变。”']) {
    assert.equal(hints((await host.step(a, [human(input)])).messages).length, 0)
  }
})

test('tool continuation, duplicate hook and user steering keep at most one active hint', async () => {
  const host = harness()
  const a = host.agent()
  const first = await host.step(a, [human(activity)])
  await host.step(a, [], { step: 2 })
  assert.equal(hints(a.session.deriveMessages()).length, 1)
  await host.step(a, [human('停止协作')], { step: 3 })
  assert.equal(hints(a.session.deriveMessages()).length, 0)
  const second = await host.step(a, [first.messages[0]], { turn: 2, next: () => first })
  assert.equal(hints(second.messages).length, 1)
})

test('error and abort boundary cleanup runs outside event publication', async () => {
  for (const kind of ['error', 'aborted']) {
    const host = harness()
    const a = host.agent()
    await host.step(a, [human(activity)])
    a.session.append('turn/end', { turn: 1, reason: { kind } })
    await Promise.resolve()
    assert.equal(hints(a.session.deriveMessages()).length, 0)
    assert.equal(a.session.events[1].data.source.kind, name)
  }
})

test('failed withdrawal is visible and prevents contaminated followups until recovery', async () => {
  const host = harness()
  const a = host.agent()
  await host.step(a, [human(activity)])
  a.session.fail = true
  host.emit('agent/status', { agent: a, status: 'idle' })
  assert.equal(host.warnings.length, 1)
  await assert.rejects(host.step(a, [human('你好')], { turn: 2 }), /write failure/)
  a.session.fail = false
  await host.step(a, [human('你好')], { turn: 3 })
  assert.equal(hints(a.session.deriveMessages()).length, 0)
})

test('reload and late mounting remove inherited hints even without session/event replay', async () => {
  const old = harness()
  const a = old.agent()
  await old.step(a, [human(activity)])
  for (const created of [true, false]) {
    const host = harness()
    const resumed = host.agent()
    resumed.session.events.push(...a.session.events)
    resumed.session.surface.nodes.push(0, 1)
    if (created) await host.emit('agent/created', { agent: resumed })
    await host.step(resumed, [human('你好')], { turn: 2 })
    assert.equal(hints(resumed.session.deriveMessages()).length, 0)
    assert.equal(resumed.session.deriveMessages()[0].content[0].text, activity)
  }
})
