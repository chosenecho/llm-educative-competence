"""Retain CLI stdout for scripted sessions. No user input is read."""
import json
import sys
from test_tryout import run
from score import REPORT

SESSIONS = {
    "stop": "\ng\na\n",
    "change_direction": "g\n2\na\nf\n",
    "restore": "3\n0\n1\nq\n",
    "delegate": "只给成品\ng\n",
}

if __name__ == "__main__":
    path = REPORT.with_name("sessions.json")
    sessions = {k: {"stdin": v, "stdout": run(v).splitlines()} for k, v in SESSIONS.items()}
    result = json.dumps(sessions, indent=2, ensure_ascii=False) + "\n"
    if sys.argv[1:] == ["--save"]:
        with path.open("x", encoding="utf8", newline="\n") as out:
            out.write(result)
    elif sys.argv[1:] or result != path.read_text(encoding="utf8"):
        raise SystemExit("unexpected arguments or CLI output differs")
    print("OK", len(sessions), "CLI sessions")
