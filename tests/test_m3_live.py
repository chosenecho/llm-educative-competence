"""Offline tests only. No provider is contacted by pytest."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from src.learning import live_check as check

ROOT = Path(__file__).resolve().parents[1]
NODE = bool(shutil.which("node") and (ROOT / "pi_bench/node_modules/@mariozechner/pi-coding-agent").is_dir())
MODELS = {"data": [{"id": check.ROUTE, "pricing": {"prompt": "0.00000015", "completion": "0.0000006"}}]}


def fixture():
    return {"model": "group/auto-deepseek-v4-1-flash", "usage": {"prompt_tokens": 400, "completion_tokens": 200},
            "choices": [{"finish_reason": "stop", "message": {"content": "核对 [T1.R1] 和 [T1.R2]。",
                                                               "reasoning_content": "not for export"}}]}


def test_default_cli_cannot_send():
    output = subprocess.check_output([sys.executable, ROOT / "scripts/m3_live.py"], encoding="utf8")
    assert json.loads(output)["sent"] == 0


@pytest.mark.parametrize("price", ["NaN", "-1", "0", None])
def test_fail_closed_before_sending_if_price_unknown(price):
    def bad(method, *_):
        assert method == "GET"
        return {"data": [{"id": check.ROUTE, "pricing": {"prompt": price, "completion": "1"}}]}
    report = check.run(request=bad)
    assert report["status"] == "failed" and report["step"] == "pricing" and not report["rows"]


def test_alias_exact_match_and_accounting():
    rates = check.prices(MODELS)
    reply = fixture()
    assert check.measure(reply, rates)["estimated_cost"] == "0.00018000"
    reply["model"] += "-other"
    with pytest.raises(ValueError):
        check.measure(reply, rates)
    reply = fixture()
    reply["usage"]["prompt_tokens"] = True
    with pytest.raises(ValueError):
        check.measure(reply, rates)
    reply = fixture()
    reply["choices"][0]["finish_reason"] = "length"
    with pytest.raises(ValueError):
        check.measure(reply, rates)


@pytest.mark.skipif(not NODE, reason="Requires installed M2 Node dependencies")
def test_m2_relay_isolated_minimal_and_no_retry(monkeypatch):
    monkeypatch.setenv("LLM_API_KEY", "synthetic-test-only")
    calls = []

    def stub(method, path, raw, key):
        assert key == "synthetic-test-only"
        if method == "GET":
            return MODELS
        packet = json.loads(raw)
        mode = list(check.CASES)[len(calls)]
        check.validate_packet(packet, mode)
        for field, bad in [("history", ["other lesson"]), ("scoring_key", "hidden")]:
            altered = json.loads(raw)
            altered["messages"][1]["content"] = json.dumps(
                json.loads(packet["messages"][1]["content"]) | {field: bad})
            with pytest.raises(ValueError):
                check.validate_packet(altered, mode)
        with pytest.raises(ValueError):
            check.validate_packet(packet | {"tools": []}, mode)
        calls.append(mode)
        return fixture()

    report = check.run(request=stub)
    assert report["status"] == "pass" and report["kind"] == "stub"
    assert calls == list(check.CASES) and report["estimated_cost"] == "0.00072000"
    assert os.environ["LLM_API_KEY"] == "synthetic-test-only"
    assert all(t not in str(report) for t in ("synthetic-test-only", "not for export", "核对", "读书会"))


@pytest.mark.skipif(not NODE, reason="Requires installed M2 Node dependencies")
def test_endpoint_failure_is_not_a_success_or_a_zero_cost():
    calls = []

    def stub(method, *_):
        if method == "GET":
            return MODELS
        calls.append(method)
        raise OSError("never-log-provider-output")
    report = check.run(request=stub)
    assert calls == ["POST"] and report["status"] == "failed"
    assert report["estimated_cost"] is None and report["rows"][0]["status"] == "endpoint_error"
    assert "never-log" not in str(report)
