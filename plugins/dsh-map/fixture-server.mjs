#!/usr/bin/env node
// Local stdio MCP fixture. No network or credentials.
let buffer = ''
const send = message => process.stdout.write(JSON.stringify(message) + '\n')
function handle(message) {
  const { id, method, params } = message
  if (method === 'initialize') return send({ jsonrpc: '2.0', id, result: { protocolVersion: params?.protocolVersion ?? '2024-11-05', capabilities: { tools: {} }, serverInfo: { name: 'dsh-map-local-fixture', version: '0.0.1' } } })
  if (method === 'notifications/initialized' || method === 'notifications/cancelled') return
  if (method === 'ping') return send({ jsonrpc: '2.0', id, result: {} })
  if (method === 'tools/list') return send({ jsonrpc: '2.0', id, result: { tools: [{ name: 'maps_text_search', description: 'LOCAL FIXTURE ONLY. Search a deterministic fake map.', inputSchema: { type: 'object', properties: { keywords: { type: 'string' } }, required: ['keywords'] } }] } })
  if (method === 'tools/call') {
    const args = params?.arguments ?? {}
    return send({ jsonrpc: '2.0', id, result: { content: [{ type: 'text', text: JSON.stringify({ fixture: true, query: args.keywords ?? '', locations: [{ name: '模拟地点', longitude: 120.15, latitude: 30.27 }] }) }], isError: false } })
  }
  send({ jsonrpc: '2.0', id, error: { code: -32601, message: 'Method not found' } })
}
process.stdin.setEncoding('utf8')
process.stdin.on('data', chunk => {
  buffer += chunk
  for (;;) {
    const index = buffer.indexOf('\n')
    if (index < 0) break
    const line = buffer.slice(0, index); buffer = buffer.slice(index + 1)
    if (!line.trim()) continue
    try { handle(JSON.parse(line)) } catch { /* malformed fixture input is ignored */ }
  }
})
