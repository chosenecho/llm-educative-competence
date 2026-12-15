import { randomUUID } from 'node:crypto'
import { isAgentLoopRequest, createSystemMessage, createUserMessage, createAssistantMessage } from '@deepseek-ai/dsh-llm'
import { blocked, confirmation, system, project, boundaryId } from './policy.mjs'

async function* local(text, signal) {
  signal?.throwIfAborted()
  yield {type:'block-start', index:0, blockType:'text'}
  yield {type:'text-delta', index:0, text}
  yield {type:'block-end', index:0, block:{type:'text',text}}
  yield {type:'finish', reason:{kind:'stop'}}
}

function isolated(req, rows) {
  const {provider, model, signal, temperature, maxTokens} = req
  const messages = [createSystemMessage(system)]
  for (const {role, text} of rows) {
    const content = [{type:'text',text}]
    messages.push(role === 'user' ? createUserMessage({source:{kind:'user'},content})
      : createAssistantMessage({source:{provider,model},content}))
  }
  return {provider,model,signal,temperature,maxTokens,messages,sessionId:randomUUID()}
}

export function* chatHooks(ctx) {
  // No message bodies retained. A missing previously observed boundary is a block.
  const fences = new Map()
  const admitted = new WeakMap()
  yield ctx.on('agent/created', ({agent}) => {
    const s = agent.session
    const id = boundaryId(s.deriveMessages())
    if (id) fences.set(s.id, id)
  })
  yield ctx.on('agent/pre-step', async ({agent,signal,turn,step,messages}, next) => {
    const s = agent.session
    const visible = s.deriveMessages()
    const previous = boundaryId(visible)
    if (!fences.has(s.id)) {
      if (previous) fences.set(s.id, previous)
      else if (step === 1 && visible.filter(m => m.role === 'user' && m.source?.kind === 'user').length < turn - 1)
        fences.set(s.id, null)
    }
    const id = boundaryId(messages)
    if (id) fences.set(s.id, id)
    const decision = await next()
    const users = messages.filter(m => m.role === 'user' && m.source?.kind === 'user')
    admitted.delete(signal)
    if (decision.kind === 'enter' && step === 1 && users.length === 1) {
      admitted.set(signal, {session:s.id, user:users[0].id})
    }
    return decision
  }, {prepend:true})
  yield ctx.on('llm/stream', (req,next) => {
    const loop = isAgentLoopRequest(req)
    const ticket = admitted.get(req.signal)
    if (!fences.has(req.sessionId) && !(loop && boundaryId(req.messages))) return next()
    if (!loop || !ticket || ticket.session !== req.sessionId || req.purpose || req.signal.aborted)
      return local(blocked, req.signal)
    const id = fences.get(req.sessionId)
    const rows = project(req.messages,id)
    const last = req.messages.findLast(m => m.role === 'user' && m.source?.kind === 'user')
    if (!rows || last?.id !== ticket.user) return local(blocked, req.signal)
    if (!rows.length) return local(confirmation, req.signal)
    // Never pass the original request to next() on this path. No tool schema,
    // original identifiers, cached provider state, runtime prompts or stop strings.
    return ctx.llm.stream(isolated(req,rows))
  }, {prepend:true})
  yield () => fences.clear()
}
