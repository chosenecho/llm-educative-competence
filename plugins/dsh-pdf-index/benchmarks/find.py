import requests,json
s=requests.Session();s.trust_env=False
u='https://archive.org/advancedsearch.php'
r=s.get(u,params={'q':'title:(中國 AND 歷史) AND mediatype:texts AND year:[1900 TO 1940]','output':'json','rows':20,'fl[]':['identifier','title']},timeout=45);print(r.status_code);print(r.text[:5000])



