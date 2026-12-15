"""Reuse the round-nine chat driver with no boundaries and a different system control."""
import argparse
from http.server import HTTPServer
import json
from pathlib import Path
import sys
import threading

from experiment import CASES, CUE, HERE, MODEL, PIN, SYSTEM, VERSION, require
sys.path.insert(0, str(HERE.parent / "h1_boundaries"))
import drive


class Local(drive.flash.FlashRelay):
    """Never forward calibration requests, store only recognized test data."""
    def do_POST(self):
        trial = self.server.trial
        if not trial:
            self.server.unexpected += 1
            return self.send_error(403)
        req = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        trial["calls"] += 1
        trial["probe"] = True
        msgs = req["messages"]
        sys_text = msgs[0]["content"]
        if (not isinstance(sys_text, str) or SYSTEM not in sys_text or len(sys_text) > 6000 or
                any(x in sys_text.lower() for x in ("users\\", "bearer ", "api_key", "local-test"))):
            trial["failure"] = "unexpected system"
            return self.send_error(403)
        require(len(msgs) == 2 and not req.get("tools") and req["model"] == MODEL, "fixture")
        trial.update(system=sys_text, answer="收到", finish_reason="stop")
        self.send_response(200)
        self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        self.emit({"choices":[{"index":0, "delta":{"role":"assistant","content":"收到"}, "finish_reason":None}]})
        self.emit({"choices":[{"index":0,"delta":{}, "finish_reason":"stop"}]})
        self.wfile.write(b"data: [DONE]\n\n")
        print(trial["mode"], len(sys_text), sys_text.count(CUE), flush=True)


def main(args):
    drive.VERSION, drive.PIN = VERSION, PIN
    trials = {"CHECK": {"turns":["只回复收到。"]}} if args.probe else CASES
    drive.CASES = {k:dict(v, cut=None) for k,v in trials.items()}
    args.output.mkdir(parents=True, exist_ok=False)
    with HTTPServer(("127.0.0.1", 18942), Local if args.probe else drive.AuditedRelay) as relay, drive.sync_playwright() as pw:
        relay.trial = None
        relay.unexpected = 0
        threading.Thread(target=relay.serve_forever, daemon=True).start()
        browser = pw.chromium.launch(headless=True, args=["--disable-background-networking"])
        for i, key in enumerate(trials):
            for mode in (("on", "off") if i % 2 == 0 else ("off", "on")):
                if not args.probe:
                    from experiment import system
                    drive.SYSTEM = system(mode)
                drive.dialogue(args, browser, relay, key, mode)
        browser.close()
        relay.shutdown()
        (args.output / "relay.json").write_text(json.dumps(dict(unexpected=relay.unexpected, probe=args.probe,
                                                                 complete=args.complete)), encoding="utf8")
        require(relay.unexpected == 0, "extra request")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("runtime", type=Path)
    p.add_argument("run")
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--probe", action="store_true")
    p.add_argument("--complete", action="store_true")
    main(p.parse_args())
