const invalid = () => ({
  kind: 'error',
  text: '格式为 --slots 最早开始 连续分钟 收尾分钟 交还期限 代号=开始-结束 …。时间用同日 HH:MM，代号唯一，只列可用候选。',
})

function minutes(value) {
  if (!/^(?:[01]\d|2[0-3]):[0-5]\d$/.test(value)) return NaN
  return Number(value.slice(0, 2)) * 60 + Number(value.slice(3))
}

function clock(n) {
  return [Math.floor(n / 60), n % 60].map(x => String(x).padStart(2, '0')).join(':')
}

// Each eligible window is independent. Never combine separate windows.
export function checkSlots(input, brief) {
  const [from, duration, cleanup, until, ...windows] = input.split(/\s+/)
  const earliest = minutes(from)
  const deadline = minutes(until)
  if (!(earliest < deadline) || !/^[1-9]\d{0,3}$/.test(duration) ||
      !/^(0|[1-9]\d{0,3})$/.test(cleanup) || !windows.length) return invalid()
  const seen = new Set()
  const checks = []
  let best
  for (const window of windows) {
    const match = /^([A-Za-z0-9_]{1,12})=(\d\d:\d\d)[–-](\d\d:\d\d)$/.exec(window)
    if (!match) return invalid()
    const [, id, start, end] = match
    const open = minutes(start)
    const close = minutes(end)
    if (seen.has(id) || !(open < close)) return invalid()
    seen.add(id)
    const begin = Math.max(earliest, open)
    const finish = begin + Number(duration)
    const done = finish + Number(cleanup)
    const limit = Math.min(deadline, close)
    if (done > limit) {
      checks.push(id + ' 不可行，含收尾超过 ' + clock(limit) + ' 共 ' + (done - limit) + ' 分钟。')
      continue
    }
    const plan = id + ' ' + clock(begin) + '–' + clock(finish) + '，' + clock(done) + ' 收尾完成。'
    checks.push(plan)
    if (!best || begin < best.begin) best = { begin, plan }
  }
  const decision = best ? '按时段选 ' + best.plan : '没有满足时间限制的候选。'
  const text = brief ? decision : [decision, ...checks.filter(line => line !== best?.plan),
    '请按最新可用范围复核以上安排，另核实人数和其他限制，保留符合条件的部分。无需代为预订。'].join('\n')
  return { kind: 'success', text }
}
