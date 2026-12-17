#!/bin/bash
# Create/start/stop an isolated DSH Web inside /opt/ka-dsh-lab without touching ka-dsh.service.
set -euo pipefail
LAB=/opt/ka-dsh-lab
ISO_ROOT=/home/lab/mvp0-iso
# Outside-chroot paths:
OUT_ISO="$LAB/home/lab/mvp0-iso"
OUT_HOME="$OUT_ISO/home"
OUT_DSH="$OUT_HOME/.dsh"
OUT_PROFILE="$OUT_DSH/profiles/web"
OUT_WORK="$OUT_ISO/work"
PLUGIN_SRC="${1:-}"
ACTION="${2:-status}"
PORT=18960
STUB_PORT=18961
PID_DIR="$OUT_ISO/run"
LOG_DIR="$OUT_ISO/logs"

redact() { sed -E 's/token=[A-Za-z0-9_-]+/token=REDACTED/g'; }

status() {
  echo "service=$(systemctl is-active ka-dsh.service 2>/dev/null || true)"
  echo "iso_root_exists=$( [[ -d $OUT_ISO ]] && echo yes || echo no )"
  if [[ -f $PID_DIR/web.pid ]]; then
    echo "web_pid=$(cat $PID_DIR/web.pid) alive=$(kill -0 $(cat $PID_DIR/web.pid) 2>/dev/null && echo yes || echo no)"
  fi
  if [[ -f $PID_DIR/stub.pid ]]; then
    echo "stub_pid=$(cat $PID_DIR/stub.pid) alive=$(kill -0 $(cat $PID_DIR/stub.pid) 2>/dev/null && echo yes || echo no)"
  fi
  ss -lntp | grep -E ":($PORT|$STUB_PORT)\b" || true
  # Never dump raw logs with tokens; only say whether ready URL appeared.
  if [[ -f $LOG_DIR/web.out ]]; then
    if grep -Eq "http://127\.0\.0\.1:$PORT/\?token=" "$LOG_DIR/web.out"; then
      echo "web_ready=yes"
    else
      echo "web_ready=no"
    fi
  fi
}

prepare() {
  [[ -n "$PLUGIN_SRC" && -f "$PLUGIN_SRC/package.json" ]] || { echo "need plugin src dir"; exit 2; }
  mkdir -p "$OUT_PROFILE/node_modules" "$OUT_WORK" "$PID_DIR" "$LOG_DIR"
  chown -R ka-dsh:ka-dsh "$OUT_ISO"
  rm -rf "$OUT_PROFILE/node_modules/dsh-mvp0-probe"
  mkdir -p "$OUT_PROFILE/node_modules/dsh-mvp0-probe"
  # copy package files listed in package.json
  python3 - <<PY
import json, pathlib, shutil
src = pathlib.Path("$PLUGIN_SRC")
dst = pathlib.Path("$OUT_PROFILE/node_modules/dsh-mvp0-probe")
pkg = json.loads((src/"package.json").read_text())
assert pkg["name"]=="dsh-mvp0-probe"
for name in ["package.json", *pkg.get("files", [])]:
    p = src/name
    if p.is_dir():
        shutil.copytree(p, dst/name, dirs_exist_ok=True)
    else:
        shutil.copy2(p, dst/name)
print("copied", pkg["version"])
PY
  cat > "$OUT_PROFILE/package.json" <<'JSON'
{
  "name": "mvp0-iso-profile",
  "private": true,
  "dsh": {
    "profile": {
      "bundles": [
        "@deepseek-ai/dsh-base",
        "@deepseek-ai/dsh-web-app",
        "dsh-mvp0-probe"
      ]
    }
  },
  "dependencies": {
    "dsh-mvp0-probe": "0.1.1"
  }
}
JSON
  # Minimal model patch: local stub only (no paid APIs)
  cat > "$OUT_PROFILE/cordis.patch.yml" <<YAML
- id: agent-default-model
  config:
    provider: local-eh
    model: eh-local
- id: llm-pi-ai
  config:
    providers:
      local-eh:
        apiKeyEnv: EH_TEST_LOCAL_KEY
        api: openai-completions
        baseURL: http://127.0.0.1:$STUB_PORT/v1
        models:
          - id: eh-local
            contextWindow: 32768
            maxTokens: 1536
            input: [text]
- id: working-directory-context
  disabled: true
- id: session-title-llm
  disabled: true
- id: llm-retry
  disabled: true
- id: agent-preset-registry
  config:
    default: chat
- id: preset-chat
  config:
    id: chat
    order: 2
    plugins:
      - id: persona
        name: '@deepseek-ai/dsh-persona'
        config:
          prefix: 你是中文助手，请按用户要求完成任务。
          complete: true
          includeRuntimeContext: false
YAML
  # stub server script
  cat > "$OUT_ISO/stub_server.py" <<'PY'
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
PORT = int(__import__("os").environ.get("STUB_PORT", "18961"))
class H(BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        try:
            req = json.loads(raw.decode() or "{}")
        except Exception:
            self.send_error(400); return
        if self.path != "/v1/chat/completions" or req.get("model") != "eh-local":
            self.send_error(403); return
        text = "隔离宿主 stub 回复。"
        chunk = {"id":"stub","object":"chat.completion.chunk","choices":[{"index":0,"delta":{"role":"assistant","content":text},"finish_reason":None}]}
        done = {"id":"stub","object":"chat.completion.chunk","choices":[{"index":0,"delta":{},"finish_reason":"stop"}],"usage":{"prompt_tokens":8,"completion_tokens":6,"total_tokens":14}}
        self.send_response(200)
        self.send_header("Content-Type","text/event-stream")
        self.end_headers()
        self.wfile.write(f"data: {json.dumps(chunk, ensure_ascii=False)}\n\n".encode())
        self.wfile.write(f"data: {json.dumps(done, ensure_ascii=False)}\n\n".encode())
        self.wfile.write(b"data: [DONE]\n\n")
ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
PY
  chown -R ka-dsh:ka-dsh "$OUT_ISO"
  # Ensure daily profile untouched marker
  echo "prepared $OUT_ISO"
}

start_iso() {
  prepare
  if [[ -f $PID_DIR/web.pid ]] && kill -0 "$(cat $PID_DIR/web.pid)" 2>/dev/null; then
    echo "already running"; status; exit 0
  fi
  # stub outside chroot is fine (listens on WSL lo)
  STUB_PORT=$STUB_PORT /usr/bin/python3 "$OUT_ISO/stub_server.py" >"$LOG_DIR/stub.out" 2>"$LOG_DIR/stub.err" &
  echo $! > "$PID_DIR/stub.pid"
  # Start DSH inside lab root as ka-dsh, separate DSH_HOME
  # Use chroot so /app /node /home/lab resolve like the service.
  cat > "$OUT_ISO/start_web.sh" <<EOF
#!/bin/bash
set -euo pipefail
export HOME=/home/lab/mvp0-iso/home
export USER=ka-dsh
export DSH_HOME=/home/lab/mvp0-iso/home/.dsh
export DSH_TELEMETRY_MODE=DISABLED
export EH_TEST_LOCAL_KEY=local-only
export PATH=/node/bin:/usr/bin:/bin
export LANG=C.UTF-8
cd /home/lab/mvp0-iso/work
exec /node/bin/node /app/node_modules/@deepseek-ai/dsh/lib/bin.js web --no-open --host 127.0.0.1 --port $PORT
EOF
  chmod +x "$OUT_ISO/start_web.sh"
  chown ka-dsh:ka-dsh "$OUT_ISO/start_web.sh"
  # Run under chroot as ka-dsh
  chroot "$LAB" /usr/bin/su -s /bin/bash ka-dsh -c "/home/lab/mvp0-iso/start_web.sh"     >"$LOG_DIR/web.out" 2>"$LOG_DIR/web.err" &
  echo $! > "$PID_DIR/web.pid"
  # wait ready
  for i in $(seq 1 60); do
    if grep -Eq "http://127\.0\.0\.1:$PORT/\?token=" "$LOG_DIR/web.out" 2>/dev/null; then
      echo "started"
      status
      exit 0
    fi
    sleep 1
  done
  echo "start timeout"
  status
  echo "WEB_ERR_REDACTED<<"
  redact < "$LOG_DIR/web.err" | tail -c 2500 || true
  echo ">>WEB_ERR_REDACTED"
  exit 1
}

stop_iso() {
  for name in web stub; do
    if [[ -f $PID_DIR/$name.pid ]]; then
      pid=$(cat "$PID_DIR/$name.pid")
      if kill -0 "$pid" 2>/dev/null; then
        kill "$pid" || true
        sleep 1
        kill -9 "$pid" 2>/dev/null || true
        echo "stopped $name $pid"
      fi
      rm -f "$PID_DIR/$name.pid"
    fi
  done
  # also kill any leftover listeners we own on iso ports (careful: only these ports)
  for p in $PORT $STUB_PORT; do
    ss -lntp | grep ":$p\b" || true
  done
  status
}

obs() {
  f="$OUT_DSH/mvp0-host-observations.jsonl"
  if [[ -f $f ]]; then
    echo "obs_path=$f"
    wc -l < "$f"
    # print observations (no tokens expected)
    cat "$f"
  else
    echo "obs_missing"
  fi
}

case "$ACTION" in
  prepare) prepare ;;
  start) start_iso ;;
  stop) stop_iso ;;
  status) status ;;
  obs) obs ;;
  *) echo "usage: $0 <plugin_src> {prepare|start|stop|status|obs}"; exit 2 ;;
esac
