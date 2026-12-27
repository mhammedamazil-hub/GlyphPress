"""Describe a PDF without rendering it.

    python examples/inspection/describe_pdf.py [file.pdf]
"""

import sys
from pathlib import Path

from glyphpress import PDF

DEFAULT = Path(__file__).resolve().parents[1] / "output" / "showcase_report.pdf"


def describe(path) -> None:
    pdf = PDF.open(path)
    report = pdf.inspect()
    print(f"{path}: {report['page_count']} pages, title {report['metadata'].get('title', '(none)')!r}")
    for page in report["pages"]:
        kinds = {}
        for element in page["elements"]:
            kinds[element["type"]] = kinds.get(element["type"], 0) + 1
        counts = ", ".join(f"{n} {kind}" for kind, n in sorted(kinds.items()))
        print(f"\npage_index {page['page_index']} ({page['width']:.0f} x {page['height']:.0f}, {page['inferred']['kind']}): {counts}")
        for heading in page["inferred"].get("headings", [])[:4]:
            print("   heading:", heading["text"], f"[{heading['id']}]")
        for issue in page["issues"]:
            print("   issue:", issue["issue"], ", ".join(issue["elements"]))
        free = pdf.find_empty_spaces(page["page_index"], limit=1)
        if free:
            print(f"   free: {free[0]['width']:.0f} x {free[0]['height']:.0f} at {free[0]['region']}")
    print("\nfonts:", ", ".join(sorted(f["name"] for f in report["fonts"])))
    for gap in report["unavailable"]:
        print("not available:", gap)


if __name__ == "__main__":
    describe(sys.argv[1] if len(sys.argv) > 1 else DEFAULT)
