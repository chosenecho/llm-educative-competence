"""Build the coordinator's M3 delivery from an explicit inventory, or verify an extraction."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
NAME = "Knowledge-Agent-m3-field.zip"
FILES = tuple(sorted("""
LICENSE
app/__init__.py app/study.py app/research.py app/workspace.py app/field_provider.py app/field_ratings.py
app/field/index.html app/field/admin.html app/field/field.css app/field/mark.svg
app/field/common.js app/field/admin.js app/field/field.js app/field/analysis.js
src/__init__.py src/learning/__init__.py src/learning/archive.py src/learning/assessment.py
src/learning/calibration.py src/learning/contract.py src/learning/live_check.py src/learning/pilot.py
src/learning/pilot_report.py src/learning/protocol_v1.py src/learning/rotation.py src/learning/tutor.py
data/learning_v1/tasks_v1.json data/learning_v1/m2_dev_sample_pack.json
docs/field/README.md docs/field/core.md docs/field/ops.md docs/field/ui.md
docs/field/ratings.md docs/field/provider.md docs/field/console.md docs/field/browser.md
docs/acceptance/m3-field.md tests/test_field_acceptance.py
docs/m3/fieldwork.md docs/measurement/protocol-v1.md
pi_bench/package.json pi_bench/package-lock.json pi_bench/product_tutor.mjs
pi_bench/pedagogical_extension.mjs pi_bench/skills/tutor-liberal-arts/SKILL.md
pi_bench/skills/tutor-engineering/SKILL.md pi_bench/skills/tutor-science/SKILL.md
scripts/run_study.py scripts/package_study.py scripts/study_live_smoke.py scripts/study_ratings.py
scripts/study_browser_smoke.py
tests/test_field_core.py tests/test_field_ops.py tests/test_field_provider.py tests/test_field_ui.py
tests/test_field_ratings.py tests/test_field_console.py tests/test_study_package.py
""".split()))
START = "请先阅读 [M3 工作台操作与复验](docs/field/README.md)。仅限协调人，真人研究暂停。\n".encode()


def inventory(root):
    entries = {"README.md": START}
    for name in FILES:
        source = root / name
        if source.resolve(strict=True) != source or not source.is_file() or source.is_symlink():
            raise ValueError(f"Invalid package input: {name}")
        entries[name] = source.read_bytes()
    return entries


def manifest(entries):
    return "".join(f"{sha256(entries[name]).hexdigest()}  {name}\n" for name in sorted(entries)).encode()


def build(root, destination):
    entries = inventory(root)
    entries["SHA256SUMS"] = manifest(entries)
    destination.mkdir(parents=True, exist_ok=True)
    output = destination / NAME
    # Fixed metadata and stored bytes give identical archives across zlib versions.
    with ZipFile(output, "x") as archive:
        for name, body in sorted(entries.items()):
            member = ZipInfo(name)
            member.create_system = 3
            member.external_attr = 0o100644 << 16
            archive.writestr(member, body)
    return output


def verify(root):
    entries = inventory(root)
    entries["README.md"] = (root / "README.md").read_bytes()
    if entries["README.md"] != START or manifest(entries) != (root / "SHA256SUMS").read_bytes():
        raise ValueError("Package checksum mismatch")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument("--out-dir", type=Path, help="Create a new archive here, without overwriting")
    options.add_argument("--verify", action="store_true", help="Check listed files in an extracted package")
    args = parser.parse_args()
    if args.verify:
        verify(ROOT)
        print("SHA256SUMS OK")
    else:
        path = build(ROOT, args.out_dir)
        print(sha256(path.read_bytes()).hexdigest(), path)
