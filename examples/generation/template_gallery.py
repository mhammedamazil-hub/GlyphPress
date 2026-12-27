"""The same content in all ten templates.

    python examples/generation/template_gallery.py

Writes one PDF per template to examples/output/gallery/.
"""

from pathlib import Path

from glyphpress import Document, templates

HERE = Path(__file__).resolve().parents[1]
ASSETS, OUTPUT = HERE / "assets", HERE / "output" / "gallery"

STORY = (
    "The new packing hall opened in March, two weeks early. Moving the stock took a single weekend, because every shelf "
    "had been labelled and photographed beforehand. Orders now leave the building **within seventeen hours**, less than half "
    "the time it took a year ago. "
)


def build(name: str) -> Document:
    doc = Document(title="The Packing Hall", template=name, author="Meridian Tea Company")
    doc.add_cover(subtitle="How a small team halved its delivery time", label="Case study")
    doc.add_heading("A faster start")
    doc.add_paragraph(STORY + "The team kept the old hall open for ten days as a safety net and never needed it.")
    doc.add_paragraph("What made the difference was not the machines but the *order of work*. " + STORY)
    doc.add_stat("Dispatch time", "17 h", "-24 h", trend="up").add_stat("Orders a day", "1,240", "+31%").add_stat("Errors", "0.4%", "-0.9 pts", trend="up")
    doc.add_quote("We wrote the plan on one page. Everyone could read it, so everyone followed it.", author="Nila Varghese")
    doc.add_heading("Before and after", level=2)
    doc.add_table(["Step", "2024", "2025"], [["Picking", "9 h", "4 h"], ["Packing", "14 h", "6 h"], ["Handover", "18 h", "7 h"], ["Total", "41 h", "17 h"]], total_row=True)
    doc.add_bar_chart({"Jan": 41, "Feb": 38, "Mar": 24, "Apr": 19, "May": 17}, title="Hours from order to dispatch", suffix=" h")
    doc.add_callout("Label first, move later. It saved four days.", title="Lesson", kind="tip")
    doc.add_image(ASSETS / "tasting.jpg", caption="Samples from the first week")
    return doc


if __name__ == "__main__":
    OUTPUT.mkdir(parents=True, exist_ok=True)
    for name in templates():
        print("Saved", build(name).save(OUTPUT / f"{name}.pdf"))
