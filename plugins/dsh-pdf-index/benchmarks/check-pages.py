import json,urllib.request,time,base64
cfg=json.load(open('/opt/ka-dsh-lab/home/lab/.dsh/profiles/web/pdf-index-service.json'))
body={'namespace':'a915478c6ba57b4b5da44c4e20feb93597f2476057cb4d27be8b59a0db263354','action':'pages','id':'1a36931a222e6d651be617eec8a0e65f','pages':[45,60,90,110]}
r=urllib.request.Request('http://127.0.0.1:18959/api',json.dumps(body).encode(),{'Authorization':'Bearer '+cfg['token'],'Content-Type':'application/json'})
t=time.perf_counter();v=json.load(urllib.request.urlopen(r,timeout=30));print(time.perf_counter()-t,[(x['page'],len(base64.b64decode(x['data']))) for x in v['pages']])
for pages in [[],[1,2,3,4,5],[0],[119]]:
 try:
  body['pages']=pages;r=urllib.request.Request('http://127.0.0.1:18959/api',json.dumps(body).encode(),{'Authorization':'Bearer '+cfg['token'],'Content-Type':'application/json'});print(pages,urllib.request.urlopen(r,timeout=10).status)
 except Exception as e: print(pages,type(e).__name__,str(e))
