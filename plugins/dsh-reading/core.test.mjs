import assert from 'node:assert/strict'
import {test} from 'node:test'
import {pagesFor,readPDF} from './core.mjs'
test('turn current and previous',()=>{assert.deepEqual(pagesFor({}, {page:3},10),[3]);assert.deepEqual(pagesFor({relative:-1},{page:3},10),[2])})
test('ordered pages',()=>assert.deepEqual(pagesFor({pages:[3,2,3]},{page:1},5),[2,3]))
test('invalid pages',()=>{for(const pages of [[0],[6],[1.5],[],[1,2,3,4,5]])assert.throws(()=>pagesFor({pages},{page:1},5))})
test('invalid paths',async()=>{const ctx={workspaceFiles:{scopeOf:async()=>({workspaceRoot:'/work'})}};for(const path of ['../secret.pdf','a.txt'])await assert.rejects(readPDF(ctx,'s',path))})

test('explicit single page overrides current page and validates bounds',()=>{assert.deepEqual(pagesFor({page:3},{page:2},4),[3]);assert.deepEqual(pagesFor({page:2,pages:[1,3]},{page:4},4),[1,3]);assert.throws(()=>pagesFor({page:99},{page:2},4))})

test('missing file returns clear error',async()=>{const ctx={workspaceFiles:{scopeOf:async()=>({workspaceRoot:'/work'})},fs:{resolve:async p=>p,contains:()=>true,stat:async()=>undefined}};await assert.rejects(readPDF(ctx,'s','missing.pdf'),/找不到 PDF/)});