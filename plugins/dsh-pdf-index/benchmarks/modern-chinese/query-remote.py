import json,time,urllib.request,base64
from pathlib import Path
cfg=json.loads(Path("/opt/ka-dsh-lab/home/lab/.dsh/profiles/web/pdf-index-service.json").read_text())
d=json.loads(Path("/mnt/d/Compute/pdf-modern-book-result.json").read_text());ns=d["namespace"];doc=d["document"]["id"]
cases=[(60,"寂静","找一下那个女人睡着后小镇彻底安静下来还有狗叫的段落","单四嫂子 鲁镇 寂静"),(90,"银项圈","那个过年前来家里脖子戴着银圈的小孩在哪里出场","闰土 银项圈 新年"),(120,"指头痛","找一下阿Q和别人闹完手指还疼的地方","阿Ｑ 指头痛"),(150,"眼睛","他觉得旁观的人好像要把自己的灵魂吃掉那段在哪里","眼睛 咬 灵魂"),(80,"辫子","村里人为剪掉头发后的政治后果担惊受怕的那段","七斤 辫子 皇帝"),(200,"社戏","小时候想去邻村看演出却找不到船的那段","社戏 赵庄 船") ]
def call(action,**kw):
 req=urllib.request.Request("http://127.0.0.1:18959/api",json.dumps(dict(namespace=ns,action=action,id=doc,**kw)).encode(),{"Authorization":"Bearer "+cfg["token"],"Content-Type":"application/json"});t=time.perf_counter();v=json.load(urllib.request.urlopen(req,timeout=60));return v,round((time.perf_counter()-t)*1000,2)
results=[]
for n,exact,fuzzy,rewritten in cases:
 for kind,q in [("keyword",exact),("natural",fuzzy),("rewritten",rewritten)]:
  v,t=call("query",query=q);pages=[x["page"] for x in v["candidates"]];results.append(dict(kind=kind,query=q,expectedPage=n,latencyMs=t,pages=pages,rank=pages.index(n)+1 if n in pages else None,candidates=v["candidates"]))
for q in ["量子计算机如何纠正量子比特错误","不存在的測試詞彙甲乙丙","银项圈","銀項圈"]:
 v,t=call("query",query=q);results.append(dict(kind="control",query=q,latencyMs=t,pages=[x["page"] for x in v["candidates"]]))
v,t=call("pages",pages=[60,90,150,200]);images=[]
for page in v["pages"]:
 raw=base64.b64decode(page["data"]);assert raw[:2]==b"\xff\xd8";images.append(dict(page=page["page"],bytes=len(raw)))
out=dict(queries=results,visual=dict(latencyMs=t,pages=images))
Path("/mnt/d/Compute/pdf-modern-queries.json").write_text(json.dumps(out,ensure_ascii=False,indent=2));print(json.dumps([{k:v for k,v in r.items() if k!="candidates"} for r in results],ensure_ascii=False,indent=2))
