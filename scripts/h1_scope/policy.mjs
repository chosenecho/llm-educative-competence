// Narrow single-turn experiment. Require both an edit and a preservation boundary.
export const instruction = '[collab:turn] 仅本轮：在原稿上只做用户指定的改动。给了替换原话就逐字使用，修事实只改指定事实，调序只移动指定部分。按用户要求交付，回复前对照原稿，确保其余文字、标点、换行和顺序原样保留。'

const quoted = /“[^“”]*”|「[^「」]*」|『[^『』]*』|‘[^‘’]*’|"[^"]*"|'[^']*'|\x60[^\x60]*\x60/gu
const reported = /[“”「」『』‘’"'\x60<>]|^\/|转述|翻译|转发|引用|复述|举例|例如|提示词|这句话的意思|(?:他|她|同事|朋友|老师|对方|别人|有人|用户|编辑|原话)(?:说|写|问|要求|建议)|(?:示例|例句|原文|原稿|摘录|指令)[：:]/u
const veto = /停止|取消|停下|暂停|退出|关闭|撤回|算了|先停|先别|先不|不改了|不动了|改口|改为做|不做了|先等等|改方向|换话题|换话头|改主意|还是别|改做|改成做|换个|换方向|而是|不是|协作|插件|(?:^|[，。！,;；])停(?:[，。！,;；]|$)|只问|先问|只想知道|只说说|只解释|只讨论|只分析|只看看|教我|怎么|如何|建议|是否|能否|要不要|可不可以|[?？吗呢]|假设|假如|如果|要是|也许|可能|大概|不确定|不清楚|还没决定|暂时别|等确认|或许|没定|未定|待定|待确认|没确认|再决定|考虑|犹豫|重写|重做|重排全文|重新写|另写|重拟|改写全文|全文改写|整篇改写|全篇改写|整稿改写|整段改写|整体润色|全文润色|整体改写|通篇|全面|全部改/u
const rest = /(?:其余|其餘|其他|其它|剩下|余下|别处|别的|之外|以外|未提及|没提到|未指定|其余各处)[^，。,；;！!]{0,14}(?:不变|不动|不改|不碰|保留|照旧|原样|照抄|别动|别改|别碰|不要动|不要改|勿动|勿改|保持|不许动|一个字也别)|(?:保留|别改|别动|不要改|不要动|不动|不改|保持|勿动)(?:其余|其他|其它|剩下|余下|别处|别的)|一字(?:都|也)?(?:别动|不动|不改|别改)|原封不动/u
const edit = /替换|换成|换为|改成|改为|改到|改回|更正|纠正|修正|修订|修复|改正|校正|修掉|对调|互换|调换|交换|挪到|移到|移至|调到|放到|放在|提到最前|提前到|调整[^，。,；;]{0,12}顺序|(?:只|仅|请|帮我|替我|给我|直接|^)(?:需要|要|需|用|能|可以|允许|帮我|把[^，。,；;]{1,16})?(?:改|修|换|调|挪|删|加|动|补|插入|移动|调整|修改|更新|删除|增补)/u

export function guidance(message) {
  if (message?.role !== 'user' || message.source?.kind !== 'user') return
  const parts = message.content
  if (!Array.isArray(parts) || parts.length !== 1 || parts[0]?.type !== 'text') return
  const raw = parts[0].text
  if (typeof raw !== 'string' || raw.length > 1024 || /[\r\n]/u.test(raw)) return
  // Quoted operands are opaque. A quoted request alone supplies neither signal.
  const text = raw.replace(/\s+/gu, '').replace(quoted, '□')
  if (reported.test(text) || veto.test(text) || !rest.test(text)) return
  // Keep prohibitions about the rest from counting as positive edit requests.
  const action = text.replace(rest, '，')
  if (/(?:别|不许|不要|不必|不准|不用|不|勿|无需)(?:你|帮我|给我|替我|直接|再|去|把[^，。,；;]{1,16}){0,2}(?:改|动|修|删|替换|调整|调换|交换|对调|换|挪|移|更正|纠正|帮我)/u.test(action)) return
  if (edit.test(action)) return instruction
}
