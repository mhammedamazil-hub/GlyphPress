"""Page rendering with PDFium (optional extra ``render``)."""

from __future__ import annotations

from ..errors import MissingDependencyError, SpecError


def render(data: bytes, pages: list[int], dpi: int = 100) -> list:
    """Render the listed pages and nothing else. Returns PIL images."""
    try:
        import pypdfium2
    except ImportError:
        raise MissingDependencyError("Rendering pages", "pypdfium2", "render") from None
    if not 10 <= int(dpi) <= 1200:
        raise SpecError("dpi must be between 10 and 1200.")
    document = pypdfium2.PdfDocument(data)
    try:
        if document.get_formtype():
            document.init_forms()
        return [document[i].render(scale=dpi / 72).to_pil().convert("RGB") for i in pages]
    finally:
        document.close()
