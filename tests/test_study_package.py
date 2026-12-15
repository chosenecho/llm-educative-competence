"""Run only the extracted study in the child interpreter."""
from pathlib import Path
import subprocess
import sys
from zipfile import ZipFile

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.package_study import FILES, build, verify


def test_reproducible_coordinator_package(tmp_path):
    first = build(ROOT, tmp_path / "first")
    with pytest.raises(FileExistsError):
        build(ROOT, first.parent)
    unpacked = tmp_path / "empty"
    unpacked.mkdir()
    with ZipFile(first) as archive:
        assert sorted(archive.namelist()) == sorted((*FILES, "SHA256SUMS", "README.md"))
        for name in archive.namelist():
            assert not set(name.split("/")) & {"agent_config", "node_modules", "__pycache__", ".git"}
            assert Path(name).suffix in {"", ".py", ".js", ".json", ".html", ".md", ".svg", ".css", ".mjs"}
            if name.startswith("data/"):
                assert name in {"data/learning_v1/tasks_v1.json", "data/learning_v1/m2_dev_sample_pack.json"}
        archive.extractall(unpacked)
    verify(unpacked)
    (unpacked / "admin.key").write_text("dummy", encoding="utf8")
    assert build(unpacked, tmp_path / "second").read_bytes() == first.read_bytes()
    (unpacked / "app/field/common.js").write_bytes(b"modified")
    with pytest.raises(ValueError, match="checksum"):
        verify(unpacked)


def test_extracted_study(tmp_path):
    folder = tmp_path / "extracted"
    with ZipFile(build(ROOT, tmp_path)) as archive:
        archive.extractall(folder)
    # Do not pick up modules from the caller's checkout or PYTHONPATH.
    for command in (
        ["-S", "scripts/package_study.py", "--verify"],
        ["-S", "scripts/study_ratings.py", "--help"],
        ["-m", "pytest", "-q", "--tb=short", "tests/test_field_ops.py::test_http_packets_and_erasure",
         "tests/test_field_ratings.py::test_cli_dispute_is_atomic_and_separate",
         "tests/test_field_console.py::test_console_access_and_data_lifecycle"],
    ):
        subprocess.run([sys.executable, "-I", *command], cwd=folder, check=True, timeout=120)
