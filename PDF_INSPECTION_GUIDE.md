# Inspection guide

GlyphPress reads the drawing operators of a page and reports what they put where. It does not render pages, so inspection needs no renderer and stays fast on long documents.

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
report = pdf.inspect()
print(report["page_count"], report["metadata"])
for element in report["pages"][0]["elements"]:
    print(element["id"], element["type"], element.get("text", ""), element["bbox"])
```

## Coordinates

Points (1/72 inch) from the top-left corner of the **visible** page, after its crop box and rotation are applied. `y` grows downwards. `bbox` is `[left, top, right, bottom]`. The same coordinates are used by every editing call.

Text boxes come from font metrics (ascent and descent), so they are slightly taller than the ink.

## Facts, inferences and gaps

| key | meaning |
|---|---|
| `elements` | read from the file: text, boxes, fonts, sizes, colours, images, shapes, links, fields |
| `inferred` | concluded from geometry: page kind, headings, tables, header and footer, paper name |
| `issues` | geometric problems, each with the elements involved |
| `unavailable` | what this file does not contain or cannot reveal |

A PDF does not store paragraphs, headings or tables. Grouping lines into blocks, reading order and roles are always inferences. When the file has structure tags, `tagged` is true and `detail="full"` lists the tag names found on each element.

## Detail levels

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
small = pdf.to_json(detail="compact")
medium = pdf.to_json(detail="standard")
large = pdf.to_json(detail="full", pages=[0])
print(len(small.dumps()), len(medium.dumps()), len(large.dumps()))
small.save("structure.json")
```

- **compact**: ids, text, boxes, sizes and roles. Tables are folded into rows, shapes are only counted, and long text is cut at 400 characters (`text_length` gives the real length).
- **standard**: adds fonts, colours, lines, shapes, links, issues and inferences.
- **full**: adds words with boxes, page boxes, image encodings and structure tags.

Image data is never included. `str(report)` is indented JSON and `report.dumps()` is the shortest form.

## Options

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
pdf.inspect(
    pages="all",            # or 0, [0, 2], "0-4", "first", "last", "odd", "even"
    include_text=True,
    include_images=True,
    include_fonts=True,
    include_positions=True,
    include_vectors=True,
    render_pages=False,     # True writes PNG previews; needs the render extra
)
```

## Element ids

Ids such as `text_001`, `image_001`, `vector_001`, `link_001`, `field_001` and `annotation_001` stay the same while the PDF is open, as long as the element itself does not change. Pages after the first carry a prefix: `p2_text_001`. The prefix is the page's position when the file was opened and does not change when pages move.

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
element = pdf.element("text_001")
print(element.text, element.bbox, element.data["font"], element.data["color"])
print(pdf.search("revenue")[0])
```

## Page kinds

| `pdf.page(i).kind` | meaning |
|---|---|
| `text` | has extractable text |
| `scanned` | one image covers the page and there is no text |
| `scanned_with_text_layer` | the same, plus invisible OCR text |
| `image_only`, `graphics_only` | pictures or shapes without text |
| `empty` | draws nothing |

## Issues

`pdf.find_issues()` reports `text_cut_by_page_edge`, `text_may_be_clipped`, `outside_page`, `image_cut_by_page_edge`, `text_overlaps_text`, `image_covers_text`, `text_on_image`, `image_overlaps_image` and, in `inspect()`, `unusual_page_size`. These come from boxes, so treat them as hints.

## Free space

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
for space in pdf.page(0).find_empty_spaces(min_width=100, min_height=60, limit=3):
    print(space["region"], space["x"], space["y"], space["width"], space["height"])
```

Returns the largest rectangles that contain no text, image, form field or filled shape. Page-sized backgrounds are ignored. It measures geometry only; whether a spot is a *good* place is your decision.

## Previews and OCR (optional)

```python
from glyphpress import PDF

pdf = PDF.open("report.pdf")
image = pdf.render_page(0, dpi=100)                     # a PIL image
pdf.render_pages(pages=[0], output_dir="previews")      # PNG files
print(pdf.scanned_pages())                              # indexes that need OCR
```

`render_pages` refuses more than 20 pages unless you raise `max_pages`.

For scans, `pdf.ocr_page(0)` returns text, boxes and a confidence per line. It runs locally with Tesseract (if the program is installed) or RapidOCR (`glyphpress[ocr]`), and it refuses pages that already have text unless you pass `force=True`. The PDF is only changed by `pdf.add_ocr_layer()`, which adds invisible, searchable text.

OCR limits: results are estimates; handwriting, tables, low resolution and skewed pages are read poorly; `language` only affects Tesseract; RapidOCR's bundled model is strongest in English and Chinese.

## Limits

- Text drawn with a font that has no Unicode map cannot be decoded. `unavailable` reports the share of affected characters.
- Text converted to outlines is reported as shapes.
- Colours in Separation, Lab and ICC spaces are approximations.
- Content of optional layers is reported even when the layer is hidden.
- Clip paths are treated as rectangles.
- Vertical Japanese and Chinese text is reported with `rotation` 270 and `vertical: true`, although the characters stand upright.
