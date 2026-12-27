"""SVG conversion, optional OCR, and a few selected visual checks."""

from __future__ import annotations

import io

import pytest
from PIL import Image, ImageChops

from glyphpress import PDF, Document, MissingDependencyError, SpecError
from glyphpress.assets.svg import SVG, parse_transform, path_segments
from glyphpress.ocr import available_engines

from .conftest import picture, rendered


def close(pixel, color, tolerance=40):
    return all(abs(a - b) <= tolerance for a, b in zip(pixel, color))


def svg_page(markup: str) -> PDF:
    """A 200 x 200 page filled by one SVG drawing."""
    return PDF.new([200, 200]).add_image(markup, x=0, y=0, width=200, height=200, fit="stretch")


# -------------------------------------------------------------------- SVG

def test_svg_path_commands():
    segments = path_segments("M10 10h20v20H10z m5 5 l5 0 q5 5 10 0 t10 0 c1 1 2 2 3 3 s1 1 2 2 a5 5 0 0 1 5 5")
    assert segments[:5] == [("M", 10, 10), ("L", 30, 10), ("L", 30, 30), ("L", 10, 30), ("Z",)] and segments[5] == ("M", 15, 15)
    assert [s[0] for s in segments].count("C") == 5 and segments[-1][-2:] == pytest.approx((50, 25))
    packed, spaced = path_segments("M0 0a5 5 0 0110 0"), path_segments("M0 0 a5 5 0 0 1 10 0")
    assert packed == spaced and packed[-1][-2:] == pytest.approx((10, 0))


def test_svg_transforms_and_size():
    m = parse_transform("translate(10 20) scale(2)")
    assert (m[0] * 3 + m[4], m[3] * 4 + m[5]) == (16, 28)
    assert SVG('<svg xmlns="http://www.w3.org/2000/svg" width="96" height="48"/>').width == 72


def test_svg_shapes_become_vectors_not_images():
    pdf = svg_page('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10"><style>.r{fill:#ff0000}</style><defs><g id="d"><rect class="r" width="4" height="4"/></g></defs>'
                   '<use href="#d" x="5" y="5"/><g transform="translate(1 1)" fill="rgb(0,0,255)"><circle cx="1" cy="1" r="1"/></g><text x="1" y="9" font-size="2">Hey</text></svg>')
    model = pdf.model(0)
    assert not model.of("image") and "Hey" in pdf.text()
    boxes = {e.data["fill"]: [round(v) for v in e.bbox] for e in model.of("vector")}
    assert boxes["#ff0000"] == [100, 100, 180, 180] and boxes["#0000ff"] == [20, 20, 60, 60]


def test_svg_errors():
    with pytest.raises(SpecError, match="not valid XML"):
        SVG("<svg><g></svg>")
    with pytest.raises(SpecError, match="entity"):
        SVG('<!DOCTYPE s [<!ENTITY a "b">]><svg/>')


def test_svg_rendering_colours_gradient_and_clip():
    markup = ('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100"><defs><linearGradient id="g"><stop offset="0" stop-color="#ff0000"/><stop offset="1" stop-color="#0000ff"/></linearGradient>'
              '<clipPath id="c"><rect x="0" y="50" width="50" height="50"/></clipPath></defs><rect width="100" height="50" fill="url(#g)"/><rect y="50" width="100" height="50" fill="#00aa00" clip-path="url(#c)"/></svg>')
    image = rendered(svg_page(markup))
    assert close(image.getpixel((8, 40)), (245, 0, 10)) and close(image.getpixel((190, 40)), (10, 0, 245))
    assert close(image.getpixel((50, 150)), (0, 170, 0)) and close(image.getpixel((150, 150)), (255, 255, 255))


# -------------------------------------------------------------------- OCR

def test_ocr_reads_a_scan_and_adds_a_text_layer(scan_bytes):
    if not available_engines():
        pytest.skip("no OCR engine installed")
    pdf = PDF.open(scan_bytes)
    result = pdf.ocr_page(0)
    assert result["source"] == "ocr" and "4821" in result["text"] and "green tea" in result["text"].lower()
    line = next(r for r in result["lines"] if "4821" in r["text"])
    # drawn at (120, 200) px on a 1240 px wide page of 595 pt
    assert abs(line["bbox"][0] - 57.6) < 6 and 90 < line["bbox"][1] < 112
    assert pdf.page(0).kind == "scanned"  # reading does not change the file
    pdf.add_ocr_layer(results=[result])
    again = PDF.open(pdf.to_bytes())
    assert again.page(0).kind == "scanned_with_text_layer" and "4821" in again.text()
    box = again.search("4821")[0]["bbox"]
    assert line["bbox"][0] < box[0] and abs(box[2] - line["bbox"][2]) < 12


def test_ocr_reports_missing_engines(scan_bytes, monkeypatch):
    import glyphpress.ocr as ocr

    monkeypatch.setattr(ocr, "available_engines", lambda: [])
    with pytest.raises(MissingDependencyError, match=r"glyphpress\[ocr\]"):
        PDF.open(scan_bytes).ocr_page(0)


# ----------------------------------------------------------------- visual

def test_render_only_selected_pages(pdf, tmp_path):
    pytest.importorskip("pypdfium2")
    paths = pdf.render_pages([0, 2], output_dir=tmp_path / "p", dpi=50)
    assert [p.rsplit("_", 1)[1] for p in paths] == ["000.png", "002.png"] and Image.open(paths[0]).size == (425, 550)
    with pytest.raises(SpecError, match="would render 4 pages"):
        pdf.render_pages("all", output_dir=tmp_path / "q", max_pages=3)
    assert not (tmp_path / "q").exists()


def test_edits_change_only_their_own_area(pdf):
    before = rendered(pdf)
    pdf.page(0).add_rectangle(400, 600, 80, 50, fill="#0000ff")
    box = ImageChops.difference(before, rendered(pdf)).getbbox()
    assert box is not None and 399 <= box[0] and 599 <= box[1] and box[2] <= 481 and box[3] <= 651
    assert close(rendered(pdf).getpixel((440, 625)), (0, 0, 255))


def test_redaction_and_highlight_look_right(pdf):
    word = pdf.search("twelve")[0]["bbox"]
    mark = pdf.search("Costs")[0]["bbox"]
    pdf.redact("twelve")
    pdf.highlight("Costs")
    image = rendered(pdf, dpi=144)
    middle = lambda b: (int(b[0] + b[2]), int(b[1] + b[3]))  # noqa: E731 - pixel centre at 144 dpi
    assert close(image.getpixel(middle(word)), (0, 0, 0))
    corner = image.getpixel((int(mark[0] * 2) + 1, int(mark[1] * 2) + 3))
    assert close(corner, (255, 224, 102), 30)


def test_removed_image_leaves_white_paper(pdf):
    assert not close(rendered(pdf, 2).getpixel((250, 320)), (255, 255, 255))
    pdf.remove(pdf.model(2).of("image")[0].id)
    assert close(rendered(pdf, 2).getpixel((250, 320)), (255, 255, 255))


def test_image_orientation_on_rotated_page(sample_bytes):
    """The blue half of the test picture must stay on the reader's left."""
    for angle in (0, 90, 180, 270):
        pdf = PDF.open(sample_bytes).rotate_page(3, angle)
        pdf.page(3).add_image(picture(), x=100, y=100, width=200, height=100)
        image = rendered(pdf, 3)
        assert close(image.getpixel((150, 150)), (20, 60, 160)) and close(image.getpixel((280, 150)), (200, 30, 30)), angle


def test_exif_rotation_is_applied():
    image = Image.new("RGB", (100, 50), (255, 0, 0))
    exif = image.getexif()
    exif[0x0112] = 6
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", exif=exif)
    pdf = PDF.new().add_image(buffer.getvalue(), x=0, y=0, width=50)
    box = pdf.model(0).of("image")[0].bbox
    assert box[3] - box[1] == pytest.approx(100, abs=1)


@pytest.mark.parametrize("name", ["executive", "magazine", "portfolio"])
def test_covers_are_painted_edge_to_edge(name):
    image = rendered(Document(title="Cover", template=name).add_cover().to_pdf())
    assert not close(image.getpixel((3, 3)), (255, 255, 255)) and len(image.getcolors(1 << 24)) > 20
