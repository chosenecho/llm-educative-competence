import {createDocument, validateDocument, toSVG, fromSVG} from './model.mjs'

const token=()=>crypto.randomUUID()

// Claim once. An unknown delivery outcome must never replay the edit.
export async function deliverDrawingJob(call,id,execute){
  const owner={id,token:token()}
  if(!(await call('claim',owner)).claimed)return
  let result
  try{result=await execute()}catch(e){result={error:e.message}}
  await call('ack',{...owner,result})
}
const filename=path=>path.split(/[\\/]/).pop()
const maxRecent=12, maxThumbnail=24*1024
function defaultName(){
  const now=new Date(), pad=n=>String(n).padStart(2,'0')
  return '我的画作-'+now.getFullYear()+pad(now.getMonth()+1)+pad(now.getDate())+'-'+token().slice(0,6)+'.svg'
}

// A partial preview would misrepresent the saved drawing. Omit it for large works.
function thumbnail(doc){
  if(doc.objects.length>120 || doc.objects.reduce((n,o)=>n+(o.d?.length||0)+(o.text?.length||0),0)>maxThumbnail)return ''
  const svg=toSVG(doc)
  return new TextEncoder().encode(svg).length<=maxThumbnail?svg:''
}
function recentWorks(items){
  const recent=[]
  for(const item of Array.isArray(items)?items:[]){
    const path=typeof item==='string'?item:item?.path
    if(typeof path!=='string'||!path||path.length>4096||recent.some(r=>r.path===path))continue
    let svg=''
    if(typeof item.thumbnail==='string' && item.thumbnail.length<=maxThumbnail && item.thumbnail){
      try{svg=thumbnail(fromSVG(item.thumbnail))}catch{} // Ignore corrupt previews independently of drafts.
    }
    recent.push({path,name:filename(path),thumbnail:svg})
    if(recent.length===maxRecent)break
  }
  return recent
}

// Flat SVG preserves id. Reserve a UUID pair for generated components so groups travel with the file.
const groupedId=/^dshg-([a-f0-9]{32})-[a-f0-9]{32}$/
const compactId=()=>token().replaceAll('-','')
function restoreGroups(document){
  validateDocument(document)
  return {...document,objects:document.objects.map(o=>{
    const match=groupedId.exec(o.id)
    return match?{...o,groupId:match[1]}:o
  })}
}
function makeObject({groupId:ignored,...props},groupId){
  const base={stroke:'#222222',fill:'none',strokeWidth:4,...props}
  return groupId?{...base,groupId,id:'dshg-'+groupId+'-'+compactId()}:{...base,id:token()}
}
function checkFields(values,type,creating){
  const fields={circle:['x','y','r'],rect:['x','y','width','height','rx'],line:['x','y','x2','y2'],path:['d'],text:['x','y','text','fontSize']}
  if(!Object.hasOwn(fields,type))throw Error('图形类型无效')
  const allowed=[...fields[type],'stroke','fill','strokeWidth','tx','ty']
  if(creating)allowed.push('type')
  for(const key of Object.keys(values))if(!allowed.includes(key))throw Error('不支持属性 '+key)
}
function patch(o,{id,groupId,...changes}){return {...o,...changes}}

export function createDrawingModel(sid){
  let doc=createDocument(), history=[doc], cursor=0, io=Promise.resolve(), timer, generation=token(), restored=false
  let s={path:'',displayName:defaultName(),fileVersion:'',revision:0,visible:false,dirty:false,tool:'pen',size:6,
    status:'',zoom:1,color:'#2463eb',selected:[],recent:[],canUndo:false,canRedo:false,aiStatus:'',aiNotice:'',changedIds:[]}
  const listeners=new Set()
  function set(values){s={...s,...values,canUndo:cursor>0,canRedo:cursor+1<history.length};listeners.forEach(f=>f())}
  function sub(f){listeners.add(f);return ()=>listeners.delete(f)}
  let storageKey
  try{
    const key='dsh-drawing-tab-owner', owner=sessionStorage.getItem(key)||token()
    sessionStorage.setItem(key,owner)
    storageKey='dsh-drawing:'+ [location.pathname,sid,owner].map(encodeURIComponent).join(':')
    const saved=JSON.parse(localStorage.getItem(storageKey)||'null')
    if(saved){
      const path=saved.path||'', displayName=filename(path)||saved.displayName||s.displayName
      doc=restoreGroups(saved.document)
      history=[doc]
      restored=!!saved.dirty
      set({path,input:path,displayName,fileVersion:saved.fileVersion??'',dirty:restored,
        revision:Math.max(doc.version||0,saved.revision||0),recent:recentWorks(saved.recent),
        status:restored?'已恢复本地草稿，请核对后手动保存':'已恢复上次画布'})
    }
  }catch{set({storageError:'本地草稿读取失败，当前画布仍可使用'})}
  function stash(){
    if(!storageKey)return
    try{
      const {path,displayName,fileVersion,dirty,recent,revision}=s
      localStorage.setItem(storageKey,JSON.stringify({document:doc,path,displayName,fileVersion,dirty,recent,revision,generation}))
      if(s.storageError)set({storageError:''})
    }catch{set({storageError:'本地草稿保存失败，修改仍保留在当前页面，请保存到工作区'})}
  }
  function remember(path,snapshot){
    const item={path,name:filename(path),thumbnail:thumbnail(snapshot)}
    set({recent:[item,...s.recent.filter(r=>r.path!==path)].slice(0,maxRecent)})
    stash()
  }
  function autosave(){
    clearTimeout(timer)
    if(restored||!s.dirty)return
    timer=setTimeout(()=>{if(s.dirty)void save(undefined,false).catch(()=>{})},700)
  }
  async function call(action,data={}){
    const r=await fetch('/dsh-drawing',{method:'POST',headers:{'Content-Type':'application/json','X-DSH-Drawing':'1'},body:JSON.stringify({sessionId:sid,action,...data})})
    if(!r.ok)throw Error('绘画连接失败')
    const v=await r.json()
    if(v.error)throw Error(v.error)
    return v
  }
  function change(next,selected=[]){
    doc={...next,version:s.revision+1}
    set({dirty:true,revision:doc.version,status:'未保存',selected,changedIds:[]})
    stash();autosave()
  }
  function commit(next,selected=[]){
    validateDocument(next)
    history=history.slice(0,cursor+1)
    history.push(next)
    if(history.length>51)history.shift()
    cursor=history.length-1
    change(next,selected)
  }
  function undo(){if(s.canUndo)change(history[--cursor])}
  function redo(){if(s.canRedo)change(history[++cursor])}
  function selectionIds(id,individual=false){
    const target=doc.objects.find(o=>o.id===id)
    if(!target)return []
    if(individual||!target.groupId)return [id]
    return doc.objects.filter(o=>o.groupId===target.groupId).map(o=>o.id)
  }
  function select(ids){
    const known=new Set(doc.objects.map(o=>o.id))
    set({selected:[...new Set(ids)].filter(id=>known.has(id))})
  }
  function transformSelection(changes,revision=s.revision){
    if(revision!==s.revision)throw Error('画布已变化，请重新选择')
    const ids=new Set(s.selected)
    if(!ids.size)return false
    const objects=doc.objects.map(o=>{
      if(!ids.has(o.id))return o
      const delta=typeof changes==='function'?changes({...o}):changes
      const {dx,dy,...props}=delta
      if(dx!==undefined)props.tx=(o.tx??0)+dx
      if(dy!==undefined)props.ty=(o.ty??0)+dy
      return patch(o,props)
    })
    commit({...doc,objects},s.selected)
    return true
  }
  function serial(work){const next=io.then(work,work);io=next.catch(()=>{});return next}
  async function save(path,manual=true,expectedRevision,active=()=>true){
    path=path?.trim()||s.path||s.displayName
    clearTimeout(timer)
    const requestGeneration=generation, requestPath=s.path
    return serial(async()=>{
      if(!active()||generation!==requestGeneration||requestPath!==s.path)throw Error('作品或视图已切换，保存已取消')
      if(expectedRevision!==undefined&&s.revision!==expectedRevision)throw Error('画布已变化，保存已取消')
      const snapshot=doc, version=path===s.path?s.fileVersion:''
      set({busy:true,status:'正在保存…'})
      try{
        const out=await call('save',{path,document:snapshot,version})
        set({path,input:path,displayName:filename(path),fileVersion:out.version,dirty:snapshot!==doc,
          status:snapshot===doc?'已保存到工作区':'有新修改未保存'})
        if(manual)restored=false
        remember(path,snapshot)
        await view().catch(()=>{})
        autosave()
        return out
      }catch(e){set({status:(manual?'保存失败：':'自动保存失败：')+e.message});stash();throw e}
      finally{set({busy:false})}
    })
  }
  async function rename(name){
    try{
      const stem=name?.trim().replace(/\.svg$/i,'').trim()
      if(!stem||/[\\/:*?"<>|\x00-\x1f]|[. ]$/.test(stem))throw Error('请输入有效的作品名称，不要包含路径')
      const path=s.path.slice(0,s.path.length-filename(s.path).length)+stem+'.svg'
      if(path===s.path)return false
      const old=s.path
      const out=await save(path)
      if(old&&!s.dirty)set({status:'已另存为 '+s.displayName+'，原文件已保留'})
      return out
    }catch(e){set({status:'改名失败：'+e.message});throw e}
  }
  function reset(next,path='',fileVersion=''){
    clearTimeout(timer)
    doc={...next,version:s.revision+1}
    history=[doc];cursor=0;generation=token();restored=false
    set({path,input:path,displayName:filename(path)||defaultName(),fileVersion,revision:doc.version,dirty:false,
      selected:[],preview:null,erasePreview:null,changedIds:[],aiStatus:'',aiNotice:'',status:path?'已打开工作区作品':'已新建画布'})
    if(path)remember(path,doc)
    else stash()
  }
  async function newDocument(){
    if(s.busy){set({status:'请等待文件操作完成后再新建'});return false}
    const before=doc
    if(s.dirty&&!await (api.confirmDiscard||globalThis.confirm)('当前修改尚未保存，确定放弃修改并新建画布吗？'))return false
    if(doc!==before){set({status:'作品已变化，请重新操作'});return false}
    reset(createDocument())
    void view().catch(()=>{})
    return true
  }
  async function open(path,active=()=>true){
    path=path?.trim()
    if(!path)throw Error('请输入工作区中的 SVG 文件路径')
    const requestGeneration=generation,before=doc,requestPath=s.path
    return serial(async()=>{
      const current=()=>active()&&doc===before&&generation===requestGeneration&&requestPath===s.path
      if(!current())throw Error('作品已切换，请重新打开')
      if(s.dirty&&!await (api.confirmDiscard||globalThis.confirm)('当前修改尚未保存，仍要打开其他作品吗？'))return false
      if(!current())throw Error('作品已变化，请重新打开')
      clearTimeout(timer)
      set({busy:true,status:'正在打开…',preview:null})
      try{
        const v=await call('load',{path})
        if(!current())throw Error('操作期间会话、画布或视图已更改，请重新打开')
        reset(restoreGroups(v.document),path,v.version)
        const opened=generation
        await view().catch(()=>{})
        return active()&&generation===opened
      }catch(e){set({status:'打开失败：'+e.message});throw e}
      finally{set({busy:false});autosave()}
    })
  }
  function visibility(visible){
    if(s.visible!==visible){generation=token();set({visible});stash();void view().catch(()=>{})}
  }
  function snapshot(){return {generation,revision:s.revision,visible:s.visible,target:s.path||s.displayName}}
  async function view(){await call('view',{path:s.path,version:s.fileVersion,...snapshot()})}
  function edit(a){
    const objects=[...doc.objects], index=objects.findIndex(o=>o.id===a.id), old=objects[index]
    if(a.action!=='draw'&&!old)throw Object.assign(Error('找不到目标图形'),{code:'TARGET_NOT_FOUND'})
    let changedIds=[a.id], object
    switch(a.action){
      case 'duplicate':
        object=makeObject(old)
        objects.push(object)
        changedIds=[object.id]
        break
      case 'draw':
      case 'replace':{
        if(!Array.isArray(a.objects)||!a.objects.length)throw Error('缺少图形')
        const group=old?(a.objects.length>1?compactId():old.groupId):undefined
        const parts=a.objects.map((o,i)=>{
          try{
            checkFields(o,o?.type,true)
            const part=makeObject(o,group)
            validateDocument({...doc,objects:[part]})
            return part
          }catch(e){throw Object.assign(Error('第 '+(i+1)+' 个图形：'+e.message),{code:'INVALID_OBJECT'})}
        })
        if(old)objects.splice(index,1,...parts)
        else objects.push(...parts)
        changedIds=parts.map(o=>o.id)
        break
      }
      case 'update':checkFields(a.changes,old.type,false);objects[index]=patch(old,a.changes);break
      case 'remove':objects.splice(index,1);break
      case 'reorder':
        if(!Number.isInteger(a.to)||a.to<0||a.to>=objects.length)throw Error('图层位置无效')
        objects.splice(index,1)
        objects.splice(a.to,0,old)
        break
      default:throw Error('未知绘画操作')
    }
    commit({...doc,objects})
    return {changedIds}
  }
  async function execute(a,ctx,active){
    if(!active()||(ctx.target!==undefined&&ctx.target!==(s.path||s.displayName))||(ctx.path!==undefined&&ctx.path!==s.path)||(ctx.visible!==undefined&&ctx.visible!==s.visible)||
       (ctx.generation!==undefined&&ctx.generation!==generation)||(ctx.revision!==undefined&&ctx.revision!==s.revision))
      throw Object.assign(Error('画布或视图已变化，本次操作已停止'),{code:'CANVAS_CHANGED'})
    if(a.action==='open'){
      if(!await open(a.path,active))throw Error('打开已取消')
      visibility(true)
      return {path:s.path}
    }
    if(a.action==='state'||a.action==='read'){
      if(a.action==='state')visibility(true)
      return {path:s.path,displayName:s.displayName,visible:s.visible,dirty:s.dirty,selected:s.selected,document:doc}
    }
    if(a.action==='save'||a.action==='close'){
      const before=generation,revision=s.revision
      if(a.action==='save'||s.dirty)await save(a.action==='save'?a.path:s.path,true,revision,active)
      if(!active()||before!==generation||s.revision!==revision||s.dirty)throw Error('画布已变化或尚未保存，请重新确认')
      if(a.action==='save')return {path:s.path}
      visibility(false)
      const closed=generation
      await view()
      if(!active()||closed!==generation||s.revision!==revision)throw Error('画布已变化，请重新确认')
      return {visible:false}
    }
    if(a.action==='undo'||a.action==='redo'){
      if(a.action==='undo'?!s.canUndo:!s.canRedo)throw Error('没有可撤销或重做的操作')
      const previous=doc.objects
      if(a.action==='undo')undo();else redo()
      const changedIds=doc.objects.filter((o,i)=>o!==previous[i]).map(o=>o.id)
      return {document:doc,changedIds}
    }
    const result=edit(a)
    if(a.action==='draw')visibility(true)
    return result
  }
  async function run(job,active=()=>true){
    if(s.aiStatus==='busy')return {error:'画布正在处理另一项操作'}
    set({aiStatus:'busy',aiNotice:'AI 正在处理画布操作',changedIds:[]})
    try{
      if(!['state','read'].includes(job.args.action)&&(!job.turn?.generation||!Number.isSafeInteger(job.turn.revision)))throw Error('缺少画布状态')
      const data=await execute(job.args,job.turn??{},active)
      const changedIds=data.changedIds??[]
      set({aiStatus:'done',aiNotice:changedIds.length?'AI 已处理 '+changedIds.length+' 个对象':'AI 操作已完成',changedIds})
      return {success:true,snapshot:snapshot(),...data}
    }catch(e){
      set({aiStatus:'error',aiNotice:e.message,changedIds:[]})
      return {error:e.message,code:e.code}
    }
  }
  const api={get doc(){return doc},get s(){return s},set,sub,call,commit,undo,redo,save,rename,newDocument,open,view,snapshot,run,visibility,
    selectionIds,select,transformSelection}
  return api
}
