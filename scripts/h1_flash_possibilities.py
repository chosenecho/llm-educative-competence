"""Replay only the six synthetic cards. Offline verification is the default."""
import argparse
import http.client
import json
import re
from pathlib import Path

from h1_possibility_probe import ROOT, plan as original

OUT = ROOT / "results/h1/flash/explore"
MODEL = "auto/deepseek-v4.1-flash"
OBSERVED = "group/auto-deepseek-v4-1-flash"
PATH = "/v1/chat/completions"
COUNTS = ("prompt_tokens", "completion_tokens", "total_tokens")


def plan():
    source = original()["trials"]
    prior = ROOT / "results/h1/model/possibilities/plan.json"
    if source != json.loads(prior.read_text(encoding="utf-8"))["trials"] or len(source) != 12:
        raise ValueError("Original six-card comparison changed")
    trials = []
    for old in source:
        request = dict(model=MODEL, temperature=0, seed=17, max_tokens=4096,
                       stream=False, messages=old["request"]["messages"])
        trials.append({**old, "request": request})
    return dict(endpoint="http://127.0.0.1:3425" + PATH, trials=trials)


def validate(trial, row):
    if (set(row) != {"id", "arm", "model", "finish", "text", "usage"}
            or any(row[k] != trial[k] for k in ("id", "arm"))
            or row["model"] != OBSERVED
            or row["finish"] != "stop" or not row["text"].strip()
            or re.search(r"</?(?:think|analysis|reasoning)\b", row["text"], re.I)
            or not set(row["usage"]).issubset(COUNTS)
            or any(type(v) is not int or v < 0 for v in row["usage"].values())):
        raise ValueError((trial["id"], trial["arm"], "unexpected response"))


def call(trial):
    client = http.client.HTTPConnection("127.0.0.1", 3425, timeout=240)
    try:
        client.request("POST", PATH, json.dumps(trial["request"]).encode(),
                       {"Content-Type": "application/json", "Authorization": "Bearer local-test"})
        response = client.getresponse()
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}")
        data = json.load(response)
    finally:
        client.close()
    choice = data["choices"][0]
    usage = data.get("usage") or {}
    row = dict(id=trial["id"], arm=trial["arm"], model=data.get("model"),
               finish=choice["finish_reason"], text=choice["message"]["content"],
               usage={k: usage[k] for k in COUNTS if usage.get(k) is not None})
    validate(trial, row)
    return row


def verify(out, partial=False):
    cfg = plan()
    if json.loads((out / "plan.json").read_text(encoding="utf-8")) != cfg:
        raise ValueError("Plan changed")
    lines = (out / "responses.jsonl").read_text(encoding="utf-8").splitlines()
    rows = []
    for trial, line in zip(cfg["trials"][:len(lines)], lines, strict=True):
        row = json.loads(line)
        validate(trial, row)
        rows.append(row)
    if not partial and len(rows) != len(cfg["trials"]):
        raise ValueError("Incomplete results")
    return rows


def run(out, first):
    cfg = plan()
    out.mkdir(parents=True, exist_ok=True)
    if first:
        with (out / "plan.json").open("x", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        (out / "responses.jsonl").touch(exist_ok=False)
    rows = verify(out, partial=True)
    if not first and not rows:
        raise ValueError("Check the first model response before continuing")
    for trial in cfg["trials"][len(rows):1 if first else None]:
        row = call(trial)
        print(row["id"], row["arm"], row["model"], row["finish"], flush=True)
        with (out / "responses.jsonl").open("a", encoding="utf-8") as f:
            print(json.dumps(row, ensure_ascii=False), file=f)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--first", action="store_true", help="Call the first card only in a new output directory")
    group.add_argument("--resume", action="store_true", help="Sequentially finish a checked run")
    args = parser.parse_args()
    if args.first or args.resume:
        run(args.out, args.first)
    results = verify(args.out, partial=args.first)
    print("requested:", MODEL, "returned:", results[0]["model"])
    for r in results:
        count = len(re.findall("[一-鿿]", r["text"]))
        print(r["id"], r["arm"], r["finish"], count, "Han")
        if count > 120:
            raise ValueError("Over the requested Han character limit")
    for arm in ("plain", "guide"):
        selected = [r["usage"] for r in results if r["arm"] == arm]
        if selected:
            print(arm, {k: sum(u[k] for u in selected) for k in COUNTS if all(k in u for u in selected)})
