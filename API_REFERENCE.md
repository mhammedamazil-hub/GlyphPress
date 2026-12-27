# API reference

Generated from the code by `scripts/build_api_reference.py`.

Lengths are numbers (points) or strings such as `"20mm"`, `"1in"` or `"50%"`. Colours are hex values or CSS names; blocks and actions also accept theme roles such as `accent`.
Page numbers start at 0. A page selection is a number, a list, `"all"`, `"first"`, `"last"`, `"odd"`, `"even"` or a range such as `"0-4"`.

## Module functions

- `glyphpress.templates()` – Available templates: ``{name: description}``.
- `glyphpress.themes()` – Available colour themes.
- `glyphpress.fonts()` – Available font families.
- `glyphpress.icons()` – Available icon names.
- `glyphpress.help(topic="edit")` – Compact reference: ``help("edit")`` for edit actions, ``help("document")`` for blocks.
- `glyphpress.schema(topic="edit")` – JSON Schema of edit instructions (``"edit"``) or document blocks (``"document"``).
- `glyphpress.register_font(family, regular, bold=None, italic=None, bold_italic=None, fallback=False)` – Add a TrueType or OpenType family.
- `glyphpress.register_template(template)` – Make a custom Template subclass available by its ``name``.

## Document

`Document(title="", template="modern", theme=None, *, author="", subject="", keywords="", page_size=None, landscape=None, margins=None, fonts=None, colors=None, font_size=None, spacing=1.0, header=True, footer=True, watermark=None, background=None, language="en", shaping=False)`

- `set_header(left="", center="", right="")` – Custom header. Tokens: {page} {total} {title} {section} {date} {author}.
- `set_footer(left="", center="", right="")` – Custom footer. Tokens: {page} {total} {title} {section} {date} {author}.
- `set_watermark(text)`
- `add(type, **options)` – Add any block by name, for example ``doc.add("heading", text="Hi")``.
- `Document.check_block(block, where="block")`
- `add_cover(title=None, subtitle=None, author=None, date=None, image=None, label=None)` – Full-page cover. ``title`` and ``author`` default to the document's.
- `add_toc(title="Contents", depth=2)`
- `add_section(title, subtitle=None, number=None)`
- `add_heading(text, level=1, **options)`
- `add_subtitle(text)`
- `add_paragraph(text, **options)` – Body text. Supports ``**bold**``, ``*italic*``, `` `code` `` and links.
- `add_rich_text(runs, **options)` – Paragraph from runs: ``[{"text": "Hi", "bold": True, "color": "#c00"}]``.
- `add_caption(text, align=None)`
- `add_footnote(text)` – Footnote for the paragraph added just before.
- `add_quote(text, author=None)`
- `add_list(items, ordered=False)`
- `add_numbered_list(items)`
- `add_code(text, title=None, line_numbers=False, language=None)`
- `add_callout(text, title=None, kind="info", icon=None)`
- `add_stat(label, value, change=None, **options)` – KPI card. Several calls in a row share one row of cards.
- `add_stats(items, columns=None)` – KPI cards from ``[{"label": "Revenue", "value": "12.5L", "change": "+8%"}]``.
- `add_table(headers=None, rows=None, **options)`
- `add_bar_chart(data=None, title=None, **options)` – ``data`` is ``{"Q1": 10, "Q2": 14}`` or use ``labels=`` with ``values=`` or ``series=``.
- `add_line_chart(data=None, title=None, **options)`
- `add_pie_chart(data=None, title=None, **options)`
- `add_donut_chart(data=None, title=None, **options)`
- `add_comparison_chart(labels, left, right, **options)`
- `add_progress(label, value, **options)`
- `add_timeline(items, **options)` – Events from ``[{"date": "2024", "title": "Launch", "text": "..."}]``.
- `add_image(file, width=None, height=None, caption=None, **options)`
- `add_svg(markup, width=None, height=None, **options)`
- `add_icon(name, text=None, **options)`
- `add_shape(kind, width=None, height=None, **options)`
- `add_divider(style="line", **options)`
- `add_card(title=None, text=None, **options)`
- `add_columns(columns, widths=None, gap=18)`
- `add_sidebar(blocks)`
- `add_spacer(height=12)`
- `add_page_break()`
- `add_appendix(title)`
- `add_references(items, title="References")`
- `add_pdf_pages(file, pages="all", password=None)` – Insert pages of an existing PDF (0-based indexes, or 'all').
- `add_invoice(number, items, **options)`
- `add_signatures(items)`
- `add_profile(name, role=None, contact=None, summary=None, photo=None)`
- `add_experience(role, company=None, period=None, points=None, **options)`
- `add_education(role, company=None, period=None, points=None, **options)`
- `add_skills(items, title=None)`
- `Document.from_json(spec)` – Build a document from a dict, a JSON string or a path to a .json file.
- `to_json()` – The document as a JSON-ready specification (see :meth:`from_json`).
- `to_bytes()` – Render the document and return the PDF bytes.
- `save(path)` – Render the document to ``path`` and return the path.
- `to_pdf()` – Render and open the result for editing without touching the disk.

## PDF

- `PDF.open(source, password=None)` – Open a path, bytes, or a binary file object.
- `PDF.new(page_size="A4", pages=1, landscape=False)` – Create a PDF with blank pages.
- `PDF.merge(sources)` – Join several PDFs (paths, bytes or PDF objects) into a new one.
- `undo(steps=1)` – Take back the last edit (or the last ``steps`` edits).
- `redo()` – Apply the last undone edit again.
- `page_count`
- `page(index=0)` – Handle for one page (0-based; -1 is the last page).
- `pages`
- `select_pages(pages="all")` – Resolve a page selection to a list of 0-based indexes.
- `model(index)` – Cached structural model of one page.
- `inspect(pages="all", include_text=True, include_images=True, include_fonts=True, include_positions=True, include_vectors=True, render_pages=False, detail="standard", preview_dir="previews")` – Describe the document structure. No page is rendered unless asked.
- `to_json(detail="compact", pages="all")` – AI-readable structure: "compact", "standard" or "full".
- `elements(page="all", type=None)` – Element objects with ``id``, ``type``, ``bbox``, ``text`` and ``data``.
- `element(id)` – Look up one element by id.
- `text(pages="all")` – Plain text in reading order; pages are separated by a form feed.
- `search(text, pages="all", case=False)` – Find text. Returns page_index, bbox, element id and context.
- `find_empty_spaces(page=0, min_width=60, min_height=40, margin=24, limit=5)` – Free rectangles for new content, largest first.
- `find_issues(pages="all")` – Overlaps, clipping and content outside the page.
- `extract_images(output_dir=None, pages="all")` – Extract embedded images; writes files when ``output_dir`` is given.
- `add_text(text, page=None, *, position=None, x=None, y=None, width=None, size=12, font="Inter", color="#111111", bold=False, italic=False, align=None, rotation=0, opacity=1, margin=36, background=None, border=None, padding=None, radius=3, line_height=1.32, below=None, above=None, left_of=None, right_of=None, inside=None, spacing=12, layer="over")` – Write text. Long text wraps inside ``width`` (or the page margins).
- `add_paragraph(text, page=None, *, size=11, width=None, **options)` – Text that wraps between the page margins.
- `add_heading(text, page=None, *, size=22, bold=True, **options)`
- `add_text_box(text, page=None, *, background="#f4f6fa", border="#c9d1de", size=11, width=220, **options)` – Text in a filled, outlined box.
- `add_label(text, page=None, *, background="#1d3fbb", color="#ffffff", size=9, **options)` – Small rounded tag.
- `add_image(file, page=None, *, position=None, x=None, y=None, width=None, height=None, fit="contain", crop=None, rotation=0, opacity=1, margin=36, below=None, above=None, left_of=None, right_of=None, inside=None, align=None, spacing=12, radius=0, layer="over")` – Place a PNG, JPEG, WebP or SVG image. The aspect ratio is kept.
- `add_logo(file, page="all", *, position="top_right", width=90, margin=28, **options)` – Put the same logo on every selected page.
- `add_signature(file, page="last", *, position="bottom_right", width=130, margin=60, **options)` – Place a picture of a signature. This is not a cryptographic signature.
- `place(item, page=None, **options)` – Place an image file or text, usually relative to an element.
- `replace_image(element, file, fit="contain")` – Swap an image but keep its place on the page.
- `update_image(element, *, x=None, y=None, width=None, height=None, rotation=None, crop=None, position=None, margin=36)` – Move, resize, rotate or crop an image that is already on the page.
- `remove(element)` – Delete any element: text, image, vector, link, annotation or field.
- `remove_image(element)` – Delete any element: text, image, vector, link, annotation or field.
- `add_shape(kind, page=None, *, x=None, y=None, width=None, height=None, x2=None, y2=None, position=None, fill=None, stroke=None, stroke_width=1, radius=0, opacity=1, dashed=False, margin=36, below=None, above=None, left_of=None, right_of=None, inside=None, align=None, spacing=12, layer="over")` – Draw a line, rectangle, circle, ellipse, triangle or arrow.
- `add_line(x, y, x2, y2, page=0, *, color="#111111", width=1, dashed=False)`
- `add_rectangle(x, y, width, height, page=0, **options)`
- `add_circle(x, y, diameter, page=0, **options)` – Circle whose bounding box starts at x, y.
- `add_divider(y, page=0, *, color="#c9d1de", width=0.8, margin=36)` – Horizontal rule between the page margins.
- `add_border(page="all", *, color="#111111", width=1, margin=18, radius=0)` – Frame around the page.
- `add_panel(x, y, width, height, page=0, *, color="#eef2fb", radius=6, opacity=1)` – Background panel painted behind the existing content.
- `add_watermark(text=None, image=None, pages="all", *, opacity=0.12, color="#6b7280", rotation=None, size=None, layer="over")` – Large diagonal text (or an image) across the selected pages.
- `add_page_numbers(position="bottom_center", format="{page}", pages="all", *, start=1, size=9, color="#4b5563", font="Inter", margin=24, skip_first=False)` – Page numbers. ``format`` may use {page} and {total}.
- `add_header(text, pages="all", *, align="center", size=9, color="#4b5563", font="Inter", margin=24, skip_first=False)` – The same line at the top of the pages.
- `add_footer(text, pages="all", *, align="center", size=9, color="#4b5563", font="Inter", margin=24, skip_first=False)` – The same line at the bottom of the pages.
- `highlight(text=None, page="all", *, element=None, color="#ffe066", note=None, author=None, case=False)` – Highlight every occurrence of ``text``, or one element.
- `underline(text=None, page="all", *, element=None, color="#1d4ed8", note=None, author=None, case=False)`
- `strike(text=None, page="all", *, element=None, color="#dc2626", note=None, author=None, case=False)`
- `add_link(url=None, page=None, *, target_page=None, text=None, element=None, x=None, y=None, width=None, height=None)` – Make text, an element or a rectangle clickable.
- `add_note(text, page=None, *, x=None, y=None, position=None, author=None, color="#ffd43b", below=None, above=None, left_of=None, right_of=None, spacing=6, margin=36)` – Sticky note (a comment annotation).
- `replace_text(find, replace, page="all", *, case=False, strategy="auto")` – Replace text and report how each match was handled.
- `redact(text=None, page="all", *, element=None, x=None, y=None, width=None, height=None, color="#000000", label=None, case=False)` – Permanently delete content and cover the place with a box.
- `insert_page(at=None, size=None)` – Insert a blank page before position ``at`` (default: at the end).
- `delete_page(page)` – Delete one page or a selection of pages.
- `delete_pages(page)` – Delete one page or a selection of pages.
- `duplicate_page(page=0, to=None)` – Copy a page; the copy goes right after it or to position ``to``.
- `move_page(page, to)` – Move a page to position ``to``.
- `reorder_pages(order)` – New order as a list of current page numbers, for example [2, 0, 1].
- `rotate_page(page=0, angle=90)` – Rotate clockwise by 90, 180 or 270 degrees.
- `crop_page(page=0, *, left=0, top=0, right=0, bottom=0)` – Hide a strip on each side. The hidden content stays in the file.
- `resize_page(page=0, size="A4", *, scale_content=True)` – Change the page size; the content is scaled to fit and centred.
- `insert_pdf(file, at=None, pages="all", password=None)` – Insert pages of another PDF before position ``at`` (default: at the end).
- `append(file, pages="all", password=None)` – Add pages of another PDF at the end.
- `overlay_pdf(file, page="all", source_page=0, password=None, layer="under")` – Use a page of another PDF as letterhead or background.
- `extract_pages(pages)` – New PDF with the selected pages; this document is not changed.
- `split(every=1, ranges=None, output_dir=None)` – Split into parts of ``every`` pages, or by ``ranges`` such as ["0-2", "3-5"].
- `metadata` – Title, author, subject, keywords, creator, producer and dates.
- `set_metadata(title=None, author=None, subject=None, keywords=None, creator=None, **custom)` – Change document properties. An empty string clears a value.
- `bookmarks()` – Flat list of bookmarks with title, level and page_index.
- `set_bookmarks(items)` – Replace all bookmarks with ``[{"title": "Intro", "page": 0, "level": 0}]``.
- `add_bookmark(title, page=0, level=0)`
- `form_fields()` – Name, type, value and options of every form field.
- `fill_form(values, flatten=False)` – Fill form fields by name; ``flatten`` turns them into page content.
- `flatten_form()`
- `protect(password, owner_password=None, *, allow_printing=True, allow_copying=True, allow_changes=True, algorithm="AES-256")` – Encrypt the saved file. ``password`` is needed to open it.
- `unprotect()` – Save without a password.
- `edit(instructions, dry_run=False)` – Apply a list of ``{"action": ...}`` objects as one transaction.
- `to_bytes(encrypt=True)` – The edited PDF as bytes.
- `save(path=None, overwrite=False)` – Write the edited PDF. The original file is never replaced silently.
- `render_page(page=0, dpi=100, path=None)` – Render one page to a PIL image (needs the optional 'render' extra).
- `render_pages(pages, output_dir="previews", dpi=100, max_pages=20)` – Render selected pages to PNG files. Refuses large jobs by default.
- `scanned_pages()` – Indexes of pages that are images without a text layer.
- `ocr_page(page=0, *, engine="auto", language="eng", dpi=200, force=False)` – Read a scanned page with a local OCR engine. The PDF is not changed.
- `add_ocr_layer(pages=None, *, engine="auto", language="eng", dpi=200, results=None)` – Make scanned pages searchable with invisible text.

## Page

`pdf.page(index)` returns a `Page`. It follows its page when pages move.

These `PDF` methods also exist on `Page`, without the page argument: `add_border`, `add_circle`, `add_divider`, `add_footer`, `add_header`, `add_heading`, `add_image`, `add_label`, `add_line`, `add_link`, `add_logo`, `add_note`, `add_page_numbers`, `add_panel`, `add_paragraph`, `add_rectangle`, `add_shape`, `add_signature`, `add_text`, `add_text_box`, `add_watermark`, `elements`, `extract_images`, `find_empty_spaces`, `find_issues`, `highlight`, `place`, `redact`, `replace_text`, `search`, `strike`, `underline`.

- `index` – Current 0-based position; follows the page when pages move.
- `width`
- `height`
- `rotation`
- `kind` – text, scanned, scanned_with_text_layer, image_only, graphics_only or empty.
- `is_empty`
- `text()`
- `to_json(detail="compact")`
- `render(dpi=100, path=None)`
- `region(bbox)` – Which ninth of the page a box is in, such as 'top_right'.
- `rotate(*args, _target="rotate_page", **kwargs)` – Rotate clockwise by 90, 180 or 270 degrees.
- `crop(*args, _target="crop_page", **kwargs)` – Hide a strip on each side. The hidden content stays in the file.
- `resize(*args, _target="resize_page", **kwargs)` – Change the page size; the content is scaled to fit and centred.
- `delete(*args, _target="delete_page", **kwargs)` – Delete one page or a selection of pages.
- `duplicate(*args, _target="duplicate_page", **kwargs)` – Copy a page; the copy goes right after it or to position ``to``.

## Document blocks

Used as `doc.add("type", ...)`, `doc.add_type(...)` or `{"type": ...}` in JSON.

| type | required | options | |
|---|---|---|---|
| `cover` |  | `title` (text), `subtitle` (text), `author` (text), `date` (text), `label` (text), `image` (file) | Full-page cover. |
| `toc` |  | `title` (text, default Contents), `depth` (whole number, default 2) | Table of contents with page numbers and links. |
| `section` | `title` (text) | `subtitle` (text), `number` (text) | Full-page section divider. |
| `page_break` |  |  | Start a new page. |
| `spacer` |  | `height` (length, default 12) | Empty vertical space. |
| `appendix` | `title` (text) |  | Lettered appendix heading on a new page. |
| `references` | `items` (list) | `title` (text, default References) | Numbered bibliography. |
| `pdf_pages` | `file` (file) | `pages` (any, default all), `password` (text) | Import pages from an existing PDF. |
| `heading` | `text` (text) | `level` (whole number, default 1), `numbered` (true/false), `toc` (true/false, default true) | Heading; level 1 is the largest. |
| `subtitle` | `text` (text) |  | Large muted introduction line. |
| `paragraph` | `text` (text) | `align` (left \| center \| right \| justify), `size` (number), `color` (colour), `bold` (true/false), `italic` (true/false), `lead` (true/false), `drop_cap` (true/false), `footnote` (text), `indent` (length) | Body text with light Markdown. |
| `caption` | `text` (text) | `align` (left \| center \| right) | Small muted text. |
| `footnote` | `text` (text) |  | Note at the bottom of the page, attached to the previous paragraph. |
| `quote` | `text` (text) | `author` (text) | Pull quote. |
| `list` | `items` (list) | `ordered` (true/false, default false) | Bulleted or numbered list. Nest lists for sub-items. |
| `code` | `text` (text) | `title` (text), `language` (text), `line_numbers` (true/false, default false) | Code block. |
| `callout` | `text` (text) | `title` (text), `kind` (info \| success \| warning \| danger \| note \| tip, default info), `icon` (text) | Highlighted message box. |
| `stat` | `label` (text), `value` (text) | `change` (text), `trend` (up \| down \| flat), `note` (text), `icon` (text) | KPI card. Consecutive stats share a row. |
| `stats` | `items` (list) | `columns` (whole number) | A row of KPI cards. |
| `table` | `rows` (list) | `headers` (list), `title` (text), `caption` (text), `align` (list), `widths` (list), `highlight` (list), `total_row` (true/false, default false), `zebra` (true/false), `borders` (none \| horizontal \| grid), `font_size` (number), `header_color` (colour) | Table with automatic column widths and page breaks. |
| `bar_chart` |  | `data` (any), `labels` (list), `values` (list), `series` (object), `title` (text), `caption` (text), `height` (length), `prefix` (text), `suffix` (text), `colors` (list), `show_values` (true/false, default true), `horizontal` (true/false, default false), `stacked` (true/false, default false) | Vertical or horizontal bars; use series for groups. |
| `line_chart` |  | `data` (any), `labels` (list), `values` (list), `series` (object), `title` (text), `caption` (text), `height` (length), `prefix` (text), `suffix` (text), `colors` (list), `show_values` (true/false, default true), `area` (true/false, default false), `smooth` (true/false, default false), `markers` (true/false, default true) | Lines; use series for several. |
| `pie_chart` |  | `data` (any), `labels` (list), `values` (list), `series` (object), `title` (text), `caption` (text), `height` (length), `prefix` (text), `suffix` (text), `colors` (list), `show_values` (true/false, default true) | Pie chart. |
| `donut_chart` |  | `data` (any), `labels` (list), `values` (list), `series` (object), `title` (text), `caption` (text), `height` (length), `prefix` (text), `suffix` (text), `colors` (list), `show_values` (true/false, default true), `center` (text) | Donut chart with optional centre text. |
| `comparison_chart` | `labels` (list), `left` (list), `right` (list) | `left_name` (text, default Before), `right_name` (text, default After), `title` (text), `caption` (text), `height` (length), `prefix` (text), `suffix` (text), `colors` (list), `show_values` (true/false, default true) | Two series side by side around shared labels. |
| `progress` | `label` (text), `value` (number) | `max` (number, default 100), `note` (text), `color` (colour) | Progress bar. Consecutive bars are grouped. |
| `timeline` | `items` (list) | `orientation` (vertical \| horizontal, default vertical), `title` (text) | Events with date, title and text. |
| `image` | `file` (file) | `width` (length), `height` (length), `caption` (text), `align` (left \| center \| right, default center), `fit` (contain \| cover \| stretch, default contain), `radius` (number), `border` (true/false) | PNG, JPEG, WebP or SVG image. |
| `svg` | `markup` (text) | `width` (length), `height` (length), `caption` (text), `align` (left \| center \| right, default center) | Inline SVG markup. |
| `icon` | `name` (text) | `text` (text), `size` (number, default 22), `color` (colour), `align` (left \| center \| right, default left) | Built-in icon with optional text. |
| `shape` | `kind` (rectangle \| circle \| ellipse \| line \| triangle) | `width` (length), `height` (length), `fill` (colour), `stroke` (colour), `stroke_width` (number), `radius` (number), `align` (left \| center \| right, default left), `text` (text) | Simple vector shape. |
| `divider` |  | `style` (line \| dashed \| dotted \| double \| ornament, default line), `color` (colour), `thickness` (number) | Horizontal rule. |
| `card` |  | `title` (text), `text` (text), `icon` (text), `blocks` (list), `color` (colour) | Rounded card with text or nested blocks. |
| `columns` | `columns` (list) | `widths` (list), `gap` (number, default 18) | Side-by-side columns; each is text, a block or a list of blocks. |
| `sidebar` | `blocks` (list) |  | Blocks for the side column (resume) or a side card (other templates). |
| `invoice` | `number` (text), `items` (list) | `seller` (any), `client` (any), `date` (text), `due` (text), `currency` (text, default $), `tax_rate` (number, default 0), `tax_label` (text, default Tax), `discount` (number, default 0), `shipping` (number, default 0), `notes` (text), `payment` (any), `logo` (file), `status` (text) | Complete invoice with calculated totals. |
| `signatures` | `items` (list) |  | Signature lines. |
| `profile` | `name` (text) | `role` (text), `contact` (list), `summary` (text), `photo` (file) | Resume header with contact details. |
| `experience` | `role` (text) | `company` (text), `period` (text), `location` (text), `text` (text), `points` (list) | Resume entry: job or education. |
| `skills` | `items` (any) | `title` (text) | Skill tags, or bars when given {name: 0-100}. |

Other accepted names: `alert` = `callout`, `bullet_list` = `list`, `bullets` = `list`, `chart` = `bar_chart`, `code_block` = `code`, `contents` = `toc`, `education` = `experience`, `hr` = `divider`, `kpi` = `stat`, `kpis` = `stats`, `new_page` = `page_break`, `note` = `callout`, `pagebreak` = `page_break`, `pull_quote` = `quote`, `rich_text` = `paragraph`, `section_divider` = `section`, `table_of_contents` = `toc`, `text` = `paragraph`.

## Edit actions

Used in `pdf.edit([{"action": ...}])`. Each action has a method of the same name on `PDF`.

| action | required | options | |
|---|---|---|---|
| `add_text` | `text` (text) | `page` (any), `position` (text), `x` (length), `y` (length), `below` (text), `above` (text), `left_of` (text), `right_of` (text), `inside` (text), `align` (left \| center \| right \| top \| middle \| bottom \| justify), `spacing` (length, default 12), `margin` (any, default 36), `width` (length), `size` (number), `color` (colour), `font` (text), `bold` (true/false), `italic` (true/false), `rotation` (number), `opacity` (number), `background` (colour), `border` (colour), `padding` (length), `radius` (number), `line_height` (number), `layer` (over \| under, default over) | Write text at a position, at x/y, or relative to an element. |
| `add_paragraph` | `text` (text) | `page` (any), `position` (text), `x` (length), `y` (length), `below` (text), `above` (text), `left_of` (text), `right_of` (text), `inside` (text), `align` (left \| center \| right \| top \| middle \| bottom \| justify), `spacing` (length, default 12), `margin` (any, default 36), `width` (length), `size` (number), `color` (colour), `font` (text), `bold` (true/false), `italic` (true/false), `line_height` (number), `opacity` (number) | Text that wraps between the page margins. |
| `add_heading` | `text` (text) | `page` (any), `position` (text), `x` (length), `y` (length), `below` (text), `above` (text), `left_of` (text), `right_of` (text), `inside` (text), `align` (left \| center \| right \| top \| middle \| bottom \| justify), `spacing` (length, default 12), `margin` (any, default 36), `width` (length), `size` (number), `color` (colour), `font` (text), `bold` (true/false), `italic` (true/false) | Large bold text. |
| `add_text_box` | `text` (text) | `page` (any), `position` (text), `x` (length), `y` (length), `below` (text), `above` (text), `left_of` (text), `right_of` (text), `inside` (text), `align` (left \| center \| right \| top \| middle \| bottom \| justify), `spacing` (length, default 12), `margin` (any, default 36), `width` (length), `size` (number), `color` (colour), `font` (text), `bold` (true/false), `italic` (true/false), `background` (colour), `border` (colour), `padding` (length), `radius` (number) | Text in a filled, outlined box. |
| `add_label` | `text` (text) | `page` (any), `position` (text), `x` (length), `y` (length), `below` (text), `above` (text), `left_of` (text), `right_of` (text), `inside` (text), `align` (left \| center \| right \| top \| middle \| bottom \| justify), `spacing` (length, default 12), `margin` (any, default 36), `size` (number), `color` (colour), `font` (text), `bold` (true/false), `italic` (true/false), `background` (colour) | Small rounded tag. |
| `add_image` | `file` (file) | `page` (any), `position` (text), `x` (length), `y` (length), `below` (text), `above` (text), `left_of` (text), `right_of` (text), `inside` (text), `align` (left \| center \| right \| top \| middle \| bottom \| justify), `spacing` (length, default 12), `margin` (any, default 36), `width` (length), `height` (length), `fit` (contain \| cover \| stretch, default contain), `crop` (list), `rotation` (number), `opacity` (number), `radius` (number), `layer` (over \| under, default over) | Place a PNG, JPEG, WebP or SVG file. |
| `add_logo` | `file` (file) | `page` (any, default all), `position` (text, default top_right), `width` (length, default 90), `margin` (any, default 28), `opacity` (number) | The same logo on many pages. |
| `add_signature` | `file` (file) | `page` (any), `position` (text), `x` (length), `y` (length), `below` (text), `above` (text), `left_of` (text), `right_of` (text), `inside` (text), `align` (left \| center \| right \| top \| middle \| bottom \| justify), `spacing` (length, default 12), `margin` (any, default 36), `width` (length, default 130) | Picture of a signature. |
| `place` | `item` (any) | `page` (any), `position` (text), `x` (length), `y` (length), `below` (text), `above` (text), `left_of` (text), `right_of` (text), `inside` (text), `align` (left \| center \| right \| top \| middle \| bottom \| justify), `spacing` (length, default 12), `margin` (any, default 36), `width` (length), `height` (length) | Image file or text next to an element. |
| `add_shape` | `kind` (line \| rectangle \| circle \| ellipse \| triangle \| arrow) | `page` (any), `position` (text), `x` (length), `y` (length), `below` (text), `above` (text), `left_of` (text), `right_of` (text), `inside` (text), `align` (left \| center \| right \| top \| middle \| bottom \| justify), `spacing` (length, default 12), `margin` (any, default 36), `width` (length), `height` (length), `x2` (length), `y2` (length), `fill` (colour), `stroke` (colour), `stroke_width` (number), `radius` (number), `opacity` (number), `dashed` (true/false), `layer` (over \| under, default over) | Line, rectangle, circle, ellipse, triangle or arrow. |
| `add_divider` | `y` (length) | `page` (any, default 0), `color` (colour), `width` (number), `margin` (length) | Horizontal rule across the page. |
| `add_border` |  | `page` (any, default all), `color` (colour), `width` (number), `margin` (length), `radius` (number) | Frame around pages. |
| `add_panel` | `x` (length), `y` (length), `width` (length), `height` (length) | `page` (any, default 0), `color` (colour), `radius` (number), `opacity` (number) | Coloured panel behind the text. |
| `add_watermark` |  | `text` (text), `image` (file), `pages` (any, default all), `opacity` (number, default 0.12), `color` (colour), `rotation` (number), `size` (number), `layer` (over \| under, default over) | Diagonal text or an image across pages. |
| `add_page_numbers` |  | `position` (text, default bottom_center), `format` (text, default {page}), `pages` (any, default all), `start` (whole number, default 1), `size` (number), `color` (colour), `font` (text), `margin` (any), `skip_first` (true/false, default false) | Page numbers; format may use {page} and {total}. |
| `add_header` | `text` (text) | `pages` (any, default all), `align` (left \| center \| right, default center), `size` (number), `color` (colour), `font` (text), `margin` (any), `skip_first` (true/false) | One line at the top of pages. |
| `add_footer` | `text` (text) | `pages` (any, default all), `align` (left \| center \| right, default center), `size` (number), `color` (colour), `font` (text), `margin` (any), `skip_first` (true/false) | One line at the bottom of pages. |
| `overlay_pdf` | `file` (file) | `page` (any, default all), `source_page` (whole number, default 0), `password` (text), `layer` (over \| under, default under) | A page of another PDF as letterhead. |
| `replace_text` | `find` (text), `replace` (text) | `page` (any, default all), `case` (true/false, default false), `strategy` (auto \| in_place \| redraw, default auto) | Replace text where the space allows it. |
| `redact` |  | `text` (text), `element` (text), `page` (any, default all), `x` (length), `y` (length), `width` (length), `height` (length), `color` (colour), `label` (text), `case` (true/false) | Delete content for good and cover the place. |
| `remove` | `element` (text) |  | Delete one element by id. |
| `replace_image` | `element` (text), `file` (file) | `fit` (contain \| cover \| stretch, default contain) | Swap an image, keep its place. |
| `update_image` | `element` (text) | `x` (length), `y` (length), `width` (length), `height` (length), `position` (text), `margin` (any), `rotation` (number), `crop` (list) | Move, resize, rotate or crop an existing image. |
| `highlight` |  | `text` (text), `element` (text), `page` (any, default all), `color` (colour), `note` (text), `author` (text), `case` (true/false) | Highlight text or an element. |
| `underline` |  | `text` (text), `element` (text), `page` (any, default all), `color` (colour), `note` (text), `author` (text), `case` (true/false) | Underline text or an element. |
| `strike` |  | `text` (text), `element` (text), `page` (any, default all), `color` (colour), `note` (text), `author` (text), `case` (true/false) | Strike through text or an element. |
| `add_link` |  | `url` (text), `target_page` (whole number), `text` (text), `element` (text), `page` (any), `x` (length), `y` (length), `width` (length), `height` (length) | Link to a url or a page. |
| `add_note` | `text` (text) | `page` (any), `x` (length), `y` (length), `position` (text), `below` (text), `above` (text), `left_of` (text), `right_of` (text), `author` (text), `color` (colour) | Sticky note comment. |
| `add_bookmark` | `title` (text) | `page` (any, default 0), `level` (whole number, default 0) | Bookmark to a page. |
| `insert_page` |  | `at` (whole number), `size` (any) | Insert a blank page. |
| `delete_page` | `page` (any) |  | Delete pages. |
| `duplicate_page` | `page` (any) | `to` (whole number) | Copy a page. |
| `move_page` | `page` (any), `to` (whole number) |  | Move a page to a new position. |
| `reorder_pages` | `order` (list) |  | New page order, for example [2, 0, 1]. |
| `rotate_page` |  | `page` (any, default 0), `angle` (whole number, default 90) | Rotate clockwise by a multiple of 90. |
| `crop_page` |  | `page` (any, default 0), `left` (length), `top` (length), `right` (length), `bottom` (length) | Hide strips at the page edges. |
| `resize_page` |  | `page` (any, default 0), `size` (any, default A4), `scale_content` (true/false, default true) | Change the paper size and scale the content. |
| `insert_pdf` | `file` (file) | `at` (whole number), `pages` (any, default all), `password` (text) | Insert pages of another PDF. |
| `set_metadata` |  | `title` (text), `author` (text), `subject` (text), `keywords` (any), `creator` (text) | Change title, author, subject or keywords. |
| `fill_form` | `values` (object) | `flatten` (true/false, default false) | Fill form fields by name. |
| `flatten_form` |  |  | Turn form fields into page content. |
| `add_ocr_layer` |  | `pages` (any), `engine` (text, default auto), `language` (text, default eng), `dpi` (whole number, default 200) | Make scanned pages searchable. |
| `protect` | `password` (text) | `owner_password` (text), `allow_printing` (true/false, default true), `allow_copying` (true/false, default true), `allow_changes` (true/false, default true), `algorithm` (aes-256 \| aes-128 \| rc4-128, default aes-256) | Encrypt the saved file. |

Other accepted names: `add_svg` = `add_image`, `append_pdf` = `insert_pdf`, `bookmark` = `add_bookmark`, `comment` = `add_note`, `crop` = `crop_page`, `crop_image` = `update_image`, `delete` = `remove`, `delete_pages` = `delete_page`, `encrypt` = `protect`, `footer` = `add_footer`, `header` = `add_header`, `image` = `add_image`, `insert_image` = `add_image`, `insert_text` = `add_text`, `link` = `add_link`, `logo` = `add_logo`, `merge` = `insert_pdf`, `metadata` = `set_metadata`, `move_image` = `update_image`, `note` = `add_note`, `page_numbers` = `add_page_numbers`, `remove_element` = `remove`, `remove_image` = `remove`, `remove_page` = `delete_page`, `remove_text` = `remove`, `reorder` = `reorder_pages`, `replace` = `replace_text`, `resize` = `resize_page`, `resize_image` = `update_image`, `rotate` = `rotate_page`, `rotate_image` = `update_image`, `strike_through` = `strike`, `strikethrough` = `strike`, `text` = `add_text`, `watermark` = `add_watermark`, `write_text` = `add_text`.

## Errors

All errors derive from `GlyphPressError`: `SpecError` (wrong arguments, also a `ValueError`), `ElementNotFoundError` (also a `LookupError`), `EditError`, `PasswordError`, `UnsupportedError`, `MissingDependencyError` (also an `ImportError`).
