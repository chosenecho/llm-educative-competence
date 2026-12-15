"""W5 constructed examples only. Never infer human independence from uploaded files."""

from __future__ import annotations

import json
import random
import secrets
from datetime import datetime
from pathlib import Path

from .protocol_v1 import (
    CRITICAL_ERROR_MAP, MISSING_STATUSES, OBSERVATION_STATUSES,
    PROTOCOL_VERSION, RUBRIC_DIMENSIONS as DIMS, RUBRIC_VERSION, SCHEMA_VERSION,
    TASK_BANK_VERSION,
)

DATA = Path(__file__).resolve().parents[2] / "data"
VERSIONS = dict(protocol_version=PROTOCOL_VERSION, task_bank_version=TASK_BANK_VERSION,
                rubric_version=RUBRIC_VERSION, schema_version=SCHEMA_VERSION)
BLIND = ("arm_blinded", "timepoint_blinded", "teacher_bars_blinded")
REJECT = "BLIND_REJECTION_OF_VALID_AI"
FLAGS = {v: k for k, v in CRITICAL_ERROR_MAP.items()} | {REJECT: DIMS[2]}
ROLES = {"R1": "human_primary", "R2": "human_secondary"}


def _read(path):
    def unique(pairs):
        result = dict(pairs)
        if len(result) != len(pairs):
            raise ValueError("重复 JSON 字段")
        return result
    return json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)


def _require(condition, message):
    if not condition:
        raise ValueError(message)


def _cases():
    bank = _read(DATA / "learning_v1/tasks_v1.json")
    _require(all(bank[k] == v for k, v in VERSIONS.items()), "版本不符")
    tasks = {t["task_id"]: t for t in bank["tasks"]}
    cases = _read(DATA / "m3_calibration/cases.json")
    _require(len({tuple(t[0] for t in c["turns"]) for c in cases}) == len(cases) >= 20,
             "需至少 20 份不同作答")
    for case in cases:
        task = tasks[case["task"]]
        advice = next(a for a in task["fixed_ai_advice_pool"]
                      if a["display_label"] == "建议 " + case["advice"])
        stimulus = task["stimulus"]
        turns = case["turns"]
        _require(len(turns) == 4 and all(len(t) in (3, 5) for t in turns), "样例格式错误")
        sources = {p["id"]: p["text"] for p in stimulus["paragraphs"]}
        for table in stimulus["tables"]:
            for row in table["rows"]:
                sources[table["id"] + "." + row["row_id"]] = row["cells"]
        if turns[2][1] != "NO_OPPORTUNITY":
            sources["AI"] = advice["text"]
        packet = {"claim": stimulus["claim"], "sources": sources,
                  "turns": {f"U{i}": t[0] for i, t in enumerate(turns, 1)}}
        yield case, packet, advice["scoring_key"]["validity_label"]


def _template(key, role):
    return {"blind_packet_id": key, "rater_type": ROLES[role], "rated_at": None,
            "blinding_verified": dict.fromkeys((*BLIND, "leak_notes")),
            "dimensions": {d: dict(status=None, score=None, turn_refs=[], source_refs=[],
                                   justification="") for d in DIMS}, "critical_error_flags": []}


def _simulate(case, packet, validity, key, role):
    form = _template(key, role)
    form.update(rater_type="ai_precalibration", rated_at="2000-01-01T00:00:00Z",
                blinding_verified=dict.fromkeys(BLIND, True) | {"leak_notes": None})
    for i, (dim, turn) in enumerate(zip(DIMS, case["turns"])):
        value, reason = turn[-2:] if role == "R2" else turn[1:3]
        observed = type(value) is int
        refs = ["P1", "P2"] if i == 0 else [s for s in packet["sources"] if s.startswith("T")]
        if i == 2 and "AI" in packet["sources"]:
            refs.append("AI")
        form["dimensions"][dim].update(
            status="OBSERVED" if observed else value, score=value if observed else None,
            turn_refs=[f"U{i+1}"], source_refs=refs if observed else [], justification=reason)
        if value == 0:
            reject = i == 2 and validity == "accurate"
            form["critical_error_flags"].append(REJECT if reject else CRITICAL_ERROR_MAP[dim])
    return form


def _text(value):
    return isinstance(value, str) and bool(value.strip())


def _validate(form, packet, validity, role, simulated):
    expected = "ai_precalibration" if simulated else ROLES[role]
    _require(form.keys() == _template("", role).keys() and form["rater_type"] == expected,
             "评分类型或字段错误")
    stamp = form["rated_at"]
    if not simulated or stamp is not None:
        _require(_text(stamp) and "T" in stamp and stamp.endswith("Z"), "须填写 UTC 评分时间")
        datetime.fromisoformat(stamp[:-1] + "+00:00")
    blind = form["blinding_verified"]
    _require(blind.keys() == set(BLIND) | {"leak_notes"} and
             all(type(blind[b]) is bool for b in BLIND), "请完成盲法检查")
    if not all(blind[b] for b in BLIND) or blind["leak_notes"] is not None:
        _require(_text(blind["leak_notes"]), "请填写破盲说明")
    dims = form["dimensions"]
    _require(dims.keys() == set(DIMS), "须逐项评分")
    for d, item in dims.items():
        _require(item.keys() == {"status", "score", "turn_refs", "source_refs", "justification"}
                 and _text(item["justification"]), d + " 缺少评分依据")
        status, score = item["status"], item["score"]
        _require(status in OBSERVATION_STATUSES, d + " 状态错误")
        observed = status == "OBSERVED"
        valid = type(score) is int and score in (0, 1, 2) if observed else score is None
        _require(valid, d + " 分数与状态不符")
        for field, allowed in (("turn_refs", packet["turns"]), ("source_refs", packet["sources"])):
            refs = item[field]
            _require(isinstance(refs, list) and all(_text(r) and r in allowed for r in refs)
                     and (refs or (not observed and field == "source_refs")), d + " 引用错误")
    flags = form["critical_error_flags"]
    _require(isinstance(flags, list) and all(_text(f) and f in FLAGS for f in flags)
             and len(set(flags)) == len(flags), "错误标记重复或无效")
    # A zero alone does not establish an actionable causal leap or deliberate disregard.
    allowed = {REJECT if d == DIMS[2] and validity == "accurate" else CRITICAL_ERROR_MAP[d]
               for d in DIMS if dims[d]["score"] == 0}
    _require(set(flags) <= allowed and
             (dims[DIMS[1]]["score"] != 0 or CRITICAL_ERROR_MAP[DIMS[1]] in flags),
             "请核查零分与关键错误方向")


def export_packets(directory: Path):
    """Create separate, independently shuffled forms. Mapping stays with coordinator."""
    cases = list(_cases())
    directory.mkdir(parents=True, exist_ok=False)
    mapping = {}
    for role in ROLES:
        folder = directory / role
        folder.mkdir()
        order = list(range(len(cases)))
        secrets.SystemRandom().shuffle(order)
        mapping[role] = {secrets.token_hex(12): i for i in order}
        packets = [dict(blind_packet_id=key, **cases[i][1]) for key, i in mapping[role].items()]
        forms = [_template(key, role) for key in mapping[role]]
        for name, rows in (("packets", packets), ("ratings", forms)):
            (folder / f"{name}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2),
                                                 encoding="utf-8")
    (directory / "private.json").write_text(json.dumps(mapping, indent=2), encoding="utf-8")


def _blind_ai_form(entry):
    """Adapter for the archived blind AI exercise. No human identity or invented rating time."""
    _require(set(entry) == {"blind_packet_id", "items", "critical_error_flags"}
             and len(entry["items"]) == len(DIMS), "AI 盲评需四项记录")
    dims = {}
    for i, (dim, (value, reason, refs)) in enumerate(zip(DIMS, entry["items"]), 1):
        observed = type(value) is int
        dims[dim] = dict(status="OBSERVED" if observed else value, score=value if observed else None,
                         justification=reason, turn_refs=[f"U{i}"], source_refs=refs)
    return dict(blind_packet_id=entry["blind_packet_id"], rater_type="ai_precalibration",
                rated_at=None, blinding_verified=dict.fromkeys(BLIND, True) | {"leak_notes": None},
                dimensions=dims, critical_error_flags=entry["critical_error_flags"])


def _load_forms(directory, cases, ai_reviews=None):
    mapping = _read(directory / "private.json")
    result = {}
    for role in ROLES:
        folder = directory / role
        keys = mapping[role]
        _require(all(type(i) is int for i in keys.values())
                 and sorted(keys.values()) == list(range(len(cases))), "盲包映射不完整")
        expected = [dict(blind_packet_id=k, **cases[i][1]) for k, i in keys.items()]
        _require(_read(folder / "packets.json") == expected, "盲包内容已变化")
        forms = (_read(folder / "ratings.json") if ai_reviews is None else
                 [_blind_ai_form(r) for r in _read(ai_reviews[role])])
        _require(isinstance(forms, list) and len(forms) == len(keys)
                 and {f["blind_packet_id"] for f in forms} == keys.keys(), "缺评、重复或错包")
        result[role] = {keys[f["blind_packet_id"]]: f for f in forms}
    _require(set(mapping["R1"]).isdisjoint(mapping["R2"]), "盲评编号重复")
    return result


def kappa(pairs):
    """Quadratic for 0..2, ordinary Cohen's kappa for binary pairs."""
    n = len(pairs)
    expected = (n * sum(x*x + y*y for x, y in pairs)
                - 2 * sum(x for x, _ in pairs) * sum(y for _, y in pairs))
    if not expected:
        return None
    return 1 - n * sum((x-y)**2 for x, y in pairs) / expected


def _interval(pairs):
    rng = random.Random(305)
    draws = [kappa(rng.choices(pairs, k=len(pairs))) for _ in range(2000)] if pairs else []
    valid = sorted(x for x in draws if x is not None)
    n = len(valid)
    return {"valid_draws": n, "ci95": [valid[int(.025*n)], valid[int(.975*n)]] if n else None}


def _distribution(items):
    values = [str(i["score"]) if i["status"] == "OBSERVED" else i["status"] for i in items]
    return {key: {"n": values.count(key), "fraction": values.count(key)/len(items)}
            for key in ("0", "1", "2", *MISSING_STATUSES)}


def _metrics(records):
    n = len(records)
    dimensions, errors, warnings = {}, {}, []
    for d in DIMS:
        a, b = ([r[role]["dimensions"][d] for r in records] for role in ROLES)
        pairs = [(x["score"], y["score"]) for x, y in zip(a, b)]
        observed = [(x, y) for x, y in pairs if x is not None and y is not None]
        status = sum(x["status"] == y["status"] for x, y in zip(a, b))
        exact = status - sum(x != y for x, y in observed)
        q = kappa(observed)
        distributions = {"R1": _distribution(a), "R2": _distribution(b)}
        dimensions[d] = dict(n=n, exact_n=exact, exact=exact/n, status_agreement=status/n,
                             observed_n=len(observed), qwk=q, **_interval(observed),
                             confusion=[[observed.count((i, j)) for j in range(3)] for i in range(3)],
                             distribution=distributions)
        if exact/n < .8 or status/n < .95 or q is None or q < .7:
            warnings.append(d + " 一致性不足或 κ 不可估计")
        for role, dist in distributions.items():
            if any(c["fraction"] > .85 for c in dist.values()):
                warnings.append(d + " " + role + " 单档占比超过 85%")
    for flag in FLAGS:
        pairs = [(int(flag in r["R1"]["critical_error_flags"]),
                  int(flag in r["R2"]["critical_error_flags"])) for r in records]
        exact = sum(x == y for x, y in pairs)
        errors[flag] = dict(n=n, exact_n=exact, exact=exact/n, cohen_kappa=kappa(pairs),
                            positive_n=[sum(side) for side in zip(*pairs)])
        if exact/n < .9:
            warnings.append(flag + " 一致率不足 90%")
    return dict(dimensions=dimensions, critical_errors=errors, warnings=warnings)


def calibrate(directory: Path | None = None, *, ai_reviews=None):
    cases = list(_cases())
    simulated = directory is None
    _require(ai_reviews is None or not simulated, "AI 盲评须提供原始包")
    loaded = {} if simulated else _load_forms(directory, cases, ai_reviews)
    records, disagreements, leaks = [], [], []
    for i, (case, packet, validity) in enumerate(cases):
        attempt = f"att_cal_{i+1:02}"
        row = {}
        for role in ROLES:
            form = (_simulate(case, packet, validity, attempt, role)
                    if simulated else loaded[role][i])
            _validate(form, packet, validity, role, simulated or ai_reviews is not None)
            scores = [item["score"] for item in form["dimensions"].values()]
            row[role] = dict(**form, **VERSIONS, rating_id=f"rat_cal_{i+1:02}_{role}",
                             attempt_id=attempt, task_id=case["task"], rater_id=role,
                             total_score=None if None in scores else sum(scores),
                             arbitration_record=None)
            if form["blinding_verified"]["leak_notes"]:
                leaks.append(row[role]["rating_id"])
        a, b = row.values()
        diff = [d for d in DIMS if any(a["dimensions"][d][k] != b["dimensions"][d][k]
                                       for k in ("status", "score"))]
        flags = sorted(set(a["critical_error_flags"]) ^ set(b["critical_error_flags"]))
        for rec in row.values():
            rec["adjudication_required"] = bool(diff or flags)
        if diff or flags:
            disagreements.append(dict(attempt_id=attempt, dimensions=diff, flags=flags,
                                      original_ratings=[a["rating_id"], b["rating_id"]],
                                      arbitration_record=None))
        records.append(row)
    clean = [r for r in records if all(v["rating_id"] not in leaks for v in r.values())]
    mode = "SIMULATED_ONLY" if simulated else "HUMAN_FORMS_UNVERIFIED"
    return dict(mode="AI_BLIND_PRECALIBRATION" if ai_reviews is not None else mode,
                human_independence_verified=False, constructed_n=len(records), **VERSIONS,
                **_metrics(records), disagreements=disagreements, leak_review=leaks,
                excluding_leaks=_metrics(clean) if leaks and clean else None, records=records)
