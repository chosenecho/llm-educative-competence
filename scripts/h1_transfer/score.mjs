import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import * as before from '../h1_focus/policy.mjs'
import * as after from '../h1_switch/policy.mjs'

const { items } = JSON.parse(readFileSync(new URL('holdout.json', import.meta.url)))
assert.equal(before.instruction, after.instruction)
function route(policy) {
  return Object.fromEntries(items.map(([id, , text]) => {
    const hint = policy.guidance({role: 'user', source: {kind: 'user'}, content: [{type: 'text', text}]})
    assert.ok(hint === undefined || hint === before.instruction)
    return [id, hint ? 'A' : 'B']
  }))
}
console.log(JSON.stringify({instruction: before.instruction, before: route(before), after: route(after)}))
