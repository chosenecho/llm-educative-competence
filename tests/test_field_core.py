"""All participants, scores, clock readings and providers here are synthetic."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import sys
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.study import DAY, ROOT, Study, StudyError


class Client:
    def __init__(self, study):
        self.s = study
        invite = self.s.invite()
        self.code, self.pid = invite["code"], invite["pid"]

    def state(self):
        return self.s.handle({"action": "state"}, self.code)

    def req(self, action, **data):
        return dict(action=action, op=uuid4().hex, rev=self.state()["rev"], **data)

    def act(self, action, **data):
        return self.s.handle(self.req(action, **data), self.code)

    def enroll(self, contact=True):
        return self.act("enroll", adult=True, consent=True, risk=True, contact=contact, version=self.s.version)

    def open(self):
        return self.act("open", phase=self.state()["phase"], ack=True, version=self.s.version)

    def submit(self):
        return self.act("submit", turns=["初判", "取证", "核验", "独立终判"], choice="建议 B")

    def learn(self, score=4):
        self.enroll()
        self.open()
        self.submit()
        self.act("ack_feedback")
        self.s.grade(self.pid, score)
        return self.act("start")

    def wait(self):
        self.learn()
        self.act("end", disturbance=None)
        self.open()
        self.submit()
        return self.act("ack_feedback")


@pytest.fixture
def setup(tmp_path):
    clock = [1000000]
    study = Study(tmp_path, clock=lambda: clock[0])
    return study, Client(study), clock


def test_auth_consent_isolation_and_recovery(setup):
    s, c, now = setup
    assert not s.export()["people"]
    assert c.code.encode() not in s.path.read_bytes()
    for token in (None, c.pid, "x"*32):
        with pytest.raises(StudyError):
            s.handle({"action": "state"}, token)
    for wrong in ({"adult": 1}, {"version": "old"}, {"risk": False}, {"contact": None}, {"name": "x"}):
        with pytest.raises(StudyError):
            c.act("enroll", **(dict(adult=True, consent=True, risk=True, contact=False, version=s.version) | wrong))
    assert not s.export()["events"]
    assert c.enroll()["stage"] == "risk"
    with pytest.raises(StudyError):
        c.act("open", phase="immediate", ack=True, version=s.version)
    view = c.open()
    assert "view" in view
    for key in ("task_id", "scoring_key", "advice_id", "cohort_id", "arm", "lesson", "feedback"):
        assert key not in json.dumps(view)
    c.s = Study(s.directory, clock=s.clock)
    assert c.state() == view
    for action, fields in [("help", dict(message="x", mode="direct_analysis")),
                           ("submit", dict(turns=["a"]*4, choice="", score=8)), ("grade", {"score": 8})]:
        with pytest.raises(StudyError):
            c.act(action, **fields)
    now[0] += 5
    assert c.submit()["feedback"]
    with pytest.raises(StudyError):
        s.grade(c.pid, 5)
    c.act("ack_feedback")
    assert s.queue()[0]["pre"]["turns"][-1] == "独立终判"
    with pytest.raises(StudyError):
        s.grade(c.pid, True)
    assert s.grade(c.pid, 4)["stage"] == "learning"
    with pytest.raises(StudyError):
        s.grade(c.pid, 5)
    assert s.export()["people"][0]["attempts"][0]["elapsed_seconds"] == 5
    assert "独立终判" not in str(s.export()["events"])


def test_distinct_balanced_rotations_strata_and_offers(setup):
    s, _, clock = setup
    for n in range(12):
        c = Client(s)
        arm = c.learn(4 if n % 2 else 5)["arm"]
        assert c.act("help", mode="direct_analysis", message="自由求助")["messages"][0]["citations"]
        req = c.req("initial", answer="初步看不可靠")
        offer = s.handle(req, c.code)
        assert bool(offer["prompt"]) == (arm == "proactive")
        if arm == "proactive":
            with pytest.raises(StudyError):
                c.act("decide", accept=True)
            c.act("delivered")
            accepted = n < 6
            assert bool(c.act("decide", accept=accepted)["hint"]) == accepted
            assert not s.handle(req, c.code)["prompt"]
        c.act("switch", arm="on_request" if arm == "proactive" else "proactive")
        assert not c.state()["prompt"]
        clock[0] += 600
        with pytest.raises(StudyError):
            c.act("help", mode="direct_analysis", message="超时")
        c.act("end", disturbance=0)
        immediate = c.open()
        assert not {"lesson", "prompt", "arm", "messages"} & immediate.keys()
        assert c.act("skip")["feedback"]
        c.act("ack_feedback")
    people = s.export()["people"]
    assert len({p["cohort_id"] for p in people}) == 12
    for level in ("low", "high"):
        arms = [p["assigned_arm"] for p in people if p["stratum"] == level]
        assert len(arms) == 6
        assert all(arms[i] != arms[i+1] for i in (0, 2, 4))
    assert sum(e["action"] == "delivered" for e in s.export()["events"]) == 6


@pytest.mark.parametrize("hours", [144, 192, 193])
def test_server_window_and_followup(setup, hours):
    s, c, t = setup
    wait = c.wait()
    assert wait["opens"] == t[0]+6*DAY and wait["closes"] == t[0]+8*DAY
    with pytest.raises(StudyError):
        c.act("context", external_study=True, tool_change=False)
    c.act("book", at=t[0]+7*DAY)
    assert s.queue()[0]["booked"]
    c.act("contact", contact=False)
    assert not s.queue()[0]["booked"]
    with pytest.raises(StudyError):
        s.followup(c.pid, "scheduled")
    t[0] += min(hours, 192)*3600
    assert c.state()["stage"] == "followup"
    c.act("context", external_study=None, tool_change=True)
    c.open()
    if hours > 192:
        t[0] += 1
        with pytest.raises(StudyError):
            c.submit()
        assert c.state()["stage"] == "late" and c.state()["feedback"]
        s.followup(c.pid, "missed")
    else:
        assert c.submit()["feedback"]
        assert c.act("ack_feedback")["stage"] == "done"
    assert len({a["audit"]["task_id"] for a in s.export()["people"][0]["attempts"]}) == 3


def test_advance_is_personal_synthetic_and_persistent(setup, monkeypatch):
    s, c, t = setup
    other = Client(s)
    other.wait()
    c.wait()
    with monkeypatch.context() as context:
        context.setattr(s, "mode", "pilot")
        with pytest.raises(StudyError):
            s.advance(c.pid)
    assert s.advance(c.pid)["now"] == t[0]+7*DAY
    with pytest.raises(StudyError):
        s.advance(c.pid)
    c.s = Study(s.directory, clock=s.clock)
    assert c.state()["stage"] == "followup" and other.state()["stage"] == "waiting"
    assert c.state()["anchor"] == t[0]


def test_concurrent_retries_and_competing_updates(setup):
    s, c, _ = setup
    c.enroll()
    req = c.req("open", phase="pre", ack=True, version=s.version)
    def submit(request):
        try:
            return Study(s.directory, clock=s.clock).handle(request, c.code)
        except StudyError:
            return None
    with ThreadPoolExecutor(4) as pool:
        views = list(pool.map(submit, [req]*4))
        assert all(v == views[0] and v for v in views)
        assert submit(dict(req, ack=False)) is None
        results = list(pool.map(submit, [c.req("skip"), c.req("submit", turns=["x"]*4, choice="")]))
        assert sum(bool(v) for v in results) == 1
    assert len(s.export()["events"]) == 3


def test_withdraw_delete_and_foreign_keys(setup):
    s, c, _ = setup
    c.enroll()
    c.open()
    with s.transaction() as db:
        db.execute("INSERT INTO ratings VALUES(?,?,?)", (c.pid, "rater", "private"))
    assert c.act("withdraw")["feedback"]
    assert not s.queue()[0]["contact"]
    with pytest.raises(StudyError):
        c.submit()
    assert c.act("delete")["stage"] == "deleted"
    with pytest.raises(StudyError):
        c.state()
    assert not s.export()["people"] and not s.export()["events"] and s.export()["deleted"] == 1
    with s.transaction() as db:
        for table in ("receipts", "ratings"):
            assert not db.execute(f"SELECT * FROM {table}").fetchall()


def test_storage_and_fail_closed_cleanup(setup, tmp_path):
    s, c, _ = setup
    c.enroll()
    c.open()
    for options in (dict(mode="pilot"), dict(mode="walkthrough"), dict(provider=object())):
        with pytest.raises(StudyError):
            Study(tmp_path, **options)
    with pytest.raises(StudyError):
        Study(ROOT)
    s.approval = tmp_path / "revoked.json"
    assert c.state()["stage"] == "paused"
    for call in (s.invite, c.submit, s.export, s.queue):
        with pytest.raises(StudyError):
            call()
    c.s = Study(tmp_path, cleanup_only=True)
    with pytest.raises(StudyError):
        c.s.export()
    assert c.act("withdraw")["feedback"]
    assert c.act("delete")["stage"] == "deleted"


def test_external_boundary_failures_and_retry(tmp_path):
    calls, removed = [], []
    class Fake:
        def reply(self, *args):
            calls.append(args)
            if len(calls) == 2:
                raise RuntimeError("sensitive_gateway_message")
            return dict(text="示例", citations=["T1.R1"], cost_micros=17)

        def delete(self, pid):
            removed.append(pid)

    s = Study(tmp_path, provider=Fake())
    c = Client(s)
    c.learn()
    req = c.req("help", mode="worked_example", message="如何计算")
    s.handle(req, c.code)
    s.handle(req, c.code)
    assert len(calls) == 1 and calls[0][0] == c.pid and calls[0][2:] == ("worked_example", "如何计算")
    assert c.code not in str(calls) and "独立终判" not in str(calls)
    assert s.export()["events"][-1]["cost_micros"] == 17
    result = c.act("help", mode="worked_example", message="如何复核")
    assert result["error"] and "sensitive_gateway_message" not in str(result)
    assert s.export()["events"][-1]["cost_micros"] is None
    c.act("delete")
    assert removed == [c.pid]


def test_failed_provider_cleanup_stops_contact_and_allows_retry(tmp_path):
    class Unavailable:
        def delete(self, pid):
            raise OSError

    s = Study(tmp_path, provider=Unavailable())
    c = Client(s)
    c.enroll()
    c.open()
    req = c.req("delete")
    result = s.handle(req, c.code)
    assert result["stage"] == "withdrawn" and result["error"] and result["feedback"]
    with s.transaction() as db:
        assert s.export(db)["people"][0]["contact"] is False
    s.provider.delete = lambda pid: None
    assert s.handle(req, c.code)["stage"] == "deleted"
    assert not s.export()["people"]


def test_empty_approval_template_is_inert(tmp_path):
    source = (ROOT / "docs/field/core.md").read_text(encoding="utf8")
    raw = source.split("```json")[1].split("```")[0]
    path = tmp_path / "approval.json"
    path.write_text(raw, encoding="utf8")
    assert json.loads(raw)["expires"] is None
    for mode in ("walkthrough", "pilot"):
        with pytest.raises(StudyError):
            Study(tmp_path, mode=mode, approval=path)
    assert not (tmp_path / "study.sqlite3").exists()


@pytest.mark.parametrize("fields", [{}, {"verification": None}, {"verification": "spontaneous"},
                                    {"verification": "prompted"}, {"verification": "none"}])
def test_verification_is_optional_self_report(setup, fields):
    s, c, t = setup
    c.learn()
    t[0] += 605
    for bad in ("", "unknown", 0, False, [], {}):
        with pytest.raises(StudyError):
            c.act("end", disturbance=None, verification=bad)
    assert c.act("end", disturbance=3, **fields)["stage"] == "risk"
    saved = Study(s.directory, clock=s.clock).export()
    p, event = saved["people"][0], saved["events"][-1]
    assert event["action"] == "end" and event["elapsed_seconds"] == 600
    assert event["verification"] == p["verification"] == fields.get("verification")


@pytest.mark.parametrize("exit_action", ["end", "withdraw"])
def test_slow_reply_never_reopens_lesson(tmp_path, exit_action):
    clock = [1000000]

    class Slow:
        def reply(self, *args):
            clock[0] += 2
            return dict(text="late-private", citations=["T1.R1"], cost_micros=7)

    s = Study(tmp_path, clock=lambda: clock[0], provider=Slow())
    c = Client(s)
    c.learn()
    c.act("initial", answer="initial-private")
    clock[0] += 599
    req = c.req("help", mode="guided_hints", message="question-private")
    for view in (s.handle(req, c.code), c.state(), s.handle(req, c.code)):
        assert view["expired"] and not view["messages"] and not view["lesson"]["blocks"]
        assert not view["prompt"] and not view["hint"] and "private" not in str(view)
    audit = s.export()
    assert "late-private" not in str(audit)
    assert audit["events"][-1]["late"] and audit["events"][-1]["cost_micros"] == 7
    if exit_action == "withdraw":
        assert c.act("withdraw")["stage"] == "withdrawn"
    else:
        assert c.act("end", disturbance=None, verification="none")["stage"] == "risk"

@pytest.mark.parametrize("action", ["submit", "skip"])
def test_delayed_outcome_closes_followup_before_feedback(setup, action):
    s, c, t = setup
    wait = c.wait()
    c.act("book", at=wait["closes"])
    t[0] = wait["closes"]
    c.act("context", external_study=None, tool_change=None)
    c.open()
    response = c.submit() if action == "submit" else c.act("skip")
    for t[0] in (wait["closes"], wait["closes"] + 1):
        row, = s.queue()
        assert row["stage"] == "feedback" and not row["followup_eligible"]
        assert row["followup"] is None and row["booked"] is None
        assert c.state()["feedback"] == response["feedback"]
        for status in ("scheduled", "unreachable", "declined", "technical", "missed"):
            with pytest.raises(StudyError):
                s.followup(c.pid, status)
    assert c.act("ack_feedback")["stage"] == "done"


@pytest.mark.parametrize("action", ["submit", "skip"])
def test_immediate_feedback_does_not_extend_window(setup, action):
    s, c, t = setup
    c.learn()
    c.act("end", disturbance=None)
    c.open()
    response = c.submit() if action == "submit" else c.act("skip")
    attempt = s.export()["people"][0]["attempts"][-1]
    t[0] += 8 * DAY
    assert s.queue()[0]["followup"] == "due"
    t[0] += 1
    row, = s.queue()
    assert row["followup_eligible"] and row["stage"] == "late" and row["followup"] is None
    for status in ("scheduled", "unreachable"):
        with pytest.raises(StudyError):
            s.followup(c.pid, status)
    s.followup(c.pid, "missed")
    assert c.state()["feedback"] == response["feedback"]
    assert c.act("ack_feedback")["stage"] == "late"
    assert s.export()["people"][0]["attempts"][-1] == dict(attempt, acknowledged=True)


def test_withdrawn_feedback_is_read_only(setup):
    s, c, t = setup
    c.enroll()
    c.open()
    feedback = c.act("withdraw")["feedback"]
    before = s.export()
    with pytest.raises(StudyError):
        c.act("ack_feedback")
    assert c.state()["feedback"] == feedback and feedback and before == s.export()


@pytest.mark.parametrize("stop", ["withdraw", "delete", "end"])
def test_live_wait_does_not_block_deadline_exit_or_deletion(tmp_path, monkeypatch, stop):
    from threading import Event
    from app import field_provider as fp

    entered, resume = Event(), Event()
    calls = []

    def slow(mode, message, reserve, meter):
        calls.append(mode)
        entered.set()
        if not resume.wait(10):
            pytest.fail("study write lock held during provider wait")
        meter["cost"] = 7
        return dict(text="private-response", citations=["P1"], cost_micros=7)

    monkeypatch.setattr(fp, "_teach", slow)
    t = [1000000]

    def reopen():
        return Study(tmp_path, clock=lambda: t[0], provider=fp.FieldProvider(tmp_path))

    s = reopen()
    other = Client(s)
    t[0] = other.wait()["closes"]
    other.act("context", external_study=None, tool_change=None)
    other.open()
    c = Client(s)
    c.learn()
    req = c.req("help", mode="guided_hints", message="private-query")
    with ThreadPoolExecutor(2) as pool:
        pending = pool.submit(s.handle, req, c.code)
        try:
            assert entered.wait(5)
            assert pool.submit(other.submit).result(timeout=3)["feedback"]
            c.s = reopen()
            assert not c.s.handle(req, c.code)["messages"]
            with pytest.raises(StudyError):
                c.s.handle(dict(req, message="changed"), c.code)
            fields = {"disturbance": None} if stop == "end" else {}
            result = c.act(stop, **fields)
            before = s.export()
        finally:
            resume.set()
        if stop == "delete":
            with pytest.raises(StudyError):
                pending.result()
            assert c.pid not in str(before)
        else:
            assert pending.result() == result == reopen().handle(req, c.code)
            event = next(e for e in before["events"] if e["action"] == "help")
            assert event["cost_micros"] is None and event["wait_ms"] is None and not event["success"]
    assert before == s.export() and "private-" not in str(before)
    assert calls == ["guided_hints"] and s.provider.summary()["calls"] == 1
    with s.provider._db() as db:
        person, answer, held = db.execute("SELECT person,result,held FROM calls").fetchone()
        assert answer is None and held == (s.provider.budget["reserve_micros"] if stop == "delete" else 7)
        assert (person is None) == (stop == "delete")


def test_interrupted_live_help_has_durable_receipt_and_reservation(tmp_path, monkeypatch):
    from app import field_provider as fp

    def interrupted(*args):
        raise KeyboardInterrupt

    monkeypatch.setattr(fp, "_teach", interrupted)
    s = Study(tmp_path, provider=fp.FieldProvider(tmp_path))
    c = Client(s)
    c.learn()
    req = c.req("help", mode="guided_hints", message="synthetic")
    with pytest.raises(KeyboardInterrupt):
        s.handle(req, c.code)
    c.s = Study(tmp_path, provider=fp.FieldProvider(tmp_path))
    assert c.s.handle(req, c.code)["error"]
    budget = c.s.provider.summary()
    assert budget["calls"] == budget["unknown"] == 1
    assert budget["reserved_micros"] == budget["reserve_micros"]
    assert c.act("end", disturbance=None)["stage"] == "risk"
