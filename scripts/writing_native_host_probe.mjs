// Synthetic-file integration probe against an explicit local Harness install.
import {mkdtemp,readFile,rm} from 'node:fs/promises'
import {tmpdir} from 'node:os'
import {join,resolve,sep} from 'node:path'
import {pathToFileURL} from 'node:url'
import vm from 'node:vm'
import assert from 'node:assert/strict'
import {nativeBridge} from '../plugins/dsh-writing/native.mjs'
if(!process.argv[2])throw Error('Supply local node_modules/@deepseek-ai path')
const root=resolve(process.argv[2])
const load=p=>import(pathToFileURL(join(root,p,'lib/index.js')).href)
const {Context}=await load('cordis')
const {default:LocalFileSystem}=await load('dsh-fs-local')
const toolsModule=await load('dsh-tool-fs')
const dir=await mkdtemp(join(tmpdir(),'writing-native-probe-'))
const context=new Context()
try {
 const fs=new LocalFileSystem(context,{cwd:dir,diffBasisMaxBytes:2097152})
 const tools=new Map(),hooks=new Map()
 const ctx={fs,tools:{register:t=>tools.set(t.name,t)},inject(){},get(){},
  workingDirectory:{ensure:async()=>dir},on:(name,fn)=>hooks.set(name,fn),emit:(name,...args)=>hooks.get(name)?.(...args),
  waterfall:async(name,...args)=>hooks.has(name)?hooks.get(name)(...args):args.at(-1)()}
 toolsModule.apply(ctx,{read:true,readImage:false,write:true,edit:true,applyPatch:true,readLimit:2000,readMaxLineLength:2000,readMaxBytes:51200,readStreamMinSize:10485760})
 const signal=new AbortController().signal,agent={session:{id:'synthetic'}}
 const exec=(name,args)=>({name,arguments:args,signal,agent,token:Symbol()})
 async function dispatch(e){return {isError:false,value:await tools.get(e.name).execute(e.arguments,e)}}
 const file=join(dir,'稿.md')
 await dispatch(exec('write',{file_path:file,content:'前文\n旧定义\n后文\n'}))
 const storage=new Map()
 const sandbox={crypto,AbortSignal,setTimeout,clearTimeout,
  window:{__ModuleLoader__:{load:p=>p.factory(()=>({}))}},
  localStorage:{get length(){return storage.size},key:i=>[...storage.keys()][i],getItem:k=>storage.get(k)??null,setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)},
  fetch:async(url,{body})=>{
   const {action,path,text,version}=JSON.parse(body)
   if(action==='presence')return {ok:true,json:async()=>({})}
   if(action==='nativeBegin')return {ok:true,json:async()=>({success:true,version:(await fs.stat(await fs.resolve(path,{cwd:dir}))).version})}
   if(action==='nativeEnd')return {ok:true,json:async()=>({success:true})}
   const target=await fs.resolve(path,{cwd:dir})
   if(action==='save')await fs.writeText(target,text,{kind:'replaceIfVersion',version})
   const info=await fs.stat(target),bytes=await fs.readBytes(target,undefined,1048576)
   return {ok:true,json:async()=>({text:new TextDecoder().decode(bytes),version:info.version,workspaceId:dir})}
  }}
 const source=await readFile(new URL('../plugins/dsh-writing/client.js',import.meta.url),'utf8')
 vm.runInNewContext(source.replace('const editors=new Map()','const editors=new Map();globalThis.model=editor("synthetic")'),sandbox)
 const m=sandbox.model
 assert.ok(await m.open('read',file))
 m.manual('手改前文\n旧定义\n后文\n')
 const bridge=nativeBridge({...ctx,workspaceFiles:{scopeOf:async()=>({workspaceRoot:dir})}},async(sid,args)=>m.run(args),new Map([['synthetic',{path:file}]]))
 const run=(name,args)=>{const e=exec(name,args);return bridge(e,()=>dispatch(e))}
 const read=await run('read',{file_path:file,offset:2,limit:1})
 assert.equal(read.value.lines[0].text,'旧定义')
 await run('edit',{file_path:file,old_string:'旧定义',new_string:'新定义'})
 assert.equal(m.snapshot().text,'手改前文\n新定义\n后文\n')
 assert.ok((await m.run({action:'undo'})).success)
 assert.equal(await readFile(file,'utf8'),'手改前文\n旧定义\n后文\n')
 assert.ok((await m.run({action:'redo'})).success)
 assert.equal(await readFile(file,'utf8'),'手改前文\n新定义\n后文\n')
 console.log('PASS actual Harness read/edit + fs-local + editor save/sync/undo/redo')
 await run('apply_patch',{input:'*** Begin Patch\n*** Update File: 稿.md\n@@\n-新定义\n+补丁定义\n*** End Patch'})
 assert.equal(m.snapshot().text,'手改前文\n补丁定义\n后文\n')
 assert.ok((await m.run({action:'undo'})).success)
 console.log('PASS actual Harness apply_patch and undo')
 m.manual('手改前文\n用户已改定义\n后文\n')
 await assert.rejects(run('edit',{file_path:file,old_string:'新定义',new_string:'AI定义'}))
 assert.equal(await readFile(file,'utf8'),'手改前文\n用户已改定义\n后文\n')
 console.log('CONFIRMED overlap compatibility gap: native literal edit refuses changed old_string')
 const intent=hooks.get('fs/edit-intent')
 let raced=false
 hooks.set('fs/edit-intent',async(target,actor,next)=>{
   const guard=await intent(target,actor,next)
   assert.ok(guard.version)
   await fs.writeText(target,'外部输入\n用户已改定义\n后文\n',{kind:'replaceIfVersion',version:guard.version})
   raced=true
   return guard
 })
 await assert.rejects(run('edit',{file_path:file,old_string:'用户已改定义',new_string:'AI定义'}))
 assert.ok(raced)
 assert.equal(await readFile(file,'utf8'),'外部输入\n用户已改定义\n后文\n')
 console.log('PASS actual stale edit rejected between intent and provider commit')
 console.log('HOST VERSION',JSON.parse(await readFile(join(root,'dsh-tool-fs/package.json'),'utf8')).version)
} finally {
 if(typeof context.dispose==='function')await context.dispose()
 assert.ok(resolve(dir).startsWith(resolve(tmpdir())+sep))
 await rm(dir,{recursive:true,force:true})
}
