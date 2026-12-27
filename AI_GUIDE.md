# GlyphPress guide for AI models

Read this page and you can create and edit PDFs. You do not need any other file.

## Rules to remember

1. `Document` makes a new PDF. `PDF` opens and changes an existing PDF.
2. Page numbers in calls start at **0**. The first page is `page=0`, the last is `page=-1`.
3. Coordinates are points from the **top-left** corner. `y` grows downwards. An A4 page is 595 x 842.
4. A box is `[left, top, right, bottom]`.
5. Prefer `position="top_right"` or `below="text_001"` over calculating x and y.
6. Look before you edit: `print(pdf.to_json())`. It is fast and makes no images.
7. Save to a new file name. The original is never overwritten by accident.
8. If a call fails, read the error. It names the mistake and lists the valid values.

## Create a PDF

```python
from glyphpress import Document

doc = Document(title="Sales Report", template="executive", theme="midnight")
doc.add_cover(subtitle="First quarter 2026")
doc.add_heading("Summary")
doc.add_paragraph("Sales grew by **18%**. The *north* region led.")
doc.add_stat("Revenue", "₹12.5L", "+18%")
doc.add_stat("Orders", "1,204", "+7%")
doc.add_table(["Month", "Revenue"], [["January", "₹80,000"], ["February", "₹95,000"]])
doc.add_bar_chart({"Jan": 80, "Feb": 95}, title="Revenue by month")
doc.save("report.pdf")
```

The layout, colours, page breaks, headers and page numbers are automatic.

Pick one template:

| template | use it for |
|---|---|
| `executive` | reports for managers |
| `modern` | product and marketing |
| `minimal` | short, quiet documents |
| `academic` | papers with numbered sections |
| `magazine` | articles in two columns |
| `financial` | many numbers and tables |
| `portfolio` | projects with large images |
| `proposal` | offers to clients |
| `invoice` | invoices |
| `resume` | CVs |

Pick one theme or leave it out: `midnight`, `ocean`, `forest`, `ember`, `slate`, `violet`, `cobalt`, `mono`, `sand`, `rose`, `noir` (dark), `nightfall` (dark).

### Most used blocks

| call | what it adds |
|---|---|
| `doc.add_heading("Text", level=2)` | heading, level 1 to 4 |
| `doc.add_paragraph("Text")` | text; `**bold**`, `*italic*`, `[link](https://...)` work |
| `doc.add_list(["One", "Two"])` | bullets; `ordered=True` for numbers |
| `doc.add_table(headers, rows)` | table |
| `doc.add_stat(label, value, change)` | number card; several in a row share one line |
| `doc.add_bar_chart({"A": 1, "B": 2})` | also `add_line_chart`, `add_pie_chart`, `add_donut_chart` |
| `doc.add_image("photo.jpg", caption="...")` | PNG, JPEG, WebP or SVG |
| `doc.add_callout("Text", title="Note", kind="warning")` | coloured box |
| `doc.add_quote("Text", author="Name")` | large quote |
| `doc.add_toc()` | table of contents |
| `doc.add_page_break()` | new page |

### The same thing as JSON

```python
from glyphpress import Document

spec = {
    "title": "Sales Report",
    "template": "executive",
    "blocks": [
        {"type": "heading", "text": "Summary"},
        {"type": "paragraph", "text": "Sales grew by **18%**."},
        {"type": "stat", "label": "Revenue", "value": "₹12.5L", "change": "+18%"},
        {"type": "table", "headers": ["Month", "Revenue"], "rows": [["January", "₹80,000"]]}
    ]
}
Document.from_json(spec).save("report.pdf")
```

## Look at a PDF

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
print(pdf.to_json())
```

You get something like this:

```json
{"page_count": 1, "pages": [{"page": 1, "page_index": 0, "width": 595, "height": 842, "elements": [
  {"id": "text_001", "type": "text", "text": "Annual Report", "bbox": [60, 80, 400, 120], "font_size": 28, "role": "title"},
  {"id": "image_001", "type": "image", "bbox": [60, 160, 500, 420], "width": 1200, "height": 800}
]}]}
```

- Use `page_index` in calls, not `page`.
- Use `id` to point at things. Ids on the first page look like `text_001`. On page 2 they look like `p2_text_001`.
- `"kind": "scanned"` means the page is a photo of text. Call `pdf.ocr_page(0)` to read it.
- `role` is a guess from the font size. `text`, `bbox` and `font_size` are facts.

## Edit a PDF

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
pdf.page(0).add_text("CONFIDENTIAL", position="top_right", color="red")
pdf.page(0).add_image("logo.png", position="top_left", width=100)
pdf.place("logo.png", below="text_001", width=60)
pdf.add_watermark("DRAFT")
pdf.add_page_numbers()
pdf.save("edited.pdf")
```

Positions: `top_left` `top_center` `top_right` `center_left` `center` `center_right` `bottom_left` `bottom_center` `bottom_right`.

Next to an element: `below=` `above=` `left_of=` `right_of=` `inside=` with an id.

### The same thing as JSON

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
pdf.edit([
    {"action": "add_image", "page": 0, "file": "logo.png", "position": "top_right", "width": 90},
    {"action": "add_text", "page": 0, "text": "Approved", "below": "text_001"},
    {"action": "add_watermark", "text": "CONFIDENTIAL"},
    {"action": "add_page_numbers", "position": "bottom_center"}
])
pdf.save("edited.pdf")
```

All steps work or none is kept. `pdf.undo()` takes back the whole list.

### Actions you will need most

| action | required | useful options |
|---|---|---|
| `add_text` | `text` | `page` `position` `below` `size` `color` `bold` |
| `add_image` | `file` | `page` `position` `below` `width` `opacity` |
| `replace_text` | `find` `replace` | `page` |
| `highlight` | `text` | `color` |
| `redact` | `text` | `page` |
| `remove` | `element` | |
| `replace_image` | `element` `file` | |
| `add_watermark` | `text` | `opacity` |
| `add_page_numbers` | | `position` `format` |
| `delete_page` | `page` | |
| `move_page` | `page` `to` | |
| `rotate_page` | `page` `angle` | |
| `insert_pdf` | `file` | `at` `pages` |
| `fill_form` | `values` | `flatten` |

All actions with all options: `glyphpress.help("edit")`. All blocks: `glyphpress.help("document")`.

## Recipes

Put an image where there is room:

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
space = pdf.page(0).find_empty_spaces(min_width=100, min_height=60)[0]
pdf.page(0).add_image("logo.png", x=space["x"], y=space["y"], width=100)
pdf.save("edited.pdf")
```

Replace text and check the result:

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
for item in pdf.replace_text("January", "April"):
    print(item["replaced"], item.get("reason", ""))
pdf.save("edited.pdf")
```

If `replaced` is `False`, the new text was too long. Use shorter text.

Join files and take pages out:

```python
from glyphpress import PDF

PDF.merge(["report.pdf", "other.pdf"]).save("joined.pdf")
PDF.open("joined.pdf").extract_pages([0]).save("first_page.pdf")
```

## When something goes wrong

| message | what to do |
|---|---|
| `Unknown ... Did you mean 'x'?` | use the suggested name |
| `Page 5 does not exist` | pages start at 0; check `len(pdf)` |
| `No element 'text_009'` | call `pdf.to_json()` again and use a current id |
| `The text ... was not found` | check the spelling with `pdf.text()` |
| `is the original file` | save under another name |
| `needs the optional package` | run the pip command in the message |
