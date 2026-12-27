# Quickstart

## Install

GlyphPress is not on PyPI yet. Install it from the source folder:

```bash
pip install ./library                 # core
pip install "./library[render]"       # adds page previews (PDFium)
pip install "./library[crypto]"       # adds AES passwords
pip install "./library[ocr]"          # adds local OCR
```

Python 3.10 or newer. No GPU, no network access and no external service is needed at run time.

## Generate

```python
from glyphpress import Document

doc = Document(title="Annual Report", template="executive", theme="midnight")
doc.add_heading("Business Performance", level=1)
doc.add_paragraph("An overview of annual performance.")
doc.add_stat("Revenue", "₹12.5L")
doc.add_table(headers=["Month", "Revenue"], rows=[["January", "₹80,000"], ["February", "₹95,000"]])
doc.save("report.pdf")
```

## Inspect

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
print(pdf.to_json(detail="compact"))   # small, for language models
print(pdf.inspect()["fonts"])          # detailed report as a dict
print(pdf.text())                      # plain text
```

## Edit

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
pdf.page(0).add_image("logo.png", position="top_right", width=100)
pdf.replace_text("overview", "summary")
pdf.add_page_numbers("bottom_center", "Page {page} of {total}")
pdf.save("final_report.pdf")
```

## Command line

```bash
glyphpress create spec.json -o report.pdf
glyphpress inspect report.pdf --detail compact
glyphpress edit report.pdf edits.json -o edited.pdf
glyphpress merge a.pdf b.pdf -o joined.pdf
glyphpress render report.pdf --pages 0 --dpi 100
glyphpress templates
```

## Next

- [AI_GUIDE.md](AI_GUIDE.md): everything a small model needs, on one page
- [GENERATION_GUIDE.md](GENERATION_GUIDE.md), [PDF_EDITING_GUIDE.md](PDF_EDITING_GUIDE.md), [PDF_INSPECTION_GUIDE.md](PDF_INSPECTION_GUIDE.md)
- [EXAMPLES.md](EXAMPLES.md), [TEMPLATES.md](TEMPLATES.md), [API_REFERENCE.md](API_REFERENCE.md)
