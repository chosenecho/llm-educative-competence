import json, time, os

try:
    import resource
except ImportError:
    resource = None
from pathlib import Path
import pymupdf
import rapidocr_onnxruntime
from rapidocr_onnxruntime import RapidOCR

p = Path(rapidocr_onnxruntime.__file__).parent
start = time.perf_counter()
ocr = RapidOCR(intra_op_num_threads=2, inter_op_num_threads=1)
init = time.perf_counter() - start
doc = pymupdf.open()
page = doc.new_page(width=600, height=400)
page.insert_text((30, 70), "A bridge changes where people meet.", fontsize=20)
page.insert_text(
    (30, 120), "文学与历史：桥改变了人们相遇的方式。", fontname="china-s", fontsize=20
)
raw = page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).tobytes("png")
runs = []
for _ in range(2):
    start = time.perf_counter()
    result, _ = ocr(raw)
    runs.append(round(time.perf_counter() - start, 3))
text = "\n".join(line[1] for line in result or [])
assert "bridge" in text.lower() and "历史" in text, text
venv = Path(os.sys.prefix)
print(
    json.dumps(
        {
            "passed": True,
            "text": text,
            "initSeconds": round(init, 3),
            "pageSeconds": runs,
            "peakRSSMiB": round(
                resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024, 1
            )
            if resource
            else None,
            "modelsMiB": round(
                sum(x.stat().st_size for x in p.rglob("*.onnx")) / 2**20, 2
            ),
            "venvMiB": round(
                sum(x.stat().st_size for x in venv.rglob("*") if x.is_file()) / 2**20, 1
            ),
        },
        ensure_ascii=False,
    )
)
