"""Document generation: components, templates, pagination, text handling."""

from __future__ import annotations

import json

import pytest

from glyphpress import PDF, Document, SpecError, Template, fonts, icons, register_font, register_template, templates, themes
from glyphpress.charts import normalise_chart, number_text, ticks
from glyphpress.components.business import invoice_totals
from glyphpress.components.tables import is_numeric
from glyphpress.typography.fonts import FONT_DIR, split_runs, text_width, wrap_text
from glyphpress.typography.markup import parse, plain, to_xml
from glyphpress.validation import BLOCKS

LOREM = "The committee reviewed the proposal and asked for a shorter plan with clear dates and one owner for each task. "


def render(doc: Document) -> PDF:
    data = doc.to_bytes()
    assert data.startswith(b"%PDF")
    return PDF.open(data)


# ------------------------------------------------------------- components

def every_block(files) -> dict:
    """One valid example per block type; the test fails if a type is missing."""
    return {
        "cover": {"title": "Cover title", "subtitle": "Sub", "author": "A", "date": "2026", "label": "L", "image": str(files / "photo.jpg")},
        "toc": {}, "section": {"title": "Part", "subtitle": "Sub"}, "page_break": {}, "spacer": {"height": "5mm"},
        "appendix": {"title": "Data"}, "references": {"items": ["Plain source", {"author": "Lee", "year": 2020, "title": "Work", "url": "https://example.com"}]},
        "pdf_pages": {"file": None}, "heading": {"text": "Heading text", "level": 2}, "subtitle": {"text": "Subtitle text"},
        "paragraph": {"text": "Paragraph **bold** text", "footnote": "A note", "lead": True}, "caption": {"text": "Caption text"},
        "footnote": {"text": "Loose note"}, "quote": {"text": "Quoted", "author": "Someone"}, "list": {"items": ["One", ["Nested"], {"text": "Two", "items": ["Deep"]}], "ordered": True},
        "code": {"text": "x = 1\nif x:\n\treturn x", "title": "a.py", "line_numbers": True}, "callout": {"text": "Watch out", "title": "Note", "kind": "warning"},
        "stat": {"label": "Users", "value": "1,204", "change": "-3%"}, "stats": {"items": [{"label": "A", "value": 1}, {"label": "B", "value": 2, "change": "+1"}]},
        "table": {"headers": ["Name", "Qty"], "rows": [["Tea", 4], [{"text": "Sum", "bold": True}, 4]], "title": "T", "caption": "C", "total_row": True, "highlight": [0], "borders": "grid"},
        "bar_chart": {"data": {"A": 3, "B": -2}, "title": "Bars"}, "line_chart": {"labels": ["a", "b"], "series": {"x": [1, 2], "y": [2, 1]}, "area": True, "smooth": True},
        "pie_chart": {"data": {"A": 1, "B": 3}}, "donut_chart": {"data": [["A", 1], ["B", 3]], "center": "4"}, "comparison_chart": {"labels": ["a", "b"], "left": [1, 2], "right": [2, 3]},
        "progress": {"label": "Work", "value": 40, "note": "On time"}, "timeline": {"items": [{"date": "May", "title": "Start", "text": "Go"}, ["June", "End"]], "orientation": "horizontal"},
        "image": {"file": str(files / "photo.webp"), "width": "50%", "caption": "Photo", "radius": 6, "border": True}, "svg": {"markup": (files / "logo.svg").read_text(), "width": 80},
        "icon": {"name": "check", "text": "Done"}, "shape": {"kind": "circle", "width": 40, "fill": "accent", "text": "Hi"}, "divider": {"style": "ornament"},
        "card": {"title": "Card", "text": "Body", "icon": "star", "blocks": [{"type": "list", "items": ["x"]}]}, "columns": {"columns": ["Left", [{"type": "heading", "text": "Right", "level": 3}]], "widths": [2, 1]},
        "sidebar": {"blocks": ["Aside text"]}, "invoice": {"number": "7", "items": [["Work", 2, 50]], "seller": "Me", "client": ["You"], "tax_rate": 10, "logo": str(files / "logo.png"), "status": "paid"},
        "signatures": {"items": ["A. Rao", {"name": "B. Lee", "role": "Director"}]}, "profile": {"name": "Ana", "role": "Chef", "contact": ["ana@example.com"], "photo": str(files / "photo.jpg")},
        "experience": {"role": "Cook", "company": "Cafe", "period": "2020", "points": ["Soup"]}, "skills": {"items": ["Bread", "Tea"]},
    }


def test_every_block_type_renders(files, sample_path):
    examples = every_block(files)
    assert set(examples) == set(BLOCKS), "add an example for each block type"
    examples["pdf_pages"]["file"] = str(sample_path)
    for kind, options in examples.items():
        pdf = render(Document(title="T").add(kind, **options))
        assert pdf.page_count >= 1, kind


@pytest.mark.parametrize("name", list(templates()))
def test_every_template_renders_every_component(name, files, sample_path):
    examples = every_block(files)
    examples["pdf_pages"]["file"] = str(sample_path)
    doc = Document(title="Template check", template=name, author="Author")
    for kind, options in examples.items():
        doc.add(kind, **options)
    pdf = render(doc)
    text = pdf.text()
    for word in ("Heading text", "Paragraph", "Quoted", "Watch out", "Tea", "Contents", "Annual Report"):
        assert word.lower() in text.lower(), f"{word!r} missing in {name}"
    ours = [i for i in range(len(pdf)) if "Annual Report" not in pdf.text(i)]
    bad = [i for i in pdf.find_issues(ours) if i["issue"] in ("text_cut_by_page_edge", "text_overlaps_text", "outside_page")]
    assert not bad, bad[:3]


def test_templates_are_structurally_different():
    """Templates must differ in type, page geometry and composition, not colour."""
    looks = set()
    for name in templates():
        doc = Document(title="Look", template=name, theme="midnight").add_heading("Heading").add_paragraph(LOREM * 4).add_stat("Users", "120")
        model = doc.to_pdf().model(0)
        head = next(e for e in model.of("text") if "heading" in e.text.lower())
        body = next(e for e in model.of("text") if "he committee" in e.text)
        looks.add((round(model.width), head.data["font"], head.data["font_size"], round(head.bbox[0]), body.data["font"], round(body.bbox[0]), round(body.bbox[2] / 10)))
    assert len(looks) == len(templates()) == 10


@pytest.mark.parametrize("theme", themes())
def test_every_theme_renders(theme):
    pdf = render(Document(theme=theme).add_heading("Hi").add_callout("Text", "Title"))
    assert "Hi" in pdf.text()


def test_custom_theme_fonts_margins_and_spacing():
    doc = Document(colors={"primary": "#ff0000"}, fonts={"body": "EB Garamond", "heading": "Archivo Narrow"}, margins={"left": "30mm"}, font_size=14, spacing=1.4)
    doc.add_heading("Red", level=2).add_paragraph("Body")
    model = doc.to_pdf().model(0)
    body = next(e for e in model.of("text") if e.text == "Body")
    assert body.data["font"] == "EBGaramond-Regular" and body.data["font_size"] == 14
    assert abs(body.bbox[0] - 85.04) < 1.5


def test_register_custom_template_and_font():
    from glyphpress.templates import TEMPLATES

    class Memo(Template):
        name, margins, body_font = "memo", (100, 100, 100, 100), "Newsreader"

    register_template(Memo)
    try:
        assert "Hello" in render(Document(template="memo").add_paragraph("Hello")).text()
    finally:
        TEMPLATES.pop("memo")
    register_font("My Font", FONT_DIR / "Manrope-Regular.ttf")
    assert "My Font" in fonts()
    assert render(Document(fonts={"body": "My Font"}).add_paragraph("Custom")).model(0).of("text")[0].data["font"] == "Manrope-Regular"


# ------------------------------------------------------------- pagination

def test_long_table_repeats_header_and_loses_no_row():
    rows = [[f"Item {i}", i, "A description that wraps in its cell when the column is narrow"] for i in range(120)]
    pdf = render(Document(template="minimal").add_table(["Name", "Count", "Text"], rows))
    assert pdf.page_count > 2
    assert all("Name" in pdf.text(i) and "Count" in pdf.text(i) for i in range(len(pdf)))
    text = pdf.text()
    assert all(f"Item {i}" in text for i in range(120))


def test_long_paragraphs_flow_over_pages():
    pdf = render(Document().add_paragraph("START " + LOREM * 120 + "END"))
    assert pdf.page_count >= 3
    assert "START" in pdf.text(0) and "END" in pdf.text(-1)


def test_one_huge_table_cell_is_split():
    assert render(Document().add_table(["A", "B"], [["x", LOREM * 90]])).page_count >= 2


def test_headings_are_not_stranded_at_the_page_end():
    for lines in range(26, 40):
        doc = Document(template="minimal").add_spacer(lines * 15).add_heading("Stay", level=1).add_paragraph(LOREM * 3)
        pdf = render(doc)
        page = next(i for i in range(len(pdf)) if "Stay" in pdf.text(i))
        assert "committee" in pdf.text(page)


def test_toc_has_correct_pages_and_links():
    doc = Document(title="T", template="executive").add_toc()
    for i in range(6):
        doc.add_heading(f"Chapter {i}").add_paragraph(LOREM * 40)
    pdf = render(doc)
    marks = {b["title"]: b["page_index"] for b in pdf.bookmarks()}
    links = {e.data.get("target_page_index") for e in pdf.model(0).of("link")}
    toc = pdf.text(0)
    for i in range(6):
        page = marks[f"Chapter {i}"]
        assert f"Chapter {i}" in pdf.text(page) and page in links
        assert str(page + 1) in toc


def test_no_blank_pages_from_breaks():
    doc = Document(template="magazine").add_page_break().add_toc().add_heading("One").add_paragraph("a").add_page_break().add_page_break().add_heading("Two").add_paragraph("b").add_page_break()
    pdf = render(doc)
    assert pdf.page_count == 3


def test_header_footer_tokens_and_watermark():
    doc = Document(title="Doc", watermark="SAMPLE").set_header(left="{title}", right="{section}").set_footer(center="Page {page} of {total}")
    doc.add_heading("Alpha").add_paragraph(LOREM * 60)
    pdf = render(doc)
    n = pdf.page_count
    assert n > 1
    assert f"Page 1 of {n}" in pdf.text(0) and f"Page {n} of {n}" in pdf.text(-1)
    assert "SAMPLE" in pdf.text(0) and "Alpha" in pdf.text(-1)
    assert "Page" not in Document(footer=False, header=False).add_paragraph("x").to_pdf().text()


def test_footnotes_sit_at_the_page_bottom():
    model = render(Document().add_paragraph("Claim one", footnote="Source one").add_paragraph("Claim two").add_footnote("Source two")).model(0)
    notes = [e for e in model.of("text") if "Source" in e.text]
    assert notes and all(e.bbox[1] > 0.8 * model.height for e in notes)


def test_imported_pages_keep_order_and_size(sample_path):
    pdf = render(Document(title="Mix").add_heading("Before").add_pdf_pages(sample_path, pages=[1, 0]).add_heading("After"))
    assert [("Before" in pdf.text(0)), ("Month" in pdf.text(1)), ("Annual Report" in pdf.text(2)), ("After" in pdf.text(3))] == [True] * 4
    assert round(pdf.page(1).width) == 612


# ------------------------------------------------------------------- text

def test_unicode_and_font_fallback():
    text = "₹80,000 € ñ Ωmega Привет Việt ✓ → ½ 日本語 中文 한국어"
    pdf = render(Document(template="modern").add_heading(text).add_paragraph(text))
    out = pdf.text()
    for part in ("₹80,000", "Ωmega", "Привет", "Việt", "✓", "日本語", "中文"):
        assert part in out, part


def test_every_font_has_the_rupee_sign_and_digits():
    for family in fonts():
        runs = split_runs("₹12", family_regular(family))
        assert "".join(t for _, t in runs) == "₹12"


def family_regular(family):
    from glyphpress.typography.fonts import font_name

    return font_name(family)


@pytest.mark.parametrize("text", ["a < b & c > d", "<script>x</script>", "**open", "*", "2 * 3 * 4", "[x](", "</b> stray", "`tick", "snake_case_name", "<b>unclosed", "5 < 6 <br> 7", "~~a", "\\*literal\\*"])
def test_odd_markup_never_breaks(text):
    assert render(Document().add_paragraph(text)).page_count == 1


def test_markup_parsing():
    assert [(t, s.bold, s.italic) for t, s in parse("a **b** *c*")] == [("a ", False, False), ("b", True, False), (" ", False, False), ("c", False, True)]
    assert plain("**x** <u>y</u> [z](https://e.com)") == "x y z"
    assert plain("2 * 3 * 4") == "2 * 3 * 4" and plain("\\*n\\*") == "*n*"
    assert "href" in to_xml("[z](https://e.com)", "Inter")


def test_rich_text_runs():
    pdf = render(Document().add_rich_text(["Plain ", {"text": "Red", "bold": True, "color": "#cc0000"}]))
    assert "Plain Red" in pdf.text()
    with pytest.raises(SpecError, match="Unknown rich text key 'weight'"):
        Document().add_rich_text([{"text": "x", "weight": 3}]).to_bytes()


def test_wrap_text_never_exceeds_width():
    for line in wrap_text("Supercalifragilisticexpialidocious " + LOREM, "Inter-Regular", 11, 60):
        assert text_width(line, "Inter-Regular", 11) <= 60.01


# ------------------------------------------------------------ tables, charts

def test_table_fills_width_and_aligns_numbers():
    model = render(Document(template="executive").add_table(["Name", "Price"], [["Tea", "₹80"], ["Green coffee", "₹1,20,000"]])).model(0)
    cells = {e.text: e.bbox for e in model.of("text")}
    assert abs(cells["₹80"][2] - cells["₹1,20,000"][2]) < 1  # right aligned
    assert abs(cells["Tea"][0] - cells["Green coffee"][0]) < 1


def test_wide_table_shrinks_instead_of_overflowing():
    pdf = render(Document().add_table([f"Column {i}" for i in range(14)], [[f"value{i}" for i in range(14)]] * 3))
    assert not [i for i in pdf.find_issues() if "cut" in i["issue"] or "outside" in i["issue"]]


def test_table_accepts_dict_rows_and_reports_mistakes():
    assert "Mumbai" in render(Document().add_table(rows=[{"City": "Mumbai", "Pop": 20}, {"City": "Pune"}])).text()
    with pytest.raises(SpecError, match="row 0 has 3 cells but there are only 2 headers"):
        Document().add_table(["A", "B"], [[1, 2, 3]]).to_bytes()
    with pytest.raises(SpecError, match="highlight row 9 does not exist"):
        Document().add_table(["A"], [[1]], highlight=[9]).to_bytes()


def test_numeric_detection():
    assert all(map(is_numeric, ["12", "₹80,000", "-4.5%", "(1,200)", "$3.2M", "+18%", "1 200", "4.2 kg"]))
    assert not any(map(is_numeric, ["Q1 2024", "abc", "", "12 Main Street", "A4"]))


def test_chart_input_forms_are_equivalent():
    forms = [{"data": {"a": 1, "b": 2}}, {"labels": ["a", "b"], "values": [1, 2]}, {"data": [["a", 1], ["b", 2]]}, {"data": [{"label": "a", "value": 1}, {"label": "b", "value": "2"}]}]
    specs = [normalise_chart({"type": "bar_chart", **f}) for f in forms]
    assert all(s["labels"] == ["a", "b"] and list(s["series"].values()) == [[1.0, 2.0]] for s in specs)


@pytest.mark.parametrize(("options", "message"), [
    ({}, "no data"), ({"labels": ["a"], "values": [1, 2]}, "2 values but there are 1 labels"), ({"data": {"a": "x"}}, "not a number"), ({"data": {"a": float("nan")}}, "finite"),
])
def test_chart_errors(options, message):
    with pytest.raises(SpecError, match=message):
        Document().add_bar_chart(**options).to_bytes()


def test_axis_ticks_and_number_format():
    assert ticks(0, 98) == [0, 20, 40, 60, 80, 100]
    assert ticks(-10, 10)[0] <= -10 and ticks(-10, 10)[-1] >= 10
    assert number_text(80000, "₹", short=True) == "₹80K" and number_text(1234.5) == "1,234.5" and number_text(-3) == "\u22123"


def test_charts_with_extreme_values():
    doc = Document().add_bar_chart({"a": 0, "b": 0}).add_line_chart({"x": 5}).add_bar_chart({f"Long category name {i}": i * 1e7 for i in range(30)}).add_bar_chart({"a": -5, "b": -9}, horizontal=True)
    doc.add_bar_chart(labels=["a", "b"], series={"x": [1, 2], "y": [3, 4]}, stacked=True).add_bar_chart(labels=["a"], series={"x": [1], "y": [3]}, stacked=True, horizontal=True).add_donut_chart({"only": 1})
    pdf = render(doc)
    assert not [i for i in pdf.find_issues() if "outside" in i["issue"] or "cut" in i["issue"]]


def test_invoice_arithmetic():
    out = invoice_totals({"items": [{"description": "a", "quantity": 3, "price": 19.99}, ["b", 1, 100]], "discount": 10, "tax_rate": 18, "shipping": 5})
    assert (out["subtotal"], out["tax"], out["total"]) == (159.97, 26.99, 181.96)
    with pytest.raises(SpecError, match="item 0 must be an object"):
        invoice_totals({"items": [{"name": "x"}]})


# ------------------------------------------------------------ JSON, errors

def test_json_round_trip():
    doc = Document(title="R", template="proposal", colors={"accent": "#123456"}).add_heading("A").add_stat("x", 1).add_columns(["l", "r"])
    spec = json.loads(json.dumps(doc.to_json()))
    again = Document.from_json(spec)
    assert again.blocks == doc.blocks and again.template == "proposal"
    assert again.to_pdf().text() == doc.to_pdf().text()


def test_json_from_string_and_file(tmp_path):
    spec = {"title": "J", "template": "cv", "blocks": [{"type": "text", "text": "From JSON"}, "Plain string", {"type": "numbered_list", "items": ["a"]}]}
    path = tmp_path / "spec.json"
    path.write_text(json.dumps(spec))
    for source in (json.dumps(spec), path, spec):
        assert "Plain string" in Document.from_json(source).to_pdf().text()


@pytest.mark.parametrize(("make", "message"), [
    (lambda: Document(template="exectuive"), "Did you mean 'executive'"), (lambda: Document(theme="midnite"), "Did you mean 'midnight'"),
    (lambda: Document().add("headng", text="x"), "Did you mean 'heading'"), (lambda: Document().add_heading("x", level=9), "level must be 1, 2, 3 or 4"),
    (lambda: Document().add("table"), "missing required parameter 'rows'"), (lambda: Document().add_paragraph("x", colour="red"), "Did you mean 'color'"),
    (lambda: Document().add_paragraph("x", color="reddish"), "Unknown color"), (lambda: Document(page_size="A9"), "Unknown page_size"),
    (lambda: Document(margins=400), "margins leave too little room"), (lambda: Document.from_json("{bad"), "not valid JSON"), (lambda: Document.from_json({"blocks": [{}]}), "needs a \"type\""),
    (lambda: Document().add_image("missing.png").to_bytes(), "Image not found"), (lambda: Document().add_icon("chekc").to_bytes(), "Did you mean 'check'"), (lambda: Document(fonts={"body": "Interr"}), "Did you mean 'Inter'"),
])
def test_errors_explain_the_fix(make, message):
    with pytest.raises(SpecError, match=message):
        make()


def test_icons_all_draw():
    doc = Document()
    for name in icons():
        doc.add_icon(name, name)
    assert render(doc).page_count >= 1


def test_page_sizes_and_empty_document():
    assert round(Document(page_size="Letter", landscape=True).to_pdf().page(0).width) == 792
    assert round(Document(page_size=["100mm", "150mm"], margins=20).to_pdf().page(0).height) == 425
    assert Document().to_pdf().page_count == 1


def test_chaining_and_metadata(tmp_path):
    path = Document(title="Meta", author="Me", keywords=["a", "b"]).add_heading("x").add_paragraph("y").save(tmp_path / "deep" / "m.pdf")
    meta = PDF.open(path).metadata
    assert meta["title"] == "Meta" and meta["author"] == "Me" and meta["keywords"] == "a, b"


def test_missing_glyphs_are_reported():
    doc = Document().add_paragraph("Party \U0001f389")
    doc.to_bytes()
    assert "\U0001f389" in doc.warnings[0] and "register_font" in doc.warnings[0]
    clean = Document().add_paragraph("Plain")
    clean.to_bytes()
    assert clean.warnings == []


def test_punctuation_stays_in_the_font_of_its_word():
    runs = split_runs("(\u2713), ok", "SpaceGrotesk-Regular")
    assert "".join(t for _, t in runs) == "(\u2713), ok" and len(runs) == 2 and runs[0][1] == "(\u2713), "


def test_shaping_needs_its_extra(monkeypatch):
    import sys

    from glyphpress import MissingDependencyError

    monkeypatch.setitem(sys.modules, "uharfbuzz", None)
    with pytest.raises(MissingDependencyError, match=r"glyphpress\[shaping\]"):
        Document(shaping=True)


def test_small_tables_are_not_split():
    for lines in range(24, 44, 2):
        doc = Document(template="executive").add_spacer(lines * 15).add_table(["Step", "Hours"], [[f"Row {i}", i] for i in range(5)])
        pdf = render(doc)
        assert len({i for i in range(len(pdf)) if "Row" in pdf.text(i)}) == 1, lines


@pytest.mark.parametrize("name", list(templates()))
def test_oversized_blocks_never_fail(name):
    """Whatever a model asks for, the document must come out complete."""
    doc = Document(template=name)
    doc.add_spacer(5000).add_bar_chart({"a": 1}, height=5000).add_bar_chart({f"Row {i}": i for i in range(80)}, horizontal=True)
    doc.add_callout("word " * 2500 + "CALLOUT-END").add_quote("word " * 1200 + "QUOTE-END").add_card("Card", "word " * 2500 + "CARD-END")
    doc.add_heading("word " * 300 + "HEADING-END", level=2).add_columns(["word " * 2500 + "COLUMN-END", "short"]).add_paragraph("LAST")
    text = render(doc).text()
    for mark in ("CALLOUT-END", "QUOTE-END", "CARD-END", "HEADING-END", "COLUMN-END", "LAST"):
        assert mark in text.replace("\n", ""), mark


def test_chart_units_are_taken_from_strings():
    assert normalise_chart({"type": "bar_chart", "data": {"a": "₹80,000", "b": "₹95,000"}})["prefix"] == "₹"
    assert normalise_chart({"type": "bar_chart", "data": {"a": "45%", "b": "50%"}})["suffix"] == "%"
    assert normalise_chart({"type": "bar_chart", "data": {"a": "₹80", "b": 95}})["prefix"] == ""


def test_page_background_colour_and_image(files):
    colour = Document(background="#fff8e7").add_paragraph("x").to_pdf().model(0)
    assert any(e.data.get("fill") == "#fff8e7" and colour.is_background(e) for e in colour.of("vector"))
    pdf = Document(background=files / "photo.jpg").add_paragraph("x").add_page_break().add_paragraph("y").to_pdf()
    assert all(pdf.model(i).image_cover == 1.0 and pdf.page(i).kind != "empty" for i in range(2))
    with pytest.raises(SpecError, match="Background image not found"):
        Document(background="missing.jpg")
