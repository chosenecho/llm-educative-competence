"""Check saved DSH Web wire/DOM evidence without a model, browser, network or dependencies."""
import ast
import hashlib
import json
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "results/h1/web"


def require(condition, why):
    if not condition:
        raise ValueError(why)


def normalized(value):
    # Browser Markdown rendering drops emphasis, heading and list syntax.
    value = re.sub(r"(?m)^[\s*#]*\d+\.\s+", "", value)
    return re.sub(r"[^一-鿿A-Za-z0-9]", "", value)


def verify(folder=DATA):
    tree = ast.parse((HERE / "browser.py").read_text(encoding="utf8"))
    tasks = next(ast.literal_eval(node.value) for node in tree.body
                 if isinstance(node, ast.Assign) and getattr(node.targets[0], "id", "") == "TASKS")
    require(set(tasks) == {"ACT-01", "KIT-02"}, "unexpected cases")
    for case, prompt in tasks.items():
        pair = []
        for mode in ["off", "on"]:
            key = f"{case}-{mode}"
            item = json.loads((folder / f"{key}.json").read_text(encoding="utf-8"))
            require((item["case"], item["mode"], item["input"]) == (case, mode, prompt), key)
            require(item["web"] == "0.3.0-rc.2" and item["plugin"] == ("0.2.0" if mode == "on" else None), key)
            require(item["calls"] == 1 and not item["tool_count"] and not item.get("failure"), key)
            req = item["request"]
            require(req["model"] == "eh-local" and req["stream"] and not req.get("tools"), key)
            require(req["stream_options"]["include_usage"], key)
            require(item["relay_settings"] == dict(temperature=0, seed=17, max_tokens=1536,
                                                    chat_template_kwargs={"enable_thinking": False}), key)
            messages = req["messages"]
            require(len(messages) == 2 + int(mode == "on") and messages[0]["role"] == "system", key)
            require(messages[1] == {"role": "user", "content": [{"type": "text", "text": prompt}]}, key)
            marker = "[collab:turn]"
            require(json.dumps(messages).count(marker) == item["hint_count"] == int(mode == "on"), key)
            if mode == "on":
                require(messages[-1]["role"] == "user" and messages[-1]["content"][0]["text"].startswith(marker), key)
            pair.append({**req, "messages": messages[:2]})
            usage = item["usage"]
            require(usage["prompt_tokens"] > 0 and usage["completion_tokens"] > 0 and
                    usage["total_tokens"] == usage["prompt_tokens"] + usage["completion_tokens"], key)
            require(item["finish_reason"] == "stop", key + " incomplete answer")
            visible = item["visible"]
            require(prompt in visible and "已完成" in visible and "回答被截断" not in visible, key)
            answer = normalized(item["answer"])
            require(answer and answer in normalized(visible.split(prompt, 1)[1]), key + " rendered text differs")
            image = (folder / f"{key}.png").read_bytes()
            require(image.startswith(b"\x89PNG\r\n\x1a\n") and
                    hashlib.sha256(image).hexdigest() == item["screenshot_sha256"], key + " screenshot")
            print(f'{key}: {item["calls"]} call, {item["hint_count"]} hint, '
                  f'{usage["prompt_tokens"]}+{usage["completion_tokens"]} tokens, {item["finish_reason"]}')
        require(pair[0] == pair[1], case + " unmatched requests")
    print("PASS paired Web artifacts (transport and display only, no quality claim)")


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else DATA)
