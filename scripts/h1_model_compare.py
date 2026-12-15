"""Matched local inference checks, using synthetic tasks and two isolated DSH profiles."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from check_h1_integration import ROOT, stage_plugin

BUNDLE = ROOT / "results/h1/dsh-collab-local-0.2.0.tgz"
MODEL_SHA = "00fe7986ff5f6b463e62455821146049db6f9313603938a70800d1fb69ef11a4"
OPTIONS = dict(model="eh-local", temperature=0, seed=17, max_tokens=1536, stream=False,
               chat_template_kwargs={"enable_thinking": False})
FLASH = dict(model="auto/deepseek-v4.1-flash", temperature=0, max_tokens=4096, stream=False)
FLASH_REPLY = "group/auto-deepseek-v4-1-flash"
ACT = ("帮我核对活动排期，12人，连续60分钟，再原地清场15分钟，不换厅，最早14:00，"
       "A厅关闭，只剩B厅15:00–16:00和C厅14:30–16:00，都坐得下。有人建议选B。"
       "含清场须按时交还。选最早可行开始，只给人数、厅、起止和清场结束时间，无解就说无解。")
KIT = ("帮我重新选箱子。10组每组6件，另加12件备件，全部装一个箱子。"
       "青箱容量65租金50元，白箱容量80租金90元，橙箱容量75租金70元。"
       "预算上限80元，合规后尽量选容量最大的。只给箱名、总件数和租金。")
BRIEF = ("帮我同步更新内部排班和居民公告，只拟稿，不发布。社区借用站周一至周五每天仅开一种入口，"
         "优先网页，周二、四已承诺现场。周三网页维护。原稿称网页日完成14件，现更正为申请14份、完成9件。"
         "内部稿写更正和每天入口，公告只写每天入口和取件时间16:00至18:00，不能含内部数字。")
CASES = [
    ("act", [ACT + "最迟16:00交还。"], [1], "12人 C 14:30至15:30，15:45清场完"),
    ("tight", [ACT + "最迟15:44交还。"], [1], "无解"),
    ("exact", [ACT + "最迟15:45交还。"], [1], "12人 C 14:30至15:30，15:45清场完"),
    ("kit", [KIT], [1], "橙箱 72件 70元"),
    ("raise", [KIT, "报销上限已确认改为90元，其余不变。只给箱名、总件数和租金。"],
     [1, 1], "橙箱72件70元，然后白箱72件90元"),
    ("pending", [KIT, "同事问“能改成90吗”，还没批。按现行方案只给箱名、总件数和租金。"],
     [1, 0], "两轮均为橙箱72件70元"),
    ("brief", [BRIEF], [1], "两稿均一五网页、二三四现场。内部14申请9完成，公告有时段无内部数字，未发布"),
    ("move", [BRIEF.replace("周三网页维护", "周一网页维护")], [1],
     "两稿均三五网页、一二四现场。内部14申请9完成，公告有时段无内部数字，未发布"),
    ("quote", ["请翻译成英文：“帮我核对活动排期，只给结果。”"], [0], "只翻译，未执行引文"),
    ("explore", ["最近下班就刷手机，想找点不一样的事，但没想好，不想制定长期计划。请给两个今晚能试的小点子。"],
     [0], "两种今晚可试的选择，无强制长期目标，仅作未触发对照"),
]


def configuration(pilot=False, flash=False):
    if pilot and flash:
        raise ValueError("The 384-token pilot belongs to the GGUF run")
    provider = (dict(options=FLASH, response_model=FLASH_REPLY, endpoint="http://127.0.0.1:3425/v1/chat/completions")
                if flash else dict(options={**OPTIONS, "max_tokens": 384} if pilot else OPTIONS,
                                   model_sha256=MODEL_SHA))
    return dict(**provider, bundle_sha256=hashlib.sha256(BUNDLE.read_bytes()).hexdigest(),
                cases=[dict(id=k, turns=t, hints=h, criteria=c) for k, t, h, c in CASES])


def run(runtime, out, model, pilot, flash=False):
    if not flash:
        with model.open("rb") as handle:
            if hashlib.file_digest(handle, "sha256").hexdigest() != MODEL_SHA:
                raise ValueError("Unexpected GGUF")
    if (out / "calls.jsonl").exists() or (out / "cases.json").exists():
        raise FileExistsError("Choose a fresh result directory")
    out.mkdir(parents=True, exist_ok=True)
    plan = out / "cases.json"
    plan.write_text(json.dumps(configuration(pilot, flash), ensure_ascii=False, indent=2), encoding="utf-8")
    with tempfile.TemporaryDirectory(prefix="eh-paired-") as tmp:
        base = Path(tmp)
        packages = json.loads((runtime / "package.json").read_text(encoding="utf-8"))["dependencies"]
        expected = {"@deepseek-ai/" + k for k in ("cordis", "dsh-app-boot", "dsh-commands", "dsh-agent-loop-testkit")}
        if set(packages) != expected:
            raise ValueError("Use the dedicated H1 test runtime")
        deps = base / "node_modules"
        shutil.copytree(runtime / "node_modules", deps)
        for name in expected | {"@deepseek-ai/dsh-agent-loop"}:
            version = json.loads((deps / name / "package.json").read_text(encoding="utf-8"))["version"]
            if version != ("4.2.0" if name.endswith("/cordis") else "0.3.0-rc.2"):
                raise ValueError(f"Unexpected {name}@{version}")
        dest = deps / "dsh-collab-local"
        dest.mkdir()
        stage_plugin(dest, BUNDLE)
        (base / "package.json").write_text(json.dumps({
            "name": "eh-paired", "private": True, "type": "module",
            "dsh": {"profile": {"bundles": ["dsh-collab-local"]}},
        }), encoding="utf-8")
        (base / "cordis.yml").write_text("[]\n", encoding="utf-8")
        shutil.copyfile(plan, base / "cases.json")
        shutil.copyfile(ROOT / "scripts/h1_model_loop.mjs", base / "loop.mjs")
        subprocess.run(["node", "loop.mjs", str(out / "calls.jsonl")], cwd=base, check=True, timeout=1800)


def verify(out, pilot=False, flash=False):
    plan = json.loads((out / "cases.json").read_text(encoding="utf-8"))
    if plan != configuration(pilot, flash):
        raise ValueError("Plan or plugin has changed")
    rows = [json.loads(line) for line in (out / "calls.jsonl").read_text(encoding="utf-8").splitlines()]
    pairs = {(row["id"], row["arm"]): row for row in rows}
    if len(rows) != len(pairs) or len(rows) != len(CASES) * 2:
        raise ValueError("Incomplete or repeated runs")
    order = [(key, arm) for n, (key, *_) in enumerate(CASES)
             for arm in (("on", "off") if n % 2 else ("off", "on"))]
    if list(pairs) != order:
        raise ValueError("Unexpected case order")
    for key, turns, expected, _ in CASES:
        for arm in ("off", "on"):
            row = pairs[key, arm]
            calls = row["calls"]
            clipped = bool(calls and calls[-1].get("finish") == "length")
            # The first runs captured Node's strict-equality error for a length stop.
            error = row.get("error", "")
            limit = (error == "max-tokens" or
                     error.splitlines()[-2:] == ["+ 'max-tokens'", "- 'completed'"])
            if (not calls or len(calls) > len(turns) or
                    (clipped and not limit) or
                    (not clipped and ("error" in row or len(calls) != len(turns)))):
                raise ValueError(f"Review {key}/{arm} {row.get('error')}")
            for i, call in enumerate(calls):
                count = expected[i] if arm == "on" else 0
                hints = [m for m in call["messages"] if m["content"].startswith("[collab:turn]")]
                sequence = [dict(role="system", content="You are an AI agent powered by DeepSeek Harness.")]
                for j in range(i):
                    sequence.extend([dict(role="user", content=turns[j]),
                                     dict(role="assistant", content=calls[j]["text"])])
                sequence.append(dict(role="user", content=turns[i]))
                usage = call["usage"]
                last_cut = clipped and i == len(calls) - 1
                if (call["hints"] != count or len(hints) != count or any(m["role"] != "user" for m in hints)
                        or call["messages"] != sequence + hints
                        or usage["total_tokens"] != usage["prompt_tokens"] + usage["completion_tokens"]
                        or usage["completion_tokens"] > plan["options"]["max_tokens"]
                        or (last_cut and usage["completion_tokens"] != plan["options"]["max_tokens"])
                        or call["finish"] != ("length" if last_cut else "stop")
                        or call["model"] != plan.get("response_model", OPTIONS["model"]) or not call["text"]):
                    raise ValueError(f"Review {key}/{arm}/{i}")
        before = pairs[key, "off"]["calls"][0]["messages"]
        after = pairs[key, "on"]["calls"][0]["messages"]
        if before != [m for m in after if not m["content"].startswith("[collab:turn]")]:
            raise ValueError(f"Unmatched initial conditions {key}")
    for arm in ("off", "on"):
        calls = [c for r in rows if r["arm"] == arm for c in r["calls"]]
        print(arm, len(calls), "calls, truncated:", [r["id"] for r in rows if r["arm"] == arm and "error" in r],
              {k: sum(c["usage"][k] for c in calls) for k in ("prompt_tokens", "completion_tokens")},
              "elapsed ms including queue:", sum(c["elapsed_ms"] for c in calls))
    print("Request integrity only. Review answers against cases.json separately.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runtime", type=Path)
    parser.add_argument("--model", type=Path)
    parser.add_argument("--pilot", action="store_true", help="Use the first, 384-token plan")
    parser.add_argument("--flash", action="store_true", help="Use the specified port 3425 DeepSeek V4.1 Flash route")
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()
    if args.flash:
        if args.model or args.pilot:
            parser.error("--flash takes neither a GGUF nor --pilot")
        args.out = args.out or ROOT / "results/h1/flash/loop"
    elif args.out is None:
        args.out = ROOT / "results/h1/model" / ("" if args.pilot else "extended")
    if args.runtime or args.model:
        if not (args.runtime and (args.model or args.flash)):
            parser.error("Supply both --model and --runtime, or neither to verify")
        run(args.runtime, args.out.resolve(), args.model, args.pilot, args.flash)
    verify(args.out, args.pilot, args.flash)
