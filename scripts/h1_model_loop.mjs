// Drive DSH with a real, loopback-only chat-completions endpoint. No Web shell or tools.
import { boot, readBundlePatches } from '@deepseek-ai/dsh-app-boot'
import { mountAgentLoopTestDependencies, mountAgentLoopTestHarness } from '@deepseek-ai/dsh-agent-loop-testkit'
import { LlmAdapter, createUserMessage } from '@deepseek-ai/dsh-llm'
import Commands from '@deepseek-ai/dsh-commands'
import { readFileSync, appendFileSync } from 'node:fs'
import { resolve } from 'node:path'
import assert from 'node:assert/strict'

const config = JSON.parse(readFileSync('cases.json', 'utf8'))
const flash = config.options.model === 'auto/deepseek-v4.1-flash'
const url = flash ? 'http://127.0.0.1:3425/v1/chat/completions' : 'http://127.0.0.1:18941/v1/chat/completions'
if (flash) assert.equal(config.endpoint, url)
const patches = readBundlePatches('h1', { dir: process.cwd(), installAnchor: resolve('package.json') })
assert.equal(patches.length, 1)
const runs = new Map()
class Local extends LlmAdapter {
  async *stream(req) {
    const log = runs.get(req.sessionId)
    const messages = req.messages.map(m => ({
      role: m.role, content: m.content.map(b => {
        assert.equal(b.type, 'text')
        return b.text
      }).join('\n'),
    }))
    const hints = req.messages.filter(m => m.source?.kind === 'dsh-collab-local')
    const row = { messages, hints: hints.length }
    log.push(row)
    const start = performance.now()
    const response = await fetch(url, {
      method: 'POST', redirect: 'error',
      headers: { 'Content-Type': 'application/json', ...(flash ? { Authorization: 'Bearer local-test' } : {}) },
      body: JSON.stringify({ ...config.options, messages }),
      signal: AbortSignal.any([req.signal, AbortSignal.timeout(120000)]),
    })
    if (!response.ok) {
      row.http_status = response.status
      throw Error('HTTP ' + response.status)
    }
    const data = await response.json()
    const result = data.choices[0]
    // Keep visible text only. Reasoning fields must not enter evidence or follow-up context.
    const text = result.message.content
    Object.assign(row, { elapsed_ms: Math.round(performance.now() - start), model: data.model,
      usage: data.usage, finish: result.finish_reason, text })
    assert.ok(typeof text === 'string' && text.length)
    yield { type: 'block-start', index: 0, blockType: 'text' }
    yield { type: 'text-delta', index: 0, text }
    yield { type: 'block-end', index: 0, block: { type: 'text', text } }
    yield { type: 'finish', reason: { kind: result.finish_reason === 'length' ? 'max-tokens' : 'stop' } }
  }
}
const contexts = []
try {
  const drivers = {}
  for (const arm of ['off', 'on']) {
    const root = await boot('h1', resolve('cordis.yml'), arm === 'on' ? patches : [], async ctx => {
      await mountAgentLoopTestDependencies(ctx)
      await ctx.plugin(Commands)
      ctx.llm.registerAdapter(['local'], new Local())
    })
    contexts.push(root)
    drivers[arm] = await mountAgentLoopTestHarness(root)
  }
  for (const [index, item] of config.cases.entries()) {
    for (const arm of index % 2 ? ['on', 'off'] : ['off', 'on']) {
      const id = item.id + '-' + arm
      const record = { id: item.id, arm, calls: [] }
      runs.set(id, record.calls)
      try {
        const agent = await drivers[arm].create(id, { provider: 'local', model: config.options.model })
        for (const text of item.turns) {
          agent.followup(createUserMessage({ content: [{ type: 'text', text }], source: { kind: 'user' } }))
          await agent.whenIdle()
          const end = agent.session.snapshotEvents().filter(e => e.type === 'turn/end').at(-1)
          assert.ok(!agent.session.deriveMessages().some(m => m.source?.kind === 'dsh-collab-local'))
          if (end.data.reason.kind === 'max-tokens' && record.calls.at(-1)?.finish === 'length') {
            record.error = 'max-tokens'
            break
          }
          assert.equal(end.data.reason.kind, 'completed')
        }
      } catch (error) {
        record.error = error.message
      }
      appendFileSync(process.argv[2], JSON.stringify(record) + '\n')
      console.log(id, record.calls.length, record.error ?? 'completed')
    }
  }
} finally {
  for (const root of contexts) await root.fiber.dispose()
}
