"""Invoice, signature and resume blocks."""

from __future__ import annotations

from ..assets import draw_icon
from ..errors import SpecError
from ..renderer.flow import Box, Columns, Drawn
from ..typography import _set_fill, _set_stroke
from ..typography.fonts import draw_text, font_name, text_width
from .media import Picture
from .tables import table


def _lines(value) -> list[str]:
    if value is None:
        return []
    if isinstance(value, dict):
        return [str(v) for v in value.values() if v not in (None, "")]
    if isinstance(value, (list, tuple)):
        return [str(v) for v in value]
    return str(value).split("\n")


def money(value: float, currency: str) -> str:
    sign = "-" if value < 0 else ""
    text = f"{abs(value):,.2f}"
    return f"{sign}{currency}{'' if len(currency) == 1 else ' '}{text}"


def invoice_totals(b: dict) -> dict:
    """Validated line items and totals. Pure arithmetic, easy to test."""
    rows, subtotal = [], 0.0
    for i, item in enumerate(b["items"]):
        if isinstance(item, (list, tuple)):
            item = dict(zip(("description", "quantity", "price"), item))
        if not isinstance(item, dict) or "description" not in item:
            raise SpecError(f"invoice: item {i} must be an object like {{\"description\": \"Design\", \"quantity\": 2, \"price\": 500}}.")
        unknown = set(item) - {"description", "quantity", "price", "note"}
        if unknown:
            raise SpecError(f"invoice: item {i} has unknown key '{sorted(unknown)[0]}'. Valid keys: description, quantity, price, note.")
        try:
            quantity, price = float(item.get("quantity", 1)), float(item.get("price", 0))
        except (TypeError, ValueError):
            raise SpecError(f"invoice: item {i} needs numeric quantity and price.") from None
        amount = round(quantity * price, 2)
        subtotal += amount
        rows.append({"description": str(item["description"]), "note": item.get("note"), "quantity": quantity, "price": price, "amount": amount})
    discount, shipping = float(b.get("discount", 0)), float(b.get("shipping", 0))
    taxable = round(subtotal - discount, 2)
    tax = round(taxable * float(b.get("tax_rate", 0)) / 100, 2)
    return {"items": rows, "subtotal": round(subtotal, 2), "discount": discount, "tax": tax, "shipping": shipping, "total": round(taxable + tax + shipping, 2)}


def invoice(ctx, b) -> list:
    totals, currency, th = invoice_totals(b), b.get("currency", "$"), ctx.theme
    seller, client = _lines(b.get("seller")), _lines(b.get("client"))
    k = ctx.size

    def party(lines, title=None):
        flows = [ctx.para(title.upper(), ctx.label, k * 0.76, "muted", bold=True, after=3)] if title else []
        for i, line in enumerate(lines):
            flows.append(ctx.para(line, None, k * (1.12 if i == 0 else 0.95), "text" if i == 0 else "muted", bold=i == 0, leading=1.45))
        return flows

    left = []
    if b.get("logo"):
        picture = Picture(b["logo"])
        height = 40.0
        left.append(Drawn(height, lambda c, w, h: picture.draw(c, 0, 0, w, h), width=min(height * picture.width / picture.height, 160), after=8))
    left += party(seller)
    right = [ctx.para("INVOICE", ctx.display, k * 2.9, th.primary, bold=True, align="right", leading=1.05, after=k * 0.5),
             ctx.para(f"No. **{b['number']}**", None, k, align="right")]
    for name, key in (("Issued", "date"), ("Due", "due")):
        if b.get(key):
            right.append(ctx.para(f"{name} **{b[key]}**", None, k, align="right"))
    if b.get("status"):
        status = b["status"].upper()
        tone = th.success if status == "PAID" else th.danger if status == "OVERDUE" else th.warning
        name = font_name(ctx.label, True)
        width = text_width(status, name, k * 0.82) + 18

        def badge(c, w, h):
            _set_fill(c, th.tint(tone, 0.84))
            c.roundRect(0, 0, w, h, h / 2, stroke=0, fill=1)
            draw_text(c, w / 2, h / 2 - k * 0.29, status, name, k * 0.82, tone, "center")

        right.append(Drawn(k * 1.7, badge, width=width, align="right", before=5))
    out = [Columns([left, right], [1.2, 1], 24, after=k * 2.2)]
    if client:
        def panel(c, w, h, first, last):
            _set_fill(c, th.surface)
            c.roundRect(0, 0, w, h, ctx.t.radius, stroke=0, fill=1)

        due = [ctx.para("AMOUNT DUE", ctx.label, k * 0.76, "muted", bold=True, align="right", after=3),
               ctx.para(money(totals["total"], currency), ctx.display, k * 1.9, th.primary, bold=True, align="right", leading=1.2)]
        out.append(Box([Columns([party(client, "Bill to"), due], [1.2, 1], 24)], (k * 1.4, k * 1.4, k * 1.2, k * 1.2), panel, after=k * 1.8))
    rows = [[item["description"] + (f"<br/><font color=\"{th.muted}\" size=\"{k * 0.82:.1f}\">{item['note']}</font>" if item["note"] else ""),
             f"{item['quantity']:g}", money(item["price"], currency), money(item["amount"], currency)] for item in totals["items"]]
    out += table(ctx, {"headers": ["Description", "Qty", "Unit price", "Amount"], "rows": rows, "align": ["left", "right", "right", "right"], "widths": [5, 1, 1.8, 1.9]})
    lines = [("Subtotal", totals["subtotal"])]
    if totals["discount"]:
        lines.append(("Discount", -totals["discount"]))
    if b.get("tax_rate"):
        lines.append((f"{b.get('tax_label', 'Tax')} ({b['tax_rate']:g}%)", totals["tax"]))
    if totals["shipping"]:
        lines.append(("Shipping", totals["shipping"]))
    row = k * 1.9

    def draw_totals(c, w, h):
        y = h - row
        for name, value in lines:
            draw_text(c, 0, y + row * 0.3, name, font_name(ctx.body), k, th.muted)
            draw_text(c, w - 8, y + row * 0.3, money(value, currency), font_name(ctx.body), k, th.text, "right")
            y -= row
        _set_fill(c, th.primary)
        c.roundRect(-10, 0, w + 10, row * 1.4, min(ctx.t.radius, 6), stroke=0, fill=1)
        ink = th.on(th.primary)
        draw_text(c, 0, row * 0.48, "Total", font_name(ctx.label, True), k * 1.1, ink)
        draw_text(c, w - 8, row * 0.48, money(totals["total"], currency), font_name(ctx.label, True), k * 1.2, ink, "right")

    out.append(Drawn(row * (len(lines) + 1.5), draw_totals, width=min(ctx.width * 0.46, 250), align="right", after=k * 2))
    notes = []
    if b.get("payment"):
        notes.append([ctx.para("PAYMENT DETAILS", ctx.label, k * 0.76, "muted", bold=True, after=3), *[ctx.para(x, None, k * 0.95, leading=1.5) for x in _lines(b["payment"])]])
    if b.get("notes"):
        notes.append([ctx.para("NOTES", ctx.label, k * 0.76, "muted", bold=True, after=3), ctx.para(b["notes"], None, k * 0.95, leading=1.5)])
    if notes:
        out.append(Columns(notes, None, 28, after=k))
    return out


def signatures(ctx, b) -> list:
    people = []
    for i, item in enumerate(b["items"]):
        item = {"name": item} if isinstance(item, str) else item
        if not isinstance(item, dict) or "name" not in item:
            raise SpecError(f"signatures: item {i} must be a name or an object like {{\"name\": \"A. Rao\", \"role\": \"Director\"}}.")
        people.append(item)
    pictures = [Picture(p["image"]) if p.get("image") else None for p in people]
    per_row = max(1, min(3, len(people), int(ctx.width // 130)))
    out = []
    for start in range(0, len(people), per_row):
        chunk = list(zip(people, pictures))[start : start + per_row]

        def draw(c, w, h, chunk=chunk):
            cell = w / per_row
            for i, (person, picture) in enumerate(chunk):
                x, width, y = i * cell, cell - 24, ctx.size * 3.4
                if picture:
                    picture.draw(c, x, y + 3, min(width, 140), h - y - 6)
                _set_stroke(c, ctx.theme.muted)
                c.setLineWidth(0.7)
                c.line(x, y, x + width, y)
                draw_text(c, x, y - ctx.size * 1.35, person["name"], font_name(ctx.label, True), ctx.size, ctx.theme.text)
                draw_text(c, x, y - ctx.size * 2.6, person.get("role", ""), font_name(ctx.label), ctx.size * 0.86, ctx.theme.muted)
                draw_text(c, x + width, y - ctx.size * 1.35, person.get("date", "Date:            "), font_name(ctx.label), ctx.size * 0.86, ctx.theme.muted, "right")

        out.append(Drawn(ctx.size * 8.6, draw, before=ctx.size, after=ctx.size * 0.8))
    return out


_CONTACT_ICONS = (("@", "mail"), ("linkedin", "link"), ("github", "link"), ("http", "globe"), ("www", "globe"), (".com", "globe"), (".dev", "globe"), (".io", "globe"))


def contact_icon(text: str) -> str:
    lowered = text.lower()
    for needle, name in _CONTACT_ICONS:
        if needle in lowered:
            return name
    return "phone" if sum(ch.isdigit() for ch in text) >= 7 else "pin"


def contact_rows(ctx, items, color="text", size=None) -> list:
    size = size or ctx.size * 0.9
    rows = []
    for item in items:
        text = str(item)
        mark = Drawn(size * 1.25, lambda c, w, h, n=contact_icon(text): draw_icon(c, n, 0, 0, h, ctx.theme.accent), width=size * 1.25)
        rows.append(Columns([[mark], [ctx.para(text, None, size, color, leading=1.35)]], [size * 1.25, max(ctx.width - size * 1.25 - 6, 30)], 6, after=size * 0.45, valign="middle"))
    return rows


def profile(ctx, b) -> list:
    return ctx.t.profile(ctx, b)


def experience(ctx, b) -> list:
    k = ctx.size
    place = " \u00b7 ".join(x for x in (b.get("company"), b.get("location")) if x)
    tone = ctx.theme.accent if ctx.theme.dark else ctx.theme.secondary
    left = [ctx.para(b["role"], ctx.label, k * 1.08, bold=True, leading=1.35)]
    if place:
        left.append(ctx.para(place, ctx.label, k * 0.95, tone, leading=1.4))
    period = [ctx.para(b["period"], ctx.label, k * 0.88, "muted", align="right", leading=1.5)] if b.get("period") else []
    head = Columns([left, period], [3, 1.25], 10, after=k * 0.35) if period else Box(left, after=k * 0.35)
    head.gp_heading = True
    out = [head]
    if b.get("text"):
        out.append(ctx.para(b["text"], None, k * 0.97, after=k * 0.3))
    if b.get("points"):
        from .text import bullet_list

        out += bullet_list(ctx, {"items": b["points"]})
    out[-1].spaceAfter = k * 1.25 * ctx.sp
    ctx.after_heading = 0
    return out


def skills(ctx, b) -> list:
    items, k, out = b["items"], ctx.size, []
    if b.get("title"):
        out.append(ctx.para(b["title"], ctx.label, k * 0.95, bold=True, after=k * 0.5))
    if isinstance(items, dict):
        from .data import progress_group

        return out + progress_group(ctx, {"items": [{"label": str(n), "value": float(v)} for n, v in items.items()]})
    names = [str(i) for i in (items if isinstance(items, (list, tuple)) else str(items).split(","))]
    name, size = font_name(ctx.label), k * 0.88
    height, rows, x = size * 2.05, [[]], 0.0
    for text in names:
        text = text.strip()
        width = min(text_width(text, name, size) + size * 1.7, ctx.width)
        if x + width > ctx.width and rows[-1]:
            rows.append([])
            x = 0.0
        rows[-1].append((x, width, text))
        x += width + 5

    def draw(c, w, h):
        for r, row in enumerate(rows):
            y = h - height - r * (height + 5)
            for x, width, text in row:
                _set_fill(c, ctx.theme.tint(ctx.theme.secondary, 0.86))
                c.roundRect(x, y, width, height, min(ctx.t.radius, height / 2), stroke=0, fill=1)
                draw_text(c, x + width / 2, y + height / 2 - size * 0.35, text, name, size, ctx.theme.text, "center")

    ctx.after_heading = 0
    return [*out, Drawn(len(rows) * (height + 5), draw, after=k * 1.1 * ctx.sp)]


def sidebar(ctx, b) -> list:
    if ctx.t.has_sidebar and not ctx.depth:
        ctx.sidebars.extend(b["blocks"])
        return []
    pad = ctx.t.card_pad
    paint = ctx.t.card_paint(ctx, ctx.theme.accent)
    return [Box(ctx.build(b["blocks"], ctx.width - 2 * pad), (pad, pad, pad, pad), paint, before=2, after=ctx.size * 1.2 * ctx.sp)]
