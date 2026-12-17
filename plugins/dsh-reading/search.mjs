export function rankPages(pages,query){
 if(typeof query!=='string'||!query.trim()||query.length>500)throw Error('请提供不超过 500 字的搜索关键词。')
 const terms=[...new Set(query.normalize('NFKC').toLowerCase().match(/[\p{L}\p{N}]+/gu)??[])]
 if(!terms.length)throw Error('请提供搜索关键词。')
 return pages.flatMap(({page,text})=>{const lower=text.normalize('NFKC').toLowerCase(),matched=terms.filter(t=>lower.includes(t));if(!matched.length)return [];const at=Math.max(0,lower.indexOf(matched[0])-60);return [{page,score:matched.length/terms.length,matched,snippet:text.slice(at,at+300)}]}).sort((a,b)=>b.score-a.score||a.page-b.page).slice(0,8)
}
export async function findPages(doc,query,{isCancelled=()=>false}={}){
 rankPages([],query)
 const rows=[],start=Date.now();let searchedPages=0
 for(let n=1;n<=doc.numPages&&n<=200&&Date.now()-start<20000;n++){if(isCancelled())throw Error('阅读目标已切换，搜索已取消');const p=await doc.getPage(n);const content=await p.getTextContent();if(isCancelled())throw Error('阅读目标已切换，搜索已取消');rows.push({page:n,text:content.items.map(x=>x.str).join(' ')});searchedPages=n}
 return {query,candidates:rankPages(rows,query),searchedPages,total:doc.numPages,complete:searchedPages===doc.numPages,textLayer:rows.some(x=>x.text.trim()),method:'keyword'}
}
