import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { guidance, instruction } from './policy.mjs'
import { instruction as original } from '../h1_focus/policy.mjs'

const read = path => JSON.parse(readFileSync(new URL(path, import.meta.url)))
const human = text => ({role:'user', source:{kind:'user'}, content:[{type:'text', text}]})
const check = (text, active) => assert.equal(guidance(human(text)), active ? original : undefined, text)

test('only the original instruction, for a single direct human text', () => {
  assert.equal(instruction, original)
  const msg = human('只想看，请直接写个短剧。')
  check(msg.content[0].text, true)
  for (const input of [null, {}, {...msg, role:'assistant'}, {...msg, source:{kind:'tool'}},
    {...msg, content:[...msg.content, ...msg.content]}, {...msg, content:[{type:'image'}]},
    human(4), human(''), human(msg.content[0].text.repeat(100))]) assert.equal(guidance(input), undefined)
})

test('prior focus and revision cases', () => {
  for (const c of read('../h1_focus/plan.json').cases) c.turns.forEach((text,i) => check(text, c.hints[i]))
  for (const turns of Object.values(read('../h1_revise/plan.json').tasks)) for (const {text} of turns) check(text, false)
  for (const {input} of read('../../docs/harness/cases.json').cases.slice(0,10)) check(input, false)
})

test('previously seen examples: reading vs ordinary commissioned drafting', () => {
  for (const {id,user} of read('../h1_experience/cards.json').cards) check(user, ['P1','P2','P4'].includes(id))
})

test('negated lessons do not veto independently requested reading', () => {
  for (const text of [
    '我只能看手机，麻烦你写一首小诗，别教我怎么写。',
    '给我看就好，直接编一篇童话，不要让我练习。',
    '我就当观众，请创作一个小剧场给我看，不用讲步骤。',
    '不用解释，替我写两段能在这儿直接读的故事。',
    '我没法动手，请给我一段独白，不必讲技巧。',
  ]) check(text, true)
})

test('refusal, ordinary deliverables, questions, teaching, mixed and quoted requests', () => {
  const view = '只想看，请直接写个短剧。'
  for (const text of [
    '帮我写一份通知，别教我怎么做。', '给我一个小故事。', '不用教我写故事，直接写一首诗。',
    '我想练习，先只看你写。请直接写一首诗。', '我只看天气，请帮我写采购计划。',
    '只想看，不要给我一个小故事。', '只想看，请不要写诗。', '我不想看，请直接写个短剧。',
    '只看，直接写一个小故事行吗？', '他说' + view, '请翻译：' + view, '「' + view + '」',
    '仅作引用：' + view, '/collab ' + view, view + '\n另一条', view + '只问我一句。',
    view + '再教我自己演。', view + '再给我练习步骤。', view + '先停。', view + '换成教程。',
    view + '算了，改为我自己做。', view + '不要了，取消。', view + '先问我选哪种。',
    view + '接下来我想学。', view + '轮到我续写。', '请写一份故事会通知给我看。', view + '不要了。',
  ]) check(text, false)
})
