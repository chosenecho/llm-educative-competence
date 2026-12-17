import json,unicodedata
from pathlib import Path
p=Path(__file__).parent
ground=json.loads((p/"ground.json").read_text(encoding="utf8"))
# Use unambiguous continuous paragraphs for transcription. No OCR output used.
ground[2]=[120,"脱下衣服的时候，他听得外面很热闹，阿Ｑ生平本来最爱看热闹，便即寻声走出去了。寻声渐渐的寻到赵太爷的内院里，虽然在昏黄中，却辨得出许多人，赵府一家连两日不吃饭的太太也在内，还有间壁的邹七嫂，真正本家的赵白眼，赵司晨。"]
ground.extend([(40,"老栓听得儿子不再说话，料他安心睡了，便出了门，走到街上。街上黑沉沉的一无所有，只有一条灰白的路，看得分明。灯光照着他的两脚，一前一后的走。有时也遇到几只狗，可是一只也没有叫。"),(80,"七斤和他的女人没有读过书，不很懂得这古典的奥妙，但觉得有学问的七爷这么说，事情自然非常重大，无可挽回，便仿佛受了死刑宣告似的，耳朵里嗡的一声，再也说不出一句话。"),(170,"莲花白竟赊来了，他喝了两杯，青白色的脸上泛了红，吃完饭，又颇有些高兴了。他点上一枝大号哈德门香烟，从桌上抓起一本尝试集来，躺在床上就要看。"),(200,"总之，是完了。到下午，我的朋友都去了，戏已经开场了，我似乎听到锣鼓的声音，而且知道他们在戏台下买豆浆喝。")])
(p/"references.json").write_text(json.dumps(ground,ensure_ascii=False,indent=2),encoding="utf8")
if not (p/"result.json").exists():print("References saved before OCR inspection");raise SystemExit()
d=json.loads((p/"result.json").read_text(encoding="utf8"));texts={x["page"]:x["text"] for x in d["pageTexts"]}
def clean(s):return "".join(c for c in unicodedata.normalize("NFKC",s).casefold() if c.isalnum())
def distance(a,b):
 prev=[0]*(len(b)+1)
 for i,x in enumerate(a,1):
  cur=[i]
  for j,y in enumerate(b,1):cur.append(min(cur[-1]+1,prev[j]+1,prev[j-1]+(x!=y)))
  prev=cur
 return min(prev)
checks=[]
for n,ref in ground:
 a=clean(ref);dist=distance(a,clean(texts[n]));checks.append(dict(page=n,reference=ref,characters=len(a),editDistance=dist,CER=dist/len(a)))
report=dict(checks=checks,characters=sum(x["characters"] for x in checks),errors=sum(x["editDistance"] for x in checks));report["CER"]=report["errors"]/report["characters"]
(p/"quality.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8");print(json.dumps(report,ensure_ascii=False,indent=2))
for n in texts:(p/("ocr-page-%s.txt"%n)).write_text(texts[n],encoding="utf8")
