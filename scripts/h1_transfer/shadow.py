"""Run a single-message classifier as an offline experiment. It never routes a live turn."""
import argparse
import hashlib
import http.client
import json
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "results/h1/transfer"
MODEL = "auto/deepseek-v4.1-flash"
LABEL = "group/auto-deepseek-v4-1-flash"
PIN = "9a69b60bd50af6801099a5c68843be6748236976e035c6987354588ba7fba57b"


def require(condition, key):
    if not condition:
        raise ValueError(key)


raw = (HERE / "holdout.json").read_text(encoding="utf8")
require(hashlib.sha256(raw.encode()).hexdigest() == PIN, "holdout changed")
PLAN = json.loads(raw)
ITEMS = {k: (label, text) for k, label, text in PLAN["items"]}
require(len(ITEMS) == 24 and sum(a for a, _ in ITEMS.values()) == 8, "bad strata")


def requests():
    return [dict(id=key, request=dict(model=MODEL, temperature=0, max_tokens=2048, stream=False,
                 messages=[dict(role="system", content=PLAN["semantic"]), dict(role="user", content=text)]))
            for key, (_, text) in ITEMS.items()]


def run(out):
    out.mkdir(parents=True, exist_ok=True)
    trials = requests()
    with (out / "classification.json").open("x", encoding="utf8") as f:
        json.dump(trials, f, ensure_ascii=False, indent=2)
    with (out / "predictions.jsonl").open("x", encoding="utf8") as f:
        for trial in trials:
            client = http.client.HTTPConnection("127.0.0.1", 3425, timeout=120)
            start = time.perf_counter()
            row = dict(id=trial["id"])
            try:
                client.request("POST", "/v1/chat/completions", json.dumps(trial["request"]).encode(),
                               {"Content-Type": "application/json", "Authorization": "Bearer local-test"})
                response = client.getresponse()
                row["status"] = response.status
                if response.status == 200:
                    data = json.load(response)
                    choice = data["choices"][0]
                    content = choice["message"]["content"].strip()
                    row.update(model=data["model"], finish=choice["finish_reason"],
                               usage={k: data["usage"][k] for k in ("prompt_tokens", "completion_tokens", "total_tokens")},
                               vote=content if content in ("A", "B") else None)
            except (OSError, ValueError, http.client.HTTPException, KeyError, TypeError, IndexError, AttributeError) as exc:
                row["error"] = type(exc).__name__
            finally:
                client.close()
            row["ms"] = round(1000 * (time.perf_counter() - start))
            print(json.dumps(row), file=f, flush=True)
            print(row["id"], row.get("vote"), row["ms"], flush=True)


def results(out):
    require(json.loads((out / "classification.json").read_bytes()) == requests(), "request drift")
    rows = [json.loads(line) for line in (out / "predictions.jsonl").read_bytes().splitlines()]
    for key, row in zip(ITEMS, rows, strict=True):
        require(row["id"] == key and row["ms"] >= 0, key)
        if "error" in row or row.get("status") != 200:
            require(row.get("vote") is None, key)
            continue
        u = row["usage"]
        require(row["model"] == LABEL and row["vote"] in ("A", "B", None), key)
        require(u["total_tokens"] == u["prompt_tokens"] + u["completion_tokens"], key)
    return {row["id"]: row["vote"] if row.get("finish") == "stop" else None for row in rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    if args.run:
        run(args.out)
    print(results(args.out))
