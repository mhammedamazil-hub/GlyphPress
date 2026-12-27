"""Schema of every JSON edit action."""

from __future__ import annotations

import json

from ..errors import SpecError, suggest
from .schema import check, parse_params

_AT = "page:any position:str x:length y:length below:str above:str left_of:str right_of:str inside:str align:enum(left,center,right,top,middle,bottom,justify) spacing:length=12 margin:any=36"
_LOOK = "size:num color:color font:str bold:bool italic:bool"
_LAYER = "layer:enum(over,under)=over"

_ACTIONS = {
    # add content
    "add_text": ("Write text at a position, at x/y, or relative to an element.", f"text:rich! {_AT} width:length {_LOOK} rotation:num opacity:num background:color border:color padding:length radius:num line_height:num {_LAYER}"),
    "add_paragraph": ("Text that wraps between the page margins.", f"text:rich! {_AT} width:length {_LOOK} line_height:num opacity:num"),
    "add_heading": ("Large bold text.", f"text:rich! {_AT} width:length {_LOOK}"),
    "add_text_box": ("Text in a filled, outlined box.", f"text:rich! {_AT} width:length {_LOOK} background:color border:color padding:length radius:num"),
    "add_label": ("Small rounded tag.", f"text:rich! {_AT} {_LOOK} background:color"),
    "add_image": ("Place a PNG, JPEG, WebP or SVG file.", f"file:file! {_AT} width:length height:length fit:enum(contain,cover,stretch)=contain crop:list rotation:num opacity:num radius:num {_LAYER}"),
    "add_logo": ("The same logo on many pages.", "file:file! page:any=all position:str=top_right width:length=90 margin:any=28 opacity:num"),
    "add_signature": ("Picture of a signature.", f"file:file! {_AT} width:length=130"),
    "place": ("Image file or text next to an element.", f"item:any! {_AT} width:length height:length"),
    "add_shape": ("Line, rectangle, circle, ellipse, triangle or arrow.", f"kind:enum(line,rectangle,circle,ellipse,triangle,arrow)! {_AT} width:length height:length x2:length y2:length fill:color stroke:color stroke_width:num radius:num opacity:num dashed:bool {_LAYER}"),
    "add_divider": ("Horizontal rule across the page.", "y:length! page:any=0 color:color width:num margin:length"),
    "add_border": ("Frame around pages.", "page:any=all color:color width:num margin:length radius:num"),
    "add_panel": ("Coloured panel behind the text.", "x:length! y:length! width:length! height:length! page:any=0 color:color radius:num opacity:num"),
    # whole document
    "add_watermark": ("Diagonal text or an image across pages.", "text:str image:file pages:any=all opacity:num=0.12 color:color rotation:num size:num layer:enum(over,under)=over"),
    "add_page_numbers": ("Page numbers; format may use {page} and {total}.", "position:str=bottom_center format:str={page} pages:any=all start:int=1 size:num color:color font:str margin:any skip_first:bool=false"),
    "add_header": ("One line at the top of pages.", "text:str! pages:any=all align:enum(left,center,right)=center size:num color:color font:str margin:any skip_first:bool"),
    "add_footer": ("One line at the bottom of pages.", "text:str! pages:any=all align:enum(left,center,right)=center size:num color:color font:str margin:any skip_first:bool"),
    "overlay_pdf": ("A page of another PDF as letterhead.", "file:file! page:any=all source_page:int=0 password:str layer:enum(over,under)=under"),
    # change content
    "replace_text": ("Replace text where the space allows it.", "find:str! replace:str! page:any=all case:bool=false strategy:enum(auto,in_place,redraw)=auto"),
    "redact": ("Delete content for good and cover the place.", "text:str element:str page:any=all x:length y:length width:length height:length color:color label:str case:bool"),
    "remove": ("Delete one element by id.", "element:str!"),
    "replace_image": ("Swap an image, keep its place.", "element:str! file:file! fit:enum(contain,cover,stretch)=contain"),
    "update_image": ("Move, resize, rotate or crop an existing image.", "element:str! x:length y:length width:length height:length position:str margin:any rotation:num crop:list"),
    # annotate
    "highlight": ("Highlight text or an element.", "text:str element:str page:any=all color:color note:str author:str case:bool"),
    "underline": ("Underline text or an element.", "text:str element:str page:any=all color:color note:str author:str case:bool"),
    "strike": ("Strike through text or an element.", "text:str element:str page:any=all color:color note:str author:str case:bool"),
    "add_link": ("Link to a url or a page.", "url:str target_page:int text:str element:str page:any x:length y:length width:length height:length"),
    "add_note": ("Sticky note comment.", "text:str! page:any x:length y:length position:str below:str above:str left_of:str right_of:str author:str color:color"),
    "add_bookmark": ("Bookmark to a page.", "title:str! page:any=0 level:int=0"),
    # pages
    "insert_page": ("Insert a blank page.", "at:int size:any"),
    "delete_page": ("Delete pages.", "page:any!"),
    "duplicate_page": ("Copy a page.", "page:any! to:int"),
    "move_page": ("Move a page to a new position.", "page:any! to:int!"),
    "reorder_pages": ("New page order, for example [2, 0, 1].", "order:list!"),
    "rotate_page": ("Rotate clockwise by a multiple of 90.", "page:any=0 angle:int=90"),
    "crop_page": ("Hide strips at the page edges.", "page:any=0 left:length top:length right:length bottom:length"),
    "resize_page": ("Change the paper size and scale the content.", "page:any=0 size:any=A4 scale_content:bool=true"),
    "insert_pdf": ("Insert pages of another PDF.", "file:file! at:int pages:any=all password:str"),
    # document
    "set_metadata": ("Change title, author, subject or keywords.", "title:str author:str subject:str keywords:any creator:str"),
    "fill_form": ("Fill form fields by name.", "values:dict! flatten:bool=false"),
    "flatten_form": ("Turn form fields into page content.", ""),
    "add_ocr_layer": ("Make scanned pages searchable.", "pages:any engine:str=auto language:str=eng dpi:int=200"),
    "protect": ("Encrypt the saved file.", "password:str! owner_password:str allow_printing:bool=true allow_copying:bool=true allow_changes:bool=true algorithm:enum(aes-256,aes-128,rc4-128)=aes-256"),
}

ACTIONS = {name: (about, parse_params(params)) for name, (about, params) in _ACTIONS.items()}

ALIASES = {
    "text": "add_text", "insert_text": "add_text", "write_text": "add_text", "image": "add_image", "insert_image": "add_image", "logo": "add_logo", "add_svg": "add_image",
    "watermark": "add_watermark", "page_numbers": "add_page_numbers", "header": "add_header", "footer": "add_footer", "rotate": "rotate_page",
    "delete_pages": "delete_page", "remove_page": "delete_page", "remove_image": "remove", "remove_text": "remove", "remove_element": "remove", "delete": "remove",
    "strikethrough": "strike", "strike_through": "strike", "replace": "replace_text", "move_image": "update_image", "resize_image": "update_image", "rotate_image": "update_image",
    "crop_image": "update_image", "metadata": "set_metadata", "encrypt": "protect", "merge": "insert_pdf", "append_pdf": "insert_pdf", "reorder": "reorder_pages",
    "crop": "crop_page", "resize": "resize_page", "bookmark": "add_bookmark", "link": "add_link", "note": "add_note", "comment": "add_note",
}
METHODS: dict[str, str] = {}
_FORCED = {"add_line": "line", "add_rectangle": "rectangle", "add_circle": "circle"}


def normalise(instructions) -> list[dict]:
    """Validate edit instructions and return clean copies. Raises SpecError."""
    if isinstance(instructions, str):
        try:
            instructions = json.loads(instructions)
        except json.JSONDecodeError as exc:
            raise SpecError(f"The edit instructions are not valid JSON: {exc.msg} at line {exc.lineno}, column {exc.colno}.") from None
    if isinstance(instructions, dict):
        instructions = instructions.get("edits", [instructions]) if "action" not in instructions else [instructions]
    if not isinstance(instructions, (list, tuple)):
        raise SpecError("Edit instructions must be a list such as [{\"action\": \"add_text\", \"text\": \"Hi\", \"position\": \"top_right\"}].")
    steps = []
    for i, raw in enumerate(instructions):
        if not isinstance(raw, dict) or "action" not in raw:
            raise SpecError(f"Step {i} needs an \"action\", for example {{\"action\": \"add_text\", \"text\": \"Hi\"}}.")
        options = dict(raw)
        given = str(options.pop("action"))
        name = ALIASES.get(given, given)
        if name in _FORCED:
            options.setdefault("kind", _FORCED[name])
            name = "add_shape"
        if name not in ACTIONS:
            raise SpecError(f"Step {i}: unknown action '{given}'.{suggest(given, ACTIONS)}")
        params = ACTIONS[name][1]
        for wrong, right in (("page", "pages"), ("pages", "page"), ("path", "file"), ("image", "file"), ("id", "element")):
            if wrong in options and wrong not in params and right in params and right not in options:
                options[right] = options.pop(wrong)
        clean = check(f"Step {i} ({name})", params, options)
        if "position" in clean:
            from ..positioning import position_name

            try:
                clean["position"] = position_name(clean["position"])
            except SpecError as exc:
                raise SpecError(f"Step {i} ({name}): {exc}") from None
        if "algorithm" in clean:
            clean["algorithm"] = clean["algorithm"].upper()
        for key in ("color", "background", "border", "fill", "stroke"):
            if isinstance(clean.get(key), str) and not clean[key].startswith("#"):
                from ..themes import THEMES

                clean[key] = THEMES["cobalt"].color(clean[key])
        steps.append({"action": name, **clean})
    return steps
