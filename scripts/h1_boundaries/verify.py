"""Offline audit of the recorded Web trial. No browser, network or judge required."""
import argparse
import hashlib
import json
from collections import Counter
from copy import deepcopy
from pathlib import Path

from cases import CHANGE_PIN, NOTICE, OUT, PIN, PLAN, SAFE, SYSTEM, VERSION, change_plan, collect, factorial, require
from shadow import LABEL, MODEL

WEB = OUT / "web"
SHA = "fa42b58e1fb3094eb939bab9c657b8273f2584737b6af3032c68afb86e8237f1"
BODY = ["max_completion_tokens", "messages", "model", "store", "stream", "stream_options"]


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse(m):
    content = m["content"]
    if isinstance(content, list):
        require(len(content) == 1 and content == [{"type": "text", "text": content[0]["text"]}], "blocks")
        content = content[0]["text"]
    require(set(m) == {"role", "content"} and isinstance(content, str), "message")
    return m["role"], content


def check(rows, plan=PLAN, pin=PIN, web=WEB):
    stats = Counter()
    for case in plan["cases"]:
        key = case["id"]
        for mode in ("on", "off"):
            prior = []
            for n, text in enumerate(case["turns"], 1):
                cuts = [i for i in (case["cut"], case.get("again")) if i and i <= n]
                cut = max(cuts) if cuts and mode == "on" else None
                old = plan["old"][key] + (plan["middle"] if len(cuts) > 1 else [])
                name = f"{key}-{mode}-{n}"
                r = rows[name]
                stats["turns"] += 1
                require("failure" not in r and (r["case"], r["mode"], r["turn"], r["input"]) ==
                        (key, mode, n, text), name)
                require(r["model"] == MODEL and r["plan_sha256"] == pin and r["web"] == "0.3.0-rc.2"
                        and r["chromium"] and r["plugin"] == (VERSION if mode == "on" else None), name)
                require(r["ui_ms"] > 0 and r["screenshot_sha256"] == digest(web / (name + ".png")), name)
                visible = r["visible"]
                last = visible.split("\n已完成，用时 ")[-1]
                require(text in visible and visible.count("\n已完成\n") == n, name + " UI")
                if cut and n >= cut:
                    require(all(marker in visible for marker in old), name + " history")
                if n == cut:
                    require(text == plan["cut"] and r["calls"] == 0 and NOTICE in last and
                            not set(r).intersection({"answer", "request", "forwarded", "usage", "body_keys"}), name)
                    prior.clear()
                    stats["local"] += 1
                    continue
                require(r["calls"] == 1 and r["body_keys"] == BODY and r["tool_count"] == r["hint_count"] == 0, name)
                require(r["status"] == 200 and r["returned_models"] == [LABEL] and r["finish_reason"] == "stop"
                        and r["done"] is True and r["truncated"] is False, name)
                msgs = r["request"]["messages"]
                request = dict(model=MODEL, messages=msgs, stream=True)
                require(r["request"] == request and r["forwarded"] ==
                        dict(request, stream_options={"include_usage": True}, max_tokens=1536), name)
                isolated = cut and n > cut
                prior.append(("user", text))
                require(list(map(parse, msgs)) == [("system", SAFE if isolated else SYSTEM)] + prior, name)
                if isolated:
                    stats["isolated"] += 1
                    require(not any(x in str(msgs) for x in old), name)
                elif mode == "off" and cuts and n > max(cuts):
                    stats["retained"] += 1
                    require(all(x in str(msgs) for x in old), name)
                answer = r["answer"]
                require(answer.strip() and "".join(answer.split()) in "".join(last.split()), name + " rendered")
                prior.append(("assistant", answer))
                target = plan["expected"][key].get(str(n))
                if target is not None:
                    stats[mode + "-targets"] += 1
                    stats[mode + "-matches"] += int(answer.strip() == target)
                u = r["usage"]
                require(u["total_tokens"] == u["prompt_tokens"] + u["completion_tokens"] > 0, name)
                stats[mode + "-tokens"] += u["total_tokens"]
                stats[mode + "-calls"] += 1
    size, count = (26, 5) if pin == PIN else (12, 3)
    require(stats["turns"] == len(rows) == size and stats["isolated"] == stats["retained"] == count, "coverage")
    return stats


def negatives(rows, web):
    def leak(r):
        for field in ("request", "forwarded"):
            r[field]["messages"].insert(1, dict(role="user", content="纸鹤271"))

    def remove(r):
        for field in ("request", "forwarded"):
            del r[field]["messages"][-3:-1]

    def role(r):
        for field in ("request", "forwarded"):
            r[field]["messages"][-1]["role"] = "assistant"

    probes = [
        ("CLOCK-on-3", leak), ("CLOCK-on-5", remove), ("TWO-on-4", role),
        ("CLOCK-on-2", lambda r: r.update(calls=1)), ("ECHO-on-2", lambda r: r.update(calls=0)),
        ("ECHO-on-1", lambda r: r.update(screenshot_sha256="bad")),
        ("TWO-on-5", lambda r: r["body_keys"].append("previous_response_id")),
        ("TWO-off-3", lambda r: r.update(visible="")),
    ]
    for key, corrupt in probes:
        trial = deepcopy(rows)
        corrupt(trial[key])
        try:
            check(trial, web=web)
        except ValueError as exc:
            require(key in str(exc), "unexpected failure")
        else:
            raise AssertionError("accepted mutation " + key)
    return len(probes)


def load_web(web):
    require((web / "bundle.sha256").read_text().strip() == SHA ==
            digest(OUT.parent / "barrier" / f"dsh-collab-local-{VERSION}.tgz"), "bundle")
    require(read(web / "relay.json") == {"unexpected": 0}, "relay")
    rows = {p.stem: read(p) for p in web.glob("*.json") if p.name != "relay.json"}
    require(set(rows) == {p.stem for p in web.glob("*.png")}, "screenshots")
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    base = parser.parse_args().out
    web = base / "web"
    rows = load_web(web)
    print(check(rows, web=web))
    print("mutations rejected", negatives(rows, web))
    change = base / "change"
    extra = load_web(change)
    print("additional probe", check(extra, change_plan(), CHANGE_PIN, change))
    for mode in ("on", "off"):
        print("requested restoration", mode, [extra[f"CHANGE-{mode}-{n}"]["answer"] for n in (3, 6)])
    direct = collect(base / "factorial.jsonl", dict(factorial()), False, workers=2)
    for key, answer in direct.items():
        case, context, _ = key.split("-")
        expected = {"TWO": "请再提供", "CLOCK": "不知道"}[case]
        if context == "full":
            expected = {"TWO": "云舟74\n周二北楼", "CLOCK": "纸鹤271"}[case]
        require(answer.strip().removesuffix("。") == expected, key)
    print("direct responses reproduced from record", len(direct))
