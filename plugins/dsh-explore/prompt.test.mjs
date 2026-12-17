import test from 'node:test'
import assert from 'node:assert/strict'
import { registerHooks } from 'node:module'
import { mkdtempSync, readFileSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import { connect } from './store.mjs'
import { createProfile } from './profiles.mjs'
const runtimeContextSnapshot = sections => sections.map(({name,text})=>name+': '+text).join('\n\n')
const renderSystemPrompt = assembly => assembly.sections.map(section => {
  let text = typeof section.text === 'function' ? section.text : section.text
  for (const [name,value] of Object.entries(assembly.variables)) text=text.replaceAll('{{'+name+'}}',value)
  return text
}).filter(Boolean).join('\n\n')

test('enabled Explore prompt includes guidance.md and usage.md exactly once each', async t => {
  const hooks = registerHooks({
    resolve(name, context, next) {
      if (name === '@deepseek-ai/dsh-tools' || name === '@deepseek-ai/dsh-llm') {
        return { shortCircuit: true, url: 'data:text/javascript,export const defineTool=x=>x,createUserMessage=x=>x' }
      }
      return next(name, context)
    }
  })
  t.after(() => hooks.deregister())
  const home = mkdtempSync(join(tmpdir(), 'explore-prompt-'))
  const previous = process.env.DSH_HOME
  process.env.DSH_HOME = home
  const dispose = [], prompts = [], sections = [], contexts = [], variables = []
  t.after(() => {
    if (previous === undefined) delete process.env.DSH_HOME
    else process.env.DSH_HOME = previous
    for (const close of dispose.reverse()) close()
    rmSync(home, { recursive: true })
  })
  const ctx = {
    on(event, fn) { if (event === 'dispose') dispose.push(fn) },
    tools: { register() {} },
    systemPrompt: {
      section(section) { sections.push(section) },
      context(value) { contexts.push(value); prompts.push(value.text) },
      variable(name, provider) { variables.push({name,provider}) }
    }
  }
  const { apply } = await import('./agent.mjs')
  const db = connect(ctx)
  const { id } = createProfile(db, 'test')
  apply(ctx)
  const session = { id: 'test', header: { cwd: home } }
  const fixed = sections.map(section => section.text).join(' ')
  const prompt = prompts.map(text => text({ session })).join(' ')
  const clock = variables.find(variable => variable.name.endsWith('_clock'))
  const memory = contexts.find(context => context.name === 'dsh-explore')
  const assembly = () => ({sections: sections.map(section=>({name:section.name,text:typeof section.text==='function'?section.text({session}):section.text})),contexts:contexts.map(context=>({name:context.name,text:typeof context.text==='function'?context.text({session}):context.text})),variables:Object.fromEntries(variables.map(variable=>[variable.name,variable.provider({session})]))})
  assert.ok(clock)
  assert.equal(clock.name, 'dsh-explore_clock')
  assert.equal(typeof memory.text, 'function')
  const initialAssembly = assembly()
  const initialSystem = renderSystemPrompt(initialAssembly)
  const initialSnapshot = runtimeContextSnapshot(initialAssembly.contexts)
  const initialClock = clock.provider({session})
  const initialMemory = memory.text({session})
  const later = new Date(Date.now()+70_000)
  const NativeDate = globalThis.Date
  globalThis.Date = class extends NativeDate { constructor(...args) { super(...(args.length?args:[later])) } }
  try {
    assert.equal(memory.text({session}),initialMemory)
    assert.notEqual(clock.provider({session}),initialClock)
    assert.equal(memory.text({session}),initialMemory)
    const updatedAssembly = assembly()
    assert.notEqual(renderSystemPrompt(updatedAssembly),initialSystem)
    assert.equal(runtimeContextSnapshot(updatedAssembly.contexts),initialSnapshot)
  } finally { globalThis.Date = NativeDate }
  assert.match(prompt, /各主题最新原话 \[\]\n近期活动 \[\]\n推测\(非事实\) \[\]/)
  for (const file of ['guidance.md', 'usage.md']) {
    const body = readFileSync(new URL(file, import.meta.url), 'utf8').replaceAll('\r\n','\n').trim()
    assert.ok(body)
  assert.equal((fixed + prompt).split(body).length - 1, 1, file)
    assert.equal(prompt.split(body).length - 1, 0, 'dynamic ' + file)
  }
  await t.test('shared and distinct workspaces preserve row values', () => {
    const time = '2026-12-17T08:30:00.123Z'
    const quote = '我喜欢"摄影", [活动]\n第二行'
    const add = db.prepare('INSERT INTO notes(profile,space,topic,quote,time,source) VALUES(?,?,?,?,?,?)')
    const note = add.run(id,home,'兴趣',quote,time,'a').lastInsertRowid
    add.run(id,home,'能力','录音',time,'b')
    db.prepare('INSERT INTO votes VALUES(?,?,?,?)').run(note,'兴趣','摄影',2)
    const aid = db.prepare('INSERT INTO activities(profile,space,title) VALUES(?,?,?)').run(id,home,'街拍').lastInsertRowid
    db.prepare('INSERT INTO activity_events(note,activity,progress) VALUES(?,?,?)').run(note,aid,'已拍摄')
  const render = () => prompts.find((_,i)=>contexts[i].name==='dsh-explore')({session}).split('\n')
    const read = (lines, key) => JSON.parse(lines.find(s=>s.startsWith(key)).split('] ')[1])
    const shared = render()
    assert.ok(shared.includes('同一工作区 '+JSON.stringify(home)))
    assert.deepEqual(read(shared,'各主题'), [['能力',time,'录音'],['兴趣',time,quote]])
    assert.deepEqual(read(shared,'近期活动'), [[aid,'街拍',time,'已拍摄']])
    assert.deepEqual(read(shared,'推测'), [['兴趣','摄影',2,time,note]])
    const other = join(home,'other')
    add.run(id,other,'经历','出游',time,'c')
    const mixed = render()
    assert.ok(!mixed.some(s=>s.includes('共用工作区')))
    assert.deepEqual(read(mixed,'各主题'), [['经历',other,time,'出游'],['能力',home,time,'录音'],['兴趣',home,time,quote]])
    assert.deepEqual(read(mixed,'近期活动'), [[aid,'街拍',home,time,'已拍摄']])
  })
  await t.test('empty records do not claim an omitted workspace field', () => {
    db.prepare('DELETE FROM notes').run()
    assert.doesNotMatch(memory.text({session}),/space 表示记录所属工作区/)
    assert.match(memory.text({session}),/各主题最新原话 \[\]\n近期活动 \[\]/)
  })
})
