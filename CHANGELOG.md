# Changelog

The project follows [Semantic Versioning](https://semver.org). Until 1.0, minor versions may change the API.

## 0.1.1 (2026-12-27)

Ports GlyphPress to Android (Termux, ARM64) and names the real dependencies. No API changes.

- Documented the Android Termux install path: no Pillow wheels exist for `aarch64-linux-android`; Pillow must be installed via `pkg install python-pillow` (or built) before `pip install glyphpress`.
- Documented why Pillow is a core dependency (reportlab imports it) — there is no Pillow-less mode; an honest README instead of a pretend optional extra.
- Clear import-time error when Pillow, reportlab, pypdf or fonttools is missing (Termux without `pkg install python-pillow` used to fail with a raw traceback through reportlab internals).
- README / changelog: install, Termux instructions, full image support and remaining Android limits.

## 0.1.0 (2026-12-27)

First version.

- Generation engine with 40 block types, ten templates, twelve themes, vector charts, contents, footnotes and page import.
- Structural inspection without rendering, in three levels of detail, with stable element ids.
- Editing engine: stamps, text replacement, true redaction, image and page operations, annotations, forms, encryption, undo.
- JSON specifications for documents and edits, with JSON Schema export.
- Layout analysis: free space, overlaps, clipping.
- Optional page rendering (PDFium) and local OCR (Tesseract or RapidOCR).
- Command line tool.
