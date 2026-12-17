import {pagesFor} from './core.mjs';

export async function readOutline(doc) {
 const walk=async items=>Promise.all((items??[]).map(async item=>{
  let page;
  try {const dest=typeof item.dest==='string'?await doc.getDestination(item.dest):item.dest;if(dest?.length){const index=typeof dest[0]==='number'?dest[0]:await doc.getPageIndex(dest[0]);if(Number.isInteger(index)&&index>=0&&index<doc.numPages)page=index+1}}catch{}
  return {title:String(item.title??''),page,items:await walk(item.items)};
 }));
 return walk(await doc.getOutline());
}
export function validPage(page,total) {if(!Number.isInteger(page)||page<1||page>total)throw Error('请指定有效文件页序。');return page}

// The UI and tool bridge share this per-session model. Async work owns a token.
export function createReaderModel({call,load,findPages,storage,key,readPages}) {
 let s={path:'',page:1,total:0,zoom:1,fit:'width',visible:false,status:'',loading:false,searching:false,syncStatus:'idle',outline:[],pageLabels:[],returnLocation:null,locationNotice:''};
 let doc,epoch=0,position=0,searchEpoch=0,syncRevision=0,syncTail=Promise.resolve(),restoreStarted=false;
 const listeners=new Set(),set=value=>{s={...s,...value};listeners.forEach(f=>f())};
 const stale=()=>Error('阅读任务已取消或目标已切换，请重试。');
 const current=(id,guard=()=>true)=>{if(id!==epoch||!guard())throw stale()};
 const dispose=async value=>{try{await value?.destroy()}catch{}};
 function sync(){
  const revision=++syncRevision,view={path:s.path,page:s.page,total:s.total,version:s.version,visible:s.visible};
  set({syncStatus:'saving',syncError:''});
  const result=syncTail.then(async()=>{
   // Skip queued obsolete views. An in-flight write finishes before the latest one.
   if(revision!==syncRevision)return {superseded:true};
   const errors=[];
   try{await call('view',view)}catch(e){errors.push('宿主视图同步失败（'+e.message+'）')}
   try{storage.setItem(key,JSON.stringify({path:view.path,page:view.page}))}catch(e){errors.push('本地阅读位置保存失败（'+e.message+'）')}
   if(errors.length){const error=Error(errors.join('；'));if(revision===syncRevision)set({syncStatus:'error',syncError:error.message});throw error}
   if(revision===syncRevision)set({syncStatus:'saved',syncError:''});
   return {saved:true};
  });
  syncTail=result.catch(()=>{});return result;
 }
 function cancelOpen(){epoch++;searchEpoch++;set({loading:false,searching:false,status:''})}
 async function open(path,show=()=>{},page=1,options={}){
  const id=++epoch;searchEpoch++;position++;set({loading:true,searching:false,status:'打开中…'});let loaded,committed=false;
  try{
   loaded=await load(path);current(id,options.isCurrent);
   if(options.version&&loaded.version!==options.version)throw Error('PDF 版本已变化，请重新入库。');
   if(options.strictPage)validPage(page,loaded.doc.numPages);
   let labels=[];try{labels=await loaded.doc.getPageLabels()??[]}catch{}
   current(id,options.isCurrent);
   const target=Math.max(1,Math.min(Number.isInteger(page)?page:1,loaded.doc.numPages)),old=doc;
   const origin=s.path?{path:s.path,page:s.page}:null;doc=loaded.doc;committed=true;
   set({path,page:target,total:doc.numPages,version:loaded.version,visible:true,loading:false,status:'',bookmarks:[],outline:[],pageLabels:labels,search:null,returnLocation:options.returnLocation??null,locationNotice:options.notice??''});
   if(options.remember&&origin)set({returnLocation:origin});
   void dispose(old);show();const shownPosition=position;await sync();current(id,options.isCurrent);if(position!==shownPosition)throw stale();return s;
  }catch(e){if(!committed)await dispose(loaded?.doc);if(id===epoch)set({loading:false,status:e.message});throw e}
 }
 async function locate(page,meta={}){
  if(!doc)throw Error('请先打开 PDF。');
  if(meta.path&&meta.path!==s.path)throw stale();
  validPage(page,s.total);position++;searchEpoch++;
  const origin={path:s.path,page:s.page};
  set({page,searching:false,returnLocation:origin,locationNotice:meta.notice||meta.title||'已定位到第 '+page+' 页',status:''});
  await sync();return s;
 }
 async function outline(){const id=epoch,source=doc;if(!source)throw Error('请先打开 PDF。');const items=await readOutline(source);current(id);set({outline:items});return items}
 async function back(){const target=s.returnLocation;if(!target)return s;if(target.path!==s.path)return open(target.path,()=>{},target.page,{notice:'已返回原阅读位置'});await locate(target.page,{notice:'已返回原阅读位置'});set({returnLocation:null});return s}
 async function run(a,turn={},show=()=>{},isCurrent=()=>true){
  if(!isCurrent())throw stale();
  if(a.action==='open'){
   await open(a.path,show,a.page??1,{isCurrent,version:a.version,strictPage:true,remember:!!s.path,notice:a.page?'已定位到第 '+a.page+' 页':''});return {success:true,...s}
  }
  if(a.action==='close'){await m.close();if(!isCurrent())throw stale();return {success:true,...s}}
  const began=epoch,at=position;const check=()=>current(began,isCurrent);
  if(a.action==='navigate'){if(!s.visible||turn.path&&turn.path!==s.path||turn.version&&turn.version!==s.version)throw stale();await locate(a.page,{notice:'AI 已定位到第 '+a.page+' 页'});check();if(at+1!==position)throw stale();return s}
  if(a.action.startsWith('bookmark_')){
   const target=turn.path?turn:s;
   const result=await call('bookmark',{args:a,view:target});check();
   if(['bookmark_add','bookmark_update','bookmark_remove'].includes(a.action)){
    try{const list=await call('bookmark',{args:{action:'bookmark_list',path:result.path},view:target});check();if(s.path===result.path)set({bookmarks:list.bookmarks})}catch(e){if(!isCurrent())throw e;set({status:'书签已保存，列表刷新失败，请重新打开书签面板。'})}
   }
   if(a.action==='bookmark_open'&&at!==position)throw stale();
   if(a.action==='bookmark_open'&&result.bookmark){
    if(at!==position)throw stale();
    if(result.path===s.path){await locate(result.bookmark.page,{notice:'已定位到书签 '+result.bookmark.title});check();if(at+1!==position)throw stale()}
    else await open(result.path,show,result.bookmark.page,{isCurrent,remember:true,notice:'已定位到书签 '+result.bookmark.title});
   }return result;
  }
  const path=a.path||turn.path||s.path;if(!path)throw Error('请先打开 PDF');
  let source=doc,temp=false;
  if(!source||path!==s.path){const loaded=await load(path);source=loaded.doc;temp=true;try{check();if(turn.path===path&&turn.version&&loaded.version!==turn.version)throw Error('文件版本已变化')}catch(e){await dispose(source);throw e}}
  else if(turn.path===path&&turn.version&&turn.version!==s.version)throw Error('文件版本已变化');
  try{
   if(a.action==='outline'){const items=await readOutline(source);check();if(!temp)set({outline:items});return {path,outline:items}}
   if(a.action==='find'){
    const searchId=++searchEpoch;set({searching:true,status:'正在查找相关内容…'});
    const cancelled=()=>began!==epoch||searchId!==searchEpoch||!isCurrent();
    try{
     const result=await findPages(source,a.query,{isCancelled:cancelled});if(cancelled())throw stale();
     if(path===s.path)set({search:result,panel:'search'});
     if(result.candidates.length&&(result.candidates.length===1||result.candidates[0].score>result.candidates[1].score)&&path===s.path&&s.visible&&position===at){await locate(result.candidates[0].page,{notice:'已定位到搜索结果'});check();if(position!==at+1)throw stale()}
     return {path,...result};
    }finally{if(began===epoch&&searchId===searchEpoch)set({searching:false,status:''})}
   }
   const pages=pagesFor(a,turn.path===path?turn:s,source.numPages);set({status:'正在读取第 '+pages.join('、')+' 页'});
   try{const result=await readPages(source,pages,()=>{check()});check();return {path,pages,...result}}finally{if(began===epoch)set({status:''})}
  }finally{if(temp)await dispose(source)}
 }
 const m={set,call,open,run,outline,locate,back,cancelOpen,retrySync:sync,snapshot:()=>s,subscribe:f=>{listeners.add(f);return()=>listeners.delete(f)},doc:()=>doc,
  async page(page){validPage(page,s.total);position++;searchEpoch++;set({page,searching:false,locationNotice:'',status:''});await sync();return s},
  close(){cancelOpen();set({visible:false});return sync()},
  async restore(show=()=>{},isCurrent=()=>true){if(doc||restoreStarted||s.loading)return;restoreStarted=true;try{const value=JSON.parse(storage.getItem(key));if(value?.path&&isCurrent())await open(value.path,show,value.page,{isCurrent})}catch(e){if(isCurrent())set({status:e.message})}},
 };return m;
}
