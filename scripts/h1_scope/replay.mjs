import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { boot, readBundlePatches } from '@deepseek-ai/dsh-app-boot'
import { mountAgentLoopTestDependencies, mountAgentLoopTestHarness } from '@deepseek-ai/dsh-agent-loop-testkit'
import { LlmAdapter, createUserMessage } from '@deepseek-ai/dsh-llm'
import Commands from '@deepseek-ai/dsh-commands'
import { instruction } from './node_modules/dsh-collab-local/policy.mjs'

const trials = JSON.parse(readFileSync('plan.json', 'utf8'))
const patches = readBundlePatches('h1', {dir: process.cwd(), installAnchor: resolve('package.json')})
assert.equal(patches.length, 1)
const arm = process.argv[2]
const owned = m => m.source.kind === 'dsh-collab-local'
const rows = []
let current
class Fixed extends LlmAdapter {
  async *stream(req) {
    assert.equal(req.sessionId, current.session)
    current.calls++
    const hints = req.messages.filter(owned)
    current.ids = hints.map(m => m.id)
    for (const m of hints) {
      assert.equal(m.role, 'user')
      assert.deepEqual(m.content, [{type: 'text', text: instruction}])
    }
    current.history = req.messages.filter(m => !owned(m) && m.role !== 'system')
      .map(m => [m.role, m.content[0].text])
    const text = '固定回复' + current.turn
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
      current = {session, turn: i + 1, calls: 0}
      agent.followup(createUserMessage({source: {kind: 'user'}, content: [{type: 'text', text}]}))
      await agent.whenIdle()
      current.stale = agent.session.deriveMessages().filter(owned).length
      current.reason = agent.session.snapshotEvents().filter(e => e.type === 'turn/end').at(-1)?.data.reason.kind
      rows.push(current)
    }
  }
} finally {
  writeFileSync(process.argv[3], JSON.stringify({arm, node: process.version, instruction, rows}, null, 2), {flag:'wx'})
  await root.fiber.dispose()
}
