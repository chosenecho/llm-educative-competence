import assert from 'node:assert/strict'
import {createHash} from 'node:crypto'
import {readFileSync, writeFileSync} from 'node:fs'
import {performance} from 'node:perf_hooks'
import {resolveDraft} from '../h1_recall/policy.mjs'

const read = name => readFileSync(new URL(name, import.meta.url), 'utf8').replaceAll('\r\n','\n')
const sha = txt => createHash('sha256').update(txt).digest('hex')
const plan = read('plan.json')
const digest = sha(read('../h1_recall/policy.mjs'))
assert.equal(sha(plan), 'c135c810bf3594dfd8c564ab972b65d0b2976e7109afb2e3dd6cc22ec5a90816')
assert.equal(digest, 'b5108e68ef4b24fcf8b44ca7a1965e3e82cbd53453d1ba14ddc5891a8cf8c024')
const {base,positive,negative} = JSON.parse(plan)
const tasks = [...positive.map(([id,k,last,idx]) => [id,[...base[k],last],idx]),
  ...negative.map(([id,k,rest]) => [id,[...(base[k]??[]),...rest],null])]
const rows = [], batch = []
for(const [id,turns,expected] of tasks) {
  const msgs = turns.map((content,n) => ({role:n%2?'assistant':'user',content}))
  const before = JSON.stringify(msgs)
  const index = resolveDraft(msgs)
  assert.ok(index === null || (Number.isInteger(index) && msgs[index]?.role === 'assistant'))
  assert.equal(JSON.stringify(msgs),before)
  rows.push({id,expected,index})
  batch.push(msgs)
}
const samples = []
for (let i=0; i<200; i++) {
  for (const msgs of batch) {
    const start = performance.now()
    resolveDraft(msgs)
    if (i>=50) samples.push(performance.now()-start)
  }
}
samples.sort((a,b)=>a-b)
const p95 = samples[Math.ceil(samples.length*.95)-1]
const output = new URL('../../results/h1/versions/routes.json', import.meta.url)
if(process.argv.includes('--record')) writeFileSync(output,JSON.stringify({digest,rows,n:samples.length,p95,node:process.version},null,2),{flag:'wx'})
const saved = JSON.parse(readFileSync(output))
assert.deepEqual(saved.rows,rows)
assert.equal(saved.digest,digest)
assert.equal(saved.n,samples.length)
console.log('exact', rows.filter(r=>r.index!==null && r.index===r.expected).map(r=>r.id),
  'miss', rows.filter(r=>r.index===null && r.expected!==null).map(r=>r.id),
  'wrong',rows.filter(r=>r.index!==null && r.index!==r.expected))
console.log('local JS only, n',samples.length,'p95 ms saved/current', saved.p95,p95)
