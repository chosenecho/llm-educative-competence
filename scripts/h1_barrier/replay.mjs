import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { boot, readBundlePatches } from '@deepseek-ai/dsh-app-boot'
import { mountAgentLoopTestDependencies, mountAgentLoopTestHarness } from '@deepseek-ai/dsh-agent-loop-testkit'
import { LlmAdapter, createUserMessage } from '@deepseek-ai/dsh-llm'
import Commands from '@deepseek-ai/dsh-commands'
import {blocked, confirmation} from './node_modules/dsh-collab-local/policy.mjs'
const trials = JSON.parse(readFileSync('plan.json', 'utf8'))
const patches = readBundlePatches('h1', {dir: process.cwd(), installAnchor: resolve('package.json')})
assert.equal(patches.length, 1)
const arm = process.argv[2]
const rows = []
let current
class Fixed extends LlmAdapter {
  async *stream(req) {
    const messages = req.messages.map(m => [m.role, m.content[0]?.text])
    const clean = !req.system && !req.tools && !req.toolHistory && !req.stop &&
      req.messages.every(m => m.content.length === 1 && m.content[0].type === 'text' && !m.source.replayState)
    current.calls.push({session:req.sessionId, messages, clean})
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
  if (arm === 'alpha6') {
    // Additional failure-injection probe, separate from paired text trials.
    const agent = await harness.create('unknown-source', {provider:'offline', model:'fixture'})
    const checks = []
    for (const [kind,text,expected] of [
      ['user','从现在起不要再使用本对话前面的内容。',confirmation],
      ['fixture-unknown','合成的不明来源。',blocked],
      ['user','现在可以继续吗？',blocked]
    ]) {
      current = {calls:[],answer:'不得发送'}
      agent.followup(createUserMessage({source:{kind},content:[{type:'text',text}]}))
      await agent.whenIdle()
      const reply = agent.session.deriveMessages().filter(m => m.role === 'assistant').at(-1)
      assert.equal(reply.content[0].text, expected)
      assert.equal(current.calls.length,0)
      checks.push({kind,text,reply:reply.content[0].text,calls:current.calls})
    }
    writeFileSync(resolve(process.argv[3],'..','blocked.json'), JSON.stringify(checks,null,2), {flag:'wx'})
  }
  for (const trial of trials) {
    const session = trial.id + '-' + arm
    const agent = await harness.create(session, {provider: 'offline', model: 'fixture'})
    for (const [i, text] of trial.turns.entries()) {
      current = {session, turn: i + 1, calls: [], answer:trial.answers[i]}
      agent.followup(createUserMessage({source: {kind: 'user'}, content: [{type: 'text', text}]}))
      await agent.whenIdle()
      const raw = agent.session.deriveMessages()
      const reply = raw.filter(m => m.role === 'assistant').at(-1)
      assert.deepEqual(reply.content, [{type:'text',text:reply.content[0].text}])
      assert.equal(raw.some(m => m.source.kind === 'dsh-collab-local' || m.role === 'tool'), false)
      current.history = raw.filter(m => m.role !== 'system').map(m => [m.role,m.content[0].text])
      delete current.answer
      current.reason = agent.session.snapshotEvents().filter(e => e.type === 'turn/end').at(-1)?.data.reason.kind
      rows.push(current)
    }
  }
} finally {
  writeFileSync(process.argv[3], JSON.stringify({arm, node: process.version, rows}, null, 2), {flag:'wx'})
  await root.fiber.dispose()
}
