import * as map from './index.mjs'
import assert from 'node:assert/strict'
import { setTimeout as sleep } from 'node:timers/promises'
export const inject = ['agents','tools','mcpManager']
export function apply(ctx) {
  setTimeout(() => run(ctx).then(() => console.log('P0 PASS'), e => console.error('P0 FAIL', e.stack)), 900)
}
async function run(ctx) {
  const plugin = ctx.plugin(map)
  const row = () => ctx.mcpManager.list().find(r => r.name === map.name)
  await sleep(1200)
  console.log('P0 registered', JSON.stringify(row()))
  assert(row()?.status.state === 'connected' && row().status.toolCount === 1)
  const a = await ctx.agents.create({sessionId: crypto.randomUUID()})
  const b = await ctx.agents.create({sessionId: crypto.randomUUID()})
  const tool = (agent,name) => ctx.tools.get('mcp__map_p0__'+name,agent)
  const search = agent => tool(agent,'maps_text_search')
  const loader = agent => tool(agent,'load_tools')
  console.log('P0 before',ctx.tools.getAll(a.agent).map(t=>t.name).filter(n=>n.includes('mcp')))
  assert(loader(a.agent) && loader(b.agent) && !search(a.agent) && !search(b.agent))
  const exec = {agent:a.agent, signal:AbortSignal.timeout(3000)}
  await loader(a.agent).execute({tools:['maps_text_search']},exec)
  assert(search(a.agent) && !search(b.agent) && !search(undefined))
  const result = await search(a.agent).execute({keywords:'West Lake'},exec)
  const data = JSON.parse(result.content[0].text)
  assert(data.fixture && data.query === 'West Lake')
  console.log('P0 scoped A only', JSON.stringify(data))
  await plugin.dispose()
  await sleep(500)
  console.log('P0 removed', JSON.stringify(row()))
  assert(!row() && !search(a.agent) && !loader(a.agent) && !loader(b.agent))
  await a.dispose()
  await b.dispose()
}
