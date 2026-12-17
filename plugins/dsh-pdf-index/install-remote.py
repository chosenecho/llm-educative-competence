import json, secrets, subprocess, tarfile, shutil
from pathlib import Path

root = Path("/opt/ka-dsh-lab")
profile = root / "home/lab/.dsh/profiles/web"
target = profile / "node_modules/dsh-pdf-index"
code = Path("/opt/ka-pdf-index")
code.mkdir(exist_ok=True)
target.mkdir(exist_ok=True)
with tarfile.open("/mnt/d/Compute/pdf-index-deploy.tar") as t:
    t.extractall(target, filter="data")
for name in ["service.py", "requirements-ocr.txt"]:
    shutil.copy2(target / name, code / name)
if not (code / "venv/bin/python").exists():
    subprocess.run(["python3", "-m", "venv", str(code / "venv")], check=True)
subprocess.run(
    [
        str(code / "venv/bin/python"),
        "-m",
        "pip",
        "install",
        "--only-binary=:all:",
        "-r",
        str(code / "requirements-ocr.txt"),
    ],
    check=True,
)
mods = target / "node_modules/@deepseek-ai"
mods.mkdir(parents=True, exist_ok=True)
link = mods / "dsh-tools"
if link.exists() or link.is_symlink():
    if link.is_symlink() and link.resolve() != Path(
        "/app/node_modules/@deepseek-ai/dsh-tools"
    ):
        link.unlink()
if not link.is_symlink() and not link.exists():
    link.symlink_to("/app/node_modules/@deepseek-ai/dsh-tools")
config = profile / "pdf-index-service.json"
if config.exists():
    token = json.loads(config.read_text())["token"]
else:
    token = secrets.token_hex(32)
    config.write_text(json.dumps({"token": token}))
    config.chmod(0o600)
subprocess.run(["chown", "-R", "ka-dsh:ka-dsh", str(target), str(config)], check=True)
p = profile / "package.json"
v = json.loads(p.read_text())
v["dependencies"].pop("dsh-library", None)
v["dsh"]["profile"]["bundles"] = [
    b for b in v["dsh"]["profile"]["bundles"] if b != "dsh-library"
]
skill = profile.parent.parent / "skills/pdf-entry-index"
skill.mkdir(parents=True, exist_ok=True)
shutil.copy2(target / "skill/SKILL.md", skill / "SKILL.md")
subprocess.run(["chown", "-R", "ka-dsh:ka-dsh", str(skill)], check=True)
if "dsh-pdf-index" not in v["dsh"]["profile"]["bundles"]:
    v["dsh"]["profile"]["bundles"].append("dsh-pdf-index")
v["dependencies"]["dsh-pdf-index"] = "0.1.0"
p.write_text(json.dumps(v, indent=2))
subprocess.run(["chown", "ka-dsh:ka-dsh", str(p)], check=True)
env = code / "service.env"
env.write_text("PDF_INDEX_TOKEN=" + token + chr(10))
env.chmod(0o600)
unit = """[Unit]
Description=Minimal local PDF indexing
After=network.target
[Service]
Type=simple
EnvironmentFile=/opt/ka-pdf-index/service.env
ExecStart=/opt/ka-pdf-index/venv/bin/python /opt/ka-pdf-index/service.py
Restart=on-failure
Nice=10
MemoryMax=4G
UMask=0077
[Install]
WantedBy=multi-user.target
"""
Path("/etc/systemd/system/ka-pdf-index.service").write_text(unit)
if Path("/etc/systemd/system/ka-library.service").exists():
    subprocess.run(["systemctl", "disable", "--now", "ka-library.service"], check=True)
subprocess.run(["systemctl", "daemon-reload"], check=True)
subprocess.run(["systemctl", "enable", "ka-pdf-index.service"], check=True)
subprocess.run(["systemctl", "restart", "ka-pdf-index.service"], check=True)
for name in ["reading-demo.pdf", "reading-scan-demo.pdf"]:
    source = Path("/mnt/d/Compute") / name
    if source.exists() and not (root / "work" / name).exists():
        shutil.copy2(source, root / "work" / name)
        subprocess.run(
            ["chown", "ka-dsh:ka-dsh", str(root / "work" / name)], check=True
        )
subprocess.run(["systemctl", "restart", "ka-dsh.service"], check=True)
print("pdf index installed, token kept private")
