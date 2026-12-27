"""An invoice with calculated totals and a one-page resume.

    python examples/generation/invoice_and_resume.py
"""

from pathlib import Path

from glyphpress import Document

HERE = Path(__file__).resolve().parents[1]
ASSETS, OUTPUT = HERE / "assets", HERE / "output"


def invoice() -> Document:
    doc = Document(title="Invoice MT-2041", template="invoice", theme="forest")
    doc.add_invoice(
        number="MT-2041", date="4 March 2026", due="18 March 2026", currency="₹", logo=ASSETS / "logo.svg",
        seller=["Meridian Tea Company", "14 Hill Road, Munnar 685612", "GSTIN 32ABCDE1234F1Z5"],
        client=["Harbour Hotels Pvt Ltd", "Attn: Purchasing", "8 Marine Drive, Kochi 682031"],
        items=[
            {"description": "Silent Ridge white tea, 250 g", "quantity": 24, "price": 1450, "note": "Lot SR-118, picked in the second week of January"},
            {"description": "Breakfast blend, 1 kg", "quantity": 40, "price": 620},
            {"description": "Staff tasting session", "quantity": 1, "price": 7500},
        ],
        discount=2000, tax_rate=5, tax_label="GST", status="Unpaid",
        payment=["Bank: Hill State Bank", "Account: 0042 1180 7735", "IFSC: HSBK0000042"],
        notes="Please quote the invoice number with your payment.")
    return doc


def resume() -> Document:
    doc = Document(title="Nila Varghese", template="resume", author="Nila Varghese")
    doc.add_profile("Nila Varghese", role="Operations Lead", contact=["nila@example.com", "+91 98470 00000", "Kochi, India", "linkedin.com/in/example"],
                    summary="Runs warehouses and delivery teams for food companies. Known for calm launches, plain writing and numbers that add up.")
    doc.add_sidebar([
        {"type": "heading", "text": "Skills"},
        {"type": "skills", "items": {"Planning": 95, "Negotiation": 85, "SQL": 70}},
        {"type": "heading", "text": "Tools"},
        {"type": "skills", "items": ["Excel", "Looker", "Odoo", "Figma", "Python"]},
        {"type": "heading", "text": "Languages"},
        {"type": "paragraph", "text": "Malayalam, English, Hindi"},
    ])
    doc.add_heading("Experience")
    doc.add_experience("Operations Lead", "Meridian Tea Company", "2022 – now", location="Kochi", points=[
        "Cut order-to-dispatch time from 41 hours to 17 across three sites.", "Opened the second packing line four weeks early and 6% under budget.", "Built the weekly stock review that ended holiday shortages."])
    doc.add_experience("Warehouse Manager", "Coastal Foods", "2018 – 2022", location="Kochi", points=[
        "Managed 38 people in two shifts with no lost-time accident in three years.", "Replaced paper picking lists with handheld scanners."])
    doc.add_experience("Logistics Analyst", "Harbour Freight Lines", "2015 – 2018", location="Chennai", points=["Wrote the routing model still used for the southern region."])
    doc.add_heading("Education")
    doc.add_experience("MBA, Supply Chain Management", "Cochin University", "2013 – 2015")
    doc.add_experience("B.Tech, Industrial Engineering", "College of Engineering, Trivandrum", "2009 – 2013")
    return doc


if __name__ == "__main__":
    OUTPUT.mkdir(exist_ok=True)
    print("Saved", invoice().save(OUTPUT / "invoice.pdf"))
    print("Saved", resume().save(OUTPUT / "resume.pdf"))
