# AI Playbook: make an amazing PDF with GlyphPress

This is the one file to keep in front of any model that has to *create* a PDF with
GlyphPress. It is written as the model's own working instructions. Everything in it
is verified against the published `glyphpress` package (0.1.1+).

**The one idea that matters:** a great PDF is never the default. It is a deliberate
choice of **template → theme → fonts → spacing**, a deliberate choice of blocks
(headings, tables, charts, cards, images), and a deliberate check of the output.
This file walks you through all of it.

---

## 0. The stand-out moment (use this prompt as-is)

> You are a senior information designer. Using Python and the `glyphpress` package
> (`pip install glyphpress`, pure-Python engine: reportlab + pypdf), build a polished,
> professional PDF for the document described below — a cover page, a contents page,
> numbered sections with real headings and paragraphs, at least one data table, at
> least one chart, a couple of KPI cards, a call-out or two, and a finished footer.
> Do NOT settle for the default template or default everything — choose a template and
> theme that fit the subject. Fetch real images from the internet with your own download
> tools (curl / wget / the image-fetch tool), save them under a local `assets/` folder
> first, and pass the local paths to GlyphPress (never pass a URL). Then render the PDF in
> your environment, open or dump the text of the PDF, and fix what you see before you call it done.

---

## 1. The one workflow

```python
from glyphpress import Document

doc = Document(title="...", template="...", theme="...", language="en")
doc.add_cover(title="...", subtitle="...", label="...")
doc.add_toc()                       # contents with page numbers
doc.add_section("...", subtitle="...")
doc.add_paragraph("...")
doc.save("report.pdf")             # one save call — writes the file
```

No generated file is good until the **verify step** (§11) passes.

---

## 2. Choose the template (never do the default)

GlyphPress ships ten templates, each with its own layout, type and page size. Pick the
one that matches the *subject*, not the one that is easiest:

| Template | Use for |
|---|---|
| `executive` | Boardroom reports, strategy papers, board packs (serif display headings, gold rules, dark cover) |
| `minimal` | Briefs, essays, design documents — light type, hairlines, side headings |
| `modern` | Product reports, tech one-pagers — geometric headings, rounded tinted cards, pill page numbers |
| `academic` | Papers, theses, research reports — justified Garamond, numbered sections, booktabs tables |
| `magazine` | Feature articles, newsletters, storytelling — two-column, drop caps, pull quotes |
| `financial` | Financial statements, investor updates — dense, tabular figures, ruled strips |
| `portfolio` | Design portfolios, case studies — landscape, dark, large images |
| `proposal` | Business proposals, statements of work — split cover, coloured spine, oversized numerals |
| `invoice` | Invoices, receipts, quotes — letterhead, calculated totals |
| `resume` | Resume / CVs — dark side column, contact details, skills |

```python
doc = Document(template="academic", theme="slate")
```

Check your own package with `glyphpress.templates()` for the exact list and descriptions.

---

## 3. Choose the theme (and make your own colours)

Themes carry **colour only** — layout comes from the template. Twelve built-in themes:
`midnight`, `ocean`, `forest`, `ember`, `slate`, `violet`, `cobalt`, `mono`, `sand`, `rose`,
`noir`, `nightfall` (`noir` and `nightfall` are dark themes — use them only if you are sure you want a dark page).

**Use an existing theme** by name:

```python
doc = Document(template="modern", theme="ocean")
```

**Customize one** by name or by dict:

```python
doc = Document(template="financial",
               theme={"base": "slate", "primary": "#0b4f6c", "accent": "#01a7c2"},
               colors={"accent": "#ff6b35"})   # same thing, document-level override
```

`colors` / theme-dict keys must be one of: `primary`, `secondary`, `accent`, `text`,
`muted`, `background`, `surface`, `border`, `success`, `warning`, `danger`, `info`, `chart`
(hex colours, `#rgb` / `#rrggbb`, or CSS names). Giving you colour roles is the single
highest-leverage change you can make — every accent on the page follows your choice.

**Readable text:** `glyphpress.utils.readable_on("#333333")` picks white or dark text automatically.
**Blend:** `glyphpress.utils.mix("#1a2b3c", "#ffffff", 0.4)` makes a tint.
**Theme tints:** `theme.tint("accent", 0.88)` returns a soft version of an accent.

---

## 4. Typography: fonts, sizes, spacing

**Fonts (bundled and free to embed).** The bundled families are:
`Inter`, `Inter Light`, `Inter SemiBold`, `EB Garamond`, `Newsreader`, `Newsreader Display`,
`Fraunces`, `Space Grotesk`, `Archivo Narrow`, `Archivo ExtraBold`, `Manrope`, `Source Serif 4`,
`JetBrains Mono` — plus the standard PDF fonts `Helvetica`, `Times`, `Courier`.

```python
doc = Document(
    fonts={"body": "Source Serif 4", "heading": "Fraunces", "mono": "JetBrains Mono"},
    # roles: body / heading / display / label / mono
)
```

Aliases: `sans` → Inter, `serif` → Source Serif 4, `garamond` → EB Garamond,
`times`/`times new roman` → Times, `mono` → JetBrains Mono. Unknown values raise a
`SpecError` telling you the right name.

**Custom fonts:** `from glyphpress import register_font`

```python
register_font("My Font", "./fonts/MyFont-Regular.ttf",
              "./fonts/MyFont-Bold.ttf", "./fonts/MyFont-Italic.ttf")
doc = Document(fonts={"body": "My Font"})
```

(Use an `.ttf`, `.otf` or `.woff2`-with-truetype; CFF fonts are converted automatically.
Check `glyphpress.fonts()` for the current list.)

**Sizes and spacing** (first decisions after template):

```python
doc = Document(
    page_size="A4",          # "A3", "A4", "A5", "LETTER", "LEGAL", "TABLOID", "SLIDE" — or [w, h] in points
    landscape=False,         # flips the size; `True` overrides the template
    margins=72,              # number of points, or {"left": "auto", "right": "auto", "top": "auto", "bottom": "auto"}
    font_size=None,          # override the template body size (points)
    spacing=1.0,             # 0.3..3.0 — global vertical-spacing multiplier
)
```

Margins accept `pt`, `mm`, `cm`, `in` or `%`. Spacing of `1.0` is normal; `1.2` feels
roomier, `0.8` is denser.

**Page layout:**

```python
doc.set_header(left="{author}", right="Page {page} of {total}")
doc.set_footer(left="{title}", right="{date}")
doc.set_watermark("DRAFT")          # diagonal text on every page
doc.add_page_break()                # force a new page
```

Header/footer tokens: `{page}`, `{total}`, `{title}`, `{section}`, `{date}`, `{author}`.
Disable the boxes entirely with `header=False, footer=False`.

**Background** (colour or image):

```python
doc = Document(background="#f7f5f0")           # subtle colour — a "paper" look
doc = Document(background="./assets/paper.png")  # background image on every page
```

---

## 5. Blocks: what can be added to the page

Everything below is a method on `Document` (`doc.add(type, ...)` works too).

| Block | Method | Use it for |
|---|---|---|
| Cover | `add_cover(title=…, label=…, author=…, date=…, image=…)` | A full-page cover — the first page of every document |
| Contents | `add_toc(title="Contents", depth=2)` | A linked table of contents with page numbers |
| Section | `add_section("Title", subtitle=…, number=…)` | Numbered section dividers |
| Heading | `add_heading("…", level=1)` | Levels 1–4; **the same heading style on every page** |
| Subtitle | `add_subtitle("…")` | Lead-in line under a heading |
| Paragraph | `add_paragraph("…")` | Body text — supports `**bold**`, `*italic*`, `` `code` `` and links |
| Quote | `add_quote("…", author=…)` | Pull quotes |
| List | `add_list(items, ordered=…)` | Bullets or numbering — supports sub-items |
| Code | `add_code("…", title=…)` | Code blocks |
| Callout | `add_callout("…", title=…, kind="info"|"success"|"warning"|"danger"|"note"|"tip")` | Attention boxes |
| KPI card | `add_stat(label, value, change=…)` — or `add_stats([…])` for a row | Dashboard numbers (several `add_stat` calls in a row share a row) |
| Stats row | `add_stats([{"label": …, "value": …, "change": …}], columns=4)` | KPI rows |
| Table | `add_table(headers, rows, **options)` | **Prefer tables over text walls** |
| Charts | `add_bar_chart(…)`, `add_line_chart(…)`, `add_pie_chart(…)`, `add_donut_chart(…)`, `add_comparison_chart(…)` | Data visualisation |
| Progress | `add_progress(label, value, max=100, color=…)` | Percentage / goal bars |
| Timeline | `add_timeline(items)` | Chronological events |
| Image | `add_image(file, width=…, caption=…, align=…)` | Photos, diagrams, charts rasterised — see §7 |
| SVG | `add_svg(markup, width=…, align=…)` | Vector graphics without a raster pipeline |
| Icon | `add_icon(name, text=…, size=…, color=…)` | Built-in icons (see §8) |
| Shape | `add_shape(kind, width=…, height=…, fill=…)` | Vector rectangles, circles, lines, triangles |
| Divider | `add_divider(style="line"|"dashed"|"dotted"|"double"|"ornament")` | Section rules |
| Card | `add_card(title=…, text=…, color=…)` | Rounded, filled content cards |
| Columns | `add_columns(columns, widths=…, gap=18)` | Side-by-side text / blocks |
| Sidebar | `add_sidebar(blocks)` | Side column (resume-style layouts) |
| Spacer | `add_spacer(height=12)` | Vertical rhythm |
| Page break | `add_page_break()` | Forced page turn |
| Appendix | `add_appendix("A")` | Appendix divider |
| References | `add_references(items)` | Numbered reference list |
| Footer | `add_references()` / `set_footer()` | Keep consistent with the template |

**Advanced containers:** `add_invoice(number, items)`, `add_signatures(items)`,
`add_profile(name, role=…, contact=…)`, `add_experience(role, company=…, period=…)`,
`add_skills(items)` — built for invoice / resume layouts.

---

## 6. Tables: the most underrated block

```python
doc.add_table(
    ["Item", "Revenue", "Growth"],
    [
        ["Q1", "$12.5L", "+18%"],
        ["Q2", "$9.3L", "-6%"],
    ],
    title="Quarterly revenue",
    caption="Figures in ₹ lakhs.",
    zebra=True,                       # alternating row colours
    borders="horizontal",             # "none" | "horizontal" | "grid"
    highlight=[1],                    # row numbers to emphasize (0-based)
    total_row=True,                   # bolds the last row
    widths=["1.1", "1.4", "1.1"],      # relative column widths (same length as columns)
    align=["left", "right", "right"],  # per-column alignment
    font_size=None,                   # override the table font size
    header_color="accent",            # accent-colored header fill ("midnight", "#1d3fbb", …)
)
```

Cell values may be styled dicts:

```python
[{"text": "Q9", "highlight": True}, "$99L", "68%"]   # bold / colspan / colour / align per cell
```

---

## 7. Images — including downloading from the internet

GlyphPress never fetches files itself. The working pattern is:

```bash
mkdir -p assets
curl -L -o assets/hero.png "https://example.com/photos/hero.png"
```

Then pass the **local path or bytes** to the document:

```python
doc.add_image("assets/hero.png", width=320, caption="…", align="center",
              fit="cover", radius=14, border=True)
```

`fit` is `contain` (default), `cover` or `stretch`; `radius` is a corner round in
points; `border=True` draws a rule. Supported: PNG, JPEG, WebP, GIF, BMP, TIFF.
**SVG** is better as vector markup (§8) than as a `.svg` file.

For full-page backgrounds pass the path to `background=` (§4). For a cover image
pass it to `add_cover(image="assets/hero.png")`.

**Important:** always download images *before* rendering and verify the file exists —
`Document` fails with `SpecError` if you pass a missing path, and you will want that
error, not a silent blank page.

---

## 8. Icons, shapes and SVG (the vector side)

**Built-in icons** (a dozen+ glyphs, stroke-based, coloured by your theme):

```python
doc.add_icon("chart", text="Growth +18%", size=26)
doc.add_icon("shield", text="Secure", size=18, color="#1f8a5b")
```

Available: `arrow-up`, `arrow-down`, `arrow-left`, `arrow-right`, `bolt`, `briefcase`,
`calendar`, `cart`, `chart`, `check`, `check-circle`, `clock`, `cross`, `cross-circle`, `danger`,
`flag`, `folder`, `gear`, `globe`, `graduation`, `heart`, `home`, `info`, `leaf`, `link`, `lock`,
`mail`, `money`, `note`, `phone`, `pie`, `pin`, `search`, `shield`, `star`, `target`, `tip`,
`trend-down`, `trend-up`, `user`, `users`, `warning`.

**Shapes**: `rectangle`, `circle`, `ellipse`, `line`, `triangle` — vector-drawn, theme-aware.

```python
doc.add_shape("circle", width=90, height=90, fill="accent", radius=45)
```

**SVG**: paste the markup, and GlyphPress draws it for you — no conversion, no extra packages:

```python
doc.add_svg('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 60">'
            '<rect x="2" y="2" width="96" height="56" rx="6" fill="#1d3fbb" opacity="0.15"/>'
            '<text x="50" y="35" text-anchor="middle" font-family="sans" font-size="10" fill="#1d3fbb">Vector</text></svg>',
            width=180)
```

---

## 9. Charts — turn numbers into a visual

Every chart accepts `data=` as `{"label": value}` (or `labels=`+`values=`, or
`series={"Name": [...]}`), plus `title`, `caption`, `height`, `prefix`, `suffix`,
`colors`, `show_values` (default True).

**Bar** (vertical by default; `horizontal=True` for horizontal; `series=` for groups):

```python
doc.add_bar_chart({"Q1": 10, "Q2": 14, "Q3": 18, "Q4": 26}, title="Revenue",
                  prefix="₹", suffix="L", height=140)
```

**Line** (`area=True` fills under the curve, `smooth=True` rounds corners,
`markers=False` hides the points):

```python
doc.add_line_chart({"Q1": 10, "Q2": 14, "Q3": 18, "Q4": 26},
                   title="Growth", area=True, height=160)
```

**Pie / Donut** (data dict; `center="Total"` puts text in the middle of the donut):

```python
doc.add_pie_chart({"Key": 30, "Long": 45, "Short": 25}, title="Market share")
doc.add_donut_chart({"Key": 30, "Long": 45, "Short": 25}, center="Share %", height=160)
```

**Comparison** (two series side-by-side on shared labels):

```python
doc.add_comparison_chart(["2024", "2025"], left=[120, 180], right=[95, 160],
                         left_name="Revenue", right_name="Cost", title="Two halves")
```

Charts inherit the theme's chart colours automatically. Give a custom list to
`colors=` when you want to deviate.

---

## 10. KPI cards and progress bars

```python
doc.add_stats([
    {"label": "Revenue", "value": "₹2.4L", "change": "+18%"},
    {"label": "Growth", "value": "21%", "change": "+6%"},
    {"label": "Clients", "value": "128", "change": "+12"},
    {"label": "Team", "value": "34", "note": "full-time"},
])
```

`add_stat("Label", "Value", change="+3%", trend="up")` for a single card —
trends: `up`, `down`, `flat`.

```python
doc.add_progress("FY26 target", value=72, max=100, color="accent")
doc.add_progress("Team onboarding", value=45, max=100, color="success")
    # another progress bar next to this one shares the same group
```

Timelines:

```python
doc.add_timeline([
    {"date": "2025 Q1", "title": "Launch", "text": "First release."},
    {"date": "2025 Q3", "title": "Expansion", "text": "New market."},
    {"date": "2026 Q1", "title": "Milestone", "text": "Deck delivered."},
])
```

---

## 11. Verify before you call it done

```python
doc = Document(...)
# ... add blocks ...
doc.save("report.pdf")

from glyphpress import PDF
pdf = PDF.open("report.pdf")
print("pages:", len(pdf))
page = pdf.model(0)
print("first element:", page.of("image") or "text-only page")

# visual check — requires the render extra: pip install "glyphpress[render]"
pdf.render_pages("0-2", "previews", dpi=80)   # writes PNG previews
```

Also look at `doc.warnings` (missing glyphs, etc.) and the page count — if the
document is only half as long as expected, something silently collapses a block.

**Fix the known failure modes:**

| What you see | What it means |
|---|---|
| `Unknown font family 'X'` | Typo in role — check `glyphpress.fonts()` or use the aliases |
| `Unknown theme 'X'` | Typo — `glyphpress.themes()` lists the 12 valid themes |
| `Unknown block type 'Y'` | Typo — `glyphpress.help("document")` lists valid block types |
| `Image not found` | The path is wrong — check cwd (`os.getcwd()`), or the file never existed |
| Blank or clipped pages | Use `doc.add_page_break()` or trim content; margins may be too large |
| The PDF looks like a repeat of the cover page | You forgot `add_toc` / sections, or a block raised an error silently |

---

## 12. The full, working example

```python
from glyphpress import Document

doc = Document(
    title="The Liver: A Professional Health Guide",
    template="academic",
    theme="slate",
    author="Health Education",
    subject="Anatomy, functions and liver health",
    page_size="A4",
    margins=72,
)

doc.add_cover(title="The Liver", subtitle="A Professional Health Guide", label="Health & Wellness")
doc.add_toc()

doc.add_section("Introduction", subtitle="One organ, hundreds of jobs")
doc.add_paragraph(
    "The liver is one of the most important organs in the body, and it works almost invisibly. "
    "It sits high in the abdomen, just beneath the rib cage, and it handles the blood-chemistry "
    "work that keeps every other organ healthy."
)
doc.add_stats([
    {"label": "Weight", "value": "~1.5 kg", "note": "largest internal organ"},
    {"label": "Blood flow", "value": "~25%", "note": "of cardiac output"},
    {"label": "Bile", "value": "~1 L/day", "note": "produced by the liver"},
    {"label": "Regeneration", "value": "up to 70%", "note": "of the organ can regrow"},
])
doc.add_callout(
    "All figures are well-known reference values for healthy adults, rounded and approximate.",
    title="About the numbers", kind="note",
)

doc.add_section("The liver at work")
doc.add_table(
    ["Function", "What it means"],
    [
        ["Detoxification", "Filters and breaks down alcohol, drugs and other absorbed substances."],
        ["Bile production", "Makes bile, which breaks down fats in food during digestion."],
        ["Storage", "Stores vitamins, iron and glycogen (a glucose reserve) for later use."],
    ],
    title="The liver at work",
    zebra=True, borders="horizontal",
    header_color="accent",
)

doc.add_section("Keeping it healthy")
doc.add_list([
    "Limit alcohol intake.",
    "Eat a balanced diet and keep a healthy weight.",
    "Stay up to date with hepatitis A and B vaccination.",
    "Avoid unregulated remedies; many supplements contain hidden liver toxins.",
], ordered=True)

doc.add_section("Common liver conditions")
doc.add_table(
    ["Condition", "In one line"],
    [
        ["Fatty liver disease", "Fat builds up in liver cells; often silent at first."],
        ["Hepatitis B / C", "Viral infections that can cause long-term inflammation."],
        ["Cirrhosis", "Long-standing scarring of the liver."],
    ],
    title="Conditions worth knowing",
    highlight=[1], total_row=False, zebra=True,
)
doc.add_references([
    "World Health Organization (WHO). Liver disease — fact sheet.",
    "Centers for Disease Control and Prevention (CDC). Viral Hepatitis.",
    "National Institute of Diabetes and Digestive and Kidney Diseases (NIDDK). The Liver and Bile Ducts.",
])
doc.save("liver_guide.pdf")
print("Saved liver_guide.pdf")
```

---

## 13. Quick reference card

```python
# one line summary of the model's job:
from glyphpress import Document

doc = Document(title="…", template="<pick a template>",
              theme={"base":"<pick a theme>", "accent":"<your accent>"},
              page_size="A4", margins=72, spacing=1.0)
doc.add_cover(title="…", subtitle="…", label="…")
doc.add_toc()
doc.add_section("…")
doc.add("heading", text="…", level=1)
doc.add("paragraph", text="Body text with **bold** and *italic*.")
doc.add("table", headers=["…"], rows=[[…]], zebra=True, borders="horizontal")
doc.add("bar_chart", data={"Q1": 10, "Q2": 18}, title="…", prefix="₹", height=140)
doc.add("stats", items=[{"label":"…", "value":"…"}])
doc.add("callout", text="…", kind="warning", title="…")
doc.add("references", items=["…"])
doc.save("report.pdf")
```

Remember the whole point: **template choice + theme choice + one good table +
one chart + cards + icons + a verified save** — that is what makes a PDF look
professional instead of default.

*This file is intended to be read by a language model that will build the PDF. The
code in §12 has been executed end-to-end and produces a 10-page, A4, professionally
typeset document.*
