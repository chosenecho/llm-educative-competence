"""Loopback, credential boundaries, explicit releases and rater projections."""
from http.client import HTTPConnection
from io import BytesIO
import json
from pathlib import Path
import sys
from threading import Thread
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.research import LIMIT, blind_records, redacted_export
from scripts.run_study import build_server


@pytest.fixture
def server(tmp_path):
    with build_server(tmp_path) as srv:
        thread = Thread(target=srv.serve_forever, args=(0.02,))
        thread.start()
        try:
            yield srv
        finally:
            srv.shutdown()
            thread.join()


def request(server, action=None, *, path="/api/admin", token="", headers=None, raw=None, **fields):
    conn = HTTPConnection(*server.server_address, timeout=5)
    options = {"Origin": f"http://127.0.0.1:{server.server_port}", "Content-Type": "application/json"}
    if token:
        options["Authorization"] = "Bearer " + token
    if action:
        payload = json.dumps(dict(action=action, **fields)).encode() if raw is None else raw
        conn.request("POST", path, payload, options | (headers or {}))
    else:
        conn.request("GET", path, headers=headers or {})
    response = conn.getresponse()
    body = response.read()
    conn.close()
    assert response.headers["Cache-Control"] == "no-store"
    data = json.loads(body) if response.headers.get_content_type() == "application/json" else body
    return response.status, data


def test_loopback_boundaries(server):
    assert request(server, path="/")[0] == request(server, path="/admin")[0] == 200
    assert request(server, path="/admin.key")[0] == request(server, path="/../study.py")[0] == 404
    api = "/api/study"
    status, info = request(server, "info", path=api)
    assert status == 200 and (info["mode"], info["provider"]) == ("synthetic", "replay")
    for headers in ({"Host": "remote"}, {"Origin": "null"}, {"Origin": "http://example.org"},
                    {"Content-Type": "text/plain"}):
        assert request(server, "info", path=api, headers=headers)[0] == 403
    for raw in (b'{"action":"info","action":"state"}', b'{"action":NaN}', b"PRIVATE-REQUEST"):
        status, data = request(server, "info", path=api, raw=raw)
        assert status == 400 and "PRIVATE" not in str(data)
    for _ in range(10):
        assert request(server, "info", path=api, raw=b"x" * (LIMIT + 1))[0] == 413
    # A client waiting for the rejection need not send a huge declared body.
    assert request(server, "info", path=api, raw=b"", headers={"Content-Length": "99999999"})[0] == 413
    assert request(server, "invite")[0] == 403
    status, invite = request(server, "invite", token=server.admin)
    assert status == 200
    assert request(server, "state", path=api, token=invite["code"])[1]["pid"] == invite["pid"]
    assert request(server, "state", path=api, token=server.admin)[0] == 403
    for action in ("queue", "grade", "export", "blind", "followup"):
        assert request(server, action, token=invite["code"])[0] == 403
    assert request(server, "queue", token=server.admin)[1]["people"][0]["pid"] == invite["pid"]
    assert request(server, "blind", token=server.admin)[0] == 400


def test_private_directory_and_keys(tmp_path):
    with pytest.raises(ValueError):
        build_server(ROOT)
    for mode in ("walkthrough", "pilot"):
        with pytest.raises(ValueError):
            build_server(tmp_path, mode=mode)
        with pytest.raises(ValueError):
            build_server(tmp_path, mode=mode, approval=tmp_path / "missing")
    assert not list(tmp_path.iterdir())
    with build_server(tmp_path) as first:
        assert first.admin.encode() != first.secret
    with build_server(tmp_path) as reopened:
        assert first.admin == reopened.admin and first.secret == reopened.secret
    (tmp_path / "blind.key").unlink()
    with pytest.raises(ValueError):
        build_server(tmp_path)


def test_public_export_drops_text_and_absolute_times():
    private = dict(turns=["SECRET"], session_id="SECRET", audit={"task_id": "SECRET"}, started=99999)
    person = dict(pid="P1", booked=99999, anchor=99999, messages=["SECRET"], attempts=[private])
    event = dict(pid="P1", at=99999, action="help", op="SECRET", message="SECRET")
    result = redacted_export(dict(people=[person], events=[event, dict(event, at=100001)],
                                  mode="synthetic", deleted=0))
    assert [e["elapsed"] for e in result["events"]] == [0, 2]
    assert "SECRET" not in str(result) and "99999" not in str(result)


def test_verification_export_only_accepts_coded_answers():
    events = [dict(pid="P1", at=100, action="end", verification=v)
              for v in ("spontaneous", "prompted", "none", None, "PRIVATE")]
    rows = redacted_export(dict(people=[], events=events, mode="synthetic", deleted=0))["events"]
    assert [e.get("verification") for e in rows] == ["spontaneous", "prompted", "none", None, None]


@pytest.mark.parametrize("choice", ["建议 B", ""])
def test_http_packets_and_erasure(server, choice):
    auth = dict(token=server.admin)
    person = request(server, "invite", **auth)[1]
    state = request(server, "info", path="/api/study")[1]

    def act(action, **fields):
        nonlocal state
        status, state = request(server, action, path="/api/study", token=person["code"],
                                rev=state["rev"], op=action, **fields)
        assert status == 200, state

    act("enroll", adult=True, consent=True, contact=False, risk=True, version=state["version"])
    act("open", phase="pre", ack=True, version=state["version"])
    shown = state["view"]["fixed_ai_advice_pool"]
    act("submit", turns=["synthetic_text", "evidence", "verify", "conclusion"], choice=choice)
    act("ack_feedback")
    status, queue = request(server, "queue", **auth)
    assert status == 200 and queue["people"][0]["pre"]["turns"][0] == "synthetic_text"
    assert request(server, "grade", **auth, pid=person["pid"], score=5)[0] == 200
    status, public = request(server, "export", **auth)
    assert status == 200 and "synthetic_text" not in str(public)
    export = server.study.export()
    index = blind_records(export, server.secret)
    assert all((r["validity"] is None) == (choice == "") for r in index)
    ids = {r["packet_id"] for r in index}
    assert len(ids) == 2
    status, data = request(server, "blind", **auth)
    assert status == 200
    with ZipFile(BytesIO(data)) as outer:
        assert sorted(outer.namelist()) == ["R1.zip", "R2.zip"]
        for name in outer.namelist():
            with ZipFile(BytesIO(outer.read(name))) as inner:
                packets = json.loads(inner.read("packets.json"))
                forms = json.loads(inner.read("ratings.json"))
                assert len(packets) == len(forms) == 1
                assert packets[0]["turns"]["U1"] == "synthetic_text"
                ai = packets[0]["sources"]["AI"]
                assert all(a["text"] in ai for a in shown)
                assert ai.endswith("采纳选择 · " + (choice or "未选择"))
                assert "都不采纳" not in ai
                assert "不能仅据此判定拒绝建议" in inner.read("instructions.md").decode()
                assert packets[0]["blind_packet_id"] == forms[0]["blind_packet_id"]
                ids.remove(packets[0]["blind_packet_id"])
                for forbidden in (*person.values(), "task_id", "phase", "validity", "assigned_arm",
                                  "scoring_key", "pre_score", "session_id", "cohort_id"):
                    assert forbidden not in str(packets)
    assert not ids
    export["people"][0]["attempts"][0]["turns"][0] = "modified"
    assert not {r["packet_id"] for r in index} & {r["packet_id"] for r in blind_records(export, server.secret)}
    act("delete")
    assert request(server, "blind", **auth)[0] == 400
    assert request(server, "export", **auth)[1]["events"] == []

def test_cleanup_without_coordinator_keys(tmp_path):
    with build_server(tmp_path) as normal:
        code = normal.study.invite()["code"]
        normal.study.handle(dict(action="enroll", op="first", rev=0, version=normal.study.version,
                                 adult=True, contact=True, consent=True, risk=True), code)
    (tmp_path / "admin.key").unlink()
    with build_server(tmp_path, cleanup_only=True) as cleanup:
        thread = Thread(target=cleanup.serve_forever, args=(0.02,))
        thread.start()
        try:
            participant = dict(path="/api/study", token=code)
            assert request(cleanup, "queue", token=normal.admin)[0] == 403
            assert request(cleanup, "state", **participant)[1]["stage"] == "paused"
            assert request(cleanup, "open", op="start", phase="pre", version=normal.study.version,
                           ack=True, rev=1, **participant)[0] == 400
            assert request(cleanup, "withdraw", op="stop", rev=1, **participant)[1]["stage"] == "withdrawn"
            assert request(cleanup, "delete", op="erase", rev=2, **participant)[1]["stage"] == "deleted"
        finally:
            cleanup.shutdown()
            thread.join()
    assert not normal.study.export()["people"]


def test_backend_exception_is_not_disclosed(server, monkeypatch):
    def fail():
        raise ValueError("PRIVATE: /secret/path")
    monkeypatch.setattr(server.study, "queue", fail)
    status, body = request(server, "queue", token=server.admin)
    assert status == 400 and "PRIVATE" not in str(body)
