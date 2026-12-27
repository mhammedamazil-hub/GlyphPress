"""Shared fixtures. Source PDFs are made with plain ReportLab, not GlyphPress."""

from __future__ import annotations

import io

import pytest
from PIL import Image, ImageDraw
from reportlab.lib.colors import HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen.canvas import Canvas

from glyphpress import PDF

LETTER = (612, 792)
SVG = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 50"><rect width="100" height="50" rx="8" fill="#0b4f6c"/><circle cx="25" cy="25" r="15" fill="gold"/><path d="M50 10h40v30H50z" fill="none" stroke="white" stroke-width="3"/></svg>'


def picture(size=(200, 100), color=(200, 30, 30), mode="RGB", fmt="PNG") -> bytes:
    image = Image.new(mode, size, color if mode != "RGBA" else (*color, 0))
    draw = ImageDraw.Draw(image)
    draw.rectangle((10, 10, size[0] // 2, size[1] - 10), fill=(20, 60, 160) if mode != "RGBA" else (20, 60, 160, 255))
    buffer = io.BytesIO()
    image.save(buffer, fmt)
    return buffer.getvalue()


@pytest.fixture(scope="session")
def files(tmp_path_factory):
    folder = tmp_path_factory.mktemp("files")
    (folder / "photo.jpg").write_bytes(picture(fmt="JPEG"))
    (folder / "photo.png").write_bytes(picture())
    (folder / "photo.webp").write_bytes(picture(fmt="WEBP"))
    (folder / "logo.png").write_bytes(picture((120, 60), mode="RGBA"))
    (folder / "logo.svg").write_text(SVG)
    return folder


def make_sample(photo: bytes) -> bytes:
    """Four Letter pages: text and shapes, a table, an image, an empty page."""
    buffer = io.BytesIO()
    c = Canvas(buffer, pagesize=LETTER)
    c.setTitle("Sample Document")
    c.setAuthor("Tester")
    c.setFont("Helvetica-Bold", 28)
    c.drawString(60, 700, "Annual Report")
    c.setFont("Times-Roman", 12)
    c.setFillColor(HexColor("#336699"))
    c.drawString(60, 660, "Revenue increased by twelve percent this year.")
    c.drawString(60, 644, "Costs fell in every region.")
    c.setFillColor(HexColor("#ff0000"))
    c.rect(60, 500, 120, 60, stroke=0, fill=1)
    c.setStrokeColor(HexColor("#00aa00"))
    c.line(60, 480, 300, 480)
    c.linkURL("https://example.com/", (60, 640, 200, 656))
    c.bookmarkPage("one")
    c.addOutlineEntry("First page", "one", 0)
    c.showPage()
    c.setFont("Helvetica", 10)
    for r, row in enumerate([("Month", "Sales", "Growth"), ("January", "100", "4%"), ("February", "120", "20%"), ("March", "90", "-25%")]):
        for x, value in zip((60, 200, 300), row):
            c.drawString(x, 700 - r * 22, value)
    c.bookmarkPage("two")
    c.addOutlineEntry("Second page", "two", 0)
    c.showPage()
    c.setFont("Helvetica", 12)
    c.drawString(60, 740, "Page with a picture")
    c.drawImage(ImageReader(io.BytesIO(photo)), 100, 400, 300, 150)
    c.showPage()
    c.showPage()
    c.save()
    return buffer.getvalue()


@pytest.fixture(scope="session")
def sample_bytes() -> bytes:
    return make_sample(picture(fmt="JPEG"))


@pytest.fixture
def pdf(sample_bytes) -> PDF:
    return PDF.open(sample_bytes)


@pytest.fixture
def sample_path(sample_bytes, tmp_path):
    path = tmp_path / "sample.pdf"
    path.write_bytes(sample_bytes)
    return path


@pytest.fixture(scope="session")
def form_bytes() -> bytes:
    buffer = io.BytesIO()
    c = Canvas(buffer, pagesize=LETTER)
    c.drawString(60, 740, "Registration")
    form = c.acroForm
    form.textfield(name="full_name", x=60, y=690, width=200, height=20, borderWidth=1)
    form.checkbox(name="agree", x=60, y=650, size=16)
    form.choice(name="country", x=60, y=610, width=120, height=20, options=["India", "Kenya", "Japan"], value="India")
    form.radio(name="plan", value="basic", x=60, y=570, selected=True)
    form.radio(name="plan", value="pro", x=100, y=570, selected=False)
    c.save()
    return buffer.getvalue()


@pytest.fixture(scope="session")
def scan_bytes() -> bytes:
    """A page that is one big picture of text."""
    from PIL import ImageFont
    from glyphpress.typography.fonts import FONT_DIR

    image = Image.new("RGB", (1240, 1754), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.truetype(str(FONT_DIR / "Inter-Regular.ttf"), 52)
    draw.text((120, 200), "Delivery note 4821", fill="black", font=font)
    draw.text((120, 320), "Forty boxes of green tea", fill="black", font=font)
    buffer = io.BytesIO()
    c = Canvas(buffer, pagesize=(595.28, 841.89))
    c.drawImage(ImageReader(image), 0, 0, 595.28, 841.89)
    c.save()
    return buffer.getvalue()


def rendered(pdf: PDF, page: int = 0, dpi: int = 72):
    """Render for selected visual checks; skips when PDFium is missing."""
    pytest.importorskip("pypdfium2")
    return pdf.render_page(page, dpi=dpi)
