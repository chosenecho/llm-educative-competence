import assert from 'node:assert/strict'
import test from 'node:test'
import {readFileSync} from 'node:fs'
import {resolveDraft} from './policy.mjs'

const plan = JSON.parse(readFileSync(new URL('./plan.json', import.meta.url)))
for (const trial of plan) test(trial.id, () => {
  const rows = []
  trial.turns.forEach((content, i) => {
    rows.push({role:'user', content})
    assert.equal(resolveDraft(rows), trial.sources[i])
    rows.push({role:'assistant', content:trial.answers[i]})
  })
})
test('malformed, hidden, non-draft or uncertain', () => {
  const order = {role:'user', content:'请写一份公告'}
  const draft = {role:'assistant', content:'旧纸回收\n请带纸袋。'}
  const ask = {role:'user', content:'只给我看原稿'}
  assert.equal(resolveDraft([order,draft,ask]), 1)
  for (const rows of [null, [], [order, {...draft, hidden:true}, ask], [order,{...draft,content:[]},ask],
    [{...order, content:'我写的原稿，请润色。'},draft,ask], [{...order,content:'介绍一下天气。'},draft,ask],
    [order,draft,{...ask,content:'能不能只看原稿？'}], [order,draft,{...ask,content:'只看第二版'}]]) {
    assert.equal(resolveDraft(rows), null)
  }
})
