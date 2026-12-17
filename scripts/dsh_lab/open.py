"""Open the isolated DeepSeek Harness Web over a loopback-only SSH tunnel."""
import argparse
import http.client
import json
import os
import re
import socket
import subprocess
import time
import webbrowser
from contextlib import contextmanager

BASE = 'http://127.0.0.1:18958'
SSH = ['ssh', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=8']
MODEL = 'auto/deepseek-v4.1-flash'


def check_gateway():
    gateway = http.client.HTTPConnection('127.0.0.1', 3425, timeout=5)
    try:
        gateway.request('GET', '/v1/models', headers={'Authorization': 'Bearer local-test'})
        response = gateway.getresponse()
        if response.status != 200 or not any(m.get('id') == MODEL for m in json.load(response)['data']):
            raise SystemExit(f'Magpie 3425 未提供 {MODEL}，请检查网关。')
    except (OSError, http.client.HTTPException, ValueError, KeyError) as exc:
        raise SystemExit('本机 Magpie 3425 网关不可用。') from exc
    finally:
        gateway.close()


def remote(host, command):
    return subprocess.check_output([*SSH, host, command], timeout=35).strip()


def existing_tunnel(host):
    """Only send a fresh login link to our own known loopback forward."""
    if os.name != 'nt':
        return False
    script = """
    $listener = Get-NetTCPConnection -LocalAddress 127.0.0.1 -LocalPort 18958 -State Listen -ErrorAction SilentlyContinue
    if ($listener) {
        $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($listener.OwningProcess)"
        if ($proc.Name -eq 'ssh.exe') { $proc.CommandLine }
    }
    exit 0
    """
    line = subprocess.check_output(['powershell', '-NoProfile', '-Command', script],
                                   timeout=15).decode(errors='replace').strip()
    return line.endswith('-N -L 127.0.0.1:18958:127.0.0.1:18958 -R 127.0.0.1:13425:127.0.0.1:3425 ' + host)


def login_url(host):
    lines = remote(host, 'wsl.exe -u root -- head -c 65536 /var/log/ka-dsh-web.log')
    token = re.search(rb'http://127\.0\.0\.1:18958/\?token=([\w-]+)', lines)
    return BASE + '/?token=' + token[1].decode('ascii') if token else None


@contextmanager
def connect(host='pc-gpu'):
    check_gateway()
    if remote(host, 'powershell -nop -Command "if(Get-Process PathOfExile* -ea 0){echo playing}else{echo idle}"') != b'idle':
        raise SystemExit('算力机正在游戏或状态未知，暂不启动。')
    with socket.socket() as probe:
        probe.bind(('127.0.0.1', 18958))
    remote(host, 'wsl.exe -u root -- systemctl start ka-dsh.service')
    cmd = [*SSH, '-o', 'ExitOnForwardFailure=yes', '-o', 'ServerAliveInterval=30',
           '-N', '-L', '127.0.0.1:18958:127.0.0.1:18958',
           '-R', '127.0.0.1:13425:127.0.0.1:3425', host]
    with subprocess.Popen(cmd) as tunnel:
        try:
            for _ in range(30):
                time.sleep(1)
                if tunnel.poll() is not None:
                    raise SystemExit('SSH 隧道连接失败。')
                # Never print, persist or include the Web token in the SSH command.
                url = login_url(host)
                if url:
                    yield url, tunnel
                    return
            raise SystemExit('DeepSeek Harness 未就绪。')
        finally:
            tunnel.terminate()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--away', action='store_true')
    args = parser.parse_args()
    try:
        host = 'pc-gpu-away' if args.away else 'pc-gpu'
        if existing_tunnel(host):
            url = login_url(host)
            if not url or not webbrowser.open(url):
                raise SystemExit('已有隧道，网页尚未就绪。')
            raise SystemExit(0)
        with connect(host) as (url, tunnel):
            if not webbrowser.open(url):
                raise SystemExit('默认浏览器未启动。')
            print('已打开算力机上的 DeepSeek Harness。保留窗口，按 Ctrl+C 断开隧道。')
            while tunnel.poll() is None:
                time.sleep(1)
            raise SystemExit('SSH 隧道已断开。重新打开此入口可以重连。')
    except KeyboardInterrupt:
        pass
