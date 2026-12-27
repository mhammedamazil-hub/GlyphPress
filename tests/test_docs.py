"""The documentation is executed: every Python example must run as printed."""

from __future__ import annotations

import json
import re
import runpy
import shutil
import sys
from pathlib import Path

import pytest

from glyphpress import Document

from .conftest import picture

ROOT = Path(__file__).resolve().parents[1]
GUIDES = ["README.md", "AI_GUIDE.md", "QUICKSTART.md", "GENERATION_GUIDE.md", "PDF_EDITING_GUIDE.md", "PDF_INSPECTION_GUIDE.md", "EXAMPLES.md", "TEMPLATES.md"]


def blocks(kind):
    out = []
    for name in GUIDES:
        text = (ROOT / name).read_text("utf-8")
        for match in re.finditer(rf"```{kind}\n(.*?)```", text, re.S):
            out.append(pytest.param(match.group(1), id=f"{name}:{text[: match.start()].count(chr(10)) + 1}"))
    return out


@pytest.fixture
def workspace(tmp_path, monkeypatch, form_bytes):
    from glyphpress.typography.fonts import FONT_DIR

    doc = Document(title="Annual Report", template="executive").add_heading("Business Performance").add_paragraph("An overview of annual performance.")
    doc.add_stat("Revenue", "₹12.5L").add_table(["Month", "Revenue"], [["January", "₹80,000"], ["February", "₹95,000"]]).save(tmp_path / "report.pdf")
    Document(title="Other").add_heading("Other").add_page_break().add_paragraph("Second page").save(tmp_path / "other.pdf")
    (tmp_path / "form.pdf").write_bytes(form_bytes)
    (tmp_path / "logo.png").write_bytes(picture((120, 60), mode="RGBA"))
    (tmp_path / "photo.jpg").write_bytes(picture((400, 300), fmt="JPEG"))
    shutil.copy(ROOT / "examples" / "assets" / "logo.svg", tmp_path / "logo.svg")
    shutil.copy(FONT_DIR / "Manrope-Regular.ttf", tmp_path / "HouseSans-Regular.ttf")
    shutil.copy(FONT_DIR / "Manrope-Bold.ttf", tmp_path / "HouseSans-Bold.ttf")
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.mark.parametrize("code", blocks("python"))
def test_python_examples_run(code, workspace, capsys):
    from glyphpress.templates import TEMPLATES

    if "render_page" in code:
        pytest.importorskip("pypdfium2")
    if "protect(" in code:
        pytest.importorskip("cryptography")
    before = dict(TEMPLATES)
    try:
        exec(compile(code, "example", "exec"), {"__name__": "example"})
    finally:
        TEMPLATES.clear()
        TEMPLATES.update(before)


@pytest.mark.parametrize("code", blocks("json"))
def test_json_examples_are_valid(code):
    json.loads(code)


def test_api_reference_is_current():
    sys.path.insert(0, str(ROOT / "scripts"))
    try:
        build = runpy.run_path(str(ROOT / "scripts" / "build_api_reference.py"))["build"]
    finally:
        sys.path.pop(0)
    assert (ROOT / "API_REFERENCE.md").read_text("utf-8") == build(), "run scripts/build_api_reference.py"


def test_guide_tables_name_real_things():
    from glyphpress import templates, themes
    from glyphpress.validation.actions import ACTIONS

    guide = (ROOT / "AI_GUIDE.md").read_text("utf-8")
    for name in templates():
        assert f"`{name}`" in guide and f"`{name}`" in (ROOT / "TEMPLATES.md").read_text("utf-8")
    assert all(f"`{t}`" in guide for t in themes())
    section = guide.split("### Actions you will need most")[1].split("All actions")[0]
    assert set(re.findall(r"^\| `(\w+)`", section, re.M)) <= set(ACTIONS)


@pytest.mark.parametrize("script", ["generation/showcase_report", "generation/invoice_and_resume", "editing/showcase_edit"])
def test_example_scripts_run(script, tmp_path, monkeypatch):
    """Run a copy, so the committed results are not touched."""
    target = tmp_path / "examples"
    shutil.copytree(ROOT / "examples", target, ignore=shutil.ignore_patterns("output"))
    runpy.run_path(str(target / f"{script}.py"), run_name="__main__")
    assert list((target / "output").glob("*.pdf"))


def test_command_line_example_files(tmp_path):
    from glyphpress import PDF
    from glyphpress.cli import run

    run(["create", str(ROOT / "examples/generation/spec.json"), "-o", str(tmp_path / "r.pdf")])
    run(["edit", str(tmp_path / "r.pdf"), str(ROOT / "examples/editing/edits.json"), "-o", str(tmp_path / "e.pdf")])
    text = PDF.open(tmp_path / "e.pdf").text()
    assert "15 April" in text and "Internal" in text and "DRAFT" in text
