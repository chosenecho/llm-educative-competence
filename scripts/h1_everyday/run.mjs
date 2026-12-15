// Copy next to the isolated DSH dependencies, then pass the project root as argv[2].
import {boot} from '@deepseek-ai/dsh-app-boot'
import {mountAgentLoopTestDependencies,mountAgentLoopTestHarness,provideWorkingDirectoryFixture} from '@deepseek-ai/dsh-agent-loop-testkit'
import {LlmAdapter, createUserMessage} from '@deepseek-ai/dsh-llm'
import SkillRegistry from '@deepseek-ai/dsh-skill'
import * as ToolSkill from '@deepseek-ai/dsh-tool-skill'
import {readFileSync, appendFileSync, writeFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {createHash} from 'node:crypto'
import assert from 'node:assert/strict'
const [repo,out,mode]=process.argv.slice(2)
assert.ok(!mode||['transfer','bare'].includes(mode))
const read = (path,hash) => {
  const raw=readFileSync(resolve(repo,path),'utf8').replaceAll('\r\n','\n')
  assert.equal(createHash('sha256').update(raw).digest('hex'),hash)
  return raw
}
const cases=JSON.parse(read('scripts/h1_everyday/cases.json','de10d07e00420666088d580ec3c736502628855c749f94ae3b2f43dd2733df51'))
const transfer=JSON.parse(read('scripts/h1_everyday/transfer.json','e75b05c138aaccc476c65e7fd65d4303d1a285c6975255454907773d107a2dea'))
const skill=read('scripts/h1_everyday/skill-v12.md','5293232e7cddaa389cb895b4961685e523be1be8275c6bbf92c398a74ff87a26')
const def={name:'try-with-me',description:skill.match(/^description: (.+)$/m)[1],content:skill.split('---\n')[2].trim(),source:'runtime'}
const model='local-q35-2b'
const live=Boolean(out)
if(live)writeFileSync(out,'',{flag:'wx'})
let row,scripted
function convert(m){
  const content=m.content.filter(b=>b.type==='text').map(b=>b.text).join('\n\n')
  const tool_calls=m.content.filter(b=>b.type==='tool-call').map(({id,name,arguments:args})=>
    ({id,type:'function',function:{name,arguments:args}}))
  return {role:m.role,content,...(m.toolCallId?{tool_call_id:m.toolCallId}:{}),
    ...(tool_calls.length?{tool_calls}:{})}
}
async function generate(call){
  const request={model,temperature:0,seed:42,max_tokens:320,stream:false,
    chat_template_kwargs:{enable_thinking:false},messages:call.messages.map(convert),
    tools:(call.tools??[]).map(tool=>({type:'function',function:tool}))}
  const res=await fetch('http://127.0.0.1:18856/v1/chat/completions',{
    method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(request),
    redirect:'error',signal:AbortSignal.timeout(120000)})
  const data=await res.json()
  if(!res.ok) throw Error(JSON.stringify(data.error))
  assert.equal(data.model,model)
  const {message,finish_reason}=data.choices[0]
  Object.assign(call,{message,finish_reason,usage:data.usage,model:data.model})
  return message
}
class Local extends LlmAdapter {
  async *stream(req) {
    const call={system:req.system,tools:req.tools,messages:req.messages.map(m=>({role:m.role,source:m.source.kind,content:m.content,toolCallId:m.toolCallId}))}
    row.calls.push(call)
    if(row.calls.length>3){call.blocked='tool loop';throw Error('tool loop')}
    const msg=scripted||!live?{content:scripted??'校验'}:await generate(call)
    if(msg.tool_calls?.length){
      const [{id,function:{name,arguments:args}}]=msg.tool_calls
      assert.equal(msg.tool_calls.length,1)
      assert.equal(name,'skill')
      yield {type:'block-start',index:0,blockType:'tool-call'}
      yield {type:'tool-call-delta',index:0,id,name,argumentsDelta:args}
      yield {type:'block-end',index:0,block:{type:'tool-call',id,name,arguments:args}}
      yield {type:'finish',reason:{kind:'tool-calls'}}
      return
    }
    const text=msg.content??''
    yield {type:'block-start',index:0,blockType:'text'}
    yield {type:'text-delta',index:0,text}
    yield {type:'block-end',index:0,block:{type:'text',text}}
    yield {type:'finish',reason:{kind:'stop'}}
  }
}
const root=await boot('everyday',resolve('cordis.yml'),[],async ctx=>{
  await mountAgentLoopTestDependencies(ctx)
  provideWorkingDirectoryFixture(ctx)
  ctx.systemPrompt.section({name:'base',order:1,text:'你是中文助手，请按用户要求完成任务。'})
  await ctx.plugin(SkillRegistry)
  if(mode!=='bare')await ctx.plugin(ToolSkill)
  ctx.llm.registerAdapter(['offline'],new Local())
})
try {
  const h=await mountAgentLoopTestHarness(root)
  let unregister
  for (const arm of mode==='bare'?['bare','bareCue']:['plain','catalog',mode?'cue':'explicit']) {
    if(arm==='catalog')unregister=root.skills.register(def)
    if(arm==='cue'||arm==='bareCue'){
      unregister?.()
      root.systemPrompt.section({name:'cue',order:50,text:transfer.cue})
    }
    for(const c of mode?transfer.cases:cases){
      // Keep the first recorded tool-loop failure. Run remaining cells only.
      if(mode==='transfer' && process.argv[5]==='resume' && arm==='plain' && c.id==='video')continue
      const agent=await h.create(arm+'-'+c.id,{provider:'offline',model:'local'})
      async function send(text,stage,fixed){
        scripted=fixed;row={id:c.id,arm,stage,calls:[]}
        agent.followup(createUserMessage({source:{kind:'user'},content:[{type:'text',text}]}))
        await agent.whenIdle()
        const events=await agent.session.readEvents()
        row.reason=events.filter(e=>e.type==='turn/end').at(-1)?.data.reason.kind
        if(!fixed){
          const sources=row.calls[0].messages.map(m=>m.source)
          assert.equal(sources.includes('skill-catalog'),arm==='catalog'||arm==='explicit')
          assert.equal(sources.includes('skill-invocation'),arm==='explicit')
          assert.equal(JSON.stringify(row.calls[0].messages).includes(transfer.cue),arm==='cue'||arm==='bareCue')
          if(live)appendFileSync(out,JSON.stringify(row)+'\n')
          console.log(arm,c.id,stage,row.reason,row.calls.length,row.calls.at(-1).message?.content?.slice(0,45)??'')
        }
        if(!row.calls.at(-1).blocked)assert.equal(row.reason,'completed')
      }
      if(c.before)await send(c.before[0],'seed',c.before[1])
      await send((arm==='explicit'?'/try-with-me ':'')+c.user,'main')
      if(c.next)await send(c.next,'next')
    }
  }
}finally{await root.fiber.dispose()}
