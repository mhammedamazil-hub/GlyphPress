"""Forgiving rich text.

Text may contain light Markdown (``**bold**``, ``*italic*``, `` `code` ``,
``~~strike~~``, ``[label](https://...)``) and a few HTML tags (``<b> <i> <u>
<s> <sup> <sub> <code> <br/> <a href=""> <font color="" size="">``). Anything
else is treated as literal text, so ``a < b & c`` never breaks a document.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from xml.sax.saxutils import escape, quoteattr

from ..errors import SpecError
from ..utils import hex_color
from .fonts import font_name, split_runs


@dataclass(frozen=True)
class Style:
    bold: bool = False
    italic: bool = False
    underline: bool = False
    strike: bool = False
    code: bool = False
    sup: bool = False
    sub: bool = False
    color: str | None = None
    size: float | None = None
    link: str | None = None


_TOKEN = re.compile(
    r"(?P<esc>\\[*_`~\[\]\\<])"
    r"|(?P<code>`[^`\n]+`)"
    r"|(?P<link>\[(?P<label>[^\]\n]+)\]\((?P<url>[^)\s]+)\))"
    r"|(?P<bold>\*\*(?=\S)|(?<=\S)\*\*)"
    r"|(?P<strike>~~)"
    r"|(?P<italic>(?<![\w*])\*(?=[^\s*])|(?<=[^\s*])\*(?![\w*]))"
    r"|(?P<br><br\s*/?>)"
    r"|(?P<close></(?P<cname>b|strong|i|em|u|s|strike|sup|super|sub|code|a|font|span)\s*>)"
    r"|(?P<open><(?P<oname>b|strong|i|em|u|s|strike|sup|super|sub|code|a|font|span)(?P<attrs>(?:\s+[\w-]+\s*=\s*(?:\"[^\"]*\"|'[^']*'))*)\s*>)",
    re.IGNORECASE,
)
_ATTR = re.compile(r"([\w-]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')")
_TAGS = {"b": "bold", "strong": "bold", "i": "italic", "em": "italic", "u": "underline", "s": "strike",
         "strike": "strike", "sup": "sup", "super": "sup", "sub": "sub", "code": "code"}


def parse(text: str) -> list[tuple[str, Style]]:
    """Parse text into (string, Style) runs. Never raises on odd input."""
    text = str(text)
    tokens = list(_TOKEN.finditer(text))
    # A Markdown marker without a partner is literal text.
    for kind in ("bold", "italic", "strike"):
        marks = [m for m in tokens if m.lastgroup == kind or m.group(kind)]
        if len(marks) % 2:
            tokens.remove(marks[-1])
    closers = {m.start(): m for m in tokens}
    runs: list[tuple[str, Style]] = []
    stack: list[tuple[str, Style]] = []
    style, position = Style(), 0

    def emit(part: str) -> None:
        if part:
            runs.append((part, style))

    for match in tokens:
        if match.start() < position or match.start() not in closers:
            continue
        emit(text[position : match.start()])
        position = match.end()
        if match.group("esc"):
            emit(match.group("esc")[1])
        elif match.group("code"):
            runs.append((match.group("code")[1:-1], replace(style, code=True)))
        elif match.group("link"):
            for part, inner in parse(match.group("label")):
                runs.append((part, replace(inner, link=match.group("url"), bold=inner.bold or style.bold, italic=inner.italic or style.italic)))
        elif match.group("br"):
            emit("\n")
        elif match.group("close"):
            name = match.group("cname").lower()
            for index in range(len(stack) - 1, -1, -1):
                if stack[index][0] == name:
                    style = stack[index][1]
                    del stack[index:]
                    break
        elif match.group("open"):
            name = match.group("oname").lower()
            stack.append((name, style))
            if name in _TAGS:
                style = replace(style, **{_TAGS[name]: True})
            else:
                attrs = {k.lower(): a or b for k, a, b in _ATTR.findall(match.group("attrs") or "")}
                if attrs.get("href"):
                    style = replace(style, link=attrs["href"])
                if attrs.get("color"):
                    try:
                        style = replace(style, color=hex_color(attrs["color"]))
                    except SpecError:
                        pass
                if attrs.get("size", "").replace(".", "", 1).isdigit():
                    style = replace(style, size=float(attrs["size"]))
        else:
            kind = next(k for k in ("bold", "strike", "italic") if match.group(k))
            style = replace(style, **{kind: not getattr(style, kind)})
    emit(text[position:])
    return runs


def runs_from_spec(items) -> list[tuple[str, Style]]:
    """Turn [{'text': 'x', 'bold': True}, 'y'] into runs."""
    allowed = set(Style.__dataclass_fields__) | {"text"}
    runs = []
    for item in items:
        if isinstance(item, str):
            runs.extend(parse(item))
            continue
        if not isinstance(item, dict) or "text" not in item:
            raise SpecError("Rich text items must be strings or objects such as {\"text\": \"Hello\", \"bold\": true}.")
        unknown = set(item) - allowed
        if unknown:
            raise SpecError(f"Unknown rich text key '{sorted(unknown)[0]}'. Valid keys: {', '.join(sorted(allowed))}.")
        props = {k: v for k, v in item.items() if k != "text" and v is not None}
        if "color" in props:
            props["color"] = hex_color(props["color"])
        runs.append((str(item["text"]), Style(**props)))
    return runs


def plain(text) -> str:
    """The visible characters of a rich text string."""
    if isinstance(text, (list, tuple)):
        return "".join(t for t, _ in runs_from_spec(text))
    return "".join(t for t, _ in parse(text))


def to_xml(text, family: str, *, bold=False, italic=False, mono="JetBrains Mono", size=10.0, link_color="#1d4ed8", code_color=None) -> str:
    """Render rich text to well-formed ReportLab paragraph XML."""
    runs = runs_from_spec(text) if isinstance(text, (list, tuple)) else parse(text)
    out = []
    for part, st in runs:
        base = mono if st.code else family
        name = font_name(base, bold or st.bold, italic or st.italic)
        pieces = []
        for chunk_index, chunk in enumerate(part.split("\n")):
            if chunk_index:
                pieces.append("<br/>")
            for font, piece in split_runs(chunk, name):
                pieces.append(f'<font name="{font}">{escape(piece)}</font>')
        body = "".join(pieces)
        attrs = ""
        color = st.color or (code_color if st.code else None)
        if color:
            attrs += f' color="{color}"'
        point = st.size or (size * 0.9 if st.code else None)
        if point:
            attrs += f' size="{point:.2f}"'
        if attrs:
            body = f"<font{attrs}>{body}</font>"
        if st.underline:
            body = f"<u>{body}</u>"
        if st.strike:
            body = f"<strike>{body}</strike>"
        if st.sup:
            body = f"<super>{body}</super>"
        if st.sub:
            body = f"<sub>{body}</sub>"
        if st.link:
            body = f'<a href={quoteattr(st.link)} color="{st.color or link_color}">{body}</a>'
        out.append(body)
    return "".join(out)
