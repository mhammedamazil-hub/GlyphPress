"""Block builders: each turns one validated block into flowables."""

from __future__ import annotations

from ..errors import SpecError
from . import business, data, media, tables, text

BUILDERS = {
    "heading": text.heading, "subtitle": text.subtitle, "paragraph": text.paragraph, "caption": text.caption,
    "footnote": text.footnote, "quote": text.quote, "list": text.bullet_list, "code": text.code, "callout": text.callout,
    "toc": text.toc, "appendix": text.appendix, "references": text.references, "page_break": text.page_break,
    "spacer": text.spacer_block, "stats": data.stats, "table": tables.table, "bar_chart": data.chart,
    "line_chart": data.chart, "pie_chart": data.chart, "donut_chart": data.chart, "comparison_chart": data.chart,
    "progress_group": data.progress_group, "timeline": data.timeline, "image": media.image, "svg": media.svg,
    "icon": media.icon, "shape": media.shape, "divider": media.divider, "card": media.card, "columns": media.columns,
    "sidebar": business.sidebar, "invoice": business.invoice, "signatures": business.signatures,
    "profile": business.profile, "experience": business.experience, "skills": business.skills,
}


def _grouped(blocks: list) -> list:
    """Merge neighbouring stats and progress bars; attach footnotes."""
    out: list = []
    for block in blocks:
        kind = block["type"]
        previous = out[-1] if out else None
        if kind == "stat":
            if previous and previous.get("_auto"):
                previous["items"].append(block)
            else:
                out.append({"type": "stats", "items": [block], "_auto": True})
        elif kind == "progress":
            if previous and previous["type"] == "progress_group":
                previous["items"].append(block)
            else:
                out.append({"type": "progress_group", "items": [block]})
        elif kind == "footnote" and previous and previous["type"] == "paragraph":
            out[-1] = {**previous, "_notes": [*previous.get("_notes", []), block["text"]]}
        else:
            out.append(block)
    return out


def build_blocks(ctx, blocks: list) -> list:
    flowables: list = []
    for block in _grouped(blocks):
        builder = BUILDERS.get(block["type"])
        if builder is None:
            raise SpecError(f"A '{block['type']}' block is a full page and cannot be nested inside another block.")
        flowables.extend(builder(ctx, block))
    return flowables
