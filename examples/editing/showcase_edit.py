"""Showcase B: inspect and edit a PDF that GlyphPress did not create.

    python examples/editing/showcase_edit.py

The starting file, examples/assets/sample_handbook.pdf, is a plain ReportLab
document with standard fonts. The script inspects it, exports its structure as
JSON and applies edits. Nothing is rendered at any point.
"""

import json
from pathlib import Path

from glyphpress import PDF

HERE = Path(__file__).resolve().parents[1]
ASSETS, OUTPUT = HERE / "assets", HERE / "output"
SAMPLE = ASSETS / "sample_handbook.pdf"


def make_sample(path: Path = SAMPLE) -> Path:
    """Create the starting document with ReportLab only."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen.canvas import Canvas

    c = Canvas(str(path), pagesize=A4)
    c.setTitle("Staff Handbook")
    width, height = A4
    pages = [
        ("Staff Handbook", ["Welcome to Meridian Tea Company.", "", "This handbook explains how we work, who to ask and what to expect.", "Read it in your first week. Questions go to Priya Nair, ext. 4417."]),
        ("Working hours", ["The packing hall runs from 7:00 to 15:30 on weekdays.", "The office opens at 9:00. Lunch is from 13:00 to 13:45.", "", "Tell your team lead before 8:00 if you cannot come in."]),
        ("Safety", ["Wear closed shoes and a hair net in the packing hall.", "Emergency exits are marked in green. Never block them.", "", "Report every injury, however small, on the same day."]),
        ("Leave policy", ["You have 24 days of paid leave each year.", "Up to 6 unused days move to the next year.", "", "Ask for long leave at least four weeks ahead."]),
    ]
    for title, lines in pages:
        c.setFont("Helvetica-Bold", 24)
        c.drawString(72, height - 130, title)
        c.setLineWidth(0.8)
        c.line(72, height - 142, width - 72, height - 142)
        c.setFont("Helvetica", 12)
        for i, line in enumerate(lines):
            c.drawString(72, height - 176 - i * 18, line)
        c.showPage()
    c.save()
    return path


def main() -> None:
    OUTPUT.mkdir(exist_ok=True)
    if not SAMPLE.exists():
        make_sample()

    # 1. Inspect the structure and export it as JSON.
    pdf = PDF.open(SAMPLE)
    structure = pdf.to_json(detail="compact")
    structure.save(OUTPUT / "sample_handbook.json")
    print(f"{structure['page_count']} pages; first elements:")
    for element in structure["pages"][0]["elements"][:3]:
        print("  ", json.dumps(element, ensure_ascii=False))

    # 2. Find room for a logo from the page geometry, then place it there.
    space = pdf.page(0).find_empty_spaces(min_width=200, min_height=80)[0]
    print("Largest free area on page 0:", space)
    pdf.page(0).add_image(ASSETS / "logo.svg", position="top_right", width=130)

    # 3. Edit with JSON instructions. All steps succeed or none is kept.
    pdf.edit([
        {"action": "add_text", "page": 0, "text": "Edition 2026", "below": "text_001", "spacing": 11, "size": 11, "color": "#d08c3c", "bold": True},
        {"action": "add_text_box", "page": 3, "text": "**New this year:** two extra days of leave after five years of service.", "x": 72, "y": 270, "width": 300},
        {"action": "replace_text", "find": "24 days", "replace": "26 days"},
        {"action": "highlight", "text": "Never block them"},
        {"action": "redact", "text": "Priya Nair, ext. 4417"},
        {"action": "add_watermark", "text": "DRAFT", "opacity": 0.08},
        {"action": "reorder_pages", "order": [0, 2, 1, 3]},
        {"action": "add_page_numbers", "position": "bottom_center", "format": "{page} / {total}"},
        {"action": "set_metadata", "title": "Staff Handbook 2026", "author": "Meridian Tea Company"},
    ])
    for step in pdf.log:
        print(f"  step {step['step']}: {step['action']}")

    # 4. Export. The original file is untouched.
    print("Saved", pdf.save(OUTPUT / "showcase_edited.pdf"))


if __name__ == "__main__":
    main()
