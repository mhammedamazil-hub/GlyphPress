# Generation guide

A `Document` is a list of blocks plus a few settings. Each `add_*` call appends one block and returns the document, so calls can be chained. `doc.add("heading", text="Hi")` and `{"type": "heading", "text": "Hi"}` in JSON create the same block.

```python
from glyphpress import Document

doc = Document(title="Plan", template="modern")
doc.add_heading("Plan").add_paragraph("Three steps to launch.").add_numbered_list(["Design", "Build", "Ship"])
doc.save("plan.pdf")
```

## Settings

```python
from glyphpress import Document

doc = Document(
    title="Plan",
    template="executive",             # layout and typography
    theme="forest",                   # colours
    author="Meridian Ltd",
    page_size="A4",                   # A3, A4, A5, Letter, Legal, Tabloid, Slide or [width, height]
    landscape=False,
    margins={"left": "25mm"},         # or one value for all sides
    colors={"primary": "#0b4f6c"},    # change single theme colours
    fonts={"body": "Source Serif 4"}, # body, heading, display, label, mono
    font_size=10.5,                   # body size; everything scales with it
    spacing=1.1,                      # 1 is normal
    watermark=None,                   # or a text such as "DRAFT"
    background=None,                  # a colour or an image file for every page
    header=True,                      # True, False, or text
    footer=True,
)
doc.set_header(left="{title}", right="{section}")
doc.set_footer(center="Page {page} of {total}")
doc.add_paragraph("Text")
doc.save("plan.pdf")
```

Header and footer tokens: `{page}`, `{total}`, `{title}`, `{section}`, `{date}`, `{author}`.

## Text

```python
from glyphpress import Document

doc = Document(title="Text", template="minimal")
doc.add_heading("Main heading", level=1)
doc.add_subtitle("A sentence that introduces the page.")
doc.add_paragraph("Body with **bold**, *italic*, `code`, ~~old~~ and [a link](https://example.com).", footnote="Shown at the page bottom.")
doc.add_paragraph("Centred and larger.", align="center", size=13, color="accent")
doc.add_rich_text(["Exact ", {"text": "styling", "bold": True, "color": "#c0392b"}, " when you need it."])
doc.add_list(["First", ["Nested"], "Second"])
doc.add_quote("Simple is hard.", author="A. Rao")
doc.add_callout("Check the dates.", title="Reminder", kind="warning")
doc.add_code("print('hello')", title="hello.py", line_numbers=True)
doc.add_caption("Small print.")
doc.save("text.pdf")
```

Text never breaks a document: unknown tags, stray `<` or `*` are shown as written. Colours may be hex values, CSS names or theme roles: `primary`, `secondary`, `accent`, `text`, `muted`, `surface`, `border`, `success`, `warning`, `danger`, `info`.

Callout kinds: `info`, `success`, `warning`, `danger`, `note`, `tip`.

## Numbers, tables and charts

```python
from glyphpress import Document

doc = Document(title="Numbers", template="financial")
doc.add_stat("Revenue", "₹12.5L", "+18%", note="against 2024")
doc.add_stat("Returns", "2.1%", "-0.4 pts", trend="up")
doc.add_table(
    ["Item", "Units", "Total"],
    [["Tea", 40, "₹8,000"], ["Coffee", 25, "₹7,500"], ["Total", 65, "₹15,500"]],
    title="Sales", caption="March 2026", total_row=True, highlight=[0])
doc.add_bar_chart({"Jan": 80, "Feb": 95}, title="Revenue", prefix="₹", suffix="K")
doc.add_bar_chart(labels=["Q1", "Q2"], series={"2024": [5, 7], "2025": [6, 9]}, title="By year")
doc.add_line_chart({"Jan": 80, "Feb": 95, "Mar": 91}, area=True, smooth=True)
doc.add_donut_chart({"Online": 60, "Shops": 40}, center="100%")
doc.add_comparison_chart(["Speed", "Cost"], [40, 70], [65, 55], left_name="Old", right_name="New")
doc.add_progress("Migration", 72)
doc.add_timeline([{"date": "May", "title": "Pilot", "text": "Two sites"}, {"date": "July", "title": "Launch"}])
doc.save("numbers.pdf")
```

- **Tables** size their columns from the content, wrap long text, align numeric columns to the right, repeat the header on each page and shrink the type before anything is cut off. Set `widths=[3, 1, 1]` or `align=["left", "right", "right"]` to decide yourself. `borders` is `none`, `horizontal` or `grid`. A cell can be an object: `{"text": "Late", "color": "danger", "bold": true, "colspan": 2}`.
- **Charts** accept `{"label": number}`, or `labels=` with `values=` or `series=`. Options: `prefix`, `suffix`, `height`, `colors`, `show_values`, and for bars `horizontal` and `stacked`.
- **Stats**: the arrow follows the sign of `change`. Set `trend="up"` when a drop is good news.

## Images and shapes

```python
from glyphpress import Document

doc = Document(title="Visuals", template="portfolio")
doc.add_image("photo.jpg", caption="The site in March")
doc.add_image("logo.svg", width="30%", align="left")
doc.add_icon("check", "Approved by the board")
doc.add_shape("rectangle", height=24, fill="accent", radius=6, text="Section")
doc.add_divider("dashed")
doc.add_card("Next step", "Book the hall.", icon="calendar")
doc.add_columns([["Left text"], [{"type": "image", "file": "photo.jpg"}]], widths=[1, 2])
doc.save("visuals.pdf")
```

`glyphpress.icons()` lists the icons. SVG stays vector: shapes, paths, gradients, clipping and text are supported; filters, masks and patterns are ignored.

## Structure

```python
from glyphpress import Document

doc = Document(title="Handbook", template="proposal")
doc.add_cover(subtitle="For new staff", image="photo.jpg", label="2026 edition")
doc.add_toc()
doc.add_section("Part one", "How we work")
doc.add_heading("Working hours").add_paragraph("From nine to five.")
doc.add_pdf_pages("report.pdf", pages=[0])
doc.add_appendix("Contacts").add_paragraph("Front desk: 100")
doc.add_references(["Labour law, 2024", {"author": "Rao", "year": 2023, "title": "Shifts"}])
doc.save("handbook.pdf")
```

Headings become bookmarks and contents entries on their own. `add_pdf_pages` keeps the size and content of the imported pages.

## Invoices and resumes

```python
from glyphpress import Document

doc = Document(title="Invoice 7", template="invoice")
doc.add_invoice("7", items=[{"description": "Design", "quantity": 2, "price": 500}], seller=["Studio Nine", "Pune"], client="Harbour Hotels", tax_rate=18, tax_label="GST", currency="₹", due="30 June 2026")
doc.save("invoice.pdf")

cv = Document(title="CV", template="resume")
cv.add_profile("Nila Varghese", role="Operations Lead", contact=["nila@example.com", "Kochi"], summary="Runs calm warehouses.")
cv.add_sidebar([{"type": "heading", "text": "Skills"}, {"type": "skills", "items": ["Planning", "SQL"]}])
cv.add_heading("Experience").add_experience("Operations Lead", "Meridian", "2022 – now", points=["Opened a second line."])
cv.save("cv.pdf")
```

Invoice totals, discount and tax are calculated and rounded per line.

## JSON

```python
import glyphpress
from glyphpress import Document

doc = Document.from_json({"title": "Note", "template": "minimal", "blocks": ["Plain strings are paragraphs.", {"type": "heading", "text": "Hi", "level": 2}]})
spec = doc.to_json()                     # back to a dict
schema = glyphpress.schema("document")   # JSON Schema for structured output
doc.save("note.pdf")
```

`from_json` accepts a dict, a JSON string or the path of a `.json` file.

## Fonts and languages

Bundled families cover Latin, Greek and Cyrillic, with symbols from a fallback font. Characters missing from one font are taken from the next. Chinese, Japanese and Korean use the standard PDF CJK fonts, which are **not embedded**, so their look depends on the viewer. Register a font to embed your own:

```python
import glyphpress
from glyphpress import Document

glyphpress.register_font("House Sans", "HouseSans-Regular.ttf", bold="HouseSans-Bold.ttf", fallback=True)
Document(fonts={"body": "House Sans"}).add_paragraph("Text").save("house.pdf")
```

`fallback=True` also uses the font for characters other fonts lack. Devanagari and other scripts that combine letters additionally need `Document(shaping=True)` and the `shaping` extra. Shaped text looks right on the page, but the PDF stores combined glyphs, so it cannot be searched or extracted reliably. Arabic letters are joined, but right alignment and lines that mix directions are not handled; check the result. Characters without any glyph are drawn as □ and listed in `doc.warnings` after saving. Colour emoji are not supported.
