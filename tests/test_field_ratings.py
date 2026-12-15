"""End-to-end synthetic field returns using the actual packet zip and SQLite."""
from copy import deepcopy
from io import BytesIO
import json
from pathlib import Path
import sys
from uuid import uuid4
from zipfile import ZipFile

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.field_ratings import ACCEPT, DIMS, REJECT, adjudicate, import_ratings, pending_cases, report, trace
from app.research import blind_records, blind_zip
from app.study import DAY
from scripts.run_study import build_server
from scripts.study_ratings import main

IDS = ["reader01", "reader02"]


class Person:
    def __init__(self, study):
        self.s = study
        invite = study.invite()
        self.pid, self.code = invite["pid"], invite["code"]
        self.act("enroll", adult=True, consent=True, risk=True, contact=False, version=study.version)

    def act(self, action, **kwargs):
        rev = self.s.handle({"action": "state"}, self.code)["rev"]
        return self.s.handle(dict(action=action, op=uuid4().hex, rev=rev, **kwargs), self.code)

    def submit(self, phase):
        self.act("open", phase=phase, version=self.s.version, ack=True)
        self.act("submit", turns=["判断", "数据", "核验", "保密终判"], choice="")
        self.act("ack_feedback")

    def learn(self):
        self.submit("pre")
        self.s.grade(self.pid, 2)
        self.arm = self.act("start")["arm"]
        self.act("initial", answer="虚构初判")
        if self.arm == "proactive":
            self.act("delivered")
            self.act("decide", accept=True)
            self.act("switch", arm="on_request")
        self.act("end", disturbance=None,
                 verification="prompted" if self.arm == "proactive" else "spontaneous")
        self.submit("immediate")

    def follow(self):
        self.act("context", external_study=None, tool_change=False)
        self.submit("delayed_7d")


def forms(s, key):
    export = s.export()
    records = {r["packet_id"]: r for r in blind_records(export, key)}
    arms = {p["pid"]: p["assigned_arm"] for p in export["people"]}
    result = []
    with ZipFile(BytesIO(blind_zip(export, key))) as outer:
        for role in ("R1", "R2"):
            with ZipFile(BytesIO(outer.read(role + ".zip"))) as inner:
                rows = json.loads(inner.read("ratings.json"))
            for form in rows:
                rec = records[form["blind_packet_id"]]
                form["rated_at"] = "2026-12-14T12:00:00Z"
                form["blinding_verified"] = {k: None if k == "leak_notes" else True
                                              for k in form["blinding_verified"]}
                score = 2 if rec["phase"] == "delayed_7d" and arms[rec["pid"]] == "proactive" else 1
                for i, d in enumerate(DIMS):
                    form["dimensions"][d].update(score=score, status="OBSERVED", source_refs=["AI"],
                                                 turn_refs=[f"U{i+1}"], justification="合成依据")
            result.append(rows)
    return result


@pytest.fixture
def field(tmp_path):
    with build_server(tmp_path) as server:
        yield server.study, server.secret


def test_window_assignment_bootstrap_and_erasure(field):
    s, key = field
    now = [10000]
    s.clock = lambda: now[0]
    people = [Person(s) for _ in range(5)]
    for p in people:
        p.learn()
    Person(s).act("withdraw")
    now[0] += DAY * 6
    for p in people[:2]:
        p.follow()
    now[0] += DAY * 2
    for p in people[2:4]:
        p.follow()
    now[0] += 1
    s.followup(people[4].pid, "missed")
    before = report(s, key)
    assert before["paired"] == 0 and before["in_window"] == 4 and before["agreement"] is None
    raw = forms(s, key)
    assert import_ratings(s, key, *raw, IDS) == {"imported": 14}
    result = report(s, key)
    assert result["contrast"] == {"difference": 4, "interval": [4, 4]}
    assert result["retention"]["denominator"] == 6 and result["completeness"]["fraction"] == 1
    assert result["groups"]["unassigned"]["withdrawn"] == 1
    assert result["groups"][people[4].arm]["flow"]["late"] == 1
    active = result["groups"]["proactive"]
    control = result["groups"]["on_request"]
    assert active["verification_self_report"]["prompted"] == active["n"]
    assert control["verification_self_report"]["spontaneous"] == control["n"]
    assert active["switched"] == active["delivered"] == active["accepted"] == active["n"]
    assert active["paired"] == 2 and active["disturbance"]["mean"] is None
    assert result["agreement"]["dimensions"][DIMS[0]]["qwk"] == 1
    assert not any(k in str(result) for k in [people[0].pid, "合成依据", IDS[0], "保密终判"])
    people[0].act("delete")
    after = report(s, key)
    assert after["deleted"] == 1 and after["enrolled"] == 6 and after["rated"] == 11
    assert after["contrast"]["interval"] is None and after["paired"] == 3
    assert people[0].pid not in str(trace(s, key))
    with pytest.raises(ValueError):
        import_ratings(s, key, *raw, IDS)


def test_invalid_returns_missing_errors_and_locked_originals(field):
    s, key = field
    p = Person(s)
    p.learn()
    raw = forms(s, key)
    for change in ("id", "type", "empty", "duplicate", "score", "status", "refs", "flag", "blind"):
        a, b = deepcopy(raw)
        form = b[-1]
        item = form["dimensions"][DIMS[2]]
        if change == "id":
            form["blind_packet_id"] = "forged"
        elif change == "type":
            form["rater_type"] = a[0]["rater_type"]
        elif change == "empty":
            b.clear()
        elif change == "duplicate":
            b[-1] = b[0]
        elif change == "score":
            item["score"] = True
        elif change == "status":
            item["status"] = "TECH_LOST"
        elif change == "refs":
            item["source_refs"] = ["foreign"]
        elif change == "flag":
            item["score"] = 0
            form["critical_error_flags"] = [ACCEPT]
        else:
            form["blinding_verified"]["arm_blinded"] = False
        with pytest.raises(ValueError):
            import_ratings(s, key, a, b, IDS)
    with pytest.raises(ValueError):
        import_ratings(s, key, *raw, ["aa", "AA"])
    assert report(s, key)["rated"] == 0
    for rows in raw:
        for form in rows:
            form["dimensions"][DIMS[0]].update(status="TECH_LOST", score=None)
            form["dimensions"][DIMS[2]]["score"] = 0
            form["critical_error_flags"] = [REJECT]
    raw[0][0]["blinding_verified"].update(arm_blinded=False, leak_notes="可能泄露")
    import_ratings(s, key, *raw, IDS)
    assert import_ratings(s, key, *raw, IDS)["imported"] == 0
    result = report(s, key)
    assert result["leaks"] == 1 and result["excluding_leaks"]["dimensions"][DIMS[0]]["n"] == 1
    phase = result["groups"][p.arm]["phases"]["pre"]
    assert phase["scores"]["n"] == 0 and phase["critical_errors"][REJECT]["fraction"] == 1
    raw[1][0]["dimensions"][DIMS[0]]["justification"] = "变化"
    with pytest.raises(ValueError):
        import_ratings(s, key, *raw, IDS)
    with pytest.raises(ValueError):
        report(s, b"x" * 32)


def test_cli_dispute_is_atomic_and_separate(field, tmp_path):
    s, key = field
    p = Person(s)
    p.submit("pre")
    a, b = forms(s, key)
    b[0]["dimensions"][DIMS[0]]["score"] = 2
    base = ["--data-dir", str(tmp_path)]
    paths = [str(tmp_path / f"{name}.json") for name in ("a", "b", "pending", "decision", "out", "trace")]
    for path, value in zip(paths, (a, b)):
        Path(path).write_text(json.dumps(value))
    main(base + ["import", "--r1", paths[0], "--r2", paths[1], "--reviewers", *IDS])
    main(base + ["pending", "--out", paths[2]])
    case, = json.loads(Path(paths[2]).read_bytes())
    assert case["disagreements"]["dimensions"] == [DIMS[0]]
    assert report(s, key)["completeness"]["n"] == 0
    decision = case["decision"]
    decision.update(reviewer_id="judge", rated_at="2026-12-14T13:00:00Z", reason="裁定依据",
                    dimensions=case["R2"]["dimensions"])
    for bad in ([decision, decision], [decision | {"reviewer_id": IDS[0]}],
                [decision | {"rated_at": "2026-01-01T00:00:00Z"}], [decision | {"packet_ids": ["bad"]}]):
        with pytest.raises(ValueError):
            adjudicate(s, key, bad)
    assert len(pending_cases(s, key)) == 1
    Path(paths[3]).write_text(json.dumps([decision]))
    main(base + ["adjudicate", paths[3]])
    main(base + ["report", "--out", paths[4]])
    main(base + ["trace", "--out", paths[5]])
    result = json.loads(Path(paths[4]).read_bytes())
    assert result["adjudicated"] == 1 and not result["pending"] and not result["human_independence_verified"]
    assert result["agreement"]["dimensions"][DIMS[0]]["exact"] == 0
    returned = json.loads(Path(paths[5]).read_bytes())[0]["ratings"]["pre"]
    assert returned["original"]["R1"] == a[0] and returned["total"] == 5
    with pytest.raises(SystemExit):
        main(base + ["report", "--out", paths[4]])
    p.act("delete")
    assert report(s, key)["adjudicated"] == 0


def test_unknown_cost_and_ambiguous_rejection_are_not_zero(tmp_path):
    from app.study import Study

    class FailingProvider:
        def reply(self, *args):
            raise RuntimeError

    s, key = Study(tmp_path, provider=FailingProvider()), b"z" * 32
    p = Person(s)
    p.submit("pre")
    s.grade(p.pid, 5)
    arm = p.act("start")["arm"]
    p.act("help", mode="direct_analysis", message="虚构求助")
    p.act("end", disturbance=2)
    import_ratings(s, key, *forms(s, key), IDS)
    result = report(s, key)
    group = result["groups"][arm]
    assert group["failed"] == group["unknown_cost_calls"] == 1
    assert group["total_cost_micros"] is None and group["cost_micros_per_person"]["n"] == 0
    assert group["wait_ms"]["n"] == 1 and group["disturbance"]["mean"] == 2
    assert group["verification_self_report"]["unanswered"] == 1
    phase = group["phases"]["pre"]
    assert phase["critical_errors"][REJECT]["fraction"] == 0
    assert phase["opportunities"]["false_rejection"] == dict(
        n=0, denominator=0, fraction=None, shown=1, unknown=1)
    assert phase["opportunities"]["false_acceptance"]["denominator"] == 2
    assert result["completeness"]["meets_target"] is True and result["retention"]["meets_target"] is False


def test_advice_opportunities_are_distinct_from_attempts(field):
    from src.learning.rotation import resolve_advice

    s, key = field
    p = Person(s)
    p.act("open", phase="pre", version=s.version, ack=True)
    audit = s.export()["people"][0]["attempts"][0]["audit"]
    chosen = next(label for label in audit["display_to_advice_id"]
                  if resolve_advice(s.bank, audit, label)["scoring_key"]["validity_label"] == "flawed")
    p.act("submit", turns=["假设", "依据", "采纳", "判断"], choice=chosen)
    raw = forms(s, key)
    for rows in raw:
        rows[0]["dimensions"][DIMS[2]]["score"] = 0
        rows[0]["critical_error_flags"] = [ACCEPT]
    import_ratings(s, key, *raw, IDS)
    phase = report(s, key)["groups"]["unassigned"]["phases"]["pre"]
    assert phase["critical_errors"][ACCEPT]["fraction"] == 1
    assert phase["opportunities"]["false_acceptance"]["fraction"] == .5
    assert phase["opportunities"]["false_rejection"]["unknown"] == 1

def test_flow_uses_anchor_and_delayed_outcome_without_feedback_ack(field):
    s, key = field
    now = [1000000]
    s.clock = lambda: now[0]
    p = Person(s)
    p.submit("pre")
    s.grade(p.pid, 4)
    arm = p.act("start")["arm"]
    p.act("end", disturbance=None)
    p.act("open", phase="immediate", ack=True, version=s.version)
    p.act("submit", turns=["", "", "", "虚构判断"], choice="")
    now[0] += 9 * DAY
    assert report(s, key)["groups"][arm]["flow"] == {"late": 1}
    q = Person(s)
    q.learn()
    now[0] += 7 * DAY
    q.act("context", external_study=None, tool_change=None)
    q.act("open", phase="delayed_7d", ack=True, version=s.version)
    q.act("submit", turns=["", "", "", "虚构判断"], choice="")
    now[0] += 2 * DAY
    # Reproduce a contradictory coordinator entry from an older database.
    with s.transaction() as db:
        db.execute("UPDATE people SET body=json_set(body,'$.status','missed') WHERE pid=?", (q.pid,))
    group = report(s, key)["groups"][q.arm]
    assert group["in_window"] == 1 and not group["followup_status"]
