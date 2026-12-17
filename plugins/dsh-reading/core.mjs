export function pagesFor(args,view,total) {
 const pages=args.pages ?? (args.page!==undefined?[args.page]:[view.page+(args.relative??0)])
 if(!Array.isArray(pages)||!pages.length||pages.length>4||pages.some(p=>!Number.isInteger(p)||p<1||p>total)) throw Error('请指定有效页码，每次最多 4 页。')
 return [...new Set(pages)].sort((a,b)=>a-b)
}
export async function readPDF(ctx,sessionId,path) {
 const scope=await ctx.workspaceFiles.scopeOf(sessionId)
 if(!scope||typeof path!=='string'||!path.toLowerCase().endsWith('.pdf')||path.replaceAll(String.fromCharCode(92),'/').split('/').includes('..')||[...path].some(c=>c.charCodeAt(0)<32)) throw Error('请选择当前工作区内的 PDF。')
 const root=await ctx.fs.resolve(scope.workspaceRoot),file=await ctx.fs.resolve(path,{cwd:scope.workspaceRoot})
 if(!ctx.fs.contains(root,file)) throw Error('PDF 必须位于当前工作区。')
 const stat=await ctx.fs.stat(file)
 if(!stat) throw Error('找不到 PDF，请检查工作区路径。'); if(stat.type!=='file'||stat.size>64*1024*1024) throw Error('体验版支持不超过 64 MiB 的 PDF。')
 const bytes=await ctx.fs.readBytes(file,undefined,64*1024*1024)
 if(!Buffer.from(bytes).subarray(0,1024).includes(Buffer.from('%PDF-'))||(await ctx.fs.stat(file))?.version!==stat.version) throw Error('PDF 无效或读取时已变化。')
 return {data:Buffer.from(bytes).toString('base64'),version:stat.version}
}
