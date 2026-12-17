export const AMAP_CREDENTIAL_KEY = 'dsh-map/amap-web-service'
export const AMAP_TOOL_LOADING = 'on-demand'
export function amapRegistration(keyRef) {
  if (!/^[A-Za-z_][A-Za-z0-9_]*$/.test(keyRef)) throw new TypeError('invalid credential reference')
  return { transport: 'streamable-http', url: 'https://mcp.amap.com/mcp', headers: { Authorization: 'Bearer $' + '{credential:' + keyRef + '}' }, toolLoading: AMAP_TOOL_LOADING }
}
export function registerMapMcp(ctx, name, entry) {
  if (!ctx.mcpManager || typeof ctx.mcpManager.register !== 'function') throw new Error('Harness MCP manager is unavailable')
  return ctx.mcpManager.register(name, entry)
}

export function registerLocalFixture(ctx, name, command, args = []) {
  return registerMapMcp(ctx, name, {
    transport: 'stdio', command, args, cwd: '', env: {},
    toolLoading: AMAP_TOOL_LOADING,
  })
}
