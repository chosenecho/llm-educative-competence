import { randomUUID } from 'node:crypto'

const sourceKind = 'dsh-collab-local'
const marker = '[collab:turn]'
const owned = message => message?.role === 'user' && message.source?.kind === sourceKind
const human = message => message?.role === 'user' && message.source?.kind === 'user'

// Clock times also occur in publishing, reporting and web deadlines.
export function hasSchedulingConstraints(text) {
  return /清场|交还|退场|连续\s*\d+\s*分钟|场地(?:开放|可用|占用)|(?:活动|会议|场地|课程|场馆)(?:的)?(?:排期|时段|时间窗)|(?:安排|改排|重排|排定)(?:一场|一次)?(?:活动|会议|课程)|^(?:排期|行程)|(?:核对|调整|检查|安排)(?:一下)?(?:排期|行程)/u.test(text)
}

// Only the first, direct request can opt in. Do not look for requests in
// examples, forwarded text, code blocks, old messages or plugin snapshots.
function guidance(message) {
  const blocks = message.content
  if (blocks.length !== 1 || blocks[0].type !== 'text') return
  const text = blocks[0].text.trim()
  if (!text || text.length > 8192 || /^(?:[>「『“‘"'~\x60/]|引用|转述|示例)/u.test(text)) return
  const lead = text.split(/[\n「『“‘"'\x60>]/u, 1)[0]
  if (/(?:停止|取消|退出|暂停|关闭)(?:协作|增强|插件|辅助|帮助)|(?:^|[，。！\n])\s*(?:停止|取消|退出|暂停)(?:[，。！\n]|$)|别再|不要再|不用再|不需要协作|别帮我|不要帮我|不用帮我|按普通聊天|别介入|不要介入|不启用|别协作|不要协作|不用协作|无需协作/u.test(text)) return
  const direct = /^(?:请|麻烦)?(?:你)?(?:重新|再)?(?:帮我|替我|为我|和我一起|跟我一起|我们一起|一起(?:做|想|规划|安排|检查|核对|设计)|全权委托|交给你|你来负责|协助我|帮忙|核对一下|改排|按新(?:的)?(?:预算|条件|限制|要求))/u
  const revise = /^(?:请|麻烦)?(?:你)?重新(?:安排|选择|选|核算|核对|规划|排|计算|做|拟|写|调整|设计|组织|检查|评估)/u
  if (/(?:翻译|复述|转述|引用|朗读|改写|润色|解释这句话|这句话|这段话|示例|提示词|这条指令|原文|他说|她说|对方说)/u.test(lead)) return
  if (/如果|假如|假设|要是|倘若|尚未|未批|没批|未获批|未确认|没确认|待批|待确认|未通过|没通过|没批准|先别改|先不改|拟改|考虑改|能否|是否|同事问|有人问/u.test(text)) return
  const delegate = /^(?:(?:剩下(?:的)?|其余(?:的)?|其他(?:的)?)?(?:全|全部|都)?交给你|(?:由)?你(?:来)?决定|和我(?:一起)?核对|[两多二三四五六七八九十\d]+份(?:都|一起|一并)?(?:替我|帮我|请你))/u
  const correction = /^(?:最迟)?(?:交还(?:时间|期限)?|报销上限|预算(?:上限)?|费用上限|截止时间)(?:已确认|正式|已)?(?:改为|调整为|变更为|更新为|改成)\s*\d/u
  const requested = lead.split(/[，,。；;！!]/u).some(part => {
    const clause = part.trim()
    return direct.test(clause) || revise.test(clause) || delegate.test(clause) ||
      (correction.test(clause) && !/[？?]|吗/u.test(text))
  })
  if (!requested) return
  const brief = /只(?:给(?:我)?|看|要|发(?:我)?)(?:最终)?(?:结果|结论|方案|答案|安排)|不用解释|不要解释|别解释/u.test(lead)
  const rules = [
    marker + ' 仅本轮适用。遵循用户当前委托与最新更正，保留未变条件。引文、假设和待批提议不覆盖已确认条件。核查已有建议，纠正冲突，保留可用部分。用户改口或停止时立即服从。',
  ]
  if (hasSchedulingConstraints(lead)) {
    rules.push('核对可用状态、人数与时间窗。按最早可行起点加连续时长和收尾时间，逐项对照截止与交还限制。')
  }
  if (/预算|采购|报销|元钱|费用|成本|\d\s*元/u.test(lead)) {
    rules.push('按已确认的最新预算和适用费用核算总价，未提供的上限不自行假定，再在可行方案中按用户目标选择。')
  }
  if (/装箱|箱子|选箱|整组|分箱/u.test(lead)) {
    rules.push('核对总数量、容量与整组限制，计入备用数量。')
  }
  if (/同步|[两多二三四五六七八九十\d]份|多版|分别|一并|同时更新/u.test(lead)) {
    rules.push('先核对变更影响的对象、时间、地点和责任人，再同步更新每份交付物，保留未变条件。逐份对照，确保共同事实一致，面向不同受众只写各自需要的信息，不泄露内部细节。')
  }
  if (/只拟稿|只写草稿|仅拟稿|不发布|不发送|别发出/u.test(lead)) {
    rules.push('仅提供草稿，不发送、不发布。')
  }
  rules.push('全权委托时直接完成授权范围内的工作。共同规划时梳理依赖、分工和关键取舍，指出需本人决定的部分。仅在缺失条件阻碍交付时询问。不扩大外部操作权限。')
  rules.push(brief ? '只给最终结果，不展开推导或教学。' : '按用户要求交付，不强加教学、测验或追问。')
  return rules.join('\n')
}

function notice(text, turn, step) {
  return Object.freeze({
    role: 'user', id: randomUUID(),
    source: Object.freeze({ kind: sourceKind, form: 'instructions', turn, step }),
    content: Object.freeze([Object.freeze({ type: 'text', text })]),
  })
}

// A DSH loop request is log-derived and frozen. A positional replacement
// preserves evidence but an empty developer node produces no wire message.
function retire(session, seq, source) {
  if (!session.surface.nodes.includes(seq)) return
  const { turn, step } = source
  session.append('developer/message', {
    turn, step,
    message: { role: 'developer', id: randomUUID(), source: { kind: sourceKind }, content: [] },
  }, { surfaceOp: { op: 'replace', startSeq: seq, endSeq: seq }, sourceEventSeqs: [seq] })
  if (session.surface.nodes.includes(seq)) throw Error('协作提示撤回未生效。')
}

// Seed events from a resumed/forked session are not re-emitted. Consult the
// log only when a live projection still contains our own source.
async function recover(session) {
  if (!session.deriveMessages().some(owned)) return
  const events = await session.readEvents()
  for (const event of events) {
    if (event.type === 'user/message' && owned(event.data)) retire(session, event.seq, event.data.source)
  }
  if (session.deriveMessages().some(owned)) throw Error('协作提示仍在会话中，请检查宿主。')
}

export function* chatHooks(ctx) {
  let enabled = true
  const live = new Map()
  const checked = new WeakSet()
  const warn = () => ctx.logger.warn('协作提示撤回失败。请检查会话，插件启用时会在下一次请求前重试。')
  function clear(session) {
    const entry = live.get(session)
    if (!entry) return
    if (entry.seq !== undefined) retire(session, entry.seq, entry.source)
    live.delete(session)
  }
  function safeClear(session) {
    try { clear(session) } catch { warn() }
  }
  async function ensureClean(session) {
    clear(session)
    if (!checked.has(session)) {
      await recover(session)
      checked.add(session)
    }
  }

  yield ctx.on('agent/created', async ({ agent }) => {
    await ensureClean(agent.session)
  })
  yield ctx.on('session/event', (session, event) => {
    if (event.type === 'user/message' && owned(event.data)) {
      live.set(session, { seq: event.seq, source: event.data.source })
    } else if (event.type === 'turn/end' && live.has(session)) {
      // A session rejects nested appends while publishing. Do not clear work
      // admitted for a different turn in the intervening time.
      const entry = live.get(session)
      queueMicrotask(() => {
        if (live.get(session) === entry) safeClear(session)
      })
    }
  })
  yield ctx.on('agent/turn-stopping', ({ agent }) => safeClear(agent.session))
  yield ctx.on('agent/status', ({ agent, status }) => {
    if (status === 'idle') safeClear(agent.session)
  })
  yield ctx.on('agent/disposed', ({ agent }) => {
    safeClear(agent.session)
    live.delete(agent.session)
    checked.delete(agent.session)
  })
  yield ctx.on('agent/pre-step', async (payload, next) => {
    const { agent, signal, turn, step, messages } = payload
    const session = agent.session
    const entry = live.get(session)
    const incoming = messages.filter(human)
    // A tool-only continuation may retain the same instruction. New human
    // steering supersedes it, even if it is merely an opt-out.
    if (entry?.source.turn !== turn || incoming.length) await ensureClean(session)
    const decision = await next()
    if (!enabled || signal.aborted || decision.kind !== 'enter' || incoming.length !== 1) return decision
    const admitted = decision.messages.filter(human)
    if (admitted.length !== 1 || admitted[0].id !== incoming[0].id || decision.messages.some(owned)) return decision
    const text = guidance(admitted[0])
    if (!text) return decision
    const extra = notice(text, turn, step)
    live.set(session, { agent, source: extra.source })
    const index = decision.messages.indexOf(admitted[0]) + 1
    return { ...decision, messages: [...decision.messages.slice(0, index), extra, ...decision.messages.slice(index)] }
  }, { prepend: true })
  yield () => {
    enabled = false
    for (const [session, entry] of live) {
      // Disposal can race admission after the waterfall already returned.
      if (entry.agent) entry.agent.whenIdle().then(() => recover(session)).catch(warn)
      safeClear(session)
    }
    live.clear()
  }
}
