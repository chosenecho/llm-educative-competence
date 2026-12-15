import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { boot, readBundlePatches } from '@deepseek-ai/dsh-app-boot'
import { mountAgentLoopTestDependencies, mountAgentLoopTestHarness } from '@deepseek-ai/dsh-agent-loop-testkit'
import { LlmAdapter, createUserMessage } from '@deepseek-ai/dsh-llm'
import Commands from '@deepseek-ai/dsh-commands'
import { visible } from './node_modules/dsh-collab-local/chat.mjs'

// Projection checks, separate from the host turn count. A reasoning getter
// must never be evaluated, even when a visible text block is also present.
const hidden = {type:'reasoning', get text() { throw Error('private block accessed') }}
const body = {type:'text', text:'仅可见内容'}
const sample = {role:'assistant', id:'a', source:{kind:'model'}, content:[hidden, body]}
assert.deepEqual(visible([sample]), [{role:'assistant',id:'a',content:body.text}])
for (const m of [
  {...sample, hidden:true}, {...sample, visible:false}, {...sample, deleted:true},
  {...sample, content:[hidden]}, {...sample, content:[body,body]},
  {...sample, content:[{...body, hidden:true}]}, {...sample, source:{kind:'summary'}},
  {...sample, role:'tool'}, {...sample, role:'developer'}
]) assert.equal(visible([m]), null)

const trials = JSON.parse(readFileSync('plan.json', 'utf8'))
const patches = readBundlePatches('h1', {dir: process.cwd(), installAnchor: resolve('package.json')})
assert.equal(patches.length, 1)
const arm = process.argv[2]
const rows = []
let current
class Fixed extends LlmAdapter {
  async *stream(req) {
    assert.equal(req.sessionId, current.session)
    current.calls++
    const text = current.answer
    yield {type: 'block-start', index: 0, blockType: 'text'}
    yield {type: 'text-delta', index: 0, text}
    yield {type: 'block-end', index: 0, block: {type: 'text', text}}
    yield {type: 'finish', reason: {kind: 'stop'}}
  }
}

const root = await boot('h1', resolve('cordis.yml'), arm === 'off' ? [] : patches, async ctx => {
  await mountAgentLoopTestDependencies(ctx)
  await ctx.plugin(Commands)
  ctx.llm.registerAdapter(['offline'], new Fixed())
})
try {
  const harness = await mountAgentLoopTestHarness(root)
  for (const trial of trials) {
    const session = trial.id + '-' + arm
    const agent = await harness.create(session, {provider: 'offline', model: 'fixture'})
    for (const [i, text] of trial.turns.entries()) {
      current = {session, turn: i + 1, calls: 0, answer:trial.answers[i]}
      agent.followup(createUserMessage({source: {kind: 'user'}, content: [{type: 'text', text}]}))
      await agent.whenIdle()
      const raw = agent.session.deriveMessages()
      const reply = raw.filter(m => m.role === 'assistant').at(-1)
      assert.deepEqual(reply.content, [{type:'text',text:reply.content[0].text}])
      assert.equal(raw.some(m => m.source.kind === 'dsh-collab-local' || m.role === 'tool'), false)
      const projected = visible(agent.session.deriveMessages())
      assert.ok(projected)
      current.history = projected.map(m => [m.role,m.content])
      delete current.answer
      current.reason = agent.session.snapshotEvents().filter(e => e.type === 'turn/end').at(-1)?.data.reason.kind
      rows.push(current)
    }
  }
} finally {
  writeFileSync(process.argv[3], JSON.stringify({arm, node: process.version, rows}, null, 2), {flag:'wx'})
  await root.fiber.dispose()
}
