export function validate(doc){
 if(doc?.crs!=='GCJ-02'||!Array.isArray(doc.places)||doc.places.length>100)throw Error('地图格式无效或超过 100 个地点')
 return {crs:doc.crs,places:doc.places.map(({name,address,lng,lat,note})=>{
  if(![name,address,note].every(v=>typeof v==='string'&&v.length<=1000)||!name||!Number.isFinite(lng)||!Number.isFinite(lat)||Math.abs(lng)>180||Math.abs(lat)>90)throw Error('地点无效')
  return {name,address,lng,lat,note}
 })}
}
const maxBytes=512*1024
function target(ctx,scope,path){if(!scope||typeof path!=='string'||/^[\\/]|:/.test(path)||!path.toLowerCase().endsWith('.map.json')||path.replaceAll(String.fromCharCode(92),'/').split('/').includes('..')||[...path].some(c=>c.charCodeAt(0)<32))throw Error('请指定工作区内的 .map.json 文件');return ctx.fs.resolve(path,{cwd:scope.workspaceRoot})}

async function resolveFile(ctx,sid,path){
 const scope=await ctx.workspaceFiles.scopeOf(sid)
 const file=await target(ctx,scope,path),root=await ctx.fs.resolve(scope.workspaceRoot)
 if(!await ctx.fs.contains(root,file))throw Error('文件必须位于当前工作区')
 return file
}
export async function readPlaces(ctx,sid,path){
 const file=await resolveFile(ctx,sid,path),stat=await ctx.fs.stat(file)
 if(stat.type!=='file'||stat.version==null)throw Error('无法读取此文件')
 if(stat.size>maxBytes)throw Error('地图 文件超过 512 KiB')
 const bytes=await ctx.fs.readBytes(file,undefined,maxBytes)
 const after=await ctx.fs.stat(file)
 if(after.type!=='file'||after.version!==stat.version||bytes.byteLength!==stat.size)throw Error('文件读取时已变化，请重新打开')
 const text=new TextDecoder('utf-8',{fatal:true}).decode(bytes)
 return {document:validate(JSON.parse(text)),version:stat.version,path}
}
export async function writePlaces(ctx,sid,path,doc,version){
 const file=await resolveFile(ctx,sid,path)
 const text=JSON.stringify(validate(doc),null,2)
 if(Buffer.byteLength(text)>maxBytes)throw Error('地图 文件超过 512 KiB')
 const exists=await ctx.fs.stat(file).catch(e=>{if(e.code!=='FS_NOT_FOUND')throw e})
 const replace=version!=null&&version!==''
 if(replace){
  if(exists?.type!=='file'||exists.version!==version)throw Error('文件版本已变化，请重新打开，未覆盖')
 }else if(exists)throw Error('文件已存在，未覆盖')
 const policyService=ctx.get?.('sandboxPolicy')
 const session=policyService ? ctx.sessions.get(sid) : undefined
 if(policyService && !session)throw Error('会话不可用')
 const policy=policyService?.resolve({session})
 const saved=await ctx.fs.writeText(file,text,replace?{kind:'replaceIfVersion',version}:{kind:'createIfAbsent'},undefined,policy)
 return {version:saved.version,path}
}


