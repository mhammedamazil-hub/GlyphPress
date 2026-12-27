# GlyphPress

Generate, inspect and edit PDF documents in Python, with an API that small AI models can use without knowing how a PDF works.

```python
from glyphpress import Document, PDF

doc = Document(title="Annual Report", template="executive", theme="midnight")
doc.add_heading("Business Performance")
doc.add_paragraph("Revenue grew by **18%**.")
doc.add_stat("Revenue", "₹12.5L", "+18%")
doc.add_table(["Month", "Revenue"], [["January", "₹80,000"], ["February", "₹95,000"]])
doc.save("report.pdf")

pdf = PDF.open("report.pdf")
print(pdf.to_json())                                          # structure, without rendering
pdf.page(0).add_image("logo.png", position="top_right", width=100)
pdf.add_watermark("DRAFT")
pdf.save("final_report.pdf")
```

## What it does

- **Generates** multi-page documents: headings, rich text, footnotes, tables that break across pages, KPI cards, charts, timelines, images, SVG, contents, invoices and resumes. Ten templates with their own layout and type, twelve colour themes.
- **Inspects** existing PDFs by reading their drawing operators: text blocks, words, boxes, fonts, colours, images, shapes, links, annotations, form fields. No page images are created. Facts, inferences and gaps are kept apart.
- **Edits** existing PDFs: add text and images by position name or next to an element, replace text, redact for real, swap or move images, reorder, merge and split pages, fill forms, encrypt. Every change can be undone.
- **Speaks JSON** in both directions, with validation errors that name the fix.

## Install

```bash
pip install glyphpress                 # core: ReportLab, pypdf, Pillow, fontTools
pip install "glyphpress[render]"       # page previews (needs PDFium, not on Android)
pip install "glyphpress[crypto]"       # AES passwords
pip install "glyphpress[ocr]"          # local OCR (needs RapidOCR or tesseract)
pip install "glyphpress[shaping]"      # Devanagari and other scripts that combine letters
```

Python 3.10+ (3.13 on Termux). Nothing contacts the network at run time.

Pillow is a core dependency, not an optional extra: reportlab — the engine that
draws every page — imports Pillow at module level, and GlyphPress uses it for
image loading and embedding. There is deliberately no "Pillow-less mode".

### Termux (Android, ARM64)

There are no Pillow wheels for `aarch64-linux-android`; pip would build it from
source and fail without JPEG/zlib headers. Install Pillow from Termux first:

```bash
pkg install python-pillow             # Pillow package built for your Android device
pip install --upgrade glyphpress
```

Alternatively, install the build prerequisites and build Pillow yourself:

```bash
pkg install libjpeg-turbo zlib
pip install Pillow
pip install glyphpress
```

On Android, PDF generation, inspection, editing and images work once Pillow is
installed — reportlab, pypdf and fonttools ship pure-Python wheels that install
fine from PyPI. The `render` extra (page previews) and the RapidOCR/onnxruntime
path have no Android wheels. OCR is possible only via tesseract (`pkg install
tesseract`); on a single-image scan page it works with nothing but Pillow and the
tesseract binary — `pip install "glyphpress[ocr]"` is not needed there (and would
fail, since the extra installs pypdfium2). See [QUICKSTART.md](QUICKSTART.md) for
the everyday API.

## Documentation

| file | for |
|---|---|
| [AI_GUIDE.md](AI_GUIDE.md) | language models: everything needed on one page |
| [QUICKSTART.md](QUICKSTART.md) | first steps |
| [GENERATION_GUIDE.md](GENERATION_GUIDE.md) | creating documents |
| [PDF_EDITING_GUIDE.md](PDF_EDITING_GUIDE.md) | changing documents |
| [PDF_INSPECTION_GUIDE.md](PDF_INSPECTION_GUIDE.md) | reading documents |
| [TEMPLATES.md](TEMPLATES.md) | templates, themes, making your own |
| [EXAMPLES.md](EXAMPLES.md) | complete examples |
| [API_REFERENCE.md](API_REFERENCE.md) | every method, block and action |

The Python examples in these files are executed by the test suite.

## Architecture

```
Document ── blocks ── components + template + theme ── ReportLab ── PDF bytes
                                                                      │
PDF.open ── pypdf object model ── content interpreter ── page model ──┤ to_json, search, find_empty_spaces
                    ▲                                                 │
                    └── stamps (new content) and operator edits ◄─────┘ add_*, replace, redact, remove
```

| package | role |
|---|---|
| `document.py`, `validation/` | block and action schemas, JSON input |
| `renderer/`, `components/`, `charts/`, `templates/`, `themes/`, `typography/`, `assets/` | generation |
| `pdf.py` | public editing API, undo journal, saving |
| `inspector/` | font decoding, content stream interpreter, text structure, reports |
| `layout/`, `positioning/` | free space, overlaps, placement |
| `editor/` | stamps, operator rewriting, redaction, annotations, forms |
| `backends/`, `ocr/` | optional PDFium rendering and local OCR |

The inspector and the editor share one page model. Each element remembers the operators that painted it, which is why removing or redacting an element changes the file itself instead of covering it.

## Dependencies and licences

GlyphPress is MIT licensed. All required dependencies are permissive.

| package | licence | used for | required |
|---|---|---|---|
| ReportLab | BSD | drawing new pages and stamps | yes |
| pypdf | BSD-3-Clause | reading and writing PDF objects | yes |
| Pillow | MIT-CMU | images | yes |
| fontTools | MIT | glyph names, embedded fonts, OpenType conversion | yes |
| pypdfium2 | BSD-3-Clause / Apache-2.0 | page previews | `render` |
| cryptography | Apache-2.0 / BSD-3-Clause | AES | `crypto` |
| RapidOCR, ONNX Runtime | Apache-2.0, MIT | OCR | `ocr` |
| uharfbuzz | Apache-2.0 | complex scripts | `shaping` |

Considered and left out:

- **PyMuPDF** is fast and complete but licensed under AGPL-3.0 or a commercial licence. Using it, even as an option, would put those terms on applications built with GlyphPress. It is not used anywhere.
- **svglib** and **CairoSVG** are LGPL and pull in more packages. A small built-in converter covers static SVG.
- **pdfminer.six** (MIT) reads text and positions but does not link them to operators, which editing needs.
- **pikepdf** (MPL-2.0) is a good object editor, but pypdf already covers that role in pure Python.

The bundled fonts are subsets of typefaces under the SIL Open Font License 1.1 (none with a reserved font name) and of DejaVu Sans. Their notices are in `glyphpress/assets/fonts/FONT_LICENSES.txt`. Documents you create with them carry no licence conditions.

## Known limits

- **Android / Termux**: Pillow and pypdfium2 have no Android wheels. Install Pillow via `pkg install python-pillow`. Rendering previews and RapidOCR are unavailable; tesseract OCR is the only Android OCR path.
- PDFs do not store paragraphs. Text replacement works on short passages and never re-wraps a paragraph.
- Chinese, Japanese and Korean text uses standard, non-embedded PDF fonts unless you register a font.
- Devanagari and similar scripts need the `shaping` extra and your own font. Arabic is only partly supported (see the generation guide).
- No tagged (accessible) PDF or PDF/A output, no digital signatures, no XFA forms.
- Text without a Unicode map cannot be decoded; the report says so.
- Speed is that of pure Python. Pages with tens of thousands of vector operators take seconds.

Each guide lists the limits of its area.

## Development

```bash
pip install -e ".[dev]"
python -m pytest
python -m build               # wheel and source distribution in dist/
python -m twine check dist/*
```

Tested on Python 3.10 to 3.14, and with the oldest dependency versions listed in `pyproject.toml`.

Published under the name `glyphpress` on PyPI. Releases are built and uploaded by the
`Release to PyPI` GitHub Actions workflow on every pushed `v*` tag.
