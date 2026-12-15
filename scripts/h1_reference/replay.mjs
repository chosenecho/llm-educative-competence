import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {resolve} from 'node:path'
import {boot} from '@deepseek-ai/dsh-app-boot'
import {mountAgentLoopTestDependencies,mountAgentLoopTestHarness} from '@deepseek-ai/dsh-agent-loop-testkit'
import {LlmAdapter,createUserMessage} from '@deepseek-ai/dsh-llm'
import {defineTool} from '@deepseek-ai/dsh-tools'
import {withReference} from './reference.mjs'

const plan = JSON.parse(readFileSync('plan.json','utf8'))
const arm = process.argv[2]
assert.ok(['plain','selected'].includes(arm))
const rows = []
let current, fixed
class Fixed extends LlmAdapter {
  async *stream(req) {
    assert.equal(req.sessionId,current.session)
    current.calls.push({
      provider:req.provider, model:req.model, tools:req.tools,
      messages:req.messages.map(m => ({role:m.role, source:m.source.kind, content:m.content})),
      system:req.system
    })
    const text = fixed
    yield {type:'block-start',index:0,blockType:'text'}
    yield {type:'text-delta',index:0,text}
    yield {type:'block-end',index:0,block:{type:'text',text}}
    yield {type:'finish',reason:{kind:'stop'}}
  }
}

// No application bundle, command, hook or user-data reader in either arm.
const root = await boot('h1',resolve('cordis.yml'),[],async ctx => {
  await mountAgentLoopTestDependencies(ctx)
  ctx.systemPrompt.section({name:'fixture-base',order:1,text:'原有宿主指令。'})
  ctx.systemPrompt.context({name:'fixture',order:1,text:'合成上下文：方格。',required:true})
  ctx.tools.register(defineTool({
    name:'echo_fixture',description:'本地合成回声，无外部动作。',
    parameters:{value:{type:'string',required:true}},
    output:{schema:{type:'string'},render:(_,value)=>[{type:'text',text:value}]},
    async execute({value}) {
      current.executions++
      return value
    }
  }))
  ctx.llm.registerAdapter(['offline'],new Fixed())
})
try {
  const harness = await mountAgentLoopTestHarness(root)
  for (const {id,turns} of plan.sessions) {
    const agent = await harness.create(id,{provider:'offline',model:'fixture'})
    for (const [i,turn] of turns.entries()) {
      const key = arm === 'selected' ? turn.selected : null
      if (key !== null) assert.ok(Object.hasOwn(plan.materials,key))
      const text = arm === 'plain' ? turn.request :
        withReference(turn.request,key === null ? null : plan.materials[key])
      fixed = key !== null && turn.quotedAnswer ? turn.quotedAnswer : turn.answer
      current = {session:id,turn:i+1,selected:key,calls:[],executions:0}
      agent.followup(createUserMessage({source:{kind:'user'},content:[{type:'text',text}]}))
      await agent.whenIdle()
      const events = await agent.session.readEvents()
      current.reason = events.filter(e=>e.type==='turn/end').at(-1)?.data.reason.kind
      const last = agent.session.deriveMessages().at(-1)
      assert.equal(last.role,'assistant')
      assert.deepEqual(last.content,[{type:'text',text:fixed}])
      current.output = last.content[0].text
      rows.push(current)
    }
  }
  writeFileSync(process.argv[3], JSON.stringify({arm,node:process.version,rows},null,2),{flag:'wx'})
} finally {
  await root.fiber.dispose()
}
