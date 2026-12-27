"""GlyphPress: generate, inspect and edit PDF documents.

    from glyphpress import Document, PDF

    Document(title="Report", template="executive").add_heading("Hello").save("report.pdf")

    pdf = PDF.open("report.pdf")
    print(pdf.to_json(detail="compact"))
    pdf.page(0).add_text("DRAFT", position="top_right")
    pdf.save("edited.pdf")
"""

from __future__ import annotations

from .document import Document
from .errors import (EditError, ElementNotFoundError, GlyphPressError, MissingDependencyError, PasswordError, SpecError,
                     UnsupportedError)
from .pdf import PDF, Page
from .templates import Template, register_template
from .themes import Theme
from .typography.fonts import register_font

__version__ = "0.1.0"


def templates() -> dict:
    """Available templates: ``{name: description}``."""
    from .templates import TEMPLATES

    return {name: f"{t.description} Best for {t.best_for}." for name, t in TEMPLATES.items()}


def themes() -> list:
    """Available colour themes."""
    from .themes import THEMES

    return sorted(THEMES)


def fonts() -> list:
    """Available font families."""
    from .typography.fonts import families

    return families()


def icons() -> list:
    """Available icon names."""
    from .assets import ICONS

    return sorted(ICONS)


def help(topic: str = "edit") -> dict:  # noqa: A001 - short on purpose
    """Compact reference: ``help("edit")`` for edit actions, ``help("document")`` for blocks."""
    from .validation import BLOCKS, compact
    from .validation.actions import ACTIONS

    return compact(BLOCKS if topic.startswith(("doc", "block", "gen")) else ACTIONS)


def schema(topic: str = "edit") -> dict:
    """JSON Schema of edit instructions (``"edit"``) or document blocks (``"document"``)."""
    from .validation import BLOCKS, json_schema
    from .validation.actions import ACTIONS

    return json_schema("type", BLOCKS) if topic.startswith(("doc", "block", "gen")) else json_schema("action", ACTIONS)


__all__ = [
    "PDF", "Document", "EditError", "ElementNotFoundError", "GlyphPressError", "MissingDependencyError", "Page", "PasswordError",
    "SpecError", "Template", "Theme", "UnsupportedError", "__version__", "fonts", "help", "icons", "register_font",
    "register_template", "schema", "templates", "themes",
]
