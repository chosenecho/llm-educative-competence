/** Pure MVP-0 probe helpers plus host observation recording. No network. */

import { appendFileSync, mkdirSync, readFileSync, existsSync } from 'node:fs'
import { dirname, join } from 'node:path'

export const PLUGIN = 'dsh-mvp0-probe'

/** Classify one model-visible message the way a host plugin should. */
export function classifyMessage(message) {
  if (!message || typeof message !== 'object') return { ok: false, error: 'missing message' }
  const role = message.role
  const source = message.source
  const id = message.id
  if (typeof id !== 'string' || !id) return { ok: false, error: 'missing stable message id' }
  if (!source || typeof source.kind !== 'string' || !source.kind) {
    return { ok: false, error: 'missing source.kind' }
  }
  if (role === 'user') return { ok: true, role, sourceKind: source.kind, id, form: source.form }
  if (role === 'assistant') {
    if (source.kind !== 'model') return { ok: false, error: 'assistant requires source.kind=model' }
    return { ok: true, role, sourceKind: source.kind, id, provider: source.provider, model: source.model }
  }
  if (role === 'tool') {
    if (source.kind !== 'tool' || !source.callId) return { ok: false, error: 'tool requires source.kind=tool and callId' }
    if (message.toolCallId !== source.callId) return { ok: false, error: 'toolCallId mismatch' }
    return { ok: true, role, sourceKind: source.kind, id, callId: source.callId, isError: !!message.isError }
  }
  return { ok: false, error: 'unsupported role for MVP-0 probe: ' + String(role) }
}

export function buildMemoryContext({ enabled, selected, query }) {
  if (!enabled) return { included: [], omittedReason: 'memory-off' }
  const q = typeof query === 'string' ? query.trim().toLowerCase() : ''
  const included = (selected || []).filter(r => r && r.id && r.text)
    .filter(r => !q || String(r.text).toLowerCase().includes(q) || String(r.id).toLowerCase().includes(q))
    .map(r => ({ id: r.id, text: r.text, sourceId: r.sourceId }))
  return { included, omittedReason: included.length ? null : 'no-match' }
}

export function describeEntrySeat(kind) {
  if (kind === 'sidebar-panel') {
    return {
      ok: true,
      seat: 'sidebar.panellist',
      canOpenPage: true,
      canSubmitFeedback: true,
      canReturnToSession: true,
      keepsNativeInput: true,
      note: 'Documented Web slot. Differs from a dedicated home page: lives in sidebar navigation, not a first-run full-page entry.',
    }
  }
  if (kind === 'home-page') {
    return {
      ok: false,
      seat: null,
      missing: 'dedicated-home-page-slot',
      note: 'No verified host API for a product home page that replaces session-first entry. Do not change delivery without a decision.',
    }
  }
  return { ok: false, missing: 'unknown-entry-kind' }
}

export function openTargetSession({ sessions, workspaceId, sessionId }) {
  if (!workspaceId) return { ok: false, message: '未指定工作区。' }
  if (!sessionId) return { ok: false, message: '未指定会话。' }
  const hit = (sessions || []).find(s => s.id === sessionId)
  if (!hit) return { ok: false, message: '找不到该会话，引用可能已失效。' }
  if (hit.workspaceId !== workspaceId) {
    return { ok: false, message: '该会话不在指定工作区内。' }
  }
  if (hit.archived) return { ok: false, message: '该会话已归档，无法直接继续。' }
  return { ok: true, session: { id: hit.id, workspaceId: hit.workspaceId, title: hit.title || '' } }
}

export function observationsPath() {
  const home = process.env.DSH_HOME
  if (!home) return null
  return join(home, 'mvp0-host-observations.jsonl')
}

export function recordObservation(entry) {
  const path = observationsPath()
  if (!path) return { ok: false, error: 'DSH_HOME unset' }
  mkdirSync(dirname(path), { recursive: true })
  appendFileSync(path, JSON.stringify({ at: new Date().toISOString(), ...entry }) + '\n', 'utf8')
  return { ok: true, path }
}

export function readObservations() {
  const path = observationsPath()
  if (!path || !existsSync(path)) return { path, entries: [] }
  const lines = readFileSync(path, 'utf8').split(/\r?\n/).filter(Boolean)
  return { path, entries: lines.map(line => JSON.parse(line)) }
}

/** Extract message payload from a session event when present. */
export function messageFromEvent(event) {
  if (!event || typeof event !== 'object') return null
  if (event.type === 'user/message' || event.type === 'assistant/message' || event.type === 'developer/message') {
    return event.data || null
  }
  if (event.type === 'tool/result') {
    return event.data?.message || event.data || null
  }
  if (event.type === 'system/message') return event.data || null
  return null
}
