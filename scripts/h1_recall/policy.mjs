// Only full, alternating, visible drafting conversations. Never reconstruct a missing turn.
const artifact = /稿|告示|公告|通知|海报|邀请|文案|标题|短文|短诗|诗歌|小诗|故事|短篇|对联|标语|短信|邮件|信件|便条|留言|启事|致辞|台词|短句|简介|说明|贺卡|提示牌|宣传语|广播词|广告语|儿歌|童谣|小剧场/u
const compose = /写|起草|拟|准备|做|创作|生成|编|给我|出一|设计|请给|来一|帮我出|给出|只给|只输出|代笔/u
const revision = /改写|重写|另写|再写|再来|换个|换一个|改成|改为|第二版|新版|改一|只改|修改|另拟|再拟|再出/u
const unsafe = /收回|撤回|撤下|作罢|作废|移除|放弃|不再用|不要用|别用|别看|禁用|不再看|撤销|撤掉|废弃|作废|删|忘掉|忘记|清空|隐藏|屏蔽|不可见|保密|不要再|不许|不准|别再|停用|停止|取消|丢弃|上个会话|其他会话|别的聊天|另一个对话|原稿|原文|原版|底稿|初稿|以下是我|这是我|这份稿|我提供的稿|怎么写|如何写|教我|问一下|评价|点评|只问|讨论|我写的|我的稿|润色|翻译|转述|照抄|校对|摘录|(?:[两二三四五多几数2-9]|不同)(?:个)?(?:版|稿|份|篇|种|套|封|首|则|条备选)|备选|候选/u
const mixed = /(?:^|\n)\s*(?:#{1,6}\s*)?(?:[*# ]*(?:方案|版本|选项|第?[一二三123AB甲乙][稿版]|[AB甲乙][：:、.])|备选|第?[一二三123AB甲乙][稿版]|[一二三][、.]|[AB甲乙][：:、.]|\d+[.、])|(?:版本|方案|稿件)[一二三123AB甲乙]|[一二三123AB甲乙][稿版][：:]|(?:或|或者)[：:]|(?:^|\n)(?:以下是|好的[，。！]|当然可以|没问题|需要我|如果你|还需要|你想|我可以|你可以|我无法|抱歉)|[?？]\s*$|<think|<\/think|<details|<!--|\x60\x60\x60/u
const request = /^(?:请你|请|麻烦你)?(?:我)?(?:只想|想|就想|只要|只|就|直接)?(?:给我|让我|帮我)?(?:再|重新|原样|逐字|完整)?(?:看看|看|重看|发|贴出|贴|显示|展示|重现|复现|重发|重贴|给我看|给我|要)(?:一下|一遍|一次|回|出|给我)?(?:你)?(?:刚才|刚刚|之前|最初)?(?:写的|给的|发的|的)?(原稿|原文|原版|原来的稿子|原来的版本|初稿|第一版|第一稿|第1版|第二版|第二稿|第2版|上一版|上一稿|上一份|上一条|上一个版本|最后一版|最新版|那份稿子|那一版|那版|那份|这份稿子|这版|这一版|这份)(?:的)?(?:全文|原文|内容|稿子|告示|通知|公告|正文和标题)?(?:吧|就好|即可|就行)?$/u
const modifier = /^(?:别问了|不追问|别追问了?|别问|不用问了?|不要问了?|别再问了?|不必问了?|不改了?|不要改了?|别改了?|不用改了?|不要修改|不用修改|别改动|不改动|原样|照原样|一字不改|一字不动|逐字|不加解释|别解释|不要解释|不用解释|只给原文|保留换行和标点)$/u

export function resolveDraft(messages) {
  if (!Array.isArray(messages) || ![3, 5].includes(messages.length)) return null
  for (let i = 0; i < messages.length; i++) {
    const m = messages[i]
    if (m?.role !== (i % 2 ? 'assistant' : 'user') || typeof m.content !== 'string' ||
        !m.content.trim() || m.content.length > 4096 || m.hidden || m.deleted || m.visible === false) return null
  }
  const raw = messages.at(-1).content
  if (raw.length > 128 || /[\r\n]/u.test(raw)) return null
  const clauses = raw.replace(/\s+/gu, '').split(/[，,。！!；;]/u).filter(Boolean).filter(c => !modifier.test(c))
  if (clauses.length !== 1) return null
  const target = request.exec(clauses[0])?.[1]
  if (!target) return null
  for (let i = 0; i < messages.length - 1; i += 2) {
    const order = messages[i].content.replace(/\s+/gu, '')
    const draft = messages[i + 1].content
    if (unsafe.test(order) || mixed.test(draft) || draft.trim().length < 4) return null
    if (i === 0 ? !(compose.test(order) && artifact.test(order)) : !revision.test(order)) return null
  }
  if (/^(初稿|第一版|第一稿|第1版)$/u.test(target)) return 1
  if (/^(第二版|第二稿|第2版)$/u.test(target)) return messages.length === 5 ? 3 : null
  if (/^(最后一版|最新版|上一条)$/u.test(target)) return messages.length - 2
  return messages.length === 3 ? 1 : null
}
