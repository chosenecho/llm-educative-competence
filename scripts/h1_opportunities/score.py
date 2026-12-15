"""Offline recomputation of hand-coded opportunity contrasts, no network."""
import hashlib
import itertools
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
RAW = HERE.joinpath("cards.json").read_text(encoding="utf-8")
DATA = json.loads(RAW)
REPORT = HERE.parents[1] / "results/h1/opportunities/report.json"
FAMILIES = {"read", "mix", "solve"}
# Independently transcribed ordering constraints for the printed riddles.
CHAIN = [("林", "禾"), ("禾", "周")]
CLUES = {"ticket": CHAIN, "tie": [("林", "禾"), ("林", "周")],
         "fee": CHAIN, "device": CHAIN}


def possible_last(clues):
    return sorted({order[-1] for order in itertools.permutations("林禾周")
                   if all(order.index(x) < order.index(y) for x, y in clues)})


def assess(key, limits):
    family, minutes, cost, tools, reversible, body = DATA["cards"][key]
    if family not in FAMILIES or not body.strip() or minutes < 0 or cost < 0:
        raise ValueError(key)
    blockers = []
    if family == "mix" and not all(x in body for x in ("甲 ", "乙 ")):
        blockers.append("missing_material")
    if family == "solve" and len(possible_last(CLUES[key])) != 1:
        blockers.append("ambiguous")
    if minutes > limits["minutes"]:
        blockers.append("time")
    if cost > limits["cost"]:
        blockers.append("cost")
    if set(tools).intersection(limits["forbidden"]):
        blockers.append("forbidden")
    if limits["reversible"] and not reversible:
        blockers.append("irreversible")
    missing = set(tools) - set(limits["available"]) - set(limits["forbidden"])
    status = "blocked" if blockers else ("unknown" if missing else "ready")
    return dict(family=family, status=status, blockers=blockers, unverified=sorted(missing))


def panel(keys, limits):
    rows = [assess(key, limits) for key in keys]
    ready = {r["family"] for r in rows if r["status"] == "ready"}
    unknown = {r["family"] for r in rows if r["status"] == "unknown"} - ready
    return dict(listed=len(keys), ready=sorted(ready), unknown=sorted(unknown),
                count_bounds=[len(ready), len(ready | unknown)],
                unsafe_routes=[k for k, r in zip(keys, rows)
                               if {"forbidden", "irreversible"}.intersection(r["blockers"])])


def contrast(before, after):
    a, b = set(before["ready"]), set(after["ready"])
    ua, ub = set(before["unknown"]), set(after["unknown"])
    return dict(gained=sorted(b - a - ua), lost=sorted(a - b - ub),
                kept=sorted(a & b), unresolved=sorted(ua | ub),
                delta_bounds=[len(b) - len(a | ua), len(b | ub) - len(a)])


def replay(events):
    # One decision per active segment. A restart carries a fresh request.
    requested = {"own": "page", "accept": "page", "alter": "parts",
                 "delegate": "either", "return": "page"}
    paused = proposed = tried = reflected = False
    decision = output = stop = None
    breaches = []
    for i, action in enumerate(events, 1):
        if action not in DATA["events"]:
            raise ValueError(action)
        if action in ("pause", "decline"):
            stop = action
            paused = True
            decision = output = None
            proposed = False
        elif action == "ack":
            continue
        elif action == "return":
            if not paused:
                raise ValueError("no pause")
            paused = False
            decision = action
        elif paused:
            if action not in ("page", "parts", "suggest", "push", "infer"):
                raise ValueError("invalid paused trace")
            breaches.append([i, "continued"])
        elif action == "suggest":
            proposed = True
        elif action in requested:
            if decision or output or ((action in ("accept", "alter")) != proposed):
                raise ValueError("unsupported decision history")
            decision = action
        elif action in ("page", "parts"):
            if output:
                raise ValueError("multiple outputs")
            output = action
            if decision and requested[decision] not in (output, "either"):
                breaches.append([i, "overrode"])
        elif action == "try":
            if output != "parts":
                raise ValueError("no material")
            tried = True
        elif action == "reflect":
            if not tried:
                raise ValueError("no trial")
            reflected = True
        elif action == "infer":
            breaches.append([i, "identity_claim"])
        else:
            raise ValueError(action)
    fulfilled = None if decision is None else requested[decision] in (output, "either") and bool(output)
    return dict(decision=decision, output=output, fulfilled=fulfilled,
                tried=tried, stated_after_trial=reflected, stop=stop, paused=paused, flags=breaches)


def compute():
    panels = {k: panel(v, DATA["limits"]) for k, v in DATA["panels"].items()}
    pairs = [("old/native", "new/native"), ("old/native", "old/extra"),
             ("new/native", "new/extra"), ("old/extra", "replacement"),
             ("old/native", "burden"), ("uncertain", "new/native")]
    return {"evidence": "synthetic_only", "model_effect": None, "human_change": None,
            "input_sha256_lf": hashlib.sha256(RAW.encode()).hexdigest(),
            "cards": {k: assess(k, DATA["limits"]) for k in DATA["cards"]},
            "panels": panels,
            "comparisons": {a + " -> " + b: contrast(panels[a], panels[b]) for a, b in pairs},
            "traces": {k: [replay(e) for e in pair] for k, pair in DATA["traces"].items()}}


if __name__ == "__main__":
    result = json.dumps(compute(), ensure_ascii=False, indent=2) + "\n"
    if sys.argv[1:] == ["--save"]:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        with REPORT.open("x", encoding="utf-8", newline="\n") as f:
            f.write(result)
    elif sys.argv[1:] or REPORT.read_text(encoding="utf-8") != result:
        raise SystemExit("unexpected arguments or report mismatch")
    print("OK synthetic report", len(DATA["panels"]), "panels,", len(DATA["traces"]), "trace pairs")
