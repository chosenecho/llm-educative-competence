import test from 'node:test'
import assert from 'node:assert/strict'
import {createDrawingModel} from './state.mjs'
import {toSVG,fromSVG} from './model.mjs'

function storage(){
  const data=new Map()
  return {data,getItem:k=>data.get(k)??null,setItem:(k,v)=>data.set(k,v)}
}
const circle={type:'circle',x:10,y:11,r:8}
const add=m=>m.run({turn:m.snapshot(),args:{action:'draw',objects:[circle]}})
function setup(){
  const files=new Map()
  let version=0
  for(const key of ['sessionStorage','localStorage'])Object.defineProperty(globalThis,key,{value:storage(),configurable:true})
  globalThis.location={pathname:'/test'}
  globalThis.confirm=()=>true
  globalThis.fetch=async(_,options)=>{
    const req=JSON.parse(options.body),file=files.get(req.path)
    const reply=data=>({ok:true,json:async()=>data})
    if(req.action==='view')return reply({})
    if(req.action==='load')return reply({document:fromSVG(file.svg),version:file.version})
    assert.equal(req.action,'save')
    if((file?.version??'')!==req.version)return reply({error:'版本冲突'})
    files.set(req.path,{svg:toSVG(req.document),version:String(++version)})
    return reply({version:String(version)})
  }
  return {m:createDrawingModel('a'),files}
}

test('默认名稳定，改名在原目录新建，拒绝覆盖及越目录',async()=>{
  const {m,files}=setup(),name=m.s.displayName
  assert.match(name,/^我的画作-[0-9]{8}-[a-f0-9]{6}\.svg$/)
  await add(m);await m.save()
  assert.equal(m.s.path,name)
  await m.save('目录/原稿.svg')
  const old=files.get(m.s.path)
  await add(m);await m.rename('副本')
  assert.equal(m.s.path,'目录/副本.svg')
  assert.equal(files.get('目录/原稿.svg'),old)
  await assert.rejects(m.rename('原稿.svg'),/冲突/)
  assert.match(m.s.status,/改名失败/)
  await assert.rejects(m.rename('../越界'))
  assert.equal(m.s.displayName,'副本.svg')
  files.get(m.s.path).version='external'
  await add(m);await assert.rejects(m.save(),/冲突/)
  assert.ok(m.s.dirty)
})

test('新建可取消，确认后旧版本和历史失效，草稿隔离',async()=>{
  const {m}=setup()
  await add(m)
  const before=m.doc,turn=m.snapshot()
  assert.equal(createDrawingModel('a').doc.objects.length,1)
  assert.equal(createDrawingModel('b').doc.objects.length,0)
  globalThis.confirm=()=>false
  assert.equal(await m.newDocument(),false)
  assert.equal(m.doc,before)
  globalThis.confirm=()=>true
  assert.ok(await m.newDocument())
  assert.ok(!m.s.dirty&&!m.s.canUndo&&!m.s.canRedo)
  assert.ok((await m.run({turn,args:{action:'draw',objects:[circle]}})).error)
  assert.equal(m.doc.objects.length,0)
})

test('分组替换、单选与整组位移、原子校验、单次撤销、跨会话 SVG 恢复',async()=>{
  const {m}=setup(),{changedIds:[id]}=await add(m)
  const result=await m.run({turn:m.snapshot(),args:{action:'replace',id,objects:[{...circle,tx:3},{...circle,ty:-5}]}})
  const [a,b]=m.doc.objects,ids=[a.id,b.id]
  assert.ok(a.groupId&&a.groupId===b.groupId)
  assert.deepEqual(result.changedIds,ids)
  assert.deepEqual(m.s.changedIds,ids)
  assert.equal(m.s.aiStatus,'done')
  assert.deepEqual(m.selectionIds(b.id,true),[b.id])
  m.select(m.selectionIds(a.id))
  assert.deepEqual(m.s.selected,ids)
  assert.throws(()=>m.transformSelection({transform:'translate(2 3)'}))
  assert.throws(()=>m.transformSelection({dx:1},1))
  assert.equal(m.s.revision,2)
  m.transformSelection({dx:2,dy:3})
  assert.deepEqual(m.doc.objects.map(o=>[o.tx,o.ty]),[[5,3],[2,-2]])
  m.undo();assert.deepEqual(m.doc.objects,[a,b]);assert.ok(m.s.canRedo)
  m.redo();assert.ok(!m.s.canRedo)
  await m.save()
  const n=createDrawingModel('b')
  await n.open(m.s.path)
  assert.deepEqual(n.selectionIds(b.id),ids)
  assert.equal(n.doc.objects[0].groupId,a.groupId)
  assert.equal(n.doc.objects[1].ty,-2)
  assert.ok(!n.s.canUndo)
})

test('最近作品兼容旧路径，缩略图按字节和数量限制',async()=>{
  const {m}=setup()
  await m.save('a.svg')
  const [key,value]=[...localStorage.data][0]
  localStorage.setItem(key,JSON.stringify({...JSON.parse(value),recent:['目录/旧.svg',...m.s.recent]}))
  const n=createDrawingModel('a')
  assert.equal(n.s.recent[0].name,'旧.svg')
  assert.match(n.s.recent[1].thumbnail,/^<svg/)
  for(let i=0;i<13;i++)await n.save(i+'.svg')
  assert.equal(n.s.recent.length,12)
  await n.run({turn:n.snapshot(),args:{action:'draw',objects:[{type:'text',x:1,y:1,text:'字'.repeat(9999)}]}})
  await n.save()
  assert.equal(n.s.recent[0].thumbnail,'')
})

test('会话切换时拒绝迟到的打开和写入，反馈实际状态',async()=>{
  const {m}=setup()
  await m.save('a.svg')
  const n=createDrawingModel('b')
  let active=true
  const pending=n.run({turn:n.snapshot(),args:{action:'open',path:m.s.path}},()=>active)
  assert.equal(n.s.aiStatus,'busy')
  await Promise.resolve();active=false
  assert.ok((await pending).error)
  assert.equal(n.s.path,'')
  assert.equal(n.s.aiStatus,'error')
  assert.ok(n.s.aiNotice)
  assert.ok((await n.run({turn:n.snapshot(),args:{action:'draw',objects:[circle]}},()=>false)).error)
  assert.equal(n.doc.objects.length,0)
})

test('保存中继续编辑，预览仅来自已保存快照',async()=>{
  const {m}=setup()
  await add(m)
  const pending=m.save()
  await Promise.resolve()
  await add(m);await pending
  assert.ok(m.s.dirty)
  assert.equal(fromSVG(m.s.recent[0].thumbnail).objects.length,1)
  assert.equal(m.doc.objects.length,2)
  await m.save()
})

test('批量绘画整批提交、一步撤销，手动修改后拒绝旧请求',async()=>{
  const {m}=setup(),turn=m.snapshot(),before=m.doc
  const draw=objects=>m.run({turn,args:{action:'draw',objects}})
  assert.match((await draw([circle,{...circle,r:-1}])).error,/第 2 个/)
  assert.equal(m.doc,before)
  assert.equal(m.s.canUndo,false)
  const result=await draw([circle,{...circle,x:40}])
  assert.equal(result.changedIds.length,2)
  m.undo()
  assert.equal(m.doc.objects.length,0)
  assert.equal((await m.run({turn:result.snapshot,args:{action:'draw',objects:[circle]}})).code,'CANVAS_CHANGED')
  assert.equal(m.doc.objects.length,0)
})
