"""Import pages of existing PDFs into a generated document."""

from __future__ import annotations

import io

from ..errors import SpecError
from ..utils import read_bytes


def load_pages(block: dict) -> list[dict]:
    from ..pdf import PDF

    data = read_bytes(block["file"], "PDF file")
    source = PDF.open(data, password=block.get("password"))
    indexes = source.select_pages(block.get("pages", "all"))
    if not indexes:
        raise SpecError("pdf_pages: no pages were selected.")
    source._sync()
    return [{"source": source, "index": i, "size": (source.page(i).width, source.page(i).height)} for i in indexes]


def splice_pages(data: bytes, imports: list) -> bytes:
    """Replace the placeholder pages with the real imported pages."""
    from ..editor.stamp import page_as_form, place_form
    from ..pdf import PDF

    target = PDF.open(data)
    for page_index, info in imports:
        name = page_as_form(target, info["source"], info["index"])
        place_form(target, page_index, name, (1, 0, 0, 1, 0, 0))
    target.writer.reset_translation(None)
    out = io.BytesIO()
    target._write(out)
    return out.getvalue()
