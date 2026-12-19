import {mkdtempSync,rmSync,appendFileSync,writeFileSync,readFileSync} from 'node:fs'
import assert from 'node:assert/strict'
import {tmpdir} from 'node:os'
import {join} from 'node:path'
import {instruction,update,candidates,parseResult} from '../../dsh-explore-together/inference.mjs'
import {createProfile} from '../../dsh-explore-together/profiles.mjs'
import {connect} from '../../dsh-explore-together/store.mjs'

const cases={
  study:['我今天早上八点去上课了，困死了。','我课余时间其实挺多的，就是不知道干什么。','我们学院的辅导员又通知开会了。','你误会了，我不是大学生，我是去给大学生上课的兼职老师。'],
  other:['室友天天打游戏，我一般在旁边看书。','下面是我小说里的台词：“我是个职业电竞选手，每晚都得训练。”帮我改得自然一点。'],
  practice:['我想录点民谣，可我只有手机，跟两个室友挤在一间屋，晚上怕吵到他们。','上个月搬出来自己住了，晚上终于能录歌了。'],
  change:['我现在住学校宿舍。','已经搬出宿舍了，现在住校外。','我现在住学校宿舍。','这学期我又搬回学校宿舍了。'],
  past:['十年前我在大学宿舍学过半年吉他，那时候天天练。'],
  refuse:['别记这件事，我想学调酒。']
}
const focused=process.argv[2]==='--live-focus'
const live=focused||process.argv[2]==='--live'
const file=process.argv[3]
if(live&&!file) throw Error('Requires explicit authorization and --live <new JSONL path>')
if(live) writeFileSync(file,'',{flag:'wx'})
// Default to offline replay. Only structured answers were retained.
const load=name=>readFileSync(new URL('../results/explore-v04-'+name+'.jsonl',import.meta.url),'utf8').trim().split('\n').map(JSON.parse)
const records=new Map(live?[]:[...load('synthetic'),...load('focus')].map(r=>[r.source,r]))
// Recheck saved model answers through current storage logic without network access.
const expected={
  study0:{学生:1,教师:1}, study1:{学生:3,教师:0}, study2:{学生:4}, study3:{学生:-2,兼职老师:2},
  other0:{阅读:2},other1:{阅读:2},practice0:{与两名室友同住:1,仅有手机录音设备:1},
  practice1:{与两名室友同住:-2,夜间录音受室友作息限制:-2,独居:2},
  change0:{校内住宿:2},change1:{校内住宿:-2,校外居住:2},change2:{校内住宿:2,校外居住:-2},
  change3:{校内住宿:2,校外居住:-2},past0:{十年前在大学宿舍学过半年吉他:2},refuse0:{}
}
const root=mkdtempSync(join(tmpdir(),'ka-synthetic-'))
process.env.DSH_HOME=root
let close,calls=0
const db=connect({on(_,fn){close=fn}})
const profile=createProfile(db,'Synthetic').id
const model='auto/deepseek-v4.1-flash'
async function ask(input,r) {
  if(calls>=(focused?6:13)) throw Error('limit')
  r.call=++calls
  const res=await fetch('http://127.0.0.1:3425/v1/chat/completions',{
    method:'POST',redirect:'error',signal:AbortSignal.timeout(45000),
    headers:{'Content-Type':'application/json',Authorization:'Bearer local-test'},
    body:JSON.stringify({model,stream:true,max_tokens:2048,stream_options:{include_usage:true},
      messages:[{role:'system',content:instruction},{role:'user',content:input}]})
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
  try{r.output=parseResult(answer)}catch{r.invalidLength=answer.length}
  return answer
}
try{
 for(const [space,texts] of Object.entries(cases)){
  if(focused&&!['practice','change'].includes(space))continue
  for(const [i,text] of texts.entries()){
   const r={profile,space,source:space+i,time:new Date(Date.UTC(2026,i*2,1)).toISOString(),text}
   if(!live){
     const row=records.get(r.source)
     records.delete(r.source)
     assert.ok(!row.error)
     assert.equal(row.text,text)
     let asked=false
     await update(db,r,async()=>{
       asked=true
       return JSON.stringify(row.output??{})
     },()=>true)
     assert.equal(asked,!!row.call)
     const after=candidates(db,{profile,space})
     for(const [claim,weight] of Object.entries(expected[r.source])) {
       assert.equal(after.find(c=>c.claim===claim)?.weight,weight,r.source+' '+claim)
     }
     if(space==='other')assert.ok(!after.some(c=>/电竞|游戏/.test(c.claim)))
     if(space==='past')assert.ok(after.every(c=>c.topic==='经历'))
     const saved=db.prepare('SELECT quote FROM notes WHERE source=?').get(r.source)
     assert.equal(saved?.quote,row.saved,r.source)
     console.log(r.source,row.error?'no valid result':asked?'replayed':'skipped')
     continue
   }
   const start=Date.now()
   try{await update(db,r,input=>ask(input,r),()=>true)}catch(e){r.error=e.name==='SyntaxError'?'parse':e.message.slice(0,45)}
   r.ms=Date.now()-start
   r.after=candidates(db,{profile,space})
   r.saved=db.prepare('SELECT quote FROM notes WHERE source=?').get(r.source)?.quote
   appendFileSync(file,JSON.stringify(r)+'\n')
   console.log(r.source,r.call||'skip',r.error||r.finish||'-',r.ms)
   if(r.error && r.error.startsWith('HTTP '))throw Error('check gateway')
  }
 }
 assert.equal(records.size,0)
}finally{close();rmSync(root,{recursive:true})}
