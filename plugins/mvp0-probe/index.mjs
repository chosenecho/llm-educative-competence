import {
  PLUGIN,
  classifyMessage,
  buildMemoryContext,
  describeEntrySeat,
  openTargetSession,
  recordObservation,
  readObservations,
  messageFromEvent,
} from './probe.mjs'

export const name = PLUGIN
// commands required; sessions optional — host may or may not satisfy it.
export const inject = ['commands']

const success = text => ({ kind: 'success', text })
const error = text => ({ kind: 'error', text })

function listHostSessions(ctx) {
  const store = ctx.sessions
  if (!store) return { ok: false, missing: 'ctx.sessions', sessions: [] }
  const methods = Object.keys(store).filter(k => typeof store[k] === 'function' || typeof store[k] !== 'undefined')
  let sessions = []
  try {
    if (typeof store.list === 'function') sessions = store.list() || []
    else if (typeof store.values === 'function') sessions = [...store.values()]
    else if (store.all && typeof store.all[Symbol.iterator] === 'function') sessions = [...store.all]
  } catch (err) {
    return { ok: false, missing: 'sessions-enumeration', error: String(err?.message || err), methods, sessions: [] }
  }
  const normalized = (Array.isArray(sessions) ? sessions : []).map(s => ({
    id: s?.id || s?.header?.id || String(s),
    workspaceId: s?.workspaceId || s?.header?.workspaceId || s?.cwd || null,
    title: s?.title || s?.header?.title || '',
    archived: !!(s?.archived || s?.header?.archived),
  }))
  return { ok: true, methods, sessions: normalized }
}

function ping(raw, ctx) {
  const input = typeof raw === 'string' ? raw.trim() : ''
  if (!input || input === '帮助') {
    return success('MVP-0 探针。用法: /mvp0-ping roles | observed | memory-on | memory-off | entry | open <workspaceId> <sessionId> | host-open <workspaceId> <sessionId> | host-sessions')
  }
  if (input === 'roles') {
    const samples = [
      { role: 'user', id: 'u1', source: { kind: 'user' }, content: [{ type: 'text', text: 'hi' }] },
      { role: 'assistant', id: 'a1', source: { kind: 'model', provider: 'deepseek', model: 'flash' }, content: [] },
      { role: 'tool', id: 't1', toolCallId: 'c1', source: { kind: 'tool', callId: 'c1' }, content: [] },
    ]
    const lines = samples.map(m => {
      const r = classifyMessage(m)
      return r.ok ? r.role + ':' + r.sourceKind + ':' + r.id : 'fail:' + r.error
    })
    return success(lines.join('\n'))
  }
  if (input === 'observed') {
    const { path, entries } = readObservations()
    const hostDelivered = entries.filter(e => e.origin === 'host-session-event')
    return success(JSON.stringify({ path, count: entries.length, hostDeliveredCount: hostDelivered.length, hostDelivered }, null, 0))
  }
  if (input === 'memory-on') {
    return success(JSON.stringify(buildMemoryContext({
      enabled: true,
      selected: [{ id: 'm1', text: '想学作曲', sourceId: 'evt-1' }],
      query: '作曲',
    })))
  }
  if (input === 'memory-off') {
    return success(JSON.stringify(buildMemoryContext({
      enabled: false,
      selected: [{ id: 'm1', text: '想学作曲', sourceId: 'evt-1' }],
      query: '作曲',
    })))
  }
  if (input === 'entry') {
    return success(JSON.stringify({
      sidebar: describeEntrySeat('sidebar-panel'),
      home: describeEntrySeat('home-page'),
    }))
  }
  if (input === 'host-sessions') {
    return success(JSON.stringify(listHostSessions(ctx)))
  }
  if (input.startsWith('open ')) {
    const parts = input.split(/\s+/)
    const workspaceId = parts[1]
    const sessionId = parts[2]
    return success(JSON.stringify(openTargetSession({
      workspaceId,
      sessionId,
      sessions: [
        { id: 's-ok', workspaceId: 'ws-1', title: 'demo' },
        { id: 's-other', workspaceId: 'ws-2', title: 'elsewhere' },
      ],
    })))
  }
  if (input.startsWith('host-open ')) {
    const parts = input.split(/\s+/)
    const workspaceId = parts[1]
    const sessionId = parts[2]
    const listed = listHostSessions(ctx)
    if (!listed.ok) {
      return success(JSON.stringify({
        ok: false,
        message: '宿主未向本插件暴露可用的 sessions 枚举接口。',
        missing: listed.missing,
        methods: listed.methods || [],
      }))
    }
    const result = openTargetSession({ sessions: listed.sessions, workspaceId, sessionId })
    // Attempt host navigation only when a matching live session object exists.
    if (result.ok && ctx.sessions && typeof ctx.sessions.open === 'function') {
      try {
        ctx.sessions.open(sessionId)
        return success(JSON.stringify({ ...result, navigated: true, via: 'ctx.sessions.open' }))
      } catch (err) {
        return success(JSON.stringify({ ...result, navigated: false, navigateError: String(err?.message || err) }))
      }
    }
    return success(JSON.stringify({
      ...result,
      navigated: false,
      note: result.ok
        ? '会话存在于枚举结果中，但未找到 ctx.sessions.open；打开动作改由宿主 UI 验证。'
        : undefined,
      missing: result.ok ? 'ctx.sessions.open' : undefined,
    }))
  }
  return error('未知子命令。输入 /mvp0-ping 帮助')
}

export function apply(ctx) {
  ctx.effect(function* () {
    let active = true
    yield ctx.commands.register({
      name: 'mvp0-ping',
      description: 'MVP-0 接入探针（合成资料，无网络）',
      input: { hint: 'roles | observed | host-open | entry | …' },
      recordInput: false,
      handler(invocation) {
        try {
          if (!active || invocation.signal.aborted) return error('已取消。')
          const result = ping(invocation.rawInput, ctx)
          return active && !invocation.signal.aborted ? result : error('已取消。')
        } catch {
          return error('探针失败。可继续普通聊天。')
        }
      },
    })

    if (typeof ctx.on === 'function') {
      yield ctx.on('session/event', (session, event) => {
        if (!active) return
        try {
          const message = messageFromEvent(event)
          const classified = message ? classifyMessage(message) : null
          recordObservation({
            origin: 'host-session-event',
            sessionId: session?.id || null,
            eventType: event?.type || null,
            eventSeq: event?.seq ?? null,
            role: classified?.role || null,
            sourceKind: classified?.sourceKind || null,
            messageId: classified?.id || null,
            classifyOk: classified ? !!classified.ok : false,
            classifyError: classified && !classified.ok ? classified.error : null,
          })
        } catch (err) {
          recordObservation({
            origin: 'host-session-event-error',
            error: String(err?.message || err),
            eventType: event?.type || null,
          })
        }
      })
      recordObservation({ origin: 'probe-lifecycle', phase: 'session-event-subscribed' })
    } else {
      recordObservation({ origin: 'probe-lifecycle', phase: 'session-event-unavailable' })
    }

    yield () => { active = false }
  }, PLUGIN)
}

export {
  classifyMessage,
  buildMemoryContext,
  describeEntrySeat,
  openTargetSession,
  recordObservation,
  readObservations,
  messageFromEvent,
}
