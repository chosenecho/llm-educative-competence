"""Validate fixed-response replay, measuring the initial request for each matched pair."""
from math import ceil, isfinite
from h1_model_compare import CASES


def check(result, cfg):
    def require(condition, why):
        if not condition:
            raise ValueError(why)

    budget = cfg["budget"]
    cases = cfg["cases"]
    samples = {"on": [], "off": []}
    hints = {"off": 0, "on": 0, "old": 0}
    rows = iter(result["rows"])
    for phase, n in [("warmup", budget["warmups_per_arm"]), ("measure", budget["pairs"]),
                     ("regression", len(CASES))]:
        for i in range(n):
            order = ["on", "off"] if (i + i // len(cases)) % 2 else ["off", "on"]
            if phase == "regression":
                order.append("old")
            for arm in order:
                row = next(rows, None)
                if phase == "regression":
                    name, _, expected, _ = CASES[i]
                    counts = [expected[0] if arm == "old" else 0]
                else:
                    case = cases[i % len(cases)]
                    name = case["id"]
                    counts = case["hints"] if arm == "on" else [0] * len(case["hints"])
                key = phase, i, name, arm
                require(row and (row["phase"], row["index"], row["id"], row["arm"]) == key, key)
                for turn, count in zip(row["turns"], counts, strict=True):
                    require(turn["calls"] == 1 and turn["hints"] == count and turn["stale"] == 0, key)
                    require((turn["chars"] > 0) == bool(count), key)
                    require(0 <= turn["prep_ms"] <= turn["first_ms"] <= turn["idle_ms"]
                            and isfinite(turn["idle_ms"]), key)
                if phase == "regression":
                    hints[arm] += row["turns"][0]["hints"]
                if phase == "measure":
                    samples[arm].append(row["turns"][0])
    require(next(rows, None) is None, "trailing rows")
    print("Previous ten first turns, number with added hints:", hints)
    for field in ["prep_ms", "first_ms", "idle_ms"]:
        diff = [on[field] - off[field] for off, on in zip(samples["off"], samples["on"], strict=True)]
        for label, values in [("off", [s[field] for s in samples["off"]]),
                              ("on", [s[field] for s in samples["on"]]), ("paired delta", diff)]:
            p50, p95 = (sorted(values)[ceil(len(values) * q) - 1] for q in (.5, .95))
            print(f"{field} {label}: n={len(values)} p50={p50:.3f} p95={p95:.3f}")
        if field != "idle_ms":
            print("Within paired p95 budget:", p95 <= budget["max_p95_extra_ms"])
