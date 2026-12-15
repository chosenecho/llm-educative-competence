import assert from 'node:assert/strict'
import {writeFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {boot,readBundlePatches} from '@deepseek-ai/dsh-app-boot'
import {mountAgentLoopTestDependencies,mountAgentLoopTestHarness} from '@deepseek-ai/dsh-agent-loop-testkit'
import {LlmAdapter,createUserMessage} from '@deepseek-ai/dsh-llm'
import {defineTool} from '@deepseek-ai/dsh-tools'

const arm = process.argv[2]
const patches = readBundlePatches('h1',{dir:process.cwd(),installAnchor:resolve('package.json')})
assert.equal(patches.length,1)
const rows = []
let current
class Fixed extends LlmAdapter {
  async *stream(req) {
    assert.equal(req.sessionId,current.session)
    const messages = req.messages.map(m => ({
      role:m.role, source:m.source.kind, content:m.content,
      toolCallId:m.toolCallId, isError:m.isError
    }))
    current.calls.push({messages,tools:req.tools,system:req.system,provider:req.provider,model:req.model})
    if (current.session === 'adapter-error' && current.turn === 1) throw Error('synthetic-adapter-error')
    if (current.session.startsWith('tool-') && current.calls.length === 1) {
      const id = 'synthetic-call'
      const name = 'echo_fixture'
      const args = JSON.stringify({value:current.session})
      yield {type:'block-start',index:0,blockType:'tool-call'}
      yield {type:'tool-call-delta',index:0,id,name,argumentsDelta:args}
      yield {type:'block-end',index:0,block:{type:'tool-call',id,name,arguments:args}}
      yield {type:'finish',reason:{kind:'tool-calls'}}
      return
    }
    const text = '固定回复' + current.turn
    yield {type:'block-start',index:0,blockType:'text'}
    yield {type:'text-delta',index:0,text}
    yield {type:'block-end',index:0,block:{type:'text',text}}
    yield {type:'finish',reason:{kind:'stop'}}
  }
}

const root = await boot('h1',resolve('cordis.yml'),arm === 'off' ? [] : patches,async ctx => {
  await mountAgentLoopTestDependencies(ctx)
  ctx.systemPrompt.section({name:'base',order:1,text:'原有宿主指令。'})
  ctx.systemPrompt.section({name:'rules',order:50,text:'保留原有权限。'})
  ctx.systemPrompt.context({name:'fixture',order:1,text:'上下文代号：白帆。',required:true})
  ctx.tools.guard(() => current?.session === 'tool-denied' ? 'synthetic-guard-denied' : undefined)
  ctx.tools.register(defineTool({
    name:'echo_fixture',description:'本地合成回声，无外部动作。',
    parameters:{value:{type:'string',required:true}},
    output:{schema:{type:'string'},render:(_,value)=>[{type:'text',text:value}]},
    async execute({value}) {
      current.executions.push(value)
      if (value === 'tool-error') throw Error('synthetic-tool-error')
      return '回声：' + value
    }
  }))
  ctx.llm.registerAdapter(['offline'],new Fixed())
})
try {
  const harness = await mountAgentLoopTestHarness(root)
  for (const [session,turns] of [
    ['plain',['收到请回复。','换个话题。','不用继续了。']],
    ['tool-ok',['运行合成回声。']],
    ['tool-error',['模拟工具异常。']],
    ['tool-denied',['模拟宿主拒绝。']],
    ['adapter-error',['模拟适配器异常。','继续普通聊天。']]
  ]) {
    const agent = await harness.create(session,{provider:'offline',model:'fixture'})
    for (const [i,text] of turns.entries()) {
      current = {session,turn:i+1,text,calls:[],executions:[]}
      agent.followup(createUserMessage({source:{kind:'user'},content:[{type:'text',text}]}))
      await agent.whenIdle()
      const events = await agent.session.readEvents()
      current.reason = events.filter(e=>e.type === 'turn/end').at(-1)?.data.reason.kind
      current.outputs = agent.session.deriveMessages().filter(m=>m.role==='assistant')
        .flatMap(m=>m.content.filter(b=>b.type==='text').map(b=>b.text))
      rows.push(current)
    }
  }
  writeFileSync(process.argv[3], JSON.stringify({arm,node:process.version,rows},null,2),{flag:'wx'})
} finally {
  await root.fiber.dispose()
}
