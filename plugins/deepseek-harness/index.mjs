import { checkSlots } from './slots.mjs'
import { chatHooks, hasSchedulingConstraints } from './chat.mjs'

export const name = 'dsh-collab-local'
export const inject = ['commands']

const success = text => ({ kind: 'success', text })
const error = text => ({ kind: 'error', text })
const usage = '输入 /collab 和任务，生成可复制到原聊天的说明。默认不复述原文。仅在接受宿主记录全文时使用 --copy。可选 --result 只给结果，--slots 核对时段。'

function draft(raw) {
  if (typeof raw !== 'string' || raw.length > 4096) return error('请输入不超过 4096 个字符的任务。')
  let task = raw.trim()
  let copy = false
  let brief = false
  while (task.startsWith('--')) {
    const flag = task.split(/\s+/, 1)[0]
    task = task.slice(flag.length).trimStart()
    if (flag === '--result') brief = true
    else if (flag === '--copy') copy = true
    else if (flag === '--slots' && !copy) return checkSlots(task, brief)
    else return error(usage)
  }
  if (!task || task === '帮助') return success(usage)
  if (/^(?:停止|停下|取消|退出|stop|cancel)[。！!]?$/i.test(task)) return success('已停止。')

  const schedule = hasSchedulingConstraints(task)
  const resultOnly = brief || /只(?:给(?:我)?|看|要|发(?:我)?)(?:最终)?(?:结果|结论|方案)|不用解释|不要解释/.test(task)
  // Keep copied Markdown (including remote images) inert in Markdown renderers.
  const fence = '~'.repeat(3 + Math.max(0, ...(task.match(/~+/g) ?? []).map(run => run.length)))
  const lines = [
    copy ? '请完成以下任务。' : '请完成原聊天中我提出的任务。',
    ...(copy ? [fence, task, fence] : []),
    '按我最新的更正替换冲突条件，保留其余要求。把已有建议当作待核查的候选，逐项检查硬性限制，保留可用部分，修正冲突。',
    schedule
      ? '逐个核实可用状态和人数限制。从最早允许时间与可用窗口起点中取较晚者，连续安排所需时长，再加上清场等收尾时间。完成时间不能晚于窗口终点和交还期限中的较早者。'
      : '用任务中的数量、期限和验收条件逐项复核交付物。区分已知事实与假设，不虚构缺失依据。',
    '在已授权范围内直接给出可用方案。仅当关键信息缺失且无法继续时提问。不要代为预订、发送或执行外部操作。',
    resultOnly ? '只给最终结果，不展开核对过程。' : '先给结果，再简述决定方案的关键依据和仍需我决定的取舍。',
  ]
  return success(lines.join('\n'))
}

export function apply(ctx) {
  ctx.effect(function* () {
    let active = true
    yield ctx.commands.register({
      name: 'collab',
      description: '本地生成协作说明。结果可能写入聊天记录，勿输入敏感信息。',
      input: { hint: '任务或更正。--result 只给结果，--copy 将原文写入结果，--slots 核对时段' },
      recordInput: false,
      handler(invocation) {
        try {
          if (!active || invocation.signal.aborted) return error('已取消。')
          const result = draft(invocation.rawInput)
          return active && !invocation.signal.aborted ? result : error('已取消。')
        } catch {
          return error('未生成说明。可继续普通聊天。')
        }
      },
    })
    yield () => { active = false }
    if (typeof ctx.on === 'function') yield* chatHooks(ctx)
  }, 'dsh-collab-local')
}
