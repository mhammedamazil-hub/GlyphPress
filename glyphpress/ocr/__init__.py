"""Local OCR for scanned pages (optional).

Two engines are supported and neither is a hard dependency:

* ``tesseract``: the Tesseract program must be on the PATH (Apache-2.0).
* ``rapidocr``: ``pip install "glyphpress[ocr]"`` (Apache-2.0, runs on the CPU).

Nothing leaves the machine and the original PDF is not modified unless you ask
for a text layer with ``pdf.add_ocr_layer()``.
"""

from __future__ import annotations

import csv
import io
import shutil
import subprocess
import tempfile
from pathlib import Path

from ..errors import GlyphPressError, MissingDependencyError, SpecError, suggest
from ..utils import apply, area, intersect, rounded, union

_reader = None


def available_engines() -> list[str]:
    engines = []
    if shutil.which("tesseract"):
        engines.append("tesseract")
    try:
        import importlib.util

        if any(importlib.util.find_spec(name) for name in ("rapidocr_onnxruntime", "rapidocr")):
            engines.append("rapidocr")
    except (ImportError, ValueError):
        pass
    return engines


def _scan(pdf, index: int, dpi: int):
    """(image, matrix from image pixels to visual points) for a page.

    A page that is one big picture is read from the embedded image, which is
    sharper than a rendering and needs no renderer.
    """
    model = pdf.model(index)
    images = [e for e in model.of("image") if e.records[0].data and e.records[0].data.get("object") is not None]
    main = max(images, key=lambda e: area(intersect(e.bbox, model.page_box) or (0, 0, 0, 0)), default=None)
    if main is not None and model.image_cover >= 0.7 and len(images) == 1:
        from ..editor.content import image_picture

        try:
            image = image_picture(main.records[0].data["object"]).convert("RGB")
            m = main.records[0].matrix
            w, h = image.size
            # pixel (px, py) -> unit square (px / w, 1 - py / h) -> visual
            matrix = (m[0] / w, m[1] / w, -m[2] / h, -m[3] / h, m[2] + m[4], m[3] + m[5])
            if matrix[0] > 0 and matrix[3] > 0:
                return image, matrix
        except Exception:  # undecodable: fall back to rendering
            pass
    image = pdf.render_page(index, dpi)
    return image, (72 / dpi, 0, 0, 72 / dpi, 0, 0)


def _tesseract(image, language: str) -> list[dict]:
    with tempfile.TemporaryDirectory() as folder:
        source = Path(folder) / "page.png"
        image.save(source)
        run = subprocess.run(["tesseract", str(source), "stdout", "-l", language, "tsv"], capture_output=True, text=True, timeout=300, check=False)
    if run.returncode:
        raise GlyphPressError(f"Tesseract failed: {run.stderr.strip()[:300]}")
    lines: dict[tuple, list] = {}
    for row in csv.DictReader(io.StringIO(run.stdout), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row.get("text", "").strip() and float(row["conf"]) >= 0:
            x, y, w, h = (int(row[k]) for k in ("left", "top", "width", "height"))
            lines.setdefault((row["block_num"], row["par_num"], row["line_num"]), []).append(((x, y, x + w, y + h), row["text"], float(row["conf"]) / 100))
    return [{"text": " ".join(w[1] for w in words), "pixels": union(w[0] for w in words), "confidence": sum(w[2] for w in words) / len(words)} for words in lines.values()]


def _rapidocr(image) -> list[dict]:
    global _reader
    import numpy

    if _reader is None:
        try:
            try:
                from rapidocr import RapidOCR
            except ModuleNotFoundError:
                from rapidocr_onnxruntime import RapidOCR
        except ImportError as exc:
            raise GlyphPressError(f"RapidOCR is installed but cannot be loaded: {exc}. On servers without a display, run: pip install opencv-python-headless") from exc
        import logging

        logging.getLogger("RapidOCR").setLevel(logging.WARNING)
        _reader = RapidOCR()
    found = _reader(numpy.array(image)[:, :, ::-1])
    if hasattr(found, "boxes"):  # rapidocr >= 2
        rows = zip(found.boxes if found.boxes is not None else [], found.txts or [], found.scores or [])
    else:
        rows = found[0] or []
    out = []
    for points, text, score in rows:
        xs, ys = [float(p[0]) for p in points], [float(p[1]) for p in points]
        out.append({"text": str(text), "pixels": (min(xs), min(ys), max(xs), max(ys)), "confidence": float(score)})
    return out


def read_page(pdf, index: int, engine: str = "auto", language: str = "eng", dpi: int = 200) -> dict:
    engines = available_engines()
    if engine == "auto":
        if not engines:
            raise MissingDependencyError("OCR", "rapidocr (or the Tesseract program)", "ocr")
        engine = engines[0]
    if engine not in ("tesseract", "rapidocr"):
        raise SpecError(f"Unknown OCR engine '{engine}'.{suggest(engine, ('auto', 'tesseract', 'rapidocr'))}")
    if engine not in engines:
        raise MissingDependencyError(f"The '{engine}' OCR engine", engine, "ocr")
    image, matrix = _scan(pdf, index, dpi)
    lines = _tesseract(image, language) if engine == "tesseract" else _rapidocr(image)
    out = []
    for line in lines:
        x0, y0, x1, y1 = line["pixels"]
        a, b = apply(matrix, x0, y0), apply(matrix, x1, y1)
        out.append({"text": line["text"], "bbox": rounded((min(a[0], b[0]), min(a[1], b[1]), max(a[0], b[0]), max(a[1], b[1]))), "confidence": round(line["confidence"], 3)})
    out.sort(key=lambda r: (round(r["bbox"][1] / 6), r["bbox"][0]))
    return {"page_index": index, "engine": engine, "source": "ocr", "text": "\n".join(r["text"] for r in out), "lines": out,
            "note": "OCR output is an estimate; check names, numbers and dates."}


def paint_layer(pdf, result: dict) -> None:
    """Draw recognised lines as invisible, selectable text."""
    from ..editor.stamp import stamp
    from ..typography.fonts import font_name, split_runs, text_width

    name = font_name("Inter")

    def draw(c, index, w, h):
        for line in result["lines"]:
            x0, y0, x1, y1 = line["bbox"]
            size = max(4.0, (y1 - y0) * 0.78)
            wide = text_width(line["text"], name, size)
            text = c.beginText()
            text.setTextRenderMode(3)
            text.setTextOrigin(x0, h - y1 + (y1 - y0) * 0.24)
            text.setHorizScale(100 * (x1 - x0) / max(wide, 0.1))
            for font, part in split_runs(line["text"], name):
                text.setFont(font, size)
                text.textOut(part)
            c.drawText(text)

    stamp(pdf, [result["page_index"]], draw)
