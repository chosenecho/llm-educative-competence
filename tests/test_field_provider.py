"""Synthetic field tests. Neither credentials nor an external service are required."""
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import sys
from threading import Event

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app import field_provider as fp
from scripts.study_live_smoke import exercise


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    def forbidden(*args):
        pytest.fail("unexpected gateway request")
    monkeypatch.setattr(fp, "gateway", forbidden)


def success(mode, message, reserve, meter):
    meter["cost"] = 8
    return dict(text="示例 [P1]", citations=["P1"], cost_micros=8)


ARGS = ("synthetic-person", "synthetic-op", "audit_ai", "合成问题")


def test_restart_conflict_cleanup(tmp_path, monkeypatch):
    p = fp.FieldProvider(tmp_path)
    monkeypatch.setattr(fp, "_teach", success)
    result = p.reply(*ARGS)
    monkeypatch.setattr(fp, "_teach", lambda *args: pytest.fail("duplicate"))
    assert fp.FieldProvider(tmp_path).reply(*ARGS) == result
    with pytest.raises(fp.StudyError):
        p.reply(*ARGS[:-1], "changed")
    clean = fp.FieldProvider(tmp_path, cleanup_only=True)
    with pytest.raises(fp.StudyError):
        clean.reply(*ARGS)
    before = p.summary()
    clean.delete(ARGS[0])
    clean.delete(ARGS[0])
    with pytest.raises(fp.StudyError):
        fp.FieldProvider(tmp_path).reply(*ARGS)
    assert p.summary() == before
    with p._db() as db:
        assert db.execute("SELECT person,op,digest,result FROM calls").fetchone() == (None,) * 4
    p.path.unlink()
    with pytest.raises(Exception):
        p.reply(*ARGS)
    with pytest.raises(fp.StudyError):
        fp.FieldProvider(tmp_path, cleanup_only=True)


@pytest.mark.parametrize("failure", [TimeoutError, KeyboardInterrupt])
def test_ambiguous_result_not_retried(tmp_path, monkeypatch, failure):
    attempts = []

    def fail(*args):
        attempts.append(1)
        raise failure()

    monkeypatch.setattr(fp, "_teach", fail)
    p = fp.FieldProvider(tmp_path)
    with pytest.raises(KeyboardInterrupt if failure is KeyboardInterrupt else fp.StudyError):
        p.reply(*ARGS)
    with pytest.raises(fp.StudyError):
        fp.FieldProvider(tmp_path).reply(*ARGS)
    p.delete(ARGS[0])
    status = p.summary()
    assert attempts == [1] and status["unknown"] == 1 and status["estimated_micros"] is None
    assert status["reserved_micros"] == status["reserve_micros"]


def test_live_approval_and_both_limits(tmp_path, monkeypatch):
    approval = tmp_path / "approval.json"
    budget = dict(person_limit_micros=12, batch_limit_micros=18, reserve_micros=10)
    doc = dict(mode="pilot", provider="live", budget=budget)

    def create():
        approval.write_text(json.dumps(doc))
        return fp.FieldProvider(tmp_path, mode="pilot", approval=approval)

    for wrong in (None, {}, dict(budget, reserve_micros=True), dict(budget, reserve_micros=13)):
        doc["budget"] = wrong
        with pytest.raises(fp.StudyError):
            create()
    doc["budget"] = budget
    p = create()
    monkeypatch.setattr(fp, "_teach", success)
    p.reply(*ARGS)
    with pytest.raises(fp.StudyError):
        p.reply(ARGS[0], "second", *ARGS[2:])
    p.delete(ARGS[0])
    p.reply("second", *ARGS[1:])
    with pytest.raises(fp.StudyError):
        p.reply("third", *ARGS[1:])
    assert p.summary()["estimated_micros"] == 16
    budget["batch_limit_micros"] += 1
    with pytest.raises(fp.StudyError):
        create()


def test_concurrent_retry_and_delete(tmp_path, monkeypatch):
    entered, resume = Event(), Event()

    def wait(*args):
        entered.set()
        assert resume.wait(5)
        return success(*args)

    monkeypatch.setattr(fp, "_teach", wait)
    p = fp.FieldProvider(tmp_path)
    with ThreadPoolExecutor() as pool:
        pending = pool.submit(p.reply, *ARGS)
        assert entered.wait(5)
        other = fp.FieldProvider(tmp_path)
        with pytest.raises(fp.StudyError):
            other.reply(*ARGS)
        other.delete(ARGS[0])
        resume.set()
        with pytest.raises(fp.StudyError):
            pending.result()
    assert p.summary()["unknown"] == 1
    with pytest.raises(fp.StudyError):
        p.reply(*ARGS)


@pytest.mark.skipif(not shutil.which("node") or not (fp.ROOT / "pi_bench/node_modules").is_dir(),
                    reason="M2 Node dependencies unavailable")
@pytest.mark.parametrize("valid", [True, False])
def test_product_packet_and_billing(tmp_path, monkeypatch, valid):
    sent = []

    def stub(method, path, raw, key):
        if method == "GET":
            return dict(data=[dict(id=fp.ROUTE, pricing=dict(prompt="0.00000015", completion="0.0000006"))])
        sent.append(json.loads(raw))
        return dict(model=fp.ROUTE, usage=dict(prompt_tokens=11, completion_tokens=8),
                    choices=[dict(finish_reason="stop", message=dict(content="示例 [P1]" if valid else "[P88]"))])

    monkeypatch.setattr(fp, "gateway", stub)
    monkeypatch.setenv("LLM_API_KEY", "synthetic-key")
    if valid:
        summary = exercise()
    else:
        p = fp.FieldProvider(tmp_path)
        with pytest.raises(fp.StudyError):
            p.reply(*ARGS)
        summary = p.summary()
    assert len(sent) == 1 and summary["known_micros"] == 7
    assert summary["successes"] == int(valid)
    packet = sent[0]
    assert packet.keys() == {"messages", "stream", "model", "max_tokens"}
    assert packet["max_tokens"] == fp.MAX_OUTPUT
    system, user = packet["messages"]
    body = json.loads(user["content"])
    assert not body["history"] and body["blocks"] == [
        dict(id=b["id"], text=b["text"]) for b in fp.LESSON["blocks"]]
    for forbidden in ("synthetic-key", *ARGS[:2], "虚构终判", "scoring_key", "rubric_anchors"):
        assert forbidden not in str(packet)
