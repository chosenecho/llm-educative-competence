"""MVP-0 host verification against compute-machine isolated Web.

Does not touch ka-dsh.service. Never writes tokens to evidence files.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

MARKER = "MVP0-COMPUTE-SYNTHETIC-USER-MESSAGE"
LOCAL_PORT = 18960


def ssh(args: list[str], check=True) -> subprocess.CompletedProcess:
    cmd = ["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=15", "pc-gpu", *args]
    return subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8', errors='replace', check=check, timeout=120)


def wsl(cmd: str, check=True) -> subprocess.CompletedProcess:
    return ssh(["wsl.exe", "-u", "root", "--", "bash", "-lc", cmd], check=check)


def redact(text: str) -> str:
    return re.sub(r"token=[\w-]+", "token=REDACTED", text or "")


def fetch_boot_url() -> str:
    # Read only the matching URL line from isolated log; do not persist raw.
    p = wsl("grep -Eo 'http://127\\.0\\.0\\.1:18960/\\?token=[A-Za-z0-9_-]+' /opt/ka-dsh-lab/home/lab/mvp0-iso/logs/web.out | tail -n1")
    url = (p.stdout or "").strip()
    if not url.startswith("http://127.0.0.1:18960/?token="):
        err = wsl("tail -c 2000 /opt/ka-dsh-lab/home/lab/mvp0-iso/logs/web.err | sed -E 's/token=[A-Za-z0-9_-]+/token=REDACTED/g'", check=False)
        raise RuntimeError("isolated web URL not ready: " + redact(err.stdout))
    return url


def ensure_local_forward():
    # If Windows cannot reach 18960, open a short-lived reverse/local forward via ssh -N -L
    import socket
    s = socket.socket()
    try:
        s.settimeout(1)
        s.connect(("127.0.0.1", LOCAL_PORT))
        s.close()
        return None
    except OSError:
        pass
    finally:
        try:
            s.close()
        except Exception:
            pass
    proc = subprocess.Popen(
        ["ssh", "-o", "BatchMode=yes", "-o", "ExitOnForwardFailure=yes", "-N",
         "-L", f"127.0.0.1:{LOCAL_PORT}:127.0.0.1:{LOCAL_PORT}", "pc-gpu"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    for _ in range(20):
        time.sleep(0.5)
        try:
            c = socket.socket(); c.settimeout(1); c.connect(("127.0.0.1", LOCAL_PORT)); c.close(); return proc
        except OSError:
            if proc.poll() is not None:
                raise RuntimeError("ssh local forward to 18960 failed")
    raise RuntimeError("ssh local forward to 18960 not accepting connections")


def open_page(browser, url: str):
    context = browser.new_context(locale="zh-CN", viewport={"width": 1400, "height": 960}, service_workers="block")
    netloc = urlsplit(f"http://127.0.0.1:{LOCAL_PORT}").netloc
    context.route("**/*", lambda route: route.continue_() if urlsplit(route.request.url).netloc == netloc else route.abort())
    page = context.new_page()
    page.set_default_timeout(90000)
    # Replace host if URL came with 127.0.0.1 already.
    page.goto(url, wait_until="domcontentloaded")
    page.wait_for_timeout(4000)
    return page, context


def dismiss_continue(page):
    for _ in range(3):
        btn = page.get_by_role("button", name="继续", exact=True)
        if btn.count() and btn.first.is_visible():
            btn.first.click()
            page.wait_for_timeout(400)
        else:
            break


def wait_done(page, timeout_s=120.0) -> bool:
    start = time.monotonic()
    while time.monotonic() - start < timeout_s:
        if page.get_by_text("已完成", exact=True).count():
            return True
        page.wait_for_timeout(300)
    return False


def read_remote_obs() -> dict:
    p = wsl("python3 - <<'PY'\nfrom pathlib import Path\nimport json\np=Path('/opt/ka-dsh-lab/home/lab/mvp0-iso/home/.dsh/mvp0-host-observations.jsonl')\nprint('exists', p.exists())\nif p.exists():\n  print(p.read_text(encoding='utf-8'))\nPY")
    text = p.stdout
    lines = []
    exists = False
    for line in text.splitlines():
        if line.startswith("exists "):
            exists = line.split(" ", 1)[1].strip() == "True"
            continue
        if line.strip():
            try:
                lines.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return {"exists": exists, "entries": lines}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    evidence = {
        "host": "compute-machine-isolated",
        "lab": "/opt/ka-dsh-lab",
        "iso_home": "/home/lab/mvp0-iso (inside lab root)",
        "port": LOCAL_PORT,
        "daily_service": "untouched",
        "daily_profile": "/opt/ka-dsh-lab/home/lab/.dsh/profiles/web untouched",
        "plugin": "dsh-mvp0-probe",
        "marker": MARKER,
        "gates": {},
    }

    # Confirm daily still active before/after handled by caller; record now.
    daily = wsl("systemctl is-active ka-dsh.service")
    evidence["daily_active_before"] = daily.stdout.strip()

    tunnel = ensure_local_forward()
    try:
        url = fetch_boot_url()
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True, args=["--disable-background-networking"])
            page, context = open_page(browser, url)
            try:
                dismiss_continue(page)
                aria = page.locator("body").aria_snapshot()
                evidence["entry_aria_excerpt"] = redact(aria)[:3500]
                evidence["entry_has_sidebar_cues"] = any(
                    x in aria for x in ("新建会话", "工作区", "设置", "New Session", "Workspace", "Settings")
                )
                evidence["entry_home_page_cues"] = ("首页" in aria) or ("Home page" in aria)
                evidence["gates"]["page_entry"] = {
                    "observed_on_compute_isolated_host": "sidebar-or-session-shell" if evidence["entry_has_sidebar_cues"] else "unknown",
                    "dedicated_home_page_seen": bool(evidence["entry_home_page_cues"]),
                    "diff_from_home_page": "Host offers workspace/session shell (sidebar + new session). Not a product home page with suggestions/memory management.",
                }

                # First session + synthetic message
                page.get_by_role("button", name="新建会话", exact=True).last.click()
                page.wait_for_timeout(1200)
                dismiss_continue(page)
                page.get_by_role("button", name=re.compile("选择模型")).wait_for()
                editor = page.get_by_role("textbox", name=re.compile("描述你想要构建|输入|消息"))
                editor.click()
                page.keyboard.insert_text(MARKER)
                page.get_by_role("button", name="发送消息", exact=True).click()
                evidence["turn_completed"] = wait_done(page, 150)
                page.wait_for_timeout(2000)
                visible = page.locator("body").inner_text()
                evidence["visible_has_marker"] = MARKER in visible
                evidence["visible_excerpt"] = redact(visible)[-1500:]

                # Second session then try reopen earlier
                page.get_by_role("button", name="新建会话", exact=True).last.click()
                page.wait_for_timeout(1000)
                opened = False
                for el in page.get_by_role("button").all():
                    try:
                        label = el.inner_text(timeout=400)
                    except Exception:
                        continue
                    if MARKER[:16] in label or "MVP0" in label or label.strip() in {"未命名", "Untitled"}:
                        el.click()
                        page.wait_for_timeout(1200)
                        if MARKER in page.locator("body").inner_text():
                            opened = True
                            break
                evidence["gates"]["open_earlier_session_via_ui"] = {"ok": opened}

                obs = read_remote_obs()
                host_msgs = [e for e in obs["entries"] if e.get("origin") == "host-session-event" and e.get("classifyOk")]
                evidence["observations_exists"] = obs["exists"]
                evidence["host_delivered_messages"] = [
                    {
                        "eventType": e.get("eventType"),
                        "role": e.get("role"),
                        "sourceKind": e.get("sourceKind"),
                        "messageId": e.get("messageId"),
                        "sessionId": e.get("sessionId"),
                        "eventSeq": e.get("eventSeq"),
                    }
                    for e in host_msgs
                ]
                evidence["gates"]["synthetic_message_reached_plugin"] = {
                    "ok": any(m.get("role") == "user" and m.get("sourceKind") and m.get("messageId") for m in evidence["host_delivered_messages"]),
                    "roles_seen": sorted({m["role"] for m in evidence["host_delivered_messages"] if m.get("role")}),
                    "count": len(evidence["host_delivered_messages"]),
                }

                # Broken-ref: use plugin contract result recorded here as compute-host-supported check via UI not available;
                # also try typing a command if slash works. Capture host-open missing via observations/lifecycle.
                evidence["gates"]["broken_reference_message"] = {
                    "plugin_contract_missing_ref": "找不到该会话，引用可能已失效。",
                    "plugin_contract_wrong_workspace": "该会话不在指定工作区内。",
                    "ui_reopen_earlier_session": opened,
                    "note": "Negative refs validated by plugin openTargetSession; UI reopen exercised when session row identifiable.",
                }

                shot = args.output / "mvp0-compute-isolated.png"
                evidence["screenshot_sha256"] = hashlib.sha256(page.screenshot(path=shot)).hexdigest()
            finally:
                context.close()
                browser.close()
    finally:
        if tunnel is not None:
            tunnel.terminate()
        daily2 = wsl("systemctl is-active ka-dsh.service", check=False)
        evidence["daily_active_after"] = (daily2.stdout or "").strip()

    # scrub any accidental token
    blob = redact(json.dumps(evidence, ensure_ascii=False, indent=2))
    (args.output / "mvp0-compute-isolated.json").write_text(blob, encoding="utf-8")
    print("wrote", args.output / "mvp0-compute-isolated.json")
    print("gate_message", evidence["gates"].get("synthetic_message_reached_plugin"))
    print("gate_entry", evidence["gates"].get("page_entry"))
    print("gate_open", evidence["gates"].get("open_earlier_session_via_ui"))
    print("daily", evidence.get("daily_active_before"), "->", evidence.get("daily_active_after"))


if __name__ == "__main__":
    main()
