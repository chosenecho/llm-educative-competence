import fitz
from pathlib import Path
src=fitz.open('plugins/dsh-reading/reading-demo.pdf');dst=fitz.open()
for page in src:
 pix=page.get_pixmap(matrix=fitz.Matrix(1.5,1.5));new=dst.new_page(width=page.rect.width,height=page.rect.height);new.insert_image(new.rect,stream=pix.tobytes('png'))
dst.save('plugins/dsh-reading/reading-image-demo.pdf')
assert all(not p.get_text().strip() for p in dst)
print('image-only PDF generated, 3 pages, zero extracted text')
