"""M2 integration across service restarts, persistence, teaching and practice."""
from copy import deepcopy
from http.client import HTTPConnection
import json
from pathlib import Path
import shutil
import subprocess
import sys
from threading import Thread

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.workspace import Conflict, Workspace, uid  # noqa: E402
from scripts.run_tutor import build_server  # noqa: E402
from src.learning import tutor  # noqa: E402


def request(w, op, scope="", **fields):
    view = w.handle({"op": "state"}, scope)
    return dict(op=op, request_id=uid(), revision=view["revision"],
                session=view["sessions"][-1]["id"] if view["sessions"] else None) | fields


def act(w, op, scope="", **fields):
    return w.handle(request(w, op, scope, **fields), scope)


def custom(w, scope="", goal="比较报名门槛", title="自带材料"):
    return act(w, "new", scope, title=title, text="仅甲组自愿报名\n类别\t人数\n甲\t50\n乙\t60",
               goal=goal, minutes=5, mode="audit_ai")


def test_recover_correction_then_restore_to_a_different_directory(tmp_path):
    path = tmp_path / "one" / "lessons.json"
    w = Workspace(path)
    old = act(w, "demo", kind="correction")["recommendation"]
    act(w, "decide", recommendation_id=old["id"], decision="accepted")
    changed = act(w, "correct", event=old["evidence_ids"][0], contributor="ai")
    assert changed["recommendation"]["action"] == "continue"
    assert next(c for c in changed["capabilities"] if c["concept"] == "selection_bias")[
        "status"] == "insufficient_evidence"
    w = Workspace(path)
    assert w.handle({"op": "state"}) == changed
    with pytest.raises(ValueError, match="失效"):
        act(w, "decide", recommendation_id=old["id"], decision="accepted")
    bundle = w.handle({"op": "export"})
    assert not bundle["decisions"]
    restored = Workspace(tmp_path / "two" / "lessons.json")
    view = act(restored, "restore", bundle=bundle)
    for field in ("evidence", "capabilities", "recommendation"):
        assert view[field] == changed[field]
    with pytest.raises(ValueError, match="空档案"):
        act(restored, "restore", bundle=bundle)
    act(restored, "decide", recommendation_id=view["recommendation"]["id"], decision="declined")
    reopened = Workspace(restored.path)
    assert custom(reopened)["recommendation"] is None
    assert act(reopened, "chat", message="给个提示")["recommendation"] is None


def test_removal_erases_the_material_conversations_attempt_and_decision_only_for_one_lesson(tmp_path):
    w = Workspace(tmp_path / "lessons.json")
    first = act(w, "demo", kind="answer")["sessions"][0]
    target = custom(w, title="临时研究甲组独有数据")["sessions"][-1]
    act(w, "chat", message="原来存在样本偏差", refs=["P1"])
    a = act(w, "start", task_id="L1-C-PRE")["sessions"][-1]["assessments"][0]
    rec = act(w, "finish", attempt=a["id"], answer="乙组的特殊情况")["recommendation"]
    act(w, "decide", recommendation_id=rec["id"], decision="skipped")
    act(w, "delete")
    reopened = Workspace(w.path)
    bundle = reopened.handle({"op": "export"})
    assert bundle["sessions"] == [first] and not bundle["decisions"]
    assert all(e["session_id"] == first["id"] for e in reopened.handle({"op": "state"})["evidence"])
    for text in ("临时研究甲组独有数据", "原来存在样本偏差", "乙组的特殊情况",
                 target["id"], a["id"], rec["id"]):
        assert text not in w.path.read_text(encoding="utf8")
        assert text not in json.dumps(bundle, ensure_ascii=False)


def test_retry_does_not_call_tutor_or_count_submission_twice_and_stale_tab_cannot_overwrite(tmp_path, monkeypatch):
    w = Workspace(tmp_path / "lessons.json")
    calls = []

    def reply(context, msg, live):
        calls.append(msg)
        return {"text": "请看分母", "refs": ["T1.R1"]}

    monkeypatch.setattr(tutor, "reply", reply)
    first = request(w, "chat", message="为什么")
    stale = request(w, "clear")
    sent = w.handle(first)
    w = Workspace(w.path)
    assert w.handle(first) == sent
    assert calls == ["为什么"]
    with pytest.raises(Conflict):
        w.handle(stale)
    a = act(w, "start", task_id="L1-B-IMM")["sessions"][0]["assessments"][0]
    finish = request(w, "finish", attempt=a["id"], answer="请核对 P1")
    done = w.handle(finish)
    assert Workspace(w.path).handle(finish) == done
    with pytest.raises(ValueError, match="已提交"):
        act(w, "finish", attempt=a["id"], answer="替换")
    assert [e["kind"] for e in done["evidence"]].count("assessment") == 1


def test_context_does_not_cross_lessons_or_practice_and_failures_roll_back(tmp_path, monkeypatch):
    w = Workspace(tmp_path / "lessons.json", live=True)
    custom(w, title="不要传到别课")
    custom(w)
    a = act(w, "start", task_id="L1-C-PRE")["sessions"][-1]["assessments"][0]
    assert "audit" not in a and "feedback" not in a and "仅甲组自愿报名" not in str(a)
    act(w, "finish", attempt=a["id"], answer="新题作答专用")
    act(w, "settings", mode="direct_analysis", minutes=7, goal="分母")
    prior = w.path.read_bytes()

    def reply(context, msg, live):
        assert live and context["mode"] == "direct_analysis" and context["minutes"] == 7
        assert context["selected_refs"] == ["T1.R1"]
        assert "assessments" not in context and "新题作答专用" not in str(context)
        assert "不要传到别课" not in str(context)
        if msg == "第一次":
            raise RuntimeError("断线")
        return {"text": "检查第一行", "refs": ["T1.R1"]}

    monkeypatch.setattr(tutor, "reply", reply)
    with pytest.raises(RuntimeError):
        act(w, "chat", message="第一次", refs=["T1.R1"])
    assert prior == w.path.read_bytes()
    view = act(w, "chat", message="再次询问", refs=["T1.R1"])
    assert "第一次" not in str(view)
    assert view["sessions"][-1]["events"][-1]["engine"] == "live"


def test_temporary_scope_completes_a_task_without_persistence_or_export(tmp_path, monkeypatch):
    w = Workspace(tmp_path / "lessons.json")
    custom(w)
    original = w.path.read_bytes()
    scope = uid()
    custom(w, scope, title="临时学习")
    calc = request(w, "calculate", scope, expression="1/0")
    assert w.handle(calc, scope) == w.handle(calc, scope)
    a = act(w, "start", scope, task_id="L1-C-PRE")["sessions"][0]["assessments"][0]
    view = act(w, "finish", scope, attempt=a["id"], answer="判断结论前先核对分母")
    assert not view["saved"] and len(view["evidence"]) == 2
    assert not view["sessions"][0]["events"][0]["success"]
    assert not w.handle({"op": "state"}, uid())["sessions"]
    with pytest.raises(ValueError):
        w.handle({"op": "export"}, scope)
    with pytest.raises(ValueError):
        act(w, "restore", scope, bundle=w.handle({"op": "export"}))
    expired = w.temp[scope][0] + 3601
    monkeypatch.setattr("app.workspace.time.monotonic", lambda: expired)
    assert not w.handle({"op": "state"}, scope)["sessions"]
    assert original == w.path.read_bytes()


@pytest.mark.parametrize("bad", ["version", "material", "duplicate", "attempt", "refs", "decision"])
def test_bad_backup_is_rejected_without_writing_anything(tmp_path, bad):
    w = Workspace(tmp_path / "original.json")
    act(w, "demo", kind="answer")
    act(w, "start", task_id="L1-B-IMM")
    backup = deepcopy(w.handle({"op": "export"}))
    s = backup["sessions"][0]
    if bad == "version":
        backup["version"] = "old"
    elif bad == "material":
        s["material"]["blocks"][0]["text"] = "被修改"
    elif bad == "duplicate":
        s["events"].append(s["events"][0])
    elif bad == "attempt":
        s["assessments"][0]["status"] = "submitted"
    elif bad == "refs":
        s["events"][0]["refs"] = ["T9.R9"]
    else:
        backup["decisions"]["missing"] = "accepted"
    fresh = Workspace(tmp_path / "fresh.json")
    with pytest.raises(ValueError):
        act(fresh, "restore", bundle=backup)
    assert not fresh.path.exists() and not fresh.handle({"op": "state"})["sessions"]


def test_disk_interruption_keeps_last_confirmed_state(tmp_path, monkeypatch):
    w = Workspace(tmp_path / "lessons.json")
    before = custom(w)

    def fail(*_):
        raise OSError("无法完成替换")

    monkeypatch.setattr("app.workspace.os.replace", fail)
    with pytest.raises(OSError):
        act(w, "clear")
    assert w.handle({"op": "state"}) == Workspace(w.path).handle({"op": "state"}) == before
    assert list(tmp_path.iterdir()) == [w.path]


def test_changing_settings_on_an_old_lesson_does_not_reorder_prior_evidence(tmp_path, monkeypatch):
    w = Workspace(tmp_path / "lessons.json")
    ticks = iter(f"2026-12-14T08:00:0{i}Z" for i in range(9))
    monkeypatch.setattr("app.workspace.now", lambda: next(ticks))
    first = custom(w)["sessions"][0]["id"]
    act(w, "chat", message="两组起点不同。")
    custom(w)
    newer = act(w, "chat", message="分母有差异。")
    edited = act(w, "settings", session=first, goal="新目标", minutes=20, mode="worked_example")
    assert edited["recommendation"] == newer["recommendation"]
    assert edited["evidence"][:-1] == newer["evidence"]
    assert edited["evidence"][-2]["condition_label"] == "审核 AI"


def test_http_loopback_only_and_no_file_routes(tmp_path):
    with build_server(tmp_path / "lessons.json") as server:
        Thread(target=server.serve_forever, daemon=True).start()
        client = HTTPConnection(*server.server_address, timeout=4)
        headers = {"Content-Type": "application/json", "X-Knowledge": "m2"}
        try:
            for extra, status in [({}, 200), ({"Host": "invalid.test"}, 403),
                                  ({"Origin": "https://invalid.test"}, 403), ({"X-Knowledge": ""}, 403)]:
                client.request("POST", "/api", '{"op":"state"}', headers | extra)
                response = client.getresponse()
                assert response.status == status
                assert response.getheader("Cache-Control") == "no-store"
                response.read()
            client.request("GET", "/lessons.json")
            assert client.getresponse().status == 404
        finally:
            client.close()
            server.shutdown()


def test_frozen_replay_opens_all_tasks_outside_repo_without_site_packages(tmp_path):
    root = Path(__file__).resolve().parents[1]
    manifest = json.loads((root / "docs/m2/m2.1.json").read_text(encoding="utf8"))
    for name in manifest:
        target = tmp_path / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / name, target)
    exercise = """
import sys
from pathlib import Path
sys.path.insert(0, str(Path.cwd()))
from app.workspace import Workspace
from src.learning import assessment
view = Workspace(Path("empty.json")).handle({"op": "state"})
assert len(view["catalog"]) == 12 and not view["live"]
for task in view["catalog"]:
    assessment.public(assessment.start(task["id"], "isolated", "2026-12-14T01:00:00Z"))
"""
    subprocess.run([sys.executable, "-I", "-S", "-c", exercise], cwd=tmp_path, check=True)
