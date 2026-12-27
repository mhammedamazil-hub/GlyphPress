"""Exceptions raised by GlyphPress.

Every message says what went wrong *and* what to do next, because the reader is
often a language model that will act on the text literally.
"""

from __future__ import annotations

import difflib
from typing import Iterable


class GlyphPressError(Exception):
    """Base class for all GlyphPress errors."""


class SpecError(GlyphPressError, ValueError):
    """The arguments or the JSON specification are invalid."""


class ElementNotFoundError(GlyphPressError, LookupError):
    """An element id, page or form field does not exist."""


class EditError(GlyphPressError):
    """An edit could not be applied to the document."""


class PasswordError(GlyphPressError):
    """The PDF is encrypted and the password is missing or wrong."""


class UnsupportedError(GlyphPressError):
    """The feature cannot be applied to this file."""


class MissingDependencyError(GlyphPressError, ImportError):
    """An optional dependency is required for the requested feature."""

    def __init__(self, feature: str, package: str, extra: str):
        super().__init__(
            f"{feature} needs the optional package '{package}'. "
            f"Install it with: pip install \"glyphpress[{extra}]\""
        )
        self.package = package
        self.extra = extra


def suggest(value: object, options: Iterable[str]) -> str:
    """Return a ' Did you mean ...? Valid: ...' suffix for error messages."""
    names = sorted(str(o) for o in options)
    close = difflib.get_close_matches(str(value), names, n=1, cutoff=0.5)
    hint = f" Did you mean '{close[0]}'?" if close else ""
    return f"{hint} Valid values: {', '.join(names)}."
