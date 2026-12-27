# Editing guide

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
pdf.page(0).add_text("Approved", position="top_right")
pdf.save("edited.pdf")
```

`pdf.page(0).add_text(...)` and `pdf.add_text(..., page=0)` do the same thing. Every change can be undone with `pdf.undo()`.

## How editing works

- **New content** is drawn as a separate layer and attached to the page. The original content stays byte for byte as it was.
- **Changes to existing content** rewrite only the drawing operators that belong to the element you name. Letterheads and other parts shared between pages are copied first, so other pages do not change.
- `pdf.save()` writes to a new file. Replacing the source needs `overwrite=True`.

## Place things

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
page = pdf.page(0)
page.add_text("By name", position="bottom_left", margin=40)
page.add_text("By numbers", x=80, y=500, size=14, color="#0b4f6c", bold=True)
page.add_text("With units", x="20mm", y="50%")
page.add_text("Below the first text", below="text_001", spacing=10)
page.add_text("Beside it", right_of="text_001", align="middle")
pdf.save("edited.pdf")
```

- Positions: `top_left`, `top_center`, `top_right`, `center_left`, `center`, `center_right`, `bottom_left`, `bottom_center`, `bottom_right`. `margin` sets the distance from the edge (default 36).
- Units: numbers are points; `"20mm"`, `"2cm"`, `"1in"` and `"50%"` (of the page) also work.
- Relative: `below`, `above`, `left_of`, `right_of` or `inside` with an element id, plus `align` and `spacing`. The element also decides the page.
- Rotated and cropped pages need no special care. Positions always refer to what the reader sees.

## Text

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
page = pdf.page(0)
page.add_heading("Update", x=60, y=560)
page.add_paragraph("Long text wraps between the margins. **Bold** and *italic* work.", y=600)
page.add_text_box("A note in a box", x=60, y=660, width=200)
page.add_label("New", x=300, y=660)
pdf.add_header("Meridian Ltd", align="left")
pdf.add_footer("Internal", align="right", skip_first=True)
pdf.add_page_numbers("bottom_center", "Page {page} of {total}")
pdf.save("edited.pdf")
```

### Replace text

A PDF stores positioned characters, not paragraphs, so replacement has limits. `replace_text` returns one report per match:

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
for item in pdf.replace_text("Business", "Company"):
    print(item["replaced"], item.get("strategy"), item.get("reason"))
pdf.save("edited.pdf")
```

1. `in_place`: the text operator is rewritten with the document's own font. The rest of the line moves along when it belongs to the same operator.
2. `redraw`: used when the embedded font lacks a needed character. The old characters are deleted and the new text is drawn with the closest bundled font. Text that follows does not move.
3. Not replaced: the new text is too long for the space, or the match runs over several lines. Nothing changes and `reason` says why.

Paragraphs are never re-wrapped. To rewrite a paragraph, remove it and add a new one:

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
old = pdf.element("text_002")
left, top, right, bottom = old.bbox
pdf.remove("text_002")
pdf.add_paragraph("The new paragraph.", page=0, x=left, y=top, width=right - left)
pdf.save("edited.pdf")
```

### Redact

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
print(pdf.redact("annual"))
pdf.redact(page=0, x=60, y=300, width=200, height=40, label="REMOVED")
pdf.save("redacted.pdf")
```

Redaction deletes the characters from the file, blanks the covered pixels of images, erases shapes that lie fully inside the area and removes links, comments and form fields that touch it. The result lists what was removed. `still_present_in` warns when the same words remain in the metadata or bookmarks. Shapes that are only partly covered are hidden by the box but stay in the file. Check important redactions by searching the saved file.

### Mark up

`highlight`, `underline` and `strike` take a text or `element=` and create real annotations. `add_note` adds a comment and `add_link` a link:

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
pdf.highlight("annual", note="Check this")
pdf.add_note("Please review", position="top_right", author="Ana")
pdf.add_link("https://example.com", text="Business Performance")
pdf.save("edited.pdf")
```

## Images

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
page = pdf.page(0)
page.add_image("logo.png", position="top_right", width=120)
page.add_image("photo.jpg", x=80, y=500, width=250, height=180, fit="contain")
page.add_image("photo.jpg", x=350, y=500, width=100, crop=[0.1, 0, 0.1, 0], rotation=5, opacity=0.8)
image = pdf.elements(0, type="image")[0]
pdf.replace_image(image.id, "photo.jpg")
pdf.save("edited.pdf")
```

- Formats: PNG (with transparency), JPEG (embedded without recompression), WebP, GIF, BMP, TIFF, and SVG as vectors.
- `fit`: `contain` keeps everything visible, `cover` fills the box and cuts the rest, `stretch` ignores the proportions.
- `crop=[left, top, right, bottom]` gives the share to cut from each side.
- `update_image(id, x=, y=, width=, height=, rotation=, crop=)` changes an image already on the page.
- `remove(id)` deletes an image. Its data leaves the file unless another page uses it.
- `extract_images("folder")` writes the original image files.
- `add_logo` repeats a logo on all pages. `add_signature` places a *picture* of a signature, not a cryptographic one.
- After `add_image`, `pdf.log[-1]["covers"]` lists elements the image overlaps.

## Shapes and backgrounds

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
page = pdf.page(0)
page.add_shape("rectangle", x=60, y=600, width=120, height=50, fill="#eef2fb", stroke="#1d3fbb", radius=6)
page.add_shape("circle", position="center", width=60, stroke="red")
page.add_shape("arrow", x=60, y=700, x2=180, y2=680)
page.add_divider(y=720)
page.add_panel(x=50, y=60, width=400, height=60)
pdf.add_border(margin=20)
pdf.add_watermark("DRAFT", opacity=0.1)
pdf.save("edited.pdf")
```

`add_panel` and `layer="under"` paint behind the content. If the page has its own full-page background, the new shape is blended over it instead so the text stays readable.

## Pages

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
pdf.insert_page(at=1)
pdf.duplicate_page(0)
pdf.move_page(2, to=0)
pdf.rotate_page(0, 90)
pdf.crop_page(1, left="10mm", right="10mm")
pdf.resize_page("all", "Letter")
pdf.insert_pdf("other.pdf", at=1, pages=[0])
pdf.delete_page(-1)
pdf.reorder_pages(list(reversed(range(len(pdf)))))
pdf.save("edited.pdf")

parts = pdf.split(every=2)
first = pdf.extract_pages([0])
joined = PDF.merge(["report.pdf", "other.pdf", first])
```

Cropping only hides content; use `redact` to delete it. Bookmarks and links follow their pages, and bookmarks to deleted pages are dropped. `overlay_pdf("letterhead.pdf")` puts a page of another PDF behind the content.

## Properties, bookmarks, forms and passwords

```python
from glyphpress import PDF

pdf = PDF.open("form.pdf")
print(pdf.form_fields())
pdf.fill_form({"full_name": "Asha Rao", "agree": True}, flatten=False)
pdf.set_metadata(title="Registration", author="Front desk")
pdf.add_bookmark("Start", page=0)
pdf.save("filled.pdf")
```

`flatten=True` turns fields into page content.

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
pdf.protect("open-me", owner_password="boss", allow_copying=False)
pdf.save("locked.pdf")
again = PDF.open("locked.pdf", password="open-me")
```

An encrypted file stays encrypted when you edit and save it. `unprotect()` removes the password. A file whose owner forbids changes can only be edited with the owner password. Most viewers respect copy and print restrictions, but they are not a technical barrier.

## JSON instructions

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
log = pdf.edit([
    {"action": "add_image", "page": 0, "file": "logo.png", "position": "top_right"},
    {"action": "add_watermark", "text": "CONFIDENTIAL"},
    {"action": "add_page_numbers", "position": "bottom_center"}
])
pdf.save("edited.pdf")
```

- Every step is validated before the first one runs. Errors name the step, the parameter and the closest valid name.
- If a step fails, the document goes back to its state before `edit()`.
- `edit(steps, dry_run=True)` validates and returns the cleaned steps without changing anything.
- `glyphpress.schema("edit")` returns a JSON Schema for structured output. `glyphpress.help("edit")` is a shorter reference.

## Undo

`undo()`, `undo(3)` and `redo()` work on calls; one `edit([...])` counts as one call. Undo replays the remaining edits from the original file, so it costs nothing until you use it. Changes made directly through `pdf.writer` (the underlying pypdf object) are not tracked.

## Limits

- No paragraph re-wrapping, and no editing of text that was converted to outlines.
- Text inside Type 3 fonts can be removed and redacted, and it is redrawn with a bundled font when replaced.
- Editing a digitally signed file invalidates its signature.
- Text added with `add_text` is not shaped, so scripts that combine letters (Devanagari, Arabic) should be created with `Document(shaping=True)` and inserted as a page.
- XFA forms are not supported. Classic AcroForms are.
