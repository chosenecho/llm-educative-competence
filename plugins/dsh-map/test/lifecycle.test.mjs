import { test } from 'node:test'
import assert from 'node:assert/strict'
import { AMAP_CREDENTIAL_KEY, AMAP_TOOL_LOADING, amapRegistration, registerMapMcp } from '../contract.mjs'
test('map registration, tool call and plugin-scope disposal', async () => {
  const available = new Map(); let registered, disposed = false
  const manager = { register(name, entry) { registered = { name, entry }; available.set(name, async (tool, args) => ({ name, tool, args, fixture: true })); return () => { disposed = true; available.delete(name) } } }
  const dispose = registerMapMcp({ mcpManager: manager }, 'dsh-map-amap', amapRegistration('DSH_MAP_AMAP_KEY'))
  assert.equal(registered.entry.toolLoading, 'on-demand'); assert.equal(registered.entry.url, 'https://mcp.amap.com/mcp')
  assert.match(registered.entry.headers.Authorization, /credential:DSH_MAP_AMAP_KEY/)
  assert.equal((await available.get('dsh-map-amap')('maps_text_search', { keywords: '西湖' })).fixture, true)
  dispose(); assert.equal(disposed, true); assert.equal(available.has('dsh-map-amap'), false)
  assert.equal(AMAP_CREDENTIAL_KEY, 'dsh-map/amap-web-service'); assert.equal(AMAP_TOOL_LOADING, 'on-demand')
})
test('secret excluded from URL and manager absence fails closed', () => {
  assert.equal(amapRegistration('DSH_MAP_AMAP_KEY').url.includes('key='), false)
  assert.throws(() => registerMapMcp({}, 'dsh-map-amap', {}), /unavailable/)
})
