import {test} from 'node:test'
import assert from 'node:assert/strict'
import {readingContext} from './context.mjs'
test('current page metadata replaces history and explicit references take priority',()=>{const text=readingContext({visible:true,path:'book.pdf',page:3,total:4,version:'v2'});assert(text.includes('"page":3'));assert(text.includes('"version":"v2"'));assert(text.includes('显式给出的页码或阅读引用优先'));assert(text.includes('reading_document pages'));assert(!text.includes('undefined'))})
test('hidden or invalid reader does not claim a current page',()=>{for(const view of [null,{}, {visible:false,path:'b.pdf',page:1,total:2},{visible:true,path:'b.pdf',page:0,total:2}])assert.equal(readingContext(view),'')})
