"""Showcase A: a complete business report made with the generation engine.

    python examples/generation/showcase_report.py

Writes examples/output/showcase_report.pdf. All figures are illustrative.
"""

from pathlib import Path

from glyphpress import Document

HERE = Path(__file__).resolve().parents[1]
ASSETS, OUTPUT = HERE / "assets", HERE / "output"


def build() -> Document:
    doc = Document(title="Annual Review 2025", template="executive", theme="forest", author="Meridian Tea Company", subject="Illustrative annual report")

    doc.add_cover(subtitle="A year of better margins, closer customers and slower, more careful growth.", label="Meridian Tea Company", image=ASSETS / "estate.jpg", date="Financial year 2025")
    doc.add_toc()

    # ------------------------------------------------------------ summary
    doc.add_heading("The year in brief")
    doc.add_subtitle("Revenue grew 18.5% while the cost of goods grew 11.6%. Most of the difference came from selling directly.")
    doc.add_stat("Revenue", "₹48.6 cr", "+18.5%", note="from ₹41.0 cr")
    doc.add_stat("Gross margin", "44.7%", "+3.5 pts", note="from 41.2%")
    doc.add_stat("Operating profit", "₹6.8 cr", "+38.8%", note="from ₹4.9 cr")
    doc.add_stat("Repeat buyers", "44%", "+13 pts", note="December, online store")
    doc.add_paragraph(
        "Meridian began the year with two goals: earn more from the tea we already grow, and learn who drinks it. "
        "Both depended on the same change. We moved **eleven of our nineteen blends** to the online store and the cafés, "
        "where we set the price, hear the complaints and see who comes back.",
        footnote="All figures in this sample report are illustrative and were written to demonstrate GlyphPress.")
    doc.add_paragraph(
        "Wholesale remains the largest channel and still grew, but it is no longer the only one that matters. "
        "Online orders overtook café sales in the second quarter and stayed ahead for the rest of the year.")
    doc.add_callout("Direct channels now bring in 46% of revenue and 61% of gross profit.", title="What changed most", kind="success")
    doc.add_quote("We stopped asking how much tea we could move and started asking who it was for.", author="Ira Menon, Managing Director")

    # ------------------------------------------------------------ finance
    doc.add_heading("Financial performance")
    doc.add_paragraph("Every quarter beat the same quarter of 2024. The final quarter was the strongest in the company's history, helped by gift boxes that sold out nine days before the holidays.")
    doc.add_bar_chart(labels=["Q1", "Q2", "Q3", "Q4"], series={"2024": [9.1, 9.9, 10.6, 11.4], "2025": [10.4, 11.6, 12.5, 14.1]}, title="Revenue by quarter", prefix="₹", suffix=" cr", caption="₹ crore, audited for 2024, unaudited for 2025")
    doc.add_heading("Income statement", level=2)
    doc.add_table(
        headers=["₹ crore", "2024", "2025", "Change"],
        rows=[
            ["Revenue", "41.0", "48.6", "+18.5%"],
            ["Cost of goods sold", "24.1", "26.9", "+11.6%"],
            ["Gross profit", "16.9", "21.7", "+28.4%"],
            ["Operating expenses", "12.0", "14.9", "+24.2%"],
            ["Operating profit", "4.9", "6.8", "+38.8%"],
        ],
        highlight=[2], total_row=True)
    doc.add_heading("Where the money comes from", level=2)
    doc.add_columns([
        [{"type": "donut_chart", "data": {"Wholesale": 21.4, "Online": 14.1, "Cafés": 8.3, "Export": 4.8}, "title": "Revenue by channel", "prefix": "₹", "suffix": " cr", "center": "₹48.6 cr", "height": 128}],
        [{"type": "paragraph", "text": "**Online** grew fastest, from ₹8.7 crore to ₹14.1 crore. Free delivery above ₹999 raised the average basket by a fifth."},
         {"type": "paragraph", "text": "**Export** was flat. Two shipments slipped into January and will count towards 2026."}],
    ], widths=[1.45, 1])

    # ---------------------------------------------------------- customers
    doc.add_heading("Customers")
    doc.add_paragraph("The share of online customers who order again within ninety days rose every quarter. The tasting club, launched in May, accounts for about a third of the gain.")
    doc.add_line_chart(labels=["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"], values=[31, 32, 34, 33, 35, 37, 38, 38, 40, 41, 43, 44], title="Repeat purchase rate", suffix="%", area=True, smooth=True)
    doc.add_image(ASSETS / "tasting.jpg", height=150, fit="cover", width="100%", caption="The weekly tasting that decides which lots reach the online store.")
    doc.add_comparison_chart(["Ease of ordering", "Packaging", "Delivery", "Taste"], [72, 58, 61, 88], [86, 79, 74, 91], left_name="2024", right_name="2025", title="Customer survey, share of satisfied buyers", suffix="%")

    # ------------------------------------------------------------ outlook
    doc.add_heading("Plan for 2026")
    doc.add_paragraph("Three projects carry most of next year's investment. Each has an owner, a budget and a date at which we will stop if it is not working.")
    doc.add_timeline([
        {"date": "Q1 2026", "title": "Second packing line", "text": "Raises daily capacity from 6,000 to 10,500 boxes."},
        {"date": "Q2 2026", "title": "Tasting club in Bengaluru and Pune", "text": "Two events a month, limited to forty seats."},
        {"date": "Q3 2026", "title": "Estate traceability", "text": "Every box will name the slope and the week it was picked."},
        {"date": "Q4 2026", "title": "Export review", "text": "Decide whether to open a warehouse in Rotterdam."},
    ])
    doc.add_heading("Progress so far", level=2)
    doc.add_progress("Second packing line", 65, note="Machines ordered, building work under way")
    doc.add_progress("Traceability pilot", 40)
    doc.add_progress("Rotterdam study", 15)
    doc.add_callout("A poor monsoon would cut supply by up to 12%. We hold four months of stock and have agreed prices with two neighbouring estates.", title="Main risk", kind="warning")

    # ----------------------------------------------------------- appendix
    doc.add_appendix("Estate output")
    rows = [
        ["Upper Kolukkumalai", "Orthodox black", "2,130", "41.2", "A"], ["Lower Kolukkumalai", "Orthodox black", "1,980", "38.7", "A"],
        ["Silent Ridge", "White", "2,040", "6.4", "A+"], ["Fern Valley", "Green", "1,720", "22.9", "B+"], ["Old Bungalow", "Orthodox black", "1,690", "35.1", "A"],
        ["Mist Terrace", "Oolong", "1,860", "14.8", "A+"], ["River Bend", "CTC", "1,240", "88.3", "B"], ["Temple Slope", "Green", "1,580", "19.6", "A"],
        ["East Nursery", "Trial plots", "1,410", "3.2", "–"], ["Cardamom Gap", "CTC", "1,190", "76.5", "B"], ["Falcon Point", "White", "2,210", "4.1", "A+"],
        ["Long Shadow", "Oolong", "1,900", "12.2", "A"],
    ]
    doc.add_table(["Garden", "Type", "Altitude (m)", "Output (t)", "Grade"], rows, title="Output by garden, 2025", align=["left", "left", "right", "right", "center"])
    doc.add_references([
        {"author": "Tea Board of India", "year": 2025, "title": "Monthly production statistics"},
        {"author": "Meridian Tea Company", "year": 2024, "title": "Annual Review 2024"},
    ])
    return doc


if __name__ == "__main__":
    OUTPUT.mkdir(exist_ok=True)
    report = build()
    print("Saved", report.save(OUTPUT / "showcase_report.pdf"), f"({report.pages_rendered} pages)")
