"""Tiny parameter schema shared by document blocks and edit actions.

A parameter list is written as ``"text:rich! level:int=1 align:enum(left,right)"``.
``!`` marks a required parameter and ``=`` documents the default.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any

from ..errors import SpecError, suggest
from ..utils import hex_color, length

_PARAM = re.compile(r"(\w+):([\w|]+)(?:\(([^)]*)\))?(!)?(?:=(\S+))?")


@dataclass(frozen=True)
class Param:
    name: str
    type: str
    choices: tuple = ()
    required: bool = False
    default: str | None = None


def parse_params(text: str) -> dict[str, Param]:
    return {
        name: Param(name, kind, tuple((choices or "").split(",")) if choices else (), bool(required), default)
        for name, kind, choices, required, default in _PARAM.findall(text)
    }


def _fail(where: str, name: str, expected: str, value: Any) -> SpecError:
    shown = repr(value)
    return SpecError(f"{where}: '{name}' must be {expected}, got {shown[:80]}{'...' if len(shown) > 80 else ''}.")


def check_value(where: str, p: Param, value: Any) -> Any:
    """Validate one value; gentle conversions keep small models working."""
    kind = p.type
    if kind == "any":
        return value
    if kind == "enum":
        key = str(value).lower()
        if key not in p.choices:
            raise SpecError(f"{where}: '{p.name}' is {value!r}.{suggest(key, p.choices)}")
        return key
    if kind == "bool":
        if isinstance(value, bool):
            return value
        if str(value).lower() in ("true", "false", "yes", "no", "1", "0"):
            return str(value).lower() in ("true", "yes", "1")
        raise _fail(where, p.name, "true or false", value)
    if kind in ("int", "num"):
        if isinstance(value, bool):
            raise _fail(where, p.name, "a number", value)
        try:
            number = float(str(value).replace(",", "").rstrip("%")) if isinstance(value, str) else float(value)
        except (TypeError, ValueError):
            raise _fail(where, p.name, "a number", value) from None
        if number != number or number in (float("inf"), float("-inf")):
            raise _fail(where, p.name, "a finite number", value)
        return int(number) if kind == "int" else number
    if kind == "length":
        if not (isinstance(value, str) and value.strip().endswith("%")):
            length(value, name=f"{where}: '{p.name}'")
        return value
    if kind == "color":
        if isinstance(value, str) and re.fullmatch(r"[a-z]+", value):
            from ..themes import COLOR_ROLES

            if value in COLOR_ROLES:
                return value
        try:
            return hex_color(value)
        except SpecError as exc:
            raise SpecError(f"{where}: {exc}") from None
    if kind == "str":
        if isinstance(value, (dict, list, tuple)):
            raise _fail(where, p.name, "text", value)
        return str(value)
    if kind == "rich":
        if isinstance(value, dict):
            raise _fail(where, p.name, "text or a list of rich text runs", value)
        return list(value) if isinstance(value, (list, tuple)) else str(value)
    if kind == "list":
        if isinstance(value, (list, tuple)):
            return list(value)
        if isinstance(value, dict) or value is None:
            raise _fail(where, p.name, "a list", value)
        return [value]
    if kind == "dict":
        if not isinstance(value, dict):
            raise _fail(where, p.name, "an object", value)
        return value
    if kind == "file":
        if isinstance(value, (str, os.PathLike, bytes)) or hasattr(value, "read") or hasattr(value, "save"):
            return os.fspath(value) if isinstance(value, os.PathLike) else value
        raise _fail(where, p.name, "a file path", value)
    raise AssertionError(f"unknown schema type {kind}")


def check(where: str, params: dict[str, Param], values: dict) -> dict:
    """Validate ``values`` and drop ``None``. Raises SpecError with a fix."""
    clean = {}
    for name, value in values.items():
        if name not in params:
            raise SpecError(f"{where}: unknown parameter '{name}'.{suggest(name, params)}")
        if value is not None:
            clean[name] = check_value(where, params[name], value)
    missing = [p.name for p in params.values() if p.required and p.name not in clean]
    if missing:
        raise SpecError(f"{where}: missing required parameter '{missing[0]}'. Required: {', '.join(p.name for p in params.values() if p.required)}.")
    return clean


_JSON_TYPES = {
    "str": {"type": "string"}, "rich": {"type": ["string", "array"]}, "int": {"type": "integer"},
    "num": {"type": "number"}, "bool": {"type": "boolean"}, "list": {"type": "array"}, "dict": {"type": "object"},
    "color": {"type": "string"}, "length": {"type": ["number", "string"]}, "file": {"type": "string"}, "any": {},
}


def json_schema(key: str, entries: dict[str, tuple]) -> dict:
    """JSON Schema (draft 2020-12) for a list of tagged objects."""
    variants = []
    for name, (description, params) in entries.items():
        props: dict[str, Any] = {key: {"const": name}}
        for p in params.values():
            props[p.name] = {"enum": list(p.choices)} if p.type == "enum" else dict(_JSON_TYPES[p.type])
            if p.default is not None:
                props[p.name]["description"] = f"default: {p.default}"
        variants.append({
            "type": "object", "description": description, "properties": props,
            "required": [key, *(p.name for p in params.values() if p.required)], "additionalProperties": False,
        })
    return {"$schema": "https://json-schema.org/draft/2020-12/schema", "type": "array", "items": {"oneOf": variants}}


def compact(entries: dict[str, tuple]) -> dict:
    """The shortest useful description: {'add_text': {'needs': [...], 'options': [...]}}."""
    return {
        name: {
            "about": description,
            "needs": [p.name for p in params.values() if p.required],
            "options": [p.name + (f"={p.default}" if p.default else "") + (f" ({'|'.join(p.choices)})" if p.choices else "") for p in params.values() if not p.required],
        }
        for name, (description, params) in entries.items()
    }
