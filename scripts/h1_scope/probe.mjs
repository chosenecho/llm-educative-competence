// Post-freeze diagnostics only. Keep misses and false positives visible.
import { guidance } from './policy.mjs'

for (const [expected, text] of [
  [true, '把夜场改成午场，别处不要改动。'],
  [true, '把开场白放到最后，另两段逐字照搬。'],
  [false, '小王说把周一改成周二，其他不变。'],
  [false, '只改时间，其他不变，等我确定了再动。']
]) {
  const actual = !!guidance({role:'user', source:{kind:'user'}, content:[{type:'text', text}]})
  console.log(JSON.stringify({expected, actual, text}))
}
