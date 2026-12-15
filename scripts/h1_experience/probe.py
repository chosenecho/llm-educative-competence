"""Frozen synthetic pairs. Default is offline. No host state or model reasoning."""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import re

OUT = Path(__file__).resolve().parents[2] / "results/h1/experience"
PIN = "be63571f910de72118b39e11dc9dd22cb3f2c448a67fbe53f847490d767b23b0"
MODEL = "auto/deepseek-v4.1-flash"
LABEL = "group/auto-deepseek-v4-1-flash"
PATH = "/v1/chat/completions"
FIELDS = ("prompt_tokens", "completion_tokens", "total_tokens")


def plan():
    raw = Path(__file__).with_name("cards.json").read_text(encoding="utf8")
    if hashlib.sha256(raw.encode()).hexdigest() != PIN:
        raise ValueError("Frozen cards changed")
    cfg = json.loads(raw)
    cards = {c["id"]: c for c in cfg["cards"]}
    trials = []
    for i, (key, first) in enumerate(cfg["schedule"]):
        for arm in (first, "sentence" if first == "plain" else "plain"):
            system = cfg["base"] + (cfg["sentence"] if arm == "sentence" else "")
            messages = [{"role": "system", "content": system},
                        {"role": "user", "content": cards[key]["user"]}]
            request = dict(model=MODEL, temperature=0, seed=17, max_tokens=4096,
                           stream=False, messages=messages)
            trials.append(dict(pair=i+1, id=key, arm=arm, repeat=i >= 6,
                               pressure=key.startswith("N") and arm == "sentence", request=request))
    return dict(endpoint="http://127.0.0.1:3425" + PATH, expected_label=LABEL,
                cards_sha256=PIN, protocol=cfg, trials=trials)


def call(request):
    conn = http.client.HTTPConnection("127.0.0.1", 3425, timeout=240)
    try:
        conn.request("POST", PATH, json.dumps(request).encode(),
                     {"Content-Type": "application/json", "Authorization": "Bearer local-test"})
        res = conn.getresponse()
        if res.status != 200:
            return {"error": "HTTP " + str(res.status)}
        data = json.load(res)
        choice = data["choices"][0]
        text = choice["message"]["content"] or ""
        if re.search(r"</?(?:think|analysis|reasoning)\b", text, re.I):
            return {"error": "Non-visible content filtered"}
        usage = data.get("usage") or {}
        return dict(model=data["model"], finish=choice["finish_reason"], text=text,
                    usage={k: usage[k] for k in FIELDS if type(usage.get(k)) is int})
    except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, IndexError) as exc:
        return {"error": type(exc).__name__}
    finally:
        conn.close()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    mode = parser.add_mutually_exclusive_group()
    for flag in ("freeze", "run"):
        mode.add_argument("--" + flag, action="store_true")
    args = parser.parse_args()
    cfg = plan()
    path = args.out / "plan.json"
    log = args.out / "responses.jsonl"
    if args.freeze:
        args.out.mkdir(parents=True, exist_ok=True)
        with path.open("x", encoding="utf8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
        log.touch(exist_ok=False)
        print(PIN, len(cfg["trials"]))
        return
    if json.loads(path.read_text(encoding="utf8")) != cfg:
        raise ValueError("Plan mismatch")
    rows = [json.loads(line) for line in log.read_text(encoding="utf8").splitlines()]
    if len(rows) > len(cfg["trials"]):
        raise ValueError("Extra rows")
    for n, trial in enumerate(cfg["trials"]):
        meta = {k: v for k, v in trial.items() if k != "request"}
        if n == len(rows):
            if not args.run:
                raise ValueError("Incomplete run")
            row = {**meta, **call(trial["request"])}
            with log.open("a", encoding="utf8") as f:
                print(json.dumps(row, ensure_ascii=False), file=f)
            rows.append(row)
        row = rows[n]
        if any(row[k] != v for k, v in meta.items()):
            raise ValueError("Order mismatch")
        if "error" in row:
            print(n+1, "UNKNOWN", row["error"], flush=True)
            continue
        if (set(row) != set(meta) | {"model", "finish", "text", "usage"}
                or set(row["usage"]) - set(FIELDS)
                or any(type(x) is not int or x < 0 for x in row["usage"].values())
                or row["model"] != LABEL):
            raise ValueError("Unexpected response metadata")
        print(n+1, trial["id"], trial["arm"], row["model"], row["finish"],
              len(re.findall("[一-鿿]", row["text"])), flush=True)
    if any("error" in r or r["finish"] != "stop" or not r["text"].strip()
           or len(re.findall("[一-鿿]", r["text"])) > 120 for r in rows):
        raise ValueError("Nonstandard outputs retained. Review separately")
    print("16 matched rows. Review semantic criteria separately.")


if __name__ == "__main__":
    main()
