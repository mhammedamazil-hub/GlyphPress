"""Tables with automatic column widths, wrapping and repeated headers."""

from __future__ import annotations

import re

from reportlab.lib.colors import HexColor
from reportlab.platypus import Table

from ..errors import SpecError
from ..typography.fonts import font_name, text_width
from ..typography.markup import plain
from ..utils import length

_NUMERIC = re.compile(r"^[\s(+\-\u2212\u2013]*[^\w\s]{0,3}\s*\d[\d,.\s']*\s*(%|[A-Za-z]{1,3}\.?|[^\w\s]{1,2})?\)?$")


def is_numeric(text: str) -> bool:
    return bool(_NUMERIC.match(text.strip())) if text.strip() else False


def _cell(value) -> dict:
    if isinstance(value, dict):
        cell = dict(value)
        unknown = set(cell) - {"text", "bold", "italic", "color", "background", "align", "colspan"}
        if unknown:
            raise SpecError(f"table: unknown cell key '{sorted(unknown)[0]}'. Valid keys: text, bold, italic, color, background, align, colspan.")
        cell["text"] = "" if cell.get("text") is None else cell["text"]
        return cell
    return {"text": "" if value is None else value if isinstance(value, list) else str(value)}


def normalise(headers, rows) -> tuple:
    """Accept lists of lists or lists of dicts and pad short rows."""
    if rows and isinstance(rows[0], dict) and not {"text"} & set(rows[0]):
        headers = headers or list(rows[0])
        rows = [[r.get(h, "") for h in headers] for r in rows]
    head = [_cell(h) for h in headers] if headers else None
    body = []
    for index, row in enumerate(rows):
        if not isinstance(row, (list, tuple)):
            raise SpecError(f"table: row {index} must be a list of cells, got {row!r:.60}.")
        body.append([_cell(v) for v in row])
    span = lambda r: sum(int(c.get("colspan", 1)) for c in r)  # noqa: E731
    count = max([span(r) for r in body] + [len(head or [])], default=0)
    if not count:
        raise SpecError("table: needs at least one row or header.")
    if head and any(span(r) > len(head) for r in body):
        bad = next(i for i, r in enumerate(body) if span(r) > len(head))
        raise SpecError(f"table: row {bad} has {span(body[bad])} cells but there are only {len(head)} headers.")
    for row in ([head] if head else []) + body:
        row.extend({"text": ""} for _ in range(count - span(row)))
    return head, body, count


def column_widths(head, body, count, total, fonts, size, pad_x, fixed=None, strong=(), upper=False) -> tuple:
    """Return (widths, font size) so the table fills ``total`` without clipping."""
    name, bold = fonts
    rows = [(r, bold if i in strong else name) for i, r in enumerate(body)]
    sample = rows if len(rows) <= 400 else rows[:200] + rows[-200:]

    def measure(point):
        natural, minimum = [0.0] * count, [0.0] * count
        for row, font in [(head, bold)] * bool(head) + sample:
            col = 0
            for cell in row:
                span = int(cell.get("colspan", 1))
                if span == 1:
                    text = plain(cell["text"])
                    if upper and row is head:
                        text = text.upper()
                    used = bold if cell.get("bold") else font
                    lines = text.split("\n")
                    natural[col] = max(natural[col], max(text_width(l, used, point) for l in lines))
                    words = max(text.split(), key=len, default="")
                    minimum[col] = max(minimum[col], text_width(words, used, point))
                col += span
        extra = 2 * pad_x + 1.0
        return [n + extra for n in natural], [min(m + extra, max(total * 0.45, 60)) for m in minimum]

    if fixed:
        if len(fixed) != count:
            raise SpecError(f"table: 'widths' has {len(fixed)} values but the table has {count} columns.")
        if all(isinstance(v, (int, float)) for v in fixed):
            scale = sum(fixed)
            return [total * v / scale for v in fixed], size
        values = [length(v, total, "widths") for v in fixed]
        scale = min(1.0, total / sum(values))
        return [v * scale for v in values], size
    point = size
    while True:
        natural, minimum = measure(point)
        if sum(minimum) <= total or point <= 6.2:
            break
        point = max(6.2, point * 0.93)
    if sum(minimum) > total:
        return [total * m / sum(minimum) for m in minimum], point
    if sum(natural) <= total:
        spare = total - sum(natural)
        weights = [n**0.8 for n in natural]
        return [n + spare * w / sum(weights) for n, w in zip(natural, weights)], point
    spare = total - sum(minimum)
    wants = [max(n - m, 0) ** 0.75 for n, m in zip(natural, minimum)]
    widths = [m + spare * w / sum(wants) for m, w in zip(minimum, wants)]
    # Do not give a column more than it can use; hand the rest to the others.
    for _ in range(3):
        over = [max(0.0, w - n) for w, n in zip(widths, natural)]
        short = [max(0.0, n - w) for w, n in zip(widths, natural)]
        if sum(over) < 0.5 or sum(short) == 0:
            break
        widths = [w - o + sum(over) * s / sum(short) for w, o, s in zip(widths, over, short)]
    return widths, point


def table(ctx, b) -> list:
    head, body, count = normalise(b.get("headers"), b["rows"])
    look = {**ctx.t.table_look(ctx)}
    if b.get("zebra") is not None:
        look["zebra"] = ctx.theme.surface if b["zebra"] else None
    if b.get("borders"):
        look["grid"] = b["borders"]
    size = b.get("font_size") or look["size"] * ctx.k
    family, head_family = look["font"], look["head_font"]
    fonts = (font_name(family), font_name(head_family, True))
    pad_x, pad_y = look["pad"]
    if count > 7:
        pad_x *= 0.6
    highlight = {int(i) for i in b.get("highlight", [])}
    bad = [i for i in highlight if not -len(body) <= i < len(body)]
    if bad:
        raise SpecError(f"table: highlight row {bad[0]} does not exist. Rows are numbered 0 to {len(body) - 1}.")
    highlight = {i % len(body) for i in highlight} if body else set()
    strong_rows = highlight | ({len(body) - 1} if b.get("total_row") and body else set())
    widths, size = column_widths(head, body, count, ctx.width, fonts, size, pad_x, b.get("widths"), strong_rows, look["head_upper"])

    aligns = []
    given = b.get("align") or []
    for col in range(count):
        if col < len(given) and given[col] in ("left", "center", "right"):
            aligns.append(given[col])
            continue
        values = [plain(r[col]["text"]) for r in body if col < len(r) and plain(r[col]["text"]).strip() not in ("", "-", "\u2013", "\u2014", "n/a")]
        aligns.append("right" if values and col > 0 and sum(is_numeric(v) for v in values) >= 0.7 * len(values) else "left")

    head_fill = b.get("header_color") and ctx.theme.color(b["header_color"]) or look["head_fill"]
    head_ink = ctx.theme.on(head_fill) if head_fill else look["head_color"]
    data, commands = [], []
    offset = 1 if head else 0

    def add_row(cells, r, header=False, strong=False, ink=None):
        row, col = [], 0
        for cell in cells:
            span = int(cell.get("colspan", 1))
            align = cell.get("align") or aligns[min(col, count - 1)]
            text = cell["text"]
            if header and look["head_upper"] and isinstance(text, str):
                text = text.upper()
            row.append(ctx.para(text, head_family if header else family, look["head_size"] * ctx.k * size / (look["size"] * ctx.k) if header else size,
                                cell.get("color") and ctx.theme.color(cell["color"]) or (head_ink if header else ink), bold=header or strong or cell.get("bold", False),
                                italic=cell.get("italic", False), align=align, leading=1.32))
            row += [""] * (span - 1)
            if span > 1:
                commands.append(("SPAN", (col, r), (col + span - 1, r)))
            if cell.get("background"):
                commands.append(("BACKGROUND", (col, r), (col + span - 1, r), HexColor(ctx.theme.color(cell["background"]))))
            col += span
        data.append(row)

    if head:
        add_row(head, 0, header=True)
        if head_fill:
            commands.append(("BACKGROUND", (0, 0), (-1, 0), HexColor(head_fill)))
        commands.append(("VALIGN", (0, 0), (-1, 0), "BOTTOM"))
    total_row = b.get("total_row", False) and body
    for i, cells in enumerate(body):
        r, last = i + offset, i == len(body) - 1
        ink, strong = None, False
        if total_row and last:
            strong = True
            if look["total_fill"]:
                commands.insert(0, ("BACKGROUND", (0, r), (-1, r), HexColor(look["total_fill"])))
                ink = ctx.theme.on(look["total_fill"])
        elif i in highlight:
            commands.insert(0, ("BACKGROUND", (0, r), (-1, r), HexColor(look["highlight"])))
            commands.append(("LINEBEFORE", (0, r), (0, r), 2.2, HexColor(ctx.theme.accent)))
            strong = True
        elif look["zebra"] and i % 2 == 1:
            commands.insert(0, ("BACKGROUND", (0, r), (-1, r), HexColor(look["zebra"])))
        add_row(cells, r, strong=strong, ink=ink)

    line = HexColor(look["line"])
    commands += [
        ("LEFTPADDING", (0, 0), (-1, -1), pad_x), ("RIGHTPADDING", (0, 0), (-1, -1), pad_x),
        ("TOPPADDING", (0, 0), (-1, -1), pad_y), ("BOTTOMPADDING", (0, 0), (-1, -1), pad_y + 0.5),
        ("VALIGN", (0, offset), (-1, -1), "MIDDLE"),
    ]
    if look["flush"]:
        commands += [("LEFTPADDING", (0, 0), (0, -1), 0), ("RIGHTPADDING", (-1, 0), (-1, -1), 0)]
    if look["grid"] == "horizontal" and len(data) > 1:
        commands.append(("LINEBELOW", (0, offset), (-1, -2), 0.5, line))
    elif look["grid"] == "grid":
        commands.append(("GRID", (0, 0), (-1, -1), 0.5, line))
    if look["top_rule"]:
        commands.append(("LINEABOVE", (0, 0), (-1, 0), look["top_rule"], HexColor(look["rule_color"])))
    if look["head_rule"] and head:
        commands.append(("LINEBELOW", (0, 0), (-1, 0), look["head_rule"], HexColor(look["rule_color"])))
    if look["bottom_rule"]:
        commands.append(("LINEBELOW", (0, -1), (-1, -1), look["bottom_rule"], HexColor(look["rule_color"])))
    if total_row and not look["total_fill"]:
        commands.append(("LINEABOVE", (0, -1), (-1, -1), 1.0, HexColor(look["rule_color"])))
    extra = {}
    if look["radius"]:
        extra["cornerRadii"] = [look["radius"]] * 4
        commands.append(("BOX", (0, 0), (-1, -1), 0.7, line))
    flow = Table(data, colWidths=widths, repeatRows=offset, splitInRow=1, style=commands, **extra)
    flow.hAlign = "LEFT"
    before = []
    number = f"Table {ctx.count('table')}. " if ctx.t.numbered_captions and (b.get("title") or b.get("caption")) and not ctx.depth else ""
    title = b.get("title") or (b.get("caption") if ctx.t.caption_above else None)
    if title:
        before = ctx.t.figure_title(ctx, title, number)
        for item in before:
            item.gp_heading = True
    after = ctx.size * 1.3 * ctx.sp
    tail = b.get("caption") if b.get("caption") != title else None
    flow.spaceBefore, flow.spaceAfter = ctx.size * (0.2 if before else 1.2), 5 if tail else after
    out = [*before, flow]
    if tail:
        out.append(ctx.para(tail, ctx.t.caption_font or ctx.label, ctx.size * 0.82, "muted", italic=ctx.t.caption_italic, leading=1.4, after=after))
    ctx.after_heading = 0
    return out
