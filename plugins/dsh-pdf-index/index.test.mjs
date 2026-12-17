import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readFile} from 'node:fs/promises'
let src=await readFile(new URL('./index.mjs',import.meta.url),'utf8')
src=src.replace("import {defineTool} from '@deepseek-ai/dsh-tools'",'const defineTool=x=>x')
const plugin=await import('data:text/javascript;base64,'+Buffer.from(src).toString('base64'))
const scope={workspaceRoot:'/work'}
const ctx={workspaceFiles:{scopeOf:async()=>scope},fs:{resolve:async(p)=>p.startsWith('/')?p:'/work/'+p,contains:(r,p)=>p.startsWith(r+'/'),stat:async()=>({type:'file',size:1024,version:'v1'})}}
test('only four index actions, no reader dependency, image output in page order',()=>{
 let tool
 plugin.apply({...ctx,effect:f=>f(),tools:{register:t=>tool=t},webServer:{register:()=>{}}})
 assert.equal(tool.name,'pdf_index')
 assert.deepEqual(tool.parameters.action.enum,['ingest','status','query','pages'])
 assert.deepEqual(plugin.inject,['tools','workspaceFiles','fs','attachments','webServer'])
 const output=tool.output.render(null,{pages:[{page:1,attachment:'a'},{page:2,attachment:'b'}]})
 assert.deepEqual(output.slice(1).map(x=>x.type),['text','image','text','image'])
})
test('workspace path, traversal, format and size boundaries',async()=>{
 assert.equal((await plugin.pdfTarget(ctx,'s','book.pdf')).file,'/work/book.pdf')
 for(const path of ['../book.pdf','/other/book.pdf','book.txt','a/../book.pdf','a\\..\\book.pdf'])await assert.rejects(plugin.pdfTarget(ctx,'s',path))
 await assert.rejects(plugin.pdfTarget({...ctx,fs:{...ctx.fs,stat:async()=>({type:'file',size:65*1024*1024})}},'s','book.pdf'))
 await assert.rejects(plugin.pdfTarget({...ctx,workspaceFiles:{scopeOf:async()=>null}},'s','book.pdf'))
})
