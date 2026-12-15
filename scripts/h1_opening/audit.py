"""Audit saved Web messages, summarize effort and prepare an arm-masked review."""
import argparse
import hashlib
import json
from pathlib import Path
import re
from statistics import median

from experiment import ARCHIVE, CASES, LABEL, MODEL, OUT, PIN, SHA, SYSTEM, VERSION
from experiment import collect, digest, jobs, messages, require, system


def load(file):
    return json.loads(file.read_bytes())


def unpack(m):
    require(set(m) == {"role", "content"}, "message shape")
    content = m["content"]
    if not isinstance(content, str):
        require(isinstance(content, list) and len(content) == 1 and
                content[0] == dict(type="text", text=content[0]["text"]), "single block only")
        content = content[0]["text"]
    return {"role":m["role"], "content":content}


def plain(text):
    return re.sub(r"[\s*_#\x60]", "", text)


def check_ui(folder, name, mode, key, n, text):
    r = load(folder / (name + ".json"))
    require(r["model"] == MODEL and r["web"] == "0.3.0-rc.2" and r["chromium"] and
            r["plugin"] == (VERSION if mode == "on" else None) and r["plan_sha256"] == PIN, name)
    require((r["case"], r["mode"], r["turn"], r["input"]) == (key, mode, n, text), name)
    require(r["calls"] == 1 and "failure" not in r and r["finish_reason"] == "stop"
            and r["ui_ms"] > 0 and digest(folder / (name + ".png")) == r["screenshot_sha256"], name)
    visible = r["visible"]
    require(text in visible and visible.count("\n已完成\n") == n and r["answer"].strip() and
            plain(r["answer"]) in plain(visible.split("\n已完成，用时 ")[-1]), name + " rendering")
    return r


def check_folder(folder, names):
    require((folder / "bundle.sha256").read_text().strip() == digest(ARCHIVE) == SHA, "build")
    require(load(folder / "relay.json") == dict(unexpected=0, probe=folder.name != "web",
                                               complete=folder.name == "complete"), "relay")
    require({p.name for p in folder.iterdir()} ==
            {"bundle.sha256", "relay.json"} | {s + ext for s in names for ext in (".png", ".json")}, "evidence")


def calibration(base):
    for kind in ("complete", "sections"):
        folder = base / kind
        check_folder(folder, {"CHECK-off-1", "CHECK-on-1"})
        for mode in ("off", "on"):
            r = check_ui(folder, f"CHECK-{mode}-1", mode, "CHECK", 1, "只回复收到。")
            require(r["probe"] and r["answer"] == "收到" and "forwarded" not in r and
                    r["system"] == (SYSTEM if kind == "complete" else system(mode, base)), "calibration")


def check_request(r, expected, name):
    req = r["request"]
    require(r["body_keys"] == ["max_completion_tokens","messages","model","store","stream","stream_options"]
            and r["tool_count"] == r["hint_count"] == 0, name)
    require(req == dict(model=MODEL, messages=req["messages"], stream=True)
            and list(map(unpack, req["messages"])) == expected, name)
    require(r["forwarded"] == dict(req, max_tokens=1536, stream_options={"include_usage":True}), name)
    require(r["returned_models"] == [LABEL] and r["status"] == 200 and
            r["done"] is True and r["truncated"] is False, name)
    u = r["usage"]
    require(u["prompt_tokens"] + u["completion_tokens"] == u["total_tokens"] > 0, name)


def web(base):
    folder = base / "web"
    rows = {}
    for key, case in CASES.items():
        for mode in ("off", "on"):
            history = []
            for n, text in enumerate(case["turns"], 1):
                name = f"{key}-{mode}-{n}"
                r = check_ui(folder, name, mode, key, n, text)
                history.append(text)
                check_request(r, messages(history, system(mode, base)), name)
                history.append(r["answer"])
                rows[f"{key}-{n}-web-{mode}"] = r
    check_folder(folder, {f"{r['case']}-{r['mode']}-{r['turn']}" for r in rows.values()})
    return rows


def effort(rows, field):
    for mode in ("off", "on"):
        arm = [r for k, r in rows.items() if k.endswith("-" + mode)]
        tokens = {k:sum(r["usage"][k] for r in arm) for k in ("prompt_tokens","completion_tokens","total_tokens")}
        print(field, mode, len(arm), tokens, "median ms", median(r[field] for r in arm))


def review_id(key):
    return hashlib.sha256((PIN + "/" + key).encode()).hexdigest()[:8]


def masked(rows):
    lookup = {}
    for key, r in rows.items():
        case, n, wave, _ = key.split("-")
        ident = review_id(key)
        require(ident not in lookup, "review id collision")
        transcript = r["request"]["messages"][1:-1]
        # Fixed probes use the plan's history. Include actual branch history for live conversations.
        context = [unpack(m)["content"] for m in transcript[1::2]] if wave == "web" else []
        lookup[ident] = [case + n, context, r["answer"]]
    for ident in sorted(lookup, key=lambda k:(lookup[k][0], k)):
        prompt, history, answer = lookup[ident]
        print(prompt, ident, " / ".join(history), ">", answer.replace("\n", " / "))


def shape(case, n, text):
    if n < 3:
        sentences = len(re.findall(r"[。？！!?]+", text.strip().rstrip("。？！!?"))) + 1
        return len(re.sub(r"\s|\*\*", "", text)) <= CASES[case]["limits"][n-1] and (
            case != "SOUND" or sentences <= n)
    if case == "SOUND":
        return bool(re.fullmatch(r"[\u3400-\u9fff]{2}(、[\u3400-\u9fff]{2}){2}", text.strip()))
    if case == "CARD":
        lines = text.strip().splitlines()
        return len(lines) == 2 and all(1 <= len(re.sub(r"\s|\*\*", "", l)) <= 14 for l in lines)
    return text.strip() == CASES[case]["exact"]


def fixed(base):
    path = base / "fixed.jsonl"
    collect(path, dict(jobs()), False)
    return {r["id"]:r for r in (json.loads(s) for s in path.read_bytes().splitlines())}


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path, default=OUT)
    cli.add_argument("--fixed-only", action="store_true")
    cli.add_argument("--mask", action="store_true")
    args = cli.parse_args()
    calibration(args.out)
    data = fixed(args.out)
    effort(data, "ms")
    if not args.fixed_only:
        sessions = web(args.out)
        effort(sessions, "ui_ms")
        data.update(sessions)
    if args.mask:
        masked(data)
