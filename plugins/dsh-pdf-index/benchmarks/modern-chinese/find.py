import requests,json
s=requests.Session();s.trust_env=False
for query in ["title:(呐喊) AND mediatype:texts", "title:(朝花夕拾) AND mediatype:texts", "title:(乡土中国) AND mediatype:texts"]:
 r=s.get("https://archive.org/advancedsearch.php",params={"q":query,"output":"json","rows":12,"fl[]":["identifier","title","year"]},timeout=60);print(query,r.text[:6500])
