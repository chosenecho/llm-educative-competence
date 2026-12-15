"""Run the M2 local app. Python 3.11+, no dependencies for replay."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.workspace import Conflict, LIMIT, Workspace  # noqa: E402

ASSETS = {"/": ("index.html", "text/html"), "/app.js": ("app.js", "text/javascript"),
          "/style.css": ("style.css", "text/css"), "/mark.svg": ("mark.svg", "image/svg+xml")}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass  # Don't record lesson data, query strings or filenames.

    def send(self, status, payload, mime="application/json"):
        if mime == "application/json":
            payload = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; object-src 'none'; "
                         "base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(payload)

    def local(self):
        host = self.headers.get("Host")
        return (host in {f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}"}
                and self.headers.get("Origin") in (None, "http://" + host))

    def do_GET(self):
        if not self.local():
            return self.send(403, {})
        asset = ASSETS.get(self.path.split("?")[0])
        if not asset:
            return self.send(404, {})
        self.send(200, (ROOT / "app" / asset[0]).read_bytes(), asset[1])

    def do_POST(self):
        body = None
        try:
            n = int(self.headers.get("Content-Length", "0"))
            if not 0 < n < LIMIT * 2:
                return self.send(413, {"error": "请求过大或为空"})
            # Closing a socket with unread data can discard the 403 on Windows.
            raw = self.rfile.read(n)
            if (not self.local() or self.path != "/api"
                    or self.headers.get_content_type() != "application/json"
                    or self.headers.get("X-Knowledge") != "m2"):
                return self.send(403, {"error": "请通过本机学习页操作"})
            body = json.loads(raw.decode())
            result = self.server.workspace.handle(body, self.headers.get("X-Temporary", ""))
        except Conflict as exc:
            return self.send(409, {"error": str(exc)})
        except (RuntimeError, OSError):
            return self.send(503, {"error": "服务未完成请求，请检查模型连接或本地写入权限。原档案未变更。"})
        except (TypeError, KeyError, IndexError, AttributeError, ValueError, RecursionError) as exc:
            msg = str(exc) if type(exc) is ValueError and body_is_action(body) else "数据格式或档案校验失败，未更改记录"
            return self.send(400, {"error": msg})
        self.send(200, result)


def body_is_action(body):
    return isinstance(body, dict) and body.get("op") != "restore"


def build_server(path, port=0, live=False):
    workspace = Workspace(path, live=live)
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    server.workspace = workspace
    return server


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default=8765, type=int)
    parser.add_argument("--data-dir", type=Path, default=Path.home() / ".knowledge-agent" / "m2")
    parser.add_argument("--live", action="store_true", help="Explicitly send tutor requests to the configured model")
    args = parser.parse_args()
    path = args.data_dir.expanduser().resolve() / "lessons.json"
    if path.is_relative_to(ROOT):
        parser.error("Choose a private --data-dir outside this repository.")
    with build_server(path, args.port, args.live) as server:
        print(f"Knowledge Agent ({'LIVE' if args.live else 'REPLAY'})  http://127.0.0.1:{server.server_port}/", flush=True)
        print(f"Local data: {path}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
