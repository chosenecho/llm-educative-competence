"""Offline evidence verification. The frozen rubric requires a separate content review."""
import hashlib
import json
import re
import sys
from pathlib import Path

from contract import DIGEST, MODEL, OUT, TASKS, permitted


def check(value, label):
    if not value:
        raise ValueError(label)


def plain(value):
    return re.sub(r"[\s_*#\x60]", "", value)


def verify(folder):
    for case, steps in TASKS.items():
        for mode in ("off", "on"):
            prior = None
            for turn, spec in enumerate(steps, 1):
                key = f"{case}-{mode}-{turn}"
                row = json.loads((folder / (key + ".json")).read_text(encoding="utf8"))
                check((row["case"], row["mode"], row["turn"]) == (case, mode, turn), key)
                check(row["plan_sha256"] == DIGEST and row["input"] == spec["text"], key)
                check(row["web"] == "0.3.0-rc.2" and row["chromium"]
                      and row["plugin"] == ("0.2.0" if mode == "on" else None), key)
                check(not row.get("failure") and row["calls"] == 1 and row["tool_count"] == 0, key)
                check(row["status"] == 200 and row["finish_reason"] == "stop"
                      and not row["truncated"] and row["done"], key)
                check(row["model"] == MODEL and row["returned_models"] == ["group/auto-deepseek-v4-1-flash"], key)
                messages = row["request"]["messages"]
                check(permitted(row, messages, prior), key + " history or prompt mismatch")
                count = spec["hint"] if mode == "on" else 0
                check(count == row["expected_hints"] == row["hint_count"] ==
                      json.dumps(messages).count("[collab:turn]"), key)
                check(row["request"] == dict(messages=messages, model=MODEL, stream=True), key)
                check(row["forwarded"] == dict(**row["request"], max_tokens=1536,
                                               stream_options={"include_usage": True}), key)
                usage = row["usage"]
                check(usage["prompt_tokens"] > 0 and usage["completion_tokens"] > 0 and
                      usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"], key)
                visible = row["visible"]
                check(MODEL in visible and "回答被截断" not in visible and
                      f"{turn} 轮 {turn} 步" in visible, key)
                check(not re.search(r"</?(think|reasoning|analysis)\b", visible + row["answer"], re.I), key)
                before, sep, after = visible.partition(row["input"])
                check(sep and "已完成" in after and plain(row["answer"])
                      and plain(row["answer"]) in plain(after), key + " missing display")
                if turn == 2:
                    check(steps[0]["text"] in before and plain(prior) in plain(before), key + " not continued")
                image = (folder / (key + ".png")).read_bytes()
                check(image.startswith(b"\x89PNG\r\n\x1a\n") and
                      hashlib.sha256(image).hexdigest() == row["screenshot_sha256"], key + " image")
                print(f'{key} hints={count} {usage["prompt_tokens"]}+{usage["completion_tokens"]} stop')
                prior = row["answer"]
    print("PASS 8 Web records, exact per-arm history, current hints, usage and rendered text")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT)
