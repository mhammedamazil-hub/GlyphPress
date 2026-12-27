# Templates and themes

A **template** decides layout and typography. A **theme** decides colours. Every template works with every theme.

```python
from glyphpress import Document

Document(title="Report", template="executive", theme="forest").add_heading("Hello").save("report.pdf")
```

`glyphpress.templates()` and `glyphpress.themes()` return the current lists.

## Templates

| name | page | type | composition | default theme |
|---|---|---|---|---|
| `executive` | A4 | Newsreader Display, Inter | dark cover with arcs or photo, gold rules above headings, cards with a top bar, centred quotes | `midnight` |
| `minimal` | A4 | Inter Light, Inter | wide left margin that holds second-level headings, hairlines, no fills, figures without boxes | `mono` |
| `modern` | A4 | Space Grotesk, Inter | gradient cover, rounded tinted cards with icons, chart panels, pill page numbers | `cobalt` |
| `academic` | A4 | EB Garamond | centred title page, numbered sections, justified text with indents, ruled tables, numbered figures and tables | `slate` |
| `magazine` | A4, 2 columns | Fraunces, Newsreader, Archivo Narrow | masthead cover, headlines across both columns, drop caps, column rule, statistics as large figures | `ember` |
| `financial` | A4 | Archivo Narrow, Archivo | full-width section bars, ticker strip for figures, dense tables with tabular digits, boxed charts | `forest` |
| `portfolio` | A4 landscape | Manrope, Inter | dark pages, project title in a left rail, full-width images, very large figures | `noir` |
| `proposal` | A4 | Source Serif 4, Inter | split cover, coloured spine with vertical title, large section numbers, figures in one band | `sand` |
| `invoice` | A4 | Inter | letterhead bar, amount-due panel, calculated totals, payment details | `slate` |
| `resume` | A4 | Manrope, Inter | dark side column for contact and skills, main column for experience | `ocean` |

Notes:

- `magazine` and `portfolio` start a new page for each level 1 heading. Use level 2 for sections inside an article or project.
- `academic` numbers headings, figures and tables. Turn heading numbers off for one heading with `numbered=False`.
- `resume` puts `add_sidebar()` blocks in the side column. Other templates show them as a card.
- Aliases: `cv`, `business`, `report`, `paper`, `finance`.

## Themes

| light | character |
|---|---|
| `midnight` | navy and gold |
| `ocean` | deep teal and aqua |
| `forest` | green and amber |
| `ember` | brick red and yellow |
| `slate` | grey blue and sky blue |
| `violet` | purple and pink |
| `cobalt` | strong blue and orange |
| `mono` | black and grey |
| `sand` | brown and terracotta on cream |
| `rose` | wine red and teal |

| dark | character |
|---|---|
| `noir` | near black, ivory and orange |
| `nightfall` | dark blue, mint and indigo |

## Change the colours

```python
from glyphpress import Document

Document(theme="ocean", colors={"accent": "#e4572e"}).add_heading("One colour changed").save("report.pdf")
Document(theme={"base": "mono", "primary": "#5b2333", "accent": "#c9973f"}).add_heading("Own theme").save("report.pdf")
```

Roles: `primary`, `secondary`, `accent`, `text`, `muted`, `background`, `surface`, `border`, `success`, `warning`, `danger`, `info`, and `chart` (a list of colours).

## Make your own template

Subclass `Template`, or one of the built-in classes, and override what should differ. All drawing goes through ReportLab canvases, and the methods to override are in `glyphpress/templates/base.py`.

```python
from glyphpress import Document, Template, register_template

class Memo(Template):
    name = "memo"
    description = "Plain internal memo."
    margins = (90, 90, 90, 80)      # left, right, top, bottom
    body_font = "Newsreader"
    heading_font = "Newsreader"
    h_sizes = (20, 14, 12, 11)

    def default_footer(self, ctx):
        return {"center": "Internal, page {page}"}

register_template(Memo)
Document(title="Memo", template="memo").add_heading("Parking").add_paragraph("The north gate opens at 7.").save("memo.pdf")
```
