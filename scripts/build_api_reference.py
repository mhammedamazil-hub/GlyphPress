#!/usr/bin/env python3
"""Write API_REFERENCE.md from the code, so it cannot drift from it.

    python scripts/build_api_reference.py
"""

from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import glyphpress  # noqa: E402
from glyphpress import PDF, Document, Page  # noqa: E402
from glyphpress.validation import BLOCKS  # noqa: E402
from glyphpress.validation.actions import ACTIONS, ALIASES  # noqa: E402
from glyphpress.validation.blocks import BLOCK_ALIASES  # noqa: E402

TYPES = {"rich": "text", "str": "text", "int": "whole number", "num": "number", "bool": "true/false", "list": "list", "dict": "object",
         "color": "colour", "length": "length", "file": "file", "any": "any"}


def signature(function, name: str) -> str:
    text = str(inspect.signature(function)).replace("glyphpress.pdf.", "")
    text = re.sub(r"\(self,? ?|\(cls,? ?", "(", text, count=1)
    text = re.sub(r"<class '([\w.]+)'>", r"\1", text)
    text = re.sub(r" -> .*$", "", text).replace("'", '"').replace('"PDF"', "PDF").replace('"Page"', "Page").replace('"Document"', "Document")
    text = re.sub(r": [^,=()]+(?:\[[^\]]*\])?(?= =|,|\))", "", text)
    return f"{name}{text.replace(' = ', '=')}"


def methods(cls, skip=()) -> list[str]:
    lines = []
    for name, member in cls.__dict__.items():
        if name.startswith("_") or name in skip:
            continue
        function = member.__func__ if isinstance(member, (classmethod, staticmethod)) else member
        about = (inspect.getdoc(member.fget if isinstance(member, property) else function) or "").split("\n\n")[0].replace("\n", " ")
        if isinstance(member, property):
            lines.append(f"- `{name}` {about and '– ' + about}")
        elif inspect.isfunction(function):
            prefix = f"{cls.__name__}." if isinstance(member, (classmethod, staticmethod)) else ""
            lines.append(f"- `{signature(function, prefix + name)}` {about and '– ' + about}")
    return [line.rstrip() for line in lines]


def table(entries, head: str) -> list[str]:
    lines = [f"| {head} | required | options | |", "|---|---|---|---|"]
    for name, (about, params) in entries.items():
        def show(p):
            kind = " \\| ".join(p.choices) if p.type == "enum" else TYPES[p.type]
            return f"`{p.name}` ({kind}{', default ' + p.default if p.default else ''})"

        need = ", ".join(show(p) for p in params.values() if p.required)
        more = ", ".join(show(p) for p in params.values() if not p.required)
        lines.append(f"| `{name}` | {need} | {more} | {about} |")
    return lines


def build() -> str:
    names = [n for n in ("templates", "themes", "fonts", "icons", "help", "schema", "register_font", "register_template")]
    page_names = [n for n in dir(Page) if not n.startswith("_") and n not in Page.__dict__.get("__annotations__", {})]
    same = [n for n in page_names if hasattr(PDF, n) and callable(getattr(PDF, n)) and n not in ("text", "to_json")]
    lines = [
        "# API reference", "", "Generated from the code by `scripts/build_api_reference.py`.", "",
        "Lengths are numbers (points) or strings such as `\"20mm\"`, `\"1in\"` or `\"50%\"`. Colours are hex values or CSS names; blocks and actions also accept theme roles such as `accent`.",
        "Page numbers start at 0. A page selection is a number, a list, `\"all\"`, `\"first\"`, `\"last\"`, `\"odd\"`, `\"even\"` or a range such as `\"0-4\"`.", "",
        "## Module functions", "",
        *[f"- `glyphpress.{signature(getattr(glyphpress, n), n)}` – {(inspect.getdoc(getattr(glyphpress, n)) or '').splitlines()[0]}" for n in names], "",
        "## Document", "", f"`{signature(Document.__init__, 'Document')}`", "", *methods(Document), "",
        "## PDF", "", *methods(PDF), "",
        "## Page", "", "`pdf.page(index)` returns a `Page`. It follows its page when pages move.", "",
        f"These `PDF` methods also exist on `Page`, without the page argument: {', '.join(f'`{n}`' for n in sorted(same))}.", "",
        *[line for line in methods(Page) if re.match(r"- `(\w+)", line).group(1) not in same], "",
        "## Document blocks", "", "Used as `doc.add(\"type\", ...)`, `doc.add_type(...)` or `{\"type\": ...}` in JSON.", "", *table(BLOCKS, "type"), "",
        "Other accepted names: " + ", ".join(f"`{a}` = `{b}`" for a, b in sorted(BLOCK_ALIASES.items())) + ".", "",
        "## Edit actions", "", "Used in `pdf.edit([{\"action\": ...}])`. Each action has a method of the same name on `PDF`.", "", *table(ACTIONS, "action"), "",
        "Other accepted names: " + ", ".join(f"`{a}` = `{b}`" for a, b in sorted(ALIASES.items())) + ".", "",
        "## Errors", "",
        "All errors derive from `GlyphPressError`: `SpecError` (wrong arguments, also a `ValueError`), `ElementNotFoundError` (also a `LookupError`), `EditError`, `PasswordError`, `UnsupportedError`, `MissingDependencyError` (also an `ImportError`).", "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    (ROOT / "API_REFERENCE.md").write_text(build(), "utf-8")
    print("Wrote API_REFERENCE.md")
