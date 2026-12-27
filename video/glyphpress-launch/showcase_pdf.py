"""Build the showcase PDF shown inside the GlyphPress launch video.

Run with the video venv:
    /tmp/video_venv/bin/python /home/user/GlyphPress/video/glyphpress-launch/showcase_pdf.py
"""
from pathlib import Path

from glyphpress import Document

HERE = Path(__file__).resolve().parent
OUT = HERE / "assets" / "showcase.pdf"

doc = Document(
    title="GlyphPress Launch",
    template="executive",
    theme="noir",
    author="GlyphPress",
    subject="One-page product report produced by GlyphPress",
)

doc.add_cover(
    title="Quarterly Review",
    subtitle="Built with GlyphPress, from plain Python",
    label="Illustrative demo report",
    date="2026",
)

doc.add_heading("The year in brief")
doc.add_subtitle("Revenue grew 18.5% while the cost of goods grew 11.6%.")
doc.add_stat("Revenue", "₹48.6 cr", "+18.5%", note="from ₹41.0 cr")
doc.add_stat("Gross margin", "44.7%", "+3.5 pts", note="from 41.2%")
doc.add_stat("Operating profit", "₹6.8 cr", "+38.8%", note="from ₹4.9 cr")

doc.add_heading("Revenue by quarter")
doc.add_bar_chart(
    labels=["Q1", "Q2", "Q3", "Q4"],
    values=[10.4, 11.6, 12.5, 14.1],
    title="Revenue, ₹ crore",
    prefix="₹",
    suffix=" cr",
    caption="Audited and unaudited figures, illustrative",
)

doc.add_heading("Where the money comes from", level=2)
doc.add_table(
    headers=["Channel", "Revenue", "Share"],
    rows=[
        ["Wholesale", "₹21.4 cr", "44%"],
        ["Online", "₹14.1 cr", "29%"],
        ["Cafés", "₹8.3 cr", "17%"],
        ["Export", "₹4.8 cr", "10%"],
    ],
    highlight=[1],
    total_row=True,
)

doc.save(str(OUT))
print("saved", OUT)
