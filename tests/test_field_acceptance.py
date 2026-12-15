"""Independent checks across real transport, browser restarts and participant records."""
from io import BytesIO
import json
from zipfile import ZipFile

import pytest

from test_field_ops import request, server  # noqa: F401
from test_field_ratings import forms, IDS
from scripts.study_browser_smoke import run


@pytest.mark.parametrize("stub", [False, True], ids=["replay", "offline-provider"])
def test_study_browser_restart_and_ratings(monkeypatch, stub):
    from app import field_provider

    calls = []

    def offline_reply(mode, message, reserve, meter):
        calls.append(mode)
        meter["cost"] = 17
        return dict(text="合成答复 [T1.R1]", citations=["T1.R1"], cost_micros=17)

    monkeypatch.setattr(field_provider, "gateway", lambda *args: pytest.fail("unexpected gateway request"))
    monkeypatch.setattr(field_provider, "_teach", offline_reply)
    pw = pytest.importorskip("playwright.sync_api")
    with pw.sync_playwright() as engine:
        try:
            browser = engine.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("Chromium unavailable")
            raise
        try:
            if stub:
                assert run(browser, live=True) == 17
                assert calls == ["direct_analysis"]
            else:
                assert run(browser) == 0
                assert not calls
        finally:
            browser.close()


def test_shared_operation_ids_and_erasure_isolation(server):
    def admin(action, **data):
        status, result = request(server, action, token=server.admin, **data)
        assert status == 200
        return result

    def participant(person, action, **data):
        return request(server, action, path="/api/study", token=person["code"], **data)

    version = server.study.version
    first, second = admin("invite"), admin("invite")
    for person, marker in ((first, "record_left"), (second, "record_right")):
        for revision, (action, data) in enumerate([
            ("enroll", dict(adult=True, consent=True, contact=False, risk=True, version=version)),
            ("open", dict(phase="pre", version=version, ack=True)),
            ("submit", dict(choice="", turns=[marker, "证据", "核验", "结论"])),
        ]):
            status, state = participant(person, action, rev=revision, op=action, **data)
            assert status == 200 and state["pid"] == person["pid"]
        assert state["stage"] == "feedback"
    left, right = forms(server.study, server.secret)
    original = dict(r1=left, r2=right, reviewer_ids=IDS)
    assert admin("import_ratings", **original) == {"imported": 2}
    assert participant(first, "delete", op="erase", rev=3)[0] == 200
    assert participant(first, "state")[0] == 400
    assert participant(second, "state")[1]["stage"] == "feedback"
    assert request(server, "import_ratings", token=server.admin, **original)[0] == 400
    clean = admin("export")
    assert first["pid"] not in str(clean)
    assert {e["pid"] for e in clean["events"]} == {second["pid"]}
    # Rebuilt packets must preserve the remaining person's IDs and locked originals.
    with ZipFile(BytesIO(admin("blind"))) as outer:
        current = {}
        for role, rows in (("R1", left), ("R2", right)):
            with ZipFile(BytesIO(outer.read(role + ".zip"))) as inner:
                packet, = json.loads(inner.read("packets.json"))
                assert packet["turns"]["U1"] == "record_right"
                current[role.lower()] = [r for r in rows if r["blind_packet_id"] == packet["blind_packet_id"]]
    assert admin("import_ratings", reviewer_ids=IDS, **current) == {"imported": 0}
    result = admin("report")
    assert (result["enrolled"], result["deleted"], result["submitted"], result["rated"]) == (2, 1, 1, 1)
