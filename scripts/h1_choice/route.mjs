import {readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {guidance, instruction} from '../h1_scope/policy.mjs'
const cases = JSON.parse(readFileSync(0, 'utf8'))
const hints = Object.fromEntries(Object.entries(cases).map(([id, turns]) => [id, turns.map(text => {
  const note = guidance({role:'user', source:{kind:'user'}, content:[{type:'text', text}]})
  assert.ok(note === undefined || note === instruction)
  return Number(note === instruction)
})]))
console.log(JSON.stringify({hints, instruction}))
