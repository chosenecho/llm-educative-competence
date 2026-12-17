import base64, json, urllib.request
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


docs = call("list")["documents"]
d = next(x for x in docs if x["path"] == "reading-scan-demo.pdf")
v = call("visual_pages", id=d["id"], pages=[1, 2, 3])
assert (
    v["total"] == 3
    and [p["page"] for p in v["pages"]] == [1, 2, 3]
    and all(p["data"] for p in v["pages"])
)
print(
    json.dumps(
        {
            "id": d["id"],
            "path": d["path"],
            "version": d["version"],
            "pages": [{"page": p["page"], "bytes": len(p["data"])} for p in v["pages"]],
        }
    )
)
