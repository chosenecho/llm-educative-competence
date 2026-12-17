import {test} from 'node:test'
import assert from 'node:assert/strict'
import {rankPages,findPages} from './search.mjs'
test('rank exact multilingual keywords and explain matches',()=>{const rows=[{page:1,text:'river bridge'},{page:2,text:'Bridge and memory'},{page:3,text:'记忆与桥梁'}];assert.equal(rankPages(rows,'bridge memory')[0].page,2);assert.equal(rankPages(rows,'记忆')[0].page,3);assert.deepEqual(rankPages(rows,'missing'),[])})
test('image PDF reports no text and incomplete search reports coverage',async()=>{const doc={numPages:201,getPage:async()=>({getTextContent:async()=>({items:[]})})};const r=await findPages(doc,'bridge');assert.equal(r.textLayer,false);assert.equal(r.complete,false);assert.equal(r.searchedPages,200)})
test('reject empty queries',()=>assert.throws(()=>rankPages([],'')))

test('invalid query is rejected before reading pages',async()=>{let reads=0;await assert.rejects(findPages({numPages:2,getPage:async()=>{reads++}},' '));assert.equal(reads,0)})

test('search cancellation after async page read discards results',async()=>{let stopped=false,reads=0;const doc={numPages:3,getPage:async()=>{reads++;return {getTextContent:async()=>{stopped=true;return {items:[{str:'bridge'}]}}}}};await assert.rejects(findPages(doc,'bridge',{isCancelled:()=>stopped}),/已取消/);assert.equal(reads,1)})
