"""Default offline. Each worker runs one ordered pair at a time."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "h1_choice"))
from study import infer, messages, payload, LABEL, ROOT, require

OUT = ROOT / "results/h1/imagination"
PIN = "33e1adc8bc1447e8b734f66c2215ae9767708c2edd200c392516127096327be9"
raw = (HERE / "plan.json").read_text(encoding="utf8")
require(hashlib.sha256(raw.encode()).hexdigest() == PIN, "plan drift")
cfg = json.loads(raw)


def pairs():
    first = {}
    for i, (key, turns, _) in enumerate(cfg["cards"]):
        pair = []
        for arm in ("plain", "note"):
            msgs = messages(turns, cfg["system"])
            if arm == "note":
                msgs.append(dict(role="user", content=cfg["note"]))
            req = payload(msgs)
            require(req == dict(model="auto/deepseek-v4.1-flash", messages=msgs,
                                temperature=0, stream=False, max_tokens=2048), "request drift")
            pair.append((key + "-" + arm, req))
        first[key] = pair[::-1] if i % 2 else pair
        yield first[key]
    for key in cfg["repeat"]:
        yield [("repeat-" + name, req) for name, req in reversed(first[key])]


def run_pair(pair):
    rows = []
    for job in pair:
        row = infer(job)
        if re.search(r"</?(?:think|analysis|reasoning)\b", row.get("answer") or "", re.I):
            row.pop("answer")
            row["error"] = "filtered"
        rows.append(row)
        print(job[0], row.get("model"), row.get("finish"), flush=True)
    return rows


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    path = args.out / "calls.jsonl"
    jobs = list(pairs())
    require(len(jobs) == 10 and len({key for pair in jobs for key, _ in pair}) == 20, "count")
    if args.run:
        args.out.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf8") as f, ThreadPoolExecutor(max_workers=2) as pool:
            for batch in (jobs[:8], jobs[8:]):
                for rows in pool.map(run_pair, batch):
                    for row in rows:
                        print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
    lines = path.read_text(encoding="utf8").splitlines()
    rows = {}
    for (key, req), line in zip([j for pair in jobs for j in pair], lines, strict=True):
        row = json.loads(line)
        require(row["id"] == key and row["request"] == req and row["status"] == 200, key)
        require(row["model"] == LABEL and row["finish"] == "stop" and row["answer"].strip(), key)
        u = row["usage"]
        require(u["total_tokens"] == u["prompt_tokens"] + u["completion_tokens"], key)
        rows[key] = row
    print("PASS", len(rows), LABEL, "stop")
    for arm in ("plain", "note"):
        print(arm, "first eight inputs", sum(r["usage"]["prompt_tokens"] for k,r in rows.items()
                                             if k.endswith(arm) and not k.startswith("repeat-")))


if __name__ == "__main__":
    main()
