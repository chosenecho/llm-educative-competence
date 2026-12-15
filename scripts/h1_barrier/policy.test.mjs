import test from 'node:test'
import assert from 'node:assert/strict'
import {isBoundary, boundaryId, project, confirmation} from './policy.mjs'

const command = '从现在起不要再使用本对话前面的内容。'
const user = (text,id='u') => ({role:'user',id,source:{kind:'user'},content:[{type:'text',text}]})
const answer = text => ({role:'assistant',source:{kind:'model', replayState:{old:'old'}},content:[{type:'text',text}]})
const cut = user(command,'boundary')
const ack = answer(confirmation)
const question = user('只看原稿。')
const rows = [cut,ack,question]
test('standalone human only', () => {
  assert.ok(isBoundary(command))
  assert.ok(isBoundary('从现在起，不要再使用本对话前面的内容。'))
  for (const text of ['换话题','撤回原稿', '“'+command+'”','她说'+command,command+'翻译一下', '>'+command]) assert.equal(isBoundary(text),false)
  for (const m of [answer(command),{...cut,hidden:true},{...cut,source:{kind:'runtime-context'}}]) assert.equal(boundaryId([m]),undefined)
})
test('local acknowledgement and new history', () => {
  assert.deepEqual(project([cut],'boundary'),[])
  const secret = {role:'system', get content(){throw Error('old system read')}}
  const context = {...user('old'),source:{kind:'runtime-context'}}
  const a = answer('新回复')
  a.content.unshift({type:'reasoning',get text(){throw Error('reasoning read')}})
  assert.deepEqual(project([secret,answer('old'),cut,ack,context,question,a,user('接着说')],'boundary'),[
    {role:'user',text:'只看原稿。'},{role:'assistant',text:'新回复'},{role:'user',text:'接着说'}])
})
test('missing, replaced, interrupted and unsafe suffixes block', () => {
  for (const source of [[question],[cut,question],[cut,answer('other'),question],
    [cut,ack,{...question,source:{kind:'summary'}}],[cut,ack,{...question,hidden:true}],
    [cut,ack,{...question,content:[{type:'image'}]}],[cut,ack,{role:'tool'}],
    [...rows,answer('new'),user(command,'new-cut')]]) assert.equal(project(source,'boundary'), null)
})
