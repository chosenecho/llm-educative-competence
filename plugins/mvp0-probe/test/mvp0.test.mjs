import test from 'node:test'
import assert from 'node:assert/strict'
import { mkdtempSync, rmSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import {
  apply,
  name,
  classifyMessage,
  buildMemoryContext,
  describeEntrySeat,
  openTargetSession,
  recordObservation,
  readObservations,
  messageFromEvent,
} from '../index.mjs'

function mount() {
  const registry = new Map()
  const teardown = []
  const hooks = new Map()
  apply({
    effect(factory) { teardown.push(...factory()) },
    on(key, callback) { hooks.set(key, callback); return () => hooks.delete(key) },
    commands: {
      register(command) {
        registry.set(command.name, command)
        return () => registry.delete(command.name)
      },
    },
  })
  return {
    registry,
    hooks,
    run(raw, signal = { aborted: false }) {
      return registry.get('mvp0-ping').handler({ rawInput: raw, signal })
    },
    emit(key, ...args) { return hooks.get(key)?.(...args) },
    unmount() { while (teardown.length) teardown.pop()() },
  }
}

test('bundle name and command registration', () => {
  assert.equal(name, 'dsh-mvp0-probe')
  const host = mount()
  assert.equal(host.registry.has('mvp0-ping'), true)
  assert.match(host.run('').text, /MVP-0/)
  host.unmount()
  assert.equal(host.registry.size, 0)
})

test('synthetic session distinguishes user, assistant, tool with stable ids', () => {
  const user = classifyMessage({
    role: 'user', id: 'msg-user-1', source: { kind: 'user' }, content: [{ type: 'text', text: 'x' }],
  })
  const assistant = classifyMessage({
    role: 'assistant', id: 'msg-as-1',
    source: { kind: 'model', provider: 'deepseek', model: 'flash' }, content: [],
  })
  const tool = classifyMessage({
    role: 'tool', id: 'msg-tool-1', toolCallId: 'call-9',
    source: { kind: 'tool', callId: 'call-9' }, content: [],
  })
  assert.deepEqual(
    [user, assistant, tool].map(r => [r.ok, r.role, r.sourceKind, r.id]),
    [
      [true, 'user', 'user', 'msg-user-1'],
      [true, 'assistant', 'model', 'msg-as-1'],
      [true, 'tool', 'tool', 'msg-tool-1'],
    ],
  )
})

test('memory interface sends only selected records and clears when off', () => {
  const selected = [
    { id: 'm1', text: '想学作曲', sourceId: 'e1' },
    { id: 'm2', text: '老旁白草稿', sourceId: 'e2' },
  ]
  const on = buildMemoryContext({ enabled: true, selected, query: '作曲' })
  assert.deepEqual(on.included.map(r => r.id), ['m1'])
  const off = buildMemoryContext({ enabled: false, selected, query: '作曲' })
  assert.deepEqual(off.included, [])
  assert.equal(off.omittedReason, 'memory-off')
})

test('entry seat: sidebar documented; dedicated home page missing', () => {
  const side = describeEntrySeat('sidebar-panel')
  assert.equal(side.ok, true)
  assert.equal(side.seat, 'sidebar.panellist')
  const home = describeEntrySeat('home-page')
  assert.equal(home.ok, false)
  assert.equal(home.missing, 'dedicated-home-page-slot')
})

test('open target session inside workspace; broken refs message', () => {
  const sessions = [
    { id: 's-ok', workspaceId: 'ws-1', title: 'demo' },
    { id: 's-arch', workspaceId: 'ws-1', title: 'old', archived: true },
    { id: 's-other', workspaceId: 'ws-2', title: 'elsewhere' },
  ]
  assert.equal(openTargetSession({ sessions, workspaceId: 'ws-1', sessionId: 's-ok' }).ok, true)
  assert.match(openTargetSession({ sessions, workspaceId: 'ws-1', sessionId: 'missing' }).message, /找不到/)
  assert.match(openTargetSession({ sessions, workspaceId: 'ws-1', sessionId: 's-other' }).message, /工作区/)
  assert.match(openTargetSession({ sessions, workspaceId: 'ws-1', sessionId: 's-arch' }).message, /归档/)
})

test('host session/event delivery is recorded with role, source kind and id', () => {
  const dir = mkdtempSync(join(tmpdir(), 'mvp0-obs-'))
  process.env.DSH_HOME = dir
  const host = mount()
  const session = { id: 'sess-1' }
  host.emit('session/event', session, {
    type: 'user/message',
    seq: 0,
    data: { role: 'user', id: 'host-user-9', source: { kind: 'user' }, content: [{ type: 'text', text: 'ping' }] },
  })
  host.emit('session/event', session, {
    type: 'assistant/message',
    seq: 1,
    data: {
      role: 'assistant', id: 'host-as-9',
      source: { kind: 'model', provider: 'local-eh', model: 'eh-local' }, content: [],
    },
  })
  const { entries } = readObservations()
  const delivered = entries.filter(e => e.origin === 'host-session-event' && e.classifyOk)
  assert.equal(delivered.length >= 2, true)
  assert.deepEqual(
    delivered.slice(0, 2).map(e => [e.role, e.sourceKind, e.messageId]),
    [
      ['user', 'user', 'host-user-9'],
      ['assistant', 'model', 'host-as-9'],
    ],
  )
  assert.equal(messageFromEvent({ type: 'tool/result', data: { role: 'tool', id: 't', toolCallId: 'c', source: { kind: 'tool', callId: 'c' } } }).role, 'tool')
  host.unmount()
  rmSync(dir, { recursive: true, force: true })
  delete process.env.DSH_HOME
})

test('slash command surfaces checks without throwing', () => {
  const host = mount()
  assert.match(host.run('roles').text, /user:user:u1/)
  assert.match(host.run('memory-off').text, /memory-off/)
  assert.match(host.run('entry').text, /dedicated-home-page-slot/)
  assert.match(host.run('open ws-1 missing').text, /找不到/)
  assert.match(host.run('host-open ws-1 missing').text, /sessions|找不到|未向本插件/)
  host.unmount()
})
