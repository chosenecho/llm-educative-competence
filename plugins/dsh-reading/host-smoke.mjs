import {apply} from '/home/lab/.dsh/profiles/web/node_modules/dsh-reading/index.mjs'
import assert from 'node:assert/strict'
let contextText,tool;const routes=new Map(),events=new Map()
const ctx={systemPrompt:{context:c=>{contextText=c.text}},on:(name,fn)=>events.set(name,fn),effect:fn=>fn(),tools:{register:t=>{tool=t}},webServer:{register:r=>routes.set(r.path,r)},workspaceFiles:{scopeOf:async()=>({workspaceRoot:'/work'})},attachments:{saveImage:async()=>({id:'test-image'})}}
apply(ctx)
const session={id:'smoke'};const agent={session};const signal=new AbortController().signal
async function post(data){let output;const req={method:'POST',headers:{'x-ka-reading':'1','sec-fetch-site':'same-origin',origin:'http://localhost',host:'localhost'},async *[Symbol.asyncIterator](){yield JSON.stringify(data)}};const res={setHeader(){},writeHead(){return this},end(s){output=JSON.parse(s)}};await routes.get('/ka-reading').handler(req,res);return output}
await post({action:'view',sessionId:'smoke',path:'reading-demo.pdf',page:2,total:3,visible:true})
events.get('agent/inbox/claimed')({agent,message:{source:{kind:'user'}}})
await post({action:'view',sessionId:'smoke',path:'reading-demo.pdf',page:3,total:3,visible:true})
const state=await tool.execute({action:'state'},{agent,signal});assert.equal(state.turnView.page,2);assert.equal(state.view.page,3);assert(contextText({session}).includes('\"page\":2'))
const resultPromise=tool.execute({action:'pages',pages:[1,2]},{agent,signal})
const job=await post({action:'poll',sessionId:'smoke'});assert.equal(job.turn.page,2)
await post({action:'ack',sessionId:'smoke',id:job.id,result:{path:'reading-demo.pdf',pages:[1,2],images:[{page:1,data:'dGVzdA=='}]}})
const value=await resultPromise;const blocks=tool.output.render({},value);assert(blocks.some(b=>b.type==='image'&&b.attachment.id==='test-image'));assert(!value.images[0].data)
const abort=new AbortController();const cancelled=tool.execute({action:'pages'},{agent,signal:abort.signal});abort.abort();assert((await cancelled).error)
console.log('PASS actual defineTool schema, turn snapshot, poll/ack, attachment projection, cancellation')
