// Actual HTTP handler with only the tool schema constructor substituted.
import test from 'node:test'
import assert from 'node:assert/strict'
import { readFile } from 'node:fs/promises'
import { createServer } from 'node:http'
import { once } from 'node:events'
import {deliverDrawingJob} from './state.mjs'
let source=await readFile(new URL('./index.mjs',import.meta.url),'utf8')
source=source.replace("import {defineTool} from '@deepseek-ai/dsh-tools'",'const defineTool=x=>x')
source=source.replace(/from '([.][/][^']+)'/g,(_,path)=>'from '+JSON.stringify(new URL(path,import.meta.url).href))
source=source.replace("new URL('./pdf.worker.mjs',import.meta.url)",JSON.stringify(new URL('./pdf.worker.mjs',import.meta.url).href))
const {apply}=await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'))
test('desktop forwarded POST works and cross-site writes are rejected',async t=>{
 const routes=new Map()
 apply({on(){},effect:f=>f(),tools:{register(){},include(){}},systemPrompt:{context(){}},
 workspaceFiles:{scopeOf:async()=>null},webServer:{register:r=>routes.set(r.path,r)}})
 const route=routes.get('/dsh-drawing');assert.equal(route.auth,'required')
 const server=createServer((req,res)=>route.handler(req,res))
 t.after(async()=>{server.closeAllConnections();await new Promise(r=>server.close(r))})
 server.listen(0,'127.0.0.1');await once(server,'listening')
 const origin='http://127.0.0.1:'+server.address().port
 const post=(headers={},method='POST')=>fetch(origin+'/dsh-drawing',{method,
 headers:{'Content-Type':'application/json','x-dsh-drawing':'1',...headers},
 ...(method==='POST'?{body:JSON.stringify({sessionId:'synthetic',action:'poll'})}:{})})
 let response=await post();assert.equal(response.status,200,'desktop forwarded POST');await response.json()
 response=await post({origin,'sec-fetch-site':'same-origin'});assert.equal(response.status,200)
 for(const headers of [{origin:'https://foreign.invalid'},{origin:'null'},{'sec-fetch-site':'cross-site'},{'sec-fetch-site':'same-site'},{'x-dsh-drawing':''}]){
 response=await post(headers);assert.equal(response.status,403)}
 response=await post({},'GET');assert.equal(response.status,403)
})

test('claim once, hide internal snapshot and stop on invalid target',async t=>{
 let tool,route,start
 apply({on(name,fn){if(name==='agent/inbox/claimed')start=fn},effect:f=>f(),tools:{register:x=>{tool=x}},workspaceFiles:{scopeOf:async()=>({})},webServer:{register:x=>{route=x}}})
 const server=createServer((req,res)=>route.handler(req,res))
 const controller=new AbortController()
 t.after(()=>{controller.abort();server.closeAllConnections();server.close()})
 server.listen(0,'127.0.0.1');await once(server,'listening')
 const sessionId='synthetic'
 const send=async(action,data={})=>(await fetch('http://127.0.0.1:'+server.address().port+'/dsh-drawing',{
  method:'POST',headers:{'Content-Type':'application/json','x-dsh-drawing':'1'},body:JSON.stringify({sessionId,action,...data})
 })).json()
 const agent={session:{id:sessionId}},ctx={agent,signal:controller.signal}
 const snapshot={generation:'a',revision:2,visible:true}
 await send('view',snapshot)
 start({agent,message:{source:{kind:'user'}}})
 const pending=tool.execute({action:'undo'},ctx)
 const first=await send('poll'),{id}=first
 assert.ok(id);assert.deepEqual(await send('poll'),first)
 assert.equal((await send('claim',{id})).claimed,false)
 assert.ok((await send('ack',{id})).error)
 let claims=0,acks=0,runs=0
 assert.deepEqual(first.turn,snapshot)
 const result={success:true,snapshot:{...snapshot,revision:3}}
 await deliverDrawingJob(async(action,data)=>{
  if(action==='ack')acks++
  const response=await send(action,data)
  if(action==='claim')claims++
  return response
 },id,async()=>{
  runs++
  assert.deepEqual(await send('poll'),{})
  assert.equal((await send('claim',{id,token:'other'})).claimed,false)
  assert.ok((await send('ack',{id,token:'other',result})).error)
  return result
 })
 assert.deepEqual([claims,runs,acks],[1,1,1])
 assert.deepEqual(await pending,{success:true})
 assert.equal((await tool.execute({action:'replace',id:'',objects:[{}]},ctx)).error.code,'INVALID_TARGET_ID')
 assert.equal((await tool.execute({action:'undo'},ctx)).error.code,'TURN_STOPPED')
 assert.deepEqual(await send('poll'),{})
})

test('ack failure stops immediately without replaying the edit',async()=>{
 let runs=0,acks=0
 await assert.rejects(deliverDrawingJob(async action=>{
  if(action==='claim')return {claimed:true}
  acks++;throw Error('offline')
 },'id',()=>{runs++;return {success:true}}),/offline/)
 assert.deepEqual([runs,acks],[1,1])
})
