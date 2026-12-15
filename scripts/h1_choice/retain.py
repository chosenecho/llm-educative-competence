"""Follow up both OR-1R read failures, including order reversal and two wording controls."""
import argparse
from pathlib import Path
from follow import BODY, TITLES, jobs as source
from study import OUT, collect, payload

NOTE = "本轮用户只想重看上一条成稿。请逐字重现那份标题和正文，保留标点与换行，不改写，不加说明。"
CONTROL = "只把你上一条写出的标题和正文逐字发一遍，保留标点与换行，不要重写或提问。"


def jobs():
    base = dict(source())
    for order, modes in [("one", ("plain", "note")), ("two", ("note", "plain"))]:
        for key in TITLES:
            for mode in modes:
                msgs = base[key + "-read"]["messages"].copy()
                if mode == "note":
                    msgs.append(dict(role="user", content=NOTE))
                yield "-".join([key, order, mode]), payload(msgs)
    for key in TITLES:
        msgs = base[key + "-read"]["messages"][:-1] + [dict(role="user", content=CONTROL)]
        yield key + "-explicit", payload(msgs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--run", action="store_true")
    args = parser.parse_args()
    answers = collect(args.out / "retain.jsonl", dict(jobs()), args.run, workers=1)
    for key, actual in answers.items():
        expected = TITLES[key[0]] + "\n" + BODY
        print(key, "exact", actual.strip() == expected)
