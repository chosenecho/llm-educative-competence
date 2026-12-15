// Single-turn Chinese text. No history, state, dependencies or model calls.
export const instruction = '[collab:turn] 仅本轮：请把每个成品直接写在本条回复里，读者不用另做动作或切换工具。'

// A refusal to learn is neither a request for a lesson nor permission to
// produce anything. Remove only the narrowly negated span before testing
// for a separate, positive request. Leave adjacent clauses intact.
const noLesson = /(?:请)?(?:别|不要|不用|无需|不想|不必|不需要|不打算)(?:再)?(?:教我(?:如何|怎么|怎样)?(?:写作|创作|写|做|操作)?|(?:让|叫|要求)?我?(?:自己|亲自|亲手)?(?:练习|练手|动手|操作|参与|实操)|(?:给我|讲解?|说|解释|提供)?(?:步骤|教程|教学|方法|做法|技巧|原理|练习题)|讲解|解释|提问|追问)/gu

const lesson = /教我|教教|教学|教程|步骤|练习|练手|实操|跟着做|动手做|自己(?:来|动手|试|学|写|画|编|练|做|操作|参与|创作)|亲(?:手|自)|我来(?:写|做|试|编|画|练)|怎么(?:写|做|编|练|操作|创作)|如何|指导|带我|让我(?:试|写|做|练|参与)|给我出题|讲讲|讲解|解释|分析|拆解|评价|点评|建议|攻略|方法|技巧|做法|原理|过程|思路|说明书|操作指南/u
const question = /只问|先问|问我|提问|只想知道|只想聊|聊聊|能否|是否|可不可以|为什么|[?？]|[吗呢]$/u
const viewing = /只(?:想|要|能|需|用|打算|愿意|想要|想自己)?(?:静静地?|坐着|在这里|在这儿|用眼睛|用手机|用文字|在聊天里|直接|安静地)?(?:看|读|阅读|欣赏|围观|当观众|做观众|当读者)|(?:这里|这儿|本条|聊天里|屏幕上|窗口里)(?:就能|能|可以)?直接(?:看|读|欣赏)|(?:写|编|做|创作|展示|演)[^，。；！,;!]{0,22}给我(?:看|读)|(?:我想|让我|我来)(?:当|做)(?:个|一名)?(?:观众|读者)|(?:不想|不便|不方便|没法|不能|无法|不用)(?:自己)?(?:动手|操作|参与|互动|打字|创作)|(?:看|读)(?:一看|一读|看|读)?就(?:好|行|够)/u
const delegate = /(?:请(?:你)?|帮我|替我|给我|来给我|由你|你来|麻烦你|你|直接|当场|现在|就)(?:在这里|在这儿|直接|现在|帮我|替我|给我|现场|当场|来){0,3}(?:写|编|做|给|示范|展示|代拟|生成|创作|演|呈现|设计|画|作|来一|来两)|(?:给我|请给|来|给)(?:个|一|两|二|三|几|\d)|(?:写|编|做|演)(?:一|两|个|几|\d)[^，。；！,;!]{0,18}给我看/u
const artifact = /小样|样例|成品|体验|示范|短文|故事|小说|诗|剧场|短剧|小剧|剧本|作品|对白|对话|片段|场景|小品|书签|明信片|微型展|文字展|文字画|小展|散文|寓言|童话|谜面|小段|段子|独白|小景|画面|小曲|歌词|漫画|短篇|小戏|小调|短句|对联|俳句|两段文字/u

export function guidance(message) {
  if (message?.role !== 'user' || message.source?.kind !== 'user') return
  const parts = message.content
  if (!Array.isArray(parts) || parts.length !== 1 || parts[0]?.type !== 'text') return
  const raw = parts[0].text
  if (typeof raw !== 'string' || raw.length > 1024 || /[\r\n]/u.test(raw)) return
  const text = raw.trim().replace(/[ \t　]+/gu, '')
  if (!text || /[“”「」『』‘’"'\x60<>]|^\/|翻译|转述|引用|复述|原文|这句话|这段话|(?:他|她|同事|朋友|别人|有人|对方|老师|用户|原话)(?:说|问|写|要求|想|只想)|提示词|假设|假如|如果|要是|比如|举例|转发|照抄|改写|润色|校对/u.test(text)) return
  if (/停止|取消|停下|暂停|关闭|退出|撤回|算了|先停|别再|不要再|不用再|普通聊天|协作|插件|介入|先别|先不|改口|改主意|改成|改为|换成|还是算|不再|而是|不是|(?:^|[。！!，,])停(?:[。！!，,]|$)/u.test(text)) return
  if (/(?:别|不要|不用|不想|无需|不必|不许|不能|拒绝|不需要|不方便|不打算|不愿)(?:你|再|给我|替我|帮我|直接|马上|在这里|代|让你|看你){0,5}(?:给|写|编|做|代拟|创作|生成|提供|展示|示范|样例|小样|成品|看|读|欣赏|演)|别帮|不要帮|不用帮|不代写|不要.*成品/u.test(text)) return
  // Do not treat an administrative draft about a story or a show as the work.
  if (/公告|通知|邀请函|邀请信|邮件|排班|合同|简历|会议纪要|工作汇报|采购|报价|广告文案|免责声明/u.test(text)) return
  const positive = text.replace(noLesson, '，')
  if (/想学|再学|我(?:要|想|也|会)?(?:接着|再|自己|来)(?:填|补|续|试|改|参与|动手)|(?:一起|共同|轮流)(?:写|创作|编|完成)|留白给我|轮到我|我再写|让我接|只提问|不要了|别写了|不看了|改天再|先等等|等等，|不用代写|不要代写/u.test(positive)) return
  if (lesson.test(positive) || question.test(positive)) return
  if (viewing.test(text) && delegate.test(positive) && artifact.test(positive)) return instruction
}
