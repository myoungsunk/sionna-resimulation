D=/mnt/project-files/palo_0deg_drive_draft_20261224; cp doc.html $D/_d.html; python3 -c "
import weasyprint;weasyprint.HTML('$D/_d.html').write_pdf('$D/PALO_0deg_주행궤적_실행초안.pdf')" 2>&1 | tail -3; rm $D/_d.html; python3 - <<'P'
import pypdfium2 as p
from PIL import Image
d=p.PdfDocument('/mnt/project-files/palo_0deg_drive_draft_20261224/PALO_0deg_주행궤적_실행초안.pdf'); print(len(d))
im=[g.render(scale=1.3).to_pil() for g in d]; w,h=im[0].size
o=Image.new('RGB',(w*3,h*((len(im)+2)//3)),'white'); [o.paste(q,(w*(j%3),h*(j//3))) for j,q in enumerate(im)]; o.save('sheet.png')
P
