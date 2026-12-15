import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { guidance, instruction } from './policy.mjs'

const msg = text => ({role:'user', source:{kind:'user'}, content:[{type:'text',text}]})
const plan = JSON.parse(readFileSync(new URL('./plan.json', import.meta.url)))
for (const trial of plan) {
  test(trial.id, () => {
    assert.equal(trial.turns.length, trial.alpha3.length)
    trial.turns.forEach((text, i) => assert.equal(guidance(msg(text)), trial.alpha3[i] ? instruction : undefined, text))
  })
}
test('quoted operands and requested format', () => {
  for (const text of ['请将「停止」替换为「继续」，其余原样。','仅改第三句，其他不变。给我全文。','其他一字不改，把甲和乙互换。']) {
    assert.equal(guidance(msg(text)), instruction, text)
  }
})
test('no action, veto, malformed quotes or multi-line input', () => {
  for (const text of ['只看原文，其余不动。','别把甲换成乙，其他不变。','把甲换成乙，其余不动，先别动。','翻译：把甲换成乙，其他不变。','“把甲换成乙，其他不变。','>把甲换成乙，其余照旧。','把甲换成乙，\n其余照旧。','甲'.repeat(1024)+'把甲换成乙，其余照旧。']) {
    assert.equal(guidance(msg(text)), undefined, text)
  }
})
test('admit one user text block only', () => {
  const m = msg(plan[0].turns[1])
  for (const v of [null, {}, {...m, source:null}, {...m, role:'assistant'}, {...m, source:{kind:'tool'}}, {...m, content:[...m.content,...m.content]}, {...m, content:[{type:'text',text:1}]}]) {
    assert.equal(guidance(v), undefined)
  }
})
