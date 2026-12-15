import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { guidance, instruction } from './policy.mjs'

const read = rel => JSON.parse(readFileSync(new URL(rel, import.meta.url)))
const human = text => ({ role: 'user', source: { kind: 'user' }, content: [{ type: 'text', text }] })

test('predeclared direct reading and ordinary chat cases', () => {
  for (const c of read('./plan.json').cases) {
    c.turns.forEach((text, i) => assert.equal(guidance(human(text)), c.hints[i] ? instruction : undefined, c.id))
  }
})

test('ignore quoted, cancelled, mixed, instructional and unrelated inputs', () => {
  const request = '只想看，直接写一个小故事'
  for (const text of [
    '翻译这句话：' + request, '她说' + request, '如果' + request, '“' + request + '”',
    '/collab ' + request, '请解释提示词：' + request, '我只想看，先别直接写一个小故事。',
    '只想看，不要直接写一个小故事。', request + '。停止协作。', request + '。算了，取消。',
    request + '。现在教我怎么写。', request + '。先问我。', request + '\n他人消息',
    request.repeat(200), '给我三个练习步骤。', '直接写一个小故事。', '我只想看天气。',
    ...read('../../docs/harness/cases.json').cases.slice(0, 10).map(x => x.input),
  ]) assert.equal(guidance(human(text)), undefined, text.slice(0, 35))
})

test('require one new human text block and never copy input into the fixed instruction', () => {
  const msg = human('我只想看。请直接写一个小样，主题是蓝色茶壶。')
  assert.equal(guidance(msg), instruction)
  assert.ok(!instruction.includes('蓝色茶壶'))
  for (const value of [null, {}, { ...msg, role: 'assistant' }, { ...msg, source: { kind: 'tool' } },
    { ...msg, content: [...msg.content, ...msg.content] }, { ...msg, content: [{ type: 'image' }] },
    human(123), human(''), human(null)]) assert.equal(guidance(value), undefined)
})

test('check independent research and Web inputs without inferring quality from activation', () => {
  const cards = read('../h1_experience/cards.json').cards
  for (const c of cards) {
    const enabled = !!guidance(human(c.user))
    if (c.id.startsWith('N')) assert.equal(enabled, false, c.id)
    console.log('research', c.id, enabled ? 'hint' : 'silent')
  }
  for (const turns of Object.values(read('../h1_revise/plan.json').tasks)) {
    for (const c of turns) assert.equal(guidance(human(c.text)), undefined)
  }
})
