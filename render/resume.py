# makes the picture of the résumé that resume.html shows. run it again whenever the pdf changes
# run from the top folder: python render/resume.py
import pymupdf
from PIL import Image

page = pymupdf.open("Phone-Hseng-Resume.pdf")[0]
pix = page.get_pixmap(dpi=200)
Image.frombytes("RGB", (pix.width, pix.height), pix.samples).save("resume-page.webp", quality=86)
print(pix.width, pix.height)
