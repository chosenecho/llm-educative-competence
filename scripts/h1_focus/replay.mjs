// Real DSH inbox, events and model request assembly. The response is fixed and local.
import assert from 'node:assert/strict'
import { readFileSync, writeFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { performance } from 'node:perf_hooks'
import { boot, readBundlePatches } from '@deepseek-ai/dsh-app-boot'
import { mountAgentLoopTestDependencies, mountAgentLoopTestHarness } from '@deepseek-ai/dsh-agent-loop-testkit'
import { LlmAdapter, createUserMessage } from '@deepseek-ai/dsh-llm'
import Commands from '@deepseek-ai/dsh-commands'
import * as original from 'dsh-collab-original'
import { instruction } from './node_modules/dsh-collab-local/policy.mjs'

const cfg = JSON.parse(readFileSync('cases.json', 'utf8'))
const regression = JSON.parse(readFileSync('regression.json', 'utf8'))
const patches = readBundlePatches('h1', { dir: process.cwd(), installAnchor: resolve('package.json') })
assert.equal(patches.length, 1)
const owned = m => m.source?.kind === 'dsh-collab-local'
const arms = ['off', 'old', 'on']
const roots = []
const drivers = {}
let current
const fixed = '固定回复'
class Replay extends LlmAdapter {
  async *stream(req) {
    const t = performance.now()
    assert.equal(req.sessionId, current.session)
    const notes = req.messages.filter(owned)
    assert.ok(notes.length <= 1)
    const plain = req.messages.filter(m => !owned(m) && m.role !== 'system')
    assert.deepEqual(plain.map(m => [m.role, m.content[0].text]), current.history)
    current.calls++
    current.prep_ms = t - current.start
    current.hints = notes.length
    current.chars = notes[0]?.content[0]?.text.length ?? 0
    if (current.arm === 'on' && notes.length) assert.equal(notes[0].content[0].text, instruction)
    yield { type: 'block-start', index: 0, blockType: 'text' }
    current.first_ms = performance.now() - current.start
    yield { type: 'text-delta', index: 0, text: fixed }
    yield { type: 'block-end', index: 0, block: { type: 'text', text: fixed } }
    yield { type: 'finish', reason: { kind: 'stop' } }
  }
}

async function play(arm, key, turns) {
  const session = key + '-' + arm
  const agent = await drivers[arm].create(session, { provider: 'offline', model: 'fixture' })
  const history = []
  const measurements = []
  for (const text of turns) {
    history.push(['user', text])
    const input = createUserMessage({ content: [{ type: 'text', text }], source: { kind: 'user' } })
    current = { arm, session, history, calls: 0, start: performance.now() }
    agent.followup(input)
    await agent.whenIdle()
    const idle_ms = performance.now() - current.start
    const end = agent.session.snapshotEvents().filter(e => e.type === 'turn/end').at(-1)
    assert.equal(end?.data.reason.kind, 'completed')
    const stale = agent.session.deriveMessages().filter(owned).length
    assert.equal(stale, 0)
    const { calls, hints, chars, prep_ms, first_ms } = current
    assert.equal(calls, 1)
    measurements.push({ calls, hints, chars, prep_ms, first_ms, idle_ms, stale })
    history.push(['assistant', fixed])
  }
  return measurements
}

try {
  for (const arm of arms) {
    const root = await boot('h1', resolve('cordis.yml'), arm === 'on' ? patches : [], async ctx => {
      await mountAgentLoopTestDependencies(ctx)
      await ctx.plugin(Commands)
      if (arm === 'old') await ctx.plugin(original)
      ctx.llm.registerAdapter(['offline'], new Replay())
    })
    roots.push(root)
    drivers[arm] = await mountAgentLoopTestHarness(root)
  }
  const rows = []
  for (const phase of ['warmup', 'measure', 'regression']) {
    const n = phase === 'warmup' ? cfg.budget.warmups_per_arm
      : phase === 'measure' ? cfg.budget.pairs : regression.length
    for (let i = 0; i < n; i++) {
      const c = phase === 'regression' ? regression[i] : cfg.cases[i % cfg.cases.length]
      // Flip the order also across repetitions of the same case.
      const order = (i + Math.floor(i / cfg.cases.length)) % 2 ? ['on', 'off'] : ['off', 'on']
      if (phase === 'regression') order.push('old')
      for (const arm of order) {
        const turns = await play(arm, phase + '-' + i, c.turns ?? [c.text])
        rows.push({ phase, index: i, id: c.id, arm, turns })
      }
    }
  }
  writeFileSync(process.argv[2], JSON.stringify({ node: process.version, rows }, null, 2), { flag: 'wx' })
} finally {
  for (const root of roots) await root.fiber.dispose()
}
