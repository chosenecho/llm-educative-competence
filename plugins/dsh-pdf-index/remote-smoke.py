import base64, json, time, urllib.request, urllib.error
from pathlib import Path

cfg = json.loads(
    Path(
        "/opt/ka-dsh-lab/home/lab/.dsh/profiles/web/pdf-index-service.json"
    ).read_text()
)


def call(action, **kw):
    req = urllib.request.Request(
        "http://127.0.0.1:18959/api",
        json.dumps(dict(namespace="e" * 64, action=action, **kw)).encode(),
        {"Authorization": "Bearer " + cfg["token"], "Content-Type": "application/json"},
    )
    return json.load(urllib.request.urlopen(req))


for name in ["reading-demo.pdf", "reading-scan-demo.pdf"]:
    raw = (Path("/opt/ka-dsh-lab/work") / name).read_bytes()
    d = call(
        "ingest", path=name, version="smoke-v1", data=base64.b64encode(raw).decode()
    )["document"]
    for _ in range(1000):
        d = call("status", id=d["id"])["document"]
        if d["status"] != "processing":
            break
        time.sleep(0.05)
    assert d["status"] == "ready", d
    hits = call("query", id=d["id"], query="bridge")["candidates"]
    if "scan" in name:
        assert any(h["page"] == 2 and h["source"] == "ocr" for h in hits), hits
        assert d["ocrPages"] == [1, 2, 3] and len(d["imagePages"]) == 3, d
        pages = call("pages", id=d["id"], pages=[1, 2, 3])["pages"]
        assert all(
            base64.b64decode(p["data"]).startswith(bytes([255, 216])) for p in pages
        )
    else:
        assert any(h["page"] == 2 for h in hits)
    print(name, "ready", d["total"], "pages", "PASS")
try:
    urllib.request.urlopen(urllib.request.Request("http://127.0.0.1:18959/api", b"{}"))
    raise AssertionError("unauthenticated allowed")
except urllib.error.HTTPError as e:
    assert e.code == 403
print("Authentication PASS")
