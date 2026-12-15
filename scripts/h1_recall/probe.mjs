import {resolveDraft} from './policy.mjs'
// Exploratory diagnostics outside the frozen host cases. Do not count as a gate.
for (const [expected, ...turns] of [
  [1, '请拟一份公告。','旧物交换\n周日开放。','把刚才那份原样贴回来。'],
  [null, '请写一份告示。','甲案：雨天延期。乙案：转室内。','只看原稿。'],
  [null, '请写一份告示。','周末开放。','第一版弃用，再写一版。','周日开放。','只看第一版。'],
  [null, '请写一份告示。','周末开放。','第一版作废，再写一版。','周日开放。','只看第一版。']
]) {
  const actual = resolveDraft(turns.map((content,i) => ({role:i%2?'assistant':'user',content})))
  console.log(JSON.stringify({turns,expected,actual}))
}
