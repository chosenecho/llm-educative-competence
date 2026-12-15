// Copied by check_h1_integration.py to the isolated npm project.
import assert from 'node:assert/strict'
import { Context } from '@deepseek-ai/cordis'
import Commands from '@deepseek-ai/dsh-commands'
import * as plugin from 'dsh-collab-local'
import { readFileSync } from 'node:fs'

for (const [pkg, version] of [['@deepseek-ai/dsh-commands', '0.3.0-rc.2'],
  ['@deepseek-ai/cordis', '4.2.0'], ['dsh-collab-local', '0.2.0']]) {
  const base = new URL('./node_modules/' + pkg + '/', import.meta.url)
  assert.ok(import.meta.resolve(pkg).startsWith(base.href), 'Unexpected package path ' + pkg)
  assert.equal(JSON.parse(readFileSync(new URL('package.json', base))).version, version)
}
const ctx = new Context()
const runtime = await ctx.plugin(Commands)
const session = () => {
  const events = []
  return { events, session: { append: (kind, payload) => events.push({kind, payload}) } }
}
const a = session(), b = session()
const run = (agent, line, signal = new AbortController().signal) =>
  ctx.commands.execute(agent, line, [], signal)
const plan = '/collab --slots 14:00 60 15 16:00 B=15:00-16:00 C=14:30-16:00'
assert.equal(await run(a, plan), undefined)
const mounted = await ctx.plugin(plugin)
assert.equal(ctx.commands.list(a).filter(x => x.name === 'collab').length, 1)
assert.equal(await run(a, 'ordinary chat'), undefined)
assert.equal(a.events.length, 0)
const [answer, privateDraft] = await Promise.all([run(a, plan), run(b, '/collab --result demo-private-42')])
assert.equal(answer.result.kind, 'success')
assert.match(answer.result.text, /C 14:30–15:30，15:45/)
assert.match(answer.result.text, /B 不可行.*15 分钟/)
assert.equal(privateDraft.result.kind, 'success')
assert.match(privateDraft.result.text, /只给最终结果/)
assert.doesNotMatch(JSON.stringify(b.events), /demo-private-42|14:30/)
assert.notEqual(answer.commandId, privateDraft.commandId)
for (const {events} of [a, b]) {
  assert.deepEqual(events.map(e => e.kind), ['command/run', 'command/done'])
  assert.ok(!('args' in events[0].payload))
  assert.equal(events[0].payload.commandId, events[1].payload.commandId)
}
assert.equal(a.events[1].payload.text, answer.result.text)
assert.match((await run(a, plan.replace('15 16:00', '15 15:44'))).result.text, /没有满足/)
assert.match((await run(b, '/collab --copy demo-copy-42')).result.text, /demo-copy-42/)
assert.match(b.events.at(-1).payload.text, /demo-copy-42/)
const count = a.events.length
await assert.rejects(run(a, plan, AbortSignal.abort()), { name: 'AbortError' })
assert.equal(a.events.length, count)
await mounted.dispose()
assert.equal(ctx.commands.find(a, 'collab'), undefined)
assert.equal(await run(b, plan), undefined)
await runtime.dispose()
console.log('PASS DSH commands 0.3.0-rc.2 + Cordis 4.2.0 (synthetic sessions)')
console.log(answer.result.text)
