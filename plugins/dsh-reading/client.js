import * as pdfjs from 'pdfjs-dist';
import {createReaderModel} from './navigation.mjs';
import {findPages} from './search.mjs';
import {createReaderUI} from './ui.mjs';
pdfjs.GlobalWorkerOptions.workerSrc='/ka-reading-worker';
window.__ModuleLoader__.load({id:'dsh-reading',factory(require){
const {createElement:h,useEffect,useRef,useSyncExternalStore}=require('react'),models=new Map();
function model(sid){
 if(models.has(sid))return models.get(sid);
 const call=async(action,data={})=>{const r=await fetch('/ka-reading',{method:'POST',headers:{'Content-Type':'application/json','X-KA-Reading':'1'},body:JSON.stringify({sessionId:sid,action,...data})});if(!r.ok)throw Error('阅读连接失败');const v=await r.json();if(v.error)throw Error(v.error);return v};
 const indexedFind=async(_doc,query,{isCancelled=()=>false}={})=>{
  const request=async data=>{if(isCancelled())throw Error('阅读目标已切换，搜索已取消');const r=await fetch('/ka-pdf-index',{method:'POST',headers:{'Content-Type':'application/json','X-KA-Reading':'1'},body:JSON.stringify({sessionId:sid,...data})});if(!r.ok)throw Error('索引服务不可用');const v=await r.json();if(v.error)throw Error(v.error);if(isCancelled())throw Error('阅读目标已切换，搜索已取消');return v};
  let doc=(await request({action:'ingest',path:m.snapshot().path})).document;
  for(let i=0;doc.status==='processing'&&i<120;i++){await new Promise(r=>setTimeout(r,500));doc=(await request({action:'status',id:doc.id})).document}
  if(doc.status!=='ready')throw Error(doc.error||'索引尚未完成');if(doc.version!==m.snapshot().version)throw Error('PDF 版本已变化，请重新打开');
  const v=await request({action:'query',id:doc.id,query});const coverage=v.coverage[0];return {query,candidates:v.candidates.map(c=>({...c,matched:[],score:1})),searchedPages:coverage.textPages,total:coverage.total,complete:coverage.textPages===coverage.total,textLayer:coverage.textPages>0,method:'index',imagePages:coverage.imagePages.length};
 };
 const readerFind=async(doc,query,options)=>{try{return await indexedFind(doc,query,options)}catch(e){if(options.isCancelled())throw e;const result=await findPages(doc,query,options);return {...result,method:'fallback',fallbackReason:e.message}}};
 const load=async path=>{const v=await call('load',{path});return {doc:await pdfjs.getDocument({data:Uint8Array.from(atob(v.data),c=>c.charCodeAt(0)),isEvalSupported:false}).promise,version:v.version}};
 const readPages=async(source,pages,check)=>{const images=[],texts=[];for(const n of pages){check();const p=await source.getPage(n);check();const b=p.getViewport({scale:1}),v=p.getViewport({scale:Math.min(2,1800/Math.max(b.width,b.height))}),c=document.createElement('canvas');try{c.width=Math.ceil(v.width);c.height=Math.ceil(v.height);await p.render({canvasContext:c.getContext('2d'),viewport:v}).promise;check();images.push({page:n,data:c.toDataURL('image/jpeg',.88).split(',')[1]});texts.push({page:n,text:(await p.getTextContent()).items.map(x=>x.str+' ').join('').slice(0,18000)});check()}finally{c.width=c.height=0}}return {images,texts}};
 const storage={getItem:key=>window.localStorage.getItem(key),setItem:(key,value)=>window.localStorage.setItem(key,value)};
 const m=createReaderModel({call,load,findPages:readerFind,readPages,storage,key:'dsh-reading:'+sid});models.set(sid,m);return m;
}
return {inject:['slots','sidebarRightTabs','sidebarRight'],apply(ctx){const key='dsh-reading',kind='reading',show=sid=>ctx.sidebarRight.openTabIn(sid,kind),slot=(name,attrs,body)=>ctx.effect(()=>ctx.slots.inject(name,()=>ctx.slots.register({name,...attrs},body)));
const icon=({size=22,className})=>h('svg',{width:size,height:size,viewBox:'0 0 24 24',fill:'none',stroke:'currentColor',strokeWidth:1.7,strokeLinecap:'round',strokeLinejoin:'round',className,'aria-hidden':true},h('path',{d:'M12 6c-2-2-5-2-9-1v14c4-1 7-1 9 1m0-14c2-2 5-2 9-1v14c-4-1-7-1-9 1m0-14v14'}));
ctx.effect(()=>ctx.sidebarRightTabs.register({id:key,kind,title:()=> '阅读',keepMounted:true,guide:[{id:'reading',order:41,title:()=> '阅读',description:()=> 'PDF 翻译与导读',icon}]}));ctx.effect(()=>ctx.sidebarRight.registerCloseHandler(kind,sid=>{void models.get(sid)?.close().catch(()=>{})}));
function Entry({sessionId}){useEffect(()=>{
 const m=model(sessionId);let stopped=false,timer;const active=()=>!stopped;
 const reveal=()=>{if(!stopped)show(sessionId)};
 async function poll(){try{const j=await m.call('poll');if(j.id){let result;try{
  if(stopped)throw Error('会话已切换');
  result=await m.run(j.args,j.turn,reveal,active);
  if(stopped)throw Error('会话已切换');
  if(j.args.action==='close'){
   const tabs=ctx.sidebarRight.tabsIn(sessionId).filter(t=>t.kind===kind);
   for(const tab of tabs){if(stopped)throw Error('会话已切换');await ctx.sidebarRight.closeIn(sessionId,tab.id)}
   if(stopped)throw Error('会话已切换');
   if(ctx.sidebarRight.tabsIn(sessionId).some(t=>t.kind===kind))throw Error('阅读视图尚未关闭，请重试');
  }
 }catch(e){result={error:e.message}}await m.call('ack',{id:j.id,result})}}catch{}finally{if(!stopped)timer=setTimeout(poll,650)}}
 void m.restore(reveal,active);void poll();return()=>{stopped=true;clearTimeout(timer);m.cancelOpen()};
},[sessionId]);return null}

const Body=createReaderUI(require('react'),model,show);
slot('conversation.session.header.actions',{id:key},Entry);slot('conversation.hero.options',{id:key},Entry);slot('sidebar.right.pane.tab',{key},Body);slot('sidebar.right.pane.tab.title',{key},({sessionId})=>{const m=model(sessionId),s=useSyncExternalStore(m.subscribe,m.snapshot);return h('span',null,s.path.split(/[\/]/).pop()||'阅读')});slot('sidebar.right.tab.document.actions',{id:key},({sessionId,absolutePath})=>/.pdf$/i.test(absolutePath)?h('button',{type:'button',title:'在阅读工作区打开 PDF','aria-label':'阅读 PDF',style:{font:'inherit',color:'inherit',background:'transparent',border:0,borderRadius:8,padding:'6px 10px',cursor:'pointer'},onClick:()=>void model(sessionId).open(absolutePath,()=>show(sessionId)).catch(e=>model(sessionId).set({status:e.message}))},'阅读'):null)
}}}})
