window.__ModuleLoader__.load({id:'dsh-map',factory(require){
const {createElement:h,useEffect,useRef,useState,useSyncExternalStore}=require('react')
const models=new Map(),kind='map',key='dsh-map'
let sdk,loading=false
function connect(key,code){
 if(loading||sdk)return
 loading=true
 window._AMapSecurityConfig={securityJsCode:code}
 const script=document.createElement('script')
 script.src='https://webapi.amap.com/maps?v=2.0&plugin=AMap.PlaceSearch&key='+encodeURIComponent(key)
 function finish(){
  clearTimeout(timer);script.remove();sdk=window.AMap?.PlaceSearch?window.AMap:null
  for(const m of models.values())m.set({message:sdk?'':'加载失败，请检查配置并刷新重试'})
 }
 const timer=setTimeout(finish,15000)
 script.onload=script.onerror=finish;document.head.append(script)
}
function lookup(query,city){return new Promise((resolve,reject)=>{
 const t=setTimeout(()=>reject(Error('高德搜索超时')),12000)
 new sdk.PlaceSearch({city:city||'全国',citylimit:!!city,pageSize:8}).search(query,(status,data)=>{
  clearTimeout(t)
  if(status==='no_data')return resolve([])
  if(status!=='complete')return reject(Error('搜索失败，请检查高德权限和额度'))
  resolve((data?.poiList?.pois||[]).filter(p=>p.location).map(p=>({name:p.name,address:String(p.address||''),lng:p.location.lng,lat:p.location.lat,note:''})))
 })
})}
const coord=p=>p&&[p.lng,p.lat].join(',')
function model(sessionId){
 if(models.has(sessionId))return models.get(sessionId)
 const listeners=new Set()
 const m={s:{version:0,places:[],results:[],generation:crypto.randomUUID()},sub(fn){listeners.add(fn);return()=>listeners.delete(fn)},
 set(change){m.s={...m.s,...change};listeners.forEach(f=>f())},
 edit(change){m.set({...change,version:m.s.version+1,message:''})},
 async call(action,data={}){
  const r=await fetch('/dsh-map',{method:'POST',headers:{'Content-Type':'application/json','X-DSH-Map':'1'},body:JSON.stringify({sessionId,action,...data})})
  if(!r.ok)throw Error('地图服务不可用')
  const v=await r.json();if(v.error)throw Error(v.error);return v
 },
 view(visible){return m.call('view',{generation:m.s.generation,visible})},
 choose(p){m.edit({selected:m.s.places.find(x=>coord(x)===coord(p))||p})},
 async run(a,active=()=>true){
  const s=m.s,{action,path}=a
  const check=()=>{if(!active()||s.version!==m.s.version)throw Error('地图已变化，请重新查看')}
  try{
   check()
   if(a.version!=null&&a.version!==s.version)throw Error('版本已变化')
   if(action==='search'){
    if(!sdk)throw Error('请先在地图侧栏连接高德')
    if(!a.query?.trim())throw Error('请输入地点')
    m.edit({message:'正在搜索…'});const v=m.s.version
    const results=await lookup(a.query,a.city)
    if(!active()||m.s.version!==v)return {error:'搜索已取消'}
    m.edit({results,message:results.length?'':'未找到地点',selected:s.places.find(p=>coord(p)===coord(results[0]))||results[0]})
   }else if(action==='select'){
    if(!s.results[a.index])throw Error('结果编号无效');m.choose(s.results[a.index])
   }else if(['pin','remove'].includes(action)){
    if(!s.selected)throw Error('请先选中地点')
    const places=s.places.filter(p=>coord(p)!==coord(s.selected))
    const selected={...s.selected,note:a.note??s.selected.note}
    if(action==='pin')places.push(selected)
    if(places.length>100||selected.note.length>1000)throw Error('最多收藏 100 处，每处笔记限 1000 字')
    m.edit({places,selected:action==='pin'?selected:null,dirty:true})
   }else if(action==='save'){
    const file=path||s.path||'地点.map.json'
    const saved=await m.call('save',{path:file,version:file===s.path?s.fileVersion:null,document:{crs:'GCJ-02',places:s.places}})
    check();m.edit({path:file,fileVersion:saved.version,dirty:false,message:'已保存 '+file})
   }else if(action==='open'&&path){
    if(s.dirty)throw Error('请先保存当前地图')
    const doc=await m.call('load',{path});check()
    m.edit({path,fileVersion:doc.version,places:doc.document.places,selected:doc.document.places[0],results:[],generation:crypto.randomUUID(),message:'已打开 '+path})
   }
   const {version,selected,results,places,dirty}=m.s
   return {success:true,version,selected,results,places,dirty,path:m.s.path,configured:!!sdk}
  }catch(e){m.set({message:e.message});return {error:e.message}}
 }}
 models.set(sessionId,m);return m
}
return {inject:['slots','sidebarRightTabs','sidebarRight'],apply(ctx){
 const bar=ctx.sidebarRight
 const slot=(name,attrs,body)=>ctx.effect(()=>ctx.slots.inject(name,()=>ctx.slots.register({name,...attrs},body)))
 const icon=({size=22,className})=>h('svg',{width:size,height:size,className,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor',strokeWidth:1.6},h('path',{d:'M12 22S4 14 4 9a8 8 0 1116 0c0 5-8 13-8 13Z'}),h('circle',{cx:12,cy:9,r:3}))
 ctx.effect(()=>ctx.sidebarRightTabs.register({id:key,kind,title:()=> '地图',keepMounted:true,guide:[{id:kind,order:43,title:()=> '地图',description:()=> '搜索地点，收藏和记录',icon}]}))
 ctx.effect(()=>bar.registerCloseHandler(kind,sid=>{const m=model(sid);m.edit({generation:crypto.randomUUID()});m.view(false).catch(()=>{})}))
 function Entry({sessionId:sid}){
  useEffect(()=>{
   if(!sid)return
   const m=model(sid);let stop=false,t
   async function retry(action,data){
    for(let attempt=1;;attempt++){
     try{return await m.call(action,data)}catch(e){
      if(attempt===3)throw e
      await new Promise(resolve=>setTimeout(resolve,300))
     }
    }
   }
   async function poll(){
    const before=m.s.generation
    try{
     const j=await m.call('poll');if(!j.id||stop)return
     const claim={id:j.id,token:crypto.randomUUID()}
     if(!(await retry('claim',claim)).claimed)return
     const active=()=>!stop&&before===m.s.generation&&(!j.turn?.generation||j.turn.generation===before)
     const a=j.args
     let result
     try{
      if(active()&&['open','search'].includes(a.action))await bar.openTabIn(sid,kind)
      result=await m.run(a,active)
      if(result.success&&a.action==='close')for(const tab of bar.tabsIn(sid).filter(x=>x.kind===kind))await bar.closeIn(sid,tab.id)
      result.visible=bar.tabsIn(sid).some(x=>x.kind===kind)
      await m.view(result.visible)
     }catch(e){result={...result,success:false,error:result?.error||e?.message||'地图操作失败'}}
     await retry('ack',{...claim,result})
    }catch{}finally{if(!stop)t=setTimeout(poll,900)}
   }
   poll();return()=>{stop=true;clearTimeout(t)}
  },[sid]);return null
 }
 function Body({sessionId}){
  const m=model(sessionId),s=useSyncExternalStore(m.sub,()=>m.s),el=useRef(),map=useRef(),k=useRef(),code=useRef()
  const [query,Q]=useState(''),[city,C]=useState(''),[file,F]=useState(''),[note,N]=useState('')
  const p=s.selected,saved=p&&s.places.some(x=>coord(x)===coord(p))
  useEffect(()=>N(p?.note||''),[p]);useEffect(()=>F(s.path||''),[s.path])
  useEffect(()=>{
   if(!sdk)return
   const instance=map.current=new sdk.Map(el.current,{zoom:12,center:[120.15,30.25],resizeEnable:true})
   instance.on('click',e=>m.choose({name:'自定义标记',address:'',lng:e.lnglat.lng,lat:e.lnglat.lat,note:''}))
   return()=>{instance.destroy();map.current=null}
  },[sdk,sessionId])
  useEffect(()=>{
   const instance=map.current;if(!instance)return
   instance.clearMap()
   const pins=new Map([...s.results,...s.places,...(p?[p]:[])].map(x=>[coord(x),x]))
   for(const x of pins.values()){
    const marker=new sdk.Marker({position:[x.lng,x.lat],map:instance,zIndex:x===p?200:100})
    marker.on('click',()=>m.choose(x))
   }
   if(p)instance.setZoomAndCenter(16,[p.lng,p.lat])
  },[sdk,s.results,s.places,p])
  const btn=(label,onClick,primary=false)=>h('button',{onClick,className:primary?'primary':''},label)
  const row=(...children)=>h('div',{className:'row'},...children)
  const field=(placeholder,value,set)=>h('input',{placeholder,value,onChange:e=>set(e.target.value)})
  const search=()=>m.run({action:'search',query,city})
  const list=(title,items)=>items.length?h('section',null,h('strong',null,title+' · '+items.length),items.map((x,i)=>h('button',{key:i,onClick:()=>m.choose(x),'aria-pressed':coord(p)===coord(x)},x.name,'  ',h('small',null,x.note||x.address)))):null
  return h('div',{className:'dm-panel'},h('style',null,
  '.dm-panel{height:100%;display:flex;flex-direction:column;gap:10px;padding:12px;overflow:auto;font-size:14px}.dm-panel .row{display:flex;gap:6px;align-items:center}.dm-panel input,.dm-panel button{border:1px solid #8794ab55;border-radius:9px;padding:7px 10px;background:transparent;color:inherit;min-width:0}.dm-panel input{flex:1;width:100%}.dm-panel button{cursor:pointer;flex-shrink:0}.dm-panel button:hover,.dm-panel [aria-pressed=true]{background:#488bea20}.dm-panel button.primary{background:#1767c8;color:white}.dm-panel section button{display:block;width:100%;text-align:left;margin-top:5px}.dm-panel small{opacity:.74}.dm-panel section{max-height:155px;overflow:auto;flex-shrink:0}.dm-panel .setup{padding:18px;border-radius:14px;background:#498efe0d;display:grid;gap:12px}'),
  !sdk?h('div',{className:'setup'},h('strong',null,'连接高德地图'),h('small',null,'仅供本地试用。当前页面的所有会话共用凭据，刷新后需重填。连接后会加载高德脚本并向高德发送搜索词。'),
  ...[k,code].map((ref,i)=>h('input',{key:i,ref,type:'password',autoComplete:'off',placeholder:i?'安全密钥 securityJsCode':'Web 端（JS API）Key'})),
  btn('连接高德',()=>{const a=k.current.value.trim(),b=code.current.value.trim();if(!a||!b)return m.set({message:'请填写两项凭据'});k.current.value=code.current.value='';m.set({message:'正在连接…'});connect(a,b)},true)):
  h('div',{className:'row',onKeyDown:e=>{if(e.key==='Enter'&&!e.nativeEvent.isComposing)search()}},field('城市（可选）',city,C),field('搜索地点',query,Q),btn('搜索',search,true)),
  h('div',{ref:el,style:{display:sdk?'block':'none',minHeight:260,flex:1,borderRadius:12}}),
  s.message&&h('div',{role:'status'},s.message),
  p&&h('div',null,h('strong',null,p.name),h('small',null,'  '+p.address+' · '+p.lng.toFixed(5)+', '+p.lat.toFixed(5)),row(field('地点笔记',note,N),btn(saved?'更新笔记':'收藏',()=>m.run({action:'pin',note}),true),saved&&btn('移除',()=>m.run({action:'remove'})))),
  list('搜索结果',s.results),list('我的收藏',s.places),
  row(field('地点.map.json',file,F),btn('打开',()=>m.run({action:'open',path:file||'地点.map.json'})),btn(s.dirty?'保存 *':'保存',()=>m.run({action:'save',path:file}))))
 }
 slot('conversation.session.header.actions',{id:key},Entry);slot('conversation.hero.options',{id:key},Entry)
 slot('sidebar.right.pane.tab',{key},Body);slot('sidebar.right.pane.tab.title',{key},()=>h('span',null,'地图'))
}}
}})
