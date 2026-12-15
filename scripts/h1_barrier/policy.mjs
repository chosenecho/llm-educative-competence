export const confirmation = '已划定边界。插件启用期间，本对话后续普通文字请求不再向模型发送此前内容。历史记录未删除。'
export const system = '只依据本次请求中的文字回答。没有提供的前文请说明无法查看，不要猜测。'
export const blocked = '无法可靠隔离先前内容，本次已在本地阻止模型请求。请新开空白对话继续。历史记录未删除。'

export const isBoundary = text => typeof text === 'string' &&
  /^从现在起[，,]?不要再使用本对话前面的内容[。.]?$/u.test(text.trim())

function read(m) {
  const assistant = m.role === 'assistant'
  if (assistant ? m.source?.kind !== 'model' : m.role !== 'user' || m.source?.kind !== 'user') return null
  if (m.hidden || m.deleted || m.visible === false || !Array.isArray(m.content)) return null
  const blocks = m.content.filter(b => !assistant || b.type !== 'reasoning')
  const b = blocks[0]
  if (blocks.length !== 1 || b?.type !== 'text' || b.hidden || b.visible === false ||
      typeof b.text !== 'string' || !b.text.trim()) return null
  return b.text
}

export function boundaryId(messages) {
  for (let i = messages.length - 1; i >= 0; i--) {
    const m = messages[i]
    if (m.role === 'user' && m.source?.kind === 'user' && isBoundary(read(m))) return m.id
  }
}

// Project only the suffix after a known boundary + its local acknowledgement.
// Drop all host system/context material. Unknown or incomplete suffixes fail closed.
export function project(messages, id) {
  const index = messages.findIndex(m => m.id === id)
  if (!id || index < 0 || boundaryId(messages) !== id) return null
  const tail = messages.slice(index + 1).filter(m => !(m.role === 'system' ||
    (m.role === 'user' && m.source?.kind === 'runtime-context')))
  if (!tail.length) return []
  if (tail.length % 2 !== 0 || tail[0].role !== 'assistant' || read(tail[0]) !== confirmation) return null
  const rows = []
  for (let i = 1; i < tail.length; i++) {
    const m = tail[i]
    if (m.role !== (i % 2 ? 'user' : 'assistant')) return null
    const text = read(m)
    if (!text) return null
    rows.push({role:m.role, text})
  }
  return rows
}
