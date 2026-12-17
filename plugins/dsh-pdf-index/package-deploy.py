from pathlib import Path
import argparse, tarfile, subprocess

p = Path("plugins/dsh-pdf-index")
parser = argparse.ArgumentParser()
parser.add_argument('--demo-source', type=Path, help='Optionally generate a scanned demo from this PDF')
args = parser.parse_args()
demo = p / 'reading-scan-demo.pdf'
if args.demo_source:
    import pymupdf
    with pymupdf.open(args.demo_source) as source, pymupdf.open() as scan:
        for page in source:
            q = scan.new_page(width=page.rect.width, height=page.rect.height)
            q.insert_image(q.rect, stream=page.get_pixmap(matrix=pymupdf.Matrix(1.5, 1.5)).tobytes('png'))
        scan.save(demo)
with tarfile.open(p / "deploy.tar", "w") as t:
    for name in [
        "package.json",
        "cordis.patch.yml",
        "index.mjs",
        "service.py",
        "requirements-ocr.txt",
        "skill/SKILL.md",
    ]:
        t.add(p / name, arcname=name)
for src, dst in [
    (p / "deploy.tar", "pdf-index-deploy.tar"),
    (p / "install-remote.py", "pdf-index-install.py"),
]:
    subprocess.run(["scp", str(src), "pc-gpu:D:/Compute/" + dst], check=True)
if demo.exists():
    subprocess.run(['scp', str(demo), 'pc-gpu:D:/Compute/reading-scan-demo.pdf'], check=True)
