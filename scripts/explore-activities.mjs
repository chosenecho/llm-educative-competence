import {mkdtempSync,rmSync,appendFileSync,writeFileSync,readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {instruction,update,parseResult} from '../../dsh-explore-together/inference.mjs'
import {createProfile} from '../../dsh-explore-together/profiles.mjs'
import {connect} from '../../dsh-explore-together/store.mjs'

import {search,detail} from '../../dsh-explore-together/activities.mjs'
const live=process.argv[2]==='--live'
const file=process.argv[3]??'results/explore-activities.jsonl'
if(live)writeFileSync(file,'',{flag:'wx'})
const rows=live?[]:readFileSync(file,'utf8').trim().split('\n').map(JSON.parse)
const root=mkdtempSync(join(tmpdir(),'ka-synthetic-'))
process.env.DSH_HOME=root
let close,calls=0
const db=connect({on(_,fn){close=fn}})
const profile=createProfile(db,'Synthetic').id
const model='auto/deepseek-v4.1-flash'
async function ask(input,r,system=instruction) {
  if(calls>=7) throw Error('limit')
  r.call=++calls
  const res=await fetch('http://127.0.0.1:3425/v1/chat/completions',{
    method:'POST',redirect:'error',signal:AbortSignal.timeout(45000),
    headers:{'Content-Type':'application/json',Authorization:'Bearer local-test'},
    body:JSON.stringify({model,stream:true,max_tokens:2048,stream_options:{include_usage:true},
      messages:[{role:'system',content:system},{role:'user',content:input}]})
  })
  if(!res.ok) throw Error('HTTP '+res.status)
  let buf='',answer=''
  for await(const part of res.body.pipeThrough(new TextDecoderStream())) {
    const lines=(buf+part).split('\n');buf=lines.pop()
    for(const line of lines){
      if(!line.startsWith('data:')||line.includes('[DONE]'))continue
      const event=JSON.parse(line.slice(5)), c=event.choices?.[0]
      if(event.model)r.model=event.model
      if(event.usage)r.tokens=[event.usage.prompt_tokens,event.usage.completion_tokens]
      if(c?.finish_reason)r.finish=c.finish_reason
      answer+=c?.delta?.content??''
    }
  }
  if (r.finish!=='stop'||/<\/?(think|reasoning|analysis)\b/i.test(answer))throw Error('incomplete')
  if(system===instruction)try{r.output=parseResult(answer)}catch{r.invalidLength=answer.length}
  return answer
}
const scope={profile,space:root}
writeFileSync(join(root,'old-street.md'),'旧街旁白合成样例')
const cases=[
 '我有点想做一段家乡声音纪录片，但还没开始。',
 '我昨天实际采访了爷爷半小时，聊了老街的叫卖声，准备把这次访谈整理成家庭口述史。',
 '今天接着做家庭口述史，我把爷爷的访谈整理了第一段，决定保留方言，街名还没核实。',
 '我另外开始做老街声音纪录片了，已经把旁白初稿保存到 old-street.md，用的素材来自家庭口述史里爷爷的访谈。',
 '我今天给老街声音纪录片补录了三段环境声，下一步还没决定用哪一段。',
 '把这句话翻译成英语，只给译文：我在桥边等你。',
 '我想试点新东西，但只有十分钟，不想再做老街的事了。']
const guide=readFileSync(new URL('../../dsh-explore-together/guidance.md',import.meta.url),'utf8')
try{
 for(const [i,text] of cases.entries()){
  const r={text,source:'synthetic-'+i,time:new Date(Date.UTC(2026,0,1+i)).toISOString()}
  const row=rows[i]
  if(!live)assert.equal(row.text,text)
  try{
   if(i<5)await update(db,{...r,...scope},input=>live?ask(input,r):JSON.stringify(row.output??{}),()=>true)
   else r.reply=live?await ask(text,r,guide+'\n近期活动 '+JSON.stringify(search(db,scope))):row.reply
  }catch(e){r.error=e.name}
  r.index=search(db,scope)
  if(!live){
   assert.equal(r.error,undefined)
   if(i===0)assert.deepEqual(r.index,[])
   if(i===5)assert.equal(r.reply,"I'll wait for you by the bridge.")
  }
  if(live)appendFileSync(file,JSON.stringify(r)+'\n')
  console.log(i,r.error??r.reply??r.index)
 }
 if(!live){
  const items=search(db,scope)
  assert.equal(items.length,2)
  const events=title=>detail(db,scope,items.find(x=>x.title===title).id).events
  const story=events('家庭口述史'),film=events('老街声音纪录片')
  assert.equal(story.length,2)
  assert.equal(film.length,2)
  assert.match(story[0].decision,/方言/)
  assert.match(story[0].question,/街名/)
  assert.match(film[0].question,/环境声/)
  assert.equal(film[1].file,'old-street.md')
  assert.equal(film[1].available,true)
  assert.equal(film[1].relatedTitle,'家庭口述史')
  console.log('Activity replay passed')
 }
}finally{close();rmSync(root,{recursive:true})}
