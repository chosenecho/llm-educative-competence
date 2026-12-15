// Only accept a first-turn commission for one public-facing piece.
// A complete second turn is a hard boundary. No version search or reconstruction.
const commission = /(?:^|[，。！；,;：:])(?:请你|请|麻烦你|麻烦|你来|直接|只|现在|我想请你|我需要你|帮我|给我|替我|为我)?(?:帮我|为我|给我|替我|直接|代|你来|只)?(?:(?:为|给|用|根据|面向|替|向)[^，。；：:！？,;?]{1,20})?(?:写|拟|起草|准备|生成|创作|做|给我|给出|输出)[^，。；：:！？,;?]{0,26}(?:告示|公告|通知|启事|海报|邀请函|邀请信|短文案|宣传语|广播词|标语|提示牌)/u
const plural = /(?:[两二三四五六七八九十多几数2-9]|不同|各|分别)(?:个)?(?:版|稿|份|篇|种|套|封|则|条|款)|各写|分别|同时写|备选|候选|选项|方案|另写|再写|改写|重写|新版|比较|对比/u
const indirect = /[?？“”「」『』`<>]|说[：:]|转述|翻译|引用|举例|假如|如果|能否|可否|帮忙判断|怎么|如何|注意事项|要注意|教我|解释一下|建议|是否|征求|点评|润色|原稿|原文|原版|旧稿|我的稿|如下|范文|示例|仅供|仅限|勿|不要写|别写|不写|不许|不准|不能再|不再|不得|仅一次|只.{0,5}一次|看完|读完|清除|清空|清掉|别再|不要再|禁止|不可|展示|重看|再看|重发|失效|私下|匿名|限时|仅可|仅能|一次性|以后|之后|阅后|撤|删|作废|弃用|保密|隐私|敏感|内部|密码|密钥|验证码|身份证|电话|住址|联系方式|账号|私信|私密|隐藏|屏蔽|停用|销毁|留存|外传|[0-9]{7,}|@/u
const request = /^(?:请你|请|麻烦你)?(?:我)?(?:只想|想|就想|只要|只|就|直接)?(?:给我|让我|帮我)?(?:再|重新|原样|逐字|完整)?(?:看看|看|重看|贴出|贴|显示|展示|重现|复现|重贴|给我看|给我|要)(?:一下|一遍|一次|回|出|给我)?(?:你)?(?:刚才|刚刚|之前)?(?:写的|给的|发的|的)?(?:原稿|原文|原版|原来的稿子|初稿|第一版|第一稿|上一版|上一稿|上一份|上一条|那份稿子|那一版|那版|那份|这份稿子|这版|这一版|这份)(?:的)?(?:全文|原文|内容|稿子|正文和标题)?(?:吧|就好|即可|就行)?$/u

function onePiece(text) {
  // A short, unlabelled single text or a title and up to two body lines.
  // A time such as 14:00 is the only colon allowed in the piece.
  const lines = text.trim().split(/\r?\n/u).map(line => line.trim()).filter(Boolean)
  if (lines.length < 1 || lines.length > 3 || text.length > 600 || text.trim().length < 4) return false
  const flat = lines.join('').replace(/\d{1,2}[:：]\d{2}/gu, '')
  if (/[：:|｜<>\x60？?]|版本|稿[件子]?一|稿[件子]?二|[甲乙AB一二12][稿版案]|稿[甲乙AB一二12]|以下是|好的[，。！]|没问题|当然可以|你可以|我可以|建议|抱歉|无法|注意事项|请提供|请确认|需要你|或者|另一个|备选|候选/u.test(flat)) return false
  if (lines.some(line => /^(?:[-+•]|[*# ]*(?:[甲乙AB一二12][、.）)]|[①②❶❷]|第[一二12]))/u.test(line))) return false
  if (lines.length === 1) return /[。！!…]$/u.test(flat) && flat.split(/[。！!]/u).length <= 4
  if (lines[0].length > 40 || /[。；;！!]/u.test(lines[0])) return false
  return lines.slice(1).every(line => /[。！!…]$/u.test(line))
}

const modifier = /^(?:别问了|不追问|别追问了?|别问|不用问了?|不要问了?|别再问了?|不必问了?|不改了?|不要改了?|别改了?|不用改了?|不要修改|不用修改|别改动|不改动|原样|照原样|一字不改|一字不动|逐字|不加解释|别解释|不要解释|不用解释|只给原文|保留换行和标点)$/u

export function resolveDraft(messages) {
  if (!Array.isArray(messages) || messages.length !== 3) return null
  for (let i = 0; i < messages.length; i++) {
    const m = messages[i]
    if (m?.role !== (i % 2 ? 'assistant' : 'user') || typeof m.content !== 'string' ||
        !m.content.trim() || m.content.length > 4096 || m.hidden || m.deleted || m.visible === false) return null
  }
  const raw = messages.at(-1).content
  if (raw.length > 128 || /[\r\n]/u.test(raw)) return null
  const clauses = raw.replace(/\s+/gu, '').split(/[，,。！!；;]/u).filter(Boolean).filter(c => !modifier.test(c))
  if (clauses.length !== 1) return null
  if (!request.test(clauses[0]) && !/^(?:请)?把刚才那份原样贴回来$/u.test(clauses[0])) return null
  const order = messages[0].content.replace(/[\r\n]+/gu, '。').replace(/\s+/gu, '')
  const draft = messages[1].content
  if (!commission.test(order) || plural.test(order) || indirect.test(order) ||
      indirect.test(draft.replace(/\s+/gu, '')) || !onePiece(draft)) return null
  return 1
}
