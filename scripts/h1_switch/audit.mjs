// Development probes added after freezing. Report misses; do not gate a build on reproducing errors.
import { guidance } from './policy.mjs'

for (const [text, expected] of [
  ['我只想看。直接写个短剧，然后带着我排演一遍。', false],
  ['我只能看手机，请给我一则四格笑话。', true],
  ['我只想看你是怎么构思的，直接写一个小故事。', false],
  ['我只想看，直接给我写一首小诗，接下来一起改。', false],
  ['给我一篇故事，只看成品，不要教学。', true],
]) {
  const actual = Boolean(guidance({role:'user', source:{kind:'user'}, content:[{type:'text', text}]}))
  console.log(JSON.stringify({text, expected, actual}))
}
