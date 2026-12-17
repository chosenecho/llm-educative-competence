import base64, json, time, urllib.request
from pathlib import Path

cfg = json.loads(
    Path("/opt/ka-dsh-lab/home/lab/.dsh/profiles/web/library-service.json").read_text()
)


def call(a, **kw):
    req = urllib.request.Request(
        "http://127.0.0.1:18959/api",
        json.dumps(dict(namespace="e" * 64, action=a, **kw)).encode(),
        {"Authorization": "Bearer " + cfg["token"], "Content-Type": "application/json"},
    )
    return json.load(urllib.request.urlopen(req))


for name, q in [("reading-demo.pdf", "bridge"), ("reading-scan-demo.pdf", "bridge")]:
    raw = (Path("/opt/ka-dsh-lab/work") / name).read_bytes()
    r = call("import", path=name, version="v2", data=base64.b64encode(raw).decode())
    d = r["document"]
    for _ in range(50):
        d = call("status", id=d["id"])["document"]
        if d["status"] != "processing":
            break
        time.sleep(0.05)
    hit = call("search", id=d["id"], query=q)
    print(
        json.dumps(
            {
                "name": name,
                "status": d["status"],
                "total": d["total"],
                "completed": d["completed"],
                "failed": d["failedPages"],
                "hits": hit["candidates"],
            },
            ensure_ascii=False,
        )
    )
    assert d["status"] == "ready"
    assert (name.startswith("reading-demo") and hit["candidates"]) or (
        name.startswith("reading-scan") and not hit["candidates"]
    )
