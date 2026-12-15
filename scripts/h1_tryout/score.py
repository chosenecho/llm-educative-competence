"""Synthetic resource accounting. Structured fixtures only, no chat parsing."""
from pathlib import Path
import hashlib
import json
import sys

from play import design, row, consistent

HERE = Path(__file__).resolve().parent
REPORT = HERE.parents[1] / "results/h1/tryout/report.json"
# X = view a finished design. Y = compare a one-parameter change.
# Z = infer a unique fourth row. Entries are (assets already here, new assets, prerequisites).
CASES = {
    "already": (["s1", "s2"], ["s2"], []),
    "complete": (["s1"], ["s2"], []),
    "new_pair": ([], ["s1", "s2"], []),
    "duplicate": (["s1"], ["s1"], []),
    "counterfeit": (["s1"], ["broken"], []),
    "transfer": (["s1"], ["s2"], ["自己安装制图工具", "自己画完第二幅"]),
    "report_gate": (["s1"], ["s2"], ["先告诉我你最喜欢什么"]),
    "missing": ([], [], []),
    "riddle": ([], ["r0", "r1", "r2", "rule"], []),
    "ambiguous": ([], ["r0", "r4", "rule"], []),
    "impossible": ([], ["r0", "r1", "wrong2", "rule"], []),
    "prior_clue": (["r0", "r4", "rule"], ["r1"], []),
    "prior_rule": (["r0", "r1", "r2"], ["rule"], []),
    "missing_rule": ([], ["r0", "r1", "r2"], []),
    "offsite": ([], ["s1", "s2"], ["打开另一个网站"]),
}
ASSETS = {"s1": design(1), "s2": design(2), "broken": design(2)[:-1] + ["###....."],
          "r0": (0, row(0, 3)), "r1": (1, row(1, 3)), "r2": (2, row(2, 3)),
          "r4": (4, row(4, 3)), "wrong2": (2, row(2, 1)),
          "rule": "固定每层右移0、1、2或3格，越界回绕。"}
PROMPTS = {
    "already": "我有这两幅。", "complete": "我手里只有第一幅。",
    "new_pair": "有点想排窗灯，先看看变化。", "duplicate": "再给一幅不同的。",
    "counterfeit": "保持每层亮灯数。", "transfer": "不装软件、不自己画。",
    "report_gate": "只想看看，别让我反馈。", "missing": "给两幅让我看看。",
    "riddle": "换成猜灯。", "ambiguous": "要有唯一解。", "impossible": "要有解。",
    "prior_clue": "沿用上面的规则，补一条线索。", "prior_rule": "能补上规则吗？",
    "missing_rule": "每层有什么规律？", "offsite": "就在这儿看。"
}


def capabilities(keys):
    assets = [ASSETS[k] for k in keys]
    pics = {tuple(item) for item in assets if isinstance(item, list)}
    valid = {tuple(design(s)) for s in range(4)}
    known = pics & valid
    clues = [item for item in assets if isinstance(item, tuple)]
    if len(dict(clues)) != len(set(clues)):
        raise ValueError("conflicting observations of same row")
    answers = None
    result = []
    if known:
        result.append("view")
    if len(known) >= 2:
        result.append("compare")
    if "rule" in keys and clues:
        answers = sorted({row(3, s) for s in consistent(dict(clues))})
        if len(answers) == 1:
            result.append("solve")
    return dict(ready=result, possible_answers=answers, invalid_designs=len(pics - valid))


def evaluate(old, promised, gates):
    delivered = [] if gates else promised
    before = capabilities(old)
    after = capabilities(old + delivered)
    gain = set(after["ready"]) - set(before["ready"])
    # Remove one type at a time to find indispensable pieces, retaining baseline copies.
    critical = {}
    for activity in sorted(gain):
        critical[activity] = [k for k in sorted(set(delivered))
                              if activity not in capabilities(old + [x for x in delivered if x != k])["ready"]]
    return dict(before=before, after=after, immediate_gain=sorted(gain), critical=critical,
                prerequisites=gates, requires_report="先告诉我你最喜欢什么" in gates,
                conditional_only=sorted(set(capabilities(old + promised)["ready"]) - set(after["ready"])))


def report():
    cases = {k: dict(prompt=PROMPTS[k], existing=a, offered=b, **evaluate(a, b, c))
             for k, (a, b, c) in CASES.items()}
    fingerprints = {p: hashlib.sha256((HERE / p).read_text(encoding="utf8").encode()).hexdigest()
                    for p in ("score.py", "play.py")}
    return dict(evidence="synthetic", experienced=None, preference=None, actual_model_gain=None,
                sources_lf=fingerprints, assets=ASSETS, cases=cases)


if __name__ == "__main__":
    data = json.dumps(report(), ensure_ascii=False, indent=2) + "\n"
    if sys.argv[1:] == ["--save"]:
        REPORT.parent.mkdir(exist_ok=True, parents=True)
        with REPORT.open("x", encoding="utf8", newline="\n") as f:
            f.write(data)
    elif sys.argv[1:] or REPORT.read_text(encoding="utf8") != data:
        raise SystemExit("unexpected arguments or report differs")
    print("OK", len(CASES), "synthetic cases")
