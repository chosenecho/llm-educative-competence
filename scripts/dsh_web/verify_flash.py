"""Offline cross-check of the three paired Flash Web requests and visible answers."""
import ast
import hashlib
import json
import re
import sys
from pathlib import Path

from verify import HERE, normalized, require

OUT = HERE.parents[1] / "results/h1/flash/web"


def assignment(file, key):
    tree = ast.parse((HERE / file).read_text(encoding="utf8"))
    return next(n.value for n in tree.body if isinstance(n, ast.Assign)
                and getattr(n.targets[0], "id", "") == key)


def verify_flash(folder):
    cases = ast.literal_eval(assignment("browser.py", "TASKS"))
    cases["QUOTE"] = ast.literal_eval(assignment("flash.py", "CASES").values[-1])
    hashes = ast.literal_eval(assignment("flash.py", "HINTS"))
    model = "auto/deepseek-v4.1-flash"
    require(set(cases) == {"ACT-01", "KIT-02", "QUOTE"}, "case set changed")
    for case, prompt in cases.items():
        pair = []
        for mode in ("off", "on"):
            key = f"{case}-{mode}"
            row = json.loads((folder / f"{key}.json").read_text(encoding="utf8"))
            require((row["case"], row["mode"], row["input"]) == (case, mode, prompt), key)
            require(row["plugin"] == ("0.2.0" if mode == "on" else None)
                    and row["web"] == "0.3.0-rc.2" and row["chromium"], key)
            require(row["calls"] == 1 and row["tool_count"] == 0 and row["status"] == 200, key)
            require(row["model"] == model and row["returned_models"] == ["group/auto-deepseek-v4-1-flash"], key)
            require(row["finish_reason"] == "stop" and not row["truncated"] and row["done"], key)
            usage = row["usage"]
            require(usage["prompt_tokens"] > 0 and usage["completion_tokens"] > 0
                    and usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"], key)
            count = int(mode == "on" and case != "QUOTE")
            require(row["hint_count"] == row["expected_hints"] == count, key)
            messages = row["request"]["messages"]
            require(len(messages) == 2 + count, key)
            require(messages[0] == {"role": "system", "content": "你是中文助手，请按用户要求完成任务。"}, key)
            require(messages[1] == {"role": "user", "content": [{"type": "text", "text": prompt}]}, key)
            if count:
                text = messages[2]["content"][0]["text"]
                require(messages[2] == {"role": "user", "content": [{"type": "text", "text": text}]}
                        and hashlib.sha256(text.encode()).hexdigest() == hashes[case], key)
            require(row["request"] == dict(model=model, messages=messages, stream=True), key)
            require(row["forwarded"] == dict(**row["request"], stream_options={"include_usage": True},
                                              max_tokens=1536), key)
            pair.append({**row["forwarded"], "messages": messages[:2]})
            visible = row["visible"]
            require(prompt in visible and "已完成" in visible and "回答被截断" not in visible and model in visible, key)
            require(not re.search(r"</?(think|reasoning|analysis)\b", visible + row["answer"], re.I), key)
            answer = normalized(row["answer"])
            require(answer and answer in normalized(visible.split(prompt, 1)[1]), key + " display")
            png = (folder / f"{key}.png").read_bytes()
            require(png.startswith(b"\x89PNG\r\n\x1a\n") and
                    hashlib.sha256(png).hexdigest() == row["screenshot_sha256"], key + " screenshot")
            print(f'{key} hint={count} {usage["prompt_tokens"]}+{usage["completion_tokens"]} stop')
        require(pair[0] == pair[1], case + " unmatched")
    print("PASS six Flash Web captures; answer quality and backend identity require separate review")


if __name__ == "__main__":
    verify_flash(Path(sys.argv[1]) if len(sys.argv) > 1 else OUT)
