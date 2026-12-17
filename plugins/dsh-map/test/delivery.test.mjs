import test from 'node:test'
import assert from 'node:assert/strict'
import {readFileSync} from 'node:fs'
import {randomUUID} from 'node:crypto'
import {runInNewContext} from 'node:vm'

const source=file=>readFileSync(new URL('../'+file,import.meta.url),'utf8')
// Run the actual handler without installing the host tool registry.
const server=source('index.mjs')
 .replace("import {defineTool} from '@deepseek-ai/dsh-tools'",'const defineTool=tool=>tool')
 .replace('./files.mjs',new URL('../files.mjs',import.meta.url).href)
const {apply}=await import('data:text/javascript;base64,'+Buffer.from(server).toString('base64'))

test('poll survives a lost response and only the claimant can retry or acknowledge',async t=>{
 let tool,handler
 apply({effect:f=>f(),on:(event,f)=>{if(event==='dispose')t.after(f)},workspaceFiles:{scopeOf:()=>true},
  tools:{register:v=>{tool=v}},webServer:{register:v=>{handler=v.handler}}})
 async function post(action,data={}){
  const req={method:'POST',headers:{host:'local',origin:'http://local','sec-fetch-site':'same-origin','x-dsh-map':'1'},
   setEncoding(){},async *[Symbol.asyncIterator](){yield JSON.stringify({sessionId:'s',action,...data})}}
  return handler(req,{setHeader(){},writeHead(){return this},end:JSON.parse})
 }
 const result=tool.execute({action:'open'},{agent:{session:{id:'s'}}})
 const first=await post('poll'),{id}=first
 assert.ok(id)
 assert.deepEqual(await post('poll'),first)
 assert.ok((await post('ack',{id})).error)
 assert.equal((await post('claim',{id})).claimed,false)
 const owner={id,token:'a'},other={id,token:'b'}
 assert.equal((await post('claim',owner)).claimed,true)
 assert.deepEqual(await post('poll'),{})
 assert.equal((await post('claim',other)).claimed,false)
 assert.equal((await post('claim',owner)).claimed,true)
 assert.ok((await post('ack',other)).error)
 assert.deepEqual(await post('ack',{...owner,result:{success:true}}),{ok:true})
 assert.deepEqual(await result,{success:true})
 assert.equal((await post('claim',owner)).claimed,false)
})

for(const [failures,fault] of [[1,''],[3,''],[1,'view'],[1,'open']])test('claim retry opens once, failed acks: '+failures+', fault: '+(fault||'none'),async()=>{
 const claims=[],acks=[]
 let entry,plugin,opens=0
 async function fetch(url,{body}){
  const data=JSON.parse(body),reply=value=>({ok:true,json:()=>value})
  if(data.action==='poll')return reply({id:'job',args:{action:'open'}})
  if(data.action==='view'&&fault==='view')throw Error('view')
  if(data.action==='claim'){
   if(claims.push(data)===1)throw Error('response lost')
   return reply({claimed:true})
  }
  if(data.action==='ack'&&acks.push(data)<=failures)throw Error('offline')
  return reply({ok:true})
 }
 runInNewContext(source('client.js'),{window:{__ModuleLoader__:{load:({factory})=>{plugin=factory(()=>({useEffect:f=>f()}))}}},
  crypto:{randomUUID},fetch,setTimeout:(fn,delay)=>{if(delay===300)queueMicrotask(fn)}})
 plugin.apply({effect:f=>f(),sidebarRightTabs:{register(){}},
  sidebarRight:{registerCloseHandler(){},openTabIn(){opens++;if(fault==='open')throw Error('open')},tabsIn:()=>[{kind:'map'}]},
  slots:{inject:(_,f)=>f(),register:({name},body)=>{if(name==='conversation.session.header.actions')entry=body}}})
 entry({sessionId:'s'})
 await new Promise(resolve=>setImmediate(resolve))
 assert.equal(opens,1)
 assert.equal(claims.length,2)
 assert.ok(claims[0].token)
 assert.deepEqual(claims[0],claims[1])
 assert.equal(acks.length,Math.min(failures+1,3))
 assert.equal(acks[0].token,claims[0].token)
 if(fault)assert.equal(acks[0].result.error,fault)
 else assert.equal(acks[0].result.visible,true)
 for(const ack of acks)assert.deepEqual(ack,acks[0])
})
