"""Editing existing PDFs. Results are always checked after saving and reopening."""

from __future__ import annotations

import io
import json

import pytest
from PIL import Image
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from glyphpress import PDF, Document, EditError, ElementNotFoundError, PasswordError, SpecError, UnsupportedError

from .conftest import picture


def reopen(pdf: PDF) -> PDF:
    return PDF.open(pdf.to_bytes())


def inflated(data: bytes) -> bytes:
    """All bytes of a PDF plus the decoded content of every stream."""
    reader, out = PdfReader(io.BytesIO(data)), [data]
    for number in range(1, int(reader.trailer["/Size"])):
        obj = reader.get_object(number)
        if hasattr(obj, "get_data") and obj.get("/Subtype") != "/Image":
            out.append(obj.get_data())
    return b"\n".join(out)


def find(pdf, text, page=0):
    return next(e for e in pdf.model(page).of("text") if text in e.text)


# ------------------------------------------------------------------- text

@pytest.mark.parametrize(("position", "horizontal", "vertical"), [
    ("top_left", "left", "top"), ("top_center", "mid", "top"), ("top_right", "right", "top"), ("center", "mid", "mid"),
    ("bottom_left", "left", "bottom"), ("bottom_center", "mid", "bottom"), ("bottom_right", "right", "bottom"),
])
@pytest.mark.parametrize("angle", [0, 90, 180, 270])
def test_semantic_positions_on_rotated_pages(sample_bytes, position, horizontal, vertical, angle):
    pdf = PDF.open(sample_bytes).rotate_page(3, angle)
    pdf.page(3).add_text("CONFIDENTIAL", position=position, size=12)
    pdf = reopen(pdf)
    page, box = pdf.page(3), find(pdf, "CONFIDENTIAL", 3).bbox
    assert find(pdf, "CONFIDENTIAL", 3).data["rotation"] == 0  # upright for the reader
    x = {"left": abs(box[0] - 36), "right": abs(box[2] - (page.width - 36)), "mid": abs((box[0] + box[2]) / 2 - page.width / 2)}[horizontal]
    y = {"top": abs(box[1] - 36), "bottom": abs(box[3] - (page.height - 36)), "mid": abs((box[1] + box[3]) / 2 - page.height / 2)}[vertical]
    assert x < 2 and y < 6


def test_text_with_coordinates_units_and_style(pdf):
    pdf.page(3).add_text("Styled **bold**", x="1in", y="50%", size=18, color="#cc0000", font="serif")
    element = find(reopen(pdf), "Styled", 3)
    assert element.bbox[0] == pytest.approx(72, abs=1) and element.bbox[1] == pytest.approx(396, abs=6)
    assert element.data["color"] == "#cc0000" and element.data["font_size"] == 18 and element.data["font"].startswith("SourceSerif4")


def test_original_content_is_preserved(pdf):
    before = [(e.text, e.bbox) for e in pdf.model(0).of("text")]
    pdf.page(0).add_text("Added", position="bottom_left").add_image(picture(), position="bottom_right", width=60)
    after = [(e.text, e.bbox) for e in reopen(pdf).model(0).of("text")]
    assert all(item in after for item in before) and len(after) == len(before) + 1


def test_paragraph_heading_box_and_label(pdf):
    page = pdf.page(3)
    page.add_heading("Big", position="top_left").add_paragraph("word " * 80, y=120).add_text_box("Boxed", x=60, y=400).add_label("New", x=60, y=500)
    again = reopen(pdf)
    assert find(again, "Big", 3).data["font_size"] == 22 and len(find(again, "word word", 3).block.lines) >= 3
    assert all(36 <= line.bbox[0] and line.bbox[2] <= 577 for line in find(again, "word word", 3).block.lines)
    assert not [i for i in again.find_issues(3) if "outside" in i["issue"]]


def test_relative_placement(pdf, files):
    title = find(pdf, "Annual Report")
    pdf.place(str(files / "logo.png"), below="text_001", align="left", spacing=20, width=80)
    image = pdf.model(0).of("image")[0]
    assert image.bbox[0] == pytest.approx(title.bbox[0], abs=0.2) and image.bbox[1] == pytest.approx(title.bbox[3] + 20, abs=0.2)
    pdf.place("Side", right_of="text_001", spacing=10, align="middle")
    side = find(pdf, "Side")
    assert side.bbox[0] == pytest.approx(title.bbox[2] + 10, abs=0.5)
    pdf.add_text("On page two", below="p2_text_001")
    assert "On page two" in pdf.text(1)
    with pytest.raises(SpecError, match="Use only one of"):
        pdf.place("x", below="text_001", above="text_001")


def test_unknown_position_and_page(pdf):
    with pytest.raises(SpecError, match="Did you mean 'top_right'"):
        pdf.page(0).add_text("x", position="top_rigth")
    with pytest.raises(ElementNotFoundError, match="numbered 0 to 3"):
        pdf.add_text("x", page=9)
    with pytest.raises(SpecError, match="either position= or x= and y="):
        pdf.page(0).add_text("x", position="center", x=3)


def test_search_and_markup_annotations(pdf):
    hits = pdf.search("ANNUAL")
    assert len(hits) == 1 and hits[0]["page_index"] == 0 and pdf.search("annual", case=True) == []
    pdf.highlight("twelve percent", note="check").underline("Costs fell").strike(element="text_001")
    kinds = [a.get_object()["/Subtype"] for a in PdfReader(io.BytesIO(pdf.to_bytes())).pages[0]["/Annots"]]
    assert {"/Highlight", "/Underline", "/StrikeOut"} <= set(kinds)
    again = reopen(pdf)
    mark = next(e for e in again.model(0).of("annotation") if e.data["subtype"] == "Highlight")
    hit = again.search("twelve percent")[0]["bbox"]
    assert abs(mark.bbox[0] - hit[0]) < 2 and abs(mark.bbox[3] - hit[3]) < 2 and mark.data["contents"] == "check"
    with pytest.raises(ElementNotFoundError, match="was not found"):
        pdf.highlight("no such words")


# ---------------------------------------------------------------- replace

def test_replace_text_in_place(pdf):
    report = pdf.replace_text("Annual Report", "Yearly Review")
    assert report[0]["replaced"] and report[0]["strategy"] == "in_place"
    again = reopen(pdf)
    assert "Yearly Review" in again.text(0) and "Annual Report" not in again.text(0)
    assert find(again, "Yearly Review").data["font"] == "Helvetica-Bold"


def test_replace_inside_a_sentence_moves_the_rest(pdf):
    pdf.replace_text("twelve", "18")
    again = reopen(pdf)
    assert "Revenue increased by 18 percent this year." in again.text(0)
    assert not again.find_issues(0)


def test_replace_falls_back_to_redraw(pdf):
    report = pdf.replace_text("Costs fell", "Kosten ₹↓")
    assert report[0]["strategy"] == "redraw" and "closest available font" in report[0]["note"]
    assert "Kosten ₹↓" in reopen(pdf).text(0) and "Costs fell" not in reopen(pdf).text(0)


def test_replace_reports_text_that_does_not_fit(pdf):
    report = pdf.replace_text("January", "January " * 12, page=1)
    assert report[0]["replaced"] is False and "too long" in report[0]["reason"] and "January" in pdf.text(1)


def test_replace_many_and_containing_itself():
    pdf = Document().add_paragraph("cat and cat and cat").to_pdf()
    assert [r["replaced"] for r in pdf.replace_text("cat", "cats")] == [True] * 3
    assert reopen(pdf).text().count("cats") == 3
    with pytest.raises(ElementNotFoundError):
        pdf.replace_text("dog", "x")


# -------------------------------------------------------------- redaction

def test_redaction_removes_text_from_the_file(pdf):
    secret = b"twelve percent"
    assert secret in inflated(PDF.open(pdf._original).to_bytes())
    report = pdf.redact("twelve percent")
    data = pdf.to_bytes()
    assert report["glyphs"] == len("twelve percent") and b"twelve" not in inflated(data)
    again = PDF.open(data)
    assert "twelve" not in again.text() and "Revenue increased by" in again.text(0) and "this year." in again.text(0)
    kept = find(again, "this year").block.lines
    assert max(line.bbox[2] for line in kept) == pytest.approx(max(ln.bbox[2] for ln in find(PDF.open(pdf._original), "this year").block.lines), abs=0.5)


def test_redaction_blanks_covered_pixels(sample_bytes):
    pdf = PDF.open(sample_bytes)
    box = pdf.model(2).of("image")[0].bbox
    pdf.redact(page=2, x=box[0], y=box[1], width=60, height=box[3] - box[1])
    again = reopen(pdf)
    item = again.extract_images(pages=2)[0]
    image = Image.open(io.BytesIO(item["data"])).convert("RGB")
    assert image.getpixel((5, 50)) == (0, 0, 0) and image.getpixel((190, 50)) != (0, 0, 0)


def test_redaction_warns_about_copies_and_removes_links(pdf):
    pdf.set_metadata(title="Costs fell in every region")
    report = pdf.redact("Costs fell")
    assert report["still_present_in"] == ["metadata 'title'"] and report["annotations"] == 1
    assert not reopen(pdf).model(0).of("link")


# ----------------------------------------------------------------- images

@pytest.mark.parametrize("name", ["photo.png", "photo.jpg", "photo.webp", "logo.png", "logo.svg"])
def test_insert_image_formats(pdf, files, name):
    pdf.page(3).add_image(files / name, x=80, y=200, width=250, height=180, fit="contain")
    model = reopen(pdf).model(3)
    if name.endswith(".svg"):
        assert len(model.of("vector")) == 3 and not model.of("image")
        assert {"#0b4f6c", "#ffd700"} <= {e.data.get("fill") for e in model.of("vector")}
        return
    image = model.of("image")[0]
    w, h = image.bbox[2] - image.bbox[0], image.bbox[3] - image.bbox[1]
    assert w / h == pytest.approx(2, abs=0.02) and w == pytest.approx(250, abs=0.5)
    assert image.bbox[0] >= 79.9 and image.bbox[1] >= 199.9 and image.bbox[3] <= 380.1
    assert image.data["has_alpha"] == (name == "logo.png")


def test_image_fit_crop_rotation_and_units(pdf, files):
    pdf.page(3).add_image(files / "photo.png", x="20mm", y="1in", width="50%", height=100, fit="stretch")
    box = pdf.model(3).of("image")[0].bbox
    assert [round(v) for v in box] == [57, 72, 363, 172]
    pdf.page(3).add_image(files / "photo.png", x=100, y=300, width=100, crop=[0.5, 0, 0, 0])
    cropped = pdf.model(3).of("image")[1]
    clip = cropped.records[0].clip
    assert clip[2] - clip[0] == pytest.approx(100, abs=0.5) and clip[3] - clip[1] == pytest.approx(100, abs=0.5)
    pdf.page(3).add_image(files / "photo.png", position="center", width=100, rotation=45)
    assert pdf.model(3).of("image")[2].data["rotation"] == 45
    with pytest.raises(SpecError, match="crop must be"):
        pdf.page(3).add_image(files / "photo.png", crop=5)


def test_replace_move_and_remove_image(pdf, files):
    before = pdf.model(2).of("image")[0]
    pdf.replace_image(before.id, files / "photo.png")
    pdf = reopen(pdf)
    image = pdf.model(2).of("image")[0]
    assert image.bbox == pytest.approx(before.bbox, abs=0.5) and image.data["encoding"] != ["DCTDecode"]
    pdf.update_image(image.id, x=20, y=30, width=100)
    pdf = reopen(pdf)
    image = pdf.model(2).of("image")[0]
    assert [round(v) for v in image.bbox] == [20, 30, 120, 80]
    pdf.update_image(image.id, rotation=90)
    assert pdf.model(2).of("image")[0].data["rotation"] == 90
    pdf.remove(pdf.model(2).of("image")[0].id)
    data = pdf.to_bytes()
    assert not PDF.open(data).model(2).of("image") and "Page with a picture" in PDF.open(data).text(2)
    assert b"/Subtype /Image" not in data and b"/Subtype/Image" not in data


def test_remove_any_element(pdf):
    ids = {e.type: e.id for e in pdf.model(0).elements}
    for kind in ("link", "vector"):
        pdf.remove(ids[kind])
    pdf.remove("text_001")
    model = reopen(pdf).model(0)
    assert not model.of("link") and len(model.of("vector")) == 1 and "Annual" not in reopen(pdf).text(0)
    with pytest.raises(SpecError, match="not an image"):
        pdf.replace_image("text_002", picture())


def test_edit_inside_a_shared_form_only_changes_one_page():
    buffer = io.BytesIO()
    c = Canvas(buffer, pagesize=(400, 400))
    c.beginForm("letterhead")
    c.drawString(20, 370, "ACME Limited")
    c.endForm()
    for _ in range(2):
        c.doForm("letterhead")
        c.showPage()
    c.save()
    pdf = PDF.open(buffer.getvalue())
    pdf.remove("text_001")
    again = reopen(pdf)
    assert "ACME" not in again.text(0) and "ACME Limited" in again.text(1)


def test_extract_images(pdf, tmp_path):
    out = pdf.extract_images(tmp_path / "img")
    assert len(out) == 1 and out[0]["format"] == "jpg"
    assert Image.open(out[0]["file"]).size == (200, 100)


# ----------------------------------------------- shapes, repeated items

def test_shapes_panels_and_layers(pdf):
    pdf.add_line(50, 50, 200, 50, 3).add_rectangle(50, 80, 100, 40, 3, fill="#00ff00").add_circle(50, 150, 30, 3, stroke="navy")
    pdf.add_shape("arrow", 3, x=50, y=250, x2=150, y2=300).add_divider(320, 3).add_border(3).add_panel(40, 80, 300, 60, 0)
    model = reopen(pdf).model(3)
    shapes = [e.data["shape"] for e in model.of("vector")]
    assert shapes.count("line") >= 2 and "ellipse" in shapes and "rectangle" in shapes
    panel = next(e for e in reopen(pdf).model(0).of("vector") if e.data.get("fill") == "#eef2fb")
    assert panel.order < find(reopen(pdf), "Annual Report").order  # behind the text


def test_watermark_numbers_header_footer(pdf):
    pdf.add_watermark("DRAFT").add_page_numbers("bottom_center", "{page} of {total}").add_header("Top {title}", skip_first=True).add_footer("Foot", pages=[1])
    again = reopen(pdf)
    for i in range(4):
        assert "DRAFT" in again.text(i) and f"{i + 1} of 4" in again.text(i)
    assert "Top Sample Document" not in again.text(0) and "Top Sample Document" in again.text(1)
    assert ["Foot" in again.text(i) for i in range(4)] == [False, True, False, False]


def test_whitespace_suggestions_are_really_empty(pdf, files):
    from glyphpress.utils import intersect

    for index in range(4):
        spaces = pdf.page(index).find_empty_spaces(min_width=80, min_height=40)
        assert spaces and spaces == sorted(spaces, key=lambda s: -s["width"] * s["height"])
        for space in spaces:
            for e in pdf.model(index).of("text", "image", "vector"):
                for box in [line.bbox for line in e.block.lines] if e.block else [e.bbox]:
                    assert intersect(space["bbox"], box) is None, (index, e.id)
    best = pdf.page(0).find_empty_spaces()[0]
    pdf.page(0).add_image(files / "photo.png", x=best["x"], y=best["y"], width=best["width"], height=best["height"])
    assert "covers" not in pdf.log[-1]
    pdf.page(0).add_image(files / "photo.png", x=60, y=60, width=200)
    assert "text_001" in pdf.log[-1]["covers"]


# ------------------------------------------------------------------ pages

def titles(pdf):
    return [(pdf.text(i).split("\n")[0][:8] or "-") for i in range(len(pdf))]


def test_page_operations(pdf):
    a, b, c, d = titles(pdf)
    pdf.reorder_pages([2, 0, 1, 3])
    assert titles(reopen(pdf)) == [c, a, b, d]
    pdf.move_page(0, 3).delete_page(2).duplicate_page(0).insert_page(1, size="A5")
    again = reopen(pdf)
    assert titles(again) == [a, "-", a, b, c] and round(again.page(1).width) == 420
    pdf.add_text("only here", page=0, position="center")
    again = reopen(pdf)
    assert "only here" in again.text(0) and "only here" not in again.text(2)  # the copy is independent
    with pytest.raises(EditError, match="cannot delete all"):
        pdf.delete_page("all")
    with pytest.raises(SpecError, match="exactly once"):
        pdf.reorder_pages([0, 0, 1])


def test_bookmarks_follow_page_changes(pdf):
    pdf.move_page(0, 2)
    assert [(b["title"], b["page_index"]) for b in reopen(pdf).bookmarks()] == [("First page", 2), ("Second page", 0)]
    pdf.delete_page(0).add_bookmark("End", 2)
    assert [(b["title"], b["page_index"]) for b in reopen(pdf).bookmarks()] == [("First page", 1), ("End", 2)]


def test_page_handles_follow_their_page(pdf):
    page = pdf.page(0)
    pdf.move_page(0, 3)
    assert page.index == 3 and "Annual Report" in page.text()
    pdf.delete_page(3)
    with pytest.raises(ElementNotFoundError, match="no longer part"):
        page.text()


def test_resize_keeps_everything_in_view(pdf):
    pdf.resize_page("all", "A5")
    again = reopen(pdf)
    assert (round(again.page(0).width), round(again.page(0).height)) == (420, 595)
    scale = min(419.53 / 612, 595.28 / 792)
    assert find(again, "Annual Report").data["font_size"] == pytest.approx(28 * scale, abs=0.1)
    link, text = again.model(0).of("link")[0].bbox, find(again, "Costs fell").block.lines[-1].bbox
    assert abs(link[1] - text[1]) < 4 and not again.find_issues()


def test_merge_split_extract_insert(pdf, sample_path, tmp_path, form_bytes):
    merged = PDF.merge([sample_path, form_bytes, pdf])
    assert merged.page_count == 9 and {f["name"] for f in reopen(merged).form_fields()} >= {"full_name", "agree"}
    assert [b["page_index"] for b in reopen(merged).bookmarks()] == [0, 1, 5, 6]
    parts = merged.split(every=4)
    assert [p.page_count for p in parts] == [4, 4, 1]
    paths = PDF.open(sample_path).split(ranges=["0-1", [3]], output_dir=tmp_path / "parts")
    assert [PDF.open(p).page_count for p in paths] == [2, 1] and paths[0].endswith("sample_001.pdf")
    assert "Month" in pdf.extract_pages([1]).text() and pdf.page_count == 4
    pdf.insert_pdf(sample_path, at=1, pages=[2])
    assert "picture" in reopen(pdf).text(1) and pdf.page_count == 5


def test_page_selection(pdf):
    assert pdf.select_pages("odd") == [0, 2] and pdf.select_pages("1-3") == [1, 2, 3] and pdf.select_pages("0,2") == [0, 2]
    assert pdf.select_pages("last") == [3] and pdf.select_pages(-1) == [3] and pdf.select_pages([0, -1]) == [0, 3]


def test_letterhead_overlay(pdf, tmp_path):
    letterhead = Document(footer=False, header=False).add_heading("Letterhead").save(tmp_path / "l.pdf")
    pdf.overlay_pdf(letterhead, page=[3])
    assert "Letterhead" in reopen(pdf).text(3)


# --------------------------------------------------- properties and links

def test_metadata_links_and_notes(pdf):
    pdf.set_metadata(title="New", author="Ann", keywords=["x", "y"], project="Apollo")
    pdf.add_link("https://glyph.example", text="Annual Report").add_link(target_page=2, element="text_002").add_note("Look here", position="top_right", author="Ann")
    again = reopen(pdf)
    meta = again.metadata
    assert (meta["title"], meta["author"], meta["keywords"], meta["project"]) == ("New", "Ann", "x, y", "Apollo")
    links = [e.data for e in again.model(0).of("link")]
    assert any(d.get("url") == "https://glyph.example" for d in links) and any(d.get("target_page_index") == 2 for d in links)
    assert again.model(0).of("annotation")[0].data == {**again.model(0).of("annotation")[0].data, "contents": "Look here", "author": "Ann"}
    with pytest.raises(SpecError, match="either url or target_page"):
        pdf.add_link(text="x")


# ------------------------------------------------------------------ forms

def test_fill_and_flatten_form(form_bytes):
    pdf = PDF.open(form_bytes)
    pdf.fill_form({"full_name": "Asha Rao", "agree": True, "country": "Kenya", "plan": "pro"})
    values = {f["name"]: f["value"] for f in reopen(pdf).form_fields()}
    assert values == {"full_name": "Asha Rao", "agree": "Yes", "country": "Kenya", "plan": "pro"}
    pdf.flatten_form()
    flat = reopen(pdf)
    assert flat.form_fields() == [] and "Asha Rao" in flat.text()


def test_form_errors(form_bytes, pdf):
    form = PDF.open(form_bytes)
    with pytest.raises(ElementNotFoundError, match="Did you mean 'full_name'"):
        form.fill_form({"fullname": "x"})
    with pytest.raises(SpecError, match="has no option 'Peru'"):
        form.fill_form({"country": "Peru"})
    with pytest.raises(SpecError, match="no form fields"):
        pdf.fill_form({"a": 1})


# --------------------------------------------------------------- security

def test_password_protection(pdf, tmp_path):
    pytest.importorskip("cryptography")
    path = pdf.protect("open-me", owner_password="boss", allow_changes=False).save(tmp_path / "locked.pdf")
    with pytest.raises(PasswordError, match="Pass password="):
        PDF.open(path)
    with pytest.raises(PasswordError, match="password is wrong"):
        PDF.open(path, password="nope")
    reader = PDF.open(path, password="open-me")
    assert "Annual Report" in reader.text() and reader.encrypted
    with pytest.raises(PasswordError, match="does not allow changes"):
        reader.add_text("x")
    owner = PDF.open(path, password="boss").add_text("By the owner", position="center")
    assert "By the owner" in PDF.open(owner.to_bytes(), password="boss").text()
    assert PDF.open(owner.unprotect().to_bytes()).encrypted is False


def test_edited_encrypted_files_stay_encrypted(pdf):
    pytest.importorskip("cryptography")
    data = pdf.protect("pw").to_bytes()
    again = PDF.open(data, password="pw").add_text("x", position="center").to_bytes()
    with pytest.raises(PasswordError):
        PDF.open(again)
    assert "Annual" in PDF.open(again, password="pw").text()


def test_restrictions_need_an_owner_password(pdf):
    with pytest.raises(SpecError, match="need an owner_password"):
        pdf.protect("pw", allow_copying=False)


# ------------------------------------------------- JSON, undo, saving

def test_json_editing(sample_path, files, tmp_path):
    pdf = PDF.open(sample_path)
    log = pdf.edit([
        {"action": "add_image", "page": 0, "file": str(files / "logo.png"), "position": "top_right"},
        {"action": "add_watermark", "text": "CONFIDENTIAL"},
        {"action": "add_page_numbers", "position": "bottom_center"},
    ])
    assert [s["action"] for s in log] == ["add_image", "add_watermark", "add_page_numbers"] and log[0]["bbox"][2] == pytest.approx(576, abs=0.5)
    again = PDF.open(pdf.save(tmp_path / "edited.pdf"))
    assert again.model(0).of("image") and "CONFIDENTIAL" in again.text(3)


def test_json_editing_is_all_or_nothing(pdf):
    before = pdf.to_json("full").dumps()
    with pytest.raises(EditError, match=r"Step 1 \(remove\) failed: No element 'text_777'.*No changes were kept"):
        pdf.edit([{"action": "add_text", "text": "Half done"}, {"action": "remove", "element": "text_777"}])
    assert pdf.to_json("full").dumps() == before and pdf.log == []


@pytest.mark.parametrize(("steps", "message"), [
    ([{"action": "add_txt", "text": "x"}], "Step 0: unknown action 'add_txt'. Did you mean 'add_text'"), ([{"text": "x"}], "needs an \"action\""),
    ([{"action": "add_text"}], "missing required parameter 'text'"), ([{"action": "add_text", "text": "x", "positon": "center"}], "Did you mean 'position'"),
    ([{"action": "add_text", "text": "x", "position": "upper"}], "Unknown position 'upper'"), ([{"action": "rotate_page", "angle": "a lot"}], "'angle' must be a number"),
    ("[{]", "not valid JSON"), ([{"action": "add_shape", "kind": "blob"}], "Valid values: arrow, circle"),
])
def test_json_errors_are_specific(pdf, steps, message):
    with pytest.raises(SpecError) as caught:
        pdf.edit(steps)
    assert message in str(caught.value)


def test_json_aliases_strings_and_dry_run(pdf):
    steps = pdf.edit(json.dumps([{"action": "watermark", "text": "A", "page": 1}, {"action": "add_line", "x": 1, "y": 1, "x2": 50, "y2": 50}]), dry_run=True)
    assert steps[0]["action"] == "add_watermark" and steps[0]["pages"] == 1 and steps[1]["kind"] == "line" and pdf.log == []


def test_every_action_maps_to_a_method():
    import inspect as py

    from glyphpress.validation.actions import ACTIONS

    for name, (_, params) in ACTIONS.items():
        signature = py.signature(getattr(PDF, name))
        names = set(signature.parameters)
        flexible = any(p.kind is p.VAR_KEYWORD for p in signature.parameters.values())
        missing = set(params) - names
        assert flexible or not missing, (name, missing)


def test_undo_and_redo(pdf):
    states = [pdf.text(3)]
    for word in ("one", "two", "three"):
        pdf.page(3).add_text(word, x=50, y=50 + 30 * len(states))
        states.append(pdf.text(3))
    pdf.undo()
    assert pdf.text(3) == states[2]
    pdf.undo(2)
    assert pdf.text(3) == states[0]
    pdf.redo()
    assert pdf.text(3) == states[1]
    pdf.edit([{"action": "delete_page", "page": 0}, {"action": "delete_page", "page": 0}])
    assert pdf.page_count == 2 and pdf.undo().page_count == 4
    with pytest.raises(EditError, match="nothing to undo"):
        pdf.undo(5)


def test_undo_does_not_need_the_files_again(pdf, tmp_path):
    path = tmp_path / "temp.png"
    path.write_bytes(picture())
    pdf.page(3).add_image(path, position="center").add_text("later", position="top_left")
    path.unlink()
    pdf.undo()
    assert pdf.model(3).of("image") and "later" not in pdf.text(3)


def test_failed_edit_leaves_the_document_alone(pdf):
    before = pdf.to_json("full").dumps()
    with pytest.raises(SpecError):
        pdf.page(0).add_image("missing.png")
    assert pdf.to_json("full").dumps() == before


def test_saving_never_overwrites_the_original(sample_path, sample_bytes):
    pdf = PDF.open(sample_path).add_text("x")
    with pytest.raises(EditError, match="overwrite=True"):
        pdf.save(sample_path)
    assert sample_path.read_bytes() == sample_bytes
    assert pdf.save().endswith("sample_edited.pdf")
    pdf.save(sample_path, overwrite=True)
    assert "x" in PDF.open(sample_path).text(0)


def test_generate_reopen_edit_save(tmp_path, files):
    doc = Document(template="modern").add_heading("Product Report", level=1).add_paragraph("Product performance overview.")
    path = doc.save(tmp_path / "report.pdf")
    pdf = PDF.open(path)
    pdf.page(0).add_image(files / "logo.png", position="top_right", width=100)
    final = PDF.open(pdf.save(tmp_path / "final.pdf"))
    assert "Product Report" in final.text() and final.model(0).of("image")


def test_new_document_and_command_line(tmp_path, sample_path, capsys):
    from glyphpress.cli import run

    assert "Hello" in PDF.new("Letter").add_text("Hello").text()
    (tmp_path / "spec.json").write_text('{"title": "T", "blocks": ["Hi there"]}')
    run(["create", str(tmp_path / "spec.json"), "-o", str(tmp_path / "a.pdf")])
    run(["edit", str(tmp_path / "a.pdf"), '[{"action": "add_text", "text": "CLI"}]', "-o", str(tmp_path / "b.pdf")])
    run(["merge", str(tmp_path / "b.pdf"), str(sample_path), "-o", str(tmp_path / "c.pdf")])
    capsys.readouterr()
    run(["inspect", str(tmp_path / "c.pdf")])
    report = json.loads(capsys.readouterr().out)
    assert report["page_count"] == 5 and any(e.get("text") == "CLI" for e in report["pages"][0]["elements"])
    run(["help", "document"])
    assert "add_text" not in capsys.readouterr().out


def test_ocr_refuses_ordinary_text(pdf):
    with pytest.raises(UnsupportedError, match="already has extractable text"):
        pdf.ocr_page(0)


# ------------------------------------------------- damaged and odd files

def _raw_page(content: bytes, size=(300, 300), fonts: bool = True) -> PDF:
    from pypdf import PdfWriter
    from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

    writer = PdfWriter()
    page = writer.add_blank_page(*size)
    stream = DecodedStreamObject()
    stream.set_data(content)
    page[NameObject("/Contents")] = writer._add_object(stream)
    helvetica = DictionaryObject({NameObject("/Type"): NameObject("/Font"), NameObject("/Subtype"): NameObject("/Type1"), NameObject("/BaseFont"): NameObject("/Helvetica")})
    page[NameObject("/Resources")] = DictionaryObject({NameObject("/Font"): DictionaryObject({NameObject("/F1"): helvetica} if fonts else {})})
    buffer = io.BytesIO()
    writer.write(buffer)
    return PDF.open(buffer.getvalue())


def test_redaction_refuses_pages_it_cannot_read_completely():
    """A black box over text that is still in the file would be worse than an error."""
    missing_font = _raw_page(b"BT /F9 12 Tf 50 200 Td (secret) Tj ET", fonts=False)
    damaged = _raw_page(b"BT /F1 12 Tf 50 200 Td (visible) Tj ET [ (secret) ) TJ")
    for pdf in (missing_font, damaged):
        if not (pdf.model(0).run.incomplete or pdf.model(0).run.unlocated):
            continue
        before = pdf.to_bytes()
        with pytest.raises(UnsupportedError, match="could leave hidden text behind"):
            pdf.redact(page=0, x=0, y=0, width=300, height=300)
        assert pdf.to_bytes() == before
    assert missing_font.model(0).run.unlocated


def test_damaged_pages_can_still_be_stamped_but_not_rewritten(monkeypatch):
    pdf = _raw_page(b"BT /F1 12 Tf 50 200 Td (visible) Tj ET")
    pdf.model(0).run.incomplete.add(())
    with pytest.raises(UnsupportedError, match="could lose parts of the page"):
        pdf.remove("text_001")
    pdf.add_text("Stamp", position="top_right")
    assert "visible" in reopen(pdf).text() and "Stamp" in reopen(pdf).text()


def test_unbalanced_graphics_state_does_not_affect_new_content():
    pdf = _raw_page(b"q 0.1 0 0 0.1 100 100 cm BT /F1 12 Tf (tiny) Tj ET")  # q without Q
    pdf.page(0).add_text("Normal", x=50, y=50, size=12)
    element = find(reopen(pdf), "Normal")
    assert element.data["font_size"] == 12 and element.bbox[0] == pytest.approx(50, abs=0.5)


def test_tiny_pages_get_smaller_margins():
    pdf = _raw_page(b"", size=(60, 40)).add_text("Hi", position="top_right", size=8)
    box = find(pdf, "Hi").bbox
    assert 0 <= box[0] and box[2] <= 60


def test_right_to_left_text_is_read_in_logical_order():
    import glyphpress
    from glyphpress.inspector.structure import _logical

    class G:
        def __init__(self, text):
            self.text = text

    word = lambda t: [(G(c), None) for c in t]  # noqa: E731
    # visual order on paper, left to right: "?" + reversed letters ... the reader starts at the right
    visual = [word("?\u05dd\u05dc\u05d5\u05e2"), word("42"), word("ABC"), word("\u05dd\u05d5\u05dc\u05e9")]
    out = ["".join(g.text for g, _ in w) for w in _logical(visual)]
    assert out == ["\u05e9\u05dc\u05d5\u05dd", "42", "ABC", "\u05e2\u05d5\u05dc\u05dd?"]
    assert glyphpress.__version__


def test_changed_files_are_read_again_but_undo_keeps_the_old_version(pdf, tmp_path):
    path = tmp_path / "logo.png"
    path.write_bytes(picture((100, 50)))
    pdf.page(3).add_image(path, x=0, y=0, width=100)
    path.write_bytes(picture((100, 100)))
    pdf.page(3).add_image(path, x=0, y=200, width=100)
    heights = lambda: [round(e.bbox[3] - e.bbox[1]) for e in pdf.model(3).of("image")]  # noqa: E731
    assert heights() == [50, 100]
    path.unlink()
    pdf.add_text("x", position="center").undo()
    assert heights() == [50, 100]
    pdf.undo()
    assert heights() == [50]
    pdf.redo()
    assert heights() == [50, 100]


def test_inserted_documents_are_frozen_at_insertion(pdf, sample_path):
    other = PDF.new().add_text("Original", position="center")
    pdf.insert_pdf(other).add_text("later", page=0)
    other.add_text("Changed afterwards", position="top_left")
    pdf.undo()
    assert "Original" in pdf.text(-1) and "Changed" not in pdf.text(-1)
