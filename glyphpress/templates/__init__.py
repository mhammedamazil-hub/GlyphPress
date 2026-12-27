"""Design templates. Each one has its own composition, not just its own colours."""

from __future__ import annotations

from ..errors import SpecError, suggest
from .base import Template
from .corporate import Executive, Financial, Invoice, Proposal
from .editorial import Academic, Magazine, Minimal, Modern
from .personal import Portfolio, Resume

TEMPLATES: dict[str, type[Template]] = {t.name: t for t in (Executive, Minimal, Modern, Academic, Magazine, Financial, Portfolio, Proposal, Invoice, Resume)}
ALIASES = {"business": "proposal", "business proposal": "proposal", "business_proposal": "proposal", "cv": "resume", "paper": "academic",
           "report": "executive", "finance": "financial", "default": "modern"}


def get_template(value) -> Template:
    """Accept a template name, a Template subclass or an instance."""
    if isinstance(value, Template):
        return value
    if isinstance(value, type) and issubclass(value, Template):
        return value()
    key = str(value).lower().strip()
    key = ALIASES.get(key, key)
    if key not in TEMPLATES:
        raise SpecError(f"Unknown template '{value}'.{suggest(key, TEMPLATES)}")
    return TEMPLATES[key]()


def register_template(template: type[Template]) -> type[Template]:
    """Make a custom Template subclass available by its ``name``."""
    if not (isinstance(template, type) and issubclass(template, Template)) or template.name == "base":
        raise SpecError("register_template() needs a Template subclass with its own 'name'.")
    TEMPLATES[template.name] = template
    return template


__all__ = ["TEMPLATES", "Template", "get_template", "register_template"]
