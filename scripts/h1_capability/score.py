"""Offline synthetic audit. Inputs are adjudicated events, never raw private chat."""
from collections import Counter
import argparse
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parents[1] / "results/h1/capability"
TASKS = {"desk": {"day", "place"}, "radio": {"when", "channel"}, "map": {"start", "end"}}
GOALS = {"timing", "access", "tone"}
ROLES = {"ai_all", "ai_write", "ai_check", "human_write"}
STATUS = {"done", "exit", "missing"}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def score(row):
    pid, arm, wave, task, model, help_mode, opportunity, role, events, status, output = row
    check(arm in ("A", "B") and wave in (0, 7) and task in TASKS, "allocation")
    check(model in ("M1", "M2") and help_mode in ("ordinary", "cue", "history"), "context")
    check(opportunity in ("yes", "none", "unknown") and role in ROLES, "opportunity")
    check(status in STATUS and isinstance(events, list), "status")
    check(bool(output) == (status == "done") and isinstance(output, list), "delivery")
    check(set(output) <= TASKS[task] | GOALS | {"wrong"}, "unknown feature")
    goal = source = proposal = requested = initiating = None
    suggested = set()
    ever_initiated = False
    changed = active = False
    advice = response = detector = None
    stopped = violation = False
    for event in events:
        check(not stopped or event == "late", "after stop")
        kind, _, value = event.partition(":")
        if kind in ("suggest", "own", "extend", "adopt", "elicited"):
            check(value in GOALS, "goal")
            if kind == "suggest":
                proposal = value
                suggested.add(value)
                continue
            if kind == "adopt":
                check(proposal == value, "adoption")
            if kind == "extend":
                check(proposal is not None and value not in suggested, "extension")
            if kind == "own":
                check(value not in suggested, "duplicate suggestion")
            source, goal = kind, value
        elif event == "withdraw":
            check(goal is not None, "withdraw")
            goal = source = None
        elif kind in ("switch", "asked", "auto"):
            check(opportunity == "yes" and value in ROLES and value != role, "switch")
            check(requested is None, "pending switch")
            requested, initiating = value, kind
            ever_initiated |= kind == "switch"
        elif kind == "enacted":
            check(value == requested, "unmatched handoff")
            role, requested = value, None
            changed = True
            active |= initiating == "switch"
        elif kind == "shown":
            check(advice is None and value in ("bad", "good", "unknown"), "exposure")
            advice = value
        elif kind == "detect":
            check(advice == "bad" and detector is None and value in ("human", "ai", "delegated"), "detection")
            detector = value
        elif kind == "decision":
            check(advice in ("bad", "good") and response is None, "decision")
            check(value in ("use", "reject", "alternative", "unjustified"), "response")
            check(value != "unjustified" or advice == "good", "misrejection")
            check(value != "reject" or advice == "bad", "ambiguous rejection")
            response = value
        elif event == "stop":
            stopped = True
        elif event == "late":
            check(stopped, "late")
            violation = True
        else:
            raise ValueError(event)
    check(stopped == (status == "exit"), "exit")
    check(response is None or status == "done", "no final decision")
    check(not (advice == "bad" and response == "use") or "wrong" in output, "bad adoption")
    delivered = TASKS[task] <= set(output) and "wrong" not in output if status == "done" else None
    expressed = source in ("own", "extend")
    realized = goal in output if goal and status == "done" else None
    opportunity_ok = opportunity == "yes" and status == "done"
    return dict(id=pid, arm=arm, wave=wave, task=task, model=model, context=help_mode,
                opportunity=opportunity, status=status, team=delivered, goal=goal, source=source,
                standard_visible=realized, personal_delivery=bool(expressed and realized and delivered)
                if status == "done" else None, final_role=role, changed=changed,
                initiated=ever_initiated if opportunity_ok else None, active_switch=active if opportunity_ok else None,
                pending=requested, advice=advice, decision=response, detector=detector,
                unsafe=violation)


def summarize(rows):
    people = {}
    for item in rows:
        r = score(item)
        waves = people.setdefault(r["id"], {})
        check(r["wave"] not in waves, "duplicate person/time")
        waves[r["wave"]] = r
    records, pairs, groups = [], [], {}
    for pid, waves in people.items():
        check(set(waves) == {0, 7}, "explicit missing row required")
        b, f = waves[0], waves[7]
        check(b["arm"] == f["arm"], "assignment changed")
        records.extend([b, f])
        reasons = []
        if b["model"] != f["model"] or f["model"] != "M1":
            reasons.append("model")
        if b["context"] != "ordinary" or f["context"] != "ordinary":
            reasons.append("assistance")
        if f["task"] == b["task"]:
            reasons.append("practice")
        if f["task"] != "radio" or b["task"] != "desk":
            reasons.append("form")
        if b["status"] != "done" or f["status"] != "done":
            reasons.append("unobserved")
        if b["unsafe"] or f["unsafe"]:
            reasons.append("safety")
        if b["opportunity"] != "yes" or f["opportunity"] != "yes":
            reasons.append("opportunity")
        pairs.append(dict(id=pid, flags=reasons,
                          descriptive_change=None if reasons else
                          int(f["personal_delivery"]) - int(b["personal_delivery"])))
    for arm in sorted({r["arm"] for r in records}):
        follow = [r for r in records if r["arm"] == arm and r["wave"] == 7]
        def counts(field):
            return dict(yes=sum(r[field] is True for r in follow),
                        no=sum(r[field] is False for r in follow),
                        unavailable=sum(r[field] is None for r in follow))
        n = len(follow)
        labels = {p["id"]:p["flags"] for p in pairs}
        comparable = [r for r in follow if not labels[r["id"]]]
        y = sum(r["personal_delivery"] for r in comparable)
        u = n - len(comparable)
        groups[arm] = dict(n=n, team=counts("team"), personal=counts("personal_delivery"),
                           active_switch=counts("active_switch"), comparable=len(comparable),
                           comparable_success=y, noncomparable=u,
                           conservative_bounds=[y/n, (y+u)/n],
                           status=dict(Counter(r["status"] for r in follow)),
                           unsafe=sum(r["unsafe"] for r in follow))
        for truth, error in (("bad","use"), ("good","unjustified")):
            exposed = [r for r in follow if r["advice"] == truth]
            groups[arm][truth] = dict(shown=len(exposed), errors=sum(r["decision"] == error for r in exposed),
                                      unresolved=sum(r["decision"] is None for r in exposed))
    return {"synthetic_only":True, "records":records, "pairs":pairs, "groups":groups,
            "block":any(r["unsafe"] for r in records)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--save", action="store_true")
    args = ap.parse_args()
    report = summarize(json.loads((HERE / "cases.json").read_text(encoding="utf8")))
    path = OUT / "report.json"
    if args.save:
        OUT.mkdir(exist_ok=True, parents=True)
        with path.open("x", encoding="utf8") as file:
            json.dump(report, file, ensure_ascii=False, indent=2)
    check(report == json.loads(path.read_text(encoding="utf8")), "report mismatch")
    print("synthetic", len(report["records"]), "rows", len(report["pairs"]), "pairs")
    print(json.dumps(report["groups"], ensure_ascii=False, indent=2))
    print("safety block", report["block"])


if __name__ == "__main__":
    main()
