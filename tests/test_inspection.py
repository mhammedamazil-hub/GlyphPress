"""Structural inspection. These tests never render a page."""

from __future__ import annotations

import io
import json

import pytest
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DecodedStreamObject, DictionaryObject, NameObject, NumberObject, RectangleObject
from reportlab.pdfgen.canvas import Canvas

from glyphpress import PDF, Document, ElementNotFoundError, GlyphPressError, SpecError
from glyphpress.inspector.pdffont import parse_cmap


def by_text(pdf, text, page=0):
    return next(e for e in pdf.model(page).of("text") if text in e.text)


def canvas_pdf(draw, size=(612, 792)) -> PDF:
    buffer = io.BytesIO()
    c = Canvas(buffer, pagesize=size)
    draw(c)
    c.showPage()
    c.save()
    return PDF.open(buffer.getvalue())


def test_inspection_never_renders(pdf, monkeypatch):
    import glyphpress.backends.pdfium as backend

    def forbidden(*_a, **_k):
        raise AssertionError("inspection must not render")

    monkeypatch.setattr(backend, "render", forbidden)
    for detail in ("compact", "standard", "full"):
        pdf.to_json(detail)
    pdf.inspect(pages="all", include_text=True, include_images=True, include_fonts=True, include_positions=True, include_vectors=True, render_pages=False)
    pdf.find_issues()
    pdf.page(0).find_empty_spaces()


def test_inspection_works_without_the_renderer_installed(sample_bytes, tmp_path):
    """Block pypdfium2 in a fresh interpreter and inspect."""
    import subprocess
    import sys

    path = tmp_path / "s.pdf"
    path.write_bytes(sample_bytes)
    code = f"import sys; sys.modules['pypdfium2'] = None; from glyphpress import PDF; p = PDF.open({str(path)!r}); assert 'Annual' in str(p.inspect()); print('ok')"
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert out.stdout.strip() == "ok", out.stderr


def test_text_facts(pdf):
    title = by_text(pdf, "Annual Report")
    assert title.data["font"] == "Helvetica-Bold" and title.data["font_size"] == 28 and title.data["bold"]
    # baseline at y=700 from the bottom of a 792 pt page, so about 92 from the top
    assert title.bbox[0] == pytest.approx(60, abs=0.5) and title.bbox[1] < 92 < title.bbox[3]
    from reportlab.pdfbase.pdfmetrics import stringWidth

    assert title.bbox[2] - title.bbox[0] == pytest.approx(stringWidth("Annual Report", "Helvetica-Bold", 28), abs=0.5)
    body = by_text(pdf, "Revenue increased")
    assert body.data["color"] == "#336699" and body.data["font"] == "Times-Roman"
    assert "Costs fell" in body.text  # two lines, one block


def test_word_boxes_are_ordered_and_inside_their_line(pdf):
    page = pdf.to_json("full")["pages"][0]
    words = 0
    for element in page["elements"]:
        for line in element.get("lines", []):
            edges = [w["bbox"][0] for w in line["words"]]
            assert edges == sorted(edges)
            for w in line["words"]:
                words += 1
                assert line["bbox"][0] - 0.2 <= w["bbox"][0] and w["bbox"][2] <= line["bbox"][2] + 0.2
    assert words >= 14


def test_vectors_links_and_images(pdf):
    model = pdf.model(0)
    rect = next(e for e in model.of("vector") if e.data["shape"] == "rectangle")
    assert rect.data["fill"] == "#ff0000" and [round(v) for v in rect.bbox] == [60, 232, 180, 292]
    line = next(e for e in model.of("vector") if e.data["shape"] == "line")
    assert line.data["stroke"] == "#00aa00" and "fill" not in line.data
    link = model.of("link")[0]
    assert link.data["url"] == "https://example.com/" and [round(v) for v in link.bbox] == [60, 136, 200, 152]
    image = pdf.model(2).of("image")[0]
    assert (image.data["width"], image.data["height"], image.data["dpi"]) == (200, 100, 48)
    assert [round(v) for v in image.bbox] == [100, 242, 400, 392]


def test_document_facts(pdf):
    report = pdf.inspect()
    assert report["page_count"] == 4 and report["metadata"]["title"] == "Sample Document" and report["metadata"]["author"] == "Tester"
    assert [(b["title"], b["page_index"]) for b in report["bookmarks"]] == [("First page", 0), ("Second page", 1)]
    names = {f["name"]: f for f in report["fonts"]}
    assert names["Helvetica-Bold"]["embedded"] is False and names["Helvetica-Bold"]["pages"] == [0]
    assert report["pages"][3]["inferred"]["kind"] == "empty" and pdf.page(3).is_empty
    assert "elements" in report["legend"] and "inferred" in report["legend"] and report["unavailable"]


def test_levels_and_binary_free_json(pdf):
    sizes = {}
    for detail in ("compact", "standard", "full"):
        text = pdf.to_json(detail).dumps()
        assert json.loads(text)["pages"][0]["elements"][0]["id"] == "text_001"
        assert "JFIF" not in text and "\\u0000" not in text and "_raw" not in text
        sizes[detail] = len(text)
    assert sizes["compact"] < sizes["standard"] < sizes["full"]
    with pytest.raises(SpecError, match="Did you mean 'compact'"):
        pdf.to_json("compct")


def test_compact_groups_tables(pdf):
    table = next(e for e in pdf.to_json()["pages"][1]["elements"] if e["type"] == "table")
    assert table["rows"] == [["Month", "Sales", "Growth"], ["January", "100", "4%"], ["February", "120", "20%"], ["March", "90", "-25%"]]


def test_include_flags(pdf):
    report = pdf.inspect(pages=[0], include_text=False, include_vectors=False, include_fonts=False, include_positions=False)
    assert {e["type"] for e in report["pages"][0]["elements"]} == {"link"} and "fonts" not in report
    assert all("bbox" not in e for e in report["pages"][0]["elements"])


def test_ids_are_stable_in_a_session(pdf):
    before = {e.id: e.text for e in pdf.model(1).elements}
    assert all(i.startswith("p2_") for i in before)
    pdf.add_text("New first line", page=1, x=60, y=20)
    after = {e.id: e.text for e in pdf.model(1).elements}
    assert all(after[i] == t for i, t in before.items()) and len(after) == len(before) + 1
    pdf.move_page(1, 0)
    assert pdf.element("p2_text_001").text == before["p2_text_001"] and pdf.element("p2_text_001").page_index == 0
    assert pdf.element("p1_text_001").text == "Annual Report" and pdf.element("text_001").page_index == 1
    with pytest.raises(ElementNotFoundError, match="No element 'text_999'"):
        pdf.element("text_999")


@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_rotated_pages_report_visual_coordinates(sample_bytes, angle):
    pdf = PDF.open(sample_bytes).rotate_page(0, angle)
    title = by_text(pdf, "Annual Report")
    w, h = pdf.page(0).width, pdf.page(0).height
    assert (round(w), round(h)) == ((612, 792) if angle % 180 == 0 else (792, 612))
    x, y = (title.bbox[0] + title.bbox[2]) / 2, (title.bbox[1] + title.bbox[3]) / 2
    # the title is near the top left of the unrotated page
    expected = {0: (150, 85), 90: (h * 0 + w - 85, 150), 180: (w - 150, h - 85), 270: (85, h - 150)}[angle]
    assert abs(x - expected[0]) < 25 and abs(y - expected[1]) < 25
    assert title.data["rotation"] == (360 - angle) % 360


def test_crop_box_moves_the_origin(sample_bytes):
    pdf = PDF.open(sample_bytes)
    before = by_text(pdf, "Annual Report").bbox
    pdf.crop_page(0, left=20, top=30, right=10, bottom=40)
    after = by_text(pdf, "Annual Report").bbox
    assert (round(pdf.page(0).width), round(pdf.page(0).height)) == (582, 722)
    assert after[0] == pytest.approx(before[0] - 20, abs=0.2) and after[1] == pytest.approx(before[1] - 30, abs=0.2)


def test_positions_match_pdfium(pdf):
    """Cross-check our coordinates against an independent engine."""
    pdfium = pytest.importorskip("pypdfium2")
    doc = Document(title="Check", template="executive").add_heading("Coordinates").add_paragraph("Alpha beta gamma delta epsilon zeta " * 12)
    data = doc.to_bytes()
    page = pdfium.PdfDocument(data)[0]
    text = page.get_textpage()
    height = page.get_height()
    ours = PDF.open(data)
    checked = 0
    for word in ("Coordinates", "gamma"):
        finder = text.search(word, match_case=True)
        start, count = finder.get_next()
        boxes = [text.get_charbox(i, loose=False) for i in range(start, start + count)]
        left, right = min(b[0] for b in boxes), max(b[2] for b in boxes)
        middle = height - (min(b[1] for b in boxes) + max(b[3] for b in boxes)) / 2
        box = min((hit["bbox"] for hit in ours.search(word, case=True)), key=lambda b: abs(b[0] - left))
        assert abs(box[0] - left) < 1.5 and abs(box[2] - right) < 1.5 and box[1] < middle < box[3]
        checked += 1
    assert checked == 2


def test_scanned_page_detection(scan_bytes):
    pdf = PDF.open(scan_bytes)
    assert pdf.page(0).kind == "scanned" and pdf.scanned_pages() == [0]
    page = pdf.to_json("standard")["pages"][0]
    assert any("scanned" in gap for gap in page["unavailable"]) and pdf.to_json()["pages"][0]["kind"] == "scanned"


def test_issues_overlap_outside_and_clipping():
    def draw(c):
        c.setFont("Helvetica", 14)
        c.drawString(100, 700, "First line of text")
        c.drawString(104, 702, "Second line on top")
        c.drawString(560, 600, "Runs off the page")
        c.drawString(700, 500, "Completely outside")
        c.saveState()
        path = c.beginPath()
        path.rect(100, 390, 50, 30)
        c.clipPath(path, stroke=0, fill=0)
        c.drawString(100, 400, "This sentence is clipped")
        c.restoreState()

    found = {i["issue"] for i in canvas_pdf(draw).find_issues()}
    assert {"text_overlaps_text", "text_cut_by_page_edge", "outside_page", "text_may_be_clipped"} <= found


def test_clean_page_has_no_issues(pdf):
    assert pdf.find_issues() == []


def test_unusual_page_size_is_reported():
    page = canvas_pdf(lambda c: c.drawString(10, 10, "x"), (333, 777)).inspect()["pages"][0]
    assert page["inferred"]["paper"] == "unusual size" and any(i["issue"] == "unusual_page_size" for i in page["issues"])


def test_nested_forms_text_state_and_colours():
    def draw(c):
        c.beginForm("inner")
        c.setFont("Courier", 10)
        c.setFillColorCMYK(0, 1, 1, 0)
        c.drawString(0, 0, "In a form")
        c.endForm()
        c.translate(100, 500)
        c.scale(2, 2)
        c.doForm("inner")

    pdf = canvas_pdf(draw)
    element = by_text(pdf, "In a form")
    assert element.data["font_size"] == 20 and element.data["color"] == "#ff0000" and element.bbox[0] == pytest.approx(100, abs=0.5)


def test_invisible_and_rotated_text():
    def draw(c):
        text = c.beginText(72, 700)
        text.setTextRenderMode(3)
        text.textOut("hidden words")
        c.drawText(text)
        c.saveState()
        c.translate(300, 400)
        c.rotate(30)
        c.drawString(0, 0, "tilted")
        c.restoreState()

    pdf = canvas_pdf(draw)
    assert by_text(pdf, "hidden words").data["visible"] is False
    assert by_text(pdf, "tilted").data["rotation"] == 30


def test_columns_are_read_one_after_the_other():
    def draw(c):
        c.setFont("Helvetica", 11)
        for i in range(14):
            c.drawString(60, 700 - i * 14, f"left column line {i} with words")
            c.drawString(330, 700 - i * 14, f"right column line {i} with words")

    text = canvas_pdf(draw).text()
    assert text.index("left column line 13") < text.index("right column line 0")


def test_embedded_fonts_generated_by_glyphpress_decode():
    pdf = Document(template="academic").add_paragraph("Naïve façade – ₹500 Ωmega").to_pdf()
    assert "Naïve façade – ₹500 Ωmega" in pdf.text()
    fonts = pdf.inspect()["fonts"]
    assert any(f["name"] == "EBGaramond-Regular" and f["embedded"] and f["subset"] for f in fonts)


def test_cmap_parser():
    data = b"1 begincodespacerange <00> <FF> endcodespacerange 2 beginbfchar <01> <0041> <02> <00660069> endbfchar 1 beginbfrange <10> <12> <0061> <20> <21> [<0058> <0059>] endbfrange"
    mapping, spaces = parse_cmap(data)
    assert mapping[1] == "A" and mapping[2] == "fi" and [mapping[c] for c in (0x10, 0x12, 0x21)] == ["a", "c", "Y"] and spaces == [(1, 0, 255)]


def _page_with(content: bytes, resources=None, **extra) -> PDF:
    writer = PdfWriter()
    page = writer.add_blank_page(300, 300)
    stream = DecodedStreamObject()
    stream.set_data(content)
    page[NameObject("/Contents")] = writer._add_object(stream)
    page[NameObject("/Resources")] = resources or DictionaryObject()
    for key, value in extra.items():
        page[NameObject("/" + key)] = value
    buffer = io.BytesIO()
    writer.write(buffer)
    return PDF.open(buffer.getvalue())


def test_broken_content_is_reported_not_fatal():
    pdf = _page_with(b"BT /Missing 12 Tf (lost) Tj ET q 1 0 0 1 cm 10 10 50 50 re f /Nope Do Q Q")
    page = pdf.to_json("standard")["pages"][0]
    assert any("Missing" in w for w in page["unavailable"]) and any(e["type"] == "vector" for e in page["elements"])


def test_inline_image_and_offset_media_box():
    pdf = _page_with(b"q 40 0 0 20 110 120 cm BI /W 2 /H 1 /CS /RGB /BPC 8 ID \xff\x00\x00\x00\xff\x00 EI Q", MediaBox=RectangleObject((100, 100, 400, 300)))
    image = pdf.model(0).of("image")[0]
    assert [round(v) for v in image.bbox] == [10, 160, 50, 180] and image.data["width"] == 2


def test_not_a_pdf_and_missing_file(tmp_path):
    with pytest.raises(GlyphPressError, match="not a PDF"):
        PDF.open(b"hello world")
    with pytest.raises(SpecError, match="PDF file not found"):
        PDF.open(tmp_path / "none.pdf")
    with pytest.raises(ElementNotFoundError, match="numbered 0 to 0"):
        PDF.new().page(3)


def test_large_document_is_inspected_page_by_page():
    writer = PdfWriter()
    source = PdfReader(io.BytesIO(Document().add_paragraph("Page body").to_bytes()))
    for _ in range(300):
        writer.add_page(source.pages[0])
    buffer = io.BytesIO()
    writer.write(buffer)
    pdf = PDF.open(buffer.getvalue())
    assert pdf.to_json(pages=[250])["pages"][0]["page"] == 251 and len(pdf._models) == 1


def test_form_field_facts(form_bytes):
    fields = {f["name"]: f for f in PDF.open(form_bytes).form_fields()}
    assert fields["full_name"]["field_type"] == "text" and fields["agree"]["field_type"] == "checkbox"
    assert fields["country"]["options"] == ["India", "Kenya", "Japan"] and fields["country"]["value"] == "India"
    assert fields["plan"]["field_type"] == "radio" and fields["plan"]["options"] == ["basic", "pro"]


__all__ = ["ArrayObject", "NumberObject"]


def test_clipped_images_report_their_visible_part(files):
    pdf = PDF.new([300, 300]).add_image(files / "photo.png", x=50, y=50, width=100, height=100, fit="cover")
    image = pdf.model(0).of("image")[0]
    assert [round(v) for v in image.bbox] == [50, 50, 150, 150] and pdf.find_issues() == []


def test_type3_fonts_with_unusual_scale_get_real_boxes():
    """TeX bitmap fonts use glyph space in pixels, not in thousandths of an em."""
    glyph = DecodedStreamObject()
    glyph.set_data(b"40 0 0 -10 40 40 d1 0 0 30 40 re f")
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type3"), NameObject("/FontBBox"): ArrayObject(NumberObject(v) for v in (0, -10, 40, 40)),
        NameObject("/FontMatrix"): ArrayObject(NumberObject(v) for v in (1, 0, 0, 1, 0, 0)), NameObject("/FirstChar"): NumberObject(65), NameObject("/LastChar"): NumberObject(66),
        NameObject("/Widths"): ArrayObject([NumberObject(40), NumberObject(40)]), NameObject("/CharProcs"): DictionaryObject({NameObject("/a65"): glyph, NameObject("/a66"): glyph}),
        NameObject("/Encoding"): DictionaryObject({NameObject("/Differences"): ArrayObject([NumberObject(65), NameObject("/a65"), NameObject("/a66")])})})
    pdf = _page_with(b"BT /F1 0.24 Tf 50 200 Td (AB) Tj ET", DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}))
    element = pdf.model(0).of("text")[0]
    assert element.text == "AB" and [round(v) for v in element.bbox] == [50, 90, 69, 102] and element.data["font_size"] == 9.6
    assert any("guessed from character codes" in gap for gap in pdf.to_json("standard")["pages"][0]["unavailable"])


def test_vertical_text_runs_down_the_page():
    font = DictionaryObject({
        NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type0"), NameObject("/BaseFont"): NameObject("/HeiseiMin-W3"), NameObject("/Encoding"): NameObject("/UniJIS-UCS2-V"),
        NameObject("/DescendantFonts"): ArrayObject([DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/CIDFontType0"), NameObject("/BaseFont"): NameObject("/HeiseiMin-W3")})])})
    pdf = _page_with("BT /F1 20 Tf 100 250 Td <65E5672C8A9E> Tj ET".encode(), DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): font})}))
    element = pdf.model(0).of("text")[0]
    assert element.text == "\u65e5\u672c\u8a9e" and element.data["vertical"] and [round(v) for v in element.bbox] == [90, 50, 110, 110]
    pdf.redact(page=0, x=85, y=70, width=30, height=20)  # the middle character
    assert "".join(PDF.open(pdf.to_bytes()).text().split()) == "\u65e5\u8a9e"
