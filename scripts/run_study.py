"""Run the loopback-only M3 study. Synthetic replay by default."""
import argparse
import os
from pathlib import Path
import re
import secrets
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.research import make_server  # noqa: E402
from app.study import Study, StudyError  # noqa: E402


def _key(path, fresh):
    if path.is_symlink() or path.resolve().parent != path.parent:
        raise ValueError("密钥必须保存在研究目录中。")
    if fresh and not path.exists():
        with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as stream:
            stream.write(secrets.token_urlsafe(32).encode("ascii"))
    if not path.is_file() or path.stat().st_nlink != 1:
        raise ValueError("缺少独立密钥文件，请恢复匹配的备份。")
    key = path.read_bytes()
    if not re.fullmatch(rb"[A-Za-z0-9_-]{43}", key):
        raise ValueError("密钥文件已损坏。")
    return key


def build_server(directory, port=0, *, mode="synthetic", approval=None, live=False, cleanup_only=False):
    directory = Path(directory).expanduser().resolve()
    if directory.is_relative_to(ROOT):
        raise ValueError("研究目录必须在仓库之外。")
    if mode != "synthetic" and not approval and not cleanup_only:
        raise ValueError("现场未签核，禁止启动。")
    fresh = not (directory / "study.sqlite3").exists()
    if cleanup_only and fresh:
        raise ValueError("清理模式须指定已有研究目录。")
    provider = None
    if live:
        from app.field_provider import FieldProvider
        provider = FieldProvider(directory, cleanup_only=cleanup_only, mode=mode, approval=approval)
    study = Study(directory, mode=mode, approval=approval, provider=provider, cleanup_only=cleanup_only)
    if cleanup_only:
        # No researcher login or rater keys are needed to honor participant erasure.
        return make_server(study, secrets.token_urlsafe(32), port, secret=None)
    admin = _key(directory / "admin.key", fresh)
    secret = _key(directory / "blind.key", fresh)
    if admin == secret:
        raise ValueError("研究者密钥与盲评密钥必须独立。")
    return make_server(study, admin.decode("ascii"), port, secret=secret)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8766)
    parser.add_argument("--mode", choices=("synthetic", "walkthrough", "pilot"), default="synthetic")
    parser.add_argument("--data-dir", type=Path)
    parser.add_argument("--approval", type=Path, help="External, mode-specific signed-off study configuration")
    parser.add_argument("--live", action="store_true", help="Send questions to external model. May incur charges.")
    parser.add_argument("--cleanup-only", action="store_true", help="Only allow withdrawal and erasure of existing data")
    args = parser.parse_args()
    if args.mode != "synthetic" and args.data_dir is None:
        parser.error("A separate --data-dir is required for fieldwork.")
    directory = args.data_dir or Path.home() / ".knowledge-agent" / "m3-synthetic"
    if args.live and not args.cleanup_only:
        print("LIVE: Questions will be sent to the model gateway and may incur charges.", flush=True)
    try:
        server = build_server(directory, args.port, mode=args.mode, approval=args.approval,
                              live=args.live, cleanup_only=args.cleanup_only)
    except (OSError, ValueError, ImportError, RuntimeError, OverflowError) as exc:
        parser.error(str(exc) if isinstance(exc, StudyError) else "Check storage, port and provider configuration.")
    with server:
        base = f"http://127.0.0.1:{server.server_port}"
        if args.cleanup_only:
            print(f"M3 withdrawal and erasure only  {base}/", flush=True)
        else:
            print(f"M3 {args.mode} / {server.study.service}   {base}/   {base}/admin", flush=True)
            print(f"Researcher key file: {server.study.directory / 'admin.key'}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
