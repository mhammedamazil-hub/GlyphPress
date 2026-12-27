# Examples

Runnable scripts live in [`examples/`](examples). Their results are in `examples/output/`. The logo and photos in `examples/assets/` were made for this project; companies, people and figures are invented.

| script | what it shows | result |
|---|---|---|
| `examples/generation/showcase_report.py` | a full business report: cover photo, contents, cards, charts, tables, timeline, appendix | `showcase_report.pdf` |
| `examples/generation/invoice_and_resume.py` | an invoice with calculated totals, a CV with a side column | `invoice.pdf`, `resume.pdf` |
| `examples/generation/template_gallery.py` | the same content in all ten templates | `gallery/*.pdf` |
| `examples/editing/showcase_edit.py` | inspect a foreign PDF, export JSON, add a logo, text and watermark, reorder pages | `showcase_edited.pdf`, `sample_handbook.json` |
| `examples/inspection/describe_pdf.py` | print a short description of any PDF | (console) |

The same tools from the command line, with the JSON files in `examples/`:

```bash
glyphpress create examples/generation/spec.json -o report.pdf
glyphpress edit report.pdf examples/editing/edits.json -o edited.pdf
```

## Report from data

```python
from glyphpress import Document

sales = {"January": 80000, "February": 95000, "March": 91000}
total = sum(sales.values())

doc = Document(title="Sales", template="modern")
doc.add_heading("Sales, first quarter")
doc.add_stat("Total", f"₹{total:,}")
doc.add_stat("Best month", max(sales, key=sales.get))
doc.add_bar_chart(sales, prefix="₹", title="By month")
doc.add_table(["Month", "Sales"], [[month, f"₹{value:,}"] for month, value in sales.items()] + [["Total", f"₹{total:,}"]], total_row=True)
doc.save("sales.pdf")
```

## Stamp a folder of files

```python
from pathlib import Path
from glyphpress import PDF

for path in Path(".").glob("report*.pdf"):
    pdf = PDF.open(path)
    pdf.edit([
        {"action": "add_logo", "file": "logo.png", "width": 70},
        {"action": "add_footer", "text": "Internal use", "align": "left"},
        {"action": "add_page_numbers", "position": "bottom_right"}
    ])
    pdf.save(Path("stamped") / path.name)
```

## Put a signature above a line of text

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
target = pdf.search("Business Performance")[0]
pdf.place("logo.png", above=target["element"], spacing=4, width=60)
pdf.save("signed.pdf")
```

## Remove personal data

```python
from glyphpress import PDF, ElementNotFoundError

pdf = PDF.open("report.pdf")
for word in ("January", "+91 98470 00000"):
    try:
        result = pdf.redact(word)
        print(word, result["areas"], result.get("still_present_in", "clean"))
    except ElementNotFoundError:
        print(word, "not in this file")
pdf.save("clean.pdf")
```

## Describe a file to a small model

```python
from glyphpress import PDF

prompt = "Where is the title? Answer with its id.\n" + PDF.open("report.pdf").to_json(pages=[0]).dumps()
print(len(prompt), "characters")
```

## Generate, check, repair

```python
from glyphpress import Document, PDF

Document(title="Note").add_heading("Note").add_paragraph("Short text.").save("note.pdf")
pdf = PDF.open("note.pdf")
if not pdf.find_issues():
    space = pdf.page(0).find_empty_spaces()[0]
    pdf.page(0).add_image("photo.jpg", x=space["x"] + 40, y=space["y"] + 40, width=200)
pdf.save("note_with_photo.pdf")
```

## One specification, two outputs

```python
from glyphpress import Document

spec = {"title": "Brief", "blocks": [{"type": "heading", "text": "Brief"}, "One paragraph."]}
for template in ("minimal", "executive"):
    Document.from_json({**spec, "template": template}).save(f"brief_{template}.pdf")
```
