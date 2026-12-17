import { fileURLToPath } from 'node:url'
import { registerLocalFixture } from './contract.mjs'
export const name = 'map_p0'
export const inject = ['mcpManager']
export function apply(ctx) {
  const fixture = fileURLToPath(new URL('./fixture-server.mjs', import.meta.url))
  registerLocalFixture(ctx, name, process.execPath, [fixture])
}
