"""Schema of every document block. This table is the generation API contract."""

from __future__ import annotations

from .schema import parse_params

_CHART = "data:any labels:list values:list series:dict title:str caption:str height:length prefix:str suffix:str colors:list show_values:bool=true"

_BLOCKS = {
    # structure
    "cover": ("Full-page cover.", "title:str subtitle:str author:str date:str label:str image:file"),
    "toc": ("Table of contents with page numbers and links.", "title:str=Contents depth:int=2"),
    "section": ("Full-page section divider.", "title:str! subtitle:str number:str"),
    "page_break": ("Start a new page.", ""),
    "spacer": ("Empty vertical space.", "height:length=12"),
    "appendix": ("Lettered appendix heading on a new page.", "title:str!"),
    "references": ("Numbered bibliography.", "items:list! title:str=References"),
    "pdf_pages": ("Import pages from an existing PDF.", "file:file! pages:any=all password:str"),
    # text
    "heading": ("Heading; level 1 is the largest.", "text:rich! level:int=1 numbered:bool toc:bool=true"),
    "subtitle": ("Large muted introduction line.", "text:rich!"),
    "paragraph": ("Body text with light Markdown.", "text:rich! align:enum(left,center,right,justify) size:num color:color bold:bool italic:bool lead:bool drop_cap:bool footnote:str indent:length"),
    "caption": ("Small muted text.", "text:rich! align:enum(left,center,right)"),
    "footnote": ("Note at the bottom of the page, attached to the previous paragraph.", "text:str!"),
    "quote": ("Pull quote.", "text:rich! author:str"),
    "list": ("Bulleted or numbered list. Nest lists for sub-items.", "items:list! ordered:bool=false"),
    "code": ("Code block.", "text:str! title:str language:str line_numbers:bool=false"),
    "callout": ("Highlighted message box.", "text:rich! title:str kind:enum(info,success,warning,danger,note,tip)=info icon:str"),
    # data
    "stat": ("KPI card. Consecutive stats share a row.", "label:str! value:str! change:str trend:enum(up,down,flat) note:str icon:str"),
    "stats": ("A row of KPI cards.", "items:list! columns:int"),
    "table": ("Table with automatic column widths and page breaks.", "headers:list rows:list! title:str caption:str align:list widths:list highlight:list total_row:bool=false zebra:bool borders:enum(none,horizontal,grid) font_size:num header_color:color"),
    "bar_chart": ("Vertical or horizontal bars; use series for groups.", _CHART + " horizontal:bool=false stacked:bool=false"),
    "line_chart": ("Lines; use series for several.", _CHART + " area:bool=false smooth:bool=false markers:bool=true"),
    "pie_chart": ("Pie chart.", _CHART),
    "donut_chart": ("Donut chart with optional centre text.", _CHART + " center:str"),
    "comparison_chart": ("Two series side by side around shared labels.", "labels:list! left:list! right:list! left_name:str=Before right_name:str=After title:str caption:str height:length prefix:str suffix:str colors:list show_values:bool=true"),
    "progress": ("Progress bar. Consecutive bars are grouped.", "label:str! value:num! max:num=100 note:str color:color"),
    "timeline": ("Events with date, title and text.", "items:list! orientation:enum(vertical,horizontal)=vertical title:str"),
    # visuals
    "image": ("PNG, JPEG, WebP or SVG image.", "file:file! width:length height:length caption:str align:enum(left,center,right)=center fit:enum(contain,cover,stretch)=contain radius:num border:bool"),
    "svg": ("Inline SVG markup.", "markup:str! width:length height:length caption:str align:enum(left,center,right)=center"),
    "icon": ("Built-in icon with optional text.", "name:str! text:rich size:num=22 color:color align:enum(left,center,right)=left"),
    "shape": ("Simple vector shape.", "kind:enum(rectangle,circle,ellipse,line,triangle)! width:length height:length fill:color stroke:color stroke_width:num radius:num align:enum(left,center,right)=left text:str"),
    "divider": ("Horizontal rule.", "style:enum(line,dashed,dotted,double,ornament)=line color:color thickness:num"),
    # containers
    "card": ("Rounded card with text or nested blocks.", "title:str text:rich icon:str blocks:list color:color"),
    "columns": ("Side-by-side columns; each is text, a block or a list of blocks.", "columns:list! widths:list gap:num=18"),
    "sidebar": ("Blocks for the side column (resume) or a side card (other templates).", "blocks:list!"),
    # business
    "invoice": ("Complete invoice with calculated totals.", "number:str! items:list! seller:any client:any date:str due:str currency:str=$ tax_rate:num=0 tax_label:str=Tax discount:num=0 shipping:num=0 notes:str payment:any logo:file status:str"),
    "signatures": ("Signature lines.", "items:list!"),
    "profile": ("Resume header with contact details.", "name:str! role:str contact:list summary:rich photo:file"),
    "experience": ("Resume entry: job or education.", "role:str! company:str period:str location:str text:rich points:list"),
    "skills": ("Skill tags, or bars when given {name: 0-100}.", "items:any! title:str"),
}

#: name -> (description, {param name: Param})
BLOCKS = {name: (about, parse_params(params)) for name, (about, params) in _BLOCKS.items()}

#: Friendly alternative names accepted in JSON specifications.
BLOCK_ALIASES = {
    "text": "paragraph", "rich_text": "paragraph", "bullets": "list", "bullet_list": "list", "pull_quote": "quote",
    "kpi": "stat", "kpis": "stats", "contents": "toc", "table_of_contents": "toc", "chart": "bar_chart",
    "code_block": "code", "alert": "callout", "note": "callout", "hr": "divider", "education": "experience",
    "section_divider": "section", "pagebreak": "page_break", "new_page": "page_break",
}
