"""Render showcase.pdf pages to PNGs for the launch video."""
from pathlib import Path
import pypdfium2 as pdfium

HERE = Path(__file__).resolve().parent
PDF = HERE / "assets" / "showcase.pdf"
doc = pdfium.PdfDocument(str(PDF))
print("pages:", len(doc))
for i in range(len(doc)):
    page = doc[i]
    bitmap = page.render(scale=2.2).to_pil()
    out = HERE / "assets" / f"page{i+1}.png"
    bitmap.save(out)
    print("saved", out, bitmap.size)
