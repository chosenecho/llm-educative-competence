import json,pymupdf
from pathlib import Path
p=Path(__file__).parent
# Transcribed from original page images before reading OCR output.
ground=[(60,"单四嫂子早睡着了，老拱们也走了，咸亨也关上门了。这时的鲁镇，便完全落在寂静里。只有那暗夜为想变成明天，却仍在这寂静里奔波；另有几条狗，也躲在暗地里呜呜的叫。"),(90,"我于是日日盼望新年，新年到，闰土也就到了。好容易到了年末，有一日，母亲告诉我，闰土来了，我便飞跑的去看。他正在厨房里，紫色的圆脸，头戴一顶小毡帽，颈上套一个明晃晃的银项圈"),(120,"阿Ｑ并入春来场，一个人站着，还觉得指头痛，还记得忘八蛋，因为这话是未庄的乡下人从来不用，专是见过官府的阔人用的，所以格外怕，而且象也格外深。但这时，他那女的思想却也没有了。"),(150,"这些眼睛们似乎连成一气，已经在那里咬他的灵魂。救命……然而阿Ｑ没有说。他早就两眼发黑，耳朵里嗡的一声，觉得全身仿佛微尘似的迸散了。") ]
(p/"ground.json").write_text(json.dumps(ground,ensure_ascii=False,indent=2),encoding="utf8")
d=pymupdf.open(p/"nahan-1976.pdf")
for n in [40,80,170,200]: d[n-1].get_pixmap(matrix=pymupdf.Matrix(1.5,1.5)).save(p/("page-%s.png"%n))
