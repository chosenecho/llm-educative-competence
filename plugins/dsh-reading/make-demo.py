from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
c=canvas.Canvas('plugins/dsh-reading/reading-demo.pdf',pagesize=A4)
texts=[['A Walk Beside the River','Original reading sample for Together Reading.','At the edge of the town, a narrow path followed the river.','Every morning, Mira watched the water pass beneath an old bridge.','She used to think history belonged only to books and monuments.','Her grandfather stopped beside a stone and said,','Before the bridge,'],['The Ferry and the Bridge','every journey began with a conversation on the river bank.','Mira looked again. The empty bank was no longer empty in her mind.','A bridge makes travel faster, but changes where people meet.','To understand a place, ask what has been built','and what ordinary habits have quietly disappeared.'],['Questions for a Reader','One reader may notice memory; another may notice infrastructure.','Neither interpretation needs to erase the other.','What evidence does the story provide for each reading?','Which details would you investigate before writing a history?']]
for i,lines in enumerate(texts):
 c.bookmarkPage('p'+str(i));c.addOutlineEntry(lines[0],'p'+str(i),0)
 y=780
 for j,line in enumerate(lines):
  c.setFont('Helvetica-Bold' if j==0 else 'Helvetica',19 if j==0 else 12);c.drawString(45,y,line);y-=42 if j==0 else 29
 c.setFont('Helvetica',10);c.drawString(45,35,'Reading demo / Page '+str(i+1));c.showPage()
c.save()
