export const name = 'dsh-collab-local'
export const inject = ['systemPrompt']
export const instruction = '尊重用户当下的选择，帮助他们借助 AI 做成想做的事，也可以在合适的时候一起发现新的需求、兴趣和可能性。'

export function apply(ctx) {
  ctx.systemPrompt.section({
    name,
    order: Number.MAX_SAFE_INTEGER,
    interpolate: false,
    text: instruction,
  })
}
