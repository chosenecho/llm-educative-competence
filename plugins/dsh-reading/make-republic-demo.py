import re
import textwrap
from pathlib import Path

import fitz
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

source = Path('plugins/dsh-reading/republic-source.txt').read_text(encoding='utf8', errors='replace')
start = source.find('*** START OF THE PROJECT GUTENBERG EBOOK')
end = source.find('*** END OF THE PROJECT GUTENBERG EBOOK')
source = source[start:end] if start >= 0 and end > start else source
lines = []
for paragraph in re.split(r'\n\s*\n', source):
    paragraph = ' '.join(paragraph.split())
    if paragraph:
        lines.extend(textwrap.wrap(paragraph, width=82) or [''])
chunks = [lines[index:index + 45] for index in range(0, len(lines), 45)]
output = Path('plugins/dsh-reading/republic-longbook-demo.pdf')
pdf = canvas.Canvas(str(output), pagesize=A4)
for page, chunk in enumerate(chunks, 1):
    y = 800
    for line in chunk:
        pdf.setFont('Helvetica', 9)
        pdf.drawString(42, y, line[:110])
        y -= 15
    pdf.setFont('Helvetica', 8)
    pdf.drawString(42, 24, f'Republic / File page {page}')
    pdf.showPage()
pdf.save()
document = fitz.open(output)
print(f'pages={len(document)} bytes={output.stat().st_size}')
for term in ('cave', 'shadows', 'prisoners', 'sun'):
    hits = [index + 1 for index, page in enumerate(document) if term in page.get_text().lower()]
    print(f'{term}={hits[:12]}')
