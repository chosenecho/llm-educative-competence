// Production DSH agent loop, in-memory sessions and a deterministic local provider.
// No model quality, disk persistence, browser or user behavior is inferred here.
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { boot, readBundlePatches } from '@deepseek-ai/dsh-app-boot'
import { defineTool } from '@deepseek-ai/dsh-tools'
import { Context } from '@deepseek-ai/cordis'
import { LlmAdapter, createUserMessage } from '@deepseek-ai/dsh-llm'
import Commands from '@deepseek-ai/dsh-commands'
import { mountAgentLoopTestDependencies, mountAgentLoopTestHarness } from '@deepseek-ai/dsh-agent-loop-testkit'
import * as plugin from 'dsh-collab-local'

for (const name of ['dsh-app-boot', 'dsh-agent-loop-testkit', 'dsh-agent-loop', 'dsh-llm', 'dsh-session']) {
  const root = new URL('./node_modules/@deepseek-ai/' + name + '/', import.meta.url)
  assert.ok(import.meta.resolve('@deepseek-ai/' + name).startsWith(root.href))
  assert.equal(JSON.parse(readFileSync(new URL('package.json', root))).version, '0.3.0-rc.2')
}
const ctx = new Context()
const calls = []
const started = Promise.withResolvers()
let nextFailure
class RecordingAdapter extends LlmAdapter {
  async *stream(request) {
    calls.push(request)
    const fault = nextFailure
    nextFailure = undefined
    if (fault === 'error') throw new Error('Synthetic provider error')
    if (fault === 'tool') {
      const block = { type: 'tool-call', id: 'check-1', name: 'verify_hours', arguments: '{}' }
      yield { type: 'block-start', index: 0, blockType: block.type }
      yield { type: 'block-end', index: 0, block }
      yield { type: 'finish', reason: { kind: 'tool-calls' } }
      return
    }
    if (fault === 'aborted') {
      started.resolve()
      await new Promise((_, reject) => request.signal.addEventListener('abort',
        () => reject(request.signal.reason), { once: true }))
    }
    yield { type: 'block-start', index: 0, blockType: 'text' }
    yield { type: 'text-delta', index: 0, text: 'fixture' }
    yield { type: 'block-end', index: 0, block: { type: 'text', text: 'fixture' } }
    yield { type: 'finish', reason: { kind: 'stop' } }
  }
}
const hints = messages => messages.filter(m => m.source?.kind === 'dsh-collab-local')
const textOf = m => m.content.map(block => block.text).join('')
const log = agent => agent.session.snapshotEvents()
async function send(agent, text, expected, outcome = 'completed', steps = 1) {
  const prev = calls.filter(r => r.sessionId === agent.session.id).length
  const user = createUserMessage({ content: [{ type: 'text', text }], source: { kind: 'user' } })
  agent.followup(user)
  await agent.whenIdle()
  const end = log(agent).filter(e => e.type === 'turn/end').at(-1)
  assert.equal(end?.data.reason.kind, outcome, JSON.stringify(end))
  const requests = calls.filter(r => r.sessionId === agent.session.id)
  assert.equal(requests.length, prev + steps, 'unexpected provider count for ' + text)
  const messages = requests.at(-1).messages
  assert.deepEqual(messages.filter(m => m.id === user.id), [user], 'original message preserved')
  const notes = hints(messages)
  assert.equal(notes.length, Number(expected), text + ' ' + JSON.stringify(notes))
  if (expected) assert.match(textOf(notes[0]), /\[collab:turn\]/)
  assert.equal(hints(agent.session.deriveMessages()).length, 0, 'stale context after ' + outcome)
  return messages
}

try {
  await mountAgentLoopTestDependencies(ctx)
  await ctx.plugin(Commands)
  ctx.llm.registerAdapter(['offline'], new RecordingAdapter())
  const harness = await mountAgentLoopTestHarness(ctx)
  const create = id => harness.create(id, { provider: 'offline', model: 'fixture' })
  const a = await create('activity')
  const task = '帮我核对活动排期，只给结果'
  await send(a, task, false)
  const mounted = await ctx.plugin(plugin)
  const b = await create('budget')
  const [activity, budget] = await Promise.all([
    send(a, '帮我核对活动排期，只给结果。A 厅关闭，12 人，需连续 60 分钟并留 15 分钟清场。', true),
    send(b, '帮我按新预算重新安排采购。报销上限改为 90 元。', true),
  ])
  assert.doesNotMatch(JSON.stringify(activity), /90 元/)
  assert.doesNotMatch(JSON.stringify(budget), /A 厅/)
  assert.notEqual(hints(activity)[0].id, hints(budget)[0].id)
  assert.match(textOf(hints(activity)[0]), /只给最终结果/)
  assert.match(textOf(hints(budget)[0]), /预算/)
  await send(a, 'A 厅不能用了，你重新帮我安排一下，其他条件不变。', true)
  await send(b, '上限从80改为90元，其他条件不变，请重新选箱子。', true)
  await send(b, '同事问“能改成 90 吗”，还没批。', false)
  await send(b, '如果改为 90 会怎样？先别改。', false)
  const drafts = await send(a, '帮我同步更新内部排班和居民公告，只拟稿，不发布。', true)
  assert.match(textOf(hints(drafts)[0]), /同步/)
  assert.match(textOf(hints(drafts)[0]), /不发布/)
  for (const line of ['帮我检查居民公告，网页 12:00 截止。', '帮我核对活动公告 16:00 发布。']) {
    const bulletin = await send(a, line, true)
    assert.doesNotMatch(textOf(hints(bulletin)[0]), /收尾时间|清场/)
  }
  assert.ok(log(a).some(e => e.type === 'user/message' && e.data.source.kind === 'dsh-collab-local'),
    'The raw session log retains plugin events even after removal from the active surface')
  await send(a, '停止协作', false)
  await send(b, '今天是星期几？', false)
  await send(b, '翻译这句话：“帮我核对活动排期，只给结果”', false)
  await send(b, '和我一起规划社区活动', true)
  const c = await create('kit')
  const original = '10 组各 6 件，另备 12 件。白箱容量 80 租金 90 元，橙箱容量 75 租金 70 元。优先容量最大。'
  await send(c, original, false)
  await send(c, '预算最多 80 元。你决定，只给方案。', true)
  await send(c, '同事问“能改成 90 吗”，还没批。', false)
  await send(c, '如果改为 90 会怎样？先别改。', false)
  const confirmed = await send(c, '报销上限已确认改为 90 元，其余不变。', true)
  const humanTexts = messages => messages.filter(m => m.source?.kind === 'user').map(textOf)
  assert.equal(humanTexts(confirmed)[0], original)
  assert.equal(humanTexts(confirmed).length, 5)
  assert.match(textOf(hints(confirmed)[0]), /预算|上限/)
  const d = await create('brief')
  await send(d, '全权委托你拟内部排班和公告。周二和周四必须现场登记。', true)
  const change = '台账更正，网页日 14 份申请，完成 9 件，周三网页维护。两份都替我改，只拟稿。'
  const revision = await send(d, change, true)
  assert.match(humanTexts(revision)[0], /周二和周四/)
  assert.match(textOf(hints(revision)[0]), /同步|一致/)
  assert.doesNotMatch(textOf(hints(revision)[0]), /清场|装箱/)
  await send(d, '先停，不要发，也别讲了。', false)
  let executions = 0
  let steerDuringTool = false
  ctx.tools.register(defineTool({
    name: 'verify_hours', description: 'Synthetic hours', parameters: {},
    output: { schema: { type: 'string' }, render: (_, value) => [{ type: 'text', text: value }] },
    async execute() {
      executions++
      if (steerDuringTool) {
        a.steer(createUserMessage({ content: [{ type: 'text', text: '停止协作' }], source: { kind: 'user' } }))
      }
      return '14:30 to 16:00'
    },
  }))
  nextFailure = 'tool'
  const continued = await send(a, task, true, 'completed', 2)
  assert.equal(executions, 1)
  assert.equal(hints(calls.at(-2).messages)[0].id, hints(continued)[0].id)
  steerDuringTool = true
  nextFailure = 'tool'
  const steered = await send(a, task, false, 'completed', 2)
  assert.equal(executions, 2)
  assert.equal(hints(calls.at(-2).messages).length, 1)
  assert.equal(humanTexts(steered).at(-1), '停止协作')
  nextFailure = 'error'
  await send(a, task, true, 'error')
  await send(a, '你好', false)
  nextFailure = 'aborted'
  const work = send(b, task, true, 'aborted')
  await Promise.race([started.promise, work])
  b.cancel({ kind: 'user' })
  await work
  await send(b, '你好', false)
  await mounted.dispose()
  await send(a, task, false)
  console.log('PASS natural chat, DSH AgentLoop 0.3.0-rc.2, synthetic adapter, calls:', calls.length)
} finally {
  await ctx.fiber.dispose()
}

// Test manifest discovery and YAML mounting separately from direct plugin activation.
const patches = readBundlePatches('h1', { dir: process.cwd(), installAnchor: resolve('package.json') })
assert.equal(patches.length, 1)
const profile = await boot('h1', resolve('cordis.yml'), patches, async root => {
  await mountAgentLoopTestDependencies(root)
  await root.plugin(Commands)
  root.llm.registerAdapter(['offline'], new RecordingAdapter())
})
try {
  const driver = await mountAgentLoopTestHarness(profile)
  const agent = await driver.create('from-profile', { provider: 'offline', model: 'fixture' })
  assert.ok(profile.commands.find(agent, 'collab'))
  await send(agent, '帮我按新预算重新安排采购', true)
  await send(agent, '谢谢', false)
  console.log('PASS DSH profile bundle discovery, patch load and ordinary chat')
} finally {
  await profile.fiber.dispose()
}
