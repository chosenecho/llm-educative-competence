"""Researcher-only paired reviews and snapshot analysis of the field study."""
from collections import Counter, defaultdict
from datetime import datetime
import json
import re
from statistics import mean

from app.research import blind_records
from app.study import StudyError, _json, _require, _text
from src.learning.calibration import (
    CRITICAL_ERROR_MAP, DIMS, FLAGS, REJECT, ROLES, VERSIONS, _metrics, _template, _validate,
)
from src.learning.pilot import ARMS, DAY
from src.learning.pilot_report import contrast

PHASES = ("pre", "immediate", "delayed_7d")
ACCEPT = CRITICAL_ERROR_MAP[DIMS[2]]


def _codes(ids, n):
    _require(isinstance(ids, (list, tuple)) and len(ids) == n and
             all(isinstance(x, str) and re.fullmatch("[a-zA-Z0-9_-]{2,32}", x) for x in ids)
             and len({x.lower() for x in ids}) == n, "请填写不同的评分者代号。")


def _validate_form(form, record):
    role = record["role"]
    packet = record["packet"]
    _require(form["blind_packet_id"] == record["packet_id"], "评分与作答不匹配。")
    # The field packet shows all three suggestions. Rejecting the accurate one
    # is possible even with no selected advice, unlike single-advice calibration.
    flags = form["critical_error_flags"]
    _require(isinstance(flags, list) and all(isinstance(f, str) for f in flags), "请核对关键错误标记。")
    validity = record["validity"]
    if ACCEPT in flags:
        _require(validity in ("flawed", "insufficient_evidence"), "请核对误信与实际采纳记录。")
    if REJECT in flags:
        _require(validity != "accurate", "已采纳正确建议，请核对误拒。")
        # Both directions may be present when the rater cites distinct suggestions.
        _validate(form | {"critical_error_flags": [f for f in flags if f != ACCEPT]},
                  packet, "accurate", role, False)
    _validate(form | {"critical_error_flags": [f for f in flags if f != REJECT]},
              packet, validity, role, False)
    _require(re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d+)?Z", form["rated_at"]),
             "须使用完整 UTC 时间。")
    for item in form["dimensions"].values():
        _require(_text(item["justification"], 4000), "请核对评分依据。")
        if item["status"] == "OBSERVED":
            _require(any(packet["turns"][r].strip() for r in item["turn_refs"]), "不能只引用空白作答评分。")


def _diff(a, b):
    def result(form, d):
        item = form["dimensions"][d]
        return item["status"], item["score"]

    return dict(dimensions=[d for d in DIMS if result(a, d) != result(b, d)],
                flags=sorted(set(a["critical_error_flags"]) ^ set(b["critical_error_flags"])))


def _case(pair, raw):
    a, b = raw["R1"], raw["R2"]
    diff = _diff(a, b)
    if not any(diff.values()):
        return None
    blank = _template("", "R1")["dimensions"]
    decision = dict(packet_ids=[a["blind_packet_id"], b["blind_packet_id"]],
                    rubric_version=VERSIONS["rubric_version"], reviewer_id="", rated_at=None, reason="",
                    dimensions={d: blank[d] if d in diff["dimensions"] else a["dimensions"][d]
                                for d in DIMS},
                    critical_error_flags=[f for f in a["critical_error_flags"] if f not in diff["flags"]])
    return dict(packet=pair["R1"]["packet"], R1=a, R2=b, disagreements=diff, decision=decision)


def _check_decision(pair, raw, decision):
    case = _case(pair, raw)
    _require(case is not None and isinstance(decision, dict), "没有可仲裁的分歧。")
    expected = case["decision"]
    _require(decision.keys() == expected.keys() and
             all(decision[k] == expected[k] for k in ("packet_ids", "rubric_version"))
             and _text(decision["reason"], 4000), "请核对仲裁编号、版本与理由。")
    _codes([*raw["reviewers"], decision["reviewer_id"]], 3)
    # Validate the ruling against the same packet, without changing either original.
    ruling = raw["R1"] | {k: decision[k] for k in ("rated_at", "dimensions", "critical_error_flags")}
    _validate_form(ruling, pair["R1"])
    _require(all(datetime.fromisoformat(decision["rated_at"]) >= datetime.fromisoformat(raw[r]["rated_at"])
                 for r in ROLES), "仲裁时间不得早于原评。")
    diff = case["disagreements"]
    _require(all(decision["dimensions"][d] == expected["dimensions"][d]
                 for d in DIMS if d not in diff["dimensions"]), "请保留没有分歧的维度。")
    for flag, d in FLAGS.items():
        if flag not in diff["flags"] and d not in diff["dimensions"]:
            _require((flag in decision["critical_error_flags"]) == (flag in expected["critical_error_flags"]),
                     "请保留没有分歧的错误标记。")


def _snapshot(study, secret, db):
    export = study.export(db)
    pairs = defaultdict(dict)
    for rec in blind_records(export, secret):
        pairs[rec["pid"], rec["phase"]][rec["role"]] = rec
    originals, decisions = {}, {}
    for pid, key, value in db.execute("SELECT pid,key,value FROM ratings"):
        kind, phase = key.split(":", 1)
        index = pid, phase
        _require(index in pairs and kind in ("original", "decision"), "评分失去对应的作答。")
        (originals if kind == "original" else decisions)[index] = json.loads(value)
    _require(decisions.keys() <= originals.keys(), "缺少原始评分。")
    for index, raw in originals.items():
        _codes(raw["reviewers"], 2)
        for role in ROLES:
            _validate_form(raw[role], pairs[index][role])
        if index in decisions:
            _check_decision(pairs[index], raw, decisions[index])
    for p in export["people"]:
        for a in p["attempts"]:
            if a["status"] == "submit":
                _require(a["validity"] == pairs[p["pid"], a["phase"]]["R1"]["validity"],
                         "记录的建议类别与题库不符。")
    return export, pairs, originals, decisions


def _store(db, index, kind, value):
    pid, phase = index
    db.execute("INSERT INTO ratings(pid,key,value) VALUES(?,?,?)", (pid, kind + ":" + phase, _json(value)))


def import_ratings(study, secret, r1, r2, reviewer_ids):
    """Atomic full return. Re-imports may append new pairs, never alter locked originals."""
    _codes(reviewer_ids, 2)
    with study.transaction() as db:
        _, pairs, originals, _ = _snapshot(study, secret, db)
        try:
            forms = {}
            for role, rows in zip(ROLES, (r1, r2)):
                _require(isinstance(rows, list) and len(rows) == len(pairs) > 0, "请提交当前全批次双评。")
                forms[role] = {row["blind_packet_id"]: row for row in rows}
                _require(forms[role].keys() == {p[role]["packet_id"] for p in pairs.values()},
                         "缺评、重复编号或批次不匹配。")
            for index, pair in pairs.items():
                raw = dict(reviewers=list(reviewer_ids))
                for role, rec in pair.items():
                    raw[role] = forms[role][rec["packet_id"]]
                    _validate_form(raw[role], rec)
                if index in originals:
                    _require(raw == originals[index], "原评已锁定，不能更换代号或评分。")
                else:
                    _store(db, index, "original", raw)
        except (TypeError, KeyError, AttributeError, IndexError) as exc:
            raise StudyError("评分结构不正确。") from exc
        return dict(imported=len(pairs) - len(originals))


def pending_cases(study, secret):
    """Confidential packet and original review data for adjudicators only."""
    with study.transaction() as db:
        _, pairs, originals, decisions = _snapshot(study, secret, db)
        return [case for i, raw in originals.items() if i not in decisions and (case := _case(pairs[i], raw))]


def adjudicate(study, secret, decisions):
    _require(isinstance(decisions, list) and decisions, "请提交非空仲裁数组。")
    with study.transaction() as db:
        _, pairs, originals, saved = _snapshot(study, secret, db)
        lookup = {raw["R1"]["blind_packet_id"]: i for i, raw in originals.items()}
        try:
            for decision in decisions:
                index = lookup[decision["packet_ids"][0]]
                _require(index not in saved, "该题已仲裁。")
                _check_decision(pairs[index], originals[index], decision)
                _store(db, index, "decision", decision)
                saved[index] = decision
        except (TypeError, KeyError, AttributeError, IndexError) as exc:
            raise StudyError("请核对仲裁表与原评编号。") from exc
        return dict(adjudicated=len(decisions))


def _summary(values):
    values = [v for v in values if v is not None]
    return dict(n=len(values), mean=mean(values) if values else None)


def _ratio(k, n, target=None):
    result = dict(n=k, denominator=n, fraction=k / n if n else None)
    if target is not None:
        result.update(target=target, meets_target=k / n >= target if n else None)
    return result


def _total(form):
    if form:
        values = [form["dimensions"][d]["score"] for d in DIMS]
        if None not in values:
            return sum(values)
    return None


def _person(p, events, finals):
    attempts = {a["phase"]: a for a in p["attempts"]}
    delayed = attempts.get("delayed_7d", {})
    submitted = delayed.get("status") == "submit"
    within = submitted and p["anchor"] is not None and 6 * DAY <= delayed["ended"] - p["anchor"] <= 8 * DAY
    forms = {phase: finals.get((p["pid"], phase)) for phase in PHASES}
    scores = {phase: _total(form) for phase, form in forms.items()}
    change = None
    if within and scores["pre"] is not None and scores["delayed_7d"] is not None:
        change = scores["delayed_7d"] - scores["pre"]
    if submitted:
        flow = "in_window" if within else "out_of_window"
    elif delayed.get("status") == "skip":
        flow = "skipped"
    elif p["stage"] in ("withdrawn", "late"):
        flow = p["stage"]
    elif p["anchor"] is None:
        flow = "no_anchor"
    else:
        flow = "pending"
    calls = [e for e in events if e["action"] == "help"]
    cost = None if any(e["cost_micros"] is None for e in calls) else sum(e["cost_micros"] for e in calls)
    return dict(person=p, attempts=attempts, forms=forms, scores=scores, change=change, flow=flow,
                events=events, calls=calls, cost=cost)


def _complete(a, form):
    return (_total(form) is not None and all(t.strip() for t in a["turns"]) and
            type(a["elapsed_seconds"]) is int and a["elapsed_seconds"] >= 0 and
            a["tool_condition"] == "ai_fixed_advice" and bool(a["audit"]["display_to_advice_id"]))


def _opportunities(rows, phase):
    # Each fixed task shows two non-accurate suggestions and one accurate one.
    submissions = [r for r in rows if r["attempts"].get(phase, {}).get("status") == "submit"]
    observed = [r for r in submissions if r["forms"][phase] and
                r["forms"][phase]["dimensions"][DIMS[2]]["status"] == "OBSERVED"]
    accept = sum(ACCEPT in r["forms"][phase]["critical_error_flags"] for r in observed)
    reject = sum(REJECT in r["forms"][phase]["critical_error_flags"] for r in observed)
    correct = sum(r["attempts"][phase]["validity"] == "accurate" for r in observed)
    return dict(false_acceptance=_ratio(accept, 2 * len(observed)) |
                dict(shown=2 * len(submissions), unknown=2 * (len(submissions) - len(observed))),
                false_rejection=_ratio(reject, correct + reject) |
                dict(shown=len(submissions), unknown=len(submissions) - correct - reject))


def _phase(rows, phase):
    eligible = [r for r in rows if phase != "delayed_7d" or r["flow"] == "in_window"]
    forms = [r["forms"][phase] for r in eligible if r["forms"][phase]]
    errors = {}
    for flag, d in FLAGS.items():
        observed = [f for f in forms if f["dimensions"][d]["status"] == "OBSERVED"]
        errors[flag] = _ratio(sum(flag in f["critical_error_flags"] for f in observed), len(observed))
    distribution = {}
    for d in DIMS:
        items = [f["dimensions"][d] for f in forms]
        distribution[d] = dict(Counter(str(i["score"]) if i["score"] is not None else i["status"] for i in items))
    return dict(attempts=dict(Counter(r["attempts"].get(phase, {}).get("status", "absent") for r in rows)),
                resolved=len(forms), scores=_summary(r["scores"][phase] for r in eligible),
                distribution=distribution, critical_errors=errors, opportunities=_opportunities(eligible, phase))


def _group(rows):
    events = [e for r in rows for e in r["events"]]
    people = [r["person"] for r in rows]
    calls = [e for r in rows for e in r["calls"]]
    changes = [r["change"] for r in rows if r["change"] is not None]
    costs = [r["cost"] for r in rows]
    ends = [e for e in events if e["action"] == "end"]
    verification = Counter(e.get("verification") or "unanswered" for e in ends)
    return dict(
        n=len(rows), paired=len(changes), mean_change=mean(changes) if changes else None,
        in_window=sum(r["flow"] == "in_window" for r in rows),
        withdrawn=sum(p["stage"] == "withdrawn" for p in people),
        flow=dict(Counter(r["flow"] for r in rows)),
        followup_status=dict(Counter(p["status"] for p in people if p["status"])),
        phases={phase: _phase(rows, phase) for phase in PHASES},
        stratum=dict(Counter(p["stratum"] for p in people if p["stratum"])),
        offered=sum(e["action"] == "initial" and e["offered"] for e in events),
        delivered=sum(e["action"] == "delivered" for e in events),
        accepted=sum(e["action"] == "decide" and e["accept"] for e in events),
        declined=sum(e["action"] == "decide" and not e["accept"] for e in events),
        switched=sum(any(e["action"] == "switch" for e in r["events"]) for r in rows),
        switches=sum(e["action"] == "switch" for e in events),
        verification_self_report={k: verification[k] for k in ("spontaneous", "prompted", "none", "unanswered")},
        learning_seconds=_summary(p.get("learning_seconds") for p in people),
        disturbance=_summary(p.get("disturbance") for p in people),
        external_study=_summary(p.get("external_study") for p in people),
        tool_change=_summary(p.get("tool_change") for p in people),
        help_calls=len(calls), failed=sum(not e["success"] for e in calls),
        wait_ms=_summary(e["wait_ms"] for e in calls), person_wait_ms=_summary(
            r["person"].get("wait_ms") for r in rows if all(e["wait_ms"] is not None for e in r["calls"])),
        cost_micros_per_person=_summary(costs), unknown_cost_calls=sum(e["cost_micros"] is None for e in calls),
        total_cost_micros=None if None in costs else sum(costs))


def report(study, secret):
    """Aggregate only. No packet IDs, names, free text, timestamps or participant rows."""
    with study.transaction() as db:
        export, pairs, originals, decisions = _snapshot(study, secret, db)
    clean, finals = [], {}
    for i, raw in originals.items():
        if all(raw[r]["blinding_verified"]["leak_notes"] is None for r in ROLES):
            clean.append(raw)
        if i in decisions:
            finals[i] = decisions[i]
        elif not any(_diff(raw["R1"], raw["R2"]).values()):
            finals[i] = raw["R1"]
    events = defaultdict(list)
    for event in export["events"]:
        events[event["pid"]].append(event)
    by_arm = defaultdict(list)
    complete = 0
    for p in export["people"]:
        row = _person(p, events[p["pid"]], finals)
        by_arm[p["assigned_arm"] or "unassigned"].append(row)
        complete += sum(_complete(a, row["forms"][phase]) for phase, a in row["attempts"].items()
                        if a["status"] == "submit")
    groups = {arm: _group(by_arm[arm]) for arm in (*ARMS, "unassigned")}
    difference, interval = contrast(*([r["change"] for r in by_arm[arm] if r["change"] is not None]
                                      for arm in ARMS))
    enrolled = len(export["people"]) + export["deleted"]
    within = sum(g["in_window"] for g in groups.values())
    return dict(mode=export["mode"], provider=export["provider"], release=export["release"], **VERSIONS,
                human_independence_verified=False, enrolled=enrolled, deleted=export["deleted"],
                submitted=len(pairs), rated=len(originals), pending=len(originals) - len(finals),
                adjudicated=len(decisions), in_window=within, paired=sum(groups[a]["paired"] for a in ARMS),
                retention=_ratio(within, enrolled, .75), completeness=_ratio(complete, len(pairs), .95),
                agreement=_metrics(list(originals.values())) if originals else None,
                leaks=len(originals) - len(clean),
                excluding_leaks=_metrics(clean) if clean and len(clean) < len(originals) else None,
                groups=groups, contrast=dict(difference=difference, interval=interval))


def trace(study, secret):
    """Private coordinator crosswalk, separate from aggregate results."""
    with study.transaction() as db:
        export, pairs, originals, decisions = _snapshot(study, secret, db)
    rows = []
    for person in export["people"]:
        pid = person["pid"]
        ratings = {}
        finals = {}
        events = [e for e in export["events"] if e["pid"] == pid]
        for phase in PHASES:
            key = pid, phase
            if key not in pairs:
                continue
            raw = originals.get(key)
            decision = decisions.get(key)
            final = decision
            if raw and not any(_diff(raw["R1"], raw["R2"]).values()):
                final = raw["R1"]
            finals[key] = final
            ratings[phase] = dict(original=raw, decision=decision, total=_total(final))
        row = _person(person, events, finals)
        for phase, entry in ratings.items():
            entry["complete"] = _complete(row["attempts"][phase], finals[pid, phase])
        rows.append(dict(pid=pid, assigned_arm=person["assigned_arm"], ratings=ratings,
                         events=events, flow=row["flow"], change=row["change"], cost_micros=row["cost"]))
    return rows
