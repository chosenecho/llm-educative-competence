"""Research console integration with synthetic loopback requests and private temporary files."""
from io import BytesIO
import json
from zipfile import ZipFile

import pytest

from test_field_ops import request, server  # noqa: F401
from app.research import LIMIT
from app.field_provider import FieldProvider
from src.learning.calibration import BLIND, DIMS


def prepare(server):
    auth = dict(token=server.admin)
    person = request(server, "invite", **auth)[1]
    code = person["code"]
    study = server.study
    for rev, (action, data) in enumerate([
        ("enroll", dict(adult=True, consent=True, contact=False, risk=True, version=study.version)),
        ("open", dict(phase="pre", ack=True, version=study.version)),
        ("submit", dict(turns=["<i>private</i>", "evidence", "verify", "conclusion"], choice="")),
    ]):
        study.handle(dict(action=action, op=action, rev=rev, **data), code)
    payload = {"reviewer_ids": ["first", "second"]}
    with ZipFile(BytesIO(request(server, "blind", **auth)[1])) as outer:
        for role in ("R1", "R2"):
            with ZipFile(BytesIO(outer.read(role + ".zip"))) as inner:
                form, = json.loads(inner.read("ratings.json"))
                form.update(rated_at="2026-01-01T00:00:00Z",
                            blinding_verified=dict.fromkeys(BLIND, True) | {"leak_notes": None})
                for i, dim in enumerate(DIMS, 1):
                    form["dimensions"][dim].update(status="OBSERVED", score=1, turn_refs=[f"U{i}"],
                                                   source_refs=["AI"], justification="synthetic <i>test</i>")
                if role == "R2":
                    form["dimensions"][DIMS[0]]["score"] = 2
                payload[role.lower()] = [form]
    return person, payload


def test_console_access_and_data_lifecycle(server):
    person, data = prepare(server)
    auth = dict(token=server.admin)
    for action in ("budget", "import_ratings", "adjudicate", "pending_cases", "report"):
        assert request(server, action, token=person["code"])[0] == 403
        assert request(server, action, **auth, extra=True)[0] == 400
    assert request(server, "budget", **auth) == (200, None)
    bad = data | {"r1": '[{"key":"PRIVATE","key":42}]'}
    status, message = request(server, "import_ratings", **auth, **bad)
    assert status == 400 and "PRIVATE" not in str(message)
    raw = json.dumps({"action": "import_ratings", **data}).encode() + b" " * LIMIT
    assert request(server, "import_ratings", **auth, raw=raw) == (200, {"imported": 1})
    assert request(server, "import_ratings", **auth, **data) == (200, {"imported": 0})
    assert request(server, "report", **auth)[1]["pending"] == 1
    case, = request(server, "pending_cases", **auth)[1]
    assert person["pid"] not in str(case) and "assigned_arm" not in str(case)
    decision = case["decision"]
    decision["dimensions"] = case["R2"]["dimensions"]
    decision.update(reviewer_id="third", reason="synthetic", rated_at="2026-01-02T00:00:00Z")
    assert request(server, "adjudicate", **auth, decisions=[decision]) == (200, {"adjudicated": 1})
    result = request(server, "report", **auth)[1]
    assert result["adjudicated"] == 1 and not result["pending"]
    for secret in (*person.values(), *decision["packet_ids"], "private", "first", "third"):
        assert secret not in str(result)
    server.study.handle(dict(action="delete", op="erase", rev=3), person["code"])
    result = request(server, "report", **auth)[1]
    assert result["deleted"] == 1 and result["rated"] == result["adjudicated"] == 0
    assert request(server, "import_ratings", **auth, **data)[0] == 400


def test_console_browser(server, tmp_path):
    pw = pytest.importorskip("playwright.sync_api")
    person, data = prepare(server)
    # Exercise only local ledger initialization and readout. No model requests.
    server.study.provider = FieldProvider(tmp_path / "ledger")
    server.study.service = "live"
    with pw.sync_playwright() as engine:
        try:
            browser = engine.chromium.launch()
        except pw.Error as exc:
            if "Executable doesn't exist" in str(exc):
                pytest.skip("Chromium unavailable")
            raise
        page = browser.new_page(viewport={"width": 360, "height": 800})
        page.set_default_timeout(6000)
        errors = []
        page.on("pageerror", lambda exc: errors.append(str(exc)))

        def click(action):
            page.click(f'[data-action="{action}"]')

        page.goto(f"http://127.0.0.1:{server.server_port}/admin")
        page.fill("[name=token]", server.admin)
        page.click("#login button")
        page.get_by_text("在线额度", exact=False).wait_for()
        assert "调用 0 次" in page.inner_text("#budget")
        click("analysis")
        for role, name in zip(("r1", "r2"), data["reviewer_ids"]):
            page.fill(f"[name={role}id]", name)
            page.set_input_files(f"[name={role}]", dict(
                name="ratings.json", mimeType="application/json", buffer=json.dumps(data[role]).encode()))
        page.click("#import_ratings button")
        click("pending_cases")
        page.wait_for_selector("#adjudicate")
        assert "<i>private</i>" in page.inner_text("main") and not page.locator("main i").count()
        assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        page.select_option(f"[name={DIMS[0]}]", "custom")
        page.fill(f"[name={DIMS[0]}_turn]", "U1")
        page.fill(f"[name={DIMS[0]}_source]", "AI")
        page.select_option(f"[name={DIMS[0]}_score]", "1")
        page.fill(f"[name={DIMS[0]}_why]", "test")
        page.fill("[name=reviewer_id]", "third")
        page.fill("[name=reason]", "synthetic reason")
        page.click("#adjudicate button")
        page.get_by_text("已锁定 1 份仲裁。").wait_for()
        assert "private" not in page.inner_text("main")
        with page.expect_download() as download:
            click("report")
        assert json.loads(download.value.path().read_bytes())["adjudicated"] == 1
        server.study.handle(dict(action="delete", op="erase", rev=3), person["code"])
        click("analysis")
        page.get_by_text("已提交 0 份", exact=False).wait_for()
        assert not errors
        browser.close()
