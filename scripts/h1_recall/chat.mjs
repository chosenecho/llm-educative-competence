import { isAgentLoopRequest } from '@deepseek-ai/dsh-llm'
import { resolveDraft } from './policy.mjs'

// Never read the event log, model replay state or reasoning text.
export function visible(messages) {
  const rows = []
  for (const m of messages) {
    if (m.role === 'system' || (m.role === 'user' && m.source?.kind === 'runtime-context')) continue
    const assistant = m.role === 'assistant'
    if (assistant ? m.source?.kind !== 'model' : m.role !== 'user' || m.source?.kind !== 'user') return null
    if (m.hidden || m.deleted || m.visible === false || !Array.isArray(m.content)) return null
    const blocks = m.content.filter(b => !assistant || b.type !== 'reasoning')
    if (blocks.length !== 1 || blocks[0].type !== 'text' || blocks[0].hidden || blocks[0].visible === false) return null
    rows.push({role:m.role, content:blocks[0].text, id:m.id})
  }
  return rows
}

async function* replay(text, signal) {
  signal.throwIfAborted()
  yield {type:'block-start', index:0, blockType:'text'}
  signal.throwIfAborted()
  yield {type:'text-delta', index:0, text}
  yield {type:'block-end', index:0, block:{type:'text', text}}
  yield {type:'finish', reason:{kind:'stop'}}
}

export function* chatHooks(ctx) {
  // Retain only a count of uninterrupted completed turns and a one-shot
  // admission ticket. No draft, event log, user text or session lookup.
  const completed = new WeakMap()
  const pending = new WeakMap()
  yield ctx.on('session/event', (session, event) => {
    if (event.type !== 'turn/end') return
    const count = completed.get(session) ?? 0
    const ok = event.data.reason.kind === 'completed' && count + 1 === event.data.turn
    completed.set(session, ok ? count + 1 : -1)
  })
  yield ctx.on('agent/pre-step', async ({agent, signal, turn, step, messages}, next) => {
    pending.delete(signal)
    const decision = await next()
    if (decision.kind === 'enter' && !signal.aborted && step === 1 && [2,3].includes(turn) &&
        completed.get(agent.session) === turn - 1 && messages.length === 1 && messages[0].source?.kind === 'user') {
      pending.set(signal, {turn, sessionId:agent.session.id, id:messages[0].id})
    }
    return decision
  }, {prepend:true})
  yield ctx.on('llm/stream', (req, next) => {
    if (!isAgentLoopRequest(req)) return next()
    const ticket = pending.get(req.signal)
    if (!ticket || req.signal.aborted || req.sessionId !== ticket.sessionId) return next()
    pending.delete(req.signal)
    const rows = visible(req.messages)
    if (rows?.length !== ticket.turn * 2 - 1 || rows.at(-1).id !== ticket.id) return next()
    const index = resolveDraft(rows)
    return index === null ? next() : replay(rows[index].content, req.signal)
  }, {prepend:true})
}
