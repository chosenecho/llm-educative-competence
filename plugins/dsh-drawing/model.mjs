const TYPES=new Set(['circle','rect','line','path','text'])
const LIMIT=10000
export function createDocument(){return {width:1200,height:800,objects:[],version:0}}
export function validateDocument(doc){
 if(!doc||!Number.isInteger(doc.width)||!Number.isInteger(doc.height)||doc.width<100||doc.height<100||doc.width>10000||doc.height>10000||!Array.isArray(doc.objects)||doc.objects.length>LIMIT) throw Error('画布数据无效')
 const ids=new Set()
 for(const o of doc.objects){
  if(!o||typeof o.id!=='string'||ids.has(o.id)||!TYPES.has(o.type))throw Error('对象标识或类型无效')
  if(o.transform!==undefined)throw Error('请用 tx 和 ty 表示位移')
  ids.add(o.id)
  if(!/^[\w-]{1,100}$/.test(o.id))throw Error('对象标识无效')
  if(![o.stroke,o.fill].every(v=>typeof v==='string'&&/^(none|#[a-f0-9]{3}|#[a-f0-9]{6})$/i.test(v)))throw Error('颜色无效')
  const required={circle:['x','y','r'],rect:['x','y','width','height'],line:['x','y','x2','y2'],path:[],text:['x','y']}[o.type]
  if(required.some(k=>!Number.isFinite(o[k])))throw Error('对象坐标或尺寸无效')
  if(['r','width','height','rx','fontSize'].some(k=>o[k]!==undefined&&(!Number.isFinite(o[k])||o[k]<0||o[k]>10000)))throw Error('对象尺寸无效')
  for(const k of ['x','y','width','height','r','x2','y2','tx','ty'])if(o[k]!==undefined&&(!Number.isFinite(o[k])||Math.abs(o[k])>1e6))throw Error('对象坐标无效')
  if(typeof o.stroke!=='string'||typeof o.fill!=='string'||!Number.isFinite(o.strokeWidth)||o.strokeWidth<0||o.strokeWidth>100)throw Error('对象样式无效')
  if(o.type==='path'&&(typeof o.d!=='string'||o.d.length>50000||!/^\s*[Mm]\s*[+\-.\d]/.test(o.d)||/[\v\f]/.test(o.d)||!/^[MmLlHhVvCcSsQqTtAaZz0-9eE+.,\s-]+$/.test(o.d)))throw Error('自由线条无效')
  if(o.type==='text'&&(typeof o.text!=='string'||o.text.length>10000||/[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff\ud800-\udfff]/u.test(o.text)))throw Error('文字对象无效')
 }
 return doc
}
const esc=s=>String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
export function toSVG(doc){validateDocument(doc);return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 '+doc.width+' '+doc.height+'" width="'+doc.width+'" height="'+doc.height+'">'+doc.objects.map(o=>{const a='transform="translate('+ (o.tx??0)+' '+(o.ty??0)+')" fill="'+esc(o.fill)+'" stroke="'+esc(o.stroke)+'" stroke-width="'+o.strokeWidth+'" stroke-linecap="round" stroke-linejoin="round"';if(o.type==='circle')return '<circle id="'+esc(o.id)+'" cx="'+o.x+'" cy="'+o.y+'" r="'+o.r+'" '+a+'/>';if(o.type==='rect')return '<rect id="'+esc(o.id)+'" x="'+o.x+'" y="'+o.y+'" width="'+o.width+'" height="'+o.height+'" rx="'+(o.rx??0)+'" '+a+'/>';if(o.type==='line')return '<line id="'+esc(o.id)+'" x1="'+o.x+'" y1="'+o.y+'" x2="'+o.x2+'" y2="'+o.y2+'" '+a+'/>';if(o.type==='path')return '<path id="'+esc(o.id)+'" d="'+esc(o.d)+'" '+a+'/>';return '<text id="'+esc(o.id)+'" x="'+o.x+'" y="'+o.y+'" font-size="'+(o.fontSize??28)+'" font-family="sans-serif" '+a+'>'+esc(o.text)+'</text>'}).join('')+'</svg>'}

// Only accept the flat, editable SVG subset. Never drop unsupported transforms or nested content.
const numeric=/^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/
function number(value){
 if(!numeric.test(value.trim())||!Number.isFinite(Number(value)))throw Error('SVG 数值无效')
 return Number(value)
}
function numbers(value){return value.trim().split(/\s*,\s*|\s+/).map(number)}
function offset(value){
 if(value===undefined)return [0,0]
 const match=/^translate\s*\(([^()]*)\)$/.exec(value.trim())
 if(!match)throw Error('仅支持 translate 位移')
 const parts=numbers(match[1])
 if(parts.length>2)throw Error('SVG 位移无效')
 return [parts[0],parts[1]??0]
}
const attrs={svg:'xmlns width height viewBox',circle:'cx cy r',rect:'x y width height rx',line:'x1 y1 x2 y2',path:'d',text:'x y font-size font-family'}
function parseAttrs(type,source){
 const allowed=attrs[type].split(' ')
 if(type!=='svg')allowed.push('id','transform','fill','stroke','stroke-width','stroke-linecap','stroke-linejoin')
 const out=Object.create(null),re=/\s+([\w-]+)\s*=\s*(?:"([^"<>]*)"|'([^'<>]*)')/y
 let at=0
 while(at<source.length){
  re.lastIndex=at
  const m=re.exec(source)
  if(!m){if(!source.slice(at).trim())break;throw Error('SVG 属性格式错误')}
  if(!allowed.includes(m[1])||m[1] in out)throw Error('SVG 属性重复或不受支持')
  const value=m[2]??m[3]
  if(/url\s*\(|&/i.test(value))throw Error('SVG 属性值无效')
  out[m[1]]=value
  at=re.lastIndex
 }
 return out
}
function decodeText(value){
 const entities={lt:'<',gt:'>',amp:'&',quot:'"',apos:"'"}
 if(/&(?!lt;|gt;|amp;|quot;|apos;)/.test(value))throw Error('SVG 文字实体无效')
 return value.replace(/&(lt|gt|amp|quot|apos);/g,(_,key)=>entities[key])
}
export function fromSVG(xml){
 if(typeof xml!=='string'||xml.length>5*1024*1024)throw Error('SVG 不受支持或过大')
 const root=/^\s*<svg\b([^<>]*)>([\s\S]*)<\/svg\s*>\s*$/.exec(xml)
 if(!root)throw Error('不是支持的 SVG 文件')
 const a=parseAttrs('svg',root[1]),doc=createDocument()
 if(a.xmlns!==undefined&&a.xmlns!=='http://www.w3.org/2000/svg')throw Error('SVG 命名空间无效')
 const vb=a.viewBox===undefined?null:numbers(a.viewBox)
 doc.width=a.width===undefined?vb?.[2]??doc.width:number(a.width)
 doc.height=a.height===undefined?vb?.[3]??doc.height:number(a.height)
 if(vb&&(vb.length!==4||vb[0]!==0||vb[1]!==0||vb[2]!==doc.width||vb[3]!==doc.height))throw Error('不支持此 SVG 视口')
 const body=root[2],tag=/\s*<(circle|rect|line|path|text)\b([^<>]*?)(?:\/>|>([^<]*)<\/\1\s*>)/y
 let at=0
 while(at<body.length){
  tag.lastIndex=at
  const m=tag.exec(body)
  if(!m){if(!body.slice(at).trim())break;throw Error('SVG 包含不受支持的内容')}
  at=tag.lastIndex
  const type=m[1],v=parseAttrs(type,m[2]),n=(key,fallback='0')=>number(v[key]??fallback)
  if(type!=='text'&&m[3]?.trim())throw Error('图形内容无效')
  const [tx,ty]=offset(v.transform)
  const o={type,tx,ty,id:v.id??'import-'+(doc.objects.length+1),stroke:v.stroke??'#222222',fill:v.fill??(type==='text'?'#222222':'none'),strokeWidth:n('stroke-width','3')}
  if(type==='circle')Object.assign(o,{x:n('cx'),y:n('cy'),r:n('r')})
  if(type==='rect')Object.assign(o,{x:n('x'),y:n('y'),width:n('width'),height:n('height'),rx:n('rx')})
  if(type==='line')Object.assign(o,{x:n('x1'),y:n('y1'),x2:n('x2'),y2:n('y2')})
  if(type==='path')o.d=v.d
  if(type==='text')Object.assign(o,{x:n('x'),y:n('y'),text:decodeText(m[3]??''),fontSize:n('font-size','28')})
  doc.objects.push(o)
  if(doc.objects.length>LIMIT)throw Error('对象过多')
 }
 return validateDocument(doc)
}
