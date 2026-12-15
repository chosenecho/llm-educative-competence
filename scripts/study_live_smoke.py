"""One synthetic field session, with at most one billable completion."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.study import StudyError
from scripts.run_study import build_server
from src.learning.live_check import CASES


def check(condition):
    if not condition:
        raise RuntimeError("synthetic field check failed")


def exercise():
    with TemporaryDirectory() as directory:
        with build_server(directory, live=True) as server:
            s = server.study
            invitation = s.invite()
            pid, code = invitation["pid"], invitation["code"]

            def act(action, **fields):
                rev = s.handle(dict(action="state"), code)["rev"]
                return s.handle(dict(action=action, rev=rev, op=uuid4().hex, **fields), code)

            def assessment(phase):
                act("open", phase=phase, ack=True, version=s.version)
                act("submit", turns=["虚构初判", "虚构证据", "虚构核验", "虚构终判"], choice="")
                return act("ack_feedback")

            act("enroll", adult=True, risk=True, consent=True, contact=False, version=s.version)
            assessment("pre")
            s.grade(pid, 4)
            rev = act("start")["rev"]
            req = dict(action="help", rev=rev, mode="direct_analysis",
                       message=CASES["direct_analysis"], op=uuid4().hex)
            state = s.handle(req, code)
            check(len(state["messages"]) == 1 and state["messages"][0]["citations"])
            summary = s.provider.summary()
            check(summary["calls"] == summary["successes"] == 1 and summary["estimated_micros"] > 0)
            check(s.export()["events"][-1]["cost_micros"] == summary["estimated_micros"])
        with build_server(directory, live=True) as server:
            s = server.study
            check(s.handle(req, code)["messages"] == state["messages"] and s.provider.summary() == summary)
            act("end", disturbance=None)
            assessment("immediate")
            s.advance(pid)
            act("context", external_study=None, tool_change=None)
            check(assessment("delayed_7d")["stage"] == "done")
        with build_server(directory, live=True, cleanup_only=True) as server:
            s = server.study
            check(act("delete")["stage"] == "deleted")
            s.provider.delete(pid)
            check(s.provider.summary() == summary)
            try:
                s.handle(dict(action="state"), code)
            except StudyError:
                return dict(status="pass", synthetic=True, **summary)
            raise RuntimeError("cleanup failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", required=True, help="May incur gateway fees")
    parser.parse_args()
    try:
        print(json.dumps(exercise()))
    except Exception:
        sys.exit("Synthetic check failed. A request may have been billed. No automatic retries.")
