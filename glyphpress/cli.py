"""Command line access to the library: ``glyphpress --help``."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__, templates, themes
from .errors import GlyphPressError


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="glyphpress", description="Generate, inspect and edit PDF files.")
    parser.add_argument("--version", action="version", version=f"glyphpress {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    create = commands.add_parser("create", help="make a PDF from a JSON specification")
    create.add_argument("spec")
    create.add_argument("-o", "--output", required=True)

    inspect = commands.add_parser("inspect", help="print the structure of a PDF as JSON (no rendering)")
    inspect.add_argument("pdf")
    inspect.add_argument("--detail", default="compact", choices=["compact", "standard", "full"])
    inspect.add_argument("--pages", default="all", help="all, a number, or a range such as 0-4 (0-based)")
    inspect.add_argument("--password")
    inspect.add_argument("-o", "--output")

    text = commands.add_parser("text", help="print the text of a PDF")
    text.add_argument("pdf")
    text.add_argument("--pages", default="all")
    text.add_argument("--password")

    edit = commands.add_parser("edit", help="apply JSON edit instructions")
    edit.add_argument("pdf")
    edit.add_argument("instructions", help="JSON file, or the JSON itself")
    edit.add_argument("-o", "--output", required=True)
    edit.add_argument("--password")

    merge = commands.add_parser("merge", help="join PDF files")
    merge.add_argument("pdfs", nargs="+")
    merge.add_argument("-o", "--output", required=True)

    render = commands.add_parser("render", help="render selected pages to PNG (needs the render extra)")
    render.add_argument("pdf")
    render.add_argument("--pages", default="0")
    render.add_argument("--dpi", type=int, default=100)
    render.add_argument("-o", "--output", default="previews")
    render.add_argument("--password")

    reference = commands.add_parser("help", help="compact reference of edit actions or document blocks")
    reference.add_argument("topic", nargs="?", default="edit", choices=["edit", "document"])
    commands.add_parser("templates", help="list templates and themes")
    return parser


def run(argv=None) -> int:
    from . import PDF, Document
    from . import help as reference

    args = _parser().parse_args(argv)
    if args.command == "create":
        print(Document.from_json(Path(args.spec)).save(args.output))
    elif args.command == "inspect":
        report = PDF.open(args.pdf, args.password).to_json(args.detail, args.pages)
        print(report.save(args.output) if args.output else report)
    elif args.command == "text":
        print(PDF.open(args.pdf, args.password).text(args.pages))
    elif args.command == "edit":
        source = args.instructions
        if not source.lstrip().startswith(("[", "{")):
            source = Path(source).read_text("utf-8")
        pdf = PDF.open(args.pdf, args.password)
        steps = pdf.edit(source)
        print(json.dumps({"saved": pdf.save(args.output), "steps": steps}, ensure_ascii=False, indent=2, default=str))
    elif args.command == "merge":
        print(PDF.merge(args.pdfs).save(args.output))
    elif args.command == "render":
        for path in PDF.open(args.pdf, args.password).render_pages(args.pages, args.output, args.dpi):
            print(path)
    elif args.command == "help":
        print(json.dumps(reference(args.topic), ensure_ascii=False, indent=1))
    else:
        for name, about in templates().items():
            print(f"{name:12} {about}")
        print("\nthemes: " + ", ".join(themes()))
    return 0


def main() -> None:
    try:
        sys.exit(run())
    except (GlyphPressError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        sys.exit(1)
