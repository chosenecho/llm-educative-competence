"""Product tutor regression tests. No real provider or Python verification sandbox."""

import json
import shutil
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.learning import tutor  # noqa: E402


@pytest.fixture
def session():
    return {
        "id": "ses_tutor", "minutes": 10, "goal": "判断证据", "events": [],
        "material": tutor.sample_material(), "mode": "guided_hints",
        "assessments": [{"private_answer_key": "do not send"}],
    }


def test_material_versions_and_stable_row_references():
    md = "阅读材料\n\n|组别|数值|\n|:---|---:|\n|参课|2|\n|未参课|3|\n补充\n甲\t乙\n一\t二"
    parsed = tutor.parse_material("题目", md)
    assert parsed == tutor.parse_material("题目", md.replace("\n", "\r\n"))
    assert parsed["version"] != tutor.parse_material("题目", md.replace("3", "4"))["version"]
    assert [b["id"] for b in parsed["blocks"]] == ["P1", "T1.R1", "T1.R2", "P2", "T2.R1"]
    assert parsed["blocks"][1]["columns"] == ["组别", "数值"]
    assert parsed["blocks"][1]["cells"] == ["参课", "2"]
    assert parsed["blocks"][-1]["text"] == "甲：一；乙：二"


@pytest.mark.parametrize("bad", ["", " \t", "a|a\n1|2", "|x|y|\n|---|---|", "x|y\n1|2|3", "x" * 20001])
def test_unusable_material_rejected(bad):
    with pytest.raises(ValueError):
        tutor.parse_material("题目", bad)


@pytest.mark.parametrize("tamper", ["stale", "paragraph", "row", "duplicate", "unknown"])
def test_import_material_checks_version_and_source_positions(tamper):
    material = tutor.sample_material()
    tutor.validate_material(material)
    blocks = material["blocks"]
    if tamper == "stale":
        blocks[0]["text"] = "编辑后的旧版本"
    elif tamper == "paragraph":
        blocks[0]["id"] = "P0"
    elif tamper == "row":
        blocks[-1]["cells"][0] = "另一组"
    elif tamper == "duplicate":
        blocks[-1]["id"] = blocks[-2]["id"]
    else:
        blocks[0]["kind"] = "custom"
    if tamper != "stale":
        material["version"] = tutor._version(material["title"], blocks)
    with pytest.raises(ValueError):
        tutor.validate_material(material)


def test_selected_refs_are_current_material_only(session):
    session["selected_refs"] = ["P2"]
    assert tutor.reply(session, "这段怎么理解？")["refs"] == ["P2"]
    session["material"] = tutor.parse_material("标题", "句子一\n句子二")
    assert "句子二" in tutor.reply(session, "这段怎么理解？")["text"]
    session["selected_refs"] = ["P9"]
    with pytest.raises(ValueError):
        tutor.reply(session, "失效的段落")


@pytest.mark.parametrize(("expression", "result"), [
    ("180 / 200 - 180 / 300", "0.3"),
    ("90％ − 60%", "0.3"),
    ("0.1 + 0.2", "0.3"),
    ("（2 + 1）× -4 ÷ 2", "-6"),
    ("-0", "0"),
])
def test_fixed_calculator(expression, result):
    assert tutor.calculate(expression) == result


@pytest.mark.parametrize("bad", [
    "1 / 0", "[]", "open('test')", "__import__('os')", "x = 5", "2 ** 100", "3//4", "2.0.0",
    "1" * 161, "True", "", "()", "1e5", "1;2",
])
def test_calculator_denies_unavailable_operations(bad):
    with pytest.raises(ValueError):
        tutor.calculate(bad)


def test_replay_switch_immediate_no_external_tools(session, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Replay must not start subprocesses")

    monkeypatch.setattr(subprocess, "run", forbidden)
    first = tutor.reply(session, "能提示一下吗？")
    assert first["source"] == "replay" and first["text"].endswith("？")
    assert "30 个百分点" not in first["text"]
    session["events"].append(dict(first, kind="message", contributor="ai", mode="guided_hints"))
    assert first["text"] != tutor.reply(session, "下一步呢？")["text"]
    for mode, expected in [("direct_analysis", "30 个百分点"), ("worked_example", "180 ÷ 200"), ("audit_ai", "审核")]:
        session["mode"] = mode
        reply = tutor.reply(session, "请继续")
        assert expected in reply["text"]
        assert set(reply["refs"]) <= {b["id"] for b in session["material"]["blocks"]}
        assert "T1.R1" in reply["refs"]


def test_replay_user_source_cannot_inherit_sample_conclusions(session):
    session["material"] = tutor.parse_material("新题", "一段材料\n第二段不同的证据")
    for mode in ("direct_analysis", "worked_example", "guided_hints", "audit_ai"):
        session["mode"] = mode
        reply = tutor.reply(session, "对 P2 做分析")
        assert reply["refs"] == ["P2"]
        assert "第二段不同的证据" in reply["text"]
        assert "90%" not in reply["text"]


def test_live_failure_does_not_retry_or_expose_payload(session, monkeypatch):
    attempts = []

    def unavailable(*args, **kwargs):
        attempts.append(1)
        raise subprocess.TimeoutExpired("secret", 1)

    monkeypatch.setattr(subprocess, "run", unavailable)
    with pytest.raises(RuntimeError, match="模型端点") as caught:
        tutor.reply(session, "秘密内容", live=True)
    assert len(attempts) == 1 and not session["events"]
    assert "secret" not in str(caught.value) and "秘密内容" not in str(caught.value)


@pytest.mark.skipif(
    not shutil.which("node") or not (ROOT / "pi_bench/node_modules/@mariozechner/pi-coding-agent").exists(),
    reason="Live adapter integration requires Node and npm ci in pi_bench",
)
def test_live_bridge_respects_preference_and_context_isolation(session, monkeypatch):
    received = []

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            received.append((self.path, self.headers.get("Authorization"), json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
            self.send_response(200)
            self.end_headers()
            self.wfile.write(json.dumps({"choices": [{"message": {
                "content": "<thinking>hidden</thinking>结论 [P1] [T1.R2] [P99]"
            }}]}).encode())

    with HTTPServer(("127.0.0.1", 0), Handler) as stub:
        monkeypatch.setenv("LLM_BASE_URL", f"http://127.0.0.1:{stub.server_port}/v1")
        monkeypatch.setenv("LLM_API_KEY", "mock-test-value")
        monkeypatch.setenv("LLM_MODEL", "mock-model")
        session["mode"] = "direct_analysis"
        session["selected_refs"] = ["T1.R2"]
        session["events"] = [{"kind": "message", "contributor": "learner", "text": "之前希望提示"}]
        thread = threading.Thread(target=stub.serve_forever, daemon=True)
        thread.start()
        try:
            answer = tutor.reply(session, "请直接分析", live=True)
        finally:
            stub.shutdown()
            thread.join(timeout=5)
    assert len(received) == 1
    path, auth, body = received[0]
    assert path == "/v1/chat/completions" and auth == "Bearer mock-test-value"
    assert "tools" not in body and body["model"] == "mock-model"
    system, user = body["messages"]
    assert "直接回答" in system["content"] and "python_verify_sandbox" not in system["content"]
    assert "之前希望提示" in user["content"] and "请直接分析" in user["content"]
    assert "private_answer_key" not in user["content"]
    assert json.loads(user["content"])["selected_refs"] == ["T1.R2"]
    assert answer == {"text": "结论 [P1] [T1.R2]", "refs": ["P1", "T1.R2"], "source": "live"}
