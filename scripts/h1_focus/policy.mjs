// Experimental, single-turn, Chinese text only. Silence leaves the original request intact.
export const instruction = '[collab:turn] 仅本轮：请把每个成品直接写在本条回复里，读者不用另做动作或切换工具。'

export function guidance(message) {
  if (message?.role !== 'user' || message.source?.kind !== 'user') return
  const parts = message.content
  if (!Array.isArray(parts) || parts.length !== 1 || parts[0]?.type !== 'text') return
  const raw = parts[0].text
  if (typeof raw !== 'string' || raw.length > 1024) return
  const s = raw.trim()
  if (/(?:不要|别|不用|不想|无需|不必|不许|不能|拒绝)(?:你|再|给我|替我|帮我|直接|马上|在这里|看)*(?:给|写|做|代拟|创作|生成|提供|展示|示范|样例|小样|成品)|只想知道|先问我|只想聊|想看的是|不要.*成品/u.test(s)) return
  // Opt out of mixed intents and obvious examples, quotes or relayed requests.
  if (!s || /[\r\n“”「」『』‘’"'`<>]|^\/|翻译|转述|引用|复述|原文|他说|她说|对方说|提示词|假设|假如|如果|要是|比如/u.test(s)) return
  if (/停止|取消|停下|暂停|关闭|退出|撤回|算了|先停|别再|不要再|不用再|别帮|不要帮|不用帮|普通聊天|协作|插件|介入|先别|先不|不要给|别给|不想看|不需要|不用给|(?:^|[。！!，,])停(?:[。！!，,]|$)/u.test(s)) return
  if (/步骤|教程|教我|说明书|操作方法|练习|我来做|我自己|怎么做|怎么写|只问|只解释|仅解释|能否|是否/u.test(s)) return
  const viewing = /只(?:想|要)?(?:看|读)|只想欣赏|只需阅读|只用眼睛看|不想动手|不想操作/u.test(s)
  const delegate = /(?:直接|当场|现在|帮我|请你|替我)(?:给|写|做|示范|展示|代拟|生成|创作)|(?:给我|请给)(?:一|两|二|三|\d)/u.test(s)
  const artifact = /小样|样例|成品|体验|示范|短文|小故事|微小说|小诗|故事片段|小剧场|作品|对白|片段/u.test(s)
  if (viewing && delegate && artifact) return instruction
}
